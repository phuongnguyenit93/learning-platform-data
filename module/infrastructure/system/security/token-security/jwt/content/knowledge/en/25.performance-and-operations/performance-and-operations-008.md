# Observing Events Using Safe Reference Identifiers Instead of Full Tokens

When investigating a JWT-authenticated request, operations teams often need to correlate events across clients, gateways, resource servers, and audit systems. Logging full access tokens to locate related requests is dangerous: bearer tokens are credentials, can be replayed, and are frequently replicated across multiple observability backends. A safer approach uses scoped reference identifiers: request IDs or trace IDs to connect processing steps; event IDs to identify individual records; and pseudonymized token references only when correlating the exact same token across events is strictly required.

This lesson belongs to the **Performance and Operations** chapter of the **Security – JSON Web Token (JWT)** module. It focuses on designing safe reference identifiers, recording authentication/authorization events without storing credentials, choosing HMAC fingerprints when needed, propagating correlation context across services, reducing privacy risks, and testing the full logging pipeline. These principles apply across all languages, runtimes, and platforms.

## 1. Why Use Reference Identifiers Instead of Full Tokens?

JWT access tokens and refresh tokens are credentials. Anyone possessing a valid bearer token can attempt to use it within its granted scope. When raw tokens appear in logs or traces, anyone with read access to observability systems may gain the ability to replay those credentials.

Logging raw tokens also creates operational hazards:

- Logs are copied, indexed, backed up, and retained longer than application token lifetimes.
- Multiple operations teams, APM vendors, or support tools may access log data.
- Tokens can surface in screenshots, tickets, HAR files, diagnostic bundles, or exports.
- Logs holding tokens widen the blast radius if a logging account is compromised.
- Searching by token duplicates credentials across query histories and UIs.
- JWT payloads may carry subjects, tenants, roles, or personal data.

Observability aims to answer operational questions such as:

- Which request was rejected and at which verification step?
- Which services did the gateway route the request to?
- Did multiple services process the same request?
- Which events relate to the same session or token?
- Under which policy was the authorization decision made?
- Did the error originate at the issuer, gateway, resource server, or downstream system?

Almost none of these questions require raw JWTs. They require safe correlation identifiers and minimal metadata.

## 2. Distinguishing Types of Reference Identifiers

Do not overload a single ID for every purpose. Each identifier needs its own scope and lifecycle.

| Identifier Type | Identifies | Appropriate Scope | Should It Contain Tokens or PII? |
| --- | --- | --- | --- |
| Request ID | One HTTP/RPC request | Single call from ingress across related hops | No |
| Trace ID | One distributed trace | Workflow spanning multiple spans/services | No |
| Span ID | One operation in a trace | Specific processing segment | No |
| Event ID | One event record | Single audit/log entry | No |
| Session reference | One login session | Events across a session lifecycle | No; use opaque or pseudonymous IDs |
| Token reference | One specific credential | Controlled correlation across events for the same token | No raw tokens; protect as pseudonymous data |
| Subject reference | One principal | Correlating events for a user/workload | Avoid raw `sub`/email unless required |
| Authorization decision ID | One permission decision | Request, policy evaluation, and related audit | No |

### 2.1. Request ID

A Request ID identifies a single request. Gateways can generate a random ID if the incoming request lacks a trusted one. This ID is logged and propagated to downstream services.

Example:

~~~text
request_id = req-01J8M4K7W6F2
~~~

A Request ID does not prove request validity, represent a user, or serve as a credential. It simply lets operators find logs belonging to the same request.

### 2.2. Trace ID and Span ID

Distributed tracing models a request or workflow across services via a trace ID and span IDs. Trace context captures ordering and relationships between operations.

- Trace ID identifies the overall trace.
- Span ID identifies one operation.
- Parent/span relationships map call flows between components.

Trace context is not a place to carry access tokens, refresh tokens, session cookies, or sensitive claims. Never place credentials in trace baggage or span attributes.

### 2.3. Event ID

An Event ID identifies a single audit or security event record. If the same event is redelivered on retry, the Event ID lets downstream systems detect duplicates.

Event IDs should be generated with sufficient randomness or an ID scheme suited for distributed systems. Never construct IDs by concatenating emails, subjects, tokens, or timestamps that identify users.

### 2.4. Token Reference

A Token Reference is used when multiple events must be linked to the same token without storing the original token. It is a pseudonymous reference, not a new authentication token.

Example:

~~~text
token_ref = tref:v2:<128-bit-or-longer-digest>
~~~

The value above is an illustrative placeholder. Production digests must have length sized for scale and collision probability; if truncating HMAC-SHA-256, retain at least 128 bits after risk assessment. Token references must be generated via controlled processes with restricted access and retention. Never accept a token reference in an `Authorization` header or treat it as proof the caller holds a JWT.

## 3. Choosing Reference Identifiers by Investigation Question

Not every event needs a token reference. Prefer shorter-lived IDs with minimal linkability.

| Question | Reference ID to Use | Reason |
| --- | --- | --- |
| Why did this request return 401? | Request ID | Sufficient to retrieve logs for that request |
| Which services did the gateway call? | Trace ID and Span ID | Shows hop chain and timing |
| Was an audit event logged twice? | Event ID | Identifies identical records |
| Where did a session terminate? | Session reference | Links session-lifecycle events |
| Did the same token appear across multiple requests? | Keyed token reference | Use only if investigations truly require it |
| Was a user rejected repeatedly? | Controlled subject reference | Avoids logging raw subject/email |
| Which policy decision blocked the request? | Authorization decision ID | Links request to policy evaluation |

A helpful rule: use request/trace IDs for execution flows; use token references only when credential-level correlation is required. Do not emit token references by default on every request without a clear use case.

## 4. Never Log Raw Tokens in Any Observability Field

Strip or redact the following prior to logging/export:

- `Authorization` and `Proxy-Authorization`.
- `Cookie` and `Set-Cookie`.
- `access_token`, `refresh_token`, `id_token`.
- Compact JWT strings or decoded token objects.
- Authorization codes, client assertions, and client secrets.
- Private keys, signing secrets, and encryption keys.
- Request/response bodies containing credentials.
- Exceptions, debug dumps, or trace baggage containing tokens.

Do not scan solely for fields named `token`. Credentials can hide inside message text, URLs, query strings, nested JSON, form bodies, or automatically serialized objects.

### 4.1. Unsafe Log

~~~json
{
  "event": "jwt.validation.failed",
  "request_id": "req-01J8M4K7W6F2",
  "authorization": "Bearer <RAW_ACCESS_TOKEN>",
  "decoded_payload": {
    "sub": "person-42",
    "email": "person@example.com",
    "tenant": "customer-17"
  }
}
~~~

This log exposes credentials and unnecessary identifying data. Masking tokens solely in the dashboard UI is insufficient if raw events were already shipped to collectors or indexed.

### 4.2. Safer Log

~~~json
{
  "event": "jwt.validation.failed",
  "event_id": "evt-01J8M4N0B7C9",
  "request_id": "req-01J8M4K7W6F2",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "issuer_profile": "corporate",
  "validation_stage": "audience",
  "failure_code": "wrong_audience",
  "resource": "billing-api",
  "duration_ms": 3
}
~~~

The safer log captures stage, failure code, and correlation IDs without storing tokens or full claims. Sample IDs and metadata above are synthetic.

## 5. Token References via HMAC Fingerprints

When you must determine whether multiple events share the same raw token, derive a fingerprint via HMAC-SHA-256 using a key dedicated to logging:

~~~text
token_ref = HMAC-SHA-256(logging_key, domain || issuer_id || raw_token)
~~~

Where:

- `logging_key` is a secret key reserved exclusively for generating references.
- `domain` is a purpose-separation string, e.g., `jwt-log-token-ref:v1`.
- `issuer_id` is the configured issuer identifier; never trust an arbitrary URL from an unverified token.
- `raw_token` is the received token byte sequence, kept strictly in memory to compute the HMAC.

HMAC produces deterministic references for identical inputs and keys, while anyone lacking `logging_key` cannot compute the fingerprint of a candidate token.

### 5.1. Why Not Use a Plain Hash?

An unkeyed hash such as `SHA-256(raw_token)` lets anyone holding logs and a set of candidate tokens recompute hashes and match them. JWTs usually carry high entropy, yet relying on entropy alone is not a sound log-protection control.

HMAC introduces a dedicated secret key. Log readers without the key cannot forge fingerprints for candidate tokens.

Do not use:

~~~text
token_ref = SHA-256(raw_token)
~~~

Prefer HMAC with a separately managed logging key whenever fingerprints are genuinely necessary.

### 5.2. Separating Logging Keys from Signing and Encryption Keys

Never reuse:

- JWT signing private keys.
- Token-signing HMAC secrets.
- JWE encryption keys.
- OAuth client secrets.
- Database keys or backup encryption keys.

Logging keys have separate purposes, lifecycles, and access scopes. If a logging key leaks, an attacker can compute fingerprints for candidate tokens and link log events, but must never gain the ability to sign JWTs or decrypt data.

### 5.3. Domain Separation and Issuer Namespacing

HMAC inputs should include domain separation so the same key never yields identical fingerprints across different purposes. Namespace by issuer to prevent cross-issuer token-byte collisions or context confusion.

Example input representation:

~~~text
message =
    UTF8("jwt-log-token-ref:v1")
    || 0x00
    || UTF8(configured_issuer_id)
    || 0x00
    || raw_token_bytes
~~~

This is an illustrative encoding; fix encoding, delimiters, and versioning to prevent ambiguity. Do not include `sub`, email, or tenant in the input string without specific justification and policy.

### 5.4. Fingerprint Length and Collision Risk

HMAC-SHA-256 outputs a 256-bit digest. You may store the full digest or truncate to at least 128 bits after evaluating scale and collision probability.

If truncating:

- Fix the retained bit length and format version.
- Never truncate arbitrarily by inconsistent character counts.
- Compute collision probability against expected token volumes.
- Never use truncated references as security keys or authentication evidence.
- When collisions are suspected, never merge two principals or credentials into one.

Token references exist strictly for log correlation. Never use them as user primary keys, replacements for `jti` in protocols, or authorization proof.

### 5.5. Key Rotation and Correlation Scope

When `logging_key` rotates, the same token yields a new fingerprint. This is generally desirable because it limits long-term linkability across time.

Designs should:

- Tag token references with key version, e.g., `tref:v2:...`.
- Retain old keys only as long as required for active investigation/retention windows.
- Never store keys in logs or alongside fingerprints in the same datastore.
- Restrict who can request fingerprint recomputation.
- Maintain revocation and rotation procedures if the logging key leaks.
- Avoid preserving permanent fingerprints without a clear business requirement.

## 6. Token References Do Not Replace jti or Session IDs

Identifiers inside JWTs and session systems carry distinct semantics. Never conflate them.

| Value | Origin | Meaning | Notes |
| --- | --- | --- | --- |
| `jti` | JWT issuer | JWT ID, issuer-scoped token identifier | Trust only after verification; namespace by `iss` |
| `sid` | Profile/session issuer | Session identifier in some profiles | Not present on all JWTs |
| `sub` | Issuer | Token subject | May be user or workload; linkable data |
| request ID | Gateway/server | One request | Represents neither token nor user |
| trace ID | Tracing system | One trace | Not a credential |
| token reference | Logging pipeline | Pseudonym to correlate same credential | Never used in authentication protocols |

### 6.1. Using jti in Audits

RFC 7519 defines `jti` as JWT ID and requires issuers to ensure negligible collision probability. Even so, `jti` is not necessarily unique across issuers and constitutes linkable data.

When using `jti`:

- Read and trust `jti` only after verifying the token.
- Namespace by issuer ID.
- Do not assume `jti` exists unless mandated by profile.
- Consider pseudonymizing before logging.
- Never treat `jti` alone as proof a token is valid.

### 6.2. Using Session References

A session reference identifies a login session rather than an individual access token. One session can mint many access tokens over its lifetime.

For investigating logouts, refresh rotations, or lost devices, session references are usually more useful than token references. Protect them as well since they link user activity over time.

## 7. Generating and Propagating Request/Trace IDs Safely

Request IDs and trace IDs may originate at the edge or arrive from callers. Never trust external values blindly.

### 7.1. Client-Supplied Request IDs

Clients may send correlation IDs to aid debugging. Gateways should:

1. Validate length, character set, and format.
2. Reject overly long values or control characters.
3. Prohibit tokens, emails, or personal data inside IDs.
4. Optionally store incoming IDs separately as `external_correlation_id`.
5. Generate a system-controlled internal request ID.
6. Record mappings between internal and external IDs when needed.

Never use external request IDs for authentication, authorization, or tenant selection.

### 7.2. Propagating Across Services

Gateways can propagate request IDs and trace context through internal hops. Each service must:

- Preserve valid trace context per tracing standards.
- Start a new span for its own operation.
- Never overwrite trace IDs in ways that break correlation.
- Never add `Authorization`, `Cookie`, or claims to baggage.
- Never treat trace context as proof of user identity.
- Reject oversized or malformed context headers.

For asynchronous work, events/messages should carry sanitized trace context and an event ID. Credentials must never be placed in message metadata merely for correlation.

### 7.3. Trace Context Is Not Security Context

Trace context answers "which execution flow do these operations belong to?" Security context answers "which principal is authenticated and what permissions do they hold?"

Never place subjects, roles, access tokens, or session secrets in `traceparent`/`tracestate`/baggage. To link audits with traces, log only the trace ID in the audit event and store security decisions in separate fields with proper access controls.

## 8. Designing Event Schemas for JWT Observability

Structured events enable querying and aggregation without logging tokens.

### 8.1. Baseline Fields

A security event may include:

| Field | Purpose | Notes |
| --- | --- | --- |
| `timestamp` | Event time | UTC |
| `event_id` | Record identifier | Opaque, PII-free |
| `event_type` | Event category | e.g., `jwt.validation` |
| `request_id` | Request linkage | Internal ID |
| `trace_id`/`span_id` | Tracing linkage | Per tracing standard |
| `service_name` | Emitting component | Service name |
| `issuer_profile` | Selected trust profile | Only after safe resolution |
| `token_profile` | Expected token kind | e.g., `oauth_access_token` |
| `validation_stage` | Processing stage | `parse`, `signature`, `claims`, `authorization` |
| `result`/`failure_code` | Standardized outcome | No raw exceptions |
| `audience_profile` | Resource profile | Configured alias instead of sensitive URLs |
| `policy_version` | Policy version | Useful during investigations |
| `duration_ms` | Processing time | For performance tracking |
| `token_ref` | Optional pseudonym | Only when an explicit use case exists |

Not every event needs every field. Define schemas per event type and include only necessary fields.

### 8.2. Example Failed Validation Event

~~~json
{
  "timestamp": "2026-11-16T14:20:31.120Z",
  "event_id": "evt-01J8M4N0B7C9",
  "event_type": "jwt.validation",
  "request_id": "req-01J8M4K7W6F2",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "service_name": "billing-api",
  "issuer_profile": "corporate",
  "token_profile": "oauth_access_token",
  "validation_stage": "claims",
  "result": "rejected",
  "failure_code": "expired",
  "policy_version": "jwt-policy-12",
  "duration_ms": 2
}
~~~

### 8.3. Example Event with Token Reference

~~~json
{
  "timestamp": "2026-11-16T14:20:31.120Z",
  "event_id": "evt-01J8M4N0B7C9",
  "event_type": "jwt.validation",
  "request_id": "req-01J8M4K7W6F2",
  "issuer_profile": "corporate",
  "token_ref": "tref:v2:<128-bit-or-longer-digest>",
  "validation_stage": "signature",
  "result": "rejected",
  "failure_code": "invalid_signature"
}
~~~

Enable `token_ref` only for explicit investigative needs, such as tracking replay of a single credential across requests. Never include it by default in every event or metric.

## 9. Observing Authorization Decisions

When an API rejects a request, operators often need to know why. Log policy outcomes instead of full claims.

Example:

~~~json
{
  "event_type": "authorization.decision",
  "event_id": "evt-01J8M4P2D8A1",
  "request_id": "req-01J8M4K7W6F2",
  "decision_id": "dec-01J8M4P1Q9X2",
  "resource_type": "invoice",
  "action": "read",
  "permission_check": "invoice:read",
  "tenant_check": "passed",
  "object_policy": "denied",
  "result": "denied",
  "reason_code": "not_resource_owner"
}
~~~

There is no need to log invoice payloads, emails, full subject claims, or raw tokens. To identify resources, use pseudonymous references or controlled internal IDs without embedding personal data in messages.

### 9.1. Do Not Turn Logs into a Replica of the Authorization Database

Logs should capture decisions and minimal investigative metadata. Avoid copying:

- Full user profiles.
- Long role/group lists.
- Full policy documents.
- Resource contents.
- Unverified claims.

For deep investigations, use `decision_id` to query an access-controlled audit/policy store.

## 10. Metrics: Never Use Token References as Labels

Metrics require low-cardinality labels. Never put `token_ref`, request IDs, trace IDs, `sub`, emails, or session IDs into metric labels.

Suitable metrics:

~~~text
jwt_validation_total{issuer_profile="corporate",result="rejected",reason="expired"}
jwt_validation_duration_seconds{issuer_profile="corporate"}
authorization_decisions_total{service="billing-api",result="denied",reason="wrong_scope"}
~~~

Unsuitable metrics:

~~~text
jwt_validation_total{token_ref="tref:...",subject="person-42"}
~~~

High cardinality spikes storage/query costs and leaks identifying data into broadly accessible metric systems. Use access-controlled logs/traces for per-request correlation; use metrics for aggregate trends.

## 11. Access Control, Retention, and Privacy

Reference identifiers are safer than raw tokens, yet are not automatically public data. Request IDs, trace IDs, session references, and token references can be correlated with behavior or accounts when joined with other datasets.

### 11.1. Purpose-Based Access Control

- Operations teams can view request IDs and failure codes.
- Security teams can be granted access to token references during approved investigations.
- Developers do not need default access to raw audit records containing PII.
- APM vendors receive only filtered fields matching contracts and policies.
- Audit and periodically review log access permissions.

### 11.2. Retention by Data Class

Do not apply one retention window to all data:

- Request/trace IDs follow operational troubleshooting retention.
- Security audit events follow governance/regulatory retention.
- Token references should expire per investigative need and be purged or anonymized once no longer needed.
- HMAC logging keys are retained only as long as needed to compute/verify references per policy.
- Raw tokens must never enter logs in the first place.

### 11.3. Limiting Long-Term Linkability

A token reference stable over months can link activity across services and time. To mitigate risk:

- Rotate logging keys periodically.
- Partition keys by environment or data domain.
- Restrict token references to security audits rather than general analytics.
- Avoid sharing references cross-tenant without justification.
- Avoid combining `token_ref` with `sub`/email/IP in the same record.
- Purge or aggregate once investigative purposes end.

## 12. Performance and Reliability

Reference identifiers shrink log sizes and storage costs compared to raw tokens or full claims. Still, ID generation, HMAC computation, and event export must be sized for load.

### 12.1. Computational Cost

- Request IDs and event IDs can use lightweight generators.
- Trace context is managed by instrumentation.
- HMAC-SHA-256 over a token is cheap compared to network calls or cryptographic validation, yet skip it when unnecessary.
- Never re-parse an entire JWT solely to log.
- Never decrypt a JWE solely to compute a token reference; fingerprinting the raw wire bytes suffices if policy demands it.

### 12.2. Prevent Logging from Degrading the Request Path

- Emit compact, size-bounded structured events.
- Use bounded queues/buffers.
- Set exporter timeouts.
- Never block JWT verification on synchronous log shipping.
- Enforce observable backpressure and drop policies.
- Never drop mandatory security audits silently; emit metrics/alerts when audit writes fail.

Distinguish routine telemetry from mandatory audit events. Traces may be sampled; critical security audits may require durable recording per policy. Never let sampling silently drop required security events.

### 12.3. When the Logging Pipeline Fails

Define fallback behavior by data type:

| Data Category | On Exporter Failure |
| --- | --- |
| Debug traces | May retry/drop per sampling and policy |
| Operational metrics | Bounded buffer/retry |
| Mandatory security audits | Use durable queue/outbox or persistent storage |
| Token references | Never fall back to logging raw tokens |
| Diagnostic payloads | Never route elsewhere to bypass exporter errors |

Never disable redaction just to recover logs during a pipeline outage.

## 13. Investigating JWT Events

An investigation can start from a request ID and expand to token references only if needed:

1. Obtain the request ID or event ID from the error report.
2. Locate corresponding redacted security events in logs.
3. Follow the trace ID across gateway and resource-service hops.
4. Inspect validation stage and failure code.
5. Check policy version, issuer profile, and audience profile.
6. If token replay is suspected, query `token_ref` inside restricted security audits.
7. Correlate timestamps, services, network context, and authorization outcomes.
8. If revocation is required, act through the official session/grant/token registry; never treat log references as credentials.
9. Document findings using event IDs and safe references.

~~~mermaid
flowchart TD
    A["Incident report / request ID"] --> B["Find redacted events"]
    B --> C["Open trace via trace ID"]
    C --> D["Inspect validation stage and failure code"]
    D --> E{"Need same-token correlation?"}
    E -- "No" --> H["Conclude by request/policy"]
    E -- "Yes" --> F["Look up token_ref in restricted security audit"]
    F --> G["Correlate events and session state"]
    G --> H
    H --> I["Record findings via safe event ID/reference"]
~~~

## 14. When Token References Leak or Are Abused

A token reference is not a bearer credential, yet it still reveals event linkability. If the HMAC logging key leaks, an attacker can fingerprint candidate tokens and locate matching log records.

Incident steps:

1. Identify which reference leaked: request ID, session reference, or token reference.
2. Check whether raw tokens or logging keys leaked alongside it.
3. If only references leaked, assess linkability and inferable metadata.
4. If the logging key leaked, rotate it and advance to a new key version.
5. Restrict access to logs holding affected references.
6. Audit downstream systems and exports that received the references.
7. If raw tokens also leaked, handle as credential exposure: revoke tokens/grants or sessions where supported.
8. Review access controls and how the data escaped.

Do not confuse rotating logging keys with revoking JWTs. Those keys serve separate purposes; changing the fingerprint key does not invalidate active access tokens.

## 15. Safe Reference Identifiers Implementation Checklist

### Identifier Design

- [ ] Every ID has a clear purpose and scope: request, trace, event, session, token, or decision.
- [ ] IDs contain no raw tokens, subjects, emails, tenants, or personal data.
- [ ] External request IDs are validated and kept separate from internal request IDs.
- [ ] Trace IDs/Span IDs are never used as credentials or security context.
- [ ] Token references are enabled only for explicit use cases.
- [ ] Token references are never accepted in `Authorization` headers.

### Token References and Keys

- [ ] Use HMAC-SHA-256 instead of plain hashes when token fingerprints are needed.
- [ ] Logging keys are isolated from signing, encryption, and client secrets.
- [ ] Domain separation and issuer namespacing are applied.
- [ ] Key versioning, rotation, and retention are enforced.
- [ ] Logging keys and raw tokens are never logged.
- [ ] Restrict who can query or recompute fingerprints.
- [ ] `token_ref` is never used as a user ID, revocation proof, or authorization credential.

### Logging and Tracing

- [ ] Redact `Authorization`, `Cookie`, token fields, and credentials at the source.
- [ ] Structured logging enforces field allowlists.
- [ ] Events log request ID, trace ID, failure code, and essential policy metadata.
- [ ] Never log full claims or exceptions containing tokens.
- [ ] Never put tokens or PII into trace baggage or span attributes.
- [ ] Metrics never use `token_ref`, request IDs, or subjects as labels.
- [ ] Mandatory audit events use durable delivery per policy.

### Privacy and Operations

- [ ] Read access to logs/references follows least privilege.
- [ ] Retention matches purpose and governance requirements.
- [ ] Key rotation and incident response cover logging keys.
- [ ] Canary tests verify raw tokens never appear in the pipeline.
- [ ] Redaction is never disabled during exporter failures.
- [ ] Investigation runbooks start with request IDs and use `token_ref` only when necessary.

## 16. Test Matrix

| Scenario | Expected Result |
| --- | --- |
| Request with `Authorization: Bearer` | Raw header never appears in logs/traces |
| Multiple services process one request | Internal request ID and trace ID link all events |
| Client sends oversized request ID or control chars | Gateway rejects or issues fresh internal ID per policy |
| Client sends request ID containing email/token | Value rejected or excluded from logs |
| Same token logged across events with `token_ref` enabled | Identical reference within same key version/issuer namespace |
| Identical token bytes under different issuer namespaces | Distinct references |
| Logging key rotated | Reference carries new version; old and new fingerprints not assumed equal |
| Logging key compromised | Rotated and lookup restricted; signing keys unaffected |
| Token reference sent as bearer credential | Resource server rejects |
| `jti` missing in optional token profile | Parser does not fabricate `jti`; events use request/event IDs |
| Identical `jti` across two issuers | Issuer namespace keeps identifiers separate |
| Trace baggage carries `Authorization` | Redaction/tests catch and strip before export |
| `token_ref` used as metric label | Schema/metric policy checks reject |
| Logging exporter fails | Never falls back to logging raw tokens |
| Canary raw token appears in log backend | Test fails and triggers alert |
| Security audit event retried | Event ID enables duplicate detection without tokens |

## 17. Real-World Scenarios

### Scenario A — Operations Team Searches Requests by Raw JWT

A team logs tokens to find every request using the same credential. Logs ship to an APM accessed by many groups.

**Lesson:** use request IDs/trace IDs for execution flows; enable HMAC `token_ref` only when credential correlation is genuinely needed.

### Scenario B — Client-Controlled Request ID

A client sends a long string containing an email and token in a correlation header. The gateway logs it verbatim.

**Lesson:** validate external IDs, cap length/charset, and generate system-controlled internal request IDs.

### Scenario C — Using SHA-256(raw token) as Token Reference

Logs store plain token hashes. Someone possessing logs and candidate tokens recomputes hashes to match events.

**Lesson:** use HMAC with a dedicated logging key when fingerprints are needed; unkeyed hashes do not protect well against candidate matching.

### Scenario D — Token Reference Reused Too Long

One stable fingerprint is logged across all systems for years. Readers can correlate the same credential's activity across services indefinitely.

**Lesson:** rotate keys, bound scope and retention, and avoid enabling `token_ref` on every event.

### Scenario E — Trace Baggage Carries Access Token

A service puts `Authorization` into baggage so downstreams can read it. Traces are exported to vendors and archives.

**Lesson:** trace context carries only correlation metadata; credentials travel via protected request channels and must never enter telemetry.

### Scenario F — Logging Pipeline Fails and Raw Requests Are Dumped

An exporter goes offline. A fallback branch dumps complete request objects to avoid losing data.

**Lesson:** fallbacks must never disable redaction; use bounded buffers/durable queues for audits per policy.

## 18. Self-Check

| Question | Answer |
| --- | --- |
| Are raw JWTs needed to correlate logs across gateway and resource services? | **No.** Request IDs and trace IDs usually suffice. |
| Is a token reference a substitute credential? | **No.** It is strictly a pseudonymous identifier for log correlation. |
| When should token references be generated? | Only when investigating the same token across multiple events and request/trace IDs do not suffice. |
| Why is HMAC better than plain hashing for fingerprints? | HMAC uses a dedicated secret key so log readers cannot compute references for candidate tokens. |
| Should signing keys be used to generate token references? | **No.** Use a dedicated logging key. |
| Can `jti` replace request IDs? | **No.** `jti` identifies a token; request ID identifies one request. |
| Should `token_ref` be a metric label? | **No.** High cardinality and linkability risk. |
| Should trace baggage hold access tokens? | **No.** Trace context is not security context. |
| Does rotating the logging key revoke JWTs? | **No.** Both keys serve distinct purposes. |
| Can a token reference serve as authorization proof? | **No.** Authorization requires verified credentials and policies. |

## 19. Takeaways

- Never log raw JWTs or bearer credentials for observability.
- Use request IDs, trace IDs, span IDs, and event IDs to correlate requests, workflows, and events.
- Use token references only when correlating the same credential is necessary; govern them as sensitive pseudonymous data.
- When fingerprints are needed, use HMAC-SHA-256 with a dedicated logging key, domain separation, and issuer namespacing.
- Never use plain hashes, signing keys, or encryption keys to build token references.
- Keep token references distinct from `jti`, `sid`, `sub`, request IDs, and session references.
- Never place tokens or PII in trace baggage, span attributes, or metric labels.
- Structured logging should enforce allowlists, failure codes, and minimal policy metadata.
- Rotating logging keys does not replace token revocation; exposed raw tokens still require credential incident response.
- Test the entire pipeline—application, gateway, collector, APM, and archive—to confirm raw tokens never appear.

### Standards and Reference Documents

- [RFC 7519 – JSON Web Token (JWT), jti Claim](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 2104 – HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104)
- [FIPS 198-1 – The Keyed-Hash Message Authentication Code (HMAC)](https://csrc.nist.gov/pubs/fips/198-1/final)
- [W3C Trace Context](https://www.w3.org/TR/trace-context/)
- [W3C Baggage](https://www.w3.org/TR/baggage/)
- [OpenTelemetry – Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
