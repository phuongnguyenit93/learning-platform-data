# Auditing Access Token Usage

In OAuth 2.0 and OpenID Connect (OIDC) systems, **auditing access token usage** is the controlled recording of how access tokens are issued, presented, and used to access resources. An audit trail answers the questions: which token was used, by which client or subject, at which service, to perform which action, at what time, what authorization decision was made, and what the final outcome was.

An access token is a bearer credential or a sender-constrained credential. Therefore, auditing must provide sufficient evidence to investigate token usage without creating another store where tokens can be stolen. The system must record verified metadata and identify tokens safely; never log verbatim access tokens, refresh tokens, or `Authorization` headers.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, usage auditing connects token issuance, claim verification, scope, audience, storage, and revocation with actual activity at resource servers. It also supports access control, incident investigation, proving policy enforcement, and meeting audit requirements within applicable legal scopes.

## 1. What Is Auditing Access Token Usage?

Auditing access token usage is a structured set of security events recording token issuance, usage, and related decisions. A good audit record indicates:

- **Who or which component:** user subject, service account, OAuth client, and representative actor if present.
- **Which token context:** verified issuer, token type, audience/resource, and verified scopes.
- **When:** when the event occurred and when the system observed the event.
- **Where:** service, route, or accessed resource type.
- **What:** business action or operation group requested.
- **Which decision:** whether the token was valid, whether policy allowed or denied, and a standardized reason code.
- **What outcome:** request denied, operation completed, failed, or unknown.
- **Investigation links:** event ID, request ID, trace ID, and policy version.

An audit trail may include multiple event types:

| Event | Origin | Purpose |
|---|---|---|
| `access_token.issued` | Authorization server | Record which client/subject, audience, and scopes received the token. |
| `access_token.presented` | API gateway/resource server | Record that a token was presented in a request. |
| `access_token.validation_failed` | Authentication middleware | Record token rejection due to signature, issuer, audience, expiry, or status. |
| `access_token.authorization_denied` | Authorization layer | Record a valid token lacking sufficient permissions or denied by policy. |
| `access_token.resource_accessed` | Resource server/business service | Record resource access actions and business outcomes. |
| `access_token.introspected` | Authorization server/introspection service | Record status checks for opaque tokens or policy-checked tokens. |
| `access_token.revoked` | Authorization server | Record revocation of a token or grant. |
| `access_token.exchange_issued` | Authorization server | Record new tokens issued via Token Exchange and delegation relationships. |

Not every system needs to emit every event type. Identify the source of truth and audit requirements before selecting capture scope. For example, resource servers are the right source for recording token usage against APIs; authorization servers are the right source for recording token issuance or revocation.

## 2. Distinguishing Audit Logs, Application Logs, Metrics, and Traces

Different types of telemetry answer different questions:

| Data Type | Primary Question | Characteristics |
|---|---|---|
| Audit log | Who accessed or performed which action, under which decision? | Structured, authoritative origin, requires integrity, retention, and retrievability. |
| Application log | What did the application process and what errors occurred? | Useful for debugging; may contain detailed technical info, but secrets must be redacted. |
| Metric | How often do events occur and what are the trends? | Time-aggregated, low cardinality, does not store per-token/per-request history. |
| Trace | Which services did a request traverse and how long did it take? | Links spans in a flow; not complete evidence for every access. |

Do not use metrics or traces in place of audit logs when audit requirements demand per-access accountability. Metrics may aggregate 1,000 requests into a single time series; traces may be sampled. Audits require dedicated coverage policies and must not silently sample events that are required to be retained.

A single request may generate an audit event, a metric increment, and a trace span. These records should link via request/trace IDs, while each data type keeps its intended purpose and access controls.

## 3. Fields That Should Appear in an Audit Event

An audit schema should be versioned so it can evolve over time without breaking readability of historical data.

### Event Identification Group

- `event_id`: unique ID for deduplication and lookup.
- `event_type`: event category such as `access_token.presented` or `access_token.authorization_denied`.
- `schema_version`: schema version.
- `event_time`: UTC timestamp when the event occurred.
- `observed_time`: timestamp when the collector or audit store received the event.
- `producer`: service emitting the event.
- `environment`: dev, staging, or production.

### Principal and Client Group

- `issuer`: authorization server that issued the token, if verified.
- `client_id`: OAuth client identified from a verified token or trusted grant.
- `subject_ref`: subject reference pseudonymized per policy.
- `actor_ref`: representative actor/service if delegation or on-behalf-of applies.
- `tenant_ref`: verified tenant context, recorded only when needed and access-controlled.

`sub` is not always a human user. With Client Credentials Grant, the subject may be a service account or client principal. In Token Exchange, subject and actor can differ. The audit schema must distinguish both roles rather than always calling `sub` a user.

### Token and Authorization Context Group

- `token_type`: JWT access token, opaque access token, or standardized type.
- `token_ref`: pseudonymous fingerprint/reference of the token, never the raw token.
- `audience`: verified target resource or API.
- `scope`: relevant scopes for the decision, following minimal retention policy.
- `issued_at` and `expires_at`: token timestamps if verified and needed for investigation.
- `token_status`: `valid`, `expired`, `revoked`, `inactive`, or `invalid` per validation outcome.
- `validation_reason`: standardized reason code if validation failed.

For JWTs, use claims only after signature and required validation checks succeed. For opaque tokens, obtain metadata from an authenticated introspection response or trusted token registry. Never decode an unverified JWT and log `sub`, `client_id`, `aud`, or `scope` from an untrusted payload into audit records as verified facts.

### Request and Resource Group

- `service`: resource server or gateway handling the request.
- `http_method`: normalized method.
- `route`: route template, e.g., `/api/accounts/{accountId}`.
- `resource_type`: resource category such as `account`, `invoice`, or `inventory item`.
- `action`: business action such as `read`, `create`, `update`, `delete`, or `export`.
- `resource_ref`: minimized/pseudonymized resource reference if needed.
- `request_id` and `trace_id`: links to logs/traces.
- `source_context`: necessary origin information such as network zone or client application; consider personal data implications.

### Decision and Outcome Group

- `authentication_result`: `valid`, `invalid`, or `not_evaluated`.
- `authorization_decision`: `allow` or `deny`.
- `decision_reason`: bounded reason code, e.g., `INSUFFICIENT_SCOPE`, `TENANT_INACTIVE`.
- `policy_id` and `policy_version`: policy that produced the decision.
- `http_status`: final API HTTP status if applicable.
- `operation_result`: `succeeded`, `failed`, or `unknown`.
- `error_class`: standardized error category, not arbitrary exception messages.

Do not conflate `authorization_decision=allow` with `operation_result=succeeded`. A request may be allowed while a database timeout causes the operation to fail. Audits should separate permission decisions from execution outcomes.

## 4. Audit Event Examples

Example of an authenticated and authorized resource read request:

```json
{
  "event_id": "evt-01J8Y6M2K7",
  "event_type": "access_token.resource_accessed",
  "schema_version": "1.0",
  "event_time": "2026-11-23T10:30:12.481Z",
  "observed_time": "2026-11-23T10:30:12.493Z",
  "producer": "accounts-api",
  "environment": "production",
  "identity": {
    "issuer": "https://auth.example.com",
    "client_id": "web-portal",
    "subject_ref": "subref:v3:7c9a...",
    "tenant_ref": "tenantref:v2:19bd..."
  },
  "token": {
    "type": "jwt_access_token",
    "token_ref": "hmac-sha256:v2:8f3d...",
    "audience": ["accounts-api"],
    "scope": ["accounts.read"],
    "issued_at": "2026-11-23T10:25:00Z",
    "expires_at": "2026-11-23T10:35:00Z",
    "status": "valid"
  },
  "request": {
    "request_id": "req-7a19",
    "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
    "service": "accounts-api",
    "method": "GET",
    "route": "/api/accounts/{accountId}",
    "resource_type": "account",
    "action": "read"
  },
  "decision": {
    "authentication_result": "valid",
    "authorization_decision": "allow",
    "decision_reason": "SCOPE_AND_POLICY_MATCH",
    "policy_id": "account-read-policy",
    "policy_version": "17"
  },
  "result": {
    "http_status": 200,
    "operation_result": "succeeded"
  }
}
```

The IDs, fingerprints, and timestamps above are illustrative data only. In practice, schemas may be flat or nested depending on the logging platform; what matters is stable field semantics and minimized data.

Example of a request denied because the token lacks scope:

```json
{
  "event_id": "evt-01J8Y6N8A1",
  "event_type": "access_token.authorization_denied",
  "schema_version": "1.0",
  "event_time": "2026-11-23T10:31:02.105Z",
  "producer": "payments-api",
  "identity": {
    "issuer": "https://auth.example.com",
    "client_id": "reporting-client",
    "subject_ref": "subref:v3:7c9a..."
  },
  "token": {
    "type": "opaque_access_token",
    "token_ref": "hmac-sha256:v2:51a0...",
    "audience": ["payments-api"],
    "scope": ["payments.read"],
    "status": "valid"
  },
  "request": {
    "service": "payments-api",
    "method": "POST",
    "route": "/api/payments/{paymentId}/refund",
    "resource_type": "payment",
    "action": "refund"
  },
  "decision": {
    "authentication_result": "valid",
    "authorization_decision": "deny",
    "decision_reason": "INSUFFICIENT_SCOPE",
    "required_scope": ["payments.refund"]
  },
  "result": {
    "http_status": 403,
    "operation_result": "not_executed"
  }
}
```

For invalid tokens, do not record unverified claims as real identities. Record only the validation result and reason code. If presentations of the same invalid token must be correlated, compute an HMAC fingerprint from the received string without storing the original string, per approved policy.

## 5. Never Log Access Tokens and Secrets in Audit Logs

An access token is a bearer credential: anyone possessing it can use it within its permissions and lifetime. Logging raw tokens turns the logging system into a second credential store—often accessible to more people and systems than the resource server itself.

Never log:

- `Authorization: Bearer ...` headers or tokens in cookies.
- Raw JWTs, opaque access tokens, or refresh tokens.
- Authorization codes, PKCE verifiers, or client assertions.
- Client secrets, private keys, private certificate material, or session secrets.
- Full request/response bodies if they may contain credentials or personal data.
- Exception messages containing unredacted URLs, headers, or bodies.

Do not mask tokens by logging just the last few characters if those values can still enable unintended identification or correlation. Use a clearly designed reference mechanism.

### Token Fingerprints Using HMAC

To determine whether multiple requests used the same token, compute a fingerprint via HMAC-SHA-256 with a dedicated audit key:

```text
token_ref = HMAC-SHA-256(audit_fingerprint_key, raw_access_token)
```

Store only a truncated fingerprint in an agreed format alongside the key version, such as `hmac-sha256:v2`. Never store `raw_access_token` or the HMAC key inside audit events.

HMAC provides useful properties:

- The same token under the same key version produces the same fingerprint for event correlation.
- Someone with only the audit log cannot compute the fingerprint for a guessed token without the HMAC key.
- Keys and fingerprint versions can be rotated on schedule.

A fingerprint is still linkable credential activity data and must be protected as pseudonymous data. Restrict who can query by fingerprint, retention duration, and permitted purposes. Do not share one HMAC key across multiple environments or unrelated purposes.

For JWTs with `jti`, a pseudonymized reference may be stored if lookup by token ID is needed. `jti` is not a secret replacing the token, yet it can still link activities and should not be exposed unnecessarily. For opaque tokens without a readable `jti`, HMAC fingerprinting offers a consistent option.

## 6. Verify Claims Before Recording Audit Events

Audit events must distinguish verified data from caller-supplied data.

For JWT access tokens, before recording claims into trusted fields, the resource server must perform checks matching the token profile:

1. Verify token structure and confirm the signing algorithm is in the allowlist.
2. Verify the signature using a trusted public key from the configured issuer/JWKS.
3. Verify `iss` matches a trusted issuer.
4. Verify `aud` contains the resource server or a permitted audience.
5. Verify `exp`, `nbf`, and required time bounds.
6. Verify token type/profile to avoid mistakenly accepting an ID token as an access token.
7. Read `scope`, `client_id`, `sub`, and required claims only after token validation succeeds.
8. Apply authorization policy for the specific resource and action.

For opaque tokens, the resource server retrieves metadata from an authenticated introspection response and checks `active`. If introspection times out or returns malformed data, log a dependency failure; do not mark the token `invalid` without a verification result.

Never take tenant IDs, user IDs, or roles from client headers/query parameters and log them in verified identity fields. If caller-requested values must be logged for investigation, name them separately—such as `requested_tenant_ref`—and clearly mark them as untrusted input.

## 7. Recording Stages Across the Token Lifecycle

A complete audit trail can track a token from issuance until it can no longer be accepted.

### Token Issuance

The authorization server can record `access_token.issued` with:

- Verified issuer and authenticated client;
- Subject or service principal per the grant;
- Granted audience/resource and scope;
- Token type, `issued_at`, `expires_at`;
- Grant type and request/correlation ID;
- Relevant policy, consent, or delegation outcome.

Do not log raw token responses. If issued via Token Exchange, also log the subject/actor relationship and new audience/scope at the granularity needed to investigate delegation.

### Token Presentation at the Resource Server

Resource servers record `access_token.presented` or equivalent outcome events. Events should reflect:

- Whether token verification succeeded;
- Who the verified client/subject is;
- Whether the token matched the audience;
- Which route, resource type, and action the request targeted;
- Whether the authorization decision was `allow` or `deny`;
- Reason code if denied.

If an application emits both a `presented` event and a `resource_accessed` event, establish conventions distinguishing token receipt from actual execution of the business action. A `presented` event must not be interpreted as data having been successfully read or modified.

### Introspection and Revocation

For opaque tokens or architectures using introspection, status check events and `active` outcomes can be logged. When a token is revoked, the authorization server records a revocation event with the token reference, grant/client context, standardized reason, and timestamp.

Do not generate fake revocation events simply because a token expired naturally. Expiration and early revocation are distinct events.

### Refresh and Token Exchange

Refresh tokens are not access tokens. If audits must track refreshes, record separate events such as `refresh_token.used`, `refresh_token.rotated`, or `refresh_token.reuse_detected`; never log the original refresh token.

Token Exchange mints a new token whose audience/scope and delegation relationship may differ from the source token. Audits should preserve the link between the subject token context, actor, and new token via safe references, clearly recording which resource the new token was issued for.

## 8. Tracking Access Decisions and Business Outcomes

A useful audit record must show whether the action actually occurred. Distinguish at least three layers:

| Layer | Example | Question Answered |
|---|---|---|
| Authentication | JWT signature valid, token active | Was the credential accepted? |
| Authorization | Scope and policy permit read | Was the principal permitted to perform the action? |
| Resource operation | Database returned record successfully | Did the actual operation succeed or fail? |

Examples:

- Valid token, right scope, but database timeout: authentication valid, authorization allow, operation failed.
- Valid token, missing scope: authentication valid, authorization deny, operation not executed.
- Invalid JWT signature: authentication invalid, authorization not evaluated, operation not executed.

If an API returns `200` while the business operation is merely queued, the audit should record status `accepted` or `queued` instead of `completed`. When the worker finishes, a separate event records the final outcome. This prevents audit trails from claiming an operation completed when it was only accepted.

## 9. Correlating Audits, Traces, and Requests

An incident can traverse an API gateway, multiple resource servers, and downstream services. Joining events requires stable correlation IDs, but never use credentials as IDs.

Commonly useful fields:

- `event_id`: unique identifier per audit event.
- `request_id`: request identifier at a service or gateway.
- `trace_id`: links distributed traces.
- `correlation_id`: links a business flow across multiple requests.
- `parent_event_id`: links an event triggered by a prior event, if applicable.
- `token_ref`: pseudonymous fingerprint to correlate uses of the same token.
- `grant_ref`: grant or authorization transaction reference if needed.

Never use access tokens, refresh tokens, `Authorization` headers, or client secrets as correlation IDs. Do not place `request_id`, `trace_id`, or `token_ref` into high-cardinality metric labels.

### Time Synchronization

Audits require sufficiently accurate clocks to reconstruct event ordering. Services should synchronize clocks via trusted time sources, store timestamps in UTC, and capture both:

- `event_time`: when the producer generated the event;
- `observed_time`: when the audit collector received the event.

The delta between the two timestamps highlights queue delay or collector lag. When services experience clock skew, do not rely solely on timestamps to infer causal order; use event relationships, sequences/versions, or trace context where available.

## 10. Auditing in Multi-Tenant Architectures

In multi-tenant SaaS, access tokens often contain or bind to tenant context. Audits must prove which tenant a request executed under and avoid misrecording caller-asserted tenants.

Principles:

- Obtain tenant context from verified claims or trusted server-side mappings.
- Match the token's tenant against the accessed resource's tenant.
- Log pseudonymized tenant references or IDs per audit policy.
- Explicitly log tenant context mismatches or inactive tenants with dedicated reason codes.
- Enforce audit query boundaries so tenant administrators can view only data within their authorized scope.
- Never allow callers to alter audit API tenant filters to read another tenant's logs.

One user can belong to multiple tenants. Audits must log the tenant context of the specific request rather than assuming a user has a single default tenant. With Token Exchange, distinguish the tenant contexts of the subject, actor, and target resource if they differ.

### Example: Detecting Cross-Tenant Access

If a token is issued for `tenant-A` but a request accesses a resource in `tenant-B`, the resource server must deny per policy. The audit event should record:

- Verified tenant context;
- Requested tenant/resource context;
- Reason `TENANT_CONTEXT_MISMATCH`;
- Decision `deny`;
- Route/action and correlation ID.

Do not log full resource data or other tenants' user details solely to explain the denial reason.

## 11. Protecting Audit Trail Integrity and Availability

Audit logs have value only when privileged users cannot silently alter or delete history. Design protections from event creation through storage and retrieval.

### Collection and Storage

- Transmit events over encrypted and authenticated channels between producers and collectors.
- Separate permissions for write, read, export, and retention administration.
- Use append-only or immutable/WORM storage where required by audit demands.
- Separate audit store administration permissions from administration permissions of the audited application.
- Encrypt data in transit and at rest.
- Protect backups, replicas, and exports to the same standard as the primary audit store.
- Detect missing, duplicate, or out-of-order events.

### Integrity Verification

Depending on risk level, mechanisms include:

- Hash chaining across batches/events.
- Digital signatures on audit batches or periodic manifests.
- Storage retention locks / immutable buckets.
- Signed checkpoints stored in an independent system.
- Periodic checksum verification and backup restore testing.

A simple hash chain can be represented as:

```text
H0 = trusted_initial_checkpoint
Hn = SHA-256(Hn-1 || canonicalize(event_n))
```

This is an illustrative model. Hash chaining detects tampering only when checkpoints or hash values are independently protected; if an attacker can modify all logs and recompute the entire chain, this mechanism alone is insufficient. Checkpoints can be signed on schedule and stored in a separate trust domain.

### Handling Unavailable Audit Sinks

If the audit collector or storage fails, the system needs a policy matched to sensitivity:

- For sensitive actions or synchronous audit mandates, reject the operation if audit cannot be recorded safely.
- For ordinary requests, write to a bounded durable local buffer or message queue and retry when the sink recovers.
- Never buffer events unboundedly in memory or retry endlessly to the point of resource exhaustion.
- Emit metrics/alerts when buffers grow, events drop, or delivery lag exceeds thresholds.
- If events must be dropped, record an audit-gap incident on an independent channel with a remediation workflow.

No single fail-open or fail-closed choice fits every system. Policy must weigh action classification, compliance mandates, risk level, and buffering capacity. Never silently ignore audit failures for events required to be retained.

### Transactional Outbox

When a business operation and an audit event must be consistent, use a transactional outbox: write business data and an outbox record within the same transaction, then have a worker read the outbox and forward events to the audit pipeline. Consumers must be idempotent on `event_id` because delivery may repeat.

An outbox prevents data from changing without an audit event if the process crashes between steps. For read-only access, use a durable audit buffer or synchronous pipeline as required, since not every read request has a data transaction to attach an outbox row to.

## 12. Privacy, Data Minimization, and Retention

Audit logs can contain user identifiers, tenants, clients, IPs, or access history. Even without raw tokens, this data can be sensitive and link an individual to behavior.

Apply these principles:

1. Record only fields needed for audit purposes, security investigation, or legal obligations.
2. Prefer pseudonymous subject references over emails, full names, or usernames when not needed.
3. Log IPs, user agents, or network locations only with a clear purpose and appropriate retention.
4. Do not log request bodies by default; if required, log only reviewed allowlisted fields.
5. Enforce role-based and tenant-boundary access controls; sensitive audit queries/exports should themselves be audited.
6. Set retention based on regulations, contracts, data types, and purposes; do not retain indefinitely by default.
7. Maintain processes for legal holds, exports, and deletion/anonymization once permitted retention expires.

Audit retention periods do not have one universal number across all countries, industries, and data types. System owners must define periods based on legal obligations, internal policy, contracts, and investigative needs. When a legal hold applies, document the reason and approver.

Pseudonymization is not anonymization. If the system can map `subject_ref` back to a user, the data still requires protection as personal data. Deletion of HMAC keys or mapping tables also requires governance so audit capabilities are not destroyed during active legal holds.

## 13. Who Can Access Audit Logs?

Audit trails often hold sensitive behavioral and access data. Do not allow every developer or tenant admin to read all production logs.

Reference authorization model:

| Role | Appropriate Permissions |
|---|---|
| Security auditor | Read and query events within approved audit scope; cannot modify/delete original logs. |
| Incident responder | Access data needed for an incident, time-bound and audited. |
| Tenant administrator | View only audits belonging to their authorized tenant and functions. |
| Application operator | View pipeline/health status and minimized technical logs; no default access to full identity data. |
| Audit platform administrator | Administer storage/pipelines under separation of duties; admin actions logged in a separate trust domain. |
| Compliance officer | Retrieve reports within approved legal scope and purpose. |

Apply least privilege, MFA for administrative access, approval for bulk exports, session timeouts, and periodic access reviews. Reading, searching, exporting, modifying retention, or placing legal holds may also require dedicated audit events.

## 14. Event Analysis and Anomaly Detection

Auditing access token usage helps detect many risk patterns. Do not alert on a single isolated event; combine baselines, context, and multiple signals.

### Stolen or Replayed Tokens

Indicators may include:

- The same `token_ref` appearing from vastly different network contexts within a short window.
- A token used concurrently from clients/devices inconsistent with operational patterns.
- A token continuing to be presented after recorded revocation.
- Unusual spikes in request rate or sensitive actions with the same token reference.
- Sender-constrained tokens failing proof/certificate binding checks.

Different IP addresses alone do not prove token theft; mobile networks, NAT, proxies, and roaming can change source addresses. Evaluate alongside timing, device, client, audience, behavior, and action sensitivity.

### Unusual Scope and Audience

- A client that normally calls only `inventory.read` suddenly uses administrative scopes.
- A token with an inappropriate audience is sent to multiple APIs.
- Token Exchange produces downstream audiences outside approved delegation patterns.
- A client begins accessing resource types it has never used before.

### Access After Revocation or Disablement

- A token reference keeps appearing after revocation time.
- A disabled client continues calling APIs or attempting refreshes/exchanges.
- An inactive tenant/membership still has old tokens accepted.
- Resource servers missed invalidation events or hold stale status caches.

### Cross-Tenant Access Behavior

- Tenant context in the token differs from the resource's tenant.
- A subject accesses an unusual number of tenants compared to granted memberships.
- Repeated requests denied with `TENANT_CONTEXT_MISMATCH`.

### Avoid Turning Audits into Excessive Profiling

Anomaly detection must have a clear security purpose, transparent criteria, restricted access, and false-positive handling processes. Do not infer malicious intent solely from country, IP, or a single 401/403 response. Limit location/device data to what is strictly necessary.

## 15. Audit Reporting and Querying

Audit APIs or query tools must support filtering by time, service, client, subject reference, token reference, audience, action, decision, and reason code. Filters must be enforced server-side; never trust caller-supplied tenant or client filters.

Example logical query:

```sql
SELECT
    event_time,
    service,
    client_id,
    subject_ref,
    audience,
    action,
    authorization_decision,
    decision_reason,
    http_status
FROM access_token_audit
WHERE event_time >= :from_time
  AND event_time < :to_time
  AND token_ref = :token_ref
ORDER BY event_time ASC;
```

The query above is illustrative. Enforce bounded time ranges, pagination, access control on `subject_ref`/`token_ref`, and audit logging of queries for highly sensitive data. Do not provide search endpoints that let users probe for tokens using raw tokens.

A compliance report can summarize:

- Number of access token presentations by service and resource type.
- Number of authentication failures by reason code.
- Number of authorization denials by policy.
- Tokens used after revocation or after client/tenant disablement.
- Accesses to sensitive resources.
- Audit pipeline delay, dropped events, and retention periods.
- Who accessed or exported audit data.

## 16. Audit Event Quality Controls

Audit events should be tested like any other part of the security system.

- **Schema validation:** verify required fields, data types, enums, and `schema_version`.
- **Identity provenance:** confirm which fields come from verified tokens, introspection, client registries, or request context.
- **Completeness:** ensure sensitive routes and critical grant flows emit events.
- **Uniqueness/idempotency:** unique `event_id`; consumers handle duplicate events safely.
- **Ordering:** record `event_time` and `observed_time`; do not assume message buses preserve global ordering.
- **Delivery:** measure queue lag, retries, dead-letter queues, and event drops.
- **Integrity:** verify immutable storage, signatures/checkpoints, and backups.
- **Privacy:** automatically detect tokens/headers/secrets in payloads and reject or redact.
- **Access control:** verify users can view only their authorized audit scope.
- **Retention:** verify lifecycle policies, legal holds, and deletion workflows.

Run periodic tests with valid tokens, expired tokens, wrong-audience tokens, insufficient scopes, revoked tokens, disabled clients, inactive tenants, and introspection failures. Each test verifies the event has the right reason, identity provenance, decision, and no raw credentials.

## 17. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Logging verbatim access tokens | Logs become a replayable bearer credential store. | Log only HMAC token fingerprints or safe references. |
| Logging full Authorization headers | Credentials appear in application, proxy, and SIEM logs. | Redact headers at all layers; allowlist audit fields. |
| Logging claims before verifying JWTs | Attackers can inject spoofed subjects/clients/audiences into audits. | Mark claims verified only after validation succeeds. |
| Assuming `sub` is always a human user | Misattributes actors for client credentials or delegation. | Distinguish subject, client, and actor. |
| Merging authorization allow with operation success | Reports claim operations succeeded despite database/worker failures. | Record decisions and operation outcomes separately. |
| Logging only 401/403 without reasons | Hard to distinguish invalid tokens, missing scopes, and inactive tenants. | Use bounded, standardized reason codes. |
| Sampling mandatory audit events | Loses evidence for some access events. | Define coverage; never sample mandatory events. |
| Using traces/metrics instead of audits | Traces may sample; metrics lack per-access detail. | Maintain a separate audit store as required. |
| Not auditing denied tokens | Misses signs of attack, replay, or misconfiguration. | Log validation/authorization failure events with safe data. |
| Storing unnecessary raw user IDs/emails | Increases privacy risk and sensitive data scope. | Pseudonymize and apply data minimization. |
| Not protecting the audit store | Logs can be altered/deleted by application operators. | Append-only/immutable storage, separation of duties, integrity checkpoints. |
| Not monitoring audit pipeline drops | Event loss goes undetected. | Monitor delivery lag, retries, dead-letter queues, and audit gaps. |
| Unbounded retention | Keeps data too long or fails obligations. | Set approved retention, legal hold, and deletion policies. |

## 18. Scenario Testing Matrix

| Scenario | Expected Audit Event |
|---|---|
| Valid JWT, correct audience/scope, resource read succeeds | Access decision allow and operation succeeded events; safe token reference included. |
| Invalid JWT signature | Validation failed with reason `INVALID_SIGNATURE`; no unverified claims logged. |
| Expired JWT | Validation failed with reason `TOKEN_EXPIRED`. |
| Wrong JWT issuer/audience | Validation failed with corresponding reason; action not executed. |
| Opaque token introspection `active=false` | Validation failed/inactive; not logged as dependency error. |
| Introspection timeout | Dependency failure; do not conclude token is invalid. |
| Valid token lacking scope | Authentication valid, authorization deny `INSUFFICIENT_SCOPE`, operation not executed. |
| Tenant context mismatch | Authorization deny `TENANT_CONTEXT_MISMATCH`; no other-tenant data leaked. |
| Revoked token presented | Record token status/revocation context and reject request; flag propagation gap if present. |
| Token Exchange succeeds | Record client, subject/actor context, new audience/scope, and new token reference. |
| Client credentials token used by service | Distinguish service principal/client from user subject. |
| Request allowed but database times out | Authorization allow, operation failed; do not log succeeded. |
| Audit sink temporarily unavailable | Durable buffer or policy block; detect delivery lag/gaps per design. |
| Duplicate event delivery | Consumer idempotent; no duplicate business records. |
| Audit user exports data | Record audit access/export event with actor, scope, and timestamp. |

Tests should assert schema, field provenance, event counts, correlation IDs, and absence of sensitive content. Automated checks can scan audit payloads for JWT patterns, Bearer headers, refresh tokens, or client secrets to prevent credential leaks.

## 19. Implementation Checklist

**Event Sources and Content**

- Identify events to record at authorization server, gateway, resource server, and workers.
- Distinguish token issuance, token presentation, authentication, authorization, and operation result.
- Include schema version, event ID, event time, producer, and standardized reason codes.
- Record claims only from verified tokens or metadata from trusted sources.
- Distinguish user subject, client principal, and delegation actor.

**Credential and Data Protection**

- Never log raw access tokens, refresh tokens, authorization headers, or client secrets.
- Use HMAC token fingerprints if event correlation is needed; manage keys separately with versioning.
- Pseudonymize subject/tenant/resource references where appropriate.
- Control high-cardinality labels and fields.
- Define clear access control, retention, legal hold, and deletion policies.

**Integrity and Operations**

- Transmit events over authenticated and encrypted channels.
- Use append-only/immutable storage when required.
- Maintain integrity checkpoints, backups, and recovery tests.
- Implement durable buffers/outbox, bounded retries, and dead-letter handling.
- Monitor event drops, queue lag, duplicates, and audit gaps.
- Audit reads, searches, exports, and audit policy changes.

**Testing and Detection**

- Test valid, expired, invalid, revoked, insufficient scope, and dependency failure cases.
- Test client/tenant disablement, Token Exchange, and multi-tenant isolation.
- Verify no unverified claims or raw credentials are logged.
- Verify allow/deny events remain separate from operation outcomes.
- Maintain use cases detecting replay, post-revocation token usage, and cross-tenant access.

## 20. Conclusion

Auditing access token usage produces structured evidence of how tokens are issued, presented, verified, and used to access resources. An audit trail has value when it accurately captures the client, subject, actor, audience, scope, action, decision, and outcome while correlating services across a request or business flow.

The single most critical principle is protecting credentials inside the audit system itself: never log raw tokens, use only safe fingerprints/references, never trust claims prior to verification, and minimize personal data by purpose. Combining stable schemas, durable event delivery, tamper-resistant storage, governed retention, and thorough testing allows audits to support security investigations and compliance without adding risk to the token lifecycle.

## References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting bearer access tokens and resource authentication errors.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, scopes, clients, and the token endpoint.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking tokens and handling related tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking token status via introspection.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): subject tokens, actor tokens, and tokens issued via exchange.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile and related claims.
- [NIST SP 800-92 — Guide to Computer Security Log Management](https://csrc.nist.gov/pubs/sp/800/92/final): security log management, storage, protection, and analysis.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): logging practices, data not to log, and log protection.
