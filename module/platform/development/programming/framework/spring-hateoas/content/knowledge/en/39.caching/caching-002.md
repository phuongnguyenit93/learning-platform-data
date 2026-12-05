# Caching links

A hypermedia representation does not only contain data. It also contains links in `_links`, embedded resources in `_embedded`, pagination metadata, and sometimes affordances describing the next action. When caching a Spring HATEOAS response, this entire representation is cached together. Therefore, caching links requires considering both the freshness of the data and the freshness of the navigation capabilities advertised by the server.

For example, an order response may contain a `cancel` link while the order is still in the PENDING state. After the order transitions to SHIPPED, that link is no longer applicable. If a browser or proxy continues serving the old response, the client may still display a Cancel button. The endpoint must still validate permissions and state when a request arrives, but an appropriate caching strategy helps the client receive the updated representation promptly.

Spring Framework supports HTTP caching via `Cache-Control`, `ETag`, and `Last-Modified`. Spring HATEOAS builds representations with links; HTTP caching policies apply to the entire response containing that representation.

## What does caching links mean?

Suppose the server returns HAL:

~~~json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "customer": {
      "href": "https://api.example.com/customers/7"
    },
    "cancel": {
      "href": "https://api.example.com/orders/42/cancellation"
    }
  },
  "id": "42",
  "status": "PENDING"
}
~~~

When the response is cached, the cache stores all of:

- Order data such as `id` and `status`.
- Relations and hrefs in `_links`.
- Embedded resources in `_embedded`, if present.
- Pagination metadata or URI templates, if the response includes them.
- Affordance properties serialized by the media type, if present.

Caches do not store each relation separately under an independent policy. `Cache-Control` is a policy of the HTTP response; the links inside the body share the representation's lifecycle. When the client follows an href to load the target resource, the target resource's response has its own cache policy.

## Distinguishing HTTP response cache and Spring Cache

Both mechanisms are commonly referred to as caching, but they address different layers:

| Mechanism | What is cached? | Typical Spring tools |
| --- | --- | --- |
| HTTP response cache | Serialized response, including the HAL body and HTTP headers | `Cache-Control`, `ETag`, `Last-Modified`, `ResponseEntity` |
| Application cache | Computation results in the JVM or a cache backend such as Redis/Caffeine | `@Cacheable`, `@CachePut`, `@CacheEvict`, `CacheManager` |

An HTTP cache enables browsers, HTTP clients, or proxies to reuse responses. An application cache helps the server avoid re-querying or recomputing data when handling requests.

Do not confuse `@Cacheable` with `Cache-Control`. Putting `@Cacheable` on a service does not automatically add HTTP headers; adding `Cache-Control` to a `ResponseEntity` does not automatically cache service results in Redis.

## Cache-Control governs the response lifecycle

The `Cache-Control` header tells browsers and intermediaries where a response may be stored and how long it can be reused. Common directives:

| Directive | Meaning |
| --- | --- |
| `max-age=60` | The response remains fresh for 60 seconds from the time it was generated under HTTP rules |
| `private` | Shared caches must not store the response; private caches such as browsers may store it |
| `public` | Allows shared caches to store the response even in some cases where caching would normally be disallowed |
| `no-cache` | The response may be stored, but must be revalidated before reuse |
| `no-store` | Caches must not store the response |
| `must-revalidate` | Once the response becomes stale, caches must revalidate it before using it |
| `s-maxage=30` | Sets a separate freshness lifetime for shared caches |
| `no-transform` | Intermediaries must not transform the representation |

Two directives that are often confused:

- `no-cache` does not mean do not store. A cache may retain the response, but must check with the server before using it.
- `no-store` instructs caches not to store the response in any cache.

If a representation contains links that depend on the user or access permissions, choose the policy carefully. `private` prevents shared caches from storing the response, but still allows browser caching. It is not a mechanism for partitioning caches by logged-in account within the same browser.

For representations containing sensitive information or links representing dynamic permissions, `no-store` is usually the safe choice. If you want the browser to store the response but revalidate on every use, you can use `private, no-cache` together with an appropriate validator.

## Choosing a policy by representation type

Not every HATEOAS response has the same caching requirements:

| Representation type | Typically appropriate policy | Reason |
| --- | --- | --- |
| Public catalog, identical links for all clients | `public, max-age=...` | Reusable in browsers and CDNs |
| Rarely changing API metadata without user-specific data | `public` or short `max-age` | Reduces repeated requests |
| Order containing user-specific data | `private, no-cache` or `no-store` | Avoids shared caching and revalidates data |
| Action links that change by scope or state | `no-store`, or `private, no-cache` with a validator covering the full representation | Prevents reusing stale links |
| Highly sensitive data | `no-store` | Do not store the response in HTTP caches |
| Frequently changing collection pages | Short `max-age` and/or `ETag` | Reduces load while keeping pagination links up to date |

Do not set `public` just because the endpoint is a GET or the response uses HAL. `public` allows shared caches to store the response, including some responses requested with Authorization that without an explicit directive a shared cache would not be allowed to reuse.

## Adding Cache-Control to ResponseEntity

Spring Framework provides the `CacheControl` builder. You can set the cache policy directly when returning a representation:

~~~java
import java.time.Duration;
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CatalogController {

    private final CatalogService catalogService;
    private final ProductModelAssembler assembler;

    CatalogController(
            CatalogService catalogService,
            ProductModelAssembler assembler) {
        this.catalogService = catalogService;
        this.assembler = assembler;
    }

    @GetMapping(
        value = "/catalog/products/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
    )
    ResponseEntity<EntityModel<ProductRepresentation>> product(
            @PathVariable UUID id) {

        Product product = catalogService.findPublicProduct(id);
        EntityModel<ProductRepresentation> model = assembler.toModel(product);

        return ResponseEntity.ok()
            .cacheControl(
                CacheControl.maxAge(Duration.ofMinutes(2)).cachePublic())
            .varyBy(HttpHeaders.ACCEPT)
            .body(model);
    }
}
~~~

The example assumes the product representation and its links are identical for all users for two minutes. `varyBy(HttpHeaders.ACCEPT)` helps caches distinguish responses by the media type requested by the client if the endpoint can return multiple formats.

Only use `cachePublic()` when the representation contains no private data, permission-based links, or URLs generated from the caller's identity. If the response varies by user, choose a private or no-store policy.

## Private caching for user-specific representations

Orders often have links that depend on the current user. For instance, support staff may have permission to cancel an order, whereas a customer can only read it. You can set:

~~~java
return ResponseEntity.ok()
    .cacheControl(
        CacheControl.noCache().cachePrivate())
    .varyBy(HttpHeaders.ACCEPT)
    .body(model);
~~~

`private` prevents shared caches from storing the response. `noCache()` allows private caches to hold the response, but forces revalidation before reuse. When a user signs in with a different account in the same browser, the server needs to rebuild the representation and validate the ETag matching the current set of links.

If you do not want a sensitive response stored in the browser cache, use:

~~~java
return ResponseEntity.ok()
    .cacheControl(CacheControl.noStore())
    .varyBy(HttpHeaders.ACCEPT)
    .body(model);
~~~

`noStore()` applies to both private and shared caches. This directive reduces response storage in caches, though it does not replace transport encryption, access control, device protection, or application retention policies.

## Why must a representation's ETag include links?

`ETag` is a validator identifying a version of a representation. The client sends `If-None-Match` with the received ETag; the server can return `304 Not Modified` if the representation is still equivalent and the client is allowed to use the stored copy.

For hypermedia responses, the ETag must change whenever any part of the representation changes, including:

- Entity data fields.
- Relations or hrefs.
- Next/prev links when collection pages change.
- Embedded resources.
- Serialized metadata or affordances.
- Links displayed by scope, role, tenant, or business state.

If you only use `order.version` as the ETag while the `cancel` link changes by user permissions, the validator might claim the response has not changed even though the HAL body changed. In that case, the client receives `304` and keeps using the stale link.

An entity-version-based ETag is only safe when that version changes every time any component of the representation changes. If links depend on dynamic policies, include the policy version or representation variant in the validator, or compute the ETag from the serialized representation content.

## Using ETag based on resource version

For public representations with stable links, the resource or catalog version can serve as an effective validator. Spring MVC supports `ETag` on `ResponseEntity` and handles conditional GETs:

~~~java
import java.time.Duration;
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PublicProductController {

    private final ProductService productService;
    private final ProductModelAssembler assembler;

    PublicProductController(
            ProductService productService,
            ProductModelAssembler assembler) {
        this.productService = productService;
        this.assembler = assembler;
    }

    @GetMapping(
        value = "/public/products/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
    )
    ResponseEntity<EntityModel<ProductRepresentation>> one(
            @PathVariable UUID id) {

        Product product = productService.findPublicProduct(id);
        EntityModel<ProductRepresentation> model = assembler.toModel(product);

        String etag = "\"" + product.getRepresentationVersion() + "\"";

        return ResponseEntity.ok()
            .cacheControl(
                CacheControl.maxAge(Duration.ofMinutes(2)).cachePublic())
            .eTag(etag)
            .varyBy(HttpHeaders.ACCEPT)
            .body(model);
    }
}
~~~

The example assumes `representationVersion` increments whenever product data or any of its public links change. When the client sends the current ETag back in `If-None-Match`, Spring MVC can return `304 Not Modified` without sending a body. If the version does not cover link changes, use a different validator.

The ETag here is wrapped in double quotes following HTTP syntax. For representations that can vary by language, media type, or user, the ETag must accurately identify the variant being returned.

## Using ShallowEtagHeaderFilter for serialized HAL bodies

If a representation has many links computed per request, manually constructing an ETag from entity versions can easily miss components. With Spring MVC, `ShallowEtagHeaderFilter` can generate an ETag from the response content after the converter has serialized HAL.

Example of registering the filter in Spring Boot:

~~~java
import jakarta.servlet.DispatcherType;

import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.filter.ShallowEtagHeaderFilter;

@Configuration
class EtagFilterConfiguration {

    @Bean
    FilterRegistrationBean<ShallowEtagHeaderFilter> orderEtagFilter() {
        FilterRegistrationBean<ShallowEtagHeaderFilter> registration =
            new FilterRegistrationBean<>(new ShallowEtagHeaderFilter());

        registration.addUrlPatterns("/orders/*");
        registration.setDispatcherTypes(
            DispatcherType.REQUEST,
            DispatcherType.ASYNC
        );

        return registration;
    }
}
~~~

The filter reads the serialized body and computes an ETag from that content. Because the body includes `_links`, two users receiving different links will get different ETags. Combined with `Cache-Control: private, no-cache`, the browser can store the response but must revalidate before reusing it.

Shallow ETags save bandwidth, not the cost of building representations or serializing JSON, because the server still has to construct the full body to compute the hash. If you can accurately derive a validator from data and policy versions before serialization, checking it in the controller usually saves more CPU.

Do not use this filter for streaming responses or very large responses that need to be sent incrementally without buffering the entire content. The filter needs to buffer the response content to compute the ETag.

## Conditional GET and 304 responses

A typical conditional GET flow:

1. The client sends a GET to the resource URI.
2. The server returns `200 OK`, the HAL body, `ETag`, and `Cache-Control`.
3. The client stores the representation along with the ETag.
4. When reloading is needed, the client sends `If-None-Match` with the stored ETag.
5. The server compares the validator against the current representation.
6. If unchanged, the server returns `304 Not Modified` with no body; the client continues using the cached body.
7. If changed, the server returns `200 OK` with the new representation and new ETag.

Example request:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.com
Accept: application/hal+json
If-None-Match: "order-42-v7"
~~~

Response when the representation has not changed:

~~~http
HTTP/1.1 304 Not Modified
ETag: "order-42-v7"
Cache-Control: private, no-cache
Vary: Accept
~~~

A `304` response contains no body. The client uses the previously stored representation. If the server forgets to change the ETag when the `cancel` relation disappears or an href changes, the client may keep using the stale link.

## Last-Modified and If-Modified-Since

Spring MVC also supports modification-time validators:

~~~java
return ResponseEntity.ok()
    .lastModified(product.getUpdatedAt().toEpochMilli())
    .cacheControl(CacheControl.maxAge(Duration.ofMinutes(1)))
    .body(model);
~~~

The client can send `If-Modified-Since` on the next request. A time-based validator is suitable when the update timestamp accurately represents every change in the representation.

With hypermedia, `updatedAt` or the corresponding timestamp must be updated when links change. If permissions or links are computed per user while the entity itself does not change, the entity's `Last-Modified` is insufficient to identify the representation. An ETag is usually a better fit in that case.

HTTP timestamps have one-second resolution. Multiple changes occurring within the same second can be hard to distinguish with Last-Modified; ETag avoids depending on time resolution.

## Vary when responses have multiple variants

Caches typically use the URI and method to determine which responses can be reused. The `Vary` header adds the request headers that must be evaluated when selecting a variant.

For HATEOAS APIs, headers that can alter the representation include:

| Request header | When should it be included in Vary? |
| --- | --- |
| `Accept` | The server returns HAL, HAL-FORMS, or another media type depending on content negotiation |
| `Accept-Language` | `title`, affordance labels, or content are localized |
| `Accept-Encoding` | Infrastructure returns content-encoded variants and caches need to distinguish them |
| `Origin` | CORS responses vary by allowed origin |

Example:

~~~java
return ResponseEntity.ok()
    .cacheControl(CacheControl.maxAge(Duration.ofMinutes(1)).cachePublic())
    .varyBy(
        HttpHeaders.ACCEPT,
        HttpHeaders.ACCEPT_LANGUAGE
    )
    .body(model);
~~~

If the server generates link titles in the user's language, omitting `Vary: Accept-Language` could cause a cache to return a Vietnamese title for an English request or vice versa.

Do not add every header to `Vary` out of habit. Each header creates additional cache variants and can reduce the cache hit ratio. Include only the headers that actually affect the representation.

## Vary does not replace authorization

If the body varies by token, tenant, or login cookie, you cannot simply add `Vary` and let shared caches store responses freely.

- `Vary: Authorization` helps distinguish requests by the Authorization header value when caches support and honor Vary.
- However, Vary does not grant access permissions and does not by itself allow shared caches to store responses containing Authorization.
- `private` prevents shared caches from storing the response.
- `no-store` instructs both private and shared caches not to store the response.

For responses containing user-specific data or links representing permissions, prefer `private` or `no-store` depending on sensitivity. Only use `public` or `s-maxage` when you have verified that the representation is safe to share across users.

## Stale links and changing resource state

A link in a representation is navigation information at the moment the server built the response. It is not an immutable license to perform an action in the future.

For example:

- The response at 10:00 contains a `cancel` link because the order is PENDING.
- Another task transitions the order to SHIPPED at 10:01.
- The browser keeps the cached response until 10:02.
- The user clicks the `cancel` link at 10:01:30.

The cancellation endpoint must re-check state and permissions. It can return `409 Conflict` or an appropriate business error. The client should then reload the resource to obtain the updated representation and links.

A cache policy only narrows the window during which a client sees a stale link; it cannot completely eliminate the race condition between displaying the link and sending the request.

For sensitive actions or rapidly changing state, use `no-store` or `private, no-cache` with a validator reflecting the links. The endpoint must still validate permissions at execution time.

## Pagination links can also become stale

A collection response may contain:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders?page=1&size=20"
    },
    "prev": {
      "href": "/orders?page=0&size=20"
    },
    "next": {
      "href": "/orders?page=2&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 95,
    "totalPages": 5,
    "number": 1
  }
}
~~~

If new orders are inserted or records are deleted, the next link and metadata can change. Caching a page for too long can cause clients to navigate using stale pagination.

For volatile collections:

- Use a short freshness lifetime.
- Use an ETag covering page data, page metadata, and navigation links.
- Consider cursor pagination if offsets shift easily when data changes.
- Handle expired cursors or invalid pages with understandable error responses.
- After receiving an error from a stale link, the client can return to the collection entry point and rediscover.

Caching the response of the first page does not automatically cache subsequent pages. Each href followed is a separate request, and its response has its own cache policy.

## Resource changes and invalidation

HTTP caches have invalidation rules when receiving certain state-changing requests such as POST, PUT, or DELETE. However, updating a resource does not automatically purge every other response that contains links or data related to that resource.

According to RFC 9111, when a cache receives a non-error response to an unsafe method, it must invalidate the target URI of the request. The cache may also invalidate URIs in the Location or Content-Location headers if they share the same origin. This rule does not automatically discover all hrefs inside a HAL body, does not delete all related collection/search responses, and does not affect other caches that did not route that request.

For example, updating `/orders/42` can affect:

- Item representation `/orders/42`.
- Collection `/orders`.
- Search results `/orders/search/by-status`.
- Dashboards containing order counts.
- Customer resources with embedded orders.

An HTTP cache does not necessarily know all related URIs. You may need:

- Short TTLs for collections and search results.
- ETags for client revalidation.
- CDN purges or surrogate keys by resource group.
- Event-driven invalidation in the application cache.
- Versioned or namespaced cache keys to replace a group of entries quickly.

Do not assume `Cache-Control: no-cache` automatically deletes old copies the moment data changes. It requires revalidation before reuse; the server must still return the proper validator and updated representation.

## Application cache: cache data, build links per request

Spring Cache can cache query data to reduce database load. For HATEOAS representations with permission-based links, the safe pattern is usually to cache a DTO/domain snapshot and build links on each request:

To enable caching annotations, register @EnableCaching in your application configuration:

~~~java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class ApplicationCacheConfiguration {
}
~~~

`@EnableCaching` enables interception of caching annotations; the application still needs an appropriate `CacheManager` and cache provider, such as Caffeine or Redis. Spring Boot can auto-configure one when the corresponding cache dependency is added, or the application can declare a custom `CacheManager` bean.

~~~java
import java.util.UUID;

import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
class OrderQueryService {

    private final OrderRepository orderRepository;

    OrderQueryService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Cacheable(
        cacheNames = "order-snapshots",
        key = "#p0.toString() + ':' + #p1.toString()"
    )
    OrderSnapshot findSnapshot(UUID tenantId, UUID orderId) {
        return orderRepository.findSnapshotByTenantIdAndId(
            tenantId, orderId);
    }
}
~~~

The cache key includes the tenant ID so data is never shared across tenants. The `#p0` and `#p1` expressions reference the first two parameters, avoiding reliance on the compiler preserving Java parameter names. During the request, the assembler still receives the current Authentication and creates links matching permissions:

~~~java
OrderSnapshot snapshot =
    orderQueryService.findSnapshot(currentTenantId, orderId);

EntityModel<OrderRepresentation> model =
    orderModelAssembler.toModel(snapshot, authentication);
~~~

`OrderSnapshot` is a read-only data DTO; it does not retain links generated from a previous request. This prevents a representation containing user A's `cancel` link from being returned to user B.

If you decide to cache the representation directly, the cache key must include every factor that makes representations differ, such as tenant, locale, policy version, and permission groups. That is a complex design; caching raw data and building links per request is usually much easier to control.

## Evicting the application cache on updates

When an order changes, you need to update or remove its snapshot from the application cache:

~~~java
import java.util.UUID;

import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCommandService {

    private final OrderRepository orderRepository;

    OrderCommandService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional
    @CacheEvict(
        cacheNames = "order-snapshots",
        key = "#p0.toString() + ':' + #p1.toString()"
    )
    void updateStatus(UUID tenantId, UUID orderId, OrderStatus status) {
        Order order = orderRepository.findByIdAndTenantId(orderId, tenantId)
            .orElseThrow();

        order.changeStatus(status);
    }
}
~~~

`@CacheEvict` removes the entry from Spring Cache after the method executes according to the cache advice configuration. With transactions and distributed caches, choose an appropriate commit/evict ordering to prevent the cache from being repopulated with uncommitted data. You can use post-commit events or an outbox pattern when reliable synchronized invalidation is required.

Evicting the application cache does not automatically purge browser caches or CDNs. Both cache layers require separate invalidation strategies.

## Do not cache action links as immutable data

Relations may remain stable over long periods, but whether a relation appears in a representation can change based on:

- Domain state.
- Principal scope or role.
- Tenant and resource ownership.
- Business validity window.
- Availability of dependent services.
- Feature flags or API versions.

For example, the `approve` relation may exist in the representation while an order is awaiting approval and disappear after approval. The href may still point to the same URI, but the ability to perform the action has changed.

Do not set a long TTL on responses containing dynamic affordances if the server lacks a validator covering those conditions. For dynamic permissions, build links according to the current Authentication and choose a cache policy suited to sensitivity.

## Caching and HAL-FORMS affordances

HAL-FORMS can describe templates for operations, HTTP methods, content types, and input properties. That metadata also resides inside the representation and is governed by the same HTTP cache policy.

If a `cancel` form only appears while an order is PENDING, a cached stale response may keep displaying that template after the order transitions state. The server must still re-validate conditions when receiving the POST.

If an affordance contains fields that depend on permissions or state, the validator must reflect those changes. For forms containing sensitive data or temporary tokens, avoid caching responses for long or use `no-store`.

## Testing Cache-Control and ETag with MockMvc

A test for a public endpoint can verify headers and conditional GET:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.hamcrest.Matchers.allOf;
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MvcResult;

@Test
void returnsCacheHeadersAndSupportsConditionalGet() throws Exception {
    MvcResult firstResponse = mockMvc.perform(
            get("/public/products/{id}", PRODUCT_ID)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(header().string(
            HttpHeaders.CACHE_CONTROL,
            containsString("public")))
        .andExpect(header().string(
            HttpHeaders.VARY,
            containsString(HttpHeaders.ACCEPT)))
        .andExpect(header().exists(HttpHeaders.ETAG))
        .andReturn();

    String etag = firstResponse.getResponse()
        .getHeader(HttpHeaders.ETAG);

    mockMvc.perform(
            get("/public/products/{id}", PRODUCT_ID)
                .accept(MediaTypes.HAL_JSON)
                .header(HttpHeaders.IF_NONE_MATCH, etag))
        .andExpect(status().isNotModified());
}
~~~

The test assumes the ETag is generated from the representation version and Spring MVC handles conditional GET. If using `ShallowEtagHeaderFilter`, ensure the filter is registered in the test context and the response does not carry `no-store`, because the filter does not compute ETags for responses forbidden from storage.

## Testing that links and ETag change together with the representation

For state-dependent links, verify that the ETag changes when the link disappears. If using `ShallowEtagHeaderFilter`, the hash is computed over the serialized HAL body:

~~~java
@Test
void changesEtagWhenAvailableActionsChange() throws Exception {
    MvcResult pending = mockMvc.perform(
            get("/orders/{id}", ORDER_ID)
                .with(readAndCancelScopes())
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.cancel").exists())
        .andReturn();

    String pendingEtag = pending.getResponse()
        .getHeader(HttpHeaders.ETAG);

    orderTestFixture.markAsShipped(ORDER_ID);

    MvcResult shipped = mockMvc.perform(
            get("/orders/{id}", ORDER_ID)
                .with(readAndCancelScopes())
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.cancel").doesNotExist())
        .andReturn();

    String shippedEtag = shipped.getResponse()
        .getHeader(HttpHeaders.ETAG);

    assertThat(shippedEtag).isNotEqualTo(pendingEtag);
}
~~~

`readAndCancelScopes()` and `orderTestFixture` are test suite helpers. The test must execute the second request after the data has been updated and the transaction has committed. If the ETag does not change even though the body's links changed, caches may serve the stale representation when the client sends `If-None-Match`.

If the response uses `no-store`, the Shallow ETag filter does not generate an ETag by default. In that case, the test focuses on verifying `Cache-Control: no-store` and that links change with state.

## Testing that personalized responses are not shared by caches

For user-specific responses, tests should verify both the cache policy and the links:

~~~java
@Test
void marksPersonalizedOrderRepresentationAsPrivateAndNoCache()
        throws Exception {

    mockMvc.perform(
            get("/orders/{id}", ORDER_ID)
                .with(readOnlyPrincipal())
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(header().string(
            HttpHeaders.CACHE_CONTROL,
            allOf(
                containsString("private"),
                containsString("no-cache"))))
        .andExpect(jsonPath("$._links.cancel").doesNotExist());
}
~~~

Tests should verify that a user with cancel permission receives the representation with the link, while a read-only user does not. Do not check headers alone; inspect the body to catch leaked links caused by an application cache using the wrong key.

## Common pitfalls

- **Caching representations with user-specific links under a shared key:** one user can receive links generated from another user's permissions.
- **Using `public` on responses with Authorization:** shared caches may store personal content if the directive permits it.
- **Assuming `private` partitions caches by account:** private only prevents shared caching; it does not guarantee the browser cache separates different sign-ins.
- **Confusing `no-cache` with `no-store`:** no-cache still allows storage and requires revalidation.
- **Basing ETag solely on entity version:** relations or hrefs change while the ETag stays the same.
- **Caching action links for too long:** clients see affordances that have already expired.
- **Missing Vary:** caches return HAL instead of HAL-FORMS or serve the wrong language labels.
- **Assuming Vary is authorization:** Vary does not check permissions and does not by itself permit shared caching.
- **Forgetting collection/search caches:** updating an item can make related representations stale.
- **Using ShallowEtagHeaderFilter for streaming:** the filter must buffer the body and only saves bandwidth.
- **Evicting only Spring Cache:** browsers/CDNs may still hold stale responses.
- **Using links as the final permission check:** endpoints must re-verify scope, tenant, and state when handling requests.

## Link caching design checklist

| Question | Decision needed |
| --- | --- |
| Is the representation identical for all users? | If not, avoid shared caching and consider `private` or `no-store` |
| Do links depend on permissions or state? | Short TTL, revalidation, or no-store |
| Does the ETag cover links and embedded resources? | Ensure the validator changes whenever any part of the body changes |
| Are there multiple media types or languages? | Set `Vary` for request headers that affect the representation |
| Does the collection change frequently? | Short TTL, ETag, and an appropriate pagination strategy |
| Which URIs are affected by a resource update? | Plan invalidation for item, collection, search, and dashboard endpoints |
| Are you using `@Cacheable`? | Cache DTOs/data by tenant; build links per request |
| Can an action become invalid after a link is issued? | Re-verify authorization and business state at the endpoint |

Caching links in Spring HATEOAS means caching representations that contain hypermedia. Choose `Cache-Control` according to the representation's visibility and volatility, use `ETag` or `Last-Modified` for revalidation, and ensure validators reflect links rather than entity data alone. For personalized links, caching pure data at the application layer and assembling links per request is usually easier to control. Whether a response is fresh or stale, endpoints must still verify permissions and business state when the client performs an action.

## References

- [Spring Framework – HTTP Caching in Spring MVC](https://docs.spring.io/spring/reference/web/webmvc/mvc-caching.html)
- [Spring Framework API – CacheControl](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/CacheControl.html)
- [Spring Framework – Shallow ETag Filter](https://docs.spring.io/spring/reference/7.1/web/webmvc/filters.html)
- [Spring Framework – Declarative Annotation-based Caching](https://docs.spring.io/spring/reference/integration/cache/annotations.html)
- [Spring HATEOAS – Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
