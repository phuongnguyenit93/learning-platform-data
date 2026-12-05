# Optional Filters

Optional filters allow clients to query a resource collection using one or more criteria without having to supply every criterion on every request. For example, an orders endpoint might filter by status, customer, creation date range, or total amount. A client can send only the status, combine status with customer, or omit all filters to get the default list.

In Spring HATEOAS, filtering itself is handled by the controller, query layer, and repository; HATEOAS is responsible for advertising the search path and navigation links. A well-designed API keeps filter criteria consistent across the current request, the `search` link, and pagination links. When a client follows the `next` link, it must continue viewing the same filtered result set instead of accidentally falling back to an unfiltered list.

This lesson covers receiving optional parameters in Spring MVC, distinguishing missing parameters from empty values, normalizing and validating criteria, composing query predicates with Spring Data JPA `Specification`, advertising a search URI template, preserving filters in pagination links, and testing the hypermedia contract.

## 1. What Are Optional Filters?

An optional filter is a query criterion that a client may either supply or omit. Example:

~~~http
GET /orders
GET /orders?status=PROCESSING
GET /orders?customerId=8f6b2c1a-4d6e-4a11-9b55-1c3a9d77e021
GET /orders?status=PROCESSING&customerId=8f6b2c1a-4d6e-4a11-9b55-1c3a9d77e021
GET /orders?createdFrom=2026-01-01&createdTo=2026-01-31
~~~

All requests target the same collection endpoint, but each request defines a different subset.

Example contract for an orders endpoint:

| Parameter | Type | Meaning |
|---|---|---|
| status | OrderStatus | Filter by order status |
| customerId | UUID | Filter by customer |
| createdFrom | LocalDate | Start creation date, inclusive |
| createdTo | LocalDate | End creation date, inclusive |
| minTotal | BigDecimal | Minimum total amount |
| maxTotal | BigDecimal | Maximum total amount |
| page | Integer | Result page |
| size | Integer | Number of items per page |
| sort | String | Sort field and direction |

Clients only send the parameters they need. The server applies the received criteria and returns the corresponding collection.

Optional filters differ from creating separate endpoints for each combination of conditions. Instead of maintaining dedicated endpoints for processing orders, customer orders, monthly orders, and processing orders for a customer, the API can expose one search endpoint with composable parameters.

## 2. Distinguishing Missing, Empty, and Invalid Parameters

One of the most important design decisions is defining the meaning of input values.

| Request | Recommended interpretation |
|---|---|
| No status | No status condition applied |
| status=PROCESSING | Only return processing orders |
| status= | Empty value; either reject or normalize to no filter per contract |
| status=UNKNOWN | Invalid enum value, typically returns 400 |
| No customerId | Do not filter by customer |
| customerId=abc | Malformed UUID, returns 400 |
| minTotal=100 and maxTotal=50 | Invalid range, returns 400 |

Do not leave empty-string behavior up to chance in parameter converters. Specify clearly:

- An omitted parameter means the condition is ignored.
- A parameter with a valid value produces the corresponding predicate.
- An empty parameter is normalized or rejected according to a consistent rule.
- A malformed or conflicting parameter returns a client error, typically `400 Bad Request`.

If the API treats an empty string as equivalent to omitting the filter, normalize it before building the query. If an empty string is invalid input, return an explicit error instead of silently ignoring it.

### 2.1. Filtering Records with Null Values

An omitted parameter usually means no predicate is applied. Therefore, do not use an empty value to mean both "do not filter" and "only return records with no customer". If you need to filter for null relationships, publish an explicit criterion such as **customerAssigned=false** or **customerIdIsNull=true**.

Example:

~~~java
if (Boolean.TRUE.equals(filter.customerAssigned())) {
    predicates.add(cb.isNotNull(root.get("customer")));
} else if (Boolean.FALSE.equals(filter.customerAssigned())) {
    predicates.add(cb.isNull(root.get("customer")));
}
~~~

Add the **Boolean customerAssigned** property to the filter object. That clearly separates three states: `null` means do not filter by customer; `true` returns only records with a customer; `false` returns only records without a customer.

## 3. Receiving Optional Parameters in Spring MVC

In Spring MVC, use **@RequestParam(required = false)** to declare an optional parameter.

~~~java
@GetMapping("/orders")
public CollectionModel<EntityModel<OrderRepresentation>> search(
        @RequestParam(required = false) OrderStatus status,
        @RequestParam(required = false) UUID customerId) {

    // Create filter and execute query
}
~~~

If the client omits `status` or `customerId`, Spring MVC passes `null` for the corresponding argument. The controller can use those values to decide which conditions to apply.

You can specify the parameter name explicitly:

~~~java
@RequestParam(name = "createdFrom", required = false)
@DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
LocalDate createdFrom
~~~

The public query parameter name then does not depend on the Java variable name. This is helpful when the API needs to keep parameter names stable across refactorings.

### 3.3. Multi-Valued Filters

Spring MVC can bind multiple values with the same name into a `List` or `Collection`:

~~~java
@RequestParam(name = "status", required = false)
List<OrderStatus> statuses
~~~

Clients can send repeated parameters:

~~~http
GET /orders?status=NEW&status=PROCESSING
~~~

This is the default composite style. Spring HATEOAS also supports non-composite style, where values are comma-separated. Use **@NonComposite** if the API chooses that representation:

~~~java
import org.springframework.hateoas.NonComposite;

@RequestParam(name = "status", required = false)
@NonComposite
List<OrderStatus> statuses
~~~

Requests can then look like **?status=NEW,PROCESSING**. Pick one convention and use it consistently across controllers, URI templates, clients, and tests. For values that may contain commas, verify encoding and actual parsing behavior.

This is a variation of the single-`status` filter contract in earlier examples. If the API supports multiple statuses, change the `status` field in the filter object to `Collection<OrderStatus>` and use an `IN` predicate:

~~~java
if (filter.statuses() != null && !filter.statuses().isEmpty()) {
    predicates.add(root.get("status").in(filter.statuses()));
}
~~~

### 3.1. Using Optional<T>

You can use `java.util.Optional` to express explicitly that a parameter may be absent:

~~~java
@GetMapping("/orders")
public CollectionModel<EntityModel<OrderRepresentation>> search(
        @RequestParam Optional<OrderStatus> status,
        @RequestParam Optional<UUID> customerId,
        @RequestParam Optional<Boolean> customerAssigned) {

    OrderFilter filter = new OrderFilter(
        status.orElse(null),
        customerId.orElse(null),
        customerAssigned.orElse(null),
        null,
        null,
        null,
        null
    );

    // Query using the filter
}
~~~

In Spring MVC, an `Optional` parameter is treated as optional. However, when there are many criteria and data normalization is needed, a filter DTO is usually easier to manage than passing a long parameter list across layers.

Do not use `Optional` as a substitute for validation. Submitted values must still be checked for format, valid ranges, and cross-field consistency.

### 3.2. Using defaultValue When a True Default Exists

You can use `defaultValue` when the API defines an actual default value:

~~~java
@RequestParam(defaultValue = "20") int size
~~~

If the client omits `size`, the server uses `20`. When `defaultValue` is present, the parameter is treated as optional.

Do not use `defaultValue` to blur the distinction between "no filter" and "filter by a specific value". For example, defaulting `status` to `PROCESSING` makes a request without `status` return only processing orders, even though clients may expect all statuses.

## 4. Grouping Criteria into a Filter Object

When an endpoint accepts many parameters, group them into a single object to pass across application layers.

~~~java
public record OrderFilter(
    OrderStatus status,
    UUID customerId,
    Boolean customerAssigned,
    LocalDate createdFrom,
    LocalDate createdTo,
    BigDecimal minTotal,
    BigDecimal maxTotal
) {}
~~~

The controller receives HTTP parameters and constructs the filter object:

~~~java
@GetMapping("/orders")
public PagedModel<EntityModel<OrderRepresentation>> search(
        @RequestParam(required = false) OrderStatus status,
        @RequestParam(required = false) UUID customerId,
        @RequestParam(required = false) Boolean customerAssigned,
        @RequestParam(required = false)
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
        LocalDate createdFrom,
        @RequestParam(required = false)
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
        LocalDate createdTo,
        @RequestParam(required = false) BigDecimal minTotal,
        @RequestParam(required = false) BigDecimal maxTotal,
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    OrderFilter filter = new OrderFilter(
        status,
        customerId,
        customerAssigned,
        createdFrom,
        createdTo,
        minTotal,
        maxTotal
    );

    // Validate filter, query, and build PagedModel
}
~~~

A filter object belongs to the application layer, not the persistence layer. It can be used by services, query components, and tests without depending directly on an HTTP request.

If multiple endpoints share the same filter, place the filter object in an appropriate application-layer package. Avoid having services accept `HttpServletRequest` or read query parameters directly from the web context.

## 5. Normalizing and Validating Filters

Before running a query, validate conditions that could produce nonsensical results or waste resources.

Example:

~~~java
import org.springframework.stereotype.Component;

@Component
public class OrderFilterValidator {

    public void validate(OrderFilter filter) {
        if (filter.customerId() != null
                && Boolean.FALSE.equals(filter.customerAssigned())) {
            throw new InvalidOrderFilterException(
                "Cannot specify customerId when customerAssigned=false"
            );
        }

        if (filter.createdFrom() != null
                && filter.createdTo() != null
                && filter.createdFrom().isAfter(filter.createdTo())) {
            throw new InvalidOrderFilterException(
                "createdFrom must be less than or equal to createdTo"
            );
        }

        if (filter.minTotal() != null
            && filter.maxTotal() != null
            && filter.minTotal().compareTo(filter.maxTotal()) > 0) {
            throw new InvalidOrderFilterException(
                "minTotal must not be greater than maxTotal"
            );
        }

        if (filter.minTotal() != null
            && filter.minTotal().signum() < 0) {
            throw new InvalidOrderFilterException(
                "minTotal must not be negative"
            );
        }

        if (filter.maxTotal() != null
                && filter.maxTotal().signum() < 0) {
            throw new InvalidOrderFilterException(
                "maxTotal must not be negative"
            );
        }
    }
}
~~~

Validation rules should cover:

- Valid ordering of date ranges.
- No contradiction between `customerId` and `customerAssigned`.
- Minimum values not exceeding maximum values.
- Monetary amounts within allowed business bounds.
- Valid enum values.
- Page size within allowed limits.
- Reasonable length limits on search strings.
- Maximum element count on ID lists.

For free-text parameters, you can trim whitespace and normalize case according to field semantics. Do not silently transform values in ways that alter search meaning, such as stripping accents or adding wildcards that the API has not documented.

Input errors should be mapped consistently to `400 Bad Request` with details identifying the invalid parameter. Do not return an empty collection for a malformed request, as that causes clients to confuse "no results" with "invalid filter".

## 6. Composing Query Predicates with Spring Data JPA Specification

As the number of criteria grows, creating a separate repository method for every filter combination becomes hard to maintain. Spring Data JPA `Specification` lets you compose predicates dynamically for only the criteria actually supplied.

`Specification` fits well when filters must be combined dynamically. For one or two fixed criteria, a derived query method or JPQL may be simpler. Choose the querying mechanism based on actual complexity rather than forcing every endpoint into a generic query builder.

The repository must extend `JpaSpecificationExecutor`:

~~~java
public interface OrderRepository
        extends JpaRepository<Order, UUID>,
                JpaSpecificationExecutor<Order> {
}
~~~

Building a specification from the filter object:

~~~java
public final class OrderSpecifications {

    private OrderSpecifications() {
    }

    public static Specification<Order> from(OrderFilter filter) {
        return (root, query, cb) -> {
            List<Predicate> predicates = new ArrayList<>();

            if (filter.status() != null) {
                predicates.add(
                    cb.equal(root.get("status"), filter.status())
                );
            }

            if (filter.customerId() != null) {
                predicates.add(
                    cb.equal(
                        root.get("customer").get("id"),
                        filter.customerId()
                    )
                );
            }

            if (Boolean.TRUE.equals(filter.customerAssigned())) {
                predicates.add(cb.isNotNull(root.get("customer")));
            } else if (Boolean.FALSE.equals(filter.customerAssigned())) {
                predicates.add(cb.isNull(root.get("customer")));
            }

            if (filter.createdFrom() != null) {
                LocalDateTime from =
                    filter.createdFrom().atStartOfDay();

                predicates.add(
                    cb.greaterThanOrEqualTo(
                        root.get("createdAt"),
                        from
                    )
                );
            }

            if (filter.createdTo() != null) {
                LocalDateTime until =
                    filter.createdTo().plusDays(1).atStartOfDay();

                predicates.add(
                    cb.lessThan(
                        root.get("createdAt"),
                        until
                    )
                );
            }

            if (filter.minTotal() != null) {
                predicates.add(
                    cb.greaterThanOrEqualTo(
                        root.get("total"),
                        filter.minTotal()
                    )
                );
            }

            if (filter.maxTotal() != null) {
                predicates.add(
                    cb.lessThanOrEqualTo(
                        root.get("total"),
                        filter.maxTotal()
                    )
                );
            }

            return cb.and(predicates.toArray(Predicate[]::new));
        };
    }
}
~~~

Key imports:

~~~java
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

import jakarta.persistence.criteria.Predicate;
import org.springframework.data.jpa.domain.Specification;
~~~

Each predicate is added only when its corresponding criterion is present. When the filter has no criteria, the predicate list is empty and `cb.and(...)` yields an unrestricted condition, so the query returns the default set.

For `createdTo`, the example uses the start of the following day with a less-than comparison. This includes every instant on the end date without guessing timestamp precision such as `23:59:59.999`.

The example assumes `createdAt` is a `LocalDateTime` in the application's consistent timezone convention. If the system stores `Instant` or UTC timestamps, convert boundary dates using the explicitly defined business timezone before building predicates.

Property names inside `root.get(...)` must match the actual JPA entity model. In larger projects, you can use the JPA static metamodel to prevent typos when renaming fields.

## 7. Executing Filtered and Paginated Queries

The service receives the filter and `Pageable`, then delegates to the repository:

~~~java
@Service
public class OrderQueryService {

    private final OrderRepository repository;
    private final OrderFilterValidator filterValidator;

    public OrderQueryService(
            OrderRepository repository,
            OrderFilterValidator filterValidator) {
        this.repository = repository;
        this.filterValidator = filterValidator;
    }

    public Page<Order> search(
            OrderFilter filter,
            Pageable pageable) {

        filterValidator.validate(filter);

        Specification<Order> specification =
            OrderSpecifications.from(filter);

        return repository.findAll(specification, pageable);
    }
}
~~~

The controller converts `Page` into `PagedModel`:

~~~java
Page<Order> page = queryService.search(filter, pageable);

return pagedAssembler.toModel(page, orderModelAssembler);
~~~

`PagedResourcesAssembler` builds the paginated representation and navigation links based on the current request. When using custom query parameters, verify that filter parameters still appear in `next`, `prev`, `first`, and `last` links. If the application supplies a custom base link to the assembler, that link must contain all active filters.

Filtering and pagination solve two separate concerns:

- Filtering determines the matching result set.
- `Pageable` determines which slice of that set is returned and in what order.

Even when no filters are supplied, a collection endpoint should still cap page size and enforce a stable default sort order. Never let an unparameterized `GET /orders` request accidentally load an entire table.

When a client follows the `next` link, the server must apply the exact same filter criteria as the previous page. Dropping filters causes the client to jump into a different result set mid-navigation.

## 8. Publishing Search Links with URI Templates

A hypermedia API should advertise search capabilities through link relations rather than forcing clients to guess endpoint paths and query parameter names.

HAL example:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders?status=PROCESSING&page=0&size=20"
    },
    "search": {
      "href": "/orders{?status,customerId,customerAssigned,createdFrom,createdTo,minTotal,maxTotal,page,size,sort}",
      "templated": true
    }
  }
}
~~~

The `search` relation tells the client that this link supports querying. The URI template lists the variables the client can supply. The client does not need to know how query strings are ordered or whether the server uses `page`/`size` or another mechanism, provided the template is advertised accurately.

You can construct the template explicitly:

~~~java
Link search = Link.of(
    "/orders{?status,customerId,customerAssigned,createdFrom,createdTo,minTotal,maxTotal,page,size,sort}",
    IanaLinkRelations.SEARCH
);
~~~

In real applications, avoid hardcoding path strings if mappings can change. You can derive the base URI from the controller mapping with `WebMvcLinkBuilder` and then attach the appropriate template variables. Test the final link to confirm the expected variables are advertised.

If an endpoint uses a parameter name that differs from the Java field name, the template must use the public query parameter name. For example, with `@RequestParam(name = "createdFrom")`, the URI template must declare `createdFrom`.

## 9. Building Search Links from Controller Mappings

With Spring MVC, `WebMvcLinkBuilder` can generate links from controller mappings. Example controller with a `search` method:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping
    public PagedModel<EntityModel<OrderRepresentation>> search(
            @RequestParam(required = false) OrderStatus status,
            @RequestParam(required = false) UUID customerId,
            @RequestParam(required = false) Boolean customerAssigned,
            @RequestParam(required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
            LocalDate createdFrom,
            @RequestParam(required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
            LocalDate createdTo,
            @RequestParam(required = false) BigDecimal minTotal,
            @RequestParam(required = false) BigDecimal maxTotal,
            Pageable pageable) {
        // Search
    }
}
~~~

You can reference the handler method to build the search link:

~~~java
Link search = linkTo(
    methodOn(OrderController.class).search(
        null,
        null,
        null,
        null,
        null,
        null,
        null,
        null
    )
).withRel(IanaLinkRelations.SEARCH);
~~~

The `null` values in the proxy call represent optional query parameters that have not been provided. Spring HATEOAS can render them as a URI template using the handler mapping metadata and parameter annotations.

Verify the actual variables via `Link.getVariableNames()` or the HAL response. In particular, `Pageable` may be handled by Spring Data web integration; the names for `page`, `size`, and `sort` depend on the `PageableHandlerMethodArgumentResolver` configuration. Do not assume default names if the application has renamed or reformatted pagination parameters.

Example link assertion in a unit test:

~~~java
assertThat(search.isTemplated()).isTrue();
assertThat(search.getVariableNames())
    .contains(
        "status",
        "customerId",
        "customerAssigned",
        "createdFrom",
        "createdTo",
        "minTotal",
        "maxTotal"
    );
~~~

If the API builds URI templates manually, tests should verify both the filter variables and the pagination variables.

### 9.1. Declaring Optional Query Parameters in Affordances

If the API exposes search operations through an affordance-capable media type such as HAL-FORMS, you can describe each query parameter with **QueryParameter.optional(...)**. This clearly indicates which parameters clients may omit.

~~~java
import org.springframework.hateoas.Affordances;
import org.springframework.hateoas.QueryParameter;
import org.springframework.http.HttpMethod;

Link collection = linkTo(OrderController.class).withSelfRel();

Link search = Affordances.of(collection)
    .afford(HttpMethod.GET)
    .withOutput(OrderRepresentation.class)
    .addParameters(
        QueryParameter.optional("status"),
        QueryParameter.optional("customerId"),
        QueryParameter.optional("customerAssigned"),
        QueryParameter.optional("createdFrom"),
        QueryParameter.optional("createdTo"),
        QueryParameter.optional("minTotal"),
        QueryParameter.optional("maxTotal"),
        QueryParameter.optional("page"),
        QueryParameter.optional("size"),
        QueryParameter.optional("sort")
    )
    .withName("search")
    .toLink();
~~~

Here, the affordance describes a GET operation on the collection and marks the search criteria as optional. Affordance-capable media types can translate this metadata into machine-readable operation descriptions for clients. For plain HAL JSON, publish the URI template in the `search` link as shown in the previous section; do not assume plain HAL renders full affordance metadata automatically.

Both approaches complement each other: URI templates tell clients which variable names can fill the `href`, while affordances describe the HTTP operation and its parameters for media types that support them.

## 10. Preserving Filters in Pagination Links

Suppose a client requests:

~~~http
GET /orders?status=PROCESSING&customerId=CUS-7&page=0&size=20
~~~

The `next` link must continue including `status` and `customerId`:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders?status=PROCESSING&customerId=CUS-7&page=0&size=20"
    },
    "next": {
      "href": "/orders?status=PROCESSING&customerId=CUS-7&page=1&size=20"
    }
  }
}
~~~

If the `next` link only contains `page=1&size=20`, the client loses its search context. This produces a subtle bug because the response remains valid HTTP/HAL while the items no longer belong to the filtered set.

`PagedResourcesAssembler` typically builds pagination links from the current request URI and updates the page parameter. If you supply a custom base link, pass one that retains the active filters. When using a custom resolver or renamed query parameters, test how the assembler constructs URLs under that configuration.

An important rule: every navigation link within a result page must describe the same underlying query, differing only in pagination position or in sorting if the client explicitly changes it.

## 11. Combining Filters with Sorting

Filtering and sorting commonly appear together. Filters define the result set, while sorting defines the ordering of that set.

Example:

~~~http
GET /orders?status=PROCESSING&sort=createdAt,desc&sort=total,asc
~~~

Spring Data `Pageable` can accept multiple `sort` parameters. If using `Sort` separately, the controller can accept:

~~~java
@RequestParam(required = false) OrderStatus status,
Sort sort
~~~

When returning a `PagedModel`, the sort order must be preserved in `next` and `prev` links. If pagination links drop `sort`, pages can become unstable or return items in a different order.

Define a whitelist of allowed sort fields. Never let clients sort arbitrarily by any entity property, especially internal fields or expensive associations. If the API advertises `sort=createdAt,desc`, ensure `createdAt` is a stably supported property name.

When datasets contain many records with duplicate sort values, add a stable secondary key such as `id` to reduce items shifting across pages when data changes.

## 12. Limiting and Protecting Filters

Optional filters do not mean clients may query every field arbitrarily.

Typical safeguards include:

- Whitelisting filterable and sortable fields.
- Capping search string lengths.
- Capping the number of values in list-based filters.
- Capping page size.
- Rejecting overly wide date ranges if queries cause heavy load.
- Never exposing filters over data the user is not authorized to view.
- Using parameter binding and the Criteria API rather than concatenating SQL from input.
- Enforcing authorization in the query layer so out-of-scope records are never loaded.

For example, if an endpoint only supports filtering by `status` and `customerId`, a client cannot append `internalFlag` and expect the server to apply it. The API only honors defined and documented filters.

Never use query parameters as a substitute for authorization. A client can submit someone else's `customerId`; the service or repository must enforce data scoping according to the caller's permissions.

## 13. Testing Optional Filters

Tests should cover individual criteria, combinations of multiple criteria, unfiltered requests, and invalid inputs.

Example with MockMvc:

~~~java
mockMvc.perform(get("/orders")
        .param("status", "PROCESSING")
        .param("customerId", customerId.toString())
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.search.href").exists())
    .andExpect(jsonPath("$._embedded.orders").isArray());
~~~

Testing an unfiltered request:

~~~java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

Testing invalid input:

~~~java
mockMvc.perform(get("/orders")
        .param("customerId", "not-a-uuid"))
    .andExpect(status().isBadRequest());
~~~

Testing an invalid date range:

~~~java
mockMvc.perform(get("/orders")
        .param("createdFrom", "2026-02-01")
        .param("createdTo", "2026-01-01"))
    .andExpect(status().isBadRequest());
~~~

Tests should verify that the collection contents actually match the criteria, not merely that the status is 200. Use fixtures with multiple distinct statuses and customers to catch cases where the server drops a predicate.

## 14. Testing That Pagination Links Preserve Filters

This is a critical test for any API combining filtering and pagination:

~~~java
mockMvc.perform(get("/orders")
        .param("status", "PROCESSING")
        .param("customerId", customerId.toString())
        .param("customerAssigned", "true")
        .param("page", "0")
        .param("size", "2")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.next.href").exists())
    .andExpect(jsonPath("$._links.next.href")
        .value(org.hamcrest.Matchers.containsString("status=PROCESSING")))
    .andExpect(jsonPath("$._links.next.href")
        .value(org.hamcrest.Matchers.containsString(
            "customerId=" + customerId
        )))
    .andExpect(jsonPath("$._links.next.href")
        .value(org.hamcrest.Matchers.containsString("customerAssigned=true")));
~~~

This test checks the `next` link only when the fixture contains enough results to produce a second page. If there is only one page, the `next` relation should not appear, which is the expected behavior.

Follow up by sending the next request using the `href` from the `next` link instead of manually building `page=1`. Then verify that the returned items still satisfy `status` and `customerId`. This tests both the hypermedia contract and the actual endpoint behavior.

## 15. Common Pitfalls

| Pitfall | Consequence | How to Fix |
|---|---|---|
| Making optional filters required | Clients must send unnecessary criteria | Use `required=false` or `Optional` |
| Not distinguishing absent from empty string | Unpredictable filter behavior | Normalize or explicitly reject empty values |
| Applying undocumented default filters | Unfiltered requests unexpectedly narrow results | Only set defaults when part of the contract |
| Creating a repository method for every combination | Method count explodes quickly | Compose `Specification` or a query builder |
| Concatenating SQL strings from input | Injection risk and query errors | Use Criteria API / parameter binding |
| Not validating min vs. max relationships | Queries return meaningless results | Validate filters before querying |
| `next` links dropping filters | Clients jump to a different result set | Preserve query parameters in pagination links |
| Search template missing variable names | Clients do not know which filters are supported | Verify variable names and HAL response |
| Allowing arbitrary sorting | Exposes fields or creates expensive queries | Whitelist sort properties |
| Asserting only HTTP status | Fails to detect dropped predicates | Assert content and navigation links |
| Using filters in place of authorization | Clients can query out-of-scope data | Enforce authorization at server/service/query layer |

## 16. Workflow for Implementing Optional Filters

When adding filters to a collection endpoint, follow these steps in order:

1. Define supported criteria and public query parameter names.
2. Specify the meaning of absent, empty, and invalid parameters.
3. Receive parameters via `@RequestParam(required = false)` or a filter object.
4. Normalize and validate criteria, including min/max and from/to relationships.
5. Compose predicates in the service or query layer using `Specification` or an appropriate query mechanism.
6. Apply `Pageable` and whitelist sort fields.
7. Convert results to `PagedModel` using `PagedResourcesAssembler`.
8. Publish the `search` relation with a URI template listing supported filters.
9. Ensure pagination links preserve active filters.
10. Test unfiltered requests, single filters, filter combinations, invalid inputs, and `next`/`prev` links.

Optional filters allow a single collection endpoint to serve many query needs without coupling clients to separate routes for every condition combination. When parameters are normalized clearly, queries are composed safely, and hypermedia links preserve filter context, clients can discover and navigate consistent results. Spring HATEOAS advertises search relations and pagination links, while Spring MVC and the query layer interpret and execute the filter criteria.

## References

- [Spring HATEOAS Reference Documentation – URI templates and WebMvcLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [WebMvcLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [Spring Data JPA Specifications](https://docs.spring.io/spring-data/jpa/reference/jpa/specifications.html)
- [Spring Data JPA JpaSpecificationExecutor API](https://docs.spring.io/spring-data/jpa/reference/api/java/org/springframework/data/jpa/repository/JpaSpecificationExecutor.html)
- [Spring Data Web Support and Pagination](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html)
- [Spring Framework @RequestParam](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestparam.html)
- [Spring HATEOAS QueryParameter API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/QueryParameter.html)
- [Spring HATEOAS Affordances API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Affordances.html)
