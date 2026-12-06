# Relative Links, Absolute Links, and Base URLs Behind a Proxy

## 1. Objectives and Running Scenario

In the **URI Design** chapter of the `INTEGRATION_API_REST` module, a URI must identify the right resource from the API caller's perspective. Resource names and HTTP methods can be right, yet an API remains hard to use if pagination links drop a prefix, `Location` points to an internal hostname, or OpenAPI documentation sends HTTP requests when the public entry point requires HTTPS.

After this lesson, learners will be able to:

- Distinguish absolute URLs, relative-path references, and root-relative references.
- Determine the base URI for resolving links inside responses.
- Explain why a trailing `/` on the base changes the resolved target URI.
- Recover scheme, host, port, and public prefix when a service sits behind a reverse proxy.
- Generate links in Java/Spring and build test cases through a gateway.

Suppose an order management API has the following mapping:

```text
Client calls:     https://api.example.com/rest/orders/42
Reverse proxy:    terminates TLS and strips the /rest prefix
Service receives: http://rest-service:8080/orders/42
Controller route: /orders/{id}
```

Order `42` is still the same resource. `rest-service:8080` is only for internal infrastructure routing; the client-facing contract uses the public address.

## 2. Separate Origin, API Base, and Resource URI

Given the URL:

```text
https://api.example.com/rest/orders/42?view=summary
```

We have:

| Component | Value in example | Meaning |
| --- | --- | --- |
| Scheme | `https` | Protocol used on the client side |
| Authority | `api.example.com` | Host and port if explicitly specified |
| Origin | `https://api.example.com` | Effective scheme, host, and port; no path |
| Public prefix | `/rest` | Path segment the gateway uses to route requests to the API |
| Path | `/rest/orders/42` | Path to the resource in the public URI space |
| Query | `view=summary` | Request parameters |
| API base per this lesson's convention | `https://api.example.com/rest/` | Base with trailing slash for resolving child paths |

"Base URL" is often used loosely for different values. In design discussions, clarify whether you mean the **origin**, the **API base**, or the **URL of the current response**. All three can appear within the same application.

For example, a frontend lives at `https://shop.example.com/`, while the API lives at `https://api.example.com/rest/`. The frontend page's origin is not the base for API links.

## 3. Link Forms and Resolution Results

A URI-reference can be an absolute URI or a relative reference. A reference starting with a single `/` has an absolute path, yet still needs scheme and authority from the base. It is not a full absolute URL. Resolution rules are specified in [RFC 3986, Sections 4–5](https://www.rfc-editor.org/rfc/rfc3986.html#section-5).

Given the base:

```text
https://api.example.com/rest/orders/42?view=summary
```

Results for illustrative examples constructed in this lesson:

| Reference | Form | Resolved target URI |
| --- | --- | --- |
| `https://api.example.com/rest/orders/43` | Absolute URL | `https://api.example.com/rest/orders/43` |
| `43` | Relative path | `https://api.example.com/rest/orders/43` |
| `./43` | Relative path | `https://api.example.com/rest/orders/43` |
| `../customers/7` | Move up one level then continue | `https://api.example.com/rest/customers/7` |
| `/orders/43` | Root-relative path | `https://api.example.com/orders/43` |
| `/rest/orders/43` | Root-relative path carrying prefix | `https://api.example.com/rest/orders/43` |
| `?view=detail` | Replaces query only | `https://api.example.com/rest/orders/42?view=detail` |
| `//other.example.net/orders/43` | Network-path reference (authority without scheme) | `https://other.example.net/orders/43` |

Two common bugs:

1. A client appends `/orders/43` to an "API base" and assumes `/rest` stays intact.
2. A client treats `//other.example.net/...` as a same-host path, when the authority actually changed.

Do not adopt `//host/path` as a convention for new APIs. Its scheme depends on the base, and destination changes are easy to miss when inspecting only leading characters.

### 3.1. A Trailing Slash on the Base Matters

Compare:

```text
Base:   https://api.example.com/rest/orders
Ref:    42
Target: https://api.example.com/rest/42

Base:   https://api.example.com/rest/orders/
Ref:    42
Target: https://api.example.com/rest/orders/42
```

In the first example, the final segment `orders` is replaced. Calling something a "collection" in the domain model does not make a URI resolver treat the path as a directory.

Similarly:

```text
Base https://api.example.com/rest/ + orders/42
  -> https://api.example.com/rest/orders/42

Base https://api.example.com/rest + orders/42
  -> https://api.example.com/orders/42
```

Specify the trailing slash explicitly for the **root used as base**. That rule is independent of whether the collection endpoint itself is published at `/orders` or `/orders/`.

### 3.2. Do Not Assemble URIs via String Concatenation

This pattern does not handle encoding, queries, or slashes:

```java
String target = baseUrl + "/" + resourcePath;
```

If `resourcePath` already starts with `/`, the result gets a double slash. If data contains `?`, `#`, or `&`, they can be misinterpreted as URI syntax.

Use a URI builder to append path segments and query parameters. Clarify whether inputs are unencoded data or already-encoded URIs to avoid double encoding. For business IDs permitting special characters, also align encoded-slash handling across the gateway and router.

## 4. The Base for Links in JSON Must Be Part of the Contract

A JSON field named `href` does not automatically tell clients the resolution rule. An API can use a media type with dedicated link semantics, or publish an explicit convention.

In this example, the contract states:

> Values in `links` are URI-references. When they are relative references, the client resolves them against the final public URL used to fetch that response.

Request:

```http
GET /rest/orders?status=paid&page=1&size=20 HTTP/1.1
Host: api.example.com
```

Illustrative response:

```json
{
  "items": [
    {
      "id": 42,
      "links": {
        "self": "orders/42"
      }
    }
  ],
  "links": {
    "self": "?status=paid&page=1&size=20",
    "next": "?status=paid&page=2&size=20"
  }
}
```

With base `https://api.example.com/rest/orders?status=paid&page=1&size=20`:

- `orders/42` resolves to `https://api.example.com/rest/orders/42`.
- `next` keeps the collection path and carries all filters to preserve.
- `?page=2` alone would replace the entire query; `status=paid` and `size=20` are not automatically inherited.

Illustrative JavaScript client:

```javascript
const response = await fetch(
  "https://api.example.com/rest/orders?status=paid&page=1&size=20"
);
if (!response.ok) {
  throw new Error("Failed to retrieve orders list");
}

const body = await response.json();
const self = new URL(body.items[0].links.self, response.url);
console.log(self.href);
// https://api.example.com/rest/orders/42

if (body.links.next) {
  const next = new URL(body.links.next, response.url);
  console.log(next.href);
  // https://api.example.com/rest/orders?status=paid&page=2&size=20
}
```

Here `response.url` must be passed as the base. Calling `fetch(body.links.next)` directly from a web page uses the page's base and can send the request to the frontend by mistake.

If JSON is copied to a queue or saved to a file, the URL used to fetch the response may be lost. In such cases, store the base alongside it or choose absolute URLs for links that must stand alone. If the client and API sit on different origins, CORS configuration must permit reading the corresponding responses.

## 5. `Location` on Resource Creation: Check the Request URI Too

HTTP allows `Location` to contain a URI-reference. Relative references are resolved against the request's target URI; with `201 Created`, it points to the primary newly created resource. This is an HTTP header rule independent of the JSON contract above. [RFC 9110, Section 10.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.2)

Suppose the client sends `POST https://api.example.com/rest/orders`, without a trailing slash:

| `Location` value | URI the client resolves | Assessment in this scenario |
| --- | --- | --- |
| `42` | `https://api.example.com/rest/42` | Wrong resource |
| `orders/42` | `https://api.example.com/rest/orders/42` | Correct for the stated request URI |
| `/orders/42` | `https://api.example.com/orders/42` | Lost prefix |
| `/rest/orders/42` | `https://api.example.com/rest/orders/42` | Correct on the same origin |
| `https://api.example.com/rest/orders/42` | Unchanged | Correct and self-contained |
| `http://rest-service:8080/orders/42` | Unchanged | Exposes internal address; client may not be able to reach it |

Response chosen for this lesson:

```http
HTTP/1.1 201 Created
Location: https://api.example.com/rest/orders/42
Content-Type: application/json

{
  "id": 42,
  "links": {
    "self": "https://api.example.com/rest/orders/42"
  }
}
```

`201` reports successful creation; the client can explicitly call `GET` on `Location`. Never assume the client will auto-follow it as it would a redirect response.

If the POST-receiving endpoint changes to `/rest/orders/`, the same `orders/42` string takes on a different meaning. Therefore, choosing relative links must go hand-in-hand with canonical path and trailing-slash policies.

## 6. Why Does a Reverse Proxy Break Base URLs?

Deployment diagram:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Reverse proxy
    participant S as REST service
    C->>P: HTTPS POST /rest/orders
    P->>S: HTTP POST /orders + forwarded headers
    S-->>P: 201 + public Location
    P-->>C: 201 + https://api.example.com/rest/orders/42
```

Values that can change across the proxy → service hop:

| Field | What the client sees | Connection to the service |
| --- | --- | --- |
| Scheme | `https` | `http` |
| Host | `api.example.com` | `rest-service` |
| Port | `443` | `8080` |
| Path | `/rest/orders` | `/orders` |
| Prefix | `/rest` | Stripped by proxy |

If application code reads raw connection details on the service side to build URLs, it lacks the information needed to reconstruct the public address.

Three layers must coordinate:

1. The proxy forwards public metadata according to an agreed contract.
2. The application processes that metadata within a trusted boundary.
3. URI-building code uses the processed request or a configured public base.

Merely enabling HTTPS on the controller does not fix host, port, and prefix. Configuring Swagger alone does not fix URLs inside business responses either.

## 7. Forwarded Headers and Trust Boundaries

The standard header can represent the external hop as:

```http
Forwarded: for=203.0.113.10;proto=https;host=api.example.com
```

`proto` and `host` supply information for building addresses. `for` describes the sender of that hop, not the API base. RFC 7239 does not define a universal path-prefix parameter across all proxies. Headers can be altered by clients or intermediate nodes, so the header itself does not prove a trusted origin. [RFC 7239, Sections 5 and 8.1](https://www.rfc-editor.org/rfc/rfc7239.html#section-8.1)

Another widely used header family contract:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Port: 443
X-Forwarded-Prefix: /rest
```

`X-Forwarded-Prefix` is an implementation convention. Operations teams must agree on what the prefix represents and whether the framework replaces or prepends the context path. Do not assume all servers support it identically. [Spring MVC: Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers)

### 7.1. Policy for a Single Edge Proxy Model

For this lesson's model:

- The service accepts connections only from the proxy or a controlled internal network.
- The proxy strips client-supplied forwarded headers and sets its own normalized set.
- Only registered public hosts are accepted.
- The application processes one consistent header family; avoid conflicting values between `Forwarded` and `X-Forwarded-*`.
- Prefix and host headers must never substitute for authentication credentials or tenant authorization.

An attack scenario to test is a client sending `X-Forwarded-Host: attacker.example`. If that value flows straight into password-reset URLs or `Location`, the API has turned untrusted input into a trusted address.

When CDN → ingress → service are chained, identify every trusted hop, where external headers are stripped, and how original HTTPS metadata is preserved. Never arbitrarily pick the first or last entry of a header list.

### 7.2. Nginx Example with a Fixed Entry Point

The following snippet sits inside a `server` block configured with TLS for `api.example.com`. The service is exposed only to the proxy. This illustrates a single fixed origin with no upstream CDN:

```nginx
location /rest/ {
    proxy_pass http://rest-service:8080/;
    proxy_http_version 1.1;

    proxy_set_header Host rest-service:8080;

    # Discard standard headers supplied by the client.
    proxy_set_header Forwarded "";

    # Override values consumed by the example application.
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-Host api.example.com;
    proxy_set_header X-Forwarded-Port 443;
    proxy_set_header X-Forwarded-Prefix /rest;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Ssl "";

    # The application is responsible for generating public Location headers.
    proxy_redirect off;
}
```

With this configuration, `/rest/orders?status=paid` is forwarded as `/orders?status=paid` upstream. The trailing `/` in `proxy_pass` replaces the path prefix matched by `location /rest/`. Omitting the trailing slash in `proxy_pass` changes how paths are forwarded; never treat the two configs as equivalent. [Nginx: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)

The gateway also needs a policy for `/rest` without a trailing slash and must reject unknown hosts. This snippet illustrates the forwarded contract consumed in this lesson; when systems use alternative headers, strip or normalize them at the corresponding boundary.

Rewriting `Location` in the proxy does not fix URLs inside JSON bodies. If the application emits wrong links in both places, fix the URI-building source.

## 8. Building Public URIs in Java/Spring

### 8.1. Choose the Forwarded-Headers Processing Layer

With Spring Boot Servlet, one option is letting Spring Framework handle them:

```yaml
server:
  forward-headers-strategy: framework
```

Boot also offers `native` (using the web server's built-in support) and `none` (disabling automatic processing). Exact capabilities depend on the container and version, especially when a prefix is needed. Pick one responsible layer and verify the active configuration. [Spring Boot: Running Behind a Front-end Proxy Server](https://docs.spring.io/spring-boot/how-to/webserver.html#howto.webserver.use-behind-a-proxy-server)

Do not register extra duplicate filters merely because URIs still look wrong. Inspect the actual headers arriving and the post-processed request first. In WebFlux, the equivalent mechanism is `ForwardedHeaderTransformer`.

`ForwardedHeaderFilter` adjusts the request's view; it does not detect whether a client spoofed headers. Restricting ingress paths and sanitizing headers remain deployment responsibilities. [ForwardedHeaderFilter Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/ForwardedHeaderFilter.html)

### 8.2. Build `Location` from the Processed Request

Here is a utility used within a Spring MVC request, where the application has an empty internal context path and the proxy exposes the `/rest` prefix:

```java
import java.net.URI;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

public final class OrderLinks {

    private OrderLinks() {
    }

    public static URI order(long id) {
        return ServletUriComponentsBuilder
                .fromCurrentContextPath()
                .pathSegment("orders", "{id}")
                .buildAndExpand(id)
                .toUri();
    }
}
```

When forwarded metadata is applied properly, `OrderLinks.order(42)` in this scenario produces:

```text
https://api.example.com/rest/orders/42
```

The controller uses the same URI for both the header and the body. In the following snippet, `orderService`, `CreateOrder`, and `OrderView` are application business components; `OrderView` contains an ID and a self link:

```java
@PostMapping("/orders")
public ResponseEntity<OrderView> create(
        @Valid @RequestBody CreateOrder input) {

    var saved = orderService.create(input);
    URI location = OrderLinks.order(saved.id());

    var body = new OrderView(
            saved.id(),
            location.toASCIIString());

    return ResponseEntity.created(location).body(body);
}
```

This builder reads the current request, so do not use it directly inside background jobs lacking a request. `ServletUriComponentsBuilder` also does not read forwarded headers itself to rewrite the request; an upstream layer must process them first. [ServletUriComponentsBuilder Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/support/ServletUriComponentsBuilder.html)

If building from `fromCurrentRequestUri()`, remember it includes the current path. Appending `orders/{id}` to a request already at `/orders` duplicates the segment. If using `fromCurrentRequest()`, manage the query carefully so filters do not accidentally leak into a newly created resource's link.

For URIs with string data, use templates and the builder's appropriate encoding strategy. Never pass an unvalidated path into a variable intended as an ID.

### 8.3. Explicit Public Base Configuration

When URLs must be generated from background jobs, emails, or events, use application configuration:

```yaml
app:
  public-api-base-url: https://api.example.com/rest/
```

This is an application-defined and bound property, not a built-in Spring Boot property.

Example URI-building method:

```java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

public static URI orderAt(URI publicBase, long id) {
    return UriComponentsBuilder.fromUri(publicBase)
            .pathSegment("orders", "{id}")
            .buildAndExpand(id)
            .toUri();
}
```

On configuration startup, validate that `publicBase` has an allowed scheme and host, the right prefix, and no unexpected user-info, query, or fragment. Each environment must have its own value; the production environment in the example exposes HTTPS only.

If the API serves multiple domains or tenants, map the authenticated tenant to a registered public base. Never take an arbitrary host from a request to build links sent via email. With both URI-building approaches, requests to the target resource must still go through normal authentication and authorization.

## 9. Choosing a Link Form by Usage Need

| Need | Applicable option | Conditions |
| --- | --- | --- |
| Client browsing responses on the same API | Relative reference | Keep base and publish resolution rules |
| Same-origin link wanting explicit public path | Root-relative path like `/rest/orders/42` | Prefix must be built properly per environment |
| `Location` or link needing to be self-contained | Public absolute URL | Trusted source for scheme, host, port, prefix |
| Emails, background jobs, long-lived events | Absolute URL from configured public base | Independent of an active HTTP request |
| Environments frequently changing domains | Relative reference or per-environment config | Clients do not guess the base |

These are contract choices for the illustrative system, not a requirement that every REST API use only one form. An API can use absolute `Location` headers alongside relative pagination links if documented clearly.

Relative links reduce hostname coupling, yet can still lose prefixes. Absolute links are easy to forward, yet must update when public addresses change.

If responses are cached and contain domain- or tenant-dependent URLs, the cache layer must partition entries by those dimensions. Never serve a cached response carrying one tenant's host to another tenant.

## 10. Staying Synchronized with OpenAPI

A minimal OpenAPI description for the public address:

```yaml
openapi: 3.1.1
info:
  title: Order API
  version: "1.0"
servers:
  - url: https://api.example.com/rest
paths:
  /orders:
    get:
      responses:
        "200":
          description: Orders list
```

Here, the endpoint is `https://api.example.com/rest/orders`. OpenAPI specifies appending the path key directly to the server URL rather than applying standard root-relative reference resolution to `/orders`. [OpenAPI 3.1.1: Paths Object](https://spec.openapis.org/oas/v3.1.1.html#paths-object)

Therefore, do not use `new URL("/orders", "https://api.example.com/rest")` to predict the endpoint of the OpenAPI snippet above.

Common configuration mistakes in the example:

- `servers.url` is `http://rest-service:8080`: API exploration tools call the internal address by mistake.
- The prefix appears in both `servers.url` and the path key: the endpoint becomes `/rest/rest/orders`.
- Docs are hosted on another domain while a relative server URL was not checked against the doc-serving location.

OpenAPI configuration and `Location`-generating code must both reflect the public address. Updating one side does not automatically update the other.

## 11. Contract Testing Through the Proxy

A controller test running only against `localhost` typically misses missing prefixes or wrong HTTPS schemes. Add test cases covering the example's public path.

| Case | Input | Outcome to confirm |
| --- | --- | --- |
| Create resource via gateway | POST `https://api.example.com/rest/orders` | `201`; `Location` has HTTPS, public host, right prefix |
| Follow `Location` | GET the returned URI with appropriate credentials | Retrieves the newly created resource |
| Paginate with filters | GET collection with `status=paid` and `size=20` | `next` link keeps filters, size, and prefix |
| Response with relative links | Resolve against the response URL | Target URI matches the contract |
| Spoofed host | Send unlisted forwarded host through gateway | Does not emit URLs pointing to the sender's host |
| Direct service access | Connect from outside permitted network zone | Blocked at network layer or ingress |
| Non-default public port | Test environment using HTTPS port `8443` | Absolute links include the right public port |
| Trailing slash rule | Test canonical URI and slash variant | Behavior matches docs, no wrong-level links generated |
| OpenAPI documentation | Execute request from API explorer tool | Endpoint uses the right scheme, host, and prefix |

These cases are hands-on guidance, not test results from a running system in this lesson.

You can inspect resource-creation responses with an HTTP tool:

```bash
curl -i -X POST "https://api.example.com/rest/orders" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <access-token>" \
  --data '{"sku":"BOOK-REST","quantity":1}'
```

Inspect status, `Location`, and body before following the link. For cross-origin browser clients that need to read `Location`, the gateway/API must expose that header via CORS, such as `Access-Control-Expose-Headers: Location`.

When using MockMvc, attach forwarded headers to the simulated request and ensure the filter is actually in the test chain. MockMvc tests verify how Spring builds URIs; tests through the gateway verify whether the proxy rewrites paths and handles headers as deployed.

## 12. Troubleshooting and Practice Exercises

| Symptom | What to check first |
| --- | --- |
| `Location` contains `http://` | Where TLS terminates, proto header, and forwarded-header processing layer |
| `Location` contains `:8080` | Whether public host/port are being restored |
| `Location` is missing `/rest` | Gateway stripped prefix without forwarding or applying prefix |
| `Location` has `/rest/rest` | Prefix added at multiple layers |
| Link `42` points to `/rest/42` | Collection base lacks a trailing slash |
| Pagination link drops filters | New query does not retain all required parameters |
| Swagger calls succeed while JSON links fail | Server URL config and URI-building code read different sources |
| Only some tenants get wrong links | Whether public base mappings and cache keys partition by tenant |

Practice tasks for learners:

1. Redraw the mapping `https://api.example.com/rest/orders` → `http://rest-service:8080/orders`, noting which components are lost on the internal hop.
2. Design an order-creation response with an absolute `Location` and a paginated list with a relative `next`.
3. Choose forwarded-header or public-base strategies for each flow: live request, email, and background job.
4. Change the public prefix from `/rest` to `/partner/rest`; confirm the business route `/orders` needs no changes.
5. Send a spoofed host header through the gateway and verify the generated URL.
6. Explain why `/orders/42`, `orders/42`, and `42` can resolve to three different addresses from the same base.

Sample answer for the last question, using base `https://api.example.com/rest/orders`:

```text
/orders/42  -> https://api.example.com/orders/42
orders/42   -> https://api.example.com/rest/orders/42
42          -> https://api.example.com/rest/42
```

A complete design specifies allowed link forms, trusted base sources, slash/prefix rules, and how clients resolve references. When these points are captured in the data contract and tested through the gateway, resource URIs retain their meaning even when services move across infrastructure.
