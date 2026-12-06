# Request content in GET, HEAD, DELETE and interoperability limits

When designing REST APIs, a frequent debate is: **may GET, HEAD, or DELETE carry a request body?** Learners may see an HTTP client send JSON with GET and a Spring controller read it, only for a browser or API gateway to reject it. Some teams conclude "HTTP forbids bodies in GET"; others conclude "it works on my machine, so just use it." Both views miss the most important part: **ability to transmit content on the wire differs from semantics standardized by HTTP and understood consistently by intermediaries**.

This lesson belongs to the **HTTP Methods** section of the INTEGRATION_API_REST module, focusing on REST contracts grounded in resources, URIs, methods, and status codes. Through Java/Spring and raw HTTP examples, you will learn when to use query parameters, conditional headers, or POST to create task resources, and how to test actual paths across clients, proxies, WAFs, caches, and origin servers.

## 1. Learning objectives

After this lesson, learners can:

1. Explain what **request content** is and distinguish it from **response content**.
2. Accurately describe the semantic status of request bodies in **GET, HEAD, and DELETE** under HTTP Semantics (RFC 9110), without equating "bytes can be sent" with "has standard meaning."
3. Design APIs for lookup, metadata checks, resource deletion, and bulk deletion with suitable URIs, methods, preconditions, and response codes.
4. Identify interoperability risks across browser Fetch APIs, proxies, caches/CDNs, gateways, WAFs, client generators, and Java/Spring controllers.
5. Write OpenAPI contracts, implementations, and tests that avoid relying on request bodies lacking general semantics.

## 2. Distinguishing message framing, request content, and response content

An HTTP request is described by **method, target URI, header fields, and optional content**. How content is transmitted depends on protocol version: HTTP/1.1 uses message framing; HTTP/2 and HTTP/3 transmit data via frames. Having or lacking content bytes **does not alter the standard meaning** of the method.

Consider two illustrative messages:

~~~http
GET /v1/products?category=camera HTTP/1.1
Host: api.example.test
Accept: application/json

~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60

{"items":[{"id":"p-1","name":"Camera A"}]}
~~~

The first message is a **GET request without content**; the JSON in the second message is **response content**. That GET typically receives JSON **does not mean** GET needs JSON in the request.

HTTP/1.1 can still frame a GET request containing bytes:

~~~http
GET /v1/products HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 21

{"category":"camera"}
~~~

The message above is shown **to analyze interoperability issues**, not as an API recommendation. Some servers can read those 21 bytes. However, **GET request content has no generally defined HTTP semantics**, and you cannot rely on it to alter the meaning or target of a request under a universal HTTP contract.

### 2.1. "Can be transmitted" differs from "should be designed"

Three layers must be kept separate:

| Layer | Question | What can happen |
|---|---|---|
| **Wire framing** | Are content bytes present in the message? | Possible, depending on client and protocol |
| **HTTP semantics** | What standard meaning does the method assign to that content? | GET, HEAD, DELETE define no general semantics for request content |
| **Applications and intermediaries** | Do clients, proxies, caches, and frameworks forward and interpret content consistently? | May support, ignore, block, reject, or handle differently |

The **Content-Type header** only describes the media type of content if present; it does not turn JSON in GET into an HTTP-standardized filter. **Content-Length** describes framing, not what meaning the request should carry. Conversely, having no body does not make GET/HEAD/DELETE "missing required data" just because an application can accept parameters.

## 3. Rules for GET, HEAD, and DELETE

### 3.1. GET: retrieving a resource representation

GET requests transferring the current representation of the **target resource**. GET is **safe** (the client requests no application state change) and **idempotent** by standard semantics. It is also the primary method of HTTP caching.

Under HTTP Semantics, **request content in GET has no generally defined semantics**. Sending content can cause some implementations to reject requests or close connections over request smuggling concerns. Clients **SHOULD NOT** generate content in GET unless communicating directly with an origin server that explicitly signals its purpose and support; origin servers **SHOULD NOT** rely on such private agreements either, because intermediaries along the path may not know about them.

**SHOULD NOT** is a strong standard recommendation, yet differs from **MUST NOT** (an absolute prohibition). Thus, the accurate statement is:

> HTTP does not strictly forbid every GET request with content, yet it defines no general meaning for that content and does not guarantee interoperability across HTTP components.

A product-filtering API should express lookup criteria via **query parameters**:

~~~http
GET /v1/products?category=camera&brand=acme&page=0&size=20 HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

Advantages: URIs are bookmarkable, inspectable in redacted logs/tracing, client-compatible, and properly cacheable. However, **query parameters must not carry secrets, access tokens, or sensitive data** because URIs can appear in history, logs, referrers, or monitoring systems.

### 3.2. HEAD: retrieving metadata of a GET representation

HEAD matches GET in resource-selection semantics, **except the server sends no response content**. HEAD is useful when checking resource existence, ETag, Last-Modified, or representation metadata without receiving the full payload.

~~~http
HEAD /v1/products/p-1 HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
ETag: "product-42"
Last-Modified: Wed, 18 Nov 2026 08:00:00 GMT
Cache-Control: public, max-age=60
Content-Type: application/json

~~~

The illustrated response **has no body**. The server should send the same headers as the corresponding GET, except for certain headers determinable only while generating content; if sending **Content-Length** on HEAD, the value must reflect the content size of the corresponding GET response (not the actual bytes of the HEAD response).

**HEAD request content** also lacks general semantics, just like GET. Even if some clients allow sending a body, do not build an API for "HEAD with JSON to inspect filter metadata." In Spring MVC, regular GET mappings already support HEAD via framework mechanics; when GET responses require generating large payloads, measure and consider optimizing metadata for HEAD rather than assuming HEAD is automatically cheap.

### 3.3. DELETE: requesting removal of the target resource's association

DELETE requests that the server remove the association between the target resource and its current functionality. Execution may be physical deletion, soft deletion, marking inactive, or queuing an async job, depending on the system contract. **DELETE is idempotent yet not safe**: it requests a state change.

~~~http
DELETE /v1/carts/cart-42/items/item-7 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>

~~~

Common responses:

| Status | When appropriate | Response content |
|---|---|---|
| **204 No Content** | Deletion completed, no content needed | Must send no response content |
| **200 OK** | Deletion completed and status/result description desired | May include suitable JSON content |
| **202 Accepted** | Request accepted, action will process later | May return task-tracking info |
| **404 Not Found** | Resource does not exist / existence not disclosed | Per error contract |
| **410 Gone** | Server knows resource was removed and chooses to disclose it | Per error contract |
| **409 Conflict** | Current state prevents deletion under business rules | State conflict if permitted |
| **412 Precondition Failed** | If-Match condition no longer holds | State error condition if appropriate |

Like GET and HEAD, **request content in DELETE has no generally defined HTTP semantics**; clients should not depend on a body under a private contract that intermediaries may reject or interpret differently. Avoid designs like **DELETE /v1/items** using a JSON ID list in the body as the sole determinant of which resources to delete.

### 3.4. Comparison table to remember

| Property | GET | HEAD | DELETE |
|---|---|---|---|
| Standard meaning | Retrieve resource representation | Retrieve metadata of corresponding GET, no response content | Request removing resource association at target URI |
| Safe | Yes | Yes | No |
| Idempotent | Yes | Yes | Yes |
| Response content | Usually present, though not required for every status | **None** | 200 may have; 204 none; 202 may have |
| Request content | No general semantics | No general semantics | No general semantics |
| Caching | GET is the primary cached method | May update metadata of cached GET response | DELETE response is not cacheable; triggers cache invalidation per rules |
| Typical way to pass criteria | URI/query, conditional headers | URI and headers | Resource URI, conditional headers |

**Idempotency** is a property of the **intended effect** when repeating the same request; it does not mean every call returns the same status code. For instance, an initial DELETE returning 204 and the next returning 404 can still be idempotent: resource state after both calls is "no longer exists."

## 4. Why do request bodies in GET/HEAD/DELETE create interoperability risks?

Incidents often appear when teams only test "the controller can read JSON" without testing the **end-to-end request path**:

~~~mermaid
flowchart LR
    A["Browser / mobile / CLI"] --> B["CDN / reverse proxy"]
    B --> C["WAF / API gateway"]
    C --> D["Load balancer"]
    D --> E["REST controller"]
    E --> F["Service + DB"]
    B -.->|"Cache key typically uses method, URI, Vary"| G[("HTTP cache")]
~~~

### 4.1. Browsers and HTTP clients

**The browser Fetch API refuses to construct GET or HEAD requests with a request body**; it typically errors before sending over the network. CLI tools may allow sending bodies with GET, yet one tool's capability does not prove browsers or OpenAPI-generated SDKs will support it.

**DELETE** can carry a body in many clients, including Fetch, yet ability to send **does not mean** every WAF, proxy, SDK, and origin handles that body uniformly. Hence, "DELETE with a body works in curl" is insufficient grounds to treat it as an interoperable API contract.

### 4.2. Proxies, WAFs, and API gateways

Intermediary components may:

- Reject content on unexpected methods under request-smuggling prevention rules.
- Restrict content size or type, drop the body, or buffer differently from the origin.
- Compute authentication, signatures, and request normalization strictly from method, URI, and selected headers.
- Retry or route by method without understanding filters hidden inside the body.
- Introduce framing mismatches when hops handle Content-Length/Transfer-Encoding or streams inconsistently.

Because this is a **multi-layer** risk, testing directly against the application port only verifies a small slice of the system.

### 4.3. Caches/CDNs and cache keys

HTTP caches primarily distinguish responses by **method + target URI** and headers selected via **Vary**; the request body is not part of a universal representation-selection key.

Consider an API you should not design:

~~~http
GET /v1/reports HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"year":2025}
~~~

And another request, **same URI**, different body:

~~~http
GET /v1/reports HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"year":2026}
~~~

If the origin treats the body as a filter while the cache does not distinguish the two bodies, the cache can serve the 2025 report to someone asking for 2026. This can become a **correctness bug and data leak**. Use GET with distinguishing URIs:

~~~http
GET /v1/reports?year=2025 HTTP/1.1
Host: api.example.test
~~~

If results are personalized, caches also need safety directives like **Cache-Control: private/no-store** as appropriate; never rely on a body to hide sensitive content from caches.

### 4.4. Signatures, logs, tracing, and OpenAPI code generation

A client signing requests from method, path, and query can produce a signature different from what the gateway expects when a body is present. Middleware might skip logging GET request bodies to save cost; incident investigations will lack the actual filter. OpenAPI-generated SDKs, HTTP libraries, or contract test suites may ignore or forbid `requestBody` on GET/HEAD/DELETE depending on versions and implementations.

**Engineering recommendation:** even if an organization controls both client and server, inspect every hop, security policy, and potential future client changes before accepting an exception. For widely consumed APIs, the better solution is usually **redesigning the contract** so it does not rely on request content in these three methods.

## 5. Choosing URIs, queries, and headers instead of bodies

### 5.1. Filtering, pagination, and sorting via queries

~~~http
GET /v1/orders?status=PAID&createdFrom=2026-11-01&sort=-createdAt&limit=20&cursor=eyJpZCI6... HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

A sound contract clearly defines:

- Allowed filter names, data types, defaults, and behavior on invalid filters.
- **Offset/limit** or **cursor** pagination; stable sort order to reduce duplicates/skips when data changes.
- URI/percent-encoding rules, filter count limits, and request size limits.
- Ensuring sensitive data never appears in queries, caches, or logs.
- Cache policy, ETag, or Last-Modified when results are suitable for reuse.

**URIs have no single fixed length limit universal across all HTTP implementations**; browsers, proxies, gateways, and servers enforce different practical thresholds. Overly complex/long queries may trigger **414 URI Too Long** or similar limit errors. Do not solve that by stuffing the same query into a GET body.

### 5.2. Metadata and preconditions via headers

HEAD retrieves resource metadata:

~~~http
HEAD /v1/documents/doc-42 HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
ETag: "v7"
Last-Modified: Wed, 18 Nov 2026 08:00:00 GMT
Content-Type: application/pdf

~~~

For conditional deletion, use **If-Match** with the ETag received from an earlier GET/HEAD:

~~~http
DELETE /v1/documents/doc-42 HTTP/1.1
Host: api.example.test
If-Match: "v7"

HTTP/1.1 204 No Content

~~~

If the document was updated to another version, the server can return **412 Precondition Failed** instead of unintentionally deleting the newer version. If the API requires every deletion to be conditional, the server can return **428 Precondition Required** when If-Match is missing. Thus, contention preconditions are expressed with standard HTTP mechanisms rather than ambiguous JSON in a DELETE body.

### 5.3. Placing deletion criteria in the target resource URI

**Deleting a specific resource**:

~~~http
DELETE /v1/carts/cart-42/items/p-17 HTTP/1.1
Host: api.example.test

HTTP/1.1 204 No Content

~~~

Here the target resource is already identified by the path. The server must still verify authentication, cart ownership, and business rules; knowing the ID does not grant permission to delete.

Do not use a DELETE body like:

~~~http
DELETE /v1/carts/cart-42/items HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"itemIds":["p-17","p-18"]}
~~~

as a general contract when the item list determines **what gets deleted**. That relies on body semantics intermediaries have no obligation to understand. For bulk deletion or complex business checks, consider a **task resource** in the next section.

## 6. Complex queries or bulk deletes: designing task resources

Not every query fits conveniently into a short URI; nor does every deletion finish immediately. HTTP has ways to express both without relying on GET/DELETE request bodies.

### 6.1. Multi-criteria search: POST creating a search request

For example, searching products with dozens of filters or a dynamic expression tree:

~~~http
POST /v1/search-requests HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: search-req-92

{
  "resource": "orders",
  "filters": {
    "status": ["PAID", "FULFILLING"],
    "period": {"from": "2026-11-01", "to": "2026-11-18"},
    "storeIds": ["store-1", "store-2"]
  },
  "sort": [{"field": "createdAt", "direction": "desc"}]
}
~~~

The server can create a resource representing the search request and return:

~~~http
HTTP/1.1 201 Created
Location: /v1/search-requests/sr-92
Content-Type: application/json

{"id":"sr-92","status":"PENDING"}
~~~

Clients track status and read results with GET:

~~~http
GET /v1/search-requests/sr-92/results?limit=100 HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

This design fits long-running queries or queries needing tracking/retries. It carries **costs in managing state, resource TTL, access permissions, and quotas**, and should not be applied mechanically to simple filters. For complex searches needing synchronous responses, an API can define **POST /v1/products/search** accepting JSON and returning results, documenting clearly that it is a POST search interface without automatically inheriting GET's safe, idempotent, and cache behaviors.

**Idempotency-Key** in these examples is an **application-level contract**: the server must define uniqueness scope, key retention window, mismatch detection for same key/different payload, and retry responses. Sending this header does not give POST HTTP-level idempotency automatically.

### 6.2. Bulk deletion: creating a trackable deletion job

An admin request needs to delete 2,000 records by list with permission checks, logging, and reconciliation:

~~~http
POST /v1/deletion-jobs HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: delete-batch-73

{
  "resourceType": "expired-carts",
  "resourceIds": ["cart-10", "cart-11", "cart-12"],
  "dryRun": false
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/deletion-jobs/dj-73
Content-Type: application/json

{"jobId":"dj-73","status":"QUEUED"}
~~~

Clients then use **GET /v1/deletion-jobs/dj-73** to inspect progress, success/failure counts, and causes; if job cancellation is supported, separately document how to cancel and limits when partial results have already been applied.

This is not "forbidding bulk deletion via DELETE." An API may permit DELETE on **a resource set clearly identified by URI**, provided the contract aligns with HTTP effects. The point is that **the deletion list must not exist only inside a request body that intermediaries may fail to understand**. For long-running work, POST job creation also supports better tracking and auditing.

### 6.3. API pattern selection table

| Need | Preferred design | Avoid relying on |
|---|---|---|
| Fetch product by ID | GET /v1/products/{id} | GET body containing ID |
| Filter/paginate orders | GET /v1/orders?status=PAID&limit=20 | JSON filters in GET body |
| Inspect metadata of a document | HEAD /v1/documents/{id} | HEAD body containing instructions |
| Delete a cart item | DELETE /v1/carts/{cartId}/items/{itemId} | DELETE body as selector |
| Delete only if unmodified | URI DELETE + If-Match | JSON expectedVersion in DELETE body |
| Complex filter search | POST search request or explicitly contracted POST search endpoint | GET body lacking universal cache key |
| Large-scale background deletion | POST deletion-job then GET status | DELETE body containing long ID list |

## 7. Implementation example with Java/Spring MVC

The following example illustrates the **HTTP contract**; services, DTOs, permission checks, and error handling are abbreviated to focus on requests/responses. Never treat the snippet as a complete application or copy it to production without adding validation, authorization, persistence, transactions, and tests.

### 7.1. GET using query parameters; HEAD via GET mapping

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import java.util.List;

@RestController
@RequestMapping("/v1/products")
class ProductController {
    private final ProductService service;

    ProductController(ProductService service) {
        this.service = service;
    }

    @GetMapping
    ProductPage list(
            @RequestParam(required = false) String category,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size) {

        if (page < 0 || size < 1 || size > 100) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid pagination"
            );
        }
        return service.find(category, page, size);
    }

    @GetMapping("/{id}")
    ResponseEntity<ProductView> get(@PathVariable String id) {
        ProductView product = service.get(id);
        return ResponseEntity.ok()
                .eTag(product.versionTag())
                .body(product);
    }
}

record ProductView(String id, String name, String versionTag) {}
record ProductPage(List<ProductView> items, int page, int size) {}
~~~

In Spring MVC, **GET mappings normally handle HEAD too**, and the framework strips response content for HEAD. Test your exact Spring version and active filters/serializers, especially when controllers stream data or use custom middleware. Measure performance because omitting the response body **does not guarantee** the server skips expensive content-building work.

Assume **ProductService** provides the two methods shown and ensures appropriate errors when a resource is missing. The snippet takes no **@RequestBody** on GET because search criteria are already defined on the URI.

### 7.2. DELETE with URI and If-Match

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/v1/documents")
class DocumentController {
    private final DocumentService service;

    DocumentController(DocumentService service) {
        this.service = service;
    }

    @DeleteMapping("/{id}")
    ResponseEntity<Void> delete(
            @PathVariable String id,
            @RequestHeader(value = "If-Match", required = false)
            String ifMatch) {

        if (ifMatch == null || ifMatch.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.PRECONDITION_REQUIRED, "If-Match required"
            );
        }

        service.deleteIfCurrentVersionMatches(id, ifMatch);
        return ResponseEntity.noContent().build();
    }
}
~~~

**DocumentService.deleteIfCurrentVersionMatches** must:

1. Authenticate identity and **check delete permission** on that exact document.
2. Check If-Match using **strong comparison** per ETag semantics; return 412 on mismatch.
3. Perform version check and deletion **atomically** within a transaction/suitable concurrency mechanism; avoid races between checking and writing.
4. Define soft deletion, auditing, retention, and retry behavior clearly; never disclose documents the caller lacks permission to access.

This snippet is an API illustration, **not a complete or correct service implementation**; the most critical guarantees must be verified at the data layer.

### 7.3. Does reading a body in a GET/DELETE controller mean HTTP guarantees it?

No. A Java method can declare **@RequestBody** on **@GetMapping** or **@DeleteMapping**, and depending on config the framework may bind data. That only proves **the framework at the endpoint understood content that arrived**. It does not prove browsers can send a GET body, proxies forward it properly, CDNs vary caches by body, or code generators preserve requestBody.

For new APIs, express selectors with **@PathVariable / @RequestParam**, preconditions with **@RequestHeader**, and complex JSON with **@PostMapping** or another semantically appropriate method. If compatibility with a legacy API using DELETE bodies is required, document the limits, deploy a forwarding adapter, and plan a contract migration rather than expanding that pattern.

### 7.4. Do not confuse 204 No Content with empty JSON

After DELETE succeeds, the server can return:

~~~http
HTTP/1.1 204 No Content
ETag: "v9"

~~~

**204 has no response content**. Never send JSON **`null`**, an empty object, or a success message in a 204 body. If returning a JSON deletion-result document is needed, use 200 with valid content; if the task is incomplete, use 202 and a status-polling mechanism.

## 8. OpenAPI: expressing tooling-friendly contracts

When writing OpenAPI for public APIs, avoid **requestBody** on GET, HEAD, and DELETE. Different spec versions and tools treat requestBody differently on methods where HTTP defines no general semantics; some tools fail to support or silently drop it. The safest choice for interoperability is expressing inputs via path/query/headers according to their roles.

Abbreviated OpenAPI 3.0.3 example:

~~~yaml
openapi: 3.0.3
info:
  title: Product and Document API
  version: 1.0.0
paths:
  /v1/products:
    get:
      summary: List products
      parameters:
        - in: query
          name: category
          required: false
          schema:
            type: string
        - in: query
          name: size
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
      responses:
        '200':
          description: Product page
          content:
            application/json:
              schema:
                type: object
  /v1/documents/{id}:
    parameters:
      - in: path
        name: id
        required: true
        schema:
          type: string
    head:
      summary: Get document metadata
      responses:
        '200':
          description: Metadata, no response body
          headers:
            ETag:
              schema:
                type: string
        '404':
          description: Document not found
    delete:
      summary: Delete a specific version
      parameters:
        - in: header
          name: If-Match
          required: true
          schema:
            type: string
      responses:
        '204':
          description: Deleted, no response body
        '412':
          description: Resource version changed
        '428':
          description: If-Match required
~~~

The example **has no requestBody** on the three methods. The 204 response also **declares no content**. In production APIs, add real schemas, security schemes, consistent error models, response examples, and pagination limits. Even with no body declared in OpenAPI, test SDKs generated from the contract to ensure request targets and headers are produced correctly.

### 8.1. Should GET include Content-Type: application/json?

If GET has no request content, **Content-Type** has no role describing uploaded JSON. Clients typically need **Accept: application/json** to state they want JSON back from the server. Conversely, **Content-Type: application/json** is meaningful when sending JSON in POST/PUT/PATCH. Attaching Content-Type to an empty GET may be harmless to framing, yet neither defines filters nor improves compatibility.

### 8.2. Error documentation should be clear

Distinguish:

- **400 Bad Request:** invalid request syntax/values per contract, including a policy choice rejecting unsupported bodies.
- **405 Method Not Allowed:** method unsupported on the resource; 405 responses need an appropriate **Allow** header.
- **412 Precondition Failed:** If-Match does not match current state.
- **414 URI Too Long:** request target length exceeds enforced capacity/limit.
- **415 Unsupported Media Type:** sent content format not accepted when an endpoint processes content.
- **422 Unprocessable Content:** syntactically valid content unprocessable under application semantic rules, where appropriate.
- **428 Precondition Required:** server requires an update/delete precondition omitted by the client.

There is no single status code every server **must** return solely because GET or DELETE carried a body. Define a sensible policy and test against the real system rather than relying on a single observation.

## 9. Interoperability testing: don't just hit the controller directly

Real test paths must traverse components matching production:

~~~text
Client/Browser
  -> TLS termination / CDN
  -> WAF / API Gateway
  -> Reverse proxy / Load balancer
  -> Spring MVC app
  -> Cache / Database
~~~

For mobile apps or OpenAPI-generated SDKs, include those exact clients in the matrix. A passing curl test speaks only to the pair of **curl and the exact path that command took**.

### 9.1. Basic test commands

Fetch data with properly encoded query parameters:

~~~bash
curl -i -G "https://api.example.test/v1/products" \
  --data-urlencode "category=camera" \
  --data-urlencode "size=20"
~~~

Fetch metadata with HEAD:

~~~bash
curl --head "https://api.example.test/v1/documents/doc-42"
~~~

Conditional deletion:

~~~bash
curl -i -X DELETE \
  -H 'If-Match: "v7"' \
  "https://api.example.test/v1/documents/doc-42"
~~~

Here **-G** tells curl to turn parameter pairs into a **query string** for GET; **--head** requests HEAD and receives only response headers. Curl commands do not prove the server enforced permissions or handled ETags properly: those requirements need dedicated tests. The commands are also examples only; **api.example.test** is not a live service.

To observe in a controlled lab whether a server accepts a GET body, you can configure an HTTP client to send GET with JSON and compare the direct path against the proxied path. **Never put that request style into a production contract** just because one test returned the expected response.

### 9.2. Recommended test matrix

| Test | Action | Evidence/expected result |
|---|---|---|
| **GET query** | Call two URIs with different filters, with and without CDN | Each URI returns right dataset; cache key follows URI and policy |
| **GET without body** | Call from browser Fetch, mobile SDK, and curl | Needs no request content; uniform behavior |
| **Diagnostic GET body** | Test in lab hop by hop | Record which hop rejects/ignores; do not turn into contract |
| **HEAD metadata** | Compare GET and HEAD on same URI | HEAD has no response content; ETag/metadata consistent per contract |
| **HEAD on missing resource** | Call HEAD on nonexistent ID | Returns matching status, no body |
| **DELETE single resource** | Delete existing item then resend | Final state stable; 2nd call matches contract (204/404/410) |
| **DELETE valid condition** | Fetch ETag then delete with matching If-Match | Deletes exact version and returns defined status |
| **DELETE stale condition** | Update resource then send old If-Match | Does not delete newer version; receives 412 when applicable |
| **DELETE unconditional** | Omit If-Match when API requires it | Does not delete; 428 per contract |
| **DELETE after cached GET** | GET resource via cache, DELETE, then GET again | Does not replay deleted representation violating policy |
| **POST deletion job** | Retry same Idempotency-Key on client timeout | No duplicate deletion jobs outside policy |
| **URI length** | Send query exceeding test gateway threshold | Receives documented error and has fallback path |
| **Security test** | Use resource ID of another account | Server denies access/delete; audit complete |

**Cache invalidation note:** a successful response to an unsafe method can invalidate related entries under HTTP caching rules, yet never assume every cache or CDN in the system refreshes automatically if DELETE flows through a different path, caches set custom policies, or an application cache layer exists. When data must vanish immediately, test **end-to-end invalidation/purging**.

### 9.3. Verifying HEAD responses never accidentally send content

For every HEAD test, verify:

- Matching status code (200/304/404/... per scenario) and **no response content**.
- ETag, Last-Modified, Content-Type, Cache-Control, Vary reflect the required metadata of the corresponding GET.
- If Content-Length is present, its value reflects the corresponding GET content, **not forced to 0**.
- No accidental data mutation runs in controller/service (HEAD and GET are both safe).
- Do not assume HEAD is faster than GET purely from fewer transmitted bytes; measure CPU, queries, and serialization when needed.

If the API does not support HEAD as expected, check routers, gateways, and how the framework maps GET/HEAD. When writing a dedicated HEAD handler, ensure it does not return different metadata or the wrong version compared to GET.

### 9.4. Verifying business-level idempotency of DELETE

HTTP defines DELETE as idempotent in its **intended effect on the target resource**. If a DELETE calls external systems, sends emails, deducts money, or creates a new job on each retry, the design must still handle **side effects** to avoid unwanted outcomes.

Examples:

- Deleting a file succeeds the first time and reports not found the second time: valid and idempotent.
- Sending the same DELETE twice causes each call to create a separate refund request: **dangerous**, even though the endpoint uses DELETE.
- Soft delete updating deletedAt every time can write extra audit logs; logs/audits may still occur, but retries must not alter business outcomes expected to stay stable.

For asynchronous deletion tasks, **application idempotency keys, stable job IDs, and deduplication** may be necessary alongside HTTP semantics.

## 10. Exceptions and practical boundaries

Some internal systems use **GET with a JSON body** for complex search languages or **DELETE with a body** to pass extra details. We cannot claim every such implementation is invalid at the message format level, yet we must evaluate them for interoperability:

1. **Client scope:** are browsers or multi-language SDKs involved? Does Fetch permit GET/HEAD bodies?
2. **Transmission path:** does traffic pass through CDNs, WAFs, forward/reverse proxies, API gateways, or service meshes? Might upgrades alter behavior?
3. **Caching:** does request content determine returned data while sitting outside the cache key?
4. **Contract and tooling:** do OpenAPI generators, logging, tracing, request signing, and test suites agree on selectors/conditions?
5. **Security risks:** can framing or interpretation mismatches across hops be exploited for request smuggling, auth bypass, or authorization bugs?
6. **Alternative plans:** can queries/headers or POST task/query resources remove the custom dependency?

Inside closed applications, teams may accept a private agreement after thorough verification, yet **RFC 9110 recommends origin servers not rely on private agreements** for request content of these methods. For multi-client or partner REST APIs, prefer standard contracts; exceptional choices should be recorded in an ADR with compatibility evidence and a migration plan.

### 10.1. Three common misconceptions

**Misconception 1: "GET with a body is not HTTP."** Inaccurate: a message can frame content, yet GET request content has no general semantics and many implementations reject or fail to support it.

**Misconception 2: "DELETE never has a body and its response has no body either."** Inaccurate: request content can be transmitted yet lacks general semantics; DELETE responses can use **200** with content, **202** for incomplete tasks, or **204** with no content.

**Misconception 3: "HEAD returning 200 must send empty JSON for the client."** Inaccurate: **HEAD has no response content**, even when the corresponding GET returns JSON. HEAD communicates via status and headers.

### 10.2. Why does the same API work in Postman yet fail in the browser?

Some clients allow constructing GET requests with bodies; **Fetch in browsers does not**. In addition, frontends often traverse CDNs/WAFs/gateways absent from internal lab traffic. If filters sit only in a GET body, the frontend cannot issue the request or caches return responses for a different filter. The fix is defining filters in queries when appropriate, or moving complex queries to POST with a clear contract and end-to-end tests.

## 11. Practice exercise

A file-management API team proposes four endpoints:

~~~text
A. GET    /v1/files         body: {"ownerId":"u-10","type":"pdf"}
B. HEAD   /v1/files/f-9     body: {"includePreview":true}
C. DELETE /v1/files         body: {"ids":["f-9","f-10"]}
D. DELETE /v1/files/f-9     header: If-Match: "v4"
~~~

Answer:

1. Which endpoints risk failing with browser Fetch, caches, and API gateways? Explain the mechanics instead of simply answering "HTTP forbids it."
2. Rewrite A, B, and C using resource-oriented design. Is POST needed? When?
3. For D, what does the server return when the ETag mismatches or the resource was already deleted? Distinguish choices by contract.
4. A client sends DELETE D twice; the first returns 204, the second returns 404. Does this violate idempotency?
5. Is a document HEAD with a large Content-Length and no response body right or wrong?
6. Propose three tests capable of catching problems that controller unit tests miss.

### 11.1. Reference answers

**A — GET body:** even if the origin can read JSON, filters in the body have no general semantics. Browser Fetch may reject it, and caches may key on the same URI **/v1/files** and serve wrong data. If criteria are short and non-sensitive, switch to **GET /v1/files?ownerId=u-10&type=pdf**; the server must still verify ownerId lies within the caller's permitted scope. If criteria are complex/long, use a POST search request or POST search endpoint with its own contract.

**B — HEAD body:** HEAD must use target URI and headers to retrieve metadata for document **f-9**, not control previews via a JSON request body. Use **HEAD /v1/files/f-9** for metadata; for previews, define a resource such as **GET /v1/files/f-9/preview** or a published preview link, depending on the resource model.

**C — DELETE body:** to delete a batch of files requiring permission checks, quotas, and background work, use **POST /v1/deletion-jobs** with the ID list in JSON and track **GET /v1/deletion-jobs/{id}**. To delete a single file, use **DELETE /v1/files/{id}**. With a clearly modeled collection resource, an appropriate URI-based DELETE option may exist, without implicitly relying on a request body as a required selector.

**D — If-Match:** if the version changed, **412 Precondition Failed** is the normal response; if the API requires If-Match and the request omitted it, **428 Precondition Required** applies. When the resource was already deleted, 404/410 or another specified status may return; consider the ordering of permission checks and preconditions. Never let a mismatched If-Match succeed in deleting a newer version.

**Repeating DELETE:** 204 first and 404 second **does not violate idempotency** as long as the intended effect of removal remains stable.

**Content-Length on HEAD:** when present, this header may indicate the size of the corresponding GET content even though the HEAD response **sends no content**. Its value need not be 0; ensure it matches the corresponding GET and representation-generation rules.

**Interoperability tests:** call from real browser Fetch; call through CDN/WAF/API gateway in a production-like environment; test cache keys/invalidation and replays; add ETag, retry, and authorization tests.

## 12. Checklist for REST API reviewers

- [ ] GET, HEAD, and DELETE are chosen by resource meaning, not by framework ability to bind arbitrary JSON.
- [ ] GET/HEAD/DELETE request content is never required as a selector for interoperable APIs.
- [ ] GET uses appropriate URIs/queries without placing secrets or sensitive data in queries/logs.
- [ ] HEAD returns no response content and its metadata matches GET for the same resource.
- [ ] DELETE URIs clearly identify resources; soft/hard delete policies, idempotency, and retries are documented.
- [ ] DELETE 204 returns no JSON; 200 or 202 is used only with clear meaning and contracts.
- [ ] If-Match and ETags are handled accurately when protecting against deleting the wrong version.
- [ ] Complex search/bulk-delete operations have POST APIs and clear status resources where appropriate.
- [ ] OpenAPI avoids relying on requestBody in GET/HEAD/DELETE and generated SDKs are tested for real.
- [ ] Cache keys, Cache-Control, Vary, and invalidation are verified along the production path.
- [ ] Browser clients, gateways, WAFs, proxies, and origins are tested end-to-end.
- [ ] Method errors, URI length limits, missing preconditions, access permissions, and invalid data return consistent responses.
- [ ] Retries, idempotency, and external effects (payments, emails, jobs) are controlled.

## Authoritative references for further lookup

- **RFC 9110 — HTTP Semantics**: definitions of GET (9.3.1), HEAD (9.3.2), DELETE (9.3.5), safe, and idempotent; https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 9111 — HTTP Caching**: cache keys, validation, and cache invalidation; https://www.rfc-editor.org/rfc/rfc9111.html
- **Fetch Standard**: limits on constructing GET/HEAD requests with bodies in Fetch API environments; https://fetch.spec.whatwg.org/
- **OpenAPI Specification**: describing parameters, requestBody, responses, and interoperability considerations for client generation; https://spec.openapis.org/oas/latest.html

**Principle to remember:** HTTP can transmit content on a GET, HEAD, or DELETE request in some circumstances, yet **there is no general request-content semantics** for those methods. Reliable REST APIs should let **URIs identify resources, queries describe lookup criteria, headers express preconditions, and bodies live on methods meant for sending complex data**. Evaluate success across the entire client → intermediary → server journey, not just whether a controller can read JSON.
