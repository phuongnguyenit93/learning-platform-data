# Tracing with Correlation IDs Instead of Tokens

OAuth 2.0 and OpenID Connect (OIDC) generate multiple requests across browsers, clients, authorization servers (AS), resource servers (RS), gateways, and internal services. When a transaction fails, operations must stitch related events together to see where the request started, which components it traversed, and which step failed. Using tokens as log search keys looks convenient but is dangerous: tokens are credentials capable of granting access, whereas logs are routinely copied, centralized, and shared across many operational teams.

A correlation ID is a non-privileged reference identifier used to link logs and events belonging to one transaction. Trace IDs and span IDs under W3C Trace Context add parent-child relationships and per-step timing. Together they enable troubleshooting without writing access tokens, refresh tokens, ID tokens, authorization codes, client secrets, or cookies into logs.

## 1. Why Never Use Tokens for Tracing?

Tokens exist to prove authorization or authentication claims within a trust boundary—they are not transaction tracking keys. Using tokens as correlation keys introduces severe risks:

- Logs may contain bearer tokens that any log reader could replay against APIs.
- JWTs can carry sensitive claims like subject, audience, scopes, tenant, or authentication context.
- Opaque tokens can be introspected or looked up in other systems; storing raw values still leaks credentials.
- Refresh tokens are long-lived and can mint fresh access tokens.
- Token rotation changes token values mid-flow, breaking token-based correlation.
- Multiple requests may share the same token, so searching by token fails to isolate a single transaction.
- Tokens can spill unintentionally into URLs, headers, proxy logs, trace exporters, exceptions, or crash reports.

Operational rule: log reference IDs and necessary metadata; never log credentials. When events must be tied to a principal, use an internal identifier or policy-approved pseudonymous value—never a token.

## 2. Distinguishing Correlation IDs, Trace IDs, and OAuth/OIDC Identifiers

The following identifiers serve distinct roles and must never be used interchangeably:

| Identifier | Purpose | Is It a Credential? | Handling |
|---|---|---|---|
| Correlation ID | Links logs/events of a business transaction or request. | No, when randomly generated and carrying no privileges. | Safe to log and return to support users if it reveals no internal details. |
| Trace ID | Identifies a distributed trace spanning multiple spans. | No. | Propagate via W3C Trace Context across authorized boundaries. |
| Span ID | Identifies a single operation within a trace. | No. | Record in traces/logs to connect parent and child operations. |
| Request ID | Identifies one request at a single service or gateway. | No. | May differ per hop; link to trace/correlation IDs. |
| OAuth `state` | Binds the authorization response to the client-initiated transaction and defends against CSRF/login confusion. | Security-sensitive value; not an access credential, yet must stay confidential and replay-protected. | Never log raw values; store server-side or log pseudonymized references. |
| OIDC `nonce` | Binds the ID token to the Authentication Request. | Security-sensitive flow value; not an access token. | Never log raw values; validate inside the ID token. |
| Authorization code | Single-use credential exchanged for tokens. | Yes. | Never log or place in correlation fields. |
| Access/refresh/ID token | Tokens for APIs, token renewal, or carrying authentication claims. | Yes, or carries sensitive claims. | Never log values; log only approved metadata. |
| JWT `jti` | Identifies a JWT/token or event per profile. | Does not grant access alone, yet belongs to token metadata. | Log only if needed and permitted; do not replace general correlation IDs. |
| Client ID | Identifies a registered client. | Not a secret. | Safe to log unless restricted by privacy policy. |

A correlation ID never replaces `state`, `nonce`, or PKCE. `state` binds callbacks and counters request forgery; `nonce` binds ID tokens; PKCE binds authorization codes to verifiers. Correlation IDs exist purely for observability and troubleshooting.

## 3. Generating and Managing Correlation IDs

Generate the correlation ID at the first system-controlled boundary—typically an API gateway, BFF, or ingress backend. Values should be unpredictable, length-bounded, and free of emails, usernames, tenant names, session IDs, or security-bearing data.

Recommended rules:

- If an incoming request lacks a valid correlation ID, generate one using a cryptographically secure random generator or appropriate UUID.
- If a client supplies an ID, treat it as untrusted input: validate format, length, and characters; reject arbitrary strings that could enable log injection.
- You may record a validated inbound ID as a client-request reference while still generating an internal correlation ID to control namespaces and avoid collisions.
- Attach the correlation ID to the request logging context so all logs emitted by that operation include it automatically.
- Propagate across internal services via an agreed header or metadata field.
- Never use a correlation ID as a session ID, authorization credential, idempotency key, or CSRF token.
- For asynchronous messaging, place the correlation ID in message metadata to connect producers and consumers.
- Apply retention limits and access controls to logs per operational policy.

Internal header example:

    X-Correlation-ID: 8f3d1a2c7e6b4d90a1f5c2b8d7e4a603

Header names vary by organizational convention. OAuth 2.0 mandates no universal correlation header; what matters is consistent naming, formatting, and trust rules across services.

Never echo raw client-supplied headers into responses or logs without validation. Attackers can inject oversized strings, control characters, or colliding values across requests.

## 4. Trace IDs and W3C Trace Context

Distributed tracing under W3C Trace Context uses the `traceparent` header to carry trace context across compatible services. One trace shares a trace ID; each operation creates its own span ID.

Header example:

    traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

In version `00`:

- `00` is the version.
- `4bf92f3577b34da6a3ce929d0e0e4736` is the 16-byte trace ID encoded as 32 hex characters.
- `00f067aa0ba902b7` is the 8-byte parent span ID encoded as 16 hex characters.
- `01` represents trace flags; the sampled bit indicates whether the trace is recorded.

Each service receiving valid trace context starts a child span linked to the parent span. Logs should include `trace_id` and `span_id` so operators can open the corresponding trace. If the header is invalid, the service starts a fresh trace context per its tracing library.

`tracestate` may hold vendor-specific metadata. Never place tokens, secrets, PII, or sensitive data into `tracestate`. Never trust externally supplied trace context as proof of identity; it is purely observability metadata and can be spoofed to create noise or link unrelated traces.

## 5. Tracing OAuth/OIDC Flows End to End

An Authorization Code Flow login spans both front-channel and back-channel segments:

1. Browser asks the application to initiate login.
2. Client creates `state`, `nonce`, and PKCE verifier/challenge, storing transaction state securely.
3. Browser redirects to the OP/AS authorization endpoint.
4. User authenticates and consents at the provider.
5. Provider redirects browser back to callback with authorization `code` and `state`.
6. Client verifies `state`, then backend exchanges the `code` at the token endpoint with the PKCE verifier.
7. Client verifies the ID token and optionally calls UserInfo.
8. Application establishes a local session per policy.
9. Client or BFF calls resource servers with the access token.

The internal correlation ID attaches to the transaction record from initiation through callback. However, browser redirects across the provider's domain do not reliably carry `traceparent` or custom headers. Do not stuff internal correlation IDs into `state` without an explicit design, and never substitute `state` for a correlation ID. Upon callback, the application looks up the transaction via verified `state` and restores the transaction's internal correlation ID for subsequent logs.

Illustrative observability timeline:

| Time | Component | Event | Tracing Fields |
|---|---|---|---|
| T0 | BFF | `login_started` | `correlation_id`, `trace_id`, `client_id` |
| T1 | BFF | `authorization_redirect_created` | `correlation_id`, `issuer_alias`, `request_id` |
| T2 | OP/AS | `provider_authentication_completed` | `provider_request_id` if provided by provider |
| T3 | BFF callback | `authorization_callback_received` | `correlation_id` looked up from verified transaction, `callback_result` |
| T4 | BFF | `token_exchange_succeeded/failed` | `correlation_id`, `endpoint_name`, `error_code`, `latency_ms` |
| T5 | BFF | `id_token_validation_completed` | `correlation_id`, `validation_result`, `issuer_alias` |
| T6 | RS | `api_authorization_decision` | `correlation_id`/`trace_id`, `resource`, `decision`, `policy_id` |

Providers may emit their own request IDs. Record that as `provider_request_id` for vendor support escalation without replacing your internal correlation ID.

## 6. Tracing Without Logging Tokens or Sensitive Data

Structured logging enables search and aggregation without persisting entire requests or responses. An event might contain:

    {
      "timestamp": "2026-12-04T10:15:30.123Z",
      "level": "INFO",
      "service": "identity-bff",
      "event": "oauth_token_exchange_completed",
      "correlation_id": "8f3d1a2c7e6b4d90a1f5c2b8d7e4a603",
      "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
      "span_id": "00f067aa0ba902b7",
      "issuer_alias": "corporate-idp",
      "client_id": "orders-web",
      "grant_type": "authorization_code",
      "endpoint": "token",
      "http_status": 200,
      "duration_ms": 142,
      "result": "success"
    }

This example includes only curated metadata. Never add `access_token`, `refresh_token`, `id_token`, `authorization_code`, `client_secret`, `code_verifier`, cookies, or the `Authorization` header.

### Redaction Checklist

| Data | Log Handling |
|---|---|
| `Authorization` header / Bearer token | Strip completely; do not partially mask while leaving recoverable substrings. |
| Access, refresh, and ID tokens | Never log values; if stats are needed, log token type and processing result. |
| Authorization codes, device codes | Never log values; log only flow, endpoint, outcome, and transaction reference. |
| Client secrets, private keys, client assertions | Never log; trigger alerts if detected in log pipelines. |
| PKCE verifier, `state`, `nonce` | Never log raw values; use an independent correlation ID. |
| Cookies / session IDs / CSRF tokens | Never log values; log only cookie policy or internal session event IDs if allowed. |
| Email, phone, name, address | Avoid logging; if principal correlation is required, use internal account IDs or HMAC/pseudonymous identifiers per policy. |
| Callback query strings | Strip `code`, `state`, and sensitive error details; log route name and outcome. |

Redaction must happen at the source or before events leave the process rather than relying solely on dashboards. Proxies, APM agents, exception trackers, and reverse proxies must also disable capturing sensitive headers and bodies.

## 7. Pseudonymizing Subjects and Audit Correlation

Operations sometimes need to link multiple events to one account without storing plain subjects or emails. Use an internal account ID or a pseudonymous identifier generated via HMAC with a separately managed key.

Conceptual example:

    pseudonymous_subject = HMAC-SHA-256(audit_key, issuer || "|" || subject)

HMAC differs from plain hashing: the secret key resists dictionary attacks over common emails or subject formats. The key must be protected, versioned, and rotated on schedule. Never feed access tokens into the HMAC; hash the verified issuer/subject pair or internal account ID.

Not every log needs a subject pseudonym. Favor per-transaction correlation IDs; add pseudonymous subjects only when operational or audit requirements justify them, under tight access control and retention. Security-critical audit logs should record actor, subject, action, resource reference, decision, policy version, and timestamp—never credentials.

A correlation ID is not absolute anonymization: if joinable to transaction or account tables, it remains personal data in context. Apply matching access controls and retention rules.

## 8. Tracing Across Services, Queues, and External Providers

### Across Internal Services

Propagate `traceparent` and correlation IDs via HTTP/gRPC headers or message metadata by convention. Each service creates its own span without overwriting valid incoming trace IDs within the same trace. When crossing a trust boundary, start a fresh trace or use span links instead of blindly trusting external trace context.

### Across Queues or Asynchronous Jobs

Producers place trace context and correlation IDs into message headers/metadata. Consumers restore the context, start a consumer span, and keep the correlation ID linked to the original transaction. Never attach tokens to messages merely for tracing. If a message legitimately carries a token for business processing, protect the payload as a credential and never copy it into logs.

### With External OPs/ASs or Providers

Not every provider accepts custom correlation IDs or W3C trace context. Send tracing metadata only when permitted by API contracts and without leaking internal details. Persist any `provider_request_id` returned in response headers/bodies. When opening vendor support tickets, supply `provider_request_id`, timestamps, issuer/client aliases, and error codes—never tokens, codes, or cookies.

### Across Browser Callbacks

Browser navigation breaks in-flight distributed traces. Bridge both sides via server-side transaction records: store the correlation ID on the login transaction record, validate `state` on callback, and retrieve the correlation ID. Never rely on arbitrary browser-supplied headers to stitch transactions.

## 9. Metrics, Traces, and Audits Serve Different Purposes

| Tool | Question Answered | Fields to Use | Fields Never to Use as Labels |
|---|---|---|---|
| Logs | What specific event occurred? | Correlation ID, trace ID, event, endpoint, error code, client ID. | Tokens, codes, secrets, emails, raw subjects. |
| Traces | Which services did a request traverse and where did it slow down? | Trace ID, span ID, service, operation, duration, status. | Tokens or sensitive claims. |
| Metrics | How are rates, errors, and latencies changing? | Grant type, issuer alias, endpoint, result, status class. | Correlation IDs, trace IDs, user IDs, tokens; these create extreme cardinality and risk leaks. |
| Audit events | Who performed a critical action and what decision was made? | Controlled actor/subject reference, action, resource, decision, timestamp, policy version. | Credentials or raw token/request bodies. |

Metric labels must have bounded cardinality. Never attach correlation IDs to metric labels, as per-request uniqueness explodes cardinality and storage costs. Use logs/traces for individual transactions and metrics for trends.

Trace sampling must preserve enough data for troubleshooting. You may increase sampling for errors or risky transactions, while ensuring traces omit sensitive request bodies and headers. Critical security auditing should never rely solely on sampled traces.

## 10. Workflow for Investigating an OAuth/OIDC Failure

When users report failed logins or API errors, operations can follow this workflow:

1. Obtain the correlation ID from the error screen/support response, or create an internal incident reference.
2. Query logs by correlation ID and time window; inspect services, events, and request IDs.
3. Open the matching trace via trace ID to inspect span sequence, latencies, and the failing service.
4. Pinpoint the failing stage: authorization redirect, callback, token endpoint, ID token validation, session creation, introspection/revocation, or resource API.
5. Inspect error code, HTTP status, issuer alias, client ID, grant type, and endpoint name.
6. If a `provider_request_id` exists, correlate with provider logs through verified support channels.
7. Check audit events for related authorization decisions or account/session changes.
8. Access pseudonymized subjects or detailed records only with documented justification, authorization, and approved procedures.
9. Record findings and remediation against the correlation ID/incident ID without attaching tokens.

Example: the token endpoint returns `invalid_client`. Logs should reveal issuer alias, client ID, token endpoint, HTTP status, error code, timestamp, and correlation ID. You do not need the `Authorization` header or secret to diagnose it. If a provider request ID exists, use it to inspect provider-side logs.

## 11. Operating Logs and Traces Safely

- Enforce role-based access control on logs, traces, and audits; audit any emergency break-glass access.
- Encrypt data in transit and at rest; enforce purpose-bound retention.
- Disable sensitive body/header capture in reverse proxies, APMs, error trackers, and analytics.
- Enforce field allowlists for structured logs rather than serializing full request objects.
- Test redaction using synthetic token/code/secret strings in non-production pipelines.
- Alert if log pipelines ever detect bearer token formats, private keys, or client secrets.
- Keep clocks synchronized across services so timelines order accurately; emit UTC timestamps and monotonic durations for latency.
- Enforce correlation ID length limits and strip control characters to block log injection.
- Never let users supply arbitrary trace IDs that overwrite internal context.
- Define clear trace context handling rules across trust boundaries and external providers.
- Protect audit logs from unauthorized edits/deletions and separate them from short-lived debug logs.

## 12. Implementation Checklist

1. Correlation IDs are generated or normalized at the first trusted boundary.
2. Correlation IDs exclude PII, tokens, session IDs, and privileged values.
3. Internal services propagate correlation IDs and trace context consistently.
4. Trace IDs/span IDs remain distinct from request IDs and correlation IDs.
5. OAuth `state`, OIDC `nonce`, authorization codes, access tokens, and refresh tokens are never used as correlation keys.
6. Browser callbacks rejoin transactions via server-side transaction records after validating `state`.
7. Structured logs emit only allowlisted fields; sensitive headers, cookies, bodies, and query strings are redacted.
8. Subjects are omitted or pseudonymized via keyed mechanisms only when clearly required.
9. Metrics use bounded-cardinality labels, excluding correlation IDs and user/token IDs.
10. Audit events record actor, subject reference, action, resource, and decision without credentials.
11. Provider request IDs are stored separately for support escalation when provided.
12. Queues/jobs propagate trace context via metadata rather than tokens.
13. Logs, traces, and audits have explicit access controls, retention, encryption, and investigation workflows.
14. Automated checks confirm tokens, codes, secrets, verifiers, cookies, and PII never appear in logs or traces.

Correlation IDs connect distributed events without turning logs into credential stores. Trace IDs and span IDs reveal operation hierarchy; request IDs identify individual hops; meanwhile `state`, `nonce`, and tokens preserve their protocol roles and remain strictly protected. Keeping these identifiers separate lets operations troubleshoot OAuth/OIDC end to end from browser to provider and resource server while minimizing credential exposure through observability pipelines.
