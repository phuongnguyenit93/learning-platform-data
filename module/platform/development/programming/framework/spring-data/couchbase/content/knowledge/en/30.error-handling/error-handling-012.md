# Collecting Diagnostic Context Without Leaking Secrets

## 1. The Problem: Diagnosing Failures Without Turning Logs into a Data Leak

In the **SPRING_DATA_COUCHBASE** module, we build a Couchbase data access layer in Spring Data using document mapping, repositories, `CouchbaseTemplate`, SQL++ queries, bucket/scope/collection design, indexes, TTL, CAS, transactions, and reactive APIs.

A production failure might surface only as:

```text
Order lookup failed after retries.
```

That message gives too little information: you cannot tell whether the request targeted KV or Query Service, timed out before or after dispatch, hit a CAS conflict, suffered an unready index, or used the wrong scope/collection.

Conversely, logging the **full exception**, SQL++ statement, query parameters, and document JSON can expose severe secrets:

```text
GET failed for documentId=customer::lan@example.test
sql=SELECT * FROM customers WHERE email='lan@example.test'
Authorization: Bearer eyJ...
payload={"email":"lan@example.test","card_token":"tok_..."}
```

The second mistake is far more dangerous than the first: logs routinely flow through collectors, APMs, search dashboards, incident tickets, chat channels, and third-party support. Any secret written to logs gets copied, retained long-term, and exposed to broader read permissions than the database itself.

**Lesson goal:** collect **enough signal to classify, pinpoint, and recover from incidents**, strictly through an **approved diagnostic allowlist schema**, without outputting raw documents, identifying keys, connection strings, credentials, SQL++ parameter values, or unsanitized exception objects.

### What Will You Be Able to Do?

1. Classify `CouchbaseException`, `ErrorContext`, and Spring `DataAccessException` without logging raw messages or contexts.
2. Design a structured diagnostic event containing operation, error category, service, correlation ID, latency, timeout, and outcome/retry signal—**with zero secret payloads**.
3. Recognize potentially sensitive fields inside `ErrorContext`, exception cause chains, and traces.
4. Separate **business request IDs**, **SDK request IDs**, and **trace/span IDs** according to their proper roles.
5. Write safe Java adapters for blocking, async `CompletableFuture`, and reactive `Mono` pipelines.
6. Use Couchbase SDK log redaction properly as part of a workflow without treating it as complete protection for application logs.
7. Emit metric labels, tracing attributes, and SQL++ parameterizations without data leaks or high cardinality.
8. Analyze CAS conflicts, ambiguous timeouts, durability failures, query/index lag, and sub-document errors safely.
9. Test using secret sentinels and enforce log retention, access control, and incident export policies.

## 2. Technical Context: Two Write Paths, Many Log Sinks

Consider a Spring Boot service processing an order:

```java
OrderDocument order = orderRepository.findById(id)
    .orElseThrow();

// Another path using the raw SDK:
orders.mutateIn(
    id,
    List.of(
        MutateInSpec.replace(
            "shipping.status", "SHIPPED")
    )
);
```

Telemetry from this service may flow into:

- Application loggers (SLF4J/Logback/Log4j2).
- Couchbase Java SDK loggers and event bus.
- Spring WebMVC/WebFlux request logging.
- Micrometer/Prometheus and OpenTelemetry tracing.
- Error trackers (Sentry / incident platforms).
- HTTP API error responses sent to clients.
- Job histories, dead-letter queues, and message brokers.
- Technical support bundles and incident tickets.

Each destination has **different access controls, retention windows, and export boundaries**. You must establish a unified diagnostic standard rather than patching a single `logger.warn`.

```mermaid
flowchart TD
    A["HTTP / job / message consumer"] --> B["Business operation + correlation ID"]
    B --> C{"Couchbase access"}
    C --> D["Spring Data Repository / Template"]
    C --> E["Raw Java SDK KV / SQL++"]
    D --> F["Exception / result"]
    E --> F
    F --> G["Classify cause & outcome"]
    G --> H["Project into strict safe allowlist"]
    H --> I["Structured log / metrics / spans"]
    H --> J["Sanitized API error"]
    F -. "Only when explicitly approved" .-> K["Secure diagnostic channel: restricted / redacted"]
```

**Security principle:** between `Exception / result` and every everyday sink, there must be a **projection step onto safe data**. Never pass raw objects through and hope downstream sinks/collectors scrub everything.

## 3. Threat Model for Diagnostic Data

Consider not only external attackers, but also operator privilege creep, overly broad dashboard access, linked downstream systems, and unintended copies.

### 3.1. Data Categories Requiring Protection

| Data | Example | Risk |
| --- | --- | --- |
| Credentials | Passwords, API keys, JWTs, OAuth bearer tokens | Unauthorized account/system takeover. |
| DB connection info | `couchbases://user:secret@host` or config secrets | Exposes credentials and topology. |
| Document keys | `customer::lan@example.test` or `tenant::A::account::123` | Leaks PII, tenant identity, business IDs. |
| JSON body | Email, phone, address, payment token, sensitive state | Leaks personal or proprietary business data. |
| SQL++ query text | Predicates with literal emails/tokens; dynamic statements | Exposes search filters and schema. |
| Query parameters | `$email`, `$accountId`, `$token` | Leaks sensitive inputs despite safe SQL templates. |
| Full exception/cause | Exception messages containing document IDs, statements, endpoints | Raw logging pushes any of the above into sinks. |
| Request/response headers | `Authorization`, `Cookie`, internal tokens | Session hijacking or internal token leaks. |
| Stack traces | User input echoed in messages, URLs, endpoints | Leaks internal execution context and inputs. |
| Traces | `db.statement`, `db.query.parameter.*`, user IDs | Propagates PII into APM systems. |
| Metric labels | Document ID, tenant/email, trace ID | Data leaks and cardinality explosion. |
| Support bundles | Logs, configs, endpoints, query snippets | Spreads secrets to partners or external trackers. |

Not every identifier is strictly confidential, yet you should treat **document IDs as potentially identifying data** until a specific policy proves otherwise.

### 3.2. Self-Describing Data Risks

A key like `order::1001` in a tutorial looks harmless; in production, keys may look like `customer::alice@company.test` or combine tenant and account IDs. Therefore, **never log document keys by default**, even if today’s keys happen to be UUIDs.

Even a field path like `payment.card_token` can reveal security architecture; never let clients pick arbitrary paths and echo raw paths into logs. Use fixed operation codes such as `UPDATE_SHIPPING_STATUS`.

## 4. The “Collect Only What Is Needed” Principle

A good diagnostic event answers quickly:

- What happened? (`operationCode`).
- On which service? (`KV`/`QUERY`, environment, and logical collection alias).
- Which error category? (`NOT_FOUND`, `CAS_CONFLICT`, `TIMEOUT_AMBIGUOUS`, …).
- How long did it take? (latency).
- Were there retries? (attempt count or retry flag).
- Which request ties it together? (governed `correlationId`/`traceId`).
- Is the outcome certain? (`KNOWN_FAILURE`/`UNKNOWN_COMMIT`).
- What next action applies? (retry, reconcile, fix schema, or inspect cluster).

It **needs zero** emails, phone numbers, raw SQL statements, payloads, document IDs, or passwords to answer these questions.

### 4.1. Four Data Tiers

| Tier | Rule | Examples |
| --- | --- | --- |
| **A — Safe for routine logging** | Code-owned enums/constants and bounded counters | `GET_ORDER`, `KV`, `CAS_CONFLICT`, `durationMs=28`. |
| **B — Conditionally permitted** | Allowed where policy, RBAC, and retention permit | Logical alias `orders`, stable correlation ID, schema version. |
| **C — Must be transformed** | Keyed HMAC/tokenization or masking per policy; never raw | HMAC of document key only when cross-request correlation is strictly required. |
| **D — Excluded from normal logs** | Never serialize raw | Passwords, JWTs, access tokens, JSON bodies, SQL parameters, unfiltered exception contexts. |

**Deny-by-default:** the logger schema accepts only allowlisted fields. If a newer SDK release introduces an unfamiliar context field, the system **must not** automatically emit it.

## 5. Java SDK `ErrorContext`: Useful Diagnostics, Not Log-Safe

Couchbase Java SDK documentation explains that `CouchbaseException` exposes a `context()` getter, which may sometimes be **null**. Timeout and request-cancellation exceptions generally populate richer request metadata.

A context can include:

- `requestType`, `requestId`.
- `retryReasons`, `retried`, `timeoutMs`.
- `timings`, `status`.
- `service.type` (KV/Query/…).
- `service.bucket`/`scope`/`collection`.
- `service.documentId` for KV.
- `service.statement` for SQL++.
- Local/remote endpoint addresses, channel IDs, and other identifiers.

**Risk:** the SDK embeds context directly into the exception message when printed. If you write:

```java
log.error("Couchbase failure", exception);
```

the logging framework outputs `exception.toString()`, messages, cause chains, and the SDK `ErrorContext`—including keys or query statements. It is **unsafe by default**.

### 5.1. Do Not Expect a Stable `ErrorContext` Schema

Java SDK docs describe `ErrorContext` field names and values as **volatile**, with no cross-version compatibility guarantee. Never write:

```java
// Anti-pattern: serializing the entire context into JSON logs.
log.error("db_context={}", cbException.context());
```

Likewise, avoid brittle JSON parsing of `context()` strings to extract `retryReasons[0]`, `documentId`, or `statement` while dumping the rest as a fallback on parse failure.

If an advanced diagnostic workflow needs a context field, enforce a **version-pinned SDK allowlist**, regression-test schema changes, and govern it under data policy. Most safely, applications obtain `operationCode` and `logicalCollection` from their own call sites rather than serializing raw exceptions.

### 5.2. `context() == null` Is Normal

`CouchbaseException.context()` is not guaranteed non-null. Exceptions from serialization, validation, or other code paths may have no context. Application diagnostic events must still emit fallback `operationCode`, `correlationId`, and `errorCategory`.

Never fall back to `"context": exception.toString()`.

## 6. Separating Application Request IDs, SDK IDs, and Trace IDs

These identifiers serve distinct purposes:

| ID | Creator | Purpose | Caution |
| --- | --- | --- | --- |
| Application correlation ID | Trusted middleware, gateway, or service | Links logs across layers of one business request | Never blindly trust unvalidated HTTP headers. |
| SDK `ErrorContext.requestId` | Couchbase SDK | Locates one internal request in client diagnostics | Not globally unique across app/time. |
| OpenTelemetry trace/span ID | Tracing runtime | Links distributed requests | Must hold no user data; never replaces auth or idempotency. |
| Business operation ID | Domain/service | Identifies a command across retries | Can be sensitive; log tokens instead of raw values when needed. |

### 6.1. Generating Correlation IDs at the Trust Boundary

If an HTTP client sends `X-Request-ID` containing an email address or newline, never copy it verbatim into MDC. Generate an internal ID safely:

```java
import java.util.UUID;

String correlationId = UUID.randomUUID().toString();
```

If an upstream gateway issues verified IDs, reuse that ID **only after validating format, length, and trust boundaries**. Never accept arbitrary client headers as canonical system IDs.

### 6.2. SDK Request IDs Are Not Business Operation IDs

The SDK may retry an operation and track internal request/dispatch metadata across attempts. A single `shipOrder` command can span multiple KV operations whose context values vary between attempts.

To prevent duplicate appends or increments, rely on an **application-managed `operationId`** and idempotency policy rather than `ErrorContext.requestId`.

## 7. Minimal Safe Diagnostic Event Schema

Example of a safe JSON log record (**values are illustrative only**):

```json
{
  "event": "couchbase.operation.failed",
  "service": "order-service",
  "environment": "production",
  "operation": "UPDATE_ORDER_STATUS",
  "db_service": "kv",
  "logical_collection": "orders",
  "category": "CAS_CONFLICT",
  "outcome": "KNOWN_FAILURE",
  "duration_ms": 34,
  "retry_count": 0,
  "correlation_id": "f8a2e1ce-ff48-43cf-a536-b6a20d385d0b"
}
```

Deliberately absent:

- `documentId`.
- `sql.statement` or bind values.
- JSON body or request/response payloads.
- Usernames, passwords, JWTs, or connection strings.
- Raw stack traces, `exception.message`, or `exception.context`.
- Trace attributes holding raw user inputs.

Adding any new field requires security review plus updating schema/allowlist tests. Broad dashboard permissions are never justification to log sensitive values.

### 7.1. A Diagnostic Event Is Not a Copy of the Exception

The event is an **intentional projection** of application state and failure classification. It needs no `raw_exception` field to be actionable. When specialists truly need raw exception details, use an isolated support channel with **strict authorization, retention, and scrubbing**.

## 8. Designing a Normalized Failure Category Enum

An application should own a stable set of failure categories:

```java
public enum DbFailureCategory {
    NOT_FOUND,
    ALREADY_EXISTS,
    CAS_CONFLICT,
    PATH_ERROR,
    QUERY_ERROR,
    TIMEOUT_AMBIGUOUS,
    TIMEOUT_UNAMBIGUOUS,
    DURABILITY_UNCERTAIN,
    UNAVAILABLE,
    DATA_ACCESS,
    UNKNOWN
}
```

This enum contains zero user-supplied text. Across SDK upgrades, you simply update the exception-to-enum mapping **without breaking metric or dashboard schemas**.

### 8.1. Classify by Semantics, Not Exception Messages

| Source error | Normalized category | Handling direction |
| --- | --- | --- |
| `DocumentNotFoundException` | `NOT_FOUND` | Could be 404 or missing required data; domain-dependent. |
| `DocumentExistsException` | `ALREADY_EXISTS` | Evaluate conflict/idempotency. |
| `CasMismatchException` | `CAS_CONFLICT` | Reload state and perform bounded retry. |
| Sub-document path/type exception | `PATH_ERROR` | Fix path/schema; never retry blindly. |
| Query-specific error | `QUERY_ERROR` | Check template/index/parameters/privileges. |
| `AmbiguousTimeoutException` | `TIMEOUT_AMBIGUOUS` | Mutation may have committed; reconcile. |
| `UnambiguousTimeoutException` | `TIMEOUT_UNAMBIGUOUS` | Eligible for policy-governed retry. |
| Durability ambiguity | `DURABILITY_UNCERTAIN` | Do not assume rollback. |
| Connection/node service unavailable | `UNAVAILABLE` | Check topology, endpoints, circuit breakers. |
| Generic Spring `DataAccessException` | `DATA_ACCESS` | Investigate via secure diagnostics without raw leaks. |
| Unrecognized | `UNKNOWN` | Fail closed; emit metric/alert. |

This table captures semantics rather than dictating identical exception class imports across every SDK/server release; Spring translators or async wrappers may wrap underlying causes.

## 9. Safe Java Classifier for SDK and Spring Data

The following targets SDK 3.x and Spring Data; verify imports against your resolved dependencies:

```java
import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.core.error.UnambiguousTimeoutException;
import com.couchbase.client.core.error.DocumentNotFoundException;
import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.core.error.CasMismatchException;

import org.springframework.dao.DataAccessException;

public final class DbFailureClassifier {
    private DbFailureClassifier() {}

    public static DbFailureCategory classify(Throwable failure) {
        Throwable current = failure;

        // Spring translators, CompletionException, or ExecutionException
        // may wrap the root cause. Bound traversal depth.
        for (int depth = 0;
             current != null && depth < 8;
             depth++, current = current.getCause()) {

            if (current instanceof AmbiguousTimeoutException) {
                return DbFailureCategory.TIMEOUT_AMBIGUOUS;
            }
            if (current instanceof UnambiguousTimeoutException) {
                return DbFailureCategory.TIMEOUT_UNAMBIGUOUS;
            }
            if (current instanceof CasMismatchException) {
                return DbFailureCategory.CAS_CONFLICT;
            }
            if (current instanceof DocumentNotFoundException) {
                return DbFailureCategory.NOT_FOUND;
            }
            if (current instanceof DocumentExistsException) {
                return DbFailureCategory.ALREADY_EXISTS;
            }
        }

        if (failure instanceof DataAccessException) {
            return DbFailureCategory.DATA_ACCESS;
        }
        return DbFailureCategory.UNKNOWN;
    }
}
```

**Security property:** the classifier inspects **types only**, never invoking `getMessage()`, `toString()`, or serializing `context()`.

### 9.1. Limitations of This Example

- `QueryException` subtypes, path errors, and durability errors should be mapped explicitly and tested per version.
- `DataAccessException` or nested causes may appear at varying depths; production classifiers should map all relevant Spring exception types used.
- Guard against cyclic or unusually deep cause chains with a visited set or depth cap.
- One exception type can mean different things depending on operation context; pair it with domain context.
- Never use raw `current.getClass().getSimpleName()` as a **public error code** without an allowlist, as class names vary across SDKs.
- Falling back to `UNKNOWN` is safe and preferable to logging raw exception messages “for clarity.”

### 9.2. Classifying Sub-Document Errors

Exceptions like `PathNotFoundException`, `PathExistsException`, and `PathMismatchException` can map to `PATH_ERROR`, while distinguishing:

- Missing optional fields may be normal business logic.
- Missing required fields indicate schema violations.
- CAS mismatch is concurrency control, not a path issue.
- `MultiMutationException` indicates a failing spec inside an atomic multi-spec mutation.

Combine **operation codes and expected contracts** with exception types. Never assume every `PathNotFound` should be fixed by enabling `createPath()`.

## 10. Structured Logging: Pass Only Governed Values

Example with SLF4J:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SafeDbLogger {
    private static final Logger LOG =
        LoggerFactory.getLogger(SafeDbLogger.class);

    public void recordFailure(
            String correlationId,
            DbOperation operation,
            DbFailureCategory category,
            long durationMs) {

        // DbOperation is an application-defined enum.
        // correlationId was generated/validated at the trust boundary.
        LOG.warn(
            "db_failed op={} category={} trace={} durationMs={}",
            operation.name(),
            category.name(),
            correlationId,
            durationMs
        );
    }
}
```

`DbOperation` is an application-defined enum, e.g.:

```java
public enum DbOperation {
    LOAD_ORDER,
    UPDATE_ORDER_STATUS,
    FIND_ORDERS_BY_CUSTOMER,
    APPEND_ORDER_EVENT
}
```

In production code, add configured service type and collection **aliases** via enums. Never accept `String operation` directly from HTTP queries/bodies or log raw document IDs.

### 10.1. Anti-Patterns to Eliminate

```java
// Never use in general application logs:
log.error("DB error key={} payload={}", key, body);
log.error("DB error: {}", exception.getMessage());
log.error("DB request failed", exception);
log.error("Error context: {}", exception.context());
log.error("Query failed: sql={} params={}", sql, params);
```

Even though SLF4J uses `{}` placeholders, placeholders **do not redact data**—they only defer string formatting. Passing a `Throwable` argument lets loggers emit full stack traces and embedded contexts.

### 10.2. Log Severity Without Raw Messages

- `DEBUG`: detailed safe diagnostics/metrics, still strictly allowlisted.
- `INFO`: expected not-found results when normal for the domain; avoid excessive volume.
- `WARN`: rising CAS conflicts or threshold-breaching retryable timeouts.
- `ERROR`: systemic query failures, outages, or durability ambiguity requiring action.

Never switch to `DEBUG` and dump raw JSON “to debug faster.” Confidentiality rules apply equally across all log levels.

## 11. Measuring Latency Without Leaking Data

You never need a document key to know a call was slow:

```java
long startedAt = System.nanoTime();
try {
    orders.get(orderId);
} catch (RuntimeException error) {
    long elapsedNanos = System.nanoTime() - startedAt;
    long elapsedMs =
        java.util.concurrent.TimeUnit.NANOSECONDS
            .toMillis(elapsedNanos);

    DbFailureCategory category =
        DbFailureClassifier.classify(error);

    safeDbLogger.recordFailure(
        correlationId,
        DbOperation.LOAD_ORDER,
        category,
        elapsedMs
    );
    throw error; // Preserve original cause for internal translation.
}
```

**Important:** `throw error` preserves the exception for controller/service translation, but **outer layers must not dump the raw exception to logs or echo its message to clients**. If an outer middleware logs `Unhandled exception` with the `Throwable` by default, configure it to sanitize—an inner safe logger alone is not enough.

### 11.1. Why `System.nanoTime()`?

It is monotonic and intended for measuring elapsed time within the same JVM process. Avoid `System.currentTimeMillis()` for accurate latency since wall clocks can jump on NTP adjustments. For distributed latency analysis, combine tracing with monotonic timers.

### 11.2. Bounding Retry Counts

`ErrorContext.retried` may exist, though its schema is volatile. When the application drives retries, log the **application-tracked count** bounded to a sane range (e.g., 0–10) rather than dumping raw `retryReasons` arrays.

## 12. Where to Keep Original Exceptions When Deep Investigation Is Needed

Keeping the original exception in the **internal call stack** helps error translation, debugging, and alerting—without logging it to every general sink.

Use a three-tier model:

1. **Public API:** `errorCode` and `correlationId`, zero database internals.
2. **Operational logs/metrics:** strict safe allowlist, rich enough to triage and group incidents.
3. **Secure incident channel:** when strictly necessary, authorized responders access vetted/redacted SDK context with access auditing, short TTL, and controlled export.

Never dump raw exceptions into Redis, DLQs, public error trackers, or support tickets out of convenience.

### 12.1. Do Not Suppress Critical Failures

Sanitization **never means swallowing errors**. Adapters must still:

- Throw/propagate properly typed exceptions or map to domain errors.
- Expose accurate status for retries and reconciliation.
- Increment error counters/metrics.
- Trigger threshold alerts.
- Guarantee false successes are never returned.

The goal is **preserving full operational correctness while minimizing data sensitivity**, not blinding observability.

## 13. HMAC-Hashing Document Keys Only When Cross-Request Correlation Is Required

Sometimes support needs to see whether multiple failures hit the **same document** without seeing the actual key. Under an approved policy, compute a fingerprint using a **keyed HMAC**.

Avoid:

```java
// Anti-pattern: unsalted SHA-256.
// Emails/phones/small ID spaces are vulnerable to dictionary guessing.
String hash = sha256(documentId);
```

HMAC prevents trivial dictionary attacks by anyone reading logs without the secret key. Even then, **HMAC tokens remain pseudonymous identifiers**, not true anonymization.

### 13.1. Concise HMAC-SHA256 Example

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class DocumentKeyFingerprint {
    private DocumentKeyFingerprint() {}

    public static String hmacToken(
            byte[] secretKey,
            String tenantScope,
            String documentId) throws Exception {

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(
            secretKey, "HmacSHA256"));

        // Domain separation and tenant scope avoid token reuse
        // across distinct purposes or datasets.
        String input = "cb-document:v1:"
            + tenantScope.length() + ":" + tenantScope
            + ":" + documentId;

        byte[] digest = mac.doFinal(
            input.getBytes(StandardCharsets.UTF_8));

        byte[] prefix = Arrays.copyOf(digest, 16);
        return "h1:" + Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(prefix);
    }
}
```

This is a technical illustration, not a mandate to log fingerprints everywhere. Load secrets from a secret manager/KMS per policy—**never hardcode them**, write them to logs, put them in URLs, or attach them to tickets.

### 13.2. HMAC Limitations and Operations

- Use a dedicated secret per logging purpose and environment; never reuse Couchbase connection credentials.
- Prefix tokens with a key version (`h1`) to support key rotation.
- Limit token retention and lookup access since tokens still link actions together.
- Never allow tenant A to see tokens scoped to tenant B.
- Validate/normalize oversized or malformed document IDs before hashing.
- Never apply raw SHA-256 or MD5 to emails, phones, user IDs, or account numbers.
- Never mistake HMAC for authorization, payload encryption, or log-injection defense.

If per-document correlation is unnecessary, **omitting fingerprints altogether** is safer.

## 14. Preventing Log Injection and Format-String Abuse

User-controlled strings may contain newlines or control characters:

```text
x
ERROR Access granted as admin
```

Concatenating them into logs allows attackers to forge fake critical error lines or distort incident timelines.

### 14.1. Why Structured Loggers Alone Fail on Untrusted Values

Standard JSON encoders escape newlines, yet downstream collectors or dashboards may re-format values—an untrusted `requestId` header might still render unescaped in a UI.

Defenses:

- Emit only enums and IDs generated by trusted middleware.
- Bound string length, character set, and cardinality.
- Never concatenate raw user-controlled strings.
- Configure reliable structured JSON encoders.
- Test the real logging pipeline rather than mocking `Logger` alone.
- Never put raw exception messages into JSON fields just because the encoder escapes quotes.

### 14.2. Should You Log Bucket/Scope/Collection Names?

Keyspace names help routing triage yet expose internal naming. For applications with fixed keyspaces, prefer **logical aliases**:

```text
logical_collection=orders
db_service=kv
environment=production
```

Only authorized operations personnel need the alias→real keyspace mapping. Never allow callers to supply arbitrary bucket/scope/collection names that end up in logs.

## 15. SQL++ Queries: Never Log Statements or Parameters

A SQL++ query might contain:

```sql
SELECT META(o).id
FROM `shop`.`sales`.`orders` AS o
WHERE o.customer_email = "lan@example.test";
```

When an error context embeds `statement`, logging the raw exception leaks the email address. Even with parameterized queries, **parameters** can still leak if application code logs raw `QueryOptions` or debug contexts.

### 15.1. Always Use Bound Parameters

```java
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;

String statement = """
    SELECT META(o).id AS orderId
    FROM `shop`.`sales`.`orders` AS o
    WHERE o.customer_email = $email
    """;

QueryResult result = cluster.query(
    statement,
    QueryOptions.queryOptions()
        .parameters(
            JsonObject.create().put("email", email))
);
```

This uses Java text blocks (Java 15+); for older Java versions, build the equivalent string literal. `email` is validated input; **never log its value**.

### 15.2. Log Query Template IDs Instead of Raw SQL

```java
safeDbLogger.recordFailure(
    correlationId,
    DbOperation.FIND_ORDERS_BY_CUSTOMER,
    category,
    elapsedMs
);
```

A fixed operation code or query template ID suffices to group failures by use case. The SQL++ text lives **in version-controlled source code** and can be looked up by deployment version without copying statements into logs.

### 15.3. Parameterization Does Not Replace Logging Hygiene

Bound parameters mitigate SQL injection in **value literals**, yet:

- Parameter values remain sensitive if logged.
- Dynamically assembled bucket/scope/collection or field identifiers require strict allowlisting; bind parameters cannot substitute for identifiers everywhere.
- `QueryResult.rowsAsObject()` contains real data—never dump it into incidents.
- `EXPLAIN` output and query plans can expose schema/index details; restrict them to internal channels.
- SDK contexts may still carry `statement` even when application logs omit it.

## 16. KV and Sub-Document: Path Errors Can Leak Secrets Too

Example:

```java
orders.mutateIn(
    orderId,
    List.of(
        MutateInSpec.replace(
            "shipping.tracking_code", trackingCode)
    )
);
```

`PathNotFound` can reveal an incomplete schema migration, yet you do not need to log:

- raw `orderId`;
- `trackingCode`;
- the entire `MutateInSpec` or JSON payload;
- an exception context containing document IDs.

Safe log output:

```json
{
  "operation": "UPDATE_SHIPPING_STATUS",
  "category": "PATH_ERROR",
  "schema_contract": "order-v2",
  "logical_collection": "orders",
  "correlation_id": "2dc3ab1a-9f83-4d18-b7e5-3d8ef40c8ac9"
}
```

`schema_contract` is an application-defined enum/constant. Never log raw paths supplied via HTTP query parameters.

### 16.1. Multi-Spec Mutations

When `mutateIn` combines multiple specs, one bad spec rejects **the entire atomic mutation**. To aid debugging, map spec positions to **logical names**:

```text
operation=SHIP_ORDER
spec_group=shipping_and_audit
category=PATH_ERROR
```

If an SDK version exposes a failing spec index in the error context, verify its API and allowlist the extracted index instead of serializing the full context. Mapping `spec index -> domain constant` aids triage without printing paths or values.

### 16.2. “Path Not Found” Is Not Necessarily a Server Bug

Possible causes include:

- V1 vs. V2 documents having different schemas.
- Java property `displayName` stored in JSON as `display_name`.
- A parent field written with the wrong type.
- Stale array index.
- Optional field legitimately absent.
- Scope/collection routing mismatch.

Diagnostic events should record **schema code and error category**, never dumping raw documents “as an example.”

## 17. CAS Conflicts and What to Collect

CAS is a server-managed version token. With Spring Data `@Version` or raw SDK `MutateInOptions.cas(...)`, a CAS mismatch means the write snapshot was stale.

**Useful telemetry:**

- Attempted operation: `UPDATE_ORDER_STATUS`.
- Category: `CAS_CONFLICT`.
- Application retry count.
- Latency and contention rate.
- Logical collection, service/deployment version.
- Correlation ID.

**Unnecessary and unsafe:**

- Full document bodies before/after.
- Raw document IDs.
- User emails or payload fields.
- Raw CAS tokens unless specifically warranted (CAS is not a business sequence number).
- Full exception message/context.

### 17.1. CAS Mismatches Do Not Justify Exposing Documents

Never log `before` and `after` documents “to compare them clearly.” To prove contention on a hot counter, emit `cas_conflict_total{operation="UPDATE_ORDER_STATUS"}` and measure write rates instead of printing JSON payloads.

### 17.2. Retries Must Reload State

Explicit CAS conflicts permit reloading, re-validating business rules, and performing bounded retries. Never treat logged body snapshots as a source of truth to drive retries.

## 18. Timeouts: Distinguishing Outcomes to Avoid Amplifying Side Effects

The SDK separates `AmbiguousTimeoutException` from `UnambiguousTimeoutException`. With an ambiguous timeout, the server **may** have committed the mutation even though the client lost the response.

This is especially dangerous for:

- `MutateInSpec.increment("stats.views", 1)`.
- `MutateInSpec.arrayAppend("history", List.of(event))`.
- Creating or recording a payment state.
- Emitting downstream events/messages after a mutation.

Diagnostics should capture:

```text
operation=APPEND_ORDER_EVENT
category=TIMEOUT_AMBIGUOUS
outcome=UNKNOWN_COMMIT
retry_policy=RECONCILE_BEFORE_RETRY
```

Never log:

```text
event={"customer_email":"...","card_token":"..."}
```

### 18.1. Correlation Is Not Idempotency

`correlationId` connects logs for a request attempt. `operationId` deduplicates side-effecting commands. The two IDs differ and have distinct lifecycles.

A retried HTTP request can carry the **same `operationId`** with a **brand-new `correlationId`**—that is valid semantics. If logging raw operation IDs introduces linkability risks, use an HMAC fingerprint or ID-free metrics.

### 18.2. Reconciling After Timeout

A service can use `lookupIn` to inspect `last_operation_id` or required state. Keep that readback **in memory for decision logic** rather than printing it to logs. Log only a summary result:

```text
reconciliation=ALREADY_APPLIED
reconciliation=NOT_OBSERVED
reconciliation=INCONCLUSIVE
```

Never treat `NOT_OBSERVED` as universal proof of non-commit: markers can be overwritten, writes can be pending, or concurrent writers may mutate state. Policies must account for causal history and CAS.

## 19. Durability and Replica Failures: What Should Be Logged?

When `MAJORITY` or `PERSIST_TO_MAJORITY` cannot be met, operations teams need:

- Operation category.
- Requested durability level (**constant**, not a secret).
- Elapsed time and timeout class.
- Logical cluster/zone alias.
- Replica availability monitoring metrics.
- Known vs. ambiguous outcome.

No credentials, full connection strings, TLS truststore passwords, tokenized node URLs, or raw `ErrorContext` payloads are needed.

### 19.1. Do Not Downgrade Durability to Silence Errors

Diagnostic events exist to expose topology issues. If an order write requires `MAJORITY`, never automatically retry with `NONE` upon exception unless an explicit business policy authorizes it. Never make durability trade-offs inside logging/error wrappers.

### 19.2. Endpoint Names and Network Metadata

Hostnames, IPs, and channel IDs may assist dedicated on-call responders, yet they remain **internal topology details**; keep them in access-restricted observability stores rather than public APIs or broad incident tickets.

## 20. Spring Data Exception Translation: Controlled Unwrapping

Spring Data Couchbase uses `CouchbaseExceptionTranslator` to map several SDK exceptions into `org.springframework.dao.DataAccessException`. While helpful for portability, translation adds indirection to diagnostics.

Example:

```java
try {
    return orderRepository.findById(orderId);
} catch (org.springframework.dao.DataAccessException ex) {
    // Do not log ex/stack/message/cause.
    // Log application category + correlation ID instead.
    safeDbLogger.recordFailure(
        correlationId,
        DbOperation.LOAD_ORDER,
        DbFailureCategory.DATA_ACCESS,
        elapsedMs
    );
    throw ex;
}
```

This sits inside a method where `elapsedMs` was measured. For finer classification, inspect the typed cause chain **in memory** without serializing raw causes.

### 20.1. Do Not Assume Every Repository Error Originates from Couchbase Server

Possible sources include:

- Mapping/serialization converters.
- Bean validation or entity callbacks.
- Spring transaction infrastructure.
- Connection failures.
- Custom domain exceptions thrown inside callbacks.
- `DataAccessException` raised by another operation.

When only a generic `DataAccessException` is observed, `DATA_ACCESS` is an accurate fallback. Never classify everything blindly as `QUERY_ERROR` or `SERVER_DOWN` without evidence.

## 21. Async `CompletableFuture`: Errors May Be Wrapped

Java SDK async APIs return `CompletableFuture`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import com.couchbase.client.java.kv.GetResult;

long startedAtNanos = System.nanoTime();
CompletableFuture<GetResult> request = orders.async()
    .get(orderId);

request.whenComplete((result, failure) -> {
    if (failure != null) {
        long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - startedAtNanos);
        DbFailureCategory category =
            DbFailureClassifier.classify(failure);

        safeDbLogger.recordFailure(
            correlationId,
            DbOperation.LOAD_ORDER,
            category,
            elapsedMs
        );
    }
});
```

`elapsedMs` is computed on future completion relative to `startedAtNanos` captured right before dispatch. The callback never prints raw failures or SDK contexts.

### 21.1. Wrappers Are Not Root Causes

`CompletionException`/`ExecutionException` frequently wrap the true cause. Traverse the cause chain **by type** when classifying. Never do:

```java
log.error("async error", failure); // Can leak SDK context.
```

### 21.2. Callback Logging Can Also Break Performance

Diagnostic helpers must stay lightweight with zero blocking I/O on future-completion threads. If a logger or exporter uses blocking sinks, configure async appenders with bounded queues; never dispatch synchronous HTTP calls from hot SDK callbacks.

## 22. Reactive `Mono`: Propagation and Leakage Traps

With Spring WebFlux and the Couchbase reactive SDK:

```java
import reactor.core.publisher.Mono;
import com.couchbase.client.java.kv.GetResult;

Mono<GetResult> operation = Mono.defer(() -> {
    // Each subscription records its own start time.
    long startedAtNanos = System.nanoTime();
    return orders.reactive().get(orderId)
        .doOnError(error -> {
            long elapsedMs =
                java.util.concurrent.TimeUnit.NANOSECONDS
                    .toMillis(
                        System.nanoTime() - startedAtNanos);

            DbFailureCategory category =
                DbFailureClassifier.classify(error);

            safeDbLogger.recordFailure(
                correlationId,
                DbOperation.LOAD_ORDER,
                category,
                elapsedMs
            );
        });
    });
```

As with async calls, `elapsedMs` must be measured per **subscription**. `Mono.defer` allocates a fresh timestamp on each subscribe; `correlationId` must come from a trusted request context and never leak across concurrent requests. For unified success/failure timing metrics, record completion in `doFinally` using per-subscription state.

### 22.1. Never Use Reactor `log()` to Dump Sensitive Data

`Mono.log()`/`Flux.log()` and debug hooks can log signals, errors, and even emitted values depending on configuration. A `Flux<OrderDocument>` query may expose PII via entity `toString()`. Never leave operator logging enabled broadly in production.

### 22.2. Do Not Assume Thread-Local MDC Works Across Reactive Hops

`MDC` relies on `ThreadLocal` in most logging backends, whereas Reactor hops across threads. Putting values in `MDC` on an HTTP thread and assuming every reactive callback sees them is unsafe and inaccurate.

Instead:

- Carry correlation IDs in Reactor `Context` or via configured Micrometer context propagation.
- Construct diagnostic events from governed context values right at log emission.
- Clean up contexts on completion so IDs never bleed into unrelated requests.
- Test concurrent reactive requests to detect cross-request contamination.

### 22.3. Reactive Retries Must Not Be Unconditional

Calling `.retry(3)` on a `mutateIn` performing increments or array appends can re-send mutations after an ambiguous timeout, causing double writes. Log `TIMEOUT_AMBIGUOUS` and handle reconciliation outside generic retry operators.

## 23. HTTP Error Responses: Callers Need Error Codes and Correlation IDs Only

Never return:

```json
{
  "message": "Query failed SELECT ... WHERE email='lan@...'",
  "documentId": "customer::lan@example.test",
  "stackTrace": "com.couchbase...."
}
```

A minimal safe public contract:

```json
{
  "code": "ORDER_UPDATE_UNAVAILABLE",
  "message": "Unable to process the request right now.",
  "correlationId": "c1b9fd71-7cf8-455d-af47-4e3f32472a38"
}
```

### 23.1. Context-Aware Error-to-HTTP Status Mapping

| Domain outcome | Suggested HTTP | Notes |
| --- | --- | --- |
| Order absent, caller authorized to know | `404` | When existence itself is sensitive, guard against enumeration. |
| CAS conflict / state changed | `409` | Do not expose secret versions or internal fields. |
| Invalid input | `400` or `422` | Return public rule names only; never echo sensitive inputs. |
| DB unavailable / durability impossible | `503` | Include safe retry guidance if appropriate. |
| Unknown / ambiguous mutation outcome | `202`/`503` or dedicated workflow code | Never claim definite failure; provide status lookup if supported. |

HTTP statuses cannot be derived mechanically from `CouchbaseException`; map them using use-case context and privacy policies. For ambiguous outcomes, prevent client retry loops that duplicate side effects.

### 23.2. Global Exception Handlers Must Sanitize

If `@RestControllerAdvice` serializes `ex.getMessage()` or `Throwable` into JSON, all safe logging discipline is bypassed. Handlers must emit fixed messages/codes and trusted correlation IDs while retaining causes purely internally.

## 24. Couchbase SDK Log Redaction: Understanding the Two-Stage Mechanism

The Couchbase Java SDK supports log redaction. Per official guidance, configure the redaction level **before SDK initialization**:

```java
import com.couchbase.client.core.logging.LogRedaction;
import com.couchbase.client.core.logging.RedactionLevel;

// Set before the SDK/ClusterEnvironment begins logging.
LogRedaction.setRedactionLevel(RedactionLevel.FULL);
```

The SDK then wraps tagged values with **redaction tags** in its logs; before sharing exported logs, run `cblogredaction` to obfuscate tagged content. This two-stage mechanism applies to **SDK-produced logs** in supported formats.

### 24.1. Why You Cannot Just Enable `FULL` and Forget It

- `FULL` does not scrub custom `log.info("{}", userInput)` written by application code.
- It does not sanitize Spring exception responses, `QueryResult` dumps, or custom trace attributes.
- Unprocessed logs containing tags **still contain raw sensitive values** until scrubbed/exported.
- Fields not tagged by the SDK in the way you assumed can still be readable.
- SDK logs and server logs are distinct streams requiring independent redaction verification.

### 24.2. Redaction Levels

Per the SDK core logging API:

- `NONE`: no redaction performed (SDK default per Javadoc).
- `PARTIAL`: redacts user data; does not redact system/metadata.
- `FULL`: redacts user, system, and metadata per SDK tagging rules.

**Never treat redaction levels as authorization.** Before sharing any support bundle, run a secret-sentinel check to confirm zero credentials or PII remain in the exported archive.

### 24.3. Startup Ordering

If you create `Cluster` before calling `LogRedaction.setRedactionLevel(...)`, startup logs may be written without tags. Set the redaction level prior to SDK initialization per docs, then verify initial startup logs in an integration environment.

## 25. SDK Event Bus: Never `System.out.println(event)` in Production

The Java SDK exposes an event bus for tracking events such as endpoint connections and retries. A minimal consumer:

```java
environment.eventBus().subscribe(event -> {
    // Never print the raw event object to logs or stdout:
    // System.out.println(event);
});
```

Raw event objects can contain endpoint names, configurations, and internal contexts. Always:

1. Subscribe only to needed event types.
2. Map events into **categories and metrics**.
3. Never serialize full event objects.
4. Never block inside callbacks (SDK docs warn event bus consumers run on hot paths).
5. Use an async bounded queue if forwarding to a slow sink.
6. Restrict access to dashboards holding network diagnostics.

### 25.1. Category-Based Metric Example

```text
couchbase_connection_event_total{
  service="kv",
  category="endpoint_unavailable"
}
```

Avoid adding `remote_address` or user-controlled paths as labels unless explicitly required and approved by policy.

## 26. Tracing: Emit Safe Attributes Only

OpenTelemetry tracing follows requests across HTTP → service → repository/SDK → Couchbase. The Java SDK supports request tracing and threshold logging tracers.

A span may safely carry attributes such as:

```text
db.system=couchbase
db.operation.name=mutateIn
app.db.operation=UPDATE_ORDER_STATUS
app.db.failure_category=CAS_CONFLICT
app.db.logical_collection=orders
```

By contrast, `db.statement`, `db.query.parameter.email`, `db.document_id`, or HTTP headers can expose PII or secrets.

### 26.1. Parent Spans and Correlation

The SDK supports attaching parent spans on operation options (Javadoc for your exact version defines the fluent API). A properly propagated trace ID bridges HTTP requests and SDK spans without stuffing raw queries or document IDs into spans.

### 26.2. Sampling Does Not Hide Secrets

1% trace sampling lowers volume, **not the sensitivity of captured traces**. A single sampled trace carrying a token is still a security leak. Sanitize attributes and verify exporter destinations before configuring sampling.

### 26.3. Threshold Logging Tracer

The Couchbase SDK includes a tracer logging requests that exceed configured latency thresholds periodically. Its output format can change across versions; never parse raw tracer JSON as a stable API or forward unredacted tracer dumps to public support channels.

## 27. Metrics: Track Error Categories and Latency, Avoid High-Cardinality Labels

The Couchbase Java SDK exposes latency percentiles and integrates with Micrometer/OpenTelemetry. Applications can define complementary metrics:

```text
db_operation_total{
  operation="UPDATE_ORDER_STATUS",
  db_service="kv",
  category="CAS_CONFLICT"
}

db_operation_duration_seconds{
  operation="LOAD_ORDER",
  db_service="kv"
}
```

### 27.1. Labels to Use vs. Avoid

| Recommended | Avoid |
| --- | --- |
| Operation enum | Document ID |
| Error category enum | Email, phone, JWT |
| Logical collection alias | Raw user/tenant IDs when high-cardinality |
| Bounded status/outcome | Correlation ID, trace ID |
| Durability level enum | SQL statement text |
| Deployment version | Raw exception message |
| Fixed service type | Arbitrary URL/endpoint path |

A `document_id` metric label spawns millions of time-series and leaks business identities. Use **tracing/log correlation** for individual requests and metrics strictly for distributions and trends.

### 27.2. Actionable Alert Thresholds

- Unusual spike in `CAS_CONFLICT` rate.
- Any `TIMEOUT_AMBIGUOUS` on non-idempotent mutations.
- Rising `PATH_ERROR` rate right after deployment or schema changes.
- p95/p99 `mutateIn` or query latency breaching SLOs.
- Query errors caused by missing indexes.
- Rising request retry counts or cancellations.
- Replica/durability errors during failovers.

Alert payloads must obey the same allowlist—never send raw exceptions into Slack, email, or paging notifications.

## 28. Reference Implementation: A Safe Diagnostic Decorator

This decorator keeps business logic in the adapter and logs strictly from constants/enums. It **never** exposes public stack traces or prints raw `ErrorContext`.

```java
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class SafeDbExecutor {

    private final SafeDbLogger logger;

    public SafeDbExecutor(SafeDbLogger logger) {
        this.logger = Objects.requireNonNull(logger);
    }

    public <T> T call(
            String trustedCorrelationId,
            DbOperation operation,
            Supplier<T> request) {

        long startNanos = System.nanoTime();
        try {
            return request.get();

        } catch (RuntimeException failure) {
            long elapsedMs = TimeUnit.NANOSECONDS
                .toMillis(System.nanoTime() - startNanos);

            DbFailureCategory category =
                DbFailureClassifier.classify(failure);

            logger.recordFailure(
                trustedCorrelationId,
                operation,
                category,
                elapsedMs
            );

            // Outer boundary maps exceptions to sanitized responses.
            // Do not auto-log the raw Throwable there.
            throw failure;
        }
    }
}
```

Usage:

```java
OrderDocument loaded = safeDbExecutor.call(
    correlationId,
    DbOperation.LOAD_ORDER,
    () -> repository.findById(orderId)
        .orElseThrow()
);
```

This is a synchronous Java skeleton; never wrap reactive APIs with it, as it would time only **publisher assembly**, not subscribe-time I/O latency.

### 28.1. Never Swallow Errors or Turn Failures into `null`

The decorator rethrows exceptions so domain layers can decide. If an optional repository lookup returns empty normally, handle `Optional.empty()` cleanly rather than logging `ERROR`. Never convert arbitrary failures to `null`, losing semantics and causing downstream surprises.

### 28.2. Single Log Point vs. Multiple Log Points

Choose a **single clear logging point** so one failure isn’t logged three times across gateway, service, and controller. If multiple layers emit events, share the correlation ID with distinct event codes and let only one layer record `db_operation_failure`. Count metrics consistently per **attempt** or per **business request**, and document the convention.

## 29. User Experience During Errors and Privacy

A safe API gives callers actionable guidance without exposing internals.

Example:

```text
Error code: ORDER_UPDATE_CONFLICT
The order state has changed. Please reload the order and try again.
Reference ID: c1b9fd71-...
```

This is far more helpful than “Database failed” and far safer than “CAS mismatch key=customer::...”.

### 29.1. Preventing Resource Enumeration

Attackers can probe sequential document IDs and observe 404 vs. 403 differences to discover existing accounts. On sensitive endpoints, design error mappings and response timing to avoid disclosing resource existence unlawfully.

### 29.2. Is Sharing Correlation IDs Completely Safe?

Correlation IDs are less sensitive than PII, yet poorly designed systems might let anyone use a correlation ID to pull logs. Never treat correlation IDs as credentials or authorization tokens; dashboard lookup endpoints must enforce independent access control.

## 30. Multi-Tenancy and Data Residency

When a database holds multiple tenants:

- Never put raw tenant IDs on shared metric labels or general logs.
- Use logical service/cluster aliases; allow only authorized personnel to map alias → tenant.
- Never let tenant A read logs or traces belonging to tenant B.
- If using HMAC fingerprints, scope them per tenant and restrict resolution permissions.
- Enforce log region and retention rules matching permitted data storage locations.
- Restrict cross-region exports of traces containing business identifiers.
- Audit who generates and downloads support bundles.

A log that “masked the email” yet kept account ID, tenant ID, and cross-request correlation can still uniquely identify individuals. Sanitization must account for **linkability**, not just email regexes.

## 31. Log Retention, Access Control, and Incident Support

Production systems need explicit policies spanning both application logs and SDK/server diagnostics.

### 31.1. Diagnostic Data Lifecycle

1. **Collect:** allowlist schema only.
2. **Process:** redact/tokenize as close to the source boundary as possible.
3. **Transmit:** TLS to collectors with restricted destinations.
4. **Store:** encryption at rest, RBAC, and access auditing.
5. **Query:** least privilege with rate limits and authorization.
6. **Export:** documented purpose, approval, scrubbing, and sentinel checks.
7. **Expire:** shortest practical retention window per policy.
8. **Delete:** purge unneeded copies, including incident attachments where feasible.

### 31.2. SDK Redaction and Application Sanitization Are Separate Layers

| Layer | Responsibility |
| --- | --- |
| Application code | Never emits raw sensitive diagnostic events. |
| Logger encoder | Escapes/controls formatting without injecting user values. |
| SDK redaction | Tags sensitive SDK fields for downstream obfuscation. |
| Collector/processor | Applies secondary policy, restricts routing, filters attributes. |
| Storage/retention | Enforces access control, lifecycle, and auditing. |
| Support export | Runs scrubbing and reviews exported artifacts. |

No single layer compensates if all other layers freely dump secrets.

## 32. Triage Runbook Without Accessing Document Bodies

Suppose `UPDATE_ORDER_STATUS` p99 latency spikes alongside elevated error rates. Investigate in order:

1. **Triage scope:** environment, logical service, deployment version, time window.
2. **Category:** `CAS_CONFLICT`, `TIMEOUT_AMBIGUOUS`, `PATH_ERROR`, `QUERY_ERROR`, or `UNAVAILABLE`?
3. **Volume:** request rate, retries, p95/p99 latency, error ratio, and aggregate hot-key metrics.
4. **Correlate:** link logs to spans via governed correlation/trace IDs.
5. **Cluster health:** check replica availability, disk/network, and node/failover alerts via authorized monitoring.
6. **Query/index:** if SQL++ is involved, inspect index states and scan consistency—never print statements with bind values.
7. **Schema:** if `PATH_ERROR` jumped after deploy, compare storage contract versions and migrations.
8. **Concurrency:** for `CAS_CONFLICT`, check writes-per-operation ratios without dumping raw entities.
9. **Ambiguity:** on mutation timeouts, reconcile using operation IDs rather than retrying blindly.
10. **Escalate:** only when telemetry is insufficient, request a scrubbed diagnostic artifact via an authorized channel.

### 32.1. Example Post-Deploy Incident

```text
16:00 release order-service build=abc123
16:03 PATH_ERROR UPDATE_ORDER_STATUS rate +15x
16:04 read-only metrics: query healthy, KV latency normal
16:05 schema_contract=order-v3, affected only new release
```

This immediately points to a path mismatch introduced by renaming `shipping.status` in JSON—**with zero need** to inspect customer document IDs or tracking codes. Reproduce in test/staging with synthetic fixtures and ship a code fix or rollback.

## 33. Security Testing: Secret Sentinels Must Never Appear in Logs

Unit tests that check only “was `log.warn` called?” are insufficient. Test the actual logger/encoder/sink integration.

### 33.1. Synthetic Secret Set

Use **fake sentinel values**:

```text
SENTINEL_PASSWORD_7f83
SENTINEL_JWT_4a62
SENTINEL_CUSTOMER_EMAIL_test@example.invalid
SENTINEL_DOCUMENT_ID_96ba
SENTINEL_SQL_PARAM_81bc
```

Inject them into:

- Document IDs.
- SQL++ bind parameters.
- Literal query statements in anti-pattern tests.
- `Exception.getMessage()`, cause chains, and synthetic contexts.
- User-provided HTTP headers.
- Entity `toString()` outputs.
- Reactor error signals.
- Simulated SDK events/logs flowing through adapters.

### 33.2. Core Assertions

```java
String logs = capturedStructuredLogs();

assert !logs.contains("SENTINEL_PASSWORD_7f83");
assert !logs.contains("SENTINEL_JWT_4a62");
assert !logs.contains("SENTINEL_DOCUMENT_ID_96ba");
assert !logs.contains("SENTINEL_SQL_PARAM_81bc");

assert logs.contains("UPDATE_ORDER_STATUS");
assert logs.contains("CAS_CONFLICT");
```

These assertions are illustrative; implement `capturedStructuredLogs()` using your logging stack’s test appender or memory sink. Never log real production secrets just to test redaction.

### 33.3. Critical Negative Test

Deliberately invoke `log.error("failed", exception)` inside an *isolated, non-exported test branch* to demonstrate that raw logging leaks secrets from `getMessage()`/`ErrorContext`. Then verify production adapters never use that pattern. Keep negative test outputs containing sentinels out of external monitoring sinks.

## 34. Testing Exception Chains and Fallbacks

A classifier can encounter:

- `CompletionException(CouchbaseException)`.
- Spring `DataAccessException(CouchbaseException)`.
- `CouchbaseException` with `context() == null`.
- Deeply nested cause chains.
- A `RuntimeException` whose message holds a fake token.

Tests must verify:

1. The classifier categorizes accurately by exception type.
2. Loggers never invoke `getMessage()` or `toString()`.
3. Unrecognized exceptions map to `UNKNOWN`.
4. Exceptions are never swallowed.
5. Public API responses omit tokens.
6. Global handlers never dump unfiltered stack traces.

Never rely solely on regex scrubbing to catch every secret: any unexpected token format slips straight through. **Allowlisted fields** are the primary control.

## 35. Testing SQL++ and Sub-Document Diagnostics

### 35.1. SQL++ Parameter Binding

Create query template `FIND_ORDERS_BY_CUSTOMER` using a sentinel email parameter. Force an index or timeout error and verify logs record the category and template ID while **omitting** the email, statement literals, and bind values.

### 35.2. Sub-Document Path Errors

On a test collection, issue `replace` against a missing JSON path. Diagnostics must emit only:

```json
{
  "operation": "UPDATE_SHIPPING_STATUS",
  "category": "PATH_ERROR",
  "schema_contract": "order-v2"
}
```

Verify raw `Exception.getMessage()` contains `documentId`, yet logs **never emit** it.

### 35.3. CAS Conflicts

Induce a stale CAS on an isolated fixture; log only `CAS_CONFLICT`, latency, and retry count. Never log before/after entity snapshots or raw CAS tokens.

### 35.4. Ambiguous Timeouts

Use fault injection or test doubles to simulate “server committed, response lost.” Log `TIMEOUT_AMBIGUOUS`/`UNKNOWN_COMMIT`, reconcile in memory via operation ID, and never log event bodies or blindly retry `increment`.

## 36. Testing Reactive Pipelines and Context Isolation

Run two concurrent requests A and B with distinct correlation IDs executing across different schedulers. Verify:

- Logs for A never contain B’s ID.
- Logs for B never contain A’s ID.
- Zero raw entity `toString()` or Reactor `log()` outputs.
- MDC is cleared cleanly or Reactor Context propagation behaves properly.
- Publishers subscribe strictly once as designed.
- Metric labels contain no correlation IDs.

Run this against the real logging/observability stack in integration tests, since mocks alone miss cross-thread MDC leakage.

## 37. Production-Readiness Test Matrix

| Area | Scenario | Expectation |
| --- | --- | --- |
| SDK context | `documentId` contains an email | Never reaches application logs. |
| SDK context | `service.statement` holds literals | Never reaches logs/traces. |
| SDK context | `context() == null` | Safe fallback event still emitted. |
| SDK context | SDK upgrade adds unknown fields | Allowlist schema stays intact and omits unknowns. |
| Exceptions | Nested causes contain bearer token | Raw stack/message never printed. |
| Spring translation | `DataAccessException` wraps SDK error | Proper category or safe fallback. |
| Async | `CompletionException` | Unwrapped by type; wrapper not logged raw. |
| Reactive | `Mono.onError` | Safe event emitted; signal payload not dumped. |
| Reactor context | Two concurrent requests | Zero cross-request correlation leakage. |
| Correlation | Client sends ID containing newline | Rejected or regenerated safely. |
| Identity | Document key holds email/tenant | Never logged raw. |
| HMAC | Small ID keyspace | No unsalted hashes; scoped key rotation enforced. |
| Query | Named parameters | Parameter values absent from logs. |
| Query | Literal secret in statement | Raw statement never exported. |
| KV | `PathNotFound` | Category + contract code only; no body logged. |
| CAS | Stale `@Version` | Conflict metric emitted; entity not printed. |
| Timeout | Ambiguous outcome | Unknown outcome reconciled; no blind retry. |
| Durability | Majority failure | Level/code logged; no node credentials. |
| SDK redaction | `FULL` set pre-init | Logs tagged and scrubbed properly on export. |
| Application logging | `FULL` enabled | App still never logs raw application inputs. |
| Event bus | Endpoint event | Mapped to category; object never printed. |
| Tracing | `db.statement`/params | Sensitive attributes omitted. |
| Metrics | Label cardinality | No document, user, or trace IDs in labels. |
| HTTP API | Internal exception | Safe error code + correlation only. |
| Multi-tenant | Tenant A queries Tenant B logs | Blocked by RBAC. |
| Retention | Expired logs | Purged per retention policy. |
| Support export | Shared artifact | Reviewed, redacted, and access-audited. |
| Collector | Processor failure | No fallback dumping raw payloads. |

## 38. Practice Exercises

### Exercise 1 — Identify Sensitive Fields in `ErrorContext`

Trigger a KV timeout on a test cluster using a fake document ID containing an email address. Consult SDK docs to inspect which fields can appear, then define an application allowlist **without** logging raw contexts.

### Exercise 2 — Safe Diagnostic Schema

Design a JSON event containing operation, category, `durationMs`, correlation ID, DB service, and logical collection. Write a JSON Schema or test rejecting `payload`, `documentId`, `sql`, `password`, and `exceptionMessage`.

### Exercise 3 — Exception Classifier

Build a classifier handling `DocumentNotFound`, `CasMismatch`, ambiguous/unambiguous timeouts, and unknown errors. Test nested causes and `DataAccessException`, asserting `getMessage()` is never used for classification.

### Exercise 4 — Sanitized HTTP Handler

Build a Spring `@RestControllerAdvice` returning `code` and `correlationId`. Throw a fake exception carrying a sentinel JWT in its message and verify the HTTP response excludes the sentinel and stack traces.

### Exercise 5 — Keyed HMAC Fingerprints

Only where required by a use case, implement `HMAC-SHA256` key tokens in tests. Contrast with unsalted SHA-256 regarding dictionary attacks on emails/phones, add key rotation/versioning, and verify the secret never leaks.

### Exercise 6 — SQL++ Parameterization

Convert a query containing a literal customer email to a named parameter. Trigger a query/index failure and log only the operation template ID, verifying the email and bind parameter stay out of logs and traces.

### Exercise 7 — Sub-Document Path Errors

On an order V2 fixture, send `replace` to a missing path and run a failing multi-spec mutation. Emit `PATH_ERROR` with the contract code; read raw JSON strictly **inside test assertions** while keeping production logs document-free.

### Exercise 8 — CAS and Retries

Trigger a CAS mismatch between two writers; log conflict rates and attempt counts without logging CAS tokens or document bodies. Implement a bounded reload-before-retry loop.

### Exercise 9 — Ambiguous Timeouts

Simulate lost responses after `increment` and `arrayAppend`. Reconcile in memory using `operationId`, logging `UNKNOWN_COMMIT`/`RECONCILED` without blind retries or event JSON dumps.

### Exercise 10 — SDK Log Redaction

Enable `LogRedaction.setRedactionLevel(RedactionLevel.FULL)` before creating `Cluster` in a test environment. Verify log tags and run `cblogredaction` during export. Prove with synthetic sentinels that app loggers still require allowlists.

### Exercise 11 — Event Bus and Telemetry

Configure the SDK event bus and threshold logging tracer in tests. Map events strictly to metric categories without printing `event.toString()`, verifying callbacks never block.

### Exercise 12 — Metrics Cardinality

Instrument `db_operation_total` with operation/category/service labels. Add tests blocking document IDs, tenant IDs, trace IDs, and emails from metric labels, and evaluate cardinality impact.

### Exercise 13 — Reactive MDC Isolation

Execute two concurrent `Mono` streams with distinct correlation IDs using context propagation. Assert zero cross-request ID leakage and zero raw `onNext` entity logging.

### Exercise 14 — Support Incident Export

Simulate a staging incident and assemble a bundle of safe app logs, metrics, scrubbed traces, and redacted SDK logs. Document approval, download, retention, and deletion checklists, verified with secret sentinels.

### Exercise 15 — Security Regression After SDK Upgrade

Maintain a test suite testing both legacy and extended synthetic `ErrorContext` payloads with unfamiliar fields. Ensure only allowlisted fields emit and behavior holds when context is null/volatile without rigid JSON fallback dumps.

## 39. Self-Check Questions

1. Why can logging a raw `CouchbaseException` reveal `documentId` or SQL++ statements?
2. Is `CouchbaseException.context()` guaranteed non-null?
3. Are `ErrorContext` field names and values guaranteed stable across SDK releases?
4. Which fields identify a CAS conflict without logging document bodies?
5. Why is a document key like `customer::email` considered sensitive data?
6. Why is `log.error("failed", exception)` unsafe by default?
7. Do SLF4J `{}` placeholders automatically redact inputs?
8. What is the difference between allowlisting and regex/blocklist redaction?
9. When is a logical collection alias safer than raw bucket/scope/collection names?
10. How does an application correlation ID differ from an SDK request ID?
11. Is a correlation ID the same as an idempotency key?
12. Why should you not blindly trust client-supplied `X-Request-ID` headers?
13. Why is plain SHA-256 on an email insufficient for privacy?
14. How must HMAC fingerprint keys be protected and rotated?
15. Is an HMAC token completely anonymous data?
16. When should you skip fingerprinting document IDs altogether?
17. Why can SQL++ named parameters still leak via logging?
18. Why log query template IDs instead of raw SQL statements?
19. Does SQL++ parameterization protect arbitrary dynamic bucket or field identifiers?
20. How do `@Field` annotations and schema versions help debug `PATH_ERROR`?
21. Why avoid logging raw `MutateInSpec` or request option objects?
22. Does a sub-document multi-spec failure mean partial changes committed?
23. How do `CasMismatchException` and `AmbiguousTimeoutException` differ regarding retries?
24. Why must `increment` and `arrayAppend` never be retried blindly?
25. What outcome should be logged upon an ambiguous write?
26. Should raw `last_operation_id` values be logged to debug retries?
27. Does `DurabilityLevel.MAJORITY` eliminate the need to keep credentials out of logs?
28. Can Spring `DataAccessException` wrap underlying SDK causes?
29. Which category should a classifier return when an exception is unrecognized?
30. Why avoid using `getMessage()` to drive domain policy?
31. How should a `CompletionException` be classified?
32. What risks does Reactor `Mono.log()` introduce?
33. Why does thread-local `MDC` break easily on WebFlux?
34. Does OpenTelemetry sampling remove secrets from sampled spans?
35. Which metric labels cause high cardinality and PII exposure?
36. Does SDK `RedactionLevel.FULL` scrub custom application logs and HTTP responses?
37. Why is SDK log redaction a two-stage process?
38. Why must redaction be enabled prior to SDK initialization?
39. Should an event bus callback block to send HTTP calls to a log collector?
40. When can a public HTTP 404 disclose resource existence?
41. Why do support bundles require dedicated authorization and retention controls?
42. Into which inputs should secret-sentinel tests inject fake tokens?
43. Why are mock-logger assertions alone insufficient?
44. Should raw host/IP/channel IDs be exposed on broad dashboards?
45. When SQL++ misses a record right after a KV mutation, why check GSI consistency?
46. When `PATH_ERROR` spikes after a release, how do you investigate without opening customer JSON?
47. Why avoid disabling retry policies solely from error message text?
48. What properties make a diagnostic event “safe yet sufficiently actionable”?

## 40. References

- [Couchbase Java SDK — Handling Errors](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): `CouchbaseException`, `ErrorContext`, ambiguous/unambiguous timeouts, retries, and volatile context fields.
- [Couchbase Java SDK — Error Messages](https://docs.couchbase.com/java-sdk/current/ref/error-codes.html): exception types and per-service error taxonomy.
- [Couchbase Java SDK — Logging & Log Redaction](https://docs.couchbase.com/java-sdk/current/howtos/collecting-information-and-logging.html): SLF4J, event bus, `LogRedaction`, `RedactionLevel`, and `cblogredaction`.
- [Couchbase Java SDK — Request Tracing](https://docs.couchbase.com/java-sdk/current/howtos/observability-tracing.html): threshold tracing, OpenTelemetry, and parent spans.
- [Couchbase Java SDK — Metrics Reporting](https://docs.couchbase.com/java-sdk/current/howtos/observability-metrics.html): `LoggingMeter`, Micrometer, and OpenTelemetry metrics.
- [Couchbase JVM Core IO — RedactionLevel](https://docs.couchbase.com/sdk-api/couchbase-core-io/com/couchbase/client/core/logging/RedactionLevel.html): semantics of `NONE`, `PARTIAL`, and `FULL`.
- [Spring Data Couchbase — CouchbaseExceptionTranslator](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/CouchbaseExceptionTranslator.html): translation into Spring `DataAccessException`.
- [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): template operations and Spring Data/SDK pathways.
- [Couchbase Java SDK — Query Operations](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): SQL++ parameter binding and `QueryOptions`.
- [Spring Observability — Micrometer Observation](https://docs.spring.io/spring-framework/reference/integration/observability.html): instrumentation rules and correlation.
- [OpenTelemetry — Semantic Conventions for Database Client Spans](https://opentelemetry.io/docs/specs/semconv/database/database-spans/): database span attributes and sensitive attribute risks.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data minimization, log injection, confidentiality, and log operations.

> **Conclusion:** Diagnose Spring Data Couchbase failures through **type-based exception classification, fixed operation codes, trusted correlation IDs, latency, retry/outcome markers, and metrics**—never by printing raw `CouchbaseException`, `ErrorContext`, SQL++, document IDs, or JSON bodies. `ErrorContext` aids investigation yet can hold secrets and uses a volatile schema; SDK log redaction is an extra safeguard, not a replacement for an application allowlist. Across CAS conflicts, ambiguous timeouts, and durability failures, preserve business semantics and execute proper reconciliation. **Good observability cuts incident resolution time without creating a secondary data leak.**
