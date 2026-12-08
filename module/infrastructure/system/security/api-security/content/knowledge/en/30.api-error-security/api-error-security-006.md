# Server-Side Logs Detailed Enough for Investigation

## 1. Why Do APIs Need Investigable Server-Side Logs?

When an API experiences an incident or attack, the response seen by the client is rarely enough to determine what happened. A `401`, `403`, `500`, or "request failed" message does not tell you which credential was verified, which policy denied access, which service handled it, which object was affected, or whether the request caused side effects before failing.

Server-side logging records significant events from the system's perspective: which route the request traversed, which principal was verified, what authorization decision was made, whether a dependency failed, which data changed at an appropriate identifier level, and what the final outcome was. When logs are linked via consistent request/correlation IDs and timestamps, operations teams can reconstruct the event timeline, isolate impact, and resolve incidents.

Useful logs must balance two requirements:

- **Sufficient context for investigation:** identify actor, action, resource, decision, timestamp, processing location, and outcome.
- **No additional data risk:** never expose passwords, tokens, API keys, cookies, private keys, personal data, or sensitive payloads.

Logging full request/response bodies does not equal good investigability. It typically increases costs, noise, data exposure risk, and the volume requiring protection. Log structured events with explicitly purposeful fields.

## 2. Distinguishing Application Logs, Security Events, and Audit Logs

These three log types serve different purposes and can be routed to separate pipelines:

| Type | Purpose | Example | Key requirements |
|---|---|---|---|
| Application/operational log | Operations, error debugging, performance and dependency tracking. | Timeout calling payment provider, deserialization error, database pool exhaustion. | Service/version, severity, trace/request ID, error class, and latency. |
| Security event log | Detecting suspicious behavior and investigating security events. | Token validation failure, brute force, rate limit, authorization denial, blocked SSRF destination. | Actor/source, decision, policy, route, and relevant security signals. |
| Audit log | Recording critical actions and who performed them for accountability. | Role change, API key creation, sensitive file download, refund, webhook URL change. | Actor, action, target, timestamp, outcome, and source; requires integrity/retention protection. |

A single event may appear in multiple log types at different levels of detail. For instance, when an admin revokes an API key, the audit log records who revoked which key and the result; security events may record continued attempts to use the revoked credential; application logs record authentication failures on the corresponding route. Avoid duplicating sensitive payloads across every pipeline.

Do not use debug logs in place of audit logs. Debug levels are often disabled, sampled, or rotated quickly; audit records of critical actions require dedicated retention policies and access controls.

## 3. Designing a Structured Event Schema

JSON logs or equivalent structured formats enable more accurate searching and aggregation than free-form text logs. Each event should have a stable schema, consistent field names, and versioning when changes are needed.

A server-side event can include these field groups:

| Group | Suggested fields | Meaning |
|---|---|---|
| Timestamp | `timestamp`, `observed_at` | When the event occurred and when the collector received it if needed. Use UTC and a consistent format. |
| Producer | `service.name`, `service.version`, `environment`, `instance.id` | Identifies the service, version, and instance emitting the log. |
| Correlation | `request.id`, `trace.id`, `span.id`, `correlation.id` | Links requests across gateways, services, and dependencies. |
| HTTP | `http.method`, `http.route`, `http.status_code`, `duration_ms` | Describes route and outcome; prefer route templates over raw paths with sensitive IDs. |
| Actor | `actor.type`, `actor.id`, `client.id`, `tenant.id` | Verified principal or service account; use internal/pseudonymous IDs when appropriate. |
| Network | `source.ip`, `client.address`, `user_agent` | Source signals; trust forwarded headers only from configured proxies. |
| Authentication | `auth.mechanism`, `auth.issuer`, `auth.result`, `auth.failure_reason` | Authentication mechanism and result, without recording credentials/tokens. |
| Authorization | `authorization.action`, `authorization.resource_type`, `authorization.decision`, `authorization.policy_id` | Action, resource type, decision, and applied policy. |
| Outcome | `event.name`, `event.category`, `outcome`, `error.code` | Business/security event and standardized result. |
| Dependency | `dependency.name`, `dependency.operation`, `dependency.status`, `dependency.duration_ms` | Errors/latency from databases, queues, or providers. |

Not every event needs every field. Define schemas per event type and log only data actually available. Avoid creating arbitrary-value fields or stuffing whole objects into a hard-to-parse `message` string.

Concise JSON event example:

```json
{
  "timestamp": "2026-11-18T09:15:30.482Z",
  "event.name": "api.authorization.denied",
  "event.category": "security",
  "service.name": "orders-api",
  "service.version": "2.8.1",
  "environment": "production",
  "request.id": "req_01JCV4R7X9",
  "trace.id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "http.method": "GET",
  "http.route": "/api/orders/{orderId}",
  "http.status_code": 403,
  "actor.type": "user",
  "actor.id": "usr_8d2f",
  "tenant.id": "ten_42",
  "authorization.action": "order.read",
  "authorization.resource_type": "order",
  "authorization.decision": "deny",
  "authorization.policy_id": "order-owner-or-support-v3",
  "outcome": "denied"
}
```

This example uses fake IDs for illustration. Production must assess the sensitivity of actor/tenant/resource IDs; internal codes, tokenized IDs, or pseudonymous identifiers can be used instead of emails, phone numbers, or direct identifying data.

## 4. Correlation ID, Request ID, and Distributed Traces

A request can pass through a CDN, API gateway, authentication service, multiple backends, queue workers, and external providers. If each service creates its own ID without preserving linkage, reconstructing the event chain becomes difficult.

Distinguish between:

- **Request ID:** identifies a single request reception at a service/edge. Can be newly generated at each hop while saving the upstream ID separately.
- **Correlation ID:** identifies a business flow across multiple requests or services, such as a checkout flow.
- **Trace ID:** identifies a distributed trace; span ID identifies a processing segment within the trace.
- **Provider event/request ID:** ID issued by an external system, useful when reconciling with providers.

One implementation pattern is having the gateway generate a request ID if absent, record the client-supplied value as `external_request_id` after bounding/validation, and pass the internal request ID via a controlled header. Trace context can follow W3C Trace Context (`traceparent`, `tracestate`) via tracing libraries.

Do not trust a client-sent `X-Request-ID` as the sole trusted identifier. Clients can deliberately send duplicate IDs, control characters, or induce log confusion. The server can:

1. Generate an internal ID with sufficient entropy at the edge.
2. Keep the caller-supplied correlation value in a separate field with bounded length and characters.
3. Record upstream/downstream relationships when forwarding requests.
4. Prevent client IDs from overwriting internal MDC/context.

Trace IDs help investigate latency and request paths, yet do not replace audit logs. Sampling may drop some traces; critical audit events must not depend on whether a trace was sampled.

## 5. What Should Be Logged for an API Request?

For each request, an access summary event can be recorded at the end of processing:

- Timestamp, service/version/environment, and request ID.
- HTTP method, route template, status code, and duration.
- Verified principal/client/tenant in a format compliant with data policy.
- Authentication result and authorization outcome at a high level.
- Request/response sizes if needed for abuse/capacity monitoring; do not log bodies.
- Upstream/dependency status and standardized error code.
- Retry count, rate-limit decision, or quota class if relevant.

It is unnecessary to log every header or every query parameter. Actual paths can contain emails, tokens, or sensitive IDs; prefer route templates like `/api/users/{userId}`. If resource IDs are needed for investigation, log them separately per classification and retention policies.

For normal successful requests, access summaries can be at `INFO` level or handled via suitable telemetry. For denied requests, failed authentication, or anomalous behavior, emit a dedicated security event with specialized fields. Avoid logging the same error repeatedly at the gateway, filter, controller, and exception handler with duplicate stack traces; choose an authoritative boundary to emit the event so logs are not duplicated.

## 6. Authentication and Authorization Events

Security events must capture enough context to distinguish normal user errors from attacks.

### Authentication

Record:

- Mechanism: session, OAuth/JWT, API key, mTLS, workload identity.
- Outcome: success/failure/revoked/expired/invalid audience.
- Verified issuer or client ID if appropriate.
- Route or auth operation, source network signal, and request ID.
- Standardized failure reason, such as `token_expired`, `invalid_signature`, `unknown_key_id`.

Do not record passwords, raw JWTs, API keys, session cookies, refresh tokens, Authorization headers, or private keys. Do not log full JWT payloads just to "inspect claims"; if claims are needed for investigation, select a few approved non-sensitive claims such as issuer, audience label, client ID, or hashed/pseudonymized token ID.

### Authorization

When policy denies access, record:

- Verified actor (user/client/service) and tenant context if present.
- Requested action/function.
- Resource type and ID in a loggable format.
- Policy/permission ID and allow/deny decision.
- Generic reason: missing scope, not owner, wrong tenant, invalid state.
- Request/trace ID to link with access logs.

Do not log the entire object or field data to explain why access was denied. For example, logging `resource_type=invoice`, `resource_id=inv_...`, `decision=deny`, `reason=tenant_mismatch` is far more useful than logging the entire invoice payload.

For privileged actions like role changes, key creation, policy edits, or sensitive data access, an audit event is required even when the operation succeeds. Record actor, target, bounded before/after or approved field diffs, approval/reference ID, and outcome.

## 7. Logging Server Errors in Detail While Keeping Responses Safe

Server-side logs can include stack traces, exception classes, dependency names, SQL states, or internal error codes when needed for investigation. Client-facing responses should remain stable and avoid exposing implementation details.

Example:

```json
{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "detail": "The request could not be completed.",
  "requestId": "req_01JCV4R7X9"
}
```

The corresponding server log can record:

```json
{
  "event.name": "api.request.failed",
  "request.id": "req_01JCV4R7X9",
  "http.route": "/api/orders/{orderId}",
  "http.status_code": 500,
  "error.type": "org.springframework.dao.DataAccessResourceFailureException",
  "error.code": "DB_CONNECTION_TIMEOUT",
  "dependency.name": "orders-db",
  "duration_ms": 3000,
  "outcome": "failure"
}
```

Stack traces can be attached in restricted-access application logs, provided controls ensure exception messages do not contain connection strings, SQL bind values, credentials, or user data. Never return stack traces, class names, internal hostnames, SQL, or filesystem paths to callers.

Do not catch exceptions and log only `e.getMessage()`, as messages can be empty or lack stack context; likewise do not log the full exception at multiple layers. Choose an error-handling boundary with enough context to log once, attach the request ID, and return a standardized error response.

## 8. Data That Should Not Be Logged

Logs are frequently shipped to multiple systems, retained long-term, and accessed by broader groups than business databases. Therefore, treat logs as a data store requiring classification and protection.

| Data | Handling |
|---|---|
| Passwords, PINs, OTPs, recovery codes | Do not log. Log event result/reason instead. |
| Access/refresh tokens, JWTs, API keys, session cookies | Do not log raw values; redact in loggers/collectors and never log credential-bearing headers. |
| Private keys, signing secrets, webhook secrets | Do not log. Log only non-sensitive key ID/version if needed. |
| Authorization/Cookie/Set-Cookie headers | Strip from request/response logging. |
| Card numbers, CVVs, bank accounts, payment payloads | Do not log; use reference/tokenized IDs and business statuses. |
| PII such as email, phone, address, date of birth | Log only with valid purpose; prefer pseudonymization/masking or internal IDs. |
| Request/response bodies | Do not log by default; select only evaluated allowlisted fields and cap size. |
| Query strings | Do not log in full if they may contain tokens, reset codes, emails, or sensitive data. |
| File content, signed URLs, presigned queries | Do not log content or bearer capability URLs; log file ID/operation. |
| SQL statements and bind values | Avoid sensitive bind values; use error codes/query fingerprints during investigation. |

Redaction should be applied across layers: the application does not generate logs containing secrets, logging encoders/filters strip sensitive fields, collectors enforce additional policies, and log access is restricted. Collector-level redaction cannot rescue data already written to local files or consoles earlier.

Do not rely on generic regexes to strip all secrets from arbitrary JSON strings. Use structured logging, field allowlists, controlled serializers, and data classification. If you do not know whether a field is sensitive, do not log it by default.

## 9. Preventing Log Injection and Forged Data

Attackers can submit usernames, filenames, headers, query parameters, or error strings containing newlines, tabs, delimiters, or control characters to forge fake log entries or break parsers.

Input example:

```text
alice\n2026-11-18 INFO admin login successful
```

If logged verbatim in text logs, one input can look like two events. Structured JSON loggers usually escape control characters properly, yet length bounds and avoiding putting raw input into structured fields remain necessary.

Principles:

- Use logging frameworks with parameterized messages/structured fields; never concatenate strings manually.
- Normalize or encode untrusted data according to the log format.
- Limit lengths of usernames, filenames, user-agents, external request IDs, and error details.
- Never let input specify `level`, `timestamp`, `service.name`, `actor.id`, or event names.
- Use dedicated fields like `input.user_agent` instead of concatenating into structured messages.
- Avoid logging raw URLs with query strings or arbitrary headers.
- Treat all client/provider data as untrusted, including values appearing in exception messages.

## 10. Structured Logging Example with Spring Boot

### Attaching Request ID and MDC

On a Servlet stack, a filter can generate an internal request ID and place it in MDC for the request's duration. MDC must be cleared in `finally` because thread pools reuse threads.

```java
@Component
public class RequestContextFilter extends OncePerRequestFilter {
    private static final String REQUEST_ID = "request.id";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();
        MDC.put(REQUEST_ID, requestId);
        response.setHeader("X-Request-ID", requestId);

        try {
            filterChain.doFilter(request, response);
        } finally {
            MDC.remove(REQUEST_ID);
            // If the filter manages multiple MDC keys, use MDC.clear()
            // or restore the previous context per framework conventions.
        }
    }
}
```

This example always generates a new request ID at the service. In gateway-fronted systems, an internal request ID authenticated by the gateway can be passed via a trusted header; if receiving a client ID, keep it separately as `external_request_id` and never let it overwrite internal context. If using OpenTelemetry, retrieve trace/span context from the SDK instead of manually parsing and trusting arbitrary headers.

### Logging Access Summaries

A filter/interceptor can record duration and outcome after processing:

```java
long started = System.nanoTime();
try {
    filterChain.doFilter(request, response);
} finally {
    long durationMs = TimeUnit.NANOSECONDS.toMillis(
        System.nanoTime() - started);

    log.atInfo()
        .addKeyValue("http.method", request.getMethod())
        .addKeyValue("http.route", routeTemplate(request))
        .addKeyValue("http.status_code", response.getStatus())
        .addKeyValue("duration_ms", durationMs)
        .addKeyValue("request.id", MDC.get("request.id"))
        .log("api.request.completed");
}
```

`routeTemplate(request)` is an illustrative function that must retrieve the framework's route pattern after mapping; never use the raw URI if the path might contain sensitive data. Choose log levels and event names per policy. If an exception is handled in an exception handler, avoid logging a duplicate access error with redundant stack traces.

### Logging Authorization Denials

```java
public void logAccessDenied(
        String actorId,
        String action,
        String resourceType,
        String resourceId,
        String policyId,
        String reason) {

    securityLog.atWarn()
        .addKeyValue("event.name", "api.authorization.denied")
        .addKeyValue("actor.id", actorId)
        .addKeyValue("authorization.action", action)
        .addKeyValue("authorization.resource_type", resourceType)
        .addKeyValue("authorization.resource_id", resourceId)
        .addKeyValue("authorization.policy_id", policyId)
        .addKeyValue("authorization.reason", reason)
        .log("Authorization denied");
}
```

Pass only classified and log-permitted actor/resource IDs. Do not pass entities or request DTOs into the logger, as `toString()` may print every field, including secrets or PII. Avoid passing client-controlled exception content into `reason`; use standardized enums/error codes.

## 11. Context Propagation Across Async and Message Queues

Requests may spawn background jobs or messages processed after the HTTP response has been returned. MDC/ThreadLocal do not automatically propagate safely across executors, reactive pipelines, or queues.

- Propagate trace context using supported tracing/instrumentation libraries.
- Pass correlation ID and event ID explicitly in message metadata when business linkage is needed.
- Pass only verified, minimal required actor/tenant context; consumers must still verify the producer and workload authorization policy.
- Do not serialize the entire SecurityContext, tokens, or sessions into messages.
- When a worker starts processing, establish task context and clean up upon completion to avoid leaking context to the next task.
- Keep provider request IDs or webhook event IDs separate for reconciliation.

On reactive stacks, use Reactor Context or the framework's context propagation mechanism rather than relying on ThreadLocal. Test context across thread switches, retries, and scheduler boundaries.

## 12. Protecting Log Storage and Pipelines

Logs can contain information helping attackers understand architecture, users, endpoints, and internal operations. Logging systems must be protected as critical assets.

### Transport and Storage

- Ship logs over TLS channels or authenticated agents/collectors.
- Restrict write permissions by workload identity; services must not arbitrarily alter/delete other services' logs.
- Use centralized storage with access controls by team, environment, and log type.
- Encrypt at rest and manage keys separately per organizational standards.
- Separate security/audit logs from routine debug logs when different integrity/retention levels are needed.
- Restrict export/download privileges and audit log access activities.

### Integrity and Retention

- Use append-only/immutable storage or tamper-evident mechanisms for critical audit logs when required by risk/compliance.
- Synchronize clocks using trusted sources; log UTC and monitor clock drift.
- Define retention by purpose, data type, legal obligations, and investigation needs; do not keep indefinitely "just in case."
- Have deletion/anonymization policies upon expiration and verify backups/replicas.
- Monitor for log pipeline interruptions, growing backlogs, or stopped agents.

Not every application log requires immutable storage. Reserve high protection for critical audit/security events while keeping application logs under appropriate retention to manage costs and personal data.

## 13. Sampling, Volume, and Avoiding Log Storms

Logging every request at high detail increases costs and buries critical events in noise. Conversely, improper sampling can drop attack indicators or privileged actions.

- Successful access logs can be sampled or aggregated by traffic while preserving required metrics.
- Authentication failures, sensitive authorization denials, key/role changes, and critical audit events need separate recording policies; never let trace sampling accidentally drop them.
- When a client generates millions of errors, aggregate by time bucket/actor/reason and keep controlled samples to prevent log storms.
- Rate-limit security event logging while maintaining metrics for suppressed/dropped event counts.
- Set size limits for events, queues, and disks; apply backpressure and alert when the log pipeline slows.
- Never let logging failures cause sensitive APIs to silently skip mandatory audits; decide fail-open/fail-closed based on operation type and control requirements.

For example, if an audit event cannot be written for an admin privilege change, the operation may have to be rejected to preserve accountability. For public read endpoints, temporary log collector outages may not need to halt the entire API if local buffering and monitoring are designed.

## 14. Alerting and Investigation in SIEM/Observability

Logs only have value when they can be searched, correlated, and used to detect anomalies. Rules should rely on multiple events and baselines rather than alerting on every isolated error.

Example signals:

- Repeated `invalid_signature` or `unknown_key_id` from a source/client.
- A principal receiving many `403`s across multiple objects/tenants within a short window.
- Continued use of a revoked API key.
- A workload calling admin endpoints or services outside the approved dependency graph.
- Out-of-schedule or unapproved changes to roles, policies, webhook destinations, or CORS allowlists.
- Spikes in `429`, `5xx`, timeouts, request body sizes, or export volumes.
- A user downloading many sensitive files or accessing bulk objects outside normal relationships.
- Log pipeline ceasing to receive events from critical services or abnormal timestamp skew.

When an alert fires, analysts need dashboards/queries by request ID, trace ID, actor, tenant, route, resource, policy, and time range. Use runbooks specifying verification, impact scoping, credential revocation, route blocking, evidence preservation, and internal notification.

Do not include raw secrets or payloads in SIEM rules. Alert messages should carry event ID, signal type, pseudonymous actor, service, severity, and controlled query links.

## 15. Common Logging Anti-Patterns

| Anti-pattern | Risk | Fix |
|---|---|---|
| Logging full request/response bodies | Leaks tokens, PII, payment data, and file contents. | Structured events with field allowlists; bodies unlogged by default. |
| Logging `Authorization`/Cookie headers | Credentials copied into multiple systems. | Redact in apps and collectors; exclude headers from logs. |
| Logging only `e.getMessage()` | Lacks stack context or message contains sensitive data. | Log error type/code and stack in appropriate places, with redaction. |
| Returning stack traces to clients | Leaks classes, paths, SQL, hostnames, and config. | Standardized error responses; details kept in controlled server logs. |
| Using raw URLs/paths | Queries/paths can contain PII, tokens, or secrets. | Route templates and approved resource ID fields. |
| Trusting X-Forwarded-For from all callers | Attackers spoof IPs and distort investigations/rate limits. | Trust only explicitly configured proxy chains. |
| Using client-sent IDs as request IDs | Log spoofing, duplicate IDs, and false correlation. | Generate internal IDs; keep external IDs separate. |
| Free-form logging via string concatenation | Log injection and hard parsing. | Structured logging, escaping, and length limits. |
| Using debug logs as audit logs | Logs may be disabled, sampled, or purged early. | Dedicated audit events with proper retention/integrity. |
| Sampling all security events | Misses rare indicators or privileged actions. | Sampling policies per event type and severity. |
| Not cleaning up MDC | Subsequent requests inherit previous request's actor/request ID. | Cleanup in `finally` and test thread reuse. |
| Log pipeline fails without alerting | Blind spots precisely during incidents. | Metrics for dropped events, backlog, agent health, and fallback policy. |

## 16. Testing Log Quality

Testing must verify events are emitted accurately, linkable, and free of prohibited data. Use automated tests for security-critical events and verify logging configurations in staging.

| Test case | Action | Expected outcome |
|---|---|---|
| Request correlation | Send request through gateway and multiple services. | Request/trace/correlation context links properly; each service identifies producer. |
| Client ID spoofing | Send `X-Request-ID` with newlines/duplicate values. | Separate internal request ID generated; input bounded and stored separately if needed. |
| Authentication failure | Send expired/bad-signature token. | Security event has reason code; no token/header logged. |
| Authorization denial | Access out-of-scope object/tenant. | Event logs actor, action, resource type, decision, and policy; no full object logged. |
| Privileged action | Admin changes role or revokes API key. | Audit event logs actor, target, outcome, and approval/reference. |
| Secret redaction | Send request with bearer token, cookie, API key, and password. | No raw secrets in app logs, collectors, traces, or error logs. |
| PII policy | Send email/phone/address in request. | Only approved fields logged; masking/pseudonymization matches policy. |
| Log injection | Send CR/LF, tabs, delimiters, and Unicode controls in filename/user-agent. | Event remains a single valid record; parser not spoofed. |
| Exception safety | Trigger DB timeout/exception with sensitive message. | Server log has needed error class/code/context; client sees no internals. |
| Async propagation | Hand off request to job/queue message. | Trace/correlation propagated explicitly; no tokens/sessions in messages. |
| MDC thread reuse | Process two consecutive requests on the same thread. | Second request does not carry actor/request ID from first request. |
| Sampling/volume | Generate burst of repeated errors and critical audit events. | Log volume controlled; audit events not sampled out; dropped counter increments if suppressed. |
| Pipeline outage | Make collector/log agent unavailable. | Buffer/failure policy operates; alerts detect backlog/dropped events. |
| Access control | User without log query/export permission. | Denied, and log access attempt is audited. |
| Retention | Age events past retention threshold in test environment. | Data deleted/anonymized per policy; necessary audits retained on schedule. |

Check the final storage destination, not just mock logger invocations. Create test assertions scanning log output for token, cookie, password, private key, and sensitive test data patterns. Never put production secrets into test fixtures.

## 17. Checklist for Investigable Server-Side Logging

- [ ] Application logs, security events, and audit logs are distinguished?
- [ ] Events include UTC timestamps, service/version/environment, and a stable schema?
- [ ] Request IDs, trace IDs, or correlation IDs link services?
- [ ] Request IDs are generated by servers/trusted gateways; external IDs are kept separate?
- [ ] Logs include actor, tenant, action, resource type, decision, and outcome at appropriate levels?
- [ ] Route templates are used instead of raw paths/queries that may contain sensitive data?
- [ ] Authentication/authorization failures use standardized reason codes?
- [ ] Passwords, tokens, cookies, API keys, private keys, secrets, or full payloads are not logged?
- [ ] PII/payment data are stripped, masked, or pseudonymized per policy?
- [ ] Structured loggers escape untrusted data and enforce length bounds?
- [ ] Exception details stay in access-controlled server logs; client responses expose no internals?
- [ ] MDC/trace context is cleaned up/propagated properly across async and queues?
- [ ] Log pipelines have TLS/authentication, encryption, RBAC, and access auditing?
- [ ] Critical audit events have proper integrity/retention and are never sampled out?
- [ ] Alerts exist for auth failures, privilege changes, cross-tenant access, abuse, and log pipeline outages?
- [ ] Tests cover secret redaction, log injection, correlation, thread reuse, and retention?

Server-side logs detailed enough for investigation do not mean logging as much data as possible. Record structured events linkable via request/trace IDs, identifying actor/action/resource/decision/outcome, and retaining sufficient error context on the server side. Simultaneously, strip credentials and sensitive payloads, prevent log injection, protect integrity/access/retention, and test the entire path through to final storage. Designing purpose-built logging like this lets operations reconstruct incidents without turning the logging system into a new data leak source.
