# How Audit Logs Differ from Access Logs and Diagnostic Logs

A single REST API request can generate multiple kinds of logs, each answering a different question. When an administrator changes a tenant member's role, **access logs** record that an HTTP request traversed the system, **audit logs** capture who performed which business action with what confirmed outcome, and **diagnostic logs** explain why processing succeeded, stalled, or failed. Mixing the three together may go unnoticed on quiet days, yet leaves teams without trustworthy evidence when investigating privilege changes or production outages.

In the **Observability** chapter of module `INTEGRATION_API_REST`, this lesson focuses on designing REST API logging around resources, HTTP methods, status codes, and data contracts using Java/Spring. The goal is to support performance tracking and failure debugging while safeguarding sensitive data and producing a verifiable business activity trail.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish access logs, audit logs, and diagnostic logs by **purpose, emission timing, reliability, content, and retention**.
2. Explain why HTTP `200`, `204`, or `500` alone does not prove whether a business change actually committed.
3. Design audit events capturing actor, tenant, action, target, authorization decision, outcome, timestamps, and correlation IDs.
4. Emit business audit events at clean transaction boundaries, handling rollbacks, retries, idempotency, async flows, and log delivery failures.
5. Implement access and audit logging in Spring applications, linking them with diagnostic logs via request and trace IDs.
6. Write tests proving logs accurately reflect events, leak no tokens or PII, and stay accurate across retries.

## 2. Three Log Types, Three Different Goals

Consider a role-change request:

```http
PATCH /api/tenants/tenant-a/members/member-42/role HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: role-change-2026-11-18-01
X-Request-ID: 7f72d9b0-46c5-4a10-9997-4f2f27de764a

{"role":"EDITOR"}
```

In this example, the caller holds tenant-admin permissions, `member-42`'s role changes from `VIEWER` to `EDITOR`, and the transaction commits.

**Access logs** answer: *Which HTTP request arrived, on which route, with what status and duration?* They serve traffic analytics, latency tracking, HTTP error monitoring, operational control, and access investigations.

**Audit logs** answer: *Which principal performed what business action on which target in which tenant, was it authorized, and what outcome was confirmed?* They support accountability, behavioral forensics, permission reviews, and system audit obligations.

**Diagnostic logs** (application/diagnostic logs) answer: *Which code paths and dependencies executed, and why did an operation slow down or fail?* They support debugging, incident troubleshooting, tuning, and internal observability.

```mermaid
flowchart TD
    C["HTTP client"] --> G["API Gateway / Servlet filter"]
    G -->|"request finished"| L1["Access log"]
    G --> A["Spring Controller + Service"]
    A -->|"business action + transaction"| L2["Audit event"]
    A -->|"exception, retry, timeout, state"| L3["Diagnostic log"]
    A --> DB["Database"]
    A --> EX["External service"]
    L1 -.-> COR["request_id / trace_id / operation_id"]
    L2 -.-> COR
    L3 -.-> COR
```

These three may live in separate storage systems. **Correlation IDs tie them together**; correlation does not turn best-effort operational logs into authoritative audit evidence.

### 2.1. Comparison Table

| Criterion | Access Log | Audit Log | Diagnostic Log |
|---|---|---|---|
| Unit recorded | HTTP request/response or network hop | Security/business event and outcome | Execution step, internal state, or error |
| Core question | Which request, route, status, and latency? | Who did what to which object, why allowed/denied, with what result? | Why did it fail/slow down, and which code or dependency was involved? |
| Origin | Gateway, ingress, servlet filter, HTTP server | Component making authorization or domain decisions | Controllers, services, client SDKs, ORMs, workers |
| Typical contents | Method, route template, HTTP status, duration, bytes, trace ID | Actor, tenant, action, target, controlled before/after, decision, outcome, operation ID | Exception class, safe stack trace, upstream codes, retries, timings |
| Behavior on retry | Each HTTP attempt can emit a line | Multiple attempts yet one committed change; must distinguish | Multiple lines across attempts |
| Completeness | Subject to sampling/infra policy | Must satisfy committed audit event coverage | Subject to `INFO/WARN/ERROR/DEBUG` levels and sampling |
| Integrity | Usually tied to ops log pipeline | Often needs restricted write access, tamper resistance, and verifiability | Optimized for debugging; rotated/purged per policy |
| Retention | Per ops, security, and local policy | Per business, audit, and regulatory requirements | Per debugging needs, cost, and data sensitivity |
| Proves business commit? | No | Yes, if emitted at commit boundary and write path is protected | No |

Retention has no single universal duration across all products. Organizations must define retention per processing purpose, risk, contracts, and applicable laws—never assume every log is kept forever.

### 2.2. Three Records for the Same Operation

The JSON below illustrates structure only, with sensitive values omitted.

**Access log:**

```json
{
  "timestamp": "2026-11-18T10:00:00.184Z",
  "kind": "http_access",
  "service": "membership-api",
  "http_method": "PATCH",
  "http_route": "/api/tenants/{tenantId}/members/{memberId}/role",
  "http_status": 204,
  "duration_ms": 46,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "7f72d9b0-46c5-4a10-9997-4f2f27de764a"
}
```

**Audit event after business commit:**

```json
{
  "schema_version": 1,
  "event_id": "4d84d7b1-36e2-47de-9f1d-6f93ce1b5bf6",
  "kind": "security_audit",
  "occurred_at": "2026-11-18T10:00:00.170Z",
  "actor": {"type": "USER", "subject": "admin-17"},
  "tenant_id": "tenant-a",
  "action": "MEMBERSHIP_ROLE_CHANGED",
  "target": {"type": "TENANT_MEMBER", "id": "member-42"},
  "decision": "ALLOW",
  "outcome": "SUCCEEDED",
  "change": {"role": {"from": "VIEWER", "to": "EDITOR"}},
  "operation_id": "role-change-2026-11-18-01",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "7f72d9b0-46c5-4a10-9997-4f2f27de764a"
}
```

**Diagnostic log:**

```json
{
  "timestamp": "2026-11-18T10:00:00.155Z",
  "level": "INFO",
  "service": "membership-api",
  "logger": "RoleChangeService",
  "message": "Role change validation completed",
  "duration_ms": 8,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

The access log states HTTP succeeded; the audit event states **role changed from `VIEWER` to `EDITOR`**; the diagnostic log captures a processing step for troubleshooting. Do not dump full request bodies, access tokens, or personal data into any of the three.

## 3. Why HTTP Statuses and App Logs Cannot Replace Audit Logs

A `PATCH /members/{id}/role` request can hit several outcomes:

| Scenario | Observed HTTP Response | Appropriate Audit Event |
|---|---|---|
| Role updated, DB committed, response sent | `204 No Content` | `ROLE_CHANGED / SUCCEEDED` |
| Insufficient permissions, blocked before update | `403 Forbidden` | `ROLE_CHANGE_DENIED / DENIED` if in audit scope |
| Committed, then connection dropped before response | Caller sees timeout or transport error | Still record `ROLE_CHANGED / SUCCEEDED` because commit happened |
| Validation passed, then transaction rolled back | Usually `4xx/5xx` | Never emit **change succeeded**; optionally emit a separate failed-attempt event |
| Valid request where target role is already set | `200/204` per contract | `NO_CHANGE` or omit change event per defined policy |
| Async job created, returning `202 Accepted` | `202 Accepted` | `REQUEST_ACCEPTED`; emit `SUCCEEDED` only once the worker finishes |
| Retry after timeout of an already-committed request | May return `200/204` or replayed result | Never duplicate the business-change event; each HTTP attempt still gets an access log |

HTTP status describes the **request response**, not a mirror of database transactions or external state. Dropped connections prevent clients from seeing `204` even after commit; conversely, `202` confirms intake without proving final completion.

A diagnostic log such as:

```java
log.info("Role changed for member {}", memberId);
repository.save(member);
```

misleads investigators if the transaction rolls back afterward or `save` has not flushed/committed yet. Emitting audit success via an `INFO` log before commit lets investigators assume a role changed when the database never saved it.

**Distinguish three concepts:** action **requested** (attempt), **authorized** (decision), and **completed** (outcome). Every quality audit event must make clear which it records.

## 4. Designing Audit Events with Clear Semantics

Audit events should be **structured, schema-versioned records** rather than ad-hoc prose like `"admin updated user"`. Reference field model:

| Field | Meaning | Notes |
|---|---|---|
| `event_id` | Unique ID for the audit event | Generated and kept constant across redeliveries |
| `schema_version` | Audit schema version | Lets consumers evolve safely across schema updates |
| `occurred_at` | Timestamp when action/decision occurred | UTC timestamp with explicit offset |
| `recorded_at` | Timestamp when the store persisted the event | Useful when delivery lags; never replaces `occurred_at` |
| `actor.subject` | Authenticated principal identifier | Sourced from verified security context; never trust client headers/bodies |
| `actor.type` | `USER`, `SERVICE`, `SYSTEM`, `API_CLIENT`… | Separates human actions from automated tasks |
| `on_behalf_of` / `impersonator` | Delegation or impersonation context if applicable | Keep actor distinct from represented user |
| `tenant_id` | Associated tenant scope | Essential for multi-tenant actions; never blindly trust URL tenant IDs |
| `action` | Standardized domain verb | E.g., `MEMBERSHIP_ROLE_CHANGED`, `DATA_EXPORTED` |
| `target.type` and `target.id` | Type and ID of affected resource | May allow multiple targets; avoid copying sensitive payloads |
| `decision` | `ALLOW` or `DENY` for authorization checks | Separates permission decision from business outcome |
| `outcome` | `SUCCEEDED`, `FAILED`, `DENIED`, `UNKNOWN`… | Never lump timeouts into definite failures |
| `change` / `reason_code` | Summary of changes / approved reason codes | Allowlisted only; never dump whole entities |
| `request_id`, `trace_id` | Links request to traces and other logs | Never treat as user identity |
| `operation_id` | Stable ID for one business intent | Links retries and async jobs |

These fields form a **reference model**, not a mandatory naming standard. Choose stable semantics, document them in internal contracts, and keep them consistent across services.

### 4.1. Actor, Subject, and Tenant Must Be Server-Verified

Suppose a user sends:

```http
PATCH /api/tenants/tenant-b/members/member-7/role HTTP/1.1
Authorization: Bearer <signed-token>
X-Actor-Id: super-admin
X-Tenant-Id: tenant-a
Content-Type: application/json

{"role":"ADMIN"}
```

Never take `X-Actor-Id` as `actor.subject` or accept `X-Tenant-Id` as an authorized tenant when set by public callers. Extract identity from the verified security context, verify real tenant membership, and check target permissions. If an internal gateway forwards identity headers, enforce a dedicated trust boundary (mTLS, gateway header overwrite/anti-spoofing, and signed/delegated verification per architecture).

For service-to-service calls, record both `client_id`/service identity and `on_behalf_of` under trusted delegation. For scheduled jobs, never invent a human actor when `SYSTEM` acted; reference the originating request's `initiated_by` via a stored ID if relevant.

### 4.2. Avoiding Over-Auditing or Missing Critical Events

Not every `GET` warrants a business audit event; depending on product policy, reading sensitive records, exporting documents, or looking up accounts may require **read-access auditing**. By contrast, health checks generally belong only in access/metrics telemetry.

A sample event catalog:

| Category | Audit Events to Consider | Purpose |
|---|---|---|
| Auth & sessions | `LOGIN_SUCCEEDED`, `LOGIN_DENIED`, `SESSION_REVOKED` | Track access and anomalous sign-ins |
| Authorization | `ROLE_CHANGED`, `MEMBERSHIP_REVOKED`, `PERMISSION_DENIED` | Detect privilege escalation and unauthorized attempts |
| Sensitive data | `CUSTOMER_DATA_EXPORTED`, `RESTRICTED_RECORD_VIEWED` | Trace who viewed or exported sensitive records |
| Financial actions | `PAYMENT_APPROVED`, `REFUND_REQUESTED`, `REFUND_COMPLETED` | Track high-impact business operations |
| Configuration | `API_KEY_ROTATED`, `WEBHOOK_TARGET_CHANGED` | Audit integration and credential changes |
| System | `AUDIT_EXPORT_FAILED`, `POLICY_UPDATED` | Detect degradation of auditability itself |

Your event catalog should specify **states, criticality, minimal fields, and retention policies**. Never dump entire request bodies or entity snapshots "just in case"—copying sensitive data into audits expands the security blast radius.

## 5. Access Logs: Observing the HTTP Boundary

Access logs are typically emitted by reverse proxies, gateways, ingress controllers, or web servers. A request crossing three hops can produce three access logs, each measuring status and timing at its hop. Counting lines across all hops as one request set skews metrics.

Useful attributes:

- `service` / `instance` / `deployment_environment` identifying the handler.
- `http.method`, **route template** such as `/orders/{id}`, `http.response.status_code`.
- `duration_ms` or duration metric with explicit units.
- `request_id`, `trace_id`, and controlled correlation identifiers.
- Request/response sizes when useful, plus user agent or source info only when justified and data-protected.

**Never log raw URLs or query strings by default.** Requests like `GET /reset-password?token=...` or `GET /customers?email=...` leak secrets and PII straight into log pipelines. Replace dynamic paths with route templates or allowlist sanitizers, and exclude `Authorization`, `Cookie`, `Set-Cookie`, and credentials at every layer.

### 5.1. Access Logging with Spring Web MVC

Illustrative servlet filter (omitting imports and log encoder config to focus on field selection; add Servlet API, Spring MVC, and SLF4J imports matching your Spring Boot version):

```java
@Component
public class ApiAccessLogFilter extends OncePerRequestFilter {
    private static final Logger ACCESS =
            LoggerFactory.getLogger("http.access");

    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                    HttpServletResponse response,
                                    FilterChain chain)
            throws ServletException, IOException {

        long start = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMs = TimeUnit.NANOSECONDS
                    .toMillis(System.nanoTime() - start);

            Object matchedRoute = request.getAttribute(
                    HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);

            String route = matchedRoute instanceof String
                    ? (String) matchedRoute
                    : "(unmatched)";

            // Trace ID comes from server-managed tracing context.
            String traceId = MDC.get("traceId");

            ACCESS.info(
                "method={} route={} status={} duration_ms={} trace_id={}",
                request.getMethod(),
                route,
                response.getStatus(),
                elapsedMs,
                traceId == null ? "-" : traceId);
        }
    }
}
```

This illustrates a **synchronous request**. With Spring MVC async handling (`Callable`, `DeferredResult`, async dispatches), `finally` can execute before the async response finishes, logging a premature status/latency. In production, use proper async-completion hooks, Spring Observation/Micrometer, or server/gateway access logs. Likewise, order the filter appropriately with Spring Security so pre-controller `401/403` blocks are still observed.

`MDC.get("traceId")` is populated only if tracing binds trace IDs into MDC at the right moment; leave empty or use a placeholder when absent rather than inventing IDs. To emit structured JSON, configure a structured log encoder or tracing integration instead of concatenating client-supplied text.

### 5.2. Access Logs Are Not Authorization Logs

A `403 Forbidden` access log line shows the server rejected an HTTP request, yet does not necessarily reveal:

- Which rule failed: missing scope, cross-tenant check, missing ACL, or disabled feature.
- Which resource the caller tried to alter, if path IDs were normalized/masked.
- Which user stood behind the token or proxy (`client_ip` alone does not identify a user).
- Whether all side effects were genuinely prevented.

When investigations need those facts, emit an **authorization audit event** where trusted context exists, using safe `reason_code` values and policies avoiding cross-tenant resource disclosure.

## 6. Diagnostic Logs: For Debugging, Not Fake Business Records

Diagnostic logs live in controllers, services, repositories, HTTP clients, and workers. Common levels `DEBUG`, `INFO`, `WARN`, and `ERROR` tune verbosity and severity.

Example provider timeout log:

```json
{
  "timestamp": "2026-11-18T10:03:12.192Z",
  "level": "WARN",
  "service": "billing-api",
  "event": "payment_provider_timeout",
  "upstream": "payment-provider",
  "timeout_ms": 800,
  "attempt": 1,
  "retryable": false,
  "trace_id": "9af2e76bff7b40dea2bb21638ad7f2e6"
}
```

This captures which downstream stalled, configured timeout, retryability, and trace linkage without dumping payment payloads or tokens. Include stack traces selectively when useful and scrubbed of secrets; avoid logging the same stack repeatedly at every layer as an exception bubbles up.

SLF4J example:

```java
try {
    PaymentResult result = provider.charge(command);
    return result;
} catch (ProviderTimeoutException ex) {
    log.warn(
        "Payment provider timeout upstream={} timeout_ms={} operation_id={}",
        "payment-provider",
        configuredTimeoutMs,
        safeOperationId,
        ex);
    throw ex;
}
```

`safeOperationId` is an approved internal correlation ID—intentionally excluding card numbers, `Authorization`, provider bodies, and secrets. Under high traffic, avoid dumping full stack traces on every intermediate retry: metrics/counters and traces work better, reserving detailed stack diagnostics for final failure.

**Logging at `INFO` does not create an audit log:** diagnostic logs can be silenced, filtered, sampled, reformatted, or rotated away. When workflows require a complete event history, build a dedicated audit pipeline with explicit coverage and delivery guarantees.

## 7. Writing Audit Records at the Exact Database Transaction Boundary

Here lies the sharpest implementation difference: a `SUCCEEDED` audit event for a DB mutation must bind strictly to **the real commit**, never to an arbitrary `INFO` log emitted before commit.

### 7.1. Anti-Pattern: Logging Success Before Commit

```java
@Transactional
public void changeRole(UUID tenantId, UUID memberId, Role newRole) {
    Member member = members.findByIdAndTenantId(memberId, tenantId)
            .orElseThrow();
    member.setRole(newRole);

    log.info("AUDIT role changed member={} newRole={}",
             memberId, newRole);
    // If commit fails after this method returns, the log line still persists.
}
```

If the DB hits a deadlock, constraint failure, connection drop at commit, or an outer transaction marks rollback-only, the "role changed" log already escaped. Even placing it after `repository.save()` is insufficient because `save` is not `COMMIT`.

### 7.2. Same Transaction for Business Data and Audit Row

PostgreSQL table example:

```sql
CREATE TABLE audit_events (
    event_id        uuid PRIMARY KEY,
    schema_version  smallint NOT NULL,
    occurred_at     timestamptz NOT NULL,
    recorded_at     timestamptz NOT NULL DEFAULT now(),
    tenant_id       text,
    actor_subject   text NOT NULL,
    actor_type      text NOT NULL,
    action          text NOT NULL,
    target_type     text NOT NULL,
    target_id       text,
    decision        text NOT NULL,
    outcome         text NOT NULL,
    operation_id    text,
    request_id      text,
    trace_id        text,
    change_summary  jsonb,
    CONSTRAINT ck_audit_decision
        CHECK (decision IN ('ALLOW', 'DENY', 'NOT_APPLICABLE')),
    CONSTRAINT ck_audit_outcome
        CHECK (outcome IN ('SUCCEEDED', 'DENIED',
                          'FAILED', 'UNKNOWN', 'NO_CHANGE'))
);

CREATE INDEX idx_audit_tenant_time
    ON audit_events (tenant_id, occurred_at DESC);

CREATE INDEX idx_audit_operation
    ON audit_events (operation_id);
```

Tune indexes to query patterns and data policies. When `change_summary` uses JSONB, admit only low-sensitivity before/after pairs such as `VIEWER → EDITOR`—never financial details, passwords, tokens, or whole entities.

Illustrative Spring service:

```java
@Service
public class MemberRoleService {
    private final MemberRepository members;
    private final TenantAuthorization authorization;
    private final AuditEventRepository audits;

    public MemberRoleService(MemberRepository members,
                             TenantAuthorization authorization,
                             AuditEventRepository audits) {
        this.members = members;
        this.authorization = authorization;
        this.audits = audits;
    }

    @Transactional
    public void changeRole(RoleChangeCommand command,
                           AuthenticatedActor actor) {
        authorization.requireTenantAdmin(
                actor.subject(), command.tenantId());

        Member member = members.findByIdAndTenantId(
                command.memberId(), command.tenantId())
            .orElseThrow(() -> new ResourceNotFoundException());

        Role before = member.getRole();
        if (before == command.newRole()) {
            return; // NO_CHANGE per contract: do not emit ROLE_CHANGED.
        }

        member.setRole(command.newRole());

        // audits.save() shares the SAME transaction manager/DB
        // as members; if either write fails, both roll back together.
        audits.save(AuditEvent.roleChanged(
                UUID.randomUUID(),
                actor.subject(),
                command.tenantId(),
                member.getId(),
                before,
                command.newRole(),
                command.operationId()));
    }
}
```

`RoleChangeCommand`, `AuthenticatedActor`, `AuditEvent.roleChanged(...)`, repositories, and exceptions are illustrative domain types to implement in your app. `actor` must come from the verified security context, and invocations must pass through the Spring transaction proxy (self-calls like `this.changeRole(...)` bypass `@Transactional`).

Sharing **one database and transaction** guarantees that if the role update commits, the audit row commits with it, and on rollback both vanish cleanly. It does not by itself deliver audits to external archival stores or block privileged DBAs from altering tables directly without further safeguards.

For concurrent role updates, use optimistic locking (`@Version`) or conditional updates/locks so `before → after` accurately reflects committed transitions; otherwise two concurrent transactions can read the same old role, log inconsistent histories, or silently overwrite each other.

### 7.3. Auditing Denied Requests and Failed Attempts

An `ACCESS_DENIED` happens before mutating business state, often outside any write transaction. Emit a `DENIED` event to a dedicated security sink or separate transaction—explicitly marked as **denied**, never `SUCCEEDED`.

If you write a denial event inside a transaction that then rolls back when a security exception is thrown, the denial disappears; preserving it requires a controlled separate boundary/sink, such as an independent audit service invoked after the `DENY` decision. Avoid sprinkling `REQUIRES_NEW` inside large transactions without evaluating locking, failures, and desired atomicity.

For technical failures:

- Audit an **attempt** if required by policy: `ROLE_CHANGE_ATTEMPTED / FAILED` with `reason_code=DB_UNAVAILABLE`.
- Never emit `ROLE_CHANGED / SUCCEEDED` if the transaction did not commit.
- When the outcome is uncertain (e.g., gateway timeout after calling an external payment provider), record `UNKNOWN` and emit a resolution event once reconciled rather than assuming failure.

**Do not necessarily store every guessed resource ID on denials.** When attackers probe millions of IDs, protect denial audits against flooding, enforce retention, and never reveal internal details to callers. Evidence-preservation policies must balance high-value denials, rate limits, and storage cost.

## 8. When Audits Must Live Externally: Transactional Outbox

Single-transaction DB writes only guarantee **local** atomicity. Shipping audits to a SIEM, dedicated WORM archive, or analytics store introduces the "dual write" problem: the DB commits, yet external audit delivery fails.

A standard solution is the transactional outbox:

```mermaid
sequenceDiagram
    autonumber
    participant API as Spring REST API
    participant DB as Database
    participant W as Audit exporter
    participant S as Audit store / SIEM
    API->>DB: BEGIN
    API->>DB: UPDATE member role
    API->>DB: INSERT audit_event + audit_outbox
    API->>DB: COMMIT
    DB-->>API: Committed
    API-->>API: Return HTTP 204
    W->>DB: Claim audit_outbox (short tx)
    DB-->>W: Event data
    W->>S: Send fixed event_id
    S-->>W: ACK
    W->>DB: Mark delivered
```

Here, **business mutation, audit row, and outbox record commit atomically**. The exporter worker retries failed deliveries with bounded backoff, monitors backlog age, and marks items delivered upon acknowledgment. Because a worker can crash after the sink accepts an event but before marking `delivered`, events can arrive **more than once**. Sinks must deduplicate by `event_id` or process idempotently—never claim outbox delivers "exactly once" by magic.

If the external audit store goes down for hours, business transactions can still succeed per policy because the outbox persists durably and alerts on backlog. Conversely, ultra-sensitive operations requiring confirmed external audit persistence beforehand may choose to **fail closed** if even local audit persistence fails. Match that choice to risk classification and operational policy—never silently swallow audit failures while claiming full auditability.

### 8.1. Delivering Events Accurately Across Edge Failures

| Failure Point | What Remains Saved | Interpretation / Recovery |
|---|---|---|
| Before `COMMIT` | Business change, audit, and outbox all roll back | No `SUCCEEDED` audit; optional separate attempt log |
| After `COMMIT`, before HTTP response | Business, audit, and outbox persisted | Valid successful event despite client timeout |
| After `COMMIT`, before worker sends | Pending outbox row | Another worker delivers later |
| After sink ACKs, before worker marks done | Sink has event, outbox still pending | Retry with same `event_id`; sink deduplicates |
| Audit sink unavailable | Growing outbox backlog | Alert on backlog age, retry with controlled backoff |
| Client retries same idempotency key | Second HTTP attempt logged | No second business mutation or `SUCCEEDED` audit on replay |

In multi-system workflows, **"request accepted" differs from "external action completed."** For example, `POST /exports` returns `202` when creating the job; only when the worker finishes exporting does it emit `DATA_EXPORT_COMPLETED`, while denied requests emit `DATA_EXPORT_DENIED` per policy.

## 9. Correlating Access, Audit, and Diagnostic Logs

In microservices, each service keeps its own logs. Link them using:

- **Trace ID:** connects spans across a distributed flow; managed by tracing, carries no secrets.
- **Span ID:** identifies the current hop/step within a trace.
- **Request ID:** identifies one HTTP request/hop per gateway or service rules; retries typically get new request IDs.
- **Operation ID:** identifies **one logical business intent** across HTTP attempts, retries, and background jobs—derived either from a tenant/payload-scoped idempotency key or a stable internal ID.
- **Event ID:** identifies a **specific audit record** for deduplication and delivery confirmation.

```text
Operation O-17: role change for member-42
  ├─ Request R-1: PATCH /role  → server COMMITs, response lost
  │    ├─ Access log: R-1, server status=204
  │    ├─ Audit: event E-9, ROLE_CHANGED / SUCCEEDED
  │    └─ Diagnostic: commit completed, trace T-1
  └─ Request R-2: retry with same operation key
       ├─ Access log: R-2, status=204
       ├─ Audit: no second ROLE_CHANGED emitted
       └─ Diagnostic: idempotency replay, trace T-2
```

Never force `request_id == operation_id` or assume one trace equals one business action: queues, callbacks, workers, and retries spawn new traces. Store `parent_operation_id` or idempotency/causation keys inside controlled internal metadata.

### 9.1. Trace Propagation

Services propagate trace context via W3C headers such as `traceparent` and `tracestate`. OpenTelemetry/Micrometer Tracing creates spans and binds trace/span IDs to logs depending on config and library version.

Never allow client-supplied `X-Request-ID` values containing CR/LF characters or unbounded strings straight into logs. Validate/normalize at ingress, cap lengths, and regenerate per policy. Trace context crosses trust boundaries too; never treat trace IDs as authentication or authorization proof.

### 9.2. Avoiding Metric Cardinality Explosion

For dashboards:

```text
http_server_requests_total{
  service="membership-api",
  route="/api/tenants/{tenantId}/members/{memberId}/role",
  method="PATCH",
  status="204"
}
```

`service`, `route template`, `method`, and `status` have far lower cardinality than `memberId`, `requestId`, `traceId`, or `operationId`. Never turn unique IDs into metric labels; keep them in access-controlled logs and traces. Index audit stores appropriately for queries instead of misusing high-cardinality metric pipelines as an audit database.

Rising `5xx` counts, p95 latency spikes, and growing outbox backlogs are **monitoring signals**, not proof that a resource was accessed without permission. During investigations, use metrics to narrow scope and query audit events by time window, actor, tenant, target, and operation ID.

## 10. Integrity, Security, and Log Lifecycle

Audit logs cover sensitive actions and permissions and demand strict protection.

### 10.1. Access Control for Log Stores

- Applications insert audits using a **least-privilege `INSERT` account**, restricting `UPDATE`/`DELETE` on written rows.
- Operations staff should not automatically read every tenant's audits; enforce scoped query permissions and audit sensitive audit reads/exports per policy.
- Separate application-ops roles from audit-storage administration where feasible so someone under investigation cannot erase or alter their own trail.
- Enforce backups, restore testing, encryption in transit/at rest, and key management aligned with data classification.

Merely making a table append-only **does not guarantee immutability**: DBAs or privileged OS processes can still tamper with rows. When tamper-evidence is needed, add **tamper-evident** mechanisms such as hash chaining/digital signatures periodically anchored externally, or immutable/WORM storage with retention locks. A hash chain stored solely inside the same database a full admin can rewrite offers weak tamper resistance.

### 10.2. Keeping Secrets Out of Logs

Exclude:

- `Authorization: Bearer ...`, `Cookie`, `Set-Cookie`, API keys, refresh tokens, private keys, passwords, and OTPs.
- Full request/response bodies containing personal, address, financial, or sensitive document data lacking defined processing and protection controls.
- Sensitive SQL bind parameters, raw client-controlled headers, token-bearing stack traces, and credential-bearing exception messages.
- Unnecessary before/after values of non-audited fields.

Record the action and an **allowlist of fields** (e.g., `role: VIEWER → EDITOR`); for sensitive fields like account numbers, log `"billing account changed"` with an internal reference and version rather than raw values. Restrict log-reading privileges to prevent combining data across logs to reconstruct personal information.

### 10.3. Retention, Erasure, and Verifiability

Access and diagnostic logs can expire earlier or adjust verbosity per operational need. Audits typically require longer retention, yet never keep everything forever by default. When handling personal-data erasure or correction requests, balance them against legal audit obligations using approved policies—potentially employing pseudonymization, tighter access controls, or tiered retention by event type.

Use UTC ISO 8601 timestamps, synchronized clocks, and both `occurred_at` and `recorded_at` to spot delivery lag. Never assume events from distributed services/regions arrive in strict timestamp order; when sequence matters, attach resource versions or sequence numbers rather than trusting cross-node wall clocks alone.

### 10.4. When the Log Pipeline Fails

Define explicit failure policies:

| Failure | Intended Behavior |
|---|---|
| Diagnostic logs fail to ship to collector | App keeps running; alert on reduced visibility, never block threads synchronously on logs |
| Access logs stop collecting | Reduced HTTP forensics; monitor agent health, buffer/drop policies, and metrics |
| Atomic audit-row write fails | For mandatory audit events, business transaction rolls back / fails closed |
| Audit outbox fills or stalls | Alert/error on backlog age, cap backlog; policy dictates whether new mutations pause |
| Duplicate event delivery | Deduplicate by `event_id`; never record two business mutations |
| Audit store tampering detected | Integrity alert, checkpoint reconciliation, access investigation |

Never rely on a best-effort `INFO` log pipeline as the **sole record** for mandatory audits. Conversely, never route every debug log through strict synchronous persistence that drags down API latency.

## 11. Testing Access, Audit, and Diagnostic Logs

Log tests should verify **content, timing, durability, authorization, and resilience**, not merely whether `log.info()` was invoked.

### 11.1. HTTP and Business Test Matrix

| Case | Expected Access Log | Expected Audit Log | Expected Diagnostic Log |
|---|---|---|---|
| Valid `PATCH role`, committed | One line, status `204` | `ROLE_CHANGED / SUCCEEDED` with actor, tenant, target, old/new role | No error needed; optional trace/timing |
| Missing token, rejected | One `401` line | `AUTHENTICATION_DENIED` if catalog requires | Never log token; safe security signal only |
| Valid token, missing tenant permission | One `403` or `404` per contract | `ROLE_CHANGE_DENIED / DENIED` if in scope | No per-request business stack trace |
| DB rollback during update | One `5xx` or matching error line | No `ROLE_CHANGED / SUCCEEDED`; optional `FAILED` attempt | Safe DB error with trace |
| Request commits, client times out | Gateway may show transport error; server access shows committed status | One durable success event | Optional response-write error log |
| Retry with same operation key | Two access records for two HTTP attempts | One business change; no duplicate `SUCCEEDED` | Diagnostic may note replay |
| `POST /exports` returns `202`, job pending | Access `202` | `EXPORT_REQUEST_ACCEPTED`, not yet `EXPORT_COMPLETED` | Worker emits separate diagnostics |
| Worker finishes export | No new API HTTP access log required | `EXPORT_COMPLETED` with actor/initiator and job ID | Records duration, file-processing trace |
| Audit collector unavailable | Requests still logged per infra | Event stays in outbox, retries/alerts; or fails closed per policy | Diagnostics on sink/backlog |

### 11.2. Testing Spring Transactions to Prevent False Audits

Illustrative test using Section 7's services/repositories (assuming test fixtures seed a tenant admin and target member; real tests use Spring Boot Test, MockMvc, and a production-like test database):

```java
@SpringBootTest
class RoleAuditIntegrationTest {
    @Autowired MemberRoleService roleService;
    @Autowired MemberRepository members;
    @Autowired AuditEventRepository audits;

    @Test
    void committedRoleChangeHasOneMatchingAuditEvent() {
        // Fixture: tenant A, member M, role VIEWER.
        UUID memberId = fixtureMemberId();
        RoleChangeCommand command = new RoleChangeCommand(
                fixtureTenantId(), memberId, Role.EDITOR, "op-100");

        roleService.changeRole(command, fixtureTenantAdmin());

        assertThat(members.findById(memberId).orElseThrow().getRole())
                .isEqualTo(Role.EDITOR);
        assertThat(audits.countByOperationIdAndAction(
                "op-100", "MEMBERSHIP_ROLE_CHANGED"))
                .isEqualTo(1);
    }
}
```

This is an **integration skeleton**, not a standalone runnable file: supply fixtures and domain types. Never wrap the test method itself in `@Transactional` when verifying **committed state after service return**—a test transaction alters commit/rollback behavior and invalidates assertions.

To test rollbacks, force the audit insert or a DB constraint to fail **within the same transaction**, then verify neither the role changed nor any `SUCCEEDED` audit row persisted. Never test rollback by mocking all repositories and asserting `verify(auditRepo).save(...)`—a method call does not prove database atomicity.

### 11.3. Testing Idempotency, Retries, and the Outbox

For a given operation ID:

1. Send the first request and intentionally drop the response **after commit**.
2. Retry with the same idempotency key and payload.
3. Verify the DB mutated once and `ROLE_CHANGED / SUCCEEDED` appears once, while access logs show two HTTP lines.
4. Kill the audit exporter worker after the sink accepts an event but before ACK, then restart; verify the sink does not create duplicate records for the same `event_id`.
5. Simulate a slow or failing sink; verify outbox backlog tracking, backoff retries, attempt caps, and alerts.

Scoping idempotency keys solely by URL without tenant, actor, and payload risks collisions or returning another user's response. Avoid storing untrusted or sensitive raw client keys in audits; prefer a normalized internal `operation_id`.

### 11.4. Testing Against Secret and PII Leaks

Send a test request with:

```http
GET /api/customers?email=private%40example.invalid HTTP/1.1
Authorization: Bearer test-secret-do-not-log
Cookie: session=test-cookie-do-not-log
X-Request-ID: injected%0AFAKE-AUDIT-ENTRY
```

Capture output via a test appender/sink and assert:

- Zero occurrences of `test-secret-do-not-log`, `test-cookie-do-not-log`, or disallowed email strings.
- No raw query strings in access logs; route normalizes to `/api/customers`.
- No forged extra log lines from `X-Request-ID` CR/LF or control chars; IDs are validated and normalized.
- Audit events read `actor` from the verified security context, never self-asserted headers.
- Exception handlers leak no secrets or sensitive stack traces into responses or diagnostic logs.

Test the entire pipeline: gateways, servlet containers, HTTP clients, ORMs, security frameworks, and agents can all leak data beyond developer-written log calls.

## 12. Incident Investigation Workflow Using All Three Log Types

Suppose at 14:05 a user notices a member's permissions changed unexpectedly:

1. **Start in audit logs:** query `target.type=TENANT_MEMBER`, `target.id`, tenant, and time window. Retrieve `actor.subject`, `action`, `before/after`, `outcome`, and `operation_id` for the committed change.
2. **Pivot to access logs:** use `request_id`/`trace_id` to find the corresponding HTTP request and any retries. Check route, status, timing, policy-valid traffic source, and repeated calls.
3. **Check diagnostic logs / traces:** follow the trace to see which service verified permissions, whether SQL/transactions errored, and whether retries or timeouts occurred—pinpointing bugs or misconfigurations.
4. **Reconcile current state:** verify DB state and change history; distinguish a second separate action, a retry of the same operation, or duplicate event delivery.
5. **Audit the evidence itself:** check for audit pipeline backlogs, dropped events, clock skew, log tampering, or expired retention, noting any limits on conclusions.

Lookup flow:

```mermaid
flowchart LR
    AUD["Audit: actor + target + action + outcome"] -->|"request_id / trace_id"| ACC["Access: method + route + status + latency"]
    ACC -->|"trace_id / span_id"| DIA["Diagnostic: code + dependency + exception"]
    AUD -->|"operation_id"| BIZ["DB state / idempotency / job"]
    DIA --> BIZ
```

Never search only for `ERROR` and conclude nothing happened. Errors can happen while writing responses or shipping logs to collectors **after the business transaction already committed**.

## 13. Common Misconceptions

| Claim | Why It Is Wrong or Incomplete | Better Design |
|---|---|---|
| "An access log `200` proves the business operation finished." | `202` may mean intake only, responses can precede side effects, or contracts don't represent commit state. | Rely on DB state / outcome events; separate accepted from completed. |
| "Calling `log.info('updated')` is audit logging." | Can run before commit, get sampled/rotated, and omit actor/action/target. | Structured, durable audit events at exact transaction boundaries. |
| "Logging IP addresses tells us who acted." | IPs belong to NATs/proxies/shared hosts and never prove authenticated principals. | Record verified `actor.subject`, tenant, and delegation; keep IP secondary. |
| "Log full bodies for easy debugging." | Leaks tokens, personal data, and secrets. | Allowlisted fields, data classification, masking, and retention control. |
| "Send success audits over HTTP after commit; ignore failures." | Crashes between commit and HTTP call lose audit trails. | Transactional outbox or equivalent durable delivery. |
| "Outbox guarantees exactly-once delivery." | Worker crash before ACK triggers redelivery. | Deduplicate by `event_id` under at-least-once delivery. |
| "No audit row proves no action occurred." | Pipelines can lose events, non-DB paths can mutate state, or paths lacked instrumentation. | Verify coverage, pipeline health, backlogs, and corroborating evidence. |
| "Audits must be unpurgable plain-text logs." | Lacks integrity proofs, violates data minimization, and clashes with retention rules. | Structured events, tamper-evident verification, justified retention. |
| "Trace ID equals user ID." | Trace IDs are diagnostic correlation tokens, not identity claims. | Source audit actors from verified security identities. |
| "If a user retries, emit two success audits." | Retrying one operation may commit only once. | Separate HTTP attempts from business events via operation IDs and idempotency. |

## 14. Practice Exercises

### Exercise 1 — Classifying Logs by Scenario

Given 6 requests: `GET /health`, `GET /orders/{id}`, `PATCH /members/{id}/role`, `POST /exports` returning `202`, worker completing the export, and a `403` permission denial. For each, decide which access log, audit event, and diagnostic log should exist, and explain why worker export completion may produce no new API HTTP access log.

*Hint:* emit audits specifically for security/business-significant actions (including sensitive reads per policy); emit diagnostic logs only when useful diagnostic data exists rather than blindly generating every log level for every call.

### Exercise 2 — Finding Pre-Commit Audit Bugs

Inspect:

```java
@Transactional
public void refund(UUID paymentId) {
    Payment p = payments.findById(paymentId).orElseThrow();
    log.info("AUDIT refund completed id={}", paymentId);
    p.setStatus(PaymentStatus.REFUNDED);
    paymentProvider.refund(paymentId); // HTTP inside transaction
}
```

Identify three flaws: log timing, external HTTP inside a transaction, and provider refund state potentially diverging from the DB. Design `REFUND_PENDING`, `REFUND_UNKNOWN`, and `REFUNDED` states paired with an outbox, idempotency, and audit events so completion is recorded only once true outcome is confirmed.

### Exercise 3 — Designing Schema and Retention

Design an audit table for `LOGIN_DENIED`, `MEMBERSHIP_ROLE_CHANGED`, and `EXPORT_COMPLETED`. Specify required vs. nullable fields, actor/tenant identification, schema version, timestamps, event ID, operation ID, allowed before/after fields, integrity mechanisms, and sensitivity-tiered retention. Explain why access tokens and raw exported data must never go into `change_summary`.

### Exercise 4 — Writing Error and Retry Tests

Using Spring Boot and a test database, force a transaction rollback after changing a role and assert neither the DB nor `ROLE_CHANGED / SUCCEEDED` changed. Next, simulate commit success with a dropped response, retry with the same idempotency key, and assert one business change, one audit success, and two access attempts. Finally, make the audit exporter send the same event ID twice and verify sink deduplication.

### Exercise 5 — Incident Investigation

Construct sample records: an access log `PATCH` status `204`, an audit event `ROLE_CHANGED`, and a diagnostic log `timeout while writing response`. Use `trace_id`, `request_id`, and `operation_id` to explain why the client thought the call failed while the database committed, and propose how the UI should display the result upon retry.

## 15. Pre-Deployment Checklist

- [ ] Clear catalog listing which HTTP requests, security decisions, and business actions require access, audit, and diagnostic logs.
- [ ] Each log class has its own schema, owner, pipeline, retention, access controls, and protection policy.
- [ ] Access logs record route template, status, and duration—no raw secrets, queries, or bodies.
- [ ] Audit events carry verified actor, tenant, action, target, decision, outcome, timestamp, and correlation IDs.
- [ ] `SUCCEEDED` audits for DB writes commit atomically with business state; rollbacks never emit false successes.
- [ ] Failed or denied security events have a separate durable write path so rollbacks never erase them.
- [ ] Async workflows distinguish `ACCEPTED` from `COMPLETED`; HTTP retries never duplicate business audits.
- [ ] External audit shipping uses an outbox/retry mechanism, `event_id` deduplication, backlog monitoring, and an explicit failure policy.
- [ ] Tamper-resistance/integrity verification matches risk; read, write, and delete rights are strictly restricted.
- [ ] Logs, traces, and operations correlate cleanly; unique IDs stay out of high-cardinality metric labels.
- [ ] Tests verify zero tokens/PII in logs, `401/403` handling, commit/rollback behavior, retries, exporter crashes, and pipeline outages.
- [ ] Investigation runbooks distinguish HTTP responses, true business state, and potentially incomplete log evidence.

**Principle to remember:** Access logs capture the **HTTP access trail**; diagnostic logs capture **clues for root-cause debugging**; audit logs capture **accountable business and security events and decisions**. The three complement each other yet carry distinct requirements for semantics, transaction boundaries, completeness, integrity, and access control. A well-observed REST API lets teams link those trails together while proving **what actually occurred**—even when clients time out, requests retry, or log pipelines fail.
