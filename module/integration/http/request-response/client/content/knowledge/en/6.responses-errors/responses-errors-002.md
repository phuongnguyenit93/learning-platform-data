# Responses 200, 201, 202, 204 and differences in processing outcomes

> **Chapter:** Responses and Errors  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients in service-integration applications, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network scenarios.  
> **Practical context:** Java JDK `HttpClient`, Spring `RestClient`, and `WebClient`.

## 1. Why does "all 2xx" not tell the whole story about the outcome?

An HTTP call that succeeds at the **protocol layer** does not necessarily carry the same business meaning in every case. Even when receiving a status in the `2xx` group, an HTTP client may need to **read data**, **record a newly created resource**, **track an in-progress job**, or **accept the absence of a response body**.

Consider an order-integration system:

```text
GET    /orders/42       -> 200 OK          Result read
POST   /orders          -> 201 Created     Resource created
POST   /reports         -> 202 Accepted    Request accepted, processing continues
DELETE /orders/42       -> 204 No Content  Processed, no content sent
```

These are **four illustrative scenarios**, not a mandatory rule binding each method to a single status code. Correctness also depends on the endpoint contract and the actual state of the operation.

| Status code | Core HTTP meaning | Processing outcome at response time | Response body | Common client action |
| --- | --- | --- | --- | --- |
| **200 OK** | Request succeeded | Succeeded per method semantics; with GET, usually returns a resource representation | May be present; content depends on method and contract; HEAD sends no body | Read body if the contract specifies one; check type and schema |
| **201 Created** | Request was fulfilled and led to creating at least one new resource | Resource is reported as created; does not imply all downstream distributed steps are done | May or may not be present | Extract resource URI from `Location` if present; handle representation/ID |
| **202 Accepted** | Request accepted for processing | **Not yet complete** or not yet started; final outcome may succeed or fail | May include status description and tracking instructions | Record operation ID and track final outcome per contract; do not treat business work as done |
| **204 No Content** | Server successfully fulfilled the request and has no additional content to send | Operation reported successful, **no representation body sent** | **Must not have a message body** | Rely on status and metadata; do not deserialize JSON from body |

Key takeaway: **`201` confirms resource creation in the HTTP sense, `202` only confirms acceptance for processing, `204` confirms success while returning no content, and `200` expresses success whose meaning varies by method**.

After this lesson, you will be able to:

- Correctly interpret `200`, `201`, `202`, and `204` by method and API contract.
- Handle `Location`, `ETag`, `Retry-After`, and body without false assumptions.
- Design HTTP clients for asynchronous work, polling, timeouts, and idempotency.
- Distinguish HTTP success, business success, and unknown state after network errors.
- Build practical code and test suites with JDK `HttpClient`, Spring `RestClient`, and `WebClient`.

## 2. 200 OK: success, but "success of which operation?"

`200 OK` means the request succeeded. **The response content depends on the HTTP method and the API contract**. Code `200` does not mean "returns a valid JSON object" in every situation.

### 2.1. With GET: typically a resource representation

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v3"
Cache-Control: private, max-age=0

{"id":"42","status":"PAID","amount":125000}
```

The client must inspect `Content-Type`, parse the JSON, validate the structure, and apply business rules. If `200` is returned with an invalid body schema, that is a **contract or data error** from the client's perspective, even though the HTTP status is 200.

For an empty list, an API often returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[]
```

This differs from `404 Not Found` for an identified resource that does not exist. Choosing `200 []`, `204`, or `404` for a specific case must be based on the API design, not guessed simply because a query returned zero records.

### 2.2. With POST or PUT: can be the result of an action

```http
POST /v1/pricing/quote HTTP/1.1
Host: orders.example.test
Content-Type: application/json

{"productId":"P-10","quantity":3}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"total":450000,"currency":"VND"}
```

This is a synchronous POST that returns a price calculation without necessarily creating a new resource. A PUT updating an existing resource can also return `200` with the updated representation.

### 2.3. With HEAD: 200 still carries no body

`HEAD` has semantics close to GET, but the response **contains no message body**, even when the server returns `200`. Headers can describe the representation that a corresponding GET would return.

```http
HEAD /v1/orders/42 HTTP/1.1
Host: orders.example.test
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v3"
```

Therefore, the claim "200 always has a JSON body" is false. If a client reuses the same JSON decoder for HEAD and GET without checking the method, it may throw unnecessary decoding errors.

### 2.4. Does 200 mean the business operation is finished?

For a synchronous endpoint reporting "payment completed," `200` can represent the final result **if the contract defines it that way**. However, a job-tracking endpoint can easily return:

```http
GET /v1/operations/op-123 HTTP/1.1
Host: jobs.example.test
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"operationId":"op-123","state":"RUNNING"}
```

Here, **GET on the status resource succeeded**, while the *job* is still running. You must not infer "receiving 200 means the job succeeded" when the payload itself says `RUNNING`. The HTTP status describes **the outcome of the current HTTP request**, not a guarantee that every business process mentioned in the body has finished.

## 3. 201 Created: a resource has been created

`201 Created` indicates that the request has been fulfilled and resulted in the creation of **one or more new resources**. It commonly appears after a resource-creating POST or a PUT creating a resource at a previously unoccupied URI, though it is not restricted to a single method.

### 3.1. Order creation example

```http
POST /v1/orders HTTP/1.1
Host: orders.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: 3a0c6394-6a1d-4baa-9e11-c5c7b3dca8ad

{"productId":"P-10","quantity":2}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/8431
Content-Type: application/json
ETag: "order-8431-v1"

{"id":"8431","productId":"P-10","quantity":2,"status":"NEW"}
```

In this example:

- `Location` identifies the primary created resource. Its value can be a **relative URI**, which must be resolved against the response context when needed.
- The body is a representation that the API **chooses** to return; `201` **is not required to have a JSON body**.
- `ETag` can help the client perform conditional updates later.
- `Idempotency-Key` is a contract-defined header in this illustrative API; it only prevents duplicate creation when **the server actually supports and stores/checks the key**.

If `201` lacks `Location`, under HTTP semantics the primary created resource is identified by the target URI of the request. However, for a `POST /orders` API that creates a resource with a server-assigned ID, **missing both `Location` and a returned ID may indicate an API contract issue**: the client cannot easily find the newly created order. Check and clarify the contract rather than guessing `/orders/{id}`.

### 3.2. What exactly does 201 say about "completed"?

`201` indicates that the server **confirms the creation of the resource**. However, a distributed workflow may still have independent steps:

```text
POST /orders
  -> Persist Order resource        (201 Created)
  -> Send confirmation email       (may run in background)
  -> Push search index data        (may be eventual consistency)
  -> Calculate customer points     (may happen later)
```

If the API commits to creating the Order synchronously, `201` does not prove that every email/search/loyalty step has already completed. The client can only rely on **what the endpoint commits to having created and the returned status**, without assuming extra guarantees about dependent systems.

A subtle case: an endpoint creates a **job resource** `/operations/op-123` and returns `201` because the *operation record* was created. The background processing represented by the operation may still be pending. Therefore, always ask: **which resource did 201 create?** If it is a job resource, it does not mean the job's business result is ready.

### 3.3. Location is not a command to automatically follow up

`Location: /v1/orders/8431` identifies the URI, but the client should only perform a subsequent GET if the use case requires it and the contract permits it. The `Location` value may be an absolute or relative URI.

When a server sits behind a proxy/gateway, a `Location` with an unexpected host may come from misconfigured external URL settings or a genuinely different endpoint. **Do not automatically send credentials to any host named in `Location`**: check scheme, host, port/allowlist, and token scope before calling further.

## 4. 202 Accepted: accepted for processing, not yet the final result

`202 Accepted` means something very different from `201`: the request was **accepted for processing**, but processing has not completed. It is a **non-committal response regarding the final outcome**: the work may later fail, be cancelled, or never execute. HTTP does not send a second response for the same request to "change 202 into 201" a few minutes later.

### 4.1. Background report generation request example

```http
POST /v1/reports HTTP/1.1
Host: reports.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: 69159e50-3d6d-4cc7-89e9-826e77f0bf64

{"from":"2026-01-01","to":"2026-01-31","format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-123
Content-Type: application/json
Cache-Control: no-store
Retry-After: 3

{"operationId":"op-123","state":"QUEUED",
 "statusUrl":"/v1/operations/op-123"}
```

In this **illustrative contract**, `Location` and `statusUrl` point to where the client can monitor the job. `Retry-After: 3` is used by the API as a hint to wait before the next check; this is an API design choice, **not a mandatory header for every 202**. In real integrations, read the provider's polling rules instead of applying a single default interval to every endpoint.

### 4.2. Complete asynchronous processing flow

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP client / Caller
    participant A as Intake API
    participant W as Background worker
    C->>A: POST /reports (Idempotency-Key)
    A->>W: Enqueue job
    A-->>C: 202 Accepted + operationId / statusUrl
    Note over C,A: Client saves operationId, enforces deadline and polling policy
    loop Only while no final outcome yet
        C->>A: GET /operations/op-123
        A-->>C: 200 OK + state: QUEUED / RUNNING
    end
    W-->>A: Report SUCCEEDED or FAILED
    C->>A: GET /operations/op-123
    A-->>C: 200 OK + state: SUCCEEDED + resultUrl
    opt Need to fetch result resource
        C->>A: GET /reports/rep-456
        A-->>C: 200 OK + report content / metadata
    end
```

In the diagram, `200` responses from the `/operations` endpoint only prove **the status query succeeded**, not that the job completed. The client must read the operation's `state`. Another API might report status via webhook, callback, event bus, or `303 See Other` pointing to the result; there is no single universal polling contract across HTTP.

### 4.3. Designing a job-tracking resource

Example of an easy-to-consume contract:

| Field | Example | Purpose |
| --- | --- | --- |
| `operationId` | `op-123` | Durable identifier of the job |
| `state` | `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED` | Distinguish interim vs terminal states |
| `statusUrl` | `/v1/operations/op-123` | Progress-check endpoint |
| `resultUrl` | `/v1/reports/rep-456` | URI to retrieve the result upon success |
| `error.code` | `SOURCE_UNAVAILABLE` | Terminal error if the job failed, without secrets |
| `updatedAt` | ISO-8601 timestamp | Helps observe the latest state change |
| `expiresAt` | ISO-8601 timestamp | Indicates when the operation/result may be purged |

These fields are **API design suggestions**, not a standard schema for `202`. Providers may return different structures. What matters is that the caller can distinguish **pending / succeeded / failed / cancelled** and knows when to stop polling.

### 4.4. Is retrying POST safe when the 202 response is lost?

Suppose the server **already enqueued the job** but the connection dropped before the caller received `202`. The caller does not know whether the job exists or not. Blindly resending the POST can create **two jobs**. How to handle it:

1. Use `Idempotency-Key` if the endpoint **implements** key-based deduplication and result caching.
2. If there is a caller-supplied transaction ID and the API supports lookup, check status using that ID.
3. Only retry POST under a bounded policy, deadline, backoff, and specific idempotency contract.
4. Do not treat connect/read timeouts or lost responses as proof that the server never received the request.

If the API offers no way to determine whether a request was received, treat the outcome as **outcome unknown** and apply appropriate business handling/reconciliation.

### 4.5. Bounded polling

A reliable client **should not GET status in a tight, unthrottled loop**. It needs to:

- Respect `Retry-After` or the API-specified polling interval; add backoff and jitter where appropriate.
- Set an **overall deadline** for job completion, distinct from the HTTP timeout of each polling request.
- Stop upon reaching a terminal state, hitting the deadline, cancellation, or invalidation of authentication conditions.
- Classify `404` during polling: operation not ready yet, nonexistent, or expired may differ by contract; do not decide to retry infinitely.
- Keep the operation ID and correlation/trace ID for investigation; do not use such unique IDs as unbounded-cardinality metric labels.
- Account for `429`, `503`, and network congestion when choosing polling frequency.

## 5. 204 No Content: success with no response content

`204 No Content` reports that the server successfully processed the request and has no additional content to place in the **response message body**.

Example deleting a resource:

```http
DELETE /v1/sessions/42 HTTP/1.1
Host: identity.example.test
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
```

After the header-terminating line, **there is no body**. In HTTP/1.1, a 204 response ends at the end of the header section—no JSON payload, no `null`, `{}`, `[]`, or hidden `"ok"` line in the body.

### 5.1. 204 can include an ETag

```http
PUT /v1/preferences/42 HTTP/1.1
Host: settings.example.test
Content-Type: application/json
If-Match: "prefs-v2"

{"theme":"dark"}
```

```http
HTTP/1.1 204 No Content
ETag: "prefs-v3"
```

The server confirms the update succeeded without sending a representation; `ETag` can communicate the entity tag of the new representation and support subsequent conditional updates. **Do not infer "204 means no headers"**: 204 can still carry valid metadata.

Conversely, under HTTP rules, **a server must not send `Content-Length` in a 204 response**, not even `Content-Length: 0`. Do not generate a payload and merely change the status to 204; frameworks/transports may strip the body or behave inconsistently. A 204 response also has no trailer section.

### 5.2. How does 204 differ from 200 with an empty body?

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 2

[]
```

Differs from:

```http
HTTP/1.1 204 No Content
```

The first case provides a **JSON representation of an empty list**; the second **provides no representation**. The client cannot derive an empty list, default object, or deleted resource details from a 204 response unless explicitly defined by the contract. "Automatically converting 204 to `[]`" can hide contract bugs.

If a server uses 204 for GET on an empty collection, client and server must agree that this is an intentional design choice. Many APIs prefer `200 []` to preserve a uniform schema and reduce branching.

### 5.3. What does DELETE returning 204 mean?

If the contract defines DELETE as synchronous and returning 204, the caller can treat the deletion under **the endpoint's commitment** as successful. However:

- It does not necessarily prove the data disappeared immediately from every read replica, cache, or search index.
- The server may design DELETE to be idempotent and return 204 even if the resource was already gone; another API might return 404. Read the contract.
- If deletion runs in the background, `202 Accepted` usually expresses more clearly that the request was accepted but not yet finished, rather than using 204 to implicitly signal in-progress work.

**204 does not mean "nothing happened"**; it means there is no **response content**.

## 6. Reference table by HTTP method

You cannot decide the response code solely from the method. The table below shows common server API design choices along with what the client must verify.

| Method and goal | Common reasonable codes | When used? | Notes |
| --- | --- | --- | --- |
| `GET /orders/42` read order | `200` | Order representation exists | `200` does not guarantee valid schema if the API breaks contract; HEAD is a separate case |
| `HEAD /orders/42` check metadata | `200` | Resource exists and HEAD succeeded | Sends no message body despite 200 |
| `POST /orders` sync order creation | `201` | Order resource created | Should return URI/ID, optionally with representation |
| `POST /price/quote` compute result | `200` | Synchronous computation returning result | Does not need to create a resource |
| `POST /reports` background report | `202` | Accepted for processing, not yet complete | Requires a contract for tracking/retrieving results later |
| `PUT /preferences/42` update and return representation | `200` | Changes applied and representation sent | May include ETag |
| `PUT /preferences/42` update without body | `204` | Update succeeded | Do not deserialize body; may have ETag |
| `PUT /preferences/42` create new | `201` | Resource did not exist before and is now created | Needs description of created resource |
| `DELETE /sessions/42` sync delete | `204` or `200` | 204 if no response content needed; 200 if returning result | Align policy when resource does not exist |
| `DELETE /accounts/42` long-running delete | `202` | Accepted for background deletion, not finished | Must track terminal status |

An operation can also return other codes due to preconditions, auth, concurrency, or throttling. For instance, `412 Precondition Failed` when `If-Match` fails, `409 Conflict` on business conflict, or `429 Too Many Requests` when exceeding quota; **do not force all responses into 2xx** just because the request reached the server.

## 7. Headers that govern how outcomes are interpreted

### 7.1. Location

| Status | Common meaning of `Location` |
| --- | --- |
| `201 Created` | URI identifying the **primary newly created resource** |
| `202 Accepted` | If designed by the API: URI of the status-tracking resource or operation |
| `200 OK` / `204 No Content` | No rule requiring `Location` merely for success |

`Location` is a standardized HTTP header, yet **202 is not required to include Location**. If there is no way to track the outcome, the API contract must specify another mechanism (webhook, event, lookup by transaction ID) or accept that the caller cannot determine the outcome.

Clients should resolve relative URIs against the actual response URI, then validate authority/allowlist before calling further. `Location` may be server- or gateway-generated data and must not automatically be trusted to receive tokens for another domain.

### 7.2. Content-Type

`Content-Type: application/json` describes the representation in the body. For `200`, `201`, or `202` with a JSON body, the client should verify the media type and schema. For `204`, which has **no message body**, do not force a JSON parser to run simply because a response object has an empty body field or unusual content-type metadata.

The request's `Accept: application/json` header only expresses the preferred response format; it does not guarantee the server will always return JSON for every status or error condition.

### 7.3. ETag and conditional requests

`ETag` represents the version/tag identifier of a selected representation in HTTP. It may appear after a 200 GET or when the server returns valid metadata for an update or creation, including 204. The client can send this value in `If-Match` for conditional updates, per the API contract.

```http
PATCH /v1/preferences/42 HTTP/1.1
Host: settings.example.test
If-Match: "prefs-v3"
Content-Type: application/json

{"theme":"light"}
```

When the precondition no longer holds, the server may return `412 Precondition Failed`. Do not automatically retry by stripping `If-Match`, as doing so could overwrite someone else's changes.

### 7.4. Retry-After

`Retry-After` can specify a number of seconds to wait or a valid HTTP date-time. Responses that commonly warrant attention include `429`, `503`, and some redirects; some APIs **also use** this header to guide polling after `202`. Do not assume 202 always includes `Retry-After` or that the value is the time when the job **will finish**.

If an API uses `Retry-After` for status checks, the client must combine it with deadlines, rate limits, and backoff policies. The wait duration is a provider hint/policy, not a guarantee that the result will be ready on the next poll.

### 7.5. Cache-Control

You must not conclude that all `2xx` responses are cacheable or that none are cacheable. HTTP cacheability depends on method, status, headers, and caching policy. For instance, `200` can be cached conditionally, and `204` can be stored heuristically in appropriate cases. Order/job data containing personal information or dynamic state typically needs policies like `private` or `no-store` for security and freshness.

In particular, `GET /operations/op-123` must avoid caching the `RUNNING` state for too long so the client does not falsely think the job is still running. `Cache-Control: no-store` in the examples is an **API choice**, not a header mandated by `202` or `200`.

## 8. Distinguishing HTTP outcome, business outcome, and unknown outcome

These three outcome layers are not synonymous:

1. **Protocol outcome:** were a valid status, headers, and body received, or did an error occur before a response arrived?
2. **HTTP request outcome:** did the server report 200, 201, 202, 204, or another HTTP status per method semantics?
3. **Final business outcome:** was the order created/accepted/paid? Did the report-generation job succeed? Did the background task fail?

```mermaid
flowchart TD
    A["HTTP client sends request"] --> B{"Valid HTTP response received?"}
    B -- "No: timeout/reset/TLS..." --> U["Outcome unknown<br/>reconcile if side effects possible"]
    B -- "Yes" --> C{"What is the status?"}
    C -- "200" --> D["Succeeded per method<br/>read representation/contract"]
    C -- "201" --> E["Resource created<br/>extract Location/ID if present"]
    C -- "202" --> F["Accepted<br/>track final outcome"]
    C -- "204" --> G["Processed successfully<br/>do not read body"]
    C -- "4xx/5xx" --> H["Classify error/status<br/>per contract and policy"]
```

### 8.1. 2xx whose payload is a business error

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":{"code":"OUT_OF_STOCK"}}
```

At the protocol level, the request received 200. However, **per the application contract**, the business logic reports failure. If an API is designed this way, the client must read the `success` and `error` fields. Nevertheless, "returning 200 for all errors" easily distorts metrics and complicates caching, retries, monitoring, and the HTTP ecosystem. When designing new APIs, use HTTP status codes appropriate to the error category alongside a structured error body.

Conversely, a `{"status":"DONE"}` body returned with 202 from an API with an unusual contract does not turn a 202 response into a 200. **Status semantics and contract must be consistent**; if they conflict, verify documentation or fix the server.

### 8.2. Network error after the server already processed the request

```mermaid
sequenceDiagram
    participant C as Caller
    participant H as HTTP client
    participant S as Server
    C->>H: POST /orders
    H->>S: Request sent
    S->>S: Create order 8431
    S-->>H: 201 Created + Location
    Note over H,C: Response lost / timeout
    H--xC: IOException / timeout
```

The caller **did not receive 201**, yet that **does not prove** the resource was not created. The state to manage is **outcome unknown**. Solutions include idempotency keys, caller-generated request IDs supported by server lookup, or transaction reconciliation. Automatically retrying POST after a timeout can cause duplicate creation.

With `202`, a similar failure can also create multiple jobs if the request was accepted before the response was lost. Even with DELETE's `204`, a timeout does not prove the deletion was not executed.

### 8.3. A status code is the outcome of one endpoint, not the whole workflow

Suppose the application makes three calls:

```text
POST /orders              -> 201 Created
POST /payments            -> 202 Accepted
GET /payments/operations  -> 200 OK + state: FAILED
```

The order may have been created and the payment command accepted, yet the final payment **failed**. If the system counts `201` and `202` as "successful transaction," dashboards will report false numbers. Measure final workflow success separately from HTTP response latency/success rate.

## 9. Hands-on JDK HttpClient: branching on status and headers

Java 11+ example calling an order-creation API. Host and token are illustrative; do not run this code against placeholder endpoints in documentation. It intentionally **disables automatic redirects** to avoid sending credentials to unintended destinations.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Optional;

public final class OrderCreationClient {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public void createOrder(String json, String accessToken,
                            String idempotencyKey)
            throws IOException, InterruptedException {

        URI endpoint = URI.create(
                "https://orders.example.test/v1/orders");

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + accessToken)
                .header("Idempotency-Key", idempotencyKey)
                .POST(HttpRequest.BodyPublishers.ofString(json))
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());
        int status = response.statusCode();

        if (status == 200) {
            // Success; body semantics depend on the contract.
            System.out.println("Completed: " + response.body());
        } else if (status == 201) {
            Optional<String> location =
                    response.headers().firstValue("Location");
            location.ifPresent(value -> {
                URI createdUri = response.uri().resolve(value);
                // Only use createdUri after validating
                // scheme/host/allowlist and credential scope.
                System.out.println("Created at: " + createdUri);
            });
        } else if (status == 202) {
            // Do not treat the business operation as completed.
            String monitorUrl = response.headers()
                    .firstValue("Location")
                    .orElse("(see response contract)");
            System.out.println("Accepted; monitor: " + monitorUrl);
        } else if (status == 204) {
            // Do not decode body; use status/headers as result.
            System.out.println("Completed without response content");
        } else {
            // May be 4xx/5xx; classify according to API contract.
            throw new IOException(
                    "Order API returned HTTP " + status);
        }
    }
}
```

**Intentional limitations of the example:**

- `HttpClient.send` returns an `HttpResponse` for HTTP 4xx/5xx; it does not throw solely because of the status. Network, TLS, or timeout errors are represented via separate exceptions.
- `BodyHandlers.ofString()` works well for illustrating text-capable responses; in practice, validate `Content-Type`/schema and limit body size. `204` must not be assumed to contain JSON to parse.
- `response.uri().resolve(...)` resolves relative `Location` values; do not automatically treat the returned URI as a trusted target.
- `202` only receives a tracking URL if provided by the contract; the snippet does not implement polling, overall deadlines, backoff, or operation ID persistence.
- If the endpoint does not support `Idempotency-Key`, adding the header on your own does not make retrying POST safe; the header may need to be omitted or adjusted per the actual contract.
- **Do not log access tokens or full sensitive bodies.** `System.out` statements are only for demonstration; real applications need redacted logging and correlation IDs.

A production client should return a **business-domain result type** such as `Completed`, `Created(location)`, `Accepted(operationId)`, `DoneNoContent`, or `UpstreamError` instead of printing to the console. Callers then do not need to understand `HttpResponse` details.

## 10. Spring RestClient: preserving status and headers

In Spring Framework 6.1+, `RestClient` provides a synchronous fluent API. Note: `retrieve()` typically raises exceptions by default for 4xx/5xx. To process status, headers, and body of successful responses together, use `ResponseEntity`.

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

public final class SpringOrderClient {
    private final RestClient rest = RestClient.create(
            "https://orders.example.test");

    public void create(String payload, String token, String key) {
        ResponseEntity<String> response = rest.post()
                .uri("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .headers(headers -> {
                    headers.setBearerAuth(token);
                    headers.set("Idempotency-Key", key);
                })
                .body(payload)
                .retrieve()
                .toEntity(String.class);

        int code = response.getStatusCode().value();

        if (code == 201) {
            // URI may be null if the server does not provide Location.
            System.out.println("Created: "
                    + response.getHeaders().getLocation());
        } else if (code == 202) {
            System.out.println("Accepted; follow API workflow");
        } else if (code == 204) {
            // getBody() is usually null when there is no body.
            System.out.println("No response body by contract");
        } else if (code == 200) {
            System.out.println("Completed; validate response body");
        }
    }
}
```

When you only need to verify status without a body, `toBodilessEntity()` can be suitable. However, do not use a body-only API that discards the status when you need to distinguish 200/201/202/204.

**Configuration overhead still applies:** `RestClient` relies on a specific `ClientHttpRequestFactory`/transport to execute connections. Timeouts, proxies, TLS, and pooling are not automatically right just because the code is short. Configure them for your system, test with real requests, and customize status handlers if 4xx/5xx errors need mapping to domain error types.

## 11. Spring WebClient: do not equate Mono completion with job completion

`WebClient` returns data via Reactor. The `Mono` completes when **the HTTP exchange it represents** finishes, not when an asynchronous job reaches `SUCCEEDED` after a 202 response.

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveReportClient {
    private final WebClient web = WebClient.create(
            "https://reports.example.test");

    public Mono<ResponseEntity<String>> submit(String json,
                                               String token,
                                               String key) {
        return web.post()
                .uri("/v1/reports")
                .contentType(MediaType.APPLICATION_JSON)
                .headers(headers -> {
                    headers.setBearerAuth(token);
                    headers.set("Idempotency-Key", key);
                })
                .bodyValue(json)
                .retrieve()
                .toEntity(String.class);
    }
}
```

When `submit(...)` emits a `ResponseEntity` with status `202`, the publisher for **the POST call** has completed successfully; the client still has to track the operation according to the API contract. With `204`, `toEntity(String.class)` still provides the status and headers while the body is typically `null`. If you only call `bodyToMono(MyDto.class)` for all responses, a 204 may complete **without emitting a value**; do not treat that as a decoding error.

If you need to vary how the body is read based on status, `exchangeToMono(...)` lets you choose the right decoding/release path. With `retrieve()`, WebClient converts many 4xx/5xx responses into error signals by default; do not confuse this error signal with a network failure, nor retry infinitely on every exception.

In reactive pipelines:

- Do not call `block()` on an event loop to wait for a job to finish.
- Use asynchronous composition and timeout/backoff operators as needed, attaching an **overall deadline** to the workflow.
- When the caller cancels the subscription or loses connection, **do not assume** the server cancelled the report-generation job; an explicit operation-cancellation contract is required.
- Propagate tracing/correlation across polls and retries, without putting high-cardinality operation IDs or trace IDs into metric tags.

## 12. Result mapping: do not leave the caller guessing

An integration application typically normalizes responses before returning to the business layer:

| HTTP observation | Suggested adapter result | What should the caller do? |
| --- | --- | --- |
| `200` with contract-valid body | `Completed(result)` | Use the result; check business state if the payload describes a job |
| `201` | `Created(resourceUri, resource)` | Store newly created ID/URI and proceed as needed |
| `202` | `Accepted(operationId, statusUrl)` | Persist operation; track final outcome; do not confirm job completion |
| `204` | `CompletedWithoutContent` | Confirm success; do not read a representation |
| `400` / `422` | `InvalidRequest(details)` | Fix data; usually do not retry as-is |
| `401` / `403` | `UnauthorizedOrForbidden` | Check credentials, permissions, and policy |
| `404` | `NotFound` | Handle according to resource or operation context |
| `409` / `412` | `ConflictOrPreconditionFailed` | Resolve conflict/version; do not force retry |
| `429` | `RateLimited(retryAfter)` | Apply bounded throttling/backoff |
| `502` / `503` / `504` | `UpstreamUnavailable` | Conditional retry per idempotency, deadline, and contract |
| Timeout/reset with no response | `OutcomeUnknown` if the request has side effects | Reconcile/use idempotency instead of asserting failure |
| `200` with schema-invalid JSON | `InvalidUpstreamResponse` | Report contract error; do not treat invalid body as success |

The type names above are **illustrative result models**, not built-in JDK or Spring APIs. In a real system, tie them to the domain model, business goals, and concrete retry conditions.

### 12.1. Do not blindly retry across the 2xx group

`202` **is not a transient error** where you retry POST until you get `201`. It is **a successful response for the acceptance step**, and tracking status is the next step. `204` is also a success, with no need to retry simply for "missing JSON body." `201` means resource creation succeeded, with no need to resend POST just to get 200.

Retries must be based on error/condition semantics and operation idempotency, not a rule that "only accepts 200."

### 12.2. Do not coerce an empty body into an unfounded default

If you run a JSON parser for every `2xx`:

```text
200 + {"id":42} -> parse OK
201 + {"id":43} -> parse OK (if body present)
202 + {"state":"QUEUED"} -> parse OK (but business work not finished)
204 + [no body] -> must not parse JSON
```

The client should inspect **status + method + contract + Content-Type** before deciding whether to read or deserialize the body. If the response is 200 with a missing body when the contract requires one, report a contract error; do not silently convert it into "no order found."

## 13. Testing with a stub HTTP server and abnormal network conditions

Good tests observe **status, headers, body, response timing, and business state**. Do not just mock a method returning an enum and consider HTTP tested.

### 13.1. Minimum contract matrix

| Scenario | Test server returns | Expectation at the HTTP client |
| --- | --- | --- |
| GET existing resource | `200` + schema-valid JSON | Deserialize properly; do not conflate with HEAD |
| GET empty collection | `200` + `[]` | Receive empty collection; do not treat as error |
| HEAD existing | `200` + headers, no body | Do not attempt to read JSON |
| POST create resource | `201` + relative `Location` + JSON | Extract created URI/ID; do not call URLs outside allowlist |
| POST create resource without body | `201` + `Location`, no body | Receive status/URI without parse error |
| POST accept background job | `202` + operation ID/status URL | Record pending; do not report completion |
| Poll running operation | `200` + `state=RUNNING` | Continue bounded tracking |
| Poll failed operation | `200` + `state=FAILED` | Report final failure even though status GET returned 200 |
| Poll succeeded operation | `200` + `state=SUCCEEDED` | Retrieve result per contract; stop polling |
| DELETE complete | `204` no body | Succeed; do not deserialize |
| PUT update without body | `204` + `ETag` | Store metadata if needed; do not read JSON |
| Non-compliant server: 204 with body | `204` + payload | Detect contract violation in server tests; do not expect client to read payload |
| API returns error disguised as 200 | `200` + `{"success":false}` | Classify business error per contract, and flag design risk |
| 4xx/5xx | `401`/`409`/`429`/`503` + error body | Classify by status; retry only when safe |
| Lost response after POST | Server processes then drops connection | `OutcomeUnknown`, idempotency/reconciliation |
| Slow response, trickle body | Delayed headers or body | Timeouts/deadlines trigger properly per transport |
| Multi-layer retries | Both gateway and client retry | Avoid amplifying request volume to origin beyond limits |
| Redirect Location to another host | `201` or `202` with URL outside allowlist | Do not send credentials to untrusted hosts |

### 13.2. Real integration test example using Java HttpServer

This Java 11+ JUnit Jupiter test creates a **local HTTP server**, exposing the client to a `202` with `Location` and a `204` without a body. It tests basic transport/contract behavior only; no Internet access is required.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class HttpSuccessStatusesTest {
    @Test
    void acceptedJobAndNoContentDeletionAreDifferent() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/reports", exchange -> {
            byte[] body = "{\"state\":\"QUEUED\"}"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                    .set("Location", "/operations/op-123");
            exchange.getResponseHeaders()
                    .set("Content-Type", "application/json");
            exchange.sendResponseHeaders(202, body.length);
            try (var output = exchange.getResponseBody()) {
                output.write(body);
            }
        });

        server.createContext("/sessions/42", exchange -> {
            exchange.sendResponseHeaders(204, -1);
            exchange.close();
        });

        server.start();
        try {
            int port = server.getAddress().getPort();
            URI base = URI.create("http://127.0.0.1:" + port);
            HttpClient client = HttpClient.newHttpClient();

            HttpRequest submit = HttpRequest.newBuilder(
                            base.resolve("/reports"))
                    .POST(HttpRequest.BodyPublishers.ofString("{}"))
                    .build();
            HttpResponse<String> accepted = client.send(
                    submit, HttpResponse.BodyHandlers.ofString());

            assertEquals(202, accepted.statusCode());
            assertEquals("/operations/op-123",
                    accepted.headers().firstValue("Location").orElseThrow());
            assertTrue(accepted.body().contains("QUEUED"));

            HttpRequest delete = HttpRequest.newBuilder(
                            base.resolve("/sessions/42"))
                    .DELETE()
                    .build();
            HttpResponse<Void> noContent = client.send(
                    delete, HttpResponse.BodyHandlers.discarding());

            assertEquals(204, noContent.statusCode());
        } finally {
            server.stop(0);
        }
    }
}
```

Note that this illustrative test depends on JUnit Jupiter and the `jdk.httpserver` module (if required by your module configuration). For thorough verification, add tests for `201 Location`, `200 HEAD`, malformed JSON bodies, polling to terminal states, `Retry-After`, TLS/proxy, and side-effect risks when responses are lost. Testing solely against `HttpServer` does not replace testing against production gateways/transports.

### 13.3. Verifying job "completion" separately

For a 202 API, the mock server should return a **scripted sequence of states**, for example:

```text
POST /reports             -> 202 + operationId=op-123
GET  /operations/op-123   -> 200 + state=QUEUED
GET  /operations/op-123   -> 200 + state=RUNNING
GET  /operations/op-123   -> 200 + state=FAILED
```

Tests must prove the caller **does not report completion** after 202 or after two 200 GET responses, and stops upon seeing `FAILED`. You can add a `SUCCEEDED` branch and verify that polling never exceeds the deadline or attempt limit. If the server returns `429` during polling, test backoff and `Retry-After` compliance per the contract.

## 14. Observability and operations: measuring events at the right time

An application sends 1,000 report-generation requests and receives 1,000 `202` responses in 100 ms. If the dashboard displays **100% "reports succeeded,"** that metric is wrong: only **1,000 requests were accepted**, with no final outcome yet.

Separate the following metrics:

| Metric | What does it measure? | Example |
| --- | --- | --- |
| HTTP request success rate | Percentage of requests receiving an acceptable status per policy | `POST /reports` receiving 202 |
| HTTP latency | Time for the client to receive one HTTP request's response | 120 ms to receive 202 |
| Accepted operation rate | Number of jobs accepted by the API | 400 jobs/min |
| Operation completion rate | Number of operations reaching a terminal state | 350 jobs/min |
| Operation final success/failure rate | Final business outcome | 330 succeeded, 20 failed |
| End-to-end completion time | From request submission to job completion | p95 = 45 seconds |
| Polling volume / retry attempts | Load generated by status tracking and retries | 6 status GETs/job on average |
| Unknown outcomes | Requests with side effects where caller received no certain response | Timeout after POST |

Traces should include spans for the initial POST, each status GET, and the overall workflow where supported. Log `operationId`/correlation ID after **checking length, format, and redacting sensitive data**; do not place high-cardinality IDs in metric labels.

When investigating a 201 where the client still cannot see the resource on a read replica, check read consistency guarantees and the read operation trace. When seeing prolonged 202s, inspect queue depth, wait times, and failed/expired job counts. When seeing 204, do not look for a non-existent JSON body; cross-check business state and metadata instead.

## 15. Case studies and guided solutions

### Scenario A — "201 received, but newly created order cannot be fetched"

The client sends a POST to create an order, receives `201 Created` with `Location: /orders/8431`, and immediately calls GET on a read replica, receiving `404` for a few seconds.

**Question:** Is 201 wrong? Should the client retry POST or retry GET?

**Solution:** 201 indicates the resource was created under the POST endpoint's contract; GET from a read replica may experience replication lag if the system uses eventual consistency. Check read-after-write guarantees. **Do not retry POST just because GET cannot see the resource yet**: that can create duplicate orders. You may retry GET within a bounded window if the API documents eventual consistency, or read from a consistent source.

### Scenario B — "202 in 80 ms, job fails two minutes later"

The system marks the transaction "successfully processed" as soon as 202 arrives; two minutes later the status endpoint reports `FAILED` due to missing permissions on the data warehouse.

**Question:** Which component needs fixing?

**Solution:** Separate **accepted** and **completed** in domain state, user notification flows, metrics, and reports. Track the operation to its terminal state with timeouts/expiry and detailed error handling. `202` does not promise job success; changing status 202 to 200 just to make a dashboard look good breaks the contract.

### Scenario C — "DELETE returns 204 and breaks the JSON parser"

The application uses a shared `decodeResponseAsJson` function for all 2xx responses. When DELETE returns `204`, the parser throws on the empty body, and the code automatically retries DELETE.

**Question:** Is the bug on the server or the client?

**Solution:** If the server genuinely returns `204` **with no body**, the response is valid. The client is at fault for demanding JSON from a 204. Branch on status before decoding, and never retry an operation that already reported success just because a representation is absent.

### Scenario D — "POST times out and spawns two jobs"

The server already enqueued the job and was about to return 202 when the connection dropped. The client retries POST after one second and creates a second job.

**Question:** Should we fix timeouts, retries, or the business protocol?

**Solution:** Timeouts and retries only control timing/frequency; you need a **server-supported idempotency key**, lookup by request ID, or a reconciliation mechanism. Also enforce retry limits, deadlines, and backoff. You cannot infer a job was not enqueued solely from a missing response.

### Scenario E — "Status GET returns 200 so the client stops polling"

The client receives `GET /operations/op-123 -> 200 {"state":"RUNNING"}` and stops because it treats 200 as final success.

**Solution:** The status-query endpoint succeeded; **the operation is still running**. Parse the payload per the contract and stop only on terminal states (`SUCCEEDED`, `FAILED`, `CANCELLED`, etc.), while also enforcing a deadline in case the job never finishes.

## 16. Implementation checklist for 2xx HTTP client responses

- [ ] Model the **HTTP request outcome** separately from the **final business outcome**.
- [ ] `200`: interpret per method; read/deserialize body only when required by contract; HEAD has no body.
- [ ] `201`: identify which resource was created, extract `Location`/ID/ETag if present, and never follow untrusted URIs automatically.
- [ ] `202`: persist operation ID, know how to poll or receive callbacks, and avoid marking completed prematurely.
- [ ] `204`: treat as success with no content; do not parse JSON or require `Content-Length: 0`.
- [ ] Configure content negotiation, JSON schema validation, and consistent status/error mapping.
- [ ] Never blindly retry POST/DELETE on timeout; determine idempotency and how unknown outcomes are reconciled.
- [ ] Set per-request deadlines and an overall workflow deadline, with polling/backoff/jitter and attempt limits.
- [ ] Handle `401`/`403`/`404`/`409`/`412`/`429`/`5xx` and transport exceptions separately from 2xx.
- [ ] Measure HTTP latency, accepted jobs, final success/failure, end-to-end duration, and unknown outcomes separately.
- [ ] Test with a real HTTP server: 200 with body, 201 with/without body, 202 pending/failed, 204 without body, HEAD 200, and lost responses after side effects.
- [ ] Log only validated status, route, and correlation/trace/operation IDs; never log tokens, personal data, or full sensitive payloads.

**Remember:** `200` answers "the request succeeded per its semantics"; `201` answers "the resource was created"; `202` answers "accepted for processing, final outcome still ahead"; `204` answers "processed successfully with no content to send." A reliable HTTP client must combine **method + status + headers + body + business contract**, especially when asynchronous processing, retries, and lost responses are possible.
