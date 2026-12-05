# Capturing Error Context and Translating It into Appropriate API Responses

In **Spring Data Cassandra**, an error from Apache Cassandra can surface as an exception from a repository, `CassandraTemplate`, the driver, or the network layer. Returning raw `exception.getMessage()` to HTTP clients can leak CQL statements, table names, node addresses, and even data values. Conversely, returning `500` for every error without capturing context makes it hard for operators to distinguish an invalid query, an overloaded cluster, a connection error, or simply a missing record.

This lesson belongs to the **Error Handling** chapter of **SPRING_DATA_CASSANDRA**. It focuses on designing a traceable handling pipeline that explains errors server-side while giving clients **HTTP status codes, business error codes, and safe recovery guidance**. Examples use Spring Boot 3, Spring MVC, Spring Data Cassandra, entity mapping, repositories/`CassandraTemplate`, and CQL queries; reactive applications should adapt how context propagates.

## 1. Separate Three Concerns: Detection, Classification, Disclosure

```mermaid
flowchart TD
    A[HTTP request] --> B[Validation / business logic]
    B --> C[Repository or CassandraTemplate]
    C --> D[Java driver / Cassandra cluster]
    D --> E{Succeeded?}
    E -->|Yes| F[Return data or write outcome]
    E -->|No| G[Exception / conditional result]
    B -->|Invalid input data| G
    G --> H[Attach requestId, operation, error category]
    H --> I[Internal logs, metrics, traces]
    H --> J[Map to HTTP status and ProblemDetail]
    J --> K[Safe response to client]
```

- **Detection:** identify whether the failure occurred during request validation, CQL creation/value binding, connectivity, Cassandra execution, or reading results.
- **Classification:** decide whether this is a request/business error, implementation/schema bug, transient infrastructure fault, or indeterminate write outcome.
- **Disclosure:** return the minimal information needed for the client to act. Technical details go only to controlled internal logs/traces.

The same technical exception may require different handling depending on the operation. For instance, a **read** timeout typically suits bounded retries, whereas a **write** timeout does not prove the write failed: Cassandra may have already applied the mutation even though the client received no acknowledgment.

## 2. Capturing Enough Context to Investigate

### 2.1. Fields Worth Recording

| Group | Suggested Fields | Purpose |
| --- | --- | --- |
| Request tracking | `requestId`, `traceId`, `spanId` if provided by tracing | Correlates API logs with related spans and events. |
| Business | Operation name such as `findOrdersByCustomer`, HTTP method, templated route | Pinpoints the failing flow without logging sensitive parameters. |
| Cassandra | Keyspace, table, query/statement name, `SELECT`/`INSERT`/`UPDATE`/`DELETE` kind, consistency level | Compares failures against partition key design, indexes, and read/write settings. |
| Timing/cost | Timestamp, elapsed time, configured timeout, retry attempt count | Separates fast failures from long waits; tracks retry impact. |
| Diagnostics | Exception class, root cause class, error category, driver error code if present | Enables investigation without returning raw messages to clients. |
| Write outcome | Operation kind, acknowledgment received or not, presence of LWT or idempotency key | Evaluates likelihood of an indeterminate write outcome. |
| Scope | Environment name, service version, deployment build, node/coordinator info if provided by driver | Correlates incidents with deployments or cluster state. |

Not every field is always available. For example, coordinator/node details are exposed by the driver depending on error type and tracing setup; never fabricate placeholder values. **Never log passwords, tokens, full payloads, CQL with interpolated values, keyspaces carrying sensitive info, or personal identifier keys** unless justified under proper data-protection controls. For metrics, never use `requestId` or UUIDs as labels, as that causes cardinality explosion.

Example structured log entry (illustrative values, containing no CQL bind values):

```json
{
  "event": "cassandra.operation.failed",
  "requestId": "d6260c28-978a-4a2a-9f90-c74a2367028a",
  "operation": "findOrdersByCustomer",
  "table": "orders_by_customer",
  "statementKind": "SELECT",
  "consistency": "LOCAL_QUORUM",
  "elapsedMs": 180,
  "errorCategory": "DATASTORE_TIMEOUT",
  "rootExceptionType": "ReadTimeoutException"
}
```

This is a suggested structure, not a log automatically emitted by Spring Data. Explicitly capture available fields at the database access boundary or via instrumentation; `elapsedMs` and `consistency` must record only actually measured or configured values.

### 2.2. Generating a Correlation ID for Every HTTP Request

You can use `OncePerRequestFilter` to generate a server-controlled identifier and place it in request attributes, response headers, and MDC. Example for Spring MVC/Servlet:

```java
import java.io.IOException;
import java.util.UUID;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public class RequestIdFilter extends OncePerRequestFilter {
    public static final String ATTRIBUTE = "app.requestId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain
    ) throws ServletException, IOException {
        String requestId = UUID.randomUUID().toString();
        request.setAttribute(ATTRIBUTE, requestId);
        response.setHeader("X-Request-ID", requestId);

        try (MDC.MDCCloseable ignored =
                     MDC.putCloseable("requestId", requestId)) {
            chain.doFilter(request, response);
        }
    }
}
```

MDC allows log patterns or JSON loggers to attach `requestId` automatically to logs emitted **on the thread carrying the MDC**. The `try-with-resources` block clears the value when the request finishes on that thread, preventing ID leakage across pooled threads. Do not assume MDC propagates automatically across `CompletableFuture`, schedulers, or Reactor: for Spring WebFlux/reactive and async tasks, use Reactor Context, Micrometer Context Propagation, or your system's context-propagation mechanism.

If you choose to accept `X-Request-ID` from a client or gateway, validate length, character set, trust boundary, and header acceptance policy; the example above **always generates the ID** to prevent arbitrary client input from entering logs.

## 3. Interpreting Spring Data Cassandra and Driver Errors Correctly

Because multiple exception layers exist, classify based on **root cause combined with the actual operation**, not merely the outermost class name.

| Source / Symptom | Common Meaning | Action Needed |
| --- | --- | --- |
| `MethodArgumentNotValidException` or HTTP parameter conversion failure | Client body/path/query parameter is invalid | Return a clear request error; do not call Cassandra. |
| Repository returns `Optional.empty()` / no rows | Valid query found no matching data | Use endpoint semantics to return `404`, empty list, or equivalent. |
| Driver `InvalidQueryException`, `SyntaxError` | CQL violates key/index rules, missing column, syntax error, etc. | Inspect schema, query, and deployment; usually a service-side bug. |
| Mapping/conversion/codec error | Entity or Java value incompatible with CQL column | Inspect `@Table`, `@PrimaryKey`, converters, and data types. |
| Spring `QueryTimeoutException`, driver timeout errors | No timely response within timeout threshold | Determine whether read or write and whether outcome may be indeterminate. |
| Unavailable/overloaded/unreachable node errors | Cluster cannot serve under current conditions | Check cluster health, consistency, retry policy, capacity, and connectivity. |
| Conditional write (LWT) returns `[applied] = false` | Write condition not met; may be a **valid outcome**, not an exception | Map to a business response such as conflict when appropriate. |

Spring Data may translate driver exceptions into `DataAccessException` subclasses; direct driver calls may surface different exceptions. Due to differences in driver/Spring versions and invocation paths, **do not hard-code a single rigid mapping solely across the class names listed above**. Inspect `getCause()`, `getMostSpecificCause()` on `DataAccessException`, statement type, and operation context.

An **invalid CQL** error caused by programming bugs or schema drift does not become `400 Bad Request` merely because Cassandra uses the word "invalid". The client may have sent an entirely valid request. Likewise, an `Unauthorized` error from Cassandra's connection credentials is a configuration/permission bug of **the service**, not a reason to return `401` to API callers.

## 4. Rules for Mapping Errors to HTTP Status Codes

The following table is a **reference policy** for Spring MVC APIs calling Cassandra. Stay consistent with your API contract and real scenarios.

| Scenario | HTTP | Suggested Public Error Code | Rationale |
| --- | --- | --- | --- |
| Malformed JSON, invalid UUID format, Bean Validation failure | `400 Bad Request` | `INVALID_REQUEST` | Client can fix input. |
| A resource looked up by ID does not exist | `404 Not Found` | `ORDER_NOT_FOUND` | Query succeeded, yet resource is absent. |
| Business rule violation, order already exists, or LWT rejected due to conflict | `409 Conflict` | `ORDER_CONFLICT` | Client must refresh or alter the request. |
| Invalid CQL, mapping bug, undeployed keyspace/table, programming bug | `500 Internal Server Error` | `INTERNAL_ERROR` | Fix application code or schema; do not tell clients to fix CQL. |
| Cassandra temporarily unavailable, overloaded, or connection errors classified as transient | `503 Service Unavailable` | `DATASTORE_UNAVAILABLE` | Service is temporarily unable to fulfill the request. |
| Datastore timeout; service policy treats it as a transient dependency failure | `503 Service Unavailable` | `DATASTORE_TIMEOUT` | Never treat timeouts as client input errors. |
| API rate limit enforced by **the API itself** | `429 Too Many Requests` | `RATE_LIMITED` | Use only when an API-level rate limit policy actually triggered. |

`504 Gateway Timeout` is generally suited when the service is genuinely acting as a **gateway/proxy** and times out waiting for an upstream response per system contract; business applications calling Cassandra need not return `504` by default. Do not map Cassandra overload directly to `429` or datastore auth failures to `401/403`. Send `Retry-After` only when backed by a valid policy/wait estimate, never an arbitrary number.

Notes on query outcomes:

- A `SELECT` returning an **empty list** is usually `200 OK` with `[]` (or pagination envelope), not `404`.
- `findById` returning empty corresponds to `404` when the route represents a single resource.
- When `INSERT IF NOT EXISTS` returns `[applied] = false`, decide `409` based on deduplication and idempotency rules; the driver will not necessarily throw an exception.
- Write timeouts may carry **outcome unknown** semantics. Before telling clients to resubmit, provide status-check or idempotency-key mechanisms so duplicate orders/transactions are avoided.

## 5. Designing Response Contracts with Problem Details

Spring Framework 6 / Spring Boot 3 includes `ProblemDetail` to represent Problem Details error responses (RFC 9457). A safe response should contain:

- `type`: stable error type identifier (can default to `about:blank`).
- `title`, `status`, `detail`: concise, understandable description revealing no Cassandra internals.
- `code`: stable machine-readable code defined by the API contract.
- `requestId`: matching the `X-Request-ID` header so users can quote it when reporting issues.

Example response when queries fail due to a transient dependency outage:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
X-Request-ID: d6260c28-978a-4a2a-9f90-c74a2367028a

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "The service is temporarily unable to process the request.",
  "code": "DATASTORE_UNAVAILABLE",
  "requestId": "d6260c28-978a-4a2a-9f90-c74a2367028a"
}
```

Never include fields such as `clusterHost`, CQL, stack traces, keyspace names, table names, datastore usernames, SQL/CQL parameters, or raw driver messages in the response. Even if the client sends `debug=true`, only authorized internal observability systems may view sensitive diagnostics.

## 6. `@RestControllerAdvice` Example with Spring MVC

Below is an illustrative **minimal, intentional** policy. `OrderNotFoundException` and `OrderConflictException` are application-defined business exceptions; the service throws them after verifying domain state, never merely because Cassandra is unreachable.

```java
import jakarta.servlet.http.HttpServletRequest;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.dao.QueryTimeoutException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

class OrderNotFoundException extends RuntimeException {}
class OrderConflictException extends RuntimeException {}

@RestControllerAdvice
public class ApiErrorAdvice {
    private static final Logger log =
            LoggerFactory.getLogger(ApiErrorAdvice.class);

    // Only known request validation/decoding errors return 400.
    @ExceptionHandler({
        MethodArgumentNotValidException.class,
        MethodArgumentTypeMismatchException.class,
        HttpMessageNotReadableException.class
    })
    public ResponseEntity<ProblemDetail> badRequest(
            Exception ex, HttpServletRequest request) {
        return respond(HttpStatus.BAD_REQUEST,
                "INVALID_REQUEST", "Invalid request payload.", request);
    }

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ProblemDetail> notFound(
            OrderNotFoundException ex, HttpServletRequest request) {
        return respond(HttpStatus.NOT_FOUND,
                "ORDER_NOT_FOUND", "Order not found.", request);
    }

    @ExceptionHandler(OrderConflictException.class)
    public ResponseEntity<ProblemDetail> conflict(
            OrderConflictException ex, HttpServletRequest request) {
        return respond(HttpStatus.CONFLICT,
                "ORDER_CONFLICT", "Order state does not allow this operation.",
                request);
    }

    // Explicitly classifies Spring-translated QueryTimeoutException.
    @ExceptionHandler(QueryTimeoutException.class)
    public ResponseEntity<ProblemDetail> datastoreTimeout(
            QueryTimeoutException ex, HttpServletRequest request) {
        log.warn("event=cassandra.timeout requestId={} type={}",
                id(request), ex.getClass().getName());
        return respond(HttpStatus.SERVICE_UNAVAILABLE,
                "DATASTORE_TIMEOUT",
                "The service is temporarily unable to process the request.", request);
    }

    // Conservative default: unclassified datastore errors are server-side errors.
    @ExceptionHandler(DataAccessException.class)
    public ResponseEntity<ProblemDetail> dataAccess(
            DataAccessException ex, HttpServletRequest request) {
        Throwable root = ex.getMostSpecificCause();
        log.error("event=cassandra.failure requestId={} wrapper={} rootType={}",
                id(request), ex.getClass().getName(),
                root.getClass().getName());
        return respond(HttpStatus.INTERNAL_SERVER_ERROR,
                "INTERNAL_ERROR", "An internal error occurred.", request);
    }

    private ResponseEntity<ProblemDetail> respond(
            HttpStatus status, String code, String detail,
            HttpServletRequest request) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(status, detail);
        body.setProperty("code", code);
        body.setProperty("requestId", id(request));
        return ResponseEntity.status(status).body(body);
    }

    private static String id(HttpServletRequest request) {
        Object value = request.getAttribute(RequestIdFilter.ATTRIBUTE);
        return value instanceof String ? (String) value : "unknown";
    }
}
```

This example **does not attempt to catch every** driver exception directly: it handles Spring-translated exceptions and two business exceptions. When a system uses the driver directly, reactive APIs, or connection errors wrapped differently, add a data-layer adapter to translate them into explicit **internal error categories**, then map those categories in advice. Never catch every `RuntimeException` and return `503`, as that hides programming bugs.

If you want to return `503` for unavailable/overloaded states, **accurately identify** those states from the driver and exception translator matching your library versions. `DataAccessException` is far too broad to assume all subclasses are transient. Even `QueryTimeoutException` does not tell you whether a write applied; retry rules must still evaluate the specific operation.

### When Should Stack Traces Also Be Logged?

In the example, default logs record error codes and exception types, avoiding accidentally printing query values. During deeper incident investigation, stack traces and original messages can be written to an **access-controlled internal log channel with secret redaction, bounded retention, and sampling**. Tune logger levels to match the sensitivity of the driver/ORM in use; never enable logging of all bound values in production.

## 7. Capture Context in Service/Repository Rather Than Guessing in Advice

`@RestControllerAdvice` sees the HTTP request and the exception, yet usually does not know which CQL operation ran, its consistency level, its timeout, or **whether a write succeeded**. Capture those details right around repository or `CassandraTemplate` calls.

Example read-only service measuring duration and logging context with stable labels:

```java
@Service
public class OrderQueryService {
    private static final Logger log =
            LoggerFactory.getLogger(OrderQueryService.class);

    private final OrderByIdRepository repository;

    public OrderQueryService(OrderByIdRepository repository) {
        this.repository = repository;
    }

    public OrderById load(UUID orderId) {
        long started = System.nanoTime();
        try {
            // Read by partition key order_id of table orders_by_id.
            return repository.findById(orderId)
                    .orElseThrow(OrderNotFoundException::new);
        } catch (DataAccessException ex) {
            long elapsedMs =
                    java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - started);
            log.warn("event=cassandra.operation.failed operation=findOrderById "
                    + "table=orders_by_id durationMs={} exceptionType={}",
                    elapsedMs, ex.getClass().getName());
            throw ex; // Preserve exception type for downstream advice classification.
        }
    }
}
```

This snippet assumes `OrderByIdRepository`, `OrderById`, and `OrderNotFoundException` are already defined; entity `OrderById` maps a table whose partition key is `order_id`. Unrelated import statements are omitted for readability.

When using `CassandraTemplate.selectOne(Query, Entity.class)`, context capture sits at the same boundary. A `SELECT` using the wrong partition key or requiring `ALLOW FILTERING` must be fixed in query/table design first; mapping the error to `503` does not solve the cause. For list queries, track paging/fetch size and per-page load duration; never log full query results.

**Do not log the exact same exception at every layer.** Pick one primary logging boundary that holds full operation + context; advice can attach the response code and request ID or emit a concise summary. If logging at both layers, use `requestId` and event names to deduplicate records in your observability pipeline.

## 8. Write Timeouts and Idempotency

Suppose a client sends `POST /orders`, the app issues an `INSERT` to Cassandra, and a timeout occurs before confirmation arrives.

1. You cannot conclude the order **was definitely not created** solely from the timeout. Partial or full replicas may have already persisted the data depending on timeout/consistency type.
2. If the client resends a request generating a new ID, the system can create **two orders**. For non-idempotent writes or writes with side effects, automatic retries are risky.
3. Design an API-managed **idempotency key** or stable order identifier; apply post-timeout state checks and business-appropriate reconciliation.
4. For LWT (lightweight transactions), inspect `[applied]` when **a normal response arrives**. `[applied] = false` is not the same as a timeout and does not automatically signify a cluster outage.
5. If an outcome cannot be confirmed immediately, return a safe response communicating indeterminate status per API contract; optionally expose a lookup endpoint keyed by request/idempotency key.

```mermaid
flowchart TD
    A[Client sends POST with idempotency key] --> B[Service validates request]
    B --> C[Execute write via Spring Data]
    C --> D{Confirmation received?}
    D -->|Succeeded| E[Return stable result]
    D -->|Confirmed conflict| F[409 per business rules]
    D -->|Timeout / lost response| G[Write outcome may be indeterminate]
    G --> H[Safely record requestId, operation, idempotency key]
    H --> I[Look up / reconcile state before retrying]
```

Idempotency keys themselves may be sensitive data; if logged, follow data-governance policies and consider logging only non-sensitive correlation hashes. Never assume higher consistency levels completely eliminate indeterminate states on timeouts.

## 9. Operations: Metrics, Tracing, and Alerting

After mapping errors to HTTP status codes, monitor them to separate traffic spikes from deployment bugs:

- **Metrics:** error rates by `operation`, `errorCategory`, `status`; p50/p95/p99 latency; driver wait time; retry counts; connection/pool saturation. Use labels with small, bounded value sets.
- **Distributed tracing:** attach spans for HTTP requests and Cassandra calls via configured instrumentation; store `traceId` for correlation, and never collect query bind values by default.
- **Alerting:** alert on `5xx`, timeout, and unavailable/overloaded rates over meaningful windows; factor in request volume and baselines to avoid noisy alerts.
- **Resilience:** bounded timeouts, retries/backoff, and circuit breakers where appropriate. Allowing read or write retries must depend on idempotency and indeterminate-outcome semantics.
- **Error isolation:** check Cassandra and application health separately; never equate datastore auth errors, schema mismatches, or resource exhaustion with transient infrastructure blips.
- **Environment verification:** test mappings on your actual Spring Data Cassandra + driver versions; verify logs, JSON responses, correlation headers, and metrics for every error category.

In services using `Spring Data Cassandra`, consistency, paging, and query-driven table design directly shape latency and stability. Timeouts or multi-page read failures are sometimes symptoms of oversized partitions or multi-partition queries rather than merely low timeout thresholds.

## 10. Practice Scenarios and Checklist

### Scenario A: Server-Generated CQL Query Rejected

A repository queries `orders_by_customer` by `status` even though the table's partition key is `customer_id` and no suitable access path exists. Cassandra returns a filtering/key-constraint error.

**Analysis:** The client's input may be completely valid. This is a query or schema design bug; return `500 INTERNAL_ERROR` with `requestId` to the client while logging operation name, table name, and error type so engineers can fix the CQL or add a query-serving table. Never return raw CQL to clients and never slap on `ALLOW FILTERING` as a blanket fix.

### Scenario B: Valid GET, Missing Record

`GET /orders/{id}` receives a valid UUID, the repository queries by partition key, and returns `Optional.empty()`. The service throws `OrderNotFoundException` so advice returns `404 ORDER_NOT_FOUND`. This is not a Cassandra failure; do not increment `datastore.failure` metrics.

### Scenario C: Cassandra Timeout After Receiving a Write Request

`POST /orders` times out. The response may be `503 DATASTORE_TIMEOUT` per policy, yet the client needs to know how to **check order status via identifier/idempotency key** before retrying. Logs record operation, request ID, and whether confirmation was received; never assert "write failed" without proof.

### Pre-Deployment Checklist

| Question | Expectation |
| --- | --- |
| Are input errors, not-found, business conflicts, CQL/schema bugs, and cluster faults separated? | Explicit mapping table and examples exist for every category. |
| Do responses include stable `code`, `requestId`, and safe content? | Clients know whether to fix inputs, poll status, or retry safely. |
| Do logs capture operation, error type, duration, and request correlation? | Investigable without leaking PII or bind values. |
| Are reads and writes distinguished on timeout? | Retries never duplicate data or cause unintended effects. |
| Tested against real schema, driver, and Spring versions? | Errors classify accurately even when wrapped or translated. |
| Measured impact of paging, partition size, consistency, and retries? | Data-model flaws are never masked by raising timeouts or full-table scans. |

## Conclusion

**A good API response is accurate about responsibility and helpful for the client's next step; a good error log holds enough context for engineers to pinpoint the cause.** With Spring Data Cassandra, capture details at the right data access layer, trace every request, distinguish CQL/mapping bugs from infrastructure faults and indeterminate writes, and use Problem Details contracts to return stable, safe messages.
