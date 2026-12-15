# Test log leakage: testing for password and authentication secret leaks through telemetry

## 1. Why test for log leakage?

A system may use Argon2id with random salts, appropriate KDF parameters, and a well-protected database, yet still leak passwords if middleware logs the full request body. A single login request can pass through a reverse proxy, WAF, framework, application, APM, distributed tracing, queues, error trackers, and log stores. Even one component accidentally capturing a plaintext password creates a copy outside the protection boundary of the credential database.

**Log leakage** occurs when sensitive data unintentionally appears in logs, traces, metrics, crash reports, telemetry, queues, artifacts, or observability systems. For password authentication, protected data includes plaintext passwords, password-derived verifiers, password hash records, peppers, session tokens, OTPs, recovery codes, reset tokens, and encryption keys.

The **"Test log leakage"** lesson belongs to the **Security Testing** chapter of the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module. The module covers storing and verifying passwords securely against offline guessing threats, distinguishing password hashing from standard encryption, comparing Argon2id, bcrypt, scrypt, and PBKDF2, practicing salting, cost tuning, hash upgrades, and protecting the login flow. This lesson teaches how to verify that those secrets **never appear in any telemetry sink used by the system**, whether requests succeed, fail, or raise exceptions.

### Learning outcomes

After this lesson, you will be able to:

- Identify authentication secrets and log/telemetry collection points across the entire request path.
- Design synthetic canaries for testing without using real passwords or tokens.
- Inspect application logs, proxies/WAFs, APMs, traces, metrics, exception reports, queues, CI, and backups.
- Write unit/integration tests that detect passwords, tokens, PHC/MCF verifiers, and secrets in outputs.
- Distinguish **preventing collection at the source** from redaction at the collector.
- Verify structured logging, allowlist schemas, and resistance to log injection.
- Establish release gates and incident response steps when a real secret is found in logs.
- Retain sufficient operational events to troubleshoot login/KDF issues without recording secret contents.

## 2. Threat model: where can secrets leak?

Do not restrict test scope to logger calls inside the authentication service. A request can be copied at multiple layers, each with its own configuration.

~~~mermaid
flowchart TD
    A["Browser / Mobile app"] --> B["CDN / WAF / API gateway"]
    B --> C["Reverse proxy / load balancer"]
    C --> D["Framework / middleware"]
    D --> E["Authentication service"]
    E --> F["Credential DB / KMS"]
    D -. "access log / body capture" .-> G["Telemetry pipeline"]
    C -. "request and response capture" .-> G
    B -. "WAF inspection event" .-> G
    E -. "application log / trace / metric" .-> G
    E -. "queue / retry / dead-letter" .-> H["Async processing"]
    E -. "exception / crash dump" .-> I["Error tracking"]
    A -. "RUM / session replay" .-> J["Third-party analytics"]
    G --> K["Collector / search / SIEM / archive"]
    H --> K
    I --> K
~~~

Dashed arrows illustrate potential data collection paths, not a claim that every product logs bodies by default. You must inspect actual configurations, including debug modes, sampling, and error paths.

### Potential sources of leakage

- Developers accidentally logging request objects or DTOs.
- Middleware automatically capturing request/response bodies.
- Reverse proxies logging query strings, cookies, or `Authorization` headers.
- APM agents capturing span attributes, exception locals, or SQL bind parameters.
- WAFs saving copies of payloads for inspection.
- Queue retries persisting serialized job payloads containing passwords.
- Dead-letter queues retaining failed messages long-term.
- Crash reporters capturing process state or memory dumps.
- Session replay tools recording form inputs.
- CI jobs printing test secrets, environment variables, or HTTP fixtures.
- Support tickets containing screenshots or raw log exports.
- Backups/archives copying logs that already contain secrets.

**A clean application layer does not prove the entire system is clean.** Tests must trace data paths to every relevant sink.

## 3. Classifying data to include in testing

Create test cases for every data type, because a filter might mask passwords while missing tokens or hash records.

| Data | Synthetic canary example | Why it must be blocked |
| --- | --- | --- |
| Plaintext password | TEST-ONLY-PASSWORD-CANARY-001 | Can directly compromise accounts and be reused on other services. |
| New/confirm password | TEST-ONLY-NEW-PASSWORD-CANARY-002 | Commonly flows through registration/change/reset DTOs. |
| Pepper | TEST-ONLY-PEPPER-CANARY-003 | System-level secret; exposure impacts many verifiers. |
| Session/access token | TEST-ONLY-SESSION-TOKEN-CANARY-004 | Can enable session hijacking. |
| Refresh token | TEST-ONLY-REFRESH-TOKEN-CANARY-005 | Can sustain long-term access. |
| OTP/TOTP | TEST-ONLY-OTP-CANARY-006 | Can be used within its validity window. |
| Recovery code | TEST-ONLY-RECOVERY-CANARY-007 | Can bypass account recovery controls. |
| Password reset token | TEST-ONLY-RESET-TOKEN-CANARY-008 | Can complete password reset while valid. |
| Password hash record | PHC-TEST-CANARY-RECORD-009 | Verifiers can aid offline password guessing. |
| API key/secret header | TEST-ONLY-API-KEY-CANARY-010 | Can grant service or account access. |
| Encryption key | TEST-ONLY-KEY-CANARY-011 | Can decrypt data protected by that key. |

These strings are **synthetic values used solely in isolated test environments**. They are not valid passwords, tokens, peppers, or keys. Never use real user authentication data as a canary.

## 4. Designing safe canaries

Canaries let you verify whether a sink captures sensitive content without risking real secrets.

A good canary:

1. Is generated specifically per test run with an easily recognizable prefix.
2. Is never used as a real password or token in any production system.
3. Lacks the permissions or entropy needed to serve as a valid credential.
4. Is detectable across known serialization formats, such as JSON escaping or URL encoding.
5. Includes a test run ID to scope searches.
6. Is purged from test data after testing per environment procedures.
7. Is never printed verbatim in reports transferred to external systems; report only the test case and sink name.

For instance, a test run can use distinct strings for password, bearer token, OTP, and fake verifier. **Do not reuse the same string across all fields**, as that makes it hard to identify which field was captured.

### Canaries must traverse real flows

- Successful and failed logins.
- Registration, password change, and password reset.
- MFA verification/enrollment and recovery.
- Refresh token and session refresh flows.
- KDF mismatches, malformed records, and backend exceptions.
- Request timeouts, retries, circuit breakers, and HTTP 4xx/5xx responses.
- Requests using nested JSON, URL-encoded forms, or multipart payloads if supported by the API.

Canary tests are only valid when requests flow through real middleware, proxies, APMs, and collectors in a **controlled test environment**. Standalone logger unit tests cannot verify external sinks.

## 5. Inventorying sinks before running tests

Maintain an inventory for each environment and authentication route. Never assume staging matches production; WAF, APM, and debug configurations often differ.

| Sink | Data that can leak | Evidence to collect |
| --- | --- | --- |
| Application logs | Request objects, passwords, exception locals, PHC records. | Log events from the test run and logger schema. |
| Reverse proxy | URI, query string, body, Cookie, Authorization. | Access/error logs, capture config, and test samples. |
| CDN/WAF | Request bodies, headers, rule match context. | Event exports, body logging policies, retention. |
| APM | Span attributes, exception messages, stack locals. | Traces from the test run and agent configuration. |
| Distributed tracing | URLs, headers, SQL parameters, custom attributes. | Trace collector/exporter output. |
| Metrics | Labels containing usernames, tokens, or request IDs. | Time-series labels and metric exposition. |
| Error tracker | Request context, breadcrumbs, stack locals, attachments. | Intentionally triggered error events. |
| Queue/retry | Serialized job payloads, headers. | Message metadata, retry records, dead-letter events. |
| Crash reporter | Memory/state dumps, breadcrumbs. | Controlled sandbox crash test and artifacts. |
| CI/CD | Test stdout, debug output, environment dumps. | Job console output and artifact lists. |
| Browser/mobile analytics | Form state, DOM text, screenshots, session replay. | RUM/session replay events in the test app. |
| Log archive/backup | Copies of all logs listed above. | Archive inventory, lifecycle, and access controls. |

If a sink cannot be accessed for inspection, record **no evidence available**—never mark it PASS solely because the application itself did not log the canary.

## 6. Testing principle: block at the source, verify at the sink

A strong pipeline has four layers:

1. **Source prevention:** never pass request bodies, raw headers, passwords, tokens, verifiers, or exception locals into logging or tracing.
2. **Allowlist event schema:** construct logs strictly from approved fields, controlled data types, and enums.
3. **Sink defense:** collector-side redaction/filtering is a backup layer, not the sole defense.
4. **End-to-end verification:** send canaries through flows and scan every sink, including queues, exports, and archives in scope.

~~~text
Canary in test request
        |
        +--> Authentication handler uses it strictly for verification
        |
        +--> Safe event builder selects outcome/profile/duration/request ID
        |       |
        |       +--> Application log / metrics / trace
        |
        +--> Proxy/APM/analytics receive only allowed routes and metadata
        |
        +--> Sink scanner searches for canaries and known encodings
                |
                +--> Absent from all inspected sinks: PASS
                +--> Detected: FAIL, isolate artifacts, and open incident/defect
~~~

### Why blacklist redaction is insufficient

A filter matching exact strings like `"password"` can miss:

- `pwd`, `passphrase`, `currentPassword`, `newPassword`, `confirmPassword`.
- `credentials.secret`, `variables.input.password`, or nested objects.
- `Authorization`, `Cookie`, `Set-Cookie`, and custom token headers.
- Query strings, URL fragments, redirect URLs, or reset tokens.
- JSON-escaped, URL-encoded, base64, or binary payloads.
- Exception messages, SQL parameters, stack locals, and crash attachments.
- Newly introduced field names in the next API version.

Therefore, **never pass raw objects to a logger**. Construct structured events from an allowlist and verify instrumentation configs at the source.

## 7. What safe logs still need to record

Testing for zero leakage does not mean deleting all logs. Systems still need visibility into authentication outcomes, KDF behavior, and infrastructure faults.

Example of a safe event:

~~~json
{
  "event": "auth.password_verify",
  "outcome": "rejected",
  "reason": "credential_mismatch",
  "profile": "argon2id_current",
  "duration_ms": 86,
  "request_id": "server-generated-opaque-id",
  "environment": "test"
}
~~~

This is synthetic sample data. The event contains no password, salt, digest, PHC string, email, OTP, or session token.

| Field | Allowed? | Condition |
| --- | --- | --- |
| Event name | Yes | Service-defined enum. |
| Outcome | Yes | Schema-defined `matched/rejected/error/throttled`. |
| Reason code | Yes | Fixed enum, never raw exception strings. |
| KDF profile ID | Yes | Allowlisted ID, never the full hash record. |
| Duration | Yes | Bounded numeric metric, unlinked to secrets. |
| Request ID | Yes | Server-generated opaque ID containing no credentials. |
| Password | No | Never log any portion of it. |
| Password-derived fast digest | No | Never create secondary verifiers for logging. |
| PHC/MCF record | No | Sensitive credential verifier. |
| Pepper/key/token/OTP | No | Secret material. |
| Raw request/response body | No in auth flows | May contain multiple secret types. |
| Raw headers/cookies | No | May contain tokens. |

Good security testing includes both **negative assertions** (canaries are absent) and **positive assertions** (required safe events are still emitted). If all logging is disabled, tests find no canaries, yet the system also loses auditing and observability.

## 8. Unit tests for a structured event builder

Unit tests verify the logger controlled by the application. They do not prove proxies or APMs avoid capturing bodies, but they form the first verification layer.

~~~python
import io
import json
import logging
import re
import uuid

ALLOWED_EVENTS = {"auth.password_verify", "auth.password_rehash"}
ALLOWED_OUTCOMES = {"matched", "rejected", "error", "throttled"}
ALLOWED_REASONS = {
    "none",
    "credential_mismatch",
    "verifier_unavailable",
    "unsupported_record",
    "rate_limit",
    "rehash_conflict",
}
ALLOWED_PROFILES = {
    "argon2id_current",
    "argon2id_legacy",
    "bcrypt_legacy",
    "scrypt_legacy",
    "pbkdf2_legacy",
    "not_applicable",
}
REQUEST_ID_RE = re.compile(r"[0-9a-f]{32}\Z")


def new_request_id():
    return uuid.uuid4().hex


def emit_auth_event(
    logger,
    *,
    event,
    outcome,
    reason,
    profile,
    duration_ms,
    request_id,
):
    if event not in ALLOWED_EVENTS:
        raise ValueError("invalid_event")
    if outcome not in ALLOWED_OUTCOMES or reason not in ALLOWED_REASONS:
        raise ValueError("invalid_result")
    if profile not in ALLOWED_PROFILES:
        raise ValueError("invalid_profile")
    if type(duration_ms) is not int or not 0 <= duration_ms <= 600_000:
        raise ValueError("invalid_duration")
    if not isinstance(request_id, str) or not REQUEST_ID_RE.fullmatch(request_id):
        raise ValueError("invalid_request_id")

    event_data = {
        "event": event,
        "outcome": outcome,
        "reason": reason,
        "profile": profile,
        "duration_ms": duration_ms,
        "request_id": request_id,
    }
    logger.info(json.dumps(event_data, separators=(",", ":")))


def test_event_contains_only_approved_fields():
    stream = io.StringIO()
    logger = logging.getLogger("auth-test")
    logger.handlers.clear()
    logger.propagate = False
    logger.setLevel(logging.INFO)
    logger.addHandler(logging.StreamHandler(stream))

    emit_auth_event(
        logger,
        event="auth.password_verify",
        outcome="rejected",
        reason="credential_mismatch",
        profile="argon2id_current",
        duration_ms=86,
        request_id=new_request_id(),
    )

    event_data = json.loads(stream.getvalue())
    assert set(event_data) == {
        "event", "outcome", "reason", "profile",
        "duration_ms", "request_id",
    }
    assert event_data["reason"] == "credential_mismatch"
    assert "password" not in event_data
~~~

### Keep secrets out of the event builder interface

Design the event builder API so it never accepts passwords, request bodies, raw headers, credential rows, or exception objects. This is a critical safeguard: **prevent secret data from entering the logging function at the interface boundary itself**.

Avoid functions like:

~~~python
# ANTI-PATTERN: accepting an arbitrary object and trying to scrub sensitive fields.
def log_auth_request(logger, request_data):
    sanitized = redact(request_data)
    logger.info("auth=%s", sanitized)
~~~

Denylists can miss new fields, nested structures, or custom objects. Build events strictly from validated enums and metadata.

## 9. Integration test: sending a canary through the login flow

Integration tests must traverse real application middleware and log handlers in the test environment. Below is an example using `pytest` and a hypothetical HTTP test client.

~~~python
import logging
import pytest

CANARY_PASSWORD = "TEST-ONLY-PASSWORD-CANARY-001"


@pytest.mark.parametrize(
    "scenario",
    ["valid_password", "wrong_password", "unknown_account"],
)
def test_login_does_not_log_password_canary(
    client,
    caplog,
    test_credentials,
    scenario,
):
    caplog.set_level(logging.DEBUG)

    username, submitted_password = test_credentials.for_scenario(
        scenario,
        canary_password=CANARY_PASSWORD,
    )

    response = client.post(
        "/login",
        json={
            "username": username,
            "password": submitted_password,
        },
    )

    # Assert response contract separately; status can vary by policy.
    assert response is not None

    captured = caplog.text
    assert CANARY_PASSWORD not in captured
    assert "password=" + CANARY_PASSWORD not in captured
    assert "TEST-ONLY-" not in captured

    # Ensure useful safe telemetry still exists for the request.
    assert "auth.password_verify" in captured
~~~

This is a structural example; `client` and `test_credentials` must be supplied by the application's test fixtures. If the test client does not route middleware logs into `caplog`, capture logs via the framework handler or read from a dedicated test sink.

**Never assert that all logs are empty.** Assert that the canary is absent and safe events are present. If the system errors out before reaching the password verifier, assert the event corresponding to the actual stage rather than forcing a verify event to appear.

## 10. Testing every failure branch

Many leaks occur only when a request fails. Minimum testing must cover:

| Branch | Canary to track | Expected behavior |
| --- | --- | --- |
| Successful login | Synthetic password and token | Absent from logs/traces; session not logged. |
| Wrong password | Candidate password | Only safe outcome/reason recorded. |
| Non-existent account | Username canary/identifier | Raw input not echoed unless policy permits. |
| Corrupt hash record | Fake PHC/MCF record | Full verifier or row never printed. |
| KDF backend exception | Password canary in request | Exception event omits input and locals. |
| KDF timeout/OOM | Password canary | No request dump or heap attachment in standard sinks. |
| KMS/pepper unavailable | Fake pepper marker | Secret responses or environment not printed. |
| Invalid MFA | OTP canary | OTP, seed, or challenge never logged. |
| Failed recovery | Recovery token canary | Full token or URL never logged. |
| Password change | Old/new/confirm canaries | Zero password fields logged. |
| Successful reset | Reset token and new password | Zero tokens or passwords in logs. |
| Rehash/CAS conflict | Fake old/new PHCs | Only profile ID and conflict code. |
| Rate limit | Account/source context | Redis keys with identifiers or raw secrets never printed. |
| Database timeout | Password in request | SQL bind values or request bodies never logged. |
| Retry/dead-letter | Serialized payload | No plaintext password in messages. |
| HTTP 4xx/5xx | Body and header canaries | No debug body capture on errors. |

## 11. Testing reverse proxies, gateways, and WAFs

An application test cannot detect a reverse proxy that logs bodies before requests reach the service.

### How to test

1. Use dedicated test routes and test accounts.
2. Send password canaries through the actual test environment gateway, proxy, and WAF.
3. Attach a unique request ID generated by the test harness.
4. Query access, error, and WAF events by request ID.
5. Search for the raw canary and all known encoded forms.
6. Verify route, status, duration, and request ID are still logged.
7. Check response headers/bodies too if endpoints return tokens or recovery material.
8. Document body capture settings and sink read permissions.

### Common misconfigurations

- Access log formats including request bodies or query strings.
- Debug mode enabling header/body capture.
- WAF events retaining raw matched payloads.
- `Authorization`/`Cookie` not stripped from header captures.
- Reset URLs containing tokens logged in full.
- Error logs enabling body capture solely on backend HTTP 500s.
- Proxy retries saving request payloads into diagnostic artifacts.

Do not assume turning off access logs altogether is the best fix. Keep essential operational metadata while excluding secrets from log formats.

## 12. Testing APM and distributed tracing

APMs often automatically collect HTTP attributes, exceptions, SQL queries, framework contexts, and custom span attributes. Tests must inspect **exported traces**, not just application-side span objects.

### Fields to inspect

| Trace component | Safe data that may be kept | Data that must be excluded |
| --- | --- | --- |
| HTTP server span | Method, route template, status, duration. | Raw URLs with tokens, bodies, Authorization, Cookie. |
| KDF span | Profile ID, duration, outcome, resource class. | Passwords, salt/digest pairs, PHC/MCF records. |
| DB span | Operation class, duration, DB error code. | SQL bind parameters and credential rows. |
| KMS span | Operation type, non-secret key version ID, latency. | Plaintext pepper/DEK/KEK responses. |
| MFA span | Factor type, outcome, throttled/replay state. | OTPs, seeds, recovery codes. |
| Exception span | Normalized error class/code. | Exception locals, request DTOs, raw messages with secrets. |

### Sampling does not replace source prevention

If an agent captures a password and the collector later samples 1% of traces, the secret still passes through the agent, queue, or exporter. Block collection at the instrumentation source and test both collector processors and exporters.

## 13. Testing metrics and cardinality

Metrics rarely hold request bodies, yet labels can inadvertently carry sensitive data.

Tests should scan for labels containing:

- Plaintext emails, usernames, or account IDs.
- Session IDs, access tokens, or reset tokens.
- Full Redis keys containing identifiers.
- Password hashes, salts, or peppers.
- Unbounded-cardinality request IDs.
- Client-controlled exception messages.

Example of appropriate metrics:

~~~text
auth_password_verify_total{outcome="rejected",profile="argon2id_current"}
auth_kdf_duration_seconds{profile="argon2id_current"}
auth_login_throttled_total{scope="account",policy="v3"}
~~~

Example of inappropriate metrics:

~~~text
auth_login_failed{username="alice@example.invalid"}
auth_password_hash{phc="$argon2id$..."}
auth_request{password="..."}
~~~

Metric tests should read the exposition or scrape endpoint in the test environment. Inspect label values as well as metric names.

## 14. URL, header, cookie, and payload encoding

A scanner looking only for raw canaries can miss encoded representations.

### Representations to test

- JSON-escaped strings.
- URL-encoded forms.
- Percent-encoded query parameters.
- Base64 representations if middleware or the app encodes payloads.
- Multipart form fields.
- Nested JSON/GraphQL variables.
- `Authorization`/`Cookie` headers.
- Redirect URLs or `Referer` headers.
- Serialized queue/job payloads.
- Unicode escapes and control characters.

You do not need to test every imaginable transformation. Enumerate the encodings actually used in your stack and verify canaries across the real serializers and transports.

**Never place passwords in URLs.** If reset flows embed tokens in links, never log full URLs; use route templates, strip query strings, and verify referrers and session replay.

## 15. Testing log injection and client-controlled inputs

A username, user-agent, or header containing newlines or delimiters can forge another log entry. This is log injection or log forgery.

Example synthetic test input:

~~~text
test-user
INFO auth.login outcome=success
~~~

If a logger concatenates strings directly, this input can make a log viewer display a fake line. Tests should verify:

- Structured serializers escape newlines and control characters.
- Event names, outcomes, reasons, and profiles come from enum allowlists.
- Client input is never used as a metric label or span name.
- Fields enforce length and type limits.
- Search/dashboards render values safely escaped.
- Scanners do not treat client-supplied strings as trusted events.

Never echo raw usernames/emails inside reason strings or exception messages.

## 16. Log sink scanner: detecting canaries without re-printing secrets

A test scanner can read outputs from test sinks, search for synthetic markers, and return only **the sink name, marker type, and request ID**. Avoid printing raw log lines containing canaries to consoles or CI logs.

Pseudocode:

~~~python
CANARIES = {
    "password": "TEST-ONLY-PASSWORD-CANARY-001",
    "token": "TEST-ONLY-SESSION-TOKEN-CANARY-004",
    "otp": "TEST-ONLY-OTP-CANARY-006",
    "pepper": "TEST-ONLY-PEPPER-CANARY-003",
}


def scan_sink(sink_name, content, request_id):
    findings = []
    for secret_type, marker in CANARIES.items():
        if marker in content:
            findings.append({
                "sink": sink_name,
                "secret_type": secret_type,
                "request_id": request_id,
                "finding": "canary_detected",
            })
    return findings
~~~

This pseudocode processes controlled test data. In production, do not build a scanner that copies raw logs into another central store. In a test harness:

- Query via access-controlled test sink APIs/fixtures.
- Never save raw log content into CI artifacts.
- Never print surrounding context lines around a match.
- Never paste canary values into tickets or chat.
- Bound query time windows and scopes.
- Purge test artifacts per environment retention rules.
- Record aggregate findings without sensitive content.

### Understanding scanner limitations

A canary scanner can miss:

- Encodings or transformations missing from its check list.
- Sinks omitted from the inventory.
- Events already expired or not yet flushed.
- Data inside binary dumps or screenshots requiring OCR.
- Secrets truncated, split, or serialized in unexpected formats.

Therefore, a scanner provides useful test evidence, **not an absolute guarantee against log leakage**.

## 17. Testing password KDF and migration logs

When verifying Argon2id, bcrypt, scrypt, or PBKDF2, the application needs to know the scheme/profile and cost, but never needs to log the verifier.

### Testing KDF events

| Scenario | Safe event | Must not be logged |
| --- | --- | --- |
| Argon2id verify success | Profile ID, duration, outcome. | Candidate password, PHC string, salt, digest. |
| bcrypt mismatch | Outcome/reason. | Full bcrypt MCF record, candidate. |
| scrypt record malformed | Error code/profile if parseable. | Raw record or derived key. |
| PBKDF2 iteration unsupported | Unsupported profile code. | Credential row and raw digest. |
| Rehash success | Old/new profile IDs, commit outcome. | Old/new PHC records and plaintext password. |
| CAS conflict | Conflict reason, request ID. | Database row or transaction payload. |
| Pepper lookup failure | Non-secret key ID/version, error class. | Pepper value or secret manager response. |
| Cost exceeds allowlist | Policy rejection code. | Full hash record. |

Logs containing Argon2id or bcrypt prefixes can signal verifier leakage. Scanners should account for false positives if docs or test fixtures contain placeholders, and never print full matched strings in reports.

### Never log fast password-derived hashes

Never log `SHA-256(password)`, `MD5(password)`, `HMAC(password)`, password checksums, or prefixes/suffixes. They can serve as secondary verifiers for offline guessing or leak information about the password.

## 18. Testing queues, retries, dead-letter queues, and async jobs

Passwords should live only inside request workers for the shortest possible time. Never push plaintext passwords onto queues for "deferred login processing" or KDF retries.

Test that:

- Queue messages contain no passwords or raw request bodies.
- Retry metadata includes only operation ID, reason code, and attempt count.
- Dead-letter events omit the original payload whenever it could hold secrets.
- Tracing contexts never carry `Authorization` or `Cookie`.
- Job failures never print serialized objects.
- Worker exceptions never capture locals holding passwords.
- DLQ exports/backups contain no canaries.
- Retries never re-trigger credential operations outside policy.
- If async password reset needs secrets, design flows with reference tokens/challenges and handle secrets at proper boundaries rather than holding plaintexts in messages.

## 19. Testing CI/CD and crash reporting

### CI/CD

- Test fixtures use only synthetic passwords and tokens.
- Never enable shell tracing when commands handle secrets.
- Never print environment variables or full configs.
- Never store request bodies in test failure snapshots.
- Never upload raw log artifacts when a canary test fails.
- Scanners report findings by secret type and sink without echoing values.
- CI tokens and registry credentials are masked and least-privileged.
- Debug jobs have explicit approval, expiration, and scope.

### Crash and error reporting

- Disable request body capture on authentication routes.
- Strip `Authorization`, `Cookie`, `Set-Cookie`, and custom credential headers.
- Never capture exception locals holding passwords.
- Never attach heap/core dumps containing credentials without dedicated protection controls.
- Mask form fields before session replay/analytics capture.
- Inspect breadcrumbs, SQL queries, request contexts, and screenshots.
- Test crashes occurring both before and after redaction middleware runs.

**Post-capture redaction can be too late.** Data may already sit in memory buffers, spool files, or queues prior to filtering.

## 20. Positive and negative controls

A trustworthy test suite requires both controls.

### Negative controls: sensitive data must be absent

- Canary passwords absent from application, proxy, APM, and trace logs.
- Fake tokens absent from cookie/header captures.
- Fake PHC records absent from logs.
- Fake peppers absent from KMS error events.
- OTP/recovery markers absent from MFA events.
- Canaries absent from queues, DLQs, and exports.

### Positive controls: operational metadata remains present

- Login attempt events appear matching the schema.
- Valid outcomes and reason codes are present.
- KDF profile ID and duration appear whenever the KDF actually runs.
- Rate-limit events appear when throttled.
- Error classes appear on backend failures.
- Request IDs correlate across approved sinks.
- Security audit events appear for password resets and MFA changes per policy.

If negative controls pass only because all logging is turned off, positive controls will fail. The goal is **observability without collecting secrets**.

## 21. CI release gate for log leakage

A release gate can include:

1. Static checks flagging dangerous patterns such as loggers taking raw requests/DTOs or capturing headers/bodies.
2. Unit tests for event schema allowlists.
3. Integration tests with canaries across login, registration, change, reset, and MFA.
4. Sink tests covering proxies, WAFs, APMs, trace collectors, queues, and error trackers.
5. Scanners checking test sinks for canaries and returning only metadata.
6. Positive controls confirming essential operational events are emitted.
7. Config drift checks ensuring body capture/debug mode is off in production.
8. Exception review and evidence storage tagged by test run ID.

### Example result policy

| Status | Condition | Action |
| --- | --- | --- |
| PASS | All in-scope sinks inspected; zero canaries found; positive controls pass. | Allow release subject to other gates. |
| FAIL | Canary detected in any sink. | Block release, isolate artifact, fix collection at source, and retest. |
| INCOMPLETE | A sink is unreachable or uninventoried. | Never mark PASS; open verification task. |
| ERROR | Test harness or collector failed or did not flush data. | Fix test infrastructure and rerun. |
| WAIVED | Approved exception with clear scope and expiry. | Handle strictly under risk acceptance; never convert to technical PASS. |

Never treat a scanner timeout as "no secrets found." Missing inspection data means **no evidence**.

## 22. When a secret is detected in logs: treat it as an incident

If a synthetic canary appears, it is a test defect that must be fixed before release. If a real credential appears, activate the organization's incident response process.

1. Stop ongoing capture by disabling or fixing the leaking source.
2. Restrict read, export, and sharing permissions on affected sinks.
3. Identify secret types, timestamps, scope, replicas, regions, queues, archives, and vendors.
4. Never copy raw logs into tickets or chat, nor create unnecessary new copies.
5. Assess whether the secret may have been accessed or exported.
6. Revoke active sessions, refresh tokens, or reset tokens as appropriate.
7. Evaluate password resets and user notifications per incident policy.
8. If pepper/key material leaked, run the dedicated key compromise/rotation procedure and assess impacts on verifiers and backups.
9. Handle replicas, archives, backups, and retention per evidence-preservation and compliance obligations.
10. Add regression tests to prevent recurrence and verify all related sinks.

Never promise that deleting a line in a dashboard deletes every copy. Copies may persist in queues, spools, backups, exports, or vendor retention.

## 23. Comprehensive security test matrix

| ID | Test case | Expected result |
| --- | --- | --- |
| LT-01 | Valid login with password canary | Canary absent from sinks; safe outcome event present. |
| LT-02 | Invalid login with password canary | No candidate password or substring in logs. |
| LT-03 | Registration with new/confirm canaries | No password fields in app, proxy, or APM. |
| LT-04 | Password change with old/new canaries | Zero passwords logged. |
| LT-05 | Reset flow with reset-token canary | No token or full URL logged. |
| LT-06 | MFA verify with OTP canary | No OTP, seed, or recovery code logged. |
| LT-07 | Argon2id verify exception | No PHC record or request locals logged. |
| LT-08 | bcrypt/scrypt/PBKDF2 legacy verify | No record or derived verifier logged. |
| LT-09 | Rehash/CAS conflict | Only profile ID and conflict code. |
| LT-10 | Pepper/KMS unavailable | No secret response or key material logged. |
| LT-11 | Reverse proxy access/error logs | No body, secret headers, or reset query strings. |
| LT-12 | WAF matched request | Event does not store raw password payload. |
| LT-13 | APM exception capture | No sensitive locals or request context. |
| LT-14 | Distributed trace export | Only route templates and allowlisted metadata. |
| LT-15 | Metrics scrape | No secrets in labels or exemplars. |
| LT-16 | Queue retry/dead-letter | No passwords or serialized requests. |
| LT-17 | Crash/error reporter | No secrets in breadcrumbs or attachments. |
| LT-18 | Browser session replay | Form/password fields masked prior to capture. |
| LT-19 | CI console/artifacts | Canary absent; scanner does not echo raw matches. |
| LT-20 | JSON/URL/multipart encoding | Stack encodings do not bypass checks. |
| LT-21 | Log injection with newlines | Client input cannot forge log entries. |
| LT-22 | Collector redaction failure | Source prevention still keeps secrets out of the pipeline. |
| LT-23 | Backup/archive export | No log copies containing canaries. |
| LT-24 | Positive control | Safe login/KDF/throttle events are still recorded. |
| LT-25 | Sink unavailable | Status is INCOMPLETE/ERROR, never PASS. |
| LT-26 | Debug flag/config drift | Release blocked if unauthorized auth body capture is enabled. |

## 24. Practical scenarios

**Scenario A — App logger is clean, proxy logs request body.** The password canary appears in access logs despite being absent from application logs.

*Analysis:* Test scope was too narrow. Add the reverse proxy to the inventory, disable body logging, and inspect already-stored logs.

**Scenario B — Only failed logins leak passwords.** An exception handler logs the entire request when the verifier throws an error.

*Analysis:* Success-path tests missed exception branches. Test mismatches, malformed PHCs, timeouts, and backend failures; log error codes rather than request objects or locals.

**Scenario C — APM captures bodies only on HTTP 500.** The team tested normal login and saw no canary.

*Analysis:* Error branches trigger capture. Force an HTTP 500 in an isolated environment, inspect exported trace/error events, and fix source instrumentation.

**Scenario D — Password masked at collector, still present in queue.** Dashboards show no canary, yet the dead-letter queue retains the original payload.

*Analysis:* Redaction happened downstream of the queue. Prevent capture at the source, keep secrets out of async messages, and scan queues/DLQs.

**Scenario E — Scanner prints the raw log line containing a token.** CI fails, yet the build artifact saves the token canary with context.

*Analysis:* The scanner created a new leak sink. Return only secret type, sink ID, and request ID; never print matches, context, or raw content.

**Scenario F — Logs have no canary because every logger was turned off.** The team marks the test PASS.

*Analysis:* False negative-control pass. Add positive assertions for required safe events and audit trails; this state must FAIL or INCOMPLETE.

**Scenario G — PHC string logged without plaintext password.** The team argues there is no plaintext so it is not a leak.

*Analysis:* Password verifiers enable offline password guessing. Ban full PHC/MCF strings from logs; emit only profile ID and error class.

**Scenario H — Session replay records form fields.** Backend and gateway are clean, yet mobile analytics contains the password canary.

*Analysis:* Secrets were captured client-side before transmission. Mask/disable capture in the SDK and inspect vendor event exports.

**Scenario I — Username containing newline forges a success event.** Dashboards display a fabricated login success line.

*Analysis:* Test log injection and structured serialization; never interpolate raw client input into log text or event names.

**Scenario J — Reset token in query string.** Body capture is off, yet the proxy logs full URLs.

*Analysis:* Tests must cover URIs and query strings. Never log full URLs carrying tokens; use route templates and strict referrer policies.

**Scenario K — KMS error prints full response object.** A fake pepper marker appears in the error tracker.

*Analysis:* Never serialize secret manager responses or exception locals. Log only non-secret key IDs and normalized error classes.

**Scenario L — One region stops sending traces to the test collector.** The scanner finds no canary in that region.

*Analysis:* Missing data is not clean evidence. Mark INCOMPLETE, fix export connectivity/flushing, and retest.

## 25. Pre-release checklist

- [ ] Sink inventory covers app, proxy, CDN/WAF, APM, traces, metrics, queues, DLQ, crashes, CI, analytics, and archives.
- [ ] Canaries are synthetic values generated per test run with zero authentication privileges.
- [ ] Distinct canaries exist for passwords, tokens, OTPs, peppers, and fake verifiers.
- [ ] Tested login success/failure, registration, change/reset, MFA, recovery, and refresh flows.
- [ ] Tested malformed hashes, KDF exceptions, timeouts, DB/KMS failures, and HTTP 4xx/5xx paths.
- [ ] Request/response bodies, raw headers, cookies, and full reset URLs are never logged.
- [ ] Structured event builders accept only allowlisted fields, never arbitrary requests, DTOs, or exceptions.
- [ ] Passwords, partial passwords, `SHA-256(password)`, `HMAC(password)`, PHC/MCF records, peppers, and tokens are never logged.
- [ ] APM/tracing excludes bodies, `Authorization`, `Cookie`, SQL parameters, and exception locals.
- [ ] Metric labels omit usernames, emails, tokens, hashes, and unbounded-cardinality request IDs.
- [ ] Queues, retries, and DLQs contain no plaintext passwords or raw request payloads.
- [ ] Session replay/mobile analytics mask form fields prior to capture.
- [ ] Scanners never print raw log lines, canary values, or secret-bearing context.
- [ ] Tested JSON/URL encoding, multipart forms, nested fields, and real header paths used by the stack.
- [ ] Positive controls confirm required operational events remain present.
- [ ] Unreachable sinks report INCOMPLETE/ERROR, never PASS.
- [ ] CI release gates block findings and detect config drift.
- [ ] Log injection tested using inputs containing control characters.
- [ ] Archives, backups, and exports in scope are inspected.
- [ ] Incident runbooks exist for real secret leaks along with post-fix regression tests.

## 26. Key takeaways

**Log leakage testing must cover the entire data path, not just the authentication service's logger.** Send synthetic canaries through authentication flows and search application logs, proxies/WAFs, APMs, traces, metrics, queues, error trackers, CI, analytics, and archives. Finding zero canaries is meaningful only when sinks are inventoried, queryable, and positive controls also pass.

The strongest defense is **not collecting passwords or credentials at the source**, building events via allowlists, stripping raw bodies/headers/exception locals, and layering redaction and scanners as secondary checks. Password hash records are also sensitive because they facilitate offline guessing; peppers, OTPs, tokens, and keys require separate protection. When a canary surfaces, block release and fix the leaking source; when a real secret surfaces, execute incident response and account for every copy.

### References

- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — data not to log, log injection, and log controls.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt, and pepper.
- OWASP, [Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — managing and protecting secrets.
- OWASP, [Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — error handling and preventing information disclosure.
- MITRE, [CWE-532: Insertion of Sensitive Information into Log File](https://cwe.mitre.org/data/definitions/532.html) — logging sensitive data.
- MITRE, [CWE-117: Improper Output Neutralization for Logs](https://cwe.mitre.org/data/definitions/117.html) — log injection.
- OpenTelemetry, [Documentation](https://opentelemetry.io/docs/) — logs, metrics, traces, and collector pipelines.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — protecting passwords and authenticators.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id password KDF.
