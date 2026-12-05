# Cacheable Responses

## Objectives

A REST response is cacheable when the server allows clients or proxies to store a representation for a period of time, or to store it and ask the server whether that representation is still fresh. With Spring HATEOAS, representations also contain `_links` and possibly embedded resources inside `_embedded`. Therefore, caching must preserve the correctness of both the data and the links describing the next steps the client can take.

After this lesson, you will be able to:

- Distinguish HTTP caching from server-side result caching such as Spring Cache.
- Choose an appropriate `Cache-Control` policy for public resources, private resources, and sensitive data.
- Use `ETag`, `Last-Modified`, and conditional requests to reduce data transfer overhead.
- Apply cache policies to `EntityModel`, `CollectionModel`, or HAL representation responses.
- Test both `200 OK` and `304 Not Modified` responses using Spring MVC Test.

## Cacheable responses in HTTP

An HTTP cache stores response representations for reuse in subsequent requests. For a `GET` request, caches typically key the stored entry by method and URI; headers listed in `Vary` add request factors used to distinguish representation variants. Response headers decide whether a response may be stored, how long it remains fresh, and when it must be revalidated.

For example, a HAL response can contain order data together with navigation links:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": { "href": "/api/orders/42" },
    "collection": { "href": "/api/orders" },
    "cancel": { "href": "/api/orders/42/cancel" }
  }
}
```

The cache stores this representation as a single unit. If the order status changes, the `cancel` link becomes invalid, or the link structure changes after a deployment, a stale cache can cause clients to see outdated data or actions.

### Common Cache-Control directives

| Directive | Meaning | Use case |
|---|---|---|
| `public` | Allows shared caches to store the response if other HTTP conditions allow. | Public resources identical for every user. |
| `private` | Only the client's private cache may store it; shared caches must not store the response. | Data tied to a user session or account. |
| `max-age=120` | The representation is considered fresh for 120 seconds. | Data that changes infrequently and tolerates short update delays. |
| `s-maxage=300` | Freshness lifetime specifically for shared caches. | Public APIs served through a reverse proxy or CDN. |
| `no-cache` | The response may be stored, but must be revalidated with the server before reuse. | Want to keep a stored copy while verifying freshness before use. |
| `no-store` | Caches must not store the response. | Sensitive data or responses not permitted to be persisted. |
| `must-revalidate` | Once the response expires, caches must revalidate before using it. | Must not continue serving stale data if the server cannot be reached. |

`no-cache` does not mean `no-store`: the first allows storage and requires revalidation, while the second forbids storage. Similarly, `private` does not automatically remove a response when a user logs out; if sensitive data must not be stored on the device, use `no-store`.

Do not set `public` on responses whose content or links depend on the user. For example, two users might receive the same order information while only one has permission to cancel the order. If a shared proxy caches the response containing the `cancel` link and serves it to the other user, the representation exposes an action not meant for them. For account-dependent responses, typically start with `private`; for sensitive data, consider `no-store`.

### Validators and conditional requests

Instead of downloading the full representation every time, the client can send a validator from its cached copy to ask the server whether that copy is still fresh.

- `ETag` is the validator identifier of the representation. The client sends this value back in `If-None-Match`.
- `Last-Modified` indicates when the representation was last modified. The client sends this timestamp back in `If-Modified-Since`.
- If the representation has not changed and the request is `GET` or `HEAD`, the server can return `304 Not Modified` with no body. The client continues using its stored copy.
- If the representation has changed, the server returns `200 OK` with the new representation and validator.

`ETag` is usually more accurate than `Last-Modified`, especially when data can change multiple times within a second. HTTP prioritizes checking `If-None-Match` when a request includes both validator types. With a strong ETag, the value must represent the exact representation; a weak ETag has the `W/` prefix and denotes two semantically equivalent representations even if their bytes differ.

An ETag based on an entity's `id` and `version` is only accurate if every change that can affect the response increments that version. With Spring HATEOAS, responses also include links, embedded resources, pagination metadata, and variants by media type or language. If any of these parts can change independently of the entity, the validator must account for them. When a validator cannot be safely determined for user-dependent data, require revalidation or disable caching.

## Applying caching in Spring HATEOAS

Spring HATEOAS focuses on building representations and links. Spring MVC controllers are responsible for sending HTTP headers, while `EntityModel`, `CollectionModel`, and pagination models provide the content of that representation. You can set cache policies directly on `ResponseEntity` using `CacheControl`.

The example below assumes `Order` has an `id`, a `version` incremented whenever data affecting the representation changes, and an `updatedAt` of type `Instant`. `OrderModelAssembler` converts the entity into an `EntityModel<OrderModel>` with HAL links.

```java
import java.time.Duration;
import java.time.temporal.ChronoUnit;
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.WebRequest;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderModelAssembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler orderModelAssembler) {
        this.orderService = orderService;
        this.orderModelAssembler = orderModelAssembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    ResponseEntity<EntityModel<OrderModel>> findById(
            @PathVariable UUID id,
            WebRequest request) {

        Order order = orderService.findById(id);

        // This example assumes version covers all changes to the representation.
        String etag = "\"" + order.getId() + "-" + order.getVersion() + "\"";
        long lastModified = order.getUpdatedAt()
                .truncatedTo(ChronoUnit.SECONDS)
                .toEpochMilli();

        CacheControl policy = CacheControl.maxAge(Duration.ofMinutes(2))
                .cachePrivate()
                .mustRevalidate();

        // Spring checks If-None-Match / If-Modified-Since before building the HAL body.
        if (request.checkNotModified(etag, lastModified)) {
            return ResponseEntity.status(HttpStatus.NOT_MODIFIED)
                    .eTag(etag)
                    .lastModified(lastModified)
                    .cacheControl(policy)
                    .header(HttpHeaders.VARY, HttpHeaders.ACCEPT)
                    .build();
        }

        EntityModel<OrderModel> representation = orderModelAssembler.toModel(order);

        return ResponseEntity.ok()
                .eTag(etag)
                .lastModified(lastModified)
                .cacheControl(policy)
                .header(HttpHeaders.VARY, HttpHeaders.ACCEPT)
                .body(representation);
    }
}
```

In this example:

1. `produces = MediaTypes.HAL_JSON_VALUE` selects the HAL representation for the endpoint.
2. `CacheControl` sets the response to private cache, fresh for up to two minutes, and requiring revalidation upon expiration.
3. `ETag` and `Last-Modified` provide two validators for the client.
4. `WebRequest.checkNotModified(...)` evaluates the conditional request before the assembler constructs the body. When the cached copy is still fresh, the controller returns `304` without a body.
5. `Vary: Accept` tells caches that the representation can differ depending on the media type requested by the client. If the API also varies by `Accept-Language`, add that header to `Vary` as well.

This is an example for responses whose content is identical across users allowed to view the order. If the assembler builds links based on permissions, tenant, or login state, `id-version` is no longer sufficient to represent the entire response. In that case, include the factors that change the representation in validator and cache key generation, or use `no-store` if variants cannot be safely distinguished. Do not rely on `Vary: Authorization` as a substitute for proper private cache design.

For sensitive data endpoints, the policy can simply be:

```java
return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(representation);
```

### Applying caching to collections and pagination

`CollectionModel` and `PagedModel` are also HTTP representations, so `Cache-Control`, `ETag`, `Last-Modified`, and `Vary` apply just like detail responses. When building a validator for a collection, account for the item set, sort order, filters, pagination metadata, and links such as `first`, `prev`, `self`, `next`, and `last`. Two requests with different query parameters typically represent two different URIs and may have different representations.

For example, the order list can change when a new order arrives even though a specific order entity has not changed. Therefore, do not use the version of a single item as the ETag for the entire collection. Depending on the data model, you can use a dataset version, collection update timestamp, or a hash of the complete representation.

## Testing cache behavior

Tests should verify both HAL content and HTTP headers. Most importantly, verify that the first request receives `200` with an ETag, and then a request sending back that ETag receives `304` with an empty body.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MvcResult;

// In a MockMvc test with fixed order data:
MvcResult firstResponse = mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(header().string(HttpHeaders.CACHE_CONTROL,
                containsString("private")))
        .andExpect(header().string(HttpHeaders.CACHE_CONTROL,
                containsString("max-age=120")))
        .andExpect(header().string(HttpHeaders.VARY,
                containsString(HttpHeaders.ACCEPT)))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andReturn();

String etag = firstResponse.getResponse().getHeader(HttpHeaders.ETAG);
assertThat(etag).isNotBlank();

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON)
                .header(HttpHeaders.IF_NONE_MATCH, etag))
        .andExpect(status().isNotModified())
        .andExpect(content().string(""));
```

The test snippet assumes the order fixture does not change between the two requests and the controller uses the policy from the example. When testing ETag changes, update the version or a component of the representation and send the old ETag again; the result must be `200 OK` with a new ETag. If links depend on permissions, test two users with different permissions to ensure the cache never serves one user's representation to another.

## Common mistakes

- **Using `no-cache` to forbid storage:** browsers can still store the response and simply revalidate before reusing it. Use `no-store` when storage must be forbidden.
- **Setting `public` for representations with permission-based links:** shared caches may replay links inappropriate for the recipient. Choose `private` or `no-store` and design validators for the exact variants.
- **Building ETags solely from entity version:** links, embedded resources, computed fields, or HAL structure can change without the entity version changing.
- **Forgetting `Vary`:** the same URI may return HAL, plain JSON, or different languages; caches may serve the wrong variant if they do not know which headers affect the representation.
- **Assuming caches automatically refresh every related URI after a write:** modifying an order can affect detail URIs, collections, searches, and statistics. Choose appropriate TTLs, revalidate with validators, or actively purge shared caches when needed.
- **Confusing HTTP caching with `@Cacheable`:** `@Cacheable` caches server-side computation results; `Cache-Control` and validators control HTTP caching on clients or proxies. The two mechanisms can coexist but have different scopes and invalidation strategies.

## Policy selection workflow

1. Determine whether the response is identical for all users or depends on account, permissions, tenant, or locale.
2. Choose `public`, `private`, or `no-store` based on shareability and data sensitivity.
3. Choose a TTL based on tolerance for stale data; if verification is needed before every reuse, use `no-cache`.
4. Create a validator covering the entire representation, including data and HATEOAS links.
5. Declare `Vary` for headers that actually alter the representation.
6. Test fresh responses, `304` responses, validators after data changes, and differing permission or media type cases.

Cacheable responses help APIs reduce bandwidth and processing load while preserving hypermedia navigation. The key condition is that the cache policy and validator accurately describe the representation the client receives, including action links generated by Spring HATEOAS.
