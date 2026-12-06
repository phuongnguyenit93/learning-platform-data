# 428 Precondition Required and Mandatory Precondition Policies

## 1. Why Must a REST API Require Preconditions on Updates?

Suppose two employees concurrently edit order **ord-123**:

~~~text
09:00  Both A and B read the order, version = 7, note = "Giao giờ hành chính"
09:01  A changes note to "Liên hệ trước 30 phút"
09:02  B changes note to "Để tại lễ tân" based on stale data
~~~

If the server accepts every PATCH without checking version, B's edit **silently overwrites** A's edit. This is a **lost update**, a common concurrency bug across multiple HTTP clients.

The familiar solution is **optimistic concurrency control**: the server returns a validator representing the resource version; the client must send that validator back as a condition; the server writes only if the resource still satisfies the condition at write time. Yet if an older client **omits the precondition**, overwrite protection is bypassed.

**428 Precondition Required** is the status code allowing the server to **reject requests missing a mandatory precondition**. Combined with **If-Match**, **412 Precondition Failed**, and atomic writes, the API prevents clients from modifying based on stale versions.

This lesson belongs to the **Conditionals and Concurrency** chapter of the **INTEGRATION_API_REST** module. It connects resource design, URIs, HTTP methods, and status codes with ETag contracts, PUT/PATCH/DELETE, caching, idempotency, OpenAPI, authentication, authorization, and Java/Spring testing.

After this lesson, you will be able to:

- Explain why **428** differs from **412**, **409**, **400**, **404**, and **304**.
- Design policies requiring **If-Match** on updates/deletes and **If-None-Match: \*** on create-only operations.
- Understand strong/weak ETags and the relationship between representation validators and internal versions.
- Implement version comparisons and writes **atomically in the database**, not just pre-checks via SELECT.
- Design Problem Details, OpenAPI specs, client handling, security, and concurrency tests.

## 2. Definition of 428 in HTTP

**RFC 6585** defines **428 Precondition Required**: the origin server requires the request to be conditional. A classic use case is a policy rejecting updates not bound to the current version, preventing lost updates.

~~~http
PATCH /orders/ord-123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{"note":"Gọi trước khi giao"}
~~~

The endpoint published that **If-Match** is mandatory, yet the request omitted the header:

~~~http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/precondition-required",
  "title": "Precondition required",
  "status": 428,
  "detail": "Read the current ETag and send If-Match when editing the order.",
  "code": "IF_MATCH_REQUIRED"
}
~~~

**Important characteristics:**

1. **428** indicates the request **failed to satisfy the mandatory-precondition policy**; it does not mean a specific ETag was wrong.
2. **428** can apply to PUT, PATCH, DELETE, or another request when the contract mandates preconditions; not every unsafe method automatically needs 428.
3. **428 alone does not prevent lost updates** if the server fails to check the condition atomically at write time.
4. **428 responses MUST NOT be stored by caches** per RFC 6585. The **Cache-Control: no-store** header in the example reinforces this requirement.
5. The body can explain how to fix the request. **Problem Details per RFC 9457** is a useful format, though not strictly required to emit 428.

### 2.1. Related Standards

| Standard | Scope |
| --- | --- |
| **RFC 6585** | Defines 428 and the rule that 428 responses must not be cached. |
| **RFC 9110** | HTTP semantics, ETag, If-Match, If-None-Match, 304, 412, and condition evaluation. |
| **RFC 9457** | Problem Details for structured error responses. |
| **OpenAPI 3.1** | Publishing mandatory headers and possible responses. |

Standards define protocol semantics; **which endpoints require preconditions** remains an application policy choice.

## 3. ETag, Strong Validators, and Internal Versions

GETting a resource can return an ETag:

~~~http
GET /orders/ord-123 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"
Cache-Control: private, no-store

{"id":"ord-123","status":"PENDING","note":"Giao giờ hành chính"}
~~~

**ETag** is a validator of the **selected representation**, not necessarily a primary key or a directly exposed database version. The string **"order-v7"** is merely an illustrative name; clients must treat it as an opaque value and send it back verbatim.

| Concept | Meaning |
| --- | --- |
| **Resource** | Logical domain object, e.g., an order. |
| **Representation** | Payload transferred over HTTP, such as JSON at a given point in time and variant. |
| **ETag** | Validator for a representation, usable in conditional request comparisons. |
| **Database version** | Internal data supporting optimistic locking; may derive an ETag if semantics are preserved. |

### 3.1. Strong and Weak ETags

~~~http
ETag: "order-v7"
~~~

This is a **strong entity tag**. Meanwhile:

~~~http
ETag: W/"order-v7"
~~~

is a **weak entity tag**.

**If-Match uses strong comparison.** A weak ETag prefixed with **W/** does not satisfy strong comparison against a strong ETag, even when their quoted strings match. For policies preventing overwrites of stale versions, provide strong ETags the server can verify accurately.

**If-None-Match uses weak comparison**, typically appropriate for cache validation on GET. Never assume a validator suitable for conditional GET is automatically strict enough for optimistic updates.

### 3.2. Strong ETags Must Reflect the Real Representation

Issuing **"order-v7"** as a strong ETag is valid only when the server guarantees every change needing distinction in the representation yields a different validator. For example, if JSON includes **status** yet a service modifies status without incrementing version, an ETag built from that version no longer satisfies strong-validator semantics.

When multiple variants exist (full/summary JSON, language, content coding), design validators per selected representation. Never blindly emit one shared strong ETag across representations with different bytes.

### 3.3. Can Last-Modified Replace If-Match?

HTTP also has **If-Unmodified-Since**, e.g.:

~~~http
If-Unmodified-Since: Wed, 18 Nov 2026 10:00:00 GMT
~~~

However, HTTP-date resolution is typically in seconds; multiple updates can occur within one second. For contended writes, **If-Match + strong ETag** is generally better. If policy requires `If-Match`, do not accept an arbitrary time header as equivalent without assessing safety.

## 4. The GET → If-Match → PATCH Flow

### 4.1. Read Step

~~~http
GET /orders/ord-123 HTTP/1.1

HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json

{"id":"ord-123","status":"PENDING","note":"Giao giờ hành chính"}
~~~

### 4.2. Successful Update Step

~~~http
PATCH /orders/ord-123 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v7"

{"note":"Liên hệ trước 30 phút"}

HTTP/1.1 200 OK
ETag: "order-v8"
Content-Type: application/json

{"id":"ord-123","status":"PENDING","note":"Liên hệ trước 30 phút"}
~~~

These blocks illustrate consecutive requests and responses. The server checks version 7, commits the update, and advances the validator to 8. If omitting the body, the API can use **204 No Content** on success, but must never place JSON inside a 204 body.

### 4.3. Stale Update Step from Another Client

Client B previously also read v7, but sends after A already updated:

~~~http
PATCH /orders/ord-123 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v7"

{"note":"Để tại lễ tân"}

HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.com/problems/stale-representation",
  "title":"Precondition failed",
  "status":412,
  "detail":"The order has changed; please re-read before editing.",
  "code":"RESOURCE_VERSION_MISMATCH"
}
~~~

The client should reload data and **review/reconcile** A's edit. If the client automatically fetches the new version and re-sends its old payload without checking, it can reintroduce lost updates **at the business level**, even though the protocol used the right ETag.

### 4.4. Concurrency Illustration

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant API as Orders API
    participant DB as Database
    A->>API: GET /orders/123
    API-->>A: 200 ETag v7
    B->>API: GET /orders/123
    API-->>B: 200 ETag v7
    A->>API: PATCH If-Match v7
    API->>DB: UPDATE WHERE version=7
    DB-->>API: 1 row updated, version=8
    API-->>A: 200 ETag v8
    B->>API: PATCH If-Match v7
    API->>DB: UPDATE WHERE version=7
    DB-->>API: 0 rows updated
    API-->>B: 412 Precondition Failed
~~~

## 5. Distinguishing 428, 412, 409, 400, 404, and 304

| Scenario | Status | Explanation |
| --- | --- | --- |
| PATCH endpoint mandates `If-Match`, request omits it. | **428** | Required precondition type missing. |
| PATCH sends valid `If-Match`, but validator is stale. | **412** | Precondition evaluated and failed. |
| Create-only PUT has `If-None-Match: *`, resource already exists. | **412** | "Does not exist" condition is false. |
| `If-Match` matches, yet order is `SHIPPED` and cannot be cancelled. | **409** | Business rule conflict, not stale ETag. |
| `If-Match` value is malformed or violates published parser contract. | **400** | Invalid header. |
| Request targets nonexistent or undisclosed resource. | **404** | Depends on check order and permission policy. |
| GET has `If-None-Match` matching cached version. | **304** | Skip retransmitting body; not a write error. |
| Missing or invalid credentials. | **401** | Authentication error; do not replace with 428. |
| Client not authorized to mutate resource. | **403** or **404** to hide existence | Enforce permission boundary before revealing version state. |

Summary:

~~~text
Missing endpoint-mandated precondition -> 428 Precondition Required
Precondition present, evaluates false  -> 412 Precondition Failed
Precondition valid, business state bars -> 409 Conflict
~~~

### 5.1. Nonexistent Resource: 404 or 412?

There is no single fixed answer for every method and header. For `If-Match` specifying an entity tag when the resource has no current representation, the condition cannot match and may lead to **412** when the server evaluates preconditions. However, the server must still check authentication, authorization, normal request validity, and non-disclosure policies; **404/403** may be returned earlier per semantics and evaluation order.

Do not force every nonexistent ID mechanically into 412 or 404; test evaluation ordering and document it clearly.

### 5.2. Is If-Match: * Equal to a Strong ETag?

**No.** The header:

~~~http
If-Match: *
~~~

requires only that a current representation exists; it does not prove the client just read a specific version. If policy is "edit only the exact version read," a **specific strong ETag** is required. The server must reject wildcards under that contract rather than treating `*` as matching every version. You can return 428 when the required precondition type is unmet, or 400 if header format rules are documented that way; what matters is never silently bypassing protection.

Per HTTP, `If-Match` also permits **a list of entity tags**; the later examples illustrate only a single specific tag. Systems claiming full HTTP conditional semantics must use a standards-compliant parser and comparison logic.

## 6. Policy Matrix by Operation Type

| Endpoint | Precondition to Require | Missing Precondition | Unsatisfied Precondition |
| --- | --- | --- | --- |
| **GET /orders/{id}** | Optional `If-None-Match` for caching. | Normal GET, usually **200**. | Matching ETag can return **304**, not 428. |
| **PATCH /orders/{id}** | **If-Match** with specific strong ETag. | **428** | **412** |
| **PUT /orders/{id}** when replacing | **If-Match** when replacing current resource. | **428** | **412** |
| **DELETE /orders/{id}** sensitive | **If-Match** when requiring confirmation of version to delete. | **428** | **412** |
| **PUT /draft-orders/{clientId}** create-only | **If-None-Match: \***. | **428** | **412** if already exists. |
| **POST /orders** server-generated ID | `Idempotency-Key` when deduplication needed; do not force If-Match. | Not 428 by default. | Handle via dedicated idempotency/conflict mechanism. |
| **POST /orders/{id}/cancel** | May require `If-Match` for version-dependent actions. | **428** if policy mandates. | **412** if wrong version; **409** if version right but business forbids cancel. |

This is an **illustrative policy**, not a mandate that every API enforce identical rules on these endpoints. A middleware forcing 428 onto **every POST/PUT/PATCH/DELETE** breaks many creations, uploads, callbacks, or commands with different concurrency models.

### 6.1. If-Match and If-None-Match Solve Different Problems

- **If-Match: "order-v7"**: execute only when the current representation matches the validator that was read.
- **If-None-Match: \***: execute only if the resource has no current representation; typically used for **create-only** PUT.

Do not use `If-None-Match: *` to update an existing resource, and do not demand a client know the ETag of an uncreated order when POSTing to a collection.

### 6.2. Create-Only PUT with Client-Chosen ID

~~~http
PUT /draft-orders/0c48ec7a-8a14-4a71-ac0a-b8dd06dd0f88 HTTP/1.1
Content-Type: application/json

{"note":"Đơn nháp tạo khi ngoại tuyến"}

HTTP/1.1 428 Precondition Required
Cache-Control: no-store
~~~

Client sends precondition:

~~~http
PUT /draft-orders/0c48ec7a-8a14-4a71-ac0a-b8dd06dd0f88 HTTP/1.1
If-None-Match: *
Content-Type: application/json

{"note":"Đơn nháp tạo khi ngoại tuyến"}

HTTP/1.1 201 Created
Location: /draft-orders/0c48ec7a-8a14-4a71-ac0a-b8dd06dd0f88
~~~

If the URI already has a resource, the same `If-None-Match: *` fails and returns **412**. Notably, when the first request succeeded yet the client lost the response, the retry can receive 412. The client must GET and reconcile the resource by ID and permissions, **never assuming the first request failed and immediately generating a new ID**.

### 6.3. 428 Is Not Duplicate-POST Prevention

When POST creates a payment or order with a server-assigned ID, the client has no ETag for the new resource yet. To retry safely after timeouts without creating duplicate side effects, design **Idempotency-Key**, business keys, transactions, and outcome lookup. Demanding a meaningless `If-Match` on resource-creating POSTs does not substitute for those mechanisms.

## 7. Precondition Check Must Be Atomic with the Write

Wrong pattern:

~~~text
1. SELECT version FROM orders WHERE id = 123;  // v7
2. Compare If-Match with v7, conclude valid
3. Another request writes version to v8
4. UPDATE orders SET note = ... WHERE id = 123; // unconditional overwrite
~~~

This is a *time-of-check to time-of-use* (TOCTOU) bug. Reading and checking beforehand is insufficient.

### 7.1. SQL Compare-and-Swap

~~~sql
UPDATE orders
SET note = :note,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND version = :expected_version;
~~~

If **1 row** is updated, the request wrote against the expected version. If **0 rows**, either version changed, the resource is absent, or it does not belong to an authorized tenant. Classify safely according to permissions and current state, rather than returning 412 unconditionally.

PostgreSQL can return updated data via **RETURNING**:

~~~sql
UPDATE orders
SET note = :note,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND version = :expected_version
RETURNING id, note, status, version, updated_at;
~~~

**The version check and UPDATE live inside the same SQL statement**, preventing two requests with the same version from both updating the row. When using JPA/Hibernate, **@Version** provides optimistic locking, yet the application must still evaluate HTTP preconditions and map conflicts properly rather than returning 500 on expected contention.

### 7.2. Do Not Miss Fields or Update Paths

If a PATCH endpoint updates `note` and increments version while a batch job updates `status` without incrementing version, a version-derived strong ETag no longer accurately reflects the representation. Maintain a consistent versioning discipline across **every write path** and define ETags per representation.

### 7.3. Cross-Resource and Side Effects

`If-Match` guards the precondition on the evaluated resource, yet does not automatically guarantee correctness for:

- Inventory on another resource.
- Payments via external services.
- Queues/events emitted post-update.
- Distributed business constraints.

Add transactions, data constraints, transactional outboxes, idempotency, and recovery rules where needed. **428 is a precondition-enforcement gate, not the entire concurrency strategy.**

## 8. Consistent Error Bodies with Problem Details

**Problem Details per RFC 9457** provides a reusable error shape for 428/412/409 using media type **application/problem+json**. Example for missing `If-Match`:

~~~http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7af1

{
  "type": "https://api.example.com/problems/precondition-required",
  "title": "Precondition required",
  "status": 428,
  "detail": "This endpoint requires a strong ETag in If-Match.",
  "instance": "/problems/occurrences/req-7af1",
  "requiredHeaders": ["If-Match"],
  "code": "IF_MATCH_REQUIRED",
  "requestId": "req-7af1"
}
~~~

Fields **type**, **title**, **status**, **detail**, and **instance** belong to the standard model. **requiredHeaders**, **code**, and **requestId** are **API-defined extensions**. Never key client logic off natural-language strings in `detail`/`title`; rely on stable **type/code**.

A 412 response:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/precondition-failed",
  "title": "Precondition failed",
  "status": 412,
  "detail": "The data has changed since your last read.",
  "code": "STALE_RESOURCE_VERSION"
}
~~~

When the caller lacks permission to view the new copy, never return full current data or the new ETag in the body to "help fix the error." Protect tenants, accounts, and permissions even on error branches.

### 8.1. When Should 409 Be Returned Instead of 412?

Suppose the client reads **"order-v8"** and sends a cancel command:

~~~http
POST /orders/ord-123/cancel HTTP/1.1
If-Match: "order-v8"
~~~

If version is still 8 yet status is already SHIPPED (and the validator genuinely covers the state being evaluated), the operation fails due to **business rules**:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "code": "ORDER_ALREADY_SHIPPED"
}
~~~

In practice, if SHIPPED was written after the client read, a proper validator would also have changed and the stale client would receive 412. A 409 makes sense when the client **genuinely holds the current version**, yet the action is disallowed by business state. This distinction helps SDKs guide users toward the proper remediation.

## 9. Java/Spring: Enforcing If-Match at the API Layer

Examples use **Spring Boot 3 / Spring Framework 6**, Spring MVC, and a database with a `version` column. All classes/services below illustrate the contract; production must add validation, security, repository, and transaction details.

### 9.1. DTOs and Service Interface

~~~java
import java.util.UUID;

record OrderView(
        UUID id,
        String status,
        String note,
        long version) {}

record ChangeNoteRequest(String note) {}

interface OrderCommandService {
    OrderView getAuthorized(UUID id);
    OrderView updateNoteIfVersion(
            UUID id, long expectedVersion, String note);
}

class PreconditionRequiredException extends RuntimeException {}
class PreconditionFailedException extends RuntimeException {}
class InvalidConditionalHeaderException extends RuntimeException {}
~~~

Here **getAuthorized** and **updateNoteIfVersion** must resolve tenant/actor from the server-verified authenticated identity, never trusting just a client-submitted UUID. Changes altering the representation must consistently change the version.

The PATCH example handles only one field `note` and assumes requests always contain a valid value for it. Under full **application/merge-patch+json**, an **omitted field** differs from **sending null to remove the field**; a simple DTO may fail to distinguish the two. Real systems must validate patch structure and implement full JSON Merge Patch per contract before writing.

### 9.2. Codec for a Fixed-Format Strong ETag

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

final class OrderEtags {
    private static final Pattern SINGLE_TAG =
            Pattern.compile("\"order-v([1-9][0-9]*)\"");

    private OrderEtags() {}

    static String fromVersion(long version) {
        return "\"order-v" + version + "\"";
    }

    static long requireSingleVersion(String ifMatch) {
        if (ifMatch == null || ifMatch.isBlank()) {
            throw new PreconditionRequiredException();
        }

        Matcher matcher = SINGLE_TAG.matcher(ifMatch.trim());
        if (!matcher.matches()) {
            throw new InvalidConditionalHeaderException();
        }
        try {
            return Long.parseLong(matcher.group(1));
        } catch (NumberFormatException ex) {
            throw new InvalidConditionalHeaderException();
        }
    }
}
~~~

**Intentional limitation:** this codec accepts only **a single strong tag** in Orders API's specific format, not a general parser for all valid HTTP `If-Match` values. HTTP supports entity-tag lists and wildcards; if an API claims full compliance, use a standards-compliant parser/strong comparison. If lost-update prevention requires a specific validator, the system may **reject wildcards and weak validators per published contract**, never silently treating them as valid versions.

Never merely format a numeric version as a string and assume you have a strong ETag. Incrementing the version on **every change that makes the representation distinguishable** is a prerequisite.

### 9.3. Controller Issuing ETag and Returning 428 When Missing

~~~java
import java.util.UUID;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
class OrderConcurrencyController {
    private final OrderCommandService service;

    OrderConcurrencyController(OrderCommandService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(@PathVariable UUID id) {
        OrderView value = service.getAuthorized(id);
        return ResponseEntity.ok()
                .eTag(OrderEtags.fromVersion(value.version()))
                .body(value);
    }

    @PatchMapping(
            path = "/{id}",
            consumes = "application/merge-patch+json")
    ResponseEntity<OrderView> patch(
            @PathVariable UUID id,
            @RequestHeader(
                    value = HttpHeaders.IF_MATCH,
                    required = false)
            String ifMatch,
            @RequestBody ChangeNoteRequest body) {

        long version = OrderEtags.requireSingleVersion(ifMatch);
        OrderView changed = service.updateNoteIfVersion(
                id, version, body.note());

        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_JSON)
                .eTag(OrderEtags.fromVersion(changed.version()))
                .body(changed);
    }
}
~~~

**Why `required = false` matters:** if **@RequestHeader** rejects missing headers automatically, Spring MVC typically generates **400 Bad Request** during binding before the controller's 428 policy runs. Checking for absence manually allows returning **428** per contract.

`If-Match` checks should be applied consistently across protected write endpoints, yet **never attach middleware requiring preconditions on every POST**.

### 9.4. ControllerAdvice Mapping 428, 412, and 400

~~~java
import java.net.URI;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ConcurrencyProblemHandler {

    @ExceptionHandler(PreconditionRequiredException.class)
    ResponseEntity<ProblemDetail> required() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.PRECONDITION_REQUIRED,
                "A strong ETag in If-Match is required.");
        problem.setTitle("Precondition required");
        problem.setType(URI.create(
                "https://api.example.com/problems/precondition-required"));
        problem.setProperty("code", "IF_MATCH_REQUIRED");

        return ResponseEntity
                .status(HttpStatus.PRECONDITION_REQUIRED)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .body(problem);
    }

    @ExceptionHandler(PreconditionFailedException.class)
    ResponseEntity<ProblemDetail> failed() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.PRECONDITION_FAILED,
                "Resource has changed; please re-read before editing.");
        problem.setTitle("Precondition failed");
        problem.setType(URI.create(
                "https://api.example.com/problems/precondition-failed"));
        problem.setProperty("code", "STALE_RESOURCE_VERSION");

        return ResponseEntity
                .status(HttpStatus.PRECONDITION_FAILED)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .body(problem);
    }

    @ExceptionHandler(InvalidConditionalHeaderException.class)
    ResponseEntity<ProblemDetail> invalid() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST,
                "If-Match does not match the format supported by this API.");
        problem.setTitle("Invalid conditional header");
        problem.setType(URI.create(
                "https://api.example.com/problems/invalid-precondition"));

        return ResponseEntity
                .status(HttpStatus.BAD_REQUEST)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
~~~

In a real project, **401/403 from Spring Security** may fire before the controller/advice; 404 for missing resources and 409 for business rule violations also need dedicated handlers. A catch-all handler must never turn unrelated exceptions into 428.

## 10. Implementing Atomic Updates and Handling Races

With **NamedParameterJdbcTemplate**, the core write can be written as:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.transaction.annotation.Transactional;

class OrderWriteRepository {
    private final NamedParameterJdbcTemplate jdbc;

    OrderWriteRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    int changeNote(
            UUID id,
            long tenantId,
            long expectedVersion,
            String note) {

        var params = new MapSqlParameterSource()
                .addValue("id", id)
                .addValue("tenantId", tenantId)
                .addValue("expectedVersion", expectedVersion)
                .addValue("note", note);

        return jdbc.update("""
            UPDATE orders
               SET note = :note,
                   version = version + 1
             WHERE id = :id
               AND tenant_id = :tenantId
               AND version = :expectedVersion
            """, params);
    }
}
~~~

The service calls the repository and classifies outcomes:

~~~text
validate authenticated principal and tenant permission
parse strong If-Match from request
perform UPDATE with tenant_id + id + expected_version
if affected rows == 1:
    read updated representation consistently
    return 200/204 and valid new ETag when appropriate
else:
    if resource not visible/does not exist:
        return 404 or 403 according to policy
    return 412 Precondition Failed
~~~

**The snippet covers only the update**, while the service must verify permissions, map 404/403, re-read the representation in an appropriate transaction, and avoid returning an inaccurate ETag. If multiple business statements or events are involved, use transactions/outbox or an equivalent consistency mechanism.

### 10.1. Why Not Simply SELECT First and Then UPDATE?

Two requests can both SELECT v7, both validate `If-Match`, and then both write if UPDATE lacks a version predicate. Put **version = :expectedVersion** inside the write SQL condition, or use genuine ORM optimistic locking.

### 10.2. If Using JPA/Hibernate

An entity with **@Version** helps detect concurrent updates; the framework issues version-conditional updates and tracks dirty state. Yet the API must still:

- Mandate the `If-Match` header per policy.
- Map validators to accurate versions/representations.
- Translate optimistic locking errors to **412** when they represent a failed HTTP precondition.
- Ensure every write path, including batch updates, respects versioning.

**`@Version` does not automatically add 428 to the HTTP contract**, nor does that annotation alone automatically generate semantically valid ETags.

## 11. OpenAPI 3.1: Publishing Headers and Error Codes

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders/{id}:
    get:
      summary: Read resource and strong ETag
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string, format: uuid}
      responses:
        '200':
          description: Returns order with validator
          headers:
            ETag:
              description: Validator of the returned representation
              schema: {type: string}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Order'}
        '304':
          description: Conditional GET unchanged
        '404':
          description: Order not found
    patch:
      summary: Update note using optimistic concurrency
      description: >
        Requires strong If-Match. Missing precondition returns 428,
        stale ETag returns 412, business conflict returns 409.
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string, format: uuid}
        - in: header
          name: If-Match
          required: true
          description: Strong ETag received from GET
          schema: {type: string}
          example: '"order-v7"'
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema: {$ref: '#/components/schemas/ChangeNote'}
      responses:
        '200':
          description: Updated and returns new representation
          headers:
            ETag:
              description: New validator when safely issuable
              schema: {type: string}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Order'}
        '400':
          description: Invalid conditional header or request
        '401':
          description: Missing valid authentication
        '403':
          description: Not authorized to edit order
        '404':
          description: Resource not found per policy
        '409':
          description: Business state conflict
        '412':
          description: Submitted validator no longer matches
          content:
            application/problem+json:
              schema: {$ref: '#/components/schemas/Problem'}
        '428':
          description: Missing mandatory precondition
          headers:
            Cache-Control:
              description: No-store; caches must not store 428
              schema: {type: string}
          content:
            application/problem+json:
              schema: {$ref: '#/components/schemas/Problem'}
components:
  schemas:
    Order:
      type: object
      required: [id, status, note]
      properties:
        id: {type: string, format: uuid}
        status: {type: string}
        note: {type: string}
    ChangeNote:
      type: object
      properties:
        note: {type: string}
    Problem:
      type: object
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
      additionalProperties: true
~~~

OpenAPI **required: true** on a header does not guarantee the server automatically returns 428. If the framework rejects missing headers with 400 or a gateway strips headers, runtime behavior diverges from the spec; configure and test down to the real HTTP layer.

The excerpt above covers only GET/PATCH. A **create-only PUT** endpoint needs **If-None-Match**, 201/412/428, and its own schema; a payment **POST** needs to document `Idempotency-Key` if supported.

## 12. Safety When Using Preconditions with Caches, Replicas, and Gateways

### 12.1. Conditional GET and 304 Do Not Replace 428

~~~http
GET /orders/ord-123 HTTP/1.1
If-None-Match: "order-v7"

HTTP/1.1 304 Not Modified
ETag: "order-v7"
~~~

**304 has no body** and serves conditional retrieval per HTTP semantics. **PATCH/PUT/DELETE** with a mismatched `If-Match` return **412**, never 304.

A 428 response **must not be stored by caches**. Errors containing user/tenant context need proper `Cache-Control` policies, typically **no-store** when storage must be avoided. ETags do not make content safe for public caching; authorization and per-tenant permissions must still be honored.

### 12.2. Reading from a Lagging Replica

Suppose GET hits a read replica returning ETag **"order-v7"**, while the primary already committed **"order-v8"**. A client PATCHing with v7 against the primary must receive **412**. Never skip checks because the client "just fetched the ETag"; under eventual consistency, reads can be stale.

The application may need read-your-writes, primary reads during reconciliation, or updated refresh UX. Final preconditions must always be checked where **commit authority** resides.

### 12.3. Gateways and Security Filters

A reverse proxy can emit errors before a request reaches the controller. Spring Security can return **401/403** before ControllerAdvice runs. Explicitly define:

- Where authentication and resource permissions are verified.
- Where `If-Match`/`If-None-Match` are mandated per endpoint.
- Where validators are evaluated and atomic updates executed.
- Where 400/401/403/404/409/412/428 are mapped to Problem Details.
- Which headers gateways are allowed to forward or modify.

Never let a gateway check only for the presence of `If-Match` and assume the controller updates safely: the database must still verify the condition at write time.

## 13. How Should Clients Handle 428, 412, and Retries?

### 13.1. Upon Receiving 428

428 typically signals **the client did not follow the endpoint contract**. Appropriate steps:

1. Inspect HTTP status and Problem Details to see which header is required.
2. GET the resource if authorized and retrieve the current strong ETag.
3. Read/display the latest content to the user, especially when updating a form.
4. Construct a new request from the reviewed state and send the right `If-Match`.

**Never fabricate an ETag** by incrementing a guessed version, and never send an arbitrary string just to satisfy presence checks.

### 13.2. Upon Receiving 412

412 indicates the supplied precondition **failed**. Clients can re-GET, display others' edits, reconcile data, or cancel the operation. Automatically fetching the new ETag and retrying the old payload without inspecting fresh data causes overwrites **at the business-decision level**.

For example, B wants to change the note from "Giao giờ hành chính" to "Để tại lễ tân", while A already changed it to "Liên hệ trước 30 phút". After 412, B must decide whether overwriting A's message makes sense; never just swap headers and proceed.

### 13.3. Upon Receiving 409

409 usually calls for a **business** resolution: `SHIPPED` forbids cancellation, inventory is insufficient, or the resource state bars the action. Even if the client fetches a new ETag, repeating the request may remain invalid. Use stable **problem type/code** values to present appropriate guidance.

### 13.4. When a Response Is Lost

If a PATCH committed yet its response was lost, retrying with the old `If-Match` can yield 412. **412 proves neither that the first attempt succeeded nor failed**: the client must read state to verify, or rely on idempotency/operation IDs when side effects require knowing the unique outcome.

For **POST /payments**, ETag does not replace **Idempotency-Key**. When a gateway returns 504, the backend may already have charged the card; retries must reuse the same key while the server enforces deduplication. **Conditional requests and idempotency solve related but distinct problems.**

## 14. Contract and Atomicity Testing

### 14.1. Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| T01 | GET valid resource | **200**, accurate strong ETag and body. |
| T02 | PATCH missing `If-Match` when policy mandates | **428**, no-store, Problem Details; **DB unchanged**. |
| T03 | PATCH matching strong `If-Match` | **200/204** per contract; version increments and new data matches. |
| T04 | PATCH using stale ETag | **412**, no fields overwritten. |
| T05 | Two concurrent PATCHes with same ETag | Only one wins; the other returns **412**; zero lost updates. |
| T06 | PATCH using weak ETag | Must not count as strong match; handled per policy/HTTP, no unconditional write. |
| T07 | PATCH with malformed `If-Match` value | **400** per sample parser contract, no data written. |
| T08 | PATCH with `If-Match: *` when policy mandates specific version | Rejected per contract, never bypasses lost-update protection. |
| T09 | GET with matching `If-None-Match` | **304**, no body. |
| T10 | Create-only PUT missing `If-None-Match: *` | **428**, not created. |
| T11 | Create-only PUT meeting condition, resource absent | **201**, valid Location, single resource. |
| T12 | Create-only PUT meeting condition, resource exists | **412**, old resource untouched. |
| T13 | DELETE mandating `If-Match` without header | **428**, not deleted. |
| T14 | DELETE with stale ETag | **412**, not deleted. |
| T15 | Precondition matches yet business forbids cancel | **409**, command not executed. |
| T16 | Unauthenticated or accessing another tenant | 401/403/404 per policy; never leaks ETag/data. |
| T17 | 428 response passing through cache/gateway | Cache does not store 428; status/headers/body intact. |
| T18 | Client retries after timeout | No duplicate side effects; outcome verified. |

### 14.2. MockMvc: Missing Precondition Must Return 428

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

mockMvc.perform(
        patch("/orders/{id}", orderId)
            .contentType("application/merge-patch+json")
            .content("{\"note\":\"Gọi trước khi giao\"}"))
    .andExpect(status().isPreconditionRequired())
    .andExpect(header().string("Cache-Control", "no-store"))
    .andExpect(content().contentTypeCompatibleWith(
            org.springframework.http.MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.status").value(428))
    .andExpect(jsonPath("$.code").value("IF_MATCH_REQUIRED"));
~~~

The example assumes the controller/handler above, an existing **orderId**, and a valid authenticated principal if Spring Security protects the endpoint. Tests should also assert the service was never invoked to write or query DB state before/after. Checking response status alone is insufficient to prove **zero side effects**.

### 14.3. MockMvc: Stale ETag Must Return 412

~~~java
mockMvc.perform(
        patch("/orders/{id}", orderId)
            .header("If-Match", "\"order-v7\"")
            .contentType("application/merge-patch+json")
            .content("{\"note\":\"Để tại lễ tân\"}"))
    .andExpect(status().isPreconditionFailed())
    .andExpect(jsonPath("$.status").value(412));
~~~

This expectation applies only when the DB is at a version other than 7 and the caller is authorized; tests must verify **note and version remain untouched**. Without permission, an authorization failure may precede 412.

### 14.4. Race Test Against a Real Database

An integration test should seed **version = 7**, then run two concurrent requests sharing the same ETag:

~~~text
Seed: id=123, version=7, note=old
Start barrier: A and B concurrently PATCH If-Match "order-v7"
Expected:
  Exactly one write commits
  One HTTP result = 200/204
  Other HTTP result = 412
  Final version = 8
  Final note = value of winner
  No duplicate business side-effect
~~~

With buggy SELECT-then-unconditional-UPDATE code, both can succeed; this test catches it. Use proper transactions and a real database (e.g., PostgreSQL in Testcontainers) to verify isolation, constraints, and affected row counts. Mock-service tests cannot fully prove transactional atomicity.

### 14.5. Validator Lifecycle to Test

1. GET returns strong ETag v7.
2. PATCH with `If-Match` v7 succeeds; version advances to v8.
3. New GET returns ETag v8 and changed representation.
4. GET with `If-None-Match` v8 can return 304.
5. PATCH with `If-Match` v7 does not write and returns 412.
6. Every change affecting the representation updates the validator appropriately.
7. Representation variants never reuse strong validators incompatibly.
8. Unauthorized errors never expose another tenant's current ETag.

## 15. Case Study: Upgrading a Live Order REST API

### 15.1. Context

An e-commerce system exposes endpoints:

- **GET /orders/{id}** reads an order.
- **PATCH /orders/{id}** updates notes.
- **POST /orders/{id}/cancel** cancels an unshipped order.
- **PUT /draft-orders/{clientId}** creates a draft from an offline-capable device.
- **POST /payments** captures payment with server-assigned payment ID.

The app uses PostgreSQL with a **version** column, yet currently every PATCH accepts unconditional requests. A new web app and an older mobile app both access it; users frequently report overwritten notes when two staff members edit concurrently. The system is multi-tenant with a reverse proxy in front of Spring.

### 15.2. Learner Tasks

1. Choose which endpoints need `If-Match`, `If-None-Match`, or `Idempotency-Key`.
2. Determine statuses for PATCH missing precondition, PATCH with stale ETag, and cancelling forbidden by state.
3. Propose the SQL statement preventing two writers from both succeeding from version 7.
4. Explain how to avoid leaking another tenant's data via 428/412 errors.
5. Design a rollout plan for the older mobile app.
6. Propose at least six tests and post-rollout monitoring metrics.

### 15.3. Sample Solution

| Endpoint | Policy |
| --- | --- |
| GET /orders/{id} | Issue strong ETag matching representation; optionally support `If-None-Match` for caching. |
| PATCH /orders/{id} | Require **specific strong If-Match**; missing **428**, stale **412**. |
| POST /orders/{id}/cancel | May require `If-Match` if command depends on version; matching version yet `SHIPPED` → **409**. |
| PUT /draft-orders/{clientId} | Create-only, mandate **If-None-Match: \***; missing **428**, existing URI **412**. |
| POST /payments | **Idempotency-Key** and durable deduplication against double charges; never invent an ETag for an uncreated resource. |

The core SQL is **`UPDATE ... WHERE id = :id AND tenant_id = :tenant AND version = :expectedVersion`** with **`version = version + 1`**. Affected rows = 1 means success; 0 rows requires classifying stale/missing/unauthorized before responding.

For security, **tenant comes from verified identity**, and the server never exposes someone else's current ETag or data in 412. If hiding resource existence, consistently return 404 for unauthorized resources.

**Controlled rollout plan:**

1. First emit ETags on GET and complete database mappings.
2. Update web/SDKs to retain ETags and send `If-Match`; add 412 reconciliation guidance.
3. Measure percentage of unconditioned requests per client version; run canary and integration tests.
4. Announce deprecation timeline for old mobile clients; if backward compatibility is needed, expose a clearly scoped endpoint/version rather than silently disabling protection on critical business endpoints.
5. Enable 428 on prepared endpoints; monitor 428, 412, 409, and transaction errors.

Priority tests: PATCH missing header writes nothing; PATCH with valid ETag updates; stale ETag writes nothing; two parallel PATCHes allow only one winner; create-only PUT never overwrites; payment POST retry with same key produces single transaction; cross-tenant callers cannot read/write; 428 responses are never cached.

### 15.4. Three Advanced Variations

**A. Transaction rollback:** A starts editing version 7, then its transaction rolls back. B sends `If-Match` v7; since DB version is still v7, B can succeed. Never return 412 merely because another transaction once started.

**B. Lagging read replica:** Client reads v7 from a replica after primary committed v8. PATCH to primary with v7 must receive 412; strategies like read-your-writes or primary reads during reconciliation may be needed.

**C. Response lost after commit:** B retries PATCH v7 and receives 412. That proves neither that B's first PATCH succeeded nor failed; verify state via GET, request IDs, or idempotency mechanisms if needed.

## 16. Common Anti-Patterns

| Anti-Pattern | Harm | Fix |
| --- | --- | --- |
| Docs mandate `If-Match` yet server accepts requests without it | One old client breaks concurrency protection | Enforce **428** per route/policy. |
| Returning 428 when an ETag was sent but mismatched | Confuses missing precondition with failed precondition | Use **412** for false preconditions. |
| Using 409 for every stale ETag | Loses standard HTTP `If-Match`/412 semantics | Use **409** for business conflicts. |
| Allowing `If-Match: *` through a specific-version policy | Fails to stop lost updates | Mandate strong ETag of the read version. |
| Treating weak ETag as a strong match | Violates strong comparison semantics | Issue and check valid strong validators. |
| SELECT checking version then unconditional UPDATE | Race between check and write | Atomic compare-and-swap or real optimistic locking. |
| Some write paths skip incrementing version | ETag ceases to match representation | Enforce uniform versioning across all write paths. |
| Caching 428 responses | Violates RFC 6585, breaks client behavior | Never cache 428; add `no-store`. |
| Mandating `If-Match` on every resource-creating POST | Resource has no ETag yet for client to send | Choose policy per operation; consider `Idempotency-Key`. |
| Auto-retrying after 412 without reconciliation | Business-level overwrites of others' edits still occur | Re-GET and reconcile intentionally. |
| Treating ETag as an access token | Data leaks when URL and validator are known | Authenticate/authorize by resource and tenant. |
| Expecting ETag to stop duplicate payments or events | Resource conditional writes do not cover distributed side effects | Idempotency, transactions/outbox, and business constraints. |

## 17. Pre-Deployment Checklist for 428

### Protocol Contract

- [ ] Define which endpoints/methods require preconditions and which headers are accepted.
- [ ] GET/HEAD return representation-accurate ETags; strong ETags used for `If-Match` where appropriate.
- [ ] Missing mandatory precondition returns **428**, failed precondition returns **412**, business conflict returns **409**.
- [ ] Create-only PUT uses **If-None-Match: \*** when required by policy; never overwrites existing URIs.
- [ ] Never apply 428 blindly to every POST or every GET.
- [ ] 428 responses **must not be stored by caches**; emit `Cache-Control: no-store`.
- [ ] Problem Details use stable `type`/`code`; bodies never leak sensitive details.

### Data and Security

- [ ] Version comparison and write happen atomically in the database or via equivalent optimistic locking.
- [ ] Validators update accurately when representations change; background jobs never bypass them.
- [ ] Never treat weak ETags or `If-Match: *` as a specific version match.
- [ ] Tenant/owner comes from verified identity; all conditional writes enforce clear authorization.
- [ ] Account for read replicas/caches and all write paths so stale validators are never blindly honored.
- [ ] Implement separate idempotency and multi-resource side-effect handling where needed.

### Integration and Testing

- [ ] OpenAPI documents `If-Match`/`If-None-Match` alongside 428, 412, 409, and 200/204/201 appropriately.
- [ ] Spring Security, controllers, exception handlers, and gateways share consistent mappings.
- [ ] Clients know 428 means add precondition, 412 means re-read and reconcile, 409 means resolve business conflict.
- [ ] Tests for missing preconditions and stale ETags verify **DB unchanged**, not just status codes.
- [ ] Race tests run against a real database: two requests on the same version yield at most one winner.
- [ ] Tests cover strong/weak ETags, wildcards, tenant permissions, 428 caching, and GET 304.
- [ ] Retries after timeout produce zero duplicate side effects.
- [ ] Old SDK upgrade plan and 428/412 metrics are ready to monitor rollout.

**Conclusion:** **428 Precondition Required** enforces **the policy that a precondition must be supplied**; **412 Precondition Failed** enforces **that the precondition must hold at execution time**; and only **atomic conditional writes** truly prevent lost updates. Combining strong ETags, `If-Match`/`If-None-Match`, authorization, OpenAPI, proper client handling, and concurrency tests empowers REST APIs to reject stale updates explicitly instead of silently overwriting others' work.
