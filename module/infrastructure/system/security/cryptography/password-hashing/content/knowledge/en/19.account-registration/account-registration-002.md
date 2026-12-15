# Preventing Password Logging in the Account Registration Flow

## 1. Why Can Good Password Hashing Still Be Defeated by Logs?

During **account registration**, users must submit a password to the system over a secure channel so the system can compute a password hash. The plaintext password should appear only transiently in components that genuinely need to process it. If any layer writes that value into **application logs, access logs, traces, error reports, or analytics**, anyone with log access can obtain the password **without needing to guess the password hash**.

**Preventing password logging** is the practice of ensuring passwords and authentication secrets are never copied into observability systems, error messages, audit records, or technical support artifacts. This is a **cross-layer requirement**, not merely deleting a `print(password)` statement.

The lesson **“Preventing Password Logging”** belongs to the **Account Registration** chapter in the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module helps store and verify passwords securely against offline guessing, distinguishes password hashing from regular encryption, compares Argon2id, bcrypt, scrypt, and PBKDF2, and covers practicing salt, work factors, hash upgrades, and login flow protection. If a password has already leaked into logs, choosing a strong KDF, unique salt, and proper cost **cannot protect that exposed plaintext password**.

After this lesson, you will be able to:

- Identify places where passwords are easily logged unintentionally in the registration flow from browser to database and monitoring systems.
- Distinguish **safe registration event logging** from **logging payloads, exceptions, or credential data**.
- Design logs using a **permitted-field allowlist** and apply data masking (*redaction*) as an additional defense layer.
- Write an example service that generates an Argon2id hash without logging the password or confirmation password.
- Test using canary passwords and audit logging across gateways, middleware, APMs, ORMs, queues, and error-reporting platforms.
- Establish a response plan when a password is discovered to have been written to logs.

## 2. Threat Model: Logs Are Another Data Copy

A well-designed authentication store keeps only **salt + password hash + KDF parameters**, never plaintext passwords. However, logs typically have their own lifecycle:

- Shipped to centralized log collectors, APM tools, SIEM systems, or third-party services.
- Accessible to broader groups of people than the authentication database.
- Backed up, replicated, search-indexed, and retained longer than expected.
- Capable of appearing in alerts, support tickets, screenshots, or team chat messages.
- Capable of containing request bodies **before** the application even hashes the password.

Consequently, a log containing plaintext passwords creates an additional exposure path alongside the risk of password hash theft.

```mermaid
flowchart TD
    A["Registration form: plaintext password"] --> B["HTTPS, CDN, gateway, reverse proxy"]
    B --> C["Middleware / framework / validation"]
    C --> D["Registration service"]
    D --> E["Password KDF: Argon2id, scrypt, bcrypt, PBKDF2"]
    E --> F["Database: store hash record only"]
    B -. "Risk: body logging" .-> L["Logs / traces / APM / SIEM"]
    C -. "Risk: debug, exceptions" .-> L
    D -. "Risk: object dumps, audits" .-> L
    F -. "Risk: SQL bind logging" .-> L
```

The dashed lines are **leak points to prevent**, not data flows to implement. In a valid design, information entering logs is strictly **necessary and controlled metadata**.

### Classification of Data to Protect

| Data Type | Examples | Logging Rule |
| --- | --- | --- |
| **Plaintext passwords** | `password`, `new_password`, `confirm_password`, `passphrase` | **Never log the value.** |
| **Password-equivalent secrets** | OTP, recovery code, reset token, session token, API key, pepper | **Never log the value**; apply dedicated secret policies. |
| **Password hash records** | Argon2id PHC string, bcrypt MCF, scrypt or PBKDF2 salt/hash fields | Do not output full records to logs; exposed hashes can be guessed offline. |
| **Personal identifiers** | Email, phone number, IP address | Log minimally and per privacy policy; avoid putting raw values into general logs unnecessarily. |
| **Event metadata** | Event code, outcome, timestamp, server-generated request ID, error category | May be logged if operationally needed, with bounded fields and retention. |
| **Aggregate KDF parameters** | Active algorithm, cost tier, count of records needing upgrade | Can be used for metrics/monitoring if not accompanied by hashes, salts, or passwords. |

**Salts do not need to be cryptographically secret**, but that does not mean salts or entire password hash records should be written to logs. Logs should contain only data with genuine operational value.

## 3. Where Passwords Are Easily Logged Unintentionally

| Component | Common Leak Source | Priority Control |
| --- | --- | --- |
| **Frontend / mobile app** | `console.log(formValues)`, devtools, analytics, crash reports containing form state. | Do not log forms containing passwords; prohibit sending sensitive fields to analytics, errors, and telemetry. |
| **CDN / WAF / API gateway** | Full-body logging for debugging, sample request capture on bot detection, or saving HAR files. | Disable body capture for registration/login/password-change endpoints; check vendor configurations. |
| **Reverse proxy / web server** | Custom access logs including POST bodies, secret headers, or queries carrying credentials. | Log only filtered method/path, status code, latency, request ID; never log bodies or Authorization/Cookie headers. |
| **Middleware** | Middleware that “logs every request/response” or `repr(request)`. | Enforce exclusion policies for auth routes; never read and write `request.body` to the logger. |
| **Framework validation** | Schema errors including `input` with the full user-submitted value. | Never serialize full validation errors on auth routes; use safe error codes only. |
| **Application / service** | `logger.debug(payload)`, `model_dump()`, `asdict(command)`, local variable dumps. | Never log DTOs containing secrets; construct log events strictly from an allowlist. |
| **Exception handler / APM** | Stack traces with `locals`, request body, breadcrumbs, or function arguments. | Disable secret capture; configure filtering in both the SDK **and** collector. |
| **ORM / database driver** | SQL bind parameters, raw queries containing passwords or hashes. | Store **hashes** only, never pass plaintext passwords to SQL; restrict SQL parameter logging. |
| **Queue / event bus** | Emitting `RegistrationRequested` with password and persisting/tracing messages. | Do not place passwords into events, jobs, or queues that do not need secrets; hash within an appropriate boundary. |
| **Support and operations** | HAR exports, request screenshots, tickets, internal chatbots, bug repro steps. | Maintain guidelines against collecting passwords and sanitization procedures before sharing. |

**Do not assume “disabling logs in the application is enough.”** A gateway placed in front of the backend can still log request bodies; an error tracker can capture form state without the backend ever knowing.

### Distinguishing Logging Styles

```python
# UNSAFE: may contain password/confirmation.
logger.debug("register payload=%s", request_json)
logger.info("registration=%r", registration_form)
logger.error("invalid registration: %s", validation_exception_with_input)

# UNSAFE: automatically dumps full DTO even when only debugging.
logger.debug("payload=%s", registration_model.model_dump())

# BETTER: emit only events with safe codes and trace identifiers.
logger.info(
    "registration_rejected",
    extra={"event_code": "invalid_registration_data", "request_id": request_id},
)
```

The final pattern is safe only if the logger, formatter, middleware, and log collector **do not automatically attach request bodies or local variables** to the same record.

## 4. Core Principle: Log Only Permitted Fields

Instead of logging the entire request and trying to strip sensitive fields, **construct a new log event from scratch using approved fields**:

```text
registration_succeeded:
    event_code: "registration_created"
    request_id: "<server-generated-id>"
    result: "success"
    duration_bucket: "100-250ms"

registration_rejected:
    event_code: "registration_invalid_input"
    request_id: "<server-generated-id>"
    result: "rejected"
```

These are illustrative metadata templates; they contain no request body, password, password confirmation, reset token, access token, or full hash record. Depending on the system, permitted client types, API version codes, or normalized error categories may be added while still adhering to privacy policies and minimizing user identifiers.

### Allowlist Is Better Than Relying Only on a Denylist

**Allowlist**: build and log only known fields such as `event_code`, `request_id`, `result`, and `duration_bucket`. If a `recovery_code` field is later added to the registration DTO, it **will not automatically appear** in logs.

**Denylist/redaction**: accept the entire object and strip keys named `password`, `pass`, `confirmPassword`, `secret`, etc. This easily misses new naming variations, nested fields, values inside free-form strings, alternate encodings/serializations, or secrets inside exceptions.

Therefore:

1. **Prioritize never collecting secrets in the first place**.
2. Use **multi-layer redaction** as a supplemental defense in case monitoring systems accidentally receive sensitive data.
3. Test redaction rules with nested keys, arrays, JSON, form data, parse errors, renamed fields, and exceptions.
4. Never treat a string-replacement regex like `password=.*` as sufficient protection across all formats.

A centralized logging module can explicitly allow only listed fields and reject `payload`, `raw_body`, `stack_locals`, and arbitrary fields holding uncontrolled data.

### Request ID Is Not a License to Log Everything

Request IDs link events across services without logging passwords. Use a **system-generated or validated ID**, avoiding blindly trusting and re-emitting arbitrary client-supplied headers, as input may contain control characters used for **log injection**.

If account-level correlation is required, use an internal ID with restricted access, or an identifier derived via **keyed HMAC** governed by log management controls. Do not treat an unkeyed SHA-256 hash of an email as strong anonymization: common emails can be matched by dictionary search.

## 5. Designing a Registration Flow That Does Not Log Passwords

Desired flow:

```mermaid
flowchart TD
    A["User enters password and confirmation"] --> B["Frontend does not log form state"]
    B --> C["POST over TLS; gateway does not capture body"]
    C --> D["Server parses and validates input"]
    D --> E{"Account/password policy valid?"}
    E -- "No" --> F["Log safe event code; return appropriate error"]
    E -- "Yes" --> G["Password KDF + random salt + current cost"]
    G --> H["Store password hash record, not password"]
    H --> I["Log registration_created with request ID"]
    I --> J["Perform email verification/session gating per policy"]
```

Key steps:

1. **Client:** password/confirmation fields must not enter analytics, console logs, error breadcrumbs, URLs, or auto-tracked interaction attributes.
2. **Network edge:** enforce TLS and body limits; configure gateways/WAFs/reverse proxies not to capture bodies on sensitive routes.
3. **Backend:** parse JSON/forms with bounds; check schema/types/UTF-8/length. Do not `trim`, lowercase, or silently truncate passwords.
4. **New password policy:** check length and weak/compromised passwords per policy. If an external checking service is used, never send full passwords to an unvetted system.
5. **KDF:** use a maintained password hashing library (typically preferring Argon2id when suitable), unique random salt, and benchmarked work factor.
6. **Persistence:** write only the hash record and account metadata to the DB; do not store confirmation, and do not emit events containing the password.
7. **Observability:** log only safe outcomes and error codes. Avoid error messages embedding raw input or `repr` of data.
8. **Access controls:** restrict viewing of logs, traces, and backups; establish appropriate retention and deletion policies.

**Distinguish DB protection from log protection:** Argon2id/bcrypt/scrypt/PBKDF2 slow down offline guessing on a **hash record**; they do not protect a password if its plaintext value was written to an access log.

## 6. Python Example: Registration and Safe Audit Event Logging

The following example illustrates a *registration core* function using `argon2-cffi` to derive a password hash. The storage function is **injected** to avoid pretending this demo has a real database. Most importantly, logging calls **never receive the DTO or password fields**.

```python
from dataclasses import dataclass
from typing import Callable
import logging
import secrets

from argon2 import PasswordHasher
from argon2.low_level import Type


audit = logging.getLogger("auth.registration")

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=64 * 1024,  # 64 MiB: illustrative configuration
    time_cost=3,
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


@dataclass(frozen=True)
class RegistrationCommand:
    account_key: str
    password: str
    confirmation: str


class InvalidRegistration(ValueError):
    pass


def register_account(
    command: RegistrationCommand,
    save_password_hash: Callable[[str, str], None],
    derive_hash: Callable[[str], str] = hasher.hash,
) -> str:
    request_id = secrets.token_hex(12)

    if (
        not isinstance(command, RegistrationCommand)
        or type(command.account_key) is not str
        or type(command.password) is not str
        or type(command.confirmation) is not str
    ):
        audit.info(
            "registration_rejected",
            extra={"event_code": "invalid_shape", "request_id": request_id},
        )
        raise InvalidRegistration("invalid_registration_data")

    try:
        account_bytes = command.account_key.encode("utf-8", "strict")
        password_bytes = command.password.encode("utf-8", "strict")
        confirmation_bytes = command.confirmation.encode("utf-8", "strict")
    except UnicodeEncodeError:
        audit.info(
            "registration_rejected",
            extra={"event_code": "invalid_encoding", "request_id": request_id},
        )
        raise InvalidRegistration("invalid_registration_data") from None

    if (
        not account_bytes
        or len(account_bytes) > 320
        or not password_bytes
        or len(password_bytes) > 1024
        or len(confirmation_bytes) > 1024
        or command.password != command.confirmation
    ):
        audit.info(
            "registration_rejected",
            extra={"event_code": "invalid_registration_data", "request_id": request_id},
        )
        raise InvalidRegistration("invalid_registration_data")

    # TODO in real business layer: weak/compromised password check, identifier
    # uniqueness, rate limiting, and other registration conditions.
    stored_hash = derive_hash(command.password)  # Fresh salt from library.

    # Pass only account key and hash to storage layer, never password.
    save_password_hash(command.account_key, stored_hash)

    # Do not log command, stored_hash, account_key, password, confirmation.
    audit.info(
        "registration_created",
        extra={"event_code": "registration_created", "request_id": request_id},
    )
    return request_id
```

Key design points to note:

- `save_password_hash` is a **storage layer interface**, not a complete database implementation. A real DB layer requires parameterized queries, duplicate account handling, and proper transactions.
- `derive_hash` can be replaced with a test double when unit testing logging behavior; production must use a policy-compliant password KDF.
- `PasswordHasher.hash` generates a random salt for each new password hash. The `m=64 MiB,t=3,p=1` values are an **illustrative configuration**, not a mandatory threshold for all services.
- `password` and `confirmation` are checked for equality without storing confirmation. `command.password != command.confirmation` merely compares two values submitted in the same request, not a stored hash check; never use plain string comparison in place of a `verify` API in the login flow.
- The function does not yet include **new password policies**, email verification, anti-automation, DB exception management, or session issuance. Those steps must be added at appropriate boundaries **without adding secret logging**.
- Log formatters and collectors must be configured to ingest only permitted fields. A safe function cannot fix an independent APM agent that automatically captures function arguments or request bodies.

### What Not to Do When a Database Save Error Occurs

```python
# WRONG: information sent to logs may contain the password.
try:
    save(command)
except Exception as exc:
    logger.exception("registration failed: payload=%r; error=%r", command, exc)

# APPROPRIATE APPROACH: log only safe event codes and request identifiers.
try:
    save_password_hash(account_key, stored_hash)
except KnownStorageError:
    logger.error(
        "registration_storage_failed",
        extra={"event_code": "storage_unavailable", "request_id": request_id},
    )
    raise RegistrationUnavailable("registration_unavailable") from None
```

The second snippet is **illustrative pseudocode**: `KnownStorageError` and `RegistrationUnavailable` must be defined/mapped at the application layer. Do not log exception details unless you have verified that the exception/driver does not include SQL text, bind parameters, or request data. Stack traces may be collected on an internal channel **only after verifying how local variables, payloads, and secrets are stripped**.

## 7. Framework Errors, Validation, and Error Trackers

A subtle leak source is **validation errors**: some frameworks return structures containing the invalid input value, and middleware automatically logs the entire response or exception. This is dangerous if the password field has the wrong type or is too long.

Unsafe pseudo-event example:

```json
{
  "error": "invalid_type",
  "field": "password",
  "input": "MY-SECRET-PASSWORD-CANARY"
}
```

Registration systems should log **error codes** such as `invalid_password_type` or `invalid_registration_data` without placing `input` or `request_body` into logs or responses. **Validation middleware must also be inspected** because errors can happen before the registration function is invoked.

FastAPI error-handling example (imports/framework provided for illustration only):

```python
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

app = FastAPI()
log = logging.getLogger("auth.registration")


@app.exception_handler(RequestValidationError)
async def safe_validation_error(request: Request, exc: RequestValidationError):
    # Do not log exc.errors(), exc.body, or request.body().
    # Input values may reside inside validation error details.
    if request.url.path == "/register":
        request_id = getattr(request.state, "request_id", "unavailable")
        log.info(
            "registration_invalid_payload",
            extra={"event_code": "invalid_registration_data", "request_id": request_id},
        )
        return JSONResponse(
            status_code=400,
            content={"error": "invalid_registration_data"},
        )

    # Real applications must define error handling rules for other routes.
    return JSONResponse(status_code=422, content={"error": "invalid_request"})
```

Here `request_id` must be safely generated/attached beforehand by server middleware; do not blindly trust arbitrary headers. **Do not use this handler as a complete FastAPI application**: real routes, body limits, authentication policies, middleware tests, and error observability are still required. An out-of-process APM layer can still record data if configured to capture request bodies.

### Settings to Verify Before Deployment

- Do debug/development modes enable `request.body`, `form`, `local variables`, or SQL bind logging?
- Does the framework automatically embed `input` elements into validation responses or exception serialization?
- Does the error tracker automatically attach breadcrumbs, transaction payloads, sensitive HTTP headers, or request data?
- Does the APM SDK provide a `before_send` / processor hook to scrub secrets **before transmission**?
- Does the log forwarder accidentally write raw payloads to a “dead-letter” queue or temporary file?
- Are `/register`, `/login`, `/change-password`, and `/reset-password` routes protected consistently?

Check the **actual configuration in each environment**, rather than relying solely on library defaults, as versions and capture options can vary.

## 8. Frontend, Analytics, and Support Artifacts

Account registration is not only backend code. A password value can be logged before reaching the server:

```javascript
// WRONG: accidentally sends password into developer console and logging systems.
console.debug("registration form", formValues);
analytics.track("registration_attempt", { form: formValues });

// BETTER: send only permitted event metadata.
analytics.track("registration_attempt", {
  form_version: "v2",
  source: "web_registration",
});
```

Frontend points to watch:

- Do not place password/confirmation in URLs, serialized router state, `localStorage`, `sessionStorage`, analytics, or error events.
- Do not record full form state in Redux/Vue devtools exports or session replays that capture sensitive input contents.
- Use `type="password"` inputs and configure **mask/ignore** rules for session replay tools; `type="password"` alone does not guarantee every SDK ignores the value.
- When troubleshooting errors, prefer describing error codes, HTTP status, request ID, and timestamp; never ask users to send passwords via chat or support tickets.
- Control HAR/network traces before sharing. HAR files can contain request bodies, cookies, and tokens; they must be sanitized using an approved procedure.

**Masking characters on screen is not log protection.** The password still exists in application state and the HTTP body; safety depends on components with read access not storing or transmitting the value outward.

## 9. Gateway, ORM, and Audit Pipeline: Defense in Depth

### Gateway / WAF / Reverse Proxy

- Configure access logs with fixed fields such as method, route template, status, elapsed time, and request ID; **do not log raw queries if queries might carry secrets**.
- Disable request/response body capture for all endpoints handling passwords, tokens, or OTPs. Check anomaly-sampling features when traffic looks unusual.
- Configure stripping of `Authorization`, `Cookie`, `Set-Cookie`, and other credential headers from logs.
- Review buffering policies and third-party providers, as data may be forwarded before application-level filters run.

### ORM / Database

The storage layer should receive only the **password hash record**, never the plaintext password. Avoid queries like `INSERT ... password_plaintext` even with plans to drop the column later. Use parameterized SQL and least-privilege permissions.

Some SQL debuggers log bind values; while a hash is not a plaintext password, **a hash is still sufficient for offline guessing**. Therefore, disable bind-parameter logging on operations creating or modifying password hashes.

### Event Bus, Queues, Audit

An `AccountRegistered` event only needs minimal business data such as an internal account ID or event code—not passwords, confirmations, or full hashes. If registration work must be asynchronous, design secret boundaries and data lifecycles carefully; **do not send passwords to a general queue just for a worker to hash later**.

Audit logs should answer “who performed what action, what was the outcome, and when?” rather than “what password did the user enter?”. Log just enough to detect abuse, reconcile errors, and satisfy audit requirements without undermining the value of password hashing.

## 10. Testing to Prove Passwords Never Appear in Logs

You cannot conclude a configuration is safe merely by reading code. You need tests that **actually exercise log collection points** using fake passwords containing recognizable markers.

### 10.1. Unit Test for the Registration Core

The following test uses a **canary** value and test doubles for the KDF/storage layer to verify whether the registration function passes secrets to the Python logger. It does not test gateways or APMs; integration tests are still needed.

```python
import logging

def test_registration_does_not_log_password(caplog):
    canary = "TEST-ONLY-NO-LOG-PASSWORD-9f4c"
    saved = {}

    def save_hash(account_key, hash_record):
        saved[account_key] = hash_record

    def fake_hash(password):
        assert password == canary
        return "fake-hash-for-log-unit-test"

    command = RegistrationCommand(
        account_key="test-account",
        password=canary,
        confirmation=canary,
    )
    with caplog.at_level(logging.INFO, logger="auth.registration"):
        register_account(command, save_hash, derive_hash=fake_hash)

    assert canary not in caplog.text
    assert saved["test-account"] == "fake-hash-for-log-unit-test"
```

This is a pytest example using the functions/types defined earlier. Do not use a test double to validate the password hashing algorithm itself; write separate tests for `PasswordHasher.hash` and `verify` with supported settings. A test checking only `caplog` **does not prove** external monitoring systems are safe.

### 10.2. Integration Test Matrix

| Test Case | What to Observe |
| --- | --- |
| Successful registration with canary password | DB contains only hash; logs, traces, APM, and analytics contain no canary. |
| Password and confirmation mismatch | Error events do not contain either entered value. |
| `password` is a number, array, `null`, or object | Validation error/response does not echo sensitive field contents. |
| Oversized or Unicode password | No body logged, no silent truncation or alteration. |
| Duplicate account or DB transaction rejection | Exceptions, SQL bind logs, and error trackers contain no password/hash. |
| Gateway returns 4xx/5xx or rate limit | Access/WAF logs do not capture raw body, auth headers, or cookies. |
| Crash/restart during registration | Crash reports exclude request body, local variables, and password. |
| Emitting audit event or publishing to queue | Payload contains only permitted fields; no secrets included. |
| Exporting HAR/support ticket | Sanitization and review step performed before sharing. |

In staging environments, distinct synthetic canaries can verify data does not cross unwanted channels. **Never use real passwords** of employees or customers in tests, and never query or export sensitive log contents to other systems to “prove” a bug.

### 10.3. Verification Levels

1. **Unit tests**: ensure the registration core logger receives only metadata.
2. **Integration tests**: run through framework validation, middleware, exception handlers, and DB drivers with simulated faults.
3. **End-to-end in test environments**: inspect gateway, APM, SIEM, error tracker, and analytics using canaries.
4. **Production configuration review**: verify parity of log collection policies and access controls without testing with real secrets.
5. **Periodic checks** whenever changing SDKs, middleware, gateways, DTO schemas, logging formatters, or observability vendors.

## 11. If a Password Is Found to Have Been Logged

When logs contain plaintext passwords, treat it as a **potential credential exposure incident**, not just a log-formatting bug.

An appropriate procedure:

1. **Stop further leakage:** disable body logging/trace capture or apply tested configuration changes; consider temporary mitigations if needed.
2. **Determine scope:** which systems collected it, timeframe, potentially affected accounts, where data was forwarded, and who has access to copies.
3. **Restrict access and preserve forensic evidence** per incident response procedures, avoiding copying passwords into tickets, chat, or reports.
4. **Handle existing copies** in log stores, backups, caches, alerts, dashboards, or third parties according to legal, retention, and technical capabilities; do not claim data is completely deleted unless verified.
5. **Assess account takeover risk:** may require invalidating sessions, forcing password resets, notifying users, and reviewing anomalous logins depending on scope, timing, and regulations.
6. **Prevent recurrence:** add canary tests, allowlist policies, SDK controls, and logging review steps to release workflows.

**Deleting a `logger.debug` line after discovering an incident does not recall copies already ingested by centralized log systems.** Likewise, merely increasing the Argon2id or PBKDF2 work factor does not invalidate an exposed plaintext password; the password itself and active sessions must be remediated as risk dictates.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Passwords are hashed before DB storage, so logs are safe.” | Request bodies may be logged **before** hashing. | Audit the entire path from client to log collector. |
| Using `logger.debug(request.json())` only in staging. | Staging may still contain sensitive data or real data copies. | Never log auth payloads in any environment. |
| Logging the full DTO then masking only the `password` key. | Misses `confirm_password`, nested fields, new secrets, or exceptions. | Log via allowlist; treat redaction as a supplemental layer. |
| Disabling logging only inside the registration handler. | Gateways, middleware, ORMs, and APMs may still capture bodies/locals. | Enforce multi-layer controls and integration tests. |
| Logging detailed validation errors including the `input` field. | Mistyped/malformed passwords can leak through logs or responses. | Log safe error codes only; never serialize sensitive inputs. |
| Calling `logger.exception(..., command)`. | DTOs and exceptions can hold passwords, SQL binds, or context. | Log error codes and request IDs; allow stack traces only through secret-scrubbed channels. |
| Logging full hashes/salts because “they aren't plaintext.” | Provides material sufficient for offline guessing. | Log only KDF name/cost tier if truly needed. |
| Believing `type="password"` stops SDKs from capturing values. | Session replay/analytics can still access state/DOM. | Configure mask/ignore rules and test in practice. |
| Putting passwords in queues for asynchronous hashing. | Secrets persist in brokers, consumer logs, retries, and dead-letter queues. | Hash within a protected boundary; never emit events containing passwords. |
| Deleting current logs and declaring the incident closed. | Replicas, exports, and viewers may still hold the data. | Investigate scope, remediate accounts, and verify controls. |
| Using an unkeyed email hash and calling it fully anonymous. | Common emails can be matched against a dictionary. | Use internal IDs or keyed HMAC with appropriate access policies. |

## 13. Practical Scenarios

**Scenario A — Backend does not log passwords, but APM captures bodies.** A user registers; the app calls only `PasswordHasher.hash` and saves the Argon2id PHC string. Yet the APM tool displays the full registration JSON.

*Analysis:* Database password hashing is right, but the **observability boundary** is wrong. Disable body capture for auth routes, scrub payloads before SDK transmission, inspect collected data, and execute incident response if real passwords were captured.

**Scenario B — Validation returns bad input.** A user submits `password` as an array; the error handler logs `exc.errors()`, which includes an `input` field holding the contents.

*Analysis:* Leakage can occur **before the registration function runs**. Configure handlers to return generic error codes, strip sensitive details at the framework level, and test with wrong-type inputs.

**Scenario C — Redacting only the `password` key.** A form adds `password_confirmation`; the system logs the whole form and strips `password` with regex.

*Analysis:* The password remains intact in the confirmation field. Switch to **allowlist event metadata** instead of logging forms; add canary tests for the new field and update redaction as a backup layer.

**Scenario D — ORM logs SQL bind parameters.** The app stores only Argon2id hashes in the DB, but debug logs contain `password_hash_record` and the insert query.

*Analysis:* Hashes are not plaintext, yet they still enable offline guessing. Disable/restrict parameter logging on authentication tables and ensure log sinks do not capture records. Do not confuse this with stripping DB metadata: the DB **still needs** the full hash record to verify logins.

**Scenario E — Support engineer asks a user to send a HAR file.** The HAR may contain registration bodies, cookies, or session tokens.

*Analysis:* Never request or accept raw HARs over unsuitable channels; use vetted sanitization workflows, restricted access, and synthetic repro data. Support staff must never ask for a user's current password.

### Pre-Production Checklist for Account Registration

- [ ] Frontend/mobile apps do not console-log forms, passwords, or confirmations; analytics/error/session-replay SDKs ignore sensitive fields.
- [ ] Gateways/WAFs/reverse proxies do not log request/response bodies or auth headers on authentication endpoints.
- [ ] Middleware/frameworks do not log raw bodies, DTOs, or validation errors containing `input`.
- [ ] Loggers receive only **allowlisted metadata** comprising event code, request ID, outcome, and necessary operational metrics.
- [ ] Passwords, confirmations, OTPs, reset tokens, cookies, peppers, and full password hash records are never logged.
- [ ] The registration layer passes passwords only to the KDF; the database stores hash records with appropriate salt, algorithm, and cost.
- [ ] Confirmation fields are used solely for matching and then discarded; never stored or published to queues/events.
- [ ] ORM/SQL debuggers do not emit bind parameters for authentication data; error trackers do not capture local variables holding secrets.
- [ ] Test successful registration, invalid inputs, mismatched passwords, DB errors, gateway errors, and crashes using **synthetic canaries**.
- [ ] Log/trace systems enforce access control, appropriate encryption, retention limits, and deletion/incident-response procedures.
- [ ] Protect registration with TLS, body limits, rate limits, policy password checks, and bot controls.
- [ ] Apply equivalent verification across login, password change, password reset, and other secret-verification flows.

## 14. Conclusion

**Preventing password logging** is a security requirement across the **entire registration pipeline**, from browser to log collector. The most effective approach is **never putting secret data into logs in the first place**: construct events from permitted fields, configure all layers not to capture request bodies or sensitive local variables, and verify with synthetic canary passwords. Redaction is a supplemental measure, not a replacement for allowlist log design.

Password KDFs such as **Argon2id, scrypt, bcrypt, and PBKDF2** protect hashes when a database is compromised, while **logging controls** prevent plaintext passwords from forming a second copy elsewhere. Combining these two layers with random salts, appropriate work factors, TLS, rate limiting, data store protection, and session management produces a secure account registration process.

### References

- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — classifying sensitive information, data filtering, and log protection.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — designing and securing authentication flows.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salts, password KDFs, work factors, and rehashing.
- OWASP, [Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — schema/type validation and handling untrusted input.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — principles for protecting and verifying passwords.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — APIs for creating and verifying Argon2id password hashes.
