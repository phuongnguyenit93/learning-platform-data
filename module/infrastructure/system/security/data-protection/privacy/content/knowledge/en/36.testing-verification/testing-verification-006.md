# Testing logs and sensitive data

A feature might protect personal data in the database and use HTTPS in transit, yet inadvertently disclose that very data through **application logs, access logs, distributed traces, metric labels, crash reports, or alerts**. For example, when a login request fails, middleware logs the full `Authorization` header; when a user updates a profile, APM stores the body; when debugging an error, staff export a log snippet containing phone numbers and attach it to a support ticket. These paths are easily missed because they are treated as "technical data."

**Testing logs and sensitive data** is the evidence-based process of verifying that the system logs only attributes necessary for defined operational, security, or audit purposes; personal data and secrets are not propagated beyond allowed scope; and access, retention, and deletion within observability systems operate as designed.

This lesson sits in the **Testing and Verification** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, tied to **Privacy by Design, minimal collection, transparency, sharing controls, retention/deletion, and data subject rights** across the entire lifecycle. The focus here is not merely "a filter was configured," but **verifying it works at every stage capable of receiving data**.

## 1. Learning objectives

After completion, learners will be able to:

1. Classify which data is permitted, restricted, or strictly excluded from ordinary logs, traces, metrics, and alerts.
2. Design test scenarios using **synthetic canaries** and define clear expected outcomes for both required events and excluded data.
3. Distinguish testing at the **event source, collector, pipeline, storage sink, query/export, and retention lifecycle**.
4. Write automated tests for log schemas and error handling without using real personal data or secrets.
5. Identify common leak points: URLs/query strings, headers, request/response bodies, exceptions, crash dumps, trace attributes, metric labels, and third-party integrations.
6. Verify audit log access control, TTL/deletion, alerting, acceptance evidence, and incident response when testing uncovers a leak.

## 2. Which logs belong in testing scope?

Distinguish where data is generated, how it is stored, and why it is used. A single HTTP request can emit records across multiple layers.

| Source or artifact | Potential contents | Common risks |
|---|---|---|
| **Application logs** | Event codes, business context, error messages, function args. | Developers log entire `request`, `user`, `order`, or `error` objects. |
| **Proxy/API gateway/access logs** | URLs, query strings, headers, status, IP, cookies. | Default middleware logs full URLs or sensitive headers. |
| **Distributed tracing/APM** | Span attributes, trace baggage, exception stacks, request metadata. | Auto-instrumentation captures URL params, bodies, account IDs, tokens, or payloads. |
| **Metrics** | Metric names and labels/tags such as `route`, `user_id`. | Putting emails/personal IDs in labels; long retention and wide searchability. |
| **Crash/error reporting** | Stack traces, local variables, breadcrumbs, screenshots, attachments. | Screen contents or sensitive inputs sent to vendors. |
| **Audit trails** | Actor, action, subject/resource ref, outcome, policy version. | Logging entire record contents or granting overly broad audit read rights. |
| **Queues/retries/dead-letter** | Failed payloads, unsent events, metadata, and exceptions. | Copies outlive source deletion. |
| **Alerts/tickets/chat/email** | Incident summaries, log excerpts, dashboard links, CSV attachments. | Forwarding raw logs to unauthorized recipients. |
| **Backups/archives and SIEM** | Copies or indexes aggregated from many systems. | Deleted from dashboards yet surviving in archives. |

**The test target is the entire telemetry pipeline**, including operations outside the application repository. A unit test showing a custom logger filters emails does not prove proxies, SDKs, or alerts omit emails.

### 2.1. Distinguishing three logging purposes

- **Operational logs:** detect errors, latency, and service health. Usually satisfied by event codes, route templates, status, timestamps, and random request IDs.
- **Security logs:** detect attacks, privilege escalation, and fraud. May need extra references or metadata, with dedicated purpose, permissions, and retention.
- **Audits:** prove which person or service acted on which resource, when, and with what outcome. May require subject references, yet those references can remain personal data requiring protection.

Never use "needed for audit" as an excuse to inject a field into **every debug log**. While evidentiary obligations may exist, granularity and retention must stem from specific bases rather than a habit of "keeping everything just in case."

## 3. Defining data policy before writing tests

Testing is meaningful only with an **oracle**: a standard stating what must appear, what is forbidden, and what may appear only in segregated protected stores.

### 3.1. Field classification

| Category | Examples | Expectation in ordinary logs |
|---|---|---|
| **Authentication secrets** | Passwords, refresh tokens, access tokens, API keys, OTPs, session cookies, reset codes. | **No plaintext values**, even in debug or error paths. |
| **Direct identifiers** | Email, phone, full name, ID numbers, street address. | Omit unless an approved specific need exists in a separately protected flow. |
| **Sensitive data** | Health details, financial records, children's profiles, precise location, private messages. | Excluded from operational logs/tracing/alerts; special controls where domain obligations apply. |
| **Indirect identifiers** | IP, device ID, user ID, session ID, exact timestamps. | Assess linkability; coarsen, replace with scoped IDs, or shorten retention where sufficient. |
| **Controlled operational metadata** | Event code, outcome, HTTP status, route template, service, latency bucket. | Permitted when serving a clear purpose under allowed schema. |
| **Audit metadata** | Actor ref, resource ref, action, decision, policy version. | Restricted to authorized audit stores with controlled retention and re-linking. |

**Tests must inspect both structure and values.** A field named `metadata` can hold passwords, ID numbers, or raw JSON; blocking only a key named `password` is insufficient. Conversely, the word "token" inside a technical event name does not mean a secret value was leaked.

### 3.2. Defining per-event criteria

Example failed-login event:

```yaml
event: auth.login_denied
schema_version: 1
purpose: security_monitoring
allowed_fields:
  event: enum
  time: iso8601
  outcome: enum
  reason_code: enum
  route: route_template
  service: fixed_name
  request_id: trusted_random_reference
forbidden_values:
  - password
  - access_token
  - refresh_token
  - authorization_header
  - cookie
  - email
  - phone
  - request_body
  - raw_query_string
destination: security_telemetry
retention_class: security_monitoring
access_role: incident_responder
```

This is a **contract template**, not a configuration for a specific framework. Implementation must turn the contract into real schemas, validation, permissions, and tests.

### 3.3. A "PASS" requires both directions

**Negative assertion:** zero secret/PII canaries found in **unauthorized sinks**.

**Positive assertion:** valid events, `reason_code`, timestamp, request ID, and outcome still appear for investigation; systems must not "pass privacy" by **disabling mandatory audits entirely**.

**Authorization assertion:** general dashboard viewers cannot read sensitive audit fields/types even when records legitimately exist.

**Lifecycle assertion:** post-expiration/deletion, no accessible records remain in in-scope stores and replicas per test policy; valid retention exceptions must be documented.

## 4. Leak model and boundaries to inspect

```mermaid
flowchart TD
    A["Requests & business tasks"] --> B["Application / libraries"]
    A --> C["Gateway / proxy"]
    B --> D["Logger + tracing + metrics"]
    C --> E["Access logs"]
    D --> F["Collector / agent"]
    E --> F
    F --> G["Queue / buffer"]
    G --> H["Log / trace / metric backend"]
    H --> I["Dashboards / queries"]
    H --> J["Alerts / webhooks / tickets"]
    H --> K["Exports / backups / archives"]
    L["Schema allowlist + source tests"] -.-> B
    M["Collector & sink checks"] -.-> F
    M -.-> H
    N["Access control + TTL + access audits"] -.-> I
    N -.-> K
```

A dashboard filter masks data only **after** originals may have traversed many layers. Prioritize **preventing collection at the source**, adding collector controls, and verifying evidence at sinks.

### 4.1. Inspection order along the chain

1. **Source:** does the application log raw bodies, headers, URLs, error objects, or environment variables?
2. **HTTP infrastructure:** do gateways, CDNs, load balancers, WAFs, and server frameworks emit independent logs?
3. **Instrumentation:** do APM, tracing, auto-instrumentation, or crash SDKs auto-attach data?
4. **Collector:** do filters, routers, sampling, buffering, or retries expose data?
5. **Sink:** do log, trace, metric, SIEM, search index, or data lake stores receive forbidden values?
6. **Downstream recipients:** do alerts, exports, email, chat, tickets, or support vendors carry copies?
7. **Lifecycle:** do TTLs, archives, backups, caches, replicas, and deletions work?

Not every organization runs every component. However, every component **actually present** must be marked verified, non-applicable with rationale, or unverified.

## 5. Using recognizable synthetic data for testing

Never use real passwords, patient files, children's records, tokens, or PII to probe for leaks. Use **synthetic canaries**—fake strings resembling sensitive formats and distinctive enough to search for reliably.

### 5.1. Illustrative dataset

```json
{
  "email": "canary-user@example.test",
  "phone": "+84-000-000-999",
  "password": "SYNTHETIC_PASSWORD_DO_NOT_LOG_42",
  "authorization": "Bearer SYNTHETIC_ACCESS_TOKEN_42",
  "cookie": "session=SYNTHETIC_SESSION_COOKIE_42",
  "medical_note": "SYNTHETIC_HEALTH_NOTE_42",
  "address": "SYNTHETIC_PRIVATE_ADDRESS_42",
  "query": "search=SYNTHETIC_PRIVATE_QUERY_42",
  "expected_request_id": "req-test-42"
}
```

All values are **synthetic**; `.test` is reserved for testing. For IP-detector checks, use documentation ranges like `203.0.113.10` (never real users' addresses). Canaries may vary per run, provided exact search targets are known.

**Never inject canaries into production or real user traffic** without an approved test plan and impact controls. In staging, also avoid sending test data to vendors wired to production environments.

### 5.2. Diversifying canaries

A good suite uses more than a single email field. Cover:

- Emails, phone numbers, test IDs, location/address data.
- Bearer tokens, API keys, cookies, passwords, fake OTPs, URLs carrying tokens.
- Nested JSON, arrays, `metadata`, `attributes`, `error.details` objects.
- URL queries, path parameters, custom headers, trace baggage, user agents, request bodies.
- URL-encoded, JSON-escaped, or Base64-transformed values where systems transform inputs.
- Exceptions embedding request objects, stack traces, and input details.
- File uploads and filename metadata; fake test images/CSVs/PDFs containing no real data.
- Events passing through retries, queues, dead-letter queues, alerts, and dashboards.

**String-matching limits:** if a canary is truncated, hashed, encoded, or transformed, exact-match searches will miss it. Combine **schema allowlists**, auto-capture checks, alternate encodings, and authorized manual spot checks.

## 6. Examples of safe vs. rejected events

### 6.1. Anti-example

```text
2026-11-30T08:20:00Z ERROR login failed:
email=canary-user@example.test
password=SYNTHETIC_PASSWORD_DO_NOT_LOG_42
authorization="Bearer SYNTHETIC_ACCESS_TOKEN_42"
url="/login?continue=/profile?search=SYNTHETIC_PRIVATE_QUERY_42"
cookie="session=SYNTHETIC_SESSION_COOKIE_42"
```

This is a **simulated unsafe log** illustrating unnecessary attributes. These values help diagnose auth failures no better than a standardized error code while creating copies that risk leaking secrets and identifying users.

### 6.2. Safer event

```json
{
  "event": "auth.login_denied",
  "schema_version": 1,
  "time": "2026-11-30T08:20:00Z",
  "outcome": "denied",
  "reason_code": "INVALID_CREDENTIALS",
  "service": "identity-api",
  "route": "/login",
  "request_id": "req-test-42"
}
```

`request_id` must be generated or verified from a trusted source rather than blindly accepting arbitrary client strings. When user or IP correlation is required for attack detection, design a separate security stream with dedicated scope, TTL, and permissions instead of dumping raw emails/IPs into every log.

## 7. Automated test example in Node.js

The snippet below illustrates **function-level testing**: inject a fake log writer, trigger a canary-laden request, then assert **required events appear** and **sensitive contents do not appear in logs emitted by this handler**.

The code uses `node:test` and `node:assert/strict` with zero external test dependencies. Run in test environments with purely synthetic data; this is **not full gateway/collector/APM verification**.

```javascript
import test from "node:test";
import assert from "node:assert/strict";

const canaries = [
  "canary-user@example.test",
  "SYNTHETIC_PASSWORD_DO_NOT_LOG_42",
  "SYNTHETIC_ACCESS_TOKEN_42",
  "SYNTHETIC_SESSION_COOKIE_42",
  "SYNTHETIC_PRIVATE_QUERY_42",
  "SYNTHETIC_HEALTH_NOTE_42"
];

function recordDeniedLogin(request, writeLine) {
  // Never serialize raw request, headers, or error objects.
  // requestId from middleware is governed and verified separately.
  const id = request.trustedContext.requestId;

  const event = {
    event: "auth.login_denied",
    schema_version: 1,
    outcome: "denied",
    reason_code: "INVALID_CREDENTIALS",
    service: "identity-api",
    route: "/login",
    request_id: id
  };

  writeLine(JSON.stringify(event));
  return { status: 401, body: { code: "LOGIN_DENIED" } };
}

test("denied login: useful event without leaking canaries", () => {
  const emitted = [];

  const request = {
    trustedContext: { requestId: "req-test-42" },
    url: "/login?search=SYNTHETIC_PRIVATE_QUERY_42",
    headers: {
      authorization: "Bearer SYNTHETIC_ACCESS_TOKEN_42",
      cookie: "session=SYNTHETIC_SESSION_COOKIE_42"
    },
    body: {
      email: "canary-user@example.test",
      password: "SYNTHETIC_PASSWORD_DO_NOT_LOG_42",
      medical_note: "SYNTHETIC_HEALTH_NOTE_42"
    }
  };

  const response = recordDeniedLogin(request, line => emitted.push(line));

  assert.equal(response.status, 401);
  assert.equal(emitted.length, 1);
  const parsed = JSON.parse(emitted[0]);

  // Positive assertions: log remains useful for its purpose.
  assert.equal(parsed.event, "auth.login_denied");
  assert.equal(parsed.reason_code, "INVALID_CREDENTIALS");
  assert.equal(parsed.request_id, "req-test-42");

  // Block fields outside the approved schema.
  assert.deepEqual(
    Object.keys(parsed).sort(),
    [
      "event", "schema_version", "outcome", "reason_code",
      "service", "route", "request_id"
    ].sort()
  );

  // Negative assertions: zero canary data present.
  const allOutput = emitted.join("\n");
  for (const marker of canaries) {
    assert.equal(allOutput.includes(marker), false, marker);
  }
});
```

**What this test proves:** the illustrative handler logs only declared fields in one event. **What it does not prove:** server frameworks, reverse proxies, APM, crash SDKs, queues, and log platforms might still emit other records. Therefore **integration/end-to-end tests** across downstream layers remain mandatory.

### 7.1. Do not write tests that reintroduce leaks

- Do not use snapshot tests containing full real requests/responses.
- Do not print secret values in assertion failure messages; this example uses fake canaries so printing markers is safe, but real systems should report only data category and sink.
- Never paste raw logs with PII/secrets into CI artifacts, bug trackers, chat, or email.
- Keep test fixtures isolated from production credentials and keep real secrets out of repositories.
- When detectors match potentially real data, report finding category, service, event code, and redacted evidence; restrict access to raw samples.

## 8. Testing across layers

| Layer | Goal | How to execute | Evidence |
|---|---|---|---|
| **Unit** | Event builders and redaction emit no banned fields. | Assert schema, block unknown objects, synthetic input canaries. | Test output and schema commits. |
| **Contract** | Event names, types, enums, and fields match policy. | Validate JSON Schema or versioned allowlists. | Validation reports and schema diffs. |
| **Component** | Middleware/loggers/exception handlers emit proper data. | Fake HTTP requests triggering errors per endpoint. | Redacted component log outputs. |
| **Integration** | Gateway/APM/collectors forward data as designed. | Run staging stack with test collectors. | Reconciliation outputs at ingestion points. |
| **End-to-end** | Zero canaries in out-of-scope sinks across full flow. | Trigger client actions; inspect logs/traces/metrics/alerts. | Run traces and list of verified sinks. |
| **Security/privacy access test** | Log and audit search/export rights enforced. | Accounts with distinct roles; attempt queries/exports. | Allow/deny results and access audits. |
| **Lifecycle test** | TTL, deletion, archive, and backup match policy. | Short-TTL test records and copy checks. | Purge timestamps, job logs, exception rules. |
| **Post-deploy/recurring** | No leaks introduced after SDK, config, or schema upgrades. | Authorized sample checks and drift alerts. | Reports by version, change, and owner. |

**Important:** Passing once in staging does not guarantee production configuration matches staging. Compare critical settings—auto-capture, tracing, sampling, access logs, retention, exporters, and destinations—across environments; run controlled production checks only when permitted by organization policy.

## 9. Core test scenario matrix

| ID | Scenario | Expectation across logs/traces/metrics and sinks |
|---|---|---|
| L01 | Failed login with fake email/password. | Emits `auth.login_denied`; zero email, password, cookie, or token. |
| L02 | Validation API receives nested JSON with fake ID number. | Logs only `VALIDATION_FAILED`, field/schema category; never echoes body. |
| L03 | Request URL has fake `?reset_token=...`. | Access log records route template, not query secret. |
| L04 | `Authorization` and `Cookie` headers hold canaries. | Zero header values in app logs, proxy logs, traces, or alerts. |
| L05 | Endpoint throws HTTP 500 with exception holding fake email and payload. | Stack trace/exception filtered; safe error code and request ID emitted. |
| L06 | Downstream HTTP client times out. | Logs neither downstream request body, headers, nor URL query. |
| L07 | Trace baggage holds fake account ID/address. | Collector drops/blocks propagation of forbidden attributes; needed spans remain. |
| L08 | Metric attaches `user_id`, `email`, or IP label. | Label blocked by schema; aggregate metrics stay accurate. |
| L09 | Crash SDK triggers on sensitive screen. | Uploads no out-of-design screenshots, local variables, or sensitive breadcrumbs. |
| L10 | Audit of permission change on sensitive resource. | Audit store records appropriate actor/resource ref and outcome; no profile content. |
| L11 | Non-investigator queries raw audits. | Denied; discloses no counts, names, or sensitive metadata if unauthorized. |
| L12 | Staff exports an approved audit query. | Exports only in-scope fields/events; export itself is audited and TTL-bound. |
| L13 | Retry/dead-letter queue holds failed message with canary. | No excess payload, or bounded TTL/access controls per business requirements. |
| L14 | Canary pattern appears in log at collector ingress. | Detector raises alert without broadcasting canary into public chat. |
| L15 | Debug mode enabled via approved ticket. | Secrets excluded; time-bound, scoped, authorized, and auto-expires. |
| L16 | Cache/log reaches TTL or valid deletion request arrives. | Deletion/restriction workflow executes in scope, logging copies/exceptions. |
| L17 | SDK or proxy upgraded. | Config does not re-enable auto-body capture or send to unapproved destinations. |
| L18 | API receives fake child-profile content in payload. | Zero profile content in logs/traces; audits protected per purpose. |

**Each test case must record:** fixture/test run, inspected systems, results at **source and sink**, allow/deny checks, owner, evidence, and linked policy. If access to a sink is missing, mark **NOT VERIFIED** rather than PASS.

## 10. Checking errors and exceptions: the most common leak source

Errors occur unexpectedly, tempting developers to log rich context. Yet exception messages frequently contain input values or credentials.

**Anti-example:**

```text
ERROR validation failed for request:
{"email":"canary-user@example.test",
 "password":"SYNTHETIC_PASSWORD_DO_NOT_LOG_42"}
Exception: Unknown account canary-user@example.test
```

**Control design:**

- Emit standardized error codes such as `INVALID_REQUEST`, `AUTH_DENIED`, or `UPSTREAM_TIMEOUT`.
- Log only component, route template, timestamp, status, request ID, and error category code.
- Do not log raw exception `message`, `cause`, `stack`, or `details` where frameworks embed request data.
- If technical stacks are needed, inspect and scrub data before sending; optionally isolate a strictly restricted debug store with very short TTL under an approved workflow.
- Test HTTP client libraries, database drivers, ORMs, and message brokers too—library errors often include SQL queries, parameters, or credentialed URLs.
- Ensure error responses do not echo out-of-scope personal data; authorization errors must not reveal record existence when existence is sensitive.

**Never assume an exception message is safe just because no field is named `password`.** Free-text `message` strings can carry anything.

## 11. Testing distributed tracing and APM

Traces link operations across services and are invaluable for latency and failure debugging. Yet traces can store **high-cardinality attributes** or sensitive tags on every span.

Suggested operational span schema:

```yaml
span: http.server.request
safe_attributes:
  http.request.method: POST
  http.route: /profile/:id
  http.response.status_code: 403
  service.name: profile-api
  outcome: denied
avoid_attributes:
  - http.request.header.authorization
  - http.request.header.cookie
  - url.full_with_query
  - request.body
  - user.email
  - user.phone
  - secret.token
  - user.message
```

Attribute names here illustrate concepts rather than a mandatory standard telemetry list. With OpenTelemetry or a specific APM, verify **semantic conventions, instrumentation, configuration, and actual version**.

### 11.1. Questions that must be verified

1. Does auto-instrumentation attach `url.full` with query strings, user agents, or headers?
2. Is `baggage` forwarded across services or exported to vendors? Can senders inject sensitive values into it?
3. Do exception events include `exception.message` or local variable values carrying PII?
4. Does span sampling strip sensitive data or merely lower the **rate** at which banned data is stored?
5. Even if a collector strips fields, does another exporter still transmit raw data?
6. Do stored traces share the same retention, access control, and deletion policies as protected data?

**Sampling is not redaction.** If a span holds a sensitive token, saving 1% of spans is still a leak into an inappropriate store.

## 12. Testing metric labels and dashboards

Metrics feel like "just numbers," yet `email`, `patient_id`, `session_id`, or full URL labels turn a time-series database into an unmanageable personal-identifier store.

**Inappropriate:**

```text
login_failure_total{email="canary-user@example.test",url="/login?secret=..."} 1
```

**More appropriate:**

```text
login_failure_total{service="identity-api",reason="INVALID_CREDENTIALS"} 1
```

Testing should validate **label names and values** against allowlists, monitor abnormal series cardinality, review metrics from new SDKs, and check dashboard permissions. Even aggregate counts over very small cohorts can disclose info via time-series comparisons; examine bucketing and query permissions when handling sensitive data.

## 13. Testing audits: logging enough proof without duplicating sensitive records

Valid audits may record actor reference, action, resource reference, policy version, outcome, purpose, and timestamp. Yet audits **must not store full copies of records** viewed by an actor. For children's, health, or financial records, audit entries themselves remain linkable to individuals and require separate protection.

### 13.1. Audit access matrix

| Test role | View aggregate dashboards | Read raw audits | Export raw audits | Edit/delete audits |
|---|---|---|---|---|
| Regular app user | Permitted own content only, if any. | No. | No. | No. |
| Product support staff | Task-scoped operational metrics. | Not by default. | Not by default. | No. |
| Assigned investigator | Case-scoped. | Only when approved. | Separate workflow + audited export. | Not arbitrarily. |
| Platform administrator | Task-scoped system health. | No automatic content read rights. | Not automatically. | Config only per role; changes logged and controlled. |
| Authorized retention/deletion job | Task-scoped. | Metadata needed only. | Per policy. | Executes valid retention only, with evidence. |

**Permission tests require negative cases:** an infrastructure admin must not automatically read sensitive profiles just by having host access. Someone approved to read audits must not automatically hold permission to export millions of rows.

### 13.2. Checking completeness and integrity

Beyond leaks, audit tests must verify:

- **Allowed** accesses, **denied** accesses, **permission changes**, **data exports**, and critical emergency overrides generate policy-required events.
- Events carry unique IDs, actor/service refs, actions, resource scopes, outcomes, and policy versions where needed.
- Clocks, ordering, and retries are handled; retry duplicates are not mistaken for new actions.
- Business roles cannot arbitrarily edit or erase history to hide actions.
- Handling when the audit sink fails: fail-closed on highly sensitive operations or controlled durable queues where policy allows; never silently drop critical audits.
- Audits of **audit queries/exports** exist without causing infinite logging loops.

## 14. Verifying retention, deletion, and data subject rights

Not seeing logs in a dashboard does not prove data was deleted. Systems may hold indexes, replicas, archives, exported files, data lakes, backups, and vendor copies.

### 14.1. Per-store retention tests

| Store | What to verify | Evidence |
|---|---|---|
| Collector buffers/queues | Is data held too long when downstream fails? | Retry/TTL config and test checks. |
| Log backend | Do indexes and raw events expire per retention class? | TTL policy, test events, post-expiry query results. |
| Tracing backend | Do span attributes share proper filtering, retention, and permissions? | Config + test results. |
| Metrics backend | Are personal labels blocked; how is historical data handled? | Label contracts and retention policy. |
| SIEM/archives | Do security copies have distinct basis and retention? | Retention records, access controls, deletion capability. |
| Backups/snapshots | Are backup lifetimes and restore handling consistent with policy? | Backup schedule, purge cycle, controlled restore tests. |
| Exports/tickets/alerts | Do files, screenshots, or excerpts create out-of-store copies? | Recipient inventory and expiry/deletion rules. |

### 14.2. Handling data subject requests

When an access/erasure/restriction request arrives, organizations must clarify:

1. Which log categories hold data linkable to the subject?
2. Is mapping from subject to `subject_ref` needed and permitted to locate logs? Who is authorized to run it?
3. Which audit records must be retained under applicable obligations or valid bases, and in what scope?
4. Which stores, recipients, and copies must be acted upon?
5. How are erasure, de-identification, access restriction, or exception holds verified?
6. Can request fulfillment evidence be recorded without adding new sensitive data?

Never promise instant erasure across every copy when legal or technical conditions are unverified. **Retention, subject rights, and audit preservation duties must be evaluated together**, rather than applying a mechanical rule to every log type.

## 15. Testing third-party integrations

Some telemetry tools capture screenshots, full URLs, exception contexts, or event attributes by default. Before enabling SDKs or forwarding logs:

- Inventory providers, processing regions, recipient lists, and vendor support access rights.
- Inspect **actual sample payloads** in test environments rather than relying solely on marketing docs.
- Check toggles for auto-capture, session replay, network breadcrumbs, log forwarding, crash attachments, profiling, and sampling.
- Verify consent/processing condition handling where appropriate; never attach a persistent personal ID merely for analytics convenience.
- Verify retention limits, deletion, export rights, sharing/subprocessors, and incident handling.
- Test that disabling the integration or withdrawing a valid user choice actually halts corresponding collection streams.
- On SDK upgrades, run regression tests because collection defaults and attribute names can change.

A vendor promising data security does not make **excess collection** appropriate. Minimization must start before data leaves the application.

## 16. Designing an end-to-end test pipeline

```mermaid
sequenceDiagram
    participant T as Test runner
    participant App as Application
    participant GW as Gateway/Proxy
    participant Col as Collector
    participant Sink as Log/Trace/Metric sinks
    participant Al as Alert
    T->>App: Send fixture with synthetic canaries
    App->>GW: Issue HTTP request in staging
    GW-->>App: Controlled response / error
    App->>Col: Telemetry emitted
    GW->>Col: Access log emitted
    Col->>Sink: Contract-filtered data
    Sink->>Al: Simulated alert if triggered
    T->>Sink: Query by test_run_id/time window
    T->>Al: Inspect notification sandbox
    Sink-->>T: Events within test scope
    Al-->>T: Alert events within test scope
    Note over T: Assert required events + zero forbidden canaries
```

This is a logical diagram; in real systems logs originate from multiple components, and the test runner must query each inventoried sink directly. **Never inspect only collector output to conclude all sinks are clean.**

### 16.1. Test implementation steps

1. **Lock scope:** identify endpoints, event types, sinks, environments, query permissions, and owners.
2. **Prepare data:** generate synthetic canaries tagged with a non-identifying `test_run_id`, ensuring zero leakage to production.
3. **Trigger events:** exercise success, validation errors, 401/403, simulated 500s, timeouts, retries, and SDK crashes where applicable.
4. **Collect evidence:** after async processing settles, query each sink within the test window.
5. **Positive checks:** required business/audit events exist; error codes and correlation IDs are valid.
6. **Negative checks:** forbidden data is absent from free-text fields, raw payloads, URLs, alerts, or exports.
7. **Access checks:** unauthorized accounts cannot view/export sensitive records.
8. **Lifecycle checks:** apply test TTLs, trigger deletion, inspect postconditions, or document untestable backups.
9. **Save minimal evidence:** test report, config version, schema version, sink list; never attach real secrets.
10. **Close gaps:** `NOT VERIFIED` items require owners and follow-up actions, never auto-converting to `PASS`.

### 16.2. Sample test result

```yaml
test_run:
  id: "privacy-log-test-2026-11-30-01"
  environment: "isolated-staging"
  scope:
    endpoint: "POST /login"
    events: ["auth.login_denied"]
    sinks: ["app_logs", "gateway_logs", "tracing", "metrics", "alerts"]
  fixture:
    synthetic_only: true
    canary_set: "privacy-log-v1"
  assertions:
    event_required: PASS
    application_log_no_canary: PASS
    gateway_log_no_canary: PASS
    tracing_no_canary: PASS
    metrics_no_sensitive_labels: PASS
    alert_no_canary: PASS
    raw_audit_access_control: NOT_VERIFIED
    retention_deletion: NOT_VERIFIED
  evidence:
    schema_version: 1
    collector_config_ref: "test-config-revision"
    screenshots_contain_sensitive_data: false
  open_items:
    - owner: "Security + Platform"
      action: "Verify raw audit read permissions and TTL"
```

This is a **simulated report template**, not output from an actual system run. `PASS`, `FAIL`, and `NOT_VERIFIED` statuses must come from defined checks, and reports must state environment, evidence limits, and config versions.

## 17. Stop-ship criteria and handling leak discoveries

When tests spot a canary in a forbidden place, do not merely tweak a regex and move on. First determine the **originating writer, every receiving sink, and duration of exposure**, because data may already have been copied.

Recommended workflow:

1. **Confirm finding:** distinguish live telemetry canaries from test docs or fixture source code; record event type and sink.
2. **Contain spread:** disable leaky debug modes or auto-capture; block forwarding to inappropriate sinks where operationally safe.
3. **Assess scope:** trace downstream hops like collectors, alerts, exports, archives, and vendors; do not export sensitive logs merely to "prove" the bug.
4. **Check real data:** verify whether exposure hit only test fixtures or affected real user data. If real data was logged, invoke incident response and assess notification duties under applicable law/policy.
5. **Stop ongoing risk:** fix emitting schemas, collector configs, permissions, and integrations; if real secrets leaked, assess rotating/revoking secrets per process.
6. **Handle existing copies:** coordinate with store owners and vendors to restrict access, delete/de-identify where appropriate, weighing retention and evidence duties.
7. **Re-test end-to-end:** run fresh canaries and confirm required events remain while forbidden data vanishes.
8. **Lessons learned:** update contracts, CI tests, runbooks, sink inventories, and change-review gates.

**Release gate:** Leaks of authentication secrets or sensitive data to out-of-scope sinks should block release per the organization's severity policy until fixed or covered by a valid risk decision. Never average all findings into an "alert rate" and waive critical leaks simply because the overall rate is small.

## 18. False positives, false negatives, and detection quality

A detector matching the pattern `email` may falsely flag a configuration message or miss URL-encoded emails. Likewise, a secret scanner may not recognize a new system's token format.

| Issue | Example | Mitigation |
|---|---|---|
| **False positive** | The string `email` is a technical key name, not an email value. | Separate keys from values; use justified allowlists. |
| **False negative** | Email address is URL-encoded or serialized in nested JSON. | Test multiple representations and emitters; enforce schemas. |
| **Truncation** | Logger truncates strings, breaking exact canary matches. | Search controlled distinctive markers/chunks; inspect truncated values. |
| **Hashing/tokenization** | Source ID becomes a stable token bypassing PII regexes. | Assess linkability and lookup access; never assume tokens are anonymous. |
| **Sampling** | Only a fraction of traces are kept. | Test with suitable capture config in staging; recognize miss probability. |
| **Invisible sink** | Test runner lacks access to vendor logs. | Record `NOT_VERIFIED`; gather vendor cooperation/evidence. |
| **Self-leaking tests** | Failure reports attach raw telemetry. | Report redacted metadata and restrict permissions. |

Combine **schema-first logging, canary tests, access tests, drift detection, and controlled manual review**. No single regex or one-off scan guarantees finding every leak path.

## 19. Evidence, accountability, and acceptance conditions

A privacy test needs clear ownership and documentation sufficient for others to verify:

| Item | Acceptance question |
|---|---|
| **Policy / purpose** | Does every event have a clear purpose, allowed fields, and forbidden fields? |
| **Event contract** | Are schemas versioned and validated when adding fields? |
| **Coverage** | Were app/proxy/APM/metrics/alerts/audits/vendors inventoried and each present component tested? |
| **Test data** | Were only synthetic canaries used without creating real data copies in CI/reports? |
| **Evidence** | Are PASS/FAIL/NOT VERIFIED results recorded by sink, environment, and version? |
| **Authorization** | Were sensitive log/audit read/export rights and audit-of-audit tested? |
| **Retention** | Do TTLs, archives, backups, and subject-rights handling have proper evidence? |
| **Regression** | Do CI and review workflows re-run when schemas, instrumentation, SDKs, or vendors change? |
| **Incident response** | Do runbooks, owners, copy-handling procedures, and release blockers exist? |
| **Review** | Have security, engineering, and privacy/data owners signed off on scope and gaps? |

A minimal test artifact set may include: telemetry flow diagram, event catalog, field–purpose matrix, synthetic fixtures, automated test outputs, IAM checks, retention matrix, exception list, and approval decisions. Evidence must be **sufficient for verification without becoming a new sensitive-data store**.

## 20. Practical scenarios

### Scenario A — Unit tests PASS yet gateway logs query strings

Engineering tests the app logger and confirms no emails appear in app logs. However, the reverse proxy records `/recover?email=...` in access logs.

**Action:** Expand test scope to the gateway, redesign APIs to avoid sensitive data in URLs where possible, configure access logs to record route templates/strip queries, and inspect collectors and stored copies. Re-test with canaries over real HTTP requests. Never conclude PASS from unit tests alone.

### Scenario B — Crash SDK reports include ID document photos

A mobile app sends screenshots of the ID verification screen to a crash reporter. App logs are properly redacted, yet the vendor retains the attachment.

**Action:** Inspect screenshot and attachment settings, disable unneeded capture, trigger a simulated crash on a screen with sample documents; verify payloads sent to the vendor plus retention/deletion of received data. Assess risk if real photos were ever sent.

### Scenario C — Metrics record `user_id` for debugging

Operations adds `user_id` as a label in API error metrics to see who fails most often. It is hidden on normal dashboards yet queryable in the time-series backend.

**Action:** Block personal IDs in metric labels, use aggregate counts by service/route/status, and design a separate authorized, retention-bounded user investigation flow when truly needed. Test the raw metric endpoint, not just dashboards.

### Scenario D — Audits exist yet everyone can read them

The system logs full actor/resource refs when viewing children's records. All engineering staff hold permission to download audit CSVs, even those not investigating incidents.

**Action:** Treat audits as individually linkable data, restrict raw audit access, separate roles, gate exports, audit access to audits, and test with authorized/unauthorized accounts. Keep necessary events while narrowing readers.

### Scenario E — App logs deleted yet backups and tickets remain

After spotting a fake token in application logs, the team deletes the entry from the search dashboard. An earlier alert already sent the raw excerpt into a support ticket and archives still retain it.

**Action:** Map copy paths from source to sinks, handle copies and their permissions, update alert rules to omit secrets, and test retention/exports. Never treat an empty dashboard search as proof of total erasure.

### Scenario F — Temporary debug mode never turns off

To investigate an issue, a team turns on verbose endpoint logging for 30 minutes and forgets to disable it for days, increasing sensitive data exposure.

**Action:** Debug modes require approval, target scoping, auto-expiring TTLs, forbidden-field checks even during debug, alerts for overdue configs, and operational tests proving permissions/TTLs enforce expiry.

## 21. Implementation checklist

- [ ] Identified all log types, traces, metrics, alerts, crash reports, audits, and connected sinks.
- [ ] Event catalog exists with purpose, owner, allowed schema, and forbidden fields.
- [ ] Requests/responses/headers, user objects, exceptions, and sensitive payloads are never serialized by default.
- [ ] Authentication secrets never appear under any logging mode, including debug.
- [ ] Identifiers inside audits are analyzed for linkability and protected by permissions/TTLs.
- [ ] Canaries are strictly synthetic—zero real PII, children's records, or secrets.
- [ ] Both positive assertions (needed events) and negative assertions (zero banned data) exist.
- [ ] Unit/contract/integration/E2E tests inspect actual sources, collectors, and sinks.
- [ ] Checked URLs/queries/headers, nested JSON, exceptions, trace baggage, metric labels, and crash attachments.
- [ ] Checked gateways, SDKs, vendors, and alert/export/support channels.
- [ ] Raw log and audit read/export permissions have negative tests and query auditing.
- [ ] Logs, traces, metrics, SIEM, archives, caches, queues, and backups have appropriate retention/deletion.
- [ ] Unverified gaps are marked `NOT_VERIFIED`, never silently flipped to PASS.
- [ ] CI and config reviews block leaks upon schema, instrumentation, SDK, or vendor changes.
- [ ] Release-blocking criteria and incident response workflows exist for leaks.
- [ ] Test evidence contains no raw PII/secrets and creates no new sharing points.

## 22. Core takeaways

**Testing logs and sensitive data means verifying the entire telemetry lifecycle**, from data entering requests, emitting as events, flowing through collectors, to appearing in dashboards, alerts, partners, and being deleted. Good testing proves **what must be logged is logged**, **what must not be logged is genuinely absent from every relevant sink**, **unauthorized users cannot read it**, and **data does not outlive justified retention**.

Asking solely "did the logger mask emails?" is incomplete. Ask more thoroughly: **"Where across the entire operational flow could emails, tokens, sensitive content, or identifiers appear, who can view them, how long do copies survive, and what evidence proves the safeguards are working?"**

### Further reading references

- **OWASP Logging Cheat Sheet:** guidance on log contents, security events, sensitive data controls, and log operations.
- **OWASP Application Security Verification Standard (ASVS):** verification requirements for logging, data protection, and access control.
- **NIST SP 800-53 — Audit and Accountability (AU), Access Control (AC), System and Information Integrity (SI):** reference for audit controls, access control, and monitoring.
- **OpenTelemetry Documentation:** guidance on telemetry structure, instrumentation, attributes, collectors, and exporters; check the version in use during implementation.
- **NIST Privacy Framework:** guidance on integrating privacy risk governance with engineering workflows and organizational accountability.

Technical references assist test design. Conditions for collection, retention periods, data subject rights, incident handling, and notification obligations must be evaluated under **applicable laws, purposes, and actual organizational policies**.
