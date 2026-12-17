# Never Log Sensitive Data

## Learning Objectives

After this lesson, you will be able to:

- Explain why **keeping sensitive data out of logs** is an architectural **data protection** requirement, not merely a coding convention or UI masking rule.
- Classify data that **must never be logged**, data logged only with explicit purpose and controls, and **safer fields for operations and auditing**.
- Identify commonly overlooked logging paths: requests/responses, exceptions, SQL, ORMs, HTTP proxies, APM/tracing, metrics, queues, workers, debug dumps, access logs, CI/CD, and centralized observability platforms.
- Distinguish **data minimization**, **allowlisting**, **redaction**, **masking**, **pseudonymization**, **tokenization**, and **encryption**, along with each approach's limits.
- Design **structured logging** with explicit field contracts, verified identities/contexts, error codes, and correlation IDs instead of dumping arbitrary objects or payloads.
- Handle **fail secure**, log injection, error paths, third-party logging, and privilege boundaries of log collection/query systems.
- Build threat models, positive/negative test matrices, and detection/response plans for when secrets or customer data reach logs.
- Evaluate design choices and propose acceptance criteria prior to production deployment.

## 1. Why Do Logs Become a Data Leakage Vector?

Logs support operations, monitoring, incident investigation, security, and auditing. Yet in real systems, logs are **collected across services, shipped via agents/queues, centralized, indexed, exported to search tools, and read by many teams**. Consequently, data meant to live only within a single transaction can end up in an **environment with far broader readership and longer retention**.

Consider a payment service receiving:

```http
POST /payments HTTP/1.1
Authorization: Bearer <NON_EXISTENT_FAKE_ACCESS_TOKEN>
Content-Type: application/json

{
  "customerId": "customer-opaque-17",
  "cardData": "<SIMULATED_PAYMENT_DATA>",
  "oneTimeCode": "<SIMULATED_CODE>"
}
```

If middleware runs `log.info("request=%s", request)` or an interceptor logs full headers/bodies, tokens and payment details flow through:

```mermaid
flowchart TD
    C["Client sends credentials and sensitive data"] --> API["Application / middleware"]
    API --> L["Logs / exceptions / traces / access logs"]
    L --> AG["Host / node log agent"]
    AG --> B["Collector / message broker"]
    B --> SIEM["Index / SIEM / observability"]
    SIEM --> Q["Search, dashboards, alerts, exports"]
    SIEM --> BK["Backups / snapshots / retention"]
    Q --> R["Users with log read access"]
    BK --> R
```

A single logging line can spawn **multiple copies of sensitive data** outside the primary serving path. Encrypting logs at rest and in transit is important, yet **never replaces keeping unnecessary data out of the pipeline from the start**.

> **Core principle:** Record only the **minimum evidence required** to explain state or activity; never turn logs into copies of requests, credentials, documents, or business databases.

## 2. What Counts as "Sensitive Data" in Logs?

No single list fits every product. Classification must reflect **harm upon exposure**, protection duties, and applicable policies/regulations. Still, several high-risk categories almost always belong out of standard application logs:

| Category | Examples | Risk | Safer Logging Alternative |
| --- | --- | --- | --- |
| **Login credentials** | Passwords, passphrases, OTPs, recovery codes | Impersonation, account takeover | `authn.failure`, reason code without secret |
| **Bearer credentials** | Access/refresh tokens, session cookies, API keys, active signed URLs | Anyone holding the token can act within scope | Non-authenticating session/token reference |
| **Cryptographic secrets** | Private keys, seeds, HMAC keys, encryption keys | Forging signatures, decrypting data, widening breaches | Key ID/version and operation outcome |
| **Payment data** | Card data, CVV, sensitive transaction details | Fraud, compliance exposure | Payment ID, status, normalized error code |
| **Personal identifiers** | Full name, email, phone, IDs, address, IP | Privacy harm, profiling, off-purpose correlation | Stable opaque ID where sufficient; only strictly needed fields |
| **Health / legal / HR data** | Medical records, salaries, legal files | Exposure of highly sensitive data | Resource reference + action + outcome |
| **Customer / business data** | Invoice contents, contracts, confidential docs, private source | Trade-secret or tenant data leakage | Approved object ID / tenant ref and version |
| **Internal identities / privileges** | Privileged roles, secret paths, policy admin data | Aids system reconnaissance/attack | Audit changes at action/resource/version level |
| **Connection data** | DB connection strings with passwords, webhook URLs with secrets | Backend compromise, impersonating outbound calls | Dependency/service name, connection state |
| **Sensitive telemetry** | Query params with tokens, trace baggage PII, error payloads | Leakage via APM or dashboards | Trace ID, span name free of private data |
| **Asynchronous payloads** | Queue messages with user info, job payloads, document bytes | Exposure beyond request lifetime | Job ID, schema version, status |
| **Derived data** | Embeddings of private text, thumbnails, OCR text | Can reveal original contents | Processing size/outcome, artifact ref |

**Note:** IPs, emails, object IDs, paths, tenant IDs, and fingerprints are **not automatically non-sensitive**. They can constitute personal data, reveal infrastructure structure, or enable behavioral tracking. Evaluate how logs are used and who can read them.

### Classifying by Purpose

A system can define four internal tiers:

- **Prohibited from logs:** Passwords, secrets, bearer tokens, private keys, OTPs, sensitive payment data, and unneeded raw content.
- **Logged only under authorized policy:** Personal identifiers, IP addresses, operator identities, resource names, or sensitive investigative details.
- **Permitted within constrained schemas:** Actor ref, resource ref, event type, action, decision, reason code, latency, server-issued request ID.
- **Routine operational telemetry:** Health states, inference-reviewed counts/aggregates, software versions, logical component names.

These tiers serve as a **review framework**, not a default legal classification. For example, `actor_ref` still requires log access controls and sensible retention.

## 3. How Data Minimization Differs from Redaction

Three strategies target different stages:

1. **Do not collect at the source:** Loggers never receive bodies, secrets, or objects holding sensitive contents.
2. **Controlled transformation:** Substitute data with reference codes or filtered metadata when correlation is genuinely required.
3. **Post-collection removal:** Scrub/redact at agents, collectors, or sinks; valuable as a safety net, yet cannot undo earlier copies across upstream hops.

### Technique Comparison

| Technique | Meaning | Strengths | Limitations |
| --- | --- | --- | --- |
| **Allowlist fields** | Permit only approved fields in events | Cuts excess data right at source | Values inside permitted fields can still carry secrets if source misbehaves |
| **Data minimization** | Omit unnecessary fields/contents | Shrinks copies and risk zones | Requires anticipating investigative needs upfront |
| **Redaction** | Remove/obscure sensitive strings from records | Helpful for legacy/errors as defense layer | Regex/denylists easily miss odd formats or nested fields |
| **Masking** | Show partial data | Helps specific reconciliation cases | Remaining digits may still be sensitive; avoid casual use |
| **Pseudonymization** | Replace identifiers with governed references | Reduces direct PII exposure | Still linkable/re-identifiable; still requires protection |
| **Tokenization** | Substitute values with vault-backed tokens | Keeps raw values out of many systems | Vault/mapping becomes a sensitive asset |
| **Hashing** | Transform values into digests | Supports scoped matching | Emails/phones are vulnerable to dictionary guessing; not inherently anonymous |
| **HMAC / pseudonymous digest** | Keyed digest for correlation | Resists dictionary attacks if key protected | Keys need rotation, scope, and permissions; may remain personal data |
| **Encryption** | Encrypt logs at rest and in transit | Protects against parties lacking keys | Authorized log readers still see secrets; doesn't shrink data volume |

**Priority:** avoid emitting events containing secrets first, using redaction and IAM as backup layers. Saying "we have DLP at the collector so apps can log anything" is high-risk: raw logs have already hit memory buffers, stdout, node disks, or queues before the collector.

## 4. Threat Model for Data Entering Logging Systems

A multi-tenant system may span these zones:

```mermaid
flowchart LR
    U["Untrusted client"] --> G["Gateway / proxy"]
    G --> A["API: authn + authz"]
    A --> D[("Metadata DB")]
    A --> J["Queue / worker"]
    J --> W["Worker"]
    A -. "App logs / errors" .-> C["Collector"]
    G -. "Access logs" .-> C
    W -. "Worker logs" .-> C
    D -. "SQL audit / slow query" .-> C
    C --> S[("Observability store")]
    S --> OPS["Operator / support / on-call"]
    S --> EXT["Third-party integration / export"]
```

### Easily Overlooked Trust Boundaries

- **Client → request logger:** Client-supplied bodies/headers/queries can carry credentials, CRLF, JSON, and oversized strings.
- **API → exception handler:** DB/SDK exceptions can print raw inputs, SQL bind parameters, or URLs containing tokens.
- **API/worker → stdout:** Container runtimes and node log agents capture output before centralized filters run.
- **Service → tracing/APM:** Auto-instrumentation can capture requests/responses, DB statements, exception attributes, or baggage.
- **Collector → index/backup:** Logs replicate across tiers; deleting from one dashboard rarely deletes all copies.
- **Observability → readers:** Operators, developers, support, or vendors may hold broader access than users allowed to view source data.
- **Tenant → dashboard:** Unscoped search queries can expose another tenant's events.

### Proposed Security Invariants

1. Credentials and raw secrets **never enter the logging pipeline on officially supported paths**.
2. Sensitive event logs record only **verified actors/contexts**; never log self-asserted inputs as a "verified subject."
3. Audit events capture **semantically accurate decisions and outcomes**, never raw processed payloads.
4. Log readers access only authorized sources, tenants, and event types.
5. Logger/collector failures never flip `DENY` to `ALLOW` or open data access.
6. Mandatory security events retain **durable/reconcilable paths** per contract, never disabled merely because raw requests cannot be logged.
7. Log retention, backups, exports, and access permissions match actual sensitivity levels.

## 5. Design Logged Fields Before Writing Code

Never start with "log the whole request to debug easily." Ask **what exactly needs proving**, then define minimal fields.

### Authorization Event Contract

| Field | Example | Purpose |
| --- | --- | --- |
| `event_type` | `authorization.decision` | Categorize event |
| `event_id` | Server-issued opaque ID | Deduplication, traceability |
| `occurred_at` | UTC timestamp | Producer-recorded time |
| `request_id` | Server request ID | Correlate processing steps |
| `actor_ref` | Post-authn user reference | Identify requesting subject |
| `workload_ref` | `billing-api/prod` | Identify executing service |
| `tenant_ref` | Scoped tenant ID | Partitioning / investigation |
| `action` | `invoice:read` | Requested action |
| `resource_ref` | Opaque invoice ID | Link exact asset |
| `decision` | `ALLOW/DENY/INDETERMINATE` | Policy decision |
| `reason_code` | `CROSS_TENANT` | Categorized rationale without dumping exceptions |
| `policy_revision` | `p-42` | Identify evaluated rule set |
| `outcome` | `NO_DATA_RELEASED` | Distinguish decision from side effects |
| `duration_ms` | Server measurement | Latency diagnostics |
| `schema_version` | `v1` | Contract governance |

**Never include by default** emails, cookies, bearer tokens, full filenames, request bodies, response bodies, raw SQL, or parameterized stack traces in this schema.

### Sample JSON Event

```json
{
  "schema_version": "security.audit.v1",
  "event_type": "authorization.decision",
  "event_id": "evt-opaque-302",
  "occurred_at": "2026-12-03T09:30:00Z",
  "workload_ref": "billing-api/prod",
  "request_id": "req-server-generated-91",
  "actor_ref": "user-opaque-A",
  "tenant_ref": "tenant-A",
  "action": "invoice:read",
  "resource_ref": "invoice-opaque-B1",
  "decision": "DENY",
  "reason_code": "OUTSIDE_SCOPE",
  "outcome": "NO_DATA_RELEASED",
  "policy_revision": "p-42",
  "contains_raw_credentials": false
}
```

This is only a **schema illustration**. A `contains_raw_credentials=false` boolean proves nothing automatically; allowlists, tests, and pipeline controls must enforce that claim.

## 6. Anti-pattern: Logging Full Requests, Responses, and Models

The examples below demonstrate security flaws—**never use in production**.

```python
# ANTI-PATTERN — DO NOT USE IN PRODUCTION.
import logging

logger = logging.getLogger("api")

def login_unsafe(request, auth_service):
    logger.info("Login request: %s", request.json)
    logger.debug("Headers: %s", dict(request.headers))
    result = auth_service.login(
        request.json["username"], request.json["password"]
    )
    logger.info("Response: %s", result)
    return result
```

Failures occur at multiple spots:

- `request.json` may contain passwords, MFA codes, or recovery codes.
- `Authorization`, `Cookie`, and `Set-Cookie` headers hold bearer credentials.
- `result` may hold access/refresh tokens, user profiles, or private data.
- `DEBUG` is often flipped on temporarily during incidents and forgotten; **even one logged event** persists in backups.
- Underlying loggers may stringify objects via `repr`, dumping unexpected fields.
- On exceptions, middleware or APMs can **automatically** capture arguments or local variables depending on config.

### Another Pitfall: Logging Full URLs

```text
GET /download?token=<bearer-grant>&file=invoice-B1
```

If legacy systems pass credentials in query strings, URLs end up in access logs, proxies, browser history, analytics, traces, and referrers. **Avoid passing bearer credentials in URLs whenever alternatives exist**; where signed URLs are used, enforce short TTLs, narrow scopes, and query-stripping log configs.

### Queue/Worker Anti-pattern

```python
# ANTI-PATTERN.
def consume_unsafe(message):
    logger.info("Processing message=%s", message)
    return run_job(message)
```

Messages may contain emails, invoice payloads, access tokens, raw file paths, or tenant-private data. Log **job ID, schema version, action, status, and error code** instead, reading authoritative metadata from the job store.

## 7. Allowlist-Based Structured Logging

**Structured logging** stores events as schema-defined fields rather than interpolating untrusted data into free-form sentences. Its greatest security benefit is **strictly bounding permitted fields**.

### Design Pattern

- **Define event types upfront:** `authn.login.failed`, `authz.decision`, `job.export.failed`, `storage.read.denied`.
- **Select mandatory fields:** Request ID, action, resource reference, outcome, and error category.
- **Bind field provenance:** Actor from verifier, tenant/resource from authoritative metadata, policy revision from PDP.
- **Reject arbitrary `extra` dictionaries** holding raw user input.
- **Block sensitive types at the producer:** Never pass request bodies/headers, secret-bearing objects, or raw exceptions to loggers.
- **Govern schema evolution:** Adding fields requires risk review and tests, not merely formatter edits.
- **Validate at collectors:** Check schemas, sizes, and residual risky patterns as a backstop without shifting application responsibility.

A JSON logger featuring `payload: request.body` **still leaks data**. JSON formatting alone never produces data minimization.

## 8. Python Example: Field-Restricted Security Events

The snippet below shows a **minimal audit emission path**. It omits token verification or policy engine code; `VerifiedPrincipal` and `ResourceRef` are assumed to originate from trusted boundaries, which must be verified in your real product.

```python
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Protocol
from uuid import uuid4


class Decision(Enum):
    ALLOW = "ALLOW"
    DENY = "DENY"
    INDETERMINATE = "INDETERMINATE"


class ReasonCode(Enum):
    NONE = "NONE"
    OUTSIDE_SCOPE = "OUTSIDE_SCOPE"
    EXPIRED_CREDENTIAL = "EXPIRED_CREDENTIAL"
    POLICY_UNAVAILABLE = "POLICY_UNAVAILABLE"
    INVALID_RESOURCE_STATE = "INVALID_RESOURCE_STATE"


@dataclass(frozen=True)
class VerifiedPrincipal:
    subject_ref: str
    tenant_ref: str


@dataclass(frozen=True)
class ResourceRef:
    id: str
    tenant_ref: str


@dataclass(frozen=True)
class SecurityAuditEvent:
    schema_version: str
    event_id: str
    occurred_at: str
    event_type: str
    workload_ref: str
    request_id: str
    actor_ref: str
    tenant_ref: str
    action: str
    resource_ref: str
    decision: str
    reason_code: str


class AuditSink(Protocol):
    def emit(self, event: dict) -> None:
        ...


def emit_invoice_decision(
    sink: AuditSink,
    *,
    actor: VerifiedPrincipal,
    resource: ResourceRef,
    request_id: str,
    decision: Decision,
    reason: ReasonCode,
):
    event = SecurityAuditEvent(
        schema_version="security.audit.v1",
        event_id=str(uuid4()),
        occurred_at=datetime.now(timezone.utc).isoformat(),
        event_type="authorization.decision",
        workload_ref="billing-api/prod",
        request_id=request_id,
        actor_ref=actor.subject_ref,
        tenant_ref=resource.tenant_ref,
        action="invoice:read",
        resource_ref=resource.id,
        decision=decision.value,
        reason_code=reason.value,
    )
    sink.emit(asdict(event))
```

### Why Is This Pattern Safer?

- Event schema **contains no password, token, cookie, or body fields**.
- `decision` and `reason` use closed enums, preventing raw exception interpolation.
- Records **references** and outcomes rather than copying documents.
- No arbitrary `message` or `extra` parameters allowing callers to dump untrusted data.
- `AuditSink` presents a clear contract for testing redaction, durability, and write rights.

### What the Example Does Not Guarantee Alone

1. `VerifiedPrincipal` is just a dataclass, not proof of identity; if constructed from unverified headers, the logged actor is forged.
2. `actor.subject_ref`, `resource.id`, and `request_id` can still carry PII or unsafe values unless generated/validated cleanly at their sources.
3. Another module might call `logging.debug(request)` and bypass the helper. Govern **all logging paths**.
4. The snippet omits retries/outboxes or handling when the sink is unavailable.
5. `event_id` is generated on call; for transport retries, **preserve the original event ID** to avoid double-counting actions.
6. Log collectors, SDKs, proxies, or traces can capture data before/after this call; inspect every layer.

**Design conclusion:** Types and schemas make **the safe path easy**, yet cannot replace trust boundaries, policies, OS permissions, or real log testing.

## 9. Retaining Diagnostics Without Retaining Secrets

Operations teams still need to debug failures. Design **minimal error codes and events** sufficient for diagnosis without raw payloads.

| Diagnostic Need | Never Log | Safer Alternative |
| --- | --- | --- |
| Login failure | Password/OTP, full form | `authn.failed`, reason code, request ID |
| Token wrong audience | Raw JWT | Issuer ref, safe expected/observed audience class, error code |
| DB timeout | Connection string with password, full SQL + params | Query/operation ID, DB service name, timeout category, latency |
| Export job failed | ZIP bytes, out-of-scope document list | Job ID, stage, count, authorized artifact ref |
| Payment declined | Card data, verification codes | Payment ID, approved processor status code |
| File parser crash | Raw file, OCR text, private file path | Parser version, verified MIME, size bucket, failure class |
| 403 cross-tenant | Another tenant's object body | Actor/resource ref, action, decision, reason category |
| KMS signing failed | Key material, plaintext message to sign | Key alias/version, operation type, dependency error code |
| Queue retry | Full message | Job ID, attempt, source, state, redrive reason |
| Slow request | URL containing bearer query | Route template, duration, status, safe trace ID |

### Route Templates Instead of Raw URLs

Many web frameworks let you log `/invoices/{invoiceId}` instead of the raw URI. This curbs query strings or private path segments from entering logs or high-cardinality metric labels. If `invoiceId` is needed for audits, record it in a dedicated reference field with matching access rights and retention rather than as a **high-cardinality metric label**.

### Error Codes Instead of Exception Messages

Exceptions thrown by HTTP or DB libraries frequently embed request bodies or full URLs. Logging `error_code=UPSTREAM_TIMEOUT` and `dependency=billing-provider` is far safer than `str(exc)` on secret-handling paths; where stack traces are mandatory, use a **vetted capture mechanism stripped of sensitive locals/inputs** under strict access and retention.

## 10. Exceptions, Stack Traces, and Debug Dumps

Many leaks originate not from `logger.info()`, but from **automated error paths**:

- HTTP client exceptions attaching `Authorization` headers or full URLs.
- ORM errors printing SQL statements alongside bind values.
- Validation exceptions echoing submitted field values.
- Loggers invoking `repr` on objects holding tokens.
- Crash reporters capturing local variables, heap snapshots, or stack attachments.
- Error handlers returning detailed diagnostics to clients and logging the response.
- Debug pages, profilers, REPLs, or object dumps turned on during production incidents.

### Anti-pattern

```python
# ANTI-PATTERN — may print secrets to both logs and error responses.
try:
    payment_gateway.charge(payload)
except Exception as exc:
    logger.exception("Failed to charge: payload=%r; error=%r", payload, exc)
    raise
```

### Safer Handling Pattern

```python
# Illustrative: exceptions mapped to categories free of input payloads.
try:
    payment_gateway.charge(validated_payment_request)
except GatewayTimeout:
    logger.warning(
        "payment_gateway_timeout",
        extra={
            "payment_ref": payment_ref_from_server,
            "dependency": "payment-provider",
            "error_code": "UPSTREAM_TIMEOUT",
            "request_id": server_request_id,
        },
    )
    raise PublicServiceUnavailable("Temporary service issue")
```

**Caution:** Even `payment_ref_from_server` and `server_request_id` must obey safe formats; `logger.warning(..., extra=...)` can be serialized differently by custom formatters that emit extra fields. Never rely on this pattern where policy forbids raw library stack traces. Unexpected errors need dedicated handlers emitting only **filtered error categories, correlation IDs, and minimal operational facts**.

### Do Not Destroy Investigability

When deep diagnostics are genuinely needed, use **approved, authorized, time-bounded debugging workflows**—such as reproducing with synthetic data, sampling safe fields, or writing isolated short-TTL artifacts under strict access controls. Never resolve incidents by quietly toggling `log_full_request=true` in production.

## 11. Web Servers, Reverse Proxies, and Access Logs

Application code might never log tokens, while **reverse proxies** capture raw request targets or query strings. Systems also inadvertently log:

- `Authorization` or `Cookie` headers.
- Query strings holding API keys or signed tokens.
- `User-Agent`, `Referer`, or custom headers containing unexpected data.
- Request/response bodies in debug modes, WAFs, or API gateway analytics.
- Client IPs and identifying details under broad retention.
- Upstream error logs printing full request URLs.

### Design Practices

1. Avoid passing secrets in query strings or paths unless a dedicated capability protocol explicitly requires it.
2. Prefer **route templates** over raw URIs in observability whenever feasible.
3. Configure proxy/access logs to retain only required fields: method, route template, status, latency, server ID, error category.
4. Exclude `Authorization`, `Cookie`, `Set-Cookie`, and bodies from standard log formats.
5. Inspect 3xx redirects, 4xx/5xx handlers, and WAF/validation failure logs separately, as error paths often use different log formats.
6. Govern request sampling, trace capture, and debug logs at ingress controllers and API gateways.
7. Test **ahead of the application**—inspect actual proxy and node-agent outputs using synthetic canary credentials.

Simply "hiding query params in a dashboard" is insufficient if collectors already ingested raw URLs. Inspect **the point of collection** and every copy downstream.

## 12. Tracing, APM, and Metrics Can Also Leak Secrets

Text logs are not the only observability surface. Distributed tracing carries **span attributes, events, exception data, and baggage**; APMs auto-instrument HTTP/SQL; metrics carry **labels**. All can hold sensitive data and reach broad audiences.

### Rules for Tracing

- `trace_id` and `span_id` are strictly for **correlation**, never authorization.
- Never place tokens, emails, secret-bearing query strings, raw SQL parameters, or file contents in span attributes.
- Never put secrets into **baggage**: baggage propagates across downstream services, including parties with no need to know.
- When recording URLs, prefer **route templates** or URLs stripped of sensitive components at the source.
- Inspect exception auto-recording, stack capture, and library error messages.
- Avoid putting raw tenant/user IDs in **span names** unless explicitly required and governed.

### Rules for Metrics

Never use credentials, user emails, filenames, or document IDs as metric labels. Beyond data leakage, **high-cardinality labels** exhaust memory and make monitoring infrastructure vulnerable to resource-exhaustion attacks.

Example:

```text
Prefer:
  http_requests_total{route="/invoices/{id}", method="GET", status="403"}
  authz_decisions_total{action="invoice:read", decision="DENY"}

Avoid:
  http_requests_total{url="/download?token=<bearer>", email="<email>"}
  authz_decisions_total{resource_id="<every-private-document-id>"}
```

These illustrate principles rather than full metric instrumentation syntax. If per-tenant breakdown is required, evaluate sensitivity, label cardinality, and dashboard access controls.

## 13. Databases, ORMs, and Slow Query Logs

A query properly parameterized against SQL injection can still leak data if the system **logs bind values**. Lookups by email, session ID, reset token, or sensitive content must never appear verbatim in DB slow query logs.

### Checkpoints

| Component | Risk | Action |
| --- | --- | --- |
| ORM debug | Prints SQL + parameters | Disable sensitive parameter logging; enable conditionally only on synthetic data |
| DB slow query | Logs statements with literals/inputs | Enable parameter masking / reduce retention per DB capabilities |
| SQL proxy | Captures raw queries | Define scope, access, and redaction at source |
| Migration / debug tools | Dumps snapshots or table rows | Use synthetic/de-identified data with restricted access |
| Exceptions | Prints full statement + bind values | Map error codes; avoid serializing inputs |
| DB audit | Logs actions/actors/resources | Retain needed evidence without dumping all rows |

**Never disable DB auditing just out of fear of leaks.** Separate concerns: DB audits can record machine identity, action, object/table, transaction ID, and outcome; row values and bind parameters are rarely needed to prove access.

### Table and Column Names Can Also Be Sensitive

SQL statements or object paths can expose internal schema details helpful to attackers. Evaluate necessity and restrict infrastructure log access and support accounts rather than shipping raw queries everywhere.

## 14. Queues, Workers, Batches, and File Pipelines

In asynchronous workflows, messages typically live far longer than HTTP requests. Logging raw secret-bearing messages across producers, brokers, and consumers replicates data across multiple zones simultaneously.

### Anti-pattern

```json
{
  "jobId": "job-291",
  "actorEmail": "<SIMULATED_EMAIL>",
  "accessToken": "<SIMULATED_TOKEN>",
  "documentBody": "<SIMULATED_INVOICE_BODY>",
  "approved": true
}
```

`logger.info("received=%s", message)` dumps everything to logs, and `approved=true` provides no trustworthy proof of authorization.

### Safer Design

```json
{
  "jobId": "job-server-opaque-291",
  "schemaVersion": 2,
  "jobType": "invoice-export"
}
```

Workers retrieve **actor, scope, and resource state** from an authoritative job store and verify policy. When logging:

```json
{
  "event_type": "job.export.failed",
  "job_ref": "job-server-opaque-291",
  "workload_ref": "export-worker/prod",
  "stage": "TRANSFORM",
  "reason_code": "CONVERTER_TIMEOUT",
  "attempt": 2
}
```

**Security nuance:** shrinking queue payloads lowers broker leak risk, yet logs still require allowlists. A `job_ref` can let authorized readers look up job metadata; job stores and audit sinks still need access controls.

### Secondary Areas to Review

- Dead-letter queues, retry queues, and replay archives.
- Job status APIs and support dashboards.
- Staging/export object storage, temp files, and preview caches.
- Parser SDK error logs, worker stdout, and container events.
- Batch scripts/ETLs, CI/CD outputs, and operator-tool logs.

## 15. Log Injection and Attacker-Controlled Data

Beyond secret leakage, logging untrusted input invites **log injection**: attackers inject newlines, control characters, escape sequences, or crafted payloads to forge log lines or confuse log parsers.

### Scenario

```text
Client-submitted field:
  filename = "invoice.pdf\nWARN admin_grant_success actor=attacker"

If logger concatenates directly:
  logger.info("Uploaded file: " + filename)

Plaintext log readers see a forged WARN entry.
```

### Mitigations

- Proper structured event/JSON serialization paired with safe escaping in viewers.
- Never insert long or arbitrary client-supplied strings into log message templates.
- Bound lengths, encodings, and control characters; prefer server-issued references.
- Never feed untrusted log fields into shell commands, SIEM rules, or unescaped queries.
- Log closed-set `reason_code` or `file_type` values rather than raw `filename` when filenames are unneeded.
- Test log viewers and web dashboards against injection/XSS according to their rendering tech.

**Note:** JSON serialization escapes newlines and quotes, yet does not automatically protect every downstream renderer or search rule. Test where logs are **read and parsed**, not only where they are emitted.

## 16. When Can Partial Sensitive Data Be Logged?

The rule "never log sensitive data" means **never record unnecessary sensitive data**, not banning every identity reference or security outcome. Fraud investigations or incident response may genuinely require certain sensitive records in a **separately governed audit store** under policy.

### Controlled Exception Process

1. Document a **specific purpose** unachievable via opaque references or error codes.
2. Restrict **exact fields**, exact events, and exact authorized readers.
3. Establish applicable basis and retention policies with explicit approval and owner.
4. Isolate sensitive audit paths from general debug logs where warranted.
5. Protect transit, storage, access governance, query auditing, and export restrictions.
6. Set retention schedules and policy-compliant deletion/de-identification.
7. Test that no out-of-scope data enters, and retire temporary exceptions post-incident.

Never turn an exception into **enabling full production request logging**. When investigating a specific request, prefer correlation IDs and fetching evidence **from authoritative sources** strictly for authorized responders.

## 17. Useful Audits Without Logging Credentials

Secure systems need evidence of sensitive actions: logins, role grants, policy edits, break-glass events, record reads, exports, and credential revocations. **Not logging sensitive data** never means **not logging security events**.

### Separate Decision from Execution Outcome

```mermaid
sequenceDiagram
    actor U as User A
    participant API as Billing API
    participant P as Policy
    participant S as Private storage
    participant AU as Protected audit sink
    U->>API: Read invoice B1 + credential
    API->>API: Verify credential, do not log it
    API->>P: Decide(A, invoice:read, B1)
    P-->>API: DENY + decision reference
    API->>AU: actor ref, action, resource ref, DENY
    API-->>U: No private bytes or signed URL
    Note over API,S: Storage releases no B1 data
```

For clean auditing:

- **Authn events:** Verified identity (or failure), success/failure, error category; zero passwords or tokens.
- **Authz events:** Principal/action/resource/context/decision; no raw files.
- **Execution events:** Whether changes committed or bytes released; accurate state/outcome logging.
- **Delegation events:** Who delegated to whom, scope, lifetime, approver; never log bearer grants.
- **Credential lifecycle events:** Key/credential reference, issue/rotate/revoke action, owner, outcome; zero key material.

### Never Confuse Decision with Outcome

An `ALLOW` event proves only that policy permitted the request. If the DB write fails afterward, never log `COMMITTED`. Conversely, an HTTP `403` does not prove no bytes leaked beforehand. Privileged paths need **side-effect verification** and correlated multi-source audits.

## 18. Fail Secure: Logging Failures Must Never Alter Authorization

It is a mistake to tie security gates to plaintext log availability and fall open when the sink fails. It is equally wrong to silently drop mandatory auditing without evaluating the impact.

### Policy Classification for Audits

| Event | When Pipeline Is Unavailable | Principle |
| --- | --- | --- |
| Routine latency telemetry | May drop or sample per policy | Never let logs become a reason to widen permissions |
| Non-sensitive request debugging | Never write raw data to keep running | Never toggle temporary full-body logging |
| `DENY` request | Still deny; record via resilient path if mandatory | Never turn log failures into `ALLOW` |
| Sensitive read requiring evidence | May require durable audit record before release | Policy-driven; no silent bypass |
| Admin role grant / trust-anchor change | Require durable evidence tied to commit | Transaction/outbox or equivalent |
| Break-glass access | Pre-designed audit and approval path | No "emergency, skip logs" mode |
| Log redaction service fails | Never ship raw payloads "to avoid losing logs" | Fail closed on sensitive export channels |

**There is no universal "return 403 on every audit error" rule.** Choose failure semantics by operation type and risk. Yet **protection decisions must never weaken simply because logging failed**.

### Durability Contracts

When durable evidence is mandatory, write a **secret-free outbox record** in the same transaction as the business mutation; a relay ships events to the sink with retries and deduplication. This prevents **committed privilege changes whose audits vanish on process crash**, within the bounds of the transaction/outbox design.

## 19. Log Pipelines Also Require Least Privilege

Avoiding logging secrets at the source comes first, yet logs still hold actor/resource/tenant references and security metadata requiring protection.

| Component | Needed Privileges | Should Never Hold |
| --- | --- | --- |
| Application producer | Emit events matching approved schema | Delete/modify historical audits in sink |
| Agent / collector | Receive and forward required events | Inject raw payloads or read arbitrary secret stores |
| Storage / indexer | Store/query per policy | Let any developer read all tenants |
| Security investigator | Query within investigation scope | Arbitrary un-audited bulk log exports |
| On-call operator | Minimal metrics and events for triage | Access customer tokens/sessions |
| Retention administrator | Apply approved retention policies | Unilaterally erase traces of own actions |
| Third-party observability | Process authorized dataset only | Receive unneeded data or off-policy copies |

### Defense Layers

- **IAM / RBAC / ABAC** across producers, readers, indexes, and exports.
- **Encryption in transit and at rest**, with key management and rotation.
- **Data partitioning** by environment, tenant, or source class as needed.
- **Retention and lifecycle** spanning snapshots and backups.
- **Auditing** of log queries, exports, and logging-config edits.
- **DLP / schema validation** at both producers and collectors.
- **Restricting CI/CD and support accounts** that view job logs.
- **Anomaly monitoring:** bulk log queries, policy changes, redaction failures.

Centralized logging platforms are high-value targets; treat them as **a distinct data store with its own trust boundaries**, never "just a debug dump."

## 20. Log Retention, Backups, and Privacy

Logs often outlive primary source data. Security audits may require longer retention under specific obligations; debug logs rarely need long retention. **Tier log classes** rather than setting one blanket TTL.

### Retention Decision Table

| Log Type | Primary Need | Read Access | Lifecycle to Define |
| --- | --- | --- | --- |
| Request diagnostics | Operational troubleshooting | Authorized on-call / devs | Short TTL, minimal payloads |
| Security authn/authz | Attack detection, investigation | Security team and approved owners | Per security and privacy policies |
| Privilege-change audit | Trace permission provenance | Security/auditors, SoD | May require stronger durability |
| Reverse-proxy access logs | Network diagnostics/attacks | Platform/security | Assess IP/URL exposure and masking |
| Database slow queries | Performance tuning | Authorized DBAs | Zero sensitive bind values |
| Distributed traces | Cross-service correlation | Scoped operators | Avoid sensitive baggage/attributes |
| Incident forensic copies | Approved incident response | Strictly limited team, chain of custody | Expiry, approval, delete/retain rules |
| CI/CD build logs | Pipeline diagnostics | Authorized devs/ops | Mask secrets and set bounded retention |

**Never assume a fixed day count** without verifying industry obligations and data classes. Designs need **owners, retention justifications, copy inventories, post-discovery deletion/masking workflows, and legal hold procedures** where applicable.

### If a Secret Leaks to Logs, Is "Deleting One Line" Enough?

Usually no. Inventory every hop that received the event: stdout, agent buffers, brokers, indexes, caches, alert emails/chats, SIEM exports, dashboard snapshots, and backups. Deleting from the primary index may leave copies untouched. Simultaneously, **never indiscriminately purge mandatory security audits**; follow incident and retention governance, including preserving needed evidence cleanly.

## 21. Detecting and Responding When Sensitive Data Hits Logs

When tokens, secrets, PII, or customer contents surface in logs, treat it as a **security incident triaged by harm**, not a formatting bug.

### Suggested Response Playbook

1. **Contain the source:** Identify the emitting producer/field/config, time window, services, and downstream pipelines.
2. **Stop further emission:** Disable the leaky log path or deploy allowlist/safe redaction without blindly turning off security audits.
3. **Classify exposed data:** Are bearer tokens still live? Are private keys, accounts, or tenant/customer data affected?
4. **Immediate risk reduction:** Revoke/rotate exposed credentials, invalidate sessions/capabilities as needed, and lock down log-store permissions.
5. **Map all copies:** Log agents, SIEMs, exports, alert emails/chats, backups, and vendors.
6. **Investigate log access:** Audit who had read access and whether suspicious queries, downloads, or exports occurred; never assume "nobody looked."
7. **Remediate records:** Purge, restrict access, or redact wherever feasible per policy, balancing evidence preservation and retention rules.
8. **Evaluate notification obligations:** Follow organizational incident processes and applicable rules rather than guessing notification duties prematurely.
9. **Add regression tests:** Cover canary secrets, nested payloads, exceptions, proxies, and tracing.
10. **Review blast radius:** Which workloads shared the credential, who reads the logs, and can tokens be replayed?

**Priority:** If an active bearer token was logged, **never delete the log and declare victory**. The token may already be copied; evaluate revocation, rotation, and unauthorized usage.

### Response Table by Exposed Data Type

| Finding | Immediate Actions to Consider | Investigation Evidence |
| --- | --- | --- |
| Access token in logs | Revoke/rotate token/session; lock log access | Token issuer/time, API audits showing token use |
| Private signing key | Isolate key, execute rotation, audit issued signatures | Key ID, exposure window, accessing workloads |
| Customer PII | Restrict read rights, inventory copies, triage privacy incident | Tenant, fields, export/backup scope |
| Card data / OTP | Block emitter, escalate per policy and partner rules | Producer, sinks, retention, and accesses |
| Signed URL | Revoke or let expire per risk; stop further logging | Grant lifetime, resource, access logs |
| SQL bind values | Disable parameter logging; inspect all DB/ORM log sinks | Query configs, sanitized transaction/log samples |

## 22. Testing "Never Log Sensitive Data" Requires Inspecting Real Logs

Unit tests verifying event schemas are necessary yet insufficient. Code can pass unit tests and still leak via proxies, APMs, or SDK body/error logging.

### Multi-Layer Testing Strategy

1. **Unit tests:** Event serializers emit only allowlisted fields; reason codes contain no raw inputs.
2. **Contract tests:** Logging adapters/collectors accept valid schemas and reject or safely handle prohibited fields.
3. **Integration tests:** Call live APIs with synthetic canary tokens/data and inspect outputs across app, middleware, reverse proxy, worker, queue consumer, and trace exporter.
4. **E2E tests:** Search log stores/indexes and authorized test integrations for canaries across success, DENY, timeout, and exception paths.
5. **Fault injection:** Policy/DB/provider failures, batch retries, crash handlers, and fallbacks.
6. **Operational controls:** Alerting on sensitive patterns and mandatory schema reviews whenever adding log fields or SDKs.

### Suggested Test Matrix

| ID | Scenario | Expected Result | Evidence to Verify |
| --- | --- | --- | --- |
| L01 | Login with synthetic password and OTP | Zero raw password/OTP in logs | App, gateway, authn logs |
| L02 | Request carrying canary `Authorization` bearer | Token absent from all captured logs | Middleware/proxy/APM/sinks |
| L03 | Refresh token in response | Zero raw refresh token / `Set-Cookie` | App/error/log agents |
| L04 | Download via signed URL | Zero query bearer in access logs | Proxy/CDN/indexes |
| L05 | Deeply nested JSON body with secret field | Nested value never enters events | Serializer/collector |
| L06 | Mixed-case `authorization` or custom auth header | Treated identically by policy | HTTP middleware |
| L07 | Exception embedding sensitive URL/SQL parameter | Event records only error category | Logger/APM |
| L08 | Cross-tenant policy `DENY` | Records actor/action/resource ref, zero object content | Audit + storage |
| L09 | Policy timeout | Zero credentials logged on error; access denied | Fault injection + audit |
| L10 | ORM debug and slow queries | Zero secret bind values | DB/ORM logs |
| L11 | Worker receives queue payload with canary secret | Message never dumped | Worker stdout/DLQ |
| L12 | Trace baggage carries test canary | Never propagated into spans/exports off-policy | Trace exporter |
| L13 | Metric labels tested with fake email/user ID | Zero PII labels or off-policy cardinality | Metrics endpoint/store |
| L14 | Filename with CRLF/control characters | Produces no forged log lines or effective injection | Raw logs + viewer |
| L15 | Validation error echoing raw input | Raw fields absent from exception logs | API + APM |
| L16 | `DEBUG` level enabled in test environment | Secrets stay excluded despite verbosity | All log levels |
| L17 | Replayed job / duplicate event | Emits no payload logs or misattributed actors | Queue + audit |
| L18 | Bad service identity / expired credential | Logs safe reason; zero raw tokens | Authn verifier + sink |
| L19 | Tenant A queries Tenant B's audits | Returns zero Tenant B logs | Audit query API |
| L20 | Operator runs bulk log export | Requires approval and emits export audit | SIEM access logs |
| L21 | Redaction collector fails | Never flushes raw payloads unchecked | Collector fault test |
| L22 | Retention expires across index and backups | Honors lifecycle without misreporting erasure scope | Index + backup policies |
| L23 | CI pipeline prints env vars containing fake secret | Secret absent from build logs/artifacts | CI job logs |
| L24 | Unusually large headers/bodies | Logs do not overflow or break availability | Resource limits + metrics |
| L25 | Legacy route / middleware bypass | Still emits zero bodies/tokens | Legacy routes + proxies |
| L26 | Schema change adds new field | Review/validation flags missing classification | Schema tests + PR checklist |

**Practical note:** Not every application uses every component. Select rows matching your actual architecture. If a sink has not yet been inspected, record **UNKNOWN** rather than marking PASS.

## 23. Python Test Examples for Events and Canaries

### 23.1. Allowlist Schema Check

```python
# Standalone pytest example independent of live databases or issuers.
from dataclasses import asdict


class MemorySink:
    def __init__(self):
        self.events = []

    def emit(self, event):
        self.events.append(event)


def test_security_event_uses_approved_fields():
    sink = MemorySink()
    actor = VerifiedPrincipal("user-opaque-A", "tenant-A")
    resource = ResourceRef("invoice-opaque-A1", "tenant-A")

    emit_invoice_decision(
        sink,
        actor=actor,
        resource=resource,
        request_id="req-server-17",
        decision=Decision.DENY,
        reason=ReasonCode.OUTSIDE_SCOPE,
    )

    event = sink.events[0]
    assert event["decision"] == "DENY"
    assert event["actor_ref"] == "user-opaque-A"
    assert set(event) == {
        "schema_version", "event_id", "occurred_at", "event_type",
        "workload_ref", "request_id", "actor_ref", "tenant_ref",
        "action", "resource_ref", "decision", "reason_code",
    }
    assert "authorization" not in event
    assert "request_body" not in event
```

### 23.2. Request-Path Canary Test

```python
# Integration pseudocode: api and log_collector fixtures are illustrative.
# Use fake markers ONLY; NEVER use real credentials or PII.
def test_login_does_not_expose_canary(api, log_collector):
    fake_password = "CANARY_PASSWORD_DO_NOT_LOG_7de3"
    fake_token = "CANARY_BEARER_DO_NOT_LOG_8ac4"

    api.post(
        "/login",
        json={"username": "test-user", "password": fake_password},
        headers={"Authorization": "Bearer " + fake_token},
    )

    # Inspect representative app, proxy, agent, trace, and sink outputs.
    collected = log_collector.all_test_outputs()
    for raw_output in collected:
        assert fake_password not in raw_output
        assert fake_token not in raw_output
```

**Limitation:** "Canary not found" does not prove every secret is stripped from all logs on every request. Also test encoding/case variants, nested structures, exceptions, SDKs, sampling, alternate log paths, and sink permissions. Never use **real data** as canaries, or the test itself causes leaks.

### 23.3. Log Injection Test

```python
# Pseudocode: viewers/collectors vary in serialization behavior.
def test_untrusted_filename_cannot_forge_security_event(
    api, log_collector
):
    malicious_name = "report.pdf\nSECURITY GRANT_ADMIN SUCCESS"
    api.upload_fake_file(filename=malicious_name, body=b"fake")

    events = log_collector.parsed_security_events()
    assert not any(
        e.get("event_type") == "identity.role_grant.committed"
        for e in events
    )
```

Verify further that **raw logs and UI viewers** cannot interpret strings as forged event lines. The test above enforces one invariant rather than proving immunity to all log injection.

## 24. Pre-Deployment Review: Who Owns Which Log Fields?

A **data contract review** stops individual teams from adding fields "just for debugging" without checking consequences.

| Accountable Role | Responsibility |
| --- | --- |
| Product / data owner | Define business need, sensitivity, and sharing limits |
| Security architect | Author invariants, threat model, logging policy, and exception paths |
| Application developer | Design event schemas, logger APIs, and tests |
| Platform / SRE | Proxies, stdout, agents, collectors, traces, metrics, and retention |
| DBA / data platform | SQL/ORM/slow queries, DB audits, snapshots, and permissions |
| Security operations | Queryable audits, alerts, incidents, and integrity |
| Privacy / legal / compliance (if applicable) | Retention, privacy, investigations, and notification obligations |
| CI/CD owner | Keep secrets out of build/deploy logs; protect artifacts |

### Review Questions

- Does this event have a **clear purpose**, and which fields do users genuinely need?
- Could any field carry credentials, PII, document contents, or cross-tenant data?
- Who supplies each field—a verifier, authoritative metadata, or client input?
- Are other loggers, APMs, proxies, or SDKs recording the same data unchecked?
- Can fields be linked or re-identified despite hashing/masking?
- When an actor is denied, is evidence still sufficient to detect abuse without exposing the object?
- If the audit collector fails, do sensitive operations halt or use a controlled durable buffer?
- Do retention, backups, or third-party exports push data beyond intended sharing boundaries?
- Do canary tests cover both success/failure paths and bypass routes?
- When new fields or SDKs are added, **who must re-review**?

## 25. Sample ADR: Keeping Sensitive Data Out of Logs

```yaml
# Illustrative decision record, not a runnable configuration.
decision_id: ADR-DATA-LOGGING-007
title: prevent-sensitive-data-in-application-observability
status: proposed
assets:
  - credentials-and-cryptographic-secrets
  - private-customer-data
  - tenant-scoped-business-content
  - security-audit-evidence
invariants:
  - no-raw-credential-or-document-body-in-log-pipeline
  - decisions-have-minimal-verifiable-audit-evidence
  - log-failure-never-grants-access
  - tenant-a-cannot-query-tenant-b-audit
design:
  - schema-first-structured-events
  - allow-list-fields-at-producer
  - no-full-request-or-response-logging
  - safe-error-codes-and-route-templates
  - redaction-and-schema-checks-at-collector
  - separate-audit-reader-writer-and-admin-roles
  - category-based-retention-and-access-review
  - canary-tests-across-app-proxy-tracing-and-sink
failure_policy:
  - reject-sensitive-logging-output-if-redaction-unavailable
  - preserve-mandatory-durable-audit-for-privilege-changes
  - monitor-dropped-events-and-backpressure
verification:
  - fake-token-and-otp-canary-tests
  - exception-and-sql-parameter-tests
  - trace-metric-and-proxy-leak-tests
  - tenant-audit-query-scope-tests
  - incident-rotation-and-purge-drill
residual_risks:
  - third-party-sdk-automatic-capture
  - privileged-observability-admin-compromise
  - backups-and-exported-log-copies
  - unknown-legacy-debug-paths
owner: security-platform-and-service-owners
```

## 26. Practice Exercise: Fixing Credential Leakage Through Observability

**Context:** A multi-tenant invoicing SaaS runs an API, export worker, PostgreSQL, reverse proxy, and centralized observability. Middleware logs full headers and bodies under `DEBUG`. The ORM prints SQL bind parameters in errors. Export workers log entire queue messages. Access logs record full URLs while downloads use bearer signed URLs. APM auto-captures exception messages and several span attributes. Many teams can view the log dashboard; operators only know "logs are encrypted on disk."

### Tasks

1. **Map data flows** from clients, API, workers, DB, proxies, and SDKs through agents, collectors, indexes, backups, and readers.
2. **List at least 12 leakage spots**, covering passwords, refresh tokens, cookies, signed URLs, SQL binds, invoice bodies, error responses, queue payloads, trace baggage, metric labels, and CI logs.
3. **Classify data** into prohibited from logs, controlled logging, and contract-permitted fields.
4. **Redesign event schemas** for login failure, invoice access denied, export job failed, role grant committed, and credential rotation.
5. **Write safe code examples** replacing `logger.debug(request)` and `logger.error(str(exc))`, mapping exceptions to error codes and correlation IDs.
6. **Propose multi-layer logging configs** across application, proxy, ORM, APM/tracing, collector, index, query API, and retention.
7. **Design a test suite of at least 10 cases:** token canary, nested body, URL-bearing exception, ORM binds, signed URL, trace baggage, CRLF injection, tenant query, policy timeout, and collector failure.
8. **Build an incident playbook** for discovering a real credential in the index: halt emission, revoke credential, audit readers, handle copies, and add regression tests.
9. **Explain limitations** of regex redaction, email hashing, and "deleting lines in the dashboard."
10. **Write an ADR and acceptance criteria** for preserving access/role evidence without storing raw secrets.

### Suggested Solution

- Replace raw request/response logs with **allowlist** events holding server request ID, verified actor ref, action, resource ref, decision, and reason code.
- Exclude usernames/passwords/OTPs/tokens, raw files, signed URLs, and SQL parameters; record errors as **dependency + error category + correlation ID**.
- Proxies/API gateways must strip sensitive query params and headers **before logs are emitted**, rather than relying solely on SIEM filters.
- Workers log only job reference, attempt, state, and error code; job scope must come from an authoritative store.
- For role grants, use a separate durable outbox/event retaining permission evidence without credentials.
- Run canary tests using **synthetic data** against real sinks, including failure paths; verify `DENY` requests emit no bytes or active links.
- If a real token entered logs, evaluate **immediate rotation/revocation**; never conclude safety simply because records were deleted from search UIs.

## 27. Common Misconceptions

**"Data appears only in DEBUG logs, so it's safe."** False. DEBUG gets enabled during incidents, containers still ship logs, and copies persist after turning it off.

**"Logs are encrypted, so logging passwords is fine."** No. Authorized readers and services still see plaintext; logs also replicate widely with independent retention.

**"Just regex-replace the word `password`."** Insufficient. Secrets sit in nested JSON, bearer headers, queries, exceptions, binary encodings, alternate field names, and third-party logs.

**"Hashing emails makes them anonymous."** Not automatically. Emails are dictionary-attackable and deterministic hashes correlate behavior; privacy policies still apply.

**"Deleting events from the SIEM erases the leak."** Doubtful. Agents, queues, snapshots, alerts, exported files, and backups may retain copies.

**"Not logging sensitive data means we can't audit."** False. Audits work cleanly using actor refs, actions, resource refs, decisions, outcomes, policy versions, and transaction/job IDs.

**"An opaque ID is always non-sensitive."** Not always. IDs can still correlate to users or documents; read permissions, retention, and inference risks still apply.

**"Skip bodies, but logging every exception is safe."** No. Library exceptions frequently embed raw requests, SQL binds, URLs, or tokens.

**"Proxies log only URLs, so credentials aren't affected."** False when signed URLs or legacy APIs put tokens in query strings.

**"Structured logging solves everything."** Insufficient. Structured events can still embed raw payloads in fields, and proxies/APMs run separately.

**"No canary found in one test means zero leaks."** Insufficient; cover multiple paths, encodings, formats, and sinks—especially error paths.

**"If logging fails, fail open to avoid blocking users."** False. Audit/logging failure behavior must be explicitly designed; never turn failures into permissions.

## 28. Pre-Deployment Checklist for Keeping Sensitive Data Out of Logs

- [ ] Secrets, PII, payment data, customer contents, and potentially harmful metadata classes are inventoried.
- [ ] Clear split exists between **prohibited from logs** and **conditionally loggable under purpose/controls**, beyond mere regex lists.
- [ ] Applications never dump raw requests, responses, headers, cookies, tokens, URLs, job payloads, or sensitive ORM entities.
- [ ] Log events enforce schemas, allowlists, closed-set reason codes, and authoritative actor/resource sources.
- [ ] Self-constructed `VerifiedPrincipal` objects or client headers are never trusted as identity proof.
- [ ] Raw passwords, MFA codes, recovery secrets, bearer tokens, API keys, private keys, and active signed URLs are never logged.
- [ ] Raw documents, payment details, SQL bind parameters, health data, and unnecessary customer info are omitted.
- [ ] Exceptions, stack traces, SDK errors, crash reporters, and debug profilers are reviewed against secret capture.
- [ ] API gateways, reverse proxies, load balancers, WAFs, and CDN access logs are inspected separately.
- [ ] Route templates and correlation IDs are preferred over raw URLs/queries where feasible.
- [ ] Tracing/APM never passes tokens/PII via baggage, spans, or exception attributes.
- [ ] Metric labels exclude credentials, emails, unneeded document IDs, and dangerous high-cardinality fields.
- [ ] Queues, workers, and DLQs log only scoped job metadata, never dumping payloads.
- [ ] DB/ORM/slow query logs exclude statements/bind values beyond approved diagnostics.
- [ ] CI/CD pipelines, deploy scripts, support tools, and error dashboards never print secrets or connection strings.
- [ ] Protections exist against log injection, control characters, and unbounded input lengths in events.
- [ ] Producer/collector redaction is tested rather than relying solely on one SIEM regex.
- [ ] Mandatory security audits preserve trustworthy evidence without equating `ALLOW` with `COMMITTED`.
- [ ] Logger/collector failures never grant off-policy access; mandatory audits enforce suitable durability/reconciliation.
- [ ] Log producer, reader, admin, export, and backup privileges are restricted with separation of duties where needed.
- [ ] Log query APIs and dashboards enforce tenant isolation and reader-scope boundaries.
- [ ] Retention/data lifecycles vary by log category and cover agents, indexes, backups, and vendors.
- [ ] Synthetic-data canary tests cover success, DENY, exception, retry, timeout, worker, proxy, trace, and collector paths.
- [ ] Tests inspect both log contents **and side effects** on sensitive data, not just HTTP status codes.
- [ ] Incident playbooks for logged tokens/secrets cover revocation, rotation, copy inventories, reader audits, and notification triage.
- [ ] Unverified paths are marked `UNKNOWN` with owners and deadlines rather than marked PASS.
- [ ] Changes to logging schemas, SDKs, proxies, APMs, storage, observability SaaS, or retention trigger security reviews.

## Conclusion

**Never logging sensitive data** is an architectural data-protection decision spanning the entire observability stack, not just masking a password on one line of code. The most effective strategy is **defining required events upfront, allowlisting purposeful fields from trusted sources, logging references and error codes instead of raw payloads, and testing every real log path**. Redaction, encryption, IAM, and retention mitigate risk yet never substitute for **data minimization at the source**. Simultaneously, maintain reliable audits for authentication, authorization, privilege changes, and execution outcomes without injecting credentials or private contents. Combining **least privilege, secure defaults, fail secure, complete mediation, minimized sharing, isolation, and defense in depth** shrinks attack surfaces, bounds blast radius, and establishes clear evidence for pre-deployment architectural review.
