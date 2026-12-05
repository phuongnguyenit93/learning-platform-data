# Links and freshness

An API returning an order collection may contain links to each item, the next page, and operations such as canceling or confirming an order. When a client caches this response, it caches both the data and the links in the representation. If an order's state changes or an endpoint moves to a new route, the old response may still contain links that are no longer applicable.

Therefore, you must distinguish the **freshness of the representation containing links** from the **freshness and accessibility of the target resource**. HTTP caches control how long a representation may be reused. Links inside a representation do not carry independent lifetimes, and the continued presence of a link does not guarantee that the target still exists, remains valid, or is authorized. Spring HATEOAS generates links in the representation; Spring MVC and HTTP caching headers govern how long clients, browsers, or proxies may reuse that representation.

## Freshness in hypermedia APIs

A HAL response may contain:

- Data of the current resource.
- A `self` link to the current resource.
- Links to collections, related items, or documentation.
- State-dependent action links such as `approve`, `cancel`, or `pay`.
- Embedded representations in `_embedded`.

All of these components belong to the same HTTP representation. When a response is cached, the cache keeps the exact body received, including links and affordances. As long as the representation remains fresh, the cache can return that body without contacting the origin server.

For example, a client fetches an order while its status is `PENDING` and the response includes a `cancel` link. Later, the order is paid. If the old response is still fresh, the client may still see the `cancel` link even though the operation is no longer valid. The server must still validate state when receiving a request, but short freshness or revalidation helps the client receive the updated representation and link set promptly.

```text
GET /api/orders/ord-1042
        |
        v
Representation at time T1
status = PENDING
_links: self, cancel
        |
        v
HTTP cache stores response
        |
        +---- order transitions to PAID at T2
        |
        v
Cache may still return representation T1 if still fresh
        |
        v
Client sees stale cancel link
```

Freshness is not a property of an individual `href`. It is a reuse policy for the representation containing that `href`.

## Representation freshness vs. target freshness

A collection response may contain links to items. The collection and an item are two distinct URIs, typically with separate cache entries and validators.

| Component | Cache identity | What to control |
| --- | --- | --- |
| API root | Root URI | Are links to collections/capabilities still accurate? |
| Collection | Collection URI with query/filter/page | Are the item list, item links, and pagination links still current? |
| Item | Item's `self` URI | Do data and action links reflect current state? |
| Action target | Operation URI | Does the target still exist and is the operation still allowed? |
| Profile/documentation | Documentation URI | Has the content explaining relations or schemas been updated? |

Caching a collection for five minutes does not mean the item links inside it also have a five-minute freshness under the item's cache policy. The collection's cache entry holds a target URI; the client may need to GET the target, and the target's response has its own caching policy.

Likewise, an item representation being fresh does not guarantee that an action target remains valid. The target endpoint must authenticate, authorize, and check the latest state when receiving a request.

## HTTP freshness lifetime

HTTP caching uses response directives to specify how long a response may be considered fresh. Common indicators:

| Directive/header | Meaning |
| --- | --- |
| `Cache-Control: max-age=60` | The response has a 60-second freshness lifetime under HTTP age calculation. |
| `Cache-Control: s-maxage=30` | A 30-second freshness lifetime for shared caches; takes precedence over `max-age` in shared caches. |
| `Cache-Control: public` | Allows shared caches to store the response under appropriate conditions. |
| `Cache-Control: private` | Response is intended for private caches only; shared caches must not store it. |
| `Cache-Control: no-cache` | Response may be stored, but must be revalidated before reuse. |
| `Cache-Control: no-store` | Caches must not store the response. |
| `Cache-Control: must-revalidate` | Once stale, caches must revalidate before reusing it. |
| `Expires` | Absolute date/time when the response ceases to be fresh under HTTP semantics. |
| `Date` | Response generation time used in age calculations. |
| `Age` | Current age of the response when served from an intermediate cache. |

Example of a public, rarely changing API root:

```http
HTTP/1.1 200 OK
Date: Thu, 26 Nov 2026 05:00:00 GMT
Cache-Control: public, max-age=300, s-maxage=60, must-revalidate
Vary: Accept
ETag: "api-root-r17"
Content-Type: application/hal+json
```

Browsers/private caches can use the response for up to 300 seconds; shared caches use `s-maxage=60`. When stale, caches must verify with the origin before returning the response due to the `must-revalidate` directive.

`Age` and `Date` matter when a response traverses multiple caches. Clients should not interpret `max-age=300` simply as "start counting 300 seconds from when I received the response"; HTTP age calculation also accounts for the age accumulated in intermediate caches.

When the same URI can return multiple variants, freshness applies per cache variant. `max-age` generally takes precedence over `Expires` when both are present; shared caches use `s-maxage` if provided.

## Distinguishing no-cache and no-store

These two directives are frequently confused:

- `no-cache`: caches are allowed to store the representation, but must verify with the origin before reusing it.
- `no-store`: caches must not store the representation.

If a response contains links that change with order status, `no-cache` may be appropriate: the cache retains the body to reuse when revalidation returns `304 Not Modified`, but must not serve the old body without checking with the origin.

If a response contains sensitive data, capability URLs, or links dependent on user identity that must not be stored in any cache, use `no-store`.

`no-cache` does not mean "do not cache". Nor does `no-store` automatically delete previously stored copies across all systems; when sensitive data is discovered to have been cached, handle purging and retention per operational policy.

## Validators: ETag and Last-Modified

When a response is stale, the cache can ask the origin whether the representation has changed. Validators enable revalidation without retransmitting the entire body if nothing changed.

### ETag

`ETag` is a validator bound to a representation. Example:

```http
HTTP/1.1 200 OK
ETag: "order-1042-repr-17"
Cache-Control: private, no-cache
Content-Type: application/hal+json
```

When a cache holds an older copy, it sends the validator:

```http
GET /api/orders/ord-1042 HTTP/1.1
If-None-Match: "order-1042-repr-17"
Accept: application/hal+json
```

If the representation has not changed, the server can return:

```http
HTTP/1.1 304 Not Modified
ETag: "order-1042-repr-17"
Cache-Control: private, no-cache
```

The cache keeps the stored body and updates metadata from the `304` response. If data, embedded resources, or links have changed, the server returns `200 OK` with the new representation and ETag.

### ETag must reflect links as well

With hypermedia, an ETag should not rely solely on the entity version if the representation also contains other elements. The following changes can alter the representation even if the order row has not changed:

- The collection route moves to a new URI.
- A `cancel` link is added or removed due to a state change.
- User permissions change, altering the set of action links.
- A documentation/profile link is updated.
- Embedded projections or page metadata change.
- CURIEs or relation configurations change.

If the ETag is based solely on `order.version`, the server could return `304` while the cached body still contains stale links. The validator must identify the entire observable representation, including links and metadata. For personalized representations, the ETag must also be computed within the proper user/tenant scope, and the response must carry an appropriate cache policy.

### Last-Modified

`Last-Modified` provides a timestamp for the last modification of the representation:

```http
Last-Modified: Thu, 26 Nov 2026 04:58:00 GMT
```

Caches can send `If-Modified-Since` to query the origin. This is easy to use when a reliable timestamp exists, but HTTP dates have one-second resolution and can miss multiple updates occurring within the same second. With hypermedia, the timestamp must also reflect changes to the link map, policies, and embedded data, not only the entity's `updated_at`.

Where possible, ETag is usually the more flexible validator. Both ETag and Last-Modified can be sent; when both `If-None-Match` and `If-Modified-Since` are received, servers/caching implementations apply HTTP precedence rules, giving priority to `If-None-Match`.

## How should caches detect when links change?

Suppose the API root has an `orders` relation pointing to `/api/v1/orders`. After migrating the route to `/commerce/orders`, the root representation has changed even though the relation name stayed the same.

For clients to receive the new link, the server needs at least one of these mechanisms:

1. Short freshness lifetime so caches expire quickly.
2. `no-cache` so caches revalidate every time before reuse.
3. ETag/Last-Modified that changes whenever link targets change.
4. Cache invalidation/purging when deploying link changes.
5. Keeping the old endpoint active or redirecting during a migration window so clients holding cached links do not fail abruptly.

Do not rely on clients guessing new routes. When clients use hypermedia, the server must update the entry representation or source links to advertise current targets.

## Cache policy by link volatility

Not every representation needs the same freshness lifetime. Choose a policy based on change frequency, impact when a stale link is followed, and level of personalization.

| Representation type | Link characteristics | Suggested policy |
| --- | --- | --- |
| Public API root | Collection links change rarely; routes migrate on schedule | `public` with short/medium `max-age` and ETag; purge on route changes. |
| Static docs/profiles | Links and content rarely change | `public` with long freshness, ETag, or immutable URLs when content is versioned. |
| Filtered/paginated collections | Links depend on query, page, and current data | Short freshness, validator; cache key must retain full query parameters. |
| Items with action links | Links change by state | `private, no-cache` or very short private TTL with validator. |
| Permission/tenant-specific representations | Link set differs per principal | `private` or `no-store`; avoid shared caches without explicit isolation design. |
| Capability/secret links | `href` itself grants access | `no-store`, short capability TTL, redact logs, and support revocation. |

These are design guidelines, not fixed TTLs for every API. Measure latency, update frequency, and the consequences when clients follow stale links.

## HTTP cache vs. Spring Cache

HTTP caching and Spring Cache address two different layers:

| Mechanism | What is stored? | How is it controlled? |
| --- | --- | --- |
| HTTP cache in browser/proxy/CDN | HTTP response representation, status, and metadata such as HAL links | `Cache-Control`, `ETag`, `Last-Modified`, `Vary`, conditional requests. |
| Spring Cache (`@Cacheable`, `@CacheEvict`) | Method results in-process or in an application cache provider | Cache name, key, TTL/eviction via cache provider and app config. |

Setting `Cache-Control: no-store` does not automatically delete objects sitting in Redis or caches managed by Spring Cache. Conversely, `@CacheEvict` does not automatically purge responses stored in browsers or CDNs.

If you cache domain objects at the service layer and build `EntityModel` on each request, the application can construct links matching the current request context and permissions. If you cache an entire `EntityModel` or HAL representation, be careful: `href` values may embed the previous request's host/context path, action links may belong to the previous principal, and metadata may already be stale. Only cache assembled representations when cache keys and invalidation cover every factor affecting the representation, including origin, media type, locale, tenant, and authorization context when applicable.

## Spring MVC: setting Cache-Control for HATEOAS representations

Spring MVC lets you set cache headers on `ResponseEntity`. `CacheControl` helps construct directives without concatenating header strings manually.

Example of an order item with action links dependent on state and user permissions:

```java
import java.time.Duration;
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(
        path = "/api/orders/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
    )
    ResponseEntity<EntityModel<OrderView>> one(@PathVariable("id") UUID id) {
        EntityModel<OrderView> model = assembler.toModel(
            orderService.getRequired(id));

        return ResponseEntity.ok()
            .varyBy("Accept")
            .cacheControl(CacheControl.maxAge(Duration.ofSeconds(15))
                .cachePrivate()
                .mustRevalidate())
            .body(model);
    }
}
```

The example uses a 15-second private TTL. The user's private cache can reuse the representation during the fresh window; shared caches must not store `private` responses. Once stale, `must-revalidate` requires revalidation before use. If action links change very rapidly or you do not want caches to store the representation, use `CacheControl.noStore()`.

For a public, rarely changing root resource, you can pick a public policy:

```java
return ResponseEntity.ok()
    .varyBy("Accept")
    .cacheControl(CacheControl.maxAge(Duration.ofMinutes(2))
        .cachePublic())
    .body(rootModel);
```

Use `public` only when the representation is genuinely identical and permitted to be shared across all users. If the root contains links dependent on role or tenant, do not use shared public caches.

## Using ETag for representations containing links

A controller can return an ETag with the response. The value must be a validator of the representation, not just the entity ID or version:

```java
String representationTag = representationFingerprint.create(
    orderView,
    model.getLinks(),
    currentAuthorizationContext,
    representationProfile);

String etag = "\"" + representationTag + "\"";

return ResponseEntity.ok()
    .eTag(etag)
    .cacheControl(CacheControl.noCache().cachePrivate())
    .body(model);
```

`representationFingerprint` is an application component you need to implement. It must generate the same tag when the observable representation is unchanged and a new tag whenever any part of the representation changes, including links, embedded data, profiles, and affordances. The snippet above illustrates where to attach the ETag; do not mechanically use `model.getLinks().toString()` or `entity.getVersion()` as the fingerprint.

If you want to derive the ETag from the serialized body, Spring Framework's `ShallowEtagHeaderFilter` can compute a validator from the response content. This helps detect changes in links and body, though the response still must be generated before the filter computes the ETag; it primarily saves bandwidth rather than query and rendering cost. Consider buffering, streaming, and large responses before adopting it.

## `Vary` and content negotiation

A URI may return HAL or another JSON format depending on `Accept`. If a cache does not distinguish these requests, it could return a HAL body to a client expecting JSON or vice versa. Use `Vary` to indicate which request headers influence the representation:

```http
Vary: Accept
```

If link titles or content are translated based on `Accept-Language`, the response may need:

```http
Vary: Accept, Accept-Language
```

Only add a header to `Vary` when it genuinely affects the response. `Vary` creates cache variants; adding too many headers reduces the cache hit rate.

For user-personalized responses, `Vary: Authorization` is not the sole safeguard for protecting data. Use `private` or `no-store` appropriately and prevent shared caches from storing responses with action links or private data.

## Shared caches and permission-dependent responses

A HATEOAS response can differ by principal:

- Administrators see an `approve` link.
- Read-only users do not see the `approve` link.
- Users of tenant A only see collections and targets belonging to tenant A.
- Users of tenant B receive a different set of links.

If a shared cache stores user A's response and serves it to user B, it can leak links or metadata outside B's permissions. The risk does not disappear just because the target endpoint enforces authorization; the mere presence of a relation, URI, or title can itself be sensitive information.

For permission-dependent responses, default to `private` or `no-store`. If shared caching is truly needed, design cache keys around identity/tenant and authorization policy, guarantee properly scoped purges, and assess side-channel risks. Do not assume a caching proxy automatically understands Spring Security principals.

## Invalidation when mutations alter links

A `POST`, `PUT`, `PATCH`, or `DELETE` operation can alter:

- Item representations.
- Collections containing the item.
- Pagination metadata and `next`/`prev` links.
- API root or dashboard links depending on state.
- Action links such as `approve`, `cancel`, or `refund`.

HTTP caches have invalidation rules for the target URI of an unsafe request method, but do not automatically know all domain-related URIs. For instance, updating an order does not automatically invalidate caches for `/api/orders`, dashboards, or search results.

Options include:

1. Short TTLs for collections and representations with volatile links.
2. Conditional GET with ETag to detect changed representations.
3. Cache/CDN purges for related URIs after mutations.
4. Event-driven invalidation when your caching infrastructure supports it.
5. Keeping old URIs operational during transitions if links have been cached by clients.

You must clarify which cache is responsible for invalidation: browser, reverse proxy, CDN, or application cache. Evicting an entry from Spring Cache does not automatically purge browser caches or CDNs.

## Stale links and fault tolerance

Caches can retain stale responses when the origin is unreachable if policy allows it. Extensions like `stale-while-revalidate` allow caches to temporarily return an old response while revalidating; `stale-if-error` allows serving a stale response when the origin returns errors for a specified period.

This helps for low-sensitivity public content, but requires caution with action links:

- A `self` or documentation link may remain useful even if slightly stale.
- Collection/search links may lead to slightly outdated results.
- `approve`, `cancel`, or `pay` links may already be invalid.
- Capability links may have expired or been revoked.

Do not broadly enable stale serving for representations carrying sensitive capabilities or action links. If stale reads are allowed, target endpoints must still validate state and permissions; clients must handle `404`, `403`, `409`, or business errors when following stale links.

## Stale links during route changes

If an API changes a target from `/api/v1/orders` to `/api/v2/orders`, caches may keep serving representations containing the v1 URI until freshness expires or they are purged. You can reduce impact by:

- Using short freshness on the API root and collection link maps.
- Revalidating the root with ETags once stale.
- Maintaining v1 endpoints during a deprecation window.
- Returning controlled redirects from the old URI to the new URI if semantics and HTTP method allow.
- Publishing a new relation or successor link when semantics genuinely change.

Do not blindly redirect requests that carry bodies or different action semantics. Changing routes must never alter the meaning of the operation the client is invoking.

## Testing freshness and link validators

Caching tests should verify headers and revalidation behavior, not just the HAL body.

### Checking Cache-Control and Vary

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(header().string("Cache-Control",
        org.hamcrest.Matchers.containsString("private")))
    .andExpect(header().string("Vary",
        org.hamcrest.Matchers.containsString("Accept")));
```

If the response is designed with `no-store`, check that directive instead of `private`. If Spring MVC or a proxy merges multiple `Vary` values, assert according to how the header is actually serialized.

### Checking ETag

```java
MvcResult first = mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(header().exists("ETag"))
    .andReturn();

String etag = first.getResponse().getHeader("ETag");

mockMvc.perform(get("/api/orders/{id}", orderId)
        .header("If-None-Match", etag)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isNotModified());
```

The test assumes the representation does not change between the two requests and the controller/filter supports conditional GET. If links or body change between the two requests, the response must be `200 OK` with a new ETag, not `304`.

### Checking that ETag changes when links change

Create two test states with identical entity data but different link sets, such as different user permissions or toggled action links. Verify that both the representation body and the ETag change. This test catches the bug of using entity version as the ETag when the link map has changed.

### Checking revalidation after mutation

1. GET the item and save the ETag along with the `cancel` link.
2. Perform a mutation transitioning the item to `CANCELLED` or `PAID`.
3. GET again with the old `If-None-Match`.
4. Verify the server returns `200 OK`, a new ETag, and the action link is no longer available.

If the mutation affects a collection, test the collection's cache/validator separately. Do not assume item validators automatically invalidate collections.

### Checking cache variants

Send two requests to the same URI with different `Accept` headers. Verify each response has the right media type and `Vary: Accept` when the representation depends on that header. If titles/links are localized, repeat with `Accept-Language`.

### Checking stale links and authorization

Retain an action link from an earlier response, change permissions or resource state, and then invoke the target directly. The server must reject it or return an appropriate business error. This test proves the endpoint does not trust links cached by the client.

## Common pitfalls

| Pitfall | Consequence | How to fix |
| --- | --- | --- |
| Caching only payload and forgetting links are part of the representation | Clients may follow stale links even when data is stale. | Choose freshness/validators for the entire representation. |
| Assuming the target shares the source representation's TTL | Source and target caches have independent lifecycles. | Revalidate each URI under its own cache policy. |
| Basing ETag solely on entity version | Links or affordances change yet the server returns `304`. | Compute validators from the complete representation, including links. |
| Using `no-cache` to mean do not store | Responses are still stored and must revalidate before use. | Use `no-store` if storage must truly be prevented. |
| Publicly caching responses with personalized action links | Leaks capabilities or links across users/tenants. | Use `private`/`no-store` and isolate caches by safe scopes. |
| Omitting `Vary: Accept` when media types differ | Caches may serve the wrong representation to clients. | Declare request headers that affect the response. |
| Believing mutations automatically invalidate all related collections | Collection/search/root caches may hold stale links or data. | Use short TTLs, validators, and purge related URIs. |
| Allowing stale action links for too long | Clients see actions that are no longer valid. | Revalidate quickly; endpoints always check state and permissions. |
| Clearing only Spring Cache when CDN needs purging | Browsers/proxies/CDNs still hold old copies. | Identify and purge each cache layer properly. |
| Changing routes and shutting down old endpoints immediately | Clients using cached links fail. | Provide a deprecation window, suitable redirects, and temporary support for old URIs. |

## Key takeaways

- Freshness applies to the entire HTTP representation, including `_links`, `_embedded`, metadata, and affordances.
- Freshness of a source representation is independent of the target URI's cache policy.
- `max-age`, `s-maxage`, `Expires`, `Date`, and `Age` determine freshness under HTTP age calculation.
- `no-cache` allows storage but forces revalidation; `no-store` forbids storing the response.
- Use ETag/Last-Modified to revalidate; validators must change when links or embedded data change.
- An ETag based solely on entity version can be wrong if routes, permissions, or action links change.
- Choose TTLs based on volatility and the consequences when clients follow stale links.
- Use `private`/`no-store` for personalized or capability-bearing responses; use `Vary` for content negotiation.
- Mutations do not automatically invalidate all related URIs; configure TTLs, validators, or cache purges at the appropriate layer.
- Target endpoints always check authorization and latest state, even when clients follow stale links.
- Test Cache-Control, Vary, ETag, 304/200, link changes, and stale-link authorization.

## References

- [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 5861 – HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html)
- [Spring Framework – CacheControl API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/CacheControl.html)
- [Spring Framework – ShallowEtagHeaderFilter API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/ShallowEtagHeaderFilter.html)
- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
