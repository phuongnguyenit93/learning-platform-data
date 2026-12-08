# Representing Missing Data and Business Errors in API Contracts

A well-designed API must clearly communicate three distinct situations to the client: a resource or piece of data does not exist, a request is valid but cannot be fulfilled under business rules, and the system encountered an error while processing. In reactive applications, these situations are typically represented by `Mono.empty()`, an `onError` signal, or a typed result value. Using them interchangeably without discipline can cause an API to mistakenly return `200 OK`, hide errors, or leave clients unsure what state to display and whether to retry.

API contracts must agree on the meaning of missing data, invalid input, business conflicts, and infrastructure failures. With Spring WebFlux and Project Reactor, controllers can return `Mono<T>`, `Flux<T>`, or `Mono<ResponseEntity<T>>`; services can emit a value, complete empty, or emit an error. These choices must map to HTTP status codes and response bodies with stable meanings.

This lesson belongs to the **Application Design** chapter of REACTIVE_PROGRAMMING. The module covers asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, schedulers, error handling, and pipeline testing in the Java ecosystem. This lesson focuses on designing API contracts to distinguish missing data from business errors, preserving clear semantics across reactive pipelines, and enabling clients to handle outcomes consistently.

## Three States to Distinguish

When a client calls an API to fetch an order by ID, there are at least three distinct outcomes:

1. **Data present:** the order exists and the caller is permitted to view it. The API returns the representation with a success status.
2. **Data absent:** no order exists with that ID. This can be a normal outcome for a search operation, but for an endpoint reading a specific resource, it is usually represented by `404 Not Found`.
3. **Cannot process:** the data exists but business rules reject the request, or a dependency failed. The API needs an appropriate status and error body so the client knows how to react.

Examples:

| Situation | Meaning | Typical HTTP Status |
|---|---|---|
| Order exists | Read succeeded | `200 OK` |
| No order matches the requested ID | Resource does not exist | `404 Not Found` |
| Order list has no matching elements | Valid query, empty result | `200 OK` with `[]` |
| Order creation request misses required fields or has invalid format | Invalid input | `400 Bad Request` or `422 Unprocessable Content`, per API convention |
| Insufficient inventory or current state disallows operation | Business rule conflict | Usually `409 Conflict` |
| User is unauthenticated or unauthorized | Authentication/authorization failure | `401 Unauthorized` or `403 Forbidden` |
| Database or dependent service temporarily unavailable | Infrastructure failure | `503 Service Unavailable`, `502 Bad Gateway`, or an appropriate status |

Do not return the same status for every "no result" case. The client needs to know whether it is a valid empty list, a nonexistent resource, or a rejected operation.

## Missing Data in `Mono` and `Flux`

`Mono<T>` represents zero or one element. Therefore, `Mono.empty()` is a valid way to state that a source completed without a value. `Mono.error(error)` represents an error terminal signal. The two cases have different semantics:

```java
Mono<Order> found = Mono.just(order);
Mono<Order> missing = Mono.empty();
Mono<Order> failed = Mono.error(new IllegalStateException("database unavailable"));
```

- `found` emits `onNext(order)` then `onComplete`.
- `missing` emits `onComplete` without `onNext`.
- `failed` emits `onError` and terminates the subscription.

`Flux<T>` can also complete empty. For list endpoints, an empty `Flux<Order>` normally means the query was valid but matched no elements. When serialized as a JSON array, the result is typically `[]`, not a 404 error.

Reactive Streams does not allow `null` as an `onNext` element. Do not use `Mono.just(null)` to represent missing data. If a legacy adapter returns `null` or `Optional.empty()`, convert at the boundary:

```java
Mono<Order> order = Mono.justOrEmpty(legacyRepository.findOrNull(id));
```

`Mono.justOrEmpty` converts `null` or `Optional.empty()` into an empty `Mono`. From there, the service or controller decides whether an empty `Mono` means "not found", "no optional value", or another valid state.

### Do not let `Mono.empty()` decide HTTP status on its own

An empty `Mono` does not carry enough context to determine every API contract by itself. The same `Mono.empty()` can mean different things depending on the endpoint:

- Looking up a resource by ID: usually needs to become 404.
- Looking up an optional setting: may return 204 or a representation with an omitted field, depending on the contract.
- Deleting a resource: empty completion may map to 204.
- Searching a list: use `Flux.empty()` to produce an empty list.

Place this decision in the layer that knows the business semantics, typically the service or HTTP adapter, rather than treating every empty `Mono` as an error by default.

## Designing a Single-Resource Read Endpoint

For `GET /orders/{id}`, if the order does not exist, the API typically returns 404. You can turn an empty `Mono` into a typed business exception:

```java
import reactor.core.publisher.Mono;

class OrderNotFoundException extends RuntimeException {
    OrderNotFoundException(String id) {
        super("Order not found: " + id);
    }
}

class OrderService {
    private final OrderRepository repository;

    Mono<Order> findRequired(String id) {
        return repository.findById(id)
            .switchIfEmpty(Mono.error(new OrderNotFoundException(id)));
    }
}
```

`switchIfEmpty` runs the fallback `Publisher` only when the source completes without emitting an element. If the repository emits `onError`, that error continues downstream; `switchIfEmpty` is not an error-catching mechanism.

The controller can return the DTO and let a centralized exception handler map errors:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/orders/{id}")
    Mono<OrderView> getOrder(@PathVariable String id) {
        return service.findRequired(id).map(OrderView::from);
    }
}
```

This keeps the controller focused on the happy path. `OrderNotFoundException` is converted into HTTP 404 in `@RestControllerAdvice`, where a consistent response body can be applied across the entire API.

Another option is expressing the status explicitly in the controller with `Mono<ResponseEntity<T>>`:

```java
@GetMapping("/orders/{id}")
Mono<ResponseEntity<OrderView>> getOrder(@PathVariable String id) {
    return orderService.findById(id)
        .map(order -> ResponseEntity.ok(OrderView.from(order)))
        .defaultIfEmpty(ResponseEntity.<OrderView>notFound().build());
}
```

Choose one consistent convention. If the whole application uses business exceptions and exception advice, avoid handling emptiness differently in each controller.

## An Empty List Is Not a Nonexistent Resource

For `GET /orders?customerId=...`, an empty list is normally a successful outcome. The endpoint should return `200 OK` with an empty array:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping("/orders")
Flux<OrderView> findOrders(@RequestParam String customerId) {
    return orderService.findByCustomer(customerId)
        .map(OrderView::from);
}
```

If there are no orders, the `Flux` completes empty and the JSON representation is `[]`. Returning 404 for an empty list can mislead clients into thinking the endpoint or customer does not exist. If the API must verify that the customer exists before querying orders, that is a separate rule: the service can check the customer and return 404 if the customer does not exist, while still returning `200 []` if the customer is valid and has no orders yet.

A clear way to write this when checking the customer as well:

```java
import java.util.List;

Mono<List<OrderView>> findCustomerOrders(String customerId) {
    return customerService.findRequired(customerId)
        .flatMapMany(customer -> orderService.findByCustomer(customer.id()))
        .map(OrderView::from)
        .collectList();
}
```

If the customer does not exist, `findRequired` emits a 404 error per contract. If the customer exists but has no orders, `collectList()` emits an empty list. `Mono<List<T>>` emits a list even when empty, which differs from `Mono.empty()`.

## Distinguishing Missing Fields, `null`, and Empty Values in JSON

In JSON, the following three representations do not necessarily carry the same meaning:

```json
{}
```

```json
{"phone": null}
```

```json
{"phone": ""}
```

- An absent field may mean the client did not send it or does not want to change that field.
- A field present with `null` may mean clearing the value, unknown value, or invalid input; the API must specify this clearly.
- An empty string is a present value with zero characters; for a phone number, it is usually invalid or needs to be normalized into a clear operation according to published rules.

For `POST`, a missing required field is typically a validation error. For `PATCH`, an omitted field usually means keep unchanged; a `null` field may mean clear if the field allows clearing. Do not collapse both into a single Java `null` if business logic needs to distinguish them.

For example, a `PATCH` handler using `JsonNode` can check whether the field is present:

```java
import com.fasterxml.jackson.databind.JsonNode;

void applyPatch(JsonNode patch, Customer customer) {
    if (patch.has("phone")) {
        JsonNode phone = patch.get("phone");
        if (phone.isNull()) {
            customer.clearPhone();
        } else if (phone.isTextual()) {
            customer.changePhone(phone.asText());
        } else {
            throw new InvalidPatchException("phone must be text or null");
        }
    }
}
```

This snippet illustrates the difference between an absent field and a field set to `null`. In a real application, put conversion logic in a mapper/command handler and validate data types, lengths, and formats before updating the entity. A dedicated tri-state type or library such as `JsonNullable<T>` can be used if `PATCH` contracts must distinguish absent, explicit null, and value across many fields.

Do not assume Jackson preserves this distinction if the DTO only uses ordinary nullable fields. After deserialization, both an omitted field and an explicit `null` field become the same Java `null`.

## Validation Errors and Business Errors

Validation errors occur when a request fails structural or input rules: missing customer ID, negative quantity, malformed email. Business errors occur when input data is structurally valid but cannot be executed in the current state: order already paid, insufficient stock, or locked account.

Classify errors using clearly named exception types or result types rather than matching message strings:

```java
class InsufficientStockException extends RuntimeException {
    InsufficientStockException(String sku) {
        super("Insufficient stock for sku: " + sku);
    }
}

class OrderAlreadyPaidException extends RuntimeException {
    OrderAlreadyPaidException(String orderId) {
        super("Order is already paid: " + orderId);
    }
}
```

Then map each type to an appropriate status. For example, insufficient stock can be `409 Conflict` if the outcome depends on inventory state at processing time. A value outside the allowed domain can be `422 Unprocessable Content`. The API must document the convention and keep it stable across versions.

### Should business errors always be `onError`?

Not necessarily. A business flow may have an expected rejection outcome as a normal part of the flow, such as a credit decision returning `APPROVED` or `DECLINED`. In that case, it can be modeled as a result type:

```java
sealed interface CreditDecision permits Approved, Declined {}

record Approved(String reference) implements CreditDecision {}
record Declined(String reasonCode) implements CreditDecision {}

Mono<CreditDecision> evaluateCredit(Application application) {
    // Publisher emits Approved or Declined as a business outcome.
    return creditEngine.evaluate(application);
}
```

If `DECLINED` is an expected evaluation outcome, it can be `onNext(Declined)` followed by `onComplete`, not a technical error. The API might return `200 OK` with the decision representation if the endpoint describes evaluation outcomes, or return 4xx if the contract defines the request as rejected. The choice depends on resource and operation semantics, not on whether Java uses an exception or a record.

Conversely, if the client requests an invalid state transition such as paying an already cancelled order, that is usually a conflict and can be represented by a business exception mapped to `409`. What matters is that clients can distinguish normal business outcomes from errors preventing the operation from completing.

## Standardizing Error Responses with Problem Details

A stable error response should have a consistent structure so clients do not have to parse arbitrary messages. Problem Details standardized by RFC 9457 (succeeding RFC 7807) defines fields such as:

| Field | Meaning |
|---|---|
| `type` | URI identifying the problem type; can link to documentation describing the error |
| `title` | Short summary of the problem type |
| `status` | Corresponding HTTP status |
| `detail` | Specific explanation for this occurrence without leaking sensitive information |
| `instance` | URI identifying the specific occurrence, if available |
| extension members | Extended fields such as `code`, `errors`, `correlationId` per API contract |

Example error response:

```json
{
  "type": "https://api.example.com/problems/insufficient-stock",
  "title": "Insufficient Stock",
  "status": 409,
  "detail": "One or more products do not have enough quantity to order.",
  "instance": "/orders",
  "code": "INVENTORY_CONFLICT",
  "correlationId": "corr-847"
}
```

`code` is a stable identifier for programmatic client handling; `detail` is meant for human readers and may be localized. Clients should not rely on `detail` wording to drive control flow because phrasing may change. Never put SQL, stack traces, internal hostnames, tokens, or personal data into Problem Details.

### Mapping exceptions with `@RestControllerAdvice`

Spring Framework supports `ProblemDetail` in modern versions. Business exception mapping can be centralized:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiExceptionHandler {
    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound(OrderNotFoundException error) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND,
            "The requested order was not found."
        );
        problem.setType(URI.create("https://api.example.com/problems/order-not-found"));
        problem.setTitle("Resource Not Found");
        problem.setProperty("code", "ORDER_NOT_FOUND");

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
    }

    @ExceptionHandler(InsufficientStockException.class)
    ResponseEntity<ProblemDetail> handleStockConflict(InsufficientStockException error) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "Insufficient stock to complete the request."
        );
        problem.setType(URI.create("https://api.example.com/problems/insufficient-stock"));
        problem.setTitle("Inventory Conflict");
        problem.setProperty("code", "INVENTORY_CONFLICT");

        return ResponseEntity.status(HttpStatus.CONFLICT)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .body(problem);
    }
}
```

Centralized handlers ensure every endpoint returns the same error structure for the same exception type. Do not put `error.getMessage()` directly into `detail` if the message might contain sensitive IDs, queries, or internal details. Technical details can be logged or traced with appropriate access controls while returning a safe message to the client.

### Validation errors with a list of field errors

For an invalid request body, the API can return `400` or `422` according to convention. The response should provide a list of fields and stable error codes:

```java
import java.net.URI;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.support.WebExchangeBindException;
import org.springframework.web.bind.annotation.ExceptionHandler;

@ExceptionHandler(WebExchangeBindException.class)
ResponseEntity<ProblemDetail> handleValidation(WebExchangeBindException error) {
    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
        HttpStatus.BAD_REQUEST,
        "One or more fields in the request are invalid."
    );
    problem.setType(URI.create("https://api.example.com/problems/validation"));
    problem.setTitle("Invalid Input Data");
    List<Map<String, String>> fieldErrors = error.getFieldErrors().stream()
        .map(fieldError -> Map.of(
            "field", fieldError.getField(),
            "code", "INVALID_VALUE"
        ))
        .toList();
    problem.setProperty("errors", fieldErrors);

    return ResponseEntity.badRequest().body(problem);
}
```

The example omits the validator's default message to avoid accidentally exposing inappropriate information. Applications can attach localized messages from their own error catalog. Depending on binding style and Spring version, validation errors may be represented by `WebExchangeBindException` or a related exception; verify the exact exception type in your stack and write tests with real request bodies.

## Mapping Infrastructure and Unexpected Errors

Business errors can map to 4xx. Infrastructure failures such as database unavailable, timeouts, or upstream connection errors are typically 5xx or an appropriate gateway status. Do not return 404 for a database failure just because the repository could not read data; "not found" and "unable to query" have different meanings.

Example translating dependency errors into application exceptions at the adapter boundary:

```java
import java.util.concurrent.TimeoutException;

Mono<Payment> payment = paymentClient.findPayment(orderId)
    .onErrorMap(TimeoutException.class,
        error -> new PaymentDependencyUnavailableException(error));
```

`onErrorMap` keeps the terminal signal as an error while changing the exception type to an application-appropriate abstraction. The global handler can map `PaymentDependencyUnavailableException` to `503 Service Unavailable` or `504 Gateway Timeout` depending on the service's role and API policy.

If using `onErrorResume` for a fallback, ensure the fallback is a valid result:

```java
Mono<ExchangeRate> rate = rateClient.latestRate(currency)
    .onErrorResume(ExchangeRateUnavailableException.class,
        error -> cachedRates.find(currency)
            .switchIfEmpty(Mono.error(error)));
```

The example only uses the cache when a stored rate exists. If the cache is also empty, the original error continues to propagate. In real applications, the response may need to mark cached data as stale or record data-source metadata so clients do not mistake it for the latest live rate.

Do not write `onErrorResume(error -> Mono.empty())` as a generic way to make an API "error-free". That turns database errors or timeouts into missing data, potentially causing endpoints to return 404 or empty lists and masking incidents.

## Status Codes Are Part of the Contract

Some common status codes and how to choose them:

| Status | When to use | Notes for clients |
|---|---|---|
| `200 OK` | Read or processing succeeded with a representation | Parse response per success schema |
| `201 Created` | New resource created successfully | Can provide `Location` pointing to the new resource |
| `202 Accepted` | Asynchronous work accepted, not yet completed | Client must poll status or listen for events |
| `204 No Content` | Succeeded with no body, e.g., successful deletion | Do not attempt to parse a JSON body |
| `400 Bad Request` | Malformed syntax or validation failure per API convention | Fix request before resending |
| `401 Unauthorized` | Missing or invalid credentials | Re-authenticate; server usually includes an appropriate challenge |
| `403 Forbidden` | Authenticated but lacking permission | Do not retry with the same credentials expecting success |
| `404 Not Found` | Identified resource does not exist or is not disclosed | Check ID and access permissions |
| `409 Conflict` | Current state conflicts with the operation | Fetch latest state before deciding next step |
| `422 Unprocessable Content` | Valid syntax but content violates processing rules | Fix data or business choices |
| `429 Too Many Requests` | Rate limit exceeded | Respect `Retry-After` if provided |
| `500 Internal Server Error` | Unexpected server error | Do not loop continuously; use bounded retries if appropriate |
| `502/503/504` | Gateway/upstream error, service temporarily unavailable, or timeout | Can retry with backoff depending on semantics and deadline |

No single mapping table fits every API. What matters is that conventions are documented, applied consistently, and never force clients to guess from free-form messages.

## Contracts for Operations Without a Body

`Mono<Void>` is often suitable for operations that only represent completion or failure, such as deleting a resource:

```java
@DeleteMapping("/orders/{id}")
Mono<ResponseEntity<Void>> deleteOrder(@PathVariable String id) {
    return orderService.delete(id)
        .thenReturn(ResponseEntity.noContent().build());
}
```

The snippet above returns 204 if the service completes. However, if the contract requires 404 when the ID does not exist, the service must emit `OrderNotFoundException` instead of completing empty. `Mono<Void>` does not convey "deleted one record" versus "no record found"; if that distinction is required, the service must express the outcome explicitly or emit a business error.

For asynchronous commands, `202 Accepted` can be returned with a status URL:

```java
@PostMapping("/reports")
Mono<ResponseEntity<ReportJobAccepted>> createReport(@RequestBody ReportRequest request) {
    return reportService.submit(request)
        .map(job -> ResponseEntity.accepted()
            .body(new ReportJobAccepted(job.id(), "/report-jobs/" + job.id())));
}
```

`202` means the server accepted the request, not that the report is finished. The API must provide a way to read status or emit events so clients know the final outcome.

## Stable Contracts for Clients

Clients typically need more than just status codes. Specify:

- Stable error codes (`code`) independent of wording or language.
- A standard error structure across all endpoints, such as Problem Details.
- Which fields may be omitted, which may be `null`, and which are always present.
- Whether empty lists are represented as `[]` or an envelope with pagination metadata.
- Which errors are retryable and under what conditions; if retryable, provide `Retry-After` or appropriate retry guidance.
- Which correlation ID or trace ID is returned to assist operations teams, without using it as a business identifier.
- Schema versioning and compatibility policies when adding or changing fields.

Do not let clients depend on exception class names, stack traces, or internal messages. Clients should depend only on the public HTTP contract: status codes, content types, schemas, and documented error codes.

## Testing Contracts with `WebTestClient`

`WebTestClient` can verify status codes, headers, bodies, and Problem Details for WebFlux endpoints. Write separate tests for present data, missing data, empty lists, business errors, and infrastructure errors.

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

class OrderApiContractTest {
    private final WebTestClient client;

    OrderApiContractTest(WebTestClient client) {
        this.client = client;
    }

    @Test
    void missingOrderUsesNotFoundProblem() {
        client.get()
            .uri("/orders/missing")
            .exchange()
            .expectStatus().isNotFound()
            .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON)
            .expectBody()
            .jsonPath("$.status").isEqualTo(404)
            .jsonPath("$.code").isEqualTo("ORDER_NOT_FOUND");
    }

    @Test
    void emptyOrderCollectionIsSuccessfulArray() {
        client.get()
            .uri("/orders?customerId=customer-without-orders")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .json("[]");
    }
}
```

The first test confirms that a missing single resource returns 404 Problem Details. The second confirms that an empty list remains a successful response with an empty array. For applications using a paginated envelope, assert `items: []`, `total: 0`, and metadata according to the actual contract.

### Testing request validation

Send requests with missing fields or invalid values and verify the status and field errors:

```java
client.post()
    .uri("/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("""{"customerId":"","items":[]}""")
    .exchange()
    .expectStatus().isBadRequest()
    .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_PROBLEM_JSON)
    .expectBody()
    .jsonPath("$.code").isEqualTo("VALIDATION_FAILED")
    .jsonPath("$.errors").isArray();
```

In real tests, the body must match the endpoint's DTO and validation rules. Tests should verify that clients receive stable field paths and error codes rather than asserting the full `detail` sentence if that text may be localized.

## Testing Service Semantics with `StepVerifier`

At the service level, `StepVerifier` verifies the difference between empty completion and errors:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class OrderServiceTest {
    @Test
    void missingOrderBecomesTypedDomainError() {
        Mono<Order> result = Mono.<Order>empty()
            .switchIfEmpty(Mono.error(new OrderNotFoundException("missing")));

        StepVerifier.create(result)
            .expectError(OrderNotFoundException.class)
            .verify();
    }

    @Test
    void optionalLookupCanRemainEmpty() {
        StepVerifier.create(Mono.<Order>empty())
            .verifyComplete();
    }
}
```

The two tests illustrate two distinct service contracts: `findRequired` turns missing data into a domain error; an optional lookup can remain an empty `Mono`. Do not test only the controller; testing the service ensures semantics are preserved when pipelines are composed with other operators.

## Common Mistakes When Designing Reactive Contracts

**Using `Mono.empty()` for all errors.** Clients cannot distinguish not found from database failures or timeouts. Keep infrastructure errors on `onError` and map to proper statuses.

**Using `Mono.error` for empty lists.** A valid list query with no results should typically return `200 []`, not 404 or 500.

**Assuming `switchIfEmpty` catches errors too.** That operator only handles completion without elements. Use `onErrorResume` or exception handlers for `onError`.

**Swallowing errors with `onErrorResume(error -> Mono.empty())`.** This can turn dependency failures into 404 or empty lists, hiding incidents and giving clients wrong data.

**Returning `200` with a `null` body.** `null` is not a valid Reactive Streams element and creates an ambiguous contract. Use an explicit representation, 204, 404, or Problem Details as appropriate.

**Failing to distinguish absent fields from explicit `null` in `PATCH`.** Ordinary nullable DTOs lose this information. Use a tri-state representation and test both requests.

**Using exception messages as error codes.** Text changes across versions or languages. Use stable error codes and Problem Details.

**Returning stack traces or dependency details to clients.** These are internal data and can expose system structure. Record details in protected logs/traces, and keep responses strictly public-safe.

**Retrying all 4xx/5xx errors identically.** Validation and permission errors will not resolve upon retry. Retry only transient errors, with bounds and appropriate idempotency.

**Using `Mono<Void>` when existence must be distinguished.** `Mono<Void>` only conveys completion or error. If not found must return 404, the service must emit a typed error or return a result type that explicitly represents the state.

## Self-Check

1. How does `Mono.empty()` differ from `Mono.error(...)` in terminal signals?
2. Why does an empty list usually return `200 []`, whereas a specific nonexistent resource usually returns 404?
3. When should you use `switchIfEmpty`, `onErrorMap`, and `onErrorResume`?
4. Why should you not convert every database error into an empty `Mono`?
5. What different meanings can an omitted JSON field, `null`, and an empty string have in `PATCH`?
6. When should a business rejection outcome be a typed value instead of an `onError` signal?
7. How does Problem Details help clients handle errors consistently?
8. Why is `Mono<Void>` insufficient to represent both "deleted" and "not found" if the contract needs to distinguish them?
9. Which cases should be tested with `WebTestClient` and `StepVerifier` to verify the contract?
10. Why are stable error codes more important than having clients parse `detail` strings?

When missing data is represented with clear semantics, business and infrastructure errors are kept in distinct types, and they are mapped to consistent HTTP statuses and Problem Details, reactive APIs become much easier to integrate and operate. Clients can decide accurately when to render an empty state, when to prompt users to fix input, when to refresh state, and when to retry.
