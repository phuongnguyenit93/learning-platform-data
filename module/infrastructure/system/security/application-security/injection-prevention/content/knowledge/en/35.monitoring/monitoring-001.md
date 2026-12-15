# Injection attempt alert: designing actionable alerts for injection attempt detection

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish **injection attempt**, **suspicious signal**, **blocked request**, **exploitable vulnerability**, **confirmed exploitation**, and **confirmed security incident**.
2. Identify which **trust boundaries** to collect telemetry from: edge/WAF, API gateway, application validation, template engine, query/command builder, database, worker, and AI systems with tool access.
3. Design structured events with **signal type, rule, confidence, severity, outcome, route, principal, tenant, and correlation ID** fields without logging secrets or sensitive payloads.
4. Build alerting rules based on **confidence, frequency, sequence behavior, sensitive targets, privileges, and impact level**; balance sensitivity, false positives, and alert fatigue.
5. Differentiate monitoring needs across SQLi, NoSQL/operator injection, OS command, LDAP/XPath, SSTI, XSS, XXE, header/CRLF, path traversal, and prompt injection.
6. Combine **WAF, application, DB, egress, and identity** signals to improve detection quality without turning detection into the sole preventive measure.
7. Write detection rules/queries with controlled cardinality, processing cost, rate, and time windows; understand the limitations of static thresholds compared to baselines.
8. Operate the workflow **triage → verification → containment → remediation → recovery → retrospective**, defining escalation criteria and ownership.
9. Test the alerting pipeline using synthetic traffic, authorized attack simulations, and end-to-end checks from event to notification.
10. Measure coverage, false-positive rate, missed events, detection latency, notification delivery, and remediation effectiveness with auditable data.

The **Injection attempt alert** lesson belongs to the **Monitoring** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module focuses on injection where untrusted data is interpreted as commands, queries, or executable syntax; covered cases include SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense. Here, the focus is not on writing another escaping mechanism, but on **detecting, evaluating, alerting, and responding** when there are signs that a data/syntax boundary is under attack.

## 1. What is an injection attempt alert?

An **injection attempt alert** is an actionable notification generated from **one or more signals** indicating that someone or an automated flow may be trying to pass data into a position interpreted as syntax, commands, or directives with unauthorized effects.

For example, an application has a search endpoint:

~~~text
GET /api/products?search=...
~~~

A request with an unusual search value does not by itself prove SQL injection. It could be a valid product name, a client bug, an authorized fuzz test, or probing behavior. If the WAF flags it, the application rejects it due to schema validation, and the DB logs a correlated parser error for the same request, **confidence increases**, but verification is still required before declaring the system exploited.

### Distinguishing key concepts

| Concept | Meaning | Can we conclude “compromised”? |
|---|---|---|
| **Suspicious input** | A value with unusual characteristics | No |
| **Injection attempt signal** | A rule/sensor detects a pattern potentially related to injection | No |
| **Blocked request** | A control layer rejects a request or action | No, even when the action is logged as “blocked” |
| **Injection attempt alert** | Signals/correlations exceed notification criteria | Not automatically |
| **Confirmed vulnerability** | Evidence exists that data crosses a dangerous syntax boundary | Not necessarily compromised |
| **Confirmed exploitation** | Evidence exists that an exploit caused unauthorized effects | Potentially an incident; assess based on impact |
| **Security incident** | An event classified as an incident by the response process | Based on evidence, scope, and organizational policy |

**Core principle:** an alert is **investigative evidence**, not a verdict. The presence of an injection-like payload pattern in logs does not prove it was executed; conversely, the absence of alerts does not prove all boundaries are safe.

## 2. Why monitor if we already parameterize and output-encode?

Preventive controls remain the primary line of defense: SQL bind parameters, structured command arguments, schema validation, output encoding, safe DOM sinks, and authorization policies. Monitoring serves a complementary role:

- Detecting **probing** against sensitive endpoints before an incident occurs.
- Detecting **bypassed protective controls** or post-deployment regressions.
- Detecting **downstream symptoms** such as query parser errors, anomalous access, egress, or workload spikes.
- Recording **blocked attempts** so responders see targeting volume.
- Supporting evaluation of **request paths, tenant scope, principal, and rule version** during investigation.
- Measuring the effectiveness of WAF/rules/sanitizers and reducing noise through feedback.

Monitoring **cannot** fix concatenating data into a SQL string, `innerHTML`, shell command, or tool-controlling prompt. If an application relies on alerts to prevent exploits, a successful request before staff view the alert can still cause damage.

## 3. Alerts must align with operational goals

A small team cannot handle every request containing a single quote or SQL-like keyword. Before writing rules, determine:

1. **Which assets need protection?** Billing, login, admin, PII search, file export, AI tool executor, secrets?
2. **Which threat boundaries?** HTTP → SQL, JSON → NoSQL, input → OS command, template → HTML/JS, untrusted document → LLM tool instructions?
3. **Which signals are available?** WAF actions, application rejection reasons, DB exception codes, query builder guard failures, egress events?
4. **What actions are possible?** Block IP/session, protect principal, roll back a release, isolate a worker, inspect a specific query, tighten rate limits?
5. **What level of response is expected?** Store events for analytics, business-hours ticket, on-call page, or incident escalation?

A good alert answers: **what is concerning, where did it happen, why was it flagged, what is the potential impact, who needs to do what next, and what evidence led to the conclusion**.

## 4. Detection pipeline architecture

~~~mermaid
flowchart TD
    A["Edge/WAF + API gateway"] --> E["Event ingestion"]
    B["Application validation / authz"] --> E
    C["Parser/DB/worker errors"] --> E
    D["Identity/egress/AI tool controls"] --> E
    E --> F["Schema validation + privacy minimization"]
    F --> G["Deduplicate + normalize + enrich"]
    G --> H["Rules + aggregation + correlation"]
    H --> I{"Severity + confidence + dedup"}
    I -->|Low| J["Searchable security telemetry"]
    I -->|Medium| K["Ticket / analyst queue"]
    I -->|High| L["On-call notification"]
    L --> M["Triage + scope + containment"]
    K --> M
    M --> N["Outcome feedback / tuning"]
    N --> H
~~~

Telemetry sources do not need to send raw payloads. A sensor at an application boundary can send `rule_id`, `sink_kind`, `validation_reason`, and **bounded metadata** so correlation works in a less privacy-intrusive way.

## 5. Trust boundaries and sensor placement

| Layer | Observable signals | Limitations |
|---|---|---|
| CDN/WAF | Request path, HTTP metadata, rule match, action | Does not see full body after transforms/app semantics |
| API gateway | Route, authentication state, rate/size rejects | Does not know target parser without context |
| Application validator | Schema/type failures, rejected field, policy | Invalid input may be a client bug or fuzz test |
| SQL/ORM boundary | Bind usage telemetry, query exception class, duration | Raw SQL/error logs may expose schema and data |
| NoSQL/search backend | Operator/query parse errors, denial, scan/load | Lacks full user context without trace |
| Template/HTML renderer | Unsafe sink guard, sanitizer rejects | Not all XSS generates an error |
| Worker/OS execution | Rejected args, process spawn policy, exit/timeout | A process error is not necessarily injection |
| Network egress/DNS | Connections to destinations outside expected policy | Must distinguish legitimate integrations |
| LLM/tool gateway | Prompt-policy conflict, tool proposal denied, tool authorization | Prompt injection has uncertain signals; do not treat model classifiers as proof |

**Place sensors at multiple points, but do not collect everything.** Each layer needs a clear purpose, schema, and retention policy. Certain boundaries (such as SQL parameterization) should use **design-time tests and structured instrumentation**, not raw statement logs containing customer data.

## 6. A signal does not equal an attack

For example, valid text may contain:

~~~text
O'Neil
SELECT * FROM projects (technical note)
<script> in training material
{{ customer.name }} in template documentation
../../ in a guide about file paths
~~~

A coarse WAF regex might flag those values. If a technical documentation app, editor, search tool, or learning platform frequently handles code snippets, flagging every occurrence of `SELECT`, `<script>`, or `'` will result in a **very high false-positive rate**.

### Stronger evidence than payload patterns alone

- Anomalous input appears at an **at-risk endpoint** and in a data field where syntax injection is plausible.
- The application detects an **attempt to bypass a defined allowlist** or mix raw data into prohibited query structures.
- The same `trace_id` has a related **SQL/NoSQL/parser error**, especially following input changes or deployments.
- Multiple variants are sent consecutively to the same route, host, or tenant with matching response patterns.
- There is an **unauthorized action** or downstream side effect consistent with the hypothesis.

Perform **correlation and scoping** before generating high-priority alerts; do not rely solely on a character string.

## 7. Signal classification framework by injection family

| Family | Useful signals | What must not be inferred |
|---|---|---|
| SQL injection | DB syntax errors spiking by route, prohibited dynamic SQL builder, WAF match + DB anomaly | A quote alone is not SQLi |
| NoSQL injection | Typed filter rejects, out-of-schema operators, query shape anomaly | Any arbitrary JSON object is not NoSQLi |
| OS command / argument injection | Command policy reject, shell usage on sensitive code paths, CLI exit/usage anomaly | CLI exit code does not prove command injection |
| LDAP/XPath | Filter/query parse failures, validation mismatch, authorization anomaly | Regex matching parentheses is insufficient |
| SSTI/expression | Template parse/evaluate failures on user-controlled content, dynamic template source use | Variable names `{{...}}` in docs may be valid |
| XSS/HTML injection | WAF matches, unsafe DOM sink telemetry, sanitizer reject, CSP violation | Stored payload does not prove execution |
| XXE/XML | DOCTYPE/entity policy reject, external entity resolution attempted/blocked, unusual egress | XML parse error may be malformed data |
| CRLF/header | Header builder reject, response header anomaly, newline validation failure | Newlines in comments may be valid |
| Path/file | Path/asset ID validation, suspicious normalization, unauthorized lookup | `..` in docs is not an exploit |
| GraphQL/JSON | Parser/validation/complexity rejects, operator/field anomalies | A complex query is not necessarily injection |
| Prompt injection | Untrusted-content instruction attempts, tool policy denial, unexpected tool-action proposals | “Ignore previous” in a quote does not prove the LLM obeyed it |

This table is a **detection framework**, not a definitive guide to confirming attacks. Sensors must be calibrated to the actual endpoint, schema, parser, and data types.

## 8. Distinguishing outcomes of an attempt

A request may:

1. Be rejected by the WAF **before reaching the application**.
2. Pass the WAF but be rejected by the application schema.
3. Pass validation, reach the query builder, and be blocked by a **guard**.
4. Reach the DB as a **bound value** without altering query grammar.
5. Reach the DB via raw string concatenation and trigger a parser error.
6. Become active syntax, yet still be blocked by authorization/data constraints.
7. Succeed in causing unauthorized read/write/execution.

Alerts should describe the **observed outcome** such as `blocked_at_waf`, `rejected_by_schema`, `parser_error`, `allowed`, or `unknown`, along with confidence level. Do not collapse everything into a single `compromised` label. If a sensor reports `blocked`, that only describes **that sensor's action**; other paths or retry events must be checked for a broader picture.

## 9. Minimal structured event

Example JSON event for a signal, **without raw payloads**:

~~~json
{
  "timestamp": "2026-11-30T08:00:00Z",
  "event_type": "security.injection_signal",
  "schema_version": 1,
  "service": "customer-api",
  "environment": "production",
  "route_template": "/api/customers/{id}/search",
  "method": "POST",
  "sink_kind": "sql_query",
  "signal_type": "query_parser_error_correlated",
  "rule_id": "INJ-SQL-014",
  "rule_version": 3,
  "confidence": "medium",
  "sensor_outcome": "observed",
  "response_status": 400,
  "request_id": "req-7c28",
  "trace_id": "trace-f10a",
  "principal_pseudonym": "user-hmac-ref",
  "tenant_pseudonym": "tenant-hmac-ref",
  "source_network_class": "external",
  "release": "customer-api-2026.11.30",
  "redaction_profile": "security-minimal-v2"
}
~~~

This is a **reference schema**, not a real event. `principal_pseudonym` must be generated using a pseudonymization scheme with proper key governance and retention limits; do not treat plain hash strings as absolute anonymity.

### Why choose route templates?

Logging `/api/customers/{id}/search` instead of the raw URL containing customer names, tokens, emails, or IDs helps:

- Reduce PII in logs/metrics.
- Reduce cardinality.
- Ensure stable aggregation across multiple IDs.
- Analyze which endpoints are being targeted.

If raw requests are genuinely needed for an authorized investigation, there must be a **separate forensic collection process with strict access control, retention, and redaction**, rather than having all debug logs automatically copy bodies into the SIEM.

## 10. Required fields, optional fields, and event consistency

| Group | Suggested fields | Notes |
|---|---|---|
| Identity | event ID, timestamp, producer/service, environment | UTC timestamp and clock sync |
| Request context | request ID, trace ID, route template, method | Do not use raw path as metric label |
| Actor | principal/tenant pseudonym, auth state, source class | Never assume untrusted X-Forwarded-For |
| Detection | signal type, rule ID/version, policy ID/version | Machine-readable and bounded values |
| Location | sink kind, operation name, field category | Do not log raw field contents |
| Outcome | blocked/rejected/observed/allowed/unknown | Avoid “prevented” if uncertain |
| Severity inputs | confidence, asset criticality, endpoint sensitivity | Incident severity may differ from event severity |
| Runtime | release, deployment region, status, error category | Do not use stacktrace as a dimension |
| Privacy | redaction profile, sampling/retention class | Payloads and secrets must be excluded |
| Correlation | trace/span IDs, dedup key, correlation window | Ensure stable format/version |

Only collect useful fields; a larger schema is not automatically better. For optional groups, clearly define how `null`, missing, and `unknown` differ so rules do not misinterpret them.

## 11. Events are untrusted data: log injection and monitoring safety

Monitoring systems also have **input and output sinks**. An attacker might try sending content that:

- Breaks log records via newline characters if logs are manually concatenated.
- Creates command-like, HTML, or JSON strings that cause the SOC dashboard to misinterpret them.
- Generates massive numbers of log entries, labels, or tags, **driving up storage/index costs**.
- Pushes secrets/tokens into an event hoping they get copied to chat, tickets, or alert emails.
- Causes alert rules to run CPU-intensive regexes on long data if the detector does not bound input.

### Principled logger

~~~javascript
// Logger is assumed to support structured fields.
securityLogger.warn({
  event_type: "security.injection_signal",
  rule_id: "INJ-VAL-001",
  route_template: "/api/search",
  field_category: "search_parameter",
  signal_type: "unexpected_input_shape",
  request_id: req.id
});
~~~

Avoid:

~~~javascript
// WRONG: raw payload and string concatenated directly into log.
console.warn(
  "Attack from " + req.ip + ": " + req.body.search
);
~~~

Structured logging **does not automatically remove PII**. Before logging, select fields, cap lengths, avoid raw request bodies, use trusted JSON serialization, and ensure UIs render logs via safe text sinks. Event buses and SIEM ingestion must enforce size quotas so log flooding does not become a secondary DoS.

## 12. Source identification: principal, IP, session, tenant, and proxy trust

An alert can aggregate by:

- `principal_pseudonym`: authenticated user or API key.
- `tenant_pseudonym`: organizational account scope.
- `session_pseudonym`: authenticated session if applicable.
- `source_ip` or network bucket if privacy policy permits.
- `route_template`, `service`, `rule_id`, and `sink_kind`.

**No single identifier is perfect.** NAT/proxies/VPNs share IPs across many users; attackers can rotate IPs or create new accounts; legitimate tenants may run authorized load testing.

### Beware client-controlled headers

An API should not blindly read:

~~~javascript
// WRONG without trusted proxy configuration.
const source = req.headers["x-forwarded-for"];
~~~

and treat it as a verified IP. Headers can be spoofed by clients. Ingress must configure **trusted proxies** and proxy chain parsing policies. Do not expose raw IPs in bulk alerts unnecessarily; for formal investigations, store them in access-restricted systems with appropriate retention.

## 13. Trace/request correlation across WAF, application, and database

To distinguish a request blocked by the WAF from one that reached the DB, link the events:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as Edge/WAF
    participant A as Application
    participant D as Database
    participant S as Security pipeline
    C->>E: POST /api/search
    E->>S: WAF rule signal + edge request ID
    E->>A: Request passed through
    A->>S: Validation result + request/trace ID
    A->>D: Parameterized query
    D-->>A: Query result/error category
    A->>S: DB category + trace ID
    S->>S: Correlate events in time window
~~~

If the WAF **blocks** a request, normally there will be no application event for that same request; this is not a logging error. If the WAF passes it through, multiple events may share the trace. Define how `edge_request_id` and `app_request_id` are mapped.

### Ensure IDs do not become an injection source

Request IDs from upstream/clients must be checked for **format/length** or regenerated by the server; never trust arbitrary `X-Request-ID` values as paths, queries, metric labels, or command arguments.

### When the DB lacks a trace ID

Many DB drivers do not natively attach request IDs to errors. The application can emit a **minimized** event when catching a DB exception, attaching the active `trace_id` and classifying by **error code/class**, without putting raw queries or customer text into logs.

## 14. Data minimization and evidence protection

An attempt may contain passwords, emails, access tokens, cookie values, account numbers, or sensitive body data. Logging everything for “easy investigation” turns security monitoring into a **high-risk data store**.

### What to log by default

| Keep | Avoid by default |
|---|---|
| Rule/signal ID/version | Raw HTTP body, raw passwords |
| Route template, method, service | Full URL with query secrets |
| Auth state, pseudonymous IDs | Session tokens, API keys, cookies |
| Field category/schema error | Raw field content |
| Size bucket/length bucket | Continuous original payload |
| HTTP status class, error category | Full stack trace/query text |
| Block/allow decision | Raw HTML, sensitive prompts, or model context |
| Trace ID, bounded correlation key | Infinite-cardinality labels |

### When forensic payloads are truly needed

Design a **controlled escalation workflow**: only authorized personnel collect the specific request/data slice required under policy; data is encrypted, retention-limited, access-audited, and redacted. Never allow rules to automatically post raw payloads to broad chat/ticket channels.

**Hashing does not equal anonymization.** Hashing a low-entropy payload can be guessed via dictionary attacks; if using fingerprints for correlation, consider HMAC with a protected key and clear retention/rotation policies, and never use an HMAC fingerprint as proof of exploitation.

## 15. Access control for SIEM, dashboards, and notification channels

Alert metadata can reveal internal endpoints, sensitive routes, IPs, user/tenant associations, or system health. Apply:

1. **RBAC/ABAC** for SIEM, log indices, and saved searches.
2. Separation of duties across analyst, on-call, incident commander, and audit roles.
3. Never send full events to email/public chat; notifications should only include a summary + link to an authenticated tool.
4. Enforced retention policies and deletion/legal hold processes.
5. Encryption in transit and at rest; audit access to sensitive logs.
6. Never feed event payloads into an automated LLM summarizer without a data policy.
7. Protect credentials for SIEM collectors, webhook receivers, and paging integrations.

A good detection rule whose notifications leak secrets creates a new security issue independent of the original injection.

## 16. Confidence, severity, and priority are not the same

Three distinct concepts:

- **Confidence:** how likely does the signal represent a real attempt? Regex on quotes is usually low; a guard blocking a raw query structure change can be higher.
- **Severity/impact potential:** if successful, how severely could the asset be affected? PII export differs from a public brochure page.
- **Priority:** when should operations respond, considering blast radius, volume, protective posture, and escalation criteria?

| Scenario | Confidence | Potential impact | Handling approach |
|---|---|---|---|
| Single WAF signature match in a technical blog post | Low | Low | Store for statistics |
| Repeated schema rejects on admin export from same account | Medium | High | Priority ticket, triage actor |
| Unsafe query-builder guard blocks raw structure change | High | High | Notify security owner |
| DB permission anomaly matches suspicious request and abnormal data volume | Higher after correlation | Very high | Urgent investigation / incident process |
| Prompt detector flags quoted sentence in a document | Low | Depends on tool exposure | Do not conclude; review context |

These are **qualitative examples**. Do not turn every case with the same score into an automatic exploitation conclusion. Events and alerts must record the **observed evidence path/rationale**.

## 17. An explainable scoring model

You can start with an **illustrative** linear scoring formula:

~~~text
priority_score =
  signal_strength
  + repeat_behavior_bonus
  + sensitive_asset_bonus
  + correlated_downstream_anomaly_bonus
  - known_benign_context_adjustment
~~~

| Component | Illustrative score |
|---|---:|
| Single isolated WAF signature match | +1 |
| Schema reject on sensitive endpoint | +2 |
| Multiple repeated variants within 5 minutes | +2 |
| Endpoint handling PII or privileged tool | +3 |
| Downstream parser anomaly matching trace | +4 |
| Traffic from verified test environment | -3 |

Illustrative thresholds:

~~~text
0–2: store for analytics
3–5: analyst queue
6–8: security investigation
>=9: consider on-call escalation
~~~

Scores only assist **triage**; they do not prove compromise. Test against your own system's labeled benign/suspicious/confirmed data. A truly critical signal may need escalation regardless of total score; conversely, authorized internal scanners require audited suppression.

## 18. Single-event rules vs sequence rules

**Single-event rules** fit when signal strength and potential impact are high:

- Query-builder guard detects user input entering disallowed dynamic SQL structure.
- Tool-action authorization layer blocks an unauthorized secret retrieval request.
- OS process policy detects an out-of-allowlist executable on a sensitive service.

**Sequence/aggregation rules** fit when individual events are noisy:

- Multiple input schema rejects on the same endpoint.
- Multiple WAF signatures/field variations consecutively from one actor.
- Spike in parse/validation errors after a deployment.
- A probing sequence followed by DB errors, abnormal rows, or egress.

### Watch out for legitimate traffic

A buggy frontend release can generate thousands of mistyped JSON requests: this is a **reliability issue**, not necessarily an attack. Correlation should check:

- Did errors appear immediately after deploy across all clients or concentrate on a few accounts?
- Do they share the same `client_version`, route, or user agent?
- Are there anomalies in authz, sensitive endpoints, resource load, egress, or data access?
- Are there input variability / cross-path search signs typical of probing?

Separate **security signals** from **application health signals** when evidence is insufficient.

## 19. Static thresholds, baselines, and anomaly ratios

A simple rule:

~~~text
20+ security.injection_signal events
for same principal + route + signal category
within 5 minutes
=> create an investigation alert.
~~~

The threshold above is an **example**, not an industry standard. Static thresholds are easy to understand but can miss *low-and-slow* sources or create false positives on very large services.

Track:

- Signal count/rate over total requests.
- Schema reject rate by route/client version, before and after deploy.
- Proportion of `blocked`, `allowed`, and `unknown`.
- DB/parser error rates tied to release and route.
- Distribution by principal/tenant tier while preserving privacy.
- Rate of duplicate sensor/trace events to avoid overcounting.

**Ratios with tiny denominators are misleading:** 1 error / 2 requests is 50%, which is not equivalent to 5,000 errors / 10,000 requests. Use minimum-volume guards, rolling windows, same-hour/same-day comparisons, and business context.

To detect *low-and-slow*, use longer windows or aggregated state; do not retain raw payloads indefinitely just for baselines.

## 20. Deduplication, grouping, and avoiding alert storms

One request can generate multiple events:

~~~text
Request
 -> edge WAF rule match
 -> app schema reject
 -> security policy reject
 -> structured error event
~~~

To avoid four notifications for the same attempt:

1. **Event-level idempotency:** event IDs and deduplicating redeliveries from the bus.
2. **Request-level correlation:** grouping multiple sensor signals by trusted request/trace IDs.
3. **Alert-level grouping:** grouping by service, route, rule family, actor, and time window.
4. **TTL-based suppression:** preventing notification storms while still counting occurrences and escalation growth.
5. **Re-escalation:** if outcomes shift from blocked to possible impact, do not let old suppression hide it.
6. **Backpressure:** bounded ingestion queues, rate limits, and dropped-events metrics.

Example dedup key:

~~~text
environment | service | rule_family | route_template
            | actor_bucket | window_start
~~~

Do not use raw query strings, raw payloads, or client-declared IPs as trusted keys. Do not merge distinct incidents merely because they hit the same endpoint: bound the window and preserve separation by actor/threat scenario.

## 21. Event contract: enums, schema versions, and field lengths

If every service writes a free-form string `"SQL injection detected"`, the system becomes hard to aggregate, translate, and evaluate in rules. Maintain a machine-readable event contract with:

~~~yaml
event_type: security.injection_signal
schema_version: 1
required:
  - event_id
  - timestamp
  - service
  - environment
  - route_template
  - signal_type
  - rule_id
  - sensor_outcome
  - confidence
allowed_sink_kinds:
  - sql_query
  - nosql_filter
  - os_command
  - html_dom
  - url_navigation
  - xml_parser
  - template_expression
  - llm_tool_boundary
  - unknown
allowed_outcomes:
  - blocked
  - rejected
  - observed
  - allowed
  - unknown
~~~

This is a **YAML contract sketch**, not a JSON Schema or default SIEM configuration. A real schema must define fields, data types, maximum lengths, strict enums, version compatibility, timestamps, and policies for dropping extra fields.

### Prohibit high-cardinality labels

`route_template` must come from **predefined router metadata**, never from `req.originalUrl` if the URL contains IDs/queries. Rule names, sink categories, and outcomes should be **enums/bounded dimensions**. Do not use raw stack traces, session IDs, or input strings as Prometheus labels.

## 22. Node.js: bounded security event emitter with pseudonyms

Suppose a service has a `securityLogger` supporting structured logs, and the principal is already authenticated. You can build a helper that accepts only **trusted metadata**, never payloads:

~~~javascript
import crypto from "node:crypto";

const SINKS = new Set([
  "sql_query", "nosql_filter", "os_command",
  "html_dom", "url_navigation", "xml_parser",
  "template_expression", "llm_tool_boundary", "unknown"
]);
const OUTCOMES = new Set([
  "blocked", "rejected", "observed", "allowed", "unknown"
]);
const CONFIDENCE = new Set(["low", "medium", "high"]);

function pseudonymize(value, key) {
  if (value === undefined || value === null) return null;
  // key is managed by a secret manager, NOT hard-coded.
  return crypto
    .createHmac("sha256", key)
    .update(String(value), "utf8")
    .digest("hex")
    .slice(0, 24);
}

function securitySignal(ctx, signal) {
  if (!SINKS.has(signal.sinkKind) ||
      !OUTCOMES.has(signal.outcome) ||
      !CONFIDENCE.has(signal.confidence) ||
      !/^INJ-[A-Z0-9-]{3,40}$/.test(signal.ruleId)) {
    throw new TypeError("Invalid security event metadata");
  }

  // routeTemplate is determined by the server router, not req.originalUrl.
  if (typeof ctx.routeTemplate !== "string" ||
      ctx.routeTemplate.length > 128) {
    throw new TypeError("Missing trusted route template");
  }

  return Object.freeze({
    event_id: crypto.randomUUID(),
    timestamp: new Date().toISOString(),
    event_type: "security.injection_signal",
    schema_version: 1,
    service: ctx.service,
    environment: ctx.environment,
    route_template: ctx.routeTemplate,
    request_id: ctx.requestId,
    trace_id: ctx.traceId,
    sink_kind: signal.sinkKind,
    rule_id: signal.ruleId,
    signal_type: signal.signalType,
    sensor_outcome: signal.outcome,
    confidence: signal.confidence,
    principal_pseudonym: pseudonymize(ctx.principalId, ctx.hmacKey),
    tenant_pseudonym: pseudonymize(ctx.tenantId, ctx.hmacKey)
  });
}

function recordSecuritySignal(ctx, signal, securityLogger) {
  const event = securitySignal(ctx, signal);
  securityLogger.warn(event);
  return event.event_id;
}
~~~

**Limitations of the example:** this is an **illustrative helper**, not a production-complete library. `ctx.service`, `ctx.environment`, `requestId`, `traceId`, and `signalType` must undergo **type/length/allowlist validation at event ingestion**, or additional validation inside the helper if received from an untrusted layer. `ctx.hmacKey` must be sufficient-entropy bytes from a secret manager; empty/undefined keys must fail at bootstrap. Never use a pseudonym as a security principal to grant permissions, as it is strictly for correlation.

### Calling at a boundary with clear rationale

~~~javascript
// A schema validator detected token count exceeding limits.
recordSecuritySignal({
  service: "customer-api",
  environment: "production",
  routeTemplate: "/api/search",
  principalId: req.auth?.userId,
  tenantId: req.auth?.tenantId,
  requestId: req.id,
  traceId: req.traceId,
  hmacKey: securityHmacKey
}, {
  sinkKind: "unknown",
  ruleId: "INJ-VAL-001",
  signalType: "unexpected_input_shape",
  outcome: "rejected",
  confidence: "low"
}, securityLogger);
~~~

A mistyped value does not equal injection; therefore `confidence: "low"` is appropriate for a single event. Emit events only according to **intentional policy** (e.g., special fields, repeated anomalies, or suspicious structures); do not fire security alerts for every routine validation error.

## 23. SQL injection: signals at the application and database

### What are valuable indicators?

- A code path that normally uses parameter binding suddenly builds **dynamic SQL source** from input.
- SQL syntax errors spike on a route without any clear migration change.
- DB query shape or permission usage shifts abnormally after sort/filter input.
- Query failures/traces correlate with multiple requests carrying input variations.
- Anomalies in **rows returned, error rates, latency, or scan volume** in critical operations.

### Do not log raw SQL containing sensitive data

~~~javascript
try {
  return await db.query(
    "SELECT id FROM invoices " +
    "WHERE tenant_id = $1 AND number = $2",
    [ctx.auth.tenantId, input.invoiceNumber]
  );
} catch (error) {
  const category = classifyDbError(error); // Allowlisted error code.
  metrics.dbErrors.inc({
    service: "billing-api",
    operation: "lookup-invoice",
    category
  });
  // Log category + trace ID, DO NOT log SQL params.
  throw new Error("Database operation failed");
}
~~~

`classifyDbError` and `metrics.dbErrors.inc` are **hypothetical interfaces**. `error.message` data may contain SQL fragments/values/paths; do not pass it verbatim into events or responses. The error classifier must have an `unknown` fallback category and be tested against the driver/version.

**Specifically:** a DB syntax error is a **supporting signal**, not proof of SQLi. A parameterized application can still hit syntax errors from query code or deployments. Conversely, successful SQL injection may generate no syntax errors at all.

## 24. SQLi rule: correlation between parser errors and request context

A detection hypothesis:

~~~text
Sharp increase in DB parser error category in operation "customer-search",
same route/app release, accompanied by WAF/schema signals from one actor,
within a short time window.
~~~

Verification steps:

1. Check whether errors occur for **one actor** or all clients on a new release.
2. Inspect the query builder and prepared statement usage in that operation.
3. Correlate `trace_id`, error category, and WAF rule IDs.
4. Check data-access scope: are tenant/role boundaries affected?
5. Review DB rows/latency/CPU/egress metrics during the corresponding window.
6. If impact signs appear, raise severity and follow the incident process.

**Do not infer from regex:** a `SELECT` string in a learning platform description field can be completely valid. The keyword is only significant when it has an opportunity to **enter SQL grammar** rather than a bound value.

## 25. XSS/HTML injection: monitoring unsafe sinks and CSP

### Signals near the boundary

- Template engine or HTML sanitizer rejects an **HTML fragment** outside the allowlist.
- Client instrumentation detects a legacy path calling `innerHTML` with data meant to be plain text (instrumentation bounded to avoid collecting user data).
- CSP reports a script/resource violation when the policy is properly applied.
- Stored content in a view exhibits unexpected markup structure after a renderer change.
- Repeated requests contain markup-like values targeting fields that should only be enums/IDs.

### CSP violation reports do not equal exploits

CSP reports can originate from browser extensions, blocked third-party scripts, policy misconfigurations, or legitimate client/browser behavior. When deploying CSP reporting:

1. Collect only **appropriate metadata**; do not collect full URLs, referrers, and script samples containing PII by default.
2. Apply endpoint rate/size limits, since reports are also untrusted input.
3. Group by `effective-directive`, policy version, route template, and browser family as needed.
4. Verify behavior on supported browsers; do not rely solely on raw report counts.
5. Never copy `script-sample` into public alerts/chat.

A report can be evidence that an action was **blocked by policy**, but it does not prove the cause was user injection and does not guarantee all XSS is prevented.

## 26. NoSQL, GraphQL, and JSON: detecting data vs query structure differences

An endpoint expecting typed JSON filters might be probed with an out-of-schema object:

~~~json
{
  "filter": {
    "status": {
      "$ne": "approved"
    }
  }
}
~~~

This is a **defensive fixture** for an API where `status` must be a string enum. Not every object with a `$`-prefixed key is an attack: in a valid NoSQL document or DSL, it may simply be text. However, at an API field defined as a **string enum**, an object carrying operators should be rejected.

### Place sensors in the right spot

~~~javascript
const ALLOWED_STATUSES = new Set([
  "draft", "approved", "archived"
]);

function parseStatusFilter(raw) {
  if (typeof raw !== "string" ||
      !ALLOWED_STATUSES.has(raw)) {
    throw new TypeError("Invalid status");
  }
  return raw;
}

// Inside an already-authenticated request handler:
try {
  status = parseStatusFilter(req.body?.filter?.status);
} catch {
  // Normal validation reject; emit security event per policy/correlation.
  return res.status(400).json({ error: "INVALID_FILTER" });
}
~~~

For GraphQL, signals can include **unknown fields**, rejected operations, query complexity/alias limits, unauthorized object/field access, or persisted-operation registry misses. These reflect **query abuse or policy violations**, not all of which are injection. Assign accurate `signal_type` values rather than lumping everything into `nosql_injection`.

### When correlation is needed

A normal client might send an invalid field after an API schema change. If the same account repeatedly tries multiple variants of JSON operators and then calls a sensitive endpoint, review is warranted. Rules should combine **typed-schema rejects + actor repetition + sensitivity**, not just check for the literal string `"$ne"`.

## 27. OS command/argument injection: monitoring policy before process spawn

A process runner can be designed to execute only a fixed binary with bounded argv. When a request tries to choose an executable, flag, or path outside the allowlist, the application can emit:

~~~json
{
  "event_type": "security.injection_signal",
  "service": "media-worker",
  "sink_kind": "os_command",
  "signal_type": "disallowed_executable_or_flag",
  "rule_id": "INJ-OS-003",
  "sensor_outcome": "blocked",
  "confidence": "high",
  "operation": "media-conversion"
}
~~~

This is an illustrative event. The signal has high confidence regarding a **policy violation**; it does not prove the attacker executed a command. If the runner uses `spawn(..., {shell:false})`, **argument injection into the CLI must still be analyzed separately** (a path string starting with `-` may be interpreted as an option by the tool without argument boundaries/semantic controls).

### Useful downstream telemetry

- Process spawn policy rejects by executable/operation class.
- CLI parser/usage errors spiking after requests on related routes.
- Anomalies in process count/duration/CPU/output bytes.
- Out-of-policy network egress from workers.
- Filesystem access denials and sandbox violations.

Do not log **raw argument values or file paths containing customer data**. Do not use stdout/stderr content from a tool processing untrusted data directly as alert text; that output is also an untrusted source.

## 28. LDAP, XPath, template, and expression injections

These injection families have distinct parsers:

| Boundary | Context-specific signals | Primary prevention |
|---|---|---|
| LDAP filter | Rejected filter-structure change, parser error, auth lookup anomaly | Library-appropriate filter parameter/escaping and fixed query structure |
| XPath/XQuery | Invalid query errors or dynamic syntax construction violation | Variables/binding and allowlists |
| Template engine | Raw user template compiled/rejected, expression parse exception | Do not compile user content as templates unless intentional |
| Expression language | Forbidden property/method access, sandbox policy reject | Expression language allowlist and capability restrictions |

For instance, a `customerName` field accidentally concatenated into an XPath expression may cause errors, but looking at error codes alone does not tell whether injection occurred. For reliable detection, **attach telemetry where the query/template is constructed**, where it is known whether input was passed as a **value** or **source syntax**.

### Beware training/code content

A learning platform may contain many examples of `{{ customer.name }}`, `$ne`, `//user`, or SQL statements directly in documentation. Do not run global signature rules on this content and automatically block learners. Endpoints that only store/plain-render documentation need different detection from endpoints that **evaluate template expressions**.

## 29. XML/XXE and external resource signals

At the XML parser boundary, preventive policies typically control DTD/external entity resolution and enforce resource limits. Monitoring can collect:

- Parser policy rejecting `DOCTYPE` or external entities when the endpoint disallows them.
- Entity expansion/size limit errors.
- Outbound fetch attempts from an XML processing service to out-of-policy destinations.
- Filesystem/network access denied inside the parser sandbox.
- Parser CPU/memory/time budget violations.

An XML document containing `DOCTYPE` does not by itself confirm an XXE exploit; some legitimate XML workflows use DTDs. Alert severity depends on the **endpoint contract**, permissions, parser config, and downstream effects.

**Do not put raw outbound URLs in alerts**, as URLs can contain query secrets. If destination identification is needed, use approved network class/domain categories and restricted forensic links.

## 30. Prompt injection: monitoring at the untrusted-content → tool boundary

Prompt injection differs from SQLi in that **natural language** from a user, web page, file, email, search result, or tool output can attempt to manipulate a model into ignoring trusted instructions, retrieving private information, or misusing tools. Linguistic signals do not form a deterministic grammar like a SQL parser.

### Meaningful signals

1. Untrusted document/tool output contains requests to **change roles/permissions** or send data to unauthorized destinations.
2. Tool gateway records a **proposed action** outside user authorization or agent task scope.
3. An LLM with tool access attempts to retrieve resources from another tenant/project without capability.
4. Output is passed to another executor (shell/SQL/HTTP), and policy blocks the unapproved operation.
5. Event sequence: model ingests untrusted text → proposes anomalous tool action → tool-denied event.

### Where to fire alerts

The **tool/action authorization boundary** typically provides more verifiable signals than a standalone **prompt classifier**:

~~~json
{
  "event_type": "security.injection_signal",
  "service": "assistant-tool-gateway",
  "sink_kind": "llm_tool_boundary",
  "signal_type": "tool_action_outside_authorized_scope",
  "rule_id": "INJ-LLM-006",
  "sensor_outcome": "blocked",
  "confidence": "high",
  "tool_category": "document_export",
  "tenant_scope": "mismatch"
}
~~~

This event proves **policy blocked an unauthorized action**; it does not prove an untrusted document was the cause. Check traces/provenance alongside permissions and data policies to determine whether prompt injection occurred or simply a model/tool workflow error.

### Do not log full prompts, conversations, or documents

Prompt/tool contexts can contain PII, secrets, code, or customer documents. Prefer logging `document_origin_type`, `tool_category`, `policy_id`, `decision`, `principal/tenant pseudonym`, and `trace_id` with bounded retention. If content review is needed for forensics, use an access-controlled process rather than pasting raw prompts into SOC chat.

### Note on false positives

A document teaching about prompt injection may contain suspicious directive sentences **as quotes**. Keyword-based detectors cannot reliably distinguish source/full semantics. Never auto-lock accounts solely based on a prompt classifier score; combine tool-authority decisions and risk-appropriate human review.

## 31. SQL/SIEM detection query by actor, route, and window

Assume normalized events are stored in a table `security_injection_events`:

~~~sql
CREATE TABLE security_injection_events (
    event_id TEXT PRIMARY KEY,
    observed_at TIMESTAMPTZ NOT NULL,
    environment TEXT NOT NULL,
    service TEXT NOT NULL,
    route_template TEXT NOT NULL,
    actor_bucket TEXT NOT NULL,
    request_id TEXT NOT NULL,
    rule_family TEXT NOT NULL,
    signal_type TEXT NOT NULL,
    sensor_outcome TEXT NOT NULL
);
~~~

This table **illustrates an event store data model**, not a recommendation to use a relational DB as a production SIEM if throughput/retention do not fit. `actor_bucket` is a pseudonymous correlation dimension processed at ingestion, not a raw user ID.

A query detecting multiple distinct flagged requests within 5 minutes:

~~~sql
SELECT
    service,
    route_template,
    actor_bucket,
    COUNT(DISTINCT request_id) AS distinct_requests
FROM security_injection_events
WHERE observed_at >= NOW() - INTERVAL '5 minutes'
  AND environment = 'production'
  AND rule_family IN ('sql', 'nosql', 'command', 'template')
GROUP BY service, route_template, actor_bucket
HAVING COUNT(DISTINCT request_id) >= 20;
~~~

**Meaning:**

- Counts **distinct request IDs**, preventing one request with multiple sensor events from being counted multiple times.
- Groups by route template and actor, avoiding mixing endpoints/users.
- The 20/5-minute threshold is an **example**; tune with baselines and real traffic.
- Does not conclude compromise; output is only **candidates** for enrichment/triage.

### Key limitations

If many requests lack a trusted `request_id`, `COUNT(DISTINCT request_id)` may undercount. Define a collector-generated fallback ID; never silently treat `null` as a single request. If multiple services use non-globally-unique request IDs, key by producer/trace scope as well. If events arrive late, use **event time + allowed lateness** or an explicit ingestion-time policy and test window behavior.

## 32. Using Prometheus metrics for detection rates, not payload storage

Example application incrementing a **counter**:

~~~text
security_injection_signals_total{
  service="customer-api",
  route_template="/api/search",
  signal_type="unexpected_input_shape",
  outcome="rejected",
  environment="production"
} 238
~~~

In Prometheus, **counters must never record payloads, user IDs, trace IDs, or raw URLs in labels**. Each new dimension multiplies series count by cardinality; if routes carry raw IDs, memory/storage can grow uncontrollably.

### PromQL alert candidate

~~~promql
sum by (service, route_template) (
  increase(
    security_injection_signals_total{
      environment="production",
      signal_type="query_parser_error_correlated"
    }[5m]
  )
) >= 20
~~~

This rule detects an increase of 20 signals in a 5-minute window per service/route. **It does not group by actor** because actor pseudonyms should not become unbounded metric labels; use the event store/SIEM for actor-level correlation.

### Using a minimum volume guard for ratios

~~~promql
(
  sum by (service, route_template) (
    increase(security_injection_signals_total{
      environment="production",
      signal_type="unexpected_input_shape"
    }[5m])
  )
  /
  clamp_min(
    sum by (service, route_template) (
      increase(http_requests_total{
        environment="production"
      }[5m])
    ),
    1
  )
) > 0.1
and
sum by (service, route_template) (
  increase(http_requests_total{
    environment="production"
  }[5m])
) >= 100
~~~

This is an **example PromQL query** assuming metric names and labels as described. The 10% ratio and 100-request floor are illustrative. Verify that labels on both metrics **truly share scope and cardinality**; if the rule counts only a request subset (such as POST), the denominator must match that subset. Watch out for **counter resets, scrape gaps, stale series**, and low-volume traffic.

## 33. Declarative alert rule (vendor-neutral)

Not all SIEMs use identical YAML. A logical configuration can be expressed as:

~~~yaml
id: INJ-AGG-001
description: Repeated injection-related signals by actor and route
enabled: true
source_event_type: security.injection_signal
filters:
  environment: production
  signal_type:
    - query_parser_error_correlated
    - disallowed_executable_or_flag
window:
  length_minutes: 5
  time_basis: observed_at
  allowed_lateness_seconds: 60
group_by:
  - service
  - route_template
  - actor_bucket
count:
  distinct_field: request_id
  minimum: 10
actions:
  notify: analyst_queue
  dedup_minutes: 15
  include_raw_payload: false
~~~

**This is pseudoconfig, not Sigma, Elasticsearch, Splunk, or Alertmanager syntax.** When implementing, translate it into the provider's rule language and test real semantics (window closures, missing fields, duplicate events, late-arriving data).

### Rules need governance metadata

- Owner/team, runbook link, environment, asset scope.
- Rule ID/version, start date, reviewer, threshold rationale.
- Positive/negative test cases, expected alert volume.
- Expected data sources and source health checks.
- Suppression policy and override conditions.
- Rollback procedure if the rule causes floods or false blocks.

Never deploy a detection rule without an assigned triage owner; unowned alerts quickly become noise.

## 34. Streaming aggregation example: clear rule semantics

If implementing a small detector yourself, separate **event → alert candidate** and **candidate → notification**. An example algorithm in Python:

~~~python
from collections import defaultdict
from datetime import datetime, timezone, timedelta

WINDOW = timedelta(minutes=5)
MIN_DISTINCT = 5  # Illustrative threshold only.


def detect_recent_burst(events, now=None):
    """
    events: list of trusted normalized dicts.
    This example is batch evaluation for educational use;
    not a complete streaming window processor.
    """
    now = now or datetime.now(timezone.utc)
    groups = defaultdict(set)

    for event in events:
        if event.get("event_type") != "security.injection_signal":
            continue
        if event.get("environment") != "production":
            continue

        observed_at = event.get("observed_at")
        if not isinstance(observed_at, datetime):
            continue
        if observed_at.tzinfo is None:
            continue
        if not now - WINDOW <= observed_at <= now:
            continue

        request_id = event.get("request_id")
        actor = event.get("actor_bucket")
        route = event.get("route_template")
        service = event.get("service")
        if not all(isinstance(x, str) and x for x in (
            request_id, actor, route, service
        )):
            continue

        key = (service, route, actor)
        groups[key].add(request_id)

    return [
        {
            "service": service,
            "route_template": route,
            "actor_bucket": actor,
            "distinct_request_count": len(requests)
        }
        for (service, route, actor), requests in groups.items()
        if len(requests) >= MIN_DISTINCT
    ]
~~~

This snippet intentionally **does not store payloads**, counts unique request IDs, and outputs only alert candidates. It does not distinguish rule families/severity; production needs filtering by trust boundaries, source health, privacy, memory bounds, and event lateness. A real streaming implementation may use bounded queues/window state, ensuring cleanup and memory caps.

### What a production stream processor adds

1. **Event ID idempotency:** no double-counting after retries.
2. **Clock skew/late events:** explicit event time, ingestion time, and watermarks.
3. **Bounded memory:** state TTL, max actors/groups, cardinality quotas.
4. **Ordering:** handling out-of-order events within the window.
5. **Horizontal scaling:** actor group partitioning and consistent checkpoints.
6. **Alert dedup:** not re-sending notifications on every batch evaluation.
7. **Backpressure/failure modes:** measuring dropped events, retry queues.
8. **Data privacy:** storing pseudonyms and rule metadata, not raw bodies.

A custom detector lacking these controls can itself become a source of **DoS and false alerts** when anomalous traffic spikes.

## 35. Suppression strategy: reducing noise without hiding incidents

Valid suppression examples:

- A new rule running in **shadow mode** generating thousands of notifications from verified test traffic.
- An authorized QA scanner during a declared time window and environment.
- A buggy release spiking schema rejects across all clients without evidence of injection.

However, suppression must have:

1. **A clear owner and rationale.**
2. **An expiration/TTL**, never disabled indefinitely.
3. **Narrow scope** by environment, source/route, rule, and principal group where appropriate.
4. **Auditing** of who enabled/disabled it and which events are still recorded.
5. **Escalation override** if high-impact signals such as privilege abuse/egress appear.
6. **Post-expiration review** and noise-reduction measurement.

Do not configure “ignore all SQL-like payloads” for a technical documentation app and thereby silence alerts from the DB query builder. Instead, tune the **WAF keyword heuristic on the documentation storage endpoint**, while keeping **application/DB boundary rules** with strong evidence active.

## 36. Alert notification: actionable without leaking payloads

A notification does not need to include the raw request body, SQL statement, or prompt. Sample:

~~~text
[P2][Potential injection probing]
Service: billing-api / production
Route: POST /api/invoices/search
Rule: INJ-AGG-001 v3 | confidence: medium
Window: 5 minutes | distinct requests: 27
Outcome: 25 rejected; 2 observed
Context: one pseudonymous principal, one tenant
Related signals: schema reject + DB parser category
Owner: Application Security / Billing on-call
Next step: Open triage runbook and correlated trace dashboard
Evidence: https://security.example.test/alerts/ALERT-ID
~~~

The link is an example; a production URL requires **access control** and must not embed bearer tokens in the query string. Notification content can add **impact indicators**, triage state, and urgency if evidence supports it.

### What not to put directly into notifications

- Raw HTTP bodies, cookies, API keys, or Authorization headers.
- Full database queries/parameters, customer addresses, file contents.
- Raw LLM prompts/documents or tool results containing secrets.
- Unbounded stack traces/response error bodies.
- Raw user input as the title or unescaped Markdown/HTML fragments.

Chat/email/paging channels are also an **output sink**; use appropriate serializers and access policies to prevent secondary log/Markdown/HTML injection.

## 37. Severity matrix and escalation model

A **reference** model, not an SLA commitment:

| Level | Characteristics | Suggested handling path |
|---|---|---|
| Informational | Isolated heuristic, typically benign, no impact | Dashboard/trends, do not page |
| Low | Repeated validation/WAF signals on low-sensitivity route | Scheduled analyst queue |
| Medium | Focused on sensitive asset or meaningful correlation | Security owner review |
| High | Execution boundary guard triggered, downstream anomaly or clear risk impact | Early on-call investigation |
| Critical | Evidence of successful exploit, unauthorized data access, command execution, or exfiltration | Immediate incident response per policy |

This is an **example framework**. High/Critical definitions must follow organizational policy, not raw match counts alone. A “Critical: SQLi succeeded” notification requires **confirmed evidence**, never auto-escalated merely from 100 WAF signatures.

### Prominent escalation conditions

- Input linked to **unauthorized data access** or privilege changes.
- Query/command executing outside approved structure.
- Out-of-policy egress destination or abnormal data volume.
- Privileged endpoint/credential affected.
- Detection rules/protections disabled or regressed post-deploy.
- Multi-tenant impact or service disruption.

If evidence is still weak but the asset is extremely sensitive, raise **investigation priority** while keeping `confidence=low/medium` and avoiding premature exploitation claims.

## 38. Analyst triage runbook

A useful alert requires a runbook. Recommended workflow:

1. **Verify the event:** rule, source health, schema, timestamp, environment, route, and confidence; is it authorized testing or post-deploy traffic?
2. **Build a timeline:** request IDs/traces, edge WAF action, app validation outcome, correlated DB/worker/egress events.
3. **Identify trust boundaries:** could the input genuinely become SQL/OS/HTML/LLM tool instructions, or is it just valid text?
4. **Scope the actor:** single principal/session/tenant, network bucket, or multiple sources; do not trust raw forwarded IPs.
5. **Assess impact:** any abnormal data read/write, access denials, permission changes, process spawns, egress, or CPU/memory spikes?
6. **Check source/release:** does the query builder use parameterization? Does the renderer use `innerHTML`? Did a recent deploy alter parsers/policies?
7. **Classify:** benign, false positive, suspicious attempt blocked, possible vulnerability, confirmed exploitation, or insufficient evidence.
8. **Take appropriate action:** tune rules, escalate, apply authorized containment, file engineering issues, and track remediation.
9. **Document evidence and limitations:** event IDs, authorized trace links, time range, hypothesis, confidence, verifier.
10. **Close the feedback loop:** update rule tuning, threat models, and regression tests.

### Do not replay unknown payloads in production

Resending suspicious requests can repeat side effects or cause overload. If reproduction is needed, use an **isolated environment and synthetic test data** with proper authorization, and never copy raw secrets from logs into tickets. When evidence is insufficient, keep the label `unconfirmed`.

## 39. Containment and risk reduction on strong indicators

Depending on operational authority and change management processes, measures may include:

- Tightening rate limits/cost budgets on the targeted endpoint.
- Temporarily disabling a **specific feature** with a risky query builder, rather than shutting down the entire system unnecessarily.
- Blocking a verified API key/session with explicit scope and TTL.
- Rolling back a release that introduced a validation/sanitizer bypass.
- Disabling an abused tool capability or egress path in AI/workers.
- Switching parsers to safe mode/config with external entities disabled per contract.
- Reviewing credential exposure/rotation if secret leakage is evidenced.

**An alert does not grant automatic authority to lock accounts.** Disruptive or customer-impacting actions require policy, approver, audit logs, TTL, and rollback. Very high-risk scenarios may have pre-approved auto-containment runbooks, but they must rely on high-trust evidence, not keyword regexes.

### Do not reduce coverage during mitigation

If enabling a new WAF rule, keep application/DB telemetry active to detect bypasses. If temporarily suppressing false positives, ensure critical signals like unauthorized tool execution or data exfiltration **still trigger alerts**.

## 40. Engineering remediation and regression tests

After triage, remediation must target the **trust boundary**, not just “add words to a WAF blacklist”:

| Risk | Root fix | Post-fix telemetry |
|---|---|---|
| SQLi | Prepared queries, dynamic identifier allowlists | Guard rejects/DB error trends, query tests |
| NoSQL operator | Typed DTOs + server-owned filters | Filter validation category |
| OS injection | Fixed executable, argv, option and path policy | Command guard rejects |
| SSTI | Do not compile user text as templates | Template compile source policy |
| XSS | Text sinks, contextual encoding, rich HTML sanitizer | CSP/sanitizer/DOM instrumentation |
| XXE | Disable external entities/DTD per contract, resource limits | XML parser rejects/egress controls |
| Prompt injection tool abuse | Tool authorization, provenance, sandbox, scoped capabilities | Tool action denies/approved actions |

Every fix should include:

1. **Unit tests** proving input remains a value and cannot alter query/HTML/command structure.
2. **Integration tests** ensuring unauthorized side effects do not occur.
3. **Security event tests** verifying accurate signals/alerts without leaking payloads.
4. **Canary/staging** to catch compatibility and false-positive impacts.
5. **Post-deployment baseline monitoring**.

Simply turning off logging to “stop the alarms” removes visibility without necessarily reducing real risk.

## 41. Health monitoring for the detection pipeline itself

A detector sending zero alerts could mean:

- Traffic genuinely has no attempts.
- Events were dropped due to collector failure, full queues, or schema mismatch.
- Rules were disabled or filters misconfigured.
- Indices/time partitions stopped receiving data.
- Pager/webhook notifications failed authentication.
- Timestamp skew placed events outside the detection window.
- On-call channels lack responders or notifications were overly muted.

**Zero alerts is not proof of a healthy pipeline.** Monitor the monitoring system itself:

| Health metric | Meaning |
|---|---|
| `security_events_received_total` | How many events the collector receives |
| `security_events_valid_total` | How many events pass schema validation |
| `security_events_rejected_total` | Events rejected for schema/size |
| `security_events_dropped_total` | Backpressure/quota drops |
| `security_event_ingest_delay_seconds` | Latency from producer to collector |
| `security_rule_evaluations_total` | Whether rules are executing |
| `security_rule_evaluation_errors_total` | Rule parser/execution failures |
| `security_alert_candidates_total` | How many alert candidates are generated |
| `security_notifications_attempted_total` | Notification delivery attempts |
| `security_notifications_failed_total` | Failed deliveries |
| `security_notifications_delivered_total` | Deliveries confirmed by provider semantics |
| `security_suppression_active` | Active suppressions and their scopes |

`delivered` metrics do not prove a human **read or acted on** the alert. Track ticket state/acknowledgement metrics separately where available.

### Canary/heartbeat

A periodic canary event can travel from test producer → ingestion → rule → notification **in a dedicated environment/namespace** to prove the pipeline works. Avoid letting canaries create real incidents or pollute production metrics; use authorized canary accounts/services known to on-call responders.

## 42. Measuring detection quality: precision, recall, and latency

Rules cannot be evaluated solely by “how many alerts fired”. Gather events with **ground truth** or trusted review labels.

| Metric | Interpretation | Notes |
|---|---|---|
| **Precision** | True alerts / total evaluated alerts | Define “true”: attempt vs exploitation |
| **Recall** | Detected attempts/incidents / total known attempts/incidents | Not all real-world attacks are observed |
| **False-positive rate** | Benign events flagged / total evaluated benign events | Differs from false-alert rate in analyst queue |
| **Missed detection** | Cases missed in tests/retrospectives | Cannot be inferred from zero alerts alone |
| **Time to detect** | From event timestamp to rule detection | Must specify start reference |
| **Time to notify** | From detection to notification delivery | Does not equal analyst acknowledgement |
| **Time to triage** | From notification to initial classification | Measures operational capacity |
| **Time to contain** | From confirmed incident to containment | May follow multiple verification steps |
| **Alert volume** | Alerts per time unit | By team/priority and baseline |
| **Coverage** | How many critical sinks have relevant sensors/tests | Requires sink inventory check |

### Precision calculation example

If an analyst reviews 100 alerts in a week and confirms **30 alerts were valid suspicious attempts**, precision on **that reviewed alert set and definition** is 30%. You cannot claim 30% recall from this calculation: recall requires knowing **how many attempts occurred undetected**.

Ground truth can come from security regression suites, authorized simulations, incident confirmations, investigation labels, or controlled replays. Watch for bias: reviewing only high-severity alerts does not represent all alerts.

## 43. Node.js unit tests: events contain no raw payloads

Assume `securitySignal` from section 22 is exported. Test with `node:test`:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

const HMAC_KEY = Buffer.from(
  "test-only-secret-key-do-not-use-in-production",
  "utf8"
);

function validCtx() {
  return {
    service: "billing-api",
    environment: "test",
    routeTemplate: "/api/invoices/search",
    requestId: "req-test-1",
    traceId: "trace-test-1",
    principalId: "test-user-42",
    tenantId: "test-tenant-7",
    hmacKey: HMAC_KEY
  };
}

function validSignal() {
  return {
    sinkKind: "sql_query",
    ruleId: "INJ-SQL-014",
    signalType: "query_parser_error_correlated",
    outcome: "observed",
    confidence: "medium"
  };
}

test("event has bounded categories and pseudonymous IDs", () => {
  const event = securitySignal(validCtx(), validSignal());

  assert.equal(event.event_type, "security.injection_signal");
  assert.equal(event.rule_id, "INJ-SQL-014");
  assert.equal(event.sensor_outcome, "observed");
  assert.match(event.event_id, /^[a-f0-9-]{36}$/i);
  assert.equal(event.route_template, "/api/invoices/search");
  assert.notEqual(event.principal_pseudonym, "test-user-42");
  assert.notEqual(event.tenant_pseudonym, "test-tenant-7");
  assert.equal(Object.isFrozen(event), true);
});

test("invalid sink/outcome/rule cannot be logged as valid metadata", () => {
  const badSignals = [
    { ...validSignal(), sinkKind: "arbitrary" },
    { ...validSignal(), outcome: "compromised" },
    { ...validSignal(), confidence: "certain" },
    { ...validSignal(), ruleId: "../path" }
  ];
  for (const signal of badSignals) {
    assert.throws(() => securitySignal(validCtx(), signal));
  }
});

test("raw field content is not part of output event schema", () => {
  const signal = validSignal();
  signal.payload = "do-not-store-this-secret";
  const event = securitySignal(validCtx(), signal);
  const serialized = JSON.stringify(event);
  assert.equal(serialized.includes("do-not-store-this-secret"), false);
  assert.equal(Object.hasOwn(event, "payload"), false);
});
~~~

The last test **only** proves this helper does not copy `signal.payload` into the event; it does not guarantee the entire ingestion pipeline lacks another branch logging raw bodies. Audit middleware/WAF logs and test under load with test request fixtures.

### Adding production validation

Fields coming from `ctx` or `signal` also need maximum length/type/enum checks; the example helper does not fully validate `signalType`, `requestId`, `traceId`, `service`, and `environment`. When copying into real code, complete schema validation and **never allow callers to pass payloads via an unbounded metadata field**.

## 44. Python unit tests: aggregation and request deduplication

For `detect_recent_burst` in section 34, a test using fixed timestamps to avoid real-time dependency:

~~~python
import unittest
from datetime import datetime, timezone, timedelta


def make_event(now, request_id, actor="actor-A"):
    return {
        "event_type": "security.injection_signal",
        "environment": "production",
        "observed_at": now,
        "request_id": request_id,
        "actor_bucket": actor,
        "route_template": "/api/search",
        "service": "customer-api",
    }


class DetectorTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 30, tzinfo=timezone.utc)

    def test_burst_counts_distinct_requests(self):
        events = [
            make_event(self.now, "r1"),
            make_event(self.now, "r1"),  # Duplicate sensor event.
            make_event(self.now, "r2"),
            make_event(self.now, "r3"),
            make_event(self.now, "r4"),
            make_event(self.now, "r5"),
        ]
        result = detect_recent_burst(events, self.now)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["distinct_request_count"], 5)

    def test_separate_actors_do_not_combine(self):
        events = [
            make_event(self.now, f"a{i}", "actor-A")
            for i in range(3)
        ] + [
            make_event(self.now, f"b{i}", "actor-B")
            for i in range(3)
        ]
        self.assertEqual(detect_recent_burst(events, self.now), [])

    def test_events_outside_window_are_not_counted(self):
        old = self.now - timedelta(minutes=10)
        events = [
            make_event(old, f"r{i}") for i in range(5)
        ]
        self.assertEqual(detect_recent_burst(events, self.now), [])

    def test_non_production_events_are_ignored(self):
        events = [make_event(self.now, f"r{i}") for i in range(5)]
        for event in events:
            event["environment"] = "test"
        self.assertEqual(detect_recent_burst(events, self.now), [])


if __name__ == "__main__":
    unittest.main()
~~~

**Test limitations:** the example algorithm counts **unique request IDs in a single batch**. Production must test event ID retries, allowed lateness, window boundaries, TTL, memory bounds, alert suppression, and behavior when actor IDs are missing. Never treat a batch test as proof that a streaming detector can run unboundedly.

## 45. Rule correctness: properties to test

Beyond a few fixed fixtures, verify **invariants**:

1. **Dedup invariance:** adding a duplicate `event_id` does not increase distinct request count.
2. **Permutation invariance:** permuting event arrival order does not alter closed-window results.
3. **Privacy invariance:** notifications contain no raw payloads, emails, cookies, or access tokens.
4. **Conditional window monotonicity:** adding a valid request to the same window does not decrease the count; note that suppression only affects notifications, not counts.
5. **Actor isolation:** one tenant/principal is never merged into another actor's alert when keyed properly.
6. **Route isolation:** events on unrelated endpoints do not add toward a route's threshold.
7. **Outcome semantics:** `blocked` differs from `observed`; never turn `observed` into `compromised`.
8. **Fail closed on invalid event schema:** reject/quarantine bad events while still measuring dropped/rejected counts.
9. **Backpressure:** when event volume surges, the system enforces resource quotas and reports pipeline unhealthy rather than silently crashing.
10. **Version stability:** rule v2 coexists/replays sensibly with event schema v1/v2 under compatibility policy.

### Conceptual property-based test example

~~~text
Given: N normalized events with distinct request IDs
When: duplicate any event K times
Then: distinct_request_count stays N
And: notification dedup still sends <= one notification
     for the same alert key/window, unless severity escalates.
~~~

Verify these invariants on the real rule engine/SIEM, not only in a mock helper. For out-of-order delivery, specify when windows close so test outcomes remain deterministic.

## 46. Integration testing from trust boundary to alert

A unit test for `securitySignal` does not prove a real request hitting the application generates an event received by the SIEM. An end-to-end test should traverse:

~~~mermaid
flowchart LR
    A["Test request"] --> B["WAF/gateway"]
    B --> C["App schema/guard"]
    C --> D["Event collector"]
    D --> E["Rule engine"]
    E --> F["Alert store"]
    F --> G["Test notification sink"]
    G --> H["Assertions: no secrets, correlation, timing"]
~~~

### Recommended test sequence

1. Prepare a **test environment**, sample accounts, tenant scope, and a rule with a small test-specific threshold.
2. Send a valid request with allowed special characters and confirm **no high-risk alert is generated**.
3. Send a request violating the **schema contract** and confirm the application rejects it before DB/worker side effects.
4. Verify the event has accurate `route_template`, `rule_id`, `request_id`, outcome, and confidence.
5. Verify SIEM ingestion records the schema-compliant event without raw bodies or credentials.
6. Send **N distinct test requests** within the window to cross the threshold.
7. Verify one alert candidate is created and the notification reaches the **test sink**, not real on-call.
8. Repeat event/request IDs to verify deduplication.
9. Generate an out-of-window event to verify time filtering.
10. Verify suppression TTL and re-escalation per policy.
11. Temporarily disconnect the test notification receiver and verify retry/failure metrics.
12. Close the test with cleanup, config restoration, and auditable test result storage.

You do not need destructive payloads or real exploitation to test a **schema rejection** rule. For actual bypass/exploitation testing, obtain proper authorization and use an isolated environment per organizational security testing policy.

### Separating detection testing from prevention testing

A blocked request that triggers an alert shows **prevention + monitoring** worked together in that case. It **does not prove** all variants are blocked. Proving SQL parameterization, XSS output encoding, and OS argv safety requires unit/integration tests on the respective code paths alongside alert pipeline tests.

## 47. Authorized simulated traffic and false-positive test corpus

Maintain a test corpus of **positive and negative examples** by context:

| Test class | Content | Expected outcome |
|---|---|---|
| Negative text | Name `O'Neil` in a form | Does not fire high-risk injection alert |
| Negative documentation | SQL/HTML snippets in a lesson | Does not equate code snippets with exploits |
| Negative search | Searching for brackets/`<` | Accurate results, no parser change |
| Negative Markdown | Article quoting template `{{...}}` | Not flagged as high-confidence SSTI |
| Positive schema | JSON operator object into string enum field | Schema reject with proper telemetry |
| Positive command policy | Non-allowlisted tool flag in test runner | Process policy reject |
| Positive URL policy | Unsafe scheme in profile URL | URL validator reject |
| Positive rich HTML policy | Disallowed element in rich HTML | Sanitizer rejects/strips per contract |
| Positive XML policy | External entity request rejected by policy in fixture | Proper event, no out-of-policy egress |
| Positive LLM tool policy | Out-of-tenant-scope tool action in mock | Tool gateway deny + event, no side effect |
| Positive aggregator | N distinct events same actor/route | Generates exactly 1 alert candidate per rule |
| Negative aggregator | Events from different actors/routes | Not erroneously combined |

Not every positive **policy reject** is a real attack attempt. In the test corpus, “positive” means **the rule/sensor must detect this signal**, while ground-truth classification requires additional context.

### The false-positive corpus is also a regression suite

When security tunes WAF/rules, normal examples such as names with apostrophes and code snippets must continue working. If a new rule breaks UX on a learning platform or docs editor, improve context-awareness rather than banning all special characters at ingress.

## 48. Threat modeling to determine detection coverage

Inventory:

~~~text
Source: API search term
  -> typed validator
  -> SQL bound parameter
  -> tenant-scoped result
  -> JSON response
  -> DOM text
~~~

If the application has another path:

~~~text
Source: report template name
  -> database
  -> scheduled worker
  -> dynamic template compile
  -> HTML email
~~~

then this second path has a **template execution boundary** requiring prevention and telemetry, even if invoked less frequently.

### Building a coverage map

| Sensitive sink | Prevention control | Monitoring source | Alert/runbook owner |
|---|---|---|---|
| DB query builders | Bound parameters, ID allowlists | Guard rejects, DB errors/cost | Data platform + AppSec |
| CLI worker | Fixed argv, sandbox, file authz | Process policy denies, egress | Infrastructure security |
| Rich HTML renderer | Sanitizer, safe DOM | Sanitizer rejects, CSP reports | Frontend security |
| XML import | External entities disabled/resource caps | Parser rejects, sandbox/egress | Integration owner |
| LLM tool executor | Tool authz/scope, human confirmation | Tool policy denies | AI platform + Security |
| Export API | Tenant authz, pagination/quotas | Authz denials, unusual rows/bytes | Product backend |

Coverage is not merely “do we have a WAF?”. An endpoint on a private network or a background worker may bypass the WAF while still being a critical **trust boundary**.

## 49. Injection attempt alert testing matrix

Assume the system has structured events, correlation, deduplication, an analyst queue, and documented sensors. Every expectation must be verified against the **specific contract and environment**, without treating thresholds here as universal standards.

| ID | Scenario | Expectation |
|---|---|---|
| IA-01 | Normal HTTP request | Does not create an injection alert |
| IA-02 | Name with apostrophe in text field | Not flagged as SQLi by default |
| IA-03 | Document storing `SELECT` example | Not treated as an exploit |
| IA-04 | Document containing literal `<script>` | Not treated as XSS execution |
| IA-05 | Single WAF match | Low-confidence signal, does not declare compromise |
| IA-06 | WAF blocks before app | Outcome `blocked`, no DB trace required |
| IA-07 | App schema rejects | Outcome `rejected`, no DB side effect |
| IA-08 | Query builder guard rejects | Event indicates sink/operation and rule, no raw query |
| IA-09 | Single SQL parser error | Requires triage, not auto high severity |
| IA-10 | WAF + correlated DB error | Priority increases based on context |
| IA-11 | SQL bound value with special chars | Does not alter query grammar |
| IA-12 | SQLi concern but DB uses bind parameters | Telemetry records exact boundary without speculation |
| IA-13 | JSON operator object into string enum | Validator rejects, appropriate policy event |
| IA-14 | Valid JSON object per business schema | Not flagged as NoSQLi due to text chars |
| IA-15 | GraphQL unknown field | Separate validation event, not injection by default |
| IA-16 | GraphQL alias/cost exceeds budget | Query abuse signal, not labeled SQLi |
| IA-17 | OS command flag denied | Guard event, no process spawn |
| IA-18 | CLI nonzero exit on valid input | Reliability triage before concluding injection |
| IA-19 | Shell unused on fixed code path | Prevention tests guarantee, monitoring catches regression |
| IA-20 | LDAP filter error | Logs parser category, no raw directory data |
| IA-21 | XPath expression error | Review dynamic expression source |
| IA-22 | Template compiled from user content | Policy reject + review if route disallows it |
| IA-23 | Lesson containing literal `{{name}}` | Not flagged high-confidence SSTI |
| IA-24 | XML DTD policy reject | Event at XML parser boundary |
| IA-25 | XML parser makes out-of-policy outbound fetch | Correlated egress anomaly |
| IA-26 | XSS-like markup in plain text field | Safe rendering; signal per endpoint policy |
| IA-27 | Rich HTML sanitizer strips handler | Event with bounded category, no raw HTML |
| IA-28 | CSP violation from browser extension | False-positive review |
| IA-29 | CSP violation from unsafe inline script | Browser evidence, check root cause |
| IA-30 | Stored content → unsafe DOM sink | Caught by DOM/renderer regression test |
| IA-31 | CRLF in header filename | Header serializer rejects, metadata event |
| IA-32 | Path traversal string into file-ID endpoint | Schema rejects and no filesystem access |
| IA-33 | Prompt classifier match in quoted doc | Low confidence, no auto account lock |
| IA-34 | LLM proposes out-of-tenant-scope tool | Tool policy deny + event |
| IA-35 | LLM tool deny not caused by untrusted doc | Do not assert prompt injection |
| IA-36 | Raw prompt contains PII | Never put payload into SIEM |
| IA-37 | Raw password/token in request | Never copy secret into event |
| IA-38 | Payload contains newlines | Structured log remains a single event |
| IA-39 | Payload contains HTML-looking string | SOC UI uses safe text sink |
| IA-40 | Spoofed `X-Forwarded-For` header | Only trusted proxy chain is valid |
| IA-41 | Single request emits three sensor events | Distinct request count = 1 |
| IA-42 | Event bus sends duplicate event ID | No double counting |
| IA-43 | 20 distinct requests same actor/route in 5m | Rule candidate per configured threshold |
| IA-44 | 10 requests actor A, 10 actor B | Not merged to 20 if rule groups by actor |
| IA-45 | Same actor on two different routes | Not merged if grouped by route |
| IA-46 | Event outside window | Not counted in window |
| IA-47 | Late event within allowed lateness | Rule handles watermark policy properly |
| IA-48 | Event missing request ID | Reject/quarantine or explicit fallback, never silently add |
| IA-49 | Oversized client request ID | Reject/replace with server ID |
| IA-50 | Raw URL has customer query | Metrics use route template, not raw path/query |
| IA-51 | Fingerprint from low-entropy payload | Privacy review, do not treat hash as anonymous |
| IA-52 | Tenant-specific burst | Attach accurate tenant pseudonym, no PII leak |
| IA-53 | New release causes schema errors on all clients | Classify as quality issue / false-positive context |
| IA-54 | Authorized scanner test | Audited TTL suppression |
| IA-55 | Suppression active but high-risk egress anomaly | Override escalation per policy |
| IA-56 | Endpoint has 1 error / 2 requests | Minimum-volume guard prevents ratio-only alert |
| IA-57 | Low-and-slow request attempts | Longer window / behavioral baseline per policy |
| IA-58 | Prompt tool denied from privileged workflow | Alert owner and permissions verified |
| IA-59 | Collector stops receiving events | Health monitoring detects it |
| IA-60 | SIEM rule crashes | Evaluation failure metric + alert |
| IA-61 | Notification webhook token expires | Delivery failure + retry + health alert |
| IA-62 | Alert acknowledged but not triaged | Track ack/triage state |
| IA-63 | Alert contains raw body in chat message | Privacy test fails |
| IA-64 | Alert link lacks authz | Security defect in monitoring UI |
| IA-65 | Canary test traverses full pipeline | Event→rule→test notification PASS |
| IA-66 | Canary alert missing | Pipeline health incident, do not infer zero attacks |
| IA-67 | New WAF rule increases false positives | Detection tuning with regression tests |
| IA-68 | DB result volume spikes after anomalous request | Correlation and impact triage |
| IA-69 | Confirmed unauthorized data access | Escalate incident per policy |
| IA-70 | SQLi fix deployed | Regression test + signal/error baseline |
| IA-71 | XSS fix deployed | Re-verify DOM/E2E + CSP trend |
| IA-72 | Rule config threshold changed | Audit version/owner and canary test |
| IA-73 | Alert has multiple interpretations | Keep clear confidence/evidence, no baseless claims |
| IA-74 | Privacy retention expires | SIEM data handled per policy |
| IA-75 | System overloaded by high-cardinality events | Backpressure + dropped metrics, bounded labels |

### Significance of the matrix

These scenarios cover **prevention outcome, detection confidence, event correctness, privacy, correlation, response, and telemetry health**. Do not test only “does an alert fire?”—also test **no false alerts**, actor isolation, access control, and actual outcomes at the sink.

## 50. Code review and operational checklist for Injection attempt alert

### A. Threat model and data sources

1. Have all **critical injection sinks** in the system been inventoried?
2. Does each sink have a prevention control, sensor, and owner?
3. How can WAF/API/app/DB/worker/egress/tool gateway generate events?
4. Are attack signals distinguished from parser errors, validation failures, and legitimate user text?
5. Are endpoints that intentionally accept SQL/HTML/Markdown/code examples identified for false-positive exceptions?
6. Are stored-data paths, queues, webhooks, and third-party integrations monitored?
7. Is it clear where requests are blocked: edge, app, query builder, sandbox, or tool gateway?
8. Do rules avoid declaring successful exploitation solely from `'`, `<`, or keyword matches?

### B. Event schema

9. Are `event_type` and `schema_version` clearly defined?
10. Do `rule_id`, `rule_version`, `signal_type`, `sink_kind`, and outcome use bounded enums?
11. Are confidence and priority rationale recorded?
12. Are trusted `request_id`/`trace_id` values present for correlation?
13. Are route templates used instead of raw URLs in aggregated metrics/events?
14. Do principal/tenant identifiers have pseudonymization and access policies?
15. Is source IP resolved via a trusted proxy chain rather than client-declared headers?
16. Are UTC timestamps, event time/ingestion time, and clock skew specified?
17. Does the collector enforce length, format, and extra-field limits?
18. Is event ID idempotency enforced to prevent duplicate delivery counting?

### C. Privacy and tamper resistance

19. Do logs avoid raw bodies, query params, cookies, auth tokens, and passwords by default?
20. Does the DB error classifier exclude raw SQL/parameters/stack traces?
21. Are CSP reports and LLM/tool events stripped of sensitive information?
22. Is there an HMAC/fingerprint policy with clear key rotation and retention?
23. Are hashes explicitly not misrepresented as anonymous data?
24. Are structured loggers/serializers used to prevent CRLF injection?
25. Does the SOC UI render event fields as text rather than unsafe HTML/Markdown?
26. Are alert webhooks/chats/emails bounded without raw payloads?
27. Do SIEM indices, dashboards, and forensic evidence have RBAC/audit/retention?
28. Are collector/webhook credentials and event transport channels protected?

### D. Detection quality and correlation

29. Do rules use **endpoint/field/sink context** rather than a generic regex?
30. Are confidence, impact potential, and priority distinguished?
31. Are explicit event families used instead of labeling every error `sql_injection`?
32. Are WAF + app + DB/egress correlated by trace where feasible?
33. When the WAF blocks a request, do rules avoid expecting an application/DB trace for that same request?
34. Does rule aggregation count distinct requests rather than raw sensor events?
35. Does grouping properly isolate actor, route, service, and time window?
36. Are null/missing actor IDs handled without erroneously merging them?
37. Are baselines, minimum traffic volume, and release versions considered?
38. Is low-and-slow detection supported where asset criticality requires it?
39. Are allowed lateness, deduplication, state TTL, and memory quotas configured?
40. Are rules tested against a negative corpus of code snippets, quoted names, and normal data?
41. Do suppressions have TTLs, auditing, and re-escalation overrides?
42. Is pre-approved auto-containment distinguished from arbitrary blocking?

### E. Pipeline health and response readiness

43. Are ingest received/valid/rejected/dropped/delay metrics collected?
44. Are rule evaluation/error and notification failure metrics collected?
45. Does a canary prove the event→rule→notification path is operational?
46. Does every rule have an alert owner, team mapping, and runbook link?
47. Are triage/incident escalation criteria evidence-based?
48. Do timelines use request/trace IDs instead of copying raw payloads?
49. Is there a process to check tenant scope, unauthorized data access, and process/egress impact?
50. Do containment actions have approval, scope, TTL, and rollback?
51. Is there a workflow to close alerts, label false positives/confirmed cases, and feed back into tuning?
52. Are regression tests maintained for root prevention, not just WAF signatures?

### F. Testing, measurement, and rule changes

53. Does the event schema helper have unit tests for enums, types/lengths, and no-raw-payload guarantees?
54. Do rules have tests for duplicate events, distinct requests, actor/route isolation, and window boundaries?
55. Does E2E testing cover test WAF/app/collector/rule/test notification sink?
56. Are late events and clock skew tested against the real pipeline?
57. Are alert delivery failures, retries, dedup, and suppression expiration tested?
58. Is positive/negative traffic executed in an authorized environment?
59. Are precision, false positives, and latency measured against relevant ground truth?
60. Is coverage of critical sinks assessed rather than total alert counts alone?
61. Does every rule change have a version, reviewer, canary, and rollback plan?
62. Is output data checked when reports/alerts are sent to chat, tickets, or LLM summarizers?

**A checklist is not proof of security if you only tick “yes”.** Reviewers must verify **actual data flows**, WAF/DB/template/LLM tool semantics, and test results in a supported environment.

## 51. Case study: multi-source alerts in a multi-tenant SaaS

A SaaS platform managing invoices, documents, and an AI assistant has the following components:

- Edge/WAF and API gateway.
- `billing-api` querying PostgreSQL.
- `document-api` storing rich text and generating HTML previews.
- `report-worker` exporting CSV/PDF files via an external program.
- `assistant-tool-gateway` providing tools to search documents and export reports.
- A SIEM receiving structured events, an analyst queue, and on-call responders.

One day, the system records:

| Time | Observed event | What must not be jumped to |
|---|---|---|
| T1 | WAF matches many `SELECT` strings on the technical notes endpoint | Insufficient proof of SQLi |
| T2 | One actor sends many schema-invalid requests to `/api/invoices/search` | Could be probing or a buggy client |
| T3 | App logs show `query_parser_error` spike on `billing-api` after deploy | Could be a regression; check traces |
| T4 | A report job is command-policy rejected for an out-of-allowlist option | Attempt/policy violation blocked |
| T5 | AI assistant proposes out-of-tenant-scope report export; tool gateway denies | Tool policy blocked it; cause not proven to be prompt injection |
| T6 | DB latency, rows scanned, and egress remain within baseline | No impact visible via these metrics yet |

### Wrong approach

~~~text
WAF keyword = "attack" => critical incident
Copy all request bodies to a public security chat
Block every IP appearing in the past 5 minutes
Turn off parser error logging to stop notifications
Mark "resolved" because WAF blocked some requests
~~~

This sequence is wrong because it **confuses signals with exploits**, leaks data, blocks innocent users/NATs, and destroys visibility.

### Building an event contract

Services emit events with the schema:

~~~json
{
  "event_type": "security.injection_signal",
  "schema_version": 1,
  "service": "billing-api",
  "route_template": "/api/invoices/search",
  "sink_kind": "sql_query",
  "signal_type": "query_parser_error_correlated",
  "rule_id": "INJ-SQL-014",
  "rule_version": 3,
  "sensor_outcome": "observed",
  "confidence": "medium",
  "request_id": "req-a8f2",
  "trace_id": "trace-f1",
  "principal_pseudonym": "actor-b0",
  "tenant_pseudonym": "tenant-z2"
}
~~~

This is an illustrative event containing no raw SQL, invoice IDs, or customer data. In production, include timestamps, environment, trusted service IDs, event ID, and privacy metadata per the full schema in earlier sections.

### Creating three alert classes

**Class A – Low confidence WAF/docs**: WAF matches come from technical note pages that normally contain SQL/HTML examples. Store aggregated counts; do not page. Use a code-snippet test corpus to ensure the rule does not cause widespread false positives.

**Class B – Billing investigation**: If schema rejects and DB parser errors align on the same route/trace, rule aggregation creates an investigation candidate, inspecting release, principal/tenant, and query builder. Verify whether `billing-api` truly uses prepared statements and tenant scoping. If errors are widespread immediately post-deployment, evaluate the regression hypothesis as well.

**Class C – Sensitive policy guard**: When the OS runner rejects an invalid flag or the tool gateway denies an out-of-tenant-scope export, the event has **high confidence of a guard violation**. Prioritize assessing request source, bypass possibility, and side effects; still do not declare successful command execution or prompt injection.

### Billing investigation runbook

1. Determine the T2–T3 timeline and clock synchronization across edge/app/DB.
2. Compare parser errors sharing `trace_id`, route template, and release.
3. Inspect the SQL builder: does `invoiceNumber` pass via bind parameter or concatenation?
4. Verify dynamic sort/filter identifiers use an exact allowlist.
5. Check whether the request actor is a customer account, integration, automation, or test.
6. Check rows/latency/DB permissions and any abnormal data exfiltration/effects.
7. If a flaw exists, separate **confirmed vulnerability** from **confirmed exploitation** in the report.
8. If a deployment bug, roll back/fix and tune the rule to avoid false positives without turning off DB anomaly monitoring.
9. Record investigation outcome, evidence IDs, and follow-up regression tests.

### AI/tool gateway runbook

1. Confirm the unauthorized tool action was **blocked before execution**.
2. Check provenance categories of untrusted documents/tool outputs without exposing raw content.
3. Inspect user task scope and model/tool configuration; it could be an agent planning error, tool schema confusion, or prompt injection.
4. Retest with a **mock tool** and authorized synthetic document in staging.
5. Ensure tool authorization remains independent of LLM prompt text and user-provided documents.
6. If caused by untrusted content, add defense-in-depth provenance/prompt controls without removing the gateway deny.

### Building detection logic

~~~text
Input: normalized events with trusted route, actor, trace, signal types
Filter: production, valid schema, relevant operations
Correlate: distinct requests + rule families + known asset criticality
Deduplicate: multiple sensors for same trace/request
Classify: confidence ≠ severity ≠ priority
Notify: analyst queue or on-call depending impact evidence
Store: minimal metadata, trace links with authorization
Feedback: triage result tunes thresholds, test corpus and prevention
~~~

### Exercise test suite

1. A WAF match on a technical article does not create a critical alert.
2. Ten WAF matches from one request count as one distinct request.
3. Each separate actor/tenant has the correct grouping key.
4. A WAF block before the app does not require a DB trace.
5. An app parser error and WAF event with the same trace correlate accurately.
6. A post-deploy parser error spike across many clients is evaluated as a regression hypothesis.
7. OS policy denied events contain no raw filenames or command text.
8. AI tool policy denied events contain no raw prompts/documents or secrets.
9. SIEM notifications go only to authorized channels with no raw payloads inside notifications.
10. Collector/notification outages trigger health alerts.
11. Rejected requests never invoke DB/process/tool outside permissions.
12. If cross-tenant data access is evidenced, incident escalation overrides normal suppression.
13. After a fix, unit/integration tests for parameterization and authz pass.
14. End-to-end canary tests prove route→event→rule→test notification works.
15. Rule threshold changes require an owner/reviewer/version and rollback plan.

### Evaluation criteria

A solution **passes** when it accurately states **which signals were observed, what is only a hypothesis, the confidence level, which route/tenant/actor is involved, and whether impact evidence exists**, along with a triage/privacy/correlation plan and remediation at the trust boundary. It fails if it merely matches SQL-like characters and pages Critical, or disables rules to silence noise without fixing the root cause.

## 52. Self-check questions

1. How do an injection attempt signal, confirmed exploitation, and confirmed incident differ?
2. Why is a WAF signature match not proof of successful SQLi?
3. At which boundaries can a request be blocked?
4. Why does `blocked` from one sensor not prove all consequences were prevented?
5. Does monitoring replace SQL parameterization, safe DOM sinks, or tool authorization?
6. What information does an alert need to be actionable?
7. Why is a route template better than a raw URL in metric labels?
8. How do `request_id` and `trace_id` support correlation?
9. When the WAF blocks a request before the application, should you expect a DB event?
10. Why can `X-Forwarded-For` be spoofed if proxies are not configured as trusted?
11. Which fields must a minimal event record to maintain a durable schema?
12. How do `confidence`, `impact severity`, and `operational priority` differ?
13. Why should `NaN`, SQL quotes, or `<script>` in a technical document not be treated as a definite attack?
14. Which fields must not be logged from request bodies or database errors?
15. Does hashing a payload automatically make it anonymous data?
16. How must HMAC-based pseudonyms manage keys and retention?
17. Why can a security notification containing raw HTML/Markdown from a user also be dangerous?
18. What types of sensors help detect SQL injection near the query-builder boundary?
19. Why can a DB syntax error be a deployment bug rather than injection?
20. Does query parameter binding automatically emit an injection alert when input contains quotes?
21. For NoSQL operators, why is a typed schema reject a stronger signal than seeing a JSON object?
22. Are GraphQL complexity/alias rejects inherently SQL injection signals?
23. How does a process policy deny differ from evidence of OS command execution?
24. How can a command runner using argv still face argument injection?
25. Is the presence of an XML `DOCTYPE` sufficient to conclude an XXE exploit?
26. Does a rich HTML sanitizer reject prove XSS executed?
27. Where can false positives in CSP violation reports come from?
28. What are the limitations of keyword-based prompt injection detectors?
29. Why are tool-action authorization denials usually a stronger signal than raw prompt classifier scores?
30. Is a tool gateway deny sufficient to prove a document caused prompt injection?
31. When should you use a single-event high-confidence rule versus aggregation?
32. Why must you count **distinct request IDs** instead of total sensor events?
33. Why should a burst from two actors not necessarily be merged into one actor alert?
34. What false-positive and false-negative issues do static thresholds have?
35. How does a minimum-volume guard help when computing error rates?
36. What must detectors add to catch “low-and-slow” probes?
37. Does a rule suppression require a TTL, owner, audit, and re-escalation?
38. Why must high-impact anomalies be able to override routine suppression?
39. What changes do event schema versions and rule versions serve?
40. Why can event time, ingestion time, and allowed lateness change alert counts?
41. How should an event lacking a trusted `request_id` be handled?
42. Why should metric labels avoid actor IDs, payloads, or raw URLs?
43. Does a 5-minute PromQL rule inherently identify the involved actor?
44. How can late-arriving data affect a SIEM SQL rule?
45. What memory/state bounds does a streaming detector require?
46. When a notification is delivered successfully, can you assume staff read the alert?
47. Which metrics reflect the health of pipeline ingestion and notification?
48. What problems can zero alerts indicate besides no attacks?
49. How does an end-to-end canary differ from a helper unit test?
50. How do precision and recall differ; why can recall not be inferred from valid alert counts?
51. Why must detection ground truth include both benign cases and authorized simulations?
52. What are the key steps in a triage runbook?
53. Without impact evidence, should an incident be called `confirmed exploitation`?
54. When is containment needed, and why should you not auto-block every IP matching a signature?
55. If a SQL injection flaw is confirmed, where should remediation make changes?
56. Why is disabling logging not a sustainable way to fix false positives?
57. After deploying a fix, which tests should be checked besides alert volume?
58. Which layers protect customer information inside a SIEM?
59. If a service already has a WAF, do worker/process/AI tool boundaries still need monitoring?
60. How does a postmortem simultaneously improve rule quality, privacy, and prevention?

## Conclusion

An **Injection attempt alert** is not a mechanism for guessing that a “payload-like” string definitely succeeded in exploiting the system. It is an **evidence-based observation and response** system: collecting appropriate signals at edge, application, parser/query builder, database, worker, and tool-action boundaries; normalizing events into a versioned schema; preserving **outcome, confidence, context, actor/tenant scope, and request/trace IDs**; analyzing frequency, behavioral sequences, and impact; and only then generating notifications with clear owners and runbooks.

A reliable pipeline treats **logs/events as untrusted data**: avoiding raw payloads/secrets unless necessary, bounding sizes and cardinality, using structured logging, governed pseudonymization, RBAC/retention, PII-free notifications, and health checks on collectors/rules/delivery. Rules require both **positive and negative tests**, validating dedup, actor isolation, time windows, late events, false positives, suppression/TTL, canaries, and end-to-end delivery. Across SQLi, XSS, XML, OS command, and prompt injection, a **policy reject signal** is not proof of an exploit; trace back to the trust boundary and side effects before classifying an incident.

Ultimately, **monitoring complements but never replaces prevention**. Use SQL parameterization, query structure allowlists, argument separation, output encoding/sanitization, disabled dangerous XML features, and scoped tool authorization for direct protection; use alerts to catch regressions, probing, and bypass indicators and continuously improve the application. The quality of an Injection attempt alert system is measured by its **ability to surface what truly matters, respond safely, protect data from exposure, and continuously harden the guarded boundaries**—not by the sheer number of notifications sent.
