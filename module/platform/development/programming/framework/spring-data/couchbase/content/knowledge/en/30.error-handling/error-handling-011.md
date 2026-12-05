# Translating Data Errors into Appropriate API Responses in Spring Data Couchbase

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **input errors**, **business errors**, **missing data errors**, **write conflicts**, **infrastructure failures**, and **ambiguous write outcomes** when applications use Spring Data Couchbase.
2. Design the error-translation boundary across **Couchbase Java SDK → Spring Data repository / CouchbaseTemplate → application service → REST API**, preventing HTTP controllers from coupling directly to internal exception names.
3. Map common scenarios accurately to HTTP `400`, `401`, `403`, `404`, `409`, `412`, `428`, `422`, and `5xx` codes when appropriate, while knowing when **not** to turn data errors into client errors.
4. Use Spring Boot `ProblemDetail` (RFC 9457) and `@RestControllerAdvice` to expose a consistent contract containing `type`, `title`, `status`, `detail`, `instance`, `code`, and `traceId`.
5. Properly handle `OptimisticLockingFailureException` / CAS conflicts, duplicate keys, TTL expiry, query index lag, broken document mapping, timeouts, durability failures, and transaction exceptions.
6. Distinguish mutations **definitely not applied** from mutations **possibly applied with a lost response**, and design idempotency and status lookup APIs for ambiguous outcomes.
7. Apply the same policy consistently across synchronous and reactive repositories without dropping error signals, over-retrying automatically, or leaking credentials.
8. Write unit tests, controller tests, SDK integration tests, and contract tests verifying that the API returns **the right status, problem code, and final data state**.
9. Organize logging, tracing, metrics, rate limiting, SLOs, and runbooks for production error handling.

This lesson belongs to the **Error Handling** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase data access layer with Spring Data document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries; designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs for performance, consistency, and operability.

> **Key contract:** An HTTP status describes what **clients are allowed to understand and act upon**, not a raw copy of a Couchbase exception name. The exact same `DocumentNotFoundException` may map to `404` in a GET API, yet map to `409` when an order-confirmation step requires the document to still exist. You must evaluate **business context** before responding.

## 1. Why a Couchbase Error Is Not 1-to-1 with an HTTP Status

Suppose a retail application exposes these APIs:

~~~text
GET    /api/orders/{id}                 Read an order
POST   /api/orders                      Create an order with Idempotency-Key
PUT    /api/orders/{id}                 Update with If-Match
DELETE /api/orders/{id}                 Cancel/delete per policy
POST   /api/orders/{id}/confirm         Confirm and reserve inventory
GET    /api/orders?customerId=...       Search via SQL++
GET    /api/operations/{requestId}      Look up operation progress or outcome
~~~

Different operations traverse different Couchbase paths:

| API | Data path | Risks |
| --- | --- | --- |
| GET by id | KV `findById` | Missing / expired TTL, mapping error |
| POST | `insert` or repository save | Duplicate ID, invalid data, write timeout |
| PUT | Read-modify-write with `@Version` | Stale CAS, concurrent deletion |
| DELETE | KV remove | Missing key, race condition |
| Confirm | Transaction Order + Inventory | Rollback, commit ambiguous, out of stock |
| Search | SQL++ / Index Service | Index lag, missing index, timeout, malformed query |
| Async submit | Reactive repository/service | Publisher error, cancellation, unsubscribed pipeline |

A document missing from KV can happen because:

- The client passed a genuinely non-existent ID.
- The document hit TTL expiry and is no longer readable via KV.
- The service is targeting the wrong bucket/scope/collection.
- Another request already completed a delete operation.
- The record was just created in another cluster and replication has not caught up yet.
- The adapter uses a repository with an unexpected type filter or alias.

Returning the same `404` for all of these cases can **mask a severe configuration bug**.

### 1.1. Four Layers of Responsibility

~~~mermaid
flowchart TD
    HTTP["HTTP Controller"] --> APP["Application / Domain Service"]
    APP --> PORT["Persistence port / Repository adapter"]
    PORT --> SDK["Spring Data Couchbase / Java SDK"]
    SDK --> SERVER["Couchbase Server"]
    SERVER --> SDK
    SDK --> CLASS["Classify storage failure"]
    CLASS --> APP
    APP --> DECISION["Decide business meaning"]
    DECISION --> HTTP
    HTTP --> PROBLEM["HTTP Response / ProblemDetail"]
~~~

The **SDK adapter** understands technical failure classes: CAS mismatch, not found, query failed, durability impossible, timeout. The **application service** understands the operation underway: optional lookup, creation, order confirmation, refund. The **controller/advice** translates the outcome into a public contract without leaking stack traces, SQL++, or cluster metadata.

### 1.2. What Not to Do

~~~java
@RestController
class BadOrderController {

    @GetMapping("/api/orders/{id}")
    Object get(@PathVariable String id) {
        try {
            return repository.findById(id).orElseThrow();
        } catch (Exception ex) {
            // WRONG: every error turns into 404.
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, ex.getMessage());
        }
    }
}
~~~

A connection reset, a mapping failure on legacy JSON, or a missing Query Index must never be presented as “order not found.” Moreover, `ex.getMessage()` from the SDK can contain keyspaces, IDs, statements, and internal details unsuitable for clients.

### 1.3. Domain Errors Are Fundamentally Different from Storage Errors

For instance, `StockNotEnoughException` is not a Couchbase failure; it is a business decision reached after reading the latest inventory. A transaction might fail because of it, yet the client should receive an out-of-stock problem, **not** a generic “Couchbase transaction failed” message.

Conversely, `AuthenticationFailureException` when the SDK connects to Couchbase with invalid credentials is a **server-side configuration incident**, and should never return `401 Unauthorized` to shoppers (who never supplied Couchbase credentials).

## 2. Designing a Stable Problem Details Contract

Spring Framework 6+ / Spring Boot 3+ supports `org.springframework.http.ProblemDetail`, aligned with **Problem Details for HTTP APIs (RFC 9457)**.

Example API response:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req-7e9b

{
  "type": "https://api.example.invalid/problems/order-version-conflict",
  "title": "Order version conflict",
  "status": 409,
  "detail": "The order has changed. Please reload before updating.",
  "instance": "/api/orders/order-123",
  "code": "ORDER_VERSION_CONFLICT",
  "traceId": "01JTEST9H4V"
}
~~~

The URL `example.invalid` is an unreachable illustrative placeholder; production systems should register their own stable error documentation namespace. The `code` extension field lets clients switch on errors contractually, while `title`/`detail` target users and can be localized.

### 2.1. Field Semantics

| Field | Source | Recommendation |
| --- | --- | --- |
| `type` | Problem type identifier | Stable URI keyed by error code, never exception class |
| `title` | Short generic name for the problem class | Free of PII |
| `status` | Actual HTTP status code | Must match response status |
| `detail` | Specific situation description | Sanitized, helpful, exposes no infrastructure |
| `instance` | Request path | Omit query tokens/secrets if URL contains sensitive data |
| `code` | Public business error code | Stable for client handling |
| `traceId` | Trace correlation | Safe ID for support log lookup |
| `requestId` | Business idempotency/operation ID | Include only if the caller is authorized to see it |
| `retryable` | API policy, never raw exception inference | Enable only when genuinely safe |
| `violations` | Field-level validation errors | Do not echo sensitive values |

Do not send `debugMessage`, `stackTrace`, `sqlpp`, `clusterHostname`, `bucketPassword`, or cause chains externally by default. Internal logs can retain redacted causes per policy, while public responses adhere to the clean contract.

### 2.2. Standardizing Public Error Codes

~~~text
VALIDATION_FAILED
ORDER_NOT_FOUND
ORDER_ALREADY_EXISTS
ORDER_VERSION_CONFLICT
ORDER_PRECONDITION_REQUIRED
ORDER_PRECONDITION_FAILED
ORDER_INVALID_TRANSITION
INVENTORY_INSUFFICIENT
REQUEST_ALREADY_PROCESSED
REQUEST_PAYLOAD_MISMATCH
DEPENDENCY_UNAVAILABLE
DEPENDENCY_TIMEOUT
WRITE_OUTCOME_UNKNOWN
QUERY_TEMPORARILY_UNAVAILABLE
INTERNAL_DATA_ERROR
INTERNAL_ERROR
~~~

You do not need a separate `code` per SDK exception: different SDK releases may throw different subtypes while the HTTP policy stays constant.

## 3. HTTP Mapping Table by Operation Semantics

| Context | Suggested HTTP | Public `code` | Rationale |
| --- | --- | --- | --- |
| Malformed JSON body / wrong request type | `400 Bad Request` | `INVALID_REQUEST` | Request cannot be parsed |
| Bean Validation missing/invalid field | `400` or `422` per contract | `VALIDATION_FAILED` | Client must fix input |
| Unauthenticated caller | `401 Unauthorized` | `AUTHENTICATION_REQUIRED` | **API client** authentication failure |
| Caller lacks permission on Order | `403 Forbidden` | `ACCESS_DENIED` | Application authorization failure |
| GET valid Order ID that does not exist | `404 Not Found` | `ORDER_NOT_FOUND` | Resource missing per contract |
| POST create with already-existing ID | `409 Conflict` | `ORDER_ALREADY_EXISTS` | Conflicts with existing state |
| PUT updating entity with stale CAS | `409` | `ORDER_VERSION_CONFLICT` | Without HTTP conditional headers |
| PUT with `If-Match` failing ETag match | `412 Precondition Failed` | `ORDER_PRECONDITION_FAILED` | HTTP conditional request failed |
| PUT requiring `If-Match` when omitted | `428 Precondition Required` | `ORDER_PRECONDITION_REQUIRED` | Precondition header required |
| Confirming a cancelled/completed Order | `409` | `ORDER_INVALID_TRANSITION` | Business state conflict |
| Insufficient inventory | `409` or `422` per API | `INVENTORY_INSUFFICIENT` | Business rejection; no blind retry |
| Same idempotency key, different payload | `409` | `REQUEST_PAYLOAD_MISMATCH` | Guards against invalid replay |
| Service actively rate-limiting requests | `429 Too Many Requests` | `RATE_LIMITED` | API throttling policy |
| Couchbase temporarily unavailable | `503 Service Unavailable` | `DEPENDENCY_UNAVAILABLE` | Server-side dependency outage |
| Backend dependency timeout | `503` or `504` per architecture | `DEPENDENCY_TIMEOUT` | Never claim resource is missing |
| Write mutation outcome uncertain | Per status-lookup protocol | `WRITE_OUTCOME_UNKNOWN` | Mutation may have applied |
| Persisted JSON in DB fails mapping | `500 Internal Server Error` | `INTERNAL_DATA_ERROR` | Data exists, schema/code mismatch |
| SQL++ missing index due to deployment | `500`/`503` per root cause | `QUERY_UNAVAILABLE` | Not a client “not found” |
| Unexpected programming bug | `500` | `INTERNAL_ERROR` | Internal defect |

**HTTP status is an API contract decision.** This table reflects common best-practice choices, not behavior Spring Data imposes automatically. Pick and document one consistent policy; e.g., using `422` for domain validation is fine, as long as the same error does not randomly return `400` on one path and `422` on another.

### 3.1. Difference Between 409 and 412

- `409 Conflict`: the application detects business state or version changed, not necessarily driven by an HTTP conditional header.
- `412 Precondition Failed`: the client sent `If-Match` or another HTTP precondition and that precondition evaluated false at execution time.
- `428 Precondition Required`: the API requires conditional requests, and the client omitted `If-Match`.

If your API does not support ETag/`If-Match`, do not return `412` just because the SDK uses CAS. Conversely, if your API advertises optimistic concurrency via HTTP ETags, returning `409` for every failed `If-Match` breaks standard HTTP semantics.

### 3.2. 404 vs. 410 for TTL and Delete

`404` indicates the resource is unavailable or cannot be found per contract. `410 Gone` is appropriate only if the application **knows for certain the resource once existed and was permanently removed** by policy.

A Couchbase `findById` returning empty after expiry **does not prove** the resource ever existed; without reliable audit/tombstone history, return `404`. Never return `410` for every expired document simply because TTL was set.

### 3.3. DELETE Not Found: 204 or 404?

Either can be valid depending on contract:

- Idempotent `DELETE`: returns `204 No Content` even when the key is already absent, because the desired state (“does not exist”) is achieved.
- Strict `DELETE` requiring existence: returns `404` when missing.

Idempotency means **repeating the operation produces no new side effects**, not that every call must return the same HTTP status. Document the choice (`204` vs. `404`) consistently in OpenAPI and contract tests.

## 4. Error Boundaries in Spring Data and Couchbase SDK

An operation typically passes through:

~~~text
HTTP request
  -> Spring MVC / WebFlux
  -> validation / security
  -> application service
  -> repository / CouchbaseTemplate
  -> Spring Data exception translation
  -> Couchbase Java SDK
  -> Couchbase Server
~~~

The Couchbase Java SDK throws specific exceptions from `com.couchbase.client.core.error` or transaction modules; Spring Data translates some into `org.springframework.dao.DataAccessException` subclasses like `OptimisticLockingFailureException`.

### 4.1. Typical Error Sources

| Source | Error name / pattern | Appropriate classification layer |
| --- | --- | --- |
| Spring Data repository `findById` | `Optional.empty()` | Application decides missing semantics |
| SDK `get`/`remove` | `DocumentNotFoundException` | Storage adapter |
| SDK `insert` | `DocumentExistsException` | Storage adapter |
| Repository `save` with stale `@Version` | `OptimisticLockingFailureException` | Storage adapter/domain |
| SDK conditional replace with stale CAS | `CasMismatchException` | Storage adapter/domain |
| SDK durability timeout/ambiguous | `AmbiguousTimeoutException` or SDK subtype | Adapter → unknown outcome |
| SDK connection/operation timeout | `UnambiguousTimeoutException` or subtype | Adapter → transient failure per semantics |
| SDK query | `CouchbaseException`, `QueryException`, or subtype/version | Adapter → query unavailable/syntax/index |
| SDK resource routing | Bucket/scope/collection not found | Deployment/adapter, typically 5xx |
| Converter/entity mapping | `MappingException` or concrete mapping error | Internal data quality |
| SDK authentication/RBAC | `AuthenticationFailureException`/authz subtype | Dependency configuration/security |
| Couchbase Transactions | `TransactionFailedException`, `TransactionExpiredException` | Service classifies `cause` |
| Couchbase Transactions | `TransactionCommitAmbiguousException` | Unknown outcome protocol |

Some SDK exception names and hierarchies change across releases. **Never rely on string matching exception messages** like `contains("CAS")` or `contains("index")`; rely on exception types, cause chains, SDK error context, and pinned dependency versions.

### 4.2. Failures That Must Never Become Client 4xx Errors

- Application misconfigured a non-existent scope or collection.
- Rotated Couchbase username/password preventing SDK login.
- Missing Query Index or index not yet ONLINE when an API executes queries.
- Legacy document mapping failure after deploying a new schema.
- SDK connection timeouts due to cluster overload.
- Transaction durability impossible caused by bucket replica count or topology.

These are **server/dependency/configuration faults**. Returning `404`/`401`/`400` to clients both misleads callers and causes operations teams to miss real incidents.

## 5. Designing a Storage Port Without Leaking SDK Exceptions

Protect the domain boundary with a clean interface:

~~~java
package com.example.shop.order;

import java.util.Optional;

public interface OrderStore {
    Optional<Order> findById(OrderId id);
    Order create(Order draft);
    Order updateWithVersion(Order updated);
    void delete(OrderId id);
}
~~~

The application service knows only `OrderStore` and never imports `DocumentNotFoundException` or `CasMismatchException`. The SDK adapter translates technical exceptions into stable application failure categories.

### 5.1. Application Failure Types

~~~java
package com.example.shop.order;

public sealed abstract class OrderFailure extends RuntimeException
    permits OrderMissing, OrderAlreadyExists,
            OrderVersionConflict, OrderInvalidState {

    protected OrderFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class OrderMissing extends OrderFailure {
    public OrderMissing() { super("Order not found", null); }
}

public final class OrderAlreadyExists extends OrderFailure {
    public OrderAlreadyExists(Throwable cause) {
        super("Order already exists", cause);
    }
}

public final class OrderVersionConflict extends OrderFailure {
    public OrderVersionConflict(Throwable cause) {
        super("Order was changed concurrently", cause);
    }
}

public final class OrderInvalidState extends OrderFailure {
    public OrderInvalidState(String reason) {
        super(reason, null);
    }
}
~~~

This is an intentional illustrative type hierarchy—projects are not forced to use sealed classes. Add shared failures such as `DependencyUnavailable`, `UnknownWriteOutcome`, and domain validation errors so business services never import SDK types directly.

### 5.2. Missing Data as a Valid Read Result

~~~java
public Order getRequired(OrderId id) {
    return store.findById(id)
        .orElseThrow(OrderMissing::new);
}
~~~

`OrderStore.findById` returns `Optional.empty` when a key is absent; the **service** decides that a required GET throws `OrderMissing`. In a “create if absent” workflow, empty is a normal branch rather than an immediate 404.

### 5.3. Do Not Mix Domain Errors with HTTP Frameworks Prematurely

Wrong:

~~~java
public Order confirm(OrderId id) {
    if (stock <= 0) {
        throw new ResponseStatusException(
            HttpStatus.CONFLICT, "Out of stock");
    }
}
~~~


## 6. Adapters Translating Specific Couchbase SDK Errors

An SDK adapter for `create` needs **insert-only** semantics to detect duplicate keys. `upsert` overwrites existing documents by default and violates a POST contract promising “create new or conflict.”

### 6.1. Create-Only Writes with `Collection.insert`

~~~java
package com.example.shop.order.persistence;

import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.core.error.AmbiguousTimeoutException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.InsertOptions;

public final class CouchbaseOrderWriter {
    private final Collection orders;

    public CouchbaseOrderWriter(Collection orders) {
        this.orders = orders;
    }

    public void create(String key, JsonObject body) {
        try {
            orders.insert(key, body);
        } catch (DocumentExistsException collision) {
            throw new OrderAlreadyExists(collision);
        } catch (AmbiguousTimeoutException timeout) {
            throw new UnknownWriteOutcome(
                "order-create", key, timeout);
        }
    }
}
~~~

`UnknownWriteOutcome` is a project-defined application exception (e.g., extending `RuntimeException` and carrying an operation ID for internal reconciliation). Notice this intentionally **does not catch every `CouchbaseException` and report duplicate**. If the SDK cannot confirm whether the server committed after a timeout, the adapter must never say “order creation failed, retry with a new ID.”

### 6.2. Do Not Rely on `exists` Before `insert` for Uniqueness

Wrong:

~~~java
if (!orders.exists(key).exists()) {
    orders.upsert(key, body);
}
~~~

Two concurrent requests can both observe the key absent and both call `upsert`. Without a conditional insert, both callers may receive “created” while the second silently overwrites the first.

Instead, perform a single `insert` on the deterministic key and catch `DocumentExistsException` for real collisions. When creating via a Spring Data repository, inspect its `save` path and newness detection; never **assume** repository `save` always behaves as insert-only.

### 6.3. SDK `get` Not-Found vs. Repository `findById`

SDK:

~~~java
try {
    return orders.get(key).contentAsObject();
} catch (DocumentNotFoundException notFound) {
    return null; // Adapter can convert to Optional.empty().
}
~~~

Spring Data repository:

~~~java
Optional<OrderDocument> found =
    repository.findById(key);
~~~

Many Spring Data repository APIs represent missing documents with `Optional.empty()`, whereas regular SDK `Collection.get` throws `DocumentNotFoundException`. Adapters should standardize on **one** `Optional<Order>` contract for optional reads rather than making controllers handle two different mechanisms.

### 6.4. SDK `replace` with a CAS Guard

~~~java
import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;
import com.couchbase.client.core.error.CasMismatchException;

public void replaceWhenUnchanged(
        String key, JsonObject body, long expectedCas) {
    try {
        orders.replace(
            key, body,
            replaceOptions().cas(expectedCas));
    } catch (CasMismatchException stale) {
        throw new OrderVersionConflict(stale);
    } catch (DocumentNotFoundException missing) {
        throw new OrderMissing();
    }
}
~~~

`CasMismatchException` proves the expected CAS **no longer matches**. Never fabricate a CAS via `currentCas + 1`, as CAS is an opaque server token. A `DocumentNotFoundException` during `replace` can indicate deletion or TTL expiration, and the business service chooses `404` or `409` depending on the operation.

### 6.5. Spring Data Optimistic Locking

With entity:

~~~java
@Document
@Scope("commerce")
@Collection("orders")
public class OrderDocument {

    @Id
    private String id;

    @Version
    private Long cas;

    @Field("status")
    private String status;

    // Constructors, getters, business methods...
}
~~~

Repository:

~~~java
interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {}
~~~

Proper CAS test:

~~~java
repository.save(new OrderDocument(key, "DRAFT"));

OrderDocument writerA = repository.findById(key).orElseThrow();
OrderDocument writerB = repository.findById(key).orElseThrow();

writerA.changeStatus("CONFIRMED");
repository.save(writerA);

writerB.changeStatus("CANCELLED");
assertThrows(OptimisticLockingFailureException.class,
    () -> repository.save(writerB));
~~~

Each writer holds **two independent snapshots with the same initial CAS**. If writer B reloads after writer A saves, it receives the updated CAS and can write successfully. The service translates the optimistic conflict into `OrderVersionConflict` or `ConditionalWriteFailed`, and HTTP advice maps that to `409`/`412` per contract.

### 6.6. Never Swallow Exceptions in Repository or Template Calls

Wrong:

~~~java
try {
    repository.save(order);
} catch (DataAccessException ex) {
    return order; // WRONG: returns entity as though it persisted.
}
~~~

After an I/O, transaction, CAS, or converter failure, you **cannot report success** merely because the Java object holds valid fields. In reactive code, `.onErrorResume(ex -> Mono.just(order))` is even worse: the API may report success even though the mutation never persisted.

## 7. Service-Layer Error Mapping: Business Context Decides the Outcome

Use-case structure:

~~~java
@Service
public class OrderApplicationService {

    private final OrderStore store;

    public OrderApplicationService(OrderStore store) {
        this.store = store;
    }

    public Order getRequired(String rawId) {
        OrderId id = OrderId.parse(rawId); // Includes validation.
        return store.findById(id).orElseThrow(OrderMissing::new);
    }

    public Order create(CreateOrderCommand command) {
        command.validate();
        Order draft = Order.newDraft(command);
        return store.create(draft);
    }

    public Order confirm(OrderId id) {
        Order current = store.findById(id)
            .orElseThrow(OrderMissing::new);

        if (!current.canConfirm()) {
            throw new OrderInvalidState(
                "Order is not confirmable");
        }
        current.confirm();
        return store.updateWithVersion(current);
    }
}
~~~

`OrderId.parse`, `CreateOrderCommand`, and `Order.newDraft` are illustrative domain APIs, not built-in Spring Data types. Keeping **validation and state machines decoupled from HTTP** lets persistence adapters focus purely on translating technical errors.

### 7.1. Choosing Policies for Delete and Confirm

| Operation | Storage condition | Business interpretation |
| --- | --- | --- |
| `GET /orders/{id}` | `findById` empty | `OrderMissing` → 404 |
| Idempotent `DELETE /orders/{id}` | key absent | May return 204 without throwing |
| Strict `DELETE /orders/{id}` | key absent | 404 per contract |
| `POST /orders/{id}/confirm` | Order absent | 404 |
| Confirm | Order exists, state `CANCELLED` | `OrderInvalidState` → 409 |
| Confirm | Stock missing | Inventory inconsistency/conflict; do not call it Order missing |
| Confirm | CAS conflict | Reload / 409 per policy |
| Confirm | Transaction failed due to business exception | Return business code matching `cause` |
| Confirm | Commit ambiguous | Look up operation ID; never claim “rolled back” |

A raw storage exception alone does not carry enough context to choose an HTTP status until the service establishes the request semantics.

### 7.2. Domain Error Mapping Preserves Internal Causes

Application exception classes should retain `cause` for logging and tracing:

~~~java
public final class UnknownWriteOutcome extends RuntimeException {
    private final String operation;
    private final String resourceKey;

    public UnknownWriteOutcome(
            String operation, String resourceKey,
            Throwable cause) {
        super("Write outcome is unknown", cause);
        this.operation = operation;
        this.resourceKey = resourceKey;
    }

    public String operation() { return operation; }
    public String resourceKey() { return resourceKey; }
}
~~~

`resourceKey` is strictly internal—**never copy it directly into `ProblemDetail`** if it embeds tenant or user IDs. In logs, prefer trace/operation IDs and hash resource keys if needed.

## 8. `@RestControllerAdvice` Returning `ProblemDetail` Without Leaking Infrastructure

Spring Boot 3.x / Spring Framework 6.x, Java 17+ example:

~~~java
package com.example.shop.api;

import java.net.URI;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class OrderProblemAdvice {

    @ExceptionHandler(OrderMissing.class)
    ResponseEntity<ProblemDetail> notFound(
            OrderMissing ex, HttpServletRequest request) {
        return problem(HttpStatus.NOT_FOUND,
            "ORDER_NOT_FOUND", "Order not found",
            "Order could not be found.", request);
    }

    @ExceptionHandler(OrderAlreadyExists.class)
    ResponseEntity<ProblemDetail> duplicate(
            OrderAlreadyExists ex, HttpServletRequest request) {
        return problem(HttpStatus.CONFLICT,
            "ORDER_ALREADY_EXISTS", "Order already exists",
            "An order with this identifier already exists.", request);
    }

    @ExceptionHandler(OrderVersionConflict.class)
    ResponseEntity<ProblemDetail> versionConflict(
            OrderVersionConflict ex, HttpServletRequest request) {
        return problem(HttpStatus.CONFLICT,
            "ORDER_VERSION_CONFLICT", "Order was changed",
            "The order was updated concurrently. Please reload.", request);
    }

    @ExceptionHandler(OrderInvalidState.class)
    ResponseEntity<ProblemDetail> invalidState(
            OrderInvalidState ex, HttpServletRequest request) {
        return problem(HttpStatus.CONFLICT,
            "ORDER_INVALID_STATE", "Invalid order transition",
            "The order is not in a valid state for this action.",
            request);
    }

    static ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String code, String title,
            String detail, HttpServletRequest request) {

        ProblemDetail p =
            ProblemDetail.forStatusAndDetail(status, detail);
        p.setTitle(title);
        p.setType(URI.create(
            "https://api.example.invalid/problems/"
                + code.toLowerCase(java.util.Locale.ROOT)
                      .replace('_', '-')));

        // Only use requestURI if the API keeps secrets/tokens out of URL paths.
        p.setInstance(URI.create(request.getRequestURI()));
        p.setProperty("code", code);

        // Fetch trace ID from the tracing context when present.
        String traceId = org.slf4j.MDC.get("traceId");
        if (traceId != null && !traceId.isBlank()) {
            p.setProperty("traceId", traceId);
        }

        return ResponseEntity.status(status)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(p);
    }
}
~~~

This is an illustrative skeleton; if you use multiple `@ControllerAdvice` beans with precedence rules or extend `ResponseEntityExceptionHandler`, verify that default handlers (validation, JSON parsing, no-handler, security) **are not overridden by a catch-all**. In WebFlux, replace `HttpServletRequest` with `ServerWebExchange` or the reactive API equivalent.

### 8.1. Using `ProblemDetail` Properties Intentionally

`ProblemDetail.setProperty("code", ...)` adds an extension field. During JSON serialization in Spring MVC, those properties serialize cleanly at the top level per the Problem Details spec. Do not wrap them manually as:

~~~json
{"error":{"problem":{"code":"..."}}}
~~~

if OpenAPI specifies standard `application/problem+json`; mixing two incompatible response schemas breaks reusable client parsers.

### 8.2. Request Validation and Spring MVC Error Handling

Request-body validation handlers can include:

~~~java
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.http.converter.HttpMessageNotReadableException;

@ExceptionHandler(MethodArgumentNotValidException.class)
ResponseEntity<ProblemDetail> validation(
        MethodArgumentNotValidException ex,
        HttpServletRequest request) {
    return problem(HttpStatus.BAD_REQUEST,
        "VALIDATION_FAILED", "Invalid request",
        "Request payload failed validation.", request);
}

@ExceptionHandler(HttpMessageNotReadableException.class)
ResponseEntity<ProblemDetail> invalidJson(
        HttpMessageNotReadableException ex,
        HttpServletRequest request) {
    return problem(HttpStatus.BAD_REQUEST,
        "INVALID_REQUEST", "Unreadable JSON",
        "Request JSON does not conform to the API schema.", request);
}
~~~

You can attach a `violations` list containing whitelisted field names/codes, while never echoing raw secret/password/token values from the request body. Keep **incoming request JSON parse errors (4xx)** strictly separate from **stored Couchbase JSON mapping errors (5xx)**.

### 8.3. API Authentication Is Distinct from Couchbase Authentication

Spring Security manages a filter chain for API client 401/403 responses. A `CouchbaseException` caused by wrong cluster credentials **must never** be translated into a `401` sent to the API caller. In Spring Security, `AuthenticationException`/`AccessDeniedException` are typically handled by security filters/entry points; never add a catch-all `ControllerAdvice` that turns them into 500s or leaks details.

### 8.4. Never Expose Raw Exception Messages

Wrong:

~~~java
p.setDetail(ex.getMessage());
p.setProperty("exceptionClass", ex.getClass().getName());
p.setProperty("sql", statement);
p.setProperty("bucket", bucketName);
~~~

Exception messages can contain cluster/collection names, query statements, document keys, tokens, or infrastructure internals. Return curated messages keyed by `code`, and write sanitized details internally alongside the correlation ID.

## 9. ETag and CAS: From Optimistic Locking to HTTP Preconditions

To prevent lost updates when clients edit an Order:

~~~text
GET /api/orders/order-123
→ 200 OK
  ETag: "v1encodedtoken"

PUT /api/orders/order-123
If-Match: "v1encodedtoken"
→ 200 OK + new ETag
or → 412 Precondition Failed
~~~

### 9.1. CAS Is an Internal Token; ETag Is the HTTP Contract

`@Version Long` in Spring Data Couchbase holds CAS metadata, whereas `ETag` is the HTTP entity validator. You can derive a strong ETag from CAS using a safe, deterministic encoding, while **never exposing CAS as an incrementing +1 business version** or letting clients guess versions.

Recommendation: let an adapter/ETag codec convert opaque CAS values into ETags; have the service verify the incoming ETag against the loaded server snapshot and perform a CAS-guarded write. If an API uses projections or aggregates spanning multiple documents, design a validator covering all relevant dependencies rather than assuming a single document’s CAS protects everything.

### 9.2. Three Outcomes of `PUT` with `If-Match`

~~~mermaid
flowchart TD
    A["PUT /orders/123"] --> B{"If-Match present?"}
    B -->|No| C["428 Precondition Required"]
    B -->|Yes| D["Read Order from KV"]
    D --> E{"Order exists?"}
    E -->|No| F["404 Not Found"]
    E -->|Yes| G{"Current ETag matches?"}
    G -->|No| H["412 Precondition Failed"]
    G -->|Yes| I["Validate domain + CAS save"]
    I --> J{"CAS stale on write?"}
    J -->|Yes| H
    J -->|No| K["200 OK with new ETag"]
~~~

When the API mandates `If-Match` and the header is missing, `428` expresses the precondition policy accurately. When the precondition fails, return `412`. For non-conditional operations detecting `@Version` optimistic conflicts, `409` is appropriate.

### 9.3. Check-Then-Save Does Not Eliminate Races

Wrong:

~~~java
if (current.getCas().equals(expectedCas)) {
    repository.save(entityWithoutVersionGuard);
}
~~~

Two threads can both pass the CAS check before either writes. You must **perform a CAS-conditioned write** via `repository.save` with `@Version` or SDK `replaceOptions().cas(expectedCas)`.

### 9.4. Conditional Delete with `If-Match`

Similarly, if an API supports conditional DELETE, a stale ETag returns `412`, while callers also need clear documentation on whether deleting an already-absent key returns `404` or `204`. A concurrent DB CAS conflict during deletion must not become an accidental 500; translate it to precondition failed once confirmed against current state.

## 10. TTL, Missing Documents, and Keyspace Misconfiguration Errors

Couchbase TTL expires **entire documents**; `@Document(expiry=...)`, bucket/collection maxTTL, and SDK expiry options govern when KV stops returning a document.

### 10.1. TTL Expiration Is Not a Connection Error

~~~java
Optional<OrderDocument> order = repository.findById(key);

if (order.isEmpty()) {
    throw new OrderMissing(); // Required GET API → typically 404.
}
~~~

`isEmpty()` **does not prove** the document once existed and expired. Without reliable audit/tombstone records, return `404` instead of `410`. Reserve `410 Gone` for cases where the application knows for certain the resource was permanently retired and documents 410 in its contract.

### 10.2. Never Turn Routing Bugs into Valid 404s

If a repository mistakenly points to `shop_stage.commerce.orders` instead of `shop_live.commerce.orders` and the key is absent there, `findById` returns empty, producing a false 404. Mitigate this with:

- Startup checks for cluster/bucket/scope/collection and RBAC.
- Sentinel/canary documents and routing integration contract tests.
- Never falling back to a default bucket when target config is missing.
- Keeping “correct keyspace” tests separate from “document missing” tests.
- Never deriving bucket or cluster names from untrusted request input.

### 10.3. Missing Due to a Delete Race During Update

~~~text
T0: PUT reads Order + CAS C0
T1: Another request DELETEs Order
T2: PUT replace with CAS C0
T3: Server returns DocumentNotFound
~~~

A `PUT` requiring an existing resource can return `404`; a conditional `PUT` using `If-Match` per HTTP precondition rules can return `412`; an order confirmation subject to business rules can return `409`. **Service context** determines the intended meaning.

## 11. SQL++: Missing Indexes, Query Errors, and Visibility Lag

Couchbase KV `findById` needs no secondary index, whereas derived queries/`@Query` typically execute SQL++ via Query/Index Services. Search endpoints can therefore fail while key-based GET continues succeeding.

### 11.1. SQL++ Failure Is Not “No Data Found”

| Scenario | Appropriate HTTP policy |
| --- | --- |
| Valid query, zero rows | `200 OK` with empty array for search endpoints |
| Client supplies invalid filter | `400`/`422` per validation contract |
| Developer SQL++ syntax bug | `500`; fix code/deployment |
| Missing required index | `500` or `503` if temporarily building/recovering |
| Query/Index Service unavailable | `503 DEPENDENCY_UNAVAILABLE` |
| Query timeout from overload/scan wait | `503 DEPENDENCY_TIMEOUT` or gateway-specific `504` |
| Empty query result due to index lag | Never assume the resource does not exist |
| Denied by Couchbase RBAC | Server-side security/config fault, never automatic client 403 |

A “No index available” error must never be masked with `Collections.emptyList()` or 404. Index names and syntax are internal details and must stay out of public `ProblemDetail` payloads.

### 11.2. Eventual Index Consistency Causes “Just-Created Not Visible”

~~~text
T0: KV insert Order succeeds
T1: KV get(OrderID) → Order found
T2: SQL++ NOT_BOUNDED → may not see Order yet
T3: Index Service catches up → SQL++ returns Order
~~~

If an API promises read-your-own-writes right after create:

- Use `REQUEST_PLUS` on queries needing guaranteed scan consistency.
- Or `consistentWith(MutationState)` when SDK mutation tokens are available.
- Or use KV lookup by key where workflow permits.

Do not turn unindexed lag into permanent 404s. Note that `REQUEST_PLUS` **does not create indexes** and **does not substitute for durability**.

### 11.3. Keep SQL++ and Index Details Out of Responses

A Query failure can carry bucket/scope/collection names, statements, query parameters, and error contexts. Log sanitized details with a trace ID and return `QUERY_UNAVAILABLE`/`DEPENDENCY_TIMEOUT`. Never echo `ex.getMessage()` verbatim.

## 12. Durability, Timeouts, and Uncertain Write Outcomes

The Couchbase Java SDK defines distinct timeout classes. A timeout **is not proof** that the server failed to apply the mutation.

~~~mermaid
sequenceDiagram
    participant Client as HTTP Client
    participant App as API
    participant DB as Couchbase
    Client->>App: POST Order, Idempotency-Key=req-123
    App->>DB: INSERT durable Order
    DB->>DB: Mutation may have committed
    DB--xApp: Ack lost / timeout
    App-->>Client: Outcome unknown + operation ID
    Client->>App: GET /operations/req-123
    App->>DB: Reconcile marker/state
    DB-->>App: Applied, pending, or not applied
~~~

### 12.1. Four Distinct Outcomes

| Outcome | What is known | What the application should do |
| --- | --- | --- |
| Success acknowledged | Mutation met acknowledgement requirements | Return success/body/ETag |
| `UnambiguousTimeoutException` or SDK error confirming non-application | No confirmed mutation for that operation | Retry per budget + safe business policy |
| `AmbiguousTimeoutException` / ambiguous durability | **Unknown whether applied or not** | Reconcile via stable request ID |
| `DurabilityImpossibleException` | Required quorum/topology impossible | `5xx`; fix replica/resource config, no blind retry |

`503` suits a temporarily unavailable dependency; `504` carries specific gateway/proxy semantics. More important than the status code alone is a public error code separating **unavailable** from **write outcome unknown**, never falsely claiming rollback.

### 12.2. When Can `202 Accepted` Be Returned?

`202 Accepted` fits when the API **has accepted asynchronous work** backed by a reliable operation record and status endpoint.

~~~http
HTTP/1.1 202 Accepted
Location: /api/operations/req-123
Retry-After: 2
Content-Type: application/json

{"requestId":"req-123","state":"PENDING"}
~~~

If the SDK returns an ambiguous failure and the system **has no durable operation record or status lookup**, do not fake `202` as if async processing were queued. You can return `503 WRITE_OUTCOME_UNKNOWN` instructing the client to check or retry with the **same idempotency key** per reconciliation policy—never inviting a new ID. API specs must state clearly when 202 vs. 503 applies.

### 12.3. `Retry-After` Must Match Policy

`Retry-After` helps when the service knows a rate-limit or recovery window, but it never means “POST again with a new ID.” For unknown outcomes, instruct callers to keep the same `Idempotency-Key`, check operation status, or retry via the stable command ID where protocol allows.

### 12.4. Durable Writes and Topology

`DurabilityLevel.MAJORITY` depends on replicas; a single-Data-node bucket configured with one replica cannot achieve quorum and can throw `DurabilityImpossibleException`. That is an infrastructure issue, not customer input error. A zero-replica bucket on one node may satisfy majority locally, yet **does not prove multi-node failover**.

### 12.5. Stable Operation Identity Is a Prerequisite

~~~text
POST /orders
Idempotency-Key: req-123
Body: {customerId, items, ...}
~~~

Repeating the same key with a canonically equivalent payload must return the same business outcome without creating a second Order. Reusing the same key with a different payload must return `409 REQUEST_PAYLOAD_MISMATCH`. Generating a random key on every HTTP retry **is not idempotency**.

## 13. `TransactionFailed` vs. `CommitAmbiguous`

Couchbase Transactions can retry attempts on transient conflicts; applications must separate exceptions guaranteed **not to have committed** from exceptions where **commit status is unknown**.

~~~java
import com.couchbase.client.java.transactions.error.TransactionFailedException;
import com.couchbase.client.java.transactions.error.TransactionExpiredException;
import com.couchbase.client.java.transactions.error.TransactionCommitAmbiguousException;
~~~

| Error group | What is known | Action |
| --- | --- | --- |
| `TransactionFailedException` (non-ambiguous) | Did not reach the commit point | Inspect `cause` and classify domain vs. infra |
| `TransactionExpiredException` | Transaction timeout expired before commit | Classify before retrying the operation |
| `TransactionCommitAmbiguousException` | May have reached the commit point | Reconcile marker; do not automatically re-run command |
| Business exception (insufficient stock) in lambda | Domain rejection | `409`/`422` per API |
| Transient conflict | SDK may retry attempt | Avoid double-retrying at HTTP layer |
| Durability/config failure | Infrastructure unmet | `5xx`; fix deployment |

### 13.1. Catch Ambiguous Before Failure

~~~java
try {
    var result = cluster.transactions().run(ctx -> {
        // Stage Order, Stock, and operation marker using ctx.
    });
    return handleCommitted(result);
} catch (TransactionCommitAmbiguousException ambiguous) {
    throw new UnknownWriteOutcome(
        "confirm-order", requestId, ambiguous);
} catch (TransactionFailedException failed) {
    throw translateFailedTransaction(failed);
}
~~~

`translateFailedTransaction` is an application helper. Classify using exception types and cause chains rather than `failed.getMessage().contains("stock")`. Map business causes to public domain codes, and map auth/quorum/timeout causes to server-side dependency codes.

### 13.2. Lambdas Can Execute Multiple Attempts

~~~java
cluster.transactions().run(ctx -> {
    paymentGateway.charge(...); // WRONG: external side effect never rolls back.
    kafkaProducer.send(...);    // WRONG: may duplicate on retry.
});
~~~

Use `ctx` transactional APIs for DB operations; to publish events, stage an outbox record in the same transaction and relay it idempotently after commit. Spring Data `@Transactional` also requires the proper manager and proxy; a direct SDK call does not join the transaction merely by sitting in the same Java method.

### 13.3. Committed Successfully with Unstaging Incomplete

`TransactionResult.unstagingComplete() == false` can occur **after the commit point has been reached**. Never treat this as a rollback or 503. If non-transactional KV reads must observe the committed state immediately, bounded polling until unstaging completes may be required.

## 14. Retries: Who Retries, What, and for How Long?

~~~text
HTTP client
  -> API gateway retry
    -> application retry
      -> SDK retry
        -> Couchbase Server
~~~

If every layer independently retries multiple times without an end-to-end deadline, clusters overload quickly and business commands risk duplicate execution.

| Failure | Retryable? | Conditions |
| --- | --- | --- |
| GET transient timeout | Yes | Backoff + jitter + deadline |
| Duplicate key | No | 409 / idempotency policy |
| CAS conflict | Possibly | **Reload** state, check invariants, bounded attempts |
| Invalid request / domain rejection | No | Client must change request/state |
| Missing resource | Usually no | Except deliberately designed eventual-poll workflows |
| Missing query index | No | Fix schema/index/permissions |
| Index lag | Prefer proper scan consistency | Do not hack around with fixed sleeps |
| `DurabilityImpossible` | Never blindly | Fix replicas/topology |
| Ambiguous mutation | Never issue a new command | Reconcile via stable ID |
| Transaction transient conflict | SDK already retries | Do not add unbounded outer retries |
| Rate-limited API | After delay | `429` + `Retry-After` per policy |

### 14.1. Proper CAS Retry via Reload + Recompute

~~~java
public Order reserveWithCasRetry(OrderId id, String commandId) {
    int maxAttempts = 4;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        Order current = store.findById(id)
            .orElseThrow(OrderMissing::new);

        current.reserve(commandId); // Check invariants against fresh state.

        try {
            return store.updateWithVersion(current);
        } catch (OrderVersionConflict conflict) {
            if (attempt == maxAttempts) throw conflict;
            // Next iteration reloads instead of saving a stale entity.
        }
    }
    throw new IllegalStateException("Unreachable");
}
~~~

In production, augment this skeleton with `commandId` idempotency, backoff/jitter, and a time deadline. **Never** retry the same stale object, catch-all-retry `RuntimeException`, or use `onErrorResume` to fabricate success.

### 14.2. API `429` Differs from SDK Overload

`429 Too Many Requests` communicates API admission or quota limits to clients. A full Couchbase SDK queue or overloaded server **does not automatically mean** the caller breached a public quota; per contract that may be `503` with a dependency code. Never blame the caller when the bottleneck is a backend dependency.

## 15. Reactive Error Signals: Never Turn Errors into `Mono.empty`

Reactive Spring Data Couchbase returns `Mono`/`Flux`; for an ID lookup with no matching document, `Mono.empty()` is valid. However, timeouts, converter failures, and CAS conflicts must never be swallowed into empty completions.

### 15.1. Mapping Missing and Optimistic Locking in Reactor

~~~java
import org.springframework.dao.OptimisticLockingFailureException;
import reactor.core.publisher.Mono;

public Mono<OrderDocument> requiredReactive(String key) {
    return reactiveRepository.findById(key)
        .switchIfEmpty(Mono.error(new OrderMissing()));
}

public Mono<OrderDocument> saveReactive(OrderDocument entity) {
    return reactiveRepository.save(entity)
        .onErrorMap(OptimisticLockingFailureException.class,
            OrderVersionConflict::new);
}
~~~

`switchIfEmpty` handles only publishers completing **without emitting items**; it does not catch infrastructure errors. `onErrorMap` translates an error signal into an application type while preserving the cause. Merely returning a publisher from a reactive method proves nothing about I/O unless subscribed by WebFlux or `StepVerifier`.

### 15.2. Be Careful with `onErrorResume`

Wrong:

~~~java
return reactiveRepository.findById(key)
    .onErrorResume(error -> Mono.empty());
// Turns timeouts or mapping failures into “not found”.
~~~

Better:

~~~java
return reactiveRepository.findById(key)
    .onErrorResume(
        DocumentNotFoundException.class,
        error -> Mono.empty());
// Only when an adapter calls the raw SDK and isolates not-found explicitly.
~~~

With `ReactiveCouchbaseRepository.findById`, missing records already emit `Mono.empty()`, so catching `DocumentNotFoundException` is unnecessary if the API does not throw it. **Never treat all `DataAccessException` instances as missing.**

### 15.3. Reactive Timeout Does Not Prove a Write Never Happened

~~~java
Mono<OrderDocument> submitted =
    reactiveRepository.save(order)
        .timeout(Duration.ofSeconds(3));
~~~

Reactor’s `timeout` cancels the subscription locally, yet the server may already have processed the mutation. Once the client deadline expires, the write outcome may require reconciliation—especially once the SDK has dispatched the request. Never write:

~~~java
.onErrorResume(TimeoutException.class,
    timeout -> reactiveRepository.save(newOrderWithNewId()));
~~~

Reactive APIs should enforce the exact same idempotency protocol and `WRITE_OUTCOME_UNKNOWN` semantics as blocking APIs.

### 15.4. `ControllerAdvice` with WebFlux

`@RestControllerAdvice` and `ProblemDetail` work in Spring WebFlux, though servlet types such as `jakarta.servlet.http.HttpServletRequest` do not belong in the reactive stack. Use `ServerWebExchange` or `ServerHttpRequest` in handler signatures instead of copying MVC section 8 verbatim with servlet objects.

### 15.5. Testing Reactive Error Signals

~~~java
import reactor.test.StepVerifier;

StepVerifier.create(requiredReactive("missing-id"))
    .expectError(OrderMissing.class)
    .verify();

StepVerifier.create(saveReactive(staleOrder))
    .expectError(OrderVersionConflict.class)
    .verify();
~~~

For optimistic conflict tests, `staleOrder` must come from two independent snapshots read before a successful write—not a fabricated object with a guessed CAS expecting the mapper to reject it. Also verify final server state and ensure publishers subscribe and clean up.

## 16. Infrastructure Error Categories and HTTP Handlers

Services should expose domain-neutral infrastructure categories instead of letting controllers import `com.couchbase.client.core.error.*`.

### 16.1. Minimal Application Failures

~~~java
public final class DependencyUnavailable
        extends RuntimeException {
    public DependencyUnavailable(Throwable cause) {
        super("Data dependency unavailable", cause);
    }
}

public final class DependencyTimeout
        extends RuntimeException {
    public DependencyTimeout(Throwable cause) {
        super("Data dependency timed out", cause);
    }
}

public final class InternalDataError
        extends RuntimeException {
    public InternalDataError(Throwable cause) {
        super("Persisted data could not be read", cause);
    }
}
~~~

`UnknownWriteOutcome` was defined in section 7.2. Adapters classify failures using **error types, operation kinds, acknowledgement state, and SDK error contexts**, never solely exception messages.

### 16.2. Mapping to Consistent `ProblemDetail` Responses

~~~java
// Add to OrderProblemAdvice from section 8.

@ExceptionHandler(DependencyUnavailable.class)
ResponseEntity<ProblemDetail> unavailable(
        DependencyUnavailable ex, HttpServletRequest request) {
    return problem(HttpStatus.SERVICE_UNAVAILABLE,
        "DEPENDENCY_UNAVAILABLE", "Data service unavailable",
        "The system is temporarily unable to process the request.",
        request);
}

@ExceptionHandler(DependencyTimeout.class)
ResponseEntity<ProblemDetail> timeout(
        DependencyTimeout ex, HttpServletRequest request) {
    return problem(HttpStatus.SERVICE_UNAVAILABLE,
        "DEPENDENCY_TIMEOUT", "Data operation timed out",
        "The request did not complete within the time limit.",
        request);
}

@ExceptionHandler(UnknownWriteOutcome.class)
ResponseEntity<ProblemDetail> unknownOutcome(
        UnknownWriteOutcome ex, HttpServletRequest request) {
    return problem(HttpStatus.SERVICE_UNAVAILABLE,
        "WRITE_OUTCOME_UNKNOWN", "Write status is unknown",
        "The outcome is not yet confirmed. Check operation status " +
        "using the request identifier before retrying.",
        request);
}

@ExceptionHandler(InternalDataError.class)
ResponseEntity<ProblemDetail> internalData(
        InternalDataError ex, HttpServletRequest request) {
    return problem(HttpStatus.INTERNAL_SERVER_ERROR,
        "INTERNAL_DATA_ERROR", "Stored data error",
        "The system could not read this data.",
        request);
}
~~~

Mapping `WRITE_OUTCOME_UNKNOWN` to `503` here is a **contract design choice**, not something the Couchbase SDK forces. If your API maintains a durable operation record and async status endpoint, return `202` with `Location` instead of blindly mapping every ambiguous error to `202`.

### 16.3. Catch-All Handlers Must Preserve Built-In HTTP Errors

If you define `@ExceptionHandler(Exception.class)`, never let it accidentally convert parse, validation, or security failures into `500`. Prefer typed handlers alongside Spring defaults, or extend `ResponseEntityExceptionHandler` with verified overrides. When catching truly unexpected errors, log sanitized details with trace correlation and return `500 INTERNAL_ERROR` without exposing class names, stack traces, or causes.

### 16.4. Status Policy Does Not Replace Monitoring

Even when callers receive `503`, logs must capture whether the fault came from `kv`, `query`, `index`, `transaction`, `auth`, or `converter`, tagged by logical store/cluster alias so operators know where to intervene.

## 17. Testing API Error Mapping with MockMvc and Testcontainers

A thorough test suite spans multiple layers:

| Test layer | Tooling | What it proves |
| --- | --- | --- |
| Unit service | JUnit/Mockito | Domain errors per business rules |
| Controller contract | `@WebMvcTest` + `MockMvc` | Status, content type, `code`/`detail` |
| Storage integration | Couchbase Testcontainers | Real SDK/Repository exceptions |
| API integration | App + Couchbase test instance | End-to-end HTTP statuses and DB state |
| Fault injection | Toxiproxy/network harness/adapter stub | Timeouts, ambiguity, recovery/reconciliation |
| Load/chaos | Multi-node topology | Durability, failover, retry storms, SLOs |

**A Mockito test never proves real CAS, query index, or transaction behavior.** It proves only how a mocked exception is mapped.

### 17.1. `@WebMvcTest` Verifying `404` and Problem Body

Given a controller:

~~~java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderApplicationService service;

    OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    OrderResponse get(@PathVariable String id) {
        return OrderResponse.from(service.getRequired(id));
    }
}
~~~

`OrderResponse.from` is an illustrative DTO converter. MVC test:

~~~java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(OrderProblemAdvice.class)
class OrderControllerErrorContractTest {

    @Autowired MockMvc mvc;

    @MockitoBean OrderApplicationService service;

    @Test
    void missingOrderBecomes404Problem() throws Exception {
        when(service.getRequired("not-found"))
            .thenThrow(new OrderMissing());

        mvc.perform(get("/api/orders/not-found"))
            .andExpect(status().isNotFound())
            .andExpect(content().contentTypeCompatibleWith(
                "application/problem+json"))
            .andExpect(jsonPath("$.status").value(404))
            .andExpect(jsonPath("$.code")
                .value("ORDER_NOT_FOUND"))
            .andExpect(jsonPath("$.title")
                .value("Order not found"));
    }
}
~~~

`@MockitoBean` requires Spring Framework 6.2 / Spring Boot 3.4+; on Boot 3.0–3.3, use `@MockBean` instead. If Spring Security is enabled, include `@WithMockUser` or proper security test configuration rather than disabling auth outright and calling it a security test.

### 17.2. Real CAS Tests Need Two Snapshots from a Real DB

~~~java
@Test
void staleSaveIsReportedAsConflict() throws Exception {
    // 1. Seed Order(key) through the real repository.
    // 2. Read snapshotA and snapshotB before any save.
    // 3. Save A successfully and verify persisted state.
    // 4. Send PUT from B / stale If-Match -> expect 412.
    // 5. Verify DB still holds A, uncorrupted by B.
}
~~~

If the API does not require `If-Match`, expect `409`. This is an **end-to-end contract test** verifying HTTP status, public error code, and final database state. Never assert `assertThrows(Exception.class)` and infer API conflict handling.

### 17.3. Testing Real Duplicate Creates

~~~java
@Test
void duplicateCreateCannotOverwriteExistingOrder() {
    String key = "it::" + UUID.randomUUID() + "::order::dupe";

    try {
        collection.insert(key,
            JsonObject.create().put("status", "DRAFT"));

        assertThrows(DocumentExistsException.class,
            () -> collection.insert(key,
                JsonObject.create().put("status", "CONFIRMED")));

        assertEquals("DRAFT",
            collection.get(key).contentAsObject()
                .getString("status"));
    } finally {
        if (collection.exists(key).exists()) collection.remove(key);
    }
}
~~~

Once SDK duplicate detection is verified, test two HTTP POST calls with the same unique ID to assert **409 ORDER_ALREADY_EXISTS** or idempotent replay per contract. Never use `upsert` in duplicate tests, as it silently hides collisions.

### 17.4. Testing Mapping Errors Are Not `400`

Seed raw legacy SDK JSON containing incompatible field types or invalid type metadata, then read it via Spring Data. Assert the adapter raises `InternalDataError` / a server-side code, **never** returning `400` to clients because stored JSON is malformed. If your converter explicitly tolerates missing/null/legacy fields, assert that configured policy rather than assuming legacy docs fail.

### 17.5. Testing SQL++ Indexes and Consistency

- `findById` KV lookups require no secondary index.
- For derived queries/`@Query`, provision Query/Index Services and indexes and await ONLINE status.
- Test missing-index behavior in an isolated environment to confirm the API returns `QUERY_UNAVAILABLE` instead of an empty list.
- After creates, use `REQUEST_PLUS` or an appropriate read-after-write strategy to avoid index-lag flakiness.
- Under `NOT_BOUNDED`, never assert the first query **must miss** new records; the indexer might catch up quickly.

### 17.6. Testing Unknown Outcomes Needs a Fault-Injection Policy

Triggering `AmbiguousTimeoutException` precisely after the server receives a mutation is non-trivial in standard CI. Instead:

1. Unit-test adapters using stubs that throw the exact exception after applying a mutation.
2. Test API responses returning `WRITE_OUTCOME_UNKNOWN` and status/retry instructions.
3. Test end-to-end idempotency by replaying requests with the same request ID.
4. Run a dedicated fault-injection suite simulating lost responses while exercising operation markers and reconciliation.

Never kill a Couchbase container and assert “the request definitely did not create an Order”; severing the network after sending a mutation **can leave an ambiguous outcome**.

### 17.7. Full Error Matrix Test Plan

| Input / setup | DB behavior | Expected HTTP | State to verify |
| --- | --- | --- | --- |
| GET non-existent ID | `Optional.empty` | 404 | No document created |
| POST duplicate ID | `DocumentExists` | 409 | Original body preserved |
| PUT stale CAS without `If-Match` | `OptimisticLockingFailure` | 409 | Winner preserved |
| PUT mismatched `If-Match` | CAS/precondition | 412 | Not overwritten |
| PUT missing required `If-Match` | Write not sent | 428 | DB unchanged |
| POST invalid body | Controller validation | 400/422 | Nothing written |
| Insufficient stock | Business error | 409/422 | Stock non-negative |
| Invalid SDK credentials | Auth failure | 5xx | Secrets not leaked |
| Missing named collection | Resource failure | 5xx | Not disguised as 404 |
| Missing SQL++ index | Query error | 5xx | No fake empty result |
| Valid query, zero rows | Success | 200 [] | DB unchanged |
| `REQUEST_PLUS` query after write | Success / index catches up | 200 matching row | Index visibility |
| GET expired Order | Missing after TTL | 404 or explicit contract | KV key gone |
| Durable write ambiguous | Unknown outcome | 503 / lookup protocol | Reconciled |
| Transaction business rollback | Failed before commit | Domain code | No partial commit |
| Transaction commit ambiguous | Unknown | Unknown code/protocol | Never claims rollback |
| Rate-limited client | API rejection | 429 | DB not called |
| Duplicate idempotency key / different payload | Conflict | 409 | Not applied twice |
| Reactive timeout | Publisher error | Per taxonomy | Never returns fake success |

### 17.8. Cleanup and Isolation

Scope test keys as `it::<runId>::order::<logicalId>` rather than wiping whole collections via `deleteAll` on shared clusters. Clean up only after worker threads and publishers complete, and avoid deleting documents tied to unresolved transactions. When Docker is unavailable, report integration tests as not run—**never** treat skipped tests as proof of CRUD or error-mapping correctness.

## 18. Logging, Tracing, Data Safety, and Production Operations

Returning clean `ProblemDetail` payloads to callers is not enough for operability without well-structured logs and metrics. Couchbase logs must retain **operation semantics** and **error origins** without exposing sensitive data.

### 18.1. Recommended Log Structure

~~~json
{
  "trace_id": "01JTEST9H4V",
  "request_id": "req-123",
  "api_operation": "confirm_order",
  "storage_operation": "transaction.commit",
  "logical_store": "primary-orders",
  "category": "WRITE_OUTCOME_UNKNOWN",
  "exception_type": "TransactionCommitAmbiguousException",
  "http_status": 503,
  "retry_action": "RECONCILE",
  "duration_ms": 812
}
~~~

Use a `logical_store` alias like `primary-orders` instead of raw connection strings, and omit full PII-bearing document IDs, SQL++ parameter values, tenant secrets, and passwords from logs. Recording `exception_type` in **internal logs** is valuable, while it **does not belong** in public `ProblemDetail` responses.

### 18.2. Failure-Taxonomy Metrics

| Suggested metric | Recommended labels | Purpose |
| --- | --- | --- |
| `api_problem_total` | `code`, `status`, endpoint template | Public error frequency |
| `couchbase_request_errors_total` | logical store, op, error category | Errors by adapter |
| `couchbase_cas_conflicts_total` | operation | Contention / optimistic lock rate |
| `couchbase_ambiguous_mutations_total` | operation | Outcomes requiring reconciliation |
| `couchbase_transaction_ambiguous_total` | capability | Duplicate-retry risk signal |
| `couchbase_transaction_rollback_total` | business/infra category | Failures before commit |
| `couchbase_query_index_errors_total` | query type | Missing indexes, build failures |
| `couchbase_query_timeouts_total` | query type | SLO / Index Service backlog |
| `idempotency_replay_total` | endpoint, outcome | Replays preventing duplicates |
| `api_dependency_latency_seconds` | logical store, operation | p50/p95/p99 latency |
| `api_retry_attempts_total` | layer, reason | Detect retry amplification |
| `api_rate_limited_total` | endpoint | API admission behavior |

These are **application-defined metric suggestions**, not built-in Couchbase/Spring defaults. Never attach raw order IDs, customer IDs, or `requestId` as metric labels due to high cardinality and privacy risk.

### 18.3. SLOs and Alerts Separating Client vs. Server Faults

- Client 4xx validation errors rarely indicate dependency outages; measure them separately to track UX.
- Rising 409 CAS conflicts can signal a hot contended document; evaluate retry behavior and business rejection rates.
- Rising 503 dependency timeouts → inspect Index/KV latency, node health, and connection pools.
- Rising `WRITE_OUTCOME_UNKNOWN` → prioritize reconciliation queues and investigate response loss/quorum issues.
- Spike in `INTERNAL_DATA_ERROR` right after deployment → schema compatibility, migration, or converter regression.
- Sudden 404 spike against a single bucket/scope → likely a routing misconfiguration rather than mass customer deletions.

### 18.4. Distinguishing Operational Rollbacks from Business Rejections

A transaction rolled back due to `InsufficientInventory` is an **intended business rejection**, not an outage alert. A transaction failing with `DurabilityImpossibleException` is a configuration/cluster fault. Both surface via `TransactionFailedException`, so classification must assign them distinct categories.

### 18.5. Returning Consistent Retry Advice

If your public `ProblemDetail` exposes `retryable`:

| Public code | `retryable` | Guidance |
| --- | :---: | --- |
| `VALIDATION_FAILED` | false | Fix request payload |
| `ORDER_NOT_FOUND` | false | Check ID or resource state |
| `ORDER_VERSION_CONFLICT` | Workflow-dependent | Reload and re-apply business intent |
| `ORDER_PRECONDITION_FAILED` | false for same ETag | GET fresh ETag |
| `DEPENDENCY_UNAVAILABLE` | Possibly | Retry with jitter/backoff if safe |
| `WRITE_OUTCOME_UNKNOWN` | **No blind retry** | Look up operation via stable ID |
| `REQUEST_PAYLOAD_MISMATCH` | false | Never reuse idempotency key with altered payload |
| `RATE_LIMITED` | true per policy | Honor `Retry-After` |

Avoid slapping `retryable=true` onto every 503 without distinguishing safe GETs from non-idempotent POSTs. Consider an `action` field (`RELOAD`, `CHECK_OPERATION`, `CONTACT_SUPPORT`) instead of a boolean when richer protocol guidance helps.

## 19. Case Study: Order Confirmation API with Inventory and Outbox

### 19.1. Context

A system uses three collections on the same Couchbase cluster:

~~~text
shop_live.commerce.orders
shop_live.warehouse.stocks
shop_live.integration.outbox
~~~

Request:

~~~http
POST /api/orders/order-123/confirm
Idempotency-Key: confirm-req-456
Content-Type: application/json

{"confirmedBy":"customer-100"}
~~~

Requirement: confirm the Order, decrement stock, and write an outbox event **in one transaction**, without decrementing stock or emitting events twice when clients retry.

### 19.2. Successful Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "new-etag"

{
  "id": "order-123",
  "status": "CONFIRMED",
  "requestId": "confirm-req-456"
}
~~~

For other endpoints, a project might choose `204` or `202` depending on synchronous vs. asynchronous workflows, provided the spec separates **confirmed commit** from **accepted for processing**. When the SDK transaction returns success while unstaging is incomplete, never treat it as failed; return status per the commit contract.

### 19.3. Seven Error Scenarios That Must Differ

| Case | Root cause | API response | Client behavior |
| --- | --- | --- | --- |
| 1 | Missing/invalid body | `400 VALIDATION_FAILED` | Fix request body |
| 2 | Order key missing | `404 ORDER_NOT_FOUND` | Verify Order ID |
| 3 | Order `CANCELLED` | `409 ORDER_INVALID_STATE` | Do not retry same intent |
| 4 | Insufficient stock | `409 INVENTORY_INSUFFICIENT` | Adjust cart/quantity |
| 5 | Concurrent CAS conflict | `409 ORDER_VERSION_CONFLICT` or bounded internal retry | Reload/resolve |
| 6 | Transaction failed due to SDK infrastructure | `503 DEPENDENCY_UNAVAILABLE` | Retry per safe policy |
| 7 | Transaction commit ambiguous | `WRITE_OUTCOME_UNKNOWN` / status endpoint | Reconcile; do not issue a new request |

If the endpoint accepts `If-Match`, distinguish stale ETags with `412`. Never allow the same operation path to emit `409` and `412` inconsistently.

### 19.4. Transactional Command and Idempotency Marker

~~~java
// Skeleton: prepare stable operation IDs before the lambda.
String requestId = command.idempotencyKey();
String outboxKey = "outbox::" + requestId;
String operationKey = "operation::" + requestId;

var result = cluster.transactions().run(ctx -> {
    // 1. Insert operation marker using stable requestId.
    // 2. ctx.get Order/Stock, validate state and invariants.
    // 3. ctx.replace Order, ctx.replace Stock.
    // 4. ctx.insert OutboxEvent with stable eventId.
    // 5. Commit atomically within the cluster.
});
~~~

This is a protocol skeleton rather than a complete implementation handling duplicate-marker races. You still need to distinguish duplicate operation keys with **identical payloads** vs. **different payloads**, inspect committed operation state after ambiguous outcomes, and handle in-flight requests. Never send directly to Kafka inside the transaction lambda (it can retry).

### 19.5. API Outcome Decision Flow

~~~mermaid
flowchart TD
    A["POST confirm + Idempotency-Key"] --> B{"Input/auth valid?"}
    B -->|No| C["400 / 401 / 403"]
    B -->|Yes| D["Lookup operation marker"]
    D --> E{"Already committed?"}
    E -->|Yes, same payload| F["Return prior result"]
    E -->|Yes, different payload| G["409 Payload mismatch"]
    E -->|No| H["Transaction Order + Stock + Outbox"]
    H --> I{"Outcome?"}
    I -->|Committed| J["200 Confirmed"]
    I -->|Business reject| K["404 / 409 / 422"]
    I -->|Failed before commit| L["503 / domain-specific"]
    I -->|Commit ambiguous| M["Status lookup / reconcile"]
~~~

### 19.6. Test Assertions Must Verify Data State Too

- **Success:** Order `CONFIRMED`, stock decremented once, one outbox event carrying the request ID.
- **Business rollback:** all three documents remain in their exact pre-operation state.
- **CAS conflict:** zero lost updates; client gets a conflict or the service safely retries and succeeds.
- **Same-key replay:** no additional stock deduction or duplicate outbox event.
- **Altered-payload replay:** `409` with zero mutations.
- **Ambiguous:** public API never falsely reports rollback; operation lookup/recovery path works.
- **Index lag:** queries filtering Orders by status use appropriate scan consistency rather than turning lag into `404`.
- **TTL:** authoritative Orders have no accidental short expiry; operation marker retention matches the replay contract window.

### 19.7. When Infrastructure Is Completely Down

The API may be unable to read the operation marker during a total dependency outage. Never guess “the request hasn’t run yet” simply because the marker could not be read; depending on timing, an earlier call may already have committed. Return a sanitized `503` preserving the original request ID so the client can verify once service recovers.

## 20. Practice Exercises and Self-Check Questions

### 20.1. Practice Requirements

Build a `POST /api/carts/{id}/checkout` API backed by Spring Data Couchbase. Carts carry `@Version Long cas`, inventory lives in a separate collection, and requests include `Idempotency-Key`.

1. Define at least these public error codes: `CART_NOT_FOUND`, `CART_VERSION_CONFLICT`, `INVENTORY_INSUFFICIENT`, `WRITE_OUTCOME_UNKNOWN`, `DEPENDENCY_UNAVAILABLE`.
2. Choose `409` vs. `412` based on the presence or absence of `If-Match`.
3. Create a `CartStore` port with zero SDK exception imports.
4. Implement a repository/SDK adapter enforcing insert-only creates and CAS-guarded updates.
5. Implement a `@RestControllerAdvice` returning `ProblemDetail`.
6. Implement a co-clustered Order/Stock/Outbox transaction with an idempotency marker.
7. Write `MockMvc` tests verifying `400/404/409/412/428/503` and `ProblemDetail` structure.
8. Write Testcontainers tests for real CAS conflicts, duplicates, and rollbacks, verifying post-error DB state.
9. Write tests for SQL++ index failures and `REQUEST_PLUS` so missing indexes never become false 404s.
10. Write an adapter test simulating ambiguous outcomes without causing double checkouts.
11. Add `traceId`, classified metrics, and logs free of PII/secrets.
12. Write a runbook distinguishing an Index Service outage from duplicate requests.

### 20.2. Self-Check Questions

1. **Why avoid `assertThrows(Exception.class)` in CAS tests?** It can pass falsely when the cluster is down.
2. **Is SDK `DocumentNotFoundException` always `404`?** No; service context determines the status.
3. **How does repository `findById` usually represent missing keys?** `Optional.empty()`.
4. **What does `DocumentExistsException` after `insert` usually map to?** `409` duplicate, unless idempotent replay applies.
5. **Is `repository.save` insert-only by default?** Never assume so.
6. **What is a stale CAS without `If-Match` usually mapped to?** `409`.
7. **What is an `If-Match` mismatch in HTTP semantics?** `412`.
8. **What if an API requires `If-Match` and the header is omitted?** `428`.
9. **Should a Couchbase SDK auth failure return `401` to API callers?** No; it is a backend identity/configuration fault.
10. **Must an empty query return `404`?** No; search endpoints normally return `200 []`.
11. **Does index lag mean the document doesn’t exist?** No.
12. **Does `REQUEST_PLUS` create indexes or strengthen durability?** No.
13. **Is an expired document always `410`?** No; `410` requires confirmed historical deletion knowledge.
14. **Does an ambiguous timeout prove the write rolled back?** No.
15. **When is `202` appropriate?** When async work was accepted and reliable status tracking exists.
16. **What should same `Idempotency-Key` with a different payload return?** `409`.
17. **Can `TransactionCommitAmbiguous` be retried blindly?** No.
18. **Should `TransactionFailed` caused by insufficient stock return `503`?** No; inspect and map the domain cause.
19. **Why is reactive `onErrorResume(error -> Mono.empty())` dangerous?** It disguises I/O errors as missing data.
20. **Does HTTP `429` represent every SDK overload error?** No; `429` is an API admission/rate-limit contract.
21. **What must rollback tests verify besides HTTP status?** Final state of all involved documents.
22. **Should `ProblemDetail` contain SDK stack traces?** No.
23. **Why tag metrics with `logical_store`?** To pinpoint failing clusters, buckets, and adapters.
24. **Should `requestId` be a metric label?** No, due to high cardinality and PII risks.
25. **Is technical write/readback QA equivalent to academic Content QA?** No; a dedicated Content QA step is required.

## 21. Pre-Production API Checklist

### HTTP Contract

- [ ] Error mapping table defined per **business operation**, not merely by exception class.
- [ ] `400/422` used for invalid input; `401/403` reserved for API client authentication/authorization.
- [ ] `404` returned for contractually missing resources; query/index failures never disguised as `404`.
- [ ] `409` used for duplicates/business conflicts; `412/428` used when HTTP `If-Match` semantics apply.
- [ ] `429` used strictly for published rate-limit contracts; `5xx` used for dependency/internal faults.
- [ ] Responses use `application/problem+json` with `type`/`title`/`status`/`detail`/`instance`/`code`/`traceId`.
- [ ] Public error codes remain stable and never expose raw SDK exceptions, causes, SQL++, or secrets.

### Persistence and Consistency

- [ ] `insert` enforces create-only semantics rather than check-then-upsert.
- [ ] `@Version`/CAS verified with two real snapshots.
- [ ] Stale CAS errors kept distinct from SDK timeouts and ambiguous mutations.
- [ ] Query/index/routing failures never masked as empty result sets.
- [ ] Read-after-write queries configure appropriate scan consistency.
- [ ] Converter failures on persisted JSON never treated as client `400` input errors.
- [ ] Missing cluster/bucket/collection/RBAC fails fast and logs accurately.
- [ ] Durability/quorum matches actual cluster topology.
- [ ] `TransactionFailed`/`Expired` separated cleanly from `CommitAmbiguous`.
- [ ] No external side effects placed inside retryable transaction lambdas.
- [ ] TTL/expiry handled as document lifetime, never confused with transient connectivity issues.

### Retries, Idempotency, and Security

- [ ] Retries have clear ownership, timeout budgets, backoff/jitter, and no amplification.
- [ ] CAS retries reload and recompute rather than retrying stale entities.
- [ ] Retrying ambiguous writes never generates new business IDs.
- [ ] Stable idempotency/operation markers and status lookups provided where required.
- [ ] `202` returned only alongside durable async acceptance and status tracking.
- [ ] `Retry-After` never encourages duplicate side effects.
- [ ] Spring Security `401/403` handled at proper security filters/entry points.
- [ ] Logs sanitized with safe correlation IDs.
- [ ] Stack traces, credentials, SQL++, and raw PII omitted from `ProblemDetail`.
- [ ] Rate limiting never used to paper over backend overload.

### Testing and Operations

- [ ] Unit tests assert domain error invariants.
- [ ] MockMvc/WebFlux contract tests assert statuses, content types, codes, and fields.
- [ ] Testcontainers prove real duplicate, CAS, query/index, and rollback behavior.
- [ ] Failure tests inspect database state, not exceptions alone.
- [ ] Ambiguity fault-injection tests kept isolated from regular regression suites.
- [ ] Reactive tests subscribe to publishers and clean up properly.
- [ ] CI provisions Docker/resources/timeouts; skipped integration tests never count as passing.
- [ ] Metrics separate business rejections, dependency unavailability, and unknown write outcomes.
- [ ] Alerts scoped by logical cluster/bucket and SLO with reconciliation runbooks.
- [ ] STEP 4 technical write/readback is never conflated with Content QA STEP 6.

## Official Reference Documentation

- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `type`, `title`, `status`, `detail`, `instance`, and extensions.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `400`, `404`, `409`, `410`, `412`, `429`, `503`, `504`, and conditional requests.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` and `429 Too Many Requests`.
- [Spring Framework — Error Responses / ProblemDetail](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html): `ProblemDetail`, `ErrorResponse`, `@ControllerAdvice`.
- [Spring Framework — WebFlux Exceptions](https://docs.spring.io/spring-framework/reference/web/webflux/ann-rest-exceptions.html): reactive error responses.
- [Spring Boot — Error Handling](https://docs.spring.io/spring-boot/reference/web/servlet.html): MVC error support and auto-configuration.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): CRUD, derived queries, and exceptions.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Id`, `@Version`, `@Document(expiry)`.
- [Spring Data Couchbase — Transactions](https://docs.spring.io/spring-data/couchbase/reference/couchbase/transactions.html): transaction manager and exception semantics.
- [Couchbase Java SDK — Error Handling](https://docs.couchbase.com/java-sdk/current/howtos/error-handling.html): exceptions, timeouts, retries, and context.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `insert`, `replace`, CAS, expiry/durability.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): Query/Index Services and scan consistency.
- [Couchbase Java SDK — Distributed Transactions](https://docs.couchbase.com/java-sdk/current/howtos/distributed-acid-transactions-from-the-sdk.html): transaction lambdas, retries, commit/error handling.
- [Couchbase Java SDK — Transaction Error Handling](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions-error-handling.html): `TransactionFailedException`, `TransactionCommitAmbiguousException`, unstaging.
- [Couchbase Server — Durability](https://docs.couchbase.com/server/current/learn/data/durability.html): quorum, persistence, and ambiguous outcomes.
- [Project Reactor — Testing](https://projectreactor.io/docs/test/release/reference/): `StepVerifier`, error signals, and subscription.
- [Testcontainers Java — Couchbase Module](https://java.testcontainers.org/modules/databases/couchbase/): isolated real server testing.
