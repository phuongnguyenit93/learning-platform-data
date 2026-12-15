# Credentials in logs

## 1. Why are credentials in logs a severe risk?

Logs help operate and defend systems: troubleshooting login failures, detecting credential stuffing, tracking token refreshes, investigating incidents, and proving administrative actions. Yet logs are routinely replicated across many components: application loggers, agents, queues, collectors, search indexes, SIEMs, data warehouses, backups, and external vendors. If a password, OTP, recovery code, session cookie, access token, or private key slips into a single event, the credential can linger in many places far longer than its own validity window.

**Credentials in logs** refers to any case where data capable of authenticating, authorizing, recovering accounts, or hijacking sessions appears in logs, traces, metric labels, crash reports, analytics events, audit payloads, or support tooling. The risk extends beyond logging raw passwords. A URL carrying a reset token, an `Authorization` header, a TOTP QR code, a WebAuthn challenge response, a session cookie, or an exception embedding a request object can all expose credentials.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this topic connects passwords, MFA, passkeys, certificates, tokens, sessions, account recovery, privacy, and incident response. Good design stops secrets from entering telemetry at the source, records only attributes needed for observability and investigation, protects all collected copies, and establishes procedures when leaks occur.

After this lesson, learners can:

- Identify credentials and authorization-bearing data in logs.
- Distinguish credential secrets, identifiers, metadata, and correlation references.
- Design allowlist-based structured logging.
- Redact headers, URLs, request bodies, exceptions, and trace attributes.
- Avoid logging passwords, OTPs, tokens, cookies, recovery codes, and private keys.
- Generate correlation references without creating new bearer credentials.
- Protect log pipelines, crash reporting, analytics, and support tooling.
- Configure access control, retention, deletion, and auditing for logs.
- Handle incidents when credentials enter logs or external vendors.
- Write tests verifying secrets do not appear in any telemetry output.

## 2. Which credentials must never be logged?

A safe principle is to treat any value usable directly or indirectly to authenticate, sign, decrypt, or recover an account as a secret. Regardless of whether a credential is short-lived or single-use, while valid it remains exploitable.

| Credential or data | Why it is sensitive | Handling in logs |
| --- | --- | --- |
| Password and password confirmation | Allows direct login; users frequently reuse passwords | Never log; redact bodies immediately at ingress |
| OTP, TOTP code | Can complete MFA within the validity window | Never log value; log only factor type and outcome |
| TOTP seed/provisioning URI | Enables generating future TOTP codes | Never log, never capture enrollment QR codes |
| Recovery/backup codes | Can recover accounts or bypass MFA | Never log; log only events and code references if needed |
| Session cookie/session ID | Often acts as a bearer credential | Never log raw values; use non-replayable references |
| Access token | Grants API access per scope/audience | Never log tokens; log issuer/client/audience and appropriate token references |
| Refresh token | Can mint new access tokens or sustain sessions | Never log; treat as a high-value credential |
| ID token | May contain identity claims and be misused out of context | Never log raw tokens; log only minimal verified claims if required |
| Client secret/API key | Authenticates clients or integrations | Never log; use key IDs/references |
| Private key/HMAC secret | Can produce valid signatures or MACs | Never log in any form |
| Certificate keystore export/password | Unlocks private keys or keystores | Never log |
| Reset/activation/magic link token | Can take over accounts or activate credentials | Never log full URLs or tokens |
| OAuth authorization code/state/verifier | Can complete or hijack flows if exposed | Never log values; log transaction references |
| WebAuthn assertion/response | May hold authentication data and signatures | Never log raw payloads by default; log only required outcomes/metadata |
| Biometric templates/images | Sensitive data that cannot be rotated | Never collect or log; managed locally by OS |
| Signed requests or webhook secrets | Can forge trusted requests | Never log keys or full signature payloads unnecessarily |

### 2.1. Secrets vs. identifiers

Emails, usernames, account IDs, or client IDs are typically not credentials usable directly to log in, yet they can still be personal data or sensitive information. Do not log them freely merely because they are not secrets.

Distinguish among:
- **Secret:** if exposed, can be used to authenticate, authorize, decrypt, or recover.
- **Identifier:** helps locate or link an account, user, device, or integration.
- **Metadata:** describes credential type, issuer, expiry, factor type, or outcome.
- **Correlation reference:** a pseudonymous value linking events without allowing credential replay.
- **Public cryptographic material:** public keys/certificates may not be secret, yet their mapping to users or devices still needs protection.

### 2.2. Short-lived credentials are still secrets

30-second OTPs, single-use authorization codes, or short-lived reset tokens can still be exploited inside their active window. Logs are often accessed immediately after events and retained far longer. Never log a credential citing "it expires soon."

### 2.3. Hashing does not automatically make data safe

Password verifier hashes remain high-value security data because they enable offline guessing. Email hashes can be dictionary-matched against common lists. Unkeyed session ID hashes create stable correlation and carry risks under low entropy.

If correlation is needed, choose an appropriate mechanism such as HMAC with a dedicated key, key versioning, and access control. This still qualifies as pseudonymous data if the organization can link it back.

## 3. Design principle: prevent at the source

Redacting inside dashboards or search UIs is insufficient. Secrets may already have traversed log collectors, message queues, vendors, or backups before an operator views them.

A safe pipeline should follow these principles:

1. **Allowlist fields:** emit only pre-approved fields.
2. **Redact at source:** strip secrets before serializing or emitting events from the process.
3. **Structured logging:** use schema-typed fields rather than stringifying raw requests/exceptions.
4. **No raw request/response dumps:** never log full bodies, headers, cookies, or environments.
5. **Safe correlation:** use request IDs and pseudonymous references, never credentials as IDs.
6. **Pipeline controls:** restrict read permissions, exports, retention, and vendor access.
7. **Regression tests:** verify secrets never slip into logs, traces, metrics, crash reports, and telemetry.

### 3.1. Allowlists outperform denylists

Denylists often start by filtering a few field names like `password` or `token`. They easily miss variants such as `passwd`, `secretValue`, `otpCode`, `refresh`, `authorization`, `cookie`, `credential`, `resetKey`, or nested object fields.

An allowlist specifies the exact permitted fields, such as `event_type`, `timestamp`, `result`, `reason_code`, `client_type`, and `correlation_id`. New fields do not appear in logs automatically until reviewed.

### 3.2. Never serialize arbitrary objects

Common anti-patterns:
- Logging the entire request object.
- Logging the entire response object.
- Calling `toString()` on authentication contexts.
- Logging exceptions embedding URLs or headers.
- Logging all environment variables.
- Logging all HTTP headers for debugging.
- Logging ORM objects containing password hashes or recovery metadata.

Construct dedicated log events with explicit fields. Never let loggers reflect over entire objects or invoke getters with side effects.

## 4. Identifying where credentials can leak into logs

Credentials can appear at many layers beyond login handlers.

| Origin point | Leak example | Control |
| --- | --- | --- |
| Reverse proxy/load balancer | `Authorization`, `Cookie`, query strings | Edge header/query redaction |
| API gateway | Request dumps, token validation errors | Field allowlists, never log raw tokens |
| Application middleware | Body logging, debug filters | Bypass/redact authentication routes |
| Authentication service | Password/OTP inside exceptions | Never pass secrets into messages |
| Database driver | Query parameter logging | Disable bind parameter logging for secrets |
| HTTP client | URLs with reset tokens, request headers | Safe URL and header filters |
| Distributed tracing | Span attributes carrying tokens or emails | Attribute allowlists and processor redaction |
| Metrics | Labels carrying user IDs, emails, or session IDs | Bounded-cardinality labels |
| Crash reporting | Memory/context/request snapshots | Mask fields and disable capture on sensitive screens |
| Analytics/session replay | Inputs, DOM, screenshots | Disable or mask authentication flows |
| CI/CD | Secrets in command output | Secret masking and avoid echoing |
| Support tooling | Tickets holding reset links or OTPs | Never request secrets; redact attachments |
| Browser console | Tokens or form data in debug logs | Never `console.log` credentials |
| Mobile diagnostics | Keychain/Keystore values or request dumps | Safe diagnostic schemas |

### 4.1. Request bodies

Never enable body logging on endpoints for:
- Login/password verification.
- Password resets/changes.
- MFA enrollment/verification.
- Recovery codes.
- Passkey registration/authentication.
- OAuth token endpoints.
- Client credential exchanges.
- API key creation/rotation.
- Certificate enrollment.

When debugging validation errors, log only field names or generic reason codes, never field values.

### 4.2. Headers

Headers commonly carrying credentials:
- `Authorization`.
- `Cookie`.
- `Set-Cookie`.
- `Proxy-Authorization`.
- `X-API-Key` or custom API key headers.
- Signatures or request authentication headers.
- Headers carrying CSRF tokens.
- Custom headers carrying assertions or sensitive identity contexts.

Redaction must be case-insensitive on header names and handle repeated headers. Scrubbing `Authorization` in the application logger alone is useless if an upstream proxy already logged the raw header.

### 4.3. URLs and query strings

Never place credentials in URLs. URLs are routinely logged in access logs, browser history, proxies, analytics, and `Referer` headers. Values to keep out of URLs:
- reset tokens.
- magic login tokens.
- authorization codes.
- API keys.
- session IDs.
- emails or phone numbers when unnecessary.
- query parameters containing assertions.

If a legacy flow currently requires a token in a URL, use short-lived single-use tokens, minimize exposure, restrict `Referer`, avoid loading third-party resources on landing pages, and redact query strings at every hop. Prefer redesigning so tokens travel in `POST`/bodies or safer protocol mechanisms.

### 4.4. Exceptions and stack traces

Exception messages can capture URLs, SQL bind parameters, request headers, or object state. Never concatenate secrets into exception text. Record safe reason codes and correlation IDs; keep diagnostic details in memory or tightly controlled channels only if genuinely needed.

Stack traces are helpful, yet should not bundle raw requests, tokens, or full local variables. Crash dumps can hold in-memory data; enforce dedicated access, encryption, retention, and capture policies.

## 5. Structured logging for authentication

Structured logging records events as typed fields, enabling accurate queries and schema validation. For authentication, schemas must be fixed and tightly bounded.

A failed login event might log:

~~~json
{
  "event_type": "auth.login",
  "event_time": "2026-11-22T08:45:12Z",
  "result": "failure",
  "reason_code": "credential_rejected",
  "client_type": "web",
  "auth_method": "password",
  "principal_ref": "pseud:v2:8f31...",
  "correlation_id": "req-2d91...",
  "environment": "production"
}
~~~

This example contains no password, email, raw session ID, or token. Specific schemas must be reviewed by operations and privacy owners.

### 5.1. Fields to include

Depending on the event, consider:
- `event_type`.
- `event_time` UTC.
- `event_id`.
- `result`: success/failure/challenge/denied.
- `reason_code` from a defined enum.
- `auth_method` category.
- client/application reference.
- issuer reference.
- pseudonymized principal reference.
- tenant reference if truly required.
- `correlation_id`/`trace_id`.
- region/environment.
- policy version or authentication context category.

Not every event needs every field. Log the minimum sufficient for operations and investigation.

### 5.2. Fields to exclude

Exclude from schemas:
- passwords/password confirmations.
- OTP/TOTP/recovery codes.
- session cookies or bearer tokens.
- refresh tokens.
- private keys or secrets.
- raw WebAuthn responses by default.
- raw biometric results/templates.
- full reset URLs.
- full request bodies/headers.
- full IPs/device fingerprints without an explicit purpose.

Schema validators can reject events containing sensitive keys or non-allowlisted fields.

### 5.3. Reason codes instead of exception details

Instead of logging `"password abc... for user x failed because ..."`, emit reason codes like `credential_rejected`, `account_policy_denied`, `factor_timeout`, `token_expired`, or `session_revoked`. Required internal details can live in more tightly restricted audit systems, still free of secrets.

External and internal reason codes can differ. Clients only need safe feedback; security operators may need finer categories.

## 6. Redaction and masking

Redaction strips sensitive values before storage. Masking replaces part of a value with placeholder characters, which is not always sufficient.

Examples:
- Emails may appear masked in support UIs if needed for recognition.
- Tokens must be removed completely, not partially masked.
- Session IDs should not log prefixes/suffixes that might aid replay or unintended correlation.
- Passwords and OTPs must never be partially masked in logs; never emit them.

### 6.1. Redact before serialization

Safe pipeline flow:

~~~text
request arrives
    -> identify sensitive route and fields
    -> build allowlisted event
    -> redact approved sensitive metadata
    -> schema validation
    -> serialize event
    -> send to collector
~~~

Never serialize an entire object and then run regex replacements over the output string. Regexes miss encodings, nested JSON, multiline values, or newly added field names.

### 6.2. Schema-aware redaction

Redaction should understand data structures:
- Case-insensitive header names.
- Nested JSON fields.
- Form field names.
- URL query parameters.
- Multipart upload metadata.
- Exception attributes.
- Trace span attributes.
- Mobile crash breadcrumbs.

Unusual or unknown field names should be dropped by the allowlist. Never try to guess every possible secret field name.

### 6.3. Masking does not replace minimization

If an event does not need an email, do not emit `a***@example.test`. If it does not need a token, do not emit `eyJ...***`. Keeping minimal data reduces risk far better than partial masking.

## 7. Safe correlation

Incident investigation requires linking events across a request, session, or principal. Using raw credentials as correlation keys creates another leak path.

### 7.1. Request IDs and trace IDs

Generate random request IDs/trace IDs containing no user IDs, tokens, or session IDs. Propagate them across services under trust rules. Never let clients supply arbitrary values as identity proof; standard `traceparent` headers may be accepted after size/format validation without conferring trust or privilege.

### 7.2. Pseudonymous principal references

To correlate multiple events for a principal, compute a keyed HMAC over a stable internal identifier using a telemetry-dedicated key:

~~~text
principal_ref = HMAC(telemetry_key_version, internal_principal_id)
~~~

The telemetry key must differ from password peppers, token signing keys, or application secrets. Version it for rotation and restrict who can generate/resolve mappings. An HMAC reference remains pseudonymous data, not absolute anonymity.

### 7.3. Session references

Audit systems can create session references via an HMAC of the session identifier with a telemetry key. Never use raw session IDs, cookie values, or unkeyed hashes. References must never be accepted at any authentication endpoint.

Do not reuse identical references across unrelated systems if doing so enables unintended cross-service user tracking.

### 7.4. Token references

For JWTs, the `jti` claim or a token fingerprint can help investigations, subject to privacy and correlation review. Never log the full token to extract `jti`. When needed, parse the token post-validation and log only required claims/references per policy. Opaque tokens can use keyed internal digests without storing raw bearer values.

## 8. Password, MFA, and recovery logging

### 8.1. Passwords

Never log passwords even when:
- Login fails.
- Password policy validation fails.
- Password reset succeeds.
- A password is rejected against a breached-password list.
- New password and confirmation inputs mismatch.

Log only event type, outcome, reason code, and correlation reference. Password verifier hashes should also never appear in application logs or support exports.

### 8.2. OTP and TOTP

Never log submitted OTPs, TOTP seeds, provisioning URIs, or QR images. You may log:
- factor type.
- challenge issued/verified/expired.
- outcome category.
- aggregate attempt counts.
- challenge reference.
- throttling/lockout events.

Never log OTP codes even after expiration; logs may be read promptly or codes may collide across later windows.

### 8.3. Push MFA

Never log push approval secrets, tokenized deep links, or payloads carrying challenge secrets. Log challenge IDs, device references, sent/delivered/approved/denied/timeout states, and timestamps.

Keep push notification contents minimal. Never put transaction details, account recovery specifics, or personal data on lock-screen notifications unnecessarily.

### 8.4. Recovery codes and password resets

Treat recovery codes and reset tokens as credentials. Never log full links, request bodies, or email templates holding tokens. For email delivery, log only message IDs, policy-masked destination references, template IDs, and delivery status.

Upon password reset, events may log `password_reset.completed` and `session_revoke_count`, never old/new passwords or reset tokens.

## 9. Token, cookie, and certificate logging

### 9.1. Access and refresh tokens

Never log `Authorization` headers or raw tokens at any layer. On validation failure, record reason codes such as `expired`, `invalid_signature`, `wrong_audience`, or `revoked` without attaching the token.

Never place tokens in metric labels, trace baggage, URLs, or support tickets. Ensure reverse proxies and WAFs also redact them.

### 9.2. Session cookies

Never log `Cookie` or `Set-Cookie` headers. Session IDs can serve as bearer credentials. For auditing, log non-authenticatable session references and keep mappings inside restricted systems.

### 9.3. Certificates

Public certificates are shared in protocols, yet logs should remain minimal:
- issuer reference.
- certificate serial or fingerprint if needed for investigation.
- minimized subject/SAN.
- expiry and validation result.
- trust chain result.

Never log private keys, keystore passwords, PFX/P12 contents, or enrollment secrets. Certificate serials/fingerprints linked to devices/services remain identifiers.

### 9.4. Private key operations

When signing fails, log key reference, algorithm category, operation result, and error code. Never dump private key objects, keystore contents, or HSM responses containing sensitive material.

## 10. Traces, metrics, and crash reporting

Credentials can escape into telemetry beyond traditional text logs.

### 10.1. Distributed traces

Span attributes may capture:
- Full HTTP URLs.
- Request/response headers.
- Query strings.
- User IDs/emails.
- Authorization results.
- Error messages.
- Database statements and bind values.

Configure instrumentation to strip `Authorization`, `Cookie`, `Set-Cookie`, password fields, and sensitive query parameters. Record URL templates/route names instead of full URLs. Never place tokens or emails into span names.

### 10.2. Metric labels

Never use raw passwords, tokens, session IDs, emails, user IDs, or IPs as metric labels. These cause high cardinality and elevate privacy risks. Use bounded enums such as `auth_method`, `result`, `reason_class`, `client_type`, and `environment`.

Never emit dedicated metrics per principal or session. Investigate individual actors via access-controlled audit stores.

### 10.3. Crash reports and memory dumps

Crash reporters can capture:
- Breadcrumbs.
- Screenshots.
- Network requests.
- Local variables.
- Memory snapshots.
- Device metadata.
- Current URLs.

Disable or mask capture on login, MFA, recovery, and credential management screens. Never send memory dumps holding tokens/private keys to vendors without proper safeguards. Crash reports are telemetry governed by retention and access policies.

### 10.4. Browser consoles and mobile diagnostics

Never `console.log` form values, headers, or tokens. Keep secrets out of debug menus, clipboard histories, and diagnostic bundles. Production builds should disable verbose authentication debugging; if temporary debugging is needed, use synthetic credentials in test environments.

## 11. Log pipelines and third-party providers

Events traverse many systems. Every hop is a trust boundary:

~~~mermaid
flowchart LR
    A[Application / Gateway] --> B[Source redaction + schema]
    B --> C[Agent / Collector]
    C --> D[Queue]
    D --> E[Log store / SIEM]
    E --> F[Dashboard / Alert]
    E --> G[Archive / Backup]
    E --> H[Approved vendor]
~~~

### 11.1. Multi-layer redaction

Source redaction is mandatory. Add filters at proxies, collectors, and storage as defense-in-depth, never relying solely on downstream filters.

If proxy access logs already wrote query strings before application redaction ran, secrets already leaked. Inspect the entire path from edge to archive.

### 11.2. Vendors and data processing

Before sending logs externally, evaluate:
- Which fields the vendor receives.
- Data location and transfers.
- Subprocessors.
- Retention/deletion guarantees.
- Access controls and support access.
- Encryption in transit/at rest.
- Incident notification commitments.
- Export/API access.
- Model training or secondary data uses if offered by the service.

Never ship raw authentication events to analytics vendors just for convenient dashboards. Send minimized events under proper data processing agreements.

### 11.3. Queues and dead-letter queues

Message queues and dead-letter queues can retain failed events longer than log stores. Validate payloads before enqueuing, restrict queue read permissions, and review retry policies, retention, and purging. Never assume unconsumed messages cannot be read.

### 11.4. Backups and exports

Log exports, CSV downloads, archives, and backups are all copies of data. Apply matching permissions, encryption, retention, and deletion rules. Never permit operators to download raw authentication logs onto personal laptops for troubleshooting.

## 12. Access control, integrity, and retention

Security logs can still hold identifiers, IPs, device metadata, and sensitive event details even after stripping secrets. Enforce least privilege.

### 12.1. Role-based access

Example access separation:
- Developers view dev/test logs with aggregated production data.
- On-call views minimized production events.
- Security analysts access detailed audits scoped to cases.
- Support views account status and high-level reasons.
- Privacy/legal handles data requests via workflows.
- Platform admins manage pipelines without default secret access.

Separate permissions for viewing logs, exporting, editing retention, administering collectors, and deleting archives. Never allow one role to alter authentication policies and delete audit evidence unchecked.

### 12.2. Auditing log access

Record who queried, exported, or altered log configurations. Log-access audits themselves must not contain sensitive query literals or raw tokens. Require approvals or reason codes for bulk exports.

### 12.3. Retention

Set retention by purpose:
- Operational metrics can be retained longer in aggregated form.
- Detailed authentication events match security investigation windows.
- High-risk incident evidence may enter legal hold.
- Raw network/device signals require shorter retention if unneeded long-term.
- Accidentally logged secrets require emergency purging per incident plans.

Never retain raw login logs indefinitely. Assign owners and automate deletion across primary stores, replicas, indexes, archives, queues, vendors, and backups where feasible.

### 12.4. Tamper resistance

Critical audit evidence needs protection from unauthorized alteration/deletion:
- Write-once or append-only permissions.
- Storage retention locks/WORM where appropriate.
- Integrity checksums or batch signing chains per threat model.
- Time synchronization.
- Separated audit store administrative privileges.
- Alerts on log gaps or disabled pipelines.

Never treat hash chains as substitutes for access control and backups. Integrity mechanisms require key management and independent verification.

## 13. Incident response when credentials enter logs

Discovering a credential in logs is a security incident. Deleting a log line in a dashboard neither revokes the credential nor removes downstream copies.

Procedure:
1. Identify credential type, account/client, issuer, audience, and permission scope.
2. Determine when the credential was logged and where logs were stored/shared.
3. Locate all copies: app logs, proxies, collectors, queues, SIEMs, traces, crash reports, exports, archives, backups, and vendors.
4. Assess whether the credential remains valid and whether unauthorized access occurred.
5. Revoke/rotate credentials or sessions according to risk.
6. For passwords, require password resets and handle related sessions/tokens per policy.
7. For refresh tokens, revoke token families; for API keys/certificates, disable or rotate keys.
8. Restrict access to affected logs and exports.
9. Purge or quarantine copies per incident/legal policy; document locations that cannot be deleted immediately.
10. Review access audits, downloads, and query histories.
11. Fix the root source and pipeline redaction.
12. Add regression tests using synthetic secrets.
13. Notify stakeholders/users per incident policies and applicable obligations.

Never paste exposed credentials into tickets or chat for illustration. Share only credential types, protected references, and investigation timeframes/scopes.

### 13.1. Revoke first, purge according to risk

If a credential remains active and exploitable, prioritize fast revocation/rotation. Purging logs is critical, yet can take longer across backups or vendors. Accurately track lingering copies and guarantee the old credential holds no remaining validity.

### 13.2. Passwords leaked into logs

If a plaintext password appears:
- Treat the password as compromised.
- Force a reset per incident policy.
- Revoke associated sessions and refresh tokens.
- Assess password-reuse risks if legally/policy permitted.
- Delete or quarantine log copies.
- Exclude the password from incident reports.
- Verify the log pipeline does not record subsequent reset attempts.

### 13.3. Tokens or private keys leaked into logs

For access/refresh tokens, evaluate audience, scope, expiry, and revocation strategies. For private keys/HMAC secrets, rotate keys and update all consumers. If immediate rotation is impossible, restrict trust, revoke certificates/grants, and execute an emergency migration plan.

## 14. Threat model and common pitfalls

| Threat/mistake | How it happens | Controls |
| --- | --- | --- |
| **Raw request logging** | Middleware dumps full bodies/headers | Event allowlists and disable body dumps |
| **Authorization header leak** | Proxies/apps log bearer tokens | Header redaction at every hop |
| **Cookie leak** | Access logs record `Cookie`/`Set-Cookie` | Strip headers and use session references |
| **URL token leak** | Reset/magic tokens placed in query strings | Keep secrets out of URLs; redact queries |
| **Exception leakage** | Exceptions embed requests/SQL/credentials | Reason codes and safe exceptions |
| **Trace leakage** | Auto-instrumentation records headers/queries | Span attribute allowlists |
| **Metric cardinality/privacy** | Labels use raw user/session/IP values | Enums and aggregates |
| **Crash dump leakage** | Memory snapshots capture tokens/keys | Capture controls, encryption, and retention |
| **Third-party SDK capture** | Session replay captures inputs or screenshots | Disable/mask auth screens and review vendors |
| **Queue/DLQ persistence** | Sensitive events linger in queues | Source validation, queue ACLs, and TTLs |
| **Support disclosure** | Tickets hold OTPs/reset links | Support workflows never request secrets |
| **Over-retention** | Logs kept indefinitely | Automated retention and deletion verification |
| **Insider misuse** | Operators freely export logs | Least privilege, approvals, and access audits |
| **False sense from masking** | Tokens only partially redacted | Strip bearer values completely |
| **Weak correlation hashes** | Unkeyed hashes of identifiers/sessions | Dedicated HMAC keys and versioning |
| **Incomplete incident purge** | Only primary logs deleted | Inventory all replicas/vendors/archives/backups |

## 15. Example: safe login events

A login system needs to track password logins and MFA without recording secrets.

A safe event might look like:

~~~json
{
  "event_type": "auth.login",
  "event_id": "evt-91f3",
  "event_time": "2026-11-22T09:00:00Z",
  "result": "challenge_required",
  "reason_code": "risk_policy_step_up",
  "auth_method": "password",
  "next_factor": "totp",
  "principal_ref": "pseud:v2:3a71...",
  "client_type": "web",
  "correlation_id": "req-8c10...",
  "region": "ap-southeast",
  "environment": "production"
}
~~~

When MFA finishes, a separate event records factor verification success and challenge reference. Never record OTPs, TOTP seeds, QR codes, passwords, or raw session cookies.

An audit event for session revocation records actor reference, target session reference, reason code, and outcome. Recording the raw session bearer value is never required to prove the action occurred.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Auth Service
    participant L as Safe Logger
    participant S as Log Pipeline
    C->>A: Login request + credential
    A->>A: Verify credential
    A->>L: Emit allowlisted event fields
    L->>L: Schema validation and redaction
    L->>S: Safe structured event
    A-->>C: Generic response / MFA challenge
    Note over L,S: Password, OTP, cookie and token are never emitted
~~~

## 16. Testing for credential leakage

Tests must cover the entire telemetry pipeline, not just unit tests on a logger function.

| Test case | Expected outcome |
| --- | --- |
| Password login success/failure | Password never appears in logs/traces |
| Password reset/change | Old/new passwords and reset tokens never appear |
| OTP/TOTP verification | Codes and seeds never appear |
| MFA enrollment | QR/provisioning URIs never appear |
| Recovery code usage | Codes never appear |
| `Authorization` header | Bearer tokens stripped at proxy/app/trace layers |
| `Cookie`/`Set-Cookie` | Session cookies never appear |
| Refresh token rotation | Raw refresh tokens never appear |
| API key creation | Keys shown only via secure UX, never logged |
| Certificate/private key operations | Private keys/keystore secrets never appear |
| OAuth callback | Authorization codes, state/verifiers never logged |
| WebAuthn assertion | Raw assertions never logged outside policy |
| URL query | Reset/magic tokens stripped or endpoints avoid URL tokens |
| Exception paths | Exceptions exclude request bodies/headers |
| Database query logging | Sensitive bind parameters never appear |
| Trace instrumentation | Sensitive headers/queries/bodies stripped |
| Metric labels | Zero raw emails, user IDs, tokens, session IDs, or IPs |
| Crash reporting | Auth screens and memory snapshots masked/disabled |
| Session replay | Password/OTP/credential fields never captured |
| Queues/dead-letter queues | Payloads contain zero secrets |
| Vendor exports | Receive only minimized schemas |
| Support tickets | Contain no OTPs, reset links, or tokens |
| Synthetic canaries | Canary secrets appear in zero sinks |
| Redaction regressions | New fields are excluded unless allowlisted |
| Incident purge | Full inventory and confirmed handling of every copy |

### 16.1. Synthetic secret/canary testing

Use test-only placeholder strings, such as:

~~~text
TEST_PASSWORD_NEVER_LOG_7f3a
TEST_BEARER_TOKEN_NEVER_LOG_91bc
TEST_OTP_NEVER_LOG_246810
TEST_PRIVATE_KEY_NEVER_LOG_4d20
~~~

Send these values through test routes in an isolated environment. Then search across:
- stdout/stderr.
- Application logs.
- Reverse proxy logs.
- Trace backends.
- Metrics exposition.
- Crash reports.
- Queues and dead-letter queues.
- Search indexes/SIEMs.
- Analytics events.
- Test artifacts.

The test passes only if zero canaries appear in unauthorized sinks. Never test redaction using real credentials.

### 16.2. Schema drift checks

Whenever fields are added to authentication events, CI should validate schemas and allowlists. Unknown fields must be rejected or ignored, never logged automatically. Inspect nested objects and exception attributes as well.

## 17. Review checklist

| Question | Sign of good design |
| --- | --- |
| Is the credential inventory complete? | Passwords, OTPs, tokens, cookies, keys, and reset codes are listed |
| Do logs enforce allowlists? | New fields are not logged automatically |
| Does redaction run at the source? | Secrets stripped prior to serialization/enqueuing |
| Are proxies/gateways verified? | `Authorization`, `Cookie`, and queries protected |
| Are request bodies dumped? | Authentication routes never log raw bodies |
| Are exceptions safe? | Reason codes used instead of secrets/request objects |
| Do traces enforce attribute allowlists? | Sensitive headers/queries/tokens excluded |
| Do metric labels have bounded cardinality? | Zero raw user/session/email/IP labels |
| Are crash/analytics/session replays controlled? | Login/MFA/recovery screens masked or disabled |
| Is correlation safe? | Request IDs and HMAC references cannot be replayed |
| Are telemetry HMAC keys separated? | Signing keys/password peppers never reused |
| Are queues/DLQs/vendors controlled? | Clear ACLs, TTLs, retention, and deletion |
| Is log access role-restricted? | Least privilege, export approvals, and access audits |
| Does retention have an owner? | Automated deletion and backup/archive checks |
| Are audits integrity-protected? | Append-only or tamper-evident per risk |
| Is incident response ready? | Revoke/rotate, purge, notify, and regression tests |
| Are synthetic secret tests running? | Canaries appear in zero sinks |
| Is schema drift controlled? | Unknown fields rejected or dropped |

### Self-check scenarios

**Scenario 1:** The application logger redacts passwords, yet the reverse proxy still logs the `Authorization` header. Is the system safe?

**Answer:** No. Credentials can leak at any hop. Redaction must be configured at proxies, gateways, applications, collectors, and all related sinks.

**Scenario 2:** An access token is logged using only its first 8 and last 4 characters. Can this be considered safe?

**Answer:** Not by default. Partial tokens still enable correlation or aid guessing in some formats. If unneeded, strip completely; if correlation is needed, use a separate keyed reference.

**Scenario 3:** Logs are retained for only 24 hours. Can OTPs be logged because they expire in 30 seconds?

**Answer:** No. Logs can be read within the active window and still expose sensitive context. Never log OTPs at any time.

**Scenario 4:** A logger accepts a `LoginRequest` object and auto-serializes it. Is this safe if current developers know the object lacks a password?

**Answer:** Fragile. Schemas evolve and sensitive fields may be added later. Enforce explicit allowlist events and schema validation.

**Scenario 5:** A session ID is SHA-256 hashed before logging for correlation. Is that a safe reference?

**Answer:** Not necessarily. Unkeyed hashes create stable correlation and carry risk if inputs are guessable. Use HMAC with a dedicated telemetry key and never accept references as credentials.

**Scenario 6:** A reset token leaked into the SIEM, yet it has already expired. Is incident response still required?

**Answer:** Yes. Identify copies, access history, timestamps, and scope. Expiration lowers immediate replay risk, yet logs can still expose account identifiers and point to a pipeline bug leaking other credentials.

**Scenario 7:** A team deletes events from the dashboard. Can they conclude the credential has been purged?

**Answer:** No. Check indexes, replicas, queues, archives, backups, vendors, and exports. Hiding from a dashboard does not delete data from storage.

**Scenario 8:** The system needs to count MFA failures per user. Should a `user_id` metric label be added?

**Answer:** No. Use aggregate metrics by factor/result and query access-controlled audit stores when investigating a specific principal.

## 18. Takeaway

**Credentials must never appear in logs, traces, metrics, crash reports, analytics, or support artifacts.** Passwords, OTPs, recovery codes, session cookies, access/refresh tokens, API keys, private keys, and reset links all grant direct or indirect access. Short-lived secrets are still secrets; partial masking does not substitute for full removal.

Design allowlist-based structured logging, redact at the source before serialization, avoid dumping requests/responses, and use reason codes alongside safe correlation references. Protect every hop from proxies to queues, SIEMs, vendors, archives, and backups with access controls, retention, deletion, and auditing. When credentials leak into logs, assess and revoke/rotate before purging copies; then fix the leak source and add synthetic canary tests.
