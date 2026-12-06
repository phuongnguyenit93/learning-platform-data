# POST for processing representations or creating resources in a collection

## Lesson objectives

In the **HTTP Methods** chapter of the **INTEGRATION_API_REST** module, this lesson explains how to use POST to ask a resource to process input data and how to apply those semantics when creating a new resource in a collection. This is the foundation for designing REST APIs based on clear resources, URIs, HTTP methods, and data contracts.

After this lesson, you can:

- Distinguish POST used to create a resource from POST used to perform a business operation.
- Choose the appropriate target resource, request structure, and status code.
- Design responses with `Location`, result representations, or task tracking information.
- Explain why retrying POST can produce duplicate effects and how to build a deduplication contract.
- Apply these decisions to a Java/Spring endpoint and API test scenarios.

## 1. Core semantics: the target resource determines processing

POST requests that the target resource process the representation enclosed in the request according to that resource's own semantics. The representation is often JSON, though it can also be form data, plain text, or another format supported by the endpoint.

Example:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json

{
  "items": [
    { "productId": "prd-101", "quantity": 2 }
  ],
  "shippingAddress": "12 Nguyen Trai, TP. Ho Chi Minh"
}
```

The target resource of the request is the `/orders` collection. The API contract specifies that processing this representation creates a new order and adds it to the collection.

What must be distinguished is that **the POST method itself does not mean every request creates a new resource**. The concrete meaning depends on the target resource and the endpoint's contract.

| Request | Target resource | Processing defined by contract |
| --- | --- | --- |
| `POST /orders` | Orders collection | Creates a new order |
| `POST /orders/ord-501/cancellations` | Cancellation requests collection of an order | Records a cancellation request and performs the state transition if valid |
| `POST /price-quotes` | Quote calculation resource | Computes and returns a quote, possibly without persisting a long-lived resource |
| `POST /report-jobs` | Report-generation jobs collection | Accepts the request and starts background processing |

The API must clearly document what data is accepted, what conditions must hold, what state changes, and what result is returned. The method name does not substitute for the business contract.

## 2. POST to a collection to create a resource

### 2.1. The collection receives the request; member resources have their own URIs

A common design is:

```text
/orders             Orders collection
/orders/ord-501     A specific order
```

The client sends the data needed to create an order to `/orders`. The server decides the identifier and URI of the new order.

```http
HTTP/1.1 201 Created
Location: https://api.example.com/orders/ord-501
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ord-501",
  "status": "PENDING",
  "items": [
    { "productId": "prd-101", "quantity": 2 }
  ],
  "total": 250000,
  "currency": "VND"
}
```

Here:

- `201 Created` notifies that the request succeeded and created a new resource.
- `Location` points to the new order, enabling the client to locate the newly created resource.
- The body returns an order representation per the API contract.
- `Cache-Control: no-store` is this example's choice because the response contains personal order data.

The client can use the URI from `Location` for subsequent requests:

```http
GET /orders/ord-501 HTTP/1.1
Host: api.example.com
Accept: application/json
```

For this style of resource-creating endpoint, `Location` should be specified in the contract and its value tested. `Location` can be an absolute URI or a valid relative URI reference; the API should pick a consistent convention. The example uses an absolute URI to show the destination clearly.

### 2.2. Creation input is not necessarily a copy of the resource

The input representation can differ from the output representation:

| Field | Order creation request | Order response | Who decides? |
| --- | --- | --- | --- |
| `items` | Yes | Yes | Client chooses products and quantities; server validates |
| `shippingAddress` | Yes | Per read contract | Client provides; server validates |
| `id` | No | Yes | Server generates |
| `status` | No | Yes | Server applies business rules |
| `total` | No | Yes | Server calculates from active prices and policies |
| `currency` | Per contract | Yes | Server determines or validates against market |

Do not accept an entire entity directly from the request and save it to the database. Doing so could allow clients to set status `PAID`, change ownership, or alter the total amount.

Separate input DTOs from entities and response DTOs. If the server needs to know who placed the order, obtain identity from the authenticated context rather than trusting an arbitrary `customerId` in the body.

### 2.3. A client-provided ID does not dictate the method

POST can still accept a client-provided business reference code, such as `externalOrderId`. Having that code does not automatically turn the request into PUT.

Look at the contract:

- If the client sends a request to a collection and the server processes it to create a new member, POST is usually appropriate.
- If the client chooses the resource URI itself and asks to create or replace state at that URI under PUT semantics, consider PUT.

For example, `POST /orders` with `externalOrderId` can still return `/orders/ord-501`. The API must state the uniqueness scope of that reference code and how resending the same code is handled.

## 3. POST for business processing

### 3.1. Not every processing operation needs a long-lived resource

A quote calculation endpoint can process data and return the result immediately:

```http
POST /price-quotes HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json

{
  "items": [
    { "productId": "prd-101", "quantity": 2 }
  ],
  "destinationCity": "Ho Chi Minh"
}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "subtotal": 250000,
  "shippingFee": 30000,
  "total": 280000,
  "currency": "VND"
}
```

In this example contract, the quote is only a processing result with no URI for later retrieval. Therefore, `200 OK` with the result representation is more appropriate than `201 Created`.

If the product needs to save quotes for users to accept later, the API can model a quote as a resource with its own lifecycle. Upon creation, `201 Created` with `Location: /price-quotes/quote-701` becomes appropriate.

### 3.2. Representing a business state transition

For order cancellation, the cancellation request can be modeled as a resource:

```http
POST /orders/ord-501/cancellations HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json

{
  "reason": "CUSTOMER_REQUEST"
}
```

If the server actually creates a retrievable cancellation record, the API can return:

```http
HTTP/1.1 201 Created
Location: https://api.example.com/orders/ord-501/cancellations/can-801
Content-Type: application/json

{
  "id": "can-801",
  "orderId": "ord-501",
  "status": "COMPLETED",
  "reason": "CUSTOMER_REQUEST"
}
```

Additional rules to specify:

- In which states is an order eligible for cancellation?
- Does the caller have permission to cancel that order?
- If already cancelled, return the existing result, reject, or create another request?
- Is the refund completed alongside cancellation or is it a separate processing step?

Some APIs choose an action URI like `POST /orders/ord-501/cancel`. In that case, full semantics and outcomes must still be documented. A cancellation resource model is useful when history, reason, actor, and a dedicated tracking URI are needed; avoid inventing a fake resource just to change URI phrasing.

### 3.3. Background processing and the meaning of 202

Suppose generating a report takes several minutes:

```http
POST /report-jobs HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json

{
  "reportType": "MONTHLY_SALES",
  "month": "2026-10"
}
```

```http
HTTP/1.1 202 Accepted
Location: https://api.example.com/report-jobs/job-901
Content-Type: application/json

{
  "id": "job-901",
  "status": "QUEUED",
  "statusUrl": "/report-jobs/job-901"
}
```

`202 Accepted` only indicates that the request has been accepted for processing. It does not guarantee the business task has finished or will ultimately succeed. In this example, the contract uses `Location` and `statusUrl` to provide a tracking location; do not assume every 202 response in every API includes that mechanism.

The tracking endpoint must describe statuses such as `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, the result on success, and errors on failure. If the request's sole purpose is creating a job record and that record is already created, `201 Created` can also fit; choose based on what the API declares completed and state it clearly in the contract.

## 4. Choosing status codes based on outcome

| Code | When used with POST | Response content to consider |
| --- | --- | --- |
| `201 Created` | New resource created | URI of new resource and appropriate representation |
| `200 OK` | Processed successfully with a result to return | Body describing processing result |
| `204 No Content` | Processed successfully with no response content | Send no body |
| `202 Accepted` | Accepted; business processing not yet complete | Status info and tracking mechanism per contract |
| `303 See Other` | Direct client to another resource to fetch result via GET | `Location` of the result resource |

Web form examples often apply POST followed by a redirect so the browser loads the result page via GET. This reduces the risk of resubmitting the form on page refresh. It does not replace server-side deduplication if the initial POST can still be sent twice.

Common error codes:

| Code | Example scenario |
| --- | --- |
| `400 Bad Request` | Malformed JSON or input failing contract checks mapped to 400 by the API |
| `401 Unauthorized` | Lacks valid authentication credentials; response uses appropriate challenge via `WWW-Authenticate` |
| `403 Forbidden` | Caller is identified but not permitted to perform the operation |
| `404 Not Found` | Target or related resource not found per API policy |
| `409 Conflict` | Request conflicts with current state, such as cancelling an already delivered order |
| `415 Unsupported Media Type` | Request content type is not supported by the endpoint |
| `422 Unprocessable Content` | Content is understood but cannot be processed under rules the API maps to 422 |
| `429 Too Many Requests` | Exceeds rate limit enforced by the API |

The choice between 400 and 422 for each error category must be consistent across the API. Do not assume the framework will automatically produce every business error response in the table. Endpoints supporting content negotiation also need a clear policy when the client's `Accept` header has no matching response type, typically `406 Not Acceptable`.

Do not return `200 OK` with `{ "success": false }` for every error. Clients, observability tools, and tests need to read the outcome from both the HTTP status code and body structure.

## 5. POST is neither safe nor inherently idempotent

### 5.1. Safe: does the client request a state change?

A safe method has read semantics and does not request business state changes. POST is not defined as safe because it can request creating orders, sending notifications, or executing payments.

A specific POST endpoint might only compute without writing data, such as a temporary price quote. That does not make POST a safe method at the protocol level. If you only need to read data and the query fits cleanly in a URI, consider GET to preserve read semantics and the corresponding HTTP capabilities.

### 5.2. Idempotent: does resending the same request have the same intended effect?

POST is not guaranteed to be idempotent under general method semantics. Sending the same body twice to `/orders` can create two orders:

```text
POST /orders, body A  -> ord-501
POST /orders, body A  -> ord-502
```

Identical bodies are not enough for the server to conclude two requests represent the same intent. A user may genuinely want to purchase the same items twice.

Idempotency concerns the **intended effect on state**, not requiring every byte of the response to be identical. A POST endpoint can add a deduplication contract, but clients may rely only on guarantees the endpoint explicitly publishes.

### 5.3. Timeouts produce unknown outcomes

```text
Client                         Server
  | POST /orders                  |
  |------------------------------>|
  |                      Create ord-501, commit
  |                               |
  |<---- Response lost -----------|
  |                               |
  | Timeout: outcome unknown      |
```

A timeout does not mean the server did nothing. Retrying immediately can create an extra order, while not retrying can cause the client to miss an existing order.

Do not automatically retry every POST just because of a timeout, connection error, or 5xx status. Clients need a deduplication contract or a reliable way to look up the outcome of the original intent.

## 6. Deduplication contract with Idempotency-Key

A common choice for sensitive operations is for the API to specify an `Idempotency-Key` header. Details such as key scope, retention window, and result replay must be stated in the API contract; do not treat this header as an automatic guarantee of HTTP or Spring.

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-submit-7d7c2a

{
  "items": [
    { "productId": "prd-101", "quantity": 2 }
  ],
  "shippingAddress": "12 Nguyen Trai, TP. Ho Chi Minh"
}
```

Example of a concrete contract:

| Scenario | Specified handling |
| --- | --- |
| Key has not appeared within caller and endpoint scope | Accept and process a new intent |
| Same key, same data, first request already completed | Return the stored result; do not create another order |
| Same key, different data | Reject with `409 Conflict` and error code `IDEMPOTENCY_KEY_REUSED` |
| Same key, first request still processing | Return `409 Conflict` with code `REQUEST_IN_PROGRESS`; guide when to retry |
| Key retention window expired | Replaying old result is no longer guaranteed; client needs a documented reconciliation path |

The error codes in the table are choices of the example API. Another API may choose a different contract, provided it is clear enough that clients do not have to guess.

### 6.1. What the server must implement

A reliable design requires:

1. Authenticating and authorizing the caller, and defining key scope, such as by tenant, caller, and operation type.
2. Binding the key to a fingerprint of business-significant data, including the target resource when applicable. Define how two payloads are deemed equivalent; hashing raw JSON strings will treat different property ordering as different data.
3. Reserving the key via an atomic operation or unique constraint so two concurrent requests cannot both pass the check.
4. Linking the order creation result with key processing state via a consistent mechanism. Avoid creating an order while losing the tracking record of that execution if the process stops.
5. Storing enough information to replay the response per contract, such as status code, `Location`, and body.
6. Defining retention duration, in-progress handling, and crash-recovery behavior.

If the same database manages orders and key records, transactions and unique constraints can form a key part of the solution. If the operation calls an external payment gateway or emits events, a local transaction does not automatically cover external services; corresponding coordination and deduplication mechanisms are needed at that step.

An in-memory `Map` in a single instance is insufficient in a multi-instance system or across restarts. Nor should you claim "exactly-once" business execution simply for adding a header to a controller.

### 6.2. Client responsibilities

The client generates a key when starting a business intent and keeps the same key across retries of that exact intent. A genuinely new order must use a new key.

If each retry generates a different key, the server sees new intents. If one key is reused forever across multiple purchases, the server cannot distinguish user requests properly.

Deduplication does not replace authorization. When replaying a result, the server must still ensure the caller is permitted to view that data, especially in multi-tenant systems.

## 7. Clear request and response contracts

### 7.1. Media types and data

For JSON endpoints:

- `Content-Type: application/json` describes the content type the client is sending.
- `Accept: application/json` indicates the client expects a JSON representation.
- Input schemas should specify required fields, quantity/length bounds, and handling of unsupported fields.
- Output schemas should distinguish business statuses and server-computed values.

Do not use GET with a body as a substitute for every complex processing operation. If choosing POST for a query because input data is large or structurally complex, document clearly that it is a query processor, any side effects, and limitations regarding caching or retries.

### 7.2. Structured errors

For example, the API chooses to represent errors as Problem Details using `application/problem+json`:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Cannot cancel order",
  "status": 409,
  "detail": "The order has already been delivered and cannot be cancelled via this flow.",
  "instance": "/orders/ord-501/cancellations",
  "code": "ORDER_ALREADY_DELIVERED"
}
```

`code` is an extension field of the example API, allowing clients to handle errors reliably without parsing prose in `detail`. Do not return stack traces, database connection details, or sensitive data in error messages.

### 7.3. Caching must be intentionally designed

Do not assume POST responses will be cached and reused like GET. Caching POST responses has its own specific conditions and limits, and cache support varies.

In the order example containing personal data, `Cache-Control: no-store` states not to store the response. If you want clients to re-read the resource with controlled caching policies, design a GET endpoint on the resource URI with appropriate headers. Caching is not a duplicate-order prevention mechanism.

### 7.4. What to document in OpenAPI

The OpenAPI contract for `POST /orders` should document at least:

- Required `requestBody`, media type, and order creation schema.
- Authentication scheme, endpoint call permissions, and how ownership is determined.
- Success response: status code, body schema, `Location` header.
- Structured errors, especially validation errors, permission errors, and conflicts.
- Deduplication header if supported, key scope, lifetime, and replay or rejection cases.
- Business limits such as max line items, quantity per line, and pricing rules.

Request/response examples must match the schema. Documenting 201 while code always returns 200 misleads generated clients and contract tests.

## 8. Illustrating the HTTP boundary in Java/Spring

The code below illustrates the controller and the contract between controller and service. This is part of a Spring MVC application with Bean Validation; `OrderService`, persistence, security configuration, and error mapping must be implemented in a real application.

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;
import java.net.URI;
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderResponse created = orderService.create(request);

        URI location = ServletUriComponentsBuilder
            .fromCurrentRequestUri()
            .pathSegment(created.id())
            .build()
            .toUri();

        return ResponseEntity.created(location).body(created);
    }

    public record CreateOrderRequest(
        @NotEmpty
        @Size(max = 100)
        List<@NotNull @Valid OrderLineRequest> items,

        @NotBlank
        @Size(max = 500)
        String shippingAddress
    ) {}

    public record OrderLineRequest(
        @NotBlank String productId,
        @NotNull @Min(1) @Max(100) Integer quantity
    ) {}

    public record OrderResponse(
        String id,
        String status,
        BigDecimal total,
        String currency
    ) {}

    public interface OrderService {
        OrderResponse create(CreateOrderRequest request);
    }
}
```

Key decisions in the example:

- The controller accepts a creation DTO, not an entity that lets clients modify arbitrary fields.
- `@Valid` triggers input validation when the application has appropriate Bean Validation components.
- `Integer` combined with `@NotNull` distinguishes a missing quantity from a sent numeric value; `@Min` and `@Max` constrain quantity.
- `@NotNull` on list elements prevents `null` line items; `@Valid` validates each line item.
- `ResponseEntity.created(location)` returns 201 with the `Location` header.
- The service must finish the resource creation promised by the contract before the controller returns 201. Enqueuing a request is not enough to claim an order was created successfully if the order can still be rejected afterward.

Structural validations cannot check every business condition. The service must still verify product existence, ordering permissions, availability status, prices, and inventory per system rules. Data constraints and transactions handle concurrency that controller validation cannot solve.

This example does not yet implement `Idempotency-Key`. If added, the key and caller identity must flow into business processing with atomic reservation and result storage as described earlier; merely adding a `@RequestHeader` parameter is not enough.

In deployments behind a reverse proxy, the absolute URI built from the request must reflect the API's public address accurately. Only use forwarded headers from trusted infrastructure configured for the deployment environment, preventing clients from arbitrarily controlling the host in `Location`.

## 9. Testing POST endpoint behavior

API tests must verify business effects and the HTTP contract, not just that a controller returns a status number.

| Group | Scenario | What to verify |
| --- | --- | --- |
| Creation | Valid request | Returns 201; exactly one order created; ID and response data valid |
| URI | Follow `Location` after creation | Authorized GET in same context returns the newly created order |
| Data | Malformed JSON, missing `items`, quantity 0, `null` line item | Returns error per contract; no order created |
| Media type | Send unsupported content type | Returns 415 per contract |
| Authentication | Call unauthenticated | Returns 401 with challenge matching auth scheme |
| Authorization | Caller lacks permission to act or access resource | Returns error per policy, typically 403 or 404 when hiding existence |
| Server-managed fields | Client also sends `status` or total amount | Client cannot control out-of-contract fields; reject or ignore per published policy |
| Conflict | Cancel ineligible order | Returns 409 and stable error code; order state not improperly changed |
| Deduplication | Resend same key and data after success | Does not create another order; replays result per contract |
| Concurrency | Two requests with same key arrive concurrently | Order-creation effect executes only once; other request handled per contract |
| Key misuse | Same key with different body | Returns key-reuse error; does not create a second order |
| Background work | Receive 202 then track job | Final status reflects actual success or failure |

For deduplication flows, write integration tests using the application's real persistence mechanism. Mocking a service to always return the same ID does not prove concurrency constraints or failure recovery work correctly.

## 10. Common design mistakes

### "POST always returns 201"

POST can return a processing result, no content, acceptance for background work, or a redirect to the result. Choose the status code based on what actually happened and the published contract.

### "Identical JSON means the server should know it is a retry"

Two valid orders can have identical contents. An explicit intent identifier or business constraint is required to distinguish a retry from a new request.

### "Request received means order placed successfully"

Accepting a request, creating an order, and succeeding at payment are distinct milestones. Responses and resource states must reflect the exact milestone the system has reached.

### "Having @PostMapping is a sufficient REST contract"

The annotation only maps method and path. The contract also encompasses schemas, states, resource URIs, errors, permissions, limits, and retry behavior.

### "POST hides data so it is more secure"

Putting data in the body does not create security by itself. The API still needs HTTPS, authentication, authorization, request size limits, and logging policies that avoid exposing sensitive data.

## 11. Practice exercise

Design `POST /orders` for an e-commerce system with these requirements:

1. Accept a product list, quantities, and shipping address; do not let clients decide prices or payment status.
2. Create the order in `PENDING` status, returning 201, `Location`, and a minimal order representation.
3. Specify at least one validation error, one permission error, and one conflict error with concrete HTTP status codes and error bodies.
4. Add a deduplication contract specifying how two concurrent requests with the same key and expired keys are handled.
5. Write test cases proving that retrying the same intent does not generate extra orders and another user cannot read that key's result.

Next, also design `POST /report-jobs` returning 202. Specify what has completed at response time and how clients later distinguish task success from failure.

A satisfactory design must explain three points: what the target resource is being asked to do, what the response confirms has happened, and what the client is permitted to do when the outcome of a previous send is unknown.
