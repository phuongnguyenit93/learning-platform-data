# Building Location, Links, and URIs with URI Builders

A client sends **POST /v1/orders** and the server creates **o-918**. The client needs a clean URI to GET or update it. Concatenating strings from `Host`, path, and ID easily corrupts **Location** when proxies, context paths, or special characters are involved.

**UriComponentsBuilder**, **ServletUriComponentsBuilder**, and **MvcUriComponentsBuilder**, together with **ResponseEntity**, build `Location` headers and links from templates and mappings. This lesson belongs to the **Spring MVC** chapter of the **INTEGRATION_API_REST** module, covering HTTP, security, OpenAPI, and testing.

## 1. Objectives and Principles to Uphold

After this lesson, you can:

1. Choose **Location** for **201 Created**, **202 Accepted**, and **3xx** redirects, and distinguish it from **Content-Location** and response link relations.
2. Construct URIs with templates, path segments, and query parameters using **UriComponentsBuilder**, understanding **encoding before vs. after expansion**.
3. Use **ServletUriComponentsBuilder** for the current request/context path and **MvcUriComponentsBuilder** for controller mappings.
4. Return **ResponseEntity.created(uri)** and provide semantic **self/collection/next/related** links.
5. Handle origin resolution behind reverse proxies, **Forwarded/X-Forwarded-*** headers, context paths, and external hostnames without introducing Host header injection.
6. Test URIs, encoding, statuses, authorization, schemas, and gateway paths via MockMvc and integration tests.

Three principles:

- **URIs describe resources**, not Java method names; published paths must stay contract-stable.
- **URI builders handle structure and encoding**; they do not automatically verify permissions, host trustworthiness, or business data validity.
- **Response headers and body must agree**: `Location` and `self` must resolve to the same resource, and newly created routes must be readable within the published permission scope.

## 2. HTTP Semantics of Location

Under HTTP Semantics (**RFC 9110**), **Location** is a response header holding a **URI reference** pointing to a resource related to the request outcome. Its exact meaning depends on the **status code**.

| Scenario | HTTP Status | Meaning of Location | What Should the Client Do? |
|---|---|---|---|
| POST creates order successfully | **201 Created** | URI of the primary created resource | Store URI and GET when needed |
| PUT creates resource at a target URI | **201 Created** | Typically the created target URI itself | Use URI to GET/verify |
| Accepted report generation request | **202 Accepted** | Per **API contract**, typically points to a job/status resource | Poll GET job; do not treat task as finished |
| Redirect to result or another page | **303 See Other** | URI for client retrieval, typically via GET | Follow redirect rules; do not blindly replay POST |
| Temporary redirect keeping method | **307 Temporary Redirect** | Temporary target URI | Keep original method/body per semantics |
| Permanent redirect keeping method | **308 Permanent Redirect** | Long-term target URI | Account for client/cache impacts |

Resource creation example:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <access-token>

{"cartId":"cart-73"}
~~~

~~~http
HTTP/1.1 201 Created
Location: https://api.example.test/v1/orders/o-918
Content-Type: application/json
Cache-Control: no-store

{"id":"o-918","status":"PENDING"}
~~~

**201** confirms the resource was created; `Location`, when present, identifies the primary resource. For POST creating a collection member, return `Location` so clients do not have to assemble URIs manually.

### 2.1. Is a Relative Location Valid?

Yes. **Location** accepts a **URI-reference**, not strictly an absolute URI:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/o-918
~~~

Relative `Location` avoids hostname coupling; clients must resolve URI-references per standards. Paths starting with **/** are root-relative: account for deployment prefixes like **/api**. When the contract demands an absolute URI, use a trusted public origin.

### 2.2. Location Is Not Content-Location

| Header | Question Answered |
|---|---|
| **Location** | Where is the resource or redirect target related to this response? |
| **Content-Location** | Which URI corresponds to the representation carried in this response body? |
| **Link** | Which related resources/relations connect to this resource? |

Never use **Content-Location** in place of `Location` on a **201** response merely because the body contains the newly created representation. `Content-Location` describes the **representation** and does not instruct clients to redirect.

### 2.3. 202 and Job Location Are a Contract Choice

~~~http
HTTP/1.1 202 Accepted
Location: /v1/jobs/j-88
Retry-After: 5
Content-Type: application/json

{"jobId":"j-88","status":"QUEUED"}
~~~

**202** means processing is not complete; pointing `Location` to a job resource is an **API convention**, not mandatory for every 202. `Retry-After` guides polling. Retrying POST after a timeout still requires idempotency/reconciliation.

## 3. Why Avoid String Concatenation for URIs?

A seemingly simple snippet:

~~~java
String location = request.getScheme() + "://"
        + request.getHeader("Host")
        + "/v1/orders/" + orderId;
~~~

carries several risks:

- **Host header** can be client-supplied; copying it straight into `Location` can cause **wrong-domain links, open redirects, or password-reset poisoning** in similar contexts.
- Apps behind proxies may see **http://internal-service:8080** instead of **https://api.example.test**.
- Context paths like **/api** or servlet mappings cause missing or duplicated path prefixes.
- IDs containing **spaces, ?, #, /, %, or Unicode** must be encoded per **URI component** rules, not concatenated raw.
- Query parameters can be malformed, duplicated, or lose filters when constructing pagination links.
- Changing a route from **/orders/{id}** to another path forces updates across every scattered string concatenation.

Builders reduce string bugs, yet **do not automatically validate input**.

## 4. UriComponentsBuilder: Path, Query, and URI Templates

**UriComponentsBuilder** needs no active HTTP request; it builds relative or absolute URIs from explicit templates. Java/Spring example:

~~~java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.UriComponentsBuilder;

class UriExamples {
    URI order(String orderId) {
        return UriComponentsBuilder
                .fromPath("/v1/orders/{orderId}")
                .encode()
                .buildAndExpand(Map.of("orderId", orderId))
                .toUri();
    }

    URI list(String category, int page, int size) {
        return UriComponentsBuilder
                .fromPath("/v1/products")
                .queryParam("category", "{category}")
                .queryParam("page", page)
                .queryParam("size", size)
                .encode()
                .buildAndExpand(Map.of("category", category))
                .toUri();
    }
}
~~~

When `orderId` is **o-918**, the result is **/v1/orders/o-918**. When `category` is **camera & lens**, the query parameter is properly encoded instead of letting **&** split it into two parameters.

### 4.1. Encode Before or After Expansion?

An important distinction:

~~~java
// Recommended when variable is opaque data that may contain reserved chars.
URI strict = UriComponentsBuilder
        .fromPath("/v1/orders/{id}")
        .encode()                   // encode template first
        .buildAndExpand("o/918")
        .toUri();                   // /v1/orders/o%2F918

// Not completely equivalent to UriComponents.encode() after expand.
URI componentAware = UriComponentsBuilder
        .fromPath("/v1/orders/{id}")
        .buildAndExpand("o/918")
        .encode()
        .toUri();
~~~

**Calling `builder.encode()` before expansion** prepares the template and strictly encodes URI variable values, including reserved characters like **/** when they are *part of an ID's data* rather than path delimiters. **Calling `UriComponents.encode()` after expansion** encodes by component structure and may preserve reserved characters valid inside that component, so the two are not interchangeable in all cases.

Never use **URLEncoder** for whole URLs; it targets form encoding and uses different **`+`** rules from URI paths. Nor should you pre-encode a value and feed it to a builder that encodes again without a clear convention: **double encoding** turns **%2F** into **%252F**.

Servlet containers may reject or decode **%2F** before routing. For IDs containing slashes, prefer URL-safe IDs; valid encoding alone does not guarantee the server will route it.

### 4.2. Path Segments vs. Full Path

~~~java
URI uri = UriComponentsBuilder
        .fromUriString("https://api.example.test")
        .pathSegment("v1", "orders", "{id}")
        .encode()
        .buildAndExpand("o-918")
        .toUri();
~~~

**pathSegment** expresses individual segments, preventing missing or extra slashes. **path** suits a complete path template. If segments come from external input, business validation and character restrictions are still needed so downstream systems interpret them safely.

### 4.3. Multi-Valued Query Parameters

~~~java
URI next = UriComponentsBuilder
        .fromPath("/v1/products")
        .queryParam("tag", "camera", "mirrorless")
        .queryParam("cursor", "{cursor}")
        .encode()
        .buildAndExpand("opaque+cursor/next")
        .toUri();
~~~

Clients follow the server-provided **next** link, preserving filters/sorts without tampering with opaque cursors or putting tokens in URIs.

## 5. ServletUriComponentsBuilder: Building URIs from the Current Request

**ServletUriComponentsBuilder** draws from the active Spring MVC request:

| Method | What It Takes from the Request | Ideal Use Case |
|---|---|---|
| **fromCurrentRequestUri()** | Scheme, host, port, and request path, **excluding query** | POST to collection, appending **/{id}** for `Location` |
| **fromCurrentRequest()** | Request URI **including query** | Keeping filters/sorts when building next/prev page links |
| **fromCurrentContextPath()** | Application origin and context path | Building another route from the application root |
| **fromCurrentServletMapping()** | Origin, context path, and servlet mapping | Apps with non-root `DispatcherServlet` mappings |

A POST to **/v1/orders**:

~~~java
import java.net.URI;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

URI location = ServletUriComponentsBuilder
        .fromCurrentRequestUri()
        .path("/{id}")
        .encode()
        .buildAndExpand("o-918")
        .toUri();
~~~

A POST to **https://api.example.test/v1/orders** produces Location **https://api.example.test/v1/orders/o-918**. **`fromCurrentRequest()`** can unintentionally retain query parameters; prefer **`fromCurrentRequestUri()`** here.

### 5.1. Starting from Context Path

~~~java
URI uri = ServletUriComponentsBuilder
        .fromCurrentContextPath()
        .path("/v1/orders/{id}")
        .encode()
        .buildAndExpand("o-918")
        .toUri();
~~~

A context path **/shop-api** yields **https://api.example.test/shop-api/v1/orders/o-918**. Avoid duplicating prefixes when proxies already apply forwarded headers.

### 5.2. Do Not Rely on the Request When Public Origin Is Untrusted

Builders do not validate `Host`/`Forwarded`; proxies passing forged headers can make `Location` point to an attacker's domain.

Safer options:

1. **Prefer relative `Location`** when contract/clients permit, deriving paths from app routes.
2. When an absolute URI is needed, use a **configured and controlled public base URL**, such as **https://api.example.test**, rather than reading arbitrary headers.
3. If forwarded info must be used, configure a **trusted reverse proxy** to **strip/overwrite** external client headers and accept only headers emitted by trusted proxies.
4. Enforce hostname allowlists, HTTPS scheme, valid ports/prefixes, and run integration tests from ingress to backend.

Example using a trusted base URL:

~~~java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

class PublicUriFactory {
    private final URI publicBaseUri;

    PublicUriFactory(String configuredBaseUri) {
        // Read strictly from deployment config, never client body/headers.
        this.publicBaseUri = URI.create(configuredBaseUri);
    }

    URI order(String id) {
        return UriComponentsBuilder.fromUri(publicBaseUri)
                .path("/v1/orders/{id}")
                .encode()
                .buildAndExpand(id)
                .toUri();
    }
}
~~~

Validate `publicBaseUri` at startup: HTTPS, allowed host/prefix, no user-info/query/fragment. With base **https://api.example.test/shop-api**, test the final assembled path.

### 5.3. Spring Boot and ForwardedHeaderFilter

When TLS terminates at a reverse proxy, the backend may only see internal HTTP and an internal host. **Forwarded** (RFC 7239) and **X-Forwarded-Proto/Host/Port/Prefix** headers can describe the public URI. Spring supports handling these via runtime forwarded-header support and **ForwardedHeaderFilter** in Servlet environments.

Illustrative Spring Boot configuration:

~~~yaml
server:
  forward-headers-strategy: framework
~~~

Framework configuration **does not create a trust boundary**. Edge proxies must strip/overwrite client-sent `Forwarded`/`X-Forwarded-*` headers. The **native** strategy can be used when the container/proxy trust is properly configured; avoid running both mechanisms simultaneously.

Test through both backend and public proxy: URIs must use **HTTPS** with the right host/prefix and never expose **internal-service:8080**.

## 6. MvcUriComponentsBuilder: Linking via Controller Mappings

When paths depend on **@RequestMapping, @GetMapping, and @PathVariable**, building links from method mappings reduces hardcoded paths scattered across layers.

~~~java
import java.net.URI;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.mvc.method.annotation.MvcUriComponentsBuilder;
import static org.springframework.web.servlet.mvc.method.annotation.MvcUriComponentsBuilder.on;

@RestController
@RequestMapping("/v1/orders")
class OrdersReadController {

    @GetMapping("/{id}")
    public ResponseEntity<String> getById(@PathVariable String id) {
        return ResponseEntity.ok(id);  // Mapping illustration.
    }
}

class OrdersLinks {
    URI detail(String id) {
        return MvcUriComponentsBuilder
                .fromMethodCall(on(OrdersReadController.class).getById(id))
                .encode()
                .build()
                .toUri();
    }
}
~~~

**fromMethodCall** derives the URI from the mapping via a proxy **without executing business logic**. Changing mappings still requires backward-compatibility review for public URIs.

Proxying has limitations with `final` classes/methods and certain configurations; test against your actual Spring version.

### 6.1. Which Builder Should You Pick?

| Need | Recommendation |
|---|---|
| Build URI from template independent of request | **UriComponentsBuilder** |
| POST to collection, append ID to request path | **ServletUriComponentsBuilder.fromCurrentRequestUri()** |
| Link starting from deployed context path | **ServletUriComponentsBuilder.fromCurrentContextPath()** |
| Link from controller method mapping | **MvcUriComponentsBuilder** |
| HATEOAS links by relation and mapping | **WebMvcLinkBuilder** (Spring HATEOAS) |
| Public absolute URL across multiple proxies | **Configured public base URI** or proven forwarded-header trust chain |

No builder replaces **URI contract decisions** and authorization rules. Choose the builder matching stability requirements, deployment topology, and proxy setup.

## 7. ResponseEntity: Pairing Location with Status Codes

Example **order** resource with Spring Web MVC and Java 17:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

record CreateOrderRequest(@NotBlank String cartId) {}
record OrderView(String id, String status, long totalMinor, String currency) {}

interface OrdersService {
    // Authz, validation, transactions, and idempotency live in the service.
    OrderView createForCurrentUser(CreateOrderRequest request);
    OrderView findVisibleForCurrentUser(String id);
}

@RestController
@RequestMapping("/v1/orders")
class OrdersController {
    private final OrdersService orders;

    OrdersController(OrdersService orders) {
        this.orders = orders;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE,
                 produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderView result = orders.createForCurrentUser(request);
        URI location = ServletUriComponentsBuilder.fromCurrentRequestUri()
                .path("/{id}")
                .encode()
                .buildAndExpand(result.id())
                .toUri();
        return ResponseEntity.created(location)
                .cacheControl(CacheControl.noStore())
                .body(result);
    }

    @GetMapping(value = "/{id}",
                produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderView> get(@PathVariable String id) {
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(orders.findVisibleForCurrentUser(id));
    }
}
~~~

When handling a POST to **https://api.example.test/v1/orders**, `Location` must point to a resource readable via **GET /v1/orders/{id}**. **ResponseEntity.created(uri)** sets **201 Created and Location**; chain **body(result)** if a body is returned. For personal resources, the example sets **Cache-Control: no-store**; a creation status does not skip permission checks on subsequent GETs.

### 7.1. Only Emit the URI After Business Transaction Success

Never return **201** if you only enqueued a command and the order resource does not yet exist per contract. For async job creation, use **202 + job Location**; if saving the order succeeds while sending an email fails, define clearly whether the order counts as created and how outbox/compensation handles it.

For POST endpoints exposed to client retries after timeouts, apply **Idempotency-Key** or unique business constraints per contract. Builders do not stop duplicate orders; they only format an **accurate URI** for the order actually recorded.

### 7.2. PUT Creating a Resource at a Known URI

~~~http
PUT /v1/preferences/u-17 HTTP/1.1
Content-Type: application/json
If-None-Match: *

{"theme":"dark"}
~~~

If creation is allowed and preconditions hold, **201 + Location: /v1/preferences/u-17** is appropriate; if it already exists, the precondition returns **412**. A PUT replacing an existing resource normally returns **200** or **204**, rather than 201 just because a DB write ran.

### 7.3. Do Not Emit Location on Read-Only Responses

An ordinary GET does not need **Location** to say "this is my own URL"; use a **self link** or semantic metadata. `Location` with **200 OK** does not trigger browser redirects as 3xx does; avoid sending mixed signals.

## 8. Building Links: self, collection, next, and HATEOAS

**Location** identifies the URI tied to resource creation or redirection **outcomes**. Meanwhile, the **Link header** (RFC 8288) or embedded representation links let clients **discover related resources**, such as **self, collection, next, prev, related**. Every response need not carry all possible links; include what navigation and permissions call for.

A detail GET can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v1/orders/o-918>; rel="self"
Link: </v1/orders>; rel="collection"

{"id":"o-918","status":"PENDING"}
~~~

**Link** provides explicit link relations; clients follow returned URIs instead of hardcoding path assembly. The **next** relation is especially useful for cursor pagination:

~~~java
import java.net.URI;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

URI next = ServletUriComponentsBuilder.fromCurrentRequest()
        .replaceQueryParam("cursor", "{nextCursor}")
        .encode()
        .buildAndExpand("cur+12/abc")
        .toUri();
~~~

This preserves active filters from the current request while replacing `cursor`. **Cursors are opaque**: clients must not decode, increment, or synthesize them from page numbers. Allowlist/sanitize accepted query parameters before emitting links; never echo access tokens or secrets present in the client's query string.

### 8.1. Spring HATEOAS WebMvcLinkBuilder

If the project uses **spring-boot-starter-hateoas**, links can be generated from mappings:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.*;

class OrderRepresentationFactory {
    EntityModel<OrderView> toModel(OrderView order) {
        Link self = linkTo(
                methodOn(OrdersController.class).get(order.id()))
                .withSelfRel();
        return EntityModel.of(order, self);
    }
}
~~~

This snippet references **OrdersController** from Section 7 solely to illustrate representation building; if returning `EntityModel` from a live endpoint, update return types and maintain a consistent **media type contract**. Spring HATEOAS supports HAL with **application/hal+json** and `_links` when configured. Never mix HAL with an ad-hoc JSON layout just because both have an `_links` field.

**Links do not replace authorization:** hiding a link does not stop clients from calling the endpoint directly. The server must enforce role/ownership and state checks. Never embed tokens or secret IDs in links.

## 9. Security and Stability of Location and URIs

| Risk | Error Example | Mitigation |
|---|---|---|
| **Host header injection** | `Location` points to `evil.example` due to altered `Host` | Trusted proxy, allowlist/public base URI |
| **Forwarded header spoofing** | Client injects `X-Forwarded-Host` | Edge proxy strips/overwrites before Spring |
| **Path traversal/URI components** | ID contains slashes, `?`, `#`, or special chars | URI templates + encoding + ID validation |
| **Open redirect** | Redirect accepts unvalidated absolute URI from query | Redirect only to allowed routes/domains |
| **PII in URIs** | Links expose emails, session tokens, or transaction details | Use opaque IDs; never put secrets in queries |
| **IDOR/BOLA** | Link to another user's order still returns data on GET | Enforce tenant/owner/permissions at target endpoint |
| **Cache leak** | `Location`/`self` leads to private response being public-cached | Appropriate `Cache-Control`; `Vary`/authorization |
| **HTTP downgrade** | Absolute links emit `http` behind external HTTPS | Verify public scheme and proxy TLS config |

### 9.1. Input Validation Differs from URI Encoding

Encoding turns a value into a syntactically valid URI component; it **does not** prove the value is a **valid ID** or that the caller is authorized. For instance, **`../admin`** properly encoded still must not be accepted as an order ID. For order IDs, use server-issued formats, length bounds, and validation before querying. When redirecting to client-supplied URLs, **parse and allowlist scheme/host/port** rather than merely encoding.

### 9.2. CORS and Absolute Links

A cross-origin frontend can read **Location** or **Link** headers from JavaScript only if a valid CORS policy exposes them:

~~~http
Access-Control-Expose-Headers: Location, Link
~~~

This **does not grant permission** for the frontend to fetch the resource; the follow-up request still requires authentication/authorization. For credentialed responses, CORS must configure explicit origins and compatible policies; never enable an unrestricted wildcard "for convenience." Cross-origin redirects may introduce additional CORS rules, preflights, or changes in credential forwarding.

### 9.3. Absolute URI or Relative URI?

Choose based on actual clients:

- **Relative**: sensible when consumers and client HTTP libraries resolve URI-references per standards, avoiding coupling to public hostnames/prefixes when designed properly.
- **Absolute**: helpful for callbacks, webhooks, external links, or SDKs expecting self-contained URLs; must derive from a trusted configured origin.
- **Mixed deployments**: if a service spans multiple domains/tenants, generate URIs using an **approved tenant-bound domain**, never an arbitrary host sent by the requester.

Do not decide merely from gut instinct that "REST always requires absolute URLs": RFCs allow URI-references for `Location`. Conversely, if client contracts require absolute URIs, honor the contract and test the exact hostname.

## 10. OpenAPI: Publishing Location and Resource URIs

Clients need to know which resource **Location** points to, which methods can access it, and what schema its response body uses:

~~~yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [cartId]
              properties:
                cartId: { type: string }
      responses:
        '201':
          description: Order created; Location points to its resource
          headers:
            Location:
              description: URI-reference of the created order
              schema: { type: string, format: uri-reference }
          content:
            application/json:
              schema: { type: object }
        '400': { description: Invalid input }
        '401': { description: Unauthenticated }
        '403': { description: Forbidden }
  /v1/orders/{id}:
    get:
      parameters:
        - in: path
          name: id
          required: true
          schema: { type: string }
      responses:
        '200': { description: Order detail }
        '404': { description: Not found or not disclosed }
~~~

In a real project, replace generic `object` schemas with concrete DTOs/Problem Details and add security schemes, idempotency, and response examples. **Declaring `Location` in OpenAPI does not generate the header automatically**; controllers/services must implement it properly and contract tests must verify it.

## 11. Testing with MockMvc and Gateways

An integration test for Section 7's controller (requiring Spring context, fixture/stub service, and valid principal):

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.hamcrest.Matchers.endsWith;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderLocationTest {
    @Autowired MockMvc mvc;

    @Test
    void postReturnsCreatedResourceLocation() throws Exception {
        mvc.perform(post("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"cartId\":\"cart-73\"}"))
           .andExpect(status().isCreated())
           .andExpect(header().string("Location",
                   endsWith("/v1/orders/o-918")));
    }
}
~~~

The test assumes the service is configured to return ID **o-918**. With Spring Security active, tests must supply real principals/tokens and authorities; **never disable authorization to hide errors**. The test above only checks `Location`; add coverage for:

| Test Case | Expectation |
|---|---|
| Create then GET the URI from `Location` | GET returns the exact resource without manually assembling IDs |
| ID/query containing **&, ?, /, Unicode** | URI properly encoded and routed per policy |
| App with context path / forwarded prefix | No missing or duplicated prefixes |
| HTTPS proxy with public host | Links use HTTPS and approved domain |
| Forged `Host`/`Forwarded` headers | Never emits `Location` pointing to attacker domain |
| Two tenants calling the same ID | Resource permissions remain enforced |
| JSON missing `cartId` | No order or fake `Location` created |
| POST timeout then retry | Idempotency prevents creating two orders |

Controller tests **do not prove the forwarded-header trust chain**; test through a real proxy/gateway with controlled inbound headers.

## 12. Design Exercise

An invoice API runs at **https://api.example.test/shop-api**. **POST /v1/invoices** returns **201 + Location**; **GET /v1/invoices/{id}** reads an invoice. One client sends resource names containing special characters; the gateway terminates TLS and adds a path prefix. Additionally, the invoice list uses **cursor pagination**.

Tasks: (1) write the 201 response for invoice **inv-73**; (2) build the detail URI with `UriComponentsBuilder`; (3) use `ServletUriComponentsBuilder` safely behind a proxy; (4) build a `next` `Link` preserving filters; (5) propose tests for `Host`/`Forwarded` spoofing and cross-tenant access; (6) explain when to choose a relative URI.

**Hint:** `Location` is **/shop-api/v1/invoices/inv-73** (relative) or an absolute URI using the approved HTTPS host. The builder uses the **{id}** template with **encode before expand**; the `next` link replaces `cursor` while keeping valid filters. Never trust arbitrary `Host` headers, and GET invoice must still check owner/tenant.

## 13. Checklist and Standards

- [ ] `201` has `Location` pointing to a real resource; `202` points to a job only per contract.
- [ ] Use templates/URI builders instead of string concatenation; verify encoding, queries, and context paths.
- [ ] Public host/scheme controlled; `Forwarded` headers backed by trusted proxies.
- [ ] Link relations match semantics; never use links as authorization.
- [ ] Controller and OpenAPI align; test 201 → GET, CORS, gateway, and security.

References: **RFC 9110 — HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 3986 — URI Generic Syntax**, https://www.rfc-editor.org/rfc/rfc3986.html; **RFC 7239 — Forwarded HTTP Extension**, https://www.rfc-editor.org/rfc/rfc7239.html; **RFC 8288 — Web Linking**, https://www.rfc-editor.org/rfc/rfc8288.html; **Spring Framework — URI Building**, https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-uri-building.html; **Spring HATEOAS**, https://docs.spring.io/spring-hateoas/reference/index.html.

**Conclusion:** **Location** conveys the URI of a created resource or redirect target; **Link** expresses navigational relations. In Spring MVC, URI builders keep structure, variables, and encoding sound, yet **public origin, proxy trust boundaries, access control, and HTTP contracts** must still be designed, protected, and tested independently.
