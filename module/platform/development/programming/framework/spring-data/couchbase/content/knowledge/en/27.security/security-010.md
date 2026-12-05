# Limiting Sensitive Data in Logs, Errors, and Returned Results

## Lesson Objectives

In a **Spring Data Couchbase** system, a document may hold `tenantId`, `status`, `createdAt`, and confidential fields such as `paymentReference`, personal identifiers, or business tokens. An application can store data with proper permissions and even encrypt fields using `@Encrypted`, yet still leak data when calling `logger.debug("{}", entity)`, returning entities directly from REST endpoints, or letting exceptions containing SQL++ statements, parameters, and document IDs escape into HTTP responses.

This lesson, **"Limiting Sensitive Data in Logs, Errors, and Returned Results,"** in the **Security** chapter of `SPRING_DATA_COUCHBASE`, focuses on **data minimization**, **redaction**, **error contracts**, and **response shaping** across the entire request lifecycle. Examples connect to document mapping, `CouchbaseRepository`, `CouchbaseTemplate`, Java SDK KV/SQL++, TTL/CAS, transactions, reactive access, RBAC, and tenant isolation.

After this lesson, you will be able to:

- Identify sensitive data across **HTTP requests/responses, application logs, SDK errors, query profiles, traces, metrics, audit events, exports**, and FLE-decrypted values.
- Design **DTO allowlists** without returning Couchbase entities directly; enforce tenant/object/field authorization before serialization.
- Use structured logging **strictly with allowed fields**, server-generated correlation IDs, and zero payload/secret logging.
- Build an **HTTP error contract** using stable error codes, `ProblemDetail`, generic messages, and request IDs—never returning SQL++, stack traces, Couchbase error contexts, keyspaces, secrets, or other tenant owners.
- Distinguish **401, 403, 404, 409, 400/422, 429, 503, and 500** per contract without creating cross-tenant existence oracles.
- Control sensitive information in `clientContextId`, log levels, HTTP access logs, gateways, Actuator, traces, and monitoring backends.
- Write negative tests against responses and logs to detect leaks even when repositories and FLE behave properly.
- Create checklists and runbooks for incidents where sensitive data enters logs or leaks to unauthorized users.

> **Lab Assumptions:** Bucket `training`, scope `commerce`, collection `orders`; compatible Spring Boot, Spring Data Couchbase, and Java SDK versions. All secrets in examples are **synthetic**, never real data. `@Encrypted`/`CryptoManager` setup is a supporting context when Field Level Encryption (FLE) is used, not a prerequisite for data-minimization practices. Log retention, personal data, and incident notification timelines must follow your actual legal and organizational policies.

## 1. Data Boundaries: Safe Storage Does Not Guarantee Safe Output

An order request typically passes through many places that can record or display data:

```mermaid
flowchart LR
    U["Client + token"]
    G["Gateway / WAF / access log"]
    C["Controller + authentication"]
    S["Service + tenant/field authorization"]
    DB["Spring Data / SDK ↔ Couchbase"]
    DTO["Response DTO allowlist"]
    R["HTTP response"]
    LOG["App logs / traces / metrics"]
    U --> G --> C --> S --> DB
    DB --> S --> DTO --> R
    G -.-> LOG
    C -.-> LOG
    S -.-> LOG
    DB -.-> LOG
```

**Four primary leak channels:**

1. **Success outputs:** Controllers returning an `Order` entity, raw `JsonObject`, `SELECT o.*`, or `ResponseEntity<Object>` containing fields the caller lacks permission to view.
2. **Error outputs:** Exception messages/stack traces, Couchbase `ErrorContext`, SQL++ statements/parameters, or validation rejected values returned as JSON `detail`.
3. **Operational telemetry:** Application/access/security/audit logs, request/response body logging, tracing spans, query profiles, metric labels, or support bundles.
4. **Downstream copies:** Caches, search/analytics, message brokers, CSV exports, emails, screenshots/tickets, and dashboards receiving decrypted entities.

**Core principle:** Just because a service *can read* data does not mean the service *should log it* or the caller *may view it*. Couchbase RBAC restricts database accounts by resource; application authorization restricts end users by tenant/object/field. FLE protects fields at storage time, yet **after decryption in Java, the field is plaintext again**.

### 1.1. Data Categories to Classify

| Category | Example | Default for Logs / Responses |
| --- | --- | --- |
| **Credentials/secrets** | DB password, API key, JWT, session cookie, KMS key, FLE key material | **Never log, never echo**; never put in URLs |
| **Identifying data** | Email, phone, full name, government ID numbers | Never log raw; return in responses only with valid purpose/permission |
| **Sensitive business data** | `paymentReference`, balances, transaction details, addresses | Field-level authorization + DTO minimization |
| **Tenant/object data** | `tenantId`, document ID, owner, scope/collection | Can be sensitive; never echo another tenant's owner |
| **Operational metadata** | Template ID, random request ID, latency, outcome, error code | Allowed per allowlist and retention |
| **Ciphertext/FLE envelopes** | `encrypted$paymentReference`, `kid`, `alg`, ciphertext | Do not assume public; avoid returning/logging raw |
| **Query diagnostics** | SQL++ text, parameters, index names, error contexts, retry histories | Restricted diagnostic channels only, redacted |

Not every `tenantId` is a strict secret, yet it can disclose customer relationships. A `documentId` might contain an email or order reference. Hence **even non-password fields** may require pseudonymization and log access controls.

### 1.2. Data Minimization vs. Masking

- **Minimization:** omit the field from responses and logs entirely from the start. This is priority one.
- **Redaction:** strip the sensitive value completely before emitting (e.g. `[REDACTED]`).
- **Masking:** keep only a partial slice when business rules genuinely permit, such as the last four characters of a reference. The remainder can still be sensitive.
- **Pseudonymization:** replace IDs with indirect references governed by keys/salts/linkability controls. **Unsalted SHA-256 of an email** is vulnerable to dictionary attacks; never treat it as anonymization.
- **Encryption:** protects contents at rest/in transit within design scope; **does not reduce what a service returns after decryption**.

> A solid logging policy starts with an **allowlist of fields useful for investigation**, not calling `toString()` on entire objects and slapping on a regex to "hide passwords".

## 2. Designing Outputs from a Narrow Public Contract

### 2.1. Persistence Entities Differ from HTTP Response Models

Example persistence-only entity:

```java
package com.example.orders.domain;

import com.couchbase.client.java.encryption.annotation.Encrypted;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;

@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;
    private String tenantId;
    private String status;
    private String createdAt;
    private long total;
    @Encrypted
    private String paymentReference;

    protected OrderDocument() {}

    public OrderDocument(
            String id, String tenantId, String status,
            String createdAt, long total, String paymentReference) {
        this.id = id;
        this.tenantId = tenantId;
        this.status = status;
        this.createdAt = createdAt;
        this.total = total;
        this.paymentReference = paymentReference;
    }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public String getCreatedAt() { return createdAt; }
    public long getTotal() { return total; }
    public String getPaymentReference() { return paymentReference; }
}
```

When FLE is configured properly, Spring Data **decrypts** `paymentReference` into the entity. **Never** make `OrderDocument` your HTTP JSON contract. Separate narrow response DTOs:

```java
package com.example.orders.api;

public record OrderSummaryResponse(
    String id, String status, String createdAt, long total
) {}

public record OrderPaymentReferenceResponse(
    String id, String paymentReference
) {}
```

These two DTOs serve **different purposes and permission tiers**:

- `OrderSummaryResponse` omits `paymentReference` and `tenantId`, so serializers cannot accidentally expose them when new getters are added to the entity.
- `OrderPaymentReferenceResponse` is built only in a **dedicated use case** after verifying the principal is permitted to view payment details and owns the tenant's document.
- In JSON responses, return `id` only if document IDs contain no sensitive data and callers may see them. If internal keys embed PII, expose a separate opaque public ID.

**Never rely solely on `@JsonIgnore` on entities:** it affects only specific JSON serializer paths and does not stop `toString()` logging, raw SQL++ results, other Jackson mappers, gRPC/protobuf, CSV exports, or template getters. Explicit DTO allowlists clarify contracts and contain blast radius as entity schemas evolve.

### 2.2. Why Lombok `@Data` and Record `toString` Are Hazardous

```java
// DO NOT DO THIS in production code handling sensitive fields:
log.debug("Loaded order: {}", orderDocument);
log.info("Request payload: {}", createOrderRequest);
log.error("Search result: {}", result.rowsAsObject());
```

Lombok `@Data` generates `toString()` printing all fields, including `@Encrypted` fields **already decrypted** into the Java object. Java records likewise generate `toString()` from all components. Logging raw `ex` objects can include SDK diagnostics and request data. **Never** treat `DEBUG` level as safe: log levels get toggled temporarily, and outputs linger in collectors and backups far longer than intended.

If debugging needs `toString()`, write a **safe representation** printing only fixed non-sensitive fields rather than letting auto-generated `toString()` or serializers dictate security policy.

### 2.3. Field-Level Permissions Must Be Checked in the Service

Permission to list orders **does not implicitly grant** permission to view `paymentReference`. Model explicit scopes:

```text
read:orders:summary       -> returns OrderSummaryResponse
read:orders:payment-ref   -> returns OrderPaymentReferenceResponse
export:orders             -> separate, with approval/auditing and retention
```

These role names are **illustrative application permissions**, not Couchbase role names. Protected-field permissions must be checked **alongside tenant/object ownership**—not merely relying on the DB account holding Data Reader. If a user lacks permission, never construct a DTO containing the secret and ask the frontend to hide it.

### 2.4. Controlling Responses per API Contract

| Endpoint | What Is Returned | What Must Never Leak |
| --- | --- | --- |
| `GET /orders` | Public ID, status, timestamp, total if permitted | FLE envelopes, references, doc metadata, query plans |
| `GET /orders/{id}` | Summary or detail DTO matching permissions | Another tenant's owner, secret fields |
| `GET /orders/{id}/payment-reference` | Reference only with dedicated permission + ownership | Returned to summary-only users |
| `POST /orders` | Created ID, status, stable URL if applicable | Request bodies with PII, credentials, internal keyspaces |
| `PATCH /orders/{id}` | New status, public version per contract | Raw CAS/exception internals unless required |
| `GET /exports/{jobId}` | Authorized short-lived download URL, audited | Cross-tenant exports, presigned URLs in logs |

Pagination/`COUNT` can also leak another tenant's record volumes even without PII in rows. Apply the exact same **verified tenant filter** across lists, counts, searches, exports, and caches.

## 3. Blocking BOLA/IDOR Before Constructing Response DTOs

A document key is a data address, **not proof of ownership**. In a shared collection, `CouchbaseRepository.findById(id)` can fetch another tenant's document when the DB credential holds collection access; the service must verify tenant ownership **before mapping to DTOs**.

### 3.1. Verified Context and Purposeful Exception

```java
package com.example.orders.security;

public record VerifiedTenantContext(
    String tenantId, String principalRef
) {
    public VerifiedTenantContext {
        if (tenantId == null || tenantId.isBlank()
                || principalRef == null || principalRef.isBlank()) {
            throw new IllegalArgumentException(
                "Verified tenant context required");
        }
    }
}

public final class ResourceNotVisibleException
        extends RuntimeException {
    // Never include actual owner, document content, or ID in the message.
    public ResourceNotVisibleException() {
        super("Resource not visible");
    }
}
```

**Java note:** In a real project, `VerifiedTenantContext` and `ResourceNotVisibleException` belong in **separate Java files** since both are public top-level types. An immutable `record` **does not prove** the tenant was verified: construct it solely inside a resolver/factory after authentication and membership/entitlement checks, never from raw HTTP `X-Tenant-Id`.

### 3.2. Service Returning Summaries Only to Owners

Repository bean created by Spring Data when repository scanning is enabled:

```java
package com.example.orders.repository;

import com.example.orders.domain.OrderDocument;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

```java
package com.example.orders.service;

import com.example.orders.api.OrderSummaryResponse;
import com.example.orders.domain.OrderDocument;
import com.example.orders.repository.OrderRepository;
import com.example.orders.security.VerifiedTenantContext;
import com.example.orders.security.ResourceNotVisibleException;
import org.springframework.stereotype.Service;

@Service
public final class OrderSummaryService {
    private final OrderRepository orders;

    public OrderSummaryService(OrderRepository orders) {
        this.orders = orders;
    }

    public OrderSummaryResponse getSummary(
            String id, VerifiedTenantContext tenant) {
        if (tenant == null || id == null || id.isBlank()) {
            throw new IllegalArgumentException("Invalid request");
        }
        OrderDocument document = orders.findById(id)
            .orElseThrow(ResourceNotVisibleException::new);

        if (!tenant.tenantId().equals(document.getTenantId())) {
            // Identical exception type as a non-existent ID.
            throw new ResourceNotVisibleException();
        }

        // Never call document.toString(), log raw JSON, or return
        // the full entity that may have been decrypted by FLE.
        return new OrderSummaryResponse(
            document.getId(), document.getStatus(),
            document.getCreatedAt(), document.getTotal());
    }
}
```

**Two distinct paths**—missing ID and foreign-tenant ID—converge on "not visible", typically mapped to **404** per API contract to avoid existence oracles. Consistency across HTTP status, message, and body should also cover headers and timing considerations per threat model; never reveal the real `tenantId` of another document.

A service reading `paymentReference` must perform an **additional field-permission check** before mapping to `OrderPaymentReferenceResponse`. Never add a client-controlled `includeSensitive=true` flag to the same method without authorization checks.

### 3.3. Verify Permissions Before Logging Errors

Anti-pattern:

```java
// DO NOT DO THIS: cross-tenant details leaked into logs.
log.warn("Wrong tenant: requested={}, actual={}, doc={}",
    tenant.tenantId(), document.getTenantId(), document);
throw new ResourceNotVisibleException();
```

Here the HTTP response hid the details, yet **logs leaked the owner and full document**. To audit denials, log `reasonCode=OWNERSHIP_MISMATCH` and a correlation ID—never raw owner IDs, document bodies, or secret fields. Rate-limit and apply retention to denial events to avoid log-amplification DoS.

Source: [OWASP API1 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/), [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 4. SQL++ Queries: `SELECT` Only Allowed Fields and Never Log Parameters

### 4.1. Avoid `SELECT o.*` in Public Endpoints

```sql
-- NOT recommended for a REST summary endpoint:
SELECT o.*, META(o).id AS documentId
FROM `training`.`commerce`.`orders` AS o
WHERE o.tenantId = $tenantId;
```

Results can include `encrypted$paymentReference`, `kid`, unencrypted sensitive fields, and internal schema metadata. **Ciphertext is not automatically public:** envelopes expose metadata and can be copied or leaked via exports.

Narrower query:

```sql
SELECT META(o).id AS documentId,
       o.status,
       o.createdAt,
       o.total
FROM `training`.`commerce`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAt DESC, META(o).id ASC
LIMIT $limit;
```

**The tenant filter** is server-verified. Cap `LIMIT` before binding. `ORDER BY` uses an allowlist only, never raw request text. Selecting fewer columns is one layer of minimization; if `total` is forbidden for the caller's role, use a **separate query/DTO** rather than always `SELECT`ing it and stripping it in the Controller.

### 4.2. Java SDK `QueryOptions` and PII-Free Correlation

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import java.util.List;

// verifiedTenantId is provided by the membership-verifying resolver.
public List<JsonObject> listSafe(
        Cluster cluster, String verifiedTenantId,
        String status, int limit, String requestId) {
    if (!java.util.Set.of("NEW", "PAID", "CANCELLED").contains(status)
            || limit < 1 || limit > 100) {
        throw new IllegalArgumentException("Invalid filter");
    }
    String sql = """
        SELECT META(o).id AS documentId, o.status, o.createdAt, o.total
        FROM `training`.`commerce`.`orders` AS o
        WHERE o.tenantId = $tenantId AND o.status = $status
        LIMIT $limit
        """;
    return cluster.query(sql, QueryOptions.queryOptions()
        .parameters(JsonObject.create()
            .put("tenantId", verifiedTenantId)
            .put("status", status)
            .put("limit", limit))
        .clientContextId(requestId)
        .readonly(true)).rowsAsObject();
}
```

`clientContextId` is used by the SDK and Query Service for diagnostic correlation; it is neither encrypted nor a place for principals or secrets. **Use an opaque, random, server-generated ID**—never put `userEmail`, `JWT`, `paymentReference`, or raw `tenantId` in it. If accepting a client-sent `requestId`, validate/normalize or replace it with a server-generated ID to avoid log injection and PII leaks.

**Important:** SQL++ parameter binding stops syntax injection yet **does not make parameter values harmless to log**. `parameters(JsonObject)` can carry `tenantId` or sensitive inputs; never log full `QueryOptions`, interpolated queries, or raw exception diagnostics by default.

### 4.3. Query Profiling and Slow-Query Logs

During troubleshooting, the Query Service/SDK can emit query text, parameter details, warnings, execution profiles, and client contexts. `EXPLAIN`/`PROFILE` aid index tuning, yet detailed profiling/tracing should never run for every production request into broadly visible dashboards. If a query ever binds `paymentReference`, **never place it in span names, metric labels, or statement logs**.

Govern query visibility on **both sides**: application logging and Couchbase Server Query/Index/Analytics/audit log settings. Even if an app skips logging parameters, gateways, proxies, debuggers, or Server diagnostic collections might still record them.

### 4.4. Querying an Encrypted Field Returns the Envelope

`@Encrypted`/`CryptoManager` decrypt inside **typed client mapping**; raw SQL++ `rowsAsObject()` reflects physical JSON. Never wire `SELECT encrypted$paymentReference` straight into a public endpoint just because it is ciphertext. Projections and mappers must target explicit contracts—never assume raw SQL++ results auto-decrypt via FLE simply because a Java entity carries annotations.

Source: [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html), [Spring Data Couchbase — Querying](https://docs.spring.io/spring-data/couchbase/reference/couchbase/querying.html).

## 5. Structured Logging with an Allowlisted Field Set

### 5.1. Log Events and Outcomes, Not Objects

Useful diagnostic logs do not need order contents:

```text
event=order_summary_read outcome=allow requestId=6bafc5f2-xxxx
operation=kv_get resource=orders result=not_visible requestId=6bafc5f2-xxxx
event=sqlpp_list durationMs=42 resultCount=20 queryTemplate=orders-by-tenant-status
event=crypto_decrypt_error reason=unknown_kid fieldClass=payment-reference requestId=...
```

In Java code:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class OrderEvents {
    private static final Logger log =
        LoggerFactory.getLogger(OrderEvents.class);

    public void summaryRead(String requestId, long elapsedMs) {
        // Every field has controlled type and origin.
        log.info("event=order_summary_read outcome=allow "
            + "requestId={} elapsedMs={}", requestId, elapsedMs);
    }

    public void readDenied(String requestId) {
        // Never log actual tenant, document ID, or object body.
        log.warn("event=order_read_denied reason=NOT_VISIBLE "
            + "requestId={}", requestId);
    }
}
```

`queryTemplate=orders-by-tenant-status` is a **fixed developer-chosen logical name**, not a parameter-interpolated SQL++ string. `requestId` must be server-generated or server-validated, never an arbitrary header carrying emails. `elapsedMs`/`resultCount` are verified numbers, keeping high-cardinality PII out of labels.

### 5.2. Allowlist vs. Blocklist

| Log per Policy | Never Log by Default |
| --- | --- |
| Event name, outcome, duration, status class | Request/response bodies |
| Query template identifier | SQL++ statements with raw values/parameters |
| Database operation category `KV_GET`/`SQLPP_SELECT` | Document JSON or entity `toString()` |
| Stable error category `DB_TIMEOUT`/`CAS_CONFLICT` | Unchecked `ex.getMessage()`/`ex.toString()` |
| Approved service/version/environment | DB passwords, JWTs, session IDs/cookies, FLE keys/KMS tokens |
| Server-generated request ID | Emails, phone numbers, `paymentReference`, sensitive raw document IDs |
| Grouped counters/latencies | Raw query plans/profiles, stack traces in general channels |

**Tricky edge:** Even a "purely technical" exception can carry **`documentId`, bucket/scope/collection, query text, parameters, node addresses, or retry contexts**. Never automatically dump `ex` with stack traces into widely readable log aggregators; detailed diagnostics belong in **access-restricted, short-retention, redacted channels under incident procedures**.

### 5.3. Why Regex Masking in the Appender Is Not Enough

Suppose logs emitted:

```text
paymentReference=LAB-REF-001
payload={"billing":{"reference":"LAB-REF-001"}}
Authorization: Bearer eyJ...
query={"parameters":{"reference":"LAB-REF-001"}}
```

A regex masking `password=...` misses nested JSON, Base64/JWTs, renamed fields, exception causes, and multiline messages. Collector/logback masking is a **defense-in-depth layer**, whereas the durable rule is **never emitting log events containing secrets in the first place**. If partial references are genuinely needed for customer support, define explicit masking rules, tests, and re-identification reviews.

### 5.4. Preventing Log Injection

Client-controlled strings can contain newlines, control characters, or forged log lines:

```text
status=PAID
event=login_success principal=admin
```

SLF4J `{}` placeholders **do not strip CR/LF** from arguments. Best practice is not logging raw headers, URL queries, unnecessary user-agents, search terms, or comments. When an allowed client-controlled attribute must be logged, **validate/normalize it, cap length, and escape control chars** via a structured encoder—never assume wrapping a string inside JSON makes every downstream viewer safe.

### 5.5. When Linking to a Principal or Tenant Is Required

Sometimes denied events must be correlated to a principal or tenant. Never place raw emails or JWT subjects into general logs. One option is a **pseudonymous reference** generated at the security boundary via a protected key/lookup map, not bare `sha256(email)`:

```text
event=tenant_access_denied
principalRef=p_7d2a...
tenantRef=t_1c0b...
reason=TENANT_MEMBERSHIP_DENIED
requestId=6bafc5f2-...
```

Pseudonyms remain **linkable personal data**, requiring access control and retention governance. If policy does not require joining by principal, **omit those references altogether** rather than hashing every ID.

Source: [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

## 6. Correlation IDs and MDC Without Request Leakage

### 6.1. Generate Server-Controlled IDs

Client-supplied `X-Request-Id` headers help tracing yet **must not be blindly trusted**. Oversized values, newlines/PII, or deliberate collisions cause log injection and broken correlation. A simple pattern: **generate a fresh UUID at ingress** and propagate it downstream over managed internal headers.

Example Spring MVC Servlet Filter:

```java
package com.example.orders.web;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class RequestCorrelationFilter
        extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();
        request.setAttribute("serverRequestId", requestId);
        response.setHeader("X-Request-Id", requestId);

        // Close MDC scope so thread pools never leak request context.
        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("requestId", requestId)) {
            chain.doFilter(request, response);
        }
    }
}
```

This is a **Servlet/MVC example**, not WebFlux config. With distributed tracing, use framework-validated W3C `traceparent`/trace IDs while keeping request IDs per gateway contract. Trace IDs are for correlation and **must never embed principals or references**.

### 6.2. Never Pass Secrets Through MDC

**Do not do this:**

```java
// DO NOT DO THIS:
MDC.put("jwt", authorizationHeader);
MDC.put("tenant", request.getHeader("X-Tenant-Id"));
MDC.put("order", orderDocument.toString());
```

MDC attaches to every subsequent log statement and ships to multiple collectors. Any audit context placed in MDC must be verified, pseudonymized, and strictly scoped. In thread pools, always clear MDC in `finally` or `try-with-resources`. For async jobs outliving a request, pass only the **correlation ID and minimal policy context**, never the raw HTTP body.

### 6.3. Reactive: Do Not Rely on `ThreadLocal` Across Schedulers

With `ReactiveCouchbaseRepository` and WebFlux, Reactor switches threads mid-pipeline. Traditional `MDC` relies on `ThreadLocal` and does not automatically follow subscriptions. Design guidelines:

- Use `Reactor Context` or supported tracing integrations rather than mutable singletons holding requests/tenants.
- Pass `VerifiedTenantContext` (from authentication) explicitly into services and queries.
- Never place plaintext fields into `Context` just for logging.
- In `doOnError`, log only **error category + server-generated request ID**, never `Throwable.toString()` or raw `onNext` entities.
- Bound retries and preserve context; never turn 403/404 errors into successes via `onErrorResume` returning cached cross-tenant data.

Safe reactive logic snippet:

```java
// Reactive service method with VerifiedTenantContext tenant
// and matching ReactiveOrderRepository repository.
return repository.findById(id)
    .filter(order -> tenant.tenantId().equals(order.getTenantId()))
    .switchIfEmpty(Mono.error(new ResourceNotVisibleException()))
    .map(order -> new OrderSummaryResponse(
        order.getId(), order.getStatus(),
        order.getCreatedAt(), order.getTotal()))
    .doOnError(error -> log.warn(
        "event=order_lookup_failed requestId={} errorType={}",
        requestId, error.getClass().getSimpleName()));
```

**This is a method fragment** requiring `reactor.core.publisher.Mono`, logger, repository, and domain imports. `doOnError` logs neither exception messages/causes nor orders. In real WebFlux integrations, auth filters/middleware should attach `requestId` in Reactor Context rather than reading `ThreadLocal` MDC on arbitrary threads.

## 7. HTTP Error Contracts Using `ProblemDetail`

### 7.1. What Callers Need vs. What They Must Never See

An HTTP error should tell the client the **error category, valid next action, and correlation ID**. It must never disclose keyspaces, SQL++ queries, database hostnames, tenant owners, document bodies, stack traces, or passwords.

Illustrative public response:

```json
{
  "type": "about:blank",
  "title": "Resource not found",
  "status": 404,
  "detail": "Resource not found",
  "instance": "urn:request:6bafc5f2-9ed0-4621-a948-879e76b0a743",
  "errorCode": "RESOURCE_NOT_VISIBLE",
  "requestId": "6bafc5f2-9ed0-4621-a948-879e76b0a743"
}
```

`ProblemDetail`/`ErrorResponse` in Spring Framework 6+ implements **RFC 9457** for Spring MVC/WebFlux per version API. `requestId` is an allowlisted custom property; never add `query`, `body`, `tenantOwner`, or `exceptionMessage` properties.

### 7.2. Clean Exception Handler Without Echoing Root Causes

```java
package com.example.orders.web;

import com.example.orders.security.ResourceNotVisibleException;
import jakarta.servlet.http.HttpServletRequest;
import java.net.URI;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class SafeApiExceptionHandler {
    private static final Logger log =
        LoggerFactory.getLogger(SafeApiExceptionHandler.class);

    @ExceptionHandler(ResourceNotVisibleException.class)
    public ResponseEntity<ProblemDetail> notVisible(
            ResourceNotVisibleException ex,
            HttpServletRequest request) {
        return problem(HttpStatus.NOT_FOUND, "Resource not found",
            "RESOURCE_NOT_VISIBLE", request);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> unexpected(
            Exception ex, HttpServletRequest request) {
        String id = requestId(request);
        // Never send ex.message, SQL++, Couchbase ErrorContext,
        // request body, or full stack trace to general logs.
        log.error("event=unhandled_request_error requestId={} "
            + "errorType={}", id, ex.getClass().getSimpleName());

        return problem(HttpStatus.INTERNAL_SERVER_ERROR,
            "Request could not be completed",
            "INTERNAL_ERROR", request);
    }

    private static ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String detail,
            String code, HttpServletRequest request) {
        String id = requestId(request);
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(status, detail);
        body.setTitle(detail);
        body.setInstance(URI.create("urn:request:" + id));
        body.setProperty("requestId", id);
        body.setProperty("errorCode", code);
        return ResponseEntity.status(status).body(body);
    }

    private static String requestId(HttpServletRequest request) {
        Object raw = request.getAttribute("serverRequestId");
        // Trust only the internal filter; never read raw X-Request-Id.
        return raw instanceof String id && !id.isBlank()
            ? id : "unavailable";
    }
}
```

**Why set `instance` explicitly?** Spring may default `ProblemDetail.instance` to the request path when blank. If a URL contains a document ID/PII, echoing the path into error bodies and logs increases exposure. `urn:request:<UUID>` illustrates a safe opaque identifier tied to the filter's support ID.

**Example scope:** The `Exception.class` handler is a **minimal fallback policy**, not a complete error taxonomy. Production apps need dedicated handlers for validation, conflicts, security, and transient DB errors, tested against Spring MVC `ResponseEntityExceptionHandler`/Boot auto-config ordering so client errors never turn into 500s. Never use `@ExceptionHandler(Throwable.class)` to swallow JVM `Error`s.

### 7.3. HTTP Status and Message Classification Table

| Scenario | Typical HTTP Status | Public Detail | Must Never Be Revealed |
| --- | --- | --- | --- |
| Unauthenticated | **401** | Authentication required | Token contents, detailed signature/secret failure reasons |
| Missing permission on public resource | **403** | Access denied | Internal role policies, other document owners |
| ID missing or out-of-tenant | **404** | Resource not found | Whether doc exists in another tenant, object body |
| Invalid schema/limits | **400** or **422** per contract | Invalid request | Entered passwords/PII, raw rejected binding values |
| Stale CAS, mutation conflict | **409** | Resource has changed | Raw CAS / SDK stack trace |
| Rate limit/quota | **429** | Too many requests | Tokens, user emails, sensitive quota configs |
| DB/KMS temporarily unavailable | **503** where appropriate | Service temporarily unavailable | Node hostnames, KMS keys, retry contexts |
| Unclassified bug | **500** | Request could not be completed | Exception class/cause and stack trace in HTTP |

**Never** return 404 for every error: a timeout does not mean a document is missing. **Never** return 403 when a user probes another tenant's ID if policy prevents existence probing; return uniform 404s per threat model. 401/403 responses raised in the Spring Security filter chain **may bypass `@RestControllerAdvice`**, so configure `AuthenticationEntryPoint` and `AccessDeniedHandler` with the same redaction contract.

### 7.4. Never Return Exception Messages Directly to Clients

```java
// DO NOT DO THIS:
return ResponseEntity.status(500).body(
    Map.of("error", ex.toString(), "details", ex.getMessage()));
```

`ex.getMessage()` can contain Query Service errors, keyspaces, SDK `ErrorContext`, document IDs, parameters, or secrets. Never place raw exceptions in `ProblemDetail.detail`, `title`, custom `properties`, headers, Server-Sent Events, or WebSocket error frames.

### 7.5. Security and Validation Errors Can Also Leak Data

Bean Validation can embed `rejectedValue` in messages; a binding failure can echo back an email, token, or `paymentReference` sent by the client. Responses should state only the **allowed field name and generic violation**, e.g., `"Invalid payment reference format"`, without echoing raw invalid values. For enum/path validation, use fixed allowlist messages rather than concatenating raw input.

Source: [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html), [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html).

## 8. Couchbase SDK Exceptions and `ErrorContext`

### 8.1. Why Logging Raw `ex` Can Leak Data

Couchbase Java SDK exceptions inherit from `CouchbaseException` and carry an operation-specific `ErrorContext`. SDK docs note contexts can include **service, bucket, scope, collection, document ID, request ID, retry reasons, timings**, and debug details; Query Service errors can also carry statements/parameters/profiles depending on error type and settings.

```java
// DO NOT DO THIS in general logs:
log.error("Couchbase failed: {}", ex.toString());
log.error("Couchbase failed", ex);
responseBody.put("error", ex.getMessage());
```

Calling `logger.error("...", ex)` prints **stack traces and exception messages**, which in the Couchbase SDK often serialize `ErrorContext` JSON. That helps SREs yet **is unsafe to ship to broadly readable log stores**.

**Two-tier design:**

1. **General operational events:** `event=db_operation_failed`, `operation=KV_GET`/`SQLPP_SELECT`, error category, correlation ID, elapsed time—zero document data or parameters.
2. **Restricted diagnostics (when truly needed):** redacted contexts enabled strictly under incident procedures, with tight ACLs, encryption/retention, and controls over SDK/Server logs.

Never build a naive regex filtering only `"password"`/`"token"` inside `ErrorContext` and assume everything is sanitized: SDK releases add new context keys, and query parameters can carry PII under ordinary field names.

### 8.2. Distinguishing Errors to Avoid Returning Wrong Information

| SDK / App Error | Typical Meaning | API / Observability Policy |
| --- | --- | --- |
| `DocumentNotFoundException` | KV key missing | Under tenant policy, return generic 404 |
| Service ownership mismatch | Document exists in another tenant | Identical 404 response as missing ID |
| `DocumentExistsException` | Duplicate key insert | Per business contract: generic 409, never reveal other ID owner |
| `CasMismatchException` | Mutation used stale CAS | 409, bounded retry; never echo internal CAS |
| `UnambiguousTimeoutException` | SDK knows timeout caused no side effect per operation semantics | Transient error; handle per idempotency contract |
| `AmbiguousTimeoutException` | Unknown whether Server applied the write | Never auto-retry non-idempotent mutations; reconcile |
| Query planning/index failure | Invalid SQL++/index/role/statement | Never return query/error context; fix provisioning/query |
| Database auth/RBAC denial | DB account lacks privileges | 5xx or service failure per contract; **never treat as end-user 403** |
| Crypto/decrypt/keyring failure | Missing/wrong key, corrupt ciphertext | Fail closed; never log plaintext or expose detailed `kid` |

**Crucial note on write timeouts:** `AmbiguousTimeoutException` does not guarantee an insert/replace/remove failed. Blindly retrying a charge, event, or order mutation can create duplicates or inconsistent state. Use idempotency keys, CAS, or business reconciliation; public errors state only contract-safe retry guidance without stack traces.

### 8.3. Internal Error Codes Should Be Independent of Exception Classes

Example:

```text
SDK DocumentNotFoundException + ownership policy  -> RESOURCE_NOT_VISIBLE
SDK CasMismatchException                          -> CONCURRENT_UPDATE
SDK timeout (transient)                          -> DATA_STORE_UNAVAILABLE
Keyring missing kid                              -> PROTECTED_DATA_UNAVAILABLE
Unknown application exception                    -> INTERNAL_ERROR
```

`DATA_STORE_UNAVAILABLE` is an **API/application error code**, not a Couchbase class or HTTP status. You may map it to 503 or 500 per retry contracts, without coupling public APIs to SDK exception names across library upgrades.

### 8.4. Never Log Query Bindings and Document JSON for Debugging

```java
// DO NOT DO THIS:
log.debug("Query: {} params: {}", statement, queryParameters);
log.warn("KV get error on id={}, payload={}, ex={}",
    documentId, jsonDocument, ex);
```

`statement` may contain secret literals if concatenated wrongly; `queryParameters` can hold PII/tenants. `jsonDocument` may hold decrypted fields or ciphertext metadata. `documentId` can hold emails or order references. Log `queryTemplateId`/`operationType`, `requestId`, and fixed error categories instead.

### 8.5. Couchbase Admin Interfaces and Diagnostics

Protection extends beyond app logs:

- Query Workbench, query history, slow queries, index profiles, and SDK diagnostics can record SQL++ text and parameters depending on settings/versions.
- Couchbase Server audit logs can hold identities, resource names, statements, or metadata; review field policies and access controls.
- Support bundles, debug exports, and cluster snapshots carry strict sensitivity limits—never attach them to public tickets.
- Collect diagnostics **only under approved procedures**; reproduce sensitive-data bugs using test accounts and synthetic collections.

Source: [Couchbase Java SDK — Error Handling](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html), [Couchbase Java SDK — Error Codes](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html).

## 9. Spring Boot Error Properties and Actuator

### 9.1. Safe Configuration for Default Error Responses

Spring Boot exposes properties controlling default error detail; example for Spring Boot 3.x (verify against your exact version):

```yaml
server:
  error:
    include-exception: false
    include-message: never
    include-binding-errors: never
    include-stacktrace: never
    # Enable only if supported by your Boot version, to avoid reflecting
    # URL paths containing IDs or PII into error responses.
    include-path: never

spring:
  mvc:
    problemdetails:
      enabled: true
```

`spring.mvc.problemdetails.enabled` activates Problem Details for Boot-configured Spring MVC errors where supported; if using a custom `@RestControllerAdvice`, test **which handler takes precedence**. `server.error.*` primarily governs **default error handling**—it **does not replace** reviewing custom `ProblemDetail`/`ResponseEntity` code and cannot stop a custom handler from echoing raw exceptions.

With WebFlux, properties and framework paths differ. Never copy MVC config assuming it covers WebFlux, GraphQL, or WebSocket error frames—test each transport individually.

### 9.2. Restricting Actuator Endpoints

Example when `spring-boot-starter-actuator` is present:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
```

This is a **minimal illustrative allowlist**; production may expose metrics/Prometheus on an isolated monitoring network. Never publicly expose `env`, `configprops`, `beans`, `loggers`, `heapdump`, `httpexchanges`, `threaddump`, or custom endpoints exposing queries/secrets. Even when Actuator masks certain keys, it does not protect every custom property, password, or in-heap plaintext.

**`/actuator/loggers` is a distinct operational risk:** if someone switches an app or SDK package to `DEBUG`/`TRACE`, sensitive data can start flowing into logs without code changes. Restrict endpoint access and require an approved runbook with TTL/rollback when adjusting log levels.

### 9.3. Logging Levels and Controlled Debugging

```yaml
logging:
  level:
    root: INFO
    com.example.orders: INFO
    org.springframework.data.couchbase: INFO
    com.couchbase.client: INFO
```

This configuration **does not guarantee every event is safe**: an `INFO` log can still emit sensitive data, and SDK/framework logging changes across versions. Avoid logging raw payloads in code altogether; when `DEBUG` is needed for troubleshooting, bound scope, duration, and output sinks, then scrub diagnostic artifacts afterward.

### 9.4. Never Put Config Secrets in Exceptions

A startup failure like "missing environment value" may name the **allowed variable** (e.g., `CB_APP_PASSWORD`), never its value. Never write:

```java
// DO NOT DO THIS:
throw new IllegalStateException(
    "Invalid Couchbase password: " + dbPassword);
```

Likewise, configure `application.yml`, Gradle CLI flags, JVM system properties, and Kubernetes env/secret mounts to prevent exposure via `ps`, debug UIs, or CI logs. Never use FLE keys, DB passwords, or access tokens as metric labels, correlation IDs, or span tags.

Source: [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html), [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

## 10. HTTP Access Logs, Gateways, Reverse Proxies, and WAFs

### 10.1. URLs and Headers Can Leak Secrets Before Reaching the App

A URL like:

```text
GET /orders?paymentReference=LAB-REF-SECRET&token=abc
```

can be recorded in **proxy access logs, browser histories, analytics, referrers, load balancers, WAFs, or APMs**. Even if the Controller logs nothing, earlier hops already captured the secret. Never place passwords, tokens, or `paymentReference` in query strings. Use request bodies over TLS with strict authorization, and **never log bodies**.

### 10.2. Headers to Exclude from Default Logs

```text
Authorization
Cookie
Set-Cookie
X-API-Key
Proxy-Authorization
X-Auth-Token
```

These are **common examples**, not an exhaustive list; products may use custom headers carrying OAuth assertions, session IDs, signed URLs, client certificates, or integration credentials. Non-secret headers carrying PII like `User-Agent`, `Referer`, and `X-Forwarded-For` also require privacy and retention review.

### 10.3. Request/Response Logging Filters

Filters/interceptors often offer "include payload", "include headers", or "log full URL". Never enable `CommonsRequestLoggingFilter` with payload/header logging in production without strict allowlists and negative tests. `ContentCachingRequestWrapper` also retains request bytes in memory; avoid wrapping every request just to print raw bodies on errors.

**Audit beyond the app:** API gateways, ingress controllers, Envoy/Nginx, WAFs, service meshes, cloud load balancers, tracing agents, and frontend telemetry. "Never log secrets" applies at **every hop**, not only `log.info` in Java.

### 10.4. Download Links and Export URLs

Pre-signed URLs, password-reset links, and object-storage export URLs often embed access tokens in query strings. Never log full URLs into logs, tickets, or metrics; log **`exportJobRef + outcome + expiryClass`** instead of the signed URL. When delivering URLs to users, scope permissions, set short TTLs, enforce single-use where fitting, and require HTTPS plus tenant checks.

Source: [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html), [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

## 11. Field Level Encryption Does Not Automatically Protect Logs and APIs

### 11.1. A Secret Passes Through Three Forms

With entity field:

```java
@Encrypted
private String paymentReference;
```

the lifecycle flows as:

```mermaid
flowchart TD
    P["Plaintext at verified API input"]
    E["FLE encrypt via CryptoManager"]
    C["Couchbase stores encrypted$paymentReference"]
    D["Typed repository read/decrypt"]
    M["OrderDocument.paymentReference plaintext in JVM"]
    DTO["Map to DTO per field permissions"]
    SAFE["Minimized HTTP response"]
    P --> E --> C --> D --> M --> DTO --> SAFE
    M -.->|"Forbid arbitrary logging/serialization"| LEAK["Log / trace / export leak"]
```

**FLE protects the configured storage boundary.** Once `repository.findById` uses an FLE-aware mapper to materialize the entity, plaintext is live in memory. Calling `log.debug("{}", entity)` or returning the entity straight from a Controller bypasses FLE's protection.

### 11.2. Ciphertext Envelopes Are Not Automatically Public Either

Raw SDK `collection.get(id).contentAsObject()` returns `encrypted$paymentReference` holding `alg`, `kid`, and `ciphertext`. While not secret keys, they disclose **data types, algorithms, key versions, frequencies, and relative lengths**, or allow copying blobs to unintended systems. Never return raw JSON just because "it is encrypted".

### 11.3. When Decryption Fails

An `unknown kid`, tampered ciphertext, or KMS outage must **fail closed**. Never:

- Send raw `kid`/ciphertext and stack traces to clients.
- Return plaintext from a fallback field to "keep the service running".
- Save `paymentReference = null` and overwrite stored records.
- Log the full entity alongside `CryptoManager`/keyrings while debugging.

Public responses should return stable code `PROTECTED_DATA_UNAVAILABLE` with generic detail and request ID; operational logs record only controlled error classes/categories. Restricted incident diagnostics require separate access controls and retention.

### 11.4. TTL, CAS, Transactions, and Audits

- **TTL** governs document lifetime, not **log/export/copy** lifetimes; logs outlive expired Couchbase documents.
- **CAS** is an optimistic-locking version token, neither a secret nor proof of authorization. Avoid exposing raw CAS/metadata when public versioning is unnecessary.
- **Transactions** ensure atomicity, not safe logs; retried transaction callbacks can emit duplicate payload logs if written poorly.
- **Reactive streams** can log decrypted plaintext inside `doOnNext`; sink masking does not replace source discipline.
- **Database RBAC** protects collections, not whether an end user may view `paymentReference`. Verify **tenant and field permissions** before returning or exporting.

Source: [Couchbase Java SDK — Field Level Encryption](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html), [Spring Data Couchbase — Field Level Encryption](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html).

## 12. Metrics, Tracing, and Profiling Also Require Data Limits

### 12.1. Metric Labels Must Be Low-Cardinality and PII-Free

Useful metrics:

```text
orders_requests_total{operation="summary",outcome="allow"}
orders_repository_latency_ms{operation="kv_get",result="ok"}
orders_sqlpp_latency_ms{query_template="orders-by-tenant-status"}
orders_errors_total{error_code="DATA_STORE_UNAVAILABLE"}
orders_fle_errors_total{category="decrypt",reason="unknown_kid"}
```

These metric/label names are **application suggestions**, not default Couchbase SDK metrics. Never emit:

```text
orders_requests_total{user_email="alice@example.com"}
orders_requests_total{document_id="user-email@example.com"}
orders_query_latency_ms{sql="SELECT ... paymentReference=..."}
```

Beyond PII exposure, high-cardinality labels blow up Prometheus/metrics backend memory and storage. In multi-tenant apps, add tenant labels only with **explicit authorization and purpose**, pseudonymization, cardinality budgets, and retention rules. Service/route-template/outcome metrics usually suffice for SLOs.

### 12.2. Tracing Span Attributes and Baggage

OpenTelemetry/Micrometer instrumentation records span names, attributes, events, baggage, and exceptions. Never:

- Put `paymentReference`, JWTs, full URL queries, request/response bodies, or raw SQL++ parameters into span attributes.
- Put sensitive document IDs in span names or `traceparent`.
- Propagate emails, tenants, or credentials in baggage across downstream services.
- Enable automatic exception stack/context capture without checking destinations and access controls.

For query diagnostics, record **template identifiers** like `orders.list-by-status`, duration, and result status—never raw statements or parameter values. Sampling **does not anonymize**: a sampled trace can still persist secrets in collectors if retention is lax.

### 12.3. Client/Server Profiling for Slow Queries

`QueryOptions.metrics(true)` and Java SDK/Query Service profiling reveal timings, scan counts, operators, and metadata. Use them for performance tuning, yet **never dump raw profiles or query results** into general log channels. Avoid putting sensitive inputs into `clientContextId` where Server traces echo them.

When capturing slow-query diagnostics:

1. Log allowed `queryTemplateId`, duration, and row/scan counts.
2. Tie server-generated correlation IDs to framework trace IDs.
3. Keep redacted statements/profiles strictly inside restricted diagnostic channels with bounded collection windows.
4. Never emit log events pairing named parameters `$paymentReference`/`$token` with real values.
5. After incidents, turn off overrides and purge temporary diagnostic artifacts per retention rules.

### 12.4. Exceptions in Spans

Tracing integrations often attach `exception.type`, `exception.message`, `stacktrace`, or SDK contexts automatically; never assume clean `log.error` calls mean clean traces. Inspect exporter configs, processors/filters/samplers, and run **negative tests inspecting trace data** in staging with synthetic sentinels. `CouchbaseException` messages can carry document IDs and keyspaces as shown in Section 8.

## 13. Audit Logs and Security Events: Right Purpose, Right Access

### 13.1. Audit Logs Differ from Debug Logs

Operational logs answer: "Is the system up, fast, or failing?" Audit logs answer: "Who requested what action on which resource, and was it allowed?" Audits may reference principals and tenants, yet **still never need document bodies, passwords, FLE keys, or SQL++ parameters**.

Minimal audit event example:

```json
{
  "eventType": "SENSITIVE_FIELD_ACCESS",
  "requestId": "6bafc5f2-9ed0-4621-a948-879e76b0a743",
  "principalRef": "pseudonym:p-04d2",
  "tenantRef": "pseudonym:t-a19e",
  "resourceType": "order",
  "fieldClass": "payment-reference",
  "operation": "READ",
  "decision": "DENY",
  "reasonCode": "FIELD_PERMISSION_MISSING"
}
```

`principalRef`/`tenantRef` are **illustrative values** from a governed pseudonymization mechanism, not guaranteed un-linkable. Depending on audit regulations, real-identity mappings may reside separately in an encrypted, ACL-protected store with formal access procedures. Never log document `toString()` just to "keep fuller evidence".

### 13.2. Actions Worth Auditing

- Access to sensitive fields by purpose, both allow and deny.
- Denials from missing tenant membership, field permissions, or cross-tenant IDs (without logging the actual owner).
- Reports/exports containing restricted data, export creation/sharing/downloads, and permission changes.
- Changes to Couchbase RBAC/groups, secrets/key IDs, `CryptoManager` configs, or debug/trace toggles.
- Administrative batch migrations, backup restores, offboarding, and retention deletions.
- Incident access to restricted diagnostics and approver identities.

Audit stores require **integrity protection**, separate read/write privileges per threat model, tamper/disable alerts, and explicit retention. A runtime service allowed to write audits should not automatically have permission to edit or delete stored audit records.

### 13.3. Pseudonymization and Investigability

| Reference Strategy | Benefit | Risk |
| --- | --- | --- |
| Omit principal ID | Minimal exposure | Harder user-level investigation |
| Random opaque ref with secure lookup | Minimizes direct PII; traceable when authorized | Mapping storage and lifecycle overhead |
| Keyed HMAC ref with dedicated key | Consistent pseudonym within controlled scope | Behavioral linkability; key leak exposes mapping |
| Plain email/username | Easy search | PII in logs; widens blast radius |
| Unsalted SHA-256(email) | Simple to compute | Dictionary attacks; not true anonymity |

Audit granularity must match **approved purpose**, not "logs can hold more". Workflows requiring proof of who approved a data export may record real identities inside a **strictly access-controlled audit store**, never general app logs. Keep audit access policies distinct from Couchbase document access policies.

### 13.4. Retention, Deletion, and Legal Hold

Couchbase document TTL might be 30 minutes or 30 days, while audit/log collectors have independent retention schedules. Regulations may mandate keeping or purging records; **never assign identical TTLs to every log tier**. When personal data must be removed from logs:

1. Identify all systems, backups, cold storage, and replicas holding copies.
2. Check legal holds and evidentiary obligations.
3. Cut off future emission at the source, then remediate existing artifacts per runbook.
4. Record the deletion/redaction in an authorized audit log without copying plaintext again.

## 14. Copies Outside HTTP: Caches, Exports, Events, and Emails

### 14.1. Caches Must Not Return Raw Entities

A summary endpoint might cache by `orderId`. If the cache key omits **tenant and permission namespaces**, another user can receive the previous caller's cached data even though Couchbase queries filter by tenant. Likewise, caching decrypted full `OrderDocument`s creates plaintext copies outside Couchbase.

Safe practices:

- Cache `OrderSummaryResponse` or minimal permission-scoped DTOs, never full entities.
- Namespace cache keys by verified tenant + operation/version/access policy as needed.
- Enforce authorization before serving cache hits; cache presence never implies permission.
- Configure TTLs/eviction, encryption/ACLs on Redis/object storage, and check cache client logs.
- When permissions are revoked or tenants offboard, invalidate caches or enforce API checks even if stale entries remain.

### 14.2. CSV / Excel / JSON Exports

Exports are a **distinct API** with different scope and retention—not a `repository.findAll()` loop dumping entities. Require:

1. Verifying principal/tenant/export permissions at both job creation and worker execution.
2. Selecting an **allowlist of columns** per export purpose, never `SELECT *` or direct entity serialization.
3. Bounding row counts, rate/quotas, masking, file expiry, and signed URL lifetimes.
4. Never logging exported CSV/JSON contents or signed URLs in logs/job messages.
5. Guarding against **CSV formula injection** when user-supplied cells start with special characters; standard CSV escaping does not neutralize spreadsheet formulas on open.
6. Auditing job references, approvers, tenant scopes, outcomes, and retention per policy.

For financial totals or sensitive records, "having the link" does not replace authorization; protect pre-signed URLs with short expiry, storage/CDN controls, and protection against HTTP `Referer` or log leaks.

### 14.3. Events, Outboxes, Message Queues, and Webhooks

A service reading `OrderDocument` via an FLE-aware mapper and publishing the whole entity as a message:

```java
// DO NOT DO THIS:
messagePublisher.publish("orders.updated", orderDocument);
```

sends plaintext `paymentReference` into Kafka/RabbitMQ, dead-letter queues, webhooks, or analytics pipelines. Use minimal domain event schemas:

```json
{
  "eventType": "ORDER_STATUS_CHANGED",
  "publicOrderId": "ord_82d1",
  "newStatus": "PAID",
  "eventVersion": 1
}
```

This sample event intentionally omits FLE keys, `paymentReference`, internal tenant IDs, and raw Couchbase documents. In multi-tenant systems, consumers still verify producer identity and authorized tenant scope via secure metadata and namespaces—never trusting a `tenantId` inside an event body as authorization.

### 14.4. Emails, Notifications, and Frontend Telemetry

Email, SMS, and push templates should receive dedicated DTOs holding only approved fields. Client telemetry/RUM/crash reporters can capture HTTP response bodies, URL paths, error details, or exception stacks—configure frontend scrubbing accordingly. Backend Java fixes alone cannot prevent leaks if mobile/web clients upload PII responses to crash trackers.

### 14.5. `Cache-Control` for Sensitive Responses

When an endpoint is legitimately authorized to return a protected field:

```java
// @RestController fragment after verifying both tenant
// and permission to view paymentReference:
return ResponseEntity.ok()
    .cacheControl(org.springframework.http.CacheControl.noStore())
    .body(authorizedPaymentReferenceDto);
```

`Cache-Control: no-store` reduces intermediary and browser caching of sensitive responses; it **does not replace server-side authorization**, TLS, or client screenshot/download controls. Align caching policies with your actual proxies and CDNs.

## 15. Testing for Leaks with Synthetic Sentinels

A test checking only HTTP 200/404 **is insufficient**. You must check whether HTTP payloads, error bodies, logs, traces, or exports contain **synthetic sensitive strings** seeded in fixtures. Never use production data as "test secrets".

### 15.1. Minimal Fixture Set

| Test Document ID | Tenant | Synthetic `paymentReference` | Calling User | Expected |
| --- | --- | --- | --- | --- |
| `order::a-1001` | `tenant-a` | `LAB-SECRET-A-DELTA-901` | Alice / `tenant-a` | Summary **omits** reference |
| `order::b-1001` | `tenant-b` | `LAB-SECRET-B-OMEGA-902` | Alice / `tenant-a` | Generic 404; zero B leakage |
| `order::b-1001` | `tenant-b` | `LAB-SECRET-B-OMEGA-902` | Bob / `tenant-b` | Valid summary; omits reference |
| `order::a-1001` | `tenant-a` | `LAB-SECRET-A-DELTA-901` | Alice with payment-field permission | Protected response when authorized and audited |

**Assumptions:** `OrderRepository`, `OrderSummaryService`, `VerifiedTenantContext`, and `SafeApiExceptionHandler` are defined as in Sections 2, 3, and 7; unit tests use fake data and Mockito. For real integration tests, seed both tenants in a **dedicated test bucket** and verify Bob reads fixture B so Alice's block proves **ownership enforcement**, not a missing document.

### 15.2. JUnit: DTO Omits Sensitive Fields

```java
package com.example.orders;

import com.example.orders.api.OrderSummaryResponse;
import com.example.orders.domain.OrderDocument;
import com.example.orders.repository.OrderRepository;
import com.example.orders.security.ResourceNotVisibleException;
import com.example.orders.security.VerifiedTenantContext;
import com.example.orders.service.OrderSummaryService;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class OrderSummaryPrivacyTest {

    private final OrderRepository repository =
        mock(OrderRepository.class);
    private final OrderSummaryService service =
        new OrderSummaryService(repository);
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void publicSummaryContainsOnlyAllowedFields() throws Exception {
        String sentinel = "LAB-SECRET-A-DELTA-901";
        when(repository.findById("order::a-1001"))
            .thenReturn(Optional.of(new OrderDocument(
                "order::a-1001", "tenant-a", "PAID",
                "2026-11-01T09:00:00Z", 250000L, sentinel)));

        OrderSummaryResponse summary = service.getSummary(
            "order::a-1001",
            new VerifiedTenantContext("tenant-a", "test-alice"));

        String json = mapper.writeValueAsString(summary);
        assertTrue(json.contains("PAID"));
        assertFalse(json.contains(sentinel));
        assertFalse(json.contains("paymentReference"));
        assertFalse(json.contains("tenantId"));
        assertFalse(json.contains("encrypted$"));
    }

    @Test
    void foreignTenantDocumentHasSameExceptionTypeAsMissingKey() {
        when(repository.findById("order::b-1001"))
            .thenReturn(Optional.of(new OrderDocument(
                "order::b-1001", "tenant-b", "PAID",
                "2026-11-01T09:00:00Z", 150000L,
                "LAB-SECRET-B-OMEGA-902")));
        when(repository.findById("order::missing"))
            .thenReturn(Optional.empty());

        var alice = new VerifiedTenantContext(
            "tenant-a", "test-alice");
        var foreign = assertThrows(
            ResourceNotVisibleException.class,
            () -> service.getSummary("order::b-1001", alice));
        var absent = assertThrows(
            ResourceNotVisibleException.class,
            () -> service.getSummary("order::missing", alice));

        assertEquals(foreign.getMessage(), absent.getMessage());
        assertFalse(foreign.getMessage().contains("tenant-b"));
    }
}
```

**This is an illustrative unit test** without touching live Couchbase. It proves DTO allowlisting and identical **exception type/message** from the service for foreign-tenant vs. missing IDs. HTTP tests should extend this to check status, body, headers, caching, and timing per threat model. Unit tests also do not verify Spring Security authentication/membership resolvers—add separate integration tests for those.

### 15.3. JUnit: Error Body and Logs Omit Exception Secrets

Spring Boot provides `OutputCaptureExtension`/`CapturedOutput` to assert test log output:

```java
package com.example.orders.web;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.http.HttpStatus;
import org.springframework.mock.web.MockHttpServletRequest;

import static org.junit.jupiter.api.Assertions.*;

@ExtendWith(OutputCaptureExtension.class)
class SafeApiExceptionHandlerTest {

    @Test
    void internalErrorDoesNotEchoExceptionContents(
            CapturedOutput output) {
        String sentinel = "LAB-SECRET-FROM-SQLPP-PARAM-903";
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/test");
        request.setAttribute(
            "serverRequestId",
            "6bafc5f2-9ed0-4621-a948-879e76b0a743");

        SafeApiExceptionHandler handler =
            new SafeApiExceptionHandler();
        var response = handler.unexpected(
            new IllegalStateException(
                "SQL++ params reference=" + sentinel),
            request);

        assertEquals(HttpStatus.INTERNAL_SERVER_ERROR,
            response.getStatusCode());
        assertNotNull(response.getBody());
        String body = response.getBody().toString();
        assertFalse(body.contains(sentinel));
        assertFalse(body.contains("SQL++ params"));
        assertEquals("INTERNAL_ERROR",
            response.getBody().getProperties().get("errorCode"));

        // CapturedOutput holds console output configured during the test.
        assertFalse(output.toString().contains(sentinel));
        assertFalse(output.toString().contains("SQL++ params"));
    }
}
```

**What this test does not cover:** `CapturedOutput` inspects test console appenders—it **does not automatically verify** remote log collectors, OpenTelemetry exporters, gateway access logs, Couchbase Server audit logs, or support bundles. Cover those sinks in staging/integration tests with dedicated sentinels; if logging skips the console in tests, wire a test appender so output assertions are meaningful.

### 15.4. End-to-End Tests for Spring Security and Auth Failures

| ID | Scenario | Result to Prove |
| --- | --- | --- |
| H1 | Missing token | Generic 401; no auth config or stack trace |
| H2 | Invalid signature / expired token | Generic 401; never echoes token |
| H3 | Alice picks tenant B outside membership | Denied per policy; never reveals B membership |
| H4 | Alice GETs ID belonging to tenant B | 404 indistinguishable from missing ID; hides owner |
| H5 | Alice holds summary permission | Response contains public fields only |
| H6 | Alice lacks payment permission on field endpoint | 403/404 per policy; never reveals reference |
| H7 | User authorized for payment field | Returns exact field without full Couchbase entity |
| H8 | Invalid JSON/Bean Validation with sentinel | Generic 400/422; never echoes `rejectedValue` |
| H9 | CAS conflict | Generic 409; no raw CAS or SDK stack |
| H10 | DB timeout with context holding `documentId` | 503/500 per policy; body and general logs clean |
| H11 | FLE key unavailable | Fails closed; no raw ciphertext/`kid` in response |
| H12 | Trace/Audit/API gateway captures request | Zero sentinels, tokens, or PII present |
| H13 | Export job spanning records A/B | Strict tenant/columns; logs omit files/URLs/tokens |
| H14 | Cache hit after permission revocation | Still blocked; never returns decrypted entity |
| H15 | Reactive `doOnError` after decrypt | Never logs entity or `ex.getMessage()` |
| H16 | SQL++ named params with synthetic secret | Query params absent from app logs and traces |

**PASS rule:** Include a positive control proving the sentinel actually exists in fixtures. A 404 caused by an unseeded document or an empty log sink **proves nothing** about leak prevention. Confirm the request hit the target code path and the sink received a **harmless event** to rule out false positives.

### 15.5. Two-Tier Security Regression Testing

**Tier 1 — Code/unit tests:** DTO allowlists, exception handler mappings, safe logging policies, validation messages, pseudonymization, and response headers.

**Tier 2 — Integration/staging:** Two-tenant fixtures, distinct tokens/roles, capturing HTTP responses, app/gateway logs, tracing spans/metrics, Couchbase SDK diagnostics, queues, exports, and caches under real configuration. Use synthetic sentinels and fail deployments if any unauthorized sink captures a sentinel.

Never turn on full request/response logging in production just to verify tests. When reproducing a live-data incident, follow restricted-diagnostics rules with bounded scope, time windows, approvals, and cleanup.

## 16. Troubleshooting and Incident Handling Table

| Symptom | Broken Boundary | Investigation / Fix |
| --- | --- | --- |
| Summary API returns `paymentReference` | Controller returns entity or overly broad DTO mapper | Enforce response DTO allowlist and field-permission tests |
| `@JsonIgnore` enabled yet logs still have PII | `toString()`/logger bypasses Jackson policy | Never log objects; use allowlisted structured events |
| Spring `ProblemDetail.detail` contains SQL++ | Handler uses `ex.getMessage()` | Static public detail + stable `errorCode` + correlation ID |
| Error response leaks raw path with PII | `ProblemDetail.instance` or Boot default path | Use opaque request ID; consider `include-path: never` |
| Bean Validation error echoes raw input | `rejectedValue` rendered in binding errors | Omit rejected values; sanitize validation messages |
| Auth error logs JWT | Security filter/access log captures `Authorization` | Disable header logging; harden Security handlers |
| `CouchbaseException` prints `documentId`/bucket | `ErrorContext` inside `toString()`/stack trace | Log categories only; redact restricted diagnostics |
| 404 says `belongs to tenant-b` | Ownership guard reveals actual owner | Return identical generic 404 as missing IDs |
| SDK timeout mapped to 404 | Catch-all maps every exception to `NotFound` | Separate timeouts/network errors from missing keys |
| CAS mismatch exposes raw CAS | Handler returns SDK message | Map to generic 409; bounded retry with owner check |
| Query binds params cleanly yet logs PII | Logged `QueryOptions`/parameters | Log template ID only, never parameter values |
| SQL++ response shows `encrypted$...` | Raw projection or `SELECT o.*` | Explicit columns, typed FLE mapping, DTOs |
| FLE saves cleanly yet logs contain secret | Entity decrypted then logged | Drop `toString`; enforce field allowlists |
| MDC prints previous request's tenant/request | `ThreadLocal` not cleared in thread pool | `try-with-resources`/`finally`, Reactor Context |
| Reactive error dumps whole order in `doOnError` | Logging raw publisher data/`Throwable` | Log only `errorType`/`operation`/`requestId` |
| Metrics backend holds emails in labels | High-cardinality/PII attributes | Drop or pseudonymize per policy; rotate labels/retention |
| Traces contain SQL++ parameters | Exception capture or query instrumentation | Span attribute allowlists, exporter redaction |
| Actuator `/env` shows secrets/headers | Overly broad endpoint exposure | Allowlist `health,info`; auth/network ACLs, masking |
| Gateway access log captures query tokens | API placed secrets in URL | Fix API design; scrub gateway/proxy logs |
| Cache serves tenant B's order to tenant A | Key omits tenant/permission context | Check policy on cache hits; namespace and invalidate |
| CSV exports every entity field | Export serializes `OrderDocument` | Export-specific DTO/column allowlist + auth |
| Message queue contains plaintext secrets | Outbox publishes decrypted entity | Minimal domain events; govern schemas and consumers |
| Document TTL-expired yet logs still hold PII | Independent log retention | Align log retention/deletion policies and auditing |
| Error details still leak despite `server.error.include-message=never` | Custom handler/filter returns raw exceptions | Test real error routes; properties cannot fix custom code |
| Security tests PASS yet real gateway leaks headers | Tests checked console/app responses only | Add sink-level staging tests beyond mocked services |

### 16.1. When Sensitive Data Is Detected in Logs or Responses

```mermaid
flowchart TD
    ALERT["Plaintext detected in response/log/export"]
    CONTAIN["Containment: disable risky route or logger"]
    SCOPE["Scope timeframe, sinks, affected principals/tenants"]
    PROTECT["Restrict access to exposed copies/log artifacts"]
    FIX["Fix source: DTO, handler, query, logger, export"]
    VERIFY["Negative tests + staging regression"]
    RESPOND["Incident/privacy workflow, retention, notifications"]
    ALERT --> CONTAIN --> SCOPE --> PROTECT --> FIX --> VERIFY --> RESPOND
```

**Concrete response steps:**

1. **Stop ongoing emission:** disable faulty endpoints, debug logging, or export paths; if full shutdown is impossible, apply targeted feature flags or rate limits safely.
2. **Scope exposure:** separate plaintext across HTTP responses, app logs, gateways, traces, Couchbase/query diagnostics, backups, object storage, caches, and queues.
3. **Preserve evidence per policy:** do not wipe logs/backups under legal hold; restrict access, encrypt, and store evidence in approved investigation channels.
4. **Assess content and access:** which fields leaked, who had sink access, retention duration, and whether downloads/exports occurred. Never paste plaintext into tickets when asking colleagues.
5. **Handle secrets:** if passwords, API keys, JWTs, or FLE/KMS keys leaked, rotate/revoke and contain per secret type—never just "mask logs" and call it done.
6. **Fix root causes:** swap entity responses for DTOs, raw errors for generic `ProblemDetail`, drop raw logging, and fix projections, tenant checks, and downstream sinks.
7. **Re-test:** run synthetic sentinels in integration tests confirming app, gateway, traces, and exports stay clean; audit active logger levels.
8. **Notify/comply:** execute organizational incident-response and privacy obligations; document changes, owners, and postmortems.

**Never "quick-fix" by** turning off required audits, elevating Couchbase accounts to Administrator for extra debug output, logging raw DB dumps to compare, or deleting evidence without approval. Minimize exposure while preserving legitimate investigability.

### 16.2. Balancing Data Security with Operational Reliability

Over-suppressing logs until outages become undiagnosable is also poor engineering. Instead of logging payloads, emit **error categories, request IDs, query template IDs, index/operation categories, timings, and result counts**, backed by restricted diagnostic channels. Index, CAS, and timeout bugs are debuggable from controlled metadata without publishing `paymentReference` or foreign tenant owners.

For DB issues, inspect metrics, statuses, and plans using **synthetic test data and dummy parameters** first. Escalate to detailed diagnostics only under approved procedures when controlled telemetry is insufficient.

## 17. Scenario Exercises with Answers

### Exercise 1 — Returning an FLE-Enabled Entity Directly

`OrderDocument` has `@Encrypted paymentReference` and the repository decrypts cleanly. The Controller does `return repository.findById(id).orElseThrow()`. Is it safe because the DB stores only ciphertext?

**Suggested answer:** No. Once decrypted in the JVM, Jackson serializes plaintext through getters. Check tenant/field permissions and map to a DTO allowlist. FLE protects storage paths, not HTTP outputs.

### Exercise 2 — Exception Message "Just for Debugging"

Inside `catch (Exception ex)`, a developer sets `ProblemDetail.detail = ex.getMessage()` to help customers report bugs. What is the risk?

**Suggested answer:** `ex.getMessage()` can reveal SQL++, query parameters, keyspaces, `documentId`, KMS details, or SDK `ErrorContext`. Return a generic error code + request ID, writing redacted diagnostics to restricted channels when needed.

### Exercise 3 — App Logs Clean, Gateway Logs Leak

The Java service never logs JWTs, yet clients call `GET /orders?token=abc&paymentReference=LAB-REF`. Nginx access logs save full URLs. Is Java-side protection enough?

**Suggested answer:** No. Data leaked before reaching the Controller. Redesign the API to exclude secrets from URLs, inspect ingress/WAF/LB/referrer/proxy logs, and lock down sinks and retention.

### Exercise 4 — Is `@JsonIgnore` the Complete Fix?

A team puts `@JsonIgnore` on `paymentReference` while still calling `log.debug("{}", order)` and publishing `OrderDocument` to a queue. Is the leak fixed?

**Suggested answer:** No. `@JsonIgnore` affects only certain JSON serializer paths; `toString`, other DTOs, raw queries, message converters, and exports can still leak the field. Use allowlisted response/event DTOs and entity-free structured logs.

### Exercise 5 — BOLA Guard Logs the Real Owner

Alice requests an ID belonging to tenant B. The API returns a generic 404, yet logs record `actualOwner=tenant-b` and body B. Is the system secure?

**Suggested answer:** No. While the HTTP response blocks existence probing, logs expose owner/body to anyone reading logs. Log `reasonCode=OWNERSHIP_MISMATCH` and request ID, control audit access, and omit raw owners.

### Exercise 6 — `clientContextId` Containing Emails

For easier debugging, a developer sets `QueryOptions.clientContextId("alice@example.com-" + UUID)`. Should this stay?

**Suggested answer:** No. `clientContextId` surfaces in Query Service diagnostics and traces. Use an opaque server-generated UUID and correlate principals inside a restricted audit store if needed.

### Exercise 7 — Returning 404 for Every Couchbase Error

A controller catches all `CouchbaseException`s and returns 404 to prevent leaks. What is wrong?

**Suggested answer:** Timeouts, RBAC denials, missing indexes, cluster unavailability, and CAS conflicts **differ** from `DocumentNotFoundException`. Blanket 404s break retries/monitoring and mask infrastructure failures. Classify errors properly and return generic public details without leaking context.

### Exercise 8 — CAS Error Printing Full `ErrorContext`

When `replace` throws `CasMismatchException`, the handler serializes `ex` into HTTP JSON so the frontend shows "stale version". Is that appropriate?

**Suggested answer:** No. Map it to 409 `CONCURRENT_UPDATE` without SDK context or raw CAS. Clients can re-fetch per contract after ownership checks.

### Exercise 9 — Logging Only at `DEBUG`

`log.debug("Request {}", createOrderRequest)` is dismissed as harmless because production runs at `INFO`. Does it still need fixing?

**Suggested answer:** Yes. `DEBUG` gets enabled during incidents, logs get persisted by collectors, and record `toString` prints secrets. Never log raw requests at any level; use allowlisted event summaries.

### Exercise 10 — Metrics with Emails

`orders_requests_total{userEmail="..."}` helps trace individual users. What is the problem?

**Suggested answer:** PII enters the metrics backend, exploding cardinality and retention exposure. Label by operation/outcome/route-template; if user-level investigation is needed, use governed restricted audits or pseudonyms rather than open metric labels.

### Exercise 11 — MDC Across a Thread Pool

An async worker calls `MDC.put("tenantId", tenant)` without clearing it. Subsequent requests see the old tenant in logs. How do you fix it?

**Suggested answer:** Use `MDC.putCloseable`/`finally` scopes without raw PII. In Reactor, use Reactor Context/tracing integrations instead of `ThreadLocal` across schedulers. Test multi-tenant concurrency.

### Exercise 12 — `ProblemDetail.instance` Containing IDs

A client calls `/orders/customer-email@example.com`, and Spring copies the request path into `ProblemDetail.instance`. Is this a concern?

**Suggested answer:** Yes. The path already holds PII and gets echoed into error bodies, logs, and traces. Never put PII in URL IDs; set `instance` to opaque `urn:request:UUID` or configure path redaction per Boot version.

### Exercise 13 — Validation Messages Echoing Rejected Values

An invalid `paymentReference` arrives. The handler returns `"Invalid paymentReference: LAB-REF-SECRET"` and logs the same string. Is that right?

**Suggested answer:** You do not need to echo the value to guide callers. Return `"Invalid payment reference format"` naming only the allowed field, keeping raw inputs out of error bodies and logs.

### Exercise 14 — Caching Full Entities

A service caches FLE-decrypted `OrderDocument`s by `orderId`, and a summary API reads the cache and returns data to another tenant because keys omit tenant. What is broken?

**Suggested answer:** Both layers: the cache holds plaintext outside Couchbase and lacks a tenant/permission boundary. Cache minimal DTOs, namespace and authorize per tenant, invalidate on revocation, and never treat cache hits as authorization.

### Exercise 15 — CSV Export Calling `findAll()`

HTTP list endpoints return `OrderSummaryResponse`, yet a CSV job runs `repository.findAll()` and serializes every field. Is it safe?

**Suggested answer:** No. The export bypasses tenant/field authorization and dumps all protected values out of the DB. Require principal/job entitlements, tenant filters, column allowlists, file expiry, and auditing—never logging signed URLs or contents.

### Exercise 16 — SDK Context Containing Document IDs

A KV timeout emits JSON context with `documentId`. A developer says it is technical metadata safe for any log sink. True?

**Suggested answer:** False. Document IDs can carry PII or link sensitive records. Redact/scrub SDK contexts, emitting only error/operation categories and request IDs to general logs while keeping detailed diagnostics restricted.

### Exercise 17 — KMS Fails, Service Falls Back to Sending Ciphertext

When decrypting `paymentReference` fails, the API returns the raw `encrypted$paymentReference` envelope so "the client can handle it". Appropriate?

**Suggested answer:** Not by default. Endpoints may not be authorized to expose ciphertext/`kid`/metadata, and clients hold no FLE keys. Fail closed with a generic error and request ID; never push raw envelopes out unapproved channels.

### Exercise 18 — Log Tests Always Green

A test calls the API and asserts `CapturedOutput` contains no sentinel, yet the test has no console appender configured and the fixture lacks any sentinel. Does it prove zero leaks?

**Suggested answer:** No. Add a positive-control document with a sentinel and verify the log sink actually records a benign event; test responses, exception handlers, loggers, and real staging sinks (gateway/tracing/export) under the same contract.

### Exercise 19 — Clean App Logs, Leaky Trace Exporter

A tracing agent captures `exception.message` and SQL++ parameters on query errors even though app `log.error` logs only categories. How do you handle it?

**Suggested answer:** Audit the entire telemetry pipeline, instrumentation settings, span attributes, exception recording, processors/exporters, redaction, and ACLs. Clean app logs do not guarantee clean traces—run sentinel tests against every real sink.

### Exercise 20 — Discovering a Leak in Production Logs

An SRE spots real `paymentReference` values in a log file. A teammate suggests immediately deleting all logs and enabling verbose `DEBUG` to reproduce. What should you do?

**Suggested answer:** Contain the emitting source, lock down log read access, scope exposure/retention, preserve valid evidence per incident/privacy policy, fix the code, and verify with synthetic sentinels. Never amplify leaks via raw `DEBUG` or delete evidence outside procedure.

## 18. Pre-Deployment GO/NO-GO Checklist

### 18.1. Data Classification and Response Design

- [ ] Data classification covers Couchbase document fields, API inputs/outputs, logs, audits, telemetry, and exports.
- [ ] Team recognizes FLE-protected fields are **plaintext inside the JVM after decryption**.
- [ ] Controllers never return `CouchbaseRepository` entities, raw `JsonObject`, or `SELECT o.*` on public endpoints.
- [ ] Every endpoint uses DTO/schema allowlists aligned with role/field permissions; public IDs contain no PII.
- [ ] Tenant/object authorization runs before DTO mapping; protected fields require separate permission checks.
- [ ] Lists, pagination, `COUNT`, caches, and exports enforce identical tenant-scoping policies.
- [ ] Public responses for missing vs. foreign-tenant IDs conceal owners and existence per threat model.
- [ ] Never rely solely on `@JsonIgnore` or frontend masking as a security boundary.
- [ ] `Cache-Control`, authorization, TLS, and intermediary caching are reviewed for protected responses.

### 18.2. Logging and Correlation

- [ ] Structured logging uses **allowlisted event fields**, omitting `toString`/bodies/raw headers/SQL++ parameters.
- [ ] General-log exceptions record only error category/type + request ID; full SDK `ErrorContext` is not auto-printed.
- [ ] Request IDs are server-generated or validated/normalized; raw emails/JWTs/tenant IDs never enter `clientContextId`.
- [ ] `MDC`/`ThreadLocal` is cleaned up in thread pools; Reactor Context propagates cleanly in reactive code.
- [ ] Any client-controlled values permitted in logs have bounded length and escaped control characters.
- [ ] Operational logs, restricted diagnostics, and audits are separated with sink-appropriate retention and ACLs.
- [ ] Zero passwords, API keys, tokens, FLE keys/KMS secrets, credentials, or signed URLs in logs.
- [ ] `DEBUG`/`TRACE`/SDK diagnostic toggles require approval and automatic rollback; never left on permanently.
- [ ] Sentinel tests cover app consoles **and** staging log collectors/gateways where present.

### 18.3. HTTP Errors and Spring Security

- [ ] Spring Boot `server.error.include-message/include-stacktrace/include-binding-errors` configured safely for your version.
- [ ] Custom `@RestControllerAdvice`/`ProblemDetail` never echoes `ex.getMessage()`, `ex.toString()`, causes, or stack traces.
- [ ] `ProblemDetail.instance`, status, detail, and properties never reflect URL paths with PII or internal data.
- [ ] Spring Security filter-chain 401/403 handlers apply the same redaction contract, not relying solely on `ControllerAdvice`.
- [ ] Cross-tenant 404s conceal owners; 409 CAS, 503 transient, and 500 internal errors are classified accurately.
- [ ] Validation responses omit rejected values and allowlist field names/messages.
- [ ] Couchbase KV, SQL++, transaction, and FLE/KMS errors map to **stable application error codes**.
- [ ] Ambiguous write timeouts follow idempotency/reconciliation contracts rather than blind auto-retries.

### 18.4. Gateways, Metrics, Tracing, and Actuator

- [ ] URL queries/paths omit unnecessary secrets/PII; `Authorization`/Cookie/API-key headers are excluded from access logs.
- [ ] Gateways, ingress, WAFs, LBs, service meshes, and tracing agents are audited for payload/query/header capture.
- [ ] Metric labels have bounded cardinality and omit emails, raw document IDs, SQL++ statements, and secrets.
- [ ] Tracing spans/baggage omit request/response bodies, PII, `QueryOptions` parameters, and raw SDK exception contexts.
- [ ] Actuator endpoints are allowlisted and network/auth-restricted; `env`, `heapdump`, and `httpexchanges` remain disabled by default.
- [ ] Slow-query profiles and Couchbase Server diagnostics stay in approved channels with retention and redaction.
- [ ] Tracing/metrics/gateway integration tests include positive controls, not merely asserting empty sinks.

### 18.5. Async, Exports, and Data Operations

- [ ] Batch/export workers verify tenant/entitlements at creation **and** execution, never calling unconditional `repository.findAll()`.
- [ ] CSV/JSON exports enforce column allowlists, CSV formula-injection checks, file TTLs, and unlogged signed URLs.
- [ ] Caches do not store full plaintext entities unnecessarily; authorization runs on cache hits too.
- [ ] Message queues, outboxes, and webhooks publish minimal domain events, never full decrypted entities.
- [ ] Frontend crash/RUM telemetry does not auto-upload sensitive responses, URLs, or error bodies.
- [ ] Log retention/deletion policies operate independently of Couchbase TTL, covering backups, cold storage, and legal holds.
- [ ] Audit events capture decision, action, purpose, and pseudonymous references—never document bodies or secrets.
- [ ] Practiced incident response: containment, sink scoping, secret rotation where needed, evidence preservation, and regression tests.

### 18.6. Test Acceptance

- [ ] Test fixtures include at least two tenants, **synthetic** secrets, and positive controls proving fixtures exist.
- [ ] Unit tests prove DTO JSON omits sensitive fields and services block foreign-tenant IDs.
- [ ] Handler tests prove `ProblemDetail` and logs omit exception messages carrying sentinels.
- [ ] Security E2E tests verify 401/403/404/409/500 never return raw tokens, tenant owners, SDK contexts, or stack traces.
- [ ] Staging tests inspect real sinks: app, gateway, traces, metrics, exports, caches, and queues.
- [ ] Never test with production PII/secrets or enable production debug logging to verify.

**GO:** Endpoints return only fields callers may view; tenant/field permissions are verified; logs and error bodies carry only allowlisted metadata; SDK/query diagnostics are governed separately; and sentinel tests prove zero leakage across all listed sinks. **NO-GO:** Any HTTP, log, export, or trace path can reflect secret plaintext, tokens, SQL++ parameters, raw Couchbase `ErrorContext`, or another tenant's data.

## 19. References and Further Reading

1. [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — what to log, data minimization, log injection, and log protection.
2. [OWASP — Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — limiting error details and safe exception handling.
3. [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html) — HTTP auth, URL/headers, and API protections.
4. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — object/tenant/field authorization.
5. [OWASP API1:2023 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — owner checks before responding.
6. [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret/token/key lifecycle and auditing.
7. [Spring Framework — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html) — `ProblemDetail`, `ErrorResponse`, `ResponseEntityExceptionHandler`.
8. [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html) — `server.error.*`, logging/Actuator configuration.
9. [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — exposure and health details.
10. [Spring Boot — Test Utilities](https://docs.spring.io/spring-boot/reference/testing/test-utilities.html) — `OutputCaptureExtension` and `CapturedOutput`.
11. [Spring Security — Servlet Exception Handling](https://docs.spring.io/spring-security/reference/servlet/architecture.html) — filter chain, authentication/authorization boundaries.
12. [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html) — entity metadata/converters.
13. [Spring Data Couchbase — Repository Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html) — repository methods and typed entities.
14. [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html) — template operations/queries.
15. [Spring Data Couchbase — Field Level Encryption](https://docs.spring.io/spring-data/couchbase/reference/couchbase/fieldlevelencryption.html) — `@Encrypted`, `CryptoManager`, and mapping.
16. [Couchbase Java SDK — Error Handling](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html) — `ErrorContext`, retries, and ambiguous/unambiguous timeouts.
17. [Couchbase Java SDK — Error Codes](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html) — exception categories and contexts.
18. [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html) — named parameters, `clientContextId`, metrics/profiling.
19. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html) — raw `JsonObject`/typed mapping and KV errors.
20. [Couchbase Java SDK — Field Level Encryption](https://docs.couchbase.com/java-sdk/current/howtos/encrypting-using-sdk.html) — client-side protected fields and decryption.
21. [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html) — transaction retries/metadata.
22. [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/) — structured telemetry attributes; still apply privacy policies.

## Summary

**Limiting sensitive data in logs, errors, and returned results is an end-to-end requirement across the data access layer**, not a regex masking passwords. In Spring Data Couchbase, an `OrderDocument` read from a repository can contain plaintext post-FLE decryption, while raw SQL++ results or `CouchbaseException`s can carry ciphertext metadata, document IDs, keyspaces, and diagnostics. None of these values **are automatically public** merely because the database account can read them.

Secure design starts with **principal/tenant/object/field authorization**, followed by **response DTO allowlists**, minimal SQL++ projections, and **structured logs limited to approved event metadata**. Public error responses expose stable statuses/codes and server-generated request IDs, while root causes, stack traces, query parameters, Couchbase `ErrorContext`, and secrets remain inside controlled diagnostic channels only when genuinely needed.

Finally, test every gateway, app, Couchbase SDK/Server, metric, trace, cache, export, and async event path using **synthetic sentinels and positive controls**. Only once these channels are proven not to leak beyond the API contract can the system balance operational observability with **data confidentiality and tenant boundaries**.
