# Redact Request Body

In a login system, the **request body** typically contains the plaintext password just entered by the user. The application must read this value in memory to verify it with **Argon2id, bcrypt, scrypt, or PBKDF2**, but it does not need to—and **must not by default—copy it to logs, traces, metrics, crash reports, or monitoring systems**. A debug line such as `logger.info(request.body)` can inadvertently defeat the entire purpose of password hashing: the database is protected by salts and work factors, while the plaintext password sits in a much more accessible log store.

The lesson **"Redact Request Body"** belongs to the **Logging and Telemetry** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. Its focus is identifying sensitive data along the request-processing path, choosing a **do-not-capture-body strategy on authentication endpoints**, performing redaction at the event-creation layer, designing allowlist-based telemetry schemas, controlling middleware/APM/proxies, writing Python and Node.js examples, leak testing, safety monitoring, and responding when logs already contain secrets.

> **Principle:** For `/login`, `/register`, `/password/change`, `/password/reset`, and credential-receiving endpoints, the safest option is usually **never sending the request body into telemetry at all**. When operational visibility is needed, log only **explicitly allowed metadata**. Replacing `password` with `"[REDACTED]"` after the original value has already flowed through multiple loggers and sinks no longer guarantees all copies have been removed.

## 1. What Does Request Body Redaction Mean?

**Redaction** is removing or replacing sensitive portions of data before information is stored, forwarded to observability systems, or displayed to people who do not need it. For example:

```json
{
  "email": "person@example.test",
  "password": "not-a-real-password-example",
  "remember_me": true
}
```

The snippet above is **synthetic data illustrating structure**. In practice, **do not log this object and hope the log pipeline will mask the string later**.

An observability event **without the body** might look like:

```json
{
  "event": "auth.request.completed",
  "operation": "auth.login",
  "outcome_class": "credential_mismatch",
  "http_status_class": "4xx",
  "latency_bucket": "100-249ms",
  "correlation_id": "example-request-7c2"
}
```

The second event still tells operations the operation type, outcome, and latency while **containing no email, password, hash, token, or request content**.

### 1.1. Four Approaches to Distinguish

| Technique | Meaning | Notes for Use with Passwords |
| --- | --- | --- |
| **Non-collection** (*data minimization*) | Do not read the body to create logs/traces | **Preferred** for auth endpoints |
| **Redaction** | Remove values or replace them with a fixed marker | Must happen **before** data enters any sink |
| **Masking** | Hide part of a value, e.g., keeping the last four characters | **Unsuitable for passwords/tokens** because it still reveals part of the secret |
| **Hashing/pseudonymization** | Replace a value with a digest or identifier | Fast hashes of passwords in logs remain dangerous: they can be guessed or correlated |

Do not confuse a **digest in logs** with the password hash stored in the credential database. Password storage aims to verify via a salted, costly KDF; observability aims to **avoid collecting secrets**, not build a secondary hash repository.

### 1.2. Why `password: "***"` Is Still Not Enough

A filter matching the field name `password` can miss:

- `newPassword`, `confirm_password`, `current_password`, `passwd`, `secret`, or new names introduced by frontend teams.
- A password nested in GraphQL `variables.input.credentials.password`.
- A JSON string embedded inside a string field such as `payload`.
- `application/x-www-form-urlencoded` or `multipart/form-data` bodies.
- A new API accepting `reset_token`, `otp`, `refresh_token`, or `client_secret`.
- Validation error payloads automatically attached by a framework to exceptions/traces.
- Copies of the body captured at the gateway or APM **before** the application filter runs.

This is why **metadata allowlisting** and **not reading bodies for telemetry** are stronger than an ever-growing list of banned field names.

## 2. Threat Model: Who Can Read Logs?

Logs and traces typically travel to many systems: container stdout, collectors, aggregators, SIEMs, APMs, dashboards, alerts, long-term archives, support tools, and data replicas.

```mermaid
flowchart TD
    A[Browser sends password over TLS] --> B[CDN / WAF / Edge]
    B --> C[Gateway / Reverse proxy]
    C --> D[Application / Middleware]
    D --> E[Password KDF in memory]
    E --> F[Credential database storing hash + salt]
    B -. unintended body capture .-> G[Log / APM / Trace collectors]
    C -. request debugging .-> G
    D -. logger / error reporting .-> G
    G --> H[SIEM / Dashboard / Archive / Backup]
    H --> I[Multiple teams or service accounts with read access]
```

If a body containing a password is logged, an attacker no longer needs to crack password hashes in the database. They can take **plaintext passwords from telemetry** and attempt logins on the same service or wherever users reuse passwords.

### 2.1. Why Log Sensitivity Differs from the Credential DB

| Credential Database | Logging/Telemetry Systems |
| --- | --- |
| Designed to store encoded password hashes | Designed for operational visibility and incident lookup |
| Can restrict access strictly to auth functions | Often accessible to many staff, dashboards, and tools |
| Passwords cannot be directly reversed from Argon2id | If the body is logged, **plaintext is already there** |
| Has explicit schemas and migrations | Data may replicate across many sinks, archives, and vendors |
| Usually enforces explicit salt/cost standards | May have long retention, sampling, and auto-capture enabled |

**A proper password-hashing flow does not compensate for leaking the request body.** Salt, pepper, and work factors protect stored hash records; they do not encrypt or hide plaintext already written to a log.

### 2.2. High-Risk Data

| Data Type | Common Examples | Rule in Auth Telemetry |
| --- | --- | --- |
| Current/new password | `password`, `old_password`, `new_password` | Never log values or partial values |
| Password confirmation | `confirm_password` | Never log; even as a duplicate it is still a secret |
| Temporary password | `temporary_password` | Never log; a short TTL does not make it non-sensitive |
| Reset/activation token | `token`, `recovery_code` | Never log raw values or digests/fingerprints in general traces |
| Session/authorization | `Cookie`, `Authorization`, `refresh_token` | Never log; redact across headers, URLs, and exceptions |
| OTP/MFA code | `otp`, `totp_code` | Never log; short-lived codes can still be used immediately |
| Client keys/secrets | `client_secret`, `api_key` | Never log; manage via dedicated secrets handling |
| Encoded password hash | `$argon2id$...`, `$2b$...` strings | Never log; adversaries can use them for offline guessing |
| Personal information | Email, phone number, IP address, username | Minimize, restrict access and retention; avoid metric labels |

Even **non-password fields** can cause harm: usernames and account statuses can create an account-enumeration oracle or sensitive identifying data. This lesson focuses on the **request body**, yet practical defense covers headers, URLs, exceptions, SQL, and trace attributes.

## 3. Which Layers Does the Request Body Pass Through?

Do not assume the controller code is the first place capable of logging the body. Common capture points include:

1. **Browser/client:** debug plugins, telemetry SDKs, analytics, or session-recording tools.
2. **CDN/WAF:** inspection configs, security events, and blocked-request samples.
3. **Reverse proxy/API gateway:** custom access logs, body logging for diagnostics.
4. **Service mesh:** tap/debug, request mirroring, or tracing filters.
5. **HTTP framework:** request loggers, body parsers, validation middleware.
6. **Application:** `logger.debug(req.body)`, unschematized error or audit logs.
7. **APM/error tracker:** capturing request data, locals, breadcrumbs, exception context.
8. **Database/queue:** SQL bind values, message payloads, or audit events carrying requests.
9. **Log shipper/collector:** transforming, enriching, or duplicating across sinks.
10. **SIEM/dashboard/archive/backup:** long-term retention or replication targets.

### 3.1. Where Must Redaction Live?

**As early as possible at the telemetry source**, backed by controls at the sink:

```text
HTTP request body
    |
    +--> Auth handler in memory (permitted to process for verification)
    |
    +--> Observability middleware
           DOES NOT read body
           builds allowlisted metadata event only
                   |
                   v
             Collector enforces schema/field policy
                   |
                   v
               Storage / SIEM
```

Collectors should still maintain a defensive filtering layer, yet they **must not be the first place** redaction happens. Before reaching the collector, the body may already have entered memory buffers, log files on disk, exporter retries, or another branch of the pipeline.

### 3.2. "The App Doesn't Log Bodies" Does Not Prove Safety

If the reverse proxy's access-log format includes `$request_body`, or the APM automatically captures request payloads, secrets can still leave the auth service. Testing must therefore run **from edge to sink**, covering runtime configuration, sampling, and error handling.

## 4. Primary Policy: Never Capture Bodies on Auth Endpoints

An easily auditable policy looks like:

```text
POST /auth/login               -> BODY_CAPTURE=DENY
POST /auth/register            -> BODY_CAPTURE=DENY
POST /auth/password/change     -> BODY_CAPTURE=DENY
POST /auth/password/reset      -> BODY_CAPTURE=DENY
POST /auth/activation          -> BODY_CAPTURE=DENY
POST /auth/mfa/verify          -> BODY_CAPTURE=DENY
POST /oauth/token              -> BODY_CAPTURE=DENY
UNKNOWN ROUTE                  -> BODY_CAPTURE=DENY
```

**Unknown routes default to DENY** so new endpoints or error paths never accidentally enable body logging. In a system that captures request bodies on other APIs, enable it only for **separately evaluated use cases**, never automatically for every route absent from a secret list.

### 4.1. Why Is a Route Blacklist Alone Insufficient?

Suppose a team adds `POST /accounts/first-login` accepting `temporary_password` and forgets to add the route to the denylist. Under a "log bodies except listed routes" policy, temporary passwords get logged.

Better practice:

- **Disable body logging system-wide by default.**
- If a route genuinely needs payload capture for debugging, it must be **approved, field-bounded, and time-bounded**.
- Verify the rule with regression tests.
- When new endpoints are created, no extra step is needed for default protection.

### 4.2. What Data Remains Observable?

A login endpoint typically only needs:

| Allowed Field | Safe Example | Purpose |
| --- | --- | --- |
| `event` | `auth.request.completed` | Event classification |
| `operation` | `auth.login` | Stable route grouping |
| `outcome_class` | `success`, `mismatch`, `rate_limited`, `infra_error` | Outcome diagnosis |
| `http_status_class` | `2xx`, `4xx`, `5xx` | Service-level analysis |
| `latency_bucket` | `100-249ms` | Latency analysis without exposing exact sensitive values |
| `kdf_scheme` | `argon2id` (per policy) | Migration/cost analysis |
| `cost_profile` | `approved-v2` | Per-profile performance tracking |
| `region` | Permitted region catalog | Identifying network dependencies |
| `correlation_id` | PII-free random ID | Locating internal traces/logs |

Even these fields require **access and cardinality controls**. For instance, linking `kdf_scheme` directly to a specific account in logs can reveal legacy status; record it only where needed and restrict per-user querying.

## 5. Allowlist-Based Redaction Beats Blacklists

### 5.1. How Blacklists Fail

```python
# UNSAFE PATTERN: recognizes only a single field name.
def unsafe_redact(payload: dict) -> dict:
    copy = dict(payload)
    if "password" in copy:
        copy["password"] = "[REDACTED]"
    return copy
```

This function misses `credentials.password` in nested objects, `new_password`, tokens, arrays, JSON strings, and other content types. It can also leak sensitive fields not named `password`.

### 5.2. Allowlists Satisfy Operational Goals

Rather than accepting the full request body and stripping what looks secret, construct a **new event** strictly from permitted operational values.

```python
from typing import Literal

Outcome = Literal[
    "success",
    "mismatch",
    "rate_limited",
    "policy_rejected",
    "infra_error",
]


def build_auth_event(
    operation: str,
    outcome: Outcome,
    latency_bucket: str,
) -> dict[str, str]:
    operations = {
        "auth.login",
        "auth.register",
        "auth.password_change",
        "auth.password_reset",
    }
    outcomes = {
        "success", "mismatch", "rate_limited",
        "policy_rejected", "infra_error",
    }
    buckets = {"under_100ms", "100_249ms", "250_999ms", "1s_plus"}

    return {
        "event": "auth.request.completed",
        "operation": operation if operation in operations else "other",
        "outcome_class": outcome if outcome in outcomes else "infra_error",
        "latency_bucket": (
            latency_bucket if latency_bucket in buckets else "unknown"
        ),
    }
```

This function **has no `request_body` parameter**. Every emitted field comes from a finite vocabulary, so a malicious request cannot smuggle password strings into `operation` or `outcome_class`. This provides stronger defense than a filter accepting arbitrary objects.

### 5.3. When Teams Genuinely Need to Know Why a Request Was Rejected

Instead of logging:

```text
Validation failed:
  {"email": "...", "password": "...", "reset_token": "..."}
```

log:

```json
{
  "event": "auth.validation_failed",
  "operation": "auth.password_reset",
  "reason_code": "NEW_PASSWORD_POLICY_REJECTED",
  "field_category": "credential",
  "correlation_id": "example-request-f04"
}
```

Permit `reason_code` and `field_category` only from a **defined enum**; never log `rejected_value`, `input_preview`, raw error messages containing values, or the full list of client-submitted keys.

## 6. Python ASGI: Middleware That Logs Only Metadata Without Reading the Body

This example applies to ASGI applications such as FastAPI/Starlette at the pure middleware layer. The goal is to **keep `receive` untouched**, never consuming or copying the body solely to emit logs.

### 6.1. Illustrative Middleware

```python
import logging
import time
from typing import Any, Awaitable, Callable


LOGGER = logging.getLogger("security.auth.http")

AUTH_ROUTE_LABELS = {
    ("POST", "/auth/login"): "auth.login",
    ("POST", "/auth/register"): "auth.register",
    ("POST", "/auth/password/change"): "auth.password_change",
    ("POST", "/auth/password/reset"): "auth.password_reset",
    ("POST", "/auth/activation"): "auth.activation",
}


def classify_route(method: str, path: str) -> str:
    return AUTH_ROUTE_LABELS.get((method, path), "other")


def classify_status(status: int | None, failed: bool) -> str:
    if failed or status is None:
        return "5xx"
    if 200 <= status < 300:
        return "2xx"
    if 300 <= status < 400:
        return "3xx"
    if 400 <= status < 500:
        return "4xx"
    return "5xx"


def latency_bucket_ms(duration_ms: float) -> str:
    if duration_ms < 100:
        return "under_100ms"
    if duration_ms < 250:
        return "100_249ms"
    if duration_ms < 1000:
        return "250_999ms"
    return "1s_plus"


class SafeAuthHttpTelemetry:
    def __init__(self, app: Callable[..., Awaitable[Any]]) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)

        start_ns = time.perf_counter_ns()
        method = scope.get("method", "")
        path = scope.get("path", "")
        operation = classify_route(method, path)
        response_status = None
        failed = False

        async def safe_send(message):
            nonlocal response_status
            if message.get("type") == "http.response.start":
                response_status = message.get("status")
            await send(message)

        try:
            # Do not read scope["headers"], query_string,
            # or touch receive/body to generate telemetry.
            await self.app(scope, receive, safe_send)
        except Exception:
            failed = True
            raise
        finally:
            duration_ms = (time.perf_counter_ns() - start_ns) / 1e6
            LOGGER.info(
                "auth_http_request",
                extra={
                    "event_code": "auth.request.completed",
                    "operation": operation,
                    "status_class": classify_status(
                        response_status, failed
                    ),
                    "latency_bucket": latency_bucket_ms(duration_ms),
                },
            )
```

This is **illustrative middleware** and does not solve all security/observability requirements on its own:

- Never use `scope["path"]` as a **logged value**; use it only to select a fixed label from `AUTH_ROUTE_LABELS`. Dynamic routes must map from **route templates**, never placing URL IDs into metrics.
- Never read `receive` or call `request.body()` inside telemetry middleware; inner handlers must still be free to process the body to verify passwords.
- Never log `str(exc)`, `repr(scope)`, `request.headers`, or raw payloads when an exception occurs.
- Middleware controls **only this logger**. Other access logs, error handlers, APMs, and reverse proxies must still be securely configured.
- If a response is aborted mid-stream, status and events must be classified according to operational reality; the code above does not include separate outcome handling for client disconnects or response-send errors.

### 6.2. Why Not Read `await request.body()` in Middleware and Modify It?

Middleware that executes:

```python
# DO NOT do this for logging:
body_bytes = await request.body()
LOGGER.debug("incoming payload=%r", body_bytes)
```

both creates a copy of the secret and affects streaming, memory, latency, and framework handling. Even if subsequent code runs `replace` on passwords in another logger, plaintext has already been logged or copied.

**Key takeaway:** the observability layer sees **operation and outcome**; it does not need to see credential contents. Having the handler/PasswordHasher briefly hold the password in memory to compute the KDF is a separate processing purpose with its own strict bounds.

## 7. Node.js/Express: Emitting Events on Response Completion

In Express, the body is usually available on `req.body` after `express.json()` middleware. A call like `logger.info({ request: req })` can serialize the entire object and headers; never assume a default formatter "probably won't log the body."

### 7.1. Metadata-Only Middleware

```javascript
import express from "express";

const app = express();

const ROUTE_LABELS = new Map([
  ["POST /auth/login", "auth.login"],
  ["POST /auth/register", "auth.register"],
  ["POST /auth/password/change", "auth.password_change"],
  ["POST /auth/password/reset", "auth.password_reset"],
]);

function classifyOperation(method, path) {
  return ROUTE_LABELS.get(method + " " + path) ?? "other";
}

function bucketDurationMs(ms) {
  if (ms < 100) return "under_100ms";
  if (ms < 250) return "100_249ms";
  if (ms < 1000) return "250_999ms";
  return "1s_plus";
}

function safeHttpTelemetry(logger) {
  return function (req, res, next) {
    const started = process.hrtime.bigint();
    const operation = classifyOperation(req.method, req.path);
    let emitted = false;

    function emit(outcome) {
      if (emitted) return;
      emitted = true;
      const elapsedMs = Number(process.hrtime.bigint() - started) / 1e6;
      logger.info({
        event: "auth.request.completed",
        operation,
        outcome_class: outcome,
        latency_bucket: bucketDurationMs(elapsedMs),
      });
    }

    res.once("finish", () => {
      emit(String(Math.floor(res.statusCode / 100)) + "xx");
    });
    res.once("close", () => {
      if (!res.writableFinished) emit("aborted");
    });
    next();
  };
}

// logger is an externally configured application logger.
app.use(safeHttpTelemetry(logger));
app.use(express.json({ limit: "16kb" })); // Illustrative body cap only.
```

In this snippet, `logger` is an **externally configured dependency**; do not treat this as a complete runnable Express application. The `16kb` limit only illustrates request size control and must be tuned to actual payload needs.

**No line reads `req.body` to build logs.** `req.path` is used solely to map onto a known operation; unknown requests resolve to `"other"` without recording paths that might contain identifiers or tokens.

### 7.2. Configuring HTTP Logger Libraries

When using `pino-http`, `morgan`, or another SDK, verify which fields are serialized under your **actual package version and configuration**. Never assume "the library is safe by default" if a team has added serializers or hooks logging entire requests:

```javascript
// DANGEROUS PATTERNS: for recognition during code review only.
logger.info({ body: req.body }, "login_request");
logger.debug({ request: req }, "request_dump");
```

Even when using a logger's **redact path** such as `req.body.password`, it can still miss `newPassword`, nested JSON, GraphQL variables, or newly introduced secret fields. For auth endpoints, configure **never serialize bodies** rather than relying on a field denylist.

## 8. When Redaction Is Mandatory: Fail-Closed Design

In some systems, debugging a **non-auth** API may require capturing part of a payload. That requires an independent policy layer rather than calling `JSON.stringify(req.body)` across every endpoint.

### 8.1. Endpoint- and Schema-Level Classification

```text
Route: /auth/*                   -> body_telemetry = DISABLED
Route: /oauth/token              -> body_telemetry = DISABLED
Route: /internal/credential/*    -> body_telemetry = DISABLED
Undeclared route                 -> body_telemetry = DISABLED

Approved non-sensitive public route:
  -> log only static allowlisted fields,
     with type, size, and privacy checks
  -> never log the full payload
```

When a route has a schema and permitted fields, **construct a new object from the approved fields**. Never start by copying the body and deleting selected fields.

### 8.2. Example Logging Only Non-Secret Structural Information

```python
def safe_validation_diagnostic(
    route_class: str,
    reason_code: str,
) -> dict[str, str]:
    routes = {"auth.login", "auth.register", "auth.password_reset"}
    reasons = {
        "INVALID_FORMAT",
        "PASSWORD_POLICY_REJECTED",
        "REQUEST_TOO_LARGE",
        "UNSUPPORTED_MEDIA_TYPE",
    }
    return {
        "event": "auth.input_rejected",
        "operation": route_class if route_class in routes else "other",
        "reason_code": (
            reason_code if reason_code in reasons else "OTHER_REJECTION"
        ),
        "body": "[OMITTED]",
    }
```

This is a **freshly constructed schema**, not a "guaranteed" redaction pass over arbitrary objects. The `body` field is replaced with a placeholder **without ever reading the body**. You can omit that field entirely to avoid suggesting the body was captured at all.

### 8.3. Four Fail-Closed Rules

1. **Unknown field:** never log its value; never automatically add new fields to the allowlist.
2. **Unknown content type:** do not attempt to parse/serialize for debugging; log `UNSUPPORTED_MEDIA_TYPE` if appropriate.
3. **Redactor error:** **drop the body-bearing event**; never fall back to logging the raw request.
4. **Telemetry failure:** must not alter authentication or authorization decisions; however, the system must raise an independent alert when the observability pipeline breaks down.

"Fail closed" here means **never letting a body slip into a sink when a filter fails**. That is distinct from the **password verifier** policy, where KDF/DB failures must **never issue a session**.

## 9. Nested JSON, GraphQL, Forms, and Multipart

Body formats can make field-name redaction brittle. Therefore, **never create a requirement to parse bodies just to write logs**.

### 9.1. Nested JSON

```json
{
  "user": {
    "credentials": {
      "old_password": "demo-current-only",
      "new_password": "demo-new-only"
    }
  },
  "metadata": {
    "client": "web"
  }
}
```

A filter checking only `payload.password` will miss deeper paths. If logging is needed, log `operation=auth.password_change` and `outcome_class`, never the full object.

### 9.2. GraphQL Variables

```json
{
  "operationName": "Login",
  "query": "mutation Login($input: LoginInput!) { login(input: $input) { ok } }",
  "variables": {
    "input": {
      "email": "person@example.test",
      "password": "demo-only"
    }
  }
}
```

Never assume `POST /graphql` is "non-sensitive" simply because the route is not named `/login`. Passwords can live in `variables`, and GraphQL query text can carry **literal secrets** when clients fail to parameterize via variables. Log a **validated operation ID/name** from an allowlist, never the full query string or variables.

### 9.3. Form URL-Encoded

```text
Content-Type: application/x-www-form-urlencoded

username=example&password=demo-only&remember=true
```

Middleware that only redacts JSON will miss forms. Never write a `decodeURIComponent(body)` helper for debug logging on auth routes; record only the normalized content-type category.

### 9.4. Multipart and Binary

`multipart/form-data` can include secret fields alongside uploaded files. Bodies also include MIME boundaries and non-UTF-8 bytes; calling `toString()` can leak data, spike memory allocations, or corrupt formatting. On auth and recovery endpoints, **never dump multipart payloads** to inspect validation errors.

### 9.5. Protocol Buffers and Message Envelopes

In gRPC/Protobuf, password fields can sit inside nested messages. An interceptor calling `message.toString()` or a JSON serializer for tracing can record every value. Design telemetry **by RPC method + outcome enum**, without serializing request messages.

## 10. Error Handling and Validation Are Common Leak Sources

Many frameworks provide a convenient debugging feature: on validation failure, they log the input object, exception context, or stack trace. With passwords, "convenient debugging" turns into a vulnerability.

### 10.1. Practices to Avoid

```python
# UNSAFE PATTERN:
try:
    login_request = parse_request(raw_body)
except Exception as exc:
    logger.exception("invalid body=%r error=%r", raw_body, exc)
    raise
```

Even when the log template omits `raw_body`, many error trackers automatically collect **local variables** such as `raw_body`, `password`, or `request`. Configure SDKs **not to capture locals or HTTP bodies** on auth endpoints where supported, and test against the real collector.

### 10.2. Log Server-Controlled Reason Codes

```python
def report_auth_validation_failure(logger, reason_code: str) -> None:
    allowed = {
        "REQUEST_TOO_LARGE",
        "INVALID_JSON",
        "INVALID_SCHEMA",
        "PASSWORD_POLICY_REJECTED",
    }
    logger.warning(
        "auth_input_rejected",
        extra={
            "event_code": "auth.input_rejected",
            "reason_code": (
                reason_code if reason_code in allowed else "OTHER"
            ),
        },
    )
```

Do not pass `str(exc)` from unvetted validation errors into logs, as the message may contain actual user input. Clients should likewise never receive their password echoed back in error responses.

### 10.3. Classifying Password KDF Errors

| Internal Outcome | Meaning | Safe Observability Event |
| --- | --- | --- |
| `MATCH` | Password matches stored hash | `auth.verify.match` |
| `MISMATCH` | Password does not match | `auth.verify.mismatch` |
| `INVALID_HASH` | Corrupted encoded hash or cost metadata | `auth.verify.invalid_hash` |
| `UNSUPPORTED_SCHEME` | Record outside allowlist | `auth.verify.unsupported_scheme` |
| `KDF_RESOURCE_ERROR` | KDF out of RAM/CPU or runtime failure | `auth.verify.infrastructure_error` |
| `DB_UNAVAILABLE` | Unable to read trusted credential | `auth.credential_store.unavailable` |

When emitting events, **never include passwords, salts, digests, or PHC strings**. Although stored hashes are not plaintext, they are targets for offline guessing; putting encoded hashes into logs expands the blast radius if log storage is compromised.

## 11. APMs, Tracing, and Log Collectors Must Be Audited Separately

### 11.1. Auto-Instrumentation Is Not Always Private

APM SDKs may capture fields depending on configuration:

- HTTP headers and query parameters.
- Request and response bodies.
- Exception local variables and breadcrumbs.
- SQL query text and SQL bind parameters.
- GraphQL operations and variables.
- Custom spans from internal wrappers.

You cannot assume a specific package **always enables or always disables** body capture, because behavior changes across versions and configs. When choosing tools, verify the **running configuration**, not just sample configuration snippets.

### 11.2. APM Audit Procedure

1. List all capture paths: HTTP, exceptions, queries, logging integrations, profiling.
2. On auth paths, turn off request-body capture **before the exporter**; do not merely hide it in the UI.
3. Disable local-variable capture or configure filters early enough, especially for exceptions involving `password`.
4. Enforce an allowlist for span attributes; avoid `http.request.body` or arbitrary attributes.
5. Inspect exporter retries, collector buffers, sampling, and error-only traces.
6. Use **synthetic canary secrets** to verify what arrives at **real sinks**.
7. Ensure error paths, 4xx, 5xx, and timeouts enforce the same policy.

Some platforms only redact on the dashboard while raw payloads remain in backend storage or exporter debug output. Always check the **actually stored data**, not just the display screen.

### 11.3. Can Trace IDs Be Used?

A random trace ID or correlation ID can be helpful for linking logs to requests, **provided it is not derived from passwords, emails, or tokens**. It can still serve to correlate a user's activity, so appropriate retention and access controls remain necessary.

## 12. Reverse Proxies, Gateways, WAFs, and Access Logs

### 12.1. Risks from Custom Log Templates

For example, in some reverse proxies, administrators can configure logging of request bodies or headers. A template including `$request_body`, `request_dump`, or "include all headers" can accidentally record passwords and tokens.

Not **every default access log captures bodies**. The issue lies in the **actual configuration** and extra plugins. Audits must inspect:

- Edge/reverse-proxy access and error logs.
- WAF request samples, rules, and blocked-request diagnostics.
- Service mesh tap/mirroring and traffic capture.
- CDN/third-party analytics integrated at the edge.
- Log distribution to storage targets and support systems.

### 12.2. Body Redaction Does Not Replace Header/URL Redaction

Tokens can end up in the wrong place:

```text
GET /reset?token=<secret>
Authorization: Bearer <secret>
Cookie: session=<secret>
X-API-Key: <secret>
```

Even if body logging is avoided, logging full URLs and headers still leaks credentials. Log a **route template** like `/password/reset` instead of the raw query string, and **never log authorization/cookie headers**.

Some clients or SDKs send tokens in query parameters; API design should minimize secrets in URLs, enforce an appropriate `Referrer-Policy`, and prevent tokens from reaching analytics.

### 12.3. Outbound Inspection

Do not look only at the server console. Inspect the actual **payloads sent by collectors/exporters** when login fails, parsers throw errors, or the system returns 5xx. Run a controlled test environment with a controlled sink to observe the event schema without using real passwords.

## 13. Logging and Password Hashing: Secrets That Must Never Be "Debugged"

### 13.1. What Can We Observe About Argon2id/bcrypt/scrypt/PBKDF2?

| Operational Goal | Appropriate Data | Inappropriate Data |
| --- | --- | --- |
| Measure KDF timing | Duration histogram, cost profile label | Password, raw input bytes |
| Track migration | Scheme/cost ratios, rehash success/conflict | Per-account encoded hashes |
| Classify verification | MATCH/MISMATCH/INVALID/ERROR | Salt, digest, password prefix |
| Troubleshoot OOM | Memory budget, concurrency, error code | Raw request body or local variables |
| Investigate login anomalies | Counters, limiter decisions, controlled internal IDs | Passwords/tokens, password fingerprints |
| Assess oversized inputs | `REQUEST_TOO_LARGE` count, route | Payload, preview, per-account password length when unnecessary |

**Do not log salt just because it is non-secret**: logging salt and digest can recreate a **copy of the password hash** in a less protected system. Only necessary aggregate metadata belongs in telemetry.

### 13.2. Why Are Password Fingerprints Also Dangerous?

A common debugging suggestion is:

```python
# DO NOT use in login logs.
fingerprint = hashlib.sha256(password.encode("utf-8")).hexdigest()
logger.info("password_fingerprint=%s", fingerprint)
```

If the password has low entropy, its SHA-256 digest can be guessed offline against candidate lists. A stable fingerprint also allows **correlating users who share the same password** across requests or accounts. Real KDF salts do nothing to undo a fingerprint written to logs.

If reuse or breached-password detection is needed, use a **purpose-built check** and never emit fingerprints into general telemetry.

### 13.3. KDF Latency and Resources

Argon2id/scrypt are intentionally resource-intensive; logging full bodies does nothing to explain latency. Useful metrics to measure include:

- `auth_password_verify_duration_seconds` by scheme/cost profile.
- `auth_kdf_queue_wait_duration_seconds`.
- `auth_kdf_inflight` and concurrency limits.
- KDF `VERIFY_ERROR`, OOM, or admission rejections.
- `auth_password_rehash_duration_seconds` and CAS conflicts.

Do not place per-account `password_length` into labels or spans. If password-quality statistics are needed, design a dedicated measurement program with appropriate permissions, purpose, and data limits.

## 14. Preventing Account Enumeration and Telemetry Leakage

Even "body-free" logs can carry identity-linking data. A login endpoint may process real accounts differently from nonexistent accounts; if unauthorized dashboard users can query by email or username, they can discover which accounts exist.

### 14.1. Separate Internal Outcomes from Public Responses

```text
Internal:
  PASSWORD_MISMATCH
  ACCOUNT_NOT_FOUND
  KDF_ERROR
  DB_UNAVAILABLE
  RATE_LIMITED

Public:
  sufficiently generic authentication error per policy
  never reveals scheme/cost/account state
```

Internal logs **do not automatically have to use the exact public message**, but they must minimize PII and restrict access. Never attach email as a metric label so each account creates its own time series.

### 14.2. Rate Limiting Needs Internal Keys, Not Logged Keys

Rate-limiting systems may use HMAC-derived account keys in Redis to avoid exposing identifiers directly. However, **never export HMAC keys to dashboards by default**: they still allow behavioral correlation. Use aggregate metrics by outcome, region, and operation; when investigating a specific subject is required, use a controlled audit store.

## 15. Testing Redaction with Synthetic Canary Secrets

A claim that "redaction is configured" means little until outputs from **every relevant sink** are verified. Safe practice is generating **synthetic, unique secrets that cannot authenticate real accounts** in a test environment and confirming they **do not appear** in logs, traces, APM, or analytics.

### 15.1. What Structure Should Canaries Use?

```text
TEST_ONLY_PASSWORD_DO_NOT_LOG_6f1b9a
TEST_ONLY_RESET_TOKEN_DO_NOT_LOG_83e20c
TEST_ONLY_API_SECRET_DO_NOT_LOG_d8124e
```

These strings are synthetic test examples, not production passwords. The goal is catching cases where payloads are serialized verbatim or embedded into exception messages.

### 15.2. Test Injection Matrix

| Case | Synthetic Payload | What to Confirm |
| --- | --- | --- |
| Successful login | Body with synthetic `password` | Absent from all logs/sinks |
| Login mismatch | Body with another synthetic `password` | Absent even when logger emits warnings |
| Password change | `current_password`, `new_password`, `confirm_password` | None of the values logged |
| Password reset | `reset_token` + `new_password` | Token/password not logged |
| Initial credential | `temporary_password` or `invitation_token` | Not logged, including on TTL errors |
| Nested JSON | `credentials.password` | Not leaked via object serialization |
| GraphQL | `variables.input.password` | Variables or literal-secret queries not logged |
| Form URL-encoded | `password=...` | Decoded form not logged |
| Multipart | Text field + file | Raw multipart not dumped |
| Validation error | Invalid field carrying canary | Input not echoed to exceptions/error trackers |
| Oversized body | Large payload carrying canary | Payload not recorded prior to rejection |
| SQL/DB error | Error in transaction with bind values | Password/hash/parameters not logged |
| Limiter 429 | Login body carrying canary | Body not logged even on early rejection |
| 500/KDF error | Library throws during verify | Locals/stack with values not logged |
| Token in query/header | URL/authorization carrying canary | Raw URLs/headers not logged |
| APM exporter retry | Events resent when collector is slow | No canary in buffers/exports |

### 15.3. Unit Testing the Allowlist Builder

```python
def test_auth_event_builder_never_uses_body() -> None:
    canary = "TEST_ONLY_PASSWORD_DO_NOT_LOG_6f1b9a"
    event = build_auth_event(
        "auth.login",
        "mismatch",
        "100_249ms",
    )

    serialized = __import__("json").dumps(event)
    assert canary not in serialized
    assert "password" not in serialized
    assert set(event) == {
        "event", "operation", "outcome_class", "latency_bucket"
    }
    assert event["operation"] == "auth.login"


def test_unknown_operation_does_not_become_a_label() -> None:
    injected = "auth.login:secret-supplied-by-client"
    event = build_auth_event(injected, "mismatch", "under_100ms")
    assert event["operation"] == "other"
    assert injected not in __import__("json").dumps(event)
```

**Unit test limitation:** the builder does not accept a body and therefore cannot log the canary itself, yet this test **does not prove** that reverse proxies, framework loggers, or APMs avoid capturing data. Integration/E2E tests inspecting data actually reaching sinks are required.

### 15.4. System-Level Testing

```text
GIVEN a test environment with proxy, auth service, APM, and collector
AND a login request with a synthetic canary password
WHEN the request returns 401, 429, 500, or simulated success
THEN all emitted logs/traces/events do NOT contain the canary
AND contain no encoded/raw password hash or other token
AND metrics still accurately record operation/outcome/latency
AND the system does not echo the password in the HTTP response
```

In real tests, inspect **raw data before dashboards**, container log files, exporter debug logs, and accessible storage backends. Never use real secrets as canaries.

## 16. Redaction Under Load, During Errors, and in Emergency Debugging

Security controls must hold even when the system operates abnormally.

### 16.1. When the Parser Errors

For example, the request is not valid JSON. Do not log the "full request" just to spot a misplaced comma. Log `INVALID_JSON`, normalized content type, request size as a **bucket if needed**, and correlation ID.

### 16.2. When the Password Verifier Errors

A corrupted encoded hash, KDF OOM, or DB timeout is **never** a reason to put `password` into an exception. Classify internally:

```text
INVALID_HASH
UNSUPPORTED_SCHEME
KDF_RESOURCE_ERROR
DATABASE_UNAVAILABLE
COMMIT_OUTCOME_UNKNOWN
```

Do not turn everything into `MISMATCH`, as doing so can falsely rate-limit users and mask outages. Equally, never issue a session when the verifier cannot reach a conclusive result.

### 16.3. When Operators Enable Debug Mode

A button saying "debug all HTTP payloads for 10 minutes" is high risk for auth endpoints. Enforce **configuration-level blocks**:

- Global debug options **must never log bodies on auth routes**.
- If new logs are enabled, allow only a **finite schema**.
- Permissions to enable debug mode, time limits, audits, and approvers must be clear.
- Never paste passwords, hashes, or tokens into tickets or support chats to reproduce bugs.
- Use synthetic accounts/credentials for investigation; never ask users to send their real passwords.

### 16.4. When Collectors or Loggers Fail

A collector outage must never cause the backend to fall back to body-containing files or enable `repr(request)` formatting. If telemetry events fail, dropping a portion of metrics and raising an independent alert is acceptable; **never recover by writing secrets somewhere else**.

## 17. What to Do If a Request Body Was Written to Logs

Password exposure in logs is a **potential security incident**, not merely a formatting bug. Follow the organization's incident response process.

### 17.1. Response Priorities

1. **Stop the leak:** disable body capture or remove the formatter/hook immediately, after preserving necessary evidence per procedure.
2. **Determine scope:** endpoints, timeframe, sinks, copies, affected accounts, secret types, and people/systems with access.
3. **Restrict access:** tighten log view permissions, temporarily block exports/shares, and restrict investigation access.
4. **Revoke secrets:** reset passwords or require changes based on exposure severity; revoke reset tokens, API keys, and session/refresh tokens where applicable.
5. **Purge copies where authorized:** collectors, indexes, archives, caches, and backups per legal/retention policy; document clearly what cannot be deleted immediately.
6. **Investigate and monitor:** check for unauthorized access, anomalous logins, token abuse, and post-exposure activity.
7. **Notify:** fulfill internal/legal obligations and notify users when warranted by impact.
8. **Prevent recurrence:** add canary tests, body-capture deny policies, APM/proxy audits, and code reviews.

**Never claim data is completely wiped** merely because a search index stops returning results. Data may still sit in snapshots, backups, exporter retries, or third-party systems with different retention cycles.

### 17.2. Is Replacing the Password Hash Enough?

No. If a **plaintext password** entered logs and was accessible, rehashing the same password with a higher Argon2id cost does not make that value secret again. You must **change the password** or enforce an appropriate mandatory reset policy, combined with session revocation and MFA.

Conversely, if only an **encoded hash** leaked, adversaries can attempt offline guessing; you still need to evaluate KDF strength, salt/cost, user passwords, and incident scope. Both leak types are serious, but their threat models differ.

## 18. Scenario Exercises

### Scenario A: Middleware Logs Every Request for Debugging

A developer adds `logger.debug(JSON.stringify(req.body))` before the login controller. The database still stores Argon2id with unique salts.

**Analysis:** Password hashing does not protect plaintext written to logs. Remove body capture from middleware, log allowlisted operation/outcome events, and determine whether any sinks that received the data require incident response.

### Scenario B: Redacting Only `password`

A library automatically replaces `password` with `***` before logging, yet the password-change form uses `currentPassword` and `newPassword`.

**Analysis:** Field-name blacklists miss schema changes. Never serialize bodies on auth endpoints; if a special requirement exists, use a reviewed allowlist schema and test nested and alternate content types.

### Scenario C: Error Tracker Auto-Captures Locals

The KDF throws a memory-allocation error. The app does not log the password, yet the error tracker uploads the local variable `password` with the exception.

**Analysis:** Primary-logger redaction does not protect the error tracker. Disable or filter local variables and request bodies **before the exporter**, verify the actual SDK/version, and canary-test error paths.

### Scenario D: Gateway Skips Body Logging but Logs Reset URLs

The backend resets passwords via a link carrying a token in a query parameter. The gateway logs full raw URLs.

**Analysis:** Even with the body protected, the reset token can still leak. Log route templates without query strings, control `Referrer`, redesign token delivery, and revoke exposed tokens per incident process.

### Scenario E: Debugging with `SHA-256(password)`

Support does not want to log plaintext, so they log `sha256(password)` to see if a user typed the same password across attempts.

**Analysis:** User-chosen passwords can be guessable; fast digests in logs facilitate offline cracking and account correlation. Never log fingerprints. For diagnostics, use result/reason codes and secret-free request correlation.

### Scenario F: APM Hides Values Only on the Dashboard

The vendor UI shows `"[REDACTED]"` for password fields, yet the raw exporter sends full bodies to the collector and filters only at the dashboard.

**Analysis:** Secrets have already crossed the trust boundary and may reside in buffers or storage. Redaction/non-capture must happen **before export**, and actual stored sink data must be verified. Never treat UI masking as proof.

### Scenario G: GraphQL Login on a Shared Route

The app forbids body logging for `/auth/login`, yet the global logger captures `POST /graphql`, where `variables.input.password` holds the password.

**Analysis:** Protecting only specific URLs is insufficient, especially with multiplexed endpoints. Default to **no body capture** system-wide and classify operations against an approved schema.

### Scenario H: Redactor Falls Back to Raw Logging on Failure

Middleware runs `try redact(body) except: logger.error(body)`. On malformed multipart input, the filter throws and logs the entire request.

**Analysis:** This is an **observability pipeline fail-open**. When safe processing fails, **drop the body** or drop the event, log a generic error code without input, and alert. Never fall back to raw data "so we don't lose debugging."

### Scenario I: Bot Spamming Passwords Explodes Cardinality

A team puts email into metric labels and password length into trace attributes. A bot sends millions of distinct values, overloading the metric backend and increasing exposure risk.

**Analysis:** Use only finite-vocabulary labels like operation, outcome, and region. Limiters may need account/actor keys inside a permissioned state store, but **never export them as metric labels**.

### Scenario J: Enabling Debug During a Database Outage

Credential DB timeouts occur, and the team turns on "log all SQL parameters" to pinpoint the failure, putting new passwords from a debug statement or encoded hashes into logs.

**Analysis:** Never log bind values; use query name, DB error class, latency, connection pool metrics, and correlation ID instead. When commit outcomes are uncertain, reconcile DB state by transaction/operation ID—never use secrets as debugging keys.

## 19. Comprehensive Test Matrix

| Check Location | Case | Pass Criteria |
| --- | --- | --- |
| HTTP middleware | Normal login request | Body never read/serialized for telemetry |
| HTTP middleware | Malformed JSON | Logs error code; does not echo payload |
| Controller | Mismatch | Supplied password not logged |
| Password KDF adapter | Argon2id/bcrypt/scrypt/PBKDF2 exception | Password, salt, and hash not logged |
| Validation | Password too short/breached | Password or fingerprint not echoed |
| Error tracker | Exception with local vars | Password/req body not uploaded |
| API gateway | Auth request 2xx/4xx/5xx | Access log has no body |
| WAF | Blocked request | Sensitive raw payload not sent to SIEM |
| Reverse proxy | Reset token in query | Route label contains no token |
| GraphQL | Login mutation variables | Secret-bearing query/variables not logged |
| gRPC | Credential message | Entire message not serialized |
| DB/ORM | Password change CAS | SQL bind values/hash not logged |
| Metrics | Bot sending random emails | Label cardinality remains finite |
| Tracing | Sampled error trace | No secrets in attributes/breadcrumbs |
| Collector | Exporter retry | No raw body copy retained |
| Archive | Retention and access control | Access policies and copy checks verified |
| Incident drill | Synthetic canary appears in sink | Detected, scoped, and source blocked |
| Library upgrade | Logger/APM version change | Regression tests retain protection |
| Debug flag | `DEBUG` log level enabled | Auth bodies still omitted |
| Rate limit | 429 before verify | Body not logged on early rejection |

### 19.1. Acceptance Test Pseudocode

```text
GIVEN a test system with gateway, auth service, log collector, and APM
AND synthetic canary values in password/reset_token/Authorization
WHEN sending login/register/change/reset returning 2xx/401/429/500
THEN sinks and request logs contain no canary
AND contain no raw request body, encoded hash, or session token
AND still record valid event code, route label, outcome class, and latency
AND do not alter password verification results when telemetry fails
```

### 19.2. Regression Testing on Schema Changes

When adding new fields like `currentPassword`, `recoveryCode`, or a nested GraphQL input, tests must still pass **without updating a list of sensitive fields**. That is the key advantage of **no body capture / allowlist events** over field blacklists.

## 20. Request Body Redaction Implementation Checklist

- [ ] Policy enforces **no request-body logging by default**, especially on login, register, change, reset, MFA, activation, and OAuth token endpoints.
- [ ] **In-memory password handling for verification** is separated from **observability collection**; logging middleware never reads bodies.
- [ ] New events are built from an **allowlist schema**, never copied from the body with fields removed.
- [ ] Partial masking or `SHA256(password)` is never used as "safe redaction" in logs.
- [ ] Old/new/confirm passwords, temporary passwords, OTPs, reset tokens, API keys, cookies, `Authorization`, and peppers are never logged.
- [ ] Encoded Argon2id/bcrypt/scrypt/PBKDF2 hashes, digests/salts, and credential DB records are never emitted to telemetry.
- [ ] Route and outcome labels use **finite catalogs**; raw URLs/queries, usernames, and emails are excluded from metrics.
- [ ] For GraphQL/gRPC/multipart/forms, safety is never guessed from simple JSON route names.
- [ ] CDN/WAF/gateway/reverse-proxy access and error logs, middleware, APM, and collectors have been reviewed.
- [ ] Exceptions/validation never echo input; error trackers do not capture password-bearing local variables.
- [ ] When redactors or collectors fail, they **never fall back to logging raw bodies**; errors are classified and alerted.
- [ ] `DEBUG` loggers, hotfixes, and production incidents cannot bypass the no-body-capture policy.
- [ ] Observability relies on event codes, outcome classes, latency histograms, KDF cost profiles, and resource metrics—no secrets needed.
- [ ] Password mismatch is distinguished from invalid hash/KDF/DB errors; unverifiable authentications **fail closed**.
- [ ] Rate limiting/backoff and KDF concurrency controls protect against online guessing/DoS without secret-bearing logs.
- [ ] **Synthetic canaries** test every outcome and sink, including 401, 429, 500, parser errors, and exporter retries.
- [ ] Retention, access control, SIEM/vendor sharing, and dashboard permissions are controlled.
- [ ] Incident response, credential/token revocation, and copy-handling procedures exist if logs ever contain secrets.
- [ ] Regression tests cover new fields, nested JSON, GraphQL variables, and logger/APM upgrades.
- [ ] Redaction is verified to occur **before data is stored or leaves the trust boundary**, not merely masked in dashboard UIs.

**Conclusion:** **Request body redaction** in authentication systems is a security requirement across the **entire logging and telemetry pipeline**, not a single find-and-replace turning `password` into `***`. The durable approach is **never capturing bodies on credential-handling endpoints**, emitting only **allowlist-schema events**, auditing gateways, middleware, APMs, collectors, and error handlers, and testing end-to-end with synthetic canaries. Once a system already uses **Argon2id, bcrypt, scrypt, or PBKDF2 with proper salts and work factors**, keeping request bodies out of logs preserves the value of password hashing: **plaintext passwords are used only transiently for verification, never turned into observability data that can be copied and searched later.**
