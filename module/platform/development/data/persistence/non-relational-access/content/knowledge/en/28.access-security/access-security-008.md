# Redacting Sensitive Information in Logs, Traces, and Error Data

A Java application reads learner profiles from MongoDB, caches login sessions in Redis, records activity history in Cassandra, and queries skill paths in Neo4j. When a query fails, developers naturally want to log as much detail as possible: `request body`, query statement, parameters, connection URL, exception message, and full stack trace. Yet logs and traces are typically shipped to centralized collectors, searchable by many teams, retained long-term, and potentially exported to external vendors. A single log line accidentally capturing an **access token**, **password**, **email**, **Redis session key**, or **personal payload** can become a worse leak than the original database failure.

The topic **"Redacting Sensitive Information in Logs, Traces, and Error Data"** establishes a vital principle: **not all data useful for debugging is permitted to leave the application's processing boundary**. Capture enough evidence to investigate while minimizing raw data, separating access levels, linking events via safe reference IDs, and preventing automatic logging hooks from emitting secret contents.

This lesson belongs to the **Access Security** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module. The module examines how Java connects to and reads/writes NoSQL models (document, key–value, wide-column, graph)—especially MongoDB, Redis, Cassandra, and Neo4j—alongside consistency, transactions, scaling, and error handling. This lesson focuses on **observability security** across those stores and does not replace other controls such as database permissions, encryption, network controls, or secrets management.

> **Foundational principle:** If data is not permitted in logs, do not construct log entries containing it. Prefer **allowlisting safe observation fields** at the source rather than dumping entire objects and hoping a downstream filter masks every sensitive field.

## 1. Learning Objectives and Running Scenario

After this lesson, the reader will be able to:

1. Identify leak channels across **application logs**, **driver logs**, **distributed traces**, **metrics**, **error responses**, crash dumps, and collection pipelines.
2. Distinguish `redaction`, `masking`, `pseudonymization`, `tokenization`, and `encryption`, understanding each technique's limits.
3. Design a **log field allowlist** policy, data classification, and per-environment controls.
4. Use Java/SLF4J/MDC to emit structured events without logging arbitrary request bodies, query parameters, or exception messages.
5. Return API errors with reference IDs and proper status codes **without leaking queries, connection strings, stack traces, or documents**.
6. Control logging/command monitoring in MongoDB, Redis Lettuce, Cassandra Java Driver, and Neo4j Java Driver.
7. Configure/evaluate OpenTelemetry tracing, baggage, and metrics so tags do not broadcast sensitive data.
8. Build leak tests, retention policies, and incident-response workflows when secrets/PII reach logs.

**Scenario:** Endpoint `GET /tenants/{tenantId}/learners/{learnerId}/progress` reads progress documents from MongoDB, checks Redis, and queries Neo4j. On `duplicate key`, `timeout`, or `unauthorized` errors, the application serves two audiences:

- **API callers:** need to know the request failed, when retrying is safe, and a support reference ID.
- **Operations teams:** need the store, operation type, duration, retry count, trace ID, exception category, pool health, and correlated events.

Neither group needs passwords, bearer tokens, full query documents, learner details, or secrets inside connection URIs by default.

## 2. Why Are Logs and Traces Also an Attack Surface?

```mermaid
flowchart TD
    U["HTTP request / SDK call"] --> A["Java application"]
    A --> DB["MongoDB / Redis / Cassandra / Neo4j"]
    A --> L["Application structured logs"]
    DB -. "driver command/errors" .-> L
    A --> T["OpenTelemetry spans"]
    A --> M["Metrics / labels"]
    A --> E["HTTP error response"]
    L --> C["Collector / logging backend"]
    T --> C
    M --> C
    C --> X["Search, dashboard, alert, export"]
    E --> U
    X --> O["Operators, vendors, retained archives"]
```

Sensitive information travels far beyond the original database boundary:

- A `connectionString` logged at startup can expose usernames, passwords, and internal hosts.
- A `MongoCommandStartedEvent` can hold filters containing emails, tokens, or document payloads.
- String-concatenated `CQL` can carry `phoneNumber`; `Cypher` can embed user literals.
- Redis keys like `session:eyJ...` or JSON values can hold credentials; `AUTH` arguments must never be logged.
- A duplicate key error can include index names and **the duplicate value**; `exception.getMessage()` is not inherently safe.
- Span attributes `db.query.text` or `db.statement` can hold raw queries or literals depending on instrumentation/version.
- `http.url`/`url.full` can include query strings containing tokens; templated `http.route` is usually safer than raw paths.
- Error responses exposing `cause`, `stackTrace`, or request bodies reveal data to clients or third parties via proxies/caches.
- Once logged, values propagate into alerts, tickets, screenshots, exports, and backups.

**Observability security must control data from source to storage**, not merely hide fields in dashboard views. A masked dashboard does not mean sensitive data was never indexed underneath.

## 3. Classify Data Before Deciding What to Record

Policies should be driven by **meaning and sensitivity**, not only field names. Example:

| Data Category | Examples | Default Rule |
| --- | --- | --- |
| **Secrets/credentials** | Passwords, API keys, MongoDB URI passwords, Redis `AUTH` tokens, SSH private keys, encryption keys | **Never log**; if leaked, treat as a security incident |
| **Authentication artifacts** | Bearer tokens, session cookies, refresh tokens, OAuth codes, signed URLs | **Never log**, even expired tokens if risk remains |
| **Direct PII** | Email, phone number, address, full name, national ID, IP per context | Do not write to general operational logs; require dedicated policy/permissions if mandatory |
| **Linkable identifiers** | User ID, tenant ID, device ID, document ID, session ID | Restrict or pseudonymize; may still constitute personal data |
| **Private business data** | Grades, learning progress, activity history, submissions, profile content | Never log raw payloads; log only permitted aggregate states |
| **Queries/filters/values** | MongoDB filters, Redis keys/values, CQL binds, Cypher params | Do not log by default; may contain any category above |
| **Sensitive infrastructure info** | Internal cluster hosts, DB names, collections/schemas, topology | Restrict by role; never return to clients |
| **Controlled diagnostic metadata** | Allowlisted operation type, duration, attempt count, HTTP status, error category | Safe to log if it does not reveal specific IDs/contexts |
| **Trace/correlation ID** | Random ID issued by a trusted system | Use for correlation; never treat as access authority or identity proof |

### 3.1. Never Assume Internal IDs Are Harmless

A `learnerId` that looks like a meaningless number can still be joined to profile tables. A `tenantId` can identify enterprise customers. A `traceId` becomes a lookup key across many transactions and requires retention rules. These identifiers are less sensitive than passwords, yet still require **data minimization**, access controls, and linkability review.

### 3.2. Data Inside Errors Is Still Data

A MongoDB duplicate key exception can reveal index names and duplicate values. A Cassandra validation error can contain table/column names and query snippets; a Neo4j syntax error can carry Cypher fragments; an internal gateway HTTP 500 can leak request targets. **Exception messages do not become safe to log simply because a library generated them.**

### 3.3. Special Data: Embeddings, Images, Documents, and User Queries

Vector embeddings and chunk contents can leak source data; images, attachments, personal search queries, or LLM prompts can carry secrets. **Never log raw embeddings**, base64 blobs, file contents, or prompts by default for debugging. If sampling is needed for quality evaluation, build a dedicated pipeline with explicit consent, permissions, and retention—never pull it from general application logs.

## 4. Redaction, Omission, Hashing, and Encryption: Which Approach Fits?

| Technique | Example | Purpose | Limitation |
| --- | --- | --- | --- |
| **Data minimization/omission** | Omit email/token from logs upfront | Reduces leakable data | Requires auditing all emission points |
| **Redaction** | `Authorization: [REDACTED]` | Strips entire sensitive value | Irrecoverable, which is desirable in general logs |
| **Masking** | `phone=******1234` | Aids limited recognition | Remaining characters remain identifying/linkable |
| **Pseudonymization** | `userRef=HMAC(secret, canonicalUserKey)` | Tracks an entity without raw IDs | Still linkable; **does not mean anonymous** |
| **Tokenization** | `userRef=opaqueToken` from a mapping service | Decouples original values from logs | Mapping vault requires strict protection and retention |
| **Encryption** | KMS-encrypted archives with restricted decrypt rights | Protects stored data | Anyone with decrypt rights sees data; does not replace minimization |
| **Truncation** | Keeping only first 200 characters | Reduces bytes | **Not redaction**: secrets often sit at the start |
| **Plain hashing** | `SHA-256(email)` | Looks hidden | Emails have low entropy; vulnerable to dictionary/brute-force |
| **Keyed HMAC** | `HMAC-SHA256(email)` | Resists offline dictionary reversal without key | Depends on key protection, rotation, and scoping |

**Never call plain `SHA-256` automatic protection for phone numbers or emails.** Attackers can hash all plausible phone numbers or common emails to match them. Keyed HMAC with keys isolated from the log system strengthens protection, yet pseudonyms remain linkable and may still count as personal data.

### 4.1. Why Regex Filters Alone Are Insufficient

A regex scanning for `password=...` misses:

```text
{"pwd":"hunter2"}
{"Authorization":["Bearer", "eyJ..."]}
redis://:secret@host:6379
{"nested":{"credentials":{"token":"..."}}}
db.find({"email":"user@example.com"})
query=...&access_token=...
Exception: duplicate key { learnerEmail: "user@example.com" }
```

Values can be encoded, escaped, split across fields, or nested inside JSON/stack traces. Regexes can also **break log structure** or redact legitimate evidence. Prefer allowlists/typed events at the source; collector redaction is **defense in depth**, not the sole shield.

### 4.2. Proper Priority Order

```text
1. Do not collect unnecessary data.
2. Log typed events with approved fields.
3. For IDs needing correlation: pseudonymize/tokenize per policy.
4. Restrict driver/HTTP/OTel auto-capture.
5. Redact at collector/exporter for leftovers.
6. Enforce permissions, encryption, retention, and log-access auditing.
7. Continuously test for leaks and maintain incident runbooks.
```

## 5. Designing Safe Structured Logging Contracts

Never log arbitrary objects:

```java
// AVOID: object contains email, token, or full payload.
logger.info("save progress request={}", request);

// AVOID: driver exception may carry queries/values.
logger.error("MongoDB write failed: {}", exception.getMessage());

// AVOID: many Throwable.toString()/stack traces hold sensitive data.
logger.error("MongoDB write failed", exception);
```

Replace with a **minimal event schema**:

```json
{
  "event": "db_operation_failure",
  "store": "mongodb",
  "operation": "PROGRESS_UPSERT",
  "outcome": "UNKNOWN",
  "errorCategory": "WRITE_TIMEOUT",
  "attempt": 2,
  "durationMs": 215,
  "correlationId": "d1792fce-...random...",
  "traceId": "27d8f...valid-span-id...",
  "schemaVersion": 1
}
```

`event`, `store`, `operation`, `outcome`, and `errorCategory` must come from server-managed enums/allowlists—never freely from request bodies or SQL text. `durationMs` is measured and bounded; `correlationId` must be server-generated or validated, never raw arbitrary input.

### 5.1. Why Enums/Allowlists Beat Arbitrary Metadata Maps

If an adapter returns a `Map<String,Object> diagnostic` from a driver, today it may hold `latencyMs`, while the next driver release adds `command`, `bindValues`, or `connectionString`. Logging the whole map breaks policy silently without touching any callsite.

A typed event model:

```java
enum StoreKind {
    MONGODB, REDIS, CASSANDRA, NEO4J
}

enum DbOperationKind {
    PROGRESS_LOOKUP,
    PROGRESS_UPSERT,
    ACTIVITY_APPEND,
    CACHE_GET,
    CACHE_INVALIDATE,
    GRAPH_SKILL_QUERY
}

enum FailureCategory {
    AUTHORIZATION_DENIED,
    INVALID_REQUEST,
    DUPLICATE_KEY,
    OPTIMISTIC_CONFLICT,
    TIMEOUT,
    CONNECTION_UNAVAILABLE,
    UNKNOWN_OUTCOME,
    INTERNAL_ERROR
}

record SafeDbDiagnostic(
    StoreKind store,
    DbOperationKind operation,
    FailureCategory category,
    int attempt,
    long durationMillis,
    String correlationId
) {}
```

**Contract:** Never add new fields to `SafeDbDiagnostic` for "quick temporary debugging." Schema changes require security/privacy review; free-form fields like `errorDetail`, `sql`, `query`, or `value` rapidly become leak paths.

## 6. Correlation IDs and Trace Contexts Are Not Authentication

A request crossing an HTTP gateway, Java service, MongoDB, Redis, and Neo4j needs **correlation links** in logs and traces. Yet a correlation ID does not prove caller identity or serve as a permission token.

- Generate high-entropy IDs, such as server-generated random UUIDs.
- If accepting client `X-Request-ID`, validate format/length; never trust it as gateway-verified or use it for authorization.
- Never embed emails, phone numbers, user IDs, or tokens inside correlation IDs.
- `traceparent` propagates distributed trace context, **not an access token**. Organizations must decide whether to accept external trace contexts at the perimeter or start a fresh root trace.
- Never use `tracestate` or `baggage` to carry secrets; they propagate across hops and observability systems.

### 6.1. Java MDC with `finally`/AutoCloseable Cleanup

`MDC` typically stores context per thread. For synchronous requests, attach the correlation ID across logs and clear it when the request finishes.

```java
import org.slf4j.MDC;
import java.util.UUID;

final class CorrelationScope implements AutoCloseable {
    private final String previous;

    private CorrelationScope(String correlationId) {
        this.previous = MDC.get("correlationId");
        MDC.put("correlationId", correlationId);
    }

    static CorrelationScope startNew() {
        return new CorrelationScope(
            UUID.randomUUID().toString());
    }

    @Override
    public void close() {
        if (previous == null) {
            MDC.remove("correlationId");
        } else {
            MDC.put("correlationId", previous);
        }
    }
}
```

Usage:

```java
try (CorrelationScope scope = CorrelationScope.startNew()) {
    // Log only safe fields in business logic.
    performDatabaseWork();
}
// performDatabaseWork(): placeholder method for this example.
```

**Critical for async/reactive Java:** `MDC` is thread-bound and **does not automatically propagate across `CompletableFuture`, reactive streams, or thread pools**. In Spring WebFlux/Reactor or OpenTelemetry Context, use proper context propagation and disciplined scope creation/cleanup. Returning a thread to a pool without clearing MDC lets the next request inherit the previous request's correlation/tenant metadata.

### 6.2. Do Not Put Tenant/User IDs in MDC Unless Required

Because `MDC` is convenient, it is tempting to store `email` or `authorizationHeader` there. Doing so causes **every subsequent log call** to emit those values automatically. Restrict MDC to validated `correlationId`, `traceId`, and low-sensitivity enums—never place session tokens or cookies into logging contexts.

## 7. Java: Emitting Logs with Allowlists and HMAC References

Occasionally operations must correlate multiple events for the **same aggregate** without logging raw IDs. A pseudonymous HMAC reference can help, **when policy-approved**.

### 7.1. Java HMAC-SHA256 Pseudonymous Reference Generator

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;

final class LogPseudonymizer {
    private final SecretKeySpec secretKey;

    LogPseudonymizer(byte[] secret) {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException(
                "HMAC key must be adequately random");
        }
        this.secretKey = new SecretKeySpec(
            secret.clone(), "HmacSHA256");
    }

    String reference(String tenant, String entityKey) {
        if (tenant == null || entityKey == null) {
            throw new IllegalArgumentException("Null identity");
        }
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(secretKey);

            // Length-prefix encode to prevent separator ambiguity.
            byte[] tenantBytes = tenant.getBytes(StandardCharsets.UTF_8);
            byte[] entityBytes = entityKey.getBytes(StandardCharsets.UTF_8);

            mac.update((byte) (tenantBytes.length >>> 24));
            mac.update((byte) (tenantBytes.length >>> 16));
            mac.update((byte) (tenantBytes.length >>> 8));
            mac.update((byte) tenantBytes.length);
            mac.update(tenantBytes);

            mac.update((byte) (entityBytes.length >>> 24));
            mac.update((byte) (entityBytes.length >>> 16));
            mac.update((byte) (entityBytes.length >>> 8));
            mac.update((byte) entityBytes.length);
            mac.update(entityBytes);

            byte[] digest = mac.doFinal();
            // Truncate to 16 bytes for reference ID; pick
            // length per collision budget and real scale.
            byte[] shortTag = java.util.Arrays.copyOf(digest, 16);
            return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(shortTag);
        } catch (GeneralSecurityException error) {
            // Never log secret or raw identity if HMAC fails.
            throw new IllegalStateException(
                "Pseudonymization unavailable");
        }
    }
}
```

**Note:** the secret must come from a cryptographically secure random generator via a secrets manager/KMS per policy, **never hardcoded** and never logged. HMAC references can still correlate a person's activity across days; they are **not anonymous data**. Plan key scope, rotation, retention, and correlation windows before adopting them.

### 7.2. Typed Safe Logger

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

final class SafeDatabaseLogger {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeDatabaseLogger.class);

    static void failed(SafeDbDiagnostic d) {
        LOG.warn(
            "db_operation_failed store={} operation={} " +
            "category={} attempt={} durationMs={} correlationId={}",
            d.store(),
            d.operation(),
            d.category(),
            d.attempt(),
            d.durationMillis(),
            d.correlationId()
        );
    }
}
```

This `logger.warn` **passes no exception object**, prints no raw `message`/`cause`, and logs no queries, URIs, or values. If stack traces are required for complex failures, route them through a **separate access-controlled support channel** after scrubbing sensitive payloads with short retention; never dump raw database stack traces to production logs by default.

## 8. Error Responses Are a Public Interface: Return Reference IDs, Not Internal Details

Database failures fall into two broad classes:

1. **Business errors safe to present:** malformed requests, unauthorized actions, optimistic conflicts, missing resources.
2. **Infrastructure or indeterminate failures:** timeouts, failovers, unavailable replicas, driver protocol errors, internal misconfigurations, unknown commit outcomes.

Returning `exception.getMessage()` or `stackTrace` directly to clients can leak schemas, indexes, queries, duplicate data, cluster names, and credentials. API error payloads should return **reference IDs** and messages free of arbitrary technical details.

### 8.1. API Error and Internal Log Matrix

| Scenario | Typical HTTP | Response to Caller | Safe Log/Trace |
| --- | --- | --- | --- |
| Invalid JSON | `400` | "Invalid request data" plus **disclosable** field names | `INVALID_REQUEST`, route template, ref |
| Unauthenticated | `401` | "Authentication required" | `AUTHENTICATION_FAILED`, never log tokens |
| Unauthorized to view document | `403` or `404` to hide existence per policy | Generic; never reveal another tenant's document | `AUTHORIZATION_DENIED`, role category if allowed |
| Not found | `404` | "Resource not found" | `NOT_FOUND`, no raw IDs |
| Unique/optimistic conflict | `409` when semantically appropriate | "Resource modified or conflicted" | `DUPLICATE_KEY` / `OPTIMISTIC_CONFLICT`, allowlisted index *category* |
| Overload/rate limit | `429` or `503` by fault origin | Appropriate retry guidance | `THROTTLED`, duration/attempt |
| DB unavailable | `503` | "Service temporarily unavailable" | `CONNECTION_UNAVAILABLE`, store enum |
| DB timeout | `504` or `503` per boundary | "Unable to complete request" | `TIMEOUT`, elapsed, retry count |
| Write sent but ACK lost | Do not assume write failed | Report **indeterminate** status, reconciliation ID if API supports | `UNKNOWN_OUTCOME` + protected operation ID |
| Unclassified system error | `500` | "An error occurred, please try again" | `INTERNAL_ERROR`, correlation ID |

**HTTP status codes are an API contract**, not proof of whether the database committed. For instance, a timeout after MongoDB `updateOne` does not prove the write failed, so never instruct clients to "retry with a new ID" if duplicate side effects could occur.

### 8.2. Spring Boot 3 / Spring Framework 6 Example: Controlled `ProblemDetail`

```java
import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.util.UUID;

@RestControllerAdvice
final class SafeErrorHandler {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeErrorHandler.class);

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> unexpected(
            Exception failure,
            HttpServletRequest request) {

        // Prefer correlation ID created by a trusted server.
        String ref = MDC.get("correlationId");
        if (ref == null ||
            !ref.matches("[a-f0-9-]{36}")) {
            ref = UUID.randomUUID().toString();
        }

        // Record only error category; never serialize Throwable.
        LOG.error(
            "http_request_failed category={} route={} ref={}",
            "INTERNAL_ERROR",
            "LEARNING_PROGRESS_API",
            ref
        );

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);
        problem.setTitle("Unable to process request");
        problem.setDetail(
            "Service encountered an error. Provide the reference ID when contacting support.");
        problem.setProperty("referenceId", ref);

        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(problem);
    }
}
```

**This is an illustrative fallback handler**, not a complete global error/security setup. Production systems should define dedicated `@ExceptionHandler` methods for domain validation, auth, optimistic conflicts, and timeouts, mapping proper status codes instead of returning 500 for everything. Here `failure` and `request` are intentionally **not** logged; `route` is a fixed server-side label, not a raw URL. The `ref` check is illustrative; systems may issue standard UUID v4 correlation IDs or W3C trace IDs with explicit validation and lifecycles.

**Framework defaults warning:** debug/error configs may expose `include-message`, `include-binding-errors`, `include-stacktrace`, `server.error.include-*`, or error details depending on version. Test the real deployment environment; securing one `@ControllerAdvice` is not enough if servlet containers, gateways, security filters, GraphQL, or gRPC handlers emit unredacted defaults.

### 8.3. Never Echo `fieldValue` in Validation Errors

An error like "Invalid email: `alice@company.com`" puts PII into the response—and into logs if responses are captured. Return **allowlisted field names** and error codes (e.g., `email: INVALID_FORMAT`), never echoing the submitted value. For secret fields, never reply "password too weak because it is `hunter2`"; state the policy criteria without repeating the password.

### 8.4. Reference IDs Are Not Unconditional Lookup Authority

Possessing a `referenceId` does not automatically entitle a customer to inspect all corresponding traces/logs. Support tools must authenticate and authorize viewers, scope tenants, and filter returned fields—avoiding IDORs via `/debug/{referenceId}` endpoints. Public reference IDs help internal support look up incidents, while internal details still require RBAC and retention controls.

## 9. HTTP Request/Response Logging: Do Not Serialize Bodies Then Filter Later

Middleware layers can log outside direct application control: servlet filters, WebFlux filters, API gateways, reverse proxies, WAFs, APM agents, and load balancers. Enabling `log request body` or `trace HTTP` can persist:

- `Authorization` headers (Bearer/API Keys) and `Cookie`/`Set-Cookie`.
- JSON holding emails, phone numbers, passwords, refresh tokens, or user submissions.
- Form-urlencoded passwords, multipart files, base64 attachments.
- URL query strings like `?token=...`, `?email=...`.
- Path segments containing real IDs, e.g. `/users/alice@example.com`.
- Unvalidated `X-Forwarded-*` or custom headers capable of log injection.
- Error responses leaking internal details if another handler emits `message`.

### 9.1. What Metadata Should Be Logged?

A safe HTTP event:

```json
{
  "event": "http_request_completed",
  "method": "GET",
  "routeTemplate": "/tenants/{tenant}/learners/{learner}/progress",
  "statusCode": 503,
  "durationMs": 240,
  "responseSizeBucket": "0-1KB",
  "correlationId": "73595d7c-c7bf-44ac-b92e-4cdfb3c78fd7"
}
```

Never log raw `request.getRequestURI()` when routes embed IDs; route templates must come from the matched router/framework or an operation enum. Never log `getQueryString()`. To track body sizes, log **size buckets** instead of byte contents. For IP addresses, user-agents, or referrers, assess personal-data rules and arbitrary-string risks before logging.

### 9.2. Example Filter Setting Only a Correlation ID Without Reading Bodies

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.MDC;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.util.UUID;

final class SafeCorrelationFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        String ref = UUID.randomUUID().toString();

        try (var ignored = MDC.putCloseable(
                "correlationId", ref)) {

            // Echo only the server-generated ID, never raw inbound IDs.
            response.setHeader("X-Correlation-ID", ref);
            chain.doFilter(request, response);
        }
    }
}
```

This is a **synchronous servlet request** example. With async dispatch, align filter/context propagation lifecycles; `MDC.putCloseable` prevents leaks on the current thread yet does not propagate automatically across async callbacks. Middleware must **not** log exceptions, raw bodies, or headers. To emit completion events, log the framework-matched route template, `status`, and `duration` after `chain.doFilter` inside a controlled `finally` block.

### 9.3. URLs and Signed URLs Are Secrets While Valid

If tokens travel in query strings, logging raw URLs exposes tokens via reverse proxies and browser histories even when Java filters avoid logging them. Design APIs to pass credentials in protected headers, use short-lived tokens, and minimize exposure. For pre-signed URLs, **the entire URL grants data access**—never log it verbatim or include it in error messages.

## 10. MongoDB Java Driver: Command Monitoring and Exception Leakage

The MongoDB driver provides `CommandListener` to observe commands, timings, and errors. It is powerful, yet **command events can hold filters, documents, and update payloads**:

```java
// Never log raw command documents directly.
logger.debug("MongoDB command={}",
    event.getCommand().toJson());

// Never log raw MongoDB URIs/credentials.
logger.info("MongoDB settings={}",
    mongoClientSettings);
```

In production, never turn up driver log verbosity without verifying exactly what gets emitted. Drivers/agents may redact certain auth commands per policy, yet **never assume drivers redact all custom commands and parameters automatically**.

### 10.1. Safe `CommandListener`: Log Only Operation Name and Timing

```java
import com.mongodb.event.CommandListener;
import com.mongodb.event.CommandStartedEvent;
import com.mongodb.event.CommandSucceededEvent;
import com.mongodb.event.CommandFailedEvent;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.Set;
import java.util.concurrent.TimeUnit;

final class SafeMongoCommandListener implements CommandListener {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeMongoCommandListener.class);

    private static final Set<String> ALLOWED = Set.of(
        "find", "aggregate", "insert", "update", "delete",
        "getMore", "commitTransaction", "abortTransaction"
    );

    @Override
    public void commandStarted(CommandStartedEvent event) {
        // Never log getCommand(), namespace, filter, document,
        // connection URI, raw server address, or the whole event.
        String name = event.getCommandName();
        if (ALLOWED.contains(name)) {
            LOG.debug(
                "mongo_command_started command={}",
                name
            );
        }
    }

    @Override
    public void commandSucceeded(CommandSucceededEvent event) {
        String name = event.getCommandName();
        if (ALLOWED.contains(name)) {
            LOG.debug(
                "mongo_command_completed command={} durationMs={}",
                name,
                event.getElapsedTime(TimeUnit.MILLISECONDS)
            );
        }
    }

    @Override
    public void commandFailed(CommandFailedEvent event) {
        String name = event.getCommandName();
        if (ALLOWED.contains(name)) {
            LOG.warn(
                "mongo_command_failed command={} category={}",
                name,
                "DRIVER_COMMAND_FAILED"
            );
            // NEVER log event.getThrowable(), Throwable.getMessage(),
            // event.toString(), or command/filter BSON.
        }
    }
}
```

Integration:

```java
import com.mongodb.MongoClientSettings;

MongoClientSettings settings = MongoClientSettings.builder()
    .addCommandListener(new SafeMongoCommandListener())
    // Supply connections/credentials from separate secret configuration.
    .build();
```

Integrate this with real MongoDB client configs, compatible drivers, and credentials. It illustrates **minimizing data at the source**. To correlate commands with `traceId`, propagate context carefully; driver callbacks may not execute on the request thread carrying MDC. Never promote raw driver `requestId`s to global correlation IDs, as their scope and lifecycle differ.

### 10.2. Duplicate Key Errors Can Expose Values

An example error:

```text
E11000 duplicate key error collection: app.users
index: email_1 dup key: { email: "learner@company.com" }
```

**Never** write the whole message to general logs or return it to clients. Log only:

```text
db_operation_failed store=MONGODB
operation=USER_CREATE
category=DUPLICATE_KEY
indexCategory=USER_UNIQUE_ID  # from an allowlisted index mapping table
correlationId=...
```

`indexCategory` must not echo raw `index name` from exceptions if index names vary or leak schema details. When the caller is authorized and the API contract states "email already in use," return a controlled business message **without echoing the submitted email**; registration flows may also need to avoid disclosing account existence to prevent enumeration.

### 10.3. MongoDB `bulkWrite` and Change Streams

- `MongoBulkWriteException` includes per-item errors with indexes/codes and result counters. Log **errorCode category**, error count, and operation count, never `WriteModel`, exception messages, or `BsonDocument` errors.
- `BulkWriteError.getIndex()` only identifies position within the **submitted batch**. To reconcile individual records, map indexes to an `OperationRef` in a separate ledger; never log raw source payloads.
- `ChangeStreamDocument` carries `fullDocument`, `updateDescription`, and `documentKey`. Logging `event.toString()` leaks PII through change streams even when HTTP endpoints stay clean.
- Resume tokens/checkpoints are not passwords, yet they correlate stream state; log only capture/lag status and approved checkpoint references, never full BSON tokens.
- `connectionString` and `MongoClientSettings` hold credentials, options, and topology; log only application version, environment/category, or connection health.

### 10.4. When an Incident Requires Inspecting Real Documents

Use **break-glass** tools or controlled data-access workflows (tickets, justification, approvals, scoped roles, auditing, short retention). Never casually enable `log raw document for 5 minutes` in production thinking "it's only 5 minutes": even one second distributes secrets into log pipelines that cannot be purged quickly.

## 11. Redis Lettuce: Keys, Command Arguments, and URIs Can All Be Sensitive

Redis stores diverse data: access tokens, session state, rate limits, PII caches, email addresses, lock tokens, and queues. Even **key names** can contain user IDs or bearer tokens. Logs like:

```text
Redis command: GET session:eyJhbGciOi...
Redis URI: redis://:password@redis.private:6379
Redis SET progress:t1:u42:l03 {...private JSON...}
```

expose secrets or PII. Log server-defined **key namespace categories** and operation enums rather than raw `key`s or `value`s.

### 11.1. Java Lettuce: Wrapper Logging Operation Categories

```java
import io.lettuce.core.api.sync.RedisCommands;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.Optional;

final class SafeRedisCache {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeRedisCache.class);

    private final RedisCommands<String, String> commands;

    SafeRedisCache(RedisCommands<String, String> commands) {
        this.commands = commands;
    }

    Optional<String> getProgress(String cacheKey) {
        long started = System.nanoTime();
        try {
            String value = commands.get(cacheKey);

            LOG.debug(
                "redis_cache_read type={} hit={} durationMs={}",
                "PROGRESS",
                value != null,
                (System.nanoTime() - started) / 1_000_000L
            );
            return Optional.ofNullable(value);
        } catch (RuntimeException failure) {
            LOG.warn(
                "redis_cache_read_failed type={} category={}",
                "PROGRESS",
                "CACHE_BACKEND_ERROR"
            );
            // Never log failure, cacheKey, or Redis values.
            throw failure;
        }
    }
}
```

**Warning:** this method rethrows `failure` so callers decide retries/fallbacks; upper layers **must also refrain from logging the raw exception**. `cacheKey` passes to Redis without ever entering logs. If per-user impact tracking is required, generate policy-governed pseudonymous IDs—never log full keys, especially token-bearing keys.

### 11.2. `MONITOR` and Debug Wire/Protocol Logs

Redis `MONITOR` streams incoming commands along with arguments in many cases. It is a powerful diagnostic tool with major data-leak risk; never run it as a continuous production log collector. Similarly, enabling verbose Lettuce/Netty protocol tracing emits far more data than application loggers. Enable only under restricted approval, verify captured data types, and disable immediately after the approved investigation.

### 11.3. Cache TTL/Eviction Events and Keyspace Notifications

Redis `expired`/`evicted` keyspace notifications **broadcast key names**. If keys hold session tokens or user emails, subscriber logs, Pub/Sub proxies, and alerts can leak them. Design keys with **opaque identifiers** instead of tokens/PII, and never log key events verbatim. Notifications are best-effort Pub/Sub, unsuitable as mandatory audit trails or proof of business deletion.

### 11.4. Redis Cluster and Topology

Host/node names, slot maps, and auth details in connection errors disclose network structure. Log store enums, error categories, and durations; never expose raw URIs/IPs/topologies to API callers. Restrict detailed infrastructure telemetry to authorized SRE teams with appropriate retention.

## 12. Cassandra Java Driver: CQL, Bound Values, and Coordinator Tracing

Cassandra typically holds high-volume event data. A parameterized query looks like:

```cql
SELECT event_id, lesson_id, status
FROM learning_activity
WHERE tenant_id = ? AND user_id = ?
LIMIT ?;
```

This is the **right direction** for parameter binding, yet it does not make `statement.toString()` automatically safe to log: statements may still embed literals elsewhere, statement metadata carries keyspace/table names, and drivers/tracing layers can record cluster details alongside failures.

### 12.1. Never Build CQL by String Concatenation

```java
// AVOID: risks injection and embeds PII inside query text.
String cql = "SELECT * FROM activity WHERE email = '"
    + learnerEmail + "'";

// PREFER: fixed query definition with bound parameters.
var prepared = session.prepare(
    "SELECT event_id, status FROM learning_activity " +
    "WHERE tenant_id = ? AND user_id = ? LIMIT ?"
);
var bound = prepared.bind(tenantId, userId, 50);
```

`session` is a Cassandra Java Driver `CqlSession`. Schema setup, imports, and error handling are omitted; bound `LIMIT` support depends on CQL/driver version—verify compatibility. Separating structure from values **does not** prevent the driver from logging bound values if debug options are turned on.

### 12.2. `RequestTracker` and Request/Driver Logs

Java Driver 4.x provides request-tracking/tracing APIs and logging configs. When writing a custom `RequestTracker` or driver interceptor:

- Emit only allowlisted `operationType`, duration, attempts, consistency level enum, and normalized error categories.
- Avoid `statement.getQuery()`, `bound.getValues()`, `executionInfo.toString()`, node addresses, and unvetted exception messages.
- Watch out for query warnings and coordinator details in traces; if stored separately, restrict access.
- Never log raw `pagingState` if it acts as an access/replay token in your app; never treat it as user authentication.
- Never dump entire `Row` or `UDT` objects into logs when schemas contain profiles, sessions, or audit events.

**Driver-level tracing** in Cassandra provides deep execution detail, yet must be restricted to targeted investigations with awareness of what the server stores; never enable full tracing on all production queries assuming zero cost or risk.

### 12.3. Never Log LWT Conflict Values

An `IF version = ?` (lightweight transaction/conditional update) can return `wasApplied=false` along with current row values depending on the query/API. Those values may belong to another user or reflect updated state. Log `OPTIMISTIC_CONFLICT` and the operation category, never the full current row. Return current data to callers only when authorized and required by contract—never let diagnostic paths bypass authentication.

### 12.4. Timeouts/Unavailable Differ from Invalid Queries

Classify Cassandra failures into categories:

```text
READ_TIMEOUT
WRITE_TIMEOUT
UNAVAILABLE
OVERLOADED
INVALID_QUERY
UNAUTHORIZED
OPTIMISTIC_CONFLICT
UNKNOWN_OUTCOME
```

A write timeout may mean **some replicas applied the write** while the coordinator/client missed the CL deadline. Never trade data safety for debugging by logging raw statements; log `eventId` or policy-approved pseudonyms, consistency level, retry count, and trace/correlation ID. Never blindly retry counter increments when duplicate side effects could result.

## 13. Neo4j Java Driver: Cypher and Parameters Can Leak Data

Graph queries often include sensitive IDs:

```cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
      -[r:COMPLETED]->(l:Lesson)
RETURN l.lessonId, r.completedAt
```

`$tenantId` and `$userId` are parameters. Binding prevents concatenation and mitigates query injection, **yet parameter maps must never be logged**:

```java
// AVOID:
logger.debug("Cypher={} params={}", cypher, params);
```

Even with fixed Cypher text, `params` can hold user IDs, descriptive text, tokens, PII properties, or large maps with unclassified keys.

### 13.1. Neo4j Driver: Tag Transactions with Business Labels

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

final class SafeGraphReader {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeGraphReader.class);

    private final Driver driver;

    SafeGraphReader(Driver driver) {
        this.driver = driver;
    }

    long countCompletedLessons(String tenantId, String userId) {
        long started = System.nanoTime();

        try (Session session = driver.session()) {
            long count = session.executeRead(tx -> tx.run("""
                MATCH (u:User {
                  tenantId: $tenantId,
                  userId: $userId
                })-[r:COMPLETED]->(l:Lesson)
                RETURN count(r) AS total
                """, Values.parameters(
                    "tenantId", tenantId,
                    "userId", userId
                )
            ).single().get("total").asLong());

            LOG.debug(
                "neo4j_read_completed operation={} durationMs={}",
                "COMPLETED_LESSON_COUNT",
                (System.nanoTime() - started) / 1_000_000L
            );
            return count;
        } catch (RuntimeException failure) {
            LOG.warn(
                "neo4j_read_failed operation={} category={}",
                "COMPLETED_LESSON_COUNT",
                "GRAPH_BACKEND_ERROR"
            );
            throw failure;
        }
    }
}
```

`single()` requires the query to yield exactly one record, matching `RETURN count(r)`. Never log `tenantId`/`userId`/`Values.parameters` or raw `failure`. Scope `Session` lifecycles properly while reusing `Driver` across the application lifecycle.

### 13.2. Neo4j Debug Logging and Server Query Logs

Beyond application loggers, Neo4j has **server query logging**, transaction/query diagnostics, and driver-level logging whose verbosity varies by version. Check:

- Do query logs capture literal user values?
- Is parameter logging enabled?
- Do slow-query logs record parameters or explain plans containing identifiers?
- Do driver logs print `neo4j+s://...` URIs, tokens, or topologies?
- Do query errors include Cypher text or parameter details?

Never grep Java logs for `password` and declare victory if Neo4j server logs still record parameter maps. Enable deep diagnostics only in synthetic/sanitized environments or under approved workflows with dedicated retention and access control.

### 13.3. Avoid Putting Learner Data in `Query` Metadata or Bookmark Logs

Transaction metadata and bookmarks support coordination and diagnostics, not learner profiles. For tracing, use random correlation IDs or policy-governed reference codes; bookmarks carry specific semantics and should not leak into public error responses. Neo4j graphs can reveal sensitive linked IDs/labels even from query patterns alone.

## 14. Secondary Paths: DynamoDB, HTTP SDKs, Search Indexes, and Queues

While centered on MongoDB/Redis/Cassandra/Neo4j, NoSQL architectures often integrate DynamoDB, search engines, and event streaming, introducing new surfaces:

| System | Leak-Prone Data | Recommendation |
| --- | --- | --- |
| DynamoDB | `Item`, `ExpressionAttributeValues`, partition/sort keys, `LastEvaluatedKey` | Never log raw request/response objects or SDK wire/debug logs; log operation categories |
| Elasticsearch/OpenSearch | Query DSL with term filters/PII, indexed documents, script params | Never log query JSON or hit `_source`; log query type/latency |
| Kafka | Message keys/values, headers, DLQ payloads, connector error details | Log topic/partition/offset per policy, never full messages |
| HTTP clients | `Authorization` headers, bodies, signed URLs, redirect targets | Restrict request/response logging; audit interceptors |
| Cloud SDKs | Credentials/proxy URLs, service exception messages, raw payloads | Classify status/error codes server-side; never log SDK objects |
| Vector DB/LLM retrieval | Prompts, query text, embeddings, chunks, source contents | Never log raw prompts/embeddings; restrict AI instrumentation traces |
| Message brokers | Retries, DLQs, dead-letter reasons carrying original payloads | Log pseudonymous `eventId`/category; secure DLQs like primary data stores |

For example, DynamoDB `ConditionalCheckFailedException` can be logged as an error category, yet raw exceptions or SDK debug logs may carry request context. For Kafka `ProducerRecord.toString()` or `ConsumerRecord.value()`, never log raw serialized events containing profiles. **A DLQ is not automatically safe just because it exists for debugging**—it is a real data store needing its own permissions and retention.

## 15. OpenTelemetry Distributed Tracing: Spans Are Not Request Dumps

Tracing visualizes the journey:

```text
HTTP GET /learners/{learner}/progress
  -> MongoDB find progress
  -> Redis GET progress cache
  -> Neo4j read prerequisites
  -> HTTP 503
```

Traces can capture each span's duration, outcome, and target system **without** storing learner IDs, request bodies, query values, connection passwords, or response data.

### 15.1. Selecting Span Attributes by Allowlist

| Attribute | Safe to Use? | Notes |
| --- | --- | --- |
| `db.system.name=mongodb` | Usually yes | Store family, low cardinality |
| `app.operation=PROGRESS_LOOKUP` | Yes, if operation is an enum | Never use raw query text as names |
| `app.error_category=TIMEOUT` | Yes | From server-side enum |
| `http.request.method=GET` | Yes | Never log all request headers |
| `http.route=/learners/{id}/progress` | Yes | Template without real IDs |
| `http.response.status_code=503` | Yes | Contains no body |
| `db.query.text` / `db.statement` | **Risky** | May contain raw queries/literals; inspect instrumentation/version and drop when needed |
| `db.query.parameter.*` | **No** in general telemetry | May hold PII/secrets |
| `url.full` / raw path | Avoid or sanitize | May contain tokens/query strings/user IDs |
| `http.request.header.authorization` | **No** | Bearer/API keys |
| `enduser.id` / `user.id` | Only if policy allows with pseudonymization | Potential PII/high cardinality |
| `exception.message` / `exception.stacktrace` | **High risk** | May contain queries, URLs, credentials, or PII |
| `server.address`/peer address | Depends on infra classification | Can disclose internal topology |

**Version note:** OpenTelemetry Semantic Convention attribute names and auto-instrumentation behaviors change across versions. Some agents redact certain values by default, yet **never assume every agent and version is safe**. Inspect actual exported spans—especially error spans—whenever upgrading drivers/agents or enabling body/statement capture.

### 15.2. Java OpenTelemetry API: Set Only Safe Attributes

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;

final class SafeSpanEvents {
    static void mongoTimeout() {
        Span span = Span.current();

        span.setAttribute("db.system.name", "mongodb");
        span.setAttribute(
            "app.db.operation", "PROGRESS_LOOKUP");

        span.setAttribute(
            "app.db.error_category", "TIMEOUT");
        span.setStatus(StatusCode.ERROR);

        span.addEvent(
            "database_operation_failed",
            Attributes.of(
                AttributeKey.stringKey("app.error_category"),
                "TIMEOUT"
            )
        );
    }
}
```

This snippet intentionally **omits `span.recordException(throwable)`**, because recording exceptions can attach messages/stack traces containing sensitive data to span events. If frameworks/APM agents auto-capture exceptions, review and configure capture policies accordingly. `Span.current()` reads the active context; async callbacks require proper propagation so spans stay accurate.

**Never pass** `Throwable.getMessage()` as `StatusCode.ERROR` description or a span attribute. Setting status code and failure category suffices for most dashboards; deeper diagnostics belong in separate restricted workflows.

### 15.3. `tracestate` and `baggage` Propagate Broadly

Trace contexts travel across HTTP/gRPC/message headers among services. Baggage is designed to carry key-values through distributed contexts, propagating into many downstream services and APM exporters. Never put emails, `tenantSecret`, Authorization headers, refresh tokens, or document payloads into baggage. At external trust boundaries, allowlist or strip untrusted baggage keys; never treat client baggage as authorization data.

### 15.4. Sampling Is Not Redaction

"Sampling only 1% of traces" does not stop secret leaks. Every sampled trace can still capture a full token. Sampling reduces **data volume**, not the sensitivity of individual records. Redact/minimize before capture; sample afterward for cost/performance.

### 15.5. HTTP Routes, Database Operations, and Span Names

Span names should be generic labels such as `GET /learners/{id}/progress` or `MongoDB PROGRESS_LOOKUP`, never `GET /learners/alice@example.com` or `find({email:"..."})`. A span name containing a real ID leaks data even if all attributes are scrubbed.

## 16. Metrics: High-Cardinality Labels Cost Money and Leak Data

Some teams avoid logging raw user IDs only to place them into metric labels:

```text
db_query_failures_total{
  store="mongodb",
  tenant_id="t1",
  user_id="u42",
  email="learner@company.com",
  error="duplicate key {email: ...}"
}
```

This causes three problems: leaking PII, **cardinality explosion** across users/requests, and library-generated `error` values varying with input data. Metrics should contain only bounded dimensions:

```text
db_query_failures_total{
  store="mongodb",
  operation="PROGRESS_UPSERT",
  error_category="DUPLICATE_KEY"
}
```

### 16.1. OpenTelemetry Java Metrics: Enum-Derived Labels

```java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

final class SafeDbMetrics {
    private final LongCounter failures;

    SafeDbMetrics(Meter meter) {
        this.failures = meter
            .counterBuilder("app.db.operation.failures")
            .setUnit("{failure}")
            .build();
    }

    void recordFailure(
            StoreKind store,
            DbOperationKind operation,
            FailureCategory category) {

        failures.add(1, Attributes.builder()
            .put("db.system", store.name())
            .put("app.operation", operation.name())
            .put("app.error_category", category.name())
            .build());
    }
}
```

All three enums have bounded cardinalities controlled by the app. **Never** add `learnerId` or raw query strings to "debug per user" in metrics. When linking exemplars to traces, ensure exporters/backends enforce trace access policies—never treat exemplars as permission to read private data.

### 16.2. Even HMAC IDs Should Not Default into Metric Labels

An HMAC reference hides the raw ID yet still produces **one unique value per user**. Putting it in metric labels still causes high cardinality and behavioral tracking. HMAC belongs in **restricted audit/correlation logs** with explicit purpose, not time-series metric tags.

### 16.3. When Tenant-Level Analysis Is Needed

SRE dashboards may need to identify impacted tenants. Prefer:

- Aggregate metrics by store/operation/error class.
- Tenant-specific reports in an analytics system with **dedicated RBAC and retention** when needed.
- Bounded tenant cohorts like `SMALL/MEDIUM/LARGE` assigned server-side from trusted sources without disclosing identities.
- On-call drill-down via authorized traces/logs rather than attaching every tenant ID to Prometheus labels.

## 17. Collectors, Exporters, and Log Storage: Bad Data Gets Copied Repeatedly

Even if the application omits PII from logs, driver agents, proxies, or collectors can generate/copy other payloads. Examine the full pipeline:

```mermaid
flowchart LR
    A["Java app / driver / proxy"] --> C["OTel / log collector"]
    C --> F["Filter / redaction processor"]
    F --> X["Telemetry exporter"]
    X --> S["Log/Trace backend"]
    S --> D["Dashboards/alerts"]
    S --> E["Exports, archives, backups"]
    E --> R["Retention / deletion workflow"]
```

**Key insight:** once the source transmits a raw secret over the network to a collector, a downstream filter **cannot undo that transmission**. If the collector writes debug buffers or error logs before its processor runs, secrets leak inside the collector itself. **Sanitizing at the source** is the first line of defense; collectors provide defense in depth.

### 17.1. Example OTel Collector Transform Config Dropping Risky Attributes

Illustrative OTTL/transform processor syntax; verify against your **exact OpenTelemetry Collector version** and pipeline processor ordering:

```yaml
processors:
  transform/sanitize:
    error_mode: ignore
    trace_statements:
      - context: span
        statements:
          - delete_key(attributes, "db.query.text")
          - delete_key(attributes, "db.statement")
          - delete_key(attributes, "url.full")
          - delete_key(attributes, "http.request.header.authorization")
          - delete_key(attributes, "exception.message")
          - delete_key(attributes, "exception.stacktrace")
```

This is **not a complete collector config**: it omits receivers, exporters, and service pipelines, and does not prove attributes, log records, or baggage are all handled. `error_mode: ignore` can swallow transform failures, so **test actual outputs** and alert if sanitization breaks. Never treat this alone as proof of zero secrets: raw user data can still appear in `span.name`, custom attributes, events, logs, resource attributes, headers, or metric labels.

### 17.2. Processor Ordering Matters Critically

If an exporter dispatches raw copies **before** the sanitize processor, the config exists without protecting that leak path. Audit every logs/traces/metrics pipeline:

1. Which sources feed each receiver?
2. Does sanitization/allowlisting run before every exporter?
3. Do any routes or exporters bypass the sanitizer?
4. Do connector retry queues or file buffers persist raw data?
5. Do collector self-logs print payloads on parse/export errors?
6. Do backups/archives enforce the same policy?

A dashboard hiding a `token` field does not remove that secret from tracing indexes, log archives, or DLQs holding raw copies.

### 17.3. TLS, RBAC, Encryption at Rest, and Retention

- Protect traffic agent → collector → backend with TLS/mTLS where appropriate; restrict collector endpoint reachability.
- Enforce RBAC by function, environment, and tenant; limit production logs to those with operational need.
- Encrypt stored telemetry per policy with separated key management and decryption privileges.
- Bound retention for logs/traces/metrics to actual purpose—never retain indefinitely "just in case we need to debug."
- Audit who searches, exports, or alters retention configs; restrict bulk exports, downloads, and ticket forwarding.
- When policy mandates data deletion, cover indexes, object storage, archives, snapshots, and third-party processors.
- Restrict publicly shared dashboard links and alert webhooks posting into overly broad chat channels.

### 17.4. Multi-Tenant Log Isolation

An application may serve multiple tenants on one cluster. Log search backends must prevent tenant A's support staff from viewing logs carrying tenant B metadata. Separate indexes/namespaces/roles appropriately or provide server-filtered portals. **Never let users pass `tenantId` in a log-search query and treat it as authorization.**

## 18. Audit Logs vs. Operational Logs: Who Did What Does Not Mean Logging All Data

Operational logs answer "where did the system fail?". **Audit logs** answer "who performed a sensitive action, when, affecting what, and was it authorized?". Audits may need actor/target identities for accountability and investigation, yet require **higher classification and protection** rather than mixing into debug logs.

| Operational Logging | Audit Logging |
| --- | --- |
| Store/operation/status/latency | Actor reference, action, target, authorization decision |
| Sampling or aggregation often acceptable | Must be complete per audit policy |
| Shorter retention per operational need | Retention governed by compliance/governance obligations |
| SREs inspect for operations | Security/compliance/owners with defined access |
| Contains zero payloads/secrets | Minimized data sufficient to prove the action |
| Deletable with telemetry lifecycle | May require integrity/audit-chain protection per policy |

### 18.1. Auditable Yet Minimal Audit Events

```json
{
  "eventType": "ACCESS_DENIED",
  "actorRef": "pseudonymous-ref",
  "targetRef": "pseudonymous-target",
  "resourceType": "LEARNING_PROGRESS",
  "action": "READ",
  "decision": "DENY",
  "policyVersion": "access-policy-4",
  "occurredAt": "2026-11-29T08:13:00Z",
  "correlationId": "server-generated-random-id"
}
```

Never add raw `Authorization` tokens, passwords, or progress payloads into audits merely because the audit system is access-controlled. `ACCESS_DENIED` events need sufficient audit context while avoiding leaking the very data access was denied to protect.

### 18.2. Integrity and Tamper Resistance

Audits may require append-only/WORM storage, write privileges separated from delete privileges, consistent timestamps, managed-key checksums/hash chains, and tamper protection. Assurance depends on infrastructure and requirements—**never** achieved merely by writing a JSON file. Private logs cannot guarantee source authenticity if actors can forge events.

### 18.3. "Enabling Temporary Debug" Is Also a Collection-Privilege Change

Enabling verbose query logging requires explicit approval, narrow tenant/request scope, automatic expiration, redaction/synthetic-data policies, config-change auditing, and cleanup plans for captured data. Never expose a caller-togglable feature flag that dumps request bodies or driver parameters for all users.

## 19. Log Injection, Format Strings, and Untrusted Data

Beyond leaking secrets, logs can suffer **content spoofing**. A user-supplied field:

```text
lessonTitle = "Java\n2026-11-29 ERROR user=admin action=deleted"
```

If the app logs `"lessonTitle=" + lessonTitle` to a text file, the newline forges a second log line that misleads investigators. Likewise, raw tabs/control chars, escape sequences, and JSON fragments can break parsers or inject fake fields depending on the collector.

### 19.1. Priority Mitigations

1. Never log arbitrary input unless genuinely required.
2. When logging an approved value is mandatory, use **structured JSON serialization** with standard control-character escaping.
3. Validate length, encoding, and character sets at appropriate entry points.
4. Never build log messages from user-supplied format strings.
5. Never let users choose `eventName`, `severity`, `traceId`, or `sourceService` in trusted events.
6. Test log parsers with CR/LF, tabs, Unicode, JSON injection, and quote-heavy strings.
7. Never embed raw `exception.toString()` in structured metadata, as exceptions can carry user input.

### 19.2. Incorrect and Proper Examples

```java
// Incorrect: queryText is untrusted input, may carry newlines/PII.
logger.info("Learner searched for " + queryText);

// Insufficient: SLF4J placeholders do not make PII safe.
logger.info("Learner searched for {}", queryText);

// Better: record only permitted metadata.
logger.info(
    "search_completed operation={} queryLengthBucket={} results={}",
    "KNOWLEDGE_SEARCH",
    "100-499",
    12
);
```

SLF4J parameterization helps formatting and performance, yet **is not a redaction technique**. If a sensitive value is passed to the logger, it still gets emitted.

## 20. Crash Reports, Heap Dumps, Profiling, and APM Snapshots

Even with spotless application logs, **heap dumps**, `jstack`/thread diagnostics, core dumps, error-reporting snapshots, and profilers can contain:

- Tokens and passwords as in-memory strings.
- MongoDB/Redis/Cassandra connection credentials.
- Request bodies, cookies, query parameters, session values.
- Neo4j/CQL/MongoDB bound data and cursor results.
- Encryption keys, cached document contents, and PII.

**Never treat crash dumps as public telemetry.** Enforce strict access controls, encryption, short retention, production/test separation, and policy-driven deletion. APM vendor features like "capture local variables" or "request body capture" must be treated as high-risk data collection requiring dedicated review.

### 20.1. Automatic Exception Capture

Sentry, OpenTelemetry, APM SDKs, and web frameworks can auto-capture exception messages, stack traces, request URLs, headers, and "user context." Configure:

- Disable or strip request bodies and auth headers at the SDK.
- Verify `beforeSend`/scrubber/hooks per exact SDK version.
- Never send raw user IDs/emails unless permitted by policy.
- Redact exception messages/stack traces before export where feasible; prefer category-only reporting for sensitive DB errors.
- Inspect actual error events in the backend after config changes rather than trusting config files alone.

### 20.2. Never Store Secrets in Thread Names or Exception Wrappers

Developers sometimes call `Thread.currentThread().setName("user-"+email)` or throw `new IllegalStateException("Failed for " + token)`. Even when loggers avoid `exception.getMessage()`, thread dumps and monitoring agents still collect those strings. Thread names and exception messages are data egress paths, not "internal-only" zones.

## 21. Production Configuration: Minimal by Default, Controlled Expansion

To protect production, enforce policies **preventing accidental verbose logging**. An illustrative Spring Boot YAML baseline:

```yaml
# Example Spring Boot config; verify exact logger names per driver version.
logging:
  level:
    root: INFO
    org.mongodb.driver.protocol.command: WARN
    io.lettuce.core.protocol: WARN
    com.datastax.oss.driver: WARN
    org.neo4j.driver: WARN

server:
  error:
    include-exception: false
    include-message: never
    include-binding-errors: never
    include-stacktrace: never
```

**Never treat this config as proof of zero leaks.** Logger categories and driver options vary by version; logs from gateways, JDBC clients, OpenTelemetry agents, APM SDKs, Spring Security, ORM/SQL logging, proxies, and Cloud SDKs take separate paths. Spring Boot `server.error.*` mainly governs default error handling and does not fix a custom `@RestControllerAdvice` that returns raw exceptions. Test **actual responses** and real destinations.

### 21.1. High-Risk Changes Requiring Review

| Change | Risk | Control |
| --- | --- | --- |
| Setting root/driver log level to `TRACE` | Queries, parameters, protocol frames, and errors surface | Review + test with canary secrets |
| Enabling APM `http-body capture` | Records credentials and PII from requests/responses | Disable by default; allow only on synthetic data |
| Logging `exception.getMessage()` for "easy debugging" | Exceptions can hold queries/values/URIs | Error category allowlists |
| Logging entire `MDC`/`Baggage` | May carry user/tenant/auth context | Emit allowlisted keys only |
| Mongo `CommandListener` logging `getCommand()` | Leaks filters/documents | Log only `commandName`/timing |
| Redis `MONITOR` | Leaks keys and arguments | Never run continuously in production |
| Neo4j server query parameter logs | Leaks Cypher params | Disable/restrict per version |
| Cassandra request tracing on all commands | Leaks query metadata, adds overhead | Targeted sampling + data review |
| Shipping telemetry to a new vendor | Changes data scope/retention | Review access, processors, and contracts |
| Adding `userId` metric label | High cardinality + PII | Lint/tag allowlists in instrumentation |

### 21.2. Sparse Debug Logs Are No Excuse for Breaking Policy

For hard bugs, improve **safe telemetry precision** before capturing sensitive payloads:

- Record `operation enum` and outcome category at each stage.
- Record `db timeout budget`, pool waits, retries, batch sizes, and write concern/consistency enums.
- Record `request schemaVersion`, command type, and field/byte counts instead of field values.
- Correlate components via trace/correlation IDs.
- Maintain counters for validation failures, duplicate keys, stale versions, and policy rejections.
- Build synthetic-data environments **matching production distributions** to reproduce plans/latency.
- When real data is strictly necessary, run tightly scoped, approved, access-controlled, audited, and short-retention investigations.

## 22. Workflow When Secrets/PII Already Leaked into Logs

Never respond by **just fixing the logger and ignoring already-emitted data**. A secret written to logs may already sit in alerts, archives, support tickets, and external systems.

### 22.1. Distinct Response Steps

1. **Scope:** identify exact data types (secrets, tokens, emails, profiles), time window, services, sinks, affected tenants, and who had access.
2. **Stop the leak:** deploy config/code changes stopping capture so workers stop emitting secrets.
3. **Neutralize abuse:** for leaked credentials/tokens, coordinate with owners to **revoke/rotate** or invalidate in the authoritative system immediately—never wait until logs finish purging.
4. **Locate copies:** check collector buffers, log indexes, traces, metrics/exemplars, exports, alert webhooks, tickets, backups, DLQs, and vendor retention.
5. **Contain:** restrict read/export permissions, disable public shares/links, and follow organizational incident procedures.
6. **Purge/retention:** delete or apply cleanup policies where supported while respecting legal holds and regulations; document backup limitations.
7. **Assess impact:** who accessed the data, for how long, any signs of abuse, and what notification/investigation duties apply?
8. **Prevent recurrence:** add canary + denylist/allowlist tests, review instrumentation, CI checks, and approval gates.
9. **Audit:** document evidence and remediation in secure channels—**never** paste leaked secrets into incident tickets or emails.
10. **Verify:** replay scenarios with synthetic canaries and confirm sinks receive none.

### 22.2. Never Claim "All Deleted" When Copies Remain

Deleting an entry from a log search UI does not prove it was purged from object storage, replicas, immutable archives, or alert backends. Incident reports must state **verified scope, potential propagation points, and technical limits**. For personal data/secrets, escalate notification decisions to security/privacy teams per policy rather than guessing legal obligations from code.

### 22.3. Canary Secrets to Catch Leaks Before Real Incidents

In test/staging, use **deliberately unique synthetic strings** such as:

```text
TEST-DO-NOT-LOG-SECRET-7af8c3
TEST-EMAIL-DO-NOT-LOG@example.invalid
TEST-REDIS-KEY-WITH-PII-5f8d
```

Pass them through HTTP headers, bodies, MongoDB filters, Redis keys, Cassandra binds, Neo4j params, and synthetic exceptions. Then scan **all test sinks**: application logs, trace exports, collector logs, error responses, and metric labels. Canaries are not real secrets, yet finding them in any sink proves logging/capture violates policy.

## 23. Automated Testing: Proving Data Never Leaks into Logs, Errors, or Traces

A security test must not assert only "HTTP returned 500." It must assert **no sensitive values appear in any observability outputs**.

### 23.1. JUnit 5 + Logback `ListAppender`: Testing the Safe Logger

Assuming tests use Logback Classic as the SLF4J backend:

```java
import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.*;

class SafeDatabaseLoggerTest {
    @Test
    void safeDiagnosticDoesNotContainSyntheticSecret() {
        Logger target = (Logger) LoggerFactory.getLogger(
            SafeDatabaseLogger.class);

        ListAppender<ILoggingEvent> sink = new ListAppender<>();
        sink.start();
        target.addAppender(sink);

        try {
            // Secret may exist in the driver exception,
            // yet the logger never receives that exception.
            String secret = "TEST-DO-NOT-LOG-SECRET-7af8c3";
            IllegalStateException driverFailure =
                new IllegalStateException(
                    "duplicate key token=" + secret);

            SafeDbDiagnostic d = new SafeDbDiagnostic(
                StoreKind.MONGODB,
                DbOperationKind.PROGRESS_UPSERT,
                FailureCategory.DUPLICATE_KEY,
                1,
                23,
                "73595d7c-c7bf-44ac-b92e-4cdfb3c78fd7"
            );

            // Call only the structured safe logging API.
            SafeDatabaseLogger.failed(d);

            String output = sink.list.stream()
                .map(ILoggingEvent::getFormattedMessage)
                .collect(Collectors.joining("\\n"));

            assertFalse(output.contains(secret));
            assertFalse(output.contains("duplicate key token="));
            assertFalse(output.contains("learner@company.com"));
            assertTrue(output.contains("DUPLICATE_KEY"));
        } finally {
            target.detachAppender(sink);
            sink.stop();
        }
    }
}
```

**Test limitation:** this proves **one callsite** emits no secret via `SafeDatabaseLogger`; `driverFailure` was intentionally created and never passed to the logger. It **does not** prove auto-instrumentation, driver loggers, or server logs are clean. Combine with integration tests triggering real errors and capturing test-level telemetry exporters; never claim system-wide leak immunity from a single unit test.

In parallel test suites, avoid unisolated shared appenders; use dedicated loggers/fixtures or synchronization. Never run tests against production logs holding real data.

### 23.2. Property-Based / Parameterized Tests for Nested JSON

Build synthetic payloads placing secrets in multiple locations:

```json
{
  "password": "TEST-SECRET-1",
  "authorization": "Bearer TEST-SECRET-2",
  "profile": {
    "contact": {
      "email": "test-user@example.invalid",
      "phone": "000-000-0000"
    }
  },
  "filter": {
    "email": "test-user@example.invalid"
  },
  "query": "MATCH (n {token: 'TEST-SECRET-3'})",
  "uri": "redis://:TEST-SECRET-4@localhost:6379"
}
```

Exercise paths prone to logging: validation errors, DB write errors, retry exceptions, 4xx/5xx responses, and change streams. Assert none of the canary strings appear in **logs, traces, metric labels, or HTTP error bodies**. Compliance programs may add token/PII pattern scanners, though scanners never replace allowlists and empirical verification.

### 23.3. Testing Driver Errors with Synthetic Sensitive Data

| Store/Path | How to Trigger Error in Test | Must Verify |
| --- | --- | --- |
| MongoDB duplicate key | Two docs with identical synthetic unique email | `E11000` mapped to category; duplicate value absent from logs/API |
| MongoDB command monitoring | `find` filtering on synthetic `email` | `CommandListener` logs no BSON filter |
| Redis timeout | Key containing synthetic token, unresponsive backend | Logs omit key/URI/command value |
| Redis keyspace notifications | `expired` event with synthetic key | Subscriber logs no key |
| Cassandra invalid CQL | Value containing synthetic canary | Logs record only `INVALID_QUERY`, no raw CQL/params |
| Cassandra LWT conflict | Current row holds synthetic secret | Logs omit current row |
| Neo4j syntax/constraint error | Cypher params contain synthetic email | Logs omit params and exception message |
| DynamoDB condition failure | `ExpressionAttributeValues` holds synthetic data | SDK request object never logged |
| HTTP validation | Body holds synthetic password, invalid format | Problem response never echoes value |
| HTTP auth failure | Authorization Bearer canary | Proxy/Java/APM logs no token |
| OTel trace capture | Instrumentation running query with canary | Spans/events omit raw `db.query.text`/exceptions |
| Error reporting SDK | Throw exception carrying canary in message | Error event strips or blocks sensitive capture |
| Kafka DLQ | Event holding synthetic profile | Logging/alert paths never print DLQ payload |
| Crash dump exercise | Memory holds synthetic secret | Dumps inaccessible publicly, restricted permissions/retention |

### 23.4. Testing Log Injection

```text
Input:
  "learning\n2026-11-29 ERROR user=admin secret=TEST-SECRET"

Expected:
  No raw input value in operational logs.
  If an approved field must be logged, JSON escaping preserves
  one structured event instead of fabricating a second log line.
```

Testing only for `secret` without verifying parser/serialization can miss newline injection. Verify structured layouts, delimiters, and downstream transformations.

### 23.5. Testing Trace Propagation and Context Leaks

Run two concurrent requests A and B across a thread pool or WebFlux. Assert A's `correlationId` never appears in B's logs, MDC clears properly, and A's `baggage` never leaks onto B. Test async callbacks, retries, and thread reuse—not just synchronous happy paths.

## 24. Typical Case Study: Multi-Store Progress Write Failure

Suppose a client calls:

```http
POST /api/progress
Authorization: Bearer TEST-DO-NOT-LOG-SECRET-7af8c3
Content-Type: application/json

{
  "tenantId": "t1",
  "learnerEmail": "test-user@example.invalid",
  "lessonId": "l03",
  "comment": "Private information",
  "completed": true
}
```

Java processes:

1. Authenticates and derives tenant from security context, **never trusting body `tenantId` for authorization**.
2. Executes MongoDB `UpdateOne` with unique key/optimistic version.
3. Invalidates the formatted Redis cache key without logging raw keys/values.
4. Syncs Neo4j completion relationships via outbox/consumer.
5. A MongoDB error message includes `learnerEmail` and index name; logging the raw exception leaks PII.
6. A retry times out with unknown outcome; the API uses request/operation IDs to reconcile rather than printing raw payloads.

### 24.1. Example Unsafe Response

```json
{
  "status": 500,
  "message": "E11000 duplicate key { email: 'test-user@example.invalid' }",
  "query": "{learnerEmail: 'test-user@example.invalid'}",
  "connection": "mongodb://user:password@db.internal:27017",
  "stackTrace": "com.mongodb... full exception ..."
}
```

This is an **anti-example never to deploy**: it exposes email, password, query, topology, and stack trace. Similarly, logging `"Mongo failure: " + exception` ships all of it to log search systems.

### 24.2. Example Safe Contract Response

```json
{
  "type": "about:blank",
  "title": "Unable to complete request",
  "status": 503,
  "detail": "Service temporarily unavailable.",
  "referenceId": "73595d7c-c7bf-44ac-b92e-4cdfb3c78fd7"
}
```

`503` illustrates a **temporarily unavailable backend**. On verified duplicate/optimistic conflicts, return `409` with a safe message; if a write ran and lost its ACK, respond per the unknown-outcome contract instead of claiming "not saved" when uncertain.

### 24.3. Corresponding Safe Logs and Traces

```text
INFO http_request_completed
  route=POST /api/progress
  status=503
  durationMs=251
  correlationId=73595d7c-c7bf-44ac-b92e-4cdfb3c78fd7

WARN db_operation_failed
  store=MONGODB
  operation=PROGRESS_UPSERT
  errorCategory=UNKNOWN_OUTCOME
  attempt=2
  durationMs=210
  correlationId=73595d7c-c7bf-44ac-b92e-4cdfb3c78fd7

DEBUG redis_cache_invalidated
  type=PROGRESS
  outcome=NOT_ATTEMPTED

TRACE:
  http.route=POST /api/progress
  app.db.operation=PROGRESS_UPSERT
  app.db.error_category=TIMEOUT
  status=ERROR
```

In real systems, Redis outcome codes must reflect executed steps accurately; use `NOT_ATTEMPTED` only if invalidation did not run, never as a default. Omit `tenantId`, `learnerEmail`, comments, and raw Redis keys from general telemetry. Operations uses correlation IDs and error categories to triage; authorized data inspection goes through permissioned channels.

### 24.4. Trade-Offs of Reducing Logs

Omitting raw queries/payloads can make root-cause analysis harder in some cases. Instead of abandoning policy, improve reproducibility via:

- Trace durations, span outcomes, and query plans in synthetic-data environments.
- Schema versions, model/driver versions, and fixed query template IDs.
- Pool saturation, retry, network/reset, and write-concern statistics.
- Access-restricted idempotency/operation ledgers with minimal PII.
- Canary tests and synthetic datasets matching real distributions/indexes.
- Break-glass procedures when viewing an actual authorized record is essential.

## 25. Hands-On Exercise: Designing a Telemetry Policy for a Java–NoSQL Service

A team operates a learning application:

- MongoDB stores learner profiles, progress, and outbox events.
- Redis stores caches, sessions, and rate-limit counters.
- Cassandra stores activity history per tenant/user.
- Neo4j stores relationships across learners, lessons, and skills.
- OpenTelemetry Java instrumentation exports logs/traces/metrics to a collector.
- An API gateway and APM vendor capture errors and latency.
- A support team has limited lookup rights to resolve tickets.

Incidents observed:

**A.** A developer added `logger.error("Error", exception)` in a MongoDB `E11000` handler; the exception message contained `learnerEmail`.

**B.** While investigating a Redis timeout, an operator ran `MONITOR` with terminal capture, inadvertently saving session keys.

**C.** A Cassandra query used string concatenation `"WHERE email='"+email+"'"`; the agent captured `db.query.text` on error.

**D.** Neo4j debug logging recorded Cypher parameters containing user IDs, skills, and learning data.

**E.** Enabling OpenTelemetry HTTP instrumentation put `?token=...` into `http.url` and captured `exception.stacktrace`.

**F.** The security team found a 3-week-old log archive holding a still-active production credential.

### 25.1. Questions

1. Define **secret**, **PII**, **linkable identifier**, **business-private data**, and **safe operational metadata** in this system.
2. Why should `exception.getMessage()` never go straight into API responses or logs?
3. Distinguish redaction, masking, HMAC pseudonymization, and encryption with concrete examples.
4. Why is `SHA-256(email)` insufficient to resist reversal for common emails?
5. Does an HMAC reference constitute anonymous data? Why or why not?
6. Why do parameterized SQL/CQL/Cypher queries not guarantee safe query **logs** if agents capture bound values?
7. Name at least three secret-leak points outside the application logger.
8. Design a `SafeDbDiagnostic` for a MongoDB timeout using only allowlisted fields.
9. Design an HTTP `ProblemDetail` for unavailable Redis or Neo4j without disclosing hosts, keys, or queries.
10. Why does possessing a correlation ID not entitle a client to view corresponding raw logs without authorization?
11. Where must `MDC` be cleaned up? Why are simple synchronous tests insufficient under async execution?
12. How should the app handle an incoming `X-Request-ID` containing newlines?
13. Contrast templated `http.route` with raw paths/query URLs containing PII.
14. Why can `logger.info("request={}", request)` still leak secrets despite SLF4J parameterization?
15. What can `MongoCommandStartedEvent.getCommand()` contain?
16. Which `MongoBulkWriteException` fields should be logged as categories, and which must be omitted?
17. When a driver error reports `dup key { email: ... }`, how should it map to `DUPLICATE_KEY` and what should the API return?
18. With Lettuce Redis, why can key strings also act as secrets?
19. How do Redis `MONITOR` and keyspace notifications differ from safe application logging?
20. When Cassandra LWT returns the current row on conflict, should the whole row be logged for debugging?
21. What can Neo4j `session.executeRead` emit to logs even without explicit developer logger calls?
22. Why must raw `Cypher params` never enter transaction metadata or logs?
23. If OTel spans capture `db.query.text` and `exception.stacktrace`, must they be blocked at the source or only in the collector?
24. Which attributes/events can `Span.recordException` add that require review?
25. Why does 1% trace sampling not replace redaction?
26. Beyond PII, what risk does a `db_failures{userId=...}` metric introduce?
27. When per-tenant drill-down is strictly needed, what permissioned mechanism replaces raw metric labels?
28. How do audit logs differ from operational logs in retention and integrity requirements?
29. If the app is patched while the collector still holds raw secrets in retry buffers, is remediation complete?
30. How do you test that `server.error.include-stacktrace=never` holds across all error paths?
31. Create a synthetic canary token and describe checks across gateway, logs, traces, metrics, alerts, exports, and APM.
32. Why does testing `SafeDatabaseLogger` not prove Neo4j server query logs are clean?
33. How must a canary `lessonTitle` containing newlines be handled to prevent log forging?
34. If a real password is discovered in a log archive, what are the first incident-response steps?
35. Why must leaked secrets be rotated even if logs can be deleted from the dashboard?
36. Why must heap dumps and APM snapshots be treated as sensitive assets?
37. List controls required when support teams use `referenceId` to investigate incidents.
38. Design default logger/agent settings and an approval workflow for enabling verbose diagnostics.
39. How do you verify field allowlists are not bypassed after upgrading drivers or OTel agents?
40. Demonstrate that minimized logging still provides `p99 latency`, retry counts, DB pool saturation, and unknown-write outcomes.

### 25.2. Answer Hints

- **Scenario A:** Replace logging the `Throwable` with `operation=PROGRESS_UPSERT`, `errorCategory=DUPLICATE_KEY`, and `correlationId`; API returns a controlled business message without echoing email.
- **Scenario B:** Never use Redis `MONITOR` as regular logging. Restrict access and capture windows, audit whether keys hold PII, and rotate/revoke if real tokens leaked.
- **Scenario C:** Use CQL prepared/bound parameters while configuring agents not to capture `db.query.text` with literals or bound values; inspect real exporter output.
- **Scenario D:** Log enum `GRAPH_SKILL_QUERY` and latency; lock down server query/parameter logging, access permissions, and retention.
- **Scenario E:** Stop capturing raw URLs, auth headers, and exception stacks; emit route templates, HTTP status, and server-generated refs, plus collector filtering.
- **Scenario F:** Stop the source, revoke/rotate the credential, restrict access, trace copies across logs/traces/alerts/backups, and execute incident response. Dashboard deletion alone is insufficient.
- **General principle:** Source-side allowlisted structured logging, policy-governed HMAC when correlation is needed, permission/retention/transport/storage controls, and end-to-end canary testing.
- **Testing:** Trigger driver errors per store; inspect HTTP problem bodies, Logback sinks, trace events/attributes, APM exports, gateways, metrics, DLQs, and async context propagation.

## 26. Safe Logging and Error Handling Release Checklist

Before promoting a `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` service to production, verify:

1. **Classification:** secrets, tokens, PII, business payloads, user IDs, and topology are classified?
2. **Data minimization:** the app logs no intact bodies, documents, or headers?
3. **Allowlist:** log schemas are typed; no arbitrary driver `Map<String,Object>` diagnostics emitted?
4. **No raw exceptions:** no arbitrary `Throwable`, `message`, or stack traces logged in production?
5. **Error API:** 4xx/5xx paths return only safe codes/details and correlation IDs?
6. **Validation:** input errors never echo submitted emails, passwords, or tokens?
7. **Authorization:** error details never reveal cross-tenant IDs/records or allow account enumeration?
8. **HTTP capture:** gateways, proxies, servlet filters, WebFlux, gRPC, and GraphQL log no auth headers/bodies/queries?
9. **Raw URLs:** route templates replace paths/queries carrying IDs or tokens?
10. **MDC:** correlation IDs are generated/validated, cleaned via `finally`/scopes, and properly propagated across async paths?
11. **No credentials in context:** MDC, Baggage, and `tracestate` carry zero secrets?
12. **MongoDB:** command listeners log no BSON commands, filters, or documents?
13. **MongoDB errors:** duplicate key, write concern, and bulk errors are categorized without logging values?
14. **MongoDB CDC:** Change Stream `fullDocument`/`updateDescription` are never logged raw?
15. **Redis:** no URIs, `AUTH` args, keys/values/sessions, or `MONITOR` outputs logged?
16. **Redis notifications:** keyspace events do not emit logs containing session keys?
17. **Cassandra:** prepared statements isolate bound values; driver tracing/request trackers log no CQL user values?
18. **Cassandra LWT:** current rows from conflicts are never logged without authorization?
19. **Neo4j:** Cypher parameters/transaction metadata, driver logs, and server query logs are controlled?
20. **Additional stores:** DynamoDB items/attribute values, search query DSLs, Kafka DLQs, and vector embeddings are protected?
21. **OTel spans:** attributes, query text, and exception messages verified per instrumentation version?
22. **OTel baggage:** untrusted inbound baggage cannot propagate secrets?
23. **Metrics:** labels use bounded enums, zero raw user IDs/emails/traceIds?
24. **Collectors:** all logs/traces/metrics pipelines apply sanitizers/allowlists with no exporter bypasses?
25. **Alerts:** alerts, dashboards, links, and tickets never copy raw sensitive values?
26. **Vendors:** APM/logging vendors have explicit permissions, retention, data processing, and scope contracts?
27. **Storage:** TLS, encryption at rest, RBAC, least privilege, and access auditing enforced?
28. **Retention:** logs/traces/metrics/archives/backups have proper lifecycle and deletion policies?
29. **Break-glass:** verbose debugging requires approval, bounded scope/time, and auditing?
30. **Crash data:** heap dumps, core dumps, and profiling snapshots are inaccessible to unauthorized staff?
31. **Log injection:** untrusted data cannot forge log lines or fields?
32. **HMAC references:** secret keys are protected/rotated, and pseudonyms remain managed as linkable data?
33. **Canary tests:** synthetic secrets tested across HTTP, MongoDB, Redis, Cassandra, Neo4j, and exception paths?
34. **End-to-end telemetry tests:** real sinks/exporters verified, not solely unit-tested loggers?
35. **Dependency upgrades:** after upgrading Spring Boot/drivers/OTel/APM, captured attributes and driver verbosity re-checked?
36. **Incident response:** runbooks cover containment, credential rotation, archival purge, and impact assessment?
37. **Observability sufficiency:** latency, error categories, retries, index categories, and trace refs remain sufficient for operations without PII?
38. **Privacy review:** every new diagnostic field approved by security/data owners prior to production?

## 27. Conclusion

**Redacting sensitive information in logs, traces, and error data** is a data-design and trust-boundary challenge, not merely searching for `password` and replacing it with `***`. NoSQL drivers can carry user data inside command events, query parameters, exceptions, and diagnostics; distributed tracing, metrics, HTTP error handlers, collectors, alerts, and APMs replicate that data across many downstream systems.

Sound practice starts with **not recording unnecessary data**: use typed structured events and allowlists, classify errors by enum, never pass raw `Throwable`s or query params to loggers, return reference IDs to clients, and apply HMAC/tokenization only when necessary and governed by policy. Then harden **every observability tier**: MongoDB `CommandListener`, Redis Lettuce/`MONITOR`, Cassandra `RequestTracker`/CQL, Neo4j Cypher/server logs, OpenTelemetry spans/baggage/metrics, and collectors/exporters. Finally, enforce canary testing and incident runbooks, because a secret emitted outside the application can persist across many copies long after code is patched.

In the **Access Security** module, the goal is not eliminating operational evidence. The goal is **retaining enough evidence to diagnose failures, latency, retries, and consistency across NoSQL stores without turning the observability platform itself into a data leak**.

### Guiding References

- OWASP — Logging Cheat Sheet (data never to log, injection prevention, access controls): https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html
- OWASP — Error Handling Cheat Sheet (non-disclosing error messages): https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html
- OWASP — Secrets Management Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
- OpenTelemetry — Semantic Conventions (HTTP, Database, Exceptions) by version: https://opentelemetry.io/docs/specs/semconv/
- OpenTelemetry — Java instrumentation and SDK: https://opentelemetry.io/docs/languages/java/
- OpenTelemetry Collector — processors and transform processor: https://opentelemetry.io/docs/collector/
- Spring Framework — ProblemDetail/Error Responses: https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html
- Spring Boot — Logging and error handling configuration: https://docs.spring.io/spring-boot/reference/features/logging.html
- MongoDB Java Sync Driver — Command monitoring: https://www.mongodb.com/docs/drivers/java/sync/current/monitoring-and-logging/monitoring/
- MongoDB — Security guidance and authorization/TLS: https://www.mongodb.com/docs/manual/security/
- Redis — Security guide: https://redis.io/docs/latest/operate/oss_and_stack/management/security/
- Redis — MONITOR command: https://redis.io/docs/latest/commands/monitor/
- Lettuce — User Guide: https://redis.github.io/lettuce/
- Apache Cassandra — Security and authentication/authorization: https://cassandra.apache.org/doc/latest/
- Cassandra Java Driver 4.x — Driver logging/configuration: https://docs.datastax.com/en/developer/java-driver/4.17/
- Neo4j — Java Driver Manual: https://neo4j.com/docs/java-manual/current/
- Neo4j — Operations Manual logging/configuration: https://neo4j.com/docs/operations-manual/current/monitoring/logging/
- AWS DynamoDB — Security, SDK logging and monitoring: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/security.html
- NIST — Digital Identity Guidelines (secrets, authenticators, privacy considerations): https://pages.nist.gov/800-63-4/
