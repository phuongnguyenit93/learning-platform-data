# Optimizing Large Responses in Spring HATEOAS

A large hypermedia response can be slow even when the main query is simple. The server must load data, convert each entity into a representation, build links for the collection and every item, evaluate policies for affordances, serialize HAL, and send the payload over the network. If the assembler touches lazy associations or calls a separate service per item, the cost also scales with item count.

Optimizing large responses requires looking at the entire path from database to client. The goal is to preserve the hypermedia contract while reducing query count, service calls, serialized data volume, and transfer size. This lesson covers measuring, bounding collections, choosing pagination, using DTO projections, avoiding N+1, controlling embedded resources and links, leveraging compression/caching, and performance testing Spring HATEOAS APIs.

## 1. Where Do Large Responses Spend Resources?

A GET collection request can go through these steps:

1. Parse query parameters and determine pageable/filter settings.
2. Query the database for items and possibly run a count query.
3. Load associations needed for DTOs and links.
4. Convert each item into an `EntityModel` or dedicated representation.
5. Generate self links, association links, and affordances.
6. Package the `CollectionModel` or `PagedModel`.
7. Have Jackson serialize the payload, `_links`, `_embedded`, and page metadata.
8. Compress the response if the server/proxy enables compression.
9. Send bytes over the network and let the client parse the representation.

Reducing SQL time alone may not speed up the response if the serializer builds thousands of links or the assembler triggers N+1 queries. Conversely, shrinking the payload by dropping necessary links can break client navigability. Optimization must be guided by the contract and measured data.

## 2. Measure Before Optimizing

Collect at least the following metrics for each endpoint:

| Metric | What to Know |
| --- | --- |
| Response time p50/p95/p99 | Typical latency and latency under high load. |
| Response bytes | Body size before and after compression. |
| Database query count | Do queries scale with item count? |
| Database time | SQL time, count query time, and connection wait time. |
| Serialization time | Cost of converting representations to JSON. |
| CPU and allocations | Cost of creating DTOs, links, object graphs, and JSON buffers. |
| Cache hit ratio | How many requests are served from cache? |
| Error/timeout rate | Are requests exceeding limits or failing? |

Measure under identical data and load conditions. A single local run with a few items does not represent collections with thousands of records. Record item count, page size, filters, sorting, media type, compression, and cache state when comparing.

A useful baseline is: 50 items, 500 items, and the maximum page size permitted by the API. If duration grows nearly linearly with item count, inspect repeated work in the assembler. If query count grows with item count, hunt for N+1. If SQL remains flat while response bytes and CPU jump sharply, inspect embedded payloads, links, and serialization.

## 3. Never Return Unbounded Collections

An endpoint returning an entire collection can turn into an enormous response as data grows over time. Enforce a page size limit on the server so clients cannot request hundreds of thousands of items in one request.

Example controller accepting `Pageable`:

~~~java
@GetMapping
PagedModel<EntityModel<OrderSummary>> list(
        @PageableDefault(size = 20, sort = "createdAt",
                direction = Sort.Direction.DESC) Pageable pageable) {

    Pageable bounded = PageRequest.of(
            pageable.getPageNumber(),
            Math.min(pageable.getPageSize(), 100),
            pageable.getSort()
    );

    Page<OrderSummary> page = orderQueryService.findPage(bounded);
    return pagedResourcesAssembler.toModel(page, orderAssembler);
}
~~~

This example caps the maximum size at 100. In a real application, also handle negative page numbers, disallowed sort fields, and invalid filters. You can normalize `Pageable` in a shared resolver/service so every endpoint follows the same policy.

Do not enforce limits only in the client UI. The server must enforce bounds to protect the database, heap, and bandwidth.

## 4. Use PagedModel So Clients Navigate by Page

`PagedModel` carries page metadata and relations such as `self`, `first`, `prev`, `next`, and `last` depending on page position. Clients can follow server-advertised links instead of assembling URLs or guessing page numbers.

~~~java
Page<OrderSummary> page =
        orderQueryService.findPage(pageable);

return pagedResourcesAssembler.toModel(page, orderAssembler);
~~~

For HAL responses, the structure typically looks like:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "o-101",
        "status": "PENDING",
        "_links": {
          "self": { "href": "/orders/o-101" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/orders?page=0&size=20" },
    "next": { "href": "/orders?page=1&size=20" }
  },
  "page": {
    "size": 20,
    "totalElements": 245,
    "totalPages": 13,
    "number": 0
  }
}
~~~

The `orders` relation name should be stably configured using `@Relation` if clients depend on that name. `PagedModel` keeps the navigation contract clear and avoids unbounded collection responses.

## 5. Consider Count Query Cost When Total Elements Are Huge

`Page<T>` usually needs the total element count to populate `totalElements` and `totalPages`. Spring Data may execute a count query in addition to the page content query. With complex filters or large tables, the count query can sometimes be more expensive than the page query itself.

If clients only need to know whether a next page exists, consider `Slice<T>` or cursor/keyset pagination. `Slice` typically fetches one extra row to determine whether a next slice exists without counting the entire collection.

Do not advertise `totalPages` if the server does not have an accurate total. Choose representations and page metadata that reflect what is actually available. If using `PagedModel`, clearly account for total source and count cost; if only `next`/`prev` are needed, build a collection model with appropriate links from `Slice`.

## 6. Use DTO Projections Instead of Serializing Entities

Do not place JPA entities directly into representations and let Jackson traverse the entire object graph. Entities can have lazy associations, bidirectional reference cycles, and internal fields outside the API contract.

A DTO projection fetches only the fields clients need:

~~~java
public record OrderSummary(
        UUID id,
        String orderNumber,
        OrderStatus status,
        String customerName,
        Instant createdAt,
        BigDecimal total
) {}
~~~

The repository can use a constructor projection:

~~~java
@Query("""
    select new com.example.orders.OrderSummary(
        o.id, o.orderNumber, o.status, c.name, o.createdAt, o.total
    )
    from Order o
    join o.customer c
    where o.tenantId = :tenantId
    """)
Page<OrderSummary> findSummaries(
        UUID tenantId,
        Pageable pageable);
~~~

DTO projections reduce the number of columns read, prevent accidental association serialization, and keep representations stable when the domain model evolves. With Spring Data JPA, inspect the actual generated SQL because projections, sorting, and the persistence provider can influence the final query.

## 7. Avoid N+1 Queries in the Assembler

A common mistake is the assembler accessing a lazy association for each item:

~~~java
EntityModel<OrderView> toModel(Order order) {
    OrderView view = new OrderView(
            order.getId(),
            order.getCustomer().getName()
    );
    return EntityModel.of(view);
}
~~~

If the collection has 100 orders and `customer` has not been loaded, the code above can run one query for orders plus many queries for customers. Query count growing with item count is the hallmark of N+1.

The solution is to fetch needed data in batches or via a projection in the query:

~~~java
@Query("""
    select new com.example.orders.OrderSummary(
        o.id, o.orderNumber, o.status, c.name, o.createdAt, o.total
    )
    from Order o
    join o.customer c
    where o.tenantId = :tenantId
    """)
Page<OrderSummary> findSummariesWithCustomer(
        UUID tenantId,
        Pageable pageable);
~~~

The assembler only reads a DTO that already contains all data, triggering zero extra queries. `Pageable` can supply requested sorting; if the API needs deterministic ordering, append a stable tie-breaker such as ID. For to-one associations, `@EntityGraph` or fetch join may be appropriate. For collection associations combined with pagination, do not arbitrarily fetch-join collections because joins can duplicate rows, break page boundaries, or force the provider to paginate in memory.

## 8. Batch-Load Data for Links and Affordances

Links can depend on state or action permissions. If the assembler calls a service or repository per item to check cancellation eligibility, a 100-item page can add 100 extra queries.

Avoid per-item loops:

~~~java
for (OrderSummary order : orders) {
    boolean canCancel = authorizationService.canCancel(order.id());
    // Add or omit link based on the result.
}
~~~

Instead, fetch the required state for all IDs in one batch query or use policy data loaded alongside the projection:

~~~java
Set<UUID> cancellableOrderIds =
        orderPolicyQuery.findCancellableIds(principal, orderIds);

for (OrderSummary order : orders) {
    if (cancellableOrderIds.contains(order.id())) {
        addCancelLink(order);
    }
}
~~~

This sketches a batch policy lookup. Authorization decisions must still be re-verified on the endpoint when the client performs the action. Batch lookups only optimize building the representation; they do not replace write-time authorization.

## 9. Keep Assemblers Lightweight and Avoid Remote Service Calls

Assemblers should focus on turning prepared data into representations and links. Do not call a payment service, inventory service, or another HTTP API per item inside `toModel`.

If data from another service is required:

- Fetch in batches if the service provides a bulk endpoint.
- Use a synchronized read model or projection if business rules allow.
- Set timeouts and cap the number of dependency calls.
- Cache reference data in line with freshness requirements.
- Distinguish unknown state from permitted state; do not emit links based on assumptions when a dependency times out.

Never mask dependency failures by advertising incorrect affordances. When action availability cannot be determined, the API needs a clear policy, such as omitting the link and recording observable errors.

## 10. Embed Only Data Clients Truly Need

`_embedded` helps clients reduce request counts, but large embedded payloads quickly bloat responses. An order may have hundreds of line items, change histories, payments, and addresses. Embedding all those associations inside an orders collection usually produces oversized responses.

Choose an embedding level by use case:

| Representation Level | Content | When Appropriate |
| --- | --- | --- |
| Summary | ID, status, total, and self link | List or overview screens. |
| Detail | Order details and selected essential associations | Single order detail page. |
| Expanded | Multiple associations, history, or related data | Explicitly requested by client with bounds. |

Do not embed deeply nested levels by default. Return `items`, `customer`, or `payments` links so clients fetch only what they need. If the API supports an `embed`/`projection` query parameter, allowlist permitted expansions and cap depth, item count, and maximum size.

## 11. Control the Number of Links per Item

Every link adds a JSON object and `href` string. A 100-item page with 10 links per item can create a thousand links. Publish only the relations clients need for navigation in the current use case.

For example, a summary representation may only need:

- `self` to open details.
- An action relation such as `cancel` when policy permits.
- A relation to a frequently used association if clients need it.

Do not add links merely to mirror every controller method. Hypermedia describes meaningful client capabilities and relationships; it is not an internal API directory.

Do not remove mandatory relations just to save a few bytes. Measure payloads and identify which relations clients truly do not use before changing the contract.

## 12. Build Links Efficiently in the Assembler

Use `RepresentationModelAssembler` to standardize item model creation:

~~~java
@Component
class OrderAssembler
        implements RepresentationModelAssembler<OrderSummary,
                EntityModel<OrderSummary>> {

    @Override
    public EntityModel<OrderSummary> toModel(OrderSummary order) {
        return EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class)
                        .one(order.id()))
                        .withSelfRel()
        );
    }
}
~~~

The assembler accepts a DTO already holding the necessary data and simply builds the representation. Do not access repositories inside `toModel`, do not call `findById` per item, and do not make remote calls while building links.

`methodOn` creates a controller method invocation proxy so Spring HATEOAS can infer the mapping; it is not an HTTP call to the controller. Even so, methods referenced for link building should be clean mapping methods without business logic or side effects.

## 13. Emit Affordances Only When Useful

Affordances can describe the method, input, and output of an action. They are useful when clients need to discover forms or follow-up actions, though affordance metadata enlarges representations and can require extra construction work.

Only attach affordances for actions that clients of that representation might need. For example, a collection summary might advertise links to details and a collection-level create affordance, while individual items carry a cancel affordance only if state and permissions allow.

Do not attach the same large metadata block to every item if clients only need a shared entry point. Place actions at the collection level when semantics apply to the collection, and at the item level when actions apply to a specific item.

## 14. Do Not Serialize Deep Entity Graphs

Serializing entity graphs directly can cause:

- Unexpected lazy loading.
- N+1 queries.
- Circular references across bidirectional associations.
- Payloads leaking internal fields or data not meant for clients.
- Elevated memory usage because the entire graph stays live during serialization.

DTO projections and assemblers give exact control over what enters the response. Do not rely on `JsonIgnore` to patch over every entity-graph issue when the API needs a clear contract; create dedicated response models instead.

## 15. Reduce JSON Payload Size

Ways to save bytes while preserving semantics:

- Use appropriate field names and summary payloads without repeating data already conveyed in relations.
- Avoid embedding large associations when clients can follow links.
- Omit null/default fields when the contract permits omission.
- Avoid repeating identical metadata in every item if it can live at the collection level.
- Cap page size and embedded depth.
- Avoid duplicating affordance descriptions when a parent-level relation suffices.

Do not abbreviate relation names or alter JSON structure solely to save payload bytes if doing so confuses clients or breaks the contract. Measure response size before and after every change.

## 16. Enable HTTP Compression

HAL JSON typically contains many repeated keys such as `_links`, `self`, `href`, `_embedded`, and field names. Gzip or Brotli on the server or proxy can substantially reduce transfer bytes.

Example Spring Boot configuration:

~~~yaml
server:
  compression:
    enabled: true
    mime-types: application/json,application/hal+json,application/problem+json
    min-response-size: 2KB
~~~

Check your Spring Boot version and actual server configuration because compression may happen in the embedded server or at a reverse proxy. Clients send `Accept-Encoding: gzip` (or another supported encoding), and the server responds with the matching `Content-Encoding`. Measure both compressed bytes and CPU time to avoid compressing tiny responses or turning CPU into a bottleneck.

## 17. Cache Slowly Changing Collections

If the same paginated query is called repeatedly, caching can reduce both queries and serialization. Cache keys must include page, size, sort, filters, and tenant/security scope whenever data varies by context.

For hypermedia responses, consider caching the page DTO and building links for the current request. If caching an entire `PagedModel`, include host/context path, media type, locale, and permission-based affordances in the cache key or apply an appropriate `private`/`no-store` policy.

Mutations that create, update, or delete items can alter multiple pages, total element counts, and `next`/`prev` links. Invalidate or version cache entries after transaction commit. Never share a cached representation containing user-permission-specific action links across users.

## 18. Is Streaming Appropriate for HAL Collections?

HAL is a structured JSON document: the outer object contains `_links`, `_embedded`, page metadata, and other members. To return a valid document, the serializer must emit the full structure and the client must parse it accordingly. Streaming item by item does not automatically shrink a HAL response or let clients process individual records as NDJSON.

If hundreds of thousands of records must be exported, consider a dedicated export endpoint using an appropriate format such as CSV, NDJSON, or an asynchronous file job. The hypermedia endpoint can advertise an export link so clients start the job, poll status, and download the file when ready. Do not turn a massive HAL collection into a data-export mechanism.

## 19. Observe Serialization and Link Generation Costs

Add metrics or tracing spans around key stages:

- Page and count queries.
- Association loading and batch policy evaluation.
- Assembler mapping.
- Link/affordance generation when cost is significant.
- JSON serialization.
- Response bytes.

Do not log full response bodies in production just to measure performance. Logging large payloads increases I/O cost, stores PII, and skews timings. Use metrics for byte count, item count, link count, and processing duration.

If link counts jump unexpectedly after an assembler change, a response-relation-count metric reveals it quickly. If response bytes grow while item count stays constant, inspect newly added fields or embedded associations.

## 20. Test for Zero N+1 Queries

An integration test can populate a page with many items, call the endpoint, and verify that query count does not grow linearly with item count. You can use Hibernate statistics in a test profile or a datasource proxy to count queries.

Conceptual example:

~~~java
Statistics statistics = entityManagerFactory
        .unwrap(SessionFactory.class)
        .getStatistics();
statistics.clear();

mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "50")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk());

assertThat(statistics.getPrepareStatementCount())
        .isLessThanOrEqualTo(3);
~~~

A threshold of 3 is just an example for one page query, one count query, and one known extra query. Set thresholds based on your project's implementation and test data. Disable or isolate fixture setup queries before resetting statistics; avoid overly brittle assertions if the framework issues unrelated background queries.

Importantly, run the same test with small and large page sizes to confirm query counts remain nearly flat as item count grows. If query count jumps from 3 to 53 when page size grows from 10 to 50, look for a lazy association or policy lookup inside a loop.

## 21. Test Payload Size and Link Count

MockMvc can measure body size:

~~~java
MvcResult result = mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "50")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andReturn();

byte[] body = result.getResponse().getContentAsByteArray();
assertThat(body.length).isLessThan(250_000);
~~~

The 250 KB limit is only an illustrative threshold. Choose budgets based on client types, networks, and business payloads. For compressed responses, also measure transfer size at the HTTP/proxy layer because MockMvc may bypass production compression filters.

You can parse the JSON to count items in `_embedded.orders`, collection-level relations, and average links per item. Tests should not depend on JSON key order, yet they can assert required relations and cap allowed expansions.

## 22. Test Pagination Links and Page Size Limits

Ensure large page sizes are bounded on the server and links reflect the effective size:

~~~java
mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "10000")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.size").value(100))
    .andExpect(jsonPath("$._links.self.href",
            containsString("size=100")));
~~~

This test assumes the API caps size at 100 and the `self` link preserves normalized query parameters. If your application contract returns an error for oversized requests instead of clamping, test the status and error representation per that policy.

Follow the `next` link from the response and verify the next page preserves filters and sorting. Do not hand-craft URLs in client tests since the goal is verifying hypermedia navigation.

## 23. Test Bounded Embedded Expansions

If the API supports `embed=items,customer`, test that:

- Only relations in the allowlist are embedded.
- Invalid expansions return an error or are ignored per contract.
- Embedded depth does not exceed limits.
- Embedded collection item counts are bounded or paginated separately.
- Authorization applies to embedded data identically to standalone endpoints.
- Response size remains within budget when expansions are enabled.

Do not let clients pass arbitrary class names, property paths, or query expressions to dictate serialized data. Expansions must map through an API-published allowlist of relations.

## 24. Common Mistakes When Optimizing Large Responses

**Measuring only SQL.** Measure the assembler, link generation, serialization, payload bytes, and network as well.

**Returning unbounded collections.** Enforce a maximum page size on the server and provide pagination links.

**Accessing lazy associations in the assembler.** Use DTO projections, an appropriate `EntityGraph`, or batch loading.

**Calling services per item.** Batch-load data and avoid remote calls inside `toModel`.

**Fetch-joining collections with pagination.** Can duplicate rows or force in-memory pagination; inspect the query plan and use an appropriate strategy.

**Embedding every association.** Embed only data needed by the use case; expose relations to fetch the rest.

**Generating excessive links and affordances.** Publish only useful capabilities permitted by policy.

**Sharing cached personalized PagedModels.** Partition by security scope or build controls per request; never leak action links.

**Using streaming for giant HAL collections.** Build a dedicated export endpoint with an appropriate format and status/download links.

**Setting arbitrary performance test thresholds.** Base thresholds on baselines, page sizes, and stable test conditions.

## 25. Practice Exercise and Completion Criteria

Optimize a `GET /orders` endpoint with a large collection:

1. Measure a baseline with page sizes 20, 50, and 100: p95, response bytes, query count, and serialization time.
2. Add a server-side maximum page size cap.
3. Use `PagedModel` and verify `self`/`next`/`prev` links preserve filters and sorting.
4. Switch entity responses to DTO projections fetching only needed fields.
5. Inspect SQL and eliminate N+1 queries in the assembler.
6. Batch-load data backing security-sensitive links or affordances.
7. Reduce embedded depth and publish only essential relations.
8. Control link and affordance counts on collections and items.
9. Enable compression and compare transfer bytes alongside CPU cost.
10. Consider caching page DTOs, ETags, and invalidation on collection mutations.
11. Write an integration test verifying query count does not grow linearly with item count.
12. Set a response size budget and test pagination/embedded expansion.
13. If high-volume export is needed, expose a separate export workflow instead of returning an unbounded HAL collection.

You have mastered optimizing large responses when you can pinpoint the real bottleneck, bound page sizes, avoid N+1 and remote calls in assemblers, embed only needed data, build use-case-appropriate links, reduce transfer bytes, and test query counts and payload budgets. A fast response must still preserve the relation, affordance, pagination, and authorization semantics clients rely on.

## Official References

- [Spring HATEOAS Reference Documentation – Server support and paged resources](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.paged-resources)
- [Spring Data Commons – Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)
- [Spring Data JPA – Query Methods and Projections](https://docs.spring.io/spring-data/jpa/reference/repositories/projections.html)
- [Hibernate ORM – Fetching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching)
- [Spring Boot – HTTP Response Compression](https://docs.spring.io/spring-boot/reference/how-to/webserver.html#howto.webserver.configure-response-compression)
