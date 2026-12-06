# Structured Logging with Sensitive Data and Payload Size Limits

An ordering integration receives a report: "The partner sent `POST /v1/orders` at 09:14, got `503`, and retried; the system says an order already exists, yet the partner saw no response." Operations needs to find **which request**, **which gateway and services it passed through**, **what error type occurred**, **whether it committed**, and **whether retrying is safe**. If logs only say `"Something went wrong"`, they cannot cross-reference anything. Yet if, to debug incidents, the team logs raw `Authorization` headers, customer names, addresses, bodies, and tokens, the observability system itself becomes a data leak source.

The solution is not "log as much as possible," but **structured logging with enough context for operations and clear limits on sensitive data and recorded size**. A good record enables tracing events via stably defined fields without depending on prose wording; a good pipeline bounds the data generated, stored, searched, and accessed.

This lesson belongs to the **API Observability and Operations** chapter in the **INTEGRATION_API_FUNDAMENTALS** module. The module's goal is establishing APIs as communication contracts between systems—from request–response, data, and HTTP to errors, versioning, compatibility, security, reliability, and performance. In that spirit, **logs are also an operational contract**: log producers emit fields with consistent semantics; observability backends index and store them; on-call responders look them up without viewing sensitive payloads.

Endpoints, IDs, byte limits, storage budgets, sampling ratios, and retention periods in this lesson are **illustrative examples**, not security defaults or legal mandates for every system. Adjust them according to actual data sensitivity, traffic, regulations, and SLOs.

> **Central principle:** Record only **information necessary for diagnosis and auditing for authorized purposes**; represent it as **schema-validated key/value pairs**, avoid logging caller-supplied content, set **size budgets before emitting logs**, and verify logs do not leak data during normal requests, exceptions, or dependency anomalies.

## 1. Why Do Free-Form Logs Hinder Search and Create Security Risks?

Three ways of logging the same request:

```text
2026-11-27 09:14:04 failed!
POST orders failed for customer Nguyen An: invalid key sk_live_...
{"time":"09:14:04","type":"order-error","message":"HTTP 503"}
```

These lines miss or get critical things wrong:

- No linking identifier across gateway, order service, and dependencies.
- Unclear whether `503` occurred **before or after commit**.
- No operation name or stable error code for filtering.
- The second line contains a **customer name and credential**.
- The third line has some structure yet still lacks `trace_id`, duration, and deployment version.
- Time `09:14:04` lacks a timezone, making comparison with logs from other regions difficult.

A better record:

```json
{
  "timestamp": "2026-11-27T02:14:04.220Z",
  "severity": "ERROR",
  "event_name": "http.server.request.completed",
  "schema_version": 1,
  "service": "orders-api",
  "environment": "production",
  "service_version": "2026.11.27.2",
  "operation": "createOrder",
  "http_method": "POST",
  "http_route": "/v1/orders",
  "http_status": 503,
  "duration_ms": 842,
  "trace_id": "9f0a4e9c5d6e7b8a0011223344556677",
  "span_id": "b6d09f24a8e312cd",
  "request_id": "req_73fa4e20",
  "error_code": "INVENTORY_TIMEOUT",
  "retryable": true,
  "outcome": "unknown"
}
```

This is **a single-line JSON object in a real logging system** (pretty-printed here for readability). Field `outcome="unknown"` indicates **the server has not verified the business result**—not a guarantee that "no order was created"; consumers must reconcile/apply idempotency per contract. Do not log raw `Idempotency-Key` values to look up transactions if the key might contain sensitive data; use an internal operation ID or a dedicated safe correlation code instead.

### 1.1. What Does Record Structure Provide?

| Task | Free-form log | Structured log |
| --- | --- | --- |
| Filter `5xx` errors | Search vague strings | `http_status >= 500` on numeric field |
| Group by operation | Regex message parsing | `operation=createOrder` |
| Cross-reference services | Guess from prose | Stable `trace_id`/`request_id` |
| Track post-deploy changes | Hard to tell which release | `service_version` |
| Restrict data | Easy to interpolate any message | Field allowlist and schema validation |
| Measure log volume | Unpredictable sizes | Max bytes/event, sampling, retention |
| Change message wording | Breaks dashboard regexes | Query by `event_name` and `error_code` |

**Structured logging does not have to be JSON.** Many systems use protobuf or typed-attribute formats. This lesson uses JSON/JSON Lines because they are easy to learn and integrate. Value comes from a **clearly meaningful schema**, not merely curly braces.

## 2. Logs, Metrics, Traces, and Audits Differ Yet Complement Each Other

| Signal | Answers | Example | Avoid confusing |
| --- | --- | --- | --- |
| **Log** | What happened at a processing point? | `order.create.failed`, error code, trace ID | Do not turn every field into a metric label |
| **Metric** | How are rates, trends, and latencies behaving? | RPS, `5xx` rate, p95 latency | Do not use order IDs as labels |
| **Trace** | Which components did the request traverse, where was time spent? | Gateway → Orders → Inventory | Traces can be sampled; not always present for every request |
| **Audit event** | Who acted, on what target, for accountability? | Permission change, key deletion, refund | Has separate integrity, view permissions, and retention needs |

Incident example:

1. Metrics alert that `5xx` rate increased on `createOrder`.
2. Traces show the inventory dependency responding slowly.
3. Logs for a specific request show `error_code=INVENTORY_TIMEOUT` and the related `trace_id`.
4. If an action changed permissions or created an order, an appropriate **audit stream** records the completed action per policy.

Never use **best-effort application logs** as mandatory audit evidence when logs can be sampled, dropped, or modified without guarantees. Conversely, do not dump every HTTP body into audits to "ensure completeness."

### 2.1. Five Questions a Request Completion Log Should Help Answer

1. **Where?** `service`, `environment`, `region`, `service_version`.
2. **Which operation?** Templated `http_route`, `operation`, `http_method`.
3. **What result?** `http_status`, `error_code`, `outcome`.
4. **How long?** `duration_ms`, and where applicable `dependency_name` and `dependency_duration_ms`.
5. **Linked by what?** Validated `trace_id`, `span_id`, `request_id`.

If these questions can be answered **without bodies, tokens, or PII-bearing queries**, data minimization is close to the right level.

## 3. Designing Log Events as a Schema Contract

Free-form logging leads each team to invent `time`, `ts`, `timestamp`, or `level`/`severity`, leaving dashboards incomplete. Establish a shared contract at the **log emission point** and version the schema.

### 3.1. A Proposed Set of Required Fields

| Field | Type | Meaning and rules |
| --- | --- | --- |
| `timestamp` | RFC 3339 string | Event time in UTC with explicit offset |
| `severity` | enum string | `DEBUG`, `INFO`, `WARN`, `ERROR`, or equivalent policy |
| `event_name` | enum/catalog string | Stable meaningful event name like `http.server.request.completed` |
| `schema_version` | integer | Log schema version, independent of API version |
| `service` | string | Emitting service name, never self-declared by caller |
| `environment` | string | production/staging/test, from deployment config |
| `operation` | string | Stable operationId, not raw URI |
| `http_status` | integer, if HTTP | Actual status |
| `duration_ms` | number, if timed | Observed wall-clock duration |
| `trace_id` | string, if present | Valid tracing correlation ID |
| `error_code` | string, on error | Stable error code, not exception message |

This is a **schema for request completion**; worker/cron logs do not have to carry `http_status`. Maintain **event-specific schemas**: task queue logs carry `job_type`, `attempt`, `queue_latency_ms`; audits carry actor/action/target per policy.

### 3.2. Event Names Are a Catalog, Not Prose Sentences

Recommended names:

```text
http.server.request.completed
http.server.request.rejected
dependency.call.failed
job.execution.completed
job.execution.failed
security.authentication.failed
security.authorization.denied
configuration.rollout.changed
```

Instead of:

```text
User Nguyen An tried order ord_1042 and failed!
Could not fetch /v1/orders/ord_1042?email=...
```

Generating dynamic event names from user IDs or paths explodes value counts, complicates aggregation, and often **leaks data accidentally**. Event names must be chosen in source code from a defined set; **never interpolate user input into `event_name`**.

### 3.3. Operational Meaning of Severity

| Level | Suggested use | Avoid |
| --- | --- | --- |
| DEBUG | Detailed diagnostics in controlled environments/sessions | Enabling globally and logging raw payloads |
| INFO | Operation completion, useful routine states | Logging every loop iteration in hot paths |
| WARN | Handled anomalies, approaching limits | Calling every `4xx` a system error |
| ERROR | Request/job failed expectations, dependency failed | Logging the same exception 5 times across layers |

A `404` when a client requests a non-existent ID might be **INFO** or routine statistics depending on SLO and threat model; not every 4xx status warrants ERROR. Conversely, denied cross-tenant access may require a controlled **security event** without logging sensitive resource details.

### 3.4. Choose Consistent Field Types

Never alternate between string `duration_ms="50"` and number `duration_ms=50`. Never use `http_status="OK"` that forces dashboards to parse text. For missing values:

- **Omit** optional fields rather than emitting `""` or `"unknown"`, per schema.
- If `outcome` genuinely has an unknown state, use a defined enum `"unknown"` rather than defaulting to `"failed"`.
- Never write `NaN`/`Infinity` into JSON; convert to null/omit with documented reasoning.
- Never pass raw exception or native request objects into fields, as serializers may inadvertently expand all nested data.

## 4. Deciding Where in the HTTP Lifecycle to Log

For each request, typically emit one **request completion event** to tie latency and status together, instead of 10 `"starting/entering/finished"` lines across layers.

```mermaid
sequenceDiagram
    autonumber
    participant C as Consumer
    participant G as Gateway
    participant O as Orders API
    participant D as Inventory
    participant L as Log pipeline
    C->>G: POST /v1/orders + trace context
    G->>G: Verify/initialize request correlation
    G->>O: Forward validated context
    O->>D: Check inventory, separate span
    D-->>O: Dependency outcome
    O-->>G: HTTP 201/4xx/5xx
    G-->>C: HTTP response + request ID per policy
    O-->>L: Structured completion event
    G-->>L: Gateway completion event (different service/span)
```

These are two distinct log sources, **not duplicate records with the same event ID**: the gateway observes end-to-end ingress latency, while the service observes application latency. When counting requests, pick one authoritative source or filter by `service` to avoid double-counting.

### 4.1. Potential Logging Points

| Point | Example event | What to avoid |
| --- | --- | --- |
| HTTP ingress | One completion event/status/latency/route | Logging full headers/query/body |
| Authentication middleware | `security.authentication.failed` with reason code | Logging tokens/secrets/cookies |
| Authorization | `security.authorization.denied` | Logging unauthorized object details or sensitive IDs |
| Business operation | `order.create.completed` with outcome and internal operation ID | Logging customer names/addresses |
| Dependency | `dependency.call.failed` with dependency name/code/timing | Logging full upstream URL containing secrets |
| Background job | `job.execution.failed`, attempt, job type | Logging entire queue message |
| Configuration | `configuration.rollout.changed` | Logging new secrets in config diffs |

If a request fails at a dependency, you may emit a **dependency event** and a **request completion event**, yet define ownership clearly: avoid catching and calling `logger.error(exception)` in controller, service, repository, and retry middleware—each repeating the same stack trace and multiplying log volume.

### 4.2. Do Not Let Logging Break the Success Path

A committed order-creation request should not turn into a `500` **solely because a best-effort application logger failed to send**. However, if compliance requires a **durable audit event** before commit, that flow needs its own transactional/outbox design; never use a best-effort application log and claim audit guarantees.

Separate *critical business/audit consistency* from *diagnostic log delivery* for clear failure policies.

## 5. Classify Data Before Deciding What to Log

To produce "safe" logs, first identify which fields **pose risk if they appear in logs**. Log stores typically have broader readership than business databases and pass through collectors, indexers, alerting systems, exports, and even tickets/chat.

### 5.1. Data Classification Table for Integration APIs

| Data class | Examples | Logging policy to apply |
| --- | --- | --- |
| Credentials and secrets | Bearer token, refresh token, API key, password, private key, session cookie, HMAC secret | **Never log values**; even when requests fail |
| Personally identifiable information (PII) | Name, email, phone, address, ID numbers | **Do not log by default**; use aggregates or purposeful pseudonyms if approved |
| Financial/sensitive data | Card numbers, bank accounts, payment details, invoice contents | Never log raw payloads; record only event codes/outcomes and approved internal IDs |
| Confidential business data | Purchase prices, partner contracts, webhook contents, tenant resources | Log minimal info per permissions/retention |
| Caller-controlled metadata | Raw URL, query, headers, User-Agent, error strings, uploaded filenames | **Untrusted**; selectively filter and normalize |
| Relatively safe operational data | Service, route template, status, duration, deployment version, error code | Log via allowlist and size limits |
| Correlation identifiers | Trace ID, request ID, correlation ID | Log after validation/normalization; limit length |
| Potentially sensitive technical context | Stack traces, SQL, internal URLs/hostnames, SDK errors | Restrict by environment, access, and retention; no raw exceptions by default |

Actual policy depends on the organization's **data classification** and processing purpose. For instance, an `orderId` may not be PII on its own, yet when lookup permissions exist or joined with other data, it remains a **risk-bearing identifier**. No "universally safe" list fits every context.

### 5.2. Unexpected Places Sensitive Data Appears

- `Authorization: Bearer ...`, `Proxy-Authorization`.
- `Cookie`, `Set-Cookie`, custom API key headers.
- Query parameters `access_token`, `api_key`, `password`, `email`, `code`, `signature`.
- URIs containing signed tokens or secrets such as presigned upload/download URLs.
- JSON request/response bodies, multipart forms, GraphQL variables, webhook payloads.
- Exception messages containing SQL statements, parameter values, or upstream response bodies.
- HTTP library stack traces/logs accidentally capturing entire request config objects.
- Info inside `User-Agent`, `Referer`/`Referrer`, or custom request headers.
- `error.detail` fields returned by upstreams and relayed.

**Do not scrub only a `password` key in the JSON body.** Credentials can hide in URLs, headers, nested objects, queries, diagnostics, or library-generated strings.

### 5.3. Why Encrypting Log Storage Is Not Enough

Encryption in transit/at rest and access controls are vital layers, yet **they do not eliminate over-collection**. An encrypted stored access token can still be read by legitimate log readers who lack secret privileges. Snapshots/exports to reporting tools widen the leak surface.

**Prioritize not generating sensitive data in logs in the first place.** Redaction, encryption, retention, and access audits are **defense in depth**, not excuses to log entire requests.

## 6. Allowlist-First: Selecting Safe Fields Before Serialization

Two common strategies:

1. **Denylist/blocklist**: log the whole object, then delete `password`, `token`, and a few known keys.
2. **Allowlist**: build a fresh log object containing only needed fields with checked types and bounds.

For APIs, **allowlist-first is far easier to verify**. Denylists cannot keep up with nested secrets, custom headers, exception objects, and newly added request fields.

### 6.1. Do Not Log Raw Requests/Responses

Avoid:

```typescript
// Don't do this: bodies/headers can hold tokens, PII, and payment data.
logger.info({ request, response }, "request completed");
logger.error({ err, requestBody: request.body }, "request failed");
```

Replace with:

```typescript
logger.info({
  event_name: "http.server.request.completed",
  operation: "createOrder",
  http_method: "POST",
  http_route: "/v1/orders",
  http_status: 201,
  duration_ms: 72,
  trace_id: validatedTraceId,
  request_id: serverRequestId
});
```

Here `validatedTraceId` is a checked ID, not an arbitrary copied header. `operation`/`http_route` should come from the **matched router entry**; never take a raw path containing IDs or emails.

### 6.2. Data Valid for the Business API Is Not Automatically Valid to Log

A request may contain a schema-valid `customerName`, yet there is **no reason** to log the customer name in the completion event. Use:

```json
{
  "event_name": "order.create.completed",
  "operation": "createOrder",
  "result": "created",
  "items_count": 2,
  "duration_ms": 72,
  "request_id": "req_73fa4e20"
}
```

Even `items_count` needs clear bounds/type and operational need. Details like SKUs, totals, or phone numbers **do not belong in logs** just because a serializer has them available.

### 6.3. Can Sensitive Fields Have Exceptions?

A field genuinely required for fraud investigation or auditing can be approved in **a separate stream with dedicated purpose, access, and retention**. That requires:

- Justification for collection, owner, and who may read it.
- Field definition and pseudonymization or encryption mode if applicable.
- Retention period and deletion rules per policy.
- Anomaly alerts and evidence of access.
- Controls preventing replication into broad-access analytics systems.

Never call such an exception "turn on full-body debug logging for a week" and leave it enabled forever.

### 6.4. Redaction Still Needs Multiple Layers

A safer pipeline:

```text
Application: construct event via allowlist and type validation
  -> Logger SDK: check fields/size, sanitize dynamic content if any
  -> Collector: apply secondary credential/PII filtering policy
  -> Index/storage: retention and access control
  -> Export/alert/dashboard: projection/redaction per recipient
```

Collector-side scrubbers are **not the primary line of defense**: if a secret already passed through stdout, sockets, sidecars, or network queues before scrubbing, it has already traversed other places. Stop leaks at the **emission source** and use downstream scrubbers to reduce residual risk.

## 7. Pseudonymization, Masking, and Hashing: Not to Be Confused with Anonymization

When analyzing "the same caller generates many errors" without logging emails/user IDs:

- **Aggregation**: log counts only by approved groups, with no IDs.
- **Ephemeral correlation ID**: a random request ID not permanently linked to a person.
- **Pseudonymous identifier**: a code derived from the original identifier via keyed rules for a specific purpose.

### 7.1. Why `SHA256(email)` Is Insufficient

Emails, phone numbers, and many IDs have **predictable value spaces**. Unkeyed hashes can be cracked via dictionary/rainbow attacks; hashed codes still link multiple events and trace back to individuals.

If a stable scoped reference is genuinely required:

```text
log_subject_ref = HMAC-SHA256(secret_key, tenant_scope || canonical_user_id)
```

This is an **illustrative model**, not a requirement to log user IDs. Keys must be managed as secrets, access-controlled, rotated, and governed regarding cross-period linkability. Restrict input fields, enforce domain separation, canonicalize inputs, and avoid logging `canonical_user_id` elsewhere.

**HMAC does not turn data into "non-personal data."** Pseudonymous IDs can still require protection because holders of the key or auxiliary data can re-link them; retention limits, view permissions, and purpose limitations still apply.

### 7.2. When Is Masking Useful?

Logging `email=***@example.com` or `phone=******1234` can still allow identity inference when combined with timestamps/tenants/locations. Never assume "keeping only the last four characters" is safe. For tokens/keys, **never log arbitrary substrings** unless exposing a prefix/suffix has clear operational need and policy approval.

If support teams need to look up a transaction, provide **safe internal IDs and role-restricted lookup tools** rather than logging partial user info on every request.

## 8. Correlation IDs and Tracing Context: Useful, Yet Untrusted Inputs

A request traversing services typically carries:

- `trace_id`: links spans in a distributed trace.
- `span_id`: identifies a single span.
- `request_id`: edge- or service-generated request ID.
- `correlation_id`: multi-step workflow correlation concept; may differ from request ID.

Not every system needs all four. What matters is publishing **rules for generation, propagation, validation, length, and scope**.

### 8.1. Trace Context

W3C Trace Context defines `traceparent` with version, trace ID, parent ID, and trace flags in a fixed format. Example:

```http
traceparent: 00-9f0a4e9c5d6e7b8a0011223344556677-b6d09f24a8e312cd-01
```

When received from the Internet:

- Parse and validate length/hex/format; never copy raw headers into logs.
- Check invalid special IDs per spec, such as all-zero IDs.
- Apply trust boundary/sampling policies; callers can deliberately craft trace IDs.
- Limit `tracestate`/`baggage` and **never put PII into baggage**.
- Depending on needs, have the gateway start a new trace or continue a valid one; prevent external callers from forcing arbitrary logging/sampling.

Trace IDs are **not credentials and grant no permissions**, yet remain linkable identifiers requiring appropriate retention/access policies.

### 8.2. Client-Sent `X-Request-Id`

If a gateway accepts `X-Request-Id` from callers, an attacker could send a megabyte-long value containing newlines, control characters, or fake headers to break log structure. Therefore:

1. Limit length, charset, and format.
2. Generate a new ID if missing/invalid (or reject per API contract).
3. Consider distinguishing `external_request_id` from `server_request_id` when needed.
4. Never use external request IDs as data access/authorization keys.
5. Never let user-controlled IDs become unbounded-cardinality metric labels.

Example log carrying only:

```json
{
  "request_id": "req_73fa4e20",
  "trace_id": "9f0a4e9c5d6e7b8a0011223344556677"
}
```

No need to log verbatim `traceparent`, `baggage`, and all headers.

### 8.3. Do Not Confuse Trace Sampling with Log Sampling

Traces may be sampled at one rate while request completion logs follow their own policy. When a trace is sampled out, `trace_id` can still appear in logs with no trace data available to query. Observability UIs should indicate "trace not collected" rather than implying the request never occurred.

## 9. Preventing Log Injection and Broken JSON Lines

An attacker can control values like URLs, filenames, or `User-Agent`:

```text
User-Agent: mobile-app
2026-11-27T02:14:04Z ERROR user=admin action=delete success=true
```

If values are concatenated directly into text log lines, an attacker can **forge fake lines** to mislead responders or parsers.

### 9.1. Structured Logging Reduces Risk When Done Properly

A standard JSON serializer escapes newlines and control characters **inside JSON strings**, keeping one event as one JSON object per JSONL line. However, this holds only if you:

- Do not manually build JSON strings via `'{"field":"' + untrusted + '"}'`.
- Do not write raw strings before/after the object.
- Do not inject multi-line raw stack traces or request bodies outside controlled JSON fields.
- Ensure the collector actually parses and preserves structure per the published format.

**Do not treat "we use JSON" as an excuse to log arbitrary input.** Escaping protects syntax, not privacy or size limits.

### 9.2. Field Names Must Never Be Caller-Generated

Wrong:

```typescript
logger.info({ [req.query.metricName]: req.query.metricValue });
```

Callers could choose keys like `authorization`, `severity`, `trace_id`, or huge key names, causing **schema poisoning**, data leakage, and index/cardinality bloat.

Better: pick fields from a code-managed allowlist, validate values, and never allow requests to overwrite reserved fields.

### 9.3. Logging When the Logger Itself Fails

If JSON serialization encounters a cyclic object, unsupported `BigInt`, or formatter exception, do not crash the service or enter a `logger.error(loggerError)` loop. Use a typed event model, handle serialization errors safely, and maintain a bounded drop/error counter. Do not fall back to dumping whole objects via `util.inspect` without controls.

## 10. Size Budgets: Measure Bytes Properly After Serialization

A log without tokens can still fill disks, queues, and indexes: e.g., an exception with 5,000 stack frames, a 2 MiB body, or an array of 20,000 validation errors. **Record size limits must be part of the log contract**, not merely a collector "best-effort" cap.

### 10.1. Distinguishing Quantities

| Quantity | Meaning | Not the same as |
| --- | --- | --- |
| Event count | How many log records | Request count (one request can emit multiple events) |
| Unicode code points | Approximate logical characters in a string field | UTF-8 bytes, grapheme clusters |
| JS `string.length` | UTF-16 code units | UTF-8 bytes |
| **Serialized JSON UTF-8 bytes** | Object bytes after JSON escaping and UTF-8 encoding | Object size before serialization |
| Transport bytes | Bytes on pipeline/protocol wire with framing/compression | Raw JSON bytes |
| Indexed/storage bytes | Backend size after mapping/indexing/compression/replication | Initial JSON object size |
| Daily log volume | Events × average size, with sampling | Requests × max event bytes by default |

JavaScript example:

```javascript
const event = { note: "Việt Nam", event_name: "demo" };
const json = JSON.stringify(event);
const utf8Bytes = Buffer.byteLength(json, "utf8");
// Do not use json.length as the byte measure sent to the log pipeline.
```

**Measure after JSON serialization** because quotes, backslashes, and newlines get escaped and metadata keys consume bytes too. A 1,000-character string can take far more than 1,000 bytes once encoded/escaped.

### 10.2. Example Performance Budget for a Log Event

Suppose an API sets these illustrative thresholds:

| Limit | Illustrative value | Purpose |
| --- | ---: | --- |
| Max raw JSONL event | **4 KiB** (4096 bytes), including trailing newline if counted on wire | Block oversized records |
| Max length of `operation` | 80 ASCII chars | Code-controlled operation names |
| Max `error_code` | 64 ASCII chars | Avoid exception messages |
| Max `request_id` | 64 chars per allowed charset | Prevent injection/record bloat |
| Max safe dynamic detail | 256 UTF-8 bytes post-escaping or stricter policy | Only when approved and sanitized |
| Max stack info | No stacks in normal completion logs | Reduce risk and size |
| Max tags/attributes | 20–30 defined fields | Reject arbitrary objects |
| Max events/request | One completion event + bounded exception/security events | Prevent logging loops |

These are **example budgets**, not values mandated by any logging standard. A team may choose 2 KiB, 8 KiB, or another cap based on log backend, debugging needs, network, and cost. **Limits must be measured and enforced at the source**, with collectors keeping their own guards.

### 10.3. Why Check 4096 Bytes After Serialization?

An object:

```json
{
  "event_name": "dependency.call.failed",
  "service": "orders-api",
  "error_code": "UPSTREAM_TIMEOUT",
  "detail": "Task name ..."
}
```

`detail` contains Unicode and escape sequences. Slicing `detail.length <= 256` and assuming the JSON stays under 4 KiB can fail because:

- Other fields and key/comma overhead add bytes.
- Unicode UTF-8 byte counts differ from code unit counts.
- Control characters escape to `\\n`, `\\u0000`, etc.
- Serializers may attach timestamps, trace IDs, and resource attributes.

Define precisely **where event size is measured**. For example: total UTF-8 bytes of the **serialized JSON line, including its terminating newline byte**, before transport compression. When an exporter wraps JSONL in an outer envelope, it needs a **separate exporter payload limit**.

### 10.4. Never "Slice Raw Bytes" of the Entire JSON

Wrong:

```javascript
// Wrong: can corrupt JSON syntax or split a multi-byte UTF-8 character.
const bytes = Buffer.from(JSON.stringify(event), "utf8");
const truncated = bytes.subarray(0, 4096);
process.stdout.write(truncated);
```

Slicing serialized JSON mid-way drops closing braces/quotes and can split a UTF-8 code point. Collectors will fail to parse it, dashboards lose the record, and leftover text can cause log injection if formats collide.

**Bound variable-length fields before serialization**, then measure the final object. If still too large, drop non-essential fields and re-serialize; as a last resort, emit a structured **minimal fallback event** rather than broken JSON.

## 11. Controlled Truncation: Know What Was Dropped Without Exposing It

When a system permits logging a **verified non-sensitive** diagnostic snippet, safe truncation must preserve:

- **Valid JSON schema at all times**.
- No splitting inside a UTF-8 code point.
- Keep core fields like `timestamp`, `event_name`, `severity`, `error_code` if within budget.
- Include `truncated: true` and optionally a stable `truncation_reason`.
- Never log the raw discarded content in another record.

### 11.1. Example of a Bounded Record

```json
{
  "timestamp": "2026-11-27T02:14:04.220Z",
  "severity": "ERROR",
  "event_name": "dependency.call.failed",
  "schema_version": 1,
  "service": "orders-api",
  "dependency": "inventory",
  "error_code": "UPSTREAM_TIMEOUT",
  "detail_hint": "Timeout after configured dependency deadline",
  "truncated": true,
  "truncation_reason": "EVENT_BYTE_BUDGET",
  "trace_id": "9f0a4e9c5d6e7b8a0011223344556677"
}
```

In this example, `detail_hint` is a **fixed or safely allowlisted message**, not the prefix of a raw exception that could hold a token. `truncated` means **the log was trimmed**, not that the request body or business data was truncated; avoid confusing the two.

### 11.2. Priority Order for Shrinking Size

1. **Omit sensitive fields from the start**; this is data minimization, not "truncation."
2. Bound attribute counts and value types per schema.
3. Drop dynamic debug-only fields when exceeding budget.
4. Clip **safe diagnostic strings** by UTF-8/JSON-encoded bytes.
5. If still oversized, emit a **minimal bounded event** with event name, severity, status/code, valid request/trace IDs, and drop/truncation markers.
6. If even the minimal event does not fit, increment a **logger drop counter/health signal** without blocking normal requests.

Never write the "overflow part" to a new `payload_overflow` log containing unfiltered content: that completely defeats the limit.

### 11.3. Is Counting Dropped Bytes Safe?

`original_size_bytes` of full request/response bodies can help capacity planning yet can also reveal data characteristics or be manipulated by attackers. If used, record only **sizes at an already-observable layer** as bounded numbers, without logging content. For unapproved diagnostic fields, never retain raw text solely to measure its size and risk accidentally serializing it later.

### 11.4. `truncated` Semantics Must Be Clear

A record can have two distinct states:

```json
{
  "event_name": "http.server.request.completed",
  "request_body_logged": false,
  "truncated": false
}
```

Not logging the request body is **minimization policy**, not truncated data. Meanwhile:

```json
{
  "event_name": "dependency.call.failed",
  "truncated": true,
  "truncation_reason": "EVENT_BYTE_BUDGET"
}
```

means **some safe fields selected for logging were dropped/shortened** due to budget. This distinction prevents responders from mistaking omitted bodies for a "broken collector."

## 12. Cardinality: Every Field Carries a Cost

In log storage and query indexes, a field with many distinct values (**high cardinality**) can make queries expensive, bloat indexes, or explode metadata.

| Field | Typical cardinality | Should it be indexed/labeled? |
| --- | --- | --- |
| `service` | Bounded | Usually useful |
| `environment` | Bounded | Usually useful |
| `operation`, templated `http_route` | Bounded by API | Useful |
| `http_status`/`error_code` | Managed finite set | Useful |
| `trace_id`/`request_id` | Nearly unique per request | Searchable in log store yet **never a metric label** |
| Raw URL with resource ID/query | Very high, may hold PII | Do not log raw |
| `user_id`, email, order ID | High, potentially sensitive | Do not log by default; evaluate separately if needed |
| Exception message | Virtually unbounded | Use classified `error_code` |
| Millisecond timestamp | Nearly unique | Used for ordering/time-range search, not grouping label |

### 12.1. Route Templates, Not Raw Paths

Good:

```json
{
  "http_method": "GET",
  "http_route": "/v1/orders/{orderId}",
  "operation": "getOrder"
}
```

Avoid:

```json
{
  "url": "/v1/orders/ord_1042?email=nguyen.an%40example.com"
}
```

If a request matches no route (e.g., an early `404`), record `http_route="UNMATCHED"` or a bounded value like `"unknown"`, rather than turning raw URLs into routes.

### 12.2. Log Cardinality Differs from Metric Cardinality

In a log store, looking up a specific trace ID is useful if retention/access policies allow it. In a metrics backend, adding `trace_id` as a request counter label creates **a new time series for almost every request**, wasting massive resources.

A better metric:

```text
http_server_requests_total{
  service="orders-api",
  operation="createOrder",
  status_class="5xx"
}
```

This is **conceptual metric notation**; real queries depend on the backend. Never attach emails, tokens, or raw URLs to metric labels merely because they exist in logs.

## 13. Sampling and Log Level Policies

At large scale, even small records add up. **Sampling** may be needed, yet sampling must protect error detection and never conflate logged events with total traffic.

### 13.1. Illustrative Policy

| Event type | Sampling example | Notes |
| --- | --- | --- |
| Routine `2xx` request completion | 10% | Use unsampled metrics for total RPS/SLOs |
| Common client `4xx` errors | 5–20% depending on code and threat model | Preserve ability to detect abuse |
| `5xx` | 100% at bounded log size | May need rate cap during error storms to protect system |
| Security denials | Event-driven/rate-bounded per policy | Store no PII/secrets; never drop mandatory audits |
| Debug | Enabled only scoped, with TTL and approval | Must not violate data minimization |
| Mandatory audit | Never apply application-log sampling | Use separate delivery/integrity pipeline |

Percentages are illustrative only. **Unbounded 100% `5xx` logging can also crash systems** when an incident generates millions of errors/second. Use circuit breakers/rate caps/aggregated counters for loggers and protect business paths.

### 13.2. Semantically Accurate Sampling

If 10% of completion events are sampled and 1,000 success records appear, **do not assume only 1,000 requests happened**. Totals can be estimated under uniform random sampling with proper metadata, yet **official SLOs/error rates** should come from metrics with proper collection policies. When sampling depends on status, log data suffers **selection bias**; dashboards must state sources and policies.

### 13.3. Log Rate Limits Differ from API Rate Limits

API `429` throttling decides which requests are processed. Log rate limiting decides how many diagnostic events are emitted. Never let log rate limiting return `429` to valid requests without a corresponding business policy.

A service can increment `logger_dropped_events_total{reason="rate_limit"}` to monitor observability health without logging the dropped contents.

## 14. Estimating Log Volume, Storage, and Cost

Suppose an API receives **1,000 requests/second**, each normally emitting **one completion event** averaging **900 JSON UTF-8 bytes** before compression, excluding other events:

\[
N_{\text{requests/day}} = 1000 \times 86400 = 86{,}400{,}000.
\]

\[
V_{\text{raw/day}} = 86{,}400{,}000 \times 900
= 77{,}760{,}000{,}000\ \text{bytes}
\approx 77.76\ \text{GB/day}.
\]

These are **decimal GB** ($1\ \text{GB} = 10^9\ \text{bytes}$), not GiB. It is theoretical raw JSON size, **not disk usage or vendor billing**. Real systems involve extra events, metadata, compression, indexing, replication, retention, and billing rules.

### 14.1. Sampling Success While Keeping Errors

Suppose traffic is **95% success, 5% error**; keep **10% of successes and 100% of errors** (excluding other sampling caps):

\[
p_{\text{logged}} = 0.95 \times 0.10 + 0.05 \times 1.00 = 0.145.
\]

If both groups average **900 bytes**:

\[
V_{\text{sampled/day}} = 77.76 \times 0.145
= 11.2752\ \text{GB/day}.
\]

**Equal average size is assumed solely for easy math**; real errors often carry extra detail fields and run larger. Measure `average_bytes` and `p95_event_bytes` per **individual group**.

### 14.2. Max Event Size Is a Technical Ceiling, Not the Mean

If every request emitted the **maximum 4096 bytes**, raw multiplication gives:

\[
86{,}400{,}000 \times 4096
= 353{,}894{,}400{,}000\ \text{bytes}
\approx 353.9\ \text{GB/day}.
\]

Do not budget solely at the ceiling if normal events are tiny, yet never ignore the ceiling because **an error wave can spike event sizes**. Use mean, p95/p99, max, events/request frequency, and peak traffic.

### 14.3. Illustrative Estimate Table

| Model | Requests/day | Assumed log events/day | Raw bytes/event | Raw log volume |
| --- | ---: | ---: | ---: | ---: |
| Unsampled | 86.4 million | 86.4 million | 900 B | 77.76 GB/day |
| Success 10%, errors 100%, 5% error | 86.4 million | 12.528 million | 900 B | 11.2752 GB/day |
| Unsampled, every event at ceiling | 86.4 million | 86.4 million | 4096 B | 353.8944 GB/day |

If errors emit 2–3 additional diagnostic events per request, add them too. Two layers emitting completion events in one service can also **double the records** in the table. Measure in practice by `event_name`/`service`.

### 14.4. Capacity Budget in Clear Units

An operational document should record:

```yaml
logBudgetExample:
  sourceEventFormat: "JSON Lines UTF-8, one event per line"
  maxEventBytesIncludingNewline: 4096
  targetAverageBytes: 900
  expectedRequestRateRps: 1000
  completionEventsPerRequest: 1
  sampledSuccessRatio: 0.10
  errorsSampleRatio: 1.00
  backendRetentionDays: 14
  measure:
    - logger_emitted_events_total
    - logger_dropped_events_total
    - log_event_size_bytes
    - log_queue_depth
    - collector_ingest_errors_total
```

This YAML is an **illustrative policy document**, not config for a specific logger. Metric names are suggested names needing mapping to real systems. Never conclude "14 days definitely complies with the law": retention must follow data governance/legal policies and actual risk classifications.

## 15. End-to-End Bounded Log Pipeline with Backpressure

```mermaid
flowchart LR
    A["API service<br/>allowlist + event size cap"]
    B["Bounded log queue<br/>drop/sample policy"]
    C["Collector/agent<br/>validate + secondary scrub"]
    D["Transport<br/>TLS + rate/size limits"]
    E["Log backend<br/>index + retention + RBAC"]
    F["Search, alert, export<br/>least privilege"]
    A --> B --> C --> D --> E --> F
    B --> M["Drop/queue metrics"]
    C --> M
    D --> M
```

### 15.1. At the Source

- Pick allowlisted fields.
- Validate types, enums, lengths, routes, correlation IDs.
- Serialize with a standard library; measure UTF-8 event bytes.
- Cap records/request and per-record size.
- Never buffer unboundedly when the log backend slows down.

### 15.2. At the Queue/Collector

- Bound queues by both event count and byte size, not just item count.
- When full: drop/sample/aggregate by priority policy and increment counters.
- Collectors enforce attribute count limits, event size limits, and parse-error guards.
- Never route raw "overflow" payloads to an unprotected dead-letter queue.
- Protect transport with TLS and dedicated credentials; never log those credentials.

### 15.3. At Storage and Dashboards

- Isolate access by environment/service/data classification; apply appropriate RBAC/ABAC.
- Define retention per data classification and legal requirements.
- Index only genuinely needed fields, avoiding raw dynamic fields.
- Block bulk exports or anomalous queries when policy requires.
- Audit **access/export** of sensitive logs.
- Enforce deletion/retention reduction once valid purposes expire.

**Short retention does not excuse logging a token.** If a secret leaks into logs, evaluate and revoke/rotate the credential, handle copies/snapshots, and assess impact rather than merely waiting for TTL expiry.

### 15.4. When Collectors or Backends Fail

For **diagnostic application logs**, policy can prioritize protecting the API: bounded queues, reduced sampling, dropping low-priority logs, and emitting counters via another monitoring channel. Monitor **drop rates and log lag** so operators know data is missing.

For **mandatory audit/compliance events**, options include durable outboxes, transactional queues, bounded retries, and operational alarms. If guaranteeing an audit before accepting a transaction is mandatory, model failure behavior explicitly; never claim a best-effort queue provides audit guarantees.

## 16. TypeScript Example: Building Allowlisted Events and Checking UTF-8 Bytes

The code below illustrates an **event-building layer before transport**, framework-agnostic. It intentionally **does not accept request bodies, raw URLs, headers, exception objects, or arbitrary payloads**.

### 16.1. Typed Event Model and Controlled Enums

```typescript
type Severity = "INFO" | "WARN" | "ERROR";
type Operation = "createOrder" | "getOrder";
type Route = "/v1/orders" | "/v1/orders/{orderId}";
type ErrorCode =
  | "VALIDATION_FAILED"
  | "UNAUTHORIZED"
  | "FORBIDDEN"
  | "ORDER_CONFLICT"
  | "INVENTORY_TIMEOUT"
  | "INTERNAL_ERROR";

interface CompletionInput {
  operation: Operation;
  route: Route;
  method: "GET" | "POST";
  status: number;
  durationMs: number;
  traceId?: unknown;     // External header must be verified.
  requestId: string;     // Generated from server-controlled source.
  errorCode?: ErrorCode; // Mapped from exception to cataloged code.
}

const MAX_EVENT_BYTES = 4096;
const SERVICE = "orders-api";
const ENVIRONMENT = "production";
const SERVICE_VERSION = "2026.11.27.2"; // From build/deployment config.
const SCHEMA_VERSION = 1;
```

TypeScript definitions alone are insufficient when data arrives from JSON, network, or unchecked runtime code; **runtime validation remains essential**. Union types help prevent developers from accidentally adding `request.body` to completion logs, though bad type assertions in application code can still bypass them.

### 16.2. Validating IDs Before Emitting Logs

```typescript
function normalizeTraceId(value: unknown): string | undefined {
  if (typeof value !== "string") return undefined;
  const id = value.toLowerCase();
  if (!/^[0-9a-f]{32}$/.test(id)) return undefined;
  if (id === "00000000000000000000000000000000") return undefined;
  return id;
}

function normalizeRequestId(value: string): string | undefined {
  // Example: server-generated ID, still validated at boundary.
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(value)) return undefined;
  return value;
}

function normalizeDurationMs(value: number): number | undefined {
  if (!Number.isFinite(value) || value < 0 || value > 1_000_000_000) {
    return undefined;
  }
  // Limit precision to avoid noise and overly long representations.
  return Math.round(value * 100) / 100;
}
```

If accepting `traceparent`, parse the **entire header per spec**, not merely grabbing the first 32 characters that resemble a trace ID. `normalizeTraceId` checks only an **already-extracted trace ID**. Request IDs should be generated by services/gateways with suitable randomness; charset validation alone does not prove an ID came from a trusted source.

### 16.3. Building Events and Measuring Post-Serialization

```typescript
interface SafeCompletionEvent {
  timestamp: string;
  severity: Severity;
  event_name: "http.server.request.completed";
  schema_version: number;
  service: string;
  environment: string;
  service_version?: string;
  operation: Operation;
  http_method: "GET" | "POST";
  http_route: Route;
  http_status: number;
  duration_ms?: number;
  trace_id?: string;
  request_id?: string;
  error_code?: ErrorCode;
  truncated?: boolean;
  truncation_reason?: "EVENT_BYTE_BUDGET";
}

function serializeJsonLine(value: SafeCompletionEvent): string {
  return JSON.stringify(value) + "\n";
}

function utf8Size(line: string): number {
  return Buffer.byteLength(line, "utf8");
}

function buildCompletionLogLine(input: CompletionInput): string | null {
  if (!Number.isInteger(input.status) ||
      input.status < 100 || input.status > 599) return null;

  const event: SafeCompletionEvent = {
    timestamp: new Date().toISOString(),
    severity: input.status >= 500 ? "ERROR" : "INFO",
    event_name: "http.server.request.completed",
    schema_version: SCHEMA_VERSION,
    service: SERVICE,
    environment: ENVIRONMENT,
    service_version: SERVICE_VERSION,
    operation: input.operation,
    http_method: input.method,
    http_route: input.route,
    http_status: input.status
  };

  const duration = normalizeDurationMs(input.durationMs);
  const trace = normalizeTraceId(input.traceId);
  const request = normalizeRequestId(input.requestId);
  if (duration !== undefined) event.duration_ms = duration;
  if (trace !== undefined) event.trace_id = trace;
  if (request !== undefined) event.request_id = request;
  if (input.errorCode !== undefined) {
    const allowedCodes: ReadonlySet<string> = new Set([
      "VALIDATION_FAILED", "UNAUTHORIZED", "FORBIDDEN",
      "ORDER_CONFLICT", "INVENTORY_TIMEOUT", "INTERNAL_ERROR"
    ]);
    if (allowedCodes.has(input.errorCode)) {
      event.error_code = input.errorCode;
    }
  }

  let line = serializeJsonLine(event);
  if (utf8Size(line) <= MAX_EVENT_BYTES) return line;

  // At ceiling: drop optional correlation/timing fields and mark trimmed.
  delete event.trace_id;
  delete event.request_id;
  delete event.duration_ms;
  event.truncated = true;
  event.truncation_reason = "EVENT_BYTE_BUDGET";

  line = serializeJsonLine(event);
  if (utf8Size(line) <= MAX_EVENT_BYTES) return line;

  // Schema invariant broken or misconfiguration:
  // transport must never receive an oversized JSON event.
  return null;
}
```

**The limit in code applies to post-serialization UTF-8 JSONL**, including the one-byte newline. The input event here already has fixed field names, so exceeding 4096 bytes practically happens only if code/config changes unexpectedly. It remains a **verification guard** worth keeping as the schema evolves.

### 16.4. Do Not Equate Logger Builders with Durable Transports

```typescript
interface BoundedLogTransport {
  tryEnqueue(line: string): boolean;
}

function recordCompletion(
  input: CompletionInput,
  transport: BoundedLogTransport
): void {
  const line = buildCompletionLogLine(input);
  if (line === null) {
    // Increment logger_dropped_events_total{reason="invalid_or_oversize"}
    // via a bounded-cardinality metric system.
    return;
  }

  const queued = transport.tryEnqueue(line);
  if (!queued) {
    // Increment logger_dropped_events_total{reason="queue_full"}.
    // Do not retry infinitely or dump the event into another log.
  }
}
```

`BoundedLogTransport` is a **conceptual interface**: real backends/SDKs must bound **queued events, queued bytes, flush policy, and error handling**. Do not replace it with unbounded `console.log` calls and claim backpressure exists. Drop counting must also avoid recursion through the failing logger itself.

### 16.5. If Safe Diagnostic Hints Are Truly Needed

Use **constant strings or enum catalogs** to produce `detail_hint`, e.g.:

```typescript
const SAFE_ERROR_HINTS = {
  INVENTORY_TIMEOUT: "Inventory dependency timeout",
  ORDER_CONFLICT: "Order uniqueness conflict",
  VALIDATION_FAILED: "Input validation rejected request"
} as const;
```

Do not slice the first 256 bytes of `exception.message` or `request.body` and assume it is safe. **Truncation is not redaction**: a 100-character access token can sit completely inside the kept slice.

If an audited and permitted diagnostic string exists, clip by **JSON-escaped UTF-8 size** and still check the whole event:

```typescript
function clipTrustedTextByJsonBytes(text: string, byteBudget: number): string {
  let result = "";
  // for..of iterates Unicode code points, never splitting a surrogate pair.
  for (const point of text) {
    const candidate = result + point;
    if (Buffer.byteLength(JSON.stringify(candidate), "utf8") > byteBudget) {
      break;
    }
    result = candidate;
  }
  return result;
}
```

This function **handles size only**; it does not verify privacy/sensitivity. Use it solely on text confirmed safe; never pass raw exceptions or caller-controlled content. For very large strings and tight budgets, repeated slicing/serialization has cost, so bound inputs/call sites and benchmark in real usage.

## 17. Structured Log Schema and Log Contract Testing

Log events also need schema/validation, much like API bodies. A compact schema can be expressed as:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example/log/http-request-completed-v1",
  "type": "object",
  "required": [
    "timestamp",
    "severity",
    "event_name",
    "schema_version",
    "service",
    "environment",
    "operation",
    "http_method",
    "http_route",
    "http_status"
  ],
  "properties": {
    "timestamp": {"type": "string", "format": "date-time"},
    "severity": {"enum": ["INFO", "WARN", "ERROR"]},
    "event_name": {"const": "http.server.request.completed"},
    "schema_version": {"const": 1},
    "service": {"type": "string", "minLength": 1, "maxLength": 64},
    "environment": {"enum": ["test", "staging", "production"]},
    "service_version": {"type": "string", "minLength": 1, "maxLength": 80},
    "operation": {"enum": ["createOrder", "getOrder"]},
    "http_method": {"enum": ["GET", "POST"]},
    "http_route": {"enum": ["/v1/orders", "/v1/orders/{orderId}"]},
    "http_status": {"type": "integer", "minimum": 100, "maximum": 599},
    "duration_ms": {"type": "number", "minimum": 0},
    "trace_id": {"type": "string", "pattern": "^[0-9a-f]{32}$"},
    "span_id": {"type": "string", "pattern": "^[0-9a-f]{16}$"},
    "request_id": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64,
      "pattern": "^[A-Za-z0-9_-]+$"
    },
    "error_code": {
      "enum": [
        "VALIDATION_FAILED",
        "UNAUTHORIZED",
        "FORBIDDEN",
        "ORDER_CONFLICT",
        "INVENTORY_TIMEOUT",
        "INTERNAL_ERROR"
      ]
    },
    "retryable": {"type": "boolean"},
    "outcome": {"enum": ["committed", "rejected", "unknown"]},
    "truncated": {"type": "boolean"},
    "truncation_reason": {"const": "EVENT_BYTE_BUDGET"}
  },
  "additionalProperties": false
}
```

**JSON Schema `format: date-time` is not automatically enforced as an assertion by every validator**; configure format validation explicitly if required. Also, the JSON Schema above **does not check** all-zero trace IDs, the relationship between `truncated` and `truncation_reason`, the 4096-byte UTF-8 JSONL limit, or PII/secret content. Those require additional logic/tests.

### 17.1. Why Does Log Schema Version Differ from API Version?

The API route may be `/v1/orders` while the log contract uses `schema_version: 1`. When the app adds API `/v2/orders`, event `http.server.request.completed` can still stay on log schema v1 if fields keep their meanings. Conversely, log schema version can increment when changing `duration_ms`/`http_status` even if the API wire contract is unchanged.

**Do not tie log version bumps to API versions.** Maintain separate versioning and migration policies for dashboards, alert rules, exporters, and data pipelines.

### 17.2. When Changing a Log Schema

- Adding optional fields may be compatible if collectors/dashboards are tolerant, yet index costs and PII risks still require review.
- Removing or renaming heavily queried fields (e.g., `http_status`) can break alerts/operational dashboards.
- Changing `duration_ms` from number to string breaks aggregation tools.
- Changing `http_route` from template to raw URL breaks cardinality and creates privacy risk.
- Raising max event size requires performance/cost/security review.

Log schema diffs should run alongside code review, without replacing runtime output tests and access/retention policies.

## 18. Observing the Health of the Logging System Itself

Having logs in an API does not mean you know **whether logs are actually being delivered**. Monitor the pipeline:

| Signal | Purpose |
| --- | --- |
| `logger_emitted_events_total` | How many events were produced after filtering/sampling |
| `logger_dropped_events_total{reason}` | How many events were dropped due to size/queue/rate/parse |
| `log_event_size_bytes` histogram | Average, p95/p99, max UTF-8 bytes |
| `log_queue_depth` and `log_queue_bytes` | Is the buffer nearing capacity? |
| `collector_ingest_errors_total` | Collector ingestion failures |
| `log_export_latency_ms` | Latency from emission to backend |
| `log_schema_validation_failures_total` | Fields/types violating schema |
| `log_redaction_policy_violations_total` | Tests/controls detecting disallowed data |

These names are **conceptual suggestions**, not mandatory attributes of OpenTelemetry or any backend. Choose **bounded-cardinality metric labels** (service, reason, standardized event name), never putting trace IDs or exception texts into labels.

### 18.1. Logger Failures Can Blind Investigations

If 50% of logs are dropped and dashboards only display the remaining 50%, on-call teams might falsely conclude "traffic dropped." Maintain counters/health signals **relatively independent of the failing pipeline** and alert when:

- Queues are persistently full.
- Collector ingestion errors rise.
- Oversized events or schema validation failures spike.
- Log delivery latency exceeds targets.
- Authz logs suddenly vanish while request denial rates rise.

Yet a "missing logs" alert can also be noisy due to sampling, low traffic, or collector outage; combine with **source/gateway metrics** to avoid misdiagnosing causes.

### 18.2. When Secret Leakage in Logs Is Suspected

Minimum response procedure:

1. **Stop the emission source** or apply source-side filters; do not keep logging raw secrets "for evidence."
2. Identify the data class, pipeline path, and potentially affected copies.
3. **Revoke or rotate exposed credentials** if usable secrets leaked.
4. Restrict access and exports; evaluate access audits and impact scope.
5. Handle deletion/retention and backups per policy/law, avoiding claiming full erasure if snapshots remain.
6. Add regression tests preventing the same data class from returning.

Never paste the leaked token/PII into tickets/chat to request investigation. Use incident IDs and approved, authorized channels.

## 19. Investigation Walkthrough: From Metric to Log Without Bodies

Suppose at 09:14 local time, the `5xx` rate for `POST /v1/orders` spikes after release `2026.11.27.2`. A caller supplies `X-Request-Id` from the response or support portal, without sending payload screenshots containing PII.

### 19.1. Step 1 — Isolate via Metrics

Operations inspects:

- `5xx` rate by `service`, `operation`, `service_version`.
- p95 latency of `createOrder` and the inventory dependency.
- Worker queue depth and DB/dependency status.
- Canary rollout timing relative to the incident.

No customer name, email, or SKU is needed to determine that **a release increased dependency failures**.

### 19.2. Step 2 — Locate One Request by Verified ID

Conceptual log query:

```text
service = "orders-api"
AND event_name = "http.server.request.completed"
AND request_id = "req_73fa4e20"
AND timestamp BETWEEN incident_start AND incident_end
```

Exact query syntax depends on the log backend. If `request_id` was not stored due to sampling/truncation, use trace ID or operation/time/version to find the **relevant set**, without inferring the request never happened.

### 19.3. Step 3 — Cross-Reference Trace and Dependency Event

```json
{
  "timestamp": "2026-11-27T02:14:04.080Z",
  "severity": "WARN",
  "event_name": "dependency.call.failed",
  "service": "orders-api",
  "dependency": "inventory",
  "operation": "reserveStock",
  "error_code": "INVENTORY_TIMEOUT",
  "duration_ms": 800,
  "trace_id": "9f0a4e9c5d6e7b8a0011223344556677"
}
```

From the event, the responder inspects the trace and spots the inventory timeout. If the order creation outcome is uncertain, query **business operation state** via an authorized tool rather than using logs as sole proof of commit.

### 19.4. Step 4 — Determine Consumer Action

With an HTTP `503` response, the client **must not assume** the server definitely did nothing. Per contract:

1. Retry with the **same idempotency key and same logical payload** if allowed by the operation and within retention.
2. If past retention or still unresolved, look up via business correlation on an authorized reconciliation endpoint.
3. Respect `Retry-After`/backoff and total retry budgets if specified.

Log events assist **diagnosis**; they do not replace the API's **idempotency and transaction state guarantees**.

### 19.5. Well-Grounded Investigation Conclusion

A solid report can state:

> Spike in `INVENTORY_TIMEOUT` on service version X post-rollout; affected requests saw `503` and high latency. Halted canary, reconciled transaction states via authorized backend, confirmed logger drops did not rise significantly. No raw payloads or credentials used in logs or reports.

Never conclude "no orders were created" **merely because no success event was found**. Sampling, queue drops, eventual consistency, and crashes can all leave some logs absent.

## 20. Testing Log Contracts: Schema, Privacy, Bytes, and Operations

The tests below should use a **mock logger sink with a bounded queue**, synthetic HTTP requests, and fake secret sample data **carrying no real value**. When verifying fields are not logged, create **sentinel strings** and assert they **do not appear in any byte of output**, including logger fallbacks, stderr, telemetry exporters, and failure paths.

### 20.1. Schema, Fields, and Correlation

| ID | Test condition | Expected |
| --- | --- | --- |
| LOG-01 | Request completion `201` | One schema-valid event, `http_status=201` |
| LOG-02 | Timestamp upon request completion | Valid RFC 3339 UTC with offset |
| LOG-03 | `duration_ms` field | Numeric, not string, non-negative |
| LOG-04 | Event missing `event_name` | Schema validation blocks or controlled fallback |
| LOG-05 | Event has unknown field like `request_body` | `additionalProperties: false` catches it |
| LOG-06 | Change `http_status` to `"500"` | Test detects type drift |
| LOG-07 | Valid `operation` | Name from stable catalog, no raw ID |
| LOG-08 | `http_route` uses path template | No resource ID or query string logged |
| LOG-09 | Unmatched route request | `http_route` normalized to a finite value |
| LOG-10 | Valid 32-hex Trace ID | Normalized and stored per policy |
| LOG-11 | All-zero Trace ID | Rejected as valid trace ID |
| LOG-12 | Wrong length/charset Trace ID | Ignored or fresh context created per policy |
| LOG-13 | Valid server Request ID | Present in event if budget allows |
| LOG-14 | Client sends Request ID with newline | Never enters log verbatim |
| LOG-15 | Client sends huge Request ID | Rejected/normalized/reissued, within budget |
| LOG-16 | `service_version` changes post-rollout | Field reflects deployment metadata, not caller |
| LOG-17 | `5xx` response | Severity/error code per policy, no raw exception |
| LOG-18 | Routine `404` response | Severity matches taxonomy, no useless error storm |

### 20.2. Sensitive Data and Log Injection

| ID | Test condition | Expected |
| --- | --- | --- |
| LOG-19 | `Authorization` header with sentinel token | Sentinel appears in zero log outputs |
| LOG-20 | `Cookie`/`Set-Cookie` header with sentinel | Never logged |
| LOG-21 | Query has `access_token`/`api_key` | Raw URL/query never logged |
| LOG-22 | Signed URL with signature in query | Full URL with secret never logged |
| LOG-23 | Request body with fake email/address/name | Completion log contains none of those values |
| LOG-24 | Response body with fake payment data | Never serialized into logs |
| LOG-25 | Exception message contains fake token | Only safe error code mapped; message not logged |
| LOG-26 | Upstream HTTP error returns full body | Raw upstream response not logged |
| LOG-27 | Raw `User-Agent` contains CR/LF injection | No fake log lines or overwritten reserved keys |
| LOG-28 | Request tries to set field key `severity` | Caller cannot control log field names |
| LOG-29 | GraphQL variables contain fake secret | Variables never dumped |
| LOG-30 | Multipart filename contains sensitive info | Verbatim filename not logged |
| LOG-31 | Secret attached to custom exception properties | Serializer does not walk/serialize exception object |
| LOG-32 | HMAC-derived pseudonym | Source ID/key not logged; proper permissions/retention |
| LOG-33 | Unkeyed PII hash proposed | Security review rejects treating it as anonymous by default |
| LOG-34 | Debug off by default | No hidden full-body debug logs |
| LOG-35 | Time-bounded runtime debug enabled | Still obeys allowlist/privacy policy; config audited |

### 20.3. Size, Unicode, and Truncation

| ID | Test condition | Expected |
| --- | --- | --- |
| LOG-36 | Short ASCII event | UTF-8 byte count matches post-JSON serialization |
| LOG-37 | Safe text field with Vietnamese | Byte length not calculated via `string.length` |
| LOG-38 | Safe text field with emoji | Never split mid-UTF-8 code point |
| LOG-39 | Safe text field with newline/quote/backslash | Measured post-JSON escaping; JSONL parses cleanly |
| LOG-40 | Event exactly 4096 bytes per policy | Accepted if limit is `<=4096` |
| LOG-41 | Event 4097 bytes | Optional fields trimmed/fallback/dropped per rule |
| LOG-42 | Event with many attributes | Only allowlisted fields and field-count budget |
| LOG-43 | Oversized JSON event | Never slice raw bytes of whole JSON and emit corrupt record |
| LOG-44 | Event exceeds budget yet has optional fields | Drop optional, set `truncated=true`, keep valid JSON |
| LOG-45 | Minimal fallback still exceeds budget | Drop event, increment bounded drop counter |
| LOG-46 | Detail clipped | No raw discarded content in a second log |
| LOG-47 | Request body omitted per policy | Not mislabeled `truncated=true` |
| LOG-48 | Serializer hits cyclic object/`BigInt` | Service does not crash or dump object to stderr |
| LOG-49 | Exporter adds envelope | Exporter enforces own size limit, not relying only on internal 4096 bytes |
| LOG-50 | Compressed payload small yet raw JSON event huge | Enforce raw event budget before content encoding |

### 20.4. Sampling, Capacity, Storage, and Incidents

| ID | Test condition | Expected |
| --- | --- | --- |
| LOG-51 | Completion successes sampled 10% | Counters and dashboards state sampling policy |
| LOG-52 | `5xx` traffic burst | Bounded rate/queue, does not exhaust RAM |
| LOG-53 | Log queue full | Drop/counter per priority policy, never blocks indefinitely |
| LOG-54 | Collector returns errors/unreachable | Diagnostic logging falls back per policy, alert metrics emit |
| LOG-55 | Mandatory audit log access | Best-effort sampled logger not used as audit system |
| LOG-56 | Single request emits gateway + service events | Dashboards do not count both as two incoming requests |
| LOG-57 | Adding `trace_id` as metric label | CI/review catches high-cardinality label |
| LOG-58 | Raw URL with order ID used as route label | Rejected |
| LOG-59 | Query log by `request_id` | Only authorized users can view within retention window |
| LOG-60 | Log retention expires | Data processed/deleted per policy and copies managed |
| LOG-61 | Logs exported to secondary system | Projections and permissions do not widen beyond policy |
| LOG-62 | Sentinel token appears in logs due to regression | Alert, rotate/revoke secret, and incident workflow |
| LOG-63 | Change `duration_ms` field to string | Compatibility tests catch dashboard/alert breakage |
| LOG-64 | Trace sampled out yet completion log remains | Investigation does not conclude request never occurred |
| LOG-65 | Diagnostic events partially dropped | Logger drop metric/health indicator reflects it |
| LOG-66 | Traffic increases 10x | Average/p95 size forecasts and queue/storage guards hold |
| LOG-67 | Process stdout blocked | Bounded transport does not accumulate RAM endlessly |
| LOG-68 | Operator requests raw body to debug | Policy blocks unauthorized full-body logging |
| LOG-69 | Analyze 5xx by service version | Query structured fields, not regex on exception messages |
| LOG-70 | Caller tries to set arbitrary `event_name` or `error_code` | Only application-decided enum/allowlist accepted |

**Each row is a test objective.** To implement, provide test fixtures, fault triggers, assertions on **real outputs at source/collector/storage**, and ensure sentinels are never exported to unauthorized locations. Never run "redaction tests" with real credentials or PII.

### 20.5. Testing Size at the Right Layer

If a logger builds 4090 JSON bytes plus a 1-byte newline, policy size is **4091 bytes**, not 4090. If an exporter wraps it in an OTLP envelope with resource attributes, total transport bytes can be larger. Tests must specify:

```text
Application event limit  = bytes(JSON.stringify(event) + "\n")
Exporter payload limit   = bytes(after exporter framing/envelope)
Storage size             = actual stored/indexed size, measured separately
```

Never use gzipped size to prove a **raw JSON event** is under 4096 bytes. A repetitive large event can compress well while still exhausting parser and heap resources.

## 21. Acceptance Criteria in Given–When–Then Format

```text
AC-LOG-01: Completion log suffices for investigation
Given request POST /v1/orders has been routed to createOrder
When  response completes with status 201
Then  a request completion event is emitted per policy
And   it includes timestamp, event name, service, operation, route, status
And   duration is numeric and valid correlation IDs are preserved if present
And   event conforms to schema and contains no request/response body

AC-LOG-02: Credentials do not leak into logs
Given request contains sentinel bearer token, cookie, and fake API key
When  request succeeds or is rejected at gateway/service
Then  zero log/export outputs contain the sentinel strings
And   event contains only status, error code, and allowlisted metadata
And   no debug fallback automatically logs raw headers

AC-LOG-03: User data is not logged by default
Given request body contains fake name, email, phone, and address
When  createOrder returns 422 VALIDATION_FAILED
Then  log records operation, http_status, and appropriate error_code
And   no body/PII data appears in event or exception detail
And   error code suffices for consumer support classification

AC-LOG-04: Event byte cap
Given raw JSONL event budget is 4096 UTF-8 bytes including newline
When  builder prepares an event exceeding budget
Then  builder drops optional fields/truncates safe fields per policy
And   final JSON line is always parseable and <= 4096 bytes
And   truncated flag accurately describes the reduction
And   raw discarded data is not written elsewhere

AC-LOG-05: Unicode and escaping counted accurately
Given approved dynamic safe field contains Vietnamese, emoji, newlines
When  builder checks length limit
Then  UTF-8 bytes are counted after JSON escaping
And   no split occurs inside a UTF-8 code point
And   result remains a valid JSON object on one JSONL record

AC-LOG-06: Trace context is not blindly trusted
Given caller sends malformed, long, or CRLF-containing trace ID/request ID
When  gateway/service receives request
Then  IDs are rejected/normalized/regenerated per policy
And   logs contain no raw untrusted identifiers
And   caller cannot overwrite severity/event_name/service fields

AC-LOG-07: Overloaded log pipeline does not break the API
Given log backend is unresponsive and bounded queue reaches capacity
When  API continues handling normal requests
Then  diagnostic logs are dropped/sampled per policy with metrics counted
And   no unbounded queue memory growth or recursive logging occurs
And   business/audit guarantees if any are handled in a separate pipeline

AC-LOG-08: Do not confuse samples with total traffic
Given success completion logs are sampled per policy
When  dashboards show official request/error rates
Then  appropriate metrics sources or explicit estimation methods are used
And   log event counts are not treated as actual request totals
And   panels disclose sampling and log-drop limitations

AC-LOG-09: Queries do not expose unauthorized information
Given two teams have different log access permissions
When  one team queries production logs or exports data
Then  permissions by environment/service/data classification are enforced
And   forbidden fields or out-of-retention data cannot be viewed
And   sensitive exports/accesses are audited as required

AC-LOG-10: Log schema evolves under control
Given alerts and dashboards depend on duration_ms being a number
When  producer changes this field in a release
Then  schema diff/contract tests detect the risk
And   rollout uses versioning/migration before breaking consumers
And   no dynamic raw URLs or new PII fields appear

AC-LOG-11: Incident investigation without raw bodies
Given createOrder returns 503 due to inventory timeout
When  responder uses operation, timestamp, version, and trace ID
Then  dependency error_code and failing area are identified
And   commit state is reconciled via authorized business API when needed
And   logs are not used as absolute proof of transaction state

AC-LOG-12: Detecting secret leaks in logging
Given integration tests detect a sentinel secret in collector output
When  regression gate runs
Then  release is blocked and the logging source is fixed
And   any real secret incident is handled via revoke/rotation process
And   raw secrets are not copied into reporting tickets/chats
```

## 22. Practice Scenarios and Solutions

### Scenario A — "Dump the whole request to debug faster"

A developer writes `logger.error({request, error})` when `POST` returns `500`. `request` contains `Authorization`, `Cookie`, and shipping details.

**Solution:** Stop logging raw request/exception objects. Use an allowlist of route template, method, status, duration, error code, and correlation ID. Add sentinel tests for headers, bodies, and nested exceptions; assess logged secrets and execute incident policy if needed.

### Scenario B — "Masking `password` is enough"

The team's redactor deletes the `password` key from the body yet still logs `Authorization`, `X-Partner-API-Key`, and signed URLs.

**Solution:** Shift to **allowlist-first**, avoiding raw headers/URLs/bodies; collector redactors are only a backup layer. Inventory all paths through which secrets can enter logs and test at source/gateway/exporter.

### Scenario C — "It's JSON, so it's automatically safe"

A raw `User-Agent` containing newlines is written in syntactically valid JSON, yet carries an employee email inside.

**Solution:** JSON escaping reduces log injection yet **does not remove PII**. If no approved use case exists for full `User-Agent`, do not log it; if browser category is needed, derive a normalized bounded value (e.g., `client_family` from an allowlist).

### Scenario D — "Log full request URLs to see which endpoint is slow"

The log store receives `/v1/orders/ord_1042?customerEmail=...` under `http_route`, and dashboards group by URL.

**Solution:** Log the path template `/v1/orders/{orderId}` obtained from the router. Never put IDs/queries in route labels; use request/trace IDs to cross-reference when authorized. Even a URL-encoded query parameter can still be PII.

### Scenario E — "Client generates a 1 MiB request ID"

The gateway copies the caller's `X-Request-Id` into every log and response header.

**Solution:** Validate length/charset, generate a new ID when invalid; prevent callers from overwriting reserved log metadata. Add max bytes/event and request header limits at ingress. The ID also does not prove the caller is authenticated.

### Scenario F — "Gzip is only 200 bytes, so the raw log isn't big"

An event has 500 KiB of repetitive raw JSON, compressing to 200 bytes with gzip. The team wants to remove the max event size limit.

**Solution:** Application log byte caps must measure **raw UTF-8 JSON** post-serialization, prior to compression; CPU/heap/parsers still burn resources. Compression does not replace field filtering and record limits.

### Scenario G — "Slice the first 4096 bytes of JSON to fit quota"

The slice ends mid-emoji or before `}`, making collectors unable to parse it.

**Solution:** Never slice serialized JSON. Reduce **safe optional fields** first, re-serialize; preserve `truncated`/reason and emit a bounded minimal event if needed. Test exact boundaries 4096/4097 bytes after JSONL encoding.

### Scenario H — "Keep the first 100 bytes of a redacted exception message"

The exception contains an 80-character bearer token. After slicing, the entire token remains intact.

**Solution:** **Truncation is not redaction.** Do not admit raw exception text into application logs. Map exceptions to `error_code` and fixed safe hints; store stacks under strict controls in separate environments only when approved.

### Scenario I — "Compute RPS by counting completion logs after sampling"

After turning on 10% success sampling, the RPS dashboard drops 90% and on-call thinks the app lost traffic.

**Solution:** Use HTTP request metrics with appropriate collection policies to calculate RPS/error rates. If analyzing sampled logs, display the sampling ratio and bounded estimates; never treat log counts as total requests.

### Scenario J — "Every layer logs the same exception"

Gateway, controller, service, and repository all log full stack traces for a single timeout, quadrupling log volume during an incident.

**Solution:** Establish **one completion event** at ingress or a representative service plus bounded dependency events when helpful; avoid repeated catch-and-log across layers. Filter by source when counting requests. Stack traces must not be dumped by default.

### Scenario K — "Use Trace ID as a metric label"

Operations adds `trace_id` as a label on `requests_total` to look up individual requests.

**Solution:** Trace IDs have near-per-request cardinality; metric time series explode. Keep trace IDs in log/trace stores with search and appropriate access; metrics only use finite labels such as operation/status class/service.

### Scenario L — "Hashing emails with SHA-256 eliminates PII"

A system logs `sha256(email)` on every event and claims it is "anonymized."

**Solution:** Emails are vulnerable to dictionary attacks, and hashes still link behavior. Ask first if an identifier is needed; if so, evaluate keyed HMAC/domain separation/retention/permissions while treating pseudonymous data as still needing protection.

### Scenario M — "When logging backend fails, API returns 500"

The API creates an order successfully yet tries to send logs synchronously; a log backend timeout makes the request return `500`.

**Solution:** For diagnostic logs, use a bounded async pipeline with drop/metrics per policy so logging never breaks business paths. For **mandatory audit events**, design durable transactions/outboxes and dedicated failure behavior rather than sharing a best-effort logger.

### Scenario N — "No success event found, so the transaction must not have committed"

A customer reports a timeout; logs show only `503`, yet the idempotency store shows the order committed.

**Solution:** Logs can be missing due to sampling, queue drops, or process crashes. Reconcile via authorized business state/idempotency results. During incidents, mark `outcome=unknown` until verified, rather than declaring "not committed" from missing logs.

### Scenario O — "Leave full-body production debug logging on indefinitely"

A hard incident leads the team to turn on request/response body debug logging and forget to turn it off.

**Solution:** Never let debug mode bypass data minimization. Elevated diagnostics must have scope, approval, TTL, bounded size, sampling, and access controls. Prefer safe error codes/traces. Genuine need for sensitive data must follow a dedicated controlled channel.

### Scenario P — "Deleting logs after 14 days is enough when a token leaked"

A real token gets written to logs, so the team lowers retention from 30 to 14 days.

**Solution:** The token already traversed collectors, indexes, exports, and copies. Stop the source, revoke/rotate the secret, assess access/copies, restrict permissions, and execute incident response. Retention periods **do not render leaked tokens harmless**.

### Scenario Q — "Changed `duration_ms` to string yet dashboards keep running"

A refactor converts `duration_ms` from `72.4` to `"72.4"`; dashboards can no longer sum/average it even though API requests still succeed.

**Solution:** The log schema is a contract with **operational tooling as consumers**. Use typed validation and schema diff/contract tests, versioning/migrating before breaking dashboards/alerts. Do not test only HTTP endpoints.

### Scenario R — "Store `orderId`, email, and raw exceptions so support can search fast"

The organization wants support staff to read all logs to find orders by email, even though the log store has broad scope.

**Solution:** Separate **role-restricted business lookup tools** from the log store. Let support look up orders through a controlled API, logging minimal request ID/operation/error codes. If separate audit needs exist, use audit events with policy-defined retention and RBAC instead of copying emails into every log.

## 23. Checklist for Designing and Operating API Logging

1. **Purpose:** What is each logged event for, and does it have an owner and consumers?
2. **Format:** Using structured objects/JSONL with a stable schema and version?
3. **Timestamp:** Explicit timezone/offset, independent of server local time?
4. **Taxonomy:** Do `event_name`, `severity`, `error_code` come from finite catalogs?
5. **Context:** Are `service`, `environment`, `service_version`, and `operation` clearly meaningful?
6. **HTTP:** Logging method, route template, status, duration accurately; omitting raw path/query?
7. **Correlation:** Trace/request IDs generated/validated, length-bounded, and not used as credentials?
8. **Trust boundary:** Clients unable to overwrite reserved fields or force arbitrary sampling?
9. **Sensitive data:** `Authorization`/API keys/cookies/passwords/private keys never logged?
10. **PII:** Names, emails, phones, addresses, payment info, and business secrets omitted by default?
11. **Exceptions:** Raw request/error objects not logged; stacks/messages governed by separate policy?
12. **Allowlist-first:** Builders pick approved fields rather than blocklisting secret keys?
13. **Multi-layer redaction:** Source is primary defense, collector/exporter is backup?
14. **Pseudonymization:** If using hashed IDs, are threat model, key management, retention, and legal compliance covered?
15. **Log injection:** Dynamic strings/field names cannot break JSONL or forge events?
16. **Data types:** Status/duration numeric, valid timestamps, clear optional/null semantics?
17. **Event size:** Defined where UTF-8 bytes are measured and whether trailing newline is included?
18. **Truncation:** Safe fields trimmed pre-serialization, never slicing raw JSON, with `truncated`/reason?
19. **Fallback:** Oversized/unserializable events handled without dumping raw content?
20. **Attribute count:** Limits enforced on field counts and dynamic value lengths?
21. **Cardinality:** Route templates/error codes bounded; no raw URLs or trace IDs as metric labels?
22. **Sampling:** Policy per event/severity; SLO metrics not skewed by sampling?
23. **Rate limits:** Log event rates/queue sizes/bytes bounded during traffic or error spikes?
24. **Availability:** Logging backend outages do not break normal business requests?
25. **Audit:** Mandatory events separated from best-effort diagnostics with dedicated integrity/delivery policies?
26. **Transport/storage:** TLS, access control, encryption, index design, and export permissions reviewed?
27. **Retention:** Aligned with data classification and actual regulations, covering backups/exports?
28. **Log access:** Access/export audited under least-privilege principles?
29. **Cost:** Estimated events/day, avg/p95 bytes, sampling, replication/indexing, and peaks?
30. **Pipeline metrics:** Monitoring drops, queue depth/bytes, ingest errors, schema violations, and latency?
31. **Incidents:** Runbooks exist for collector outages, missing logs, and leaked credentials?
32. **Tests:** Synthetic sentinel checks covering headers/bodies/queries/exceptions/collectors?
33. **Boundary tests:** Exact byte limits, UTF-8/emoji/escaping, dynamic IDs, and oversized events tested?
34. **Compatibility:** Dashboards/alerts/SDKs covered by contract tests when log schemas/field names/types change?
35. **Releases:** Changes to logging config, debug modes, retention, or permissions require approval and rollback?

## Key Takeaways

**Structured logs are an operational contract, not a copy of requests/responses.** Fields like `event_name`, `operation`, `http_status`, `duration_ms`, and correlation IDs make incident search systematic—yet only when **types, names, semantics, and emission sources are controlled**. Customer names, tokens, request bodies, raw URLs, and exception texts generally **do not belong** in completion logs.

Design **allowlists at the source**, enforce sensitive-data policies, and bound **serialized UTF-8 bytes** before emitting logs. When over budget, drop or trim **only safe fields**, preserving valid JSON and truncation markers; never slice raw byte segments or confuse truncation with redaction. Combine event budgets with sampling, bounded queues, drop-tracking metrics, retention, and proper permissions to protect the API even when the log backend fails.

A good observability system is one that answers **which request failed, at which layer, on which version, with what impact, and where to investigate next**—while **never leaking data, causing runaway logging costs, or turning an observability failure into an API outage**.
