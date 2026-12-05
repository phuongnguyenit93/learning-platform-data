# Cache-Control

A REST response does not only contain data; it can also contain links, embedded resources, affordances, and pagination metadata. When a client or proxy caches that response, subsequent requests can be served faster without calling the origin server again. However, a hypermedia response is only useful while it still accurately reflects the data and capabilities the server intends to advertise. `Cache-Control` lets the server define where a response may be stored, how long it may be reused, and when it must be checked again.

In Spring HATEOAS, caching applies to the entire serialized HTTP representation, including `_links`, `_embedded`, `_templates`, `page`, and business fields. If an order's state changes so that the `cancel` link is removed, a stale cached response may still advertise that link until its freshness expires or it is revalidated. Therefore, cache lifetimes must account for the lifecycle of both data and hypermedia links.

## How does HTTP caching work?

An HTTP cache stores responses for reuse on equivalent requests. Two common types of caches are:

- **Private cache:** dedicated to a single user, typically a browser or an HTTP client on the user's device.
- **Shared cache:** shared across multiple users, typically a reverse proxy, CDN, or caching gateway.

A response can be *fresh* or *stale*. A fresh response can be reused by the cache without contacting the origin server. Once a response becomes stale, the cache generally must revalidate it with the origin before reusing it, unless a directive allows serving stale responses under specific conditions.

```mermaid
flowchart TD
    A[Client sends GET] --> B{Cache has matching response?}
    B -->|No| C[Forward request to origin]
    B -->|Yes| D{Response still fresh?}
    D -->|Yes| E[Return response from cache]
    D -->|No| F[Revalidate with origin]
    F -->|304 Not Modified| G[Update cache metadata and return stored body]
    F -->|200 OK| H[Store new representation and return to client]
    C --> I[Origin generates response]
    I --> J{Response cacheable?}
    J -->|Yes| K[Store per Cache-Control and Vary]
    J -->|No| L[Forward response]
    K --> M[Return response]
    L --> M
```

A cache is not required to store every response. It must obey the method, status, cache directives, validators, and request conditions. For responses with `Vary`, the cache must also distinguish variants by the request headers listed in `Vary`.

## Cache-Control as the cache-control header

`Cache-Control` can appear in either requests or responses. Directives in a request express how the client wants caches to handle that request; directives in a response advertise the server's policy for the response. The two directions are independent—a request carrying `no-cache` does not mean the server must echo that directive in the response.

Example of a response allowing the browser to cache for 60 seconds:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: private, max-age=60
ETag: "order-ORD-1001-v7-hal"

{
  "id": "ORD-1001",
  "status": "OPEN",
  "_links": {
    "self": { "href": "/api/orders/ORD-1001" }
  }
}
```

`private` restricts the response to private caches; `max-age=60` indicates the response is fresh for 60 seconds from the time it was generated or revalidated. `ETag` is the validator caches use to check whether the representation has changed.

Directive case sensitivity does not matter under HTTP. Nevertheless, use lowercase consistently in examples and configurations for readability.

### Cache-Control vs. Spring Cache abstraction

`Cache-Control` governs browsers, proxies, and CDNs when reusing HTTP responses. Spring Cache abstraction (`@Cacheable`, `@CacheEvict`, `CacheManager`) stores computation results on the server side to avoid re-executing methods or queries. The two caching layers are independent and can coexist: the server can fetch data from Spring Cache and then return a response with `Cache-Control` for HTTP caches. When data changes, you must address both server-side cache eviction and the expiration/validators of already-issued responses.

## Important response directives

| Directive | Meaning | Common use cases |
|---|---|---|
| `max-age=N` | Response stays fresh for at most N seconds in caches | Data reusable for a known short window |
| `s-maxage=N` | Separate freshness lifetime for shared caches; overrides `max-age` in shared caches | CDN/proxy requiring a different TTL from browsers |
| `public` | Allows shared caches to store the response in cases where shared caches normally would not store it | Public representations identical across users |
| `private` | Shared caches must not store the response; private caches may still store it | Data dependent on the logged-in user |
| `no-cache` | Response may be stored, but must be revalidated before reuse | Data whose version must be checked on every access |
| `no-store` | Caches must not store the request/response | Sensitive data or content that should not be cached |
| `must-revalidate` | Once stale, must not be reused without successful revalidation | Data that must be accurate once freshness expires |
| `proxy-revalidate` | Shared caches must revalidate stale responses | Strict stale policy for proxies |
| `no-transform` | Intermediaries must not alter the representation | Content where byte/encoding alterations are undesirable |

### max-age and s-maxage

`max-age` defines the number of seconds a response remains fresh. Example:

```http
Cache-Control: max-age=300
```

Caches can reuse the response for 5 minutes without contacting the origin. After 5 minutes, the response becomes stale and requires revalidation or another stale policy.

`s-maxage` applies to shared caches and takes precedence over `max-age` in shared caches. Example:

```http
Cache-Control: public, max-age=30, s-maxage=300
```

A browser's private cache can reuse the response for 30 seconds; a CDN shared cache can reuse it for 300 seconds. When `s-maxage` is used, shared caches must also revalidate the response once it becomes stale.

Do not choose a TTL solely to minimize requests. Consider how frequently the data changes, acceptable latency, and how long a hypermedia link remains valid.

### public and private

`public` permits shared caches to store the response. Use it only when the representation is genuinely safe to share across users. For instance, a public product catalog can be cached centrally:

```http
Cache-Control: public, max-age=120, s-maxage=600
```

`private` allows only private caches to store the response; shared caches must not store it. For example, a user's order detail page:

```http
Cache-Control: private, max-age=30
```

A representation may contain links or affordances based on current permissions. If a cache shares a response between two users, the second user could receive links or information not meant for them. For personalized responses, `private` or `no-store` is usually more appropriate than `public`.

Do not assume that a request with `Authorization` can never be stored by a shared cache. RFC 9111 specifically governs storing responses to authenticated requests and permits it in certain cases if the response carries explicit allowing directives such as `public`, `s-maxage`, or `must-revalidate`. Configure this exception only when the representation is verified safe to share and the cache key distinguishes all necessary variants.

### no-cache and no-store are different

These two directives are frequently confused:

- `no-cache`: caches may store the response, but must check with the origin and receive successful confirmation before reusing it. If the representation has not changed, the server can return `304 Not Modified` without resending the body.
- `no-store`: caches must not store the request or response for reuse.

`max-age=0` makes the response immediately stale upon creation, but does not express the revalidation requirement as explicitly as `no-cache`. When you want caches to keep a copy of the response and always verify with the origin before reuse, use `no-cache` paired with a validator.

Example of a response that must revalidate every time:

```http
Cache-Control: no-cache
ETag: "catalog-v12"
```

Example of a response that must not be stored:

```http
Cache-Control: no-store
```

`no-store` is not a complete security measure. It instructs protocol-compliant caches not to store the response, but does not encrypt data, prevent malware or non-protocol systems from recording data, and does not replace authorization.

### must-revalidate

`must-revalidate` specifies that a cache must not use a stale response for a subsequent request without successful revalidation. If the origin is unreachable, the cache must return an error rather than serving the stale response. This directive is useful when stale data could lead to incorrect behavior, though it does not need to be added to every response.

Example:

```http
Cache-Control: public, max-age=60, must-revalidate
```

Here, the response may be used directly for up to 60 seconds. After that time, the cache must validate with the origin before reusing it.

## Directives in requests

Clients can also send `Cache-Control` to ask caches to behave in a certain way. Request directives are advisory; caches may not support all of them.

| Request directive | Meaning |
|---|---|
| `no-cache` | Prefer not using a stored response without revalidating with the origin |
| `no-store` | Request that caches not store the request and its response |
| `max-age=N` | Prefer a response whose age does not exceed N seconds |
| `max-stale=N` | Accept a stale response up to N seconds past expiration |
| `min-fresh=N` | Prefer a response that remains fresh for at least N more seconds |
| `only-if-cached` | Only want a response from cache; a cache without a matching response may return `504 Gateway Timeout` |

Example of a client requesting revalidation:

```http
GET /api/orders/ORD-1001 HTTP/1.1
Accept: application/hal+json
Cache-Control: no-cache
```

Request directives do not replace response policies. Servers should still send explicit `Cache-Control` headers to define how caches may store and reuse representations.

## Freshness, Age, and Expires

Caches determine freshness lifetime in order of precedence: for shared caches, `s-maxage` takes priority; next is `max-age`; then `Expires` relative to `Date`. If no explicit expiration information is present, caches may apply heuristic freshness in certain cases.

`Age` represents the estimated number of seconds a response has existed since it was generated or revalidated at the origin. Example:

```http
Date: Tue, 24 Nov 2026 10:00:00 GMT
Age: 45
Cache-Control: public, max-age=300
```

The response already has an age of 45 seconds; it has roughly 255 seconds of freshness remaining in this example, provided no other condition prevents reuse.

`Expires` is an older way to specify when a response expires. If a response has both `max-age` and `Expires`, `max-age` takes precedence under RFC 9111. For modern APIs, `Cache-Control: max-age` is generally preferred because it expresses duration directly and is easier to operate.

## Revalidation with ETag and Last-Modified

`Cache-Control` determines when a cache may reuse a response; validators determine whether the representation has changed. Two common validators:

- `ETag`: an opaque identifier for a version of a representation.
- `Last-Modified`: the timestamp when the representation was last modified.

When a cache holds a stale response with an `ETag`, it sends `If-None-Match`:

```http
GET /api/orders/ORD-1001 HTTP/1.1
Accept: application/hal+json
If-None-Match: "order-ORD-1001-v7-hal"
```

If the representation still matches that validator, the server returns:

```http
HTTP/1.1 304 Not Modified
ETag: "order-ORD-1001-v7-hal"
Cache-Control: private, max-age=30
```

A `304` response contains no representation body. The cache retains the stored body, updates appropriate metadata, and can treat the response as fresh under the new policy. If the content has changed, the server returns `200 OK` with the new body and validator.

With `Last-Modified`, the client sends `If-Modified-Since`. If the resource has not changed after that timestamp, the server can return `304 Not Modified`. When both `If-None-Match` and `If-Modified-Since` are present, `If-None-Match` takes precedence because it is the more accurate validator.

### Strong and weak ETags

A strong ETag has the form:

```http
ETag: "order-ORD-1001-v7"
```

A weak ETag has the `W/` prefix:

```http
ETag: W/"order-ORD-1001-v7"
```

A strong validator is appropriate when verifying identical representation data. A weak validator allows the server to treat two representations as semantically equivalent even if the byte payload differs. `If-None-Match` uses weak comparison for cache revalidation; other conditions such as `If-Match` require strong comparison.

If the same resource is serialized as HAL JSON and plain JSON, or links are generated per host/locale, do not reuse the same strong ETag if the actual representation data differs. Validators must accurately reflect the selected representation.

## Cache-Control for Spring HATEOAS representations

A HAL representation can change when:

- Business fields change.
- New relations are added or old relations are removed.
- `href` changes due to mapping, API base path, or gateway.
- Affordances change due to business state or access permissions.
- Embedded resources change.
- Pagination metadata or URI templates change.
- Media type, locale, or API version changes.

Therefore, ETag and cache lifetime should be based on the entire representation the client receives. If the ETag relies solely on `order.version` while the `cancel` link is added/removed by an independent policy, the ETag could stay unchanged even though the hypermedia body changed. You can combine the aggregate version with the policy, profile, or representation variant version, or compute a hash from the serialized representation.

Example response for a public, rarely changing catalog:

```http
Cache-Control: public, max-age=120, s-maxage=600
ETag: "orders-collection-v18-hal"
Vary: Accept
```

Example response for a personalized order detail:

```http
Cache-Control: private, no-cache
ETag: W/"order-ORD-1001-v7-user-view"
Vary: Accept, Accept-Language
```

Example response containing sensitive data that should not be stored:

```http
Cache-Control: no-store
```

`private` only prevents shared caches from storing the response; the user's browser may still store it. If you do not want any cache to store the response content, choose `no-store`.

## Vary and multiple hypermedia representations

`Vary` tells caches which request headers alter the representation. If an API returns HAL or HAL-FORMS based on `Accept`, the response needs to distinguish those variants:

```http
Vary: Accept
```

If the response also depends on locale:

```http
Vary: Accept, Accept-Language
```

A cache may only use a stored response without revalidating when the request headers listed in `Vary` match the original request. If the response depends on a custom header such as `API-Version`, that header must also be accounted for in `Vary`.

Example:

```http
GET /api/orders/ORD-1001 HTTP/1.1
Accept: application/hal+json
Accept-Language: vi
```

and:

```http
GET /api/orders/ORD-1001 HTTP/1.1
Accept: application/prs.hal-forms+json
Accept-Language: en
```

The two requests can receive different representations: different media types, different localized labels or content, and affordances serialized differently. If caches do not distinguish the corresponding headers, clients may receive the wrong representation.

Do not add every request header to `Vary` mechanically. Every added header increases cache variants and lowers hit ratios. Include only the headers that genuinely alter the representation or cache policy.

## Configuring Cache-Control with Spring Framework

Spring provides `org.springframework.http.CacheControl` to build response directives. It can be used directly with `ResponseEntity`:

```java
import java.time.Duration;
import java.util.UUID;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/api/orders/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public ResponseEntity<EntityModel<OrderResponse>> one(@PathVariable UUID id) {
        Order order = service.findRequired(id);

        return ResponseEntity.ok()
                .cacheControl(CacheControl.maxAge(Duration.ofSeconds(30)).cachePrivate())
                .body(assembler.toModel(order));
    }
}
```

`CacheControl.maxAge(...)` sets `max-age`; `cachePrivate()` adds `private`. Other commonly used methods:

```java
CacheControl publicCache = CacheControl.maxAge(Duration.ofMinutes(5))
        .cachePublic()
        .noTransform();

CacheControl privateCache = CacheControl.maxAge(Duration.ofSeconds(30))
        .cachePrivate();

CacheControl revalidateEveryTime = CacheControl.noCache();

CacheControl doNotStore = CacheControl.noStore();

CacheControl strictAfterExpiry = CacheControl.maxAge(Duration.ofSeconds(60))
        .mustRevalidate();
```

Spring's `CacheControl` is a builder for common directives. If you need extension directives such as `stale-while-revalidate` or `stale-if-error`, check whether the Spring Framework version in use supports the corresponding builder method; you can explicitly set the header via `ResponseEntity.header(...)` when needed.

### Setting Cache-Control on ResponseEntity

Example of a public collection resource:

```java
import java.time.Duration;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping(value = "/api/products", produces = MediaTypes.HAL_JSON_VALUE)
public ResponseEntity<CollectionModel<EntityModel<ProductResponse>>> all() {
    CollectionModel<EntityModel<ProductResponse>> model = assembler.toCollectionModel(
            service.findPublicProducts());

    return ResponseEntity.ok()
            .cacheControl(CacheControl.maxAge(Duration.ofMinutes(2)).cachePublic())
            .header(HttpHeaders.VARY, HttpHeaders.ACCEPT)
            .body(model);
}
```

Example of an endpoint containing personal data:

```java
@GetMapping(value = "/api/me/orders", produces = MediaTypes.HAL_JSON_VALUE)
public ResponseEntity<CollectionModel<EntityModel<OrderResponse>>> myOrders() {
    var model = assembler.toCollectionModel(service.findOrdersForCurrentUser());

    return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(model);
}
```

Choose `no-store` if the response contains data the application does not want browsers or proxies to store. If the browser is permitted to keep a private copy while shared caches must not store it, `private` is another option.

### Combining ETag with Cache-Control

A controller can send both an ETag and a cache policy with the response:

```java
@GetMapping(value = "/api/orders/{id}", produces = MediaTypes.HAL_JSON_VALUE)
public ResponseEntity<EntityModel<OrderResponse>> one(@PathVariable UUID id) {
    Order order = service.findRequired(id);
    EntityModel<OrderResponse> representation = assembler.toModel(order);

    String etag = "\"order-" + order.getId()
            + "-v" + order.getVersion() + "-hal\"";

    return ResponseEntity.ok()
            .eTag(etag)
            .cacheControl(CacheControl.maxAge(Duration.ofSeconds(30)).cachePrivate())
            .header(HttpHeaders.VARY, HttpHeaders.ACCEPT)
            .body(representation);
}
```

In the example, the ETag changes when the order version changes. If the representation also depends on locale, permissions, policies, or embedded data, include the factors that can change the body in the validator or compute the ETag from the final representation. A strong ETag value must be enclosed in double quotes; do not add `W/` unless intentionally using a weak validator.

Spring MVC can automatically handle conditional GETs when the controller attaches `eTag(...)` or `lastModified(...)` to `ResponseEntity`. If the validator matches `If-None-Match` or `If-Modified-Since`, the framework can return `304 Not Modified` without sending a new body.

## ShallowEtagHeaderFilter

Spring provides `ShallowEtagHeaderFilter` to compute an ETag from rendered response content. This filter reduces network traffic when the response has not changed, but still has to render the response to compute the hash; therefore, it saves bandwidth rather than CPU or query/serialization work.

Example of registering the filter in Spring Boot:

```java
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.filter.ShallowEtagHeaderFilter;

@Configuration
public class EtagConfiguration {

    @Bean
    FilterRegistrationBean<ShallowEtagHeaderFilter> shallowEtagFilter() {
        FilterRegistrationBean<ShallowEtagHeaderFilter> registration =
                new FilterRegistrationBean<>();
        registration.setFilter(new ShallowEtagHeaderFilter());
        registration.addUrlPatterns("/api/public/*");
        return registration;
    }
}
```

Apply the filter only to appropriate responses. For large responses, the filter may need to buffer the body. If the controller can already compute an ETag efficiently from data versions or checksums, proactive ETags usually save more CPU.

## stale-while-revalidate and stale-if-error

RFC 5861 defines two Cache-Control extensions that allow caches to serve stale responses within limits:

- `stale-while-revalidate=N`: caches may return a stale response for up to N seconds while revalidating in the background.
- `stale-if-error=N`: caches may return a stale response for up to N seconds if the origin encounters an error such as `500`, `502`, `503`, or `504`.

Example:

```http
Cache-Control: public, max-age=300, stale-while-revalidate=30, stale-if-error=600
```

The response stays fresh for 5 minutes; afterward, caches can serve stale content for up to 30 seconds while revalidating in the background, or serve stale for up to 10 minutes on qualifying errors. These are extension directives; support depends on the cache/CDN in operation. Do not assume every browser or proxy enforces them.

For hypermedia, a stale response might contain links to operations that are no longer available. Use stale extensions only when business rules tolerate that update delay. A product catalog page may tolerate a few minutes of stale data; payment status or approval permissions usually require stricter policies.

## Caching and state-dependent hypermedia links

Suppose an `OPEN` order has a `cancel` link, which is removed from the representation after payment succeeds. If the `OPEN` response is cached for too long, the client continues seeing the `cancel` link even though the operation is no longer valid.

There are three layers of protection:

1. **Choose an appropriate freshness lifetime:** the cache duration must be shorter than the staleness delay tolerated by business rules for links/capabilities.
2. **Use validators reflecting hypermedia:** the ETag changes when links, embedded resources, or affordances change, not just when primary fields change.
3. **Revalidate on the server:** action endpoints always verify current permissions and state. The presence of a link does not replace validation when a request arrives.

Example of a response advertising capabilities by state:

```json
{
  "id": "ORD-1001",
  "status": "OPEN",
  "_links": {
    "self": { "href": "/api/orders/ORD-1001" },
    "cancel": { "href": "/api/orders/ORD-1001/cancellation" }
  }
}
```

After the order transitions to `PAID`, the new representation no longer contains `cancel`. If a cache still holds the old copy, it may only serve it within `max-age` limits or must revalidate against the validator.

### Invalidation after write operations

According to RFC 9111, a cache that receives a non-error response (`2xx` or `3xx`) for an unsafe request method such as `POST`, `PUT`, `PATCH`, or `DELETE` must invalidate the request's target URI. The cache may also invalidate URIs in `Location` or `Content-Location`, but cannot automatically infer every other URI affected by a business change. Invalidation affects only the caches that the request passes through; it does not guarantee every cache across the system is cleared.

For example, `POST /api/orders` creates a new order. Caches on the request path must invalidate `/api/orders`, yet they do not necessarily know to refresh:

- `/api/orders/search?status=OPEN`;
- `/api/customers/C-42/orders`;
- `/api/dashboard/summary`;
- collection or search resources containing embedded links to the new order.

Related responses may continue to be served from cache until freshness expires or they are revalidated. For CDNs/shared caches, design appropriate short TTLs, use validators, or configure purge/tag-based invalidation supported by your infrastructure. Do not assume updating one resource automatically clears every representation that references it.

## Cache keys, authentication, and personalized data

Caches normally use method and target URI as the minimal components of a cache key. `Vary` adds request headers to distinguish representations. For authenticated APIs, you must also consider rules for responses to requests carrying `Authorization` and how the caching system partitions data.

Practical rules:

- Never advertise `public` on responses whose fields, embedded resources, or links depend on the current user.
- Use `private` if the browser is permitted to store a private copy while shared caches must not store it.
- Use `no-store` when the response must not be stored in caches.
- If the response varies by `Accept`, `Accept-Language`, or a version header, declare the corresponding `Vary`.
- Do not use `Vary: Cookie` as a substitute for authorization; it can explode cache key cardinality and still does not replace access control.
- Do not let shared caches ignore query parameters or headers affecting tenant, locale, or API version.

`Cache-Control` does not grant access rights. Every endpoint must still verify authentication and authorization. Never rely on omitting a link to protect data or operations.

## Testing Cache-Control and ETag with MockMvc

The first test verifies that the response advertises the right cache policy:

```java
import static org.hamcrest.Matchers.containsString;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderCacheHeadersTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void publishesPrivateCachePolicyAndValidator() throws Exception {
        mockMvc.perform(get("/api/orders/ORD-1001")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(header().string("Cache-Control", containsString("private")))
            .andExpect(header().string("Cache-Control", containsString("max-age=30")))
            .andExpect(header().exists("ETag"))
            .andExpect(header().string("Vary", containsString("Accept")));
    }
}
```

In the test class, import `containsString` from `org.hamcrest.Matchers`. The `ORD-1001` record must exist in fixtures or the test database.

To test conditional GET, send back the ETag received from the first response:

Add `MvcResult` and the static import `content` at the top of the test file; then add the method below to `OrderCacheHeadersTest`:

```java
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
```

```java
@Test
void returnsNotModifiedWhenEtagMatches() throws Exception {
    MvcResult first = mockMvc.perform(get("/api/orders/ORD-1001")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andReturn();

    String etag = first.getResponse().getHeader("ETag");

    mockMvc.perform(get("/api/orders/ORD-1001")
            .accept(MediaTypes.HAL_JSON)
            .header("If-None-Match", etag))
        .andExpect(status().isNotModified())
        .andExpect(content().string(""));
}
```

This second test is added to the same `OrderCacheHeadersTest` class. If the resource changes between the two requests, the ETag must differ and the server returns the new representation with `200 OK`.

The next two assertions are additional tests in the same `OrderCacheHeadersTest` class, reusing the imports and `mockMvc` declared above.

Checking an endpoint that forbids cache storage:

```java
@Test
void doesNotStorePersonalizedOrders() throws Exception {
    mockMvc.perform(get("/api/me/orders")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(header().string("Cache-Control", containsString("no-store")));
}
```

Checking media type variants with `Vary`:

```java
@Test
void variesCacheByAcceptedMediaType() throws Exception {
    mockMvc.perform(get("/api/orders/ORD-1001")
            .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(header().string("Vary", containsString("Accept")));
}
```

If the server supports HAL-FORMS at the same URI, add a test with `Accept: application/prs.hal-forms+json` and verify the matching `Content-Type` and body. Do not check `Vary` alone; ensure the controller actually returns the proper representation for each media type.

## Common pitfalls

| Pitfall | Consequence | How to fix |
|---|---|---|
| Confusing `no-cache` with `no-store` | Disables caching when only revalidation is needed, or stores responses unintentionally | Choose based on storage and reuse requirements |
| Using `public` for personalized responses | Shared caches may serve another user's links or data | Use `private` or `no-store` |
| Setting `max-age` too long | Caches retain stale relations or affordances | Choose a TTL matching business tolerance for staleness |
| Generating ETag only from entity version | Links or embedded data change while the ETag stays unchanged | Validator must reflect the entire representation |
| Same ETag for distinct HAL and HAL-FORMS | Caches may mistakenly revalidate the wrong variant | Distinct ETag per representation or semantically accurate validator |
| Missing `Vary: Accept` with content negotiation | Caches may return HAL to clients requesting HAL-FORMS | Add `Vary` for headers that affect the representation |
| Assuming `private` means no caching | Browsers may still store the response | Use `no-store` if storage must be forbidden |
| Assuming `no-store` guarantees absolute confidentiality | Data can still be saved outside HTTP-compliant caches | Combine TLS, authorization, logging, and proper data handling |
| Using `stale-while-revalidate` without checking support | Caches may ignore the extension | Verify actual CDN/proxy behavior and acceptable staleness |
| Using `ShallowEtagHeaderFilter` alone to optimize CPU | The filter still renders and hashes the body | Derive validators from versions/checksums when possible |
| Assuming hidden links secure the endpoint | Clients can call known URIs or stale cached links | Enforce permissions and state checks at the endpoint |

## Workflow for designing Cache-Control on hypermedia APIs

1. Determine whether the response is public, personalized, or contains sensitive data.
2. Choose cache scope: shared, private, or no storage.
3. Choose freshness lifetime based on how quickly data and links change.
4. Use `max-age` for caches in general and `s-maxage` if shared caches require a separate TTL.
5. Choose `no-cache` if caches may store responses but must revalidate; choose `no-store` if storage is not allowed.
6. Generate `ETag` or `Last-Modified` to support conditional requests.
7. Ensure validators change when fields, relations, hrefs, affordances, or embedded resources change.
8. Declare `Vary` for every request header that alters the representation.
9. Enable stale extensions only if business rules tolerate stale responses and cache infrastructure supports them.
10. Test `Cache-Control`, `ETag`, `304`, `Vary`, and critical links with MockMvc.

## Conclusion

`Cache-Control` governs how browsers, proxies, and CDNs store and reuse HTTP responses. `max-age` and `s-maxage` define freshness; `public` and `private` distinguish cache scope; `no-cache` requires revalidation whereas `no-store` forbids storage; `must-revalidate` prevents reusing stale responses without validation. Spring Framework provides `CacheControl`, `ResponseEntity.eTag(...)`, `lastModified(...)`, and `ShallowEtagHeaderFilter` to implement cache policies. In Spring HATEOAS, link relations, hrefs, affordances, embedded resources, and pagination metadata must all be factored into the representation lifecycle. When cache scope, validators, `Vary`, and TTL accurately reflect hypermedia data, the API reduces bandwidth and latency while preserving reliable navigation.

## References

- [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Cache-Control, freshness, shared/private caches, Vary, validation, and response reuse.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): ETag, Last-Modified, If-None-Match, If-Modified-Since, and 304 Not Modified.
- [RFC 5861 – HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html): `stale-while-revalidate` and `stale-if-error`.
- [Spring Framework – HTTP Caching](https://docs.spring.io/spring/reference/web/webmvc/mvc-caching.html): `CacheControl`, ResponseEntity validators, conditional requests, and ShallowEtagHeaderFilter.
- [Spring Framework – CacheControl API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/CacheControl.html): common cache builders and directives.
