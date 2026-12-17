# Never Log Tokens or Sensitive Data in Telemetry

Telemetry helps operations teams understand how OAuth 2.0 and OpenID Connect (OIDC) systems are performing: whether logins succeed, whether the token endpoint is slow, which APIs return errors, and whether sessions terminate properly. However, if logs, metrics, traces, or crash reports capture raw requests and responses, they may inadvertently store access tokens, refresh tokens, authorization codes, session cookies, account details, or personal data.

Telemetry is often replicated across many components: applications, SDKs, agents, collectors, observability platforms, storage backends, dashboards, alerting systems, and exports. A credential logged at one point can become a long-lived copy accessible to many people. Therefore, protecting telemetry must start at event design and instrumentation, followed by redaction, access control, retention, and testing across downstream layers.

## 1. Why must OAuth/OIDC telemetry be protected?

OAuth/OIDC processes values that can be used to authenticate, authorize, or correlate an account's activity. Some values are direct credentials; others are personal data or metadata that can reveal user behavior.

| Data | Role in protocol | Risk when logged in telemetry |
|---|---|---|
| Access token | Accessing resource servers | Bearer tokens can be used to call APIs within their granted scope and lifetime |
| Refresh token | Obtaining new access tokens | Can maintain long-term access; rotation or sender constraints reduce but do not eliminate risk |
| Authorization code | Exchanging for tokens at the token endpoint | Can be stolen and exchanged if constraints such as PKCE do not protect the transaction |
| ID Token | OIDC authentication assertion | Can contain subject, issuer, audience, timestamps, and identifying details |
| `code_verifier` | Proves the client initiated the PKCE transaction | If exposed alongside the authorization code, PKCE protection can be defeated |
| Client secret/private key | Client authentication or signing messages | Can enable client impersonation or acting on the client's behalf |
| Session cookie | Maintaining application sessions | Can enable session hijacking if copied while still valid |
| Email, phone, name, address | Account or profile attributes | Exposes personal data, enables activity correlation, or leaks information outside operational needs |
| Subject, tenant, device ID, IP | Identifiers and activity context | Can track an individual or organization across events, especially when fields are combined |

Telemetry is not a backup credential store. If operations teams need to know whether the token endpoint issued a token successfully, they usually only need the outcome, controlled client ID, correlation ID, processing duration, and error code. They do not need the token value or the entire claim payload.

## 2. Principles for designing secure telemetry

A good telemetry system answers operational questions without over-collecting data. Key principles:

1. **Data minimization:** Collect only fields needed for a defined operational purpose.
2. **Allowlist before logging:** Explicitly define permitted events and attributes; never serialize entire requests, responses, sessions, or user objects.
3. **Never collect credentials:** Tokens, codes, verifiers, cookies, secrets, and private keys must be excluded at the source.
4. **Reduce direct identifiers:** Avoid email, name, subject ID, phone number, or IP if operational metrics do not need them.
5. **Keep controlled context:** Use random correlation IDs to tie transaction steps together instead of logging tokens or account identifiers on every span.
6. **Limit lifecycle and access:** Telemetry must have clear retention, access control, encryption, and deletion workflows.
7. **Test continuously:** Verify actual data after instrumentation, collectors, and exports; never assume redaction works just by reading configuration files.

Design the event schema before adding logs or traces. Each field should have a name, data type, purpose, sensitivity level, origin, retention duration, and authorized access group. Fields without a clear purpose should not be collected.

## 3. Classify data before logging

Simple classification categories help make consistent decisions:

| Category | Examples | Telemetry rule |
|---|---|---|
| Secret credentials | Access/refresh tokens, authorization codes, client secrets, private keys, session cookies, verifiers | Never log values; redact or drop at source and ingestion layers |
| Direct personal data | Email, name, phone number, address, username | Collect only with approved purpose; prefer dropping or pseudonymizing |
| Linkable identifiers | `sub`, tenant ID, device ID, session ID, IP address | Limit scope, access, and retention; avoid as metric labels |
| Operational metadata | Event name, status, normalized error code, latency, app version | Usually collectible per defined schema and purpose |
| Public/config data | Grant type, normalized endpoint name, response type | Still inspect to avoid accidentally appending queries or internal details |

Classification must also consider derived data. For instance, a hash of an email or token does not automatically become harmless data. That value can still enable activity correlation, matching against other datasets, or identifying an account if inputs are guessable.

Never put sensitive data in event names, metric labels, trace baggage, or exception messages. Those places are often indexed, broadly displayed, or copied across more systems than regular fields.

## 4. Designing OAuth/OIDC event logs with allowlists

Structured logging enables better querying and alerting than free-form text logs. However, JSON structure does not automatically make data safe. An object with an `access_token` field is still a persisted credential.

Safer example event for an authorization code exchange:

```json
{
  "event.name": "oauth.authorization_code.exchange",
  "client.id": "web-storefront",
  "issuer.alias": "primary-idp",
  "correlation.id": "txn-7f31a2c9",
  "outcome": "success",
  "http.response.status_code": 200,
  "duration_ms": 84,
  "pkce.method": "S256"
}
```

This example records only operational metadata. `correlation.id` is a random transaction identifier, not a token, subject, or session cookie. `issuer.alias` is a controlled internal config name, avoiding logging URLs that might carry sensitive info or unexpected parameters.

Do not build events by logging the entire request object and trying to delete a few fields. A safer pattern is building a new object solely from approved attributes:

```text
event = {
    name: "oauth.authorization_code.exchange",
    client_id: configuredClientAlias,
    outcome: normalizedOutcome,
    duration_ms: elapsedMilliseconds,
    correlation_id: generatedCorrelationId
}
logger.info(event)
```

Avoid logging patterns like:

```text
logger.debug("request={}", entireHttpRequest)
logger.debug("headers={}", request.headers)
logger.debug("token response={}", tokenResponse)
logger.error("OAuth failure: " + exceptionWithRequestDetails)
```

These operations can record `Authorization`, `Cookie`, request bodies, token responses, or URLs containing codes. When debugging, log normalized error codes, correlation IDs, and processing state; printing credentials is unnecessary to understand failures.

## 5. Protecting logs, metrics, traces, and crash reports

Each telemetry type has different exposure paths. Apply specific rules to each.

### Logs

Logs often contain free-form text, stack traces, URLs, and headers. Ensure you:

- Never log `Authorization`, `Proxy-Authorization`, `Cookie`, or `Set-Cookie` headers.
- Never log request/response bodies of token, introspection, revocation, or userinfo endpoints.
- Never log authorization codes, access tokens, refresh tokens, ID Tokens, `code_verifier`, client secrets, or private keys.
- Never log full callback URLs; log only the route template and processing outcome.
- Sanitize exception messages to strip sensitive queries, bodies, and headers.
- Avoid putting user data into free-form messages or stack trace contexts.

### Metrics

Metrics are typically retained long-term and labeled for grouping across dimensions. Never use email, `sub`, session ID, token ID, device ID, or IP as labels. High-cardinality values increase storage costs and can turn metrics into personal tracking tools.

Use bounded-value labels such as `grant_type`, `client_class`, `endpoint`, `outcome`, `error_category`, or `region` from controlled vocabularies. Never use full URLs or query strings as labels; use route templates like `/oauth/token` instead of parameterized URLs.

### Distributed traces

Traces can capture span attributes, events, baggage, and headers. Baggage can propagate across multiple services, so treat it with extra caution. Never place tokens, subjects, emails, session IDs, or sensitive data into baggage. Propagate only random correlation IDs and required operational metadata.

Check auto-instrumentation settings. Some HTTP instrumentation libraries capture full URLs, query parameters, headers, or exceptions. Capture headers strictly via an allowlist; disable body capture and sensitive headers. Use route templates instead of full URLs when queries may carry codes or personal data.

### Crash reports and diagnostic bundles

Crash reports may contain memory snapshots, breadcrumbs, current URLs, console output, request context, or storage data. Do not attach full application state or HTTP requests by default. Scrub sensitive fields before sending crash reports and provide appropriate user choices per product privacy policy.

## 6. OpenTelemetry and control points

OpenTelemetry provides APIs, SDKs, instrumentation, and collectors to emit, process, and export logs, metrics, and traces. It does not automatically know which fields are sensitive for an OAuth/OIDC application. Implementation teams must actively configure instrumentation and pipelines.

Points to check:

- **Application instrumentation:** Never construct span attributes from full request objects; never attach tokens or personal claims to spans.
- **HTTP instrumentation:** Control capture of URLs, queries, request/response headers, and bodies; use a header allowlist.
- **Baggage:** Propagate only needed operational values; never insert credentials or personal identifiers into baggage.
- **Processors:** Apply filtering/redaction before exporters, while still preventing sensitive data at the source.
- **Collectors:** Use processors and routing to filter attributes and block exports to unauthorized destinations; secure collector configs and endpoints.
- **Exporters/backends:** Control destinations, encryption in transit/at rest, access policies, retention, and exports.
- **Debug mode:** Avoid enabling full-payload dumping in production; if investigation is required, use synthetic data or controlled environments.

Conceptual configuration example for collection rules:

```yaml
telemetry_policy:
  allowed_http_headers:
    - content-type
    - user-agent
  denied_fields:
    - authorization
    - cookie
    - set-cookie
    - access_token
    - refresh_token
    - id_token
    - code
    - code_verifier
    - client_secret
  capture_request_body: false
  capture_response_body: false
  url_attribute: route_template
```

This is a conceptual policy example, not a standard OpenTelemetry configuration to copy verbatim into every collector. Processor names and syntax depend on the SDK, collector, and version in use. The principles to preserve are header allowlisting, disabling body capture, avoiding full URLs, and stripping credentials prior to export.

Collector redaction is a defense-in-depth layer. If an SDK already wrote a token into a debug log before sending a trace, or an exporter sent a copy to another destination, the collector cannot erase those copies. Prevent capture at the source and inspect all export routes.

## 7. Avoiding sensitive data in metric labels and trace context

A common mistake is using account identifiers or tokens as labels to debug per-user errors. This both blows up cardinality and builds a linkable activity profile.

Instead of:

```text
oauth_token_exchange_total{
  user_email="person@example.com",
  subject="user-82731",
  session_id="sess-9ab...",
  access_token="eyJ..."
}
```

Use bounded labels:

```text
oauth_token_exchange_total{
  client_class="web",
  grant_type="authorization_code",
  outcome="success",
  error_category="none"
}
```

When investigating a specific transaction, use a random correlation ID inside access-controlled logs or traces, not as a high-cardinality metric label. Correlation IDs should also be generated fresh per transaction, bounded in retention, and free of account info in their values.

Trace context crosses service boundaries. Putting a subject or tenant in baggage lets downstream services automatically write it into spans or logs. Define an inter-service context schema allowing only necessary fields.

## 8. Multi-layer redaction and data minimization

A secure system does not rely on a single regex to mask tokens. Credentials may be encoded, renamed, nested in JSON, or appear in exceptions. Redaction should operate on known data structures and schemas.

Order of priority:

1. **Do not collect:** Design events without credential fields; disable unnecessary body/header capture.
2. **Allowlist:** Log only approved fields; avoid dumping full requests, responses, or objects.
3. **Redact at source:** Scrub data before loggers, tracers, or crash reporters receive it.
4. **Redact at collector:** Apply an additional safeguard before data leaves trusted boundaries.
5. **Control backends:** Restrict access permissions, retention, exports, and raw record reads.
6. **Test:** Scan real output to catch fields slipping past schemas or instrumentation.

Do not replace tokens with static hashes and consider them safe. Token hashes still allow correlating the same credential across events; if tokens or inputs are guessable, unkeyed hashes can be probed. For correlation, prefer random per-transaction correlation IDs. If pseudonymous identifiers are required, conduct a separate assessment of keys, linkability scope, retention, and access rights.

## 9. Access rights, retention, and account privacy

Telemetry can still contain personal data even when it contains no tokens. For example, `sub`, email, tenant ID, IP, device, and login timestamps combined can profile account behavior. Telemetry must be governed by purpose and data lifecycle.

- **Purpose:** Define whether data serves security, reliability, billing, or support; do not repurpose operational data without review and authorization.
- **Minimization:** Collect only needed granularity; avoid storing full user profiles inside authentication events.
- **Authorization:** Restrict who can view raw logs, traces, crash reports, and exports; use role-based access and just-in-time elevation.
- **Encryption:** Protect data in transit and at rest; manage keys and secrets for observability platforms.
- **Retention:** Set durations based on purpose, risk, and legal requirements; automatically delete or aggregate data upon expiration.
- **Audit:** Log who accesses, downloads, or modifies sensitive telemetry data.
- **Location and vendors:** Know where telemetry goes, what subprocessors handle, and whether data crosses jurisdictions.
- **Account requests:** Define how to handle access, correction, or deletion requests for personal data in telemetry systems per applicable policy.

Not all security logs can be deleted immediately upon account requests; lawful retention or investigation requirements may apply. Processes must define basis, scope, duration, and access controls, while avoiding indefinite retention solely because systems can store it.

## 10. Handling errors without leaking data

OAuth/OIDC errors contain useful debugging context, yet raw response bodies or requests must not be put into exceptions. Normalize errors into operationally meaningful categories:

| Scenario | Information safe to log | Do not log |
|---|---|---|
| Token endpoint returns `invalid_grant` | Client alias, grant type, outcome, error category, correlation ID | Authorization code, refresh token, verifier, full token response |
| Introspection timeout | Endpoint alias, timeout, retry count, duration | Introspected token, Authorization header |
| ID Token validation failure | Validation category such as `issuer_mismatch` or `signature_invalid` | Full ID Token or personal claims |
| Refresh rotation detects reuse | Client alias, family event ID, timestamp, handling result | Old/new refresh tokens, raw session cookie |
| Logout failure | Logout event ID, error type, general session state | Logout token, session cookie, profile data |

For deep debugging, reproduce using test clients, synthetic accounts, and unprivileged tokens. Enable verbose logging only in controlled environments with strict time limits, access restrictions, and post-investigation cleanup. Never turn on credential dumping in production as a routine debugging measure.

## 11. Detecting and responding when telemetry leaks credentials

When tokens, codes, cookies, or secrets appear in logs, traces, or crash reports, treat it as a sensitive data incident. Deleting a log line does not guarantee all copies are gone because data may have been indexed, replicated, exported, or backed up.

Response workflow:

1. **Determine scope:** Credential type, logging system, exposure window, replica count, and groups with read access.
2. **Restrict access:** Temporarily lock down dashboards, exports, queries, and read permissions on affected data.
3. **Invalidate credentials:** Revoke refresh tokens/grants, end sessions, or revoke access tokens if feasible; rotate client secrets/private keys if exposed.
4. **Investigate usage:** Search for anomalous activity using correlation IDs, clients, audiences, timestamps, and API behavior; never copy tokens into queries or tickets.
5. **Purge copies:** Redact/delete per procedure across log indexes, trace backends, crash services, exports, and backups as policy allows.
6. **Assess personal data impact:** Identify data categories, affected individuals, receiving vendors, and notification obligations under applicable regulations.
7. **Fix the root cause:** Update schemas, instrumentation, collectors, and tests so data is no longer logged.
8. **Verify remediation:** Use synthetic canary credentials to validate every pipeline after changes.

Do not simply delete records and close the incident. Determine why data bypassed instrumentation, which layer captured it, and why existing controls failed to detect it.

## 12. Testing telemetry with canary data

Redaction tests should use recognizable synthetic values, never real tokens. For example, create distinct markers per data type:

```text
CANARY_ACCESS_TOKEN_DO_NOT_USE
CANARY_REFRESH_TOKEN_DO_NOT_USE
CANARY_AUTHORIZATION_CODE_DO_NOT_USE
CANARY_CLIENT_SECRET_DO_NOT_USE
CANARY_SESSION_COOKIE_DO_NOT_USE
```

Run flows for login, code exchange, refresh, introspection, revocation, userinfo, logout, and error branches. Then scan for markers in:

- application logs and web server logs;
- reverse proxy, gateway, CDN, and WAF logs;
- traces, span attributes, baggage, and exporter debug output;
- metric labels and exemplar metadata if used;
- crash reports, analytics, console logs, and diagnostic bundles;
- collector queues, backend indexes, exports, and copies per test policy.

Test URL-encoded data, nested JSON, exceptions, mixed-case headers, and error responses. Checking a single literal string in one log file is insufficient to prove the pipeline does not leak data.

## 13. Implementation checklist

Before enabling or modifying telemetry for an OAuth/OIDC system, engineering and operations teams should confirm:

- [ ] Event schemas and clear purposes exist for every telemetry field.
- [ ] Events are constructed from an allowlist; full request, response, user, or session objects are never serialized.
- [ ] Access tokens, refresh tokens, authorization codes, ID Tokens, verifiers, cookies, client secrets, and private keys are not collected.
- [ ] `Authorization`, `Cookie`, `Set-Cookie` headers and sensitive request/response bodies are excluded from instrumentation.
- [ ] URLs use route templates; query strings and fragments are not captured into logs or traces.
- [ ] Metric labels use bounded value sets without emails, subjects, session IDs, token IDs, or unnecessary IPs.
- [ ] Trace baggage carries no credentials or personal identifiers; correlation IDs are random per transaction.
- [ ] Crash reports and diagnostic bundles do not attach sensitive memory/storage/request context by default.
- [ ] Redaction is enforced at source and collector; exporters/backends send only to approved destinations.
- [ ] Log/trace backends have access control, encryption, retention, auditing, and clear deletion/export workflows.
- [ ] OAuth/OIDC errors are normalized into categories and correlation IDs without tokens or raw responses.
- [ ] Canary tests run across every pipeline and after every SDK/instrumentation upgrade.
- [ ] An incident response runbook exists for leaked credentials or personal data in logs.

Telemetry is valuable when it gives teams visibility into system health without creating shadow credential stores or unnecessary personal profiles. Designing allowlists, blocking capture at the source, controlling logs/metrics/traces, limiting access and retention, and testing with canary data enables observable OAuth/OIDC operations while protecting tokens and accounts.
