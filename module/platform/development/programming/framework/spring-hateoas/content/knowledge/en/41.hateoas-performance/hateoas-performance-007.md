# Caching Assemblers

A representation assembler in Spring HATEOAS converts domain data or DTOs into a hypermedia representation: data fields, self links, collection links, action links, and affordances. When an endpoint is called frequently, loading data, mapping DTOs, and building links can become a noticeable portion of processing cost. Caching can cut repeated work, but caching an assembler's output directly must be designed carefully because a representation does not depend solely on the order or customer.

An assembler typically builds links based on the current request, user permissions, tenant, locale, API version, and business state. Two requests to the same resource URI may need to receive two different representations. If cached solely by resource ID, the server could return links with the wrong host, wrong version, wrong language, or even advertise actions the current user is not permitted to perform.

## Where Does the Assembler Sit in the Request Flow?

A HATEOAS endpoint typically passes through these steps:

~~~text
HTTP request
    |
    v
Controller
    |
    v
Query / application service
    |
    v
Domain model or read projection
    |
    v
Representation assembler
    |
    +--> DTO fields
    +--> self / collection links
    +--> action links and affordances
    |
    v
HAL serialization
    |
    v
HTTP response
~~~

An assembler usually does not query the database directly. It takes already-loaded data, converts it into a representation, and attaches links. However, if each assembler call triggers extra queries to check permissions, load related information, or compute state, cost can escalate rapidly.

Before caching, measure the duration and call count of each step. If slowness comes from database queries, cache query results or read projections. If slowness comes from pure DTO computation and the result is request-independent, consider caching the normalized projection. If link generation is the expensive part, review link construction and assembler structure before storing full representations.

## Distinguishing Cache Layers

Not every cache stores the same kind of data:

| Cache Layer | Stored Data | Example |
| --- | --- | --- |
| Domain/read-model cache | Data or projections loaded from services/repositories | `OrderSnapshot` keyed by order ID and revision. |
| Assembler/representation cache | Mapped models or representations with links | `EntityModel<OrderDto>` or an immutable representation structure. |
| HTTP response cache | Response body and HTTP metadata | HAL JSON with `ETag` and `Cache-Control`. |

Spring Cache with `@Cacheable` is an application cache. It does not automatically set `Cache-Control`, `ETag`, or browser/CDN invalidation. Conversely, HTTP caching does not automatically reduce assembler executions if the server must still build the body before determining whether it can return 304.

In many applications, the safe and maintainable choice is to cache input data or projections and run the assembler on every request. This keeps links accurate for the current request context while avoiding expensive data reloads.

## Why Caching EntityModel Directly Can Be Wrong

Suppose an assembler builds a model for an order:

~~~java
EntityModel<OrderDto> model = EntityModel.of(
        dto,
        linkTo(methodOn(OrderController.class).one(orderId)).withSelfRel());
~~~

Links are generated from controller mappings and the request context. Depending on deployment, URIs can be affected by scheme, host, port, context path, and forwarded headers. If the first representation is created via host `api-a.example.com` and cached by order ID, a subsequent request via `api-b.example.com` might receive `href` values pointing to the first host.

Beyond host, a representation can also vary by:

- **Principal and authorization:** a manager sees an `approve` link, while a viewer sees only `self`.
- **Tenant:** collections or related links are valid only within the current tenant.
- **Domain state:** a `PENDING` order may have `approve`/`cancel`; an `APPROVED` order may have `ship`.
- **Locale:** `title`, labels, or embedded text may be localized.
- **API version:** DTOs, routes, and relations may differ between v1 and v2.
- **Media type:** HAL and HAL-FORMS have different structures or affordances.
- **Query context:** page, filter, sort, and projection can alter collection links.

If the cache key fails to distinguish factors affecting the body, the cache can return a representation that is valid JSON yet wrong semantically or with respect to access control.

## Recommended Strategy: Cache Projections, Assemble per Request

Separate stable data from hypermedia metadata. The query service returns an immutable, cacheable projection; the assembler takes that projection and creates fresh links for the current request.

Projection:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderSnapshot(
        UUID id,
        String status,
        BigDecimal total,
        long revision) {
}
~~~

Query service caching the projection by ID:

~~~java
import java.util.UUID;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class OrderSnapshotQueryService {

    private final OrderRepository orderRepository;

    OrderSnapshotQueryService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Cacheable(cacheNames = "orderSnapshots", key = "#p0")
    public OrderSnapshot findSnapshot(UUID orderId) {
        Order order = orderRepository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        return new OrderSnapshot(
                order.getId(),
                order.getStatus().name(),
                order.getTotal(),
                order.getVersion());
    }
}
~~~

Assembler building the representation every time:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderSnapshot, EntityModel<OrderSnapshot>> {

    @Override
    public EntityModel<OrderSnapshot> toModel(OrderSnapshot order) {
        return EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel());
    }
}
~~~

Facade coordinating the query and assembler:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Service;

@Service
class OrderRepresentationService {

    private final OrderSnapshotQueryService queryService;
    private final OrderModelAssembler assembler;

    OrderRepresentationService(
            OrderSnapshotQueryService queryService,
            OrderModelAssembler assembler) {
        this.queryService = queryService;
        this.assembler = assembler;
    }

    EntityModel<OrderSnapshot> findById(UUID orderId) {
        OrderSnapshot snapshot = queryService.findSnapshot(orderId);
        return assembler.toModel(snapshot);
    }
}
~~~

Controller calling only the facade:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderRepresentationService representationService;

    OrderController(OrderRepresentationService representationService) {
        this.representationService = representationService;
    }

    @GetMapping("/api/orders/{id}")
    EntityModel<OrderSnapshot> one(@PathVariable UUID id) {
        return representationService.findById(id);
    }
}
~~~

In this design, the cache holds only `OrderSnapshot`. The assembler runs per request, so the self link is built from current mappings and conditional links can be decided using the current `Authentication` or policy. This simplified example adds only a self link; when building a collection representation, add collection links in the corresponding collection method. If there is a permission-based `approve` link, evaluate the policy inside the assembler or a dedicated component on each request.

`Order`, `OrderRepository`, `OrderNotFoundException`, and the query methods in the example are project-defined domain/application types. Ensure `revision` increments whenever projection data changes; otherwise `revision` cannot detect stale snapshots. Caching does not replace authorization: every request must still verify read permission for the resource. If queries or data are tenant-scoped, include the tenant ID in the cache key and never let a global ID-keyed cache cross tenant boundaries.

## When Should Assembler Output Be Cached?

Caching representations directly is appropriate only when the output is genuinely identical for every request sharing the same cache key. Before enabling caching, be able to answer all of the following questions:

1. Do the data and all dependencies used to build the representation change over time?
2. Do links depend on host, scheme, context path, or forwarded headers?
3. Do links/affordances depend on principal, role, tenant, or ownership?
4. Does the representation depend on locale, API version, media type, filters, or page?
5. Does the cache key cover every dimension that affects the response?
6. Is there an eviction mechanism when the aggregate or a dependency changes?
7. Can the cache provider store the representation type and faithfully restore link metadata?
8. Is there any risk of multiple requests receiving a mutable object and modifying it?

If these conditions are not proven, do not cache linked `EntityModel` or `CollectionModel` instances. Cache immutable projections or DTOs and assemble per request.

One scenario where representation caching is viable is a public API with a single canonical origin, no personalization, a single media type, and a fixed version, where links depend only on clearly versioned data. Even then, configure TTL/eviction and test links after changes.

## Cache Keys Must Reflect Representation Variants

If contextual representation caching is truly needed, the key must include every input that changes the representation. You can model the key as a record:

~~~java
import java.util.Locale;
import java.util.UUID;

public record OrderRepresentationKey(
        UUID orderId,
        long orderRevision,
        String tenantId,
        String permissionProfile,
        Locale locale,
        String apiVersion,
        String mediaType,
        String publicOrigin) {
}
~~~

These fields are examples, not a mandatory list for every API. Include only the factors that actually affect the representation; however, do not omit any factor that alters the body.

- **orderId/orderRevision:** identifies the resource and data revision.
- **tenantId:** prevents sharing representations across tenants.
- **permissionProfile:** distinguishes link/field sets by permissions. This value must come from server-side policy, never raw access tokens.
- **locale:** distinguishes localized titles or content.
- **apiVersion:** distinguishes DTOs, routes, and relations by contract.
- **mediaType:** distinguishes HAL, HAL-FORMS, or other representations.
- **publicOrigin:** needed only when absolute `href` values are built from the request origin.

Do not use username or raw JWTs as cache keys when a stable, non-sensitive permission scope works instead. Invalidate when permissions change; if the permission profile is miscomputed or stale, the cache can still serve inappropriate links.

For application caches, a Java record with stable `equals`/`hashCode` is a clear choice for a composite key. For HTTP caching, use `Vary` for request headers affecting the response and configure `Cache-Control` properly; these two key mechanisms do not substitute for one another.

## Avoid Caching Request-Derived Absolute Links

`WebMvcLinkBuilder` builds links from controller mappings and the servlet request context. Caching output that already contains absolute `href` values can cause later requests to receive the origin from an earlier request. There are three ways to handle this:

1. **Assemble per request:** cache projections and invoke the assembler during the current request. This is usually the simplest approach.
2. **Use a canonical public origin:** configure an official origin so links do not depend on each request's `Host` header. Forwarded headers must be handled reliably at the gateway.
3. **Cache relative link descriptors:** store stable paths/relations and build the final URI at the response boundary using the current request context.

Do not trust arbitrary `Host` or `X-Forwarded-Host` headers from clients. Only accept forwarded headers set by a trusted reverse proxy; otherwise, malicious links could be generated or cached with the wrong origin.

Background jobs or cache warmers typically run outside a servlet request. They have no request context from which `WebMvcLinkBuilder` can infer the current host. Cache data/descriptors in the background and build absolute links only when a clear origin is configured or while handling an HTTP request.

## EntityModel and CollectionModel Are Mutable

`EntityModel` and `CollectionModel` are representation types to which links can be added after construction. For example, an assembler adds a link after creating the model:

~~~java
EntityModel<OrderSnapshot> model = EntityModel.of(snapshot);
model.add(linkTo(methodOn(OrderController.class)
        .one(snapshot.id())).withSelfRel());
~~~

If the same instance is retrieved from cache and reused, another processing layer could add or remove links on that object. Later requests could inherit metadata left behind by an earlier request. With an in-memory object cache, returning the same reference must be considered; with a distributed cache, the serializer must also know how to store and restore model types, links, and metadata.

Do not assume `EntityModel` always serializes safely across every cache provider. Redis or other providers need serializers explicitly configured and compatible with Spring HATEOAS types. Changing classes/DTOs between deployments can also prevent old cached entries from deserializing.

Safer options:

- Cache immutable records/DTOs and instantiate a new `EntityModel` per request.
- If caching representations, store a dedicated immutable structure holding content snapshots and link descriptors, then build a fresh model when returning the response.
- Only cache serialized bytes when media type, serializer version, locale, API version, and all variants are part of the key.
- Never let consumer code mutate objects shared from a cache.

## Configuring Spring Cache

To use cache annotations, enable caching in configuration:

~~~java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CacheConfiguration {
}
~~~

The examples above use the cache name `orderSnapshots`. The cache manager should be configured with a provider suited to TTL, eviction, distribution, and serialization requirements. `ConcurrentMapCacheManager` can work for examples or simple tests; production applications typically require bounded sizes and TTLs via providers such as Caffeine or Redis.

SpEL key `#p0` references the first parameter regardless of whether parameter names are retained in bytecode. If a method takes multiple parameters, define an explicit key or use a composite key record instead of collision-prone string concatenation.

## Proxies and Self-Invocation

Spring Cache annotations work through Spring AOP proxies. Calls from another bean going through the proxy trigger caching; calling a cacheable method from another method on the same instance generally bypasses the proxy.

An easily misleading example:

~~~java
import java.util.UUID;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public OrderSnapshot loadForScreen(UUID id) {
        return findSnapshot(id); // self-invocation: does not go through the cache proxy.
    }

    @Cacheable(cacheNames = "orderSnapshots", key = "#p0")
    public OrderSnapshot findSnapshot(UUID id) {
        return repository.loadSnapshot(id);
    }
}
~~~

Extract the cacheable method into a separate bean such as `OrderSnapshotQueryService` in the earlier example. When a controller or facade injects that bean, calls pass through the proxy. Do not call an internal method directly and assume caching works just because the annotation is present.

## Invalidation When Data or Permissions Change

Cached representations must be invalidated whenever any dependency affecting the output changes:

- The order changes status, total, or revision.
- Embedded customer name/address in the order representation changes.
- Permissions or tenant membership change, altering the link set.
- API routes/versions or relation metadata change in a new deployment.
- Locale message catalogs change if translated content is cached.

For ID-keyed snapshot caches, commands can evict the key after transaction commit:

~~~java
import java.util.UUID;

import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCommandService {

    private final OrderRepository repository;

    OrderCommandService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    @CacheEvict(cacheNames = "orderSnapshots", key = "#p0")
    public void approve(UUID orderId) {
        Order order = repository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
        order.approve();
    }
}
~~~

This illustrates eviction by ID. For strict commit ordering requirements, tie invalidation to an `AFTER_COMMIT` event or transactional outbox; do not assume cache advisor ordering always matches transaction commit. If a representation cache depends on customer, tenant, or permissions, evict those related keys/regions as well.

Versioned keys by revision prevent new requests from reading stale entries, yet old entries still occupy memory until TTL expiration or eviction. They also do not automatically handle links depending on permissions, routes, or locale. Versioned keys are part of a strategy, not a replacement for dependency invalidation.

## Caching Collection Assemblers

Collection representations are generally harder to cache than item representations because content depends on membership, filters, sorting, page, and pagination links. Updating a single order can cause the item to:

- Disappear from a collection filtered by `PENDING`.
- Appear in a collection filtered by `APPROVED`.
- Change position when sorted by `updatedAt`.
- Alter `totalElements`, `totalPages`, and `first`/`prev`/`next`/`last` links.

If caching assembled `CollectionModel` instances, the key must include filters, sorting, page, tenant, authorization scope, locale, version, and media type whenever they affect the response. When membership changes, every affected page must be invalidated; evicting only the order detail key is insufficient.

For large collections or many filters, it is usually better to cache query results under structured keys and build `PagedModel`/`CollectionModel` with links per request. Short TTLs can be used for search results, but sensitive endpoints should not rely on long TTLs to decide permissions or workflow state.

## Assembler Caching vs. HTTP Response Caching

The two strategies have different goals:

| Strategy | What It Saves | What Must Be Managed |
| --- | --- | --- |
| Cache projection before assembler | Saves queries and data mapping | Data freshness, cache keys, and domain invalidation. |
| Cache assembled representation | Saves mapping and hypermedia generation | All link variants, permissions, tenant, locale, version, media type, and object mutability. |
| HTTP response cache | Can bypass application execution while response is fresh | `Cache-Control`, `ETag`, `Vary`, shared cache policy, and purging. |

If a representation is public, stable, and cacheable, HTTP caching with `ETag` can reduce server request processing. If a representation is personalized per principal, use `private` or `no-store` per security requirements; never put permission-specific links into a public shared cache.

Do not use Spring Cache to replace HTTP caching, and do not use `ETag` to replace application caching. Pick the right layer for the cost you want to reduce.

## Testing Caching and Assemblers

Test two behaviors separately: query caching reduces data fetches, and the assembler still builds representations matching the current request.

Example testing query caching with Spring Cache:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.cache.CacheManager;
import org.springframework.cache.concurrent.ConcurrentMapCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;

@TestConfiguration
class OrderCacheTestConfiguration {

    @Bean
    CacheManager cacheManager() {
        return new ConcurrentMapCacheManager("orderSnapshots");
    }
}

@SpringBootTest
@Import(OrderCacheTestConfiguration.class)
class OrderSnapshotQueryCacheTest {

    @Autowired
    OrderSnapshotQueryService queryService;

    @MockBean
    OrderRepository orderRepository;

    @Test
    void reusesSnapshotForSameKey() {
        UUID id = UUID.fromString("00000000-0000-0000-0000-000000000042");
        Order order = OrderFixtures.pendingOrder(id);
        when(orderRepository.findById(id)).thenReturn(Optional.of(order));

        OrderSnapshot first = queryService.findSnapshot(id);
        OrderSnapshot second = queryService.findSnapshot(id);

        assertThat(first).isEqualTo(second);
        verify(orderRepository, times(1)).findById(id);
    }
}
~~~

`OrderFixtures` and `Order` are application fixture/domain types. The test must invoke `queryService` through the injected bean so calls pass through the Spring proxy; invoking methods on a manually instantiated object does not test cache annotations.

For assemblers, verify links created in each request context. For example, run two requests with different `Host` or forwarded origins in a configured test environment and assert that `href` matches the expected origin. If the system uses relative links or a fixed canonical origin, test that contract rather than assuming request host derivation.

Other important tests:

- Same order ID across different tenants does not share projections/representations when data is tenant-scoped.
- Viewers and approvers receive the right sets of action links.
- Status changes evict the snapshot cache and update link affordances.
- Changes in locale/API version/media type do not hit the wrong cache entry.
- Collection filters and pagination links update when membership changes.
- Cache providers read/write types cleanly after serialization when using Redis or distributed providers.
- Personalized cache entries are never served from shared HTTP caches.

## Common Mistakes

| Issue | Consequence | How to Fix |
| --- | --- | --- |
| Caching assembler output only by resource ID | Links may have wrong host, tenant, permissions, or version. | Cache projections or use a complete composite key. |
| Caching `EntityModel` and letting consumers mutate it | Later requests receive links added/removed by earlier requests. | Instantiate fresh models or cache immutable representation descriptors. |
| Assuming `@Cacheable` on a method always runs | Self-invocation bypasses the proxy so caching is skipped. | Extract a cacheable bean and call through the Spring proxy. |
| Caching absolute `href` from the first request | Requests via another host receive the old URL. | Assemble per request or use a canonical origin. |
| Caching models with permission links in shared cache | May leak actions or resources between users. | Key by authorization scope or do not cache personalized representations. |
| Evicting only the detail key | Collections/searches/pages still serve stale state. | Model dependencies and evict related keys/tags. |
| Using `EntityModel` as Redis value without configuring serializer | Deserialization fails or loses metadata/links. | Configure explicit serializers and test round-trip behavior. |
| Only incrementing revision to avoid reading stale entries | Stale entries still occupy memory and external dependencies are missed. | Combine TTL, eviction, and dependency versioning. |
| Caching collections only by page number | Filters, sorting, or tenants can get mixed up. | Include full query and security context in keys. |

## Decision Process for Caching an Assembler

1. Measure query, projection, assembler, and serialization times separately.
2. If queries dominate cost, cache domain snapshots/read projections first.
3. Check whether links depend on request, origin, principal, tenant, locale, version, or media type.
4. If dynamic dependencies exist, build links on every request and avoid caching complete `EntityModel` instances.
5. If a representation is genuinely context-independent, define a cache key covering all variants and dependency revisions.
6. Choose an appropriate cache provider, TTL, serializer, and eviction policy.
7. Test cache hits, invalidation, link correctness, authorization isolation, and serialization.
8. Monitor hit ratio, cache load, eviction rate, stale responses, and assembler latency.

## Design Principles

- Keep assemblers stateless and focused on mapping data and hypermedia.
- Prefer caching immutable DTOs/read projections, then assemble links per request.
- Only cache `EntityModel`/`CollectionModel` after proving the representation does not depend on context omitted from the cache key.
- Include tenant, permission scope, locale, API version, media type, and origin in keys whenever they affect output.
- Never use raw tokens as cache keys; use server-computed security scopes.
- Never share mutable representation instances across requests.
- Understand Spring Cache proxies and avoid self-invocation.
- Invalidate caches when aggregates or dependencies affecting fields/links/affordances change.
- Separate application caching from HTTP caching; apply `ETag`, `Cache-Control`, and `Vary` at the proper layer.
- Test both cache effectiveness and link correctness after cache hits.

Caching assemblers can reduce representation-building costs, but it is safe only when cache keys fully capture the data and context that produced them. In most APIs with request- or permission-dependent links, caching immutable projections and running the assembler per request is far easier to control. If full representations must be cached, manage variants, mutability, serialization, and invalidation as part of the hypermedia contract.
