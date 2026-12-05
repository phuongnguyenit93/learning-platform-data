# Invalidation on state changes

Caching helps a REST API reduce database queries, representation serialization time, and load on downstream services. However, a representation remains accurate only as long as the data and state it describes have not changed. When an order transitions from PENDING to APPROVED, a cached HAL response may still contain the old status, an expired approve link, or omit the newly available ship link. Therefore, cache design must be paired with an invalidation strategy whenever state changes.

In Spring HATEOAS, both data and hypermedia metadata must be treated as parts of the representation. A single state transition can change fields, link relations, affordances, collection membership, search results, and aggregate resources. Evicting a single cache key is rarely enough.

## Which caches hold the representation?

A GET request can pass through multiple cache layers:

~~~text
Client / browser
      |
      v
CDN / reverse proxy / gateway cache
      |
      v
Spring MVC + Spring HATEOAS
      |
      +---- Spring Cache / application cache
      |
      v
Repository / database
~~~

These layers have different invalidation mechanisms and scopes:

| Cache type | Example | Common invalidation mechanism |
| --- | --- | --- |
| Client-side HTTP cache | Browser caching GET responses | Cache-Control, ETag, Last-Modified, and revalidation. |
| Shared HTTP cache | CDN, reverse proxy, gateway | TTL, purge API, surrogate keys/tags, or revalidation. |
| Application cache | Spring Cache with Caffeine, Redis, or another provider | Evict key, evict entire region, or update value. |
| Data/query cache | Hibernate second-level cache, query result cache | Persistence provider and transaction invalidation mechanisms. |

Spring Cache's @CacheEvict annotation only affects the cache manager configured in the application. It does not automatically remove responses stored in browsers, CDNs, or reverse proxies. Likewise, Cache-Control: no-cache does not call Redis to delete application cache keys. Identify where each representation is cached and assign invalidation responsibility to the appropriate layer.

## Which representations change on a state transition?

Suppose order o-42 transitions from PENDING to APPROVED. Responses depending on that state can include:

| Representation | Potential changes |
| --- | --- |
| /api/orders/o-42 | Status field, updatedAt, ETag, and action links change. |
| /api/orders | Order may change position, change group, or fall out of the current filter. |
| /api/orders?status=PENDING | Order must disappear from the results. |
| /api/orders?status=APPROVED | Order must appear in the results. |
| /api/customers/c-7/orders | Customer statistics or order list changes. |
| /api/dashboard | Counts of pending and approved orders change. |

This is the dependency relationship between domain data and representations. Before choosing cache keys, list the URIs or cache tags affected by each type of state transition.

Not every endpoint needs synchronous purging. A low-priority list may tolerate a few seconds of staleness; an approval screen or financial balance may require immediate revalidation. Policy depends on data sensitivity and business impact.

## Hypermedia can also go stale

Suppose an order is in the PENDING state. The server advertises:

~~~json
{
  "id": "o-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    },
    "approve": {
      "href": "https://shop.example/api/orders/o-42/approval"
    },
    "cancel": {
      "href": "https://shop.example/api/orders/o-42/cancellation"
    }
  }
}
~~~

After the order is approved, the new representation might be:

~~~json
{
  "id": "o-42",
  "status": "APPROVED",
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    },
    "ship": {
      "href": "https://shop.example/api/orders/o-42/shipment"
    }
  }
}
~~~

If a cache keeps serving the old response, the client may display an invalid approve action and fail to discover the new ship action. Hence, Spring HATEOAS cache invalidation must account for _links, _embedded, affordances, and page metadata, not merely DTO fields.

A stale link must never be treated as permission to perform an action. The endpoint must still authenticate, authorize, and verify state at command execution time. If a client follows a stale link, the server can return 409 Conflict when the current state no longer allows that transition.

## How much can HTTP caches invalidate automatically?

HTTP caching has an important rule: when a cache receives a successful response to an unsafe request method (such as POST, PUT, PATCH, or DELETE), the cache must invalidate the target URI of that request per RFC 9111. The cache may also invalidate URIs in Location or Content-Location if they satisfy the same-origin condition.

This rule is useful but limited in scope. If a client calls:

~~~http
POST /api/orders/o-42/approval HTTP/1.1
Host: shop.example
Content-Type: application/json

{"comment":"Reviewed"}
~~~

the cache may invalidate the URI /api/orders/o-42/approval. It does not automatically know that /api/orders/o-42, /api/orders, /api/orders?status=PENDING, and /api/dashboard have also changed. HTTP caches do not understand domain relationships across resources.

Therefore, do not expect a POST to automatically clear every related GET representation. For state-dependent URIs, use one or a combination of:

- Non-cacheable responses or mandatory revalidation for sensitive resources.
- Purging URIs/tags at the CDN or reverse proxy after transaction commit.
- Evicting related application cache keys.
- Using ETag/Last-Modified so clients detect changed representations.
- Using short TTLs as an upper bound on staleness when purges are delayed.

## Choosing a Cache-Control policy

Cache-Control decides whether clients and shared caches may store, reuse, or must revalidate a response:

| Directive | Practical meaning | Common use case |
| --- | --- | --- |
| max-age=60 | Response stays fresh for 60 seconds under the cache freshness model. | Public, infrequently changing data. |
| private | Only private caches may store; shared caches must not reuse this response. | User-dependent representations. |
| no-cache | May be stored, but must revalidate before reuse. | Resources requiring freshness checks on every reuse. |
| no-store | Caches must not store the response. | Sensitive data or responses that must not be stored. |
| must-revalidate | Once stale, caches must revalidate before reuse. | Data that must avoid stale serving per directive rules. |
| s-maxage=30 | Freshness lifetime for shared caches. | Controlling CDN/proxy separately from private caches. |

no-cache is not synonymous with no-store: the response may still be stored, but must be revalidated. Nor does private mean the response never goes stale; it only restricts shared caches. Choose directives based on your data and actual caching topology.

Example of Spring MVC marking a response private and requiring revalidation:

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountController {

    private final AccountService accountService;

    AccountController(AccountService accountService) {
        this.accountService = accountService;
    }

    @GetMapping("/api/account")
    ResponseEntity<AccountModel> account() {
        AccountModel model = accountService.currentAccountModel();

        return ResponseEntity.ok()
                .cacheControl(CacheControl.maxAge(0, TimeUnit.SECONDS)
                        .cachePrivate()
                        .mustRevalidate())
                .body(model);
    }
}
~~~

In the example, AccountService and AccountModel are application-defined types; the service is constructor-injected. Account representations can vary by principal, so the response must not be served from shared caches. max-age=0 makes the response immediately stale and requires revalidation whenever the private cache wants to reuse it. If the data should not be stored on the device, use CacheControl.noStore() instead of only setting private.

## ETag and revalidation after state changes

ETag is a validator identifying a version of a representation. The client stores the response alongside its ETag, then sends If-None-Match on subsequent GET requests. If the representation is unchanged, the server can return 304 Not Modified; if changed, the server returns the new representation and new ETag.

Example response before the order changes state:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: private, no-cache
ETag: "order-o-42-v7"

{
  "id": "o-42",
  "status": "PENDING"
}
~~~

Client revalidates:

~~~http
GET /api/orders/o-42 HTTP/1.1
Host: shop.example
If-None-Match: "order-o-42-v7"
Accept: application/hal+json
~~~

After the order transitions to APPROVED, the validator must change. The server returns 200 OK with the new body and new ETag instead of 304:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
ETag: "order-o-42-v8"

{
  "id": "o-42",
  "status": "APPROVED"
}
~~~

The ETag must change whenever any part of the representation changes. If the ETag is based solely on the order's version while links also depend on route config, user permissions, or other related state, the ETag may fail to fully represent the representation. For personalized representations, ensure validators are generated per variant or disable shared caching.

A simple approach for a strong ETag is hashing the serialized representation bytes. This accurately matches serialized content, though it consumes CPU and detects changes only after building the body. An ETag based on an aggregate version is more efficient if every change affecting the representation increments that version and external dependencies are controlled.

Example controller using an aggregate revision as the ETag:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

import java.util.UUID;

@RestController
class OrderController {

    private final OrderService orderService;
    private final OrderAssembler assembler;

    OrderController(OrderService orderService, OrderAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/api/orders/{id}")
    ResponseEntity<OrderModel> one(@PathVariable UUID id) {
        Order order = orderService.findById(id);
        OrderModel model = assembler.toModel(order);
        String etag = "\"order-" + id + "-v" + order.getVersion() + "\"";

        return ResponseEntity.ok()
                .eTag(etag)
                .body(model);
    }
}
~~~

This example is only accurate when order.getVersion() increments whenever any data or link/affordance in the representation depending on the order changes. If the representation includes information from customer, shipment, or policies with independent versions, combine the dependency validators or hash the complete representation.

Spring MVC can handle conditional requests with ETag/Last-Modified via WebRequest.checkNotModified(...) or equivalent mechanisms. When using it, check the validator before performing expensive body-building work and ensure the validator reflects the exact representation the client receives.

## Spring Cache and key-based invalidation

Application caching can store data or representations to avoid repeated queries and mapping. Example of caching an order by ID:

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

    @Cacheable(cacheNames = "ordersById", key = "#orderId")
    public Order findById(UUID orderId) {
        return orderRepository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
    }
}
~~~

When state changes, evict the corresponding key:

~~~java
import java.util.UUID;

import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCommandServiceWithCacheEvict {

    private final OrderRepository orderRepository;

    OrderCommandServiceWithCacheEvict(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional
    @CacheEvict(cacheNames = "ordersById", key = "#orderId")
    public void approve(UUID orderId) {
        Order order = orderRepository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));
        order.approve();
    }
}
~~~

This illustrates annotation-based eviction on its own. When combined with transactions, verify advisor ordering as noted above; the transactional event example in the next section is another option when you want to bind invalidation to AFTER_COMMIT. Do not declare two classes with the same name in one package.

@CacheEvict defaults to evicting after successful method invocation (beforeInvocation = false). However, if the method runs within a transaction, advisor ordering between cache and transaction aspects can cause eviction to occur before transaction commit. When invalidation must occur strictly after commit, do not rely on default interceptor ordering; use an event listener in the AFTER_COMMIT phase or explicit transaction synchronization.

If a cache stores collection/search results, a single order change can affect multiple keys. You can evict the entire cache region:

~~~java
@CacheEvict(cacheNames = "orderSearch", allEntries = true)
public void invalidateOrderSearchResults() {
}
~~~

The snippet illustrates region eviction; in a real application, invoke it from a separate Spring bean or use CacheManager inside a listener. allEntries = true is simple, but may clear more entries than necessary. In larger systems, tags or dependency indexes make invalidation more targeted.

Note: Spring Cache annotations work via Spring proxies. Calling a @CacheEvict method from another method in the same instance (self-invocation) typically bypasses the proxy, so the annotation will not apply as expected. Separate cache operations into an injected bean or use CacheManager directly.

## Invalidate only after transaction commit

If a cache is evicted before the transaction commits, a concurrent GET request can read the stale database state and repopulate the cache with the old value immediately after eviction. As a result, the transaction commits while the cache still holds the old state.

Safer flow:

1. Command loads the aggregate and validates current state.
2. Command changes state and persists data within a transaction.
3. Transaction commits successfully.
4. Event listener evicts application caches and dispatches HTTP cache purge requests.
5. Subsequent read requests fetch the new state and build the new representation.

Spring supports transactional events:

~~~java
import java.util.UUID;

public record OrderStateChanged(
        UUID orderId,
        UUID customerId) {
}
~~~

Command publishes the event inside the transaction:

~~~java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCommandService {

    private final OrderRepository orderRepository;
    private final ApplicationEventPublisher events;

    OrderCommandService(
            OrderRepository orderRepository,
            ApplicationEventPublisher events) {
        this.orderRepository = orderRepository;
        this.events = events;
    }

    @Transactional
    public void approve(UUID orderId) {
        Order order = orderRepository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.approve();
        events.publishEvent(
                new OrderStateChanged(order.getId(), order.getCustomerId()));
    }
}
~~~

Listener handles post-commit invalidation:

~~~java
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderCacheInvalidator {

    private final CacheManager cacheManager;

    OrderCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderStateChanged event) {
        cacheManager.getCache("ordersById").evict(event.orderId());
        cacheManager.getCache("ordersByCustomer").evict(event.customerId());
        cacheManager.getCache("orderSearch").clear();
        cacheManager.getCache("dashboard").clear();
    }
}
~~~

The listener runs only after the transaction commits. If the transaction rolls back, the listener does not perform invalidation. In production, verify the cache region exists before evicting or declare all cache names explicitly in configuration.

Transactional application events are not durable messages and are only published within the current process. If the application runs multiple instances with local caches such as Caffeine, a listener on one node does not automatically clear caches on other nodes. Use a distributed cache, broadcast invalidation to all nodes, or publish events via a message broker.

If the process crashes after database commit but before the listener finishes, invalidation can be lost. For systems requiring guaranteed event delivery, write an outbox record within the same transaction as the domain change; a worker reads the outbox, executes evict/purge, and marks the event processed. Events should be idempotent so retries are safe.

## CDN and reverse proxy invalidation

Spring Cache does not control CDNs. If responses are stored on a CDN, the application needs a purge mechanism supported by that CDN, for example:

- Purging a specific URL.
- Purging by surrogate key or cache tag.
- Attaching tags order-o-42, customer-c-7, orders to responses; after transitions, purging related tags.
- Setting short TTLs and relying on revalidation if the provider lacks precise purging.

Example of the tag concept (exact header depends on the CDN):

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Cache-Control: public, max-age=30, s-maxage=120
Surrogate-Key: order-o-42 customer-c-7 orders
~~~

When an order changes state, the publisher sends purges for order-o-42, customer-c-7, and related collection/search tags. This is a CDN-specific extension, not a standard HTTP header understood by every cache.

If an API returns permission-dependent representations, never put them in a public shared cache just to make purging convenient. Use private/no-store or configure shared cache keys and authorization very carefully. Purging does not replace authorization.

## Invalidation using dependency tags

When a resource appears across multiple representations, dependencies can be modeled as:

~~~text
Order o-42 changes
   |
   +--> /api/orders/o-42
   |
   +--> /api/orders
   |
   +--> /api/orders?status=PENDING
   |
   +--> /api/orders?status=APPROVED
   |
   +--> /api/customers/c-7/orders
   |
   +--> /api/dashboard
~~~

If each URI has an independent cache key, the application needs to know which keys are affected. Two common approaches:

**Evict by specific keys:** the event carries order ID, customer ID, and related aggregates. The listener evicts the corresponding cache keys. This works well when dependencies are clear and key counts are small.

**Evict by region/tag:** the event carries tags, and a cache index finds every key associated with that tag and purges it. This scales flexibly across many queries/filters, but requires maintaining the index and cleaning up stale tags.

Do not create overly broad tags for every state change under high traffic; purging entire collections can trigger a cache stampede as many clients reload simultaneously. You can stagger refreshes, use short TTLs, use stale-while-revalidate where acceptable, or proactively warm hot keys after commit.

## Cache stampede and concurrent requests

When a popular key is evicted, many requests may hit the database simultaneously and rebuild the new representation. This is a cache stampede. Mitigations include:

- Using single-flight/request coalescing so one request populates the cache while others wait for the result.
- Using refresh-ahead or stale-while-revalidate for non-sensitive data.
- Adding jitter to TTLs to prevent many keys from expiring simultaneously.
- Warming caches after commit for select high-traffic representations.
- Limiting concurrency and protecting the database with timeouts/bulkheads.

Do not retain stale hypermedia actions for too long if the action carries business impact. For representations with critical affordances, revalidation or short TTLs are usually more appropriate than extended stale-while-revalidate.

## Cache keys must account for representation variants

The same resource URI can return different representations depending on:

- Accept (HAL, HAL-FORMS, or another JSON format).
- Language via Accept-Language.
- Principal/tenant if fields or links depend on permissions.
- Query parameters such as filters, sort, page, and projection.
- Host/proxy prefix if absolute links are generated from forwarded headers.

Cache keys must distinguish variants that alter the body. HTTP caches use Vary to declare relevant request headers, for example:

~~~http
Vary: Accept, Accept-Language
~~~

Do not rely on Vary as a substitute for Spring Cache key design; the application cache must explicitly include every input affecting the result. For personalized representations, prefer Cache-Control: private or no-store unless shared caches are explicitly configured to partition by user/tenant.

If a query result cache keys only by status while omitting tenantId, one tenant's data can be returned to another tenant. That is a severe data-isolation breach, not merely a stale-data issue.

## Handling state transitions and optimistic locking

Two concurrent commands may both read a PENDING order. One request approves while the other cancels. If both succeed based on stale state, subsequent cache invalidation cannot fix the resulting business corruption.

Domain commands must protect transitions with transactions and concurrency control. Example entity using optimistic locking:

~~~java
import java.util.UUID;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
class Order {

    @Id
    private UUID id;

    @Version
    private long version;

    // Domain state and transition methods.
}
~~~

@Version lets the persistence provider detect concurrent updates. When a conflict occurs, the application must return an appropriate error, typically 409 Conflict or 412 Precondition Failed if the client used If-Match. Only publish invalidation events after the transaction commits successfully; rolled-back transactions must never emit state-change events as if the update succeeded.

## Testing invalidation

Tests should prove the cache is populated, state changes, the stale cache is evicted after commit, and the next request sees the new representation. You can use Spring Cache with a test cache manager:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cache.CacheManager;

@SpringBootTest
class OrderCacheInvalidationTest {

    @Autowired
    OrderQueryService queryService;

    @Autowired
    OrderCommandService commandService;

    @Autowired
    CacheManager cacheManager;

    @Test
    void evictsOrderCacheAfterApproval() {
        UUID orderId = UUID.fromString("00000000-0000-0000-0000-000000000042");

        Order before = queryService.findById(orderId);
        assertThat(before.getStatus()).isEqualTo(OrderStatus.PENDING);
        assertThat(cacheManager.getCache("ordersById").get(orderId)).isNotNull();

        commandService.approve(orderId);

        assertThat(cacheManager.getCache("ordersById").get(orderId)).isNull();

        Order after = queryService.findById(orderId);
        assertThat(after.getStatus()).isEqualTo(OrderStatus.APPROVED);
    }
}
~~~

The test assumes the orderId fixture exists in PENDING state and the command's transaction commits before assertions run. Do not annotate the test method with @Transactional if you want to verify the AFTER_COMMIT listener on the command's real transaction; an enclosing test transaction can defer commit until the end of the test and alter expected results.

Order, OrderStatus, OrderRepository, OrderNotFoundException, OrderModel, AccountService, and DTOs in the examples are project-defined domain/application types. Code snippets are separated by scenario; do not combine classes of the same name into multiple declarations within a single package.

HTTP cache tests should verify validators and cache headers:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api/orders/o-42")
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(header().exists("ETag"))
    .andExpect(header().string("Cache-Control", org.hamcrest.Matchers.containsString("no-cache")));
~~~

After a state transition, tests should send If-None-Match with the old ETag and verify the server does not return 304 for the new representation. If the response is personalized, verify private or no-store per policy.

For CDN purges or outboxes, verify that events contain the right dependent tags/URIs, retries do not purge the wrong tenant, and events are only emitted after commit. Do not call a real CDN in unit tests; use a mock adapter and inspect the commands sent to the provider.

## Common pitfalls

| Problem | Consequence | How to fix |
| --- | --- | --- |
| Assuming POST clears all related GETs | Collections, search, and dashboards remain stale. | Purge dependent URIs/tags after commit. |
| Using @CacheEvict to clear a CDN | Browser/proxy caches remain unchanged. | Separate application cache invalidation from HTTP cache purging. |
| Evicting before transaction commit | Concurrent GETs may reload stale state. | Handle events in AFTER_COMMIT or use an outbox. |
| Caching only DTO fields, ignoring links | Old affordances still appear after state transition. | Invalidate the entire representation including hypermedia metadata. |
| Basing ETag solely on entity version when links depend on other data | Clients receive 304 for a changed representation. | Validator must cover every dependency affecting the body. |
| Using cache keys missing tenant/filter/projection | Returns wrong data or query results. | Include every variant affecting the representation in the cache key. |
| Clearing entire caches on every command | Cache misses spike and may cause stampedes. | Evict targeted keys/tags whenever possible. |
| Relying on long TTLs for all invalidation | Clients keep seeing obsolete links/actions. | Pick TTLs by risk and combine with revalidation/purging. |
| Emitting events before commit | Transaction rolls back yet caches are cleared or consumers see non-existent state. | Publish events inside the transaction and process after commit. |

## Invalidation design workflow

For every state-changing command, follow these steps:

1. Identify the aggregate and possible state transitions.
2. List dependent detail, collection, search, projection, and dashboard representations.
3. Identify the cache layer of each representation: Spring Cache, browser, CDN, or proxy.
4. Choose freshness policy: TTL, no-cache, private, no-store, ETag, or Last-Modified.
5. After commit, evict application keys and emit purge events for shared HTTP caches when needed.
6. Ensure event durability via an outbox if distributed invalidation requires high reliability.
7. Test new state, new ETag, updated links/affordances, and affected collection/search URIs.
8. Monitor cache hit/miss ratios, purge latency, stale responses, and reload errors after eviction.

## Design principles

- Treat links, affordances, and embedded resources as part of the representation needing invalidation.
- Map dependencies between domain state and every dependent URI/representation.
- Distinguish Spring Cache from HTTP caches in browsers, proxies, and CDNs.
- Do not expect unsafe HTTP methods to automatically invalidate all related URIs.
- Use ETag/Last-Modified to revalidate; validators must reflect every change to the representation.
- Evict application caches after transaction commit, never before data is committed.
- Use a transactional outbox when distributed invalidation requires high reliability.
- Use targeted tags/purges for collection, search, and aggregate responses in shared caches.
- Design cache keys with tenant, principal, media type, filters, and projections whenever they affect the body.
- Keep command endpoints re-validating permissions and state even when clients follow cached links.
- Set TTL as a final staleness bound and monitor invalidation latency.

Invalidation on state changes ensures caches do not continue representing an outdated business state. With Spring HATEOAS, that includes data, links, and affordances advertised to clients. By mapping dependencies accurately, separating cache layers, evicting after commit, and using proper validators or purges, an API can maintain high performance while accurately reflecting current resource capabilities.
