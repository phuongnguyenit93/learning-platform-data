# Response, UriInfo, and Building Responses with Metadata

A client sends **POST /v1/orders** and the server creates **o-918**. Returning only an ID forces the client to guess URIs; omitting metadata leaves the client unable to cache, paginate, or update safely. In **Jakarta REST** (JAX-RS), **Response**, **UriInfo**, and **UriBuilder** express the HTTP contract clearly.

This lesson belongs to the **Jakarta REST** chapter of the **INTEGRATION_API_REST** module, combining URIs, status codes, caching, idempotency, security, and testing. **Metadata must be semantically accurate and safe for the caller.**

## 1. Objectives and Responsibility Map

After this lesson, you will be able to:

1. Use **Response.ResponseBuilder** to return status codes, entities, `Location`, `Link`, media types, and cache metadata.
2. Use **@Context UriInfo** and **UriBuilder** to construct detail paths, collection URIs, and pagination links without ad-hoc string concatenation.
3. Distinguish **Location, Content-Location, Link, ETag, Last-Modified, Cache-Control, Vary** and where each belongs.
4. Design flows for **POST → 201 → GET**, **202 → job status**, **conditional GET → 304**, and structured error responses.
5. Protect public URIs against forged `Host`/`Forwarded` headers, multi-tenant leakage, and unsafe caching across permissions.
6. Compare Jakarta REST concepts with **Spring MVC `ResponseEntity`/`UriComponentsBuilder`** and test HTTP contracts on a real runtime.

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Jakarta REST resource"]
    B --> C["Service: authz + business"]
    C --> D["Data / result"]
    B --> U["UriInfo / UriBuilder"]
    D --> R["Response builder"]
    U --> R
    R --> H["HTTP status + headers + entity"]
~~~

The **resource method** determines HTTP semantics; the **service** protects business logic and permissions; **UriInfo** builds URIs; **Response** packages the result. A syntactically valid URI **does not prove permission**.

## 2. Response and ResponseBuilder: Modeling the HTTP Response

**jakarta.ws.rs.core.Response** represents status, headers, and entity. **ok**, **created**, **accepted**, **noContent**, **status**, and **seeOther** return a builder to configure before calling **build()**.

~~~java
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;

Response response = Response.status(Response.Status.OK)
        .type(MediaType.APPLICATION_JSON_TYPE)
        .entity(new Message("ready"))
        .header("X-Request-Id", "req-42")
        .build();

record Message(String state) {}
~~~

After **build()**, the runtime uses **MessageBodyWriter/media type/provider** to serialize the entity. **Response does not produce JSON on its own** if a provider is missing.

### 2.1. Common Builders

| Goal | Jakarta REST | Expected HTTP |
|---|---|---|
| Read resource | **Response.ok(dto).build()** | 200 + entity |
| Create resource | **Response.created(uri).entity(dto).build()** | 201 + Location |
| Accept async job | **Response.accepted(job).location(jobUri).build()** | 202 + Location per contract |
| Successful update/delete with no body | **Response.noContent().build()** | 204, no content |
| Domain error with body | **Response.status(409).entity(problem).type(...).build()** | 409 + Problem Details |
| Redirect to view result | **Response.seeOther(uri).build()** | 303 + Location |

**202** only confirms acceptance for processing; **201** indicates a resource was created; **204** carries no body. POST may also return **200** when processing synchronously.

### 2.2. Key Builder Properties

~~~java
import jakarta.ws.rs.core.CacheControl;
import jakarta.ws.rs.core.EntityTag;
import jakarta.ws.rs.core.Link;
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;
import java.net.URI;
import java.util.Locale;

CacheControl cache = new CacheControl();
cache.setPrivate(true);
cache.setNoStore(true);

Response response = Response.ok(new Message("ready"))
        .type(MediaType.APPLICATION_JSON_TYPE)
        .language(Locale.forLanguageTag("vi"))
        .tag(new EntityTag("state-v3"))
        .cacheControl(cache)
        .link(URI.create("/v1/status/123"), "self")
        .build();
~~~

**tag** sets `ETag`, **language** sets `Content-Language`, and **link** sets `Link`. Every value must match the actual representation and cache policy.

A response with neat-looking metadata that **points to another tenant** is a far worse security flaw than a response missing a `Link`.

## 3. Location: URI of New Resources and Redirect Targets

### 3.1. POST Creating a Resource with 201

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"cartId":"cart-73"}
~~~

~~~http
HTTP/1.1 201 Created
Location: https://api.example.test/v1/orders/o-918
Content-Type: application/json
Cache-Control: no-store

{"id":"o-918","status":"PENDING"}
~~~

**Location** is a URI-reference to the primary created resource. Under **RFC 9110**, Location does not have to be an absolute URI; a response may also use **/v1/orders/o-918** if clients resolve relative URIs per standard. However, when external integrations require a full URL, the server must emit a **valid public origin**, never an internal host.

**Location** and the ID in the body must match; a subsequent GET on that URI still requires authentication. Never point `Location` to the collection when a specific detail resource was created.

### 3.2. 202: Metadata for Job Tracking

~~~http
HTTP/1.1 202 Accepted
Location: /v1/jobs/j-88
Retry-After: 5
Content-Type: application/json

{"jobId":"j-88","status":"QUEUED"}
~~~

Pointing `Location` to a job on **202** is an **API convention**, not mandatory. `Retry-After` guides polling; POST timeouts still require idempotency/reconciliation.

### 3.3. Redirects Do Not Replace Schema Migration

**Response.seeOther(uri)** emits **303 See Other**, typically directing clients to a GET URI to view a POST result. **307/308** preserve the HTTP method on redirect, but do not rewrite JSON bodies, auth scopes, or idempotency keys for clients. If v2 changes the contract, **do not blindly redirect v1 POSTs to v2**.

### 3.4. Location vs. Content-Location

| Header | Role |
|---|---|
| **Location** | Identifies newly created resource / redirect target per status |
| **Content-Location** | URI corresponding to the representation carried in the response |
| **Link** | Expresses relations such as `self`, `collection`, `next`, or docs |

**Content-Location does not replace Location on 201**. An HTTP 200 with `Content-Location` does not cause browsers to redirect. To express a self link, use an explicit relation rather than attaching `Location` to every 200.

## 4. UriInfo: Source of Request URI Information

Jakarta REST provides **@Context UriInfo** to inspect the **base URI**, path, request URI, and matching URI builders without manually concatenating scheme, `Host`, context path, or query string.

| UriInfo API | Meaning | Common Use |
|---|---|---|
| **getBaseUri() / getBaseUriBuilder()** | Root URI of the REST application | Building URIs for another resource |
| **getAbsolutePath() / getAbsolutePathBuilder()** | Current URI **excluding query string** | Appending an ID to the collection URI after POST |
| **getRequestUri() / getRequestUriBuilder()** | Current URI **including query string** | Building `next`/`prev` links preserving filters |
| **getPathParameters()** | URI path params matched against template | Inspecting routing parameters |
| **getQueryParameters()** | Query parameters, possibly multi-valued | Reading cursor/filters per policy |
| **getMatchedURIs()** | Matched paths along runtime chain | Diagnostics, not canonical ID source |

For **POST /v1/orders?dryRun=false**, use **getAbsolutePathBuilder()** instead of **getRequestUriBuilder()** so **?dryRun=false** is not carried into the new order's URI. When building collection `next` links from the request URI, **strip disallowed query parameters**, especially access tokens or sensitive values.

### 4.1. URI Templates and Encoding

~~~java
import jakarta.ws.rs.core.UriBuilder;
import java.net.URI;

URI detail = UriBuilder
        .fromUri("https://api.example.test")
        .path("v1")
        .path("orders")
        .path("{id}")
        .build("o-918");

URI collection = UriBuilder.fromPath("/v1/orders")
        .queryParam("status", "{status}")
        .queryParam("limit", 20)
        .build("PENDING");
~~~

**build** expands templates and encodes per URI component rules. If an ID contains **/, ?, #, %, spaces, or Unicode**, understand how `UriBuilder`/your implementation encodes it; a **slash inside a path variable** may require **resolveTemplate(name, value, true)** so it is encoded as data rather than treated as a delimiter. Never pre-encode a value and let the builder encode it again unintentionally: **double encoding** breaks URIs.

For server-generated IDs, prefer **URL-safe UUIDs/opaque IDs**. Even when a builder encodes a slash as **%2F**, gateways or servlet containers may reject or decode it before routing, so never assume encoded slashes traverse the full pipeline.

### 4.2. Building URIs from Resource Mappings

When a resource class has **@Path("/v1/orders")** and a method has **@Path("/{id}")**, you can use **UriBuilder.path(Class)** and **path(Class, methodName)** to read path annotations instead of hardcoding paths in multiple places:

~~~java
URI detailUri = uriInfo.getBaseUriBuilder()
        .path(OrderResource.class)
        .path(OrderResource.class, "findById")
        .build("o-918");
~~~

Use this only when the method name matches uniquely and has the appropriate path annotation. Generated links remain part of the **public API contract**: changing `@Path` can break existing clients storing URIs even when Java compiles cleanly.

## 5. Jakarta REST Example: Create Order, Return Location and Link

The design below illustrates Jakarta REST with **jakarta.ws.rs**, **Jakarta Validation**, and a separate service. The runtime may be Jersey, RESTEasy, Apache CXF, or a compatible implementation; enabling JSON providers, CDI/security, and dependencies differs per environment. Never mix Spring MVC's **@RestController** onto the same class and assume both behave identically.

### 5.1. DTOs, Service Contract, and Actor

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.util.UUID;

record CreateOrderRequest(
        @NotBlank String cartId,
        @Size(max = 200) String note) {}

record OrderView(
        String id, String status,
        long totalMinor, String currency) {}

record Actor(UUID tenantId, UUID userId) {}

interface ActorResolver {
    // Principal/tenant must come from a verified identity.
    Actor resolve(jakarta.ws.rs.core.SecurityContext context);
}

interface OrderService {
    // Commit, unique constraints, and authorization belong in the service.
    OrderView create(Actor actor, CreateOrderRequest request);
    OrderView findVisible(Actor actor, String id);
}
~~~

**@NotBlank/@Size** check structure, not whether the cart exists or belongs to the principal. **OrderService** must verify permissions, cart state, idempotency if POST may retry, and storage transactions. `ActorResolver` must be verified against the real environment's identity mapping; never accept a client-declared tenant from the body.

### 5.2. Resource Using UriInfo and Response

~~~java
import jakarta.inject.Inject;
import jakarta.validation.Valid;
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;
import java.net.URI;

@Path("/v1/orders")
@Consumes(MediaType.APPLICATION_JSON)
@Produces(MediaType.APPLICATION_JSON)
public class OrderResource {
    @Inject OrderService service;
    @Inject ActorResolver actors;

    @Context UriInfo uriInfo;
    @Context SecurityContext security;

    @POST
    public Response create(@Valid CreateOrderRequest input) {
        Actor actor = actors.resolve(security);
        OrderView created = service.create(actor, input);
        URI location = uriInfo.getBaseUriBuilder()
                .path(OrderResource.class)
                .path(OrderResource.class, "findById")
                .build(created.id());

        return Response.created(location)
                .entity(created)
                .type(MediaType.APPLICATION_JSON_TYPE)
                .link(location, "self")
                .link(uriInfo.getAbsolutePath(), "collection")
                .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
                .build();
    }

    @GET
    @Path("/{id}")
    public Response findById(@PathParam("id") String id) {
        Actor actor = actors.resolve(security);
        OrderView order = service.findVisible(actor, id);
        URI self = uriInfo.getAbsolutePath();
        URI collection = uriInfo.getBaseUriBuilder()
                .path(OrderResource.class)
                .build();

        return Response.ok(order)
                .link(self, "self")
                .link(collection, "collection")
                .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
                .build();
    }
}
~~~

**Processing flow:** service commits the order → Jakarta REST builds the URI from annotation mappings → **Response.created(location)** sets 201 + Location → body holds the representation. A GET to the private resource must **still verify actor/tenant**: knowing the URI grants no permission.

Two details to watch:

- **UriInfo inside POST** has an absolute path pointing to the collection. **getBaseUriBuilder().path(resource).path(method)** helps when the ID does not come from the current request path and keeps POST query parameters out of the new URI.
- The runtime needs a JSON provider capable of serializing Java records. If deploying on a version/framework without full record support, use class/bean DTOs or compatible JSON config while keeping HTTP semantics intact.

**Transactions** belong to the service, not `ResponseBuilder`. Do not emit **201** if you only enqueued a job and the order resource does not yet exist per contract. When a request repeats after a timeout, **Response** does not prevent duplicate orders: you need `Idempotency-Key`, unique operation constraints, or domain reconciliation.

## 6. Link Metadata and Pagination from UriInfo

**HTTP Link** (RFC 8288) conveys relations like **self**, **next**, **prev**, **collection**, and **related**. Clients follow relations rather than guessing URIs from Java structure. In Jakarta REST, create links via **ResponseBuilder.link** or **jakarta.ws.rs.core.Link**.

~~~java
import jakarta.ws.rs.core.Link;
import jakarta.ws.rs.core.Response;
import java.net.URI;

Link self = Link.fromUri(URI.create("/v1/orders/o-918"))
        .rel("self").build();
Link collection = Link.fromUri(URI.create("/v1/orders"))
        .rel("collection").build();

Response response = Response.ok(order)
        .links(self, collection)
        .build();
~~~

The runtime emits **Link** values as compliant headers. **Link is not Authorization**: omitting a "cancel" link does not stop a client from sending `DELETE` directly. Enforce permissions on the executing route.

### 6.1. Next Link with Cursor Pagination

Suppose a collection request:

~~~http
GET /v1/orders?status=PENDING&limit=20&cursor=eyJwYWdlIjoxfQ HTTP/1.1
Authorization: Bearer <access-token>
~~~

The server returns a bounded slice and a service-issued next cursor:

~~~java
@GET
public Response list(
        @QueryParam("status") String status,
        @DefaultValue("20") @QueryParam("limit") int limit,
        @QueryParam("cursor") String cursor) {

    Actor actor = actors.resolve(security);
    Page<OrderView> page = service.findPage(actor, status, limit, cursor);

    UriBuilder nextBuilder = uriInfo.getAbsolutePathBuilder()
            .queryParam("status", status)
            .queryParam("limit", limit)
            .queryParam("cursor", "{nextCursor}");

    Response.ResponseBuilder out = Response.ok(page.items())
            .header("Cache-Control", "private, no-store");

    if (page.nextCursor() != null) {
        out.link(nextBuilder.build(page.nextCursor()), "next");
    }
    return out.build();
}
~~~

This is an **extension snippet for OrderResource**, not a complete Java class: it assumes **Page** and pagination service methods are defined. In practice, **validate status/limit/cursor**, cap max page size, and only include meaningful query parameters. If `status` can be null, append it only when supplied rather than letting null create confusing query params. Cursors must be **opaque and protected for integrity, tenant, and filter consistency** per contract so users cannot tamper with a cursor to view another tenant's data.

**Never forward all request query parameters blindly**: queries may contain access tokens, unexpected characters, or unsupported parameters. If using **getRequestUriBuilder()**, filter/replace published keys instead of cloning every key. The `next` link can be relative or absolute depending on your contract and public origin.

## 7. Cache Metadata: ETag, Last-Modified, and Conditional Requests

**ETag** identifies a representation version; **Last-Modified** marks the last modification time; **Cache-Control** sets caching policy. Metadata is useful only when tied accurately to the data and access rules.

| Metadata | Example | Question Answered |
|---|---|---|
| **ETag** | ETag: "product-v7" | Has the representation changed? |
| **Last-Modified** | Last-Modified: Wed, 18 Nov 2026 08:00:00 GMT | When was the representation last modified? |
| **Cache-Control** | private, max-age=60 | Who may cache it and for how long? |
| **Vary** | Accept-Language | Which request headers affect the representation? |
| **Content-Language** | vi | What language is the content in? |
| **Content-Location** | /v1/products/p-17?lang=vi | Which URI corresponds to this representation? |

**ETag is a validator of the representation**, not merely a DB row version. Strong and weak ETags follow different rules; **If-Match** uses strong comparison. A poorly designed ETag fails to protect concurrent updates.

### 7.1. GET with If-None-Match and 304

To illustrate caching, consider a **public catalog** resource rather than personal orders. Jakarta REST provides **@Context Request**, allowing **evaluatePreconditions** with the current validator:

~~~java
import jakarta.ws.rs.*;
import jakarta.ws.rs.core.*;

@Path("/v1/catalog/{id}")
public class CatalogResource {
    @Context Request request;

    @GET
    @Produces(MediaType.APPLICATION_JSON)
    public Response get(@PathParam("id") String id) {
        CatalogItem item = catalogService.findPublicItem(id);
        EntityTag etag = new EntityTag(item.representationVersion());

        CacheControl policy = new CacheControl();
        policy.setMaxAge(60);

        Response.ResponseBuilder conditional =
                request.evaluatePreconditions(etag);
        if (conditional != null) {
            // Runtime applies precondition per HTTP semantics.
            return conditional.tag(etag).cacheControl(policy).build();
        }

        return Response.ok(item)
                .tag(etag)
                .cacheControl(policy)
                .build();
    }
}
~~~

This snippet assumes **CatalogItem** and **catalogService** exist. On GET with a matching **If-None-Match**, the result is typically **304 Not Modified** with **no body**. If the client sends other preconditions, behavior follows RFC 9110. Never return a 304 branch with a JSON body. ETags must reflect **language variants, media type, encoding, and actual content**.

~~~http
GET /v1/catalog/p-17 HTTP/1.1
If-None-Match: "product-v7"
~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "product-v7"
Cache-Control: max-age=60
~~~

When the representation changes to v8, the server returns **200 + body + new ETag**. For user/tenant-private resources, apply **private/no-store** and explicit `Vary`/authorization policies instead of public caching just because an ETag is present.

### 7.2. Last-Modified and Precision

You can add **ResponseBuilder.lastModified(Date)** and call **Request.evaluatePreconditions(Date)** or the overload taking both `EntityTag` and `Date`. HTTP-date has **one-second** precision; if data changes multiple times per second, timestamps are insufficient for concurrency control. For conditional PUT/DELETE, prefer strong ETag/`If-Match` paired with an atomic DB version check.

Set **Vary** for variant-selecting headers such as **Accept-Language/Accept-Encoding**; it does not replace permission checks. Test **304** behavior through your CDN/gateway as well.

## 8. HTTP Errors: Response.status, WebApplicationException, and ExceptionMapper

**Response.status(...).entity(...).build()** can construct error responses, but repeating it across every resource method makes contracts inconsistent. **Jakarta REST ExceptionMapper** converts domain exceptions into structured HTTP responses such as **Problem Details (RFC 9457)**.

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/cart-conflict",
  "title": "Cart is no longer open",
  "status": 409,
  "detail": "Refresh the cart before placing an order.",
  "code": "CART_CHANGED"
}
~~~

**code** is an application extension, not a required RFC 9457 field. Never return raw exception messages containing SQL, stack traces, or internal details. Example mapper:

~~~java
import jakarta.ws.rs.core.MediaType;
import jakarta.ws.rs.core.Response;
import jakarta.ws.rs.ext.ExceptionMapper;
import jakarta.ws.rs.ext.Provider;
import java.net.URI;
import java.util.Map;

class CartConflictException extends RuntimeException {}

@Provider
public class CartConflictMapper
        implements ExceptionMapper<CartConflictException> {

    @Override
    public Response toResponse(CartConflictException ex) {
        Map<String, Object> problem = Map.of(
                "type", "https://api.example.test/problems/cart-conflict",
                "title", "Cart is no longer open",
                "status", 409,
                "detail", "Refresh the cart before placing an order.",
                "code", "CART_CHANGED");

        return Response.status(Response.Status.CONFLICT)
                .type("application/problem+json")
                .header("Cache-Control", "no-store")
                .entity(problem)
                .build();
    }
}
~~~

The mapper must be **registered/scanned by the runtime** and backed by an appropriate JSON serializer. Do not create a catch-all mapper that turns every `RuntimeException` into 400/409; programming bugs or database outages are not client input errors.

| Scenario | Typical HTTP Status | Notes |
|---|---|---|
| Malformed JSON/body or failed validation | **400**; some domain cases choose **422** | Distinguish structural syntax errors from semantic unprocessability |
| Missing/invalid authentication | **401** | Include `WWW-Authenticate` challenge where applicable |
| Authenticated without permission | **403**, or **404** to conceal existence | Never leak owner/tenant |
| Resource out of scope / nonexistent | **404** | Check scope before returning data |
| Cart closed, conflicting state | **409** | Client re-fetches resource |
| `If-Match` mismatch | **412** | Never silently bypass precondition and overwrite |
| Transient dependency failure | **503** or **502/504** per hop | Never disguise as 404 |
| Unexpected server error | **500** | Log with trace ID; omit internal details from body |

**WebApplicationException** can carry a preset `Response`/status, yet still needs a consistent mapping policy. Bean Validation integrates per runtime and may use different statuses by context (e.g., request param vs. return-value validation); verify the actual contract instead of assuming every validation failure is 400. **Security filters/containers** may return 401/403 before a resource method runs; `ExceptionMapper` does not necessarily intercept errors from every layer.

## 9. Security and Metadata Consistency

URIs and metadata are also an **attack surface**, not harmless strings:

- **Host/Forwarded spoofing:** if proxies allow clients to set arbitrary `Host`, `Forwarded`, or `X-Forwarded-Host`, absolute `Location` and `Link` headers can point to an attacker's domain. Trust only verified/stripped proxy headers, or enforce a public base URL allowlist.
- **BOLA/IDOR:** following `Location` or `Link` with GET must still enforce owner/tenant checks. Unpredictable UUIDs are not authorization. Never generate links to another user's resources.
- **Cache data leakage:** personal orders use **private/no-store** per policy. Never publicly cache private responses; `Vary` alone does not replace authorization.
- **Secrets in URIs:** never place JWTs, API keys, emails, long-lived signed download URLs, or sensitive queries in `Location`/`Link`; URIs leak into logs, analytics, and browser history.
- **CORS:** browsers need **Access-Control-Expose-Headers** for **Location, Link, ETag** if cross-origin frontends read them. CORS does not replace authentication/authorization; restrict origins and credentials properly.
- **Content negotiation:** if JSON varies by **Accept, Accept-Language**, or identity, then `ETag`, `Vary`, and `Content-Language` must reflect the actual representation. Never issue the same strong ETag for two different byte representations.

**Complex proxy setups:** test both direct backend calls and traffic passing through your real ingress/CDN. A GET over public HTTPS must never return a `Link` pointing to `internal-service:8080` or unencrypted HTTP. If including a `self` link on errors, ensure a 404 never discloses private paths of another tenant.

## 10. Quick Comparison with Spring MVC

**Jakarta REST** and **Spring MVC** share HTTP-layer concepts, but their annotations and runtimes are not directly interchangeable.

| Task | Jakarta REST | Spring MVC |
|---|---|---|
| Declare route | **@Path, @GET, @POST** | **@RequestMapping, @GetMapping, @PostMapping** |
| Path parameter | **@PathParam** | **@PathVariable** |
| Request URI | **@Context UriInfo** | **ServletUriComponentsBuilder** |
| Build URI | **UriBuilder** | **UriComponentsBuilder** |
| HTTP result | **Response/ResponseBuilder** | **ResponseEntity** |
| Exception mapping | **ExceptionMapper** | **@RestControllerAdvice** |
| Conditional GET | **Request.evaluatePreconditions** | **ETag/ResponseEntity, WebRequest, or MVC support** |

Equivalent idea for 201 + Location in Spring MVC:

~~~java
@PostMapping("/v1/orders")
ResponseEntity<OrderView> create(@Valid @RequestBody CreateOrderRequest dto) {
    OrderView order = service.createForCurrentUser(dto);
    URI uri = ServletUriComponentsBuilder.fromCurrentRequestUri()
            .path("/{id}")
            .buildAndExpand(order.id())
            .toUri();
    return ResponseEntity.created(uri).body(order);
}
~~~

This Spring snippet is illustrative and needs imports, service, security, and transaction handling. **@Context UriInfo is not a Spring Servlet request**, and **ResponseEntity does not operate as a Jakarta REST Response** when only Jersey/RESTEasy is active; pick one stack cleanly instead of mixing annotations arbitrarily.

## 11. HTTP Testing and Exercise

Do not only unit-test builders: verify responses **through the Jakarta REST runtime and proxy**. Minimum test matrix:

| Scenario | Expected Evidence |
|---|---|
| Successful POST | **201 + Location** resolves via GET to right order, body ID matches |
| POST retry after timeout | Idempotency does not create two orders |
| Context path or HTTPS gateway | Absolute URIs use right public origin/prefix |
| Forged `Host`/`Forwarded` | Never produces `Location`/`Link` to attacker domain |
| GET belonging to another tenant | 403/404 per policy, no entity/link leak |
| Cursor with reserved characters | `next` link preserves filters and encodes properly |
| GET with matching `If-None-Match` | **304 no body**, valid ETag and cache metadata |
| Representation changed | 200 + new ETag, never stale 304 |
| Private resource through shared cache | No data leaked across users/tenants |
| Validation, conflict, DB error | Safe Problem Details with appropriate status |

In integration tests using a runtime such as **JerseyTest/RESTEasy test harness**, assert status, `Location`, `Link`, and follow-up GETs; use mock/fake services only for HTTP contracts and real DBs for isolation/concurrency. You can unit-test **UriBuilder** separately:

~~~java
URI uri = UriBuilder.fromPath("/v1/orders/{id}").build("o-918");
assertEquals("/v1/orders/o-918", uri.toString());
~~~

That unit test does not prove `Host`/`Forwarded` policy; run that scenario through a trusted proxy sending forged headers.

### Exercise: Cacheable Document API with Permissions

A service receives **POST /v1/documents** and creates **doc-73**. GET returns private documents with **self/collection** links; collection GET uses **cursor**; public documents include **ETag**. The service runs behind a proxy at prefix **/gateway/api**.

Design: **(1)** 201 + Location response; **(2)** extracting base URI and paths from `UriInfo`; **(3)** `next` link preserving filters; **(4)** private vs. public metadata; **(5)** 304 handling; **(6)** at least five security/URI/cache tests.

**Hints:** use **getBaseUriBuilder().path(resource).path(method)** or **getAbsolutePathBuilder()** appropriately; never assemble URIs from raw `Host`. For private documents set **private/no-store** and check owner on GET. Public catalogs can use ETag + appropriate `Cache-Control`; 304 carries no body. `next` links carry verified cursors and never access tokens.

## 12. Checklist and References

- [ ] **ResponseBuilder** emits right status/entity, with no body on 204/304.
- [ ] **201 + Location** points to real resource; 202 + job Location follows a clear contract.
- [ ] **UriInfo/UriBuilder** handles base, path, query, and encoding properly.
- [ ] **Link** uses clear relations and never replaces authorization.
- [ ] **ETag/Last-Modified/Vary/Cache-Control** match representation and permissions.
- [ ] Proxy/public origin, CORS, cross-tenant, and caching are tested end-to-end.
- [ ] **ExceptionMapper** hides internals; HTTP errors/Problem Details are consistent.

References: **Jakarta RESTful Web Services**, https://jakarta.ee/specifications/restful-ws/; **Jakarta REST API**, https://jakarta.ee/specifications/restful-ws/3.1/apidocs/; **RFC 9110 HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 9111 HTTP Caching**, https://www.rfc-editor.org/rfc/rfc9111.html; **RFC 8288 Web Linking**, https://www.rfc-editor.org/rfc/rfc8288.html; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html; **Spring MVC**, https://docs.spring.io/spring-framework/reference/web/webmvc.html.

**Conclusion:** **Response** defines status, entity, and metadata; **UriInfo/UriBuilder** constructs resource URIs and contextual links. A solid REST API guarantees that **Location and Link point to valid resources, cache validators match representations, errors preserve HTTP semantics, and every access path enforces permissions**, even behind reverse proxies or under client retries.
