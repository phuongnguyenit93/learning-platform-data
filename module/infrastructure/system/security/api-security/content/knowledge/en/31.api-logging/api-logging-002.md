# Logging endpoint, method, actor, object, and tenant

When an API request is wrongly denied, a user reads another tenant's data, or a service performs an unauthorized action, operations teams need to answer: which endpoint did the request hit, which HTTP method did it use, who executed it, which object was affected, and which tenant did it belong to. If logs only contain a line like `POST /api/data returned 403`, investigations typically lack enough data to distinguish user, service, object, and tenant scope. Conversely, logging all headers and request bodies can inadvertently store access tokens, personal data, or sensitive business data.

API logging must record security context in a clear structure. Endpoint and method indicate the API surface called; actor indicates the verified identity of the caller; object indicates the resource accessed; tenant indicates the data boundary; action and outcome indicate the actual decision. These fields must come from trusted sources, be normalized, and be protected under data policies.

In API Security, logs do not replace authorization and should not determine access permissions. Logs provide evidence for monitoring, investigation, abuse detection, and auditing. Allow/deny decisions must still be enforced on the request path; logs should accurately reflect those decisions without exposing secrets.

After this lesson, readers can:

- Design structured log events for endpoint, method, actor, object, and tenant.
- Distinguish direct actor, subject/end user, client application, and service identity.
- Log route templates instead of paths containing actual IDs.
- Extract object IDs and tenant IDs from verified context rather than trusting caller-declared data.
- Log action, authorization decision, status, outcome, and correlation ID.
- Redact tokens, secrets, payloads, and personal data from logs.
- Propagate context safely across gateways, services, queues, and background workers.
- Test logging for successful, denied, cross-tenant, and system-error requests.

## 1. Why log endpoint, method, actor, object, and tenant?

An API request involves multiple dimensions of context. Logging only the URL or status code is insufficient to reconstruct a security event.

| Field | Question answered | Example |
|---|---|---|
| Endpoint | Which route/API was called? | `/api/orders/{orderId}` |
| Method | Which HTTP method did the request use? | `GET`, `PATCH`, `POST` |
| Actor | Which identity directly sent the request? | `user`, `service`, `api_client` |
| Subject | On whose behalf is the action performed? | `user-482` |
| Object | Which resource was read/modified? | `order`, ID `ord-93` |
| Tenant | Which tenant scope do the resource and action belong to? | `tenant-17` |
| Action | What is the business meaning? | `order.read`, `invoice.refund` |
| Outcome | Was the action allowed, denied, or failed? | `allowed`, `denied`, `error` |

For example, two requests calling `GET /api/orders/{orderId}` can have different outcomes:

- User A reads an order belonging to tenant A and is allowed.
- User B guesses an order ID in tenant A and is denied.

If logs only record endpoint, method, and status, security teams cannot easily tell valid access apart from object enumeration. With actor, object, tenant, authorization outcome, and request ID, the event can be analyzed clearly.

### 1.1. Logs must reflect actual decisions

Do not log `allowed` merely because a controller was invoked; authorization might happen later. Do not log `success` merely because the HTTP status is `200`; internal business logic may return a failure result in the response. Clearly define each outcome type:

- `authorization_decision`: `allow`, `deny`, `not_evaluated`.
- `http_status`: final HTTP status.
- `operation_outcome`: `success`, `rejected`, `failed`, `partial` per the business contract.
- `reason_code`: structured reason code, not a stack trace or sensitive content.

A request rejected by authentication may not have a valid user actor yet; in that case, the actor can be `anonymous` or `unknown`, accompanied by reason `authentication_required`. Do not fabricate an actor ID from unverified request data.

## 2. Distinguishing access logs, security events, and audit logs

Different log types serve different purposes. They may share a collection platform, but schemas, retention, access permissions, and integrity requirements should be separated.

| Log type | Goal | Examples | Characteristics |
|---|---|---|---|
| Access log | Record HTTP requests and outcomes at an operational level | Method, route, status, latency, request ID | High volume; may be sampled on low-sensitivity endpoints if aggregate metrics are kept |
| Security event log | Record events related to authentication, authorization, and suspicious behavior | Login fail, cross-tenant deny, invalid token, privilege change | Must retain enough detail for detection and investigation |
| Audit log | Record evidence of critical business actions | Who changed permissions, who issued a refund, who exported data | Requires actor, subject, object, tenant, appropriate before/after state, timestamp, and high integrity |

For example, a call to `GET /orders/123` may appear in the access log. If denied because the user does not belong to the tenant, it may generate a security event. If an administrator changes an order's owner, the system needs an audit event recording the business action and modification result.

Not every request needs to be stored in full as an audit event. Identify which actions carry audit value or high risk, such as permission changes, sensitive data access, exports, downloads, payments, refunds, deletions, or security configuration changes.

## 3. Endpoint and method: log route templates, not arbitrary URLs

Endpoints should be logged using the route template defined by the router/framework, for example:

```text
GET    /api/orders/{orderId}
PATCH  /api/orders/{orderId}
POST   /api/orders/{orderId}/refunds
GET    /api/tenants/{tenantId}/members
```

Avoid logging full raw URLs if query strings may contain tokens, emails, search terms, reset codes, or personal data. Route templates also allow grouping logs by endpoint without generating millions of distinct values due to object IDs.

### 3.1. Log HTTP method and action separately

The HTTP method describes how the request interacts with the resource at the HTTP layer. The action describes the business semantics. For example:

| HTTP method/endpoint | Business action to log |
|---|---|
| `GET /api/orders/{id}` | `order.read` |
| `PATCH /api/orders/{id}` | `order.update` |
| `POST /api/orders/{id}/refunds` | `payment.refund.request` |
| `DELETE /api/users/{id}` | `user.delete` |

Do not infer action solely from the HTTP method. A `POST` might be a search, create, approve, or execute; a `PATCH` might only update notes or change a critical state. Action should be a stable code defined by the application, not taken directly from client-sent strings.

### 3.2. Normalize routes and avoid logging IDs in metric labels

Route templates are suitable for metrics and dashboards. Object IDs may be needed in security/audit logs for investigation, but arbitrary IDs should not be placed in metric labels because cardinality grows rapidly and may leak identifiers.

Good metric example:

```text
api_requests_total{
  route="/api/orders/{orderId}",
  method="GET",
  status="403"
}
```

Do not create metrics like `api_requests_total{url="/api/orders/ord-123456"}`. If you need to investigate a specific object, use access-controlled logs and query by request/object ID.

### 3.3. Do not trust caller-supplied routes/paths

Log the route matched by the framework or normalized by the gateway. Do not take `X-Original-URL`, `X-Rewrite-URL`, or similar headers from the Internet as the actual endpoint if the proxy has not stripped and overwritten them. If the system performs rewrites, log both the public route and internal route in two separate fields, along with a trusted determination source.

## 4. Actor, subject, and client identity

A request does not always have just one identity. In multi-tier API architectures, distinguish:

- **Actor:** the principal directly making the request to the current service.
- **Subject:** the user or entity on whose behalf the action is being performed.
- **Client application:** the application calling the API, e.g., web frontend, mobile app, or integration.
- **Service identity:** the workload/service account calling downstream.
- **Delegator/initiator:** the actor who delegated or initiated the action in a workflow.

Example of a BFF receiving a request from user A and calling `order-service`:

```text
actor.service = bff-service
subject.user = user-A
client.id = customer-web
delegation = user-A -> bff-service
```

At `order-service`, the direct actor may be `bff-service`, while the subject remains user A if the delegation context is verified. Do not log the BFF as if it were the end user; nor log user A as if they connected directly to the service when the request actually came from a workload.

### 4.1. Log only verified identities

Trusted sources can include:

- Principal created by authentication middleware after verifying a token/session.
- Verified workload identity or mTLS principal.
- API client ID authenticated with its corresponding credential.
- Delegated subject/actor claims from a token/assertion with valid issuer, audience, and signature.

Do not take `userId`, `role`, `actorId`, or `tenantId` from a JSON body or query string and log them as trusted identities. Clients can send those fields to spoof context. If you need to store caller-requested values, log them separately under names like `requested_owner_id` or `requested_tenant_id` and mark them untrusted; do this only when genuinely needed for investigation.

### 4.2. Unauthenticated requests

For requests denied before authentication, you can log:

```json
{
  "actor_type": "anonymous",
  "actor_id": null,
  "authentication_outcome": "failed",
  "reason_code": "INVALID_CREDENTIAL"
}
```

Do not log the full invalid token or password to identify the caller. You may log network source metadata in an appropriate form, a non-sensitive client identifier if available, and the request ID.

### 4.3. Do not use IP as actor ID

An IP address is not a stable identity. Multiple users may share NAT, proxies, or mobile carriers; a single user may change IPs. IP can be a useful network source attribute for investigation, but it does not replace actor/client/workload identity.

## 5. Object: logging which resource was affected

Object context helps investigate out-of-scope access, ID enumeration, data modifications, and privileged actions. Depending on the API, objects may include:

- `order`, `invoice`, `payment`, `refund`.
- `user`, `profile`, `role`, `membership`.
- `file`, `document`, `report`, `export_job`.
- `tenant`, `project`, `workspace`, `subscription`.
- `webhook_endpoint`, `api_key`, `credential`, `policy`.

Log `object_type` and `object_id` separately. For actions affecting multiple objects, log `object_count` and a bounded list of references or create separate child audit events. Do not stuff the entire object payload into the log.

Example:

```json
{
  "object_type": "invoice",
  "object_id": "inv-83f2",
  "object_version": "17"
}
```

`object_version` is useful when auditing changes or investigating race conditions. For sensitive data, consider using meaningless internal IDs, tokenized references, or HMAC pseudonyms instead of direct values.

### 5.1. Requested object vs. actual object

A request may contain a caller-requested ID, yet the service might resolve to a different object or deny before finding it. If a distinction is needed, log:

- `requested_object_ref`: unverified reference or ID supplied by the caller.
- `object_type`/`object_id`: object resolved within a trusted scope.
- `authorization_decision`: permission check result.

Do not log an unverified object ID as if it were a successfully accessed object. For `404` responses used to hide existence, object details may be omitted from general logs; internal security events can retain references per investigation policy.

### 5.2. Multiple objects and bulk APIs

With bulk updates/exports, one request may affect thousands of objects. Do not log an unbounded JSON array inside a single log event. You can log:

- `object_type` and `object_count`.
- Batch/job ID.
- Success/failure counts.
- A few sample references if permitted.
- Separate per-object audit events for high-risk actions.

Limit the number of references in an event to prevent log injection, high storage costs, and excessive data exposure. If full traceability is required, store the manifest/batch result in an access-controlled audit store and reference it by ID.

## 6. Tenant: recording the right data boundary

In multi-tenant systems, tenant context is critical for detecting cross-tenant access and investigating actions on organizational data. However, the tenant ID must come from verified context.

Trusted tenant sources may include:

- Claims in a verified access token with matching issuer and audience.
- Membership/relationship looked up server-side from the authenticated actor.
- Tenant context authenticated, signed, or transmitted by an upstream gateway/service over a trusted workload connection.
- Tenant inferred from a resolved object and cross-checked against caller permissions.

Do not trust `X-Tenant-Id` from Internet requests if the gateway does not strip client-sent values and set a fresh header within a protected trust boundary. Do not trust `tenantId` in the body merely because the frontend sent it.

### 6.1. Log both requested tenant and effective tenant when needed

A request may specify a particular tenant while the authorization layer resolves a different effective tenant or denies it. If investigations need both, use unambiguous field names:

```json
{
  "requested_tenant_id": "tenant-from-request",
  "effective_tenant_id": "tenant-17",
  "tenant_context_source": "verified_token_claim",
  "authorization_decision": "deny",
  "reason_code": "TENANT_SCOPE_MISMATCH"
}
```

This example shows how to distinguish sources. Avoid storing `requested_tenant_id` if it adds no investigative value; it is caller-controlled data and must be marked untrusted.

### 6.2. Do not leak other tenants through logs

Log search and dashboards must enforce access controls similar to business data. Staff from tenant A must not be able to search logs containing object IDs or tenant B unless policy permits it. Use tenant-based indexing/partitioning where appropriate, while still enforcing authorization at the query layer; physical partitioning does not replace permission checks.

System-wide operations teams may need cross-tenant viewing permissions, but these must be granted separately, scoped by purpose, have log access audited, and protect data according to classification.

## 7. Structured event schema

Logs should be events with stable fields, consistent data types, and versioning. Example minimal schema:

```json
{
  "schema_version": "1.0",
  "timestamp": "2026-11-18T10:15:30.123Z",
  "event_type": "api.request.completed",
  "service": "order-service",
  "environment": "production",
  "request_id": "req-7f31",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "http": {
    "method": "PATCH",
    "route": "/api/orders/{orderId}",
    "status_code": 200
  },
  "actor": {
    "type": "user",
    "id": "user-482"
  },
  "subject": {
    "type": "user",
    "id": "user-482"
  },
  "client": {
    "id": "customer-web"
  },
  "tenant": {
    "id": "tenant-17"
  },
  "action": "order.update",
  "object": {
    "type": "order",
    "id": "ord-93",
    "version": "8"
  },
  "authorization": {
    "decision": "allow",
    "policy": "order-owner-update"
  },
  "outcome": "success",
  "duration_ms": 42
}
```

This is a structural example; not every event must contain every field. Anonymous requests will have no actor ID; requests that have not resolved an object will have no object ID; undetermined tenants must be null/unknown rather than guessed. Keep field names consistent across services so correlation and analysis require no guesswork.

### 7.1. Separate standard fields from custom fields

Define a common schema for fields such as timestamp, service, environment, route, method, actor, tenant, request ID, and outcome. Domain-specific fields can live under a `business` or `attributes` namespace, subject to naming conventions, types, and limits.

Never let callers send arbitrary keys and dump the entire map into logs. Attackers could inject forged fields such as `authorization.decision=allow`, stuff large payloads, or insert control characters into logs. Security fields must be server-generated; external inputs that must be logged must be encoded, bounded, and named to indicate an untrusted source.

### 7.2. Schema versioning

When changing schemas, add `schema_version` or `event_version`. Adding optional fields is usually more compatible than changing types or removing fields. Consumers such as SIEMs, alerts, audit viewers, and data pipelines must be updated on schedule. Never reuse the same field name with different semantics across services.

## 8. Correlation ID, trace ID, and request ID

To track a request across multiple services, use correlation/request IDs and distributed trace IDs. These IDs link access logs, security events, audit events, and downstream calls.

- `request_id`: identifies a request at the current service/hop or consistently across hops per convention.
- `trace_id`: distributed trace identifier per W3C Trace Context or tracing framework.
- `parent_span_id`: links the current span to the caller span.
- `event_id`: uniquely identifies a distinct audit/security event.

Do not confuse request ID with actor ID or event ID. One actor can make many requests; one request can emit many events.

### 8.1. Handling client-sent correlation IDs

Clients may send `X-Request-Id` or `traceparent`. You may accept them to aid tracing, but validate their format and length. Never use a correlation ID as proof of authentication, an authorization key, or a secret. If a trusted internal ID is needed, generate a fresh ID at the edge or log both `external_request_id` and the server-issued `request_id`.

Do not put sensitive data into trace baggage or span attributes. Traces are often shared across multiple systems and have separate retention; apply the same redaction rules as logs.

## 9. Do not log secrets and sensitive payloads

Logs can become a repository of sensitive data with broad access. Never log directly:

- Passwords, OTPs, reset tokens, and recovery codes.
- `Authorization`, bearer tokens, refresh tokens, cookies, and raw session IDs.
- API keys, client secrets, private keys, and database credentials.
- Uploaded file contents, raw multipart bodies, or full signed URLs.
- Payment card numbers, financial authentication data, or unnecessary identifying data.
- Full request/response bodies without a specific purpose and controls.

### 9.1. Field allowlists rather than mere blocklists

It is safer to define which fields are permitted to be logged per event. For example, access logs contain route, method, status, duration, and client ID; audit events contain actor, object, tenant, action, and outcome. Do not serialize the entire request object and attempt to strip a few sensitive fields afterward, because new fields could be added without redaction.

If partial data must be logged for investigation, create a separate masked/tokenized representation. For example, store only the last 4 digits of a reference code if policy allows, not the full account number. For identifiers needing correlation without direct exposure, use HMAC with a separately managed key to generate a pseudonymous identifier; unkeyed hashes of emails/phones can be reversed via dictionary attacks.

### 9.2. Redaction must apply at every layer

Verify redaction at:

- Application loggers and exception handlers.
- API gateway, reverse proxy, and web server access logs.
- HTTP client logs when calling downstream.
- Distributed tracing and baggage.
- Message brokers, dead-letter queues, and background workers.
- SIEM/observability exporters and diagnostic endpoints.

Do not enable full-request debug logging in production to troubleshoot an issue without evaluating the data. If temporary activation is required, enforce scope, time limits, access control, and verified redaction.

## 10. Log injection and caller-controlled data

If client-sent strings are logged directly, attackers can inject newlines, tabs, or control characters to forge log entries or break parser structures. JSON loggers typically escape strings properly, but do not assume every sink and downstream parser handles them safely.

Principles:

- Use structured loggers instead of free-form string concatenation.
- Limit field lengths and strip/encode control characters per schema.
- Do not include raw URLs/queries/bodies in message text.
- Use stable enums/codes for outcomes and reasons.
- Do not allow callers to control field names or log levels.
- Verify downstream parsers do not reinterpret content into new fields.

Bad example:

```java
log.warn("Denied request from " + userInput + " because " + reason);
```

Better example:

```java
log.atWarn()
   .addKeyValue("event_type", "authorization.denied")
   .addKeyValue("actor_id", actorId)
   .addKeyValue("route", routeTemplate)
   .addKeyValue("object_type", objectType)
   .addKeyValue("reason_code", "OBJECT_SCOPE_DENIED")
   .log("API request denied");
```

The second example still requires ensuring that `actorId`, `route`, and `objectType` are normalized rather than arbitrary client-supplied fields.

## 11. Logging in Spring Boot

One implementation pattern uses a filter/interceptor to log access context and emits security/audit events at the business decision point. The filter can capture method, matched route, status, and request ID; the service layer knows the actor, tenant, object, and action more accurately.

### 11.1. Access context in a filter

Skeleton example with `OncePerRequestFilter`:

```java
@Component
class ApiAccessLoggingFilter extends OncePerRequestFilter {
    private static final Logger log =
            LoggerFactory.getLogger(ApiAccessLoggingFilter.class);

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String requestId = requestIdProvider.getOrCreate(request);
        long started = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long durationMs = (System.nanoTime() - started) / 1_000_000;
            log.atInfo()
                    .addKeyValue("event_type", "api.request.completed")
                    .addKeyValue("request_id", requestId)
                    .addKeyValue("method", request.getMethod())
                    .addKeyValue("status_code", response.getStatus())
                    .addKeyValue("duration_ms", durationMs)
                    .log("API request completed");
        }
    }
}
```

This is a skeleton. `requestIdProvider` must validate client-sent IDs or generate internal ones. `request.getRequestURI()` should not be logged verbatim if the path contains sensitive data; prefer the route template from handler mapping. Filters may run before security context setup or after response commit, so do not try to infer actor/object/tenant here.

### 11.2. Retrieving the route template after handler matching

In Spring MVC, the route template can be obtained from a request attribute set by `HandlerMapping`, such as `BEST_MATCHING_PATTERN_ATTRIBUTE`, after the dispatcher selects a handler. Handle cases where requests are rejected before route mapping completes or have no handler. You can log `route="UNMATCHED"` with status/reason rather than falling back to the raw URI if the URI might contain secrets.

### 11.3. Security events at the authorization boundary

The service layer has complete information about actor, object, and tenant. Emit events immediately after the authorization decision, while avoiding logging permission granted before an operation actually succeeds if the event describes the final outcome.

```java
public Order getOrder(UUID orderId, ApiPrincipal principal) {
    Order order = orderRepository
            .findByIdAndTenantId(orderId, principal.tenantId())
            .orElseThrow(OrderNotFoundException::new);

    AuthorizationDecision decision =
            orderAuthorization.canRead(principal, order);

    securityEventLogger.recordAccessDecision(
            principal.actorId(),
            principal.subjectId(),
            principal.tenantId(),
            "order.read",
            "order",
            order.getId(),
            decision);

    decision.requireGranted();
    return order;
}
```

This example assumes `principal` is verified and the repository enforces tenant scoping. In systems requiring exact transaction auditing, consider writing audit events within the same transaction or using a transactional outbox to avoid data committing while the audit event is lost, or audit succeeding despite transaction rollback.

Do not log the entire `order` entity. Log object type/ID, action, tenant, decision, and policy-permitted changes.

### 11.4. MDC and context cleanup

If using MDC to automatically attach request ID, trace ID, or actor ID to logs, clear the context in a `finally` block when the request ends. Thread pools reuse threads; missing cleanup can cause subsequent requests' logs to carry the previous actor/tenant.

MDC/ThreadLocal does not propagate safely across `@Async`, executors, reactive pipelines, or message brokers automatically. Use intentional context propagation; pass only required fields and verify their source. For asynchronous tasks, store context in an authenticated/signed message envelope or trusted internal metadata rather than relying on leftover ThreadLocal state.

## 12. Propagating actor/object/tenant across multiple services

A request may traverse a gateway, BFF, domain service, and data service. Each service should log the direct actor of the current hop and the end subject when verified delegation exists.

Example:

```text
Browser user-A
  -> API Gateway
  -> order-service
  -> document-service
```

At `order-service`:

```json
{
  "actor": {"type": "user", "id": "user-A"},
  "subject": {"type": "user", "id": "user-A"},
  "tenant": {"id": "tenant-1"},
  "action": "order.invoice.read",
  "object": {"type": "order", "id": "order-7"}
}
```

At `document-service`, the direct actor may be the `order-service` workload, while the subject is user A if a valid delegated token/assertion is present:

```json
{
  "actor": {"type": "service", "id": "order-service"},
  "subject": {"type": "user", "id": "user-A"},
  "tenant": {"id": "tenant-1"},
  "action": "invoice.read",
  "object": {"type": "invoice", "id": "invoice-9"}
}
```

Do not trust `X-Actor-Id`, `X-User-Id`, or `X-Tenant-Id` headers from external clients. Gateways must strip spoofed headers and establish context from verified identities. Downstream services must only accept context across authenticated trust boundaries, such as signed tokens, mTLS workload identities, or protected message envelopes.

### 12.1. Queues and background jobs

When an API enqueues a deferred job, actor/subject/tenant context may need to be preserved for auditing. Messages should contain:

- `initiated_by` or verified actor ID.
- Subject/delegation reference if the job executes on behalf of a user.
- Tenant ID from trusted context.
- Business action and object reference.
- Request/trace correlation ID.
- Creation timestamp and job ID.

Workers must verify the message source, current permissions, and business state per policy. Do not assume user permissions at job creation time remain valid when the job executes; for sensitive operations, re-check permissions or store an explicitly time-bounded authorization decision.

## 13. Privacy, retention, and log access control

Logs containing actor, object, and tenant IDs can be personal data or sensitive business data. Protect logs as a data asset:

- Classify fields and define collection purposes.
- Collect only necessary fields; do not log payloads by default.
- Mask/tokenize or pseudonymize identifiers whenever possible.
- Encrypt in transit and at rest.
- Restrict read permissions by role and purpose; audit log access.
- Set retention by log type, legal obligations, and investigative needs.
- Delete/anonymize data when retention purposes expire per policy.
- Do not use production logs as test data without proper sanitization.

Access logs may have shorter retention than audit logs. Audit logs for permission changes or critical transactions may require longer retention and integrity controls. Do not retain every request indefinitely merely because storage capacity is available.

### 13.1. Integrity and tamper resistance

For critical audit events, consider:

- Writing to append-only stores or systems with retention locks.
- Separating write permissions from read/admin permissions.
- Time synchronization and UTC timestamps.
- Hash chains or batch signatures/digests to detect tampering if required by the threat model.
- Transactional outboxes to tie audit events to business commits.
- Backups and recovery testing.

A hash chain alone does not stop someone with permissions to delete the entire store or replace keys; protect keys, admin privileges, and independent replicas. Choose protection levels based on risk and audit requirements.

## 14. Search and anomaly detection

With a stable schema, detection rules can be created:

- One actor accessing many objects across multiple tenants in a short period.
- Repeated `authorization_decision=deny` events on the same route or across sequential object IDs.
- A service identity accessing objects outside its normal workload scope.
- An actor performing sensitive actions outside normal operating hours or locations.
- A tenant experiencing a sudden spike in exports/downloads.
- An admin endpoint called by an unexpected client or workload.
- Logs recording a `tenant_id` that does not match the resolved object's tenant.
- Multiple requests without actor/client identity hitting endpoints requiring authentication.

Rules must avoid false positives caused by batch jobs, support operations, or seasonal traffic. Combine baselines, time-bounded allowlists, owners, and business context. Do not trigger alerts based on a single field if that field can be controlled by the caller.

### 14.1. Example cross-tenant investigation query

Assuming logs are normalized in an `api_security_events` table:

```sql
SELECT
    actor_id,
    tenant_id,
    object_type,
    COUNT(*) AS denied_requests,
    COUNT(DISTINCT object_id) AS distinct_objects,
    MIN(event_time) AS first_seen,
    MAX(event_time) AS last_seen
FROM api_security_events
WHERE event_type = 'authorization.denied'
  AND reason_code IN ('TENANT_SCOPE_MISMATCH', 'OBJECT_SCOPE_DENIED')
  AND event_time >= :window_start
  AND event_time < :window_end
GROUP BY actor_id, tenant_id, object_type
HAVING COUNT(*) >= :threshold
ORDER BY denied_requests DESC;
```

This is an illustrative query; schema and syntax depend on the log storage system. Restrict access to query results, avoid displaying actor/object IDs to unauthorized personnel, and review both allowed and denied requests to understand behavior.

## 15. Testing API logging

Tests must verify that logs contain sufficient context, use trusted data sources, and contain no secrets.

| Scenario | What to verify |
|---|---|
| Successful request | Appropriate route template, method, actor, subject, object, tenant, action, outcome, and request ID |
| Authentication failure | Actor recorded as anonymous/unknown; tokens/passwords not stored |
| Authorization denied | Actor, route, object/tenant if safely resolved, deny decision, and reason code |
| Cross-tenant access | Trusted tenant context and mismatch recorded; other tenant's data not leaked |
| Client spoofs `X-Tenant-Id` | Log uses effective tenant from verified context, ignoring spoofed header |
| Bulk operation | Bounded count/job reference logged, no unbounded payload logged |
| Exception | Request ID, route, outcome present; no stack traces/secrets in public responses or logs |
| Async job | Actor/subject/tenant/correlation propagated safely, no cross-thread context leaks |
| Thread reuse | MDC cleaned up; subsequent request does not carry previous actor/tenant |
| Log injection | Newlines/control characters do not forge log records |
| Secret redaction | Tokens, cookies, passwords, API keys, and signed URLs do not appear |
| Schema compatibility | Consumers can read new event versions and optional fields |
| Audit transaction | Rollback does not leave false success audit; commit does not drop mandatory audit |

### 15.1. Integration test for structured logs

In Spring Boot tests, a test appender or log capture can verify key-value events. Pseudo-test example:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .with(user("user-A").authorities("order:read")))
    .andExpect(status().isOk());

assertThat(capturedEvents)
    .anySatisfy(event -> {
        assertThat(event.get("route"))
                .isEqualTo("/api/orders/{orderId}");
        assertThat(event.get("method")).isEqualTo("GET");
        assertThat(event.get("actor_id")).isEqualTo("user-A");
        assertThat(event.get("tenant_id")).isEqualTo("tenant-A");
        assertThat(event.get("object_type")).isEqualTo("order");
        assertThat(event.get("authorization_decision")).isEqualTo("allow");
    });
```

This is a pseudo-test; how logs are captured depends on the logging backend. Tests must establish principal/tenant context matching the application and verify the object belongs to the correct tenant. Add assertions that events do not contain `Authorization`, cookies, passwords, or sensitive bodies.

### 15.2. Verifying logs do not leak secrets

Create test requests containing fake tokens, fake cookies, password markers, and payloads with unique canary strings. After the request, scan all captured logs, traces, and exception outputs to ensure the secret markers never appear. Do not check only message text; secrets can hide in structured attributes or nested exceptions.

## 16. Implementation checklist

- [ ] Structured logging schema exists with versioning and consistent field names.
- [ ] Endpoints are logged using route templates, not sensitive raw URLs/queries.
- [ ] HTTP method and business action are logged separately.
- [ ] Actor, subject, client, and service identity are distinguished.
- [ ] Actor/subject are taken strictly from verified principals or delegations.
- [ ] Object type/ID are logged per policy; bulk references are bounded.
- [ ] Tenant ID comes from trusted context and is checked against the object.
- [ ] Caller-sent requested tenant/object is marked untrusted if logging is necessary.
- [ ] Clear authorization decision, outcome, and reason code are included.
- [ ] Request ID/trace ID are validated and safely propagated across services.
- [ ] MDC/thread context is cleaned up and propagated properly for async/reactive execution.
- [ ] Tokens, passwords, cookies, secrets, and sensitive payloads are never logged.
- [ ] Structured logging prevents log injection and limits field lengths.
- [ ] Log stores have appropriate encryption, access control, retention, and auditing.
- [ ] Critical audit events have integrity mechanisms and transaction binding.
- [ ] Alerts exist for anomalous denials, cross-tenant activity, object enumeration, and unusual service identity behavior.
- [ ] Log tests cover success, deny, authentication failure, async context, injection, and redaction.

## Conclusion

Logging endpoint, method, actor, object, and tenant provides the context required to understand where an API request went, who executed it, and which scoped resources it affected. Log route templates and stable business actions; distinguish direct actors from represented subjects; obtain objects/tenants from verified data; and record authorization decisions alongside outcomes. Structured logging, correlation IDs, context propagation, and audit integrity enable effective investigation, while field allowlists, redaction, access control, and retention prevent logs from becoming a new data leak vector.
