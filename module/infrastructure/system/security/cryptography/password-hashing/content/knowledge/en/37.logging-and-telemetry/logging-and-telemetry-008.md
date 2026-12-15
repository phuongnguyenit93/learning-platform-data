# Secret-Free Telemetry: Observing Authentication Systems Without Exposing Credentials

## 1. Why Must Telemetry Be Designed to Contain No Secrets?

Within the **Logging and Telemetry** chapter, the lesson **"Secret-Free Telemetry"** guides how to collect logs, metrics, traces, and security events to operate an authentication service without turning the observability platform into a second credential store.

The **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module focuses on storing and verifying passwords safely against offline guessing, distinguishing password hashing from general encryption, comparing **Argon2id, bcrypt, scrypt, and PBKDF2**, using salts, tuning work factors, upgrading hashes, and securing login flows. Those operations handle sensitive inputs at runtime. If an application writes request bodies, exceptions, headers, local variables, or user objects into telemetry, passwords and tokens can escape the auth service's security boundary.

For example, `POST /auth/login` receives a password over TLS, reads the password hash from the database, runs Argon2id verify, and issues a session. A debug line like `"login request = request.json"` can record the password verbatim. An APM agent capturing request bodies or exception locals automatically can do the exact same thing even without any explicit password-logging call in code.

**Safe telemetry is not "scrubbing the word `password` out of logs after writing them."** Events must be designed to hold only approved fields right at the source, with automatic data-collecting SDKs/agents locked down and every export path tested.

### Learning Objectives

After this lesson, learners will be able to:

1. Identify passwords, password hashes, tokens, peppers, keys, and identifying data requiring protection.
2. Distinguish logs, metrics, traces, audit events, crash reports, and session replay.
3. Design **allowlist** event schemas rather than serializing full requests and blacklisting fields.
4. Record login successes/failures, KDF latency, resets, and MFA without sending secrets into telemetry.
5. Understand risks from exception messages, stack locals, headers, URLs, baggage, and ORM debug output.
6. Use random correlation IDs and cardinality-bounded metrics.
7. Separate operational telemetry from security audits requiring account-level traceability.
8. Configure APM/OpenTelemetry and SDKs to exclude request bodies, credentials, locals, and sensitive session replay.
9. Test using synthetic secrets, canaries, and outbound payload inspection.
10. Protect the telemetry store itself through access controls, encryption, retention, auditing, and incident response.

**Principle:** collect only the data needed to answer specific operational or security questions; never collect secrets merely because an SDK can capture them.

## 2. What Does Telemetry Include and What Can Each Channel Leak?

| Data Type | Primary Purpose | Useful Examples | Secret Risks |
|---|---|---|---|
| **Application logs** | Explain events in code | `AUTH_LOGIN_REJECTED`, `KDF_ERROR` | Messages, object serialization, request bodies, exception text |
| **Metrics** | Track counts, distributions, trends | Login failures, KDF p95 latency, queue depth | Labels carrying emails, user IDs, tokens, or hashes inflate cardinality and leak data |
| **Distributed traces** | Follow requests across services | Span duration, dependency errors | Attributes, baggage, URLs, headers, SQL parameters |
| **Security audit events** | Record auditable actions | Password changed, MFA disabled, key rotated | May expose PII/tokens if schema is unbounded |
| **Crash/error reports** | Investigate exceptions and crashes | Error class, stack summary, release | Exception messages, locals, heap/core dumps |
| **Session replay** | Reproduce UI interactions | Routes, clicks, form flows | Passwords, OTPs, recovery codes, personal data in DOM/state |
| **Profiling/diagnostics** | Find bottlenecks and memory issues | CPU samples, allocation aggregates | Heap/object values, arguments, environment, process memory |

No telemetry type is automatically "safe." A metric counter with label `email=user@example.com` still leaks personal data. A trace without passwords that carries an `Authorization: Bearer` token still exposes access.

### 2.1. Distinguishing Three Data States

- **Raw secrets:** passwords, OTPs, reset tokens, API keys, refresh tokens, signing keys, peppers, plaintext DEKs.
- **Sensitive credential verifiers:** password hashes, accompanying salt/cost metadata, token verifiers, wrapped keys. Salts usually need not be secret, yet **full password hashes remain sensitive** because they enable offline dictionary attacks.
- **Permissible metadata:** stable error codes, phases, releases, KDF profile IDs, latency buckets, independent correlation IDs—subject to privacy and cardinality review.

Never put full encoded password hashes into logs just because "they aren't plaintext." If a hash database or log store leaks, adversaries can use the salt and cost for offline dictionary attacks. **Logs must not become a second copy of the credential store.**

### 2.2. Examples of Fields to Exclude

~~~text
password
current_password
new_password
password_confirmation
otp
mfa_code
reset_token
magic_link
recovery_code
authorization
cookie
set-cookie
access_token
refresh_token
session_id
api_key
client_secret
pepper
private_key
database_url
password_hash
encoded_hash
wrapped_dek
~~~

This list is only a starting point. Frameworks and domains use other names such as `pwd`, `credential`, `auth_context`, `login_form`, `secret_value`, or `token_response`. Therefore, **field allowlisting** is safer than redacting only a few common names.

## 3. Threat Model: Which Boundaries Does Telemetry Cross?

A typical observability flow:

~~~mermaid
flowchart LR
    A["Browser / Mobile"]
    B["API Gateway"]
    C["Auth Service"]
    D["Credential DB"]
    E["Logger / APM SDK"]
    F["Collector / Agent"]
    G["Telemetry SaaS / Storage"]
    H["Dashboard / Alert / Export"]
    A --> B --> C
    C <--> D
    B -. "Access logs" .-> E
    C -. "App logs/traces" .-> E
    C -. "Crash / diagnostics" .-> E
    E --> F --> G --> H
~~~

Each component can produce a copy of the data:

- Gateways record URLs, query strings, headers, or request sizes.
- Frameworks record request bodies, validation errors, or object contexts.
- ORMs record SQL and bind parameters.
- Auth services record exceptions or login contexts.
- APM agents auto-instrument HTTP/DB clients.
- Collectors append host/process metadata or local variables.
- Vendors keep events, backups, indexes, and exports.
- Dashboards, alerts, tickets, or ChatOps bots replicate events elsewhere.

### 3.1. Who Can Read Telemetry?

Threat models must account for:

1. Support staff allowed to view error dashboards without permission to read the credential database.
2. Engineers or vendors permitted to download traces or crash reports.
3. Compromised telemetry accounts or shared public links.
4. Adversaries breaching buckets, collectors, log pipelines, or backups.
5. Users with host access reading agent buffers, spool files, or crash artifacts.
6. Analytics, search, or AI tools connected to ingest event contents.

An event harmless on its own can become sensitive when combined with IPs, emails, user IDs, timestamps, and login behavior. **Privacy and security must be evaluated across the combined dataset**, not field by field in isolation.

### 3.2. Questions to Answer

- Where is data created: client, gateway, framework, service, DB driver, OS, or SDK?
- What adds context automatically?
- Which fields leave the process via export?
- Does the collector use local spools, retry queues, or dead-letter queues?
- Does the vendor maintain independent backups, regional replication, or retention?
- Who can view, download, query, share, or export?
- When an event is deleted, are copies in alerts, tickets, and backups handled too?

You cannot declare "telemetry contains no secrets" just by grepping `logger.info(password)` in source code. You must inspect **SDK auto-capture and the entire downstream pipeline**.

## 4. Allowlist Schemas: Start from Permitted Data

### 4.1. Blacklists Easily Miss Cases

A weak approach serializes the request and pops a few keys:

~~~python
# UNSAFE PSEUDOCODE
payload = request.json
payload.pop("password", None)
payload.pop("token", None)
logger.info("request=%s", payload)
~~~

This approach misses:

- `new_password`, `currentPassword`, `pwd`.
- Secrets nested deeply in objects.
- Headers/cookies attached automatically by middleware.
- Tokens in query strings or URLs.
- Exceptions/locals outside `request.json`.
- New fields added in future releases.

**Allowlisting** constructs events solely from predefined values:

~~~json
{
  "event_code": "AUTH_LOGIN_REJECTED",
  "subsystem": "auth",
  "phase": "password_verification",
  "reason_code": "CREDENTIAL_MISMATCH",
  "kdf_profile": "argon2id-v3",
  "release": "auth-2026.11",
  "correlation_id": "random-independent-id"
}
~~~

This is a synthetic event. It carries no passwords, hashes, emails, usernames, raw IPs, tokens, or request bodies. Field values come from controlled enums or constants.

### 4.2. Designing Schemas Around Operational Questions

| Question | Usable Fields | Unneeded Data |
|---|---|---|
| At which step did login fail? | `phase`, `reason_code` | Password, username, body |
| Which KDF is slow? | `kdf_profile`, `duration_bucket` | Full encoded hash, salt, password |
| Is a queue backed up? | `queue_depth_bucket`, `wait_ms_bucket` | Request object |
| Which release introduced errors? | `release`, `service_version` | Environment dump |
| Did a DB dependency fail? | `dependency_code`, `error_class` | SQL bind values, connection string |
| Did the reset flow fail? | `recovery_phase`, `reason_code` | Reset URL/token, email, OTP |
| Did MFA fail? | `factor_type`, `outcome` | TOTP code, recovery code, secret seed |
| Did session issuance fail? | `token_service_code` | JWT, refresh token, cookie |

### 4.3. Field Values Must Also Stay Stable

Favor small enums, clear names, and versioned schemas. Never take raw user-supplied strings as `reason_code`, `event_name`, `span_name`, or metric labels.

An event may use `reason_code=KDF_INTERNAL_ERROR`; never use `reason_code="Invalid password for alice@example.com"`. Fields must be checked for both **content and cardinality**, not merely field names.

### 4.4. Do Not Let Free-Form Messages Become a Data Dump

Messages like `"Login failed for user input"` look readable yet are rarely necessary. Using `event_code` and structured fields simplifies querying, dashboards, and testing while keeping raw inputs out of strings.

When extra investigative context is truly needed, add a **reviewed field with a schema, owner, purpose, privacy classification, and retention**—never take shortcuts like `extra=request` or `debug_context=user`.

## 5. Recording Logins and Password Verification Safely

### 5.1. Separate Auth Outcomes from System Errors

Never log every failed login as a generic exception. Classify internally:

| Internal Outcome | Meaning | Appropriate Telemetry |
|---|---|---|
| `CREDENTIAL_MISMATCH` | Candidate password did not match | Aggregate counter; never log password |
| `ACCOUNT_POLICY_DENIED` | Account locked/disabled or policy denied | Policy reason code; evaluate privacy |
| `MFA_REQUIRED` | Additional factor needed | Factor type and outcome |
| `KDF_PROFILE_INVALID` | Hash record malformed or disallowed | Error code, profile parser category |
| `KDF_INTERNAL_ERROR` | Library/worker encountered an error | Allowlisted error class, worker profile |
| `CREDENTIAL_STORE_UNAVAILABLE` | DB/credential service failed | Dependency code, latency bucket |
| `RATE_LIMITED` | Request throttled | Scope bucket, policy ID |
| `SESSION_ISSUANCE_ERROR` | Failed to issue session | Service code, error class |

**Client responses** can be normalized to curb user enumeration. Internal telemetry can still distinguish failure categories needed by operations without attaching usernames or emails to broad events.

### 5.2. Never Log Password KDF Inputs

Never record:

- Candidate passwords or new passwords.
- Full encoded password hashes, salts/digests, or peppers.
- KDF input buffers, request bodies, or credential objects.
- Exception messages if those messages can embed input.
- Raw tokens, session cookies, or recovery codes.

Operational troubleshooting normally needs only **scheme/profile ID, phase, duration, queue wait, error category, and release**.

### 5.3. Password Mismatch Is Not a KDF Crash

A user mistyping a password is a normal verification result. Never ship exceptions containing passwords to crash trackers. If a KDF library signals mismatches via an exception type, the adapter should map it to `CREDENTIAL_MISMATCH` per the library contract without logging the exception string.

Conversely, malformed hash records, out-of-policy costs, or native worker crashes are distinct technical failures. Never lump all of them into "wrong password" when operations need to detect corrupted data or outages.

### 5.4. Do Not Turn Timing or Telemetry into Enumeration Channels

Public metrics or dashboards must not display per-email or per-account events without justification. Endpoint responses likewise must not reveal account existence via differing statuses or messages beyond evaluated designs. Security audits requiring per-account tracking belong in a separate system with proper permissions and retention.

## 6. Metrics: Few Labels, Bounded Cardinality

Metrics aggregate into time series. If a label takes many unique values, cardinality explodes, consuming memory/indexes and risking data exposure.

### 6.1. Safer Metric Examples

~~~text
auth_login_total{
  outcome="rejected",
  reason="credential_mismatch",
  client_type="web"
}

password_kdf_duration_seconds{
  scheme="argon2id",
  profile="argon2id-v3",
  operation="verify"
}

password_kdf_queue_wait_seconds{
  pool="auth-kdf",
  operation="rehash"
}

password_rehash_total{
  from_profile="bcrypt-legacy",
  to_profile="argon2id-v3",
  result="deferred_capacity"
}
~~~

Metric names and labels above are illustrative. Label values must come from a **controlled finite set**.

### 6.2. Labels to Avoid

~~~text
user_email="alice@example.com"
username="alice"
password_hash="encoded-password-hash"
session_id="..."
access_token="..."
raw_ip="203.0.113.10"
request_url="/reset?token=..."
exception_message="..."
~~~

Emails, usernames, and IPs can be personal data; password hashes are sensitive verifiers; sessions/tokens are credentials; URLs can hold reset tokens; exception messages lack cardinality and privacy guarantees.

Never use `user_id` as a default Prometheus/OTel metric label. When per-account investigation is required, use permissioned audit events or a dedicated abuse-detection store.

### 6.3. Buckets Instead of Raw Values

Rather than storing exact high-resolution numbers, use buckets:

- `duration_bucket=100_500_ms`.
- `queue_depth_bucket=10_25`.
- `request_size_bucket=1_4_kib`.
- `risk_band=low|medium|high`.

Buckets should be coarse enough to avoid fingerprinting users or inflating cardinality while still surfacing issues.

### 6.4. KDF Profiles Make Useful Labels

`scheme=argon2id`, `profile=argon2id-v3`, and `operation=verify|hash|rehash` are relatively stable, finite labels. Never use full encoded hashes or arbitrary parameters read from records as labels.

If hundreds of legacy profiles exist, normalize them into **approved profile cohorts** or run separate aggregate reports. Validate cost metadata before calling the KDF; telemetry is not the place to dump raw records.

## 7. Traces and OpenTelemetry: Never Propagate Secrets Through Context

### 7.1. Span Attributes

A span may record:

~~~text
span.name = "auth.password.verify"
auth.scheme = "argon2id"
auth.profile = "argon2id-v3"
auth.outcome = "success"
kdf.duration_ms = 143
~~~

These fields describe the operation without carrying passwords. Never add `auth.password`, `user.password_hash`, `http.request.body`, `http.request.header.authorization`, or cookies onto spans.

### 7.2. Baggage Can Spread Across Many Services

Distributed tracing baggage and context propagation carry data between gateways, auth services, session services, and downstream systems. If baggage holds emails, tokens, or secrets, those values can appear in numerous spans and logs far beyond their origin.

Propagate only essential correlation metadata governed by a schema and appropriate permissions. **Never put passwords, OTPs, API keys, bearer tokens, or reset tokens into baggage, trace state, span names, or correlation IDs.**

### 7.3. URL and Header Capture

Auto-instrumentation can record HTTP URLs, routes, headers, and request/response metadata. Ensure you:

- Prefer route templates like `POST /auth/login`; never save raw query strings.
- Never capture `Authorization`, `Cookie`, `Set-Cookie`, or custom auth headers.
- Never capture bodies on login, password change, reset, MFA, or recovery routes.
- Use explicit allowlists if other headers are needed.
- Audit both ingress gateways and outbound HTTP clients.

A URL like `/reset-password?token=...` can act as a credential. Never assume query strings are harmless.

### 7.4. Span Events and Exception Recording

Some SDKs automatically call `recordException` or attach stack traces. Exception messages may include SQL, URLs, headers, inputs, or secrets. Record exceptions only after checking message/context safety, or map them to **error classes/codes** free of sensitive values.

Never turn on "record all attributes," request-body capture, or local-variable capture on an auth service just for extra detail without proper evaluation.

## 8. Logs, Audits, and Traces Do Not Share the Same Store

- **Operational logs/metrics/traces:** diagnose latency, errors, capacity, dependencies, and service health. Minimize PII, cap retention, and exclude secrets.
- **Security audit:** records security-relevant actions like password changes, MFA enrollment/disabling, completed recoveries, session revocations, and admin policy edits. May hold controlled subject/actor IDs for investigations.
- **Credential store:** holds password verifiers and metadata; never treat logs as a verifier backup.
- **Secret manager/KMS:** manages secrets/keys under dedicated permissions; never write raw values to logs/audits.
- **Incident evidence store:** may retain sensitive data in exceptional investigations under formal approval, isolation, and dedicated retention.

### 8.1. Audits May Require Identifiers, Yet Must Stay Bounded

A `PASSWORD_CHANGED` audit event may need an actor/account reference for investigation. That data does not belong in general metrics or traces. Use opaque account references, pseudonymous IDs, or a separate audit store with clear access controls and retention.

Never arbitrarily HMAC or hash emails and call them anonymous. If pseudonymization is required, use HMAC with a dedicated managed key, explicit normalization, rotation, retention, and strict rules on who may reverse-link values. Pseudonymous values can still constitute personal data if linkable.

### 8.2. Never Confuse Correlation IDs with Account IDs

A correlation ID should be an independent random value per request/trace, never derived from passwords, emails, user IDs, or tokens. It links spans of the same request without spreading identity across every system.

When audits require per-account tracking, use a dedicated purpose-built mechanism rather than embedding identity into shared trace IDs.

## 9. Python Example: Emitting Events Strictly from an Allowlist

The example below uses standard Python logging to illustrate a minimal event schema. The reporter accepts no requests, passwords, stored hashes, or exception objects. This is a design pattern, not a complete production configuration.

~~~python
import json
import logging
import secrets
from enum import Enum

logger = logging.getLogger("auth.telemetry")

class AuthPhase(str, Enum):
    CREDENTIAL_LOOKUP = "credential_lookup"
    PASSWORD_VERIFY = "password_verification"
    SESSION_ISSUANCE = "session_issuance"

class AuthReason(str, Enum):
    CREDENTIAL_MISMATCH = "credential_mismatch"
    KDF_INTERNAL_ERROR = "kdf_internal_error"
    STORE_UNAVAILABLE = "credential_store_unavailable"
    SESSION_ERROR = "session_issuance_error"

ALLOWED_PHASES = {item.value for item in AuthPhase}
ALLOWED_REASONS = {item.value for item in AuthReason}

def emit_auth_event(phase: str, reason: str, profile: str) -> None:
    # Emit only allowlisted values; accept no arbitrary context.
    safe_phase = phase if phase in ALLOWED_PHASES else "unknown"
    safe_reason = reason if reason in ALLOWED_REASONS else "unknown"
    safe_profile = profile if profile in {
        "argon2id-v3", "bcrypt-legacy", "scrypt-v2", "pbkdf2-v4"
    } else "other"

    event = {
        "event_code": "AUTH_OPERATION",
        "phase": safe_phase,
        "reason": safe_reason,
        "kdf_profile": safe_profile,
        "correlation_id": secrets.token_hex(12),
    }
    # Apply JSON serialization only to the allowlist-constructed event.
    logger.info(json.dumps(event, separators=(",", ":")))

def verify_login(candidate_password, stored_record, verifier):
    try:
        matched = verifier.verify(stored_record, candidate_password)
    except verifier.Mismatch:
        # Expected outcome: never send exception/password to crash tracker.
        emit_auth_event(
            AuthPhase.PASSWORD_VERIFY.value,
            AuthReason.CREDENTIAL_MISMATCH.value,
            stored_record.profile_id,
        )
        return False
    except verifier.InternalError:
        # Never log str(exc), locals, candidate, or stored_record.
        emit_auth_event(
            AuthPhase.PASSWORD_VERIFY.value,
            AuthReason.KDF_INTERNAL_ERROR.value,
            stored_record.profile_id,
        )
        raise RuntimeError("Authentication temporarily unavailable") from None

    return bool(matched)
~~~

### 9.1. Limitations of the Python Example

- `verifier.Mismatch` and `verifier.InternalError` are **hypothetical names**; map exceptions to your actual library.
- `stored_record.profile_id` must be parsed/normalized from vetted server-side metadata, never taken from the client.
- Never log the entire `stored_record`, even if it is just an ORM object.
- The new `"Authentication temporarily unavailable"` exception holds no secret, yet tracebacks or debuggers may still capture frame locals. Configure crash reporters separately.
- The sample omits rate limiting, account policies, MFA, session issuance, and transactions.
- Python does not guarantee zeroization of immutable strings; event allowlisting does not scrub passwords from RAM.
- Production requires structured loggers/exporters with schema contracts, payload testing, and sink access/retention controls.

**Key point:** for investigations, log a stable error code and an independent correlation ID; never add candidate passwords or exception messages "for extra context."

## 10. Node.js Example: Never Pass Request or Exception Objects to the Logger

In Node.js, request objects typically hold bodies, headers, cookies, and session info. Passing an entire object to a logger can serialize unexpected fields. The example below builds a fresh event from enums without passing request or exception objects.

~~~javascript
const { randomBytes } = require("node:crypto");

const PHASES = new Set([
  "credential_lookup",
  "password_verification",
  "session_issuance",
]);

const REASONS = new Set([
  "credential_mismatch",
  "kdf_internal_error",
  "credential_store_unavailable",
  "session_issuance_error",
]);

const PROFILES = new Set([
  "argon2id-v3",
  "bcrypt-legacy",
  "scrypt-v2",
  "pbkdf2-v4",
]);

function buildSafeAuthEvent(phase, reason, profile) {
  return Object.freeze({
    eventCode: "AUTH_OPERATION",
    phase: PHASES.has(phase) ? phase : "unknown",
    reason: REASONS.has(reason) ? reason : "unknown",
    kdfProfile: PROFILES.has(profile) ? profile : "other",
    correlationId: randomBytes(12).toString("hex"),
  });
}

function logSafeAuthEvent(logger, event) {
  // Pass only the explicitly allowed fields.
  logger.info({
    eventCode: event.eventCode,
    phase: event.phase,
    reason: event.reason,
    kdfProfile: event.kdfProfile,
    correlationId: event.correlationId,
  });
}

// Example usage:
const event = buildSafeAuthEvent(
  "password_verification",
  "kdf_internal_error",
  "argon2id-v3"
);
logSafeAuthEvent(logger, event);
~~~

Never write statements like:

~~~javascript
// UNSAFE PATTERNS
logger.error({ err, req });
logger.debug("login payload", req.body);
logger.info("authorization", req.headers.authorization);
~~~

A logger may invoke serializers on `Error`, `req`, or nested objects. Logger redact rules are a backup layer; **never pass sensitive objects to the logger in the first place**.

## 11. Exceptions, Stack Traces, and Local Variables

### 11.1. Exception Messages Are Not Input Storage

Dangerous patterns:

~~~python
# DO NOT USE
raise ValueError(f"Invalid credentials: {password}")
raise RuntimeError(f"Request failed: {request.json}")
~~~

~~~javascript
// DO NOT USE
throw new Error("Bad password: " + password);
throw new Error("Login body: " + JSON.stringify(req.body));
~~~

When SDKs auto-capture exceptions, those strings ship to crash services. Exception messages can also hold SQL, connection strings, token-bearing URLs, or third-party library inputs.

Use fixed error codes instead, such as `AUTH_INPUT_REJECTED` or `KDF_INTERNAL_ERROR`. When grouping exceptions, map them to an **allowlisted class/category**, never raw messages.

### 11.2. Stack Traces Are Not Automatically Harmless

Plain text stack traces may list only files, functions, and lines. Yet debuggers and APMs can attach:

- Local variables and function arguments.
- Request/response context.
- Breadcrumbs and network headers.
- Chained exception messages.
- Heap snapshots or minidumps.
- Environment/process configuration.

Never assume "sending only stack traces" is safe without checking what the formatter and SDK collect alongside them.

### 11.3. Disable Local Capture in Authentication Flows

In auth services, stack frames handling passwords, reset tokens, MFA seeds, or DEKs need special scrutiny. Disable or restrict local-variable capture, debug pages, and interactive debuggers in production. Even when tools support pre-export scrubbing, verify the **final data** arriving at collectors and vendors.

### 11.4. Never Log Raw Exceptions to Distinguish Failures

A finite taxonomy usually suffices:

~~~text
KDF_PROFILE_INVALID
KDF_RESOURCE_EXHAUSTED
KDF_LIBRARY_FAILURE
CREDENTIAL_STORE_TIMEOUT
SESSION_SIGNING_UNAVAILABLE
MFA_PROVIDER_UNAVAILABLE
RECOVERY_TOKEN_INVALID
~~~

Exclude raw tokens, hashes, SQL bind values, and user-submitted text. For unexpected failures, log a normalized error class and an opaque correlation ID; raw evidence requires a separate approved process.

## 12. Middleware, ORMs, Gateways, and APM Auto-Capture

One of the hardest leaks to spot is telemetry emitted **before or outside business logic**.

### 12.1. HTTP Gateways and Access Logs

Check whether access logs store:

- Raw URLs/query strings, especially reset or magic-link tokens.
- `Authorization`/`Cookie`/`Set-Cookie` headers.
- Request bodies or form values.
- `Referer` headers containing token queries.
- Response bodies of password-change or reset endpoints.
- Client-supplied request IDs that might smuggle data.

Prefer route templates, HTTP methods, status buckets, durations, and byte counts. Never save raw URLs if endpoints carry tokens in paths or queries.

### 12.2. ORMs and SQL Debugging

ORM debug logging can emit SQL and bind parameters. If queries involve emails, reset tokens, or encoded password hashes, logs will retain them.

- Never enable bind-parameter logging on a production auth service without a reviewed policy.
- Avoid `SELECT *` and serializing entities into logs.
- Separate query metadata (table, operation, duration, error class) from column values.
- Use parameterized queries to stop SQL injection; however, **parameterized queries do not stop ORM loggers from printing bind values**.
- Never put connection strings containing passwords into error contexts.

### 12.3. APM Agents and Auto-Instrumentation

Audit settings per SDK/agent:

- Request/response body capture.
- Header capture and allow/deny lists.
- URL query capture.
- SQL statement/parameter capture.
- Exception recording and stack locals.
- Breadcrumbs, user context, custom attributes.
- Profiling, heap snapshots, crash dumps, and environment capture.
- Browser/mobile session replay and DOM recording.

Never assume settings match across SDKs or stay fixed across versions. Pin versions, review release notes, and run sentinel tests after every agent upgrade.

### 12.4. Browsers and Mobile Apps

Mask password, OTP, and recovery fields at the **source** in session replay, not just in dashboard views. Never store form state in Redux/Vuex devtools or analytics events. Never put credentials into URLs, browser history, referrers, or crash breadcrumbs.

On mobile, audit crash SDKs, network inspectors, breadcrumbs, and native dumps. An input field with `type=password` does not guarantee every capture tool ignores its value.

## 13. Redaction Is a Supplementary Layer, Not the Primary Design

Redaction helps when data unexpectedly carries PII or secrets, yet it has limits:

1. Recognizes only known field names; secrets can sit in free text or nested objects.
2. Can miss encodings, URL escaping, binary buffers, or naming variants.
3. May execute **after** an agent has already written or spooled events locally.
4. May clean dashboards while leaving raw copies at vendors.
5. May mask message strings while missing headers, baggage, locals, or attachments.
6. Overly broad regexes can strip needed operational context while still leaking secrets.

Priority order:

1. **Never generate secret-bearing events** — schema allowlists.
2. **Disable automatic capture** of bodies/headers/locals on sensitive routes.
3. **Block disallowed fields at the SDK/collector**.
4. Use redaction/DLP to catch and mitigate residual leaks.
5. Verify final events at sinks and downstream copies.

If a secret was already sent to a vendor, turning on redaction today does not erase historical events; run incident response and address retention and copies across the real scope.

## 14. Safe Events for Password Change, Reset, MFA, and Sessions

Event schemas must span the full authentication lifecycle, not just login.

### 14.1. Password Change

You may record:

~~~json
{
  "event_code": "PASSWORD_CHANGED",
  "actor_type": "authenticated_user",
  "flow": "settings",
  "result": "success",
  "credential_profile": "argon2id-v3",
  "session_revocation": "completed",
  "correlation_id": "random-request-id"
}
~~~

Never record current password, new password, password confirmation, full password hash, salt, pepper, or request body. Where per-account investigation is required, events may reference an opaque subject ID in a separate **security audit store** governed by approved policies and access controls.

### 14.2. Password Reset and Recovery

Reset flows carry tokens powerful enough to replace credentials. Never log reset URLs, tokens, OTPs, emails, or recovery codes. Record phase and outcome:

~~~text
PASSWORD_RESET_REQUESTED
PASSWORD_RESET_CHALLENGE_SENT
PASSWORD_RESET_TOKEN_REJECTED
PASSWORD_RESET_COMPLETED
RECOVERY_RATE_LIMITED
~~~

Avoid exposing overly granular distinctions in widely readable telemetry if doing so reveals account existence. When distinguishing expired, invalid, and already-used tokens is needed operationally, use controlled internal reason codes paired with anti-enumeration public responses.

### 14.3. MFA Enrollment and Verification

Never log TOTP codes, seeds/secrets, recovery codes, QR provisioning URIs, push approval tokens, or WebAuthn private material. Appropriate events record:

- factor type: TOTP, WebAuthn/passkey, push.
- phase: enrollment, challenge, verification, recovery.
- outcome: success, rejected, provider unavailable.
- policy ID or finite risk band.
- timestamp and independent correlation ID.

Never log raw assertion/challenge payloads if they carry credentials or sensitive data. Separate security audits may need actor references and factor state transitions, never seeds or one-time codes.

### 14.4. Session and Token Lifecycle

Log events such as `SESSION_CREATED`, `SESSION_REVOKED`, `REFRESH_REUSE_DETECTED`, or `TOKEN_SIGNING_ERROR` at the event-code level. Never log JWTs, refresh tokens, cookies, directly usable session IDs, or private signing keys.

If correlating a specific token is necessary during incident response, design an intentional **token fingerprint**—such as a keyed HMAC using a dedicated key and reviewed algorithm—with short retention and separate audit permissions. Never use unkeyed fast hashes as bearer-token fingerprints if that enables offline matching or unintended linkage. Also never put fingerprints into metric labels due to high cardinality.

### 14.5. Pepper and KMS Events

You may log key ID/version, operation category, service principal, and allow/deny outcome. Never log peppers, raw DEKs/KEKs, plaintext KMS responses, wrapped secret payloads, or full environments. Key IDs may not be secret, yet still require classification under organizational policy.

## 15. Pseudonymization and Identifiers in Telemetry

Telemetry sometimes needs to link events to detect abuse. Yet placing emails or user IDs into every event expands personal-data scope.

### 15.1. Prefer Aggregates First

If the goal is spotting rising login failures, metrics by outcome, client class, region, or risk band often suffice—no emails or account IDs needed. If investigating an account's activity chain is the goal, use a dedicated audit store with clear access controls, retention, and purpose.

### 15.2. Pseudonymous References Are Not Anonymous

A pseudonymous ID can still link back to a user via keys, lookup tables, or timestamps paired with other fields. Clarify:

- Who can link references back to accounts?
- Where are HMAC/pseudonymization keys stored and who accesses them?
- How are emails/identifiers normalized prior to reference generation?
- Does key rotation break historical correlation?
- Does retention genuinely need to match the credential store?
- Can cohorts or aggregates replace per-subject IDs?

Never compute `MD5(email)` or `SHA256(email)` and call it anonymous. Emails have a small guessing space and fall to dictionary lookups. When stable pseudonymization is truly needed, use keyed HMAC with a dedicated key and clear policy; the outputs remain protected data.

### 15.3. IP Addresses and Devices

IPs, device IDs, user agents, and fingerprints can be personal or contextually sensitive data. They may be needed for anti-abuse, yet should have reduced precision/retention, restricted access, and zero presence in high-cardinality metric labels. Never store full fingerprints merely because an analytics SDK includes them out of the box.

### 15.4. Never Derive Correlation IDs from Secrets

Correlation IDs must be generated independently using a CSPRNG or proper trace-context mechanism. Never hash passwords, concatenate emails with timestamps, slice token prefixes, or use session cookies as trace IDs. If clients send arbitrary request IDs, validate length/charset and never trust them to be free of PII or secrets.

## 16. Protecting Telemetry Sinks: Safe Logs Still Need Safe Storage

Even allowlisted events can carry sensitive operational data, internal details, or metadata useful to attackers. Telemetry stores require protection matching their data classification.

### 16.1. Access Control

- Role-based RBAC/IAM: aggregate dashboards, raw event search, audit exports, and pipeline administration require distinct permissions.
- Separate pipeline administrators from readers of sensitive content where feasible.
- Use dedicated service identities for collectors/exporters; never share API keys across teams.
- Audit queries, bulk downloads, exports, and retention changes.
- Restrict public links and download privileges.
- Review vendor support access and impersonation rights.
- Revoke access promptly when personnel or vendors no longer need it.

### 16.2. Encryption and Transport

Use TLS for collectors/exporters and encrypt storage and backups per policy. Store telemetry API keys and ingest tokens in a secret manager with rotation and least-privilege scopes. Never place ingest keys in source code, URLs, client-side bundles, or logs.

Encrypting telemetry at rest **does not make secret-bearing events safe to collect**. Readers with dashboard permissions or services authorized to decrypt can still read them. Prevention at the source remains the primary layer.

### 16.3. Retention and Copies

Set retention by purpose:

- Aggregate metrics may warrant longer histories for trend analysis.
- Operational logs follow operational and investigative windows.
- Security audits follow dedicated policy and regulatory retention.
- Debug traces generally use shorter retention.
- Crash dumps and raw diagnostics require strict controls and should never be kept long-term by default.

Account for collector spools, queues, dead-letter queues, object storage, replicas, backups, search indexes, alerts, tickets, and file downloads. Deleting an event from a dashboard does not prove all copies are gone.

### 16.4. Sampling Is Not Redaction

Sampling reduces how many traces or events are stored, yet sampled events can still hold secrets. Never rely on "we only sample 1%" to justify emitting passwords or tokens. Strip sensitive fields prior to export, then apply sampling.

## 17. Testing Telemetry with Synthetic Secrets

### 17.1. Canary Secrets

Use sentinel strings with zero authentication value:

~~~text
FAKE-PASSWORD-TELEMETRY-ONLY-001
FAKE-ACCESS-TOKEN-TELEMETRY-ONLY-002
FAKE-RESET-TOKEN-TELEMETRY-ONLY-003
FAKE-PEPPER-TELEMETRY-ONLY-004
FAKE-OTP-TELEMETRY-ONLY-005
~~~

Use only in test environments. Never use production passwords/tokens or employee credentials as canaries.

### 17.2. Inspecting Multiple Checkpoints

Thorough testing checks:

1. Event objects right in application code.
2. Serialized JSON produced by the logger.
3. Payloads sent from the SDK to the collector.
4. Collector output after processors/redaction.
5. Final events stored in the telemetry sink.
6. Alert/ticket/chat integrations and exports where present.

Never assert solely that the initial dictionary lacks a `password` key. Secrets can still be attached automatically by SDKs from requests, headers, exceptions, or baggage.

### 17.3. Test Matrix

| Scenario | Expected Result |
|---|---|
| Successful login with synthetic password | No password/hash/token in events |
| Password mismatch | Outcome code only; no input |
| Synthetic KDF failure | Stable error category; no exception message/locals |
| Password change/reset | No current/new password or reset URL/token |
| MFA challenge | No OTP, seed, or recovery code |
| Synthetic `Authorization` header | Absent from logs, traces, and breadcrumbs |
| Query URL with synthetic reset token | Raw query/path token not recorded |
| ORM query | No bind parameters or credential columns in debug output |
| APM auto-capture | Bodies/headers/locals disabled or stripped at source |
| Session replay | Password/OTP fields masked and excluded from replay |
| Crash/heap diagnostics | Raw secret-bearing memory not auto-uploaded |
| Collector retry/DLQ | Payloads follow schema; no redundant sensitive copies |
| Metric labels | No emails, user IDs, tokens, or hashes; finite cardinality |
| Alert/chat integrations | Messages show only codes and links to permissioned dashboards |
| Retention/deletion | Managed copies deleted per policy |

### 17.4. Serialized Event Test Example

~~~python
import json

CANARY_PASSWORD = "FAKE-PASSWORD-TELEMETRY-ONLY-001"
CANARY_TOKEN = "FAKE-ACCESS-TOKEN-TELEMETRY-ONLY-002"

def build_event():
    return {
        "event_code": "AUTH_LOGIN_REJECTED",
        "phase": "password_verification",
        "reason_code": "CREDENTIAL_MISMATCH",
        "kdf_profile": "argon2id-v3",
    }

payload = json.dumps(build_event(), sort_keys=True)

assert CANARY_PASSWORD not in payload
assert CANARY_TOKEN not in payload
assert "password_hash" not in payload
assert "authorization" not in payload.lower()
~~~

This test proves only that **one sample payload** contains no sentinels. Integration tests must dispatch synthetic requests through the real system and inspect exporters/sinks inside an authorized test environment.

### 17.5. Secret Scanning and DLP

Scanners/DLP can catch patterns like JWTs, private keys, credential URLs, or canaries. Yet scanners suffer false positives/negatives and cannot recognize arbitrary passwords. Never treat "the pipeline scan found nothing" as proof that zero secrets exist.

Combine:

- Schema validation at producers/collectors.
- Secret scanners on log samples and exports.
- Canary tests in CI/staging.
- Regression tests on SDK/agent changes.
- Periodic permission and retention reviews.
- Incident response when real secrets appear.

## 18. Responding When Secrets Already Appeared in Telemetry

If passwords, tokens, hashes, or keys are spotted in logs/APMs, treat it as a **potential data-exposure incident**. Deleting a single log line does not invalidate copied credentials.

### 18.1. Handling Steps

1. **Stop new emissions:** disable the leaking field capture or integration and deploy the allowlist fix; retain safe essential metrics.
2. **Scope exposure:** secret types, services, releases, timeframes, sinks, vendors, and downstream copies.
3. **Restrict access:** revoke public links, tighten IAM, and lock down exports/search if needed.
4. **Preserve evidence cleanly:** use an approved incident evidence store; never copy raw secrets into chat or tickets.
5. **Assess usability:** passwords, bearer tokens, reset tokens, peppers, and signing keys carry different impacts.
6. **Revoke/rotate:** session/refresh/reset tokens, API keys, peppers, or signing keys per threat model.
7. **Password response:** if plaintext passwords leaked, assess mandatory resets, password reuse, account takeover, and notifications.
8. **Check copies:** collectors, spools, queues, vendors, backups, indexes, alerts, tickets, and file downloads.
9. **Delete within verified scope:** work with vendors/backup owners; explicitly separate confirmed deletions from pending ones.
10. **Verify remediation:** re-run end-to-end canary tests and audit post-incident access.

### 18.2. Severity by Exposed Data Type

| Exposed Data | Risk | Response Direction |
|---|---|---|
| Plaintext password | Immediately usable or reused | Assess/reset, monitor anomalous logins |
| Password hash + salt/cost | Offline guessing | Identify scheme/profile, assess weak passwords and scope |
| Access/refresh token | API access or prolonged sessions | Revoke tokens/grants, check for reuse |
| Reset/magic-link token | Password change/takeover | Invalidate tokens, check redemption timestamps |
| OTP/recovery code | Complete MFA/recovery | Revoke/rotate recovery material, audit account |
| Pepper | Impacts verifiers depending on design | Evaluate key rotation alongside database re-hashing |
| Signing/private key | Forge tokens/signatures | Rotate keys, address issued tokens |
| KMS/API credential | Data or key-operation access | Revoke/rotate, audit permissions and actions |

### 18.3. Never Claim Full Deletion Without Verification

Telemetry vendors may maintain separate backups and retention. Events may also have been downloaded prior to deletion. Incident reports must distinguish **confirmed deleted**, **deletion requested**, and **unverifiable**—never say "deleted everywhere" when merely hiding events in a dashboard.

## 19. Rolling Out a Secret-Free Telemetry Policy

### 19.1. Define Policy Before Patching Individual Loggers

An actionable policy specifies:

- Data classification and secret categories.
- Approved event schemas and owners.
- Disallowed fields and patterns.
- Routes/operations prohibited from capturing bodies, headers, and locals.
- Metric label and cardinality rules.
- Trace propagation and baggage rules.
- Exception and error-handling contracts.
- Sinks, vendors, access control, encryption, and retention.
- Testing, monitoring, incident response, and exception approvers.

### 19.2. Rollout Order

1. **Inventory:** list loggers, middleware, APM agents, gateways, ORMs, crash SDKs, and session replay.
2. **Classify:** tag passwords, hashes, tokens, keys, PII, and required operational questions.
3. **Schema:** establish event allowlists and stable error taxonomies.
4. **Source fix:** stop serializing requests/objects, strip headers/bodies, eliminate free-form exception messages.
5. **SDK/collector fix:** disable unnecessary auto-capture and add allowlist processors.
6. **Test:** run canary secrets through the full pipeline.
7. **Access/retention:** tighten permissions, encryption, TTLs, and downstream copy controls.
8. **Observe:** track instrumentation errors, dropped events, cardinality, and diagnostic utility.
9. **Enforce:** put schema/secret checks into CI and release gates.
10. **Review:** re-verify whenever adding fields or changing SDKs, frameworks, endpoints, or vendors.

### 19.3. Preserve Operational Visibility

Removing raw bodies and exceptions still leaves operations needing **phase, error code, dependency, release, latency, queue wait, and correlation IDs**. Replace risky payloads with helpful metadata rather than disabling all telemetry without alternatives.

Events dropped for schema violations should also increment an aggregate counter—such as `TELEMETRY_SCHEMA_REJECTED`—to catch buggy producers without logging rejected payloads.

### 19.4. Govern Schema Changes

Every event schema needs a version, owner, and compatibility policy. Adding fields must pass privacy/security review, secret-scanning checks, and retention validation. Never allow a helper library refactor to inject full request context into every log.

## 20. Case Study: Login Telemetry Exposes Passwords Even Though the DB Stores Argon2id

A hypothetical service:

- Passwords in the database use Argon2id with unique salts.
- The login endpoint accepts a JSON body containing the password.
- Middleware logs the full request whenever status is 401.
- APM automatically captures `Authorization` headers and exception locals.
- Dashboards are shared across multiple engineering and support teams.
- A user reused their password on another service.
- An error event saved the plaintext password in logs, which was then exported into a support ticket.

### 20.1. Why Couldn't the KDF Protect This Scenario?

Argon2id protects the **stored verifier** against offline guessing. Middleware logged the **candidate password in plaintext** before or after verification. Adversaries or anyone reading telemetry can read the password directly without ever running the KDF.

If the same event also contained the full password hash, token, or email, the impact widens further. TLS protects client-to-server transit only; it offers zero protection once middleware writes data to logs.

### 20.2. Remediation

- Remove request bodies from access and error logs on auth routes.
- Disable capture of `Authorization`/`Cookie`, exception locals, and sensitive session replay.
- Replace raw exceptions with allowlisted error classes/codes.
- Adopt an event schema with phase, outcome, KDF profile, release, and correlation ID.
- Audit collectors, vendors, alerts, tickets, and exports; handle existing copies via incident response.
- Assess exposed passwords/tokens, execute appropriate revocations/resets, and monitor for reuse.
- Add canary tests in CI/staging and verify sink payloads after SDK upgrades.
- Retain metrics on login failures, KDF latency, queue depth, and rate limits for operations.

**Lesson:** strong password hashing cannot rescue a telemetry pipeline that actively logs plaintext passwords. Credential stores, runtime execution, and observability systems must all be protected.

## 21. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Just avoid calling `logger(password)`" | Middleware/APMs/ORMs/SDKs can auto-capture requests, headers, and locals |
| "Password hashes aren't secrets so logging them is fine" | Full hashes can be guessed offline |
| "Salts are public so logging the whole encoded hash is fine" | Salts are non-secret, yet the hash remains a sensitive verifier |
| "Redacting after ingest is enough" | Agents/spools/vendors may already hold raw copies |
| "1% sampling makes events safe" | Sampled events can still contain secrets |
| "Stack traces contain only files and line numbers" | They may carry messages, locals, request context, and attachments |
| "TLS protects logs" | TLS protects transit, not sinks and readers |
| "Emails can be metric labels since they're internal" | Metrics can be widely exported and create cardinality/PII issues |
| "Hashing emails with SHA-256 makes them anonymous" | Emails fall to dictionary lookups; pseudonyms remain linkable |
| "Trace IDs can be built from user IDs" | Correlation IDs should be independent; audit identity needs its own store |
| "Parameterized SQL never logs bind values" | ORMs/drivers can log bind values separately |
| "`input type=password` is skipped by session replay automatically" | Verify masking behavior of the actual SDK |
| "Exception messages aid debugging so including input is okay" | Use error codes/classes and synthetic reproduction |
| "KDF mismatch is a crash" | Password mismatch is a normal authentication outcome |
| "Audits and metrics share the same schema" | Audits serve different purposes, permissions, and retention |
| "A KMS key ID is a plaintext key" | Key IDs are usually metadata; raw key material still needs protection |
| "Deleting a dashboard event deletes every copy" | Backups, alerts, tickets, and downloads may persist |
| "Zero telemetry is safest" | Allowlists and aggregate metrics still support operations |
| "Argon2id stops passwords from leaking in logs" | KDFs protect stored verifiers, not plaintext inputs |
| "A clean secret-scanner run means zero leaks" | Scanners have false negatives; combine schemas with end-to-end canaries |

## 22. Implementation Checklist

### 22.1. Design and Source Code

- [ ] Passwords, password hashes, salts, peppers, OTPs, reset tokens, JWTs, session cookies, keys, and PII are classified.
- [ ] Event schemas use allowlists, enums, and fields with assigned owners and purposes.
- [ ] Requests, responses, ORM entities, and exception objects are never serialized into logs.
- [ ] Password mismatches are logged as outcomes, never shipped as input-bearing crash exceptions.
- [ ] KDF errors are categorized with standardized error codes/classes.
- [ ] Full password hashes, salt+digest records, peppers, and tokens are never logged.
- [ ] Correlation IDs are independent and never derived from emails, user IDs, passwords, or tokens.
- [ ] Metric labels have finite cardinality; emails, user IDs, tokens, and hashes are excluded.
- [ ] Trace attributes, baggage, and span names carry no secrets or raw URLs/queries.
- [ ] SQL/ORM bind parameters and connection strings are never logged.
- [ ] Gateway access logs never record bodies, `Authorization`/`Cookie`, or reset queries.
- [ ] Browser/mobile session replay and crash SDKs mask password, OTP, and recovery fields.

### 22.2. SDKs, Pipelines, and Sinks

- [ ] APM/error SDKs do not auto-capture bodies, headers, or locals on sensitive routes.
- [ ] Crash reporters do not auto-upload raw heap/core dumps outside approved exception procedures.
- [ ] Collector processors/schema validation reject fields outside the allowlist.
- [ ] Redaction/DLP acts as a supplementary layer and is tested against final events.
- [ ] Canary secrets are verified across producers, exporters, collectors, and sinks.
- [ ] Log/trace storage enforces least-privilege RBAC/IAM, auditing, and encryption.
- [ ] Vendor access, exports, backups, regional replication, and retention are reviewed.
- [ ] Alert/ticket/chat integrations do not copy raw sensitive events.
- [ ] Procedures exist to delete downstream copies and distinguish verified deletion states.

### 22.3. Operations and Incident Response

- [ ] Aggregate dashboards cover login outcomes, KDF profiles/latency, queues, and overload.
- [ ] Security auditing is separated from operational telemetry.
- [ ] Runbooks exist for exposed passwords, hashes, tokens, peppers, and keys.
- [ ] Tokens/sessions can be revoked and secrets rotated by data category.
- [ ] Password-reset workflows exist when plaintext leaks occur.
- [ ] Tests re-run after upgrading SDKs, agents, frameworks, or adding instrumentation.
- [ ] Schema changes undergo privacy/security review and cardinality checks.
- [ ] Periodic retention and access reviews have assigned owners and schedules.

## 23. Self-Check Questions

1. Why does Argon2id not stop candidate passwords from being written to request logs?
2. How does a password hash differ from a plaintext password, and why is a full hash still sensitive?
3. Must salts be secret? Does that permit logging full encoded hashes?
4. What distinguishes application logs, metrics, traces, security audits, and crash reports?
5. Why is allowlisting safer than serializing requests and blacklisting a few keys?
6. Which fields must never appear in login telemetry?
7. How can URL query strings contain credentials?
8. How can baggage and span attributes propagate secrets?
9. Why avoid using emails or user IDs as metric labels?
10. How does high cardinality affect metrics systems?
11. When might an audit event need an account reference while metrics do not?
12. Why is `HMAC(email)` pseudonymous data rather than automatically anonymous?
13. How do you generate correlation IDs independent of account identity?
14. Why should password mismatches not be emitted as crash exceptions?
15. What can exception messages and local-variable capture expose?
16. Does parameterized SQL automatically stop ORM loggers from logging bind parameters?
17. Why can post-ingest redaction be too late?
18. Does 1% sampling make an event containing a bearer token safe?
19. Which settings must be audited in APM and session-replay SDKs?
20. Why do telemetry stores still require RBAC, encryption, and retention?
21. What copies of telemetry exist outside the primary dashboard?
22. How do you test outbound payloads using synthetic canaries?
23. Which data forms can secret scanners miss?
24. If a plaintext password entered vendor logs, what incident-response steps are required?
25. How do you preserve KDF/DB latency debugging without logging credentials?

**Takeaway:** **Secret-free telemetry must be enforced from event creation through every receiver and storage system.** Use allowlist schemas, stable error codes, finite metric labels, independent correlation IDs, and credential-free trace contexts. Audit middleware, ORMs, gateways, APMs, crash reporters, and session replay; never log passwords, full password hashes, tokens, OTPs, peppers, or keys. Redaction and secret scanning are only supplementary layers. Telemetry stores still demand least-privilege permissions, encryption, auditing, retention, and response playbooks if real secrets ever leak. Strong password KDFs protect verifiers in the database; they cannot save a pipeline that writes plaintext passwords into logs.
