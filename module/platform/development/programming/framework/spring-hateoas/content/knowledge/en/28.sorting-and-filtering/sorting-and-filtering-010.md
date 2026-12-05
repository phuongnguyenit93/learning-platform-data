# Testing Sorting and Filtering in Spring HATEOAS

Paginated APIs often allow clients to sort and filter collections via query parameters. For example, a client can request pending orders for a specific customer, sorted by newest creation date first. For the hypermedia contract to be reliable, tests must verify both the returned data and the links published by Spring HATEOAS in the response.

A test that only checks HTTP `200 OK` is not enough. A response may return the right status while having wrong item ordering, ignored filters, mismatched page metadata, or a `next` link that drops query parameters. This lesson shows how to test from the repository layer up to the controller and HAL response, while verifying stable sorting, combined filters, invalid inputs, and page-to-page navigation.

## 1. Endpoint Sort and Filter Contract

Suppose an API exposes `GET /orders` with the parameters:

```http
GET /orders?status=PENDING&customerId=7&page=0&size=2&sort=createdAt,desc
Accept: application/hal+json
```

Meaning of the parameters:

| Parameter | Role | Example |
| --- | --- | --- |
| `status` | Filter by order status. | `PENDING` |
| `customerId` | Filter by the customer owning the order. | `7` |
| `page` | Page index, zero-based by default. | `0` |
| `size` | Maximum number of items per page. | `2` |
| `sort` | Sort property and direction. | `createdAt,desc` |

The result is a `PagedModel` containing items, page metadata, and links such as `self`, `next`, and `prev`. Tests must verify that filter and sort parameters actually affect the data and are retained in the links used to navigate pages.

## 2. Testing Across Multiple Layers

Each layer tests a different responsibility:

| Layer | Suitable tools | What to verify |
| --- | --- | --- |
| Repository/query | `@DataJpaTest`, Testcontainers, or database tests | Filter predicates, actual sorting, and page content are correct. |
| Service | JUnit, Mockito | Filter composition, `Pageable` normalization, and sort policy enforcement. |
| Controller binding | MockMvc or WebTestClient | Query parameters bind accurately to filters and `Pageable`. |
| Hypermedia response | MockMvc/WebTestClient with HAL | `_embedded`, `_links`, `page`, and navigation URIs are accurate. |
| Client traversal | HTTP client or integration test | Following `next` preserves filters, sort, and page size. |

You do not need to cram every assertion into one large test. Unit tests pinpoint logic bugs; integration tests confirm that Spring MVC, Spring Data, and Spring HATEOAS work together properly.

## 3. Creating a Test Dataset That Distinguishes Order

Sort tests are meaningful only when fixtures contain distinct values on the sorted property. For instance, create three orders:

| ID | Status | Customer | Created at |
| --- | --- | --- | --- |
| `o-101` | `PENDING` | `c-7` | `2026-03-10T10:00:00Z` |
| `o-102` | `PENDING` | `c-7` | `2026-03-12T10:00:00Z` |
| `o-103` | `SHIPPED` | `c-7` | `2026-03-11T10:00:00Z` |

With filter `status=PENDING` and sort `createdAt,desc`, the expected order is `o-102`, then `o-101`. Order `o-103` must not appear because its status does not match.

Fixtures should also include boundary cases: multiple orders sharing the same `createdAt`, orders belonging to another customer, empty collections, and a last page with fewer items than `size`. The better test data separates cases, the more likely assertions will catch real bugs.

## 4. Testing Filtering and Sorting in the Repository

With Spring Data JPA, you can test actual queries using `@DataJpaTest`. Example repository supporting `Specification`:

```java
interface OrderRepository extends
        JpaRepository<Order, UUID>,
        JpaSpecificationExecutor<Order> {
}
```

The specification can compose optional conditions:

```java
static Specification<Order> matching(
        OrderStatus status,
        UUID customerId) {

    return (root, query, builder) -> {
        List<Predicate> predicates = new ArrayList<>();

        if (status != null) {
            predicates.add(builder.equal(root.get("status"), status));
        }

        if (customerId != null) {
            predicates.add(builder.equal(
                    root.get("customer").get("id"), customerId));
        }

        return builder.and(predicates.toArray(Predicate[]::new));
    };
}
```

Repository test:

```java
@DataJpaTest
class OrderRepositoryTest {

    @Autowired
    OrderRepository repository;

    @Autowired
    TestEntityManager entityManager;

    @Test
    void filtersByStatusAndCustomerAndSortsNewestFirst() {
        UUID customerId = persistCustomer();
        persistOrder("o-101", customerId, PENDING, "2026-03-10T10:00:00Z");
        persistOrder("o-102", customerId, PENDING, "2026-03-12T10:00:00Z");
        persistOrder("o-103", customerId, SHIPPED, "2026-03-11T10:00:00Z");
        entityManager.flush();
        entityManager.clear();

        Pageable pageable = PageRequest.of(
                0, 10, Sort.by(Sort.Direction.DESC, "createdAt"));

        Page<Order> result = repository.findAll(
                matching(PENDING, customerId), pageable);

        assertThat(result.getContent())
                .extracting(Order::getBusinessKey)
                .containsExactly("o-102", "o-101");
        assertThat(result.getTotalElements()).isEqualTo(2);
    }
}
```

`persistCustomer`, `persistOrder`, and the `businessKey` property represent your project's fixtures and entity model. Adjust them to match your actual entity. Calling `flush()` and `clear()` forces the test to read back from the database rather than relying on entities cached in the persistence context.

Repository tests should assert both content and `totalElements`. With a broken filter, the first page's content might still look plausible while the total element count is wrong.

## 5. Testing Ascending and Descending Sorts

Spring Data receives sorting through `Pageable`. Tests should verify each sort direction:

```java
@Test
void sortsOrdersByCreatedAtAscending() {
    Page<Order> result = repository.findAll(
            matching(PENDING, customerId),
            PageRequest.of(0, 10,
                    Sort.by(Sort.Direction.ASC, "createdAt")));

    assertThat(result.getContent())
            .extracting(Order::getBusinessKey)
            .containsExactly("o-101", "o-102");
}

@Test
void sortsOrdersByCreatedAtDescending() {
    Page<Order> result = repository.findAll(
            matching(PENDING, customerId),
            PageRequest.of(0, 10,
                    Sort.by(Sort.Direction.DESC, "createdAt")));

    assertThat(result.getContent())
            .extracting(Order::getBusinessKey)
            .containsExactly("o-102", "o-101");
}
```

Do not check only that `page.getSort()` contains the right property. That confirms the `Pageable` object was constructed, not that the database returned records in the expected order. Repository integration tests must verify the actual ordering of content.

## 6. Testing Stable Sorting When Values Collide

If multiple records share the same `createdAt` value, the database does not guarantee their relative order unless the query includes a secondary criterion. This can cause an item to appear on two pages or be skipped when data changes between requests.

For stable pagination, add a unique key as a secondary sort criterion, such as `id`:

```java
Sort stableSort = Sort.by(Sort.Order.desc("createdAt"))
        .and(Sort.by(Sort.Order.desc("id")));

Pageable pageable = PageRequest.of(0, 2, stableSort);
```

Tests should create at least two orders with the same timestamp and assert ordering by the secondary key. If the API automatically appends the secondary key to client-supplied sorts, test that policy. If clients have full control over sorting, document stability rules clearly in the contract.

With keyset pagination, sort criteria must uniquely identify the continuation position. Stable sorting is especially critical when a collection is updated frequently.

## 7. Testing Multi-Filter Combinations

Filters can usually be used independently or combined. Test individual conditions as well as AND/OR combinations per the contract.

Example test matrix:

| Filter request | Expected result |
| --- | --- |
| No filter | All orders the user is permitted to view. |
| `status=PENDING` | Only pending orders. |
| `customerId=c-7` | Only orders belonging to customer `c-7`. |
| Both `status=PENDING` and `customerId=c-7` | Orders matching both conditions simultaneously. |
| Filter matching no records | Empty collection with consistent metadata. |

If the API supports date ranges, test both boundaries and inclusive/exclusive rules. For example, `from` may be inclusive of the start instant while `to` is defined as before the end instant. Fix timezones and date-time parsing so tests do not depend on the host machine's timezone.

## 8. Testing Controller Binding of Query Parameters to Pageable

A controller can accept explicit filters alongside `Pageable`:

```java
@GetMapping
PagedModel<EntityModel<OrderView>> all(
        @RequestParam(required = false) OrderStatus status,
        @RequestParam(required = false) UUID customerId,
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.search(status, customerId, pageable);
    return pagedAssembler.toModel(page, assembler);
}
```

A MockMvc test can send query parameters and verify that the service receives the expected values:

```java
mockMvc.perform(get("/orders")
        .param("status", "PENDING")
        .param("customerId", customerId.toString())
        .param("page", "1")
        .param("size", "2")
        .param("sort", "createdAt,desc")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk());

ArgumentCaptor<Pageable> pageableCaptor =
        ArgumentCaptor.forClass(Pageable.class);

verify(orderService).search(
        eq(PENDING),
        eq(customerId),
        pageableCaptor.capture());

Pageable actual = pageableCaptor.getValue();
assertThat(actual.getPageNumber()).isEqualTo(1);
assertThat(actual.getPageSize()).isEqualTo(2);
assertThat(actual.getSort().getOrderFor("createdAt").getDirection())
        .isEqualTo(Sort.Direction.DESC);
```

This example assumes the service is mocked in the test and the controller uses Spring Data's `Pageable` resolver. If you want to verify the full HAL response, provide a `Page` fixture from the service and assert the JSON as shown in the next sections.

## 9. Testing That HAL Responses Reflect Sort and Filter Results

For a page with deterministic data, verify item ordering in `_embedded` and `page` metadata:

```java
mockMvc.perform(get("/orders")
        .param("status", "PENDING")
        .param("page", "0")
        .param("size", "2")
        .param("sort", "createdAt,desc")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders[0].id").value("o-102"))
    .andExpect(jsonPath("$._embedded.orders[1].id").value("o-101"))
    .andExpect(jsonPath("$.page.size").value(2))
    .andExpect(jsonPath("$.page.number").value(0))
    .andExpect(jsonPath("$.page.totalElements").value(2));
```

`orders` is an illustrative collection relation; the actual name depends on the application's relation provider or `@Relation`. When the controller returns `PagedModel`, the HAL response must contain `_embedded`, `_links`, and `page` according to the media type configuration.

Testing JSON here verifies the full pipeline: query parameters are bound, the service returns the right page, the assembler creates item representations, and Jackson serializes to HAL. Testing only the service can miss relation or serialization bugs.

## 10. Testing That Pagination Links Preserve Filters and Sorting

A common bug is that the first page is filtered correctly, yet the `next` link keeps only `page` and `size`, dropping `status` or `sort`. When a client follows that link, results can jump to a different dataset.

Example expected response links:

```json
{
  "_links": {
    "self": {
      "href": "/orders?status=PENDING&page=0&size=2&sort=createdAt,desc"
    },
    "next": {
      "href": "/orders?status=PENDING&page=1&size=2&sort=createdAt,desc"
    }
  }
}
```

Tests should parse the `next` link URI and assert the required query parameters:

```java
JsonNode response = objectMapper.readTree(responseBody);
String nextHref = response.at("/_links/next/href").asText();

UriComponents next = UriComponentsBuilder.fromUriString(nextHref).build();

assertThat(next.getQueryParams().getFirst("status")).isEqualTo("PENDING");
assertThat(next.getQueryParams().getFirst("page")).isEqualTo("1");
assertThat(next.getQueryParams().getFirst("size")).isEqualTo("2");
assertThat(next.getQueryParams().getFirst("sort"))
        .isEqualTo("createdAt,desc");
```

Here `responseBody` is the JSON string received from MockMvc, readable via `ObjectMapper` or `JsonPath`. Parsing the URI is more reliable than comparing the full `href` string because query parameter order and encoding can vary.

If custom filters are not automatically retained by the application's pagination link mechanism, build the collection link with explicit filter parameters using `linkTo(methodOn(...))` or an appropriate URI builder. What matters is testing the final response behavior rather than assuming the framework preserves every custom query parameter automatically.

## 11. Testing by Actually Following the next Link

Checking the `href` string alone does not prove the next-page endpoint works. An integration test can extract the link from the first response and send the follow-up request.

Workflow:

1. Send the first request with `status=PENDING`, `size=2`, `sort=createdAt,desc`.
2. Parse `_links.next.href` from the HAL response.
3. Send a GET request to the retrieved URI.
4. Assert that the page number increments to 1.
5. Assert that the `PENDING` filter and sorting are still applied.
6. Assert that items on page two do not duplicate items from page one in a stable fixture.

Pseudo-code example with MockMvc:

```java
MvcResult first = mockMvc.perform(get("/orders")
        .param("status", "PENDING")
        .param("page", "0")
        .param("size", "2")
        .param("sort", "createdAt,desc")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andReturn();

String nextHref = objectMapper.readTree(
        first.getResponse().getContentAsString())
        .path("_links").path("next").path("href").asText();

UriComponents next = UriComponentsBuilder.fromUriString(nextHref).build();

mockMvc.perform(get(next.getPath())
        .queryParams(next.getQueryParams())
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.number").value(1))
    .andExpect(jsonPath("$._embedded.orders[0].status").value("PENDING"));
```

This example separates path and query from `href` to issue a local MockMvc request. To verify host, scheme, and proxy handling in absolute URIs, use an HTTP client against the application running on an integrated server.

## 12. Testing Allowed Sort Fields

Spring Data allows clients to pass property names via `sort`. Never assume every entity property is safe for sorting. An API may permit only `createdAt`, `status`, and `total`.

You can validate sorting against a whitelist before building the query:

```java
private static final Set<String> ALLOWED_SORTS =
        Set.of("createdAt", "status", "total");

void validateSort(Sort sort) {
    for (Sort.Order order : sort) {
        if (!ALLOWED_SORTS.contains(order.getProperty())) {
            throw new InvalidSortPropertyException(order.getProperty());
        }
    }
}
```

Tests should verify:

- Valid sort fields are accepted.
- Disallowed sort fields are rejected per the contract, typically mapped to `400 Bad Request`.
- Sort directions `asc` and `desc` bind properly.
- Multiple sort criteria preserve their priority order.

Never let clients control SQL column names directly via string concatenation. Use Spring Data `Sort` and whitelist properties at the API/service layer. Map sort errors cleanly so responses do not leak stack traces or internal database details.

## 13. Testing Invalid Filters and Empty Collections

Filters can be invalid due to non-existent enums, malformed UUIDs, unparseable date-times, or inverted date ranges. Define clearly whether the API returns `400 Bad Request` or normalizes values per policy.

Example cases:

| Request | What to verify |
| --- | --- |
| `status=UNKNOWN` | Binding error is returned according to the contract. |
| `customerId=abc` | Invalid UUID does not trigger a faulty query. |
| `from` after `to` | Invalid date range is rejected or handled by a clear rule. |
| Valid filter with no matching records | Returns an empty collection with consistent metadata. |
| No filter provided | Returns data within the scope the user is authorized to view. |

For empty collections, verify that `page.totalElements` equals `0`, the embedded collection matches the contract, and the `self` link still points to the current query. Do not assume a `next` link always exists.

## 14. Testing Authorization Combined with Filters

Filters must never widen the data scope a user can access. For example, if a user may only view orders belonging to their tenant, passing another `customerId` must never leak orders outside that tenant.

Security tests should verify:

- Every query combines tenant/user scope with client-supplied filters.
- Sorting cannot leak sensitive properties through responses or error messages.
- Pagination links do not drop required data-scope filters or tenant context.
- Follow-up page requests enforce the same authorization rules.
- Client modifications to query parameters cannot bypass server-side checks.

Never rely on links only showing permitted resources as the sole security mechanism. Service/repository queries and authorization must enforce data scoping on every request.

## 15. Testing Performance and Query Count

Sorting and filtering can be logically correct yet slow on large collections. Integration or performance tests should check common queries against representative data:

- Filtering on appropriately indexed columns.
- Sorting by commonly used properties and a stable secondary key.
- Combining filters with sorting.
- First pages and deep pages.
- Assemblers building item links without triggering N+1 queries.

If an assembler accesses lazy associations on each item, query counts can grow with page size. Use projections, fetch strategies, or batch queries when needed. Small page sizes bound item counts, but do not guarantee cheap queries on their own.

## 16. Common Pitfalls When Testing Sorting and Filtering

**Checking only the status code.** `200 OK` does not prove data was filtered or sorted properly. Check item IDs and item ordering.

**Checking only `Pageable.getSort()`.** A valid `Pageable` object does not prove the database returned items in the right order. Write repository integration tests.

**Fixtures that do not distinguish order.** If all records share the same sort value, tests cannot detect when sorting is ignored. Create data with an unambiguous expected order.

**Missing a secondary sort criterion.** Items with matching primary sort values may change order across pages. Add a unique key for stable sorting.

**`next` links dropping filters or sorting.** Inspect query parameters inside links and actually follow the link to request the next page.

**Not testing multiple filters together.** Individual filters may work while combined AND/OR predicates fail.

**Allowing arbitrary sort fields.** Use a whitelist and return structured errors for unsupported properties.

**Skipping authorization in queries.** Client-supplied filters must always combine with server-side tenant/user scoping.

**Writing only unit tests without HAL tests.** Include at least one integration test verifying `_embedded`, `_links`, `page`, and link traversal.

## 17. Practice Exercise and Completion Criteria

Build a test suite for `GET /orders` supporting filtering and sorting:

1. Create fixtures with distinct statuses, customers, and creation timestamps.
2. Write repository tests for `status` and `customerId` filters.
3. Test ascending sorting, descending sorting, and multi-criteria sorting.
4. Create two orders with identical `createdAt` and verify that a secondary key stabilizes the order.
5. Test that the controller binds `status`, `customerId`, `page`, `size`, and `sort` accurately.
6. Verify that the HAL response has items in the expected order, accurate `page` metadata, and an accurate `self` link.
7. Verify that the `next` link preserves filters, sorting, and size.
8. Follow the `next` link and confirm the next page still applies the same query conditions.
9. Test disallowed sort fields, malformed filters, and empty collections.
10. Verify tenant/user scoping and query counts when a page contains multiple items.

You have mastered testing sorting and filtering when you can verify repository results, confirm query parameter binding, inspect HAL responses and pagination links, follow links to test traversal, and ensure stable sorting and proper data-scope enforcement. These tests ensure clients receive accurate result sets and keep navigating without losing query context.

## Official References

- [Spring Data Commons – Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)
- [Spring Data JPA – Specifications](https://docs.spring.io/spring-data/jpa/reference/jpa/specifications.html)
- [Spring HATEOAS – Paged resources](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.paged-resources)
- [Spring Framework – MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
