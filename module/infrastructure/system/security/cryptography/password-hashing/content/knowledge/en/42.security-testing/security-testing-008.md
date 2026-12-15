# Test secret exposure: testing for secret leaks in password hashing systems

## 1. Objectives of secret exposure testing

**Secret exposure** happens when protected data appears where unauthorized people or components can read, copy, or use it. In a password hashing system, the risk goes well beyond the database. Passwords can leak into application logs, exceptions, traces, APMs, metrics, queues, caches, browser storage, crash dumps, CI artifacts, backups, or support tickets.

The goal of **secret exposure testing** is to prove that secrets remain inside their intended trust boundaries and never appear in unauthorized sinks. Testing must trace data from request ingestion through processing, storage, event emission, logging, and error handling.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, protect at minimum:

- Plaintext passwords and byte sequences after encoding/normalization.
- Full password verifiers, such as PHC strings or bcrypt encoded hashes.
- Peppers, HMAC keys, KMS keys, and signing/verification secrets.
- Reset tokens, bearer session IDs, and access/refresh tokens.
- MFA seeds, OTPs, recovery codes, and private keys.
- Connection credentials for databases, secret managers, and external services.

**Salt is not a cryptographic secret** and is normally stored beside the verifier for verification. Still, never log full verifiers just because salts are non-secret: a verifier holds the KDF output and can be attacked via offline password guessing.

> **Principle:** Test everywhere data travels, everywhere data is stored, and everywhere data can be observed. Use uniquely marked synthetic secrets in test environments; never feed real passwords or tokens into tests to verify redaction.

## 2. Classifying data that requires protection

Not every piece of data in a password flow carries the same sensitivity. Proper classification determines where storage is permitted, how to test, and how to respond if leaked.

| Data | Classification | Why protection is required |
| --- | --- | --- |
| **Plaintext password** | High-value auth secret | Allows direct login; may be reused on other services |
| **Normalized password / UTF-8 bytes** | Still a password | Normalization does not strip secret value |
| **Full password verifier** | Sensitive credential verifier | Can be guessed offline against candidate passwords |
| **Salt** | Non-secret metadata | Needed for verification; avoid exposing full verifier in logs |
| **Pepper** | System secret | Exposure alongside verifiers weakens layered protection |
| **KMS/HMAC/signing key** | Cryptographic secret | Enables decryption, token forgery, or telemetry spoofing |
| **Password reset token** | Bearer secret | Anyone holding the token can reset the password |
| **Session/access/refresh token** | Bearer credential | Grants account access |
| **MFA seed / OTP / recovery code** | Second-factor secret | Enables bypassing or recovering MFA factors |
| **DB connection credential** | Infrastructure secret | Can grant direct database access |
| **Account ID/email** | Identifying data | Aids account enumeration or activity correlation |

An HMAC-pseudonymized reference can still be linked back to an account by anyone holding the key or mapping table. Never assume pseudonymous identifiers are truly anonymous.

## 3. Threat model: who could see secrets?

Tests should specify which attackers or unauthorized actors could access which sinks:

| Actor / event | Example capability |
| --- | --- |
| **Other users** | Read responses, caches, or browser state belonging to another account |
| **Unauthorized staff** | View logs, dashboards, support tickets, or CI artifacts |
| **Compromised workload** | Read shared queues, environment variables, or shared log volumes |
| **Attacker with DB read access** | Extract verifiers, reset metadata, or credential exports |
| **Attacker triggering app errors** | Cause exceptions/traces to log request bodies or bind parameters |
| **Telemetry/observability vendor** | Ingest data via APM, crash reporting, or analytics |
| **User with CI/CD access** | Read test reports, build logs, source maps, or artifacts |
| **User with backup/storage access** | Download snapshots, dumps, or object storage |

Tests need not assume every component is compromised at once. Define **each trust boundary** and verify secrets never cross a boundary without explicit purpose, authorization, and protection.

## 4. Data flow diagram and secret sinks

~~~mermaid
flowchart TD
    A["Browser / client"] --> B["API gateway"]
    B --> C["Identity API"]
    C --> D["Password validation"]
    D --> E["KDF verify / hash"]
    E --> F["Credential database"]
    C --> G["Session service"]
    C --> H["Audit / event queue"]
    C --> I["Application logs"]
    C --> J["Trace / APM"]
    C --> K["Metrics"]
    H --> L["SIEM / analytics"]
    I --> M["Log collector / archive"]
    J --> N["Observability vendor"]
    F --> O["Backup / replica / export"]
    C --> P["Error reporting / crash dump"]
    C --> Q["CI / support diagnostics"]
~~~

Every arrow marks a place to inspect. Do not look only inside auth API code; verify that gateways, middleware, drivers, collectors, exporters, and downstream systems do not automatically capture sensitive payloads.

### Inventory before testing

Catalog:

- Data sources: request bodies, headers, cookies, DB rows, secret managers.
- Transformations: normalization, hashing, token issuance, pseudonymization.
- Sinks: logs, metrics, traces, queues, caches, backups, dumps, artifacts.
- Owners and read permissions per sink.
- Retention, export, and deletion behavior.

If you do not know where data can flow, a "no secrets in logs" result proves cleanliness only for the single sink inspected.

## 5. Design rule: allowlist safe fields

An **allowlist** of permitted fields is far safer than a denylist of banned fields. Events should contain only predefined fields, for example:

~~~json
{
  "event_name": "auth.password_change",
  "event_version": 1,
  "occurred_at": "2026-11-29T10:30:00Z",
  "request_id": "req-test-123",
  "account_ref": "hmac:v2:sample",
  "outcome": "success",
  "scheme_family": "argon2id",
  "operation": "password_change"
}
~~~

Never attach entire request objects to events for debugging convenience. Whenever a schema adds a field, review whether the new field could carry passwords, verifiers, or tokens.

### Denylists are only a secondary defense

A filter removing fields named `password` can miss:

- **`newPassword`**, **`passwd`**, **`credential`**, **`secretValue`**.
- **`Authorization`**, **`Cookie`**, **`Set-Cookie`**.
- Nested objects, arrays, or encoded payloads.
- SQL parameters, exception arguments, and raw request bodies.
- New field names added automatically by frameworks or vendors.

Combine **allowlist schemas, structural redaction, sink testing, and access controls**. Regexes over log strings cannot replace safe event design.

## 6. Testing application logs

Application logs are a common leak point because developers frequently log requests, DTOs, or exceptions while debugging.

Test scenarios:

1. Successful and failed logins.
2. Successful and failed password changes.
3. Password reset requests and completions.
4. KDF verify/hash throwing an exception.
5. DB lookup/update timeouts or rollbacks.
6. Requests with invalid fields, oversized payloads, or unusual Unicode.
7. Rate-limit rejections and failed MFA challenges.

For each case, capture log outputs during tests and verify:

- Zero password test markers.
- Zero full verifiers or PHC strings.
- Zero reset/session/access tokens.
- Zero peppers or key material.
- Zero raw request/response bodies.
- Only allowlisted event fields appear.

**Do not search only for field names** like `password`. Scan for the marker values themselves, because secrets can be renamed, re-serialized, or embedded inside message strings.

## 7. Structured logging and redaction at the source

Structured logging helps govern fields, yet is not automatically safe. A logger can still serialize whole objects or exception contexts.

Safe event example:

~~~python
logger.info(
    "password_change_completed",
    extra={
        "event_name": "credential.password_changed",
        "request_id": request_id,
        "account_ref": account_ref,
        "outcome": "success",
        "scheme_family": "argon2id",
    },
)
~~~

Pattern to avoid:

~~~python
# DO NOT DO THIS: logging full requests or credential objects.
logger.info("password change request: %s", request.json)
logger.debug("credential=%r", credential_record)
logger.exception("password operation failed: %s", request_body)
~~~

The second snippet illustrates an anti-pattern only. Never feed real secrets into examples or logs to test redaction.

### Checking logger filters

- Filters execute before events leave the process.
- Nested objects and exception contexts are handled.
- Filters do not corrupt valid events or strip essential operational metadata.
- Fallback loggers do not accidentally print raw objects.
- Schema changes and logging library upgrades rerun security tests.

Collector-side redaction is strictly supplemental; once a secret reaches a vendor or queue, it has already crossed the trust boundary.

## 8. Synthetic canary markers to detect leaks

An effective testing technique uses **unique synthetic values** as canary markers. Markers must be generated solely for testing, never be real passwords/tokens, and carry zero privileges.

~~~python
synthetic_password = "TEST_ONLY_SECRET_7f3a91"
synthetic_reset_token = "TEST_ONLY_RESET_2c8d44"
synthetic_session_token = "TEST_ONLY_SESSION_5a6b10"
~~~

Pass markers through requests in an isolated test environment, exercise success and error paths, and scan every accessible test sink:

- Application log captures.
- HTTP response bodies and headers.
- Trace spans and APM export fixtures.
- Audit/event payloads.
- Queue messages.
- Error reports.
- CI outputs and test artifacts.

Assertions must confirm **marker values are absent** from forbidden sinks, while confirming safe events still include required request IDs, outcomes, and account references.

### Rules for using canaries

- Markers must be synthetic, never valid credentials.
- Never send markers to production telemetry or live external vendors.
- Never put marker values into test names, exception messages, or test reports.
- Purge test artifacts after completion per retention schedules.
- Use distinct markers per secret type to pinpoint which redaction rule failed.

## 9. Testing HTTP responses and headers

Passwords or tokens can be echoed back in responses when validation fails, exceptions serialize inputs, or framework debug modes are enabled.

Test responses for login success/failure, password change success/failure, reset request/completion, MFA challenge/verification, KDF/DB errors, CSRF failures, rate limiting, and malformed inputs.

Check bodies, headers, cookies, and redirects:

- Current/new passwords are never echoed.
- Full verifiers, salts, and derived keys are never returned.
- Reset/session/access tokens appear in bodies only when required by protocol.
- Tokens never appear in URL query strings or unsafe `Location` headers.
- Cookies set `Secure`, `HttpOnly`, and `SameSite` per architecture and policy.
- Error responses omit stack traces, SQL parameters, and secret manager values.
- Caches do not store sensitive responses outside policy; consider `Cache-Control: no-store` on credential endpoints.

### Testing input reflection

Submit synthetic markers in password fields and unexpected fields, then inspect response bodies, headers/cookies, HTML validation messages, redirect URLs, browser consoles, and client-side error reporters.

An HTTP 400 response is not automatically safe if it echoes back the raw request body.

## 10. Testing exceptions, stack traces, and error reporting

Exceptions can retain local variables, request contexts, SQL parameters, or credential objects. Crash reporters may automatically attach:

- Request bodies and headers.
- Stack frame locals.
- Logger breadcrumbs.
- Database query parameters.
- Environment variables.
- User/session contexts.

Tests should force failure paths: password hasher throwing an exception, malformed verifiers or out-of-policy costs, DB driver timeouts/constraint violations, unreachable secret manager/KMS, failing session stores or notification providers, and parsers rejecting invalid Unicode/encodings.

Confirm users receive proper error codes while error reports include only exception class, error category, request ID, and redacted metadata.

**Never enable production debug mode to investigate secret exposure.** Debug modes and local-variable capture belong strictly in isolated environments with synthetic data.

## 11. Testing APM, tracing, and OpenTelemetry

APM agents can automatically capture HTTP headers/bodies, SQL statements, bind parameters, exceptions, and span attributes. This is an easy-to-miss leak source because application code never invokes a logger directly.

Verify:

- `Authorization`, `Cookie`, `Set-Cookie`, and reset-token headers are stripped.
- Request bodies for login, change, and reset routes are not captured.
- SQL bind parameters holding passwords/verifiers are not exported.
- Exception attributes exclude sensitive local variables.
- Span names omit emails, usernames, and tokens.
- Baggage never propagates credentials across services.
- Sampling does not generate unexpected debug copies.
- Collectors/exporters do not enable payload capture by default.

### Safe traces remain useful

You can record `operation=password.verify`, `scheme_family=argon2id`, `outcome=success|mismatch|error`, `duration_ms`, and random request/trace IDs.

You never need to log passwords or full verifiers to measure KDF latency. For costs, use aggregate buckets/metadata only when genuinely needed.

## 12. Testing metrics and label cardinality

Metric labels are often retained longer and viewed more broadly than investigative events. Never place passwords, password hashes, salts, peppers, tokens, emails, usernames, account IDs, full IPs, device fingerprints, session IDs, or free-form exception/request text into labels.

Prefer bounded-cardinality labels:

~~~text
auth_operation = login | password_change | password_reset
outcome = success | failure | rate_limited | dependency_error
scheme_family = argon2id | bcrypt | scrypt | pbkdf2
error_class = malformed | unavailable | resource_limit
~~~

Test metrics exporters to confirm markers do not appear in labels, exemplars, help strings, or serialized expositions. Check newly added metric names and labels as well.

## 13. Testing database query logs and audit trails

Databases may log query statements, bind parameters, slow queries, or audit records. For password hashing, verify:

- Drivers/ORMs do not log bind parameter values containing passwords or verifiers.
- SQL exceptions do not embed bind parameters in application logs.
- Audit logs record only actor, operation, outcome, and necessary references.
- Database general/statement logs do not capture sensitive bind values outside policy.
- Admin consoles and query histories do not store request secrets.
- Migration and debug scripts do not print verifiers to terminal outputs.

**Password verifiers require protection even though salts are not secret.** Any dump or log containing full verifiers allows attackers to guess passwords offline.

### Inspecting stored DB records

Read records with an authorized test principal to verify verifiers match expected formats, no plaintext password column exists, peppers are absent from the record, reset/session tokens are stored as appropriate digests/references, and sensitive fields are not copied into audit/debug tables.

Never run canary tests against production databases; use dedicated database fixtures.

## 14. Backups, snapshots, replicas, and exports

| Sink | What to test |
| --- | --- |
| **Database backups** | Read permissions, encryption, retention, and exports |
| **Volume snapshots** | IAM policies, sharing/copying, and key access |
| **Read replicas** | Access permissions and replicated verifier columns |
| **CSV/SQL exports** | Whether sensitive columns are exported and where files reside |
| **Data warehouses** | Whether CDC/ETL pipelines filter verifiers, tokens, and reset data |
| **Support bundles** | Whether DB dumps, logs, or configs containing secrets are bundled |
| **Dev/staging restores** | Whether production credentials are copied into lower-security environments |

Secret exposure tests must examine **data replication paths**, not only the primary database. Revoking `SELECT` on primary does not erase exports created earlier.

## 15. Testing queues, event buses, and outboxes

Password change/reset events often flow through queues to dispatch notifications, revoke sessions, or update analytics.

Test payloads:

- Contain only event ID, account reference, actor, outcome, and necessary timestamps.
- Omit current and new passwords.
- Omit full verifiers and salts.
- Omit raw reset tokens, session tokens, and MFA secrets.
- Never serialize full credential objects.
- Retry and dead-letter queues do not expose payloads.
- Queue dashboards, consumer logs, and replay tools enforce scoped permissions.

Outboxes may live inside the same DB transaction as credential updates. Treat outbox schemas and payloads as sensitive sinks. Never argue that "internal" or "short-lived for a few minutes" makes storing passwords safe.

If consumers need to send reset links, review message designs and token lifecycles separately; avoid pushing bearer tokens into long-lived event streams or dead-letter queues.

## 16. Testing caches, session stores, and browser storage

Additional sinks include Redis/distributed caches, browser `localStorage`/`sessionStorage`, IndexedDB/service worker caches, cookies/browser autofill, mobile secure storage, client-side analytics, and session replay.

Tests verify:

- Passwords are never cached after requests.
- Full verifiers are never sent to browsers.
- Session tokens are stored per secure architecture and omitted from client logs.
- Password-change responses are not publicly cached.
- Service workers do not cache credential endpoints.
- Session replay and analytics never capture password forms.
- Cache keys never contain raw emails, passwords, or tokens.
- Password changes invalidate sessions and caches per policy.

Do not assume `HttpOnly` protects everything: it blocks JavaScript from reading cookies, yet does not stop passwords from being captured by analytics or request loggers.

## 17. Testing crash dumps, profilers, and memory diagnostics

Plaintext passwords must reside in memory briefly for KDF hashing/verification. Log redaction alone cannot control memory exposure risks.

Check configurations:

- Are core dumps and crash dumps restricted and protected?
- Can heap dumps capture request objects or password strings?
- Do profilers/APMs capture local variables or request payloads?
- Are diagnostic bundles auto-uploaded to vendors?
- Are dump retention and download permissions restricted?
- Do processes dump environment variables containing secrets into diagnostics?

When testing dumps, use **isolated environments and synthetic canaries**—never dump production processes handling real passwords. Verify dumps are encrypted, tightly ACL'd, and deleted per retention.

### Memory hygiene

Managed runtimes often copy strings and cannot guarantee immediate erasure from RAM. Never promise that a single zeroize call clears all copies. Minimize secret lifetimes, avoid storing secrets in long-lived objects/sessions, and restrict dumps and debug captures.

## 18. Testing CI, test reports, and artifacts

CI becomes a secret concentration point if failing tests print objects with passwords/verifiers, snapshots save request bodies, build logs dump environment variables, artifacts bundle database dumps or `.env` files, source maps embed sensitive endpoints/configs, or test reports upload raw logs/traces.

Test:

1. Run tests with synthetic canaries.
2. Deliberately trigger validation failures and exceptions.
3. Collect stdout/stderr, test reports, snapshots, artifacts, and build logs.
4. Scan every output for markers.
5. Verify no secrets enter artifacts or uploads.
6. Verify artifact retention and access controls.

Never use production passwords or live-privileged tokens in CI. When CI needs integration credentials, use dedicated test identities with least privilege, short TTLs, and secure CI secret injection.

## 19. Secret managers, environment variables, and configuration

Peppers, DB passwords, HMAC keys, and signing keys must stay out of source code. Even so, fetching from a secret manager does not automatically prevent exposure.

Test that:

- Secrets are never committed to Git or sample configs.
- Secrets are never baked into Docker images, frontend bundles, or source maps.
- Environment variables are never printed at startup or during debugging.
- Secret manager responses and KMS plaintext outputs are never logged.
- Secrets are never passed via observable command-line arguments.
- Secret manager access uses scoped identities, auditing, and rotation.
- Workloads can read only the specific secrets they require.
- CI secrets are withheld from untrusted forks and pull requests.
- Secret provider outages never fall back to weak default values.

**Peppers must remain separate from database verifiers.** Tests must confirm peppers never appear in database dumps, logs, metrics, queues, or artifacts.

## 20. Testing frontends, analytics, and source maps

Password fields can be captured by form analytics, session replay, error monitoring, browser console/debug logs, third-party scripts, source maps, or client-side state snapshots.

Verify:

- Password inputs use `type=password`, while recognizing this alone is insufficient.
- Analytics SDKs do not capture field values or DOM snapshots of password forms.
- Session replay masks sensitive inputs and is verified using canaries.
- Passwords are never saved into Redux/devtools state, `localStorage`, or URLs.
- Frontend error reporters do not attach form state.
- Source maps contain no compile-time secrets or private configurations.
- Passwords do not appear in browser console/network debug exports.
- Third-party scripts on login pages are inventoried and change-controlled.

## 21. Building a secret exposure test harness

A harness can:

1. Generate distinct markers for passwords, verifiers, reset tokens, and session tokens.
2. Submit requests to the test application.
3. Trigger success, validation failures, exceptions, and timeouts.
4. Collect outputs from integrated sinks in the test environment.
5. Scan for exact markers and expected encodings/serializations.
6. Fail the build if any marker appears in a forbidden sink.
7. Emit reports listing only sink, event ID, and marker category—never secret contents.

### Avoid scanners that check only raw strings

Secrets can be URL-encoded, JSON-escaped, base64-encoded, or split across fields. Tests can check known encodings in synthetic fixtures. Avoid arbitrarily decoding all production data or saving sensitive copies inside reports.

Canary tests do not replace source reviews, static analysis, permission audits, or vendor configuration checks.

## 22. Testing negative paths and redaction regressions

Every secret field must be tested across both normal and error flows:

| Flow | Trigger | Sinks to scan |
| --- | --- | --- |
| Login success | Synthetic valid password | Logs, traces, responses, metrics |
| Login failure | Synthetic wrong password | Logs, exceptions, rate-limit events |
| Password change | Synthetic current/new passwords | Logs, audits, outboxes, responses |
| Password reset | Synthetic reset token | Queues, test email, logs, traces |
| KDF error | Hasher throws exception | Error reporters, stack traces, logs |
| DB error | Driver throws exception with parameters | SQL logs, APM, app logs |
| MFA failure | Synthetic OTP | Events, traces, responses |
| Session issuance error | Session store timeout | Logs, queues, error reporters |
| Rate limit | Pre-KDF rejected request | Metrics, responses, logs |
| Malformed input | Unicode/control/oversized input | Logs, parser exceptions, responses |

Tests covering only login success miss many leaks triggered by exceptions and retries.

## 23. Property-based and fuzz testing

Fuzzing uncovers unexpected serialization and error-handling paths. Use synthetic inputs to generate:

- Unexpected field names: `passwd`, `credentialValue`, nested `auth`.
- Unicode combining marks and invalid encodings.
- Long strings, null bytes, and control characters.
- Deeply nested JSON objects and arrays.
- Multi-value headers and duplicate cookies.
- Exception messages containing markers.
- Synthetic SQL error/parameter metadata.

Properties to preserve:

- Secret markers never appear in forbidden sink outputs.
- Safe events preserve schema and correlation metadata.
- Rejecting malformed inputs never crashes or logs full payloads.
- Redaction handles nested objects per allowlists.
- Truncation never causes markers to evade scanners.

Bound CPU/memory during fuzzing and never route fuzz traffic to production telemetry. If redaction runs in one logger path, fuzz fallback and error paths separately.

## 24. Static scanning and repository secret detection

Static scanning detects literal API keys/tokens in source, private keys or credentials in configs, secrets committed to test fixtures, `logger.debug(request)` calls, HTTP/APM body/header captures, Dockerfiles/build scripts printing env vars, and test snapshots containing credentials.

Static scanners have both false positives and false negatives:

- Fake secrets in documentation may trigger alerts.
- Secrets assembled at runtime may go undetected.
- Secrets in external CI settings or vendor configs sit outside the repo.
- Safe variable names do not prove values are non-sensitive.

Combine **secret scanning, code review, dynamic canary tests, and runtime configuration audits**. When a scanner uncovers an apparently real secret, follow revoke/rotate procedures; never paste the secret into issues or chat to verify it.

## 25. Testing read permissions and retention per sink

Do not check only whether secrets appear. Verify who can read each sink and how long data is kept:

| Sink | Access roles to review | Controls |
| --- | --- | --- |
| Application logs | Developers, SRE, support, vendors | RBAC, redaction, auditing, retention |
| APM / traces | Engineering, vendor support | Header/body filtering, access scoping |
| Metrics | Broad operations teams | Label allowlists, zero sensitive identifiers |
| Queues / dead-letter | Producers, consumers, operators | Topic ACLs, TTLs, payload minimization |
| Databases / backups | DBAs, cloud operators | DB grants, IAM, encryption, restore policies |
| CI artifacts | Developers, CI admins, fork jobs | Secret isolation, artifact access/expiry |
| Crash dumps | SRE, security, vendors | Encryption, approvals, short retention |
| Browser analytics | Product, marketing, vendors | Field masking, script reviews, consent/purpose |

If a sink must legitimately retain sensitive data for an approved purpose, document **justification, owner, access groups, encryption, retention, and auditing**. Never call a sink safe merely because it sits on an internal network.

## 26. Python example: verifying log capture excludes canaries

Example using `pytest` and `caplog`. Markers are strictly synthetic test data:

~~~python
import logging


def test_password_change_log_does_not_expose_password(caplog):
    canary = "TEST_ONLY_SECRET_7f3a91"
    account_ref = "hmac:v2:test-account"

    logger = logging.getLogger("identity.password")

    with caplog.at_level(logging.INFO, logger="identity.password"):
        # Hypothetical app function logging only allowlisted event fields.
        log_password_change_completed(
            logger=logger,
            account_ref=account_ref,
            outcome="success",
            # canary flows only into the password-processing path,
            # never passed into the logger.
            password_for_test=canary,
        )

    captured = caplog.text
    assert canary not in captured
    assert account_ref in captured
    assert "password_changed" in captured
~~~

`log_password_change_completed` is a hypothetical interface; it should accept safe event fields and never serialize password parameters. If your real API does not accept passwords, drive the service layer with canaries and inspect log captures.

### Scanning multiple sinks

~~~python
def assert_canaries_absent(canaries, sink_outputs):
    leaks = []
    for sink_name, output in sink_outputs.items():
        for marker_name, marker_value in canaries.items():
            if marker_value in output:
                leaks.append((sink_name, marker_name))
    assert not leaks, f"Secret canary found in forbidden sinks: {leaks}"


def test_auth_flow_has_no_secret_in_observability(
    login_flow_with_synthetic_canaries,
    captured_test_sinks,
):
    canaries = login_flow_with_synthetic_canaries()
    outputs = captured_test_sinks()
    assert_canaries_absent(canaries, outputs)
~~~

In production test harnesses, report only **the sink and marker category**. Never print marker values or raw outputs into CI logs.

## 27. Testing KDF errors and secret exposure together

An exception inside password hashing can leak passwords via stack traces or local variables. Force errors including:

- Password verifier parser rejecting malformed formats.
- KDF backend unavailable.
- Out-of-allowlist costs.
- Memory/resource limits exceeded.
- Pepper/KMS lookup failures.
- Database update conflicts or timeouts.

Assertions:

1. Never grant sessions when verification/hashing fails to complete.
2. Never store plaintext passwords or incomplete verifiers.
3. Error responses omit stack traces and secrets.
4. App logs, traces, and APM omit canaries.
5. Internal events distinguish credential integrity errors, KDF unavailability, and dependency errors.
6. Retries do not trigger duplicate side effects or write secrets to dead-letter queues.

Never collapse every exception into `invalid_credentials` inside internal telemetry. Public responses can stay generic to prevent account enumeration, while internal logs retain accurate error categories.

## 28. Responding when a secret is exposed

If a canary or real secret appears in a sink:

1. **Identify the data type:** plaintext password, verifier, pepper, reset token, session token, or infrastructure key?
2. **Scope sinks and time windows:** log indices, trace stores, queues, backups, artifacts, vendors, and exports.
3. **Restrict access:** isolate sinks, revoke share links, tighten permissions, and preserve required evidence.
4. **Assess usability:** is the token still valid, is the key active, can the verifier be guessed offline?
5. **Rotate/revoke appropriately:** reset passwords if plaintext leaked; revoke reset/session tokens; rotate peppers/keys per plan; never just delete logs.
6. **Handle copies:** retention, replicas, backups, dead-letter queues, archives, and vendor copies.
7. **Notify/assess obligations:** per incident policy and applicable regulations.
8. **Fix the source:** logger, middleware, instrumentation, schema, or access controls causing the leak.
9. **Add regression tests:** reproduce with synthetic canaries and verify all relevant sinks.

### Actions by exposed secret type

| Exposed data | Reference action |
| --- | --- |
| Plaintext password | Reset password, assess reuse and session compromise |
| Password verifier | Assess offline guessing risk, KDF strength, and force password change by risk |
| Pepper | Rotate via key-versioning workflow; evaluate pepper-dependent verifiers |
| Reset token | Revoke token/challenge; check whether it was already redeemed |
| Session/refresh token | Revoke session/token family and investigate access |
| MFA seed/recovery code | Re-enroll/revoke factor; issue fresh recovery codes |
| DB credential | Rotate identity/credential; audit grants and access logs |
| HMAC/signing key | Rotate key, identify affected tokens/signatures, and migrate |

**Deleting a log line is not sufficient incident containment** if data was already indexed, replicated, exported, or downloaded.

## 29. Secret exposure testing checklist

- [ ] Inventoried data flows and sinks for login, change, reset, MFA, KDF, and sessions.
- [ ] Classified plaintext passwords, verifiers, salts, peppers, reset/session tokens, MFA secrets, and DB credentials.
- [ ] Enforced allowlist schemas for logs/events; never serialize request or credential objects.
- [ ] Redacted at the source before data leaves the process.
- [ ] Used distinct synthetic canary markers for passwords, verifiers, tokens, and keys in tests.
- [ ] Tested success, failure, validation, timeout, exception, retry, and rate-limit paths.
- [ ] Scanned application logs, HTTP responses/headers/cookies, traces, APM, metrics, and error reporting.
- [ ] Checked SQL query logs, bind parameters, audit tables, and DB exports.
- [ ] Checked queues, outboxes, retries/dead-letters, and event replays.
- [ ] Checked caches, session stores, browser storage, analytics, and session replay.
- [ ] Checked backups, snapshots, replicas, warehouses, support bundles, and file exports.
- [ ] Checked crash dumps, heap dumps, profilers, and diagnostic bundles.
- [ ] Checked CI stdout/stderr, test reports, snapshots, artifacts, source maps, and build logs.
- [ ] Checked environment variables, secret managers, Docker images, and command-line arguments.
- [ ] Never logged full password verifiers simply because salts are non-secret.
- [ ] Managed peppers and key material outside the DB with scoping, rotation, and auditing.
- [ ] Excluded account identifiers, passwords, tokens, and unnecessary IPs from metric labels.
- [ ] Audited read permissions, retention, encryption, and exports for every sink.
- [ ] Scanned for exact markers and known encodings/serializations without printing raw leaks in reports.
- [ ] Tested redaction across nested objects, exceptions, fallback loggers, and auto-instrumentation.
- [ ] Tested KDF/DB/KMS/session dependency failures and fail-closed behavior.
- [ ] Maintained incident playbooks for password, verifier, token, pepper, and infrastructure key exposures.
- [ ] Executed regression tests in CI with synthetic fixtures and tightly restricted artifact access/retention.

## 30. Self-check questions

1. **How does secret exposure differ from password cracking?** Exposure leaks secrets to unauthorized sinks or actors; cracking attempts to recover passwords from verifiers.
2. **Why must full PHC strings be protected even though salts are not secret?** They contain the verifier, which attackers can use for offline password guessing.
3. **Should plaintext passwords ever be logged to debug the KDF?** No; use synthetic canaries and operation metadata instead.
4. **What advantage does allowlist logging have over denylists?** Only explicitly approved fields are recorded; new fields do not leak through automatically.
5. **Why inspect exceptions and stack traces?** They can retain request objects, local variables, and SQL parameters.
6. **Can APM leak secrets even if the app logger redacts them?** Yes; auto-instrumentation can capture headers, bodies, and bind parameters independently.
7. **Should metric labels contain emails or account IDs?** Not by default; both cardinality and privacy risks rise sharply.
8. **What are synthetic canaries used for?** Detecting whether fake values appear in forbidden sinks without risking real credentials.
9. **Why is scanning only application logs insufficient?** Secrets can travel through traces, queues, caches, backups, CI artifacts, or vendors.
10. **Where should peppers live?** Outside the database verifiers, in a secret manager/KMS with proper access controls and rotation.
11. **Is deleting logs enough after a token leaks?** No; revoke the token and address all copies.
12. **Must failed password-change flows also be tested?** Yes; exception and error branches are common places where request bodies get logged.
13. **Can an HMAC pseudonym be treated as completely anonymous?** Not absolutely; anyone holding the key or mapping can link it back to the account.
14. **When are crash dumps used in testing?** Strictly in isolated environments with synthetic data and controlled permissions/retention.
15. **If verifiers leak, must every password always be rotated?** Decisions depend on KDF strength, scope, risk, and policy; verifiers still carry offline guessing risk.
16. **If plaintext passwords leak, is raising the work factor enough?** No; reset passwords and address session/reuse risks.
17. **Why should test markers never enter production telemetry?** Test markers pollute data, trigger false alerts, and create out-of-scope copies.
18. **What must strong secret exposure test results demonstrate?** Markers are absent from every inventoried forbidden sink, safe operational events remain useful, and sink permissions/retention are controlled.

**Key takeaway:** Secret exposure testing must track **plaintext passwords, password verifiers, peppers, tokens, and MFA secrets** across the entire data flow. Use **allowlist events, source-level redaction, and synthetic canaries** to test logs, responses, traces/APM, metrics, DBs, queues, caches, backups, crash dumps, browsers, and CI artifacts. Test both success and exception/retry paths along with each sink's permissions and retention. If real secrets leak, **revoke/rotate credentials and address copies** rather than merely deleting logs. Strong KDFs protect verifiers against guessing; secret exposure controls protect secrets from being copied mid-processing.
