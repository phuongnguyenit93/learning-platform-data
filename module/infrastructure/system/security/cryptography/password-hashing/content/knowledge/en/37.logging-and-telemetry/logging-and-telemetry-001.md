# Keeping Passwords Out of Logs: Designing Secure Logging and Telemetry for Authentication

## 1. Why Can a Single Log Line Nullify Password Hashing?

A system may store passwords properly: using **Argon2id** with a random salt, a benchmarked work factor, a tightly permissioned database, and verification over TLS. Yet if middleware logs the raw request body:

```text
POST /login  {"email":"user@example.invalid","password":"DEMO-CANARY-NOT-REAL"}
```

then **the plaintext password has appeared outside the protection of the password KDF**. Log stores are frequently replicated to search systems, alerting pipelines, APMs, buffers, backups, or observability vendors. Someone with permission to read logs may have no access to the credential database at all, yet still see the secret the database was trying to protect.

**Keeping passwords out of logs** is designing systems so that passwords and authentication secrets **are never placed into logging events, tracing, metrics, crash reports, or telemetry collection pipelines in the first place**. Once a copy of a secret enters a log, zeroing the plaintext from RAM after verification **cannot recall** that copy.

The lesson **"Keeping Passwords Out of Logs"** belongs to the **Logging and Telemetry** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. This module covers storing and verifying passwords safely against offline guessing; distinguishing password hashing from general-purpose encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; using salts, tuning cost factors, upgrading hashes, and securing login flows. Within such a system, logging must provide visibility into KDF errors, brute force, MFA, and migration **without turning the monitoring platform into a store of authentication secrets**.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish between **secrets**, password hash records, operational metadata, and identifying data.
- Identify places where passwords can leak across browsers, gateways, WAFs, frameworks, ORMs, traces, APMs, job queues, and CI.
- Apply **non-collection at the source**, **event allowlisting**, and **supplementary defensive redaction** instead of relying solely on keyword filtering.
- Design structured logs and metrics/tracing to investigate authentication without capturing plaintext passwords, tokens, peppers, or OTPs.
- Write a Python logger example using a fixed schema without passing arbitrary DTOs, requests, or exceptions.
- Test success, wrong-password, timeout, KDF error, password change, reset, and MFA flows using **synthetic canaries**.
- Build a plan for access control, retention, leak detection, and incident response when logs already contain secrets.

## 2. First, Identify What Data Must Never Be Logged

An authentication request involves many types of data. You should not rely on a rule like "just don't log fields named `password`," because field names vary across APIs, languages, and versions.

| Data | Examples | Logging Policy | Rationale |
| --- | --- | --- | --- |
| **Plaintext password** | `password`, `current_password`, `new_password` | **Do not log** at any layer. | Can directly compromise the account or be reused elsewhere. |
| **Password confirmation** | `confirm_password` | **Do not log**. | It is a copy of the new secret, not harmless metadata. |
| **Authentication tokens** | Session cookies, access/refresh tokens, bearer tokens, API keys. | **Do not log full values**. | May allow session hijacking without knowing the password. |
| **MFA/recovery secrets** | TOTP seeds, OTPs, backup codes, reset tokens, challenge secrets. | **Do not log**. | Can bypass MFA or take over the account. |
| **Pepper/keys** | HMAC keys, KMS plaintext keys, private keys. | **Do not log**. | Shared secrets with a large blast radius. |
| **Password hash record** | Argon2id PHC, bcrypt MCF, PBKDF2/scrypt records. | **Do not log the full record**. | Sensitive verifier material that can be used for offline guessing. |
| **Per-record salt** | Random bytes/hex/base64 inside PHC. | Does not need masking like a password, but **do not log full user-linked records/salts** unnecessarily. | Salt is not secret; still poses data-linking and credential-record exposure risks. |
| **Algorithm/profile name** | `argon2id-v19-m65536-t3-p1`, `bcrypt-legacy`. | Can log an **allowlisted profile ID** in internal systems. | Supports cost and migration analysis without containing the digest. |
| **Verification outcome** | `matched`, `rejected`, `verifier_error`. | Can log using standardized codes and appropriate access controls. | Security observability; do not expose account state in public APIs. |
| **KDF duration** | `duration_ms=87` (illustrative value). | Can log/emit as metrics under cardinality limits. | Performance monitoring; does not require the password. |
| **Account ID, IP, user-agent** | Identifying/contextual data. | **Privacy-sensitive data**; collect only for a specific purpose. | Can correlate behavior and identify users. |
| **Random request/trace ID** | Server-generated ID containing no secrets. | Generally appropriate for time-bounded correlation. | Links events without transmitting passwords. |

**Salt is not pepper.** A salt is stored alongside the hash so the verifier can recompute the KDF; a pepper is a secret key stored outside the database in designs that use one. Even so, the fact that salt is not secret **does not** mean you can log the entire PHC string or database row containing user information.

### Do Not Turn a Password into a "Safe Log Value" with SHA-256

```text
WRONG:
  log("pw_sha256", SHA256(password))
  log("password_prefix", password[:3])
  log("masked", password[:2] + "****" + password[-2:])
```

A fast hash of a user-chosen password can still serve as a **secondary verifier for offline attacks**. Partial prefixes/suffixes shrink the guessing space; for short passwords, even a few characters reveal substantial information. Using `HMAC(password, key)` merely to "make it safe to log" also creates a password-recognition store, depends on key protection, and violates data minimization. **You do not need to log any transformation of a password to observe a verification attempt.**

## 3. The Leak Surface: More Than Just Logger Calls in Code

A request can pass through many layers before reaching Argon2id/PBKDF2:

```mermaid
flowchart TD
    A["Browser/Mobile: form and state"] --> B["CDN/WAF/API gateway"]
    B --> C["Load balancer / reverse proxy"]
    C --> D["Framework body parser, middleware"]
    D --> E["Login service: verifier/KDF, MFA"]
    E --> F["Database/secret manager"]
    D -. "Logs / trace / crash dump" .-> G["Observability pipeline"]
    B -. "Inspection / body capture" .-> G
    C -. "Access logs" .-> G
    E -. "Events / metrics / APM" .-> G
    A -. "RUM / session replay / JS analytics" .-> H["Third-party telemetry"]
    G --> I["Collector / queue / search / SIEM / backup"]
```

Each dotted line in the diagram is a place where **collection must be controlled**, not a claim that the component always records passwords. In practice, log sources have different configurations and are sometimes managed by independent teams.

### Leak Source Map

| Layer | Examples of Risky Behavior | Required Checks |
| --- | --- | --- |
| **Web/mobile UI** | Analytics capturing form values, session replay recording keystrokes, crash reporters capturing state. | Disable/mask sensitive fields **before capture**; audit third-party SDKs and scripts. |
| **URL/routing** | Passwords/reset tokens in query/path ending up in history, referrer, or proxy access logs. | Never put passwords in URLs; design recovery tokens and policies to exclude token-bearing URLs from logs. |
| **Edge/WAF/CDN** | Debug request sampling or WAF events containing request body or `Authorization` header. | Audit body sampling policies, header capture, and who can view security events. |
| **Reverse proxy** | Custom access logs recording `request_body`, query strings, or headers. | Log only method, normalized route, status, duration, and request ID. |
| **Framework/middleware** | `logger.debug(request.json)`, auto-logging DTOs, validation errors echoing input. | Block body and sensitive-field logging at a central layer. |
| **Application/KDF** | Logging passwords on Argon2id mismatch or logging the entire hash record during cost upgrades. | Enforce event schema allowlists; never print plaintext or PHC/MCF strings. |
| **ORM/DB driver** | SQL bind parameters logged in debug mode, credential rows dumped. | Disable parameter logging for auth/credentials and protect SQL diagnostics. |
| **APM/distributed tracing** | Span attributes containing request bodies, headers, exception locals, or ORM values. | Allowlist span attributes; configure collectors/agents and sampling appropriately. |
| **Exception/crash** | `repr(request)`, stack locals, or heap/core dumps written to artifacts. | Sanitize errors, disable/restrict dumps per threat model, and enforce access control and retention. |
| **Queue/retry/dead-letter** | Job payloads with plaintext passwords recorded when processing fails. | Never put passwords into queues; design workflows that do not retain plaintext long-term. |
| **CI/deploy/support** | Tests printing real secrets to console, shell tracing, or support tickets with body screenshots. | Test with synthetic secrets, mask stdout/stderr, and review artifact access permissions. |

**Safe logging inside the application does not guarantee the entire system is safe.** For example, the service might log only `auth_error`, while the gateway has already sent a captured copy of the body to an external observability platform. Every TLS termination point and every place that processes request payloads is in scope for evaluation.

## 4. Defense Order: Block at the Source First, Filter as Backup

A safer practice than a regex replacing `password` with `***` consists of four layers:

1. **Non-collection:** never pass form values, request bodies, raw headers, password hash records, or exception locals into the logger or tracer in the first place.
2. **Event field allowlisting:** construct events strictly from approved fields with validated types and values, rather than passing an arbitrary object to a sink.
3. **Fallback filtering at collector/sink:** catch sensitive data that accidentally slips past the first layer, backed by tests and alerting metrics; do not treat this as the primary defense.
4. **Blast-radius limitation:** encryption, access control, minimal retention, access auditing, controlled data deletion, and protection of replicas and vendors.

```text
Password arrives in request body
      |
      +--> Handler uses it ONLY for verification or KDF generation
      |       |
      |       +--> event builder selects ONLY secret-free fields
      |               |
      |               +--> audit logger / metrics / traces
      |
      +--> NEVER enters request-body logger / APM capture / raw queue
```

### Why Does Blacklist Redaction Frequently Fail?

A filter looking only for `password` can miss `pwd`, `currentPassword`, `credentials.secret`, `passwordConfirmation`, `variables.input.passphrase`, URL-encoded keys, multipart payloads, strings embedded in exceptions, or base64-encoded values. Sensitive fields can also appear inside:

- Nested JSON and arrays.
- GraphQL variables, RPC/protobuf messages, or arbitrary objects.
- `Authorization`, `Cookie`, and `Set-Cookie` headers.
- Query parameters and redirect URLs containing recovery tokens.
- Exception messages or formatted strings generated by libraries.
- Third-party SDK payloads that do not go through the same serializer.

**You cannot prove a blacklist is complete** if arbitrary objects are allowed into the logger. Therefore, **predefined field allowlisting** and **not capturing source payloads** are the starting point; redaction is only a supporting layer.

## 5. Designing Structured Authentication Events That Are Safe to Observe

A login event needs to answer: *what operation happened, when, on which version, which outcome category it fell into, how long it took, and whether it hit a rate limit or infrastructure error?* It **does not need** the password or the full credential row.

### Illustrative Event Schema

```json
{
  "event": "auth.password_verify",
  "outcome": "rejected",
  "reason": "credential_mismatch",
  "request_id": "81b9f01e7cd84dd7bd1e47dd2863d3ae",
  "profile": "argon2id_current",
  "duration_ms": 94,
  "environment": "production"
}
```

This is a **synthetic event**, with an illustrative `duration_ms`, not a benchmark measurement. It contains no password, email, OTP, hash record, salt, or IP. `reason` should be an **internal code from a fixed set of values**; do not expose detailed reasons directly to users if doing so could enable account enumeration.

| Field | Type/Constraint | Benefit | Warning |
| --- | --- | --- | --- |
| `event` | Enum from the service. | Identifies login, change, reset, MFA. | Never take the event name from the request. |
| `outcome` | `matched/rejected/error/throttled`. | Categorizes outcomes. | Do not conflate `error` with a wrong password. |
| `reason` | Reviewed enum. | Investigates errors by category. | Never put exception strings or usernames into `reason`. |
| `request_id` | Server-generated opaque random ID. | Correlates events across services. | Do not use the ID as a password/token/session; do not trust arbitrary client strings. |
| `profile` | Allowlisted KDF profile ID. | Tracks Argon2id/bcrypt/scrypt/PBKDF2 and migrations. | Never use a full PHC string or unvalidated arbitrary parameters. |
| `duration_ms` | Bounded, non-negative measurement. | Monitors KDF performance. | Never put passwords into labels. |
| `environment` | Enum `production/staging`. | Distinguishes deployments. | Never dump the entire environment. |

Some systems require per-account **security auditing**. In those cases, consider separating a **strictly permissioned and retention-bounded audit store** from technical metrics and logs. A pseudonymized account reference derived via HMAC can reduce direct email exposure, but **it still allows activity correlation** and should not be treated as fully anonymous.

### API Responses Differ from Internal Logs

```text
Controlled internal log:
    outcome=rejected reason=credential_mismatch

Response sent to client:
    "Invalid login credentials"
```

If a nonexistent account and a wrong password produce noticeably different messages or response times, attackers may probe for account existence. Anti-enumeration must be evaluated without creating unbounded dummy KDF work that causes DoS.

## 6. Python Example: A Logger Accepting Only Allowed Fields

The following example uses the **standard library** and intentionally does not accept `request`, `password`, `credential`, or arbitrary `extra` objects as logging parameters. It emits **a JSON event with constrained types and values**.

```python
import json
import logging
import re
import time
import uuid


EVENTS = frozenset({
    "auth.password_verify",
    "auth.password_rehash",
    "auth.mfa_verify",
    "auth.password_reset",
})
OUTCOMES = frozenset({"matched", "rejected", "error", "throttled"})
REASONS = frozenset({
    "none",
    "credential_mismatch",
    "rate_limit",
    "unsupported_record",
    "verifier_unavailable",
    "mfa_incomplete",
    "rehash_conflict",
})
PROFILES = frozenset({
    "argon2id_current",
    "argon2id_legacy",
    "bcrypt_legacy",
    "scrypt_legacy",
    "pbkdf2_legacy",
    "not_applicable",
})
REQUEST_ID = re.compile(r"[0-9a-f]{32}\Z")


def new_request_id() -> str:
    return uuid.uuid4().hex  # Opaque server-generated ID.


def record_auth_event(
    logger: logging.Logger,
    *,
    event: str,
    outcome: str,
    reason: str,
    profile: str,
    duration_ms: int,
    request_id: str,
) -> None:
    if event not in EVENTS:
        raise ValueError("invalid_event")
    if outcome not in OUTCOMES or reason not in REASONS:
        raise ValueError("invalid_auth_result")
    if profile not in PROFILES:
        raise ValueError("invalid_profile")
    if type(duration_ms) is not int or not 0 <= duration_ms <= 600_000:
        raise ValueError("invalid_duration")
    if type(request_id) is not str or REQUEST_ID.fullmatch(request_id) is None:
        raise ValueError("invalid_request_id")

    safe_event = {
        "event": event,
        "outcome": outcome,
        "reason": reason,
        "profile": profile,
        "duration_ms": duration_ms,
        "request_id": request_id,
    }
    logger.info(json.dumps(safe_event, separators=(",", ":")))


def observe_password_stage(logger, verifier, candidate_password):
    # verifier is assumed to return bool in this example, not the full
    # argon2-cffi API (where mismatch may raise an exception).
    request_id = new_request_id()
    started = time.monotonic()
    outcome = "error"
    reason = "verifier_unavailable"
    try:
        matched = bool(verifier.verify(candidate_password))
        outcome = "matched" if matched else "rejected"
        reason = "none" if matched else "credential_mismatch"
        return matched
    finally:
        elapsed_ms = max(0, int((time.monotonic() - started) * 1000))
        record_auth_event(
            logger,
            event="auth.password_verify",
            outcome=outcome,
            reason=reason,
            profile="argon2id_current",
            duration_ms=min(elapsed_ms, 600_000),
            request_id=request_id,
        )
```

### Security Contract of the Example

- The logger **only** accepts defined fields; no `password` or `raw_request` parameter is passed into `record_auth_event`.
- The `profile` and `reason` codes must be chosen by the service from a trusted set, not copied verbatim from client errors or invalid database records.
- `request_id` is server-generated and validated, not blindly copied from a client header into the log.
- The example function does not log exception objects or `str(exc)`; however, **upstream middleware can still log exceptions and request bodies** if not securely configured.
- `observe_password_stage` illustrates the logging lifecycle; a real application must enforce rate limits before the KDF, look up and validate hash records, map verification errors to standardized categories, protect MFA, sessions, and user data, and limit secret lifetime in memory.
- A `matched` result at the **password stage does not mean login is complete** if MFA is required.
- If **audit logging must succeed before allowing privileged actions**, a separate transactional/outbox policy is needed; this example code does not guarantee log durability.
- Do not write every attempt into public analytics systems. Separate operational logs from security audit logs with distinct access controls and retention policies.

### Dangerous Examples Side-by-Side with Safe Code

```python
# DO NOT DO THIS:
logger.info("login input=%s", request.json)
logger.exception("verify failed for password=%r", candidate_password)
logger.debug("credential_record=%s", stored_phc_hash)
logger.info("bad password sha256=%s", hashlib.sha256(
    candidate_password.encode("utf-8")
).hexdigest())

# DO THIS INSTEAD:
record_auth_event(
    logger,
    event="auth.password_verify",
    outcome="rejected",
    reason="credential_mismatch",
    profile="argon2id_current",
    duration_ms=42,  # Illustrative number only.
    request_id=new_request_id(),
)
```

The lines under `DO NOT DO THIS` are solely for recognizing **anti-patterns**. Do not deploy them, do not run them with real data, and do not use them for "temporary debugging" in production.

## 7. Do Not Let Exception Paths Become a Leak Bypass

Many programs avoid logging passwords on the success path, yet expose data when:

- A hash record is corrupted and the library throws an exception.
- The KDF times out or runs out of RAM.
- The ORM loses connection and the framework prints `locals()`/SQL parameters.
- JSON validation fails and the exception includes the entire request body.
- Generic middleware contains `logger.exception("handler failed: %s", request)`.
- Test code or a debug flag enables body/header logging on HTTP 500 responses.

### Structured Error Classification

| Internal Error | Allowed Event Code | Content Never Attached to Event |
| --- | --- | --- |
| Password mismatch | `credential_mismatch` | Password, candidate hash, stored hash. |
| Unrecognized KDF record | `unsupported_record` | Raw PHC/MCF string and any field containing the digest. |
| KDF out of CPU/RAM or backend failure | `verifier_unavailable` | Request dump, stack locals containing the password. |
| Blocked by rate limit | `rate_limit` | Raw token, account credentials, full IP in metric labels. |
| MFA incomplete | `mfa_incomplete` | OTP/seed/challenge secret. |
| Rehash CAS conflict | `rehash_conflict` | Old hash, new hash, plaintext, full DB row. |

**Do not catch every exception and treat it as a wrong password**: infrastructure errors need separate visibility to detect outages, while still denying access when verification fails. Public APIs should still return appropriate messages that do not leak internal structure.

### Does Debugging Require "Turning On Full Logs"?

No. When investigating a record that fails to verify, use:

- Validated scheme/profile code and parser status.
- Aggregate KDF execution time and resource consumption.
- Verification failure counts and normalized library error codes.
- Request ID for trace correlation.
- Synthetic test vectors simulating the same format/cost.

**Never take plaintext passwords, peppers, or real production hashes and copy them into tickets, chat, or logs** just to reproduce a bug. If inspecting sensitive material is genuinely unavoidable in an extraordinary case, a dedicated access, auditing, and secrecy procedure is required—not a blanket debug flag.

## 8. Protecting URLs, Headers, Cookies, and HTTP Bodies

### URLs and Query Strings

Passwords **should never travel in URLs**. URLs can appear in browser history, referrers, reverse proxies, WAFs, telemetry, analytics, and numerous intermediary systems. For password resets using a link token, design mechanisms to reduce the risk of token leakage through URL logs, referrers, and third-party resources; **never include full URLs with tokens in telemetry events**.

If the system needs the route for metrics, use a **route template** instead of the raw URL:

```text
Avoid:
  request_url=/reset?token=<sensitive-token>
  request_url=/accounts/someone@example.invalid/password

Prefer:
  http.route=/reset
  http.route=/accounts/{account_id}/password
```

### Headers

Headers that should normally be excluded from telemetry or replaced by an approved allowlist include: `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, API key headers, and custom credential headers. Do not log all of `request.headers` simply because the HTTP body is already protected.

### Bodies

Endpoints where capture must be blocked broadly include:

- `/login`, `/register`, `/change-password`, `/reset-password`.
- MFA verify/enrollment, backup codes, and recovery factors.
- OAuth/token exchange, session refresh, or endpoints receiving client secrets.
- Admin provisioning and account invitations carrying secrets.

Do not block only `POST /login`; equivalent endpoints may exist across API versions, GraphQL mutations, RPC calls, mobile SDKs, and legacy support features. If an endpoint returns a temporary password or recovery code, **the response body is also a secret**.

### Frameworks and Proxies

A robust approach is **schema-based or route-level allowlist configuration**, rather than a manually maintained denylist of URLs that is easy to miss. On some proxies, you can log the HTTP status code, processing duration, trace ID, and route template without logging the body or sensitive headers. A WAF may need to **inspect requests to detect attacks**, but the ability to inspect **does not mean** it must persist copies of payloads in logs.

## 9. OpenTelemetry, APMs, and Distributed Traces

**Traces** connect spans from edge → auth service → DB → KMS. In an insecure implementation, tracing can become a pipeline transporting plaintext passwords across organizational boundaries.

### Allowed vs. Disallowed Span Attributes

| Source | Recommended Span Attributes | Avoid |
| --- | --- | --- |
| HTTP server span | HTTP method, **route template**, status, duration, request ID. | Full request/response body, raw full URL with tokens, auth headers. |
| KDF span | Allowlisted algorithm/profile, duration, success/error class, resource budget. | Plaintext password, full PHC/MCF string, pepper, input bytes. |
| DB span | Operation class, duration, normalized DB error code. | SQL bind values, password hash row, raw query containing secrets. |
| KMS span | Operation type, **non-secret key version identifier** when needed, latency. | Plaintext key material, full secrets response. |
| MFA span | Factor type, outcome, latency, throttled/replay state. | OTP, seed, authenticator secret, recovery token. |

### Sampling Is Not Leak Prevention

If you capture secret payloads first and **keep only 1% of traces**, you can still end up storing passwords for a fraction of users. Tail sampling at the collector typically happens **after data has already been created**, meaning secrets may have already traversed agents, buffers, or networks. Strip sensitive data at the **instrumentation source**, then apply collector filtering as a backup layer.

### The Collector Is a Trust Boundary

When using collectors/agents and SaaS vendors:

1. Map where data is created, transmitted, stored, replicated, and deleted.
2. Provide only approved fields; prohibit raw bodies and headers.
3. Protect transport channels and service-to-service permissions.
4. Verify processors/transform/redaction against **actual configuration and pipeline order**.
5. Review permissions for vendor personnel, SRE accounts, alerting, search, exports, and backups.
6. Test exception paths and "debug capture," as that is where many products collect extra data.

A log tagged `masked=true` does not prove all sinks are masked. A failure in ingestion, queues, dead-letter storage, or exporters can persist a **pre-redaction copy**.

## 10. Metrics to Protect KDFs and Logins Without Secrets

Metrics are usually aggregated, yet they can still expose accounts if user identifiers are attached as high-cardinality labels.

| Metric | Labels to Consider | Never Use as Labels |
| --- | --- | --- |
| `auth_password_verify_total` | `outcome`, `profile`, `region` from allowlist. | Username, email, hash record, password. |
| `auth_password_verify_duration_seconds` | `profile`, `outcome` in broad buckets. | Exact user-linked password length, request ID as a label. |
| `auth_rehash_total` | Old/new **profile ID**, CAS outcome. | Old/new PHC string, salt, account email. |
| `auth_kdf_jobs_inflight` | Instance class, profile ID. | Candidate password or full session ID. |
| `auth_kdf_memory_bytes` | KDF class, deployment version. | Heap dump or raw input bytes. |
| `auth_login_throttled_total` | Limiter scope type, policy version. | Full Redis key containing identifier, raw IP in every time series. |
| `auth_mfa_outcome_total` | Factor type, broad outcome. | OTP, TOTP seed, challenge/recovery token. |
| `auth_password_reset_total` | Outcome, approved channel. | Reset URL/token, full email. |

### Observing Offline vs. Online Security Differently

- **Password KDFs** using Argon2id/bcrypt/scrypt/PBKDF2 slow down **offline** guessing if the hash database is compromised. Metrics should measure cost profiles and resource load without storing verifiers.
- **Rate limiting/throttling** mitigates online guessing and credential stuffing; metrics should measure limits and errors without capturing password candidates.
- **MFA** adds authentication evidence; metrics should identify failures and anti-replay without capturing OTPs or seeds.

Never use low KDF latency metrics as an excuse to switch to fast SHA-256; maintain security-approved profiles and manage CPU/RAM budgets.

## 11. Log Injection, Client-Controlled Content, and Identifiers

Even without passwords, fields like `username`, `user-agent`, device names, or HTTP headers can contain newlines, delimiters, and crafted strings designed to **forge log entries** or corrupt pipelines.

```text
WRONG: logger.warning("Login failed for " + request.username)

Risk:
  username contains a newline and text resembling a valid event
  -> log collector misinterprets or unsafely renders it
```

Instead:

- Do not place arbitrary client-controlled data into routine logs unless genuinely necessary.
- Use a **structured event serializer** and a schema that validates type, length, and character set.
- Bound field lengths and encode control characters according to the output format.
- For necessary account investigations, store identifiers in a **separate security audit store** with proper access controls and retention.
- Never embed user input into **metric names**, `reason`, `profile`, or `span.name`: doing so poses both injection and cardinality-explosion risks.

If using HMAC to generate object identifiers for correlation, HMAC only the **account ID** within an approved scope—never HMAC the password to put into logs. HMAC-based pseudonymization still requires key management and carries linkage risks over time.

## 12. Password Hashing, Migration, and Security Logging Specifics

### For Argon2id, bcrypt, scrypt, and PBKDF2

A stored hash record typically carries **KDF metadata + salt + digest**. To investigate compatibility issues, log only the validated **scheme/profile**; never print the full PHC/MCF string or DB row.

Example:

```text
Prefer:
  event=auth.password_verify
  outcome=error
  reason=unsupported_record
  profile=not_applicable

Avoid:
  event=auth.password_verify
  input_password=...
  stored_hash=$argon2id$...
  derived_key_hex=...
```

When record parsing fails, avoid `logger.exception(... raw_record ...)`. Log the `unsupported_record` code and a safe request identifier for investigation. If a record was tampered with to specify extreme cost parameters, the validator must reject it **before invoking the KDF** and log the **error category**, not the record itself.

### For Rehash-on-Login

A login may verify an old hash and then **rehash the newly verified original password** using the current profile and a fresh salt. Useful events include:

- `auth.password_verify`: outcome and old profile ID.
- `auth.password_rehash`: old/new profile IDs and status `attempted/committed/conflict/error`.
- `auth.mfa_verify`: factor status, completed or not.

Do not record the **original password, old/new PHC strings, random salt, pepper, or transaction payload**. When a CAS rehash conflicts with a concurrent password reset, log only `rehash_conflict` according to the schema. **Do not treat a committed rehash as a completed login** if MFA or account status checks have not finished.

### For Peppers and Secret Managers

When a KMS/secret manager fails, log `key_unavailable` or an approved error category, duration, and service version. Do not log secret responses, pepper values, plaintext keys, URIs containing secrets, or environment dumps. **Never disable the pepper and fall back to a weaker verification path just to reduce errors.**

## 13. Canary Testing: Proving Multiple Sinks Do Not Capture Secrets

Do not use real passwords to test log protection. Create a **distinctive synthetic canary** in a controlled test environment, for example:

```text
FAKE-SECRET-LOG-CANARY-TEST-0001
```

This is not a password to be used for any real account and should not be tied to any real user. Send it through all flows that can receive secrets, then inspect **authorized sinks**: application logs, proxies, CDN/WAF, APM, trace collectors, metrics, database debug logs, CI output, error trackers, and standard exports.

### Mandatory Test Matrix

| Scenario | What Must Be Verified |
| --- | --- |
| Login with valid synthetic password in test environment | No canary appears in client analytics, proxies, loggers, APMs, or traces. |
| Login with wrong password | `credential_mismatch` is logged without the candidate password. |
| Nonexistent account | No credentials/body logged; public response prevents account enumeration. |
| Argon2id/bcrypt/scrypt/PBKDF2 verifier error | No exception locals or input recorded; internal error code only. |
| Corrupted/unsupported hash record | Full PHC/MCF string or SQL row is not recorded. |
| KDF timeout/OOM/resource limiter rejection | No request dump in error trackers or limiter logs. |
| Registration/password change | No `new_password`, `confirm_password`, or `old_password` in any sink. |
| Link-based reset/recovery | Full reset URL/token, query string, or response secret is not logged. |
| MFA TOTP failure/success | No OTP, seed, backup code, or challenge secret exposed. |
| Password hash rehash/CAS conflict | Only old/new profile IDs, no hash record or secret. |
| API type/length validation error | Input is not echoed into validation messages or exception strings. |
| HTTP 4xx/5xx, retries, and circuit breakers | Body capture does not turn on automatically on errors. |
| Client with session replay/RUM enabled | Form inputs/mutation payloads are blocked/masked before capture. |
| Redis/job queue/dead-letter retries | Plaintext password is not stored in serialized events. |
| Debug flags or profilers in staging | Configured not to capture secrets and not enabled uncontrolled. |
| Audit exports/backups/log archives | No pre-redaction original copies present. |
| Unicode, URL-encoded, and nested JSON | No field missed due to alternate encoding/formatting. |

### Unit Testing the Event Builder

```python
import io
import logging
import json
import pytest


def test_auth_event_has_only_approved_fields():
    stream = io.StringIO()
    logger = logging.getLogger("test_safe_auth_event")
    logger.handlers.clear()
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addHandler(logging.StreamHandler(stream))

    record_auth_event(
        logger,
        event="auth.password_verify",
        outcome="rejected",
        reason="credential_mismatch",
        profile="argon2id_current",
        duration_ms=12,
        request_id=new_request_id(),
    )
    event = json.loads(stream.getvalue())
    assert set(event) == {
        "event", "outcome", "reason",
        "profile", "duration_ms", "request_id"
    }
    assert "password" not in event


def test_rejects_untrusted_reason():
    logger = logging.getLogger("test_safe_auth_event")
    with pytest.raises(ValueError):
        record_auth_event(
            logger,
            event="auth.password_verify",
            outcome="error",
            reason="attacker-controlled raw exception",
            profile="argon2id_current",
            duration_ms=1,
            request_id=new_request_id(),
        )
```

These tests **only verify the event created by `record_auth_event`**. They do not prove that proxies, frameworks, APMs, or vendors have stopped recording sensitive data. Concluding production readiness requires **integration/canary tests across multiple collection points and inspection of real configurations**.

### Testing Telemetry Fail-Closed Behavior

If the telemetry collector fails, login must not **fail-open** on authentication. Conversely, **telemetry unavailability** does not usually have to prevent users from logging in; this decision depends on the service's **security audit** assurance requirements.

- **Operational metrics/traces:** observability may degrade per policy, while still never issuing a session if password/MFA verification has not succeeded.
- **Mandatory audit for privileged actions:** requires a dedicated buffer/outbox and policy when audit cannot be written; never silently drop mandatory audit obligations.
- **Collector retry/dead-letter:** do not write raw secrets or full requests into queues during error handling.

## 14. Monitoring and Alerting on Secret-Leakage Behavior

You should not make "scanning logs for users' passwords" the primary control: knowing which passwords to search for would require **possessing or recreating the secrets**, making the problem worse.

Better signals include:

- Periodic testing with **synthetic canaries and managed test accounts**.
- Configuration checks disallowing `request_body` capture on authentication routes.
- Detecting rollouts that enable debug mode, exception locals, or trace request payloads against policy.
- Inventorying telemetry SDKs and processors to ensure secret-protection requirements hold through exporters.
- Reviewing route/API schema changes to update **allowlists**, rather than only growing blacklists.
- Tracking audits of who reads, exports, shares logs, or changes retention.
- Alerting on unusual spikes in body capture volume or authentication event payload sizes.

A scanner can detect **common patterns** like `Authorization: Bearer`, `password=`, or PHC prefixes, but cannot prove all secrets are absent. False positives and false negatives must be handled, and the scanner outputs themselves must be protected.

## 15. If a Password Has Already Appeared in Logs: Treat It as an Incident

When an event is found to contain plaintext passwords or tokens, do not merely fix the logger line and consider the matter closed.

### Response Steps

1. **Stop ongoing leakage:** disable the body capture/debug path, deploy a tested configuration, and inspect related components.
2. **Restrict access scope:** tighten read/export permissions on log stores, collectors, dump files, and backups; preserve evidence according to investigation procedures.
3. **Identify affected data:** secret type, timeframe, number of copies, environment, endpoint, vendors, and groups with potential access. Do not create unnecessary additional raw log copies while investigating.
4. **Assess impact:** plaintext passwords, still-valid OTPs, reset tokens, session tokens, peppers, or private keys have different impact levels and revocation procedures.
5. **Execute appropriate revocation/remediation:** tokens/sessions may need revocation/rotation; user passwords may need controlled resets, MFA, and notifications; pepper/key leaks require dedicated key procedures. Do not apply a single "rotate key" action to every data type.
6. **Clean up copies and retention:** coordinate deletion policies, backups, exports, vendors, and evidence/compliance retention obligations. Do not promise every accessed copy can be completely erased.
7. **Prevent recurrence:** update schema allowlists, canary tests, config-change permissions, middleware/APM reviews, and release gates.
8. **Document decisions and notify:** follow the organization's security incident, legal/privacy, and applicable notification procedures.

### Why Is Encrypting Logs Not Enough?

Encryption at rest and TLS protect logs in storage and transit, but readers with legitimate SIEM/APM access can still view captured plaintext. When logs are replicated across multiple sinks or downloaded to personal machines, exposure grows. **The primary solution is keeping secrets out of logs**, then layering encryption and access control on top.

## 16. Access Management, Retention, and Team Boundaries

| Principal/System | Permissions to Restrict | Rationale |
| --- | --- | --- |
| Developer | Metadata needed for debugging only; limit raw event exports. | Reduces exposure to credentials and identifying data. |
| SRE/Operations | Resource visibility, KDF latency, rollouts, and infrastructure errors. | Does not need plaintext passwords, OTPs, or hash records. |
| Security analyst | Permissioned audit access to investigate anomalous signals. | May need detailed correlation, but access must be audited. |
| Customer support | Request status and recovery workflows; never view passwords. | Prevents support staff from becoming a secret-exposure path. |
| External APM/vendor | Minimal technical fields; clear retention/region/access contracts. | Controls data transfer to third parties. |
| CI/CD pipeline | Build/test logs and deploy metadata; never print production secrets. | Protects credentials in artifacts and sub-jobs/consoles. |

A policy can set **different retention periods** for aggregated metrics, operational logs, and security audits. Specific durations must be based on purpose, risk, legal requirements, and organizational standards; there is no single default number suitable for every system.

### Do Not Drop All Logging Out of Fear of Leaking Secrets

Logging nothing makes it difficult to detect brute force, credential stuffing, KDF overload, failed migrations, MFA abuse, and KMS outages. The goal is to **record the right data needed**:

- Event type and standardized outcome.
- Allowlisted KDF profile and verification duration.
- Rate limiter, MFA, and recovery states at a safe level.
- Server-generated correlation ID and policy version.
- Low-cardinality aggregated metrics.
- Controlled identifying audits when justified by a legitimate purpose.

That is the difference between **security-conscious observability** and capturing entire requests "just in case we need to look it up later."

## 17. Common Mistakes

| Mistake | Impact | Correct Practice |
| --- | --- | --- |
| Logging raw request bodies in auth middleware. | Captures plaintext passwords and recovery tokens. | Block body capture at the source; use event allowlists. |
| Redacting only the `password` key at the collector. | Misses nested DTOs, aliases, headers, exceptions, URLs, binary payloads. | Never send raw payloads to telemetry; keep scrubbing as backup. |
| Using `SHA256(password)` in logs. | Creates a fast verifier for offline guessing. | Log only outcome, KDF profile, and latency. |
| Logging the first/last 4 characters of a password. | Leaks part of the secret and shrinks the guessing space. | Do not log any portion of the password. |
| Printing PHC/MCF hash records to see the algorithm. | Expands where credential verifiers are stored. | Log only the validated scheme/profile ID. |
| Assuming salt is public so logging the whole record is fine. | Salt is not secret, but the digest remains sensitive. | Collect only minimal metadata. |
| Disabling the app logger while leaving APM form-field capture on. | Secrets travel through a different sink. | Test end-to-end across every collection layer. |
| Logging full `exception` or `locals()` on KDF errors. | May include passwords and secret manager outputs. | Log error codes and trace IDs; restrict locals/body capture. |
| Putting `Authorization`/cookies into distributed traces. | Session tokens leak to collectors/vendors. | Allowlist headers/attributes; exclude credentials. |
| Logging full reset URLs with query tokens. | Recovery tokens are stored in access logs/analytics. | Use route templates, strip tokens, and reduce referrer leakage. |
| Testing only the successful login flow. | Wrong-password, timeout, and 500 paths leak more often. | Run canary tests on all branches, including edge and collector. |
| Using `user_id`/email as labels on every metric. | High cardinality and user-linkage risk. | Use aggregated labels; separate permissioned audit store. |
| Sending auth payloads to a dead-letter queue when telemetry fails. | Secrets continue replicating in the queue. | Queue only sanitized events; control retries and retention. |
| Enabling debug body logging in production and forgetting to turn it off. | Prolonged unmonitored exposure. | Fail-safe production configuration, reviews, and drift alerts. |
| Thinking TLS/log encryption solves password leakage. | Anyone with log-read access still sees plaintext. | Stop capture right at the source. |
| Having no procedure when passwords are found in logs. | Secrets persist in backups/exports and can still be abused. | Incident response, revocation/remediation, and copy cleanup. |

## 18. Practice Scenarios

**Scenario A — Password hashing is correct, but the reverse proxy logs bodies.** The application stores Argon2id with a random salt, but the proxy has debug enabled and logs the full `/login` JSON.

*Analysis:* Plaintext passwords have left the credential service's trust boundary. Disable body capture at the proxy, inspect stored logs, restrict access, and assess forced resets/incident response. Increasing Argon2id cost cannot fix a password that has already leaked.

**Scenario B — A developer logs `SHA-256(password)` to compare errors.** The team assumes a digest is not plaintext and is therefore safe.

*Analysis:* Fast SHA-256 can become a verifier store for offline guessing. Never log hashes of candidate passwords; use `credential_mismatch`, profile, and request ID.

**Scenario C — APM captures locals only on exceptions.** A `VerificationError` throws a stack trace and saves an object holding the candidate password.

*Analysis:* Normal flows do not leak, but error paths do. Restrict locals capture, scrub at instrumentation and collector, canary-test exception paths, and audit APM permissions and retention.

**Scenario D — Password change has three secret fields.** The service masks `password`, but the logger still records `oldPassword` and `confirmPassword`.

*Analysis:* Blacklists miss aliases; do not log DTOs, avoid `repr` on objects, and use only an allowlist of check outcomes and error codes.

**Scenario E — Rehashing to Argon2id.** A valid login creates a new hash, and the logger prints both the old PHC and new PHC to prove migration worked.

*Analysis:* Two verifiers were duplicated into logs. Record only `old_profile`, `new_profile`, `rehash_committed`, and `cas_conflict` if needed; actual hashes belong only in the credential store.

**Scenario F — Wrong password and nonexistent account return different errors.** Detailed logs distinguishing the two cases are sent to the frontend.

*Analysis:* Internal events can distinguish them if genuinely needed and properly controlled, but public responses must not enable account enumeration. Use a generic public outcome code and evaluate timing and rate limiters.

**Scenario G — Reset link puts the token in the query URL.** The system does not log bodies, yet proxies and browser telemetry record the full URL.

*Analysis:* The recovery token is still exposed. Do not put raw URLs in logs; apply route templates, referrer policies, single-use semantics, TTLs, and revocation procedures.

**Scenario H — MFA OTP is logged upon rejection.** Middleware prints the OTP verification payload to help investigate bots.

*Analysis:* An OTP is a short-lived secret that may still be valid; log only `factor_type`, `mfa_rejected`, `throttled`, and enforce anti-replay—never the OTP or seed value.

**Scenario I — Collector redaction works, but a pre-collector queue stores raw records.** The telemetry vendor reports that passwords are not visible on dashboards.

*Analysis:* Data may already exist in queues, exports, or spools before redaction. Map the entire pipeline, block capture at the source, and inspect intermediate artifacts within authorized scope.

**Scenario J — Production emergency: engineers want to enable `DEBUG_HTTP_BODY=1`.** The service has intermittent KDF errors and needs diagnosis.

*Analysis:* Do not use secret capture as a firefighting measure. Turn on KDF latency/RSS metrics, profile IDs, error codes, and trace IDs; use synthetic test fixtures to reproduce, and require formal approval for any sensitive diagnostics.

**Scenario K — A mobile crash reporter automatically sends login-screen state.** The backend never logs passwords, yet a third-party SDK sends screenshots or typed text on crashes.

*Analysis:* Credential fields must be masked before SDK capture, tested on devices, and governed across vendors and retention; a server-side logging policy alone is insufficient.

**Scenario L — Logs leaked and contain the pepper.** A service printed the raw secret manager response during a deployment error.

*Analysis:* A pepper affects many credential verifiers, unlike a single user's password. Restrict log access, assess exposed copies, and execute a key rotation/versioning plan per architecture—do not merely delete the current log line.

## 19. Pre-Production Checklist for Authentication Logging

- [ ] Data classification is defined for plaintext passwords, KDF records, salts, peppers, OTPs, reset tokens, cookies/sessions, and identifying data.
- [ ] No request/response bodies or full headers appear on auth routes in logs, traces, APM, or gateways.
- [ ] Passwords, field-name variants, confirmations, prefixes/suffixes, `SHA-256(password)`, and `HMAC(password)` are never logged.
- [ ] Full PHC/MCF hashes, derived keys, pepper/KMS secret responses, and raw credential DB rows are never logged.
- [ ] Structured logs enforce a **schema allowlist** with validated event, result, reason, profile, duration, and request ID.
- [ ] Client-controlled fields are never embedded directly into event names, reasons, span names, or metric labels.
- [ ] Raw usernames, emails, and IPs are excluded from high-cardinality metrics; identifying audits, where needed, have clear purpose, access control, and retention.
- [ ] Tracing uses route templates and standardized error codes; it never captures raw reset URLs or `Authorization`/`Cookie` headers.
- [ ] Web/mobile session replay and analytics do not capture forms, passwords, autofill values, or secret-bearing state.
- [ ] Exception handlers, validation errors, SQL parameter logging, crash/heap dumps, and debug modes have been audited.
- [ ] Misconfigured or missing production logging controls are caught by release gates and config-drift alerts.
- [ ] Login, registration, password change, reset/recovery, MFA, rehash, and token exchange all have canary tests.
- [ ] Tests cover success, mismatch, account not found, parser errors, 4xx/5xx, KDF timeouts, and KMS outages.
- [ ] Synthetic canaries are searched across **authorized** sinks including proxies, collectors, APM, and backups/exports, without using real data.
- [ ] Passwords never enter job queues, dead-letter payloads, retry logs, support tickets, or CI stdout.
- [ ] Security auditing is separated from operational metrics; event persistence and failure policies are designed.
- [ ] Log read/export restrictions, TLS/encryption, retention, and access auditing are in place.
- [ ] A runbook exists for passwords/peppers/tokens found in logs: stop capture, scope, revoke/reset/rotate, clean up copies, report.
- [ ] Underlying protections remain active: appropriate Argon2id/scrypt/bcrypt/PBKDF2, salts, work factors, rate limits, MFA, and session controls.
- [ ] Release reviews explicitly state **the surfaces verified and any sinks lacking evidence**, without making absolute claims.

## 20. Takeaways

**The most effective way to keep passwords out of logs is never to send passwords into telemetry in the first place.** Logging should accept only **structured events with allowlisted fields**, with collector redaction serving as a backup layer. You must inspect browsers/mobile apps, proxies, gateways, frameworks, ORMs, APMs, distributed traces, crash dumps, queues, and backups—not just a single `logger.info` call in the service.

Password hashing with Argon2id, bcrypt, scrypt, or PBKDF2 using proper salts and work factors protects against **offline guessing if the hash database is leaked**. Yet a single log containing a **plaintext password** can bypass all of that benefit. Logging protection, MFA, attempt limits, session management, secrets handling, and incident response must be deployed as **complementary layers**, backed by regular canary testing and access reviews.

### References

- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — what not to log, event sources, log injection, and log protection.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login protection, error handling, and anti-enumeration.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salts, peppers, and hash upgrades.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — lifecycle, access control, and protecting secret data.
- OWASP, [Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — error handling and public/internal message boundaries.
- MITRE, [CWE-532: Insertion of Sensitive Information into Log File](https://cwe.mitre.org/data/definitions/532.html) — vulnerability of writing secrets into logs.
- MITRE, [CWE-117: Improper Output Neutralization for Logs](https://cwe.mitre.org/data/definitions/117.html) — log injection/forgery.
- OpenTelemetry, [Documentation](https://opentelemetry.io/docs/) — traces, metrics, logs concepts and collector architecture.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — protecting authentication secrets and password verification.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id algorithm and KDF parameters.
