# Caching representations

## Objectives

A HATEOAS representation contains data, links, and possibly embedded resources or affordances. When a client reloads the same resource multiple times, HTTP caching avoids transmitting the entire response if the representation has not changed. With Spring MVC and Spring HATEOAS, a controller can publish `Cache-Control`, `ETag`, or `Last-Modified` so browsers and proxies store the response, then send conditional requests when checking for new data.

Caching representations requires extra attention to hypermedia. Two responses with the same order data but different links can still be two different representations. Links can depend on permissions, business state, media type, or API version. Therefore, validators and cache policies must reflect the full content that the client actually receives.

After this lesson, you will be able to:

- Distinguish HTTP response caching from server-side method caching.
- Choose an appropriate `Cache-Control` for public and personalized representations.
- Use `ETag` or `Last-Modified` for conditional GETs.
- Understand `304 Not Modified` responses and the role of `If-None-Match`.
- Create validators that cover both data and hypermedia links.
- Use `ShallowEtagHeaderFilter` and understand its cost.
- Test cache headers, `ETag`, and conditional requests with `MockMvc`.

## How does HTTP caching work?

An HTTP cache stores responses so they can be reused when a client sends a request to the same resource. The `Cache-Control` response header instructs caches on what may be stored, how long it may be reused, and when it must be revalidated with the server.

A typical flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Spring MVC API
    C->>S: GET /api/orders/42
    S-->>C: 200 + HAL JSON + ETag + Cache-Control
    Note over C: Store representation and ETag
    C->>S: GET /api/orders/42 + If-None-Match
    S->>S: Compare current validator
    alt Representation unchanged
        S-->>C: 304 Not Modified
        Note over C: Use stored body
    else Representation changed
        S-->>C: 200 + new HAL JSON + new ETag
        Note over C: Replace stored representation
    end
~~~

A `304` response does not resend the body. The client uses the stored representation and updates its cache metadata from the new response. If the representation has changed, the server returns `200` along with the new body and validator.

HTTP caching generally provides two benefits:

- **Freshness:** the client can use a response that is still within its `max-age` lifetime without calling the server.
- **Revalidation:** when a response becomes stale, the client sends a validator for the server to confirm whether the response still matches the stored version.

A request with no response body does not mean the server did no work. With an `ETag` computed from domain data, the server may only need to read a version or timestamp. With an `ETag` computed from the full response, the server may have to build the representation before comparing.

## Cache-Control and storage scope

Spring provides the `CacheControl` class to build the `Cache-Control` header:

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.http.CacheControl;

CacheControl publicCache = CacheControl
        .maxAge(5, TimeUnit.MINUTES)
        .cachePublic();

CacheControl privateCache = CacheControl
        .maxAge(1, TimeUnit.MINUTES)
        .cachePrivate()
        .mustRevalidate();

CacheControl noStore = CacheControl.noStore();
CacheControl revalidateEveryTime = CacheControl.noCache();
~~~

Commonly used directives:

| Directive | Meaning |
|---|---|
| max-age=60 | The response remains fresh for 60 seconds; caches may reuse it without revalidating. |
| public | Allows shared caches to store the response if other HTTP conditions permit. |
| private | Only the client's private cache may store the response; shared caches must not store it. |
| no-store | Do not store the response in any cache. Use for sensitive data or personalized responses that should avoid storage. |
| no-cache | The response may be stored, but must be revalidated before reuse. Does not mean forbid storing. |
| must-revalidate | Once the response becomes stale, the cache must revalidate it before using it. |

`private` does not replace authorization and does not prevent the current user's browser from storing the response. If the response contains sensitive data that should not persist on the device after the request, use `no-store`.

While `max-age` is still valid, the browser can use the stored response without asking the server. If permission revocations or principal-specific link changes must take effect immediately, do not use a long freshness lifetime; choose a short TTL, `no-cache` to force revalidation, or `no-store` depending on sensitivity.

Do not set `public` on representations that depend on a user, tenant, or access permissions. A shared cache could mistakenly serve one user's representation to another if the cache key and storage policy do not properly reflect response variants.

## Caching HATEOAS representations

A HAL representation may contain:

~~~json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/api/orders/order-42"
    },
    "cancel": {
      "href": "/api/orders/order-42/cancel"
    }
  }
}
~~~

When the order status changes from `PENDING` to `PAID`, the `status` data changes and the `cancel` link may disappear. The representation has changed even though the `self` URI remains the same.

Factors that can cause a representation to change:

- Resource properties and embedded resources.
- Links added or removed based on business state.
- Links or affordances added or removed based on the principal's permissions.
- Relations and URIs changing when the API is versioned or routes are redeployed.
- Different media types or profiles based on the `Accept` header.
- Different languages or locales based on the `Accept-Language` header.
- Tenants or feature flags changing the capabilities advertised by the API.

Therefore, do not assume a representation's `ETag` equals the version of a single entity. The validator must change whenever any part of the cached representation changes.

If every user receives the same representation and the entity version is incremented whenever data or links change, the entity version can be used as the `ETag`. If links are personalized by permissions, you need a validator that reflects permission variants as well, or avoid caching that response in shared caches. For sensitive data, the simplest and safest choice is usually `Cache-Control: no-store`.

## Using ETag in a controller

An `ETag` is a validator identifying a specific version of a representation. The client sends the received value in the `If-None-Match` header on a subsequent request.

Example of a controller returning an `EntityModel` and using the order's version to generate an `ETag`:

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.springframework.hateoas.EntityModel;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/api/orders/{id}")
    ResponseEntity<EntityModel<OrderResponse>> findById(
            @PathVariable UUID id) {

        Order order = orderService.findById(id);
        EntityModel<OrderResponse> model = assembler.toModel(order);
        String etag = "order-" + order.id() + "-v" + order.version();

        return ResponseEntity.ok()
                .cacheControl(CacheControl.maxAge(1, TimeUnit.MINUTES)
                        .cachePrivate()
                        .mustRevalidate())
                .eTag(etag)
                .body(model);
    }
}
~~~

Spring MVC can compare the `ETag` against `If-None-Match` and return `304 Not Modified` when the representation has not changed. When there are changes, the response returns `200` along with the new body and `ETag`. `ResponseEntity.eTag(...)` handles quotation-mark formatting for the entity tag.

This example is only accurate when the order's version changes whenever any data or link in the representation changes and everyone receives the same representation. If the assembler adds a `cancel` link based on permissions or adds links based on a feature flag, the order version alone is not enough to represent the entire response.

In that case, compute the validator from a complete representation snapshot or combine the input versions that affect the response. Do not use a stale `ETag` if permissions or links can change without changing the validator.

## ETag and Last-Modified

Both `ETag` and `Last-Modified` support conditional requests:

| Validator | Request header | Advantages | Limitations |
|---|---|---|---|
| ETag | If-None-Match | Can be based on a version or content hash; distinguishes minor changes better. | Validator must be computed consistently with the representation. |
| Last-Modified | If-Modified-Since | Easy to use when the resource has a reliable update timestamp. | Time resolution is typically one second; multiple changes within the same second can be hard to distinguish. |

Both validators can be used together. When a request includes both `If-None-Match` and `If-Modified-Since`, HTTP rules give precedence to `ETag`. If only `Last-Modified` is used, ensure the timestamp reflects every change to the representation, including links and embedded data.

Spring MVC lets you set `Last-Modified` on `ResponseEntity`:

~~~java
return ResponseEntity.ok()
        .lastModified(order.lastModifiedAt())
        .cacheControl(CacheControl.maxAge(30, TimeUnit.SECONDS))
        .body(model);
~~~

The `lastModified` value should be the time the representation was updated, not necessarily when a specific database table was written. If links change due to permissions or configuration outside the entity, the timestamp needs to account for those changes, or the response must use a more appropriate cache policy.

## Explicit conditional request handling

If you want to check the validator yourself before building the representation, the controller can use `WebRequest.checkNotModified(...)`:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.UUID;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.context.request.WebRequest;

@GetMapping("/api/orders/{id}")
ResponseEntity<EntityModel<OrderResponse>> findById(
        @PathVariable UUID id,
        WebRequest request) {

    OrderSnapshot snapshot = orderService.loadSnapshot(id);
    String etag = "\"order-" + id + "-v" + snapshot.version() + "\"";
    CacheControl cacheControl = CacheControl
            .maxAge(1, TimeUnit.MINUTES)
            .cachePrivate()
            .mustRevalidate();

    if (request.checkNotModified(etag)) {
        return null;
    }

    EntityModel<OrderResponse> model = assembler.toModel(snapshot);
    return ResponseEntity.ok()
            .eTag(etag)
            .cacheControl(cacheControl)
            .body(model);
}
~~~

The example assumes `snapshot.version()` already reflects every factor affecting the representation. `checkNotModified` compares the validator against the conditional request header and marks the response as `304` when appropriate. When `304` is returned, the response has no body; the client uses the stored representation.

When the method returns `null` in this branch, `WebRequest` has already marked the response as `304`; Spring MVC does not need to write an additional body. A similar approach can be used for controllers returning views or response bodies depending on how the endpoint handles its return value.

Checking the validator before building links can save the cost of creating the model, but it is only safe when you can be certain the representation has not changed based on the read snapshot/version. If a link depends on permissions or state not yet accounted for in the validator, you must not return `304` based solely on the main data's version.

For state-changing requests, `If-Match` and `checkNotModified` can be used for preconditions. If the `ETag` no longer matches, the server can return `412 Precondition Failed` to prevent overwriting newer data. This is a concurrency protection mechanism, distinct from the `304` of a conditional GET.

## ShallowEtagHeaderFilter

Spring MVC provides `ShallowEtagHeaderFilter` to generate an `ETag` from the serialized response content. The filter buffers the response body, computes a hash, and compares it against `If-None-Match` on subsequent requests.

The filter is useful when:

- You want to add `ETag` support to many endpoints without manually computing per-entity versions.
- The validator needs to reflect the HAL content after Jackson has serialized links and embedded resources.
- The response has a complex structure where building a composite version in the controller is difficult.

However, this is a shallow `ETag`: the server still has to run the controller, fetch data, build the representation, and serialize the entire body before comparing hashes. The filter saves bandwidth when returning `304`, but it does not save the CPU cost of processing and serializing the response. It also does not replace `Cache-Control`, does not fully handle preconditions for write requests, and requires attention to memory because the response body is buffered to compute the hash.

If the application can retrieve a version from the database or a snapshot more cheaply, controller-level `ETag` is usually more efficient. Do not enable the filter globally just because you want `ETag` support; choose an appropriate URL scope and response type.

## HTTP caching vs. @Cacheable

Spring Cache and HTTP caching address two different layers:

| Mechanism | What is cached? | Who uses it? | Impact on HTTP response |
|---|---|---|---|
| @Cacheable | Method results or application data. | Server. | Does not automatically generate `Cache-Control`, `ETag`, or `304`. |
| HTTP Cache-Control | Response representation. | Browser, proxy, CDN, or HTTP client cache. | Determines whether the response can be stored and reused. |
| ETag/Last-Modified | Representation validator. | Client sends conditional request; server validates. | Can return `304` instead of the body. |

Example of server-side caching a snapshot by tenant and order ID:

~~~java
import java.util.UUID;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class OrderQueryService {

    @Cacheable(
            cacheNames = "order-snapshots",
            key = "#tenantId + ':' + #orderId")
    OrderSnapshot loadSnapshot(UUID tenantId, UUID orderId) {
        return repository.findSnapshotByTenantIdAndOrderId(
                        tenantId,
                        orderId)
                .orElseThrow(OrderNotFoundException::new);
    }
}
~~~

The key must include the tenant when the same order ID can exist across different tenants. If the method result also depends on user, locale, or permission scope, the cache key must reflect those variants, or shared data should be cached at a lower layer.

For personalized HATEOAS representations, it is usually better to cache authorized data/snapshots on the server and then assemble links according to the request principal. Avoid caching an entire `EntityModel` containing an admin's `cancel` link and returning it to a read-only user.

When data changes, use `@CacheEvict` or an equivalent invalidation mechanism to remove stale snapshots. HTTP caches still require their own `ETag`/`Cache-Control`; evicting a server-side cache does not automatically clear bodies already stored in browsers or proxies.

## Vary and content negotiation

If the same URI can return HAL JSON or another media type depending on the `Accept` header, caches must distinguish those variants. The response should include `Vary: Accept` so caches know the representation depends on this header.

Similarly, if the response varies by `Accept-Language` or `Origin`, the corresponding headers need to be declared in `Vary` when appropriate for the application's content negotiation and CORS setup.

For representations personalized by principal, tenant, or permissions, `Vary` alone is not a safe solution for shared caches. Use `private` or `no-store` depending on sensitivity and cache configuration. Do not use `public` for responses that vary by `Authorization` or session.

The server must still authenticate and authorize the request before returning `304`. If permissions have been revoked, a matching validator must not be used to confirm a stale response for a caller who no longer has access. For sensitive data or immediate permission revocation, `no-store` is a safer choice; `private` does not partition caches by application principal.

Example of a `ResponseEntity` declaring a media type variant:

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

return ResponseEntity.ok()
        .varyBy(HttpHeaders.ACCEPT)
        .cacheControl(CacheControl.maxAge(30, TimeUnit.SECONDS)
                .cachePrivate())
        .body(model);
~~~

Do not add `Vary` mechanically for every header. Include only the request headers that actually change the representation. If CORS is enabled and the framework or gateway already adds `Vary: Origin`, preserve existing `Vary` values instead of overwriting them.

## Links can become stale even when data has not changed

Suppose order data does not change for 10 minutes, but during that time the API deploys a new route or a user's permissions are revoked. The representation may already be stale even though the order's version remains the same:

- A `cancel` link may need to disappear when permissions are revoked.
- A link to a collection may change when the API switches versions.
- Affordances may change when business state changes.
- A profile or relation may change when the API contract is updated.

Therefore, a long TTL is not suitable for every HATEOAS representation. For public, rarely changing links, a longer `max-age` may work. For links that depend on permissions or state, use a short TTL, `no-cache` to revalidate, or `no-store` if the response is sensitive.

Cache invalidation must also account for indirect changes affecting links. If an order has a link to a customer, deleting the customer or changing customer access permissions can require the order representation to be regenerated.

## Testing HTTP caching with MockMvc

The first test verifies that the HAL response has `Cache-Control` and `ETag`:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;
import org.springframework.http.HttpHeaders;

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(header().exists(HttpHeaders.ETAG))
        .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("private")));
~~~

Testing conditional GET with the received `ETag`:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.http.HttpHeaders;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MvcResult;

MvcResult firstResponse = mockMvc.perform(
                get("/api/orders/{id}", orderId)
                        .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andReturn();

String etag = firstResponse.getResponse()
        .getHeader(HttpHeaders.ETAG);

mockMvc.perform(get("/api/orders/{id}", orderId)
                .header(HttpHeaders.IF_NONE_MATCH, etag)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isNotModified())
        .andExpect(content().string(""));
~~~

The example assumes the endpoint produces a stable `ETag` and the data does not change between the two requests. In a complete test, verify that the service or repository is not called again if the controller can check the version before building the representation. With an `ETag` from `ShallowEtagHeaderFilter`, the controller may still run and serialize the body on the second request before the filter returns `304`.

You should also test when data changes:

1. Send a `GET` and capture the first `ETag`.
2. Update the order or a factor affecting links.
3. Send a `GET` with the old `If-None-Match`.
4. Verify the server returns `200`, the new body, and a different `ETag`.

Additional tests to include:

- Personalized responses have `private` or `no-store` per policy.
- Representations are not reused by shared caches across two principals.
- `Vary` includes `Accept` when content negotiation changes the body.
- `ETag` changes when links/affordances change, not only when domain fields change.
- `304` responses have no body and still preserve required cache headers.
- `no-cache` allows storage but requires revalidation; `no-store` forbids storage.

## Common pitfalls

- **Equating @Cacheable with HTTP caching:** `@Cacheable` only caches method results on the server; it does not automatically produce `Cache-Control` or `304`.
- **Computing ETag only from entity version:** links or embedded resources can change independently; the validator must cover the representation.
- **Using public for personalized responses:** shared caches can leak links or data tied to another user's permissions.
- **Interpreting no-cache as do not store:** `no-cache` requires revalidation; `no-store` is what forbids storing the response.
- **Using a long TTL for permission-dependent links:** permissions and state can change before the cache expires.
- **Treating 304 as a completely empty response:** the client needs the stored body; the server still has to validate the validator and return appropriate metadata.
- **Using ShallowEtagHeaderFilter to reduce CPU:** the filter still builds the full response before computing the hash.
- **Forgetting Vary when Accept changes the media type:** caches may mistakenly reuse a representation of a different media type.
- **Assuming Vary replaces authorization:** private responses require `private`/`no-store`, and endpoints must still enforce permissions.
- **Not invalidating server-side cache after updates:** `@Cacheable` may continue returning stale snapshots even when HTTP caches revalidate.
- **Ignoring links that change due to deployments or feature flags:** `ETag` and TTL must reflect factors that alter the representation.

## Workflow for caching HATEOAS representations

1. Determine whether the representation is public, shared, or personalized by principal/tenant.
2. Choose `Cache-Control`: `public`/`private` for cacheable responses or `no-store` for sensitive data.
3. Choose a TTL suited to how frequently data, links, and affordances change.
4. Generate an `ETag` or `Last-Modified` reflecting every factor that affects the representation.
5. Use conditional GET so clients revalidate with `If-None-Match` or `If-Modified-Since`.
6. Use `Vary` when `Accept` or other request headers change the representation.
7. Separate server-side data caching from HTTP response caching and ensure cache keys include the necessary tenant/security scope.
8. Test `200`, `304`, new `ETag` after updates, cache headers, and variants by permission/media type.

Caching HATEOAS representations works effectively when the server can accurately determine which responses are still valid to reuse. Treat links, embedded resources, and affordances as part of the cached representation. When validators and cache policies fully reflect those elements, clients save bandwidth while still receiving accurate current navigation capabilities.

## References

- Spring Framework Reference Documentation, HTTP Caching: https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-caching.html
- Spring Framework Reference Documentation, Shallow ETag Filter: https://docs.spring.io/spring-framework/reference/6.2/web/webmvc/filters.html#filters-shallow-etag
- Spring Framework API, CacheControl: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/CacheControl.html
- Spring Framework API, ResponseEntity: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html
- Spring Framework API, WebRequest: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/context/request/WebRequest.html
