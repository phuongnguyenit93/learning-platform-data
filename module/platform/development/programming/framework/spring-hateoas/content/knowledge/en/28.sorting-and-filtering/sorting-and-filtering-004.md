# Multi-Criteria Sorting

In a REST API, a single sort criterion is often insufficient to guarantee a stable order for a dataset. For example, when listing orders by status, many orders may share the same status. The API needs a secondary criterion such as creation timestamp; if timestamps also match, it can use the ID as the final tie-breaker. Spring Data represents this priority chain using multiple `Sort.Order` instances in a `Sort` or multiple `sort` query parameters.

The order of criteria matters greatly: the first criterion is applied first, and subsequent criteria only break ties among elements that are equal on earlier criteria. When combined with `Pageable` and Spring HATEOAS, sort criteria must be preserved across `self`, `next`, and `prev` links so clients keep browsing the same ordered result set.

## 1. Why Do We Need Multi-Criteria Sorting?

Suppose an API returns a list of orders. If it only sorts by status:

```sql
ORDER BY status ASC
```

then orders with the same `status` have no guaranteed secondary order. The database may return them in different orders across queries. This becomes especially confusing when the data is split across multiple pages.

A more complete order might be:

```sql
ORDER BY status ASC, created_at DESC, id ASC
```

Meaning:

1. Order statuses in ascending order.
2. Within the same status, newer orders come first.
3. If both status and creation timestamp are equal, use ascending ID to break the tie.

| Priority | Property | Direction | Role |
| --- | --- | --- | --- |
| 1 | `status` | ASC | Group orders by status |
| 2 | `createdAt` | DESC | Newer orders first within the same group |
| 3 | `id` | ASC | Tie-breaker for deterministic ordering |

The final criterion should have high uniqueness, typically the primary key or a unique property. This creates a more stable order for pagination.

## 2. Representing Multiple Criteria with Sort

Spring Data provides `Sort` to hold a list of `Sort.Order` entries. Each `Order` describes a property, a sort direction, and optional settings such as ignore-case or null handling.

```java
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
        Sort.Order.asc("status"),
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id"));
```

The declaration order in `Sort.by(...)` is the priority order. The snippet is equivalent in query semantics to `ORDER BY status ASC, created_at DESC, id ASC`; actual SQL column names depend on persistence-layer mapping.

You can also chain individual `Sort` instances:

```java
Sort sort = Sort.by("status").ascending()
        .and(Sort.by("createdAt").descending())
        .and(Sort.by("id").ascending());
```

`and(...)` appends criteria to the end of the existing chain. Changing the order of `and(...)` calls can therefore alter the result. Do not treat sort criteria as an unordered set.

## 3. Combining Sort with Pageable

`Pageable` holds the page number, page size, and `Sort` together. You can create it with `PageRequest.of(...)`:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(
        Sort.Order.asc("status"),
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id"));

Pageable pageable = PageRequest.of(0, 20, sort);
```

This request retrieves the first page with up to 20 items and applies all three criteria. When a repository receives `Pageable`, Spring Data translates the page, size, and sort into a query suited to the repository implementation.

Repository example:

```java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<Order, UUID> {

    Page<Order> findByStatus(OrderStatus status, Pageable pageable);
}
```

`findByStatus(...)` filters by status and applies the sort inside `Pageable`. Filtering criteria and sort ordering are two independent parts of the query.

## 4. Sending Multiple Sort Parameters from Clients

Spring Data Web allows clients to send multiple `sort` parameters. Each parameter can describe one criterion:

```http
GET /orders?page=0&size=20&sort=status,asc&sort=createdAt,desc&sort=id,asc HTTP/1.1
Accept: application/hal+json
```

Spring Data Web parses these parameters into a single `Sort` in the exact order they appear. The result is equivalent to:

```java
Sort.by(
        Sort.Order.asc("status"),
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id"));
```

The `sort=property,direction` syntax is commonly used for each criterion. You can repeat the `sort` query parameter to express multiple properties with different directions. Check the delimiter configuration of `SortHandlerMethodArgumentResolver` if the application has customized parameter parsing.

Do not send criteria in an arbitrary string format that the server does not understand. The API contract should document allowed sort field names, direction syntax, and how unsupported fields are handled.

## 5. Receiving Multiple Criteria in a Controller

Spring Data Web automatically resolves query parameters into `Pageable` when web support is enabled:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository orderRepository;

    OrderController(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @GetMapping
    Page<Order> all(Pageable pageable) {
        return orderRepository.findAll(pageable);
    }
}
```

With the request:

```text
/orders?page=0&size=20&sort=status,asc&sort=createdAt,desc&sort=id,asc
```

`pageable.getSort()` contains three `Sort.Order` entries in the order sent by the client. The controller does not need to parse each `sort` string manually if Spring Data Web's default parsing matches the API contract.

In a hypermedia API, `Page<Order>` can be converted into a `PagedModel` using `PagedResourcesAssembler`, as shown below.

## 6. Setting a Default Order with @SortDefault

If the API needs a multi-criteria default order when the client omits `sort`, you can use `@SortDefault.SortDefaults`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.SortDefault;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping
Page<Order> all(
        @PageableDefault(size = 20)
        @SortDefault.SortDefaults({
                @SortDefault(sort = "status", direction = Sort.Direction.ASC),
                @SortDefault(sort = "createdAt", direction = Sort.Direction.DESC),
                @SortDefault(sort = "id", direction = Sort.Direction.ASC)
        }) Pageable pageable) {
    return orderRepository.findAll(pageable);
}
```

When the client omits `sort`, the resolver applies the declared defaults. When the client sends `sort`, the client's request is parsed according to Spring Data Web rules. If the API always needs a unique tie-breaker, do not rely solely on optional client-supplied sorts; ensure the server appends the final criterion if it is missing.

## 7. Adding a Stable Tie-Breaker

Even when clients are allowed to choose the primary criteria, the server can still append `id` as the final criterion to stabilize the ordering. Example:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.domain.Sort;

Sort ensureStableSort(Sort requested) {
    if (requested.isUnsorted()) {
        return Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.asc("id"));
    }

    List<Sort.Order> orders = new ArrayList<>();
    Sort.Order requestedIdOrder = requested.getOrderFor("id");

    requested.forEach(order -> {
        if (!order.getProperty().equals("id")) {
            orders.add(order);
        }
    });

    orders.add(requestedIdOrder == null
            ? Sort.Order.asc("id")
            : requestedIdOrder);

    return Sort.by(orders);
}
```

`getOrderFor("id")` retrieves the direction the client chose for `id`, if present. The function removes `id` from its previous position and appends it at the end; if the client did not request `id`, it uses `id ASC`. That ensures `id` is always the final tie-breaker and does not accidentally outrank other fields.

You can apply the stabilized sort to `Pageable` by rebuilding `PageRequest` with the same page and size:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable stablePageable = PageRequest.of(
        pageable.getPageNumber(),
        pageable.getPageSize(),
        ensureStableSort(pageable.getSort()));
```

Place the tie-breaker rule in a shared location so every paginated endpoint behaves consistently. If IDs are random UUIDs, sorting by UUID still distinguishes records even though it has no business meaning; that can still be a valid choice when the goal is purely deterministic ordering.

## 8. Ignoring Case for String Criteria

For string data, you can request case-insensitive sorting:

```java
Sort sort = Sort.by(
        Sort.Order.asc("customerName").ignoreCase(),
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id"));
```

`ignoreCase()` applies to string properties if supported by the datastore and query implementation. It can alter the generated query expression and affect index usage and performance. Do not apply it blindly to every data type; use it only on string fields and verify the generated queries in your application's persistence technology.

## 9. Handling Null Values in Sorting

`Sort.Order` can express hints for how null values should be ordered:

```java
Sort sort = Sort.by(
        Sort.Order.asc("priority").nullsLast(),
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("id"));
```

`nullsFirst()` or `nullsLast()` indicates the desired placement of null values. This is a hint to the datastore/query layer; not every database or repository implementation handles it identically. If null placement is an important part of the API contract, test against the real database or in integration tests close to your deployment environment.

Do not assume `nullsLast()` always translates to the same SQL syntax across all databases. A custom sort expression in the query may be needed if the datastore does not honor the hint as expected.

## 10. Sorting by Nested Properties

Spring Data may support sorting by nested properties depending on the repository and query implementation, such as `customer.name`:

```http
GET /orders?sort=customer.name,asc&sort=createdAt,desc
```

Property paths can cause the ORM to generate joins or extra queries. Therefore, do not expose every internal property path. Only allow fields that are meaningful to clients and have acceptable performance.

For native queries, custom queries, or projections, dynamic sorting support depends on how the query is declared and how the framework handles it. Verify against the actual repository; not every property name in `Sort` automatically translates into a valid expression.

## 11. Allow-Listing Public Sort Fields

Letting clients send property names directly can expose internal structure or trigger expensive queries. The API should publish a supported set of sort fields and map public names to query properties.

For example, clients send `created` while the domain property is `createdAt`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

class OrderSortPolicy {

    private static final Map<String, String> SORT_FIELDS = Map.of(
            "status", "status",
            "created", "createdAt",
            "customer", "customer.name",
            "id", "id");

    Sort toDomainSort(Sort requested) {
        List<Sort.Order> orders = new ArrayList<>();

        requested.forEach(order -> {
            String property = SORT_FIELDS.get(order.getProperty());
            if (property == null) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_REQUEST,
                        "Unsupported sort field: " + order.getProperty());
            }

            Sort.Order mapped = new Sort.Order(order.getDirection(), property);
            if (order.isIgnoreCase()) {
                mapped = mapped.ignoreCase();
            }
            mapped = switch (order.getNullHandling()) {
                case NULLS_FIRST -> mapped.nullsFirst();
                case NULLS_LAST -> mapped.nullsLast();
                default -> mapped.nullsNative();
            };
            orders.add(mapped);
        });

        return orders.isEmpty()
                ? Sort.by(Sort.Order.desc("createdAt"), Sort.Order.asc("id"))
                : Sort.by(orders);
    }
}
```

In this example, clients may only sort by four public names. `created` maps to `createdAt`, and `customer` maps to `customer.name`. Any field outside the allow-list is rejected with `400 Bad Request`. If you need to support `nullsFirst`/`nullsLast`, decide on a clear policy and verify whether the datastore supports it before passing the hint.

The controller can apply the policy before calling the repository:

This is a method fragment inside a controller; the controller needs to inject `OrderSortPolicy` and `OrderRepository`.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Page<Order> all(Pageable pageable) {
    Sort safeSort = ensureStableSort(
            orderSortPolicy.toDomainSort(pageable.getSort()));
    Pageable safePageable = PageRequest.of(
            pageable.getPageNumber(), pageable.getPageSize(), safeSort);
    return orderRepository.findAll(safePageable);
}
```

In real applications, enforce page size limits and sort field validation in a shared web/service layer to avoid duplicating logic across endpoints.

## 12. Combining Multi-Criteria Sorting with Filters

Filters determine the result set; sorting determines the order within that set. Example:

```http
GET /orders?status=PAID&customerId=C-105&sort=createdAt,desc&sort=id,asc
```

The request fetches only paid orders for customer `C-105`, then orders them by creation timestamp descending and ID ascending.

The controller receives the filters and `Pageable` separately:

```java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping
Page<Order> search(
        @RequestParam(required = false) OrderStatus status,
        @RequestParam(required = false) UUID customerId,
        Pageable pageable) {
    return orderService.search(status, customerId, pageable);
}
```

The `status` and `customerId` query parameters do not automatically become sort criteria. `Pageable` carries page, size, and sort; the service receives the separate filters to construct the query.

## 13. Preserving Sort in Spring HATEOAS Pagination Links

When an endpoint returns `Page<T>`, `PagedResourcesAssembler` can convert the result into a `PagedModel` with navigation links:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;

// Method fragment inside a controller.
PagedModel<EntityModel<OrderRepresentation>> all(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderRepository.findAll(pageable);
    return pagedAssembler.toModel(page, orderModelAssembler);
}
```

`PagedResourcesAssembler` uses the pagination metadata from `Page` to generate `self`, `first`, `prev`, `next`, and `last` links when appropriate. Because sort criteria are part of `Pageable`, navigation links must preserve those criteria.

Example HAL links for the next page:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.test/orders?page=0&size=20&sort=status,asc&sort=createdAt,desc&sort=id,asc"
    },
    "next": {
      "href": "https://api.example.test/orders?page=1&size=20&sort=status,asc&sort=createdAt,desc&sort=id,asc"
    }
  }
}
```

Clients should follow the `next` link provided by the server. Do not construct `page=page+1` manually and do not drop sort or filter query parameters. That lets the server change routes or parameter names while clients continue navigating reliably through hypermedia.

## 14. Testing Multi-Criteria Sorting

Tests should verify the actual priority order, not merely that the response contains data. You can create test data with ties on the first and second criteria:

| ID | Status | Created at |
| --- | --- | --- |
| `O-3` | PAID | 2026-01-10T10:00:00Z |
| `O-1` | PAID | 2026-01-10T10:00:00Z |
| `O-2` | PAID | 2026-01-09T10:00:00Z |
| `O-4` | PENDING | 2026-01-11T10:00:00Z |

With `status ASC`, `createdAt DESC`, `id ASC`, the expected order is `O-1`, `O-3`, `O-2`, `O-4` if ascending enum/status order places `PAID` before `PENDING`.

A unit test can verify that `Sort` is constructed properly:

```java
import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Sort;

import static org.assertj.core.api.Assertions.assertThat;

class OrderSortPolicyTest {

    @Test
    void buildsSortWithPrimarySecondaryAndTieBreaker() {
        Sort requested = Sort.by(
                Sort.Order.asc("status"),
                Sort.Order.desc("createdAt"),
                Sort.Order.asc("id"));
        Sort sort = new OrderSortPolicy().toDomainSort(requested);

        assertThat(sort.stream().map(Sort.Order::getProperty).toList())
                .containsExactly("status", "createdAt", "id");
        assertThat(sort.getOrderFor("status").getDirection())
                .isEqualTo(Sort.Direction.ASC);
        assertThat(sort.getOrderFor("createdAt").getDirection())
                .isEqualTo(Sort.Direction.DESC);
        assertThat(sort.getOrderFor("id").getDirection())
                .isEqualTo(Sort.Direction.ASC);
    }
}
```

This unit test checks declaration order and direction. Add repository integration tests to confirm the datastore actually returns records in the expected order.

With Spring MVC and `MockMvc`, you can verify that pagination links preserve sorting:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderSortingHypermediaTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void preservesSortCriteriaInNextLink() throws Exception {
        mockMvc.perform(get("/orders")
                        .param("page", "0")
                        .param("size", "2")
                        .param("sort", "status,asc")
                        .param("sort", "createdAt,desc")
                        .param("sort", "id,asc")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.next.href")
                        .value(containsString("sort=status")))
                .andExpect(jsonPath("$._links.next.href")
                        .value(containsString("createdAt")))
                .andExpect(jsonPath("$._links.next.href")
                        .value(containsString("id")));
    }
}
```

The test needs at least three matching records so that a first page of size two includes a `next` link. Data must be prepared in a test fixture or test database. If the framework URL-encodes commas in `href`, inspect the decoded value or use assertions suited to the encoding instead of relying on raw substrings.

## 15. Common Pitfalls

**Reversing priority order:** `status` and `createdAt` cannot be swapped if you want the same result. The first criterion has the highest priority.

**Sorting only by non-unique fields when paginating:** items with equal values may shift positions across requests. Add a tie-breaker such as `id`.

**Sending one sort parameter and assuming all criteria apply:** check the resolver syntax. Repeating `sort` for each criterion is clear and explicit.

**Not restricting client-supplied sort fields:** internal property names may leak or trigger expensive queries. Use an allow-list and map public names.

**Assuming ignoreCase/nullsLast behave identically across databases:** this capability depends on the datastore. Test in an environment close to production.

**Dropping sort criteria in next/prev links:** clients will browse the dataset in a different order. Preserve sort query parameters in links.

**Confusing filters with sorting:** filters narrow the result set; sorting only orders that set. Keep the two separate in controllers and services.

**Believing a tie-breaker prevents all page drift:** offset pagination can still shift when records are inserted or deleted between requests. Consider cursor pagination for highly volatile data.

## 16. Implementation Checklist

- Define primary, secondary, and tie-breaker criteria according to business requirements.
- Use multiple `Sort.Order` instances in exact priority order.
- Use multiple `sort` query parameters so clients can send multiple criteria.
- Combine `Sort` with `Pageable` for paginated queries.
- Set defaults with `@SortDefault.SortDefaults` when needed.
- Append a unique tie-breaker if the client does not supply one.
- Allow only sort fields present in a public allow-list.
- Use `ignoreCase()` and null handling only when supported by the datastore and tested.
- Verify sorting on nested properties and custom queries.
- Use `PagedResourcesAssembler` to build `PagedModel` and navigation links.
- Preserve sorting and filters in `next`, `prev`, and `self` links.
- Test data ordering in the repository and hypermedia links in the response.

Multi-criteria sorting produces more meaningful and stable ordering for REST collections. When Spring Data receives `Sort.Order` entries in proper priority order, the API restricts allowed sort fields, and Spring HATEOAS preserves those criteria in pagination links, clients can browse data consistently without having to build sorting rules or URLs themselves.
