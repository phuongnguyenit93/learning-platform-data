# Choosing GET, HEAD, POST, PUT, PATCH, and DELETE According to the Contract

When writing an HTTP client, choosing the HTTP method is not just picking `.get()` or `.post()`. The method determines the **intended request semantics**, cacheability, safety when retrying after a timeout, and how intermediaries such as proxies or API gateways handle the traffic. Choosing the wrong method can cause duplicate orders, overwrite someone else's changes, or trigger a state-changing operation through a link automatically fetched by a system.

This lesson belongs to the **HTTP Requests** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The scope is designing reliable HTTP clients for service-integration applications, covering URIs, headers, methods, and responses through authentication, timeouts, retries, connection management, observability, and testing abnormal network conditions. The content is illustrated with **JDK `HttpClient`, Spring `RestClient`, and `WebClient`**. The core focus is a single principle: **the API contract decides what the client must send; HTTP semantics help verify whether that contract is sound and safe.**

## 1. Quick Map of the Six Methods

| Method | Purpose According to HTTP Semantics | Safe? | Idempotent? | Common Responses |
| --- | --- | --- | --- | --- |
| **GET** | Requests a current representation of the resource identified by the URI | **Yes** | **Yes** | `200 OK`, `206 Partial Content`, `304 Not Modified` |
| **HEAD** | Same information-retrieval semantics as GET, but **without a response body** | **Yes** | **Yes** | `200 OK`, `304 Not Modified` |
| **POST** | Requests the target resource to **process the enclosed data** according to the resource's own rules | No | **Not guaranteed** | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` |
| **PUT** | Creates or replaces the **state of the target resource** with the request representation | No | **Yes** | `201 Created`, `200 OK`, `204 No Content` |
| **PATCH** | Applies the set of changes described in a **patch document** to the target resource | No | **Not guaranteed** | `200 OK`, `204 No Content` |
| **DELETE** | Requests removing the association between the target URI and its current functionality/resource | No | **Yes** | `200 OK`, `202 Accepted`, `204 No Content` |

**Safe** (safe under HTTP semantics) means the client **does not request** a server state change as the primary effect of the request. The server may still write logs, metrics, hit counters, or perform technical side effects. You must not turn `GET /orders/42/cancel` into an order cancellation command and assume the request is safe just because it uses GET.

**Idempotent** means the *intended effect on the server of multiple identical requests* is equivalent to the effect of a single request. This does **not** mean the status code, body, ETag, or logs must be identical on every call. `PUT` and `DELETE` are idempotent under HTTP semantics, but they are not safe because they request state changes.

**Cacheable** is a separate property: `GET` and `HEAD` can be cached according to HTTP caching rules, whereas `POST` is cacheable only under specific conditions permitted by the protocol and response. Do not infer "idempotent means definitely cacheable" or "POST can never be cached." Actual caching behavior also depends on `Cache-Control`, `Vary`, authentication, response status, and cache configuration.

> **Decision rule:** First read the API contract/OpenAPI and provider documentation to know the exact method, URI, request body, headers, and statuses. Then cross-check against HTTP semantics to spot risks around retries, caching, security, and compatibility.

## 2. Choosing a Method by Business Operation

```mermaid
flowchart TD
    A["Task to perform"] --> B{"Read-only request?"}
    B -->|Yes| C{"Need metadata/headers only?"}
    C -->|Yes| HEAD["HEAD"]
    C -->|No| GET["GET"]
    B -->|No| D{"Requesting resource deletion?"}
    D -->|Yes| DEL["DELETE"]
    D -->|No| E{"Replace the entire representation<br/>at a known URI?"}
    E -->|Yes| PUT["PUT"]
    E -->|No| F{"Apply a patch document<br/>in a supported format?"}
    F -->|Yes| PATCH["PATCH"]
    F -->|No| POST["POST: create new or<br/>API-specific operation"]
```

The diagram is a **design guide when building APIs**, not a rule to pick a method regardless of the contract. For example, a partner API might only provide `POST /orders/{id}/cancel` to cancel an order; the client must use POST as specified in the contract and handle idempotency, rather than changing it to DELETE on its own.

| Need | Example Request | Questions to Confirm in the Contract |
| --- | --- | --- |
| Fetch an order | `GET /orders/42` | What does `404` mean? Is there an ETag/cache? |
| Inspect file metadata | `HEAD /files/report.pdf` | Does the server support HEAD and which headers does it return? |
| Create an order with a server-assigned ID | `POST /orders` | Is there an `Idempotency-Key`? Where is the `Location` of the new resource? |
| Write a full representation at a known ID | `PUT /profiles/42` | Is creation allowed? Will omitted fields be deleted or defaulted? |
| Modify one attribute | `PATCH /orders/42` | Does it use JSON Patch or JSON Merge Patch? Is `If-Match` required? |
| Delete a record | `DELETE /drafts/42` | Soft or hard delete? Is `404` after deletion acceptable? |
| Trigger an action that does not fit CRUD | `POST /payments/42/refund` | How to prevent double refunds on timeout? |

**Do not choose the method from the action name in source code.** A Java method named `updateOrder` is not enough to tell whether to use PUT, PATCH, or POST. You must understand the API's resource model and the effect of the request.

## 3. GET and HEAD: Retrieving Data and Metadata

### GET: Retrieving a Resource Representation

```http
GET /v1/orders/42?include=items HTTP/1.1
Host: api.partner.example
Accept: application/json
Authorization: Bearer <access-token>
```

A valid response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v7"
Cache-Control: private, max-age=30

{"id":"42","status":"PAID","items":[{"sku":"A1","quantity":1}]}
```

GET has read semantics, making it suitable for retrieving a single resource, lists, filtering, or pagination if the contract defines them via query parameters. GET is usually the first choice when a query can be expressed in the URI and the operation is read-only.

If a stored ETag is available, the client can perform a conditional check:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.partner.example
If-None-Match: "order-42-v7"
```

If the representation matches the `If-None-Match` condition, the server may return `304 Not Modified`. This is **not an error response**; the client can reuse the cached representation if a matching cache entry exists. A `304` response has no response body.

GET **should not** be used to change business state such as approving payments, deleting records, or sending emails. Link previews, crawlers, prefetchers, and caches may automatically issue GET requests; if GET causes business side effects, the system becomes hard to control.

### HEAD: Querying Metadata Without Downloading the Response Body

```http
HEAD /v1/files/report.pdf HTTP/1.1
Host: api.partner.example
```

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 843210
ETag: "report-v3"
Last-Modified: Tue, 10 Nov 2026 08:30:00 GMT
```

HEAD has the same semantics as GET, but the server **must not send a response body**. When implemented properly, most headers match GET; some headers that depend on generating the body may be omitted per HTTP rules. For example, having `Content-Length` in HEAD **does not mean the server sends a body**; this value may describe the body size of the corresponding GET response.

HEAD is useful for checking existence, `Content-Type`, ETag, `Last-Modified`, or file size information without downloading the content. However, there is **no guarantee** that every partner API supports HEAD. If the server returns `405 Method Not Allowed`, check `Allow` and the API documentation; do not assume HEAD always works just because GET does.

### Why Should You Not Send a Body in GET or HEAD?

A request body in GET and HEAD **has no generally defined semantics** in HTTP and cannot be used to alter the meaning of the target resource universally. Some servers, clients, gateways, or proxies may reject or inconsistently handle GET requests carrying a body. If an API requires large filters, consider a POST search endpoint per the contract instead of adding a body to GET on your own.

## 4. POST: Sending Data for the Target Resource to Process

POST has a broader scope than "creating a record." The target resource can use the submitted data to:

- Create a new resource with a server-assigned ID, e.g., `POST /orders`.
- Trigger a business action, e.g., `POST /orders/42/cancel`.
- Handle complex searches via the body when specified by the API, e.g., `POST /orders/search`.
- Accept an asynchronous job, e.g., `POST /exports` and return a task ID.

Order creation example:

```http
POST /v1/orders HTTP/1.1
Host: api.partner.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: 94b58e7a-2f0c-45ea-a5e0-39e47424fd69

{"customerId":"c-7","items":[{"sku":"A1","quantity":1}]}
```

The server may return:

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json

{"id":"42","status":"NEW"}
```

`201 Created` typically indicates one or more resources were created; `Location` can identify the primary newly created resource. `200 OK` fits when POST returns a processing result, `202 Accepted` when it has been accepted but is not yet complete, and `204 No Content` when processing succeeds with no response body.

### POST and the Request Resend Problem

POST is **not idempotent by default**. If a client sends `POST /payments`, the server executes the payment, and the response is lost over the network, **the client cannot know** from the timeout alone that the transaction did not occur. Uncontrolled retries can charge twice.

Some APIs support `Idempotency-Key`. In that case, the same business intent must use the **same key** and the same payload according to the partner's conditions; the key only works if the server side **implements duplicate-prevention logic**. You must verify the key scope, retention window, how different payloads with the same key are handled, transient errors, and replayed results. This header does not automatically make every POST idempotent.

For APIs without an idempotency mechanism, the client may need its own request ID and a lookup/reconciliation API, or mark the state as **indeterminate** for business handling. Do not automatically retry POST just because you encounter `503` or a timeout.

## 5. PUT: Replacing State at a Known URI

PUT requests the server to create or replace the state of the **resource identified by the request URI** with the enclosed representation, rather than merely "editing a few fields."

```http
PUT /v1/profiles/42 HTTP/1.1
Host: api.partner.example
Content-Type: application/json
If-Match: "profile-42-v3"

{"id":"42","name":"Lan","email":"lan@example.net","phone":"0900000000"}
```

In this example, the body represents **all attributes required by the PUT contract**. If `phone` is omitted because the client only wants to change `name`, the API might interpret that as deleting `phone` or resetting it to default. This is why PUT should not be used in place of PATCH when you only have partial update data, unless the provider's PUT contract defines different behavior.

PUT is idempotent in its intended effect: sending the same representation to the same resource multiple times yields the **same desired final state**, assuming no concurrent changes or additional conditions. The first response may be `201 Created` when the URI does not yet exist; subsequent calls may return `200 OK` or `204 No Content`. HTTP status codes do not need to be identical for the method to remain idempotent.

### PUT and Resource Creation

PUT can create a resource at the target URI when the server permits it. For example, if the client knows `/profiles/42` in advance, PUT can be used to initialize this profile. However, **creation permissions, URI structure, body requirements, and status codes** must be checked in the contract. If the server only allows updating existing objects, a PUT to a nonexistent ID may be rejected.

If the contract supports creating **only when it does not yet exist**, `If-None-Match: *` can be used:

```http
PUT /v1/profiles/42 HTTP/1.1
Host: api.partner.example
If-None-Match: *
Content-Type: application/json

{"id":"42","name":"Lan","email":"lan@example.net"}
```

This condition requires that no current representation matches; if the resource already exists, a server enforcing preconditions may return `412 Precondition Failed`. Not every API supports conditional requests or allows PUT to create resources.

### Preventing Overwrites with `If-Match`

Two clients both read profile version 3. Client A updates it to version 4. If Client B proceeds to PUT all the data it read at version 3, A's change may be overwritten.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Profile API
    A->>S: GET /profiles/42
    S-->>A: 200, ETag "v3"
    B->>S: GET /profiles/42
    S-->>B: 200, ETag "v3"
    A->>S: PUT + If-Match "v3"
    S-->>A: 204, state "v4"
    B->>S: PUT + If-Match "v3"
    S-->>B: 412 Precondition Failed
```

`If-Match` with a **strong ETag** supports optimistic concurrency when the server properly enforces the condition. `412` means the precondition was not met; the client must reload the state, resolve the conflict, and decide whether to perform a new update. Do not drop `If-Match` and retry just to "make it succeed." The server may use `428 Precondition Required` when it requires the client to send a condition, or `409 Conflict` for a business-state conflict.

**Note:** Using `If-Match` is also important with PATCH and DELETE if the API provides this mechanism. PUT's idempotency **does not by itself prevent lost updates** between clients sending different data.

## 6. PATCH: Sending a Set of Changes Instead of the Full Representation

PATCH requests applying a **patch document** to the target resource. The meaning of the body is determined not just by the PATCH method, but also by the **media type** in `Content-Type` and the endpoint contract.

### JSON Merge Patch

Example using `application/merge-patch+json`:

```http
PATCH /v1/profiles/42 HTTP/1.1
Host: api.partner.example
Content-Type: application/merge-patch+json
If-Match: "profile-42-v4"

{"phone":"0911111111"}
```

Under JSON Merge Patch semantics, omitted fields are typically preserved; a `null` value for an object member typically indicates **deleting that member**, rather than assigning JSON null as a regular value. For example:

```json
{"phone":null}
```

If the API needs to distinguish between "delete field" and "field holding a null value," a more suitable format or contract must be chosen; do not infer `null` from standard JSON semantics.

### JSON Patch

Example using `application/json-patch+json`:

```http
PATCH /v1/profiles/42 HTTP/1.1
Host: api.partner.example
Content-Type: application/json-patch+json
If-Match: "profile-42-v4"

[
  {"op":"test","path":"/name","value":"Lan"},
  {"op":"replace","path":"/phone","value":"0911111111"}
]
```

JSON Patch describes operations such as `add`, `remove`, `replace`, `move`, `copy`, and `test` over JSON Pointer paths. `test` can detect when a condition no longer holds; `If-Match` protects resource state at the HTTP level. The two mechanisms can complement each other when the contract allows.

**PATCH is not idempotent by default.** For example, a JSON Patch with `{"op":"add","path":"/tags/-","value":"urgent"}` may append an element to the end of an array on every execution. A patch overwriting a specific value can be designed to have an idempotent effect, but preconditions, server behavior, and actual responses still need to be evaluated.

For a PATCH request containing multiple operations, the server must apply the patch changes **atomically** per PATCH semantics: do not expose an intermediate state of a partially applied patch. The client must test syntax errors, nonexistent paths, conflicts, preconditions, and retry behavior.

**Do not confuse:** `PATCH` does not mean any arbitrary JSON body will automatically be merged. If the server only supports `application/json-patch+json` and the client sends an object like `{"phone":"..."}`, the server may return `415 Unsupported Media Type` or a validation error. `Accept-Patch` can be used when the server advertises accepted PATCH formats.

## 7. DELETE: Requesting Resource Removal

```http
DELETE /v1/drafts/42 HTTP/1.1
Host: api.partner.example
Authorization: Bearer <access-token>
If-Match: "draft-42-v2"
```

DELETE requests the server to remove the current association of the resource identified by the URI. The server may implement hard deletion, soft deletion, or another workflow; that detail belongs to the business contract. Responses may be:

- `204 No Content`: operation completed, no response body.
- `200 OK`: operation completed and returns a status/result description.
- `202 Accepted`: request accepted, though processing may continue asynchronously.

DELETE is **idempotent in its effect**. After a successful DELETE, another DELETE may return `404 Not Found` instead of `204` while still satisfying idempotent semantics: the resource is still no longer in its originally identified state. Therefore, tests should not require "two DELETE calls must return the exact same status code."

In integration, also ask: does deletion cascade to other resources? Is there a recovery window? Is `If-Match` supported to avoid deleting a version modified by someone else? Some APIs treat deletion as a soft delete and may allow restoration; the client must read the contract to determine the actual consequences.

A DELETE request body **has no standardized general semantics** across all HTTP endpoints. If a partner API places deletion conditions in the body, verify that the client, gateway, and origin all support it; typically, identifying the target and conditions via URI/headers provides better compatibility.

## 8. Factors Governing Retries After Network Failures

The method is an important input for retries, but **not the only criterion**. The client must also consider the network outcome, contract idempotency, request state, time limits, and any active retry layers.

| Condition | Recommended Handling |
| --- | --- |
| `GET`/`HEAD` encounters a connection error, transient `502`/`503`/`504` | May perform bounded retries if aligned with SLA and contract; use backoff and jitter |
| `PUT`/`DELETE` times out after sending | May consider retrying if idempotency is truly guaranteed, while handling `If-Match`/concurrent state |
| `PATCH` or `POST` times out before a response arrives | **Do not auto-retry** unless idempotency, deduplication, or a reconciliation flow is guaranteed |
| Server returns `429 Too Many Requests` | Apply rate limiting and `Retry-After` when appropriate; retries must respect business safety |
| `400`, `401`, `403`, `404`, or permanent validation errors | Do not blindly retry the exact same request; fix the data, credentials, or logic |
| `409 Conflict`, `412 Precondition Failed`, `428 Precondition Required` | Resolve conflict/precondition per the contract; do not disable conditions to force success |

**Distinguish between having a response and having no response:** `503` is an HTTP response with a status code; timeouts, TLS failures, DNS errors, or connection resets can occur **before any valid HTTP response is received**. On a timeout, the request may already have been processed by the server. For non-idempotent POST/PATCH, the final state may be **indeterminate** and must be handled responsibly by business logic.

### Example Risk of Stacked Retries

```mermaid
flowchart LR
    A["Application retries<br/>up to 3 calls"] --> B["SDK retries<br/>up to 3 HTTP requests / call"]
    B --> C["Payment API"]
    C --> D["May receive up to 9 requests<br/>for one intent"]
```

If both the SDK and the application allow up to three attempts, **nine HTTP requests** can be generated for a single operation. You must clarify whether "three retries" means three **additional attempts** or three **total attempts**, and test using a stub that counts actual requests reaching the server. Relying solely on how many times a Java method is invoked is not enough.

### Idempotency Does Not Replace Deadlines

Even safe GET requests impose load on the network and server. Retries must have a bounded attempt count, a total time limit, wait intervals with jitter, and the ability to stop early once the business deadline expires. Connection timeout, response timeout, and total deadline are not the same concept; these values depend on the API of the HTTP library in use.

## 9. Using JDK `HttpClient` with the Six Methods

JDK `HttpClient` (Java 11+) provides `GET()`, `POST(...)`, `PUT(...)`, `DELETE()`, and `method(...)` for other cases such as HEAD and PATCH. The example below focuses on **how to build requests**; the URIs, token, and JSON are illustrative data, not real endpoints.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class MethodExamples {
    // Reuse the client for connection management; do not create a new client
    // for every request in a real application.
    private static final HttpClient HTTP = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

    static void demo(String accessToken) throws Exception {
        URI orderUri = URI.create(
            "https://api.partner.example/v1/orders/42");
        URI ordersUri = URI.create(
            "https://api.partner.example/v1/orders");

        HttpRequest get = HttpRequest.newBuilder(orderUri)
            .timeout(Duration.ofSeconds(4))
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + accessToken)
            .GET()
            .build();

        HttpRequest head = HttpRequest.newBuilder(orderUri)
            .timeout(Duration.ofSeconds(4))
            .header("Authorization", "Bearer " + accessToken)
            .method("HEAD", HttpRequest.BodyPublishers.noBody())
            .build();

        HttpRequest post = HttpRequest.newBuilder(ordersUri)
            .timeout(Duration.ofSeconds(4))
            .header("Authorization", "Bearer " + accessToken)
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", "request-unique-per-intent")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"customerId\":\"c-7\",\"items\":[]}"))
            .build();

        // This is a full representation per the API's assumed contract.
        HttpRequest put = HttpRequest.newBuilder(orderUri)
            .timeout(Duration.ofSeconds(4))
            .header("Authorization", "Bearer " + accessToken)
            .header("Content-Type", "application/json")
            .header("If-Match", "\"order-42-v7\"")
            .PUT(HttpRequest.BodyPublishers.ofString(
                "{\"id\":\"42\",\"status\":\"PAID\",\"note\":\"priority\"}"))
            .build();

        HttpRequest patch = HttpRequest.newBuilder(orderUri)
            .timeout(Duration.ofSeconds(4))
            .header("Authorization", "Bearer " + accessToken)
            .header("Content-Type", "application/merge-patch+json")
            .header("If-Match", "\"order-42-v7\"")
            .method("PATCH", HttpRequest.BodyPublishers.ofString(
                "{\"note\":\"urgent\"}"))
            .build();

        HttpRequest delete = HttpRequest.newBuilder(orderUri)
            .timeout(Duration.ofSeconds(4))
            .header("Authorization", "Bearer " + accessToken)
            .header("If-Match", "\"order-42-v7\"")
            .DELETE()
            .build();

        // Only execute GET for illustration; do not send POST/PUT/PATCH/
        // DELETE to a real service without valid data/contract.
        HttpResponse<String> response = HTTP.send(
            get, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();
        if (status == 200) {
            String json = response.body(); // Parse JSON per the real DTO.
        } else {
            // Classify statuses per contract, including 4xx/5xx;
            // this GET did not send If-None-Match, so 304 is unexpected.
            throw new IllegalStateException("HTTP " + status);
        }
    }
}
```

**Points to note when applying:**

1. Creating an `HttpRequest` object does not send the request yet. `HTTP.send(...)` or `sendAsync(...)` performs the actual I/O.
2. The example only sends GET; the `post`, `put`, `patch`, and `delete` variables demonstrate how to configure them. In production code, only construct a request when the business logic intends to use it, and obtain valid tokens through a credential management system.
3. JDK `HttpClient` does not automatically convert `404`/`503` into business exceptions; `send` can return an `HttpResponse` with that status. Connection, TLS, or timeout failures are reported via exceptions.
4. `BodyPublishers.ofString(...)` uses UTF-8 by default in the JDK; an API may require a specific charset or media type. Do not assume the body is compliant just because the JSON is valid.
5. `HttpRequest.timeout` bounds request duration per the JDK mechanism, whereas `connectTimeout` governs connection establishment. Timeouts also **do not automatically guarantee safe retries**.
6. When sending HEAD, use a body-discarding handler and read headers, e.g., `HTTP.send(head, HttpResponse.BodyHandlers.discarding())`; do not expect a response body.

## 10. Using Spring `RestClient` and `WebClient`

In Spring, fluent APIs express methods clearly, making it straightforward to attach bodies, headers, and handle responses. The examples below assume an `OrderDto` and matching contract payload already exist, and that HTTP transport, timeouts, JSON codecs, and credentials are configured.

### `RestClient` for Synchronous Flows

```java
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

OrderDto order = restClient.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .body(OrderDto.class);

ResponseEntity<OrderDto> created = restClient.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .header("Idempotency-Key", idempotencyKey)
    .body(createOrderRequest)
    .retrieve()
    .toEntity(OrderDto.class);

ResponseEntity<Void> patched = restClient.patch()
    .uri("/v1/orders/{id}", "42")
    .contentType(MediaType.parseMediaType("application/merge-patch+json"))
    .header("If-Match", etagFromPreviousGet)
    .body(Map.of("note", "urgent"))
    .retrieve()
    .toBodilessEntity();
```

`RestClient` also provides `head()`, `put()`, and `delete()`. By default, `retrieve()` throws errors on `4xx`/`5xx` statuses; the application should handle `404`, `409`, `412`, `429`, and `503` according to the contract, rather than applying the same retry branch to every exception. The snippet assumes `idempotencyKey` was generated for **a single business intent** and `etagFromPreviousGet` is the quoted ETag returned by the server.

### `WebClient` for Reactive Flows

```java
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

Mono<OrderDto> orderResult = webClient.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .bodyToMono(OrderDto.class);

Mono<ResponseEntity<Void>> patchResult = webClient.patch()
    .uri("/v1/orders/{id}", "42")
    .contentType(MediaType.parseMediaType("application/merge-patch+json"))
    .header("If-Match", etagFromPreviousGet)
    .bodyValue(Map.of("note", "urgent"))
    .retrieve()
    .toBodilessEntity();
```

With `WebClient`, obtaining a `Mono` does not mean the request has executed; execution occurs upon subscription. Do not call `.block()` arbitrarily on a reactive event-loop thread. With both Spring clients, **the choice of HTTP method does not determine automatic retries**: if retries exist via an SDK, filter, Reactor operator, or gateway, inspect the final request count reaching the backend.

### Do Not Change the Method to "Bypass an Error"

If an endpoint advertises PUT but the client sends POST because it is easier to build the body, the gateway/server may return `405 Method Not Allowed`. A `405` response typically includes an `Allow` header indicating the methods supported by the origin on that resource. Read the API contract and fix the request accurately; do not switch to another method automatically. Some environments restrict methods or use method override under a custom protocol; only apply that when published by the provider and tested across all network layers.

## 11. Practice Handling Status Codes by Method

Status codes do not just indicate success or failure—they describe the outcome of a **specific operation**:

| Status | When Notable | How the Client Should Interpret It |
| --- | --- | --- |
| `200 OK` | GET with body, POST returning a result, PUT/PATCH/DELETE possibly returning a body | Read the body using the proper media type if allowed by the contract |
| `201 Created` | POST or PUT creating a new resource | Check `Location`/body per the contract to find the resource's URI |
| `202 Accepted` | POST/DELETE or asynchronously processed operation | Not necessarily finished yet; poll a job/status endpoint if available |
| `204 No Content` | PUT/PATCH/DELETE completed without returning a body | Do not attempt to parse JSON from an empty body |
| `206 Partial Content` | GET with a valid Range | Process byte ranges and related headers if downloading in parts |
| `304 Not Modified` | Conditional GET/HEAD | Use the matching cached copy; do not treat as a new JSON body |
| `400 Bad Request` | Invalid method/body/query/validation | Fix the request before calling again |
| `401 Unauthorized` / `403 Forbidden` | Missing/invalid authentication or insufficient permissions | Check credentials/permissions; avoid infinite retry loops |
| `404 Not Found` | No current resource at the URI | Do not automatically conclude that a DELETE's effect failed |
| `405 Method Not Allowed` | Resource does not accept the method | Check `Allow` and the API contract |
| `409 Conflict` | Business state conflict | Resolve the conflict; do not retry as-is |
| `412 Precondition Failed` | `If-Match`/`If-None-Match` no longer holds | Reload, compare, and decide on a new update |
| `415 Unsupported Media Type` | Body Content-Type is not supported by the API | Switch to the exact patch/document format per the contract |
| `428 Precondition Required` | Server requires a conditional request | Add a valid precondition after fetching the ETag/state |
| `429 Too Many Requests` | Quota/rate limit exceeded | Respect `Retry-After` and budget if retryable |
| `502`/`503`/`504` | Temporary gateway/upstream failure | Classify network errors, retry conditionally, and monitor downstream |

Never assume "every successful response has a body" or "every error is `5xx`." For `HEAD` and `204`, a body is prohibited/absent by response semantics. For `202`, acceptance does not mean the business outcome is complete.

## 12. Security, Authentication, and Observability

### Authentication and Authorization

The server must enforce authorization on **every method**, including GET and HEAD for private resources. POST/PUT/PATCH/DELETE mutate state, so they especially require authorization, validation, and protection against unintended duplicate execution. Do not pass Bearer tokens/API keys in the URI if a supported header can be used; logs and traces very easily record URIs.

Safe methods help reduce unintended side effects, but they **do not replace authorization checks** or CSRF protections appropriate for the credential type and web architecture. A gateway can block methods, enforce quotas, or terminate TLS, yet the client must still send requests conforming to the contract.

### Telemetry and Error Control

Measure at least the method, route template (replacing IDs with `{id}`), target partner, status if received, latency, I/O error type, retry count, and trace/correlation ID. Avoid logging tokens, sensitive bodies, and queries containing PII. Distinguish between:

- **HTTP errors with a response:** e.g., `409`, `412`, `429`, `503`.
- **No complete HTTP response:** DNS errors, TLS handshake failures, timeouts, connection refused/reset.

When a client uses a connection pool or HTTP/2 multiplexing, requests across multiple methods may share the transport, yet the retry semantics and business ordering of each operation remain independent. Do not assume responses arrive in the exact order requests were sent.

## 13. Testing Contracts and Abnormal Network Conditions

With WireMock, MockWebServer, or an equivalent HTTP stub, verify the **actual method sent, path, headers, body, and request count**. Tests that only mock Java methods in an adapter will not catch the application sending the wrong HTTP method or switching JSON to another media type.

| Test Case | What to Verify |
| --- | --- |
| `GET /orders/42`, `HEAD /orders/42` | GET has a body; HEAD has no body; metadata headers match the contract |
| `GET` with `If-None-Match` | `304` is served via a valid cache entry without parsing a body |
| First `POST /orders` succeeds, response lost | Does not create two orders; uses idempotency key or reconciliation |
| `PUT` same payload twice | Final state equals a single PUT; responses/statuses may differ |
| `PUT` with stale ETag | Server returns `412`; adapter handles conflict without dropping the condition |
| `PATCH` with JSON Merge Patch | Omitted fields stay intact; `null` has the contract's defined meaning |
| `PATCH` with JSON Patch `add /items/-` | Recognized as potentially non-idempotent, restricting retries |
| `DELETE` twice | Final state is deleted; do not require both statuses to be identical |
| `405`/`415` | Client does not automatically switch method/Content-Type against the contract |
| `429` with `Retry-After` | Budget and backoff work properly; only retries safe/contract-allowed operations |
| DNS/TLS/connection reset/slow response | Distinguishes exceptions from status codes; does not assume the server did not process the request |
| Concurrent requests | Pool, timeouts, deadlines, and closing/canceling requests do not exhaust resources |
| Logs/metrics/traces | Records method, template endpoint, retries, errors; does not leak credentials or sensitive payloads |

### Design Exercise

Consider an inventory management API with the following requirements:

1. Fetch product details and the current ETag.
2. Check the size of a user guide document without downloading the whole file.
3. Create a stock receipt with a server-assigned ID; the network may time out.
4. Replace the entire configuration of a warehouse based on the version read.
5. Append an item to the list of storage locations.
6. Delete a draft receipt only if no one else has updated it.

**Hints:**

1. Use **GET**; store the ETag if the API supports caching or conditional updates.
2. Use **HEAD** if the endpoint supports it and provides an appropriate `Content-Length`; no need to download the GET body.
3. Use **POST** per the contract; require an idempotency key or reconciliation workflow, especially when no response is received.
4. Use **PUT** with the full representation and `If-Match` if supported by the server to avoid overwriting concurrent updates.
5. Use **PATCH** with the exact patch media type; if using JSON Patch `add` to the end of an array, do not unconditionally auto-retry.
6. Use **DELETE** with `If-Match` when supported by the API, confirming how to handle `204`, `202`, or `404`.

## 14. Pre-Request Checklist

- [ ] Read the API documentation for **method, URI, query, body, headers, and status codes** for the exact endpoint.
- [ ] Distinguished **safe**, **idempotent**, and **cacheable**; did not infer properties from business method names.
- [ ] Not sending GET/HEAD or DELETE bodies based on personal assumptions when the API has not published support.
- [ ] For POST with side effects, defined idempotency or reconciliation on timeout.
- [ ] For PUT, confirmed replacement semantics and the effect of omitted fields.
- [ ] For PATCH, selected the exact `Content-Type`, patch document, and retry policy.
- [ ] For PUT/PATCH/DELETE needing lost-update protection, checked `ETag`/`If-Match` or an equivalent version mechanism.
- [ ] Handled `200`, `201`, `202`, `204`, `304`, `405`, `409`, `412`, `415`, `429`, and network errors per the contract.
- [ ] Configured timeouts/deadlines and checked retries across **all** layers: client, SDK, and gateway.
- [ ] Tested the actual method sent, body, headers, request count, network failures, and observability without exposing sensitive data.

**Key takeaway:** **GET/HEAD** request reads, **POST** submits data for the resource to process, **PUT** replaces the target resource's state, **PATCH** applies a set of changes, and **DELETE** requests removing the resource. Choose the right method based on the **API contract**, while understanding safety, idempotency, version preconditions, and retry risks when designing a reliable HTTP client.
