# Pagination caching in Spring HATEOAS

Paginated APIs are frequently called repeatedly with the same filters, sort order, and page number. If every request queries the database, builds DTOs, constructs hypermedia links, and serializes HAL from scratch, large collections can generate significant load. Caching helps reduce this cost, but caching paginated responses must be designed carefully because every page is a slice of the same collection and can shift when records are added, updated, or deleted.

In Spring HATEOAS, a page response does not only contain items. It also contains page metadata, self/next/prev links, filter and sort context, and possibly links dependent on user permissions. Therefore, caching must accurately distinguish each query and must never reuse representations containing another user's links or data. This lesson covers caching paginated data at the application layer, using HTTP caching with ETag and Cache-Control, managing invalidation, handling stale links, and testing critical cases.

## 1. Why cache pagination?

Suppose the endpoint GET /orders supports page, size, sort, and a status filter. An admin screen may load the first page repeatedly as users navigate back, refresh, or open the same list in multiple tabs. Identical requests may produce the same results over a short period.

Without caching, every request may perform:

1. Access permission and tenant scope checks.
2. Filtering and sorting queries.
3. Counting total records to build page metadata.
4. Mapping entities to DTOs.
5. Generating links for the collection and each item.
6. Serializing PagedModel into HAL JSON.

Well-placed caching reduces repeated queries, lowers serialization CPU, and improves latency. However, paginated data is sensitive to collection mutations: adding a new order can push the last item on page 0 onto page 1, changing both pages and their associated metadata.

## 2. Distinguishing application cache and HTTP cache

Two caching layers are commonly encountered:

| Cache layer | What is cached? | Where does it live? | Example |
| --- | --- | --- | --- |
| Application cache | Query results or DTOs for a page | Inside the service, Caffeine, Redis, or another cache provider | Page<OrderSummary> for tenant A, status PENDING, page 0. |
| HTTP cache | HTTP representation with validators and freshness metadata | Browser, reverse proxy, or CDN according to policy | HAL response for URI /orders?page=0&size=20. |

Application caching reduces server-side work before building the response. HTTP caching can avoid requests to the origin while a response remains fresh; conditional requests allow clients to receive 304 Not Modified when content has not changed.

Both layers can be used together. For example, an application cache holds Page<OrderSummary>, the controller builds PagedModel and links for the current request, and the HTTP layer returns ETag and Cache-Control. Do not assume caching a complete PagedModel is always best; the representation may contain absolute URIs, user-dependent links, or request-specific metadata.

## 3. Cache keys must fully identify a page

The cache key is the most critical requirement. Two requests may share a cache entry only if they share the exact same data scope and result presentation.

For a paginated endpoint, the key typically needs to include:

- Page number.
- Page size.
- Sort fields, directions, and precedence order.
- All filters affecting the result.
- Tenant or principal data scope if data is partitioned.
- Locale if returned content depends on language.
- Version/profile if the representation varies by version.

For example, these two requests must never share a cache entry:

~~~http
GET /orders?status=PENDING&page=0&size=20&sort=createdAt,desc
GET /orders?status=SHIPPED&page=0&size=20&sort=createdAt,desc
~~~

They have the same page and size but different datasets. Similarly, page 0 vs. page 1, size 20 vs. size 50, or sort ASC vs. DESC all require distinct keys.

With HTTP caching, the full URI including the query string is typically part of the cache key. With application caching, you must construct the key yourself or use a KeyGenerator to avoid omitting filters or tenant scope.

## 4. Canonicalizing sort and filters before building keys

Two requests can have identical semantics while ordering query parameters differently. For example:

~~~http
GET /orders?status=PENDING&customerId=c-7&page=0
GET /orders?customerId=c-7&page=0&status=PENDING
~~~

HTTP caches may treat two distinct URIs as two different cache keys. This is not a correctness bug, though it can reduce cache hit rates. Application caches can normalize filters into a key object with fixed fields.

Sort criteria must also be canonicalized in their actual priority order. Do not arbitrarily reorder the list of sort orders because:

~~~text
sort=createdAt,desc&sort=id,asc
~~~

is not equivalent to the reverse priority order.

Normalize default values before creating keys. For example, a request omitting size and a request passing size equal to the default can be treated as the same query if the resolver applies the exact same page size. Do not normalize before applying pageable policies, because default and maximum sizes can change the result.

## 5. Caching page results at the service layer

A common approach is caching Page<DTO> or an immutable data structure at the service layer. The controller continues assembling PagedModel per request.

Example:

~~~java
@Service
class OrderQueryService {

    private final OrderRepository repository;

    OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
            cacheNames = "orderPages",
            key = "#tenantId + ':' + #status + ':' + #pageable.pageNumber + ':' + #pageable.pageSize + ':' + #pageable.sort"
    )
    Page<OrderSummary> findPage(
            UUID tenantId,
            OrderStatus status,
            Pageable pageable) {

        return repository.findSummaries(tenantId, status, pageable);
    }
}
~~~

The example uses a string key to illustrate the components. When many filters exist, create a dedicated key object or custom KeyGenerator to avoid long SpEL expressions and ensure consistent canonicalization. Sort must be represented in priority order rather than taking only the first sort property.

Enable caching annotations:

~~~java
@Configuration
@EnableCaching
class CacheConfiguration {
}
~~~

The application also needs a configured cache provider such as Caffeine or Redis. Do not use a default in-memory cache in production without defining capacity limits, TTL, serialization, and an eviction strategy.

## 6. Never omit tenant and authorization scope from cache keys

If the same URI can return different data depending on tenant or user, the cache key must separate those scopes. For instance, tenant A and tenant B both request page 0 with status PENDING; their results must never be shared.

Never take tenantId directly from a client-supplied query parameter and trust it. The server must resolve the tenant from the principal or authorization context, then pass the authenticated tenant into both the query and the cache key.

If query data within the same tenant is further restricted by user or permission group, the key must also include the corresponding user ID/security scope. For instance, you can extend the key to tenantId + principalId + filter + pageable. You do not need principalId if everyone within the tenant genuinely receives the same dataset; include in the key only the factors that make cached results differ.

For representations containing permission-dependent links, take even greater care. Two users may read the same data while having different action permissions, causing one to see a cancel link while the other does not. Sharing a cached PagedModel can leak action links or mistakenly hide links.

Safe options:

- Cache page data already scoped to the tenant and read permissions.
- Build links/affordances for the request's principal after retrieving cached data.
- Cache representations separately per security scope if truly needed.
- Use Cache-Control private or no-store for personalized responses.

Never use shared/public caches for responses containing private data or user-dependent action links.

## 7. Building PagedModel after retrieving a page from cache

Spring HATEOAS can use PagedResourcesAssembler to convert a Spring Data Page into a PagedModel. This keeps page metadata and pagination links consistent.

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderQueryService queryService;
    private final OrderSummaryAssembler assembler;
    private final PagedResourcesAssembler<OrderSummary> pagedAssembler;
    private final TenantProvider tenantProvider;

    @GetMapping
    PagedModel<EntityModel<OrderSummary>> all(
            @RequestParam(required = false) OrderStatus status,
            Pageable pageable) {

        UUID tenantId = tenantProvider.currentTenantId();
        Page<OrderSummary> page =
                queryService.findPage(tenantId, status, pageable);

        return pagedAssembler.toModel(page, assembler);
    }
}
~~~

The example uses TenantProvider to obtain the tenant from the security context or an authenticated TenantContext. Never accept an arbitrary tenantId from a query parameter and use it as the query or cache key scope.

The assembler builds item models and links based on the current request. As a result, the cache holds stable data while self/next/prev links are regenerated from the current mapping and request context.

## 8. When should you cache the entire HAL representation?

Caching the entire HAL response can be worthwhile when the representation is public, identical for all clients, and expensive to serialize. However, it brings several factors to consider:

- Self links may embed the request's host, scheme, or context path.
- Pagination links may carry filters, sorts, and query parameters.
- Affordances may vary by role or business state.
- Association links may depend on configuration or permissions.
- Content negotiation may produce different HAL and JSON representations.
- Locale or profile may alter the payload.

If you cache the whole PagedModel, the cache key must capture every factor that changes the response. Otherwise, a response generated for an earlier request could contain the wrong host, query, permissions, or media type in its links.

For personalized APIs, prefer caching page data and building hypermedia controls per request. If you still cache complete representations, partition the cache by security scope and test responses across different principals.

## 9. HTTP Cache-Control for paginated responses

Cache-Control defines where a response may be stored and when it must be revalidated.

| Directive | Meaning | Use case |
| --- | --- | --- |
| public | Shared caches may store the response if other conditions allow. | Public collections identical for everyone. |
| private | Only private caches such as browsers may store the response. | Data scoped to an authenticated user. |
| max-age=N | Response is considered fresh for N seconds. | Data that tolerates short update delays. |
| s-maxage=N | Freshness lifetime for shared caches. | CDNs/reverse proxies with separate policies. |
| no-cache | May be stored, but must revalidate before reuse. | Data requiring validator checks every time. |
| no-store | Must not be stored. | Sensitive data or responses that must not be cached. |
| must-revalidate | Once expired, caches must revalidate before reuse. | Must not serve stale responses arbitrarily. |

no-cache does not mean do not store; it requires revalidation before reuse. no-store is what forbids storing the response.

Example public response:

~~~http
Cache-Control: public, max-age=30, s-maxage=60
~~~

Example private response requiring revalidation:

~~~http
Cache-Control: private, no-cache
~~~

Example sensitive response:

~~~http
Cache-Control: no-store
~~~

Choose freshness based on how rapidly the data changes and business requirements. A public report page can be cached longer than an actively updated order list.

## 10. Vary and content negotiation

If the same URI can return HAL or another representation depending on the Accept header, caches must distinguish those variants. The response should include:

~~~http
Vary: Accept
~~~

If the payload depends on language, Vary: Accept-Language may be required. If the representation depends on a version header such as X-API-Version, caches must distinguish that header as well, usually through Vary or dedicated cache key configuration.

Do not add Vary for every header mechanically, as that reduces cache hit rates. Declare only the request headers that genuinely affect the representation.

For responses personalized by Authorization, prefer Cache-Control private or no-store. Do not assume adding Vary: Authorization alone suffices to protect every shared cache; follow HTTP caching semantics and proxy/CDN behavior.

## 11. ETag per page

ETag is a validator identifying a version of a representation. The client stores the received ETag and sends it back in If-None-Match when requesting the same resource. If the representation has not changed, the server can return 304 Not Modified without resending the body.

With pagination, each query URI is a distinct representation. The ETag of:

~~~text
/orders?page=0&size=20&sort=createdAt,desc
~~~

must not be reused for:

~~~text
/orders?page=1&size=20&sort=createdAt,desc
~~~

The ETag must reflect the content and metadata of the corresponding page. If the response includes absolute links, embedded data, page totals, or permission-based affordances, those elements can alter the representation and must be included in the validator.

A strong ETag typically identifies exact representation bytes; a weak ETag can be used when only semantic equivalence is needed. Never generate ETags from an unstable Object.hashCode() or from the page number alone. Use a digest of the serialized representation or a reliable collection revision/version.

## 12. Conditional GET and 304 Not Modified

Conditional GET flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Spring MVC API
    participant D as Data source/cache
    C->>S: GET /orders?page=0
    S->>D: Fetch page data and revision
    D-->>S: Page + revision
    S-->>C: 200 HAL + ETag
    Note over C: Store response and ETag
    C->>S: GET /orders?page=0 + If-None-Match
    S->>D: Check current revision
    D-->>S: Revision unchanged
    S-->>C: 304 Not Modified
    Note over C: Reuse cached body
~~~

When the ETag is still valid, the server returns 304 and the client uses its stored body. A 304 response does not resend the PagedModel. If page data changes, the server returns 200 with the new representation and ETag.

For conditional GETs to save database cost, the server must determine the validator before loading the entire page. If the ETag is only computed after querying and serializing the entire response, the client still saves bandwidth, but the server has not avoided the full work.

## 13. Using ShallowEtagHeaderFilter

Spring Framework provides ShallowEtagHeaderFilter to compute ETags from response content and support conditional GETs. It is a quick way to add validators to MVC responses without implementing custom hashing logic.

The filter reads the rendered response content and computes an ETag. Consequently, it reduces bandwidth when clients receive 304, but the controller, service, and serialization may already have executed before the filter determines the response is unchanged. For paginated endpoints with expensive queries, a pre-body validator based on revision/version can be more efficient.

Example filter registration:

~~~java
@Bean
FilterRegistrationBean<ShallowEtagHeaderFilter> shallowEtagFilter() {
    FilterRegistrationBean<ShallowEtagHeaderFilter> registration =
            new FilterRegistrationBean<>(new ShallowEtagHeaderFilter());
    registration.addUrlPatterns("/orders/*");
    return registration;
}
~~~

Verify your actual configuration to ensure the filter is registered exactly once and does not conflict with other filters. If using the filter for large responses, consider the cost of buffering the response body.

## 14. Last-Modified and collection revisions

Last-Modified is a validator based on modification time. For an item resource, an updatedAt field may work well. For a collection page, taking only the maximum updatedAt among items currently on that page can be wrong:

- A deleted item is no longer present to contribute its modification time.
- A newly inserted item can shift another item onto the page.
- A filter or association change can alter the result.
- Page totals can change even if items on the page stay the same.

Therefore, paginated pages usually need a collection revision or a timestamp reflecting every change that can affect the query. For instance, a tenant can maintain an orderCatalogVersion that increments after every related create/update/delete operation.

When computing Last-Modified, ensure appropriate time resolution. HTTP dates typically have one-second resolution; multiple changes within the same second can make the validator unable to distinguish them. ETag is usually a better fit when multiple consecutive versions must be distinguished accurately.

## 15. Invalidation when the collection changes

Pagination caches easily become stale after write operations:

| Change | Potentially affected cache entries |
| --- | --- |
| Create order | First page, subsequent pages due to item shifting, totalElements, and totalPages. |
| Delete order | Pages at and after the deleted item's position, page totals. |
| Change status | Pages for both the old and new status filters. |
| Change customer/tenant association | Pages filtered by the affected customer or tenant. |
| Change sort fields | Ordering and page boundaries may change. |
| Change permissions | Representations with permission-dependent links/affordances. |

A simple strategy is evicting the entire orderPages cache after a successful mutation:

~~~java
@CacheEvict(cacheNames = "orderPages", allEntries = true)
public void updateOrder(UUID orderId, UpdateOrderCommand command) {
    // Perform the update.
}
~~~

This approach is easy to keep correct, though it can discard many cache entries. In larger systems, you can use tenant-scoped keys, tag invalidation, generation versions, or separate cache regions per query group.

For methods without an enclosing transaction, @CacheEvict runs by default after the method completes successfully. If the method runs inside a transaction and must stay strictly synchronized with commit, coordinate invalidation in the after-commit phase using transaction synchronization or domain events:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void onOrderChanged(OrderChanged event) {
    cacheManager.getCache("orderPages").clear();
}
~~~

If a cache is evicted before commit and the transaction rolls back, the cache hit rate drops while data remains correct; if a cache is populated with uncommitted data, there is a risk of exposing unconfirmed state. With distributed caches, after-commit events must be delivered reliably to the cache provider.

## 16. Using generation versions to avoid scanning all page keys

Another strategy is embedding a collection generation in the cache key. Whenever related data changes, increment the collection/tenant generation. Each page key includes the current generation:

~~~text
orders:tenant-A:generation-42:status-PENDING:page-0:size-20:sort-createdAt-desc
~~~

After a mutation, the generation increments to 43. New requests use the new key and stop reading entries from generation 42. Stale entries are cleaned up when their TTL expires or cache eviction occurs.

The benefit is avoiding the need to locate and delete every page/filter/sort combination. In return, the generation must be updated consistently and must not be cached so long that clients read an old generation. Across multiple nodes, the generation must be stored in a shared location such as a database or Redis.

## 17. Offset pagination and stale page risks

Offset pagination slices a collection by position. When a new item is added at the beginning of the list, items on all subsequent pages can shift. Caching page 1 before an insert may contain an item that moved to page 2 after the insert.

This is why long TTLs do not suit frequently changing collections. Choose a TTL based on update frequency and tolerance for stale data. For collections needing strong consistency, invalidate immediately upon mutation commit or use version/revision numbers to detect changes.

Keyset/cursor pagination reduces some positional shifting issues by resuming from the last sort key, though cache keys must still include the cursor, sort, and filters. Cursors may also expire or become invalid when data changes depending on API semantics.

## 18. Pagination links can also become stale

PagedModel contains self, first, prev, next, and last links. If an entire PagedModel is cached for a long time, those links may no longer reflect the current collection:

- The last page may have changed after items were added or removed.
- The next link may point to a page that no longer exists.
- Filter/sort context may be outdated.
- Absolute host or context path may belong to an earlier request.
- Action links may no longer be valid because state or permissions changed.

Caching page data and assembling PagedModel per request reduces request/host link risks. Even so, page content can still be stale and pagination metadata can still become outdated. When high consistency is needed, bind page results to a collection revision and verify the revision before using a cached entry.

Never share cached affordances or permission-based action links across multiple principals. If links are generated from policies, recompute them per request or partition the cache by authenticated security scope.

## 19. Caching error responses and empty pages

Not all responses should be cached identically:

- Empty collections may be cached briefly if results rarely change.
- A page index past the last page may return an empty page or an error per contract; keep behavior consistent and test it.
- 401/403 must never be cached globally like successful responses.
- 404 may be cached per HTTP semantics, though watch out if the resource is created immediately afterward.
- 5xx and timeouts generally should not remain in application caches for long.

For empty pages resulting from a filter matching no records, the key must still include the filter. Never use a single shared empty-cache entry across all queries. When a new record is created matching that filter, the stale empty cache must be invalidated or expire.

## 20. Testing cache keys at the service layer

Application cache tests should verify that identical requests reuse the cache, while changing a significant parameter produces a distinct entry.

Example test idea:

~~~java
@Test
void cachesSamePageButSeparatesDifferentFilters() {
    service.findPage(tenantA, PENDING, page0);
    service.findPage(tenantA, PENDING, page0);
    service.findPage(tenantA, SHIPPED, page0);

    verify(repository, times(2))
            .findSummaries(any(), any(), any());
}
~~~

The test assumes caching is enabled in the test context and the repository is mocked. Two calls with the same tenant/filter/page query only once; a different filter triggers another query. Add separate tests for page number, size, sort, tenant, and other filters.

If using a KeyGenerator, test keys for two Pageable instances with identical semantics and two Pageable instances with different sort orders. Do not test only cache hits; prove there are no cache collisions across distinct data scopes.

## 21. Testing Cache-Control, ETag, and conditional GET

MockMvc can verify caching headers:

~~~java
mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(header().string(
            HttpHeaders.CACHE_CONTROL,
            containsString("private")))
    .andExpect(header().exists(HttpHeaders.ETAG))
    .andExpect(header().string(
            HttpHeaders.VARY,
            containsString("Accept")));
~~~

After retrieving the ETag from the first response, send a conditional request:

~~~java
MvcResult first = mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andReturn();

String etag = first.getResponse().getHeader(HttpHeaders.ETAG);

mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "20")
        .header(HttpHeaders.IF_NONE_MATCH, etag)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isNotModified());
~~~

The test assumes the controller or filter supports ETag and the response has not changed between the two requests. If ETags are computed from a revision, add a test where a mutation changes the revision and the subsequent request returns 200 with a new ETag.

## 22. Testing cache isolation and authorization

Cache isolation must be tested as a security requirement:

1. Principal A requests a page of data belonging to tenant A.
2. Principal B requests the same URI but belongs to tenant B.
3. Verify B does not receive A's content.
4. If action links depend on role, verify each principal receives links matching policy.
5. Resend requests under a different principal after the cache is warm.

If responses are personalized, Cache-Control header tests must confirm private or no-store per policy. Do not inspect the body alone, because a shared cache could reuse a response for another user even if the first request returned correctly.

## 23. Common pitfalls

**Cache key contains only the page number.** Include size, sort, filters, and tenant/security scope in the key.

**Omitting tenant or principal from the cache key.** Can leak data across tenants or generate links for someone else's permissions.

**Caching an entire PagedModel for too long.** Page metadata and pagination links can become stale; consider caching page data and generating links per request.

**Using ETag from page number alone.** ETag must reflect representation content/metadata or a reliable collection revision.

**Using Last-Modified from the newest item on the page.** Deletes or inserts can alter a page without being detected by timestamps of remaining items.

**Interpreting no-cache as do not store.** no-cache requires revalidation; no-store is what forbids storing the response.

**Missing Vary when representation depends on Accept.** Caches may return HAL or another representation by mistake.

**Invalidating only the first page.** Inserts/deletes can shift items and change total page counts across many pages.

**Evicting cache before transaction commit.** Can create cache state out of sync with committed data; choose the right invalidation timing.

**Using long TTLs as a substitute for invalidation.** TTL only bounds staleness duration; it does not guarantee data stays current within that window.

**Caching 401/403 or 5xx like successful data.** Choose dedicated caching policies for errors and empty responses.

## 24. Practice exercise and completion criteria

Implement caching for the GET /orders endpoint:

1. Create a service returning Page<OrderSummary> and enable Spring Cache.
2. Design a cache key containing tenant, filter, page, size, and sort.
3. Write tests proving identical requests hit the cache and different filters/pages/tenants miss the cache.
4. Use PagedResourcesAssembler to build PagedModel from the cached page.
5. Generate security-sensitive links only for the current principal.
6. Configure Cache-Control private or no-store for personalized responses.
7. Add ETag or ShallowEtagHeaderFilter and test conditional GETs.
8. Add Vary: Accept if the same URI returns multiple media types.
9. Write mutation tests verifying create/update/delete trigger cache invalidation or advance the generation.
10. Verify inserts/deletes update items, totalElements, totalPages, and next/prev links.
11. Test cache isolation between two tenants and two roles.
12. Evaluate TTL, cache size, eviction, and behavior when the cache provider disconnects.

You have mastered pagination caching when you can uniquely identify a page via its cache key, separate page data from request-dependent hypermedia controls, choose proper HTTP caching directives, use validators for revalidation, invalidate upon collection changes, and verify zero data leakage across tenants or users. Effective caching must preserve accurate semantics for page content, metadata, and the links clients rely on for navigation.

## Official references

- [Spring Framework – Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html)
- [Spring Framework – HTTP Caching](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-caching.html)
- [Spring HATEOAS Reference Documentation – Paged resources](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.paged-resources)
- [Spring Data Commons – Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)
- [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
