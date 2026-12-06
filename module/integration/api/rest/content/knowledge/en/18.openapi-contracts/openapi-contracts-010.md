# Examples of Success, Errors, Pagination, and Conditional Requests

## 1. OpenAPI Examples Are Part of the Contract, Not Decorative Data

A development team publishes **GET /orders**, **POST /orders**, and **PATCH /orders/{id}**. OpenAPI only states that endpoints may return JSON and statuses **200/201/400/412**. Backend understands the statuses, yet frontend still has to guess: does an empty list return **[]** or **items: []**? Do errors include a business code? Which **If-Match** does PATCH expect? Does the order-creation response contain **Location** or only an ID?

**Examples in OpenAPI** close that gap with concrete request/response pairs that match schemas and carry the right HTTP codes, headers, and payloads. A good set of examples covers **the success path, empty lists, client errors, and conditional updates/revalidation**. However, an example **does not automatically become a validation rule**: real constraints still live in schemas, parameters, responses, and API logic.

In the **INTEGRATION_API_REST** module, this lesson focuses on how REST API contract authors use OpenAPI to align **resources/URIs, methods, statuses, pagination, caching, idempotency, authentication, errors, and Java/Spring testing**. Instead of listing every OpenAPI syntax detail, we build a sample contract for an Orders API and verify it from multiple angles.

### Objectives

After this lesson, you can:

1. Distinguish the placement of **schema.example**, **Media Type Object example/examples**, and **components.examples**.
2. Write accurate examples for **200, 201, 204**, **application/problem+json** errors, empty lists, and paginated lists with a next page.
3. Describe **ETag, If-None-Match/304, If-Match/412, 428** in contracts and understand example limitations.
4. Design examples that never leak real data and avoid contradictions across responses, security, pagination, and access control.
5. Implement and test the contract using Spring MVC, MockMvc, and OpenAPI checks.

## 2. Placing Examples in the Right OpenAPI Location

| Location in OAS 3.0.3 | Meaning |
|---|---|
| **Schema Object: example** | Generic sample of a property or data type; does not represent a whole response |
| **requestBody/response content: example** | Single sample body for a specific media type |
| **content: examples** | Multiple named samples such as **empty, withNext, stale**; each entry has **value** or **$ref** to an Example Object |
| **components.examples** | Reuse samples across multiple operations |
| **parameter/header: example/examples** | Illustrates limit, cursor, ETag, or Location, consistent with its schema |

Within the same **Media Type Object**, **example** and **examples** are mutually exclusive. A **404** error response example belongs under **responses."404".content.application/problem+json.examples**, not inside the 200 response's `Order` schema. An Example Object can use **summary, description, value**, or **externalValue** to reference external data; never use `value` and `externalValue` together.

When using **$ref**, distinguish **#/components/schemas/Order** (data type rules) from **#/components/examples/EmptyPage** (a sample body). Examples must satisfy type, required, enum, and nullable constraints; a valid example does not introduce new constraints by itself. The full OpenAPI spec in section 5 illustrates using **example**, **examples**, and **components.examples** together.

## 3. Orders API Context and Contract Assumptions

| Endpoint | Purpose | Primary Examples |
|---|---|---|
| **GET /orders?status=...&limit=...&cursor=...** | List orders within caller's scope | **200** with `items` and `page`; may be empty |
| **POST /orders** | Create an order | **201**, `Location`, `ETag`, and body |
| **GET /orders/{id}** | Read one order | **200** with `ETag` or **304** with `If-None-Match` |
| **PATCH /orders/{id}** | Change status | **200** when `If-Match` matches; **412** when stale; **428** if missing |

The API uses **Bearer authentication**; order data, pagination metadata, and validators are visible only according to **authenticated permissions**. `Order` has **id, status, totalAmount, version**; amounts use integer VND in the examples. Status filter accepts **DRAFT/CONFIRMED/CANCELLED**, `limit` is **1–100**, `cursor` is an opaque token; empty filtered results still return **items: []**. PATCH only permits changing **status** under a constrained Merge Patch contract. All IDs, values, hosts, and tokens below are **synthetic data**.

**201 Created** fits successful resource creation; **204 No Content** fits successful operations returning no body; **202 Accepted** fits accepted requests whose processing is not yet complete. Never pick a status code merely because a body is long or short.

## 4. Writing Examples for Non-Empty, Empty, and Next-Page Lists

### 4.1. Same Schema for Both States

Paginated list response with a next page:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache

{
  "items": [
    {"id":"ord-101","status":"DRAFT","totalAmount":250000,"version":1},
    {"id":"ord-102","status":"DRAFT","totalAmount":175000,"version":2}
  ],
  "page": {
    "limit": 2,
    "nextCursor": "cursor-next-opaque",
    "hasNext": true
  }
}
~~~

When a valid filter yields no matches:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache

{
  "items": [],
  "page": {
    "limit": 20,
    "nextCursor": null,
    "hasNext": false
  }
}
~~~

**Do not change the data type to `null`**, do not return **404** merely because zero elements matched, and do not switch to **204** if clients expect a consistent schema and metadata. **nextCursor** is an opaque token; clients must not infer its contents/ID or construct it by guessing.

### 4.2. Distinguishing Empty Results from Invalid Parameters

| Request | Example Behavior |
|---|---|
| `status=CONFIRMED`, no matching orders | **200** with `items: []` |
| `status=UNRECOGNIZED` | **400**, code **INVALID_STATUS_FILTER** |
| `limit=0` or `limit=1000` | **400**, code **INVALID_LIMIT** |
| Tampered or invalid `cursor` | **400**, code **INVALID_CURSOR** |
| Unauthenticated | **401**; never return a fake empty list |
| Unauthorized for a specific resource | **403** or hiding **404** per policy |

Cursors must be authenticated and bound to meaningful factors such as **filter, sort, snapshot/expiry, and tenant scope**, otherwise they can return wrong results or leak data. Stable ordering, such as **createdAt DESC, id DESC**, helps avoid duplicate or missing items during pagination. If the contract involves eventual consistency, document the limits of paging across mutating data.

## 5. Sample OpenAPI 3.0.3 Contract

The abbreviated document below covers **all four flows**: 200 list populated/empty, 201 create, 304 conditional GET, and 412/428 conditional PATCH. Examples appear under the matching statuses and media types; production specs can extend this with 401/403/409/429 responses per API policy.

~~~yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.0.0
security:
  - bearerAuth: []

paths:
  /orders:
    get:
      summary: List orders within permitted scope
      parameters:
        - in: query
          name: status
          schema:
            type: string
            enum: [DRAFT, CONFIRMED, CANCELLED]
        - in: query
          name: limit
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - in: query
          name: cursor
          description: Opaque pagination token
          schema: {type: string}
      responses:
        "200":
          description: Page of data, possibly empty
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderPage"
              examples:
                withNext:
                  value:
                    items:
                      - {id: ord-101, status: DRAFT, totalAmount: 250000, version: 1}
                    page: {limit: 1, nextCursor: cursor-next-opaque, hasNext: true}
                empty:
                  $ref: "#/components/examples/EmptyPage"
        "400":
          description: Invalid query parameter
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
              examples:
                invalidLimit:
                  value:
                    type: https://api.example.test/problems/invalid-query
                    title: Invalid query
                    status: 400
                    code: INVALID_LIMIT

    post:
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [totalAmount]
              properties:
                totalAmount: {type: integer, minimum: 1}
            example: {totalAmount: 250000}
      responses:
        "201":
          description: Order created
          headers:
            Location:
              schema: {type: string, format: uri-reference}
              example: /orders/ord-101
            ETag:
              schema: {type: string}
              example: '"ord-101-v1"'
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
              example:
                id: ord-101
                status: DRAFT
                totalAmount: 250000
                version: 1
        "409":
          description: Business conflict

  /orders/{id}:
    parameters:
      - in: path
        name: id
        required: true
        schema: {type: string}
        example: ord-101
    get:
      summary: Read an order with conditional revalidation
      parameters:
        - in: header
          name: If-None-Match
          schema: {type: string}
          example: '"ord-101-v1"'
      responses:
        "200":
          description: Current representation
          headers:
            ETag:
              schema: {type: string}
              example: '"ord-101-v1"'
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
              example:
                id: ord-101
                status: DRAFT
                totalAmount: 250000
                version: 1
        "304":
          description: Validator matched; no response body
          headers:
            ETag:
              schema: {type: string}
              example: '"ord-101-v1"'
        "404":
          description: Order absent/not disclosed
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
    patch:
      summary: Conditionally update status
      parameters:
        - in: header
          name: If-Match
          required: true
          schema: {type: string}
          example: '"ord-101-v1"'
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              required: [status]
              additionalProperties: false
              properties:
                status:
                  type: string
                  enum: [CONFIRMED, CANCELLED]
            example: {status: CONFIRMED}
      responses:
        "200":
          description: Updated
          headers:
            ETag:
              schema: {type: string}
              example: '"ord-101-v2"'
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
              example:
                id: ord-101
                status: CONFIRMED
                totalAmount: 250000
                version: 2
        "409":
          description: Conflicting business state
        "412":
          description: If-Match version mismatch
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
              examples:
                stale:
                  $ref: "#/components/examples/StaleOrder"
        "428":
          description: Missing required If-Match
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"

components:
  securitySchemes:
    bearerAuth: {type: http, scheme: bearer}
  schemas:
    Order:
      type: object
      required: [id, status, totalAmount, version]
      properties:
        id: {type: string}
        status: {type: string, enum: [DRAFT, CONFIRMED, CANCELLED]}
        totalAmount: {type: integer, format: int64, minimum: 0}
        version: {type: integer, minimum: 1}
    OrderPage:
      type: object
      required: [items, page]
      properties:
        items:
          type: array
          items: {$ref: "#/components/schemas/Order"}
        page:
          type: object
          required: [limit, nextCursor, hasNext]
          properties:
            limit: {type: integer, minimum: 1, maximum: 100}
            nextCursor: {type: string, nullable: true}
            hasNext: {type: boolean}
    ApiProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
        correlationId: {type: string}
  examples:
    EmptyPage:
      summary: Valid filter returning 0 orders
      value:
        items: []
        page: {limit: 20, nextCursor: null, hasNext: false}
    StaleOrder:
      summary: Update based on stale ETag
      value:
        type: https://api.example.test/problems/stale-order
        title: Precondition Failed
        status: 412
        code: STALE_ORDER
        detail: Order has changed, GET again before updating.
~~~

**Reading the example along 4 axes:** **schemas** constrain values, **parameters** describe query and conditional headers, **responses** bind statuses/headers/bodies, and **security** declares authentication requirements. Production specs also need full 401/403/404/422/429 coverage, cache policies, `Idempotency-Key`, and product-level error mappings. A syntactically valid document does not prove runtime obeys the contract.

## 6. Placing Error Examples Under the Right Status and Media Type

**RFC 9457 Problem Details** standardizes **type, title, status, detail, instance**. APIs can add **code, correlationId, violations** as extension members. Error samples must agree with actual HTTP status codes and never leak exception messages or stack traces in public responses.

Example of a client sending **PATCH** with a stale ETag:

~~~http
PATCH /orders/ord-101 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "ord-101-v1"

{"status":"CONFIRMED"}
~~~

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store
X-Correlation-ID: 89035e18-e704-4e1c-8d84-4c3b8d409065

{
  "type":"https://api.example.test/problems/stale-order",
  "title":"Precondition Failed",
  "status":412,
  "detail":"Order has changed. GET again before updating.",
  "code":"STALE_ORDER",
  "correlationId":"89035e18-e704-4e1c-8d84-4c3b8d409065"
}
~~~

| Status Code | When Used in Example | Sample App Code |
|---|---|---|
| **400 Bad Request** | Status filter outside enum, invalid limit, malformed cursor | `INVALID_FILTER`, `INVALID_LIMIT` |
| **401 Unauthorized** | No valid authentication; Bearer response includes `WWW-Authenticate` when appropriate | `UNAUTHENTICATED` |
| **403 Forbidden** | Caller is authenticated but lacks permission; 404 may be used to hide existence | `FORBIDDEN` |
| **404 Not Found** | Order resource absent/not disclosed; **never use for empty collection** | `ORDER_NOT_FOUND` |
| **409 Conflict** | Cannot transition state per business rules | `INVALID_STATE_TRANSITION` |
| **412 Precondition Failed** | `If-Match` supplied but not satisfied | `STALE_ORDER` |
| **422 Unprocessable Content** | Syntactically valid content violating published rules | `INVALID_ORDER_AMOUNT` |
| **428 Precondition Required** | Client omitted mandatory `If-Match` on PATCH | `IF_MATCH_REQUIRED` |
| **429 Too Many Requests** | Rate limit; may include `Retry-After` | `RATE_LIMITED` |

**400, 409, 412, and 422 are not interchangeable.** An example with **status: 412** inside the body while the HTTP response is 409 is a contradiction. Likewise, **type URIs** must be stable per problem kind rather than reusing one type for every error just to keep a single JSON sample.

Never publish only **default: 500** and skip predictable errors. Declaring key 4xx responses helps SDKs, clients, and contract tests separate input validation, authorization, conflicts, and retries.

## 7. Conditional Requests: Status and Header Examples Matter More Than Bodies

### 7.1. GET, `If-None-Match`, and 304

A normal GET returns the representation and validator:

~~~http
GET /orders/ord-101 HTTP/1.1

HTTP/1.1 200 OK
ETag: "ord-101-v1"
Cache-Control: private, no-cache
Content-Type: application/json

{"id":"ord-101","status":"DRAFT","totalAmount":250000,"version":1}
~~~

A client with a cached copy sends **If-None-Match**. If the selected representation is unchanged and HTTP conditions hold, the server returns:

~~~http
GET /orders/ord-101 HTTP/1.1
If-None-Match: "ord-101-v1"

HTTP/1.1 304 Not Modified
ETag: "ord-101-v1"
Cache-Control: private, no-cache
~~~

**304 carries no representation body.** In OpenAPI, declare it under **responses."304"** with the required headers and **without `content.application/json` or a `{}` body example**. Clients must already hold a valid stored copy to reuse data. If the representation changed, the server returns **200 with the new body and new validator**.

### 7.2. PATCH, `If-Match`, and 412

**If-Match** uses **strong comparison**. When two clients read ETag v1 and simultaneously PATCH different statuses, the server must guard condition checking and resource writes **atomically** if the contract aims to prevent lost updates. One request succeeds with ETag v2, while the other receives **412**.

Do not treat 412 like a generic **409**. **409** is for business conflicts—for example, transitioning **CANCELLED → CONFIRMED** when forbidden, even if the current ETag matches. **428** expresses that the endpoint requires a precondition header that the client omitted.

**Weak ETags** do not satisfy `If-Match` under strong comparison; **`If-Match: *`** has its own semantics (current representation exists) and never bypasses authorization. A naive parser comparing a raw string to one ETag fails to support full header syntax; use tested HTTP mechanisms rather than oversimplifying production logic.

### 7.3. Conditional Examples Do Not Replace Database Update Rules

If a service merely executes:

~~~text
READ current version
if client ETag == current ETag:
    UPDATE row without version condition
~~~

then two concurrent transactions can both pass the check and overwrite each other. At the persistence layer, use **`@Version`, conditional `UPDATE` (compare-and-swap), locking, or an equivalent atomic mechanism**. Contract tests must verify the final state, not just an OpenAPI example response.

### 7.4. 204 and 304 Are Not "Empty JSON"

An endpoint **DELETE /orders/{id}** that finishes with no response body can specify **204 No Content**. In OpenAPI:

~~~yaml
responses:
  "204":
    description: Deleted successfully, no response body
~~~

**Do not add `content.application/json.example: {}`** to a 204 response. For **304**, likewise omit response content; the difference is that 304 serves conditional revalidation. **200 with `items: []`** is the proper way to represent a valid collection with zero elements.

## 8. Security, Caching, and Sample Data in Documentation

OpenAPI shows that the API uses **HTTP Bearer**, yet declaring a security scheme **does not protect the server**; middleware and services must still validate tokens and check permissions on **every resource/tenant**.

| Contract Risk | Mitigation |
|---|---|
| Copying real tokens into request examples | Use placeholders; never embed Authorization secrets in specs |
| Response samples containing real emails, orders, or IDs | Use minimal synthetic data; never expose production PII |
| Asymmetric 404s leaking other tenants' resources | Define a consistent 403/404 hiding policy |
| Cursors exposing tenant/ID or allowing tampering | Opaque tokens, authenticated/scope-checked, with expiry when needed |
| Private cached responses shared across users | Use **private** or **no-store** per sensitivity; do not rely solely on bearer tokens |
| Returning 304 before authorization | Verify permissions before allowing reuse of private representations |
| Problem Details reflecting input, SQL, or exceptions | Redact, use stable codes, and keep `detail` safe |
| ETag example based on one field while body varies by permissions | Validators must reflect the selected representation and relevant variants |

When responses vary by language, representation, or encoding, evaluate **Vary** accordingly; when data depends on user/tenant, simply setting **Vary: Authorization** does not equate to authorization. Examples showing **Cache-Control** must match actual personalization semantics.

**A good example must also be safe to copy:** API clients and interactive docs can send sample payloads automatically; never include production accounts, sensitive internal paths, private keys, or side-effecting operations that become dangerous if learners try them against real environments.

## 9. Java/Spring: Statuses, Validators, and Transactions Must Match the Contract

This Spring Framework 6+ example illustrates **conditional GET** and **PATCH requiring `If-Match`**. Types **OrderService, OrderView, VersionedOrder** are application abstractions.

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
            @PathVariable String id,
            Principal caller,
            WebRequest webRequest) {

        VersionedOrder order = service.findVisible(id, caller);
        String etag = order.strongEtag(); // Includes double quotes.
        CacheControl cache = CacheControl.noCache().cachePrivate();

        if (webRequest.checkNotModified(etag)) {
            return ResponseEntity.status(304)
                .eTag(etag).cacheControl(cache).build();
        }
        return ResponseEntity.ok()
            .eTag(etag).cacheControl(cache).body(order.view());
    }

    @PatchMapping(
        path = "/{id}",
        consumes = "application/merge-patch+json"
    )
    ResponseEntity<OrderView> changeStatus(
            @PathVariable String id,
            @RequestHeader(name = "If-Match", required = false)
                String ifMatch,
            @RequestBody StatusPatch patch,
            Principal caller) {

        if (ifMatch == null || ifMatch.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_REQUIRED);
        }
        VersionedOrder updated =
            service.updateIfMatch(id, patch.status(), ifMatch, caller);
        return ResponseEntity.ok()
            .eTag(updated.strongEtag()).body(updated.view());
    }
}
~~~

This example requires Spring MVC/HTTP imports, `Principal`, and project DTO/domain classes. **The service must verify permissions before returning an ETag**, evaluate `If-Match` with syntactically accurate strong-validator matching, and perform atomic updates via **`@Version`/conditional UPDATE**. Comparing ETags in the controller followed by an unconditional write is insufficient. For creation, POST should use **`ResponseEntity.created(location).eTag(etag).body(order)`** to match the 201 example.

When the version changes, map **StaleOrderException** to **412** via **`@RestControllerAdvice` + `ProblemDetail.forStatus(HttpStatus.PRECONDITION_FAILED)`**, adding safe **`type/title/code`**. Missing `If-Match` returns **428**; invalid state transitions return **409** per contract. Never let a catch-all handler swallow validation, auth, or framework errors into an arbitrary status. Merge Patch implementations must explicitly handle **absent vs. null fields** and reject fields forbidden by the schema.

## 10. Testing OpenAPI Against Real Responses

A parseable YAML document can still contain **schema-violating examples, broken `$ref`s, or statuses/headers that disagree with runtime**. Verify across three layers: **lint/validate OpenAPI**, **HTTP integration/MockMvc**, and **contract tests** checking status, media types, headers, and schemas against the spec.

MockMvc assertion examples (assuming **`MockMvc mockMvc`**, fixtures, authorized principal, and security/CSRF configured):

~~~java
// Valid filter with no orders: still 200 + items array.
mockMvc.perform(get("/orders")
        .with(user("alice"))
        .param("status", "CANCELLED"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.items", hasSize(0)))
    .andExpect(jsonPath("$.page.hasNext").value(false));

// GET provides ETag; conditional request gets 304 with no body.
MvcResult first = mockMvc.perform(
        get("/orders/{id}", id).with(user("alice")))
    .andExpect(status().isOk())
    .andExpect(header().exists("ETag"))
    .andReturn();
String etag = first.getResponse().getHeader("ETag");
mockMvc.perform(get("/orders/{id}", id)
        .with(user("alice"))
        .header("If-None-Match", etag))
    .andExpect(status().isNotModified())
    .andExpect(content().string(""));

// PATCH missing precondition: 428, data unchanged.
mockMvc.perform(patch("/orders/{id}", id)
        .with(user("alice")).with(csrf())
        .contentType("application/merge-patch+json")
        .content("{\"status\":\"CONFIRMED\"}"))
    .andExpect(status().is(428));
~~~

Static imports for MockMvc, Hamcrest, Security Test, and `MvcResult` belong in real test classes; **`@WithMockUser`/`user()` do not replace testing real Bearer tokens through gateways**. Add tests for POST returning **201 + `Location` + `ETag`**, PATCH with the current ETag returning 200, then PATCHing again with the stale ETag returning **412** without altering data. For true concurrency, fire two PATCHes with the same ETag against a real DB and assert at most one update succeeds.

| Test Group | Required Evidence |
|---|---|
| **Examples vs. schema** | `empty.nextCursor` as `null` must be allowed by schema; enums/required fields match |
| **HTTP status/headers** | 201 includes `Location`; 304 has no body; 412/428 trigger under exact conditions |
| **Pagination** | Next page includes `nextCursor`; empty page has `items: []` and `hasNext=false` |
| **Security** | Another tenant cannot read bodies, ETags, or private cached responses |
| **Problem Details** | HTTP status matches body `status`; right `code`, and `detail` leaks no secrets |
| **Drift** | Changing a field/enum/status in the server makes contract tests fail |

**Do not only snapshot JSON:** assert HTTP status codes, headers, `Content-Type`, and final data state. Examples help humans understand the API; contract tests catch when examples fall out of date as software evolves.

## 11. Practice Exercise: Completing Examples for a Products API

Another API exposes:

~~~text
GET   /products?category=stationery&limit=10&cursor=...
GET   /products/{id}
PATCH /products/{id}
~~~

**Contract:** the list contains only products the caller is permitted to view; returns 200 with **items/page** even when empty; GET on one product returns a strong ETag; PATCH updating price requires `If-Match`. Errors use **application/problem+json** with stable codes.

**Tasks:**

1. Write two **examples** for the 200 response of GET collection: one page with more results, one empty page. Place them under the right media type.
2. Describe query `limit` (**integer 1–50**), `cursor`, and error **400 INVALID_CURSOR**.
3. Write examples for **GET 200 + `ETag`**, **GET 304 without body**, **PATCH 412 `STALE_PRODUCT`**, and **PATCH 428 `IF_MATCH_REQUIRED`**.
4. Propose one test verifying stale PATCH **does not overwrite price**, one test blocking cross-tenant product leaks, and one test proving an empty page **is not 404**.
5. Identify errors in the following specs: **304** response has body **{}**; **412** response has body status **409**; empty collection has **items: null** while schema defines a non-nullable array.

**Suggested answers:** Collection GET examples go under **responses."200".content.application/json.examples** sharing a schema with **items: array**. For valid filters, an empty page returns 200 with **items: []**. GET with `If-None-Match` matching `ETag` can return 304 **with no content**; PATCH with a stale `If-Match` must return 412, and missing the required precondition returns 428. All three errors in question 5 violate HTTP semantics or schema rules; tests must fail to force fixing docs or runtime.

## 12. Checklist and References

- [ ] Every example sits under the exact **operation, response status, media type** and matches the schema (types, enums, required, nullable).
- [ ] Distinguished **example** and **examples**, reusing via **components.examples** when helpful; never confused schema `$ref` with example `$ref`.
- [ ] 200 empty page and populated page share the same schema; `cursor`, `limit`, and filters have explicit contracts.
- [ ] 201 includes `Location` when creating resources; 204/304 omit sample bodies; 200/304 carry accurate ETags.
- [ ] PATCH defines `If-Match`, 412, and 428 clearly; backend performs atomic version checks.
- [ ] 4xx/5xx use safe Problem Details whose body `status` matches the HTTP status.
- [ ] Security, tenant isolation, `Cache-Control`, pagination metadata, and examples exclude real data and secrets.
- [ ] OpenAPI is linted/validated; MockMvc/HTTP integration and contract tests verify status, headers, bodies, and final state.

References: [OpenAPI Specification 3.0.3](https://spec.openapis.org/oas/v3.0.3.html) — Example, Media Type, Parameter, Header, and Response Objects; [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — conditional requests and statuses; [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457); [Spring MVC — Error Responses](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html).

**Takeaway:** Good OpenAPI examples are **verifiable HTTP contracts**: populated and empty responses share consistent schemas, errors are structured, pagination carries metadata, and conditional requests use accurate validators and statuses; Java/Spring and tests must enforce exactly what the documentation publishes.
