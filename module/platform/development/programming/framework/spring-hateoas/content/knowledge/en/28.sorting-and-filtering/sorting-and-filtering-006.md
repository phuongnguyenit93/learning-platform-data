# Required Filters

## Objectives

After this lesson, you will be able to design collection endpoints that require clients to supply mandatory filter criteria, distinguish missing parameters from empty or invalid values, bind query parameters into a filter object, combine filters with `Pageable`, generate HAL responses with navigation links, and test the contract using MockMvc.

## 1. What Are Required Filters?

A collection endpoint may require one or more criteria before executing a query. For example, an order search API might require the client to specify a status and a date range:

```http
GET /orders?status=PENDING&from=2026-10-01&to=2026-10-31&page=0&size=20
Accept: application/hal+json
```

In this example:

- `status` restricts results by order status.
- `from` and `to` define the target date range.
- `page` and `size` determine the slice of data to retrieve.
- `sort` can optionally specify a sort order.

A filter is required when the server rejects a query if that criterion is missing. For example, a reporting API may only permit querying within a date range, or an order lookup API may require a status to bound the result set.

Contract example:

| Parameter | Required | Meaning |
|---|---|---|
| `status` | Yes | Order status |
| `from` | Yes | Start date, inclusive |
| `to` | Yes | End date, inclusive |
| `page` | No | Defaults to the first page |
| `size` | No | Uses the endpoint's default page size |
| `sort` | No | Uses the default order if omitted by the client |

Whether a filter is required or optional is part of the API contract. Clients need to know which parameters must be sent for a valid request, and the server must return consistent errors when those requirements are not met.

## 2. Distinguishing Missing, Empty, and Invalid Values

These three cases are not the same:

1. **Missing parameter:** the request does not contain `status`.
2. **Empty value:** the request contains `status=` with no content.
3. **Invalid value:** the request contains `status=UNKNOWN`, whereas the API only accepts defined statuses.

In Spring MVC, `@RequestParam` defaults to `required = true`. If the parameter is absent, the framework typically returns a 400 error before invoking the controller method:

```java
@GetMapping("/orders")
public List<OrderView> search(
        @RequestParam("status") OrderStatus status) {
    // ...
}
```

A request missing `status` will fail to bind. However, empty values and unconvertible values must be checked explicitly depending on the parameter type and converter in use. Never assume `required = true` means every non-null input is valid.

For enum parameters, a string that does not match an enum constant triggers a conversion failure and is usually mapped to 400. For free-text strings, check for empty or whitespace-only values. For dates, check both format and the relationship between the two date bounds.

An endpoint with a well-defined contract should return clear errors for all three cases, such as:

- Missing `status`: report that a required parameter was not provided.
- `status=`: report that the value must not be blank.
- `status=UNKNOWN`: report an unsupported status.
- `from` after `to`: report an invalid date range.

## 3. Grouping Filters into a Request Model

When an endpoint has multiple filters, using `@ModelAttribute` to bind query parameters into a criteria object keeps the controller signature concise and easy to extend.

Example record holding search criteria:

```java
import java.time.LocalDate;

import jakarta.validation.constraints.NotNull;

import org.springframework.format.annotation.DateTimeFormat;

public record OrderSearchCriteria(
        @NotNull OrderStatus status,

        @NotNull
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
        LocalDate from,

        @NotNull
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
        LocalDate to
) {
}
```

Meaning of the annotations:

- `@NotNull` requires the field to have a value after binding.
- `@DateTimeFormat` specifies that dates are passed in ISO `yyyy-MM-dd` format.
- `OrderStatus` restricts the status to enum values supported by the application.

The controller accepts the model and enables validation:

```java
@GetMapping("/orders")
public PagedModel<EntityModel<OrderView>> searchOrders(
        @Valid @ModelAttribute OrderSearchCriteria criteria,
        @PageableDefault(size = 20, sort = "createdAt",
                direction = Sort.Direction.DESC) Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    validateDateRange(criteria);

    Page<Order> result = orderService.search(criteria, pageable);

    return pagedAssembler.toModel(result, orderModelAssembler);
}
```

In a Spring MVC application with Jakarta Bean Validation, `@Valid` triggers constraint checking on the model attribute. When validation fails, the request typically results in a 400 response. Cross-field rules such as `from` being on or before `to` should be checked additionally in the service, controller, or a class-level validator.

Example date range check:

```java
private void validateDateRange(OrderSearchCriteria criteria) {
    if (criteria.from().isAfter(criteria.to())) {
        throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "'from' must be on or before 'to'"
        );
    }
}
```

If your project uses a different Spring Framework or validation configuration, verify the corresponding mechanism that activates method/model validation. Do not rely on annotations if a Bean Validation provider is not present in the application.

## 4. Declaring Required Parameters Directly with @RequestParam

For small endpoints with only one or two filters, declaring parameters directly can be more readable than a request model:

```java
@GetMapping("/orders")
public PagedModel<EntityModel<OrderView>> searchOrders(
        @RequestParam("status") OrderStatus status,
        @RequestParam("from")
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
        @RequestParam("to")
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to,
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    if (from.isAfter(to)) {
        throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "'from' must be on or before 'to'"
        );
    }

    Page<Order> result =
            orderService.search(status, from, to, pageable);

    return pagedAssembler.toModel(result, orderModelAssembler);
}
```

Because `required` defaults to `true`, all three parameters are mandatory. You can write `required = true` explicitly to make the contract obvious when reading the code:

```java
@RequestParam(name = "status", required = true) OrderStatus status
```

Use a request model when filters grow or holistic validation is needed. Use `@RequestParam` directly when the parameter count is small and parameters are independent. Both approaches require clear rules for empty values, unconvertible values, and cross-field constraints.

## 5. Applying Filters in the Query Layer

Never accept filters and then ignore them when calling the repository. Required filters must participate in the actual query so the server returns only matching records.

With Spring Data JPA, the repository can extend `JpaSpecificationExecutor`:

```java
public interface OrderRepository
        extends JpaRepository<Order, UUID>,
                JpaSpecificationExecutor<Order> {
}
```

The service builds a specification from the required criteria:

```java
@Service
public class OrderService {

    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public Page<Order> search(
            OrderSearchCriteria criteria,
            Pageable pageable) {

        LocalDateTime start = criteria.from().atStartOfDay();
        LocalDateTime endExclusive =
                criteria.to().plusDays(1).atStartOfDay();

        Specification<Order> filter = (root, query, cb) -> cb.and(
                cb.equal(root.get("status"), criteria.status()),
                cb.greaterThanOrEqualTo(
                        root.<LocalDateTime>get("createdAt"), start),
                cb.lessThan(
                        root.<LocalDateTime>get("createdAt"), endExclusive)
        );

        return repository.findAll(filter, pageable);
    }
}
```

The date range is converted into a half-open interval: from the start of `from` (inclusive) to the start of the day after `to` (exclusive). This covers the entire end date without guessing millisecond or nanosecond precision on the timestamp column.

If the database column is `LocalDate` instead of `LocalDateTime`, compare dates directly. If data is stored in UTC or with timezones, determine the business timezone before converting dates into timestamps.

Required filters should be combined with AND when the contract requires all criteria to match. If the API also has optional filters, add predicates only when the corresponding parameters are supplied.

## 6. Combining Filters with Pageable and HAL

Filters determine the result set; `Pageable` determines which slice of that set is returned. Both concepts work together in the same query:

```java
@GetMapping(value = "/orders", produces = MediaTypes.HAL_JSON_VALUE)
public PagedModel<EntityModel<OrderView>> searchOrders(
        @Valid @ModelAttribute OrderSearchCriteria criteria,
        @PageableDefault(size = 20, sort = "createdAt",
                direction = Sort.Direction.DESC) Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    validateDateRange(criteria);

    Page<Order> page = orderService.search(criteria, pageable);

    return pagedAssembler.toModel(page, orderModelAssembler);
}
```

A HAL response might look like:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "order-42",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "/orders/order-42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders?status=PENDING&from=2026-10-01&to=2026-10-31&page=0&size=20"
    },
    "next": {
      "href": "/orders?status=PENDING&from=2026-10-01&to=2026-10-31&page=1&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 37,
    "totalPages": 2,
    "number": 0
  }
}
```

Pagination links must continue representing the same result set. When a client follows `next`, required filters such as `status`, `from`, and `to` must be retained. If a link drops a filter, the next request may return a different dataset or fail due to a missing parameter.

`PagedResourcesAssembler` creates the `PagedModel` and navigation links based on the request and pageable resolver. Verify that the actual response preserves filter query parameters, especially when the application uses custom resolvers, filter objects, or custom link builders.

## 7. Advertising Search Capabilities to Clients

If an endpoint requires multiple filters, clients need to know which fields must be sent before calling it. You can document query parameters in OpenAPI, or publish a search link with a URI template.

Example templated HAL link:

```json
{
  "_links": {
    "search": {
      "href": "/orders{?status,from,to,page,size,sort}",
      "templated": true
    }
  }
}
```

The URI template shows the query variables clients can expand. However, template syntax alone does not fully express which fields are required or what validation rules apply. Document required fields or publish templates with input metadata.

If clients need a discoverable form, HAL-FORMS can describe the search template with required properties:

```java
Link search = linkTo(methodOn(OrderController.class)
        .searchOrders(null, Pageable.unpaged(), null))
        .withRel("search");

Link searchForm = Affordances.of(search)
        .afford(methodOn(OrderController.class)
                .searchOrders(null, Pageable.unpaged(), null))
        .withInput(OrderSearchCriteria.class)
        .withName("search")
        .toLink();
```

This example shows how to attach an input type to a search affordance; adjust the method signature and placeholder arguments to match your actual controller. For the template to accurately describe required fields, the input DTO needs validation metadata such as `@NotNull` or `@NotBlank`, and the endpoint must support HAL-FORMS in content negotiation.

HAL-FORMS helps clients discover template properties, but the server must still validate incoming requests. Metadata only guides clients to build valid requests; it does not replace controller and service constraints.

## 8. Distinguishing Business Filters from Authorization

A required filter does not create a security boundary on its own. For example, requiring `customerId` or `tenantId` in the query string does not mean the client is authorized to view data belonging to that customer or tenant.

Do not rely on client-supplied filters to make authorization decisions:

```java
// Do not use a query parameter as proof of authorization.
@GetMapping("/orders")
public Page<Order> getOrders(
        @RequestParam UUID tenantId,
        Pageable pageable) {
    return repository.findByTenantId(tenantId, pageable);
}
```

If data is partitioned by user or tenant, obtain the allowed scope from the principal or security context, then include it in the query:

```java
UUID tenantId = currentUser.requireTenantId();

return repository.findByTenantIdAndStatus(
        tenantId,
        criteria.status(),
        pageable
);
```

In this example, `currentUser` is an application component retrieving the authenticated tenant. Clients may send business filters such as status or date range, while the server independently determines which tenant the user is permitted to access.

Principles:

- Filters specify what data the client wants within its permitted scope.
- Authorization determines which data scope the client is allowed to access.
- The server must verify permissions on every request, even when the client follows a previously issued link.
- Never expose data or embedded resources beyond the current principal's permissions.

## 9. Controlling Sort and Page Size

When combining required filters with pagination, still restrict query control parameters:

```yaml
spring:
  data:
    web:
      pageable:
        default-page-size: 20
        max-page-size: 100
```

Capping page size prevents clients from requesting tens of thousands of records in one response. For sorting, allow only properties advertised by the API. Example:

```java
private static final Set<String> ALLOWED_SORTS =
        Set.of("createdAt", "total", "status");

private void validateSort(Pageable pageable) {
    boolean unsupported = pageable.getSort().stream()
            .anyMatch(order -> !ALLOWED_SORTS.contains(order.getProperty()));

    if (unsupported) {
        throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "Unsupported sort property"
        );
    }
}
```

Call `validateSort(pageable)` before querying. Never concatenate raw `sort` strings from requests into SQL. Spring Data receives a structured `Sort`, yet the API should still restrict which properties clients are allowed to sort by.

For expensive filters, consider capping the maximum date range or requiring an additional business partitioning criterion. Those limits must be clearly documented in the contract so clients know how to form valid requests.

## 10. Testing Required Filters with MockMvc

Tests should verify that valid requests return the expected data, while requests with missing or invalid filters are rejected.

Valid request example:

```java
mockMvc.perform(get("/orders")
        .param("status", "PENDING")
        .param("from", "2026-10-01")
        .param("to", "2026-10-31")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href")
            .value(containsString("status=PENDING")))
    .andExpect(jsonPath("$._links.self.href")
            .value(containsString("from=2026-10-01")))
    .andExpect(jsonPath("$._links.next.href").exists());
```

This test assumes enough data exists for a next page. If there is only one page, do not require a `next` relation.

Testing a missing required filter:

```java
mockMvc.perform(get("/orders")
        .param("from", "2026-10-01")
        .param("to", "2026-10-31")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isBadRequest());
```

Testing an invalid date range:

```java
mockMvc.perform(get("/orders")
        .param("status", "PENDING")
        .param("from", "2026-10-31")
        .param("to", "2026-10-01")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isBadRequest());
```

Testing an invalid enum value:

```java
mockMvc.perform(get("/orders")
        .param("status", "UNKNOWN")
        .param("from", "2026-10-01")
        .param("to", "2026-10-31")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isBadRequest());
```

Additional tests to include:

1. Empty or whitespace-only values are rejected.
2. Malformed dates return 400.
3. Filters actually constrain repository results, not just link strings.
4. `self` and `next` links retain all required filters.
5. Sort properties outside the allowlist are rejected.
6. Page sizes exceeding the limit are handled as configured.
7. Unauthorized users cannot read out-of-scope data, even by modifying filters.

## 11. Common Pitfalls

**Using `required = false` for a business-required filter.** The endpoint may run overly broad queries when clients omit the criterion. Make the parameter required or validate the request model.

**Assuming required means non-empty.** A parameter can be present yet empty. Use enums, constraints, or explicit validation on values.

**Validating filters in the controller without applying them in the query.** Responses may include non-matching records. Ensure every required filter participates in the specification or repository query.

**Concatenating pagination links manually.** Next links can drop filters, sorting, or context paths. Use `PagedResourcesAssembler` and test generated hrefs.

**Confusing filters with authorization.** Clients can alter `tenantId` or `customerId`. Derive permission scopes from the principal and enforce them on the server.

**Failing to validate relationships between filters.** Individual values may be valid on their own yet invalid together, such as `from` after `to`. Add cross-field validation.

**Not capping sort and page size.** Clients could trigger expensive queries or sort by internal properties. Whitelist sort fields and configure max page size.

**Publishing a URI template without indicating which fields are required.** A template lists URI variables; it does not fully express validation rules. Use API documentation or HAL-FORMS metadata to advertise requirements.

## 12. Design Principles

- Define clearly which filters are required and which are optional.
- Distinguish missing, empty, malformed, and business-invalid parameters.
- Use `@RequestParam` for small endpoints or `@ModelAttribute` with a DTO when criteria grow.
- Use Bean Validation for required values and check cross-field rules in the service or validator.
- Apply filters in the actual repository query.
- Combine filters with `Pageable` and `PagedResourcesAssembler` to build HAL with navigation links.
- Ensure pagination links preserve filters, sorting, and search criteria.
- Separate business filters from authorization; obtain tenant/access scope from the security context.
- Cap page sizes and whitelist sort properties.
- Test valid requests, missing filters, invalid values, and HAL links with MockMvc.

## Conclusion

Required filters define the conditions clients must provide before the server executes a collection query. Spring MVC supports presence checks with `@RequestParam` and multi-criteria binding with `@ModelAttribute`; Bean Validation and services handle empty values, malformed inputs, and cross-field rules. When combined with `Pageable` and `PagedResourcesAssembler`, HAL responses must retain filters in navigation links so clients keep browsing the same result set. Always apply filters in queries, keep them separate from authorization, and test error cases as part of the API contract.

## References

- [Spring Framework Reference – Request Parameters and Model Attributes](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestparam.html)
- [Spring Data Commons Reference – Web Support](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)
- [Spring HATEOAS Reference – Pagination](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.paged-resources)
- [Jakarta Bean Validation Specification](https://jakarta.ee/specifications/bean-validation/)
