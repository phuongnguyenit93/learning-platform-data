# Passing Filters Safely

## Objectives

Search APIs typically receive filter conditions from the query string, such as order status, customer name, or total amount range. Because these values come from clients, they must be treated as untrusted input. Concatenating them directly into JPQL, SQL, property names, or sort expressions exposes the application to injection, unintended queries, or leaking out-of-scope data.

In Spring HATEOAS, filters also interact with pagination and navigation: `next`, `prev`, and `self` links must preserve the active search criteria so clients keep browsing the same result set.

After this lesson, you will be able to:

- Design a filter DTO with explicit types and validation.
- Distinguish filter values from field names, operators, and sort properties.
- Use Spring Data JPA `Specification` and the Criteria API to build parameterized predicates.
- Allowlist the fields, operators, and sort properties permitted by the API.
- Handle wildcard characters in `LIKE` searches.
- Combine filters with `Pageable`, `PagedResourcesAssembler`, and HAL links.
- Test valid filters, invalid filters, and injection-like inputs.

## Why Must Filters Be Passed Safely?

Suppose a client sends:

~~~http
GET /api/orders?status=PAID&customerName=An&minTotal=100000
Accept: application/hal+json
~~~

The server needs to find paid orders whose customer name contains "An" and whose total is at least 100,000. The values `PAID`, `An`, and `100000` are data inputs. They must never arbitrarily dictate query structure.

Distinguish between two kinds of input:

| Input kind | Example | How to control |
|---|---|---|
| Data values | PAID, An, 100000 | Bind parameters, validate type, length, and value range. |
| Query structure | status, totalAmount, contains, desc | Select from a server-defined allowlist. |

Prepared statements or the Criteria API protect data values from being interpreted as SQL syntax. They do not automatically make an arbitrary property name or operator valid. Safe filtering therefore requires both layers: binding values and restricting query structure.

Never accept raw `where` clauses, SQL column names, JPQL fragments, or `Sort` expressions from clients and concatenate them into queries. The API contract should expose business-level filters, not the database's internal query language.

## Using a Typed Filter DTO

For an order search endpoint, define supported filters in a dedicated request model:

~~~java
import java.math.BigDecimal;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Size;

public record OrderFilter(
        OrderStatus status,
        @Size(max = 80) String customerName,
        @DecimalMin("0.00") BigDecimal minTotal,
        @DecimalMin("0.00") BigDecimal maxTotal) {

    @AssertTrue(message = "minTotal must be less than or equal to maxTotal")
    public boolean isTotalRangeValid() {
        return minTotal == null
                || maxTotal == null
                || minTotal.compareTo(maxTotal) <= 0;
    }
}
~~~

Each field has a clear purpose:

- `status` is an enum, so clients can only pass declared statuses.
- `customerName` has a length limit to prevent oversized search strings.
- `minTotal` and `maxTotal` are `BigDecimal`, suitable for monetary amounts.
- `isTotalRangeValid()` validates the relationship between the two bounds rather than checking each field in isolation.

The controller receives the filter via `@ModelAttribute`:

~~~java
import jakarta.validation.Valid;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;

    @GetMapping("/api/orders")
    PagedModel<EntityModel<OrderResponse>> search(
            @Valid @ModelAttribute OrderFilter filter,
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> page = orderService.search(filter, pageable);
        return pagedAssembler.toModel(page, orderAssembler);
    }
}
~~~

Spring MVC binds query parameters into the properties of the filter DTO and `Pageable`. With `@Valid`, invalid input enters Spring MVC's binding/validation error flow; the API should normalize these errors into `400` responses with clear messages.

A filter DTO bounds the input surface. Clients can only send conditions advertised by the model, while the server controls how each condition becomes a predicate. Never use a JPA entity as a filter object because entities can contain internal properties that do not belong to the search contract.

## Building Safe Predicates with Specification

Spring Data JPA provides `Specification<T>` to construct query conditions using the Criteria API. Filter values are passed into `CriteriaBuilder` methods instead of being concatenated into SQL strings:

~~~java
import java.math.BigDecimal;
import java.util.Locale;

import org.springframework.data.jpa.domain.Specification;

final class OrderSpecifications {

    private OrderSpecifications() {
    }

    static Specification<Order> hasStatus(OrderStatus status) {
        return (root, query, cb) -> status == null
                ? cb.conjunction()
                : cb.equal(root.get("status"), status);
    }

    static Specification<Order> customerNameContains(String name) {
        if (name == null || name.isBlank()) {
            return (root, query, cb) -> cb.conjunction();
        }

        String pattern = "%"
                + escapeLike(name.trim().toLowerCase(Locale.ROOT))
                + "%";

        return (root, query, cb) -> cb.like(
                cb.lower(root.<String>get("customerName")),
                pattern,
                '\\');
    }

    static Specification<Order> totalAtLeast(BigDecimal minTotal) {
        return (root, query, cb) -> minTotal == null
                ? cb.conjunction()
                : cb.greaterThanOrEqualTo(
                        root.<BigDecimal>get("totalAmount"),
                        minTotal);
    }

    static Specification<Order> totalAtMost(BigDecimal maxTotal) {
        return (root, query, cb) -> maxTotal == null
                ? cb.conjunction()
                : cb.lessThanOrEqualTo(
                        root.<BigDecimal>get("totalAmount"),
                        maxTotal);
    }

    private static String escapeLike(String value) {
        return value
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_");
    }
}
~~~

Each specification builds a single predicate. When `customerName` is absent, `cb.conjunction()` evaluates to an always-true predicate and does not filter by name. When present, the value is turned into a pattern and passed to `CriteriaBuilder.like(...)` along with an escape character.

The service combines the conditions:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService {

    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    Page<Order> search(OrderFilter filter, Pageable pageable) {
        OrderSortPolicy.validate(pageable);

        Specification<Order> specification =
                OrderSpecifications.hasStatus(filter.status())
                        .and(OrderSpecifications.customerNameContains(
                                filter.customerName()))
                        .and(OrderSpecifications.totalAtLeast(
                                filter.minTotal()))
                        .and(OrderSpecifications.totalAtMost(
                                filter.maxTotal()));

        return repository.findAll(specification, pageable);
    }
}
~~~

The repository must support `JpaSpecificationExecutor`:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

interface OrderRepository
        extends JpaRepository<Order, UUID>,
                JpaSpecificationExecutor<Order> {
}
~~~

`Specification` uses the Criteria API to produce parameterized queries. Values such as customer name or amount are treated as data, never as query syntax. The property names in the example (`status`, `customerName`, `totalAmount`) are server-hardcoded constants; never replace them with raw field names received directly from requests.

## Handling Wildcards in LIKE

Parameter binding prevents search strings from becoming SQL syntax, yet `%` and `_` still act as wildcards inside `LIKE` expressions:

- `%` matches zero or more characters.
- `_` matches a single character.

If a user searches for `An_`, they likely want the literal string containing an underscore rather than using `_` as a wildcard. `escapeLike(...)` in the previous example escapes backslash, `%`, and `_`, and then `CriteriaBuilder` receives the backslash escape character.

If your product intentionally offers wildcard search, document the syntax clearly and bound query complexity. Do not accidentally let wildcard characters widen search scope, trigger expensive scans, or return unexpected matches.

## Allowlisting Fields and Operators

A generic filter API sometimes accepts a form such as:

~~~http
GET /api/orders?field=totalAmount&operator=gte&value=100000
~~~

This design is more flexible than a fixed DTO, but `field` and `operator` represent query structure. Never pass them straight into `root.get(field)`, `JpaSort.unsafe(...)`, JPQL, or SQL. Map them through an allowlist:

~~~java
enum OrderFilterField {
    STATUS,
    CREATED_AT,
    TOTAL_AMOUNT,
    CUSTOMER_NAME
}

enum FilterOperator {
    EQ,
    GTE,
    LTE,
    CONTAINS
}
~~~

Next, define supported field/operator pairs. Example:

| Field | Allowed operators | Value type |
|---|---|---|
| STATUS | EQ | OrderStatus |
| CREATED_AT | GTE, LTE | LocalDate or Instant per contract |
| TOTAL_AMOUNT | EQ, GTE, LTE | BigDecimal |
| CUSTOMER_NAME | CONTAINS | Length-bounded string |

The server must validate the field, the operator, and the value type. Not every operator makes sense on every field; for example, `CONTAINS` does not fit monetary amounts, and `GTE` does not fit status enums.

If a field or operator is outside the allowlist, return `400 Bad Request` with a clear input error. Do not silently ignore invalid filters, as clients may assume the condition was applied and receive a broader result set than expected.

For most business APIs, a typed filter DTO like `OrderFilter` is easier to validate and document than a custom query language. Build a generic filter only when the product genuinely needs flexible condition composition.

## Passing Sort Safely with Pageable

Sorting is also client-supplied input. Example:

~~~http
GET /api/orders?sort=createdAt,desc
~~~

Do not let clients sort by arbitrary entity properties. Some properties may be sensitive, unindexed, cause expensive joins, or sit outside the public contract.

Validate each sort property against an allowlist before passing `Pageable` to the repository:

~~~java
import java.util.Set;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

final class OrderSortPolicy {

    private static final Set<String> ALLOWED_PROPERTIES =
            Set.of("createdAt", "status", "totalAmount");

    private OrderSortPolicy() {
    }

    static void validate(Pageable pageable) {
        for (Sort.Order order : pageable.getSort()) {
            if (!ALLOWED_PROPERTIES.contains(order.getProperty())) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_REQUEST,
                        "Unsupported sort property");
            }
        }
    }
}
~~~

The service calls `OrderSortPolicy.validate(pageable)` before executing the query. `Sort.Direction` is resolved by Spring to `ASC` or `DESC`; properties still require an allowlist. If the API wants friendlier sort names than persistence property names, map public aliases to fixed server-side properties.

Avoid `JpaSort.unsafe(...)` with request input. That API permits sort expressions that bypass normal checks; only use it for fixed server-controlled expressions when truly necessary.

In addition to a sort allowlist, cap page size on the resolver:

~~~properties
spring.data.web.pageable.default-page-size=20
spring.data.web.pageable.max-page-size=100
~~~

Length-bounded filters, a sort allowlist, and a maximum page size bound the cost of any search request.

## Combining Filters with PagedResourcesAssembler

The controller can accept both the filter and `Pageable`. The service produces a `Page<Order>` from validated predicates, and `PagedResourcesAssembler` converts the result into a `PagedModel`:

~~~java
@GetMapping("/api/orders")
PagedModel<EntityModel<OrderResponse>> search(
        @Valid @ModelAttribute OrderFilter filter,
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.search(filter, pageable);
    return pagedAssembler.toModel(page, orderAssembler);
}
~~~

The HAL response contains assembled items, page metadata, and navigation links. Request example:

~~~http
GET /api/orders?status=PAID&customerName=An&minTotal=100000&page=0&size=20&sort=createdAt,desc
Accept: application/hal+json
~~~

`self`, `next`, `prev`, and `last` links must preserve active filters alongside `size` and `sort`. `PagedResourcesAssembler` builds links from the current request and `Pageable`; test actual hrefs to confirm business query parameters are retained under your application's configuration.

When building search links or link templates manually, use a URI builder and pass each validated query parameter individually. Never concatenate query strings by hand, as spaces, `&`, `%`, or Unicode characters can be misinterpreted during URI construction.

Clients should follow the `href` in the `next` relation instead of incrementing `page` and reassembling every filter themselves. The server controls how search parameters are preserved across hypermedia links.

## Filters Do Not Replace Authorization

Filters determine the result set based on search criteria, not security boundaries. For instance, a user could send another customer's `customerId` or omit a `tenant` filter altogether. The server must constrain queries based on the caller's identity and permissions:

~~~java
Specification<Order> specification =
        OrderSpecifications.hasStatus(filter.status())
                .and(OrderSpecifications.customerNameContains(
                        filter.customerName()))
                .and((root, query, cb) ->
                        cb.equal(root.get("tenantId"), currentTenantId));
~~~

`currentTenantId` must be obtained from the security context or a trusted server-side component, never taken directly from a client-supplied tenant parameter. If a user is not allowed to access an order, no combination of other filters may expose that order.

Include only publicly allowed filters in the DTO. Never let clients filter on fields like `internalNote`, `passwordHash`, `accessToken`, or other internal attributes. Error messages must also never disclose table names, column names, SQL statements, or stack traces.

## Testing Safe Filtering

MockMvc can verify that valid requests are applied properly and that responses retain pagination links:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders")
                .param("status", "PAID")
                .param("customerName", "An")
                .param("minTotal", "100000")
                .param("page", "0")
                .param("size", "10")
                .param("sort", "createdAt,desc")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.page.size").value(10))
        .andExpect(jsonPath("$._links.self.href").exists());
~~~

Cases to cover:

- Non-enum status or unparseable monetary amount returns 400.
- `minTotal` greater than `maxTotal` is rejected.
- Search strings exceeding the length limit are rejected.
- Sort properties outside the allowlist return 400.
- Unsupported fields or operators in generic filters return 400.
- SQL-injection-like values are treated as literal data and do not alter query structure.
- `%`, `_`, and escape characters in searches follow documented `LIKE` rules.
- Tenant-scoped filters cannot read another tenant's data.
- `next` links preserve filters, sort, and size; only `page` changes.
- Page sizes exceeding the limit follow the resolver policy.

For injection tests, do not assert only HTTP 200. Verify that results include only literal matches, contain no out-of-scope data, and leave query structure unchanged. Use integration tests against a test database to verify the actual predicates.

## Common Pitfalls

- **Concatenating filters into SQL/JPQL:** use parameter binding or the Criteria API; never interpolate client values into query strings.
- **Letting clients send arbitrary column names:** allowlist fields and map aliases to fixed properties.
- **Letting clients send arbitrary operators:** validate allowed field/operator pairs and value types.
- **Using sort properties without validation:** restrict sorting with an allowlist; avoid `JpaSort.unsafe` with client input.
- **Forgetting LIKE wildcards:** `%` and `_` remain wildcards even when values are bound. Escape them if the API performs literal matching.
- **Not bounding filter size:** limit string length, condition count, date range span, and page size.
- **Ignoring invalid filters:** return 400 instead of silently dropping conditions and returning a wider dataset.
- **Treating filters as authorization:** always add tenant/permission predicates from a trusted server-side context.
- **Dropping filters in page links:** test `next` and `prev` hrefs with realistic query parameters.
- **Concatenating URLs manually:** use URI builders to encode query values properly.

## Workflow for Passing Filters Safely

1. Identify the search criteria that genuinely belong to the API contract.
2. Create a typed filter DTO with length bounds and cross-field validation.
3. Bind values via repository parameters or the Criteria API; never concatenate SQL/JPQL strings.
4. Allowlist fields, operators, and sort properties; reject unsupported query structures.
5. Escape `LIKE` wildcards when searches must match literals.
6. Apply tenant scope and authorization from the server-side security context.
7. Combine filters with `Pageable` and `PagedResourcesAssembler` to build `PagedModel`.
8. Test invalid inputs, injection-like values, tenant boundaries, and filter preservation in HAL links.

Passing filters safely means clients choose values within the contract advertised by the server, while the server retains control over query structure and data scope. When filter DTOs, the Criteria API, allowlists, and HAL pagination links are designed consistently, the API remains discoverable while mitigating injection, expensive queries, and data leaks.
