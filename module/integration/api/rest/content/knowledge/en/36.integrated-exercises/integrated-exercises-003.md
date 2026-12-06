# Building a Spring MVC API with DTOs, Validation, and Problem Details

An API might return valid JSON yet still be difficult to integrate if `POST` creates a resource without returning `201 Created` and `Location`, if invalid JSON is not checked before persisting data, or if `404`/`409` errors have completely different structures. In this **integrated exercise**, we build a small but consistent Java/Spring MVC REST API from **HTTP contract → DTO → validation → business logic → Problem Details → testing**.

The context is the `INTEGRATION_API_REST` module: learning resource-oriented REST design, URIs, HTTP methods/status codes, and data contracts while connecting with pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing using Java/Spring or an equivalent stack. `SPECIAL_NOTE` has no additional requirements. The exercise uses an **orders** resource for learners to implement; data is stored temporarily in memory to emphasize the HTTP contract rather than database setup.

> **Scope:** This is a practice application using Java 17 and Spring Boot 3.x / Spring Framework 6.x. The sample code uses an in-memory repository and **does not yet include authentication/authorization, a database, an idempotency store, or distributed transactions**. Do not expose this sample API to the Internet or use it for real payments. The extension sections at the end specify what must be added before production.

## 1. Objectives and Final Deliverables

Upon completion, you will have:

1. A consistent REST API contract for `/v1/orders` and `/v1/orders/{id}`, including request/response schemas, HTTP statuses, headers, and media types.
2. **Request DTOs** containing only client-allowed inputs and **response DTOs** containing only intentionally exposed data; never returning internal entities directly.
3. Bean Validation with `@Valid`, `@NotBlank`, `@NotEmpty`, `@Positive`, and `@NotNull`, including nested lists.
4. Centralized error handling via `ProblemDetail` / `ResponseEntityExceptionHandler` using `application/problem+json`, status codes `400`, `404`, `409`, and no leaked internal exceptions.
5. `MockMvc` tests covering both success and error cases: `201`/`Location`, `200`/`ETag`, `204` without body, `400` validation, `405` wrong method, `415` unsupported media type, and `406` unacceptable response type.
6. Upgrade exercises for optimistic locking, security, pagination, idempotency, OpenAPI, and observability.

### 1.1. Business Context

An order contains line items (SKU and quantity), a status, and a version. Upon creation, the status is `PENDING`. Users can update the status:

- `PENDING → CONFIRMED`;
- `PENDING → CANCELLED`;
- requesting the current status is a **no-op**;
- `CONFIRMED → CANCELLED` or `CANCELLED → CONFIRMED` is disallowed in this simplified model, returning `409 Conflict`.

These are **example rules**, not universal rules for every store. `version` increments whenever the status actually changes, preparing for the ETag/`If-Match` extension exercise.

```mermaid
flowchart LR
    C[REST Client] --> M[Spring MVC Controller]
    M --> V[DTO + Bean Validation]
    V --> S[OrderService]
    S --> R[(In-memory orders)]
    M --> A[RestControllerAdvice]
    V -. Invalid input .-> A
    S -. Not found / conflict .-> A
    A --> P[HTTP Problem Details]
```

## 2. Designing the HTTP Contract Before Writing Controllers

### 2.1. Endpoint List

| Method + URI | Meaning | Request | Success response |
|---|---|---|---|
| `POST /v1/orders` | Create order | `application/json`: list of line items | `201 Created`, `Location: /v1/orders/{id}`, `ETag`, JSON body |
| `GET /v1/orders/{id}` | View order | No body | `200 OK`, `ETag`, JSON body |
| `PATCH /v1/orders/{id}` | Change status per rules | JSON with `status` | `200 OK`, `ETag` of new version, JSON body |
| `DELETE /v1/orders/{id}` | Delete order from practice store | No body | `204 No Content`, empty body |

There is no `PUT` in this exercise: trying `PUT /v1/orders/{id}` must return `405 Method Not Allowed` if the URI has handlers but PUT is unsupported. The `405` response must include an `Allow` header listing allowed methods per the framework. `HEAD`/`OPTIONS` may be automatically supported by Spring; when asserting `Allow`, do not enforce a specific text order.

### 2.2. Order Creation Example

```http
POST /v1/orders HTTP/1.1
Host: localhost:8080
Content-Type: application/json
Accept: application/json

{
  "items": [
    {"sku": "BOOK-101", "quantity": 2},
    {"sku": "PEN-008", "quantity": 1}
  ]
}
```

Response:

```http
HTTP/1.1 201 Created
Location: /v1/orders/550e8400-e29b-41d4-a716-446655440000
Content-Type: application/json
ETag: "v1"
Cache-Control: no-store

{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "PENDING",
  "items": [
    {"sku": "BOOK-101", "quantity": 2},
    {"sku": "PEN-008", "quantity": 1}
  ],
  "createdAt": "2026-11-18T10:00:00Z",
  "version": 1
}
```

The UUID and timestamp are illustrative; each real creation request produces different values. `Location` is a valid relative URI reference pointing to the newly created resource. `ETag` is a quoted validator; in the core exercise it only serves as a **version reference**, without conditional GET/PATCH until the extension exercise.

### 2.3. Status and Error Rules

| Case | Status | Rationale |
|---|---:|---|
| Valid order creation | `201` | New resource created, with `Location` |
| Valid order read / update | `200` | Returns JSON representation |
| Order deleted successfully | `204` | No response body |
| Malformed JSON request, unrecognized enum | `400` | Request body cannot be read |
| DTO missing `items`, blank SKU, non-positive quantity, missing status | `400` | Bean Validation per exercise policy |
| Path ID is not a UUID | `400` | Path parameter conversion failed |
| Valid order UUID that does not exist | `404` | Resource not found |
| State transition violates rules | `409` | Business state conflict |
| Unsupported method on resource | `405` + `Allow` | Method recognized but invalid for URI |
| Client requests `Accept: application/xml` | `406` | API only produces JSON representation |
| Request uses `Content-Type: text/plain` when POST/PATCH only accept JSON | `415` | Input media type unsupported |

`422 Unprocessable Content` may be used by other APIs for semantic errors, but **this sample standardizes on 400 for Bean Validation** to align with Spring MVC's default mapping. Do not change status codes just to make all errors look the same. `401/403` only take effect when real Security is configured; this exercise does not yet implement an authentication filter.

### 2.4. Problem Details Contract

Errors return the `application/problem+json` media type per RFC 9457, with at least `type`, `title`, `status`, and `detail`; `instance` is optional. Example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Bad Request",
  "status": 400,
  "detail": "Request validation failed",
  "violations": [
    {"field": "items[0].sku", "message": "must not be blank"},
    {"field": "items[0].quantity", "message": "must be greater than 0"}
  ]
}
```

`violations` is a **custom extension defined by this API**, not a required RFC 9457 field. Message wording depends on the Bean Validation provider and locale; tests should not hardcode all default wording. Do not include sensitive input values, rejected values, stack traces, or SQL in error responses.

## 3. Initializing the Java/Spring Project

Requirements: JDK 17+, Spring Boot 3.x (a supported patch release per project policy), Gradle/Maven, `spring-boot-starter-web`, `spring-boot-starter-validation`, and `spring-boot-starter-test`. To focus on code, we use Gradle Kotlin DSL:

```kotlin
// build.gradle.kts - illustrative plugin versions; pin an approved patch
// version and keep aligned with your project's BOM.
plugins {
    java
    id("org.springframework.boot") version "3.4.0"
    id("io.spring.dependency-management") version "1.1.6"
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

These versions are **syntax illustrations**, not current production security recommendations; in a real project, use Spring Boot/Gradle and Java versions supported by your organization, lock/scan dependencies, and read the corresponding release notes. This snippet uses Spring MVC/Servlet, not WebFlux.

Suggested structure:

```text
src/main/java/com/example/orders/
  OrdersApplication.java
  api/
    OrderDtos.java
    OrderService.java
    OrderController.java
    OrderErrors.java
src/main/resources/
  application.yaml
src/test/java/com/example/orders/
  OrderHttpIntegrationTest.java
```

In this example, **all components under `api` share the package** `com.example.orders.api` to keep sample code concise. In production, domain/repository/service/api are typically separated by responsibility.

### 3.1. Spring Boot Entrypoint

```java
// src/main/java/com/example/orders/OrdersApplication.java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

### 3.2. Minimal Configuration

```yaml
# src/main/resources/application.yaml
spring:
  application:
    name: orders-exercise
  mvc:
    problemdetails:
      enabled: true

server:
  port: 8080
```

`spring.mvc.problemdetails.enabled` enables Spring Boot Problem Details support for MVC/framework errors depending on the version. `@RestControllerAdvice` in section 6 still actively standardizes business and validation errors. Production configuration sources should be externalized; do not use this example to expose debug actuator endpoints or allow unauthenticated system access.

## 4. DTOs: Separating Inputs and Outputs from the Storage Model

Do not reuse one `OrderEntity` for both request and response: clients should not be allowed to supply ID, `createdAt`, initial status, or version. This exercise uses Java records as data-immutable DTOs.

```java
// src/main/java/com/example/orders/api/OrderDtos.java
package com.example.orders.api;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public final class OrderDtos {
    private OrderDtos() {}

    public enum OrderStatus {
        PENDING, CONFIRMED, CANCELLED
    }

    public record OrderItemRequest(
            @NotBlank String sku,
            @Positive int quantity) {}

    public record CreateOrderRequest(
            @NotEmpty List<@NotNull @Valid OrderItemRequest> items) {}

    public record UpdateOrderStatusRequest(
            @NotNull OrderStatus status) {}

    public record OrderItemResponse(String sku, int quantity) {}

    public record OrderResponse(
            UUID id,
            OrderStatus status,
            List<OrderItemResponse> items,
            Instant createdAt,
            long version) {}
}
```

**Explanation of each annotation:**

- `@NotBlank` rejects `null`, empty strings, or whitespace-only strings for `sku`.
- `@Positive` requires quantity greater than 0. Because `quantity` is a primitive `int`, an omitted field may be assigned `0` by Jackson and then rejected by validation; if you need to distinguish "omitted" from "sent 0", use `Integer` with `@NotNull @Positive`.
- `@NotEmpty` requires `items` to be non-null and non-empty; `List<@NotNull @Valid OrderItemRequest>` rejects null elements and validates constraints on each nested element.
- `@NotNull` requires `status` in PATCH requests; unrecognized enum values usually cause a JSON deserialization error prior to Bean Validation.
- `OrderResponse` contains no secrets or internal entities, exposing only what the contract specifies.

Note: `@NotNull` on the list element is necessary so that `items: [null]` is rejected with 400 rather than causing an error when mapped in the service. To bound payload size, add `@Size(max = ...)` on lists/strings, HTTP request body limits, and quotas; **DTO validation does not replace authentication, authorization, or rate limiting**.

## 5. Service: Enforcing Business Rules Without HTTP Coupling

`OrderService` does not return `ResponseEntity`, read `HttpServletRequest`, or directly choose 400/404/409 codes. It works with DTOs/domain types and throws **business-meaningful exceptions**; the MVC layer maps exceptions to HTTP responses.

To keep the exercise runnable without a database, `ConcurrentHashMap` stores an immutable `StoredOrder`. `ConcurrentHashMap.compute` performs updates on a key atomically within one instance; it does **not** replace DB transactions or distributed locks when scaling across multiple replicas.

```java
// src/main/java/com/example/orders/api/OrderService.java
package com.example.orders.api;

import com.example.orders.api.OrderDtos.*;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final ConcurrentHashMap<UUID, StoredOrder> store =
            new ConcurrentHashMap<>();

    public OrderResponse create(CreateOrderRequest request) {
        UUID id = UUID.randomUUID();
        List<OrderItemResponse> items = request.items().stream()
                .map(item -> new OrderItemResponse(
                        item.sku(), item.quantity()))
                .toList();

        StoredOrder saved = new StoredOrder(
                id, OrderStatus.PENDING, List.copyOf(items),
                Instant.now(), 1L);
        store.put(id, saved);
        return toResponse(saved);
    }

    public OrderResponse get(UUID id) {
        StoredOrder saved = store.get(id);
        if (saved == null) {
            throw new OrderNotFoundException();
        }
        return toResponse(saved);
    }

    public OrderResponse changeStatus(
            UUID id, UpdateOrderStatusRequest request) {
        StoredOrder updated = store.compute(id, (key, current) -> {
            if (current == null) {
                throw new OrderNotFoundException();
            }
            OrderStatus next = request.status();

            // Same status: do not create a new version.
            if (current.status() == next) {
                return current;
            }
            // Only allow PENDING -> CONFIRMED/CANCELLED.
            if (current.status() != OrderStatus.PENDING ||
                    next == OrderStatus.PENDING) {
                throw new OrderConflictException();
            }
            return new StoredOrder(
                    current.id(), next, current.items(),
                    current.createdAt(), current.version() + 1);
        });
        return toResponse(updated);
    }

    public void delete(UUID id) {
        if (store.remove(id) == null) {
            throw new OrderNotFoundException();
        }
    }

    private static OrderResponse toResponse(StoredOrder saved) {
        return new OrderResponse(
                saved.id(), saved.status(), saved.items(),
                saved.createdAt(), saved.version());
    }

    private record StoredOrder(
            UUID id,
            OrderStatus status,
            List<OrderItemResponse> items,
            Instant createdAt,
            long version) {}
}

// Package-private exceptions in the same Java file.
final class OrderNotFoundException extends RuntimeException {
    OrderNotFoundException() {
        super("Order not found");
    }
}

final class OrderConflictException extends RuntimeException {
    OrderConflictException() {
        super("The order cannot change to the requested status");
    }
}
```

**Structure explanation:**

- `StoredOrder` is the internal storage model, never serialized directly to JSON.
- `OrderResponse` is constructed on read/return; when adding a database later, `StoredOrder` can be replaced with an entity and mapper without changing the API contract.
- `compute` prevents two threads in **one instance** from concurrently overwriting the same order's status; with a real database, use transactions, optimistic locking, or atomic updates.
- `delete` succeeds on the first call; the second call returns 404 per this exercise's contract. `DELETE` remains **idempotent with respect to intended effect**, without requiring every call to return the same status.
- This model has no order count limit or TTL; it is for local/test runs only. A multi-replica service with separate in-memory maps will not see orders created on other replicas.

**Additions required before deployment:** stricter validation (limits on item count, SKU, payload), verifying product SKU existence, pricing/inventory, transactions, and tenant/owner authorization. There is no `Idempotency-Key` yet: retrying `POST` after a timeout can create two orders because `UUID.randomUUID()` runs again; this is covered as a separate extension exercise at the end.

## 6. Controller: Method, URI, Status, Location, ETag, and JSON

The controller connects the HTTP contract to the service:

```java
// src/main/java/com/example/orders/api/OrderController.java
package com.example.orders.api;

import com.example.orders.api.OrderDtos.*;
import jakarta.validation.Valid;
import java.net.URI;
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/orders")
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    private static String etag(OrderResponse response) {
        return "\"v" + response.version() + "\"";
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderResponse created = orders.create(request);
        URI location = URI.create("/v1/orders/" + created.id());
        return ResponseEntity.created(location)
                .eTag(etag(created))
                .cacheControl(CacheControl.noStore())
                .body(created);
    }

    @GetMapping(value = "/{id}",
                produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderResponse> get(@PathVariable UUID id) {
        OrderResponse result = orders.get(id);
        return ResponseEntity.ok()
                .eTag(etag(result))
                .cacheControl(CacheControl.noStore())
                .body(result);
    }

    @PatchMapping(
        value = "/{id}",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderResponse> patch(
            @PathVariable UUID id,
            @Valid @RequestBody UpdateOrderStatusRequest request) {
        OrderResponse changed = orders.changeStatus(id, request);
        return ResponseEntity.ok()
                .eTag(etag(changed))
                .cacheControl(CacheControl.noStore())
                .body(changed);
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> delete(@PathVariable UUID id) {
        orders.delete(id);
        return ResponseEntity.noContent().build();
    }
}
```

### 6.1. Why These Annotations?

| Annotation/API | Effect | Common mistake |
|---|---|---|
| `@RestController` | Returns JSON response body instead of a view template | Using `@Controller` without `@ResponseBody` |
| `@RequestMapping("/v1/orders")` | Sets resource-oriented base URI | Putting verbs like `create`/`delete` in the path |
| `@PostMapping(consumes, produces)` | Declares request/response media types | Confusing `Accept` with `Content-Type` |
| `@Valid @RequestBody` | Deserializes JSON then checks bean constraints | Forgetting `@Valid`, letting invalid input reach the service |
| `@PathVariable UUID` | Converts path param to UUID | Not handling invalid UUIDs as client errors |
| `ResponseEntity.created(location)` | Produces `201` + `Location` | Returning `200` or forgetting resource URI |
| `ResponseEntity.noContent()` | `204` without body | Returning `204` with `{}` or `null` |
| `.eTag(...)` | Emits syntactically valid validator header | Forgetting quotes or confusing ETag with access control |

Two details worth understanding deeply:

1. **Validation at the HTTP boundary:** `@Valid` checks whether request data meets syntactic/shape constraints. The service must still validate business transitions, data integrity, concurrency, and owner permissions. Do not treat every error as a validation error.
2. **ETag in this example does not enforce concurrency:** The controller returns `ETag: "v1"`, `"v2"`, yet **does not read `If-Match`** or return `412`. Therefore, the API cannot yet claim to prevent lost updates. The extension exercise adds atomic `If-Match` checking in the service/database and race tests.

### 6.2. PATCH Here Is Not Standard JSON Patch

`PATCH` in this exercise accepts JSON like:

```http
PATCH /v1/orders/550e8400-e29b-41d4-a716-446655440000 HTTP/1.1
Content-Type: application/json
Accept: application/json

{"status":"CONFIRMED"}
```

This is a **custom status-update contract** using `application/json`. It is not automatically JSON Patch (`application/json-patch+json`) or JSON Merge Patch (`application/merge-patch+json`). If you want to implement those standards, you must change the media type, schema, semantics, and tests—not merely rename an annotation.

## 7. Problem Details and Centralized Error Handling

In Spring MVC, errors can occur at multiple stages: method/URI mapping, content negotiation, JSON deserialization, Bean Validation, and business service logic. Do not use `catch (Exception e)` in individual controllers and return `200 {"success":false}`. Use `@RestControllerAdvice` to standardize the error contract.

`ProblemDetail` is Spring's built-in type for RFC 9457. `ResponseEntityExceptionHandler` handles many Spring MVC exceptions; we override two key methods to keep validation messages safe.

```java
// src/main/java/com/example/orders/api/OrderErrors.java
package com.example.orders.api;

import java.net.URI;
import java.util.List;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

// Prioritize this advice ahead of default error advice when Boot enables Problem Details.
@Order(Ordered.HIGHEST_PRECEDENCE)
@RestControllerAdvice
public class OrderErrors extends ResponseEntityExceptionHandler {
    private static final MediaType PROBLEM_JSON =
            MediaType.parseMediaType("application/problem+json");

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ProblemDetail> notFound() {
        return domainError(
                HttpStatus.NOT_FOUND,
                "order-not-found", "Order not found");
    }

    @ExceptionHandler(OrderConflictException.class)
    public ResponseEntity<ProblemDetail> conflict() {
        return domainError(
                HttpStatus.CONFLICT,
                "order-state-conflict",
                "The order cannot change to the requested status");
    }

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException ex,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {
        ProblemDetail problem = problem(
                HttpStatus.BAD_REQUEST,
                "validation-error", "Request validation failed");

        List<Map<String, String>> violations =
                ex.getBindingResult().getFieldErrors().stream()
                    .map(error -> Map.of(
                            "field", error.getField(),
                            "message", error.getDefaultMessage() == null
                                    ? "Invalid value"
                                    : error.getDefaultMessage()))
                    .toList();
        problem.setProperty("violations", violations);

        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                .contentType(PROBLEM_JSON)
                .cacheControl(CacheControl.noStore())
                .body(problem);
    }

    @Override
    protected ResponseEntity<Object> handleHttpMessageNotReadable(
            HttpMessageNotReadableException ex,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {
        ProblemDetail problem = problem(
                HttpStatus.BAD_REQUEST,
                "malformed-json", "Malformed JSON request body");
        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                .contentType(PROBLEM_JSON)
                .cacheControl(CacheControl.noStore())
                .body(problem);
    }

    private static ResponseEntity<ProblemDetail> domainError(
            HttpStatus status, String code, String detail) {
        return ResponseEntity.status(status)
                .contentType(PROBLEM_JSON)
                .cacheControl(CacheControl.noStore())
                .body(problem(status, code, detail));
    }

    private static ProblemDetail problem(
            HttpStatus status, String code, String detail) {
        ProblemDetail result =
                ProblemDetail.forStatusAndDetail(status, detail);
        result.setTitle(status.getReasonPhrase());
        result.setType(URI.create(
                "https://api.example.com/problems/" + code));
        return result;
    }
}
```

**Why not return raw exception details directly?**

- `HttpMessageNotReadableException` can contain unvalidated input snippets and parser internals; return only a short, stable message.
- `FieldError.getRejectedValue()` may contain emails/tokens/PII; return only the field name and a controlled message without echoing the value.
- `type` uses a URI describing the error type so clients can look up documentation; `api.example.com` is an **illustrative placeholder**—in real systems, host an actual documentation page or use `about:blank`.
- `status` in ProblemDetail must match the HTTP status. `detail` should be helpful to users without leaking stack traces, secrets, or internal hostnames.
- Other MVC exceptions (`405`/`406`/`415`/UUID conversion) are handled by Spring/the framework and may differ in structure/headers across versions; test to observe actual responses. To enforce `application/problem+json` schema on all errors, customize the corresponding handlers and verify filters/proxies.

**Content negotiation note:** For `406 Not Acceptable`, the client requested an unsupported media type. Do not assume in tests that *every* 406 response must contain an `application/problem+json` body; depending on Spring MVC and `Accept`, the body may be empty or differ. What matters is the correct status and that the server does not silently return the wrong representation.

## 8. Running the Application and Testing HTTP with curl

After creating the files in sections 3–7, run via the Gradle Wrapper in the **learner's project**:

```bash
# Linux/macOS:
./gradlew bootRun

# Windows PowerShell:
.\gradlew.bat bootRun
```

These commands are **practice instructions**, not commands executed while authoring this guide. Change the port if `SERVER_PORT` is not `8080`.

### 8.1. Creating and Reading an Order

```bash
curl -i -X POST 'http://localhost:8080/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"items":[{"sku":"BOOK-101","quantity":2}]}'
```

Observe `HTTP/1.1 201`, `Location`, `ETag: "v1"`, and the body containing `id` and `status=PENDING`. Copy the generated UUID and substitute it into the commands below:

```bash
curl -i 'http://localhost:8080/v1/orders/<uuid-from-location>' \
  -H 'Accept: application/json'

curl -i -X PATCH \
  'http://localhost:8080/v1/orders/<uuid-from-location>' \
  -H 'Content-Type: application/json' \
  --data '{"status":"CONFIRMED"}'

curl -i -X PATCH \
  'http://localhost:8080/v1/orders/<uuid-from-location>' \
  -H 'Content-Type: application/json' \
  --data '{"status":"CANCELLED"}'

curl -i -X DELETE \
  'http://localhost:8080/v1/orders/<uuid-from-location>'
```

Expected results: GET `200`, first PATCH `200` with version 2, PATCH from CONFIRMED to CANCELLED `409` Problem Details, DELETE `204` empty body. Calling GET on the deleted UUID returns `404`. If you copy `<uuid-from-location>` literally instead of a real UUID, the server returns `400` because it cannot parse the path.

### 8.2. Sending Invalid Requests

```bash
# Blank SKU, quantity = 0 -> 400 validation-error
curl -i -X POST 'http://localhost:8080/v1/orders' \
  -H 'Content-Type: application/json' \
  --data '{"items":[{"sku":" ","quantity":0}]}'

# Empty list -> 400
curl -i -X POST 'http://localhost:8080/v1/orders' \
  -H 'Content-Type: application/json' \
  --data '{"items":[]}'

# Malformed JSON -> 400 malformed-json
curl -i -X POST 'http://localhost:8080/v1/orders' \
  -H 'Content-Type: application/json' \
  --data '{"items":['

# Unsupported Content-Type -> 415
curl -i -X POST 'http://localhost:8080/v1/orders' \
  -H 'Content-Type: text/plain' \
  --data 'BOOK-101'

# Unacceptable Accept -> 406
curl -i 'http://localhost:8080/v1/orders/550e8400-e29b-41d4-a716-446655440000' \
  -H 'Accept: application/xml'

# Unsupported method -> 405 + Allow
curl -i -X PUT \
  'http://localhost:8080/v1/orders/550e8400-e29b-41d4-a716-446655440000' \
  -H 'Content-Type: application/json' \
  --data '{}'
```

When running on Windows PowerShell, quoting/line continuation for `curl.exe` or PowerShell must be adapted; the snippets above use Bash syntax. Do not use `-k/--insecure` to bypass TLS errors when switching to HTTPS. `curl` lets you inspect HTTP headers, but it does not simulate browser CORS or verify Security by itself.

### 8.3. Quick Troubleshooting Table

| Symptom | Where to check |
|---|---|
| 404 for `POST /v1/orders` | Package scan, `@RestController`, `@RequestMapping`, port/context path |
| 500 when sending invalid body | Are `spring-boot-starter-validation`, `@Valid`, and `OrderErrors` configured properly? |
| Blank SKU still created | Missing Bean Validation or missing `@Valid` on controller/nested list |
| 415 when sending JSON | `Content-Type` header, `consumes`, what the HTTP client actually sent |
| 406 on GET | `Accept` header does not allow JSON |
| 409 does not appear | Service missing state transition check, or test failed to set up prior state |
| 204 but body is `null` | Controller returning an object instead of `ResponseEntity.noContent().build()` |
| 201 but missing Location | Not using `ResponseEntity.created(...)` or a gateway stripped the header |
| Problem JSON leaks exception/stack trace | Exception handler putting `ex.getMessage()`/stack into response |

## 9. Testing with Spring Boot Test and MockMvc

Testing an HTTP contract requires more than calling `OrderService.create()` and asserting fields. Use `@SpringBootTest` and `@AutoConfigureMockMvc` to load MVC controllers, HTTP message converters, Bean Validation, and exception advice in the practice application. `MockMvc` does not open a real socket; when adding a gateway, TLS, CORS, or JWT, add separate **HTTP integration tests**.

### 9.1. End-to-End Test in a Single Method

```java
// src/test/java/com/example/orders/OrderHttpIntegrationTest.java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class OrderHttpIntegrationTest {
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper objectMapper;

    @Test
    void orderLifecycleRespectsHttpContract() throws Exception {
        MvcResult created = mvc.perform(post("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {"items":[{"sku":"BOOK-101","quantity":2}]}
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON))
            .andExpect(header().exists(HttpHeaders.LOCATION))
            .andExpect(header().string(HttpHeaders.ETAG, "\"v1\""))
            .andExpect(jsonPath("$.status").value("PENDING"))
            .andExpect(jsonPath("$.version").value(1))
            .andReturn();

        JsonNode payload = objectMapper.readTree(
                created.getResponse().getContentAsString());
        String id = payload.get("id").asText();
        assertDoesNotThrow(() -> UUID.fromString(id));
        String location = created.getResponse()
                .getHeader(HttpHeaders.LOCATION);
        assertEquals("/v1/orders/" + id, location);

        mvc.perform(get(location)
                .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(header().string(HttpHeaders.ETAG, "\"v1\""))
            .andExpect(jsonPath("$.items[0].sku").value("BOOK-101"));

        mvc.perform(patch(location)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"status\":\"CONFIRMED\"}"))
            .andExpect(status().isOk())
            .andExpect(header().string(HttpHeaders.ETAG, "\"v2\""))
            .andExpect(jsonPath("$.status").value("CONFIRMED"))
            .andExpect(jsonPath("$.version").value(2));

        mvc.perform(patch(location)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"status\":\"CANCELLED\"}"))
            .andExpect(status().isConflict())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.parseMediaType("application/problem+json")))
            .andExpect(jsonPath("$.status").value(409));

        mvc.perform(delete(location))
            .andExpect(status().isNoContent())
            .andExpect(content().string(""));

        mvc.perform(get(location))
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.status").value(404));
    }
}
```

Benefit: the test exercises **behavior** across Controller → Validation → Service → Advice without relying on hardcoded order IDs. Each test creates its own data with a fresh UUID, avoiding test-order dependencies. This code does not start a real database or gateway; it must not be treated as a test of transactions, JWT, or multi-replica execution.

### 9.2. Testing Validation and Malformed JSON

Add these methods to the same `OrderHttpIntegrationTest` class:

```java
@Test
void invalidNestedFieldsReturn400ProblemDetails() throws Exception {
    mvc.perform(post("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"items":[{"sku":" ","quantity":0}]}
                """))
        .andExpect(status().isBadRequest())
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.parseMediaType("application/problem+json")))
        .andExpect(jsonPath("$.status").value(400))
        .andExpect(jsonPath("$.violations").isArray());
}

@Test
void emptyItemsAreRejected() throws Exception {
    mvc.perform(post("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"items\":[]}"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.status").value(400));
}

@Test
void missingStatusIsRejected() throws Exception {
    mvc.perform(patch("/v1/orders/" + UUID.randomUUID())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{}"))
        .andExpect(status().isBadRequest());
}

@Test
void invalidEnumReturns400() throws Exception {
    mvc.perform(patch("/v1/orders/" + UUID.randomUUID())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"status\":\"SHIPPED\"}"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.type").value(
                "https://api.example.com/problems/malformed-json"));
}

@Test
void malformedJsonReturns400WithoutEchoingInput() throws Exception {
    mvc.perform(post("/v1/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"items\":["))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.detail").value(
                "Malformed JSON request body"));
}
```

**Observation:** `violations` messages can vary by locale/provider; tests should assert structure and status unless you own the message catalog. `@Valid` on the Controller + `@NotEmpty` on the request + `@Valid` on the list elements work together. All invalid inputs must be rejected **before** `OrderService.create` records an order.

### 9.3. Testing Method, Media Type, and Path ID

```java
@Test
void wrongMediaTypeReturns415() throws Exception {
    mvc.perform(post("/v1/orders")
            .contentType(MediaType.TEXT_PLAIN)
            .content("BOOK-101"))
        .andExpect(status().isUnsupportedMediaType());
}

@Test
void unacceptableResponseTypeReturns406() throws Exception {
    mvc.perform(get("/v1/orders/" + UUID.randomUUID())
            .accept(MediaType.APPLICATION_XML))
        .andExpect(status().isNotAcceptable());
}

@Test
void unsupportedMethodReturns405WithAllow() throws Exception {
    mvc.perform(put("/v1/orders/" + UUID.randomUUID())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{}"))
        .andExpect(status().isMethodNotAllowed())
        .andExpect(header().exists(HttpHeaders.ALLOW));
}

@Test
void invalidUuidReturns400() throws Exception {
    mvc.perform(get("/v1/orders/not-a-uuid"))
        .andExpect(status().isBadRequest());
}

@Test
void missingOrderReturns404ProblemDetails() throws Exception {
    mvc.perform(get("/v1/orders/" + UUID.randomUUID()))
        .andExpect(status().isNotFound())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.parseMediaType("application/problem+json")))
        .andExpect(jsonPath("$.type").value(
            "https://api.example.com/problems/order-not-found"));
}
```

For 405, Spring MVC may include HEAD/OPTIONS; tests should verify `Allow` matches the contract without enforcing fixed string ordering. For 406, the client requested XML while the API only returns JSON; do not always require a Problem JSON body in a 406 response. For 400 on an invalid path UUID, Spring uses its framework exception resolver; if an error body is mandatory in your system, add tests for the corresponding advice/framework mappings.

### 9.4. Running Tests and Reading Results

```bash
# Linux/macOS in the project:
./gradlew test

# Windows:
.\gradlew.bat test
```

If a test fails, classify before fixing:

| Test failure | Hypothesis to verify |
|---|---|
| 201/Location fails | Controller used `ok` instead of `created`, or POST mapping is wrong |
| Validation 400 fails | Missing starter validation, `@Valid`, cascaded `@Valid`, or DTO annotation |
| 409 fails | Business transition not checked or test state set up incorrectly |
| 404 fails | Service didn't throw the intended exception, or advice missing handler |
| 406/415 fails | `produces`/`consumes`, request headers, or filter order |
| Error media type fails | Advice didn't set `application/problem+json`, or another framework error handler ran |
| 204 body fails | Controller returned `null` or an object despite 204 status |
| Order-dependent tests | Hardcoded IDs or unisolated shared in-memory state |

Do not change the OpenAPI contract to match an implementation bug if the original contract was right. If a new behavior is officially decided, review compatibility and update documentation and tests together.

## 10. Describing the API with OpenAPI 3.1

OpenAPI is a **contract**, not a mechanism for Spring to automatically enforce all business rules. You can author `api/openapi.yaml` in your learning project (not a file generated by this article) to reflect the implemented behavior. The following presents the skeleton for the main endpoints and reusable schemas; for production use, add complete descriptions/examples/headers/error responses.

```yaml
openapi: 3.1.0
info:
  title: Orders Exercise API
  version: 1.0.0
  description: Demo API without authentication; local learning only.
servers:
  - url: http://localhost:8080
tags:
  - name: Orders
    description: Create, read, update and delete orders.
paths:
  /v1/orders:
    post:
      tags: [Orders]
      operationId: createOrder
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Created order
          headers:
            Location:
              required: true
              description: URI of the created order.
              schema: {type: string}
            ETag:
              description: Current representation validator.
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '400':
          $ref: '#/components/responses/Problem400'
        '415':
          description: Unsupported request media type
  /v1/orders/{id}:
    parameters:
      - name: id
        in: path
        required: true
        schema: {type: string, format: uuid}
    get:
      tags: [Orders]
      operationId: getOrder
      summary: Get an order
      responses:
        '200':
          description: Current order
          headers:
            ETag:
              description: Current representation validator.
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '400':
          $ref: '#/components/responses/Problem400'
        '404':
          $ref: '#/components/responses/Problem404'
        '406':
          description: Requested representation cannot be produced
    patch:
      tags: [Orders]
      operationId: changeOrderStatus
      summary: Change order status
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UpdateOrderStatusRequest'
      responses:
        '200':
          description: Updated order, or unchanged status
          headers:
            ETag:
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '400':
          $ref: '#/components/responses/Problem400'
        '404':
          $ref: '#/components/responses/Problem404'
        '409':
          $ref: '#/components/responses/Problem409'
        '415':
          description: Unsupported request media type
    delete:
      tags: [Orders]
      operationId: deleteOrder
      summary: Delete an order
      responses:
        '204':
          description: Order deleted (no body)
        '400':
          $ref: '#/components/responses/Problem400'
        '404':
          $ref: '#/components/responses/Problem404'
components:
  schemas:
    OrderItemRequest:
      type: object
      required: [sku, quantity]
      properties:
        sku: {type: string, minLength: 1}
        quantity: {type: integer, minimum: 1}
    CreateOrderRequest:
      type: object
      required: [items]
      properties:
        items:
          type: array
          minItems: 1
          items:
            $ref: '#/components/schemas/OrderItemRequest'
    UpdateOrderStatusRequest:
      type: object
      required: [status]
      properties:
        status:
          type: string
          enum: [PENDING, CONFIRMED, CANCELLED]
    OrderResponse:
      type: object
      required: [id, status, items, createdAt, version]
      properties:
        id: {type: string, format: uuid}
        status:
          type: string
          enum: [PENDING, CONFIRMED, CANCELLED]
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderItemRequest'
        createdAt: {type: string, format: date-time}
        version: {type: integer, minimum: 1}
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        instance: {type: string, format: uri-reference}
        violations:
          type: array
          items:
            type: object
            properties:
              field: {type: string}
              message: {type: string}
  responses:
    Problem400:
      description: Malformed or invalid request
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Problem404:
      description: Order not found
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Problem409:
      description: Order state conflict
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
```

The OpenAPI spec above intentionally omits `securitySchemes` because **the core exercise has no authentication**; it is unsafe to expose on a public network. When enabling Spring Security in the extension, you must add an OAuth2 Bearer scheme, `401/403` responses, scope/ownership descriptions, and corresponding tests. Never do "security by documentation": adding `security: [...]` in YAML does not make the server actually authenticate requests.

### 10.1. Comparing the Contract Against Code, Not Just Linting YAML

Comparison:

| OpenAPI | Spring code | How to detect drift |
|---|---|---|
| `POST` requires at least 1 item in `items` | `@NotEmpty List<@Valid ...>` | MockMvc `items: []` → 400 |
| SKU non-empty, positive quantity | `@NotBlank`, `@Positive` | Nested validation test |
| `PATCH` status enum only | `UpdateOrderStatusRequest` | Send `SHIPPED` → 400 |
| `201` and `Location` | `ResponseEntity.created` | Test 201/Location |
| `204` without body | `noContent().build()` | Test empty body |
| `404` when order missing | `OrderNotFoundException` → advice | GET random UUID → 404 |
| `409` on invalid state transition | `OrderConflictException` → advice | PENDING → CONFIRMED → CANCELLED |
| Error has proper media type | `ProblemDetail` + `@RestControllerAdvice` | Assert `application/problem+json` |

**One point needing extra review:** `@NotBlank` considers whitespace-only strings invalid; OpenAPI `minLength: 1` does not fully capture that. If the contract must specify this precisely, add a pattern or schema description compatible with how Java handles Unicode/whitespace, and test both. Similarly, Spring Boot/Jackson may ignore **unknown JSON properties** by default; if unknown fields should be rejected, configure the deserialization policy and update OpenAPI `additionalProperties` accordingly. Linting OpenAPI alone does not prove the runtime enforces that rule.

### 10.2. Static Linting and Provider Conformance Are Two Separate Loops

In a learner's project, you can use an OpenAPI parser/validator and Spectral with an internal ruleset to catch missing `operationId`, `summary`, or schema/status/header issues. Then run the `MockMvc`/HTTP tests in section 9 to confirm the server actually behaves as documented. If a baseline of a published API version exists, run compatibility diffs and consumer tests before changing data types or business semantics.

Do not run OpenAPI checks in CI and treat them as proof that `OrderService` enforces tenant authorization or idempotency: those properties must be tested in the implementation and transaction/database layer.

## 11. Mini-Project Limitations and Upgrade Paths

### 11.1. No Authentication or Authorization

The sample app **has no Spring Security dependency**; anyone reaching `localhost:8080` can manipulate any order. To move closer to production:

1. Add `spring-boot-starter-security` and `spring-boot-starter-oauth2-resource-server` to the build.
2. Configure the resource server to verify signatures, issuer, audience, expiry, and JWKS against a trusted identity provider.
3. Define a `SecurityFilterChain`: GET requires `orders:read` scope; POST/PATCH/DELETE require `orders:write`.
4. **Check owner/tenant on every order in the service/repository**; broad scopes alone do not prevent BOLA (reading another user's order).
5. Test `401 + WWW-Authenticate` for missing/invalid tokens, `403` for missing scopes, and `404/403` per policy for cross-tenant orders.

Indicative configuration fragment:

```java
http.authorizeHttpRequests(auth -> auth
        .requestMatchers(HttpMethod.GET, "/v1/orders/**")
            .hasAuthority("SCOPE_orders:read")
        .requestMatchers(HttpMethod.POST, "/v1/orders")
            .hasAuthority("SCOPE_orders:write")
        .requestMatchers(HttpMethod.PATCH, "/v1/orders/**")
            .hasAuthority("SCOPE_orders:write")
        .requestMatchers(HttpMethod.DELETE, "/v1/orders/**")
            .hasAuthority("SCOPE_orders:write")
        .anyRequest().authenticated())
    .oauth2ResourceServer(oauth2 -> oauth2.jwt(
            Customizer.withDefaults()));
```

This is a **fragment**, not a complete configuration to drop into the core project without adding dependencies/issuer/`JwtDecoder`, handling CSRF for cookie workflows, and checking tenant boundaries. Using `jwt()` in `spring-security-test` tests scope enforcement at the web layer, but does not verify real JWT signatures/JWKS; separate integration tests with real tokens and test keys are required.

### 11.2. ETag Needs `If-Match` to Prevent Lost Updates

Currently `ETag` is returned but not checked during PATCH. For safe concurrent updates by multiple clients:

1. Client GETs the order and receives `ETag: "v1"`.
2. Client PATCHes with `If-Match: "v1"`.
3. Server checks the **strong ETag** and version atomically within the update operation; if matched, increments version and returns the new ETag; if stale, returns `412 Precondition Failed` without modifying data.
4. If the API mandates `If-Match` and the client omits it, return `428 Precondition Required`.
5. Test two PATCHes with the same ETag: only one succeeds, the other gets 412; checking `If-Match` only before starting a DB transaction is not sufficient.

In HTTP, `If-Match` supports a list of entity tags and `*`; do not rely solely on naive string comparison if aiming for full standard compliance. `GET If-None-Match`/`304 Not Modified` is a separate caching extension and does not happen automatically just because the controller returns an ETag. For sensitive orders, `Cache-Control: no-store` remains appropriate even when ETag is used for concurrency.

### 11.3. POST and Idempotency

An order-creation request may time out on the client after the service has already saved it. Retrying `POST` as currently implemented will invoke `UUID.randomUUID()` and create another order. To add an `Idempotency-Key` contract:

- Define required/optional header policy, format/length, and TTL in OpenAPI.
- Scope the key by caller/tenant and request fingerprint; reusing a key with a different payload must receive a conflict per contract.
- Persist **key + result + operation state** atomically with the side effect (transaction/unique constraint) so two concurrent requests never create duplicates.
- Retrying with the same key and payload receives the stored result or a status-query path per contract; do not use trace ID/`X-Correlation-ID` as an idempotency key.
- For payment/charges, a timeout does not prove the downstream did not commit; reconciliation is required.

An in-memory `ConcurrentHashMap` per instance is **not enough** to guarantee cluster-wide idempotency; a shared datastore/transaction and a policy for in-flight requests are required.

### 11.4. Pagination, Database, and Data Stability

When adding `GET /v1/orders?limit=20&cursor=...`, define a deterministic sort order, tie-breaker, maximum limit, and tenant filter. The cursor must be opaque, validated, and scoped—not raw SQL or an offset clients can freely manipulate. With a database, use repositories and transactions, and verify concurrency and schema migrations. Never expose JPA entities directly as REST responses; lazy loading, sensitive fields, and circular relationships can make responses unstable.

### 11.5. Observability and Resilience

When the API calls real inventory/payment services:

- Use end-to-end timeout budgets, connect/read timeouts, bounded retries, and circuit breakers/bulkheads based on measurements; do not blindly retry non-idempotent mutations.
- Propagate `X-Correlation-ID` for support log lookup and W3C `traceparent` for distributed tracing; these IDs are **not credentials**.
- Avoid logging raw request bodies/JWTs/PII; use route templates/status/method in metrics, never UUIDs/order IDs as metric labels.
- Return `502`/`503`/`504` according to role when dependencies fail, with Problem Details hiding internal hostnames/tokens. `408` is not a catch-all code for backend timeouts.
- Do not publicly cache orders containing personal data; configure `Cache-Control`/`Vary` and CORS only for genuinely permitted origins.

## 12. Tiered Upgrade Exercises

For deliberate practice, each exercise below specifies **inputs to handle**, **expected results**, and **verification points**. Complete them in order; advanced exercises can use a test database or mock dependencies without using production credentials or data.

### Exercise 1 — Complete DTOs and Validation (Basic)

**Requirement:** Add limits of at most 30 line items per order, at most 64 characters for SKU, no null elements, and quantity bounded to 1–100. Ensure no order is created when input violates constraints.

| Input | Expected |
|---|---|
| `{"items":[]}` | `400` with violations for `items` |
| `{"items":null}` | `400` |
| `{"items":[null]}` | `400`, no 500 |
| `{"items":[{"sku":" ","quantity":2}]}` | `400` |
| `{"items":[{"sku":"BOOK-101","quantity":0}]}` | `400` |
| `{"items":[{"sku":"BOOK-101","quantity":101}]}` | `400` |
| 31 valid line items | `400` |
| One valid line item | `201` |

*Hint:* Add `@Size(max=30)` on the list, `@Size(max=64)` on SKU, and `@Max(100)` on quantity. Catch errors at the request DTO rather than letting `OrderService` throw `NullPointerException`. To distinguish null from missing quantity, use `Integer` and `@NotNull`.

### Exercise 2 — Return Safe Data Only (Basic)

Add an internal field `internalCost` or `paymentReference` to `StoredOrder` without adding it to `OrderResponse`. Write create/get order tests confirming the JSON excludes internal fields. Try sending `{"id":"fake-id","status":"CONFIRMED"}` in the POST body and discuss the unknown-fields policy: ignore or return 400? If choosing rejection, configure Jackson accordingly and document it in OpenAPI; do not assume Java records reject them automatically.

*Passing criteria:* clients cannot set ID/status/createdAt/price, responses do not leak entity fields, and request/response DTOs are independent.

### Exercise 3 — Standardize Validation Errors (Intermediate)

Extend `OrderErrors` so validation errors include `violations[]` deterministically sorted by `field`, an extension error code `VALIDATION_FAILED`, and no `rejectedValue`. Add tests for two nested errors in one request and malformed JSON.

*Passing criteria:* HTTP status 400, media type `application/problem+json`, accurate `type/title/status/detail`; tests do not depend on Hibernate Validator's default ordering; logs/responses contain no sensitive raw payload.

### Exercise 4 — Distinguish 404 and 409 (Intermediate)

Write two independent integration tests:

1. `GET`/`PATCH`/`DELETE` with a valid UUID that does not exist → 404.
2. Create order, PATCH from PENDING to CONFIRMED, then PATCH to CANCELLED → 409; subsequent GET still shows CONFIRMED and unchanged version.

*Passing criteria:* 404 and 409 have distinct `type` URIs; state does not mutate when the service throws conflict; tests do not hardcode a UUID that collides with other tests.

### Exercise 5 — Media Negotiation and HTTP Semantics (Intermediate)

Add tests for:

- `POST Content-Type: text/plain` → 415.
- `GET Accept: application/xml` → 406.
- `PUT` on order URI supporting only GET/PATCH/DELETE → 405 + `Allow`.
- `HEAD` on URI with GET → appropriate headers without body.
- Successful `DELETE` → 204 empty body; calling again per this exercise's policy → 404.

*Hint:* `Allow` is an order-insensitive list of methods; `HEAD` may be automatically supported by Spring MVC from `@GetMapping`. Use an HTTP server integration test if exact transport verification is needed; do not claim `curl` simulates browser CORS.

### Exercise 6 — Optimistic Locking with ETag (Advanced)

Add `@RequestHeader("If-Match")` to PATCH with precondition checks:

```http
PATCH /v1/orders/550e8400-e29b-41d4-a716-446655440000 HTTP/1.1
If-Match: "v1"
Content-Type: application/json

{"status":"CONFIRMED"}
```

The server returns 200 + `ETag: "v2"` if version matches, `412` if mismatched, and `428` if missing per the new policy. Write a test launching two nearly simultaneous requests with `If-Match: "v1"` and prove only one write succeeds. In memory, use `ConcurrentHashMap.compute`; with a DB, use optimistic locking/conditional UPDATE in a transaction.

*Note:* If changing an existing API with live clients, requiring `If-Match` is a **breaking change**; an OpenAPI/SDK migration plan is needed. Do not use ETag as a credential.

### Exercise 7 — Idempotency for POST (Advanced)

A client sends the same `Idempotency-Key` and order creation body twice due to a network retry. Design an idempotency store with a unique key per caller/tenant, payload fingerprint, `IN_PROGRESS/SUCCEEDED/FAILED` states, TTL, and transactional consistency with side effects.

*Passing criteria:* two requests with the same key/payload yield the same result per contract and **only one order**; same key with different payload returns conflict; concurrency does not create two orders; the store can be shared across replicas. Explain why `traceId`/`X-Correlation-ID` cannot replace `Idempotency-Key`.

### Exercise 8 — Security and Order Ownership (Advanced)

Add Spring Security OAuth2 Resource Server. Each `StoredOrder` carries an internal `ownerId/tenantId`, with identity taken from a **verified** JWT rather than an arbitrary owner ID in the JSON body. Write tests for:

| Request | Expected |
|---|---|
| No Bearer token | `401 + WWW-Authenticate` |
| Valid token missing `orders:read` | `403` on GET |
| Valid token with `orders:read` and matching tenant | `200` |
| Valid token with right scope but order belongs to another tenant | `403` or `404` per existence-concealment policy |
| Token with wrong issuer/audience/signature | `401` |
| Token with write permission, matching tenant, valid PATCH | `200` |

*Hint:* `jwt()` in Spring Security Test mocks `Authentication` and does not test real signatures/JWKS. Real resource server tests using test keys/issuer are required. Never treat CORS, trace ID, or correlation ID as authorization mechanisms.

### Exercise 9 — Pagination and OpenAPI (Advanced)

Add `GET /v1/orders?limit=20&cursor=...` returning `items` and `nextCursor`. Enforce max limit, deterministic sort order/tie-breaker, tenant filter, and opaque cursor. Add OpenAPI 3.1 schemas/errors and validation. Write tests for multiple pages, inserting orders during pagination, invalid limits, and expired/cross-tenant cursors.

*Passing criteria:* the API never dumps the entire store in one response, never leaks another tenant's orders, and does not rely on map iteration order. Separate "having a pagination schema" from "actually stable pagination."

### Exercise 10 — Observability and Dependency Failures (Advanced)

Stub `payment-api`/`inventory-api` using MockWebServer or WireMock. When a dependency times out, check remaining budget and return `504` if the service acts as a gateway per contract. Include correlation IDs in error responses and propagate distributed tracing context via an instrumented HTTP client. Test bounded retries and ensure API keys/JWTs or sensitive bodies are never logged.

*Passing criteria:* 504 is not collapsed into 400, errors do not leak hostnames/secrets, idempotency is accounted for when downstreams have side effects, and trace ID does not substitute for access control.

## 13. Grading and Acceptance Criteria

A submission can be evaluated on a 100-point scale:

| Category | Points | Criteria |
|---|---:|---|
| Resource/HTTP contract | 20 | Correct URI/method, POST 201 + Location, GET/PATCH 200, DELETE 204, consistent headers/media types |
| DTO and validation | 20 | Request/response separated, nested constraints working, invalid input causes no side effects |
| Service/business rules | 15 | Proper PENDING transitions, proper 404/409, version unchanged on failure |
| Problem Details | 15 | RFC 9457 fields, contract error type/status/media type, no internal leakage |
| Testing | 20 | MockMvc success/error, malformed JSON, 405/406/415, 204 body, post-update state checks |
| Documentation/operations | 10 | OpenAPI matches source code, demo/security limits documented, clear upgrade path |
| **Total** | **100** | |

**Mandatory requirements**, regardless of score: no real secrets in source/logs; never deploy publicly without auth/tenant policy; never use `200 {"error":...}` for errors; never corrupt state on validation/409 failures; never claim idempotency or optimistic locking support without implementing and testing them.

### 13.1. Self-Assessment Checklist

| Check | Expected outcome |
|---|---|
| Source compiles with Java 17 and selected dependencies | □ |
| Valid `POST` returns 201 + Location + JSON + ETag | □ |
| `GET` via Location returns 200 and same ID | □ |
| Valid `PATCH` changes status, increments version, returns new ETag | □ |
| Invalid transition returns 409 and leaves data unchanged | □ |
| `DELETE` returns 204 with empty response body | □ |
| `items: []`, blank SKU, quantity 0, missing status → 400 | □ |
| `items: [null]` does not cause 500 | □ |
| Broken JSON/unsupported enum → 400 Problem Details | □ |
| Invalid UUID format → 400; missing UUID → 404 | □ |
| Wrong method → 405 + Allow | □ |
| Unsupported `Accept` → 406; wrong `Content-Type` → 415 | □ |
| Problem Details has type/title/status/detail, no stacktrace/raw input leakage | □ |
| OpenAPI matches code statuses, schemas, headers, and media types | □ |
| Unit/MVC tests are order-independent with isolated test data | □ |
| Clear plan for auth/tenant, DB, If-Match, and idempotency before production | □ |

### 13.2. Common Mistakes During Implementation

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Using DB entity as request DTO | Client can overwrite internal fields | Separate input/output/domain models |
| `@NotBlank` present without `@Valid` | Constraints are never triggered at the HTTP boundary | Use `@Valid @RequestBody` |
| Forgetting list-element validation | Nested SKU/quantity bypassed | `List<@NotNull @Valid OrderItemRequest>` |
| Catching all exceptions and returning `200` | Clients/caches fail to recognize errors | `@RestControllerAdvice` with proper statuses |
| Returning `ex.getMessage()` directly | May leak SQL/stack traces/sensitive input | Use safe error codes/details |
| Using `@ResponseStatus(201)` without Location | Resource creation contract incomplete | `ResponseEntity.created(...)` |
| `204` with `{}` body | Violates 204 semantics | `noContent().build()` |
| Tests assert JSON only, ignoring status/headers | Fails to catch breaking HTTP contract changes | MockMvc status/header/media type assertions |
| Returning `409` for all input errors | Confuses validation errors with state conflicts | Use 400/409/412 based on actual cause |
| Adding `ETag` and claiming lost-update protection | No atomic precondition check | `If-Match` + 412/428 + concurrency tests |
| Using in-memory map in a production cluster | Data lost and fragmented across replicas | Shared datastore + transactions/migrations |
| Enabling wildcard CORS and thinking API is authenticated | CORS does not block non-browser clients | JWT + object-level authorization |

## 14. Standard Reference Documentation

- **RFC 9110 — HTTP Semantics:** `GET`, `POST`, `PATCH`, `DELETE`, `201`, `204`, `400`, `404`, `405`, `406`, `409`, `415`, `ETag`, and `Location`.
- **RFC 9457 — Problem Details for HTTP APIs:** `application/problem+json` media type, `type`, `title`, `status`, `detail`, `instance`, and extension members.
- **RFC 5789 — PATCH Method for HTTP:** properties of PATCH and atomicity considerations when applying patches.
- **Spring Framework Reference — Spring Web MVC:** `@RestController`, mapping annotations, message conversion, exception handling, and `ResponseEntity`.
- **Spring Framework Reference — Error Responses:** `ProblemDetail`, `ErrorResponse`, `ResponseEntityExceptionHandler`, and exception management.
- **Spring Boot Reference — Validation / Testing Spring Boot Applications:** Bean Validation, `@SpringBootTest`, `@AutoConfigureMockMvc`, and context tests.
- **Jakarta Bean Validation Specification:** `@NotNull`, `@NotEmpty`, `@NotBlank`, `@Positive`, container-element validation, and cascaded `@Valid`.
- **OpenAPI Specification 3.1 + JSON Schema 2020-12:** describing request/response schemas, statuses/headers, and data constraints.
- **Spring Security Reference — OAuth2 Resource Server / Testing:** Bearer JWT, scopes, object authorization, and security tests when upgrading.
- **OWASP API Security Top 10:** especially Broken Object Level Authorization, Broken Authentication, and Security Misconfiguration.

**Conclusion:** Building a small REST API that **honors its contract** takes more than a controller returning JSON. Request/response DTOs guard data boundaries, Bean Validation rejects bad inputs, the service enforces state rules, `ProblemDetail` produces consistent errors, and MockMvc verifies **method + URI + status + headers + media type + body + side effects**. For this `INTEGRATION_API_REST` exercise, complete the core tests first, then incrementally add security, concurrency, idempotency, pagination, and operational readiness to progress toward a production-safe API.
