# Designing a Search Endpoint with Spring HATEOAS

A search endpoint lets clients query a collection by criteria such as status, customer name, date range, sort order, and pagination. In a hypermedia-driven REST API, the server must advertise both the search endpoint and how clients pass criteria. Spring HATEOAS supports this via the **`search` link relation** and **URI templates**, and can also describe a search form via affordances when using HAL-FORMS.

This lesson builds an order search endpoint at `/orders` that accepts optional query parameters, returns a `PagedModel`, and advertises a link so clients can discover search capabilities without guessing URLs.

## 1. Search endpoints in a REST API

A collection endpoint typically supports two access patterns:

- Fetching the collection with default criteria.
- Searching a subset of the collection using client-supplied filters.

Example:

~~~http
GET /orders?status=PAID&customer=nguyen&page=0&size=20&sort=createdAt,desc
~~~

This request finds paid orders whose customer name matches the keyword `nguyen`, fetches the first page of up to 20 items, and sorts by creation timestamp descending.

A search endpoint is usually a `GET` on the collection resource. Search criteria belong in the query string because they describe the result set the client wants to read. The endpoint neither creates nor modifies orders.

A simple contract might look like this:

| Query parameter | Data type | Meaning |
|---|---|---|
| `status` | Enum | Filter by status |
| `customer` | String | Search by customer name or code |
| `createdFrom` | ISO date | Creation start date |
| `createdTo` | ISO date | Creation end date |
| `page` | Integer | Page to retrieve |
| `size` | Integer | Number of items per page |
| `sort` | String, repeatable | Property and sort direction |

Query parameter names and types are part of the API contract. Choose stable, self-explanatory names that do not depend on database column names.

## 2. Why do searches usually use GET?

GET fits read-only operations. It carries safe and idempotent semantics in HTTP: repeating the same request does not ask the server to alter business state.

Example:

~~~http
GET /orders?status=PAID&createdFrom=2026-01-01
~~~

Key benefits of GET:

- URLs can be bookmarked or shared.
- Proxies and caches can apply caching policies for read requests.
- Clients can trace requests and search links using standard HTTP tooling.
- Query parameters are explicitly expressed in URI templates.

Do not send a request body with GET to hold filters. GET body behavior lacks consistent semantics across servers, proxies, and clients.

Query strings can appear in access logs, browser history, and certain referrer headers. Never put passwords, tokens, sensitive personal data, or confidential content in search parameters. For very large filters or confidential inputs, consider a separate POST search contract and carefully evaluate caching, logging, and HTTP semantics implications.

## 3. Designing clear query parameters

Query parameters should express search criteria following a consistent convention.

Example:

~~~http
GET /orders?status=PAID&status=SHIPPED&customer=an&createdFrom=2026-01-01&createdTo=2026-03-31
~~~

Useful guidelines:

- Use a single date format, such as ISO-8601 `yyyy-MM-dd`.
- Clarify whether date ranges are inclusive at both boundaries.
- Clarify string matching behavior: exact, starts-with, or contains.
- Clarify whether a query parameter is repeatable or single-valued.
- Specify how empty values and whitespace are handled.
- Use `page`, `size`, and `sort` consistently with Spring Data Web unless there is a compelling reason to differ.

For instance, a date-range filter is commonly interpreted as:

~~~text
createdFrom <= createdAt <= createdTo
~~~

If stored timestamps include time-of-day and time zones, convert start/end dates into explicit timezone-aware time ranges in the service layer. Avoid string-based date comparisons or ad-hoc timestamp truncation inside controllers.

## 4. Declaring a controller accepting filters and Pageable

Spring MVC can bind query parameters to `@RequestParam` arguments. Spring Data Web automatically binds `page`, `size`, and `sort` into `Pageable`.

~~~java
import java.time.LocalDate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler orderAssembler) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping
    PagedModel<EntityModel<OrderDto>> search(
            @RequestParam(required = false) OrderStatus status,
            @RequestParam(required = false) String customer,
            @RequestParam(required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
            LocalDate createdFrom,
            @RequestParam(required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
            LocalDate createdTo,
            @PageableDefault(
                size = 20,
                sort = "createdAt",
                direction = Sort.Direction.DESC
            ) Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        OrderSearchCriteria criteria = new OrderSearchCriteria(
            status, customer, createdFrom, createdTo
        );

        validate(criteria);
        validateSort(pageable);

        Page<Order> page = orderService.search(criteria, pageable);

        PagedModel<EntityModel<OrderDto>> model =
            pagedAssembler.toModel(page, orderAssembler);

        model.add(searchLink());
        return model;
    }
}
~~~

`OrderSearchCriteria` groups the filters into an object so the service receives a clear contract:

~~~java
public record OrderSearchCriteria(
    OrderStatus status,
    String customer,
    LocalDate createdFrom,
    LocalDate createdTo
) {}
~~~

The controller handles HTTP input binding and returning representations. The service implements search rules, and the repository executes the query. This separation keeps query logic and complex string processing out of controllers.

## 5. Building search queries in the service/repository

With Spring Data JPA, a repository can extend `JpaSpecificationExecutor` to combine optional filters with `Pageable`.

~~~java
public interface OrderRepository
        extends JpaRepository<Order, Long>,
                JpaSpecificationExecutor<Order> {
}
~~~

A `Specification` can add predicates conditionally based on the submitted filters:

~~~java
import java.util.Locale;

public Page<Order> search(
        OrderSearchCriteria criteria,
        Pageable pageable) {

    Specification<Order> specification = (root, query, cb) -> {
        List<Predicate> predicates = new ArrayList<>();

        if (criteria.status() != null) {
            predicates.add(
                cb.equal(root.get("status"), criteria.status())
            );
        }

        if (criteria.customer() != null
                && !criteria.customer().isBlank()) {
            Join<Order, Customer> customer =
                root.join("customer", JoinType.INNER);

            predicates.add(
                cb.like(
                    cb.lower(customer.get("name")),
                    "%" + criteria.customer().trim().toLowerCase(Locale.ROOT) + "%"
                )
            );
        }

        if (criteria.createdFrom() != null) {
            predicates.add(
                cb.greaterThanOrEqualTo(
                    root.get("createdAt"),
                    criteria.createdFrom().atStartOfDay()
                )
            );
        }

        if (criteria.createdTo() != null) {
            predicates.add(
                cb.lessThan(
                    root.get("createdAt"),
                    criteria.createdTo().plusDays(1).atStartOfDay()
                )
            );
        }

        return cb.and(predicates.toArray(Predicate[]::new));
    };

    return orderRepository.findAll(specification, pageable);
}
~~~

This example assumes `createdAt` is a `LocalDateTime` and the `createdTo` filter covers the entire selected day. If the entity uses `Instant`, `OffsetDateTime`, or another type, convert date boundaries according to the business timezone before constructing predicates.

Spring Data applies `Pageable` inside the query, so the database handles filtering, sorting, and page slicing. Never load all orders into Java memory only to filter, sort, and paginate them in code.

## 6. Validating filters and bounding queries

A search endpoint is a public contract. Never accept arbitrary input without bounds.

Common validations include:

- `createdFrom` must not be after `createdTo`.
- Search strings have a reasonable maximum length.
- Enums accept only valid values.
- `size` has an upper bound to avoid oversized queries.
- `sort` accepts only properties advertised by the API.
- Repeated filter counts are capped if the endpoint supports collections.
- Whitespace and letter casing are normalized per business rules.

Example validating date ranges and keywords:

~~~java
private void validate(OrderSearchCriteria criteria) {
    if (criteria.createdFrom() != null
            && criteria.createdTo() != null
            && criteria.createdFrom().isAfter(criteria.createdTo())) {
        throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST,
            "createdFrom must be before or equal to createdTo"
        );
    }

    if (criteria.customer() != null
            && criteria.customer().length() > 100) {
        throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST,
            "customer query is too long"
        );
    }
}
~~~

For sorting, use an allowlist so clients can pick only designed properties:

~~~java
private static final Set<String> ALLOWED_SORTS = Set.of(
    "id",
    "status",
    "createdAt",
    "totalAmount"
);

private void validateSort(Pageable pageable) {
    for (Sort.Order order : pageable.getSort()) {
        if (!ALLOWED_SORTS.contains(order.getProperty())) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "Unsupported sort property"
            );
        }
    }
}
~~~

Spring Data binds filter values as query parameters, whereas sort keys can directly affect the `ORDER BY` clause. Never concatenate client-supplied sort strings into SQL or turn arbitrary input into `JpaSort.unsafe(...)`.

## 7. Advertising a search link with an IANA relation

Clients need to know where to start searching. Instead of hardcoding `/orders` in the client application, the server can advertise a link with the `search` relation.

Spring HATEOAS provides the `IanaLinkRelations.SEARCH` constant. This relation indicates that the target resource can be used to search within the context of the current link and related resources.

Example:

~~~java
Link searchLink = Link.of(
    "/orders",
    IanaLinkRelations.SEARCH
);
~~~

In HAL, the link looks like:

~~~json
{
  "_links": {
    "search": {
      "href": "/orders"
    }
  }
}
~~~

This link only advertises the entry point. Clients still need to know which query parameters the endpoint supports. To describe parameters without forcing clients to guess, use a URI template.

## 8. Describing search parameters with a URI template

RFC 6570 URI templates let a link advertise the variables clients can supply when expanding the URI.

Example:

~~~text
/orders{?status,customer,createdFrom,createdTo,page,size,sort}
~~~

The `{? ... }` part declares optional query parameters. Clients can supply some or all of these variables depending on their needs.

Building the link in Spring HATEOAS:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.UriTemplate;

Link searchLink = Link.of(
    UriTemplate.of(
        "/orders{?status,customer,createdFrom,createdTo,page,size,sort}"
    ),
    IanaLinkRelations.SEARCH
);
~~~

Links containing a URI template are recognized as templated by Spring HATEOAS. When serialized to HAL, the response can include:

~~~json
{
  "_links": {
    "search": {
      "href": "/orders{?status,customer,createdFrom,createdTo,page,size,sort}",
      "templated": true
    }
  }
}
~~~

The client reads variable names from the template and expands the link according to its search criteria. It does not have to guess endpoints or query string layouts.

## 9. Building a URI template from controller mappings

To avoid repeating the `/orders` path, derive the collection URI from the controller mapping using `WebMvcLinkBuilder`, then append query variables.

~~~java
import java.net.URI;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.UriTemplate;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;

private Link searchLink() {
    URI collectionUri = linkTo(OrderController.class).toUri();

    UriTemplate template = UriTemplate.of(
        collectionUri
            + "{?status,customer,createdFrom,createdTo,page,size,sort}"
    );

    return Link.of(template, IanaLinkRelations.SEARCH);
}
~~~

The example assumes `OrderController` has the class-level `/orders` mapping. `linkTo(OrderController.class)` resolves the base URI from the controller mapping and current request. When the mapping changes, links are built from the updated mapping rather than duplicating a stale URL string in multiple places.

If a controller has complex mappings or multiple search routes, extract dedicated helpers for each route and test the serialized template output.

## 10. Attaching the search link to PagedModel

The search link is commonly advertised on collection representations or the API root. For paginated search results, you can add the `search` link to `PagedModel` alongside the navigation links generated by `PagedResourcesAssembler`.

~~~java
PagedModel<EntityModel<OrderDto>> model =
    pagedAssembler.toModel(page, orderAssembler);

model.add(searchLink());

return model;
~~~

A HAL response can contain `self`, `search`, and `next` links together:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PAID",
        "_links": {
          "self": {
            "href": "/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders?status=PAID&page=0&size=20&sort=createdAt,desc"
    },
    "search": {
      "href": "/orders{?status,customer,createdFrom,createdTo,page,size,sort}",
      "templated": true
    },
    "next": {
      "href": "/orders?status=PAID&page=1&size=20&sort=createdAt,desc"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 57,
    "totalPages": 3,
    "number": 0
  }
}
~~~

The three links serve different purposes:

| Relation | Meaning |
|---|---|
| `self` | The concrete query that produced the current page |
| `search` | The entry point for a new query with optional parameters |
| `next` | The next page of the current query |

Clients can follow `next` to continue the current query or expand `search` to start a new one.

## 11. Expanding the URI template on the client side

Spring HATEOAS `Link` provides APIs to inspect variables and expand URI templates. Example:

~~~java
Link searchLink = Link.of(
    UriTemplate.of("/orders{?status,customer,page,size}"),
    IanaLinkRelations.SEARCH
);

Map<String, Object> parameters = Map.of(
    "status", "PAID",
    "customer", "an",
    "page", 0,
    "size", 20
);

Link expanded = searchLink.expand(parameters);
~~~

The expanded URI looks like:

~~~text
/orders?status=PAID&customer=an&page=0&size=20
~~~

If an optional variable is omitted from the map, it will not appear in the resulting URI. Spring HATEOAS also lets you check:

~~~java
searchLink.isTemplated();
searchLink.getVariableNames();
~~~

Values must be properly encoded per URI rules. Never concatenate query strings manually from user input, because spaces, `&`, `+`, Unicode characters, or special characters can break the URL or alter parameter meanings.

## 12. Collection query parameters and repeated parameters

Some filters allow selecting multiple values, such as finding orders in multiple statuses:

~~~http
GET /orders?status=PAID&status=SHIPPED
~~~

The controller can bind these into a collection:

~~~java
@GetMapping
PagedModel<EntityModel<OrderDto>> search(
        @RequestParam(required = false) List<OrderStatus> status,
        Pageable pageable,
        PagedResourcesAssembler<Order> assembler) {
    // Convert the status list into search criteria.
}
~~~

Spring MVC supports repeated parameters like `status=PAID&status=SHIPPED`. Spring HATEOAS defaults to generating collection-valued request parameter links in composite form, i.e., repeating the parameter name.

If you prefer a comma-separated form:

~~~text
/orders?status=PAID,SHIPPED
~~~

you can use `@NonComposite` on the `@RequestParam` parameter:

~~~java
import org.springframework.hateoas.NonComposite;

@GetMapping
PagedModel<EntityModel<OrderDto>> search(
        @NonComposite
        @RequestParam(required = false) Collection<OrderStatus> status,
        Pageable pageable,
        PagedResourcesAssembler<Order> assembler) {
    // Process the query.
}
~~~

Choose one form and keep it consistent across the controller, URI template, generated links, and clients. In particular, Spring Data's default `sort` is commonly sent repeatedly for multiple criteria.

## 13. Preserving filters and sorting in pagination links

When using `PagedResourcesAssembler`, Spring HATEOAS builds page links from the current request and `Page` metadata. Active filters and sorting in the request must be preserved when clients follow `next` or `prev`.

Example request:

~~~http
GET /orders?status=PAID&customer=an&page=0&size=20&sort=createdAt,desc&sort=id,asc
~~~

The next link can preserve all criteria:

~~~text
/orders?status=PAID&customer=an&page=1&size=20&sort=createdAt,desc&sort=id,asc
~~~

Clients should follow the server-returned `next` link instead of appending `page=1` manually. The server might change routing rules, parameter names, or query encoding in the future; hypermedia lets clients follow links without knowing those details.

If you provide a custom base link to `PagedResourcesAssembler`, make sure the link includes all necessary filters and query context. A base link missing `status`, `customer`, or `sort` can send subsequent pages to a different query.

## 14. Describing a search form with HAL-FORMS affordances

HAL URI templates reveal query variable names. If clients need extra metadata to render forms, such as the HTTP method and input properties, you can advertise an affordance using HAL-FORMS.

Spring HATEOAS lets you build GET affordances manually:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.QueryParameter;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.http.HttpMethod;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;

Link searchForm = Affordances.of(
        linkTo(OrderController.class).withSelfRel()
    )
    .andAfford(HttpMethod.GET)
    .withOutput(OrderDto.class)
    .addParameters(
        QueryParameter.optional("status"),
        QueryParameter.optional("customer"),
        QueryParameter.optional("createdFrom"),
        QueryParameter.optional("createdTo"),
        QueryParameter.optional("page"),
        QueryParameter.optional("size"),
        QueryParameter.optional("sort")
    )
    .withName("search")
    .toLink()
    .withRel(IanaLinkRelations.SEARCH);
~~~

This example illustrates describing a GET affordance with optional query parameters. The base link comes from the controller's class-level mapping. If the search route lives at a different mapping, build the base link pointing to that route.

HAL-FORMS can serialize affordance metadata into templates under `_templates`. Clients can read the template to render a search form and send a GET request with selected values.

Distinguish the two mechanisms:

| Mechanism | Information advertised |
|---|---|
| HAL URI template | Names of expandable URI variables |
| HAL-FORMS affordance | HTTP method and input/output metadata describing the operation |

HAL-FORMS is unnecessary if clients only need query parameter names and build forms from their own contract. Use affordances when the API wants to expose richer operation metadata.

## 15. Handling empty results and invalid inputs

Finding no results does not mean the endpoint does not exist. A valid search request that matches no records normally returns `200 OK` with an empty collection and appropriate page metadata.

Example:

~~~http
GET /orders?status=REFUNDED
~~~

If no orders have that status, the response can still be an empty `PagedModel`:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders?status=REFUNDED&page=0&size=20"
    },
    "search": {
      "href": "/orders{?status,customer,createdFrom,createdTo,page,size,sort}",
      "templated": true
    }
  },
  "page": {
    "size": 20,
    "totalElements": 0,
    "totalPages": 0,
    "number": 0
  }
}
~~~

Error cases should be clearly distinguished:

| Scenario | Typical HTTP status |
|---|---|
| Valid query, no results | `200 OK` with an empty collection |
| Start date after end date | `400 Bad Request` |
| Unparseable enum or date format | `400 Bad Request` |
| Unsupported sort key | `400 Bad Request` |
| Caller lacks permission to search data | `403 Forbidden` or `404 Not Found` per security policy |
| System error while querying | Appropriate `5xx` |

Do not return `404 Not Found` merely because the collection has zero items matching the filter. The `/orders` endpoint still exists and processed the query successfully.

## 16. Testing the search endpoint and search link

Tests should verify both search results and search link discoverability.

Verify the response includes the search URI template:

~~~java
mockMvc.perform(
        get("/orders")
            .param("status", "PAID")
            .param("customer", "an")
            .param("page", "0")
            .param("size", "20")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.search.href").exists())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

Verify the search link contains the advertised variables:

~~~java
mockMvc.perform(
        get("/orders")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath(
        "$._links.search.href",
        org.hamcrest.Matchers.containsString("{?status,customer")
    ));
~~~

Verify filters are bound and return the expected result set:

~~~java
mockMvc.perform(
        get("/orders")
            .param("status", "PAID")
            .param("createdFrom", "2026-01-01")
            .param("createdTo", "2026-01-31")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").isArray());
~~~

Add tests covering:

- Individual filters and filter combinations.
- Valid, invalid, and reversed date ranges.
- Multiple values for the same query parameter.
- Default sorting and multi-criteria sorting.
- Sort keys outside the allowlist.
- The `search` link having the proper relation and URI template.
- `self`, `next`, and `prev` links preserving filters, sorting, and page size.
- Empty results still returning a valid collection representation.
- HAL-FORMS templates appearing when the endpoint advertises search affordances.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Clients have to guess the search URL | Clients depend on route structure | Advertise the `search` link relation |
| Only `/orders` link without variable names | Clients must guess query parameters | Use a URI template |
| Confusing `self` with `search` | Clients cannot distinguish the current query from the search entry point | Use separate relations for each purpose |
| Concatenating query strings manually | Broken encoding or dropped parameters | Use URI templates and URI builders |
| Not validating date ranges | Invalid queries or unexpected results | Validate filters before querying |
| Allowing arbitrary sort keys | Expensive or unsafe queries | Use an allowlist |
| Building `next` links manually by incrementing page | Can lose filters and sorting | Use `PagedResourcesAssembler` |
| Returning 404 when no results match | Confuses an empty collection with a missing endpoint | Return `200 OK` with an empty page |
| Advertising a template that mismatches the controller | Clients send unsupported requests | Test the URI template against the real endpoint |
| Using HAL-FORMS when form metadata is unneeded | Unnecessary contract complexity | Add affordances only when clients need form descriptions |

## 18. Workflow for designing a search endpoint

When building a search endpoint with Spring HATEOAS, follow these steps:

1. Identify the collection resource and the filters clients need.
2. Choose `GET` for read-only search operations and define clear query parameters.
3. Bind filters with `@RequestParam`, dates with ISO formats, and pagination with `Pageable`.
4. Group criteria into a search criteria object for the service/repository to handle.
5. Validate filters, cap page size, and allowlist sort keys.
6. Use `PagedResourcesAssembler` to build `PagedModel`.
7. Advertise the `search` link relation via `IanaLinkRelations.SEARCH`.
8. Use a URI template to list expandable query parameters.
9. Use HAL-FORMS affordances if clients need a search form description.
10. Ensure page links preserve filters, sorting, and page size.
11. Test results, link relations, template variables, empty pages, and invalid inputs.

A well-designed search endpoint advertises both where to search and how to search. Spring Data handles binding filters, sorting, and pagination; Spring HATEOAS describes the search entry point using the `search` relation, URI templates, and optional HAL-FORMS affordances. When clients discover that information from representations, they can construct queries and follow results without depending on hardcoded URLs.

## References

- [Spring HATEOAS Reference — URI templates](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.uri-templates)
- [Spring HATEOAS Reference — Building links in Spring MVC](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.mvc.link-builder)
- [Spring HATEOAS Reference — Building affordances manually](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.mvc.affordances)
- [Spring HATEOAS API — IanaLinkRelations](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Spring HATEOAS API — QueryParameter](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/QueryParameter.html)
