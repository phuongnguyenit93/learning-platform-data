# Journey-Based Documentation Instead of Just Listing Endpoints

## Learning Objectives

After this lesson, you can:

- Distinguish **API reference** (looking up methods, URIs, schemas, error codes) from **task-first / journey-first** documentation (guiding integrators from a business goal to a verifiable outcome).
- Design a REST API integration journey covering preparation, authentication, pagination, resource creation, idempotency, status tracking, error handling, and result verification.
- Write **quickstart**, **how-to guide**, **recipe**, **concept**, **troubleshooting**, and **reference** pages with contextual links and without redundant repetition.
- Use OpenAPI as a machine-readable contract, synchronizing HTTP, Java/Spring, SDK examples, and documentation with actual server behavior.
- Measure developer experience using time to first successful API call, task completion rate, support lookup counts, and example reliability.
- Build documentation testing into CI and establish a workflow to update documentation alongside REST API contract/version changes.

## 1. The Problem: Having All Endpoints Still Doesn't Enable Integration

Imagine a partner wants to integrate a store system with a REST API. The current documentation has the following pages:

```text
GET    /api/v1/products
GET    /api/v1/products/{id}
POST   /api/v1/orders
GET    /api/v1/orders/{id}
GET    /api/v1/operations/{id}
POST   /api/v1/webhook-subscriptions
```

Each page includes a query parameter table, JSON schema, and HTTP status codes. Technically, this is a useful reference; however, it does not answer the questions **integrators actually have to decide**:

- Where do I register an application, obtain credentials, and use the sandbox?
- How do I list products, choose the right ID, and create the first order?
- Does `POST /orders` return `201` or `202`? When is an order truly completed?
- If the network drops right after sending the command, will retrying create a duplicate order?
- How do I fetch all products across multiple pages without missing or duplicating items?
- Do I receive status changes via polling or webhook? How do I verify a webhook isn't spoofed?
- If I receive `401`, `403`, `409`, `422`, or `429`, what is the next step?

**Endpoint-listing documentation answers "what the API has"; journey-based documentation also answers "how do I get my job done".**

A good REST API platform still needs an accurate reference: resources/URIs, methods, status codes, schemas, authorization, pagination, caching, and idempotency. The difference is that readers do not have to piece together dozens of reference pages on their own to discover the business sequence.

## 2. Think in Terms of the Integrator's Goal

Before writing documentation, identify the **audience, scenario, inputs, outcomes, and success criteria**. One endpoint can serve multiple journeys; one journey often requires multiple endpoints.

| Audience | What do they want to do? | What else they need beyond an endpoint list |
| --- | --- | --- |
| New developer | Make the first API call in sandbox | Base URL, how to obtain test credentials, minimal HTTP request, expected result |
| Backend integrator | Sync catalog, create orders safely | Pagination, retry, idempotency, terminal states, timeouts, ID mapping |
| Frontend/mobile developer | Display order status | Browser/CORS, token safety, polling, error UX, caching |
| Operations partner | Receive webhooks and reconcile errors | Signatures, event IDs, replay, timestamps, retries, dashboard, support |
| Version upgrader | Migrate from old contract to new | Breaking changes, migration path, deprecation timeline, before/after examples |

To write a journey, explicitly specify six components:

1. **Outcome:** e.g., "a test order is created exactly once and its status can be viewed."
2. **Prerequisites:** tenant, access permissions, environment, test credentials, test product.
3. **Sequence of operations:** which requests must run and which requests are optional.
4. **Success indicators:** HTTP status, ID, response fields, events, or terminal conditions.
5. **Failure branches:** error codes, safe retries, what to inspect before resending.
6. **Next steps:** downloading results, receiving webhooks, deploying to production, or handling other cases.

### A Journey Is a Graph, Not a List of URLs

```mermaid
flowchart LR
    A["Prepare sandbox + permissions"] --> B["Authenticate with Bearer token"]
    B --> C["List / select product"]
    C --> D["POST create order + Idempotency-Key"]
    D --> E{"201 or 202?"}
    E -- "201" --> F["GET order, verify result"]
    E -- "202" --> G["GET operation, wait for completion"]
    G --> F
    F --> H["Receive webhook or sync status"]
    H --> I["Reconcile and operate"]
```

The flow above describes **a hypothetical API used for learning**; resource names, schemas, and URLs are examples only, not an existing production service. Real documentation must use the actual API contract and explain branches that do not exist in the product.

## 3. Documentation Architecture: Put Journeys First, Reference in Its Right Place

A useful structure for a developer portal:

```text
Getting started
  - Product overview and integration journey
  - Create app / sandbox credentials
  - Quickstart: create your first order

Guides / Recipes
  - Sync catalog via cursor pagination
  - Create orders without duplicates on retry
  - Track asynchronous orders
  - Receive and verify webhooks
  - Handle errors / rate limits / timeouts

Concepts
  - Resources and lifecycle
  - Authentication and authorization
  - Idempotency, consistency, and webhook delivery
  - Pagination, caching, versioning

API Reference
  - Endpoints / HTTP methods / statuses
  - Schemas / headers / query parameters
  - Error model, security requirements
  - OpenAPI download

Operations
  - Environments, changelog, deprecation
  - Troubleshooting, incident status, support
```

| Page type | Question answered | Content to include |
| --- | --- | --- |
| **Quickstart** | "What can I accomplish in a few minutes?" | A minimal happy path, prerequisites, runnable commands, expected response |
| **How-to** | "How do I solve a specific task?" | Step sequence, decision branches, retry/error handling, verification criteria |
| **Concept** | "Why does the API work this way?" | Lifecycle, boundaries, consistency, security, limits |
| **Reference** | "What exactly is this field/header/status?" | Full contract, schemas, examples, constraints |
| **Troubleshooting** | "Why isn't it working?" | Symptom → possible causes → how to verify → how to fix |
| **Migration** | "How do I move to the new version?" | Old/new mapping, compatibility, deadlines, rollback |

There is no need to copy full schemas into every how-to guide. Link to the relevant reference page right at the step where the reader needs to look it up. Conversely, the reference should link back to typical journeys ("Use this endpoint to create your first order", "See the guide for handling 409") so it does not become a dead-end page.

### Design by Context, Not Internal Org Structure

Avoid organizing navigation solely by internal microservice names like `inventory-worker` or `order-command-service` if partners do not know what they are. Prioritize user needs: "Sync catalog", "Create order", "Track delivery", "Handle errors". Technical boundaries still belong in the reference, architecture diagrams, or operations docs for the appropriate audience.

Documentation must clearly explain **sandbox and production environments**, without pasting real credentials or giving the impression that demo tokens are valid in production. If the sandbox does not perform real payment/shipping, explicitly state what simulation occurs so integrators do not make assumptions.

## 4. Quickstart: From Zero Requests to the First Order

A good quickstart must be **runnable in order**, produce output that newcomers can compare against, and not force readers to open ten pages before trying it out.

### 4.1. Preparation

Example for a partner with sandbox access:

- A test application created in the developer portal with `products:read`, `orders:write`, and `orders:read` permissions, or equivalent permissions per the actual system.
- Valid sandbox credentials: for example, a short-lived Bearer token issued by the system's identity mechanism. The actual API must document exactly how to obtain the token (OAuth2/OIDC, API key, or another mechanism); **do not assume a login endpoint exists**.
- An HTTP client tool such as `curl`, Postman/Insomnia, or Java/JavaScript code.
- Illustrative base URL: `https://sandbox.api.example.com`.

In the examples, `ACCESS_TOKEN` represents a valid secret obtained by the learner in the sandbox; do not commit it to Git, screenshots, public logs, or terminal commands recorded in tickets. The IDs, tokens, and responses below are all **simulated values**.

### 4.2. Verify Connectivity and Authorization

```bash
  # These values must be provided by the actual sandbox environment.
API_BASE="https://sandbox.api.example.com"
ACCESS_TOKEN="<sandbox-access-token>"

curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Accept: application/json" \
  "$API_BASE/api/v1/products?limit=2"
```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{
  "items": [
    {"id": "prod-101", "name": "Keyboard"},
    {"id": "prod-102", "name": "Mouse"}
  ],
  "page": {
    "nextCursor": "eyJwYWdlIjoyfQ"
  }
}
```

What to verify: `200 OK`, `items` is an array, each product has an `id`; having `nextCursor` means there is a next page **according to the example contract**. Do not use the simulated cursor string as real data or try to decode the cursor yourself if the API specifies the cursor is opaque.

If `401` is returned, check the token, expiry, audience/issuer, and environment; if `403`, check scope/role and tenant; if `404`, check the base URL and path before changing code. CORS is only an issue when browser scripts make cross-origin requests, not a general fix for `curl` errors.

### 4.3. Create an Order with an Idempotency Key

This is the point that often determines whether an integrator can take the API to production: handling duplicate requests on an unstable network.

```bash
IDEMPOTENCY_KEY="case-order-20261118-001"

curl --fail-with-body --silent --show-error \
  -X POST "$API_BASE/api/v1/orders" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: $IDEMPOTENCY_KEY" \
  -d '{"items":[{"productId":"prod-101","quantity":1}]}'
```

Response if the API creates the order immediately and returns the resource:

```http
HTTP/1.1 201 Created
Location: /api/v1/orders/ord-501
Content-Type: application/json

{
  "id": "ord-501",
  "status": "PENDING",
  "items": [{"productId":"prod-101","quantity":1}]
}
```

`201 Created` indicates that the server created the resource per the contract; it **does not by itself prove** that payment, shipping, or fulfillment has completed. The `PENDING` status still needs to be tracked if the business workflow involves asynchronous processing.

**Success verification:** you saved the `id`, read the `Location`, and retrieved the user's own order. When retrying **with the same intent** using the old `Idempotency-Key`, a system that implements idempotency must avoid creating a second order. The API must specify key scope, retention duration, replay response, and the case where the same key is used with a different payload (e.g., `409 Conflict`); do not assume the header automatically provides this guarantee if the backend does not enforce it.

### 4.4. Read Back the Resource and Verify Status

```bash
curl --fail-with-body --silent --show-error \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  "$API_BASE/api/v1/orders/ord-501"
```

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v2"

{
  "id": "ord-501",
  "status": "CONFIRMED",
  "items": [{"productId":"prod-101","quantity":1}]
}
```

Do not expect the `PENDING → CONFIRMED` transition to happen instantaneously just because of the subsequent GET request. If the API supports events or operation resources, the guide must specify **when to wait, which endpoint to read, which statuses are terminal**, and how to handle status not changing past the deadline.

If order creation returns `202 Accepted` instead of `201`, the documentation must teach the alternative flow: read `Location: /api/v1/operations/{id}`, `GET` the operation until `SUCCEEDED` or a compensated failure outcome, then access the order resource. Never use a `201` example to imply that every implementation is synchronous.

### 4.5. From Sandbox to Production

A quickstart ends at the moment the integrator has **verified an outcome**, not merely run the last command. The "Next steps" page should lead them to: testing token expiration, handling pagination, rate limits, idempotency, webhook signatures, checking sandbox/production differences, and the process for requesting production permissions.

## 5. Guide: Syncing the Full Catalog Without Missing or Duplicate Data

Instead of merely stating that `GET /products` supports `limit` and `cursor`, a guide must answer: "What loop do I need to run, when do I stop, and what do I do if a request fails?"

### Pagination Contract in the Example

- `limit` is the maximum number of items per page; the backend may enforce its own upper bound.
- `cursor` is an opaque token issued by the server, not a page number or self-computed ID.
- `page.nextCursor` equal to `null` means there are no more pages, **if the contract defines it that way**.
- Stable ordering and semantics when data changes must be documented; if a strict snapshot is required, the API must support a consistent snapshot/cursor or an export job.

Java 17+ example using `java.net.http.HttpClient` (simplified JSON parsing with Jackson):

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

class CatalogSyncExample {
    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();
    private final ObjectMapper json = new ObjectMapper();

    void sync(String baseUrl, String bearerToken) throws Exception {
        String cursor = null;
        do {
            String path = "/api/v1/products?limit=100";
            if (cursor != null) {
                path += "&cursor=" + URLEncoder.encode(
                    cursor, StandardCharsets.UTF_8);
            }
            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(baseUrl + path))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + bearerToken)
                .header("Accept", "application/json")
                .GET()
                .build();

            HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                    "Catalog API status=" + response.statusCode());
            }

            JsonNode page = json.readTree(response.body());
            for (JsonNode item : page.path("items")) {
                upsertProduct(item); // Idempotent by product ID/version.
            }
            JsonNode next = page.path("page").path("nextCursor");
            cursor = next.isMissingNode() || next.isNull()
                ? null : next.asText();
        } while (cursor != null && !cursor.isEmpty());
    }

    void upsertProduct(JsonNode item) {
        // Implement data write/upsert here.
    }
}
```

The example focuses only on **the pagination loop**: production code needs token refresh, budgeted/jittered retries on `429/503`, `Retry-After` handling, response validation, checkpoint/resume, and backpressure when persisting data. Do not log tokens or full responses containing PII. If the API has `nextCursor` but the client does not save checkpoints, a mid-sync error may force restarting from the beginning; idempotent upserts reduce impact, but do not guarantee a consistent snapshot.

**Guide completion criteria:** the client stops when the cursor is exhausted, every page is processed, records are upserted by a stable key, a restart procedure exists, and record counts are reconciled—not just a single GET example returning `200`.

## 6. Guide: Completing Asynchronous Tasks and Receiving Webhooks

A reference page for `GET /api/v1/operations/{id}` may list statuses `PENDING`, `RUNNING`, `SUCCEEDED`, `COMPENSATED`. But integrators also need a **decision tree**: if the command returns `202`, how should I poll, when do I stop, and what happens if the client times out?

### 6.1. Asynchronous Tasks

Suppose an order creation request needs inventory and payment reconciliation before completing:

```http
POST /api/v1/orders HTTP/1.1
Host: sandbox.api.example.com
Authorization: Bearer <sandbox-access-token>
Content-Type: application/json
Idempotency-Key: 0f49b33c-05d8-4b4f-8f5f-223df0415966

{"items":[{"productId":"prod-101","quantity":1}]}

HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-789

{"id":"op-789","status":"PENDING","pollAfterSeconds":2}
```

The guide continues with:

1. Retain `operationId` and `Idempotency-Key`; if unsure whether the server received the command due to a lost response, **retry with the same key** per the contract instead of creating a new intent.
2. Call `GET /api/v1/operations/op-789` with valid credentials. If it returns `RUNNING`, wait the server-recommended interval before calling again.
3. On `SUCCEEDED`, read `result.orderId` and `GET /api/v1/orders/{id}` to confirm the business resource.
4. On `COMPENSATED` or other terminal failure statuses, display the **business error code** and user guidance; do not treat `200` on GET as "order succeeded".
5. On `NEEDS_ATTENTION` or when exceeding the deadline, do not automatically create a new order: inspect/reconcile progress or use the support channel per procedure.

```mermaid
flowchart TD
    S["202 + Location: operation"] --> Q["GET operation"]
    Q --> D{"Operation status?"}
    D -- "PENDING / RUNNING" --> W["Wait, bounded polling"] --> Q
    D -- "SUCCEEDED" --> R["GET result resource"]
    D -- "COMPENSATED / FAILED" --> E["Display failure result"]
    D -- "NEEDS_ATTENTION" --> A["Reconcile / support"]
```

**Key takeaway for journey documentation:** an HTTP `202` response may represent success at the ingestion layer, but it is **not** business completion; similarly, `GET` operation returns `200` even when the final status is `COMPENSATED`. The difference between HTTP status codes and domain status fields must be stated clearly.

### 6.2. Receiving Status Changes via Webhook

Polling is not the only approach. If the platform supports webhooks, the guide must explain **registration, verification, ACK responses, retries, deduplication, and recovery**—not merely list the subscription registration endpoint.

A webhook journey should include:

- Registering an HTTPS URL and the event types to receive, e.g., `order.updated`; verifying endpoint ownership via the platform's mechanism.
- Storing the **webhook signing secret** in a secret manager; never displaying the full secret in logs or dashboards.
- Verifying signatures against **raw request body bytes** and the signature/timestamp format published by the provider. Do not assume all providers use the same header or algorithm.
- Replay protection using a timestamp window and event ID; limiting body size, timeouts, and handling invalid events.
- Returning `2xx` only once the event has been **durably accepted** per contract, such as writing to a safe inbox/queue. Perform long business processing in a worker; do not hold the webhook HTTP connection open indefinitely.
- Events may arrive **duplicated or out of order**; use the event ID/sequence and query the source of truth when needed.
- For failed deliveries: document the retry/backoff schedule, replay/manual redelivery mechanism, retention, and how to reconcile state via GET.

Hypothetical webhook example:

```http
POST /webhooks/orders HTTP/1.1
Content-Type: application/json
X-Webhook-Id: evt-2026-001
X-Webhook-Timestamp: 1795000000
X-Webhook-Signature: <provider-signature>

{
  "id": "evt-2026-001",
  "type": "order.updated",
  "data": {
    "orderId": "ord-501",
    "status": "CONFIRMED"
  }
}
```

The `X-Webhook-*` headers are illustrative only. The actual API documentation page must **precisely define how the signing string is constructed**, the algorithm/HMAC, encoding, timestamp tolerance, secret rotation, and redelivery behavior. Do not compute HMAC over parsed and re-serialized JSON if the sender signs **raw bytes**: whitespace, field ordering, and encoding can cause the signature to differ.

### 6.3. Fallback Procedure When Webhooks Are Lost

Webhooks deliver fast updates, but they should not be the sole source for confirming state if the contract does not guarantee exactly-once delivery. The guide must show how to:

1. Record the last received event and synced resource state.
2. After detecting a gap/disconnection, call `GET /api/v1/orders/{id}` or a list/filter endpoint by `updatedSince` if the API supports it.
3. Reconcile the server-published version/sequence/timestamp; update the local database using rules that prevent state regression.
4. When needed, request event replay within the window permitted by the provider.

Details such as timestamp ordering, event replay, signing, and quotas **must match each API's contract**; do not add promises that the server does not support.

## 7. Put Errors, Retries, Rate Limits, and Security Directly on the Path

A developer journey with only a happy path leaves readers stuck the moment they move to a real environment. Place **error branches where requests can fail**, and maintain a dedicated troubleshooting page for deeper explanation.

| Scenario | HTTP / symptom | What the integrator should do |
| --- | --- | --- |
| Missing/expired/wrong-audience token | `401 Unauthorized` | Obtain a new token, verify issuer/audience/base URL; do not retry infinitely with the old token |
| Authenticated but lacking permission/tenant | `403 Forbidden` | Check scope/role, tenant, resource permissions; do not fix by bypassing auth |
| Path/resource does not exist or is hidden | `404 Not Found` | Check ID, route, environment; may be due to resource-hiding policy |
| Reused idempotency key with different content | Typically `409 Conflict` per contract | Stop, reconcile intent and payload; do not generate a new key to "bypass the error" |
| Invalid business data | `400` or `422` per contract | Fix field/code; do not retry the same body infinitely |
| User/API key quota exceeded | `429 Too Many Requests` | Read `Retry-After` when present, backoff + jitter, throttle down |
| Backend temporarily overloaded | `503 Service Unavailable` | Bounded retry when operation is safe/idempotent, enforce deadline |
| Gateway timed out waiting for upstream | `504 Gateway Timeout` | Side-effect outcome may be unknown; use idempotency/operation to verify |
| API error or contract mismatch | `5xx`, parse error/missing field | Collect trace ID, non-sensitive request metadata, contact support; do not log tokens/bodies |

Include a documented Problem Details sample:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://sandbox.api.example.com/problems/idempotency-conflict",
  "title": "Idempotency conflict",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED",
  "detail": "The key has already been used for a request with different content.",
  "traceId": "5a65d2f3af914f729836cad8d12bb5f2"
}
```

`application/problem+json` is based on RFC 9457. The `code` and `traceId` fields are extensions in the example API, **not required fields of every Problem Details response**. Use stable error codes for branching and tests rather than matching `detail` strings that may change across locales.

### Safe Retries and Idempotency

Include a small scenario-based table in the guide:

| Request | Retryable? | Notes |
| --- | --- | --- |
| `GET /products` | Usually yes, with limits | Caching, deadline, avoid amplifying load on `429/503` |
| `GET /orders/{id}` | Usually yes | Enforce authorization, do not turn GET into a command |
| `POST /orders` | Safe only when the API enforces proper idempotency | Reuse **the same key** when retrying the same intent; avoid creating a new order |
| `POST /payments` | Depends on provider contract | Timeout outcome may be ambiguous; query transaction before retrying |
| `POST webhook ACK/inbox` | Should be idempotent by event ID | An event may be delivered multiple times |

The client needs an **overall deadline**, maximum attempt count, jittered backoff, and a retry budget across layers. The `Retry-After` header can be a number of seconds or an HTTP-date, and it does not guarantee the request will succeed at that exact instant. If the gateway, SDK, and service A all retry independently, actual request volume can multiply rapidly.

### Security in Journey-Based Documentation

Never put real Bearer tokens, real API keys, session cookies, customer emails, or card data in code samples. Use placeholders and synthetic test data; avoid putting tokens in URLs/query strings because they leak through access logs and history. Distinguish frontend browsers from backend servers: client secrets must not be embedded in JavaScript shipped to browsers; `HttpOnly` cookies and bearer headers have different threat models.

In a quickstart, authentication and authorization are **prerequisites**, not tedious formalities to skip. Documentation must specify:

- Which environment issues credentials and what minimal permissions are required.
- That credentials are sent over HTTPS and where they should be stored securely.
- How `401` differs from `403`.
- Which data belongs to a tenant/resource and must be authorized by the server.
- CORS/CSRF considerations when calling the API from a browser (if supported).

## 8. OpenAPI Is the Contract, Not the Entire Experience

OpenAPI is great for describing endpoints, methods, parameters, schemas, responses, and security; it can generate references, contract tests, and SDKs. However, OpenAPI **does not by itself tell the story** of "place an order and track it until completion" or "what to do after a payment timeout".

Example excerpt of OpenAPI 3.1 (simplified schema):

```yaml
openapi: 3.1.0
info:
  title: Example Shop REST API
  version: 1.0.0
servers:
  - url: https://sandbox.api.example.com
    description: Sandbox
  - url: https://api.example.com
    description: Production
security:
  - bearerAuth: []
paths:
  /api/v1/orders:
    post:
      operationId: createOrder
      summary: Create an order
      description: |
        See the "Create your first order" guide for API call ordering,
        the meaning of PENDING status, and retry handling.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
          description: Stable key for the same order creation intent.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
            examples:
              singleItem:
                value:
                  items:
                    - productId: prod-101
                      quantity: 1
      responses:
        '201':
          description: Order resource created.
          headers:
            Location:
              description: Path to the newly created order resource.
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '409':
          description: Conflict, e.g. key used with a different payload.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '422':
          description: Syntactically valid request with business rule violation.
        '429':
          description: Rate limit policy exceeded.
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateOrderRequest:
      type: object
      required: [items]
      properties:
        items:
          type: array
          minItems: 1
          items:
            type: object
            required: [productId, quantity]
            properties:
              productId:
                type: string
              quantity:
                type: integer
                minimum: 1
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [PENDING, CONFIRMED, CANCELLED]
    ApiProblem:
      type: object
      properties:
        type:
          type: string
          format: uri
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
```

This is an **illustrative contract** for teaching structure; it does not yet include every endpoint, `202`, `GET operation`, `GET products`, all error codes, or webhook semantics. If the server actually has a `202` branch, OpenAPI must declare that response and the guide must explain it; do not let one say `201` while the other says `202`. Production APIs also need `GET`, pagination, validation (including `additionalProperties`/schema details as chosen), error models, security scopes, response examples, and links to guides.

### "Source of Truth" Boundaries

A practical division of responsibility:

- **OpenAPI** is the machine-readable source of verification for URLs/methods, headers, JSON schemas, statuses, security schemes, and basic examples.
- **Business rules** must live in code/contract tests and be described in guides: lifecycle, idempotency semantics, eventual consistency, cancellation, webhook ordering.
- **Guides** explain the goals, choices, and sequence for using the endpoints described by OpenAPI.
- **Generated SDKs** reduce boilerplate for building requests/parsing responses, but do not replace journey guides and error handling docs.

If the server uses Spring MVC, controller annotations, DTOs, validation, and error handlers must align with the documentation. Some tools can generate OpenAPI from annotations (or generate server stubs from OpenAPI), but **you should not hand-edit both the spec and DTOs without drift checks**. Pick one primary source and set up diff/tests before release.

### Journey Diagram and Reference Complement Each Other

```mermaid
flowchart TD
    U["Integrator goal"] --> G["Guide: scenario + flow"]
    G --> Q["Executable quickstart / recipe"]
    G --> R["OpenAPI / API Reference"]
    R --> S["Schemas, headers, statuses"]
    Q --> T["Test against sandbox and CI"]
    S --> T
    T --> D{"Contract matches server behavior?"}
    D -- "No" --> F["Fix code/spec/examples"]
    D -- "Yes" --> P["Publish docs + changelog"]
```

## 9. Java/Spring: The Contract Must Reflect Server Behavior

With Spring MVC, describe an endpoint from the integrator's perspective, then verify against the actual controller, validation, and error handler. Example:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import java.net.URI;
import java.util.List;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record CreateOrderItem(
    @NotBlank String productId,
    @Min(1) int quantity
) {}

record CreateOrderRequest(
    @NotEmpty List<@Valid CreateOrderItem> items
) {}

record OrderView(
    String id, String status, List<CreateOrderItem> items
) {}

@RestController
@RequestMapping("/api/v1/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<OrderView> create(
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request,
            Authentication authentication) {

        // Service resolves tenant/permissions from authenticated identity,
        // records idempotency state, and creates the resource transactionally.
        OrderView created = orders.create(
            authentication, key, request);

        return ResponseEntity
            .created(URI.create("/api/v1/orders/" + created.id()))
            .body(created);
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
            @PathVariable String id,
            Authentication authentication) {

        return ResponseEntity.ok(
            orders.findVisibleTo(authentication, id));
    }
}
```

`OrderService` is the business layer that must be implemented; do not rely solely on headers or the controller to guarantee idempotency/authorization. This sample is for the **`201 Created` branch** of the illustrative API. If the server accepts asynchronous work with `202`, the controller, response type, `Location`, and OpenAPI must all change accordingly; do not mix two contracts without explanation.

Details the documentation must reflect:

- `@RequestHeader("Idempotency-Key")` makes this header required in the current design; it must be represented accurately in OpenAPI.
- `@NotBlank`, `@Min(1)`, `@NotEmpty`/`@Valid` enforce input validation; on error, the error handler must return clear statuses, Problem Details structure, and stable codes.
- `Authentication` supplies the authenticated identity, but the service must still enforce resource/tenant authorization. `GET /orders/{id}` must never return another tenant's order.
- The resource created in `POST` must have a `Location` consistent with `GET`; the ID in the response and path must match.
- If a response includes `ETag`, `Cache-Control`, or rate-limit headers, the contract and examples must reflect them accurately.

### Testing the Journey via MockMvc, Not Just Individual Methods

Integration tests need to verify **the actual sequence of actions**:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@Test
void createThenReadOrderFollowsDocumentedJourney() throws Exception {
    // Example assumes the app has security, a test database, and mockMvc configured.
    // User "partner" has sufficient permissions on the test order.
    String payload =
        "{\"items\":[{\"productId\":\"prod-101\",\"quantity\":1}]}";

    MvcResult created = mockMvc.perform(post("/api/v1/orders")
            .with(user("partner"))
            .with(csrf())
            .header("Idempotency-Key", "doc-journey-test-001")
            .contentType("application/json")
            .content(payload))
        .andExpect(status().isCreated())
        .andExpect(header().exists("Location"))
        .andExpect(jsonPath("$.status").value("PENDING"))
        .andReturn();

    String location = created.getResponse().getHeader("Location");

    mockMvc.perform(get(location).with(user("partner")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").exists());
}
```

This is a **test skeleton**, not a standalone class with complete imports and configuration: it requires `MvcResult`, `@Test`, `MockMvc`, test data, Spring Security Test, transactions/database, and a real or fake `OrderService` depending on the test goal. `with(user(...))` and `with(csrf())` illustrate an application using session/CSRF mechanisms; if the product uses OAuth Bearer/JWT, configure `jwt()` and the corresponding security chain. **Never disable CSRF in production just to make an example run.**

In tests, also assert that retrying `POST` with the same key/payload does not create a second order, changing the payload with the same key is rejected, another user cannot read the resource, and response bodies/headers match OpenAPI. For a `202` journey, test `POST → GET operation → GET result` instead of only invoking the controller directly.

Endpoint and documentation testing still requires **browser/E2E tests** when journeys depend on CORS, cookies, SSE, or webhook tunnels: MockMvc does not prove that a browser permits reading cross-origin responses or that webhooks are actually delivered over the Internet.

## 10. "Docs as Code": Testing Examples and Contracts in CI

API documentation is part of the product. A once-working example can break when a field is renamed, authentication changes, or an API moves to asynchronous processing. If readers copy a command and get an error, developer experience degrades even when server code is "correct".

### Verification Layers to Have

| Layer | What to check | Example |
| --- | --- | --- |
| **Markdown/lint/link** | Headings, broken links, code fences, doc URLs | Links to endpoints/reference exist |
| **OpenAPI validation** | Syntax, `$ref`, schemas, duplicate operationId | Spec builds and parses cleanly |
| **Breaking-change detection** | Changes to endpoints, responses, fields, security, enums | CI warns when removing a response or adding a required field |
| **Schema examples** | Request/response examples match schema | `quantity` is a positive integer, `status` belongs to enum |
| **Contract/integration** | Real server returns status, headers, body per spec | `POST orders` returns `201 + Location` |
| **Runnable quickstart** | Commands in guides run against sandbox/test service | GET products, POST, GET order succeed |
| **Failure recipes** | `401`, `403`, `409`, `422`, `429` match error model | Reusing idempotency key with different payload returns documented code |
| **Security scanning** | No real tokens/keys/PII in docs/test logs | Secret scan and synthetic test data |
| **Release publication** | Docs site matches deployed version | Links to changelog, spec, SDK, and appropriate environment |

A conceptual pipeline:

```text
Change to controller/DTO/OpenAPI/guide
            |
            v
Lint Markdown + validate OpenAPI + check links
            |
            v
Check backward compatibility / examples schema
            |
            v
Start isolated test API + seed sandbox fixtures
            |
            v
Run documented HTTP journey end-to-end
            |
            v
Assert status/header/body + failure paths
            |
            v
Review docs diff + changelog + version
            |
            v
Publish docs matched to deployed API
```

Not every test has to run against a real vendor. For payment or shipping, use a sandbox/fake provider with clearly simulated behavior to avoid real charges or sending real emails/orders in CI. If the quickstart needs OAuth, issue short-lived test tokens via CI secret protection mechanisms; never hardcode credentials into Markdown.

### Validating Request/Response Examples Against Schemas

For example, write `request-body.json` for `POST /orders` and validate it against `CreateOrderRequest` in OpenAPI. If the docs use `productId` while the DTO changed to `sku`, validation must catch it. Passing schema validation alone **is not enough**: an example can still use an ID that does not exist in the sandbox, the wrong status, or lack access permissions.

Therefore, the strongest testing combines two layers:

1. **Static:** examples parse and satisfy schemas, with complete links and references.
2. **Runtime:** send requests to an actual test deployment and assert responses/statuses/side effects and the step sequence.

Similarly, `429` tests should only run in a test environment with a controllable rate limiter; never intentionally spam production to test documentation. If a public sandbox API has strict quotas, use a test server or fixture/contract tests instead.

### Avoid "Screenshot Examples That Are Left to Rot"

Illustrative files should be extracted from or reused by runnable request samples, or backed by a mechanism verifying that code blocks in docs stay in sync with tests. Do not maintain three independent copies of the same JSON payload across docs, Postman collections, and tests without a single source of truth or drift check.

For generated SDKs, run minimal smoke tests across the latest and supported versions. Documentation should never promise functions or signatures that do not exist in a published SDK release.

## 11. Symptom-Based Troubleshooting Guides

An "Error codes" page that only lists `401 Unauthorized` is not enough. Readers want to move from a symptom to a verifiable action.

### Scenario A: "curl returns 401 even though I have a token"

Check in order:

1. Is the base URL pointing to sandbox or production? Does the token match the issuer/audience, and has it expired?
2. Is the header formatted exactly as `Authorization: Bearer <token>`? Avoid accidentally adding brackets or extra spaces to the token.
3. Is the application using the exact auth method from the spec? API keys and Bearer tokens are not interchangeable.
4. Does the response include `WWW-Authenticate` or a documented error code?
5. If it still fails, record the **trace ID, route template, status, and timestamp** for support; do not send real tokens in tickets.

If `403` is returned, the token may be valid but lacks permissions or the resource belongs to another tenant. **Do not suggest disabling permission checks** in a quickstart just to get past errors.

### Scenario B: "POST timed out, I don't know if the order was created"

This is a dangerous business-logic failure:

- Do not immediately send a new request with a new key.
- Look up the operation or order by known ID; if the API specifies idempotency, retry **with the same key and payload** while the key's retention window is still valid.
- If the gateway returns `504`, side effects may have already occurred; do not treat a timeout as a rollback.
- If the state needs reconciliation, contact support with **non-sensitive** trace ID/reference keys according to the platform's data policy.

### Scenario C: "I'm seeing 429 while syncing the catalog"

- Read `Retry-After` (if present), respect rate-limit policy, and reduce concurrent jobs.
- Apply exponential backoff with jitter and an overall deadline.
- Resume from the saved cursor/checkpoint; do not recreate side-effecting tasks.
- Distinguish per-tenant quotas from `503` caused by temporary backend overload.

### Scenario D: "Webhooks arrive duplicated or out of order"

- Check whether you verified the signature over the raw body.
- Deduplicate by event ID and durably persist processed markers.
- When an older event arrives late, avoid overwriting a newer state with an older state.
- Use GET on the resource to reconcile; if sequence/version is supported, apply it per the contract.
- If replay is needed, use only the endpoint/procedure published by the provider.

### Scenario E: "The browser reports CORS, but curl works"

`curl` does not enforce the browser Same-Origin Policy. Inspect the frontend origin, response `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials` when using cookies, OPTIONS preflight, `Content-Type`, and custom headers. CORS is not authorization and will not fix a token lacking permissions. Never recommend setting `Access-Control-Allow-Origin: *` with credentialed requests; that is an invalid browser configuration. If cookies are needed, also account for `SameSite`/`Secure`, CSRF, and third-party cookie policies.

Every error-handling page should follow **searchable symptom → concrete checks → fix → when to contact support**, including request ID/trace ID, environment, and timestamp. Avoid writing only "contact support" without self-diagnosis steps.

## 12. Versioning, Contract Changes, and Migration Journeys

Documentation is part of compatibility. If `/api/v1/orders` gains new behavior, guides, OpenAPI, SDKs, and error recipes must all be updated in the same release.

Changes that commonly require evaluation:

- Changing URIs, methods, authentication, required fields, status/error codes, or state semantics.
- Changing default pagination, sorting, cursor lifetime, or `limit` bounds.
- Changing idempotency scope/TTL, retry semantics, or webhook event schemas/delivery.
- Changing environments, domains, certificates, quotas, timeouts, or policies.
- Adding an enum value: may not break schema validation in theory, but can break clients using exhaustive switches; compatibility expectations must be documented.

A migration page should include:

| Content | Question that must be answered |
| --- | --- |
| Who is affected? | Which versions/SDKs/clients rely on the old behavior? |
| When? | Announcement date, effective date, deprecation and sunset dates if applicable |
| What changed? | HTTP contract, fields, auth, statuses, events, quotas |
| What do I need to change? | Request/response mapping and before/after code examples |
| How do I verify? | Sandbox/test cases confirming the migration succeeded |
| Is there rollback/fallback? | How to revert to a supported version during the allowed window |

Example of turning a small change into actionable guidance:

```text
Before: GET /api/v1/products?page=2&pageSize=50
After:  GET /api/v2/products?limit=50&cursor=<opaque-cursor>

Actions:
1. Use response.page.nextCursor from the previous page.
2. Do not compute page + 1 or decode the cursor yourself.
3. Do not use a v1 cursor on v2.
4. Use a fixture with concurrent inserts/updates to verify snapshot rules.
```

The example above does not claim that any specific API has changed versions. Its purpose is to show that a migration guide must teach **how to change the sync loop**, rather than merely crossing out a query parameter on a reference page.

Avoid leaving a trail of old pages without version warnings and letting search engines send developers to outdated examples. Use version banners, canonical links, changelogs, and clear migration paths; link guides to the corresponding OpenAPI/SDK snapshot.

## 13. Measure Developer Experience by Outcomes, Not Page Count

Markdown page count, number of documented endpoints, or doc traffic **do not by themselves prove** that developers successfully integrated. Measure signals close to the journey:

| Metric | Definition | Caveats when interpreting |
| --- | --- | --- |
| **Time to first successful call** | From starting the quickstart to the first test request receiving the expected status and body | Distinguish missing permissions/account setup from unclear docs |
| **Time to first end-to-end success** | From starting to creating and retrieving a resource per the goal | Measures dependent steps and error handling, not just a single GET |
| **Task completion rate** | Share of test users completing the scenario journey | Must clearly define the user cohort and success conditions |
| **Retry/error recovery success** | Completion rate after intentional errors in sandbox | Tests same key, cursor, expired token, 429 |
| **Search refinement / dead-end rate** | Readers repeatedly searching without opening the right guide/reference | Do not assume every repeat search means bad docs |
| **Support tickets per integration stage** | Repeated questions during auth, pagination, webhooks, migration | Categorize topics; many tickets may reflect API bugs |
| **Example pass rate in CI** | Share of code snippets/HTTP journeys still passing | A green pipeline does not cover every real-world scenario |
| **Docs freshness/contract drift** | Lag from server change until docs/spec/SDK match | Must be tracked by release/version |

### Designing a Short Usability Test

Invite someone unfamiliar with the API to complete the task: "Use the sandbox to create an order for an available product and check its status." Give them only the developer portal starting point and appropriate test permissions. Observe:

1. Where do they find the quickstart, do they understand prerequisites, or do they hit dead ends?
2. Do they authenticate successfully without guessing how to send headers?
3. Do they know to select a product ID from the API instead of hardcoding a nonexistent ID?
4. Do they recognize that `201` differs from `202` and know when it is complete?
5. If they hit an intentional `401` or timeout, how long does it take to find the next step?
6. Do they copy real tokens into logs/tickets while debugging?

Measure outcomes by task and gather qualitative feedback. For example, if 8/10 users complete the first GET request but only 2/10 create an order because they do not understand `Idempotency-Key`, prioritize fixing **the order-creation guide**, rather than merely adding one line to the header description in the reference.

### Developer Experience Also Lives Outside Written Docs

Supporting factors include: a stable sandbox, reproducible fixtures, self-service credentials, standardized error codes, webhook test delivery, example repos, clear SDK versions, sample Postman/Insomnia collections, good search and navigation, and support/changelogs with clear SLAs. Great docs cannot compensate for an API missing sandbox permissions or server behavior differing from the contract; conversely, a great API whose docs force users to guess is also hard to integrate.

## 14. Editorial Checklist for a REST API Journey

Before publishing a how-to page to the developer portal, review:

| Question | Acceptance criteria |
| --- | --- |
| Does the reader know **what goal** they are completing? | States the outcome and target audience |
| Are prerequisites clear? | Environment, permissions, test secrets, sample data, tools |
| Is the first step runnable? | Exact base URL and request, no imaginary endpoints |
| Does every step have verifiable output? | Status, headers, IDs, sample fields/values matching contract |
| Are asynchronous branches covered? | `201/202`, operation status, and completion semantics are clear |
| Is retry/idempotency guidance included? | No duplicate side effects on timeout/retry |
| Are pagination/caching explained accurately? | Cursor/snapshot, ETag/Cache-Control match actual behavior |
| Is security presented in context? | Auth, authorization, CORS/CSRF if applicable, never log secrets |
| Are errors and rate limits handled? | `401/403/409/422/429/503/504` branches per contract |
| Are code snippets/tests reproducible? | Valid schema, sandbox data, re-runnable in CI |
| Are there links to the right reference version? | Readers can drill down without losing context |
| Is there a path forward after the quickstart? | Advanced guides, operations, changelog, support |

### Skeleton Template for Writing a New Guide

```markdown
  # [Verifiable goal: e.g., Sync Products]

## When to use this guide
Describe the reader, scenario, and outcome.

## Before you begin
Permissions, environment, test data, protected secrets.

## Step 1 — [Action]
Runnable HTTP/curl/Java or SDK snippet.
Expected result: status, response fields, example.

## Step 2 — [Next action]
Reference endpoint/schema; handle intermediate states.

## If something fails
Symptoms, error codes, retry/rollback/reconciliation, trace ID.

## Verify completion
How to check the resource and side effects.

## Next steps
Advanced guides, API reference, migration/troubleshooting.
```

This template does not force every page to be long: a quickstart should follow the **shortest happy path** and link to advanced guides; payment/webhook guides may need more technical branches due to higher risk. The constant is **a verifiable outcome and a clear path**.

## 15. Practice Exercises

**Exercise 1 — Turn reference into a user journey.** A doc set only has `GET /products`, `POST /orders`, and `GET /orders/{id}` with JSON schemas. Write a quickstart for a backend partner to create their first order: prerequisites, sandbox credentials, request, response, status, `Location` header, and verification steps. State clearly when `202 + operation` instructions are needed.

**Exercise 2 — Scenario and bottleneck matrix.** For four personas (new developer, backend integrator, mobile developer, and operations partner), build a matrix of **goal → endpoints → risks → required docs → completion criteria**. Identify two topics that should be written separately as concept/reference pages rather than copied into every guide.

**Exercise 3 — Pagination with errors.** An API uses `nextCursor`, with at most 100 products per page. A client fetches 4 pages and then receives `429 Retry-After: 3`. Design pseudocode to resume from the valid cursor with a retry budget, jitter, checkpoints, and idempotent upserts. Analyze what happens if the catalog changes between pages, and what information the server must publish to guarantee snapshots.

**Exercise 4 — Timeout after POST.** A client sends an order creation request; the gateway times out after the server already wrote the order. The integrator retries with a new `Idempotency-Key` and creates a second order. Write a short guide explaining the root cause, how to reuse the key, how to query the operation/order, and how to test using two POSTs with the same key.

**Exercise 5 — Webhooks.** Write a recipe to receive `order.updated` over HTTPS, verify the signature over raw body bytes, prevent replay, persist to a durable inbox, and ACK quickly. Test duplicate delivery and out-of-order events. Identify which parts must come from the provider's documentation rather than being assumed.

**Exercise 6 — Sync OpenAPI and Spring.** Suppose the controller changes `@PostMapping("/orders")` to return `202` and a `Location` pointing to an operation. Update OpenAPI, response examples, quickstart, MockMvc tests, and SDK expectations. Design a CI gate to catch if any of these parts was not updated.

**Exercise 7 — Evaluate documentation.** Observe 10 new users trying to complete "create an order and view its status". Seven call GET products successfully, 4 create an order, and only 2 know to poll the operation. Which page do you fix first, and which metrics do you use to evaluate the fix? Propose a follow-up usability test that includes `401` and `429` errors.

### Self-Check Questions

Can you answer: **After reading a guide page, what can the integrator complete?** Are there prerequisites, sample data, success indicators, timeout/idempotency handling, error branches, and a path to the reference? Are code samples re-run after every API change? If the reader hits an error at step three, can they decide the next action on their own or do they have to guess?

## References

- [OpenAPI Specification — Official](https://spec.openapis.org/oas/latest.html)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [RFC 6585 — Additional HTTP Status Codes (429)](https://www.rfc-editor.org/rfc/rfc6585)
- [Spring Framework — Spring MVC Annotated Controllers](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller.html)
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html)
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [Diátaxis — A systematic approach to technical documentation](https://diataxis.fr/)
