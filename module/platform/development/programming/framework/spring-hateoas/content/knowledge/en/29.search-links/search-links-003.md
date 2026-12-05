# Templates for Search

An order management API often provides a search endpoint by status, customer, or date range. Clients need to know where the search endpoint is and which criteria they can pass. If the server only returns a fixed URI, the client must know query parameter names upfront and assemble the URL itself. Spring HATEOAS can advertise a search link as a URI template so clients can discover the supported query variables.

In HAL, a search link typically uses the `search` relation and has the `templated: true` attribute. The URI template can contain query variables such as `status`, `customerId`, `createdFrom`, and `createdTo`. The client expands the template with the search values, sends a GET request to the resulting URI, and receives a collection representation. Query variables are part of the API contract, so their names, types, formats, and semantics must remain stable.

## Search links and URI templates

A search link is a hypermedia link pointing to a search or resource filtering capability. The `search` relation tells the client the purpose of the link; the URI template describes the variables the client can supply to construct a concrete URI.

HAL example:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders"
    },
    "search": {
      "href": "https://api.example.com/api/orders/search{?status,customerId,createdFrom,createdTo}",
      "templated": true
    }
  }
}
```

The client can expand the template into a concrete URI:

```text
/api/orders/search?status=PENDING&customerId=cus-73&createdFrom=2026-11-01
```

Where:

- `search` is the relation describing the search capability.
- `href` contains the URI template with the `{?...}` query expression.
- `templated: true` indicates that `href` must be expanded before sending a request.
- `status`, `customerId`, `createdFrom`, and `createdTo` are the variable names the client can provide.

URI templates follow RFC 6570 syntax. The `{?status,customerId}` expression expands into a query component, including only variables that have values in the URI. Clients should not concatenate query strings manually because template expansion must handle encoding and delimiters according to the rules.

## Why advertise a search link?

A search link lets clients discover functionality from the root representation instead of hardcoding the search endpoint. The server can change the concrete URI in the future while keeping the `search` relation and the client's discovery mechanism intact.

Key benefits:

- **Discoverability:** clients find the capability through the `search` relation.
- **Reduced URI coupling:** clients do not have to assemble paths or query strings manually.
- **Evolvability:** the server can change URIs or add new variables without forcing clients to rewrite every URL.
- **Reusability:** multiple clients can share the same relation and template.
- **Pagination integration:** the search link can lead to a paginated collection, with `next`/`prev` links preserving the active filters.

A search link does not execute the search itself and does not describe every business rule. It only provides an entry point and an expandable URI structure. Clients still need to know the meaning, type, and format of each variable via API documentation or additional metadata.

## Designing the search endpoint

Suppose the API searches orders by status, customer, and date range. The endpoint should use GET because it is a read operation that does not change server state:

```http
GET /api/orders/search?status=PENDING&customerId=cus-73
```

The controller declares optional query parameters with explicit public names:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderSearchController {

    private final OrderService orders;
    private final OrderModelAssembler orderAssembler;

    OrderSearchController(OrderService orders,
                          OrderModelAssembler orderAssembler) {
        this.orders = orders;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping("/search")
    CollectionModel<EntityModel<OrderView>> search(
            @RequestParam(name = "status", required = false)
            OrderStatus status,
            @RequestParam(name = "customerId", required = false)
            UUID customerId,
            @RequestParam(name = "createdFrom", required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate createdFrom,
            @RequestParam(name = "createdTo", required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate createdTo) {

        List<Order> result = orders.search(status, customerId,
            createdFrom, createdTo);
        return orderAssembler.toCollectionModel(result);
    }
}
```

This is a structural example; the application needs to inject `OrderModelAssembler` and use the appropriate service type. The parameters are marked `required = false` so unneeded filter criteria can be omitted. `name` fixes the public parameter name independently of the Java variable name. `@DateTimeFormat` specifies the ISO `yyyy-MM-dd` date format.

The search endpoint should clearly define the semantics when a parameter is missing, empty, or malformed. For example, omitting `status` might mean searching across all statuses; `status=` might be rejected; literal `status=null` is a string that must be handled according to API rules and does not automatically mean Java `null`.

## Creating a URI template with WebMvcLinkBuilder

Spring HATEOAS can generate links from controller mappings. When a method has optional query parameters, referencing the method with `null` placeholder values lets the link builder produce a URI template for those query variables.

Example adding a search link to a collection resource:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link search = linkTo(methodOn(OrderSearchController.class)
    .search(null, null, null, null))
    .withRel(IanaLinkRelations.SEARCH);

collection.add(search);
```

`methodOn(...)` creates a proxy to record the method mapping and parameters. It does not execute the controller body, call the service, or send an HTTP request. `linkTo(...)` uses the mapping on `OrderSearchController`; optional query parameters are rendered as URI template variables.

The expected output has the form:

```text
https://api.example.com/api/orders/search{?status,customerId,createdFrom,createdTo}
```

Variable names are taken from the mapping metadata, specifically `@RequestParam(name = ...)`. Therefore, declare parameter names explicitly so the contract does not change when refactoring Java variable names. Inspect the actually serialized link because MVC configuration, mappings, and the Spring HATEOAS version affect the final URI.

## Creating a collection-level search link

A collection endpoint can return existing items along with a search link:

The following method snippet belongs inside a controller that already has the `orders` and `orderAssembler` dependencies, along with the same `linkTo`/`methodOn` static imports as the previous example.

```java
@GetMapping
CollectionModel<EntityModel<OrderView>> all() {
    CollectionModel<EntityModel<OrderView>> collection =
        orderAssembler.toCollectionModel(orders.findRecent());

    collection.add(linkTo(methodOn(OrderController.class).all())
        .withSelfRel());

    collection.add(linkTo(methodOn(OrderSearchController.class)
        .search(null, null, null, null))
        .withRel(IanaLinkRelations.SEARCH));

    return collection;
}
```

In this example, `self` points to the current collection while `search` points to the expandable search endpoint. The two links have different purposes. Do not use the `self` relation for the search template because the search URI is not the current representation.

A search link is usually advertised in the top-level `_links` of a collection. If an individual resource supports searching related resources, a search link can also be placed on that representation, provided the relation and search scope are clearly defined.

## Reading and expanding the template

A HAL client first reads the `search` relation, then checks `templated`. If it is a template, the client expands it with the chosen variables.

Template:

```text
/api/orders/search{?status,customerId,createdFrom,createdTo}
```

Input values:

```json
{
  "status": "PENDING",
  "customerId": "cus-73",
  "createdFrom": "2026-11-01"
}
```

Expanded URI:

```text
/api/orders/search?status=PENDING&customerId=cus-73&createdFrom=2026-11-01
```

Variables that are not provided will not appear in the query. If the client provides an empty string, the result may include the parameter with an empty value; clients should only do so when the API defines a meaning for an empty value.

When a variable contains special characters such as spaces, `&`, `+`, `%`, or Unicode characters, the URI template processor must encode the value properly. Do not substitute variables via manual string concatenation, as this can alter query semantics or produce an invalid URI.

## Multiple values for a query variable

A search filter may accept multiple values, such as finding orders in either `PENDING` or `PAID` status. The API can choose repeated parameters:

```http
GET /api/orders/search?status=PENDING&status=PAID
```

In RFC 6570, the explode modifier `*` can be used in a URI template to expand a list into multiple query pairs:

```text
/api/orders/search{?status*}
```

Client and server must agree on the cardinality and semantics of the filter. Repeated parameters may carry OR semantics across values; if the API chooses comma-separated values or another structure, document it separately. Do not assume every URI template library automatically serializes lists identically; test client expansion and Spring MVC binding.

## Search templates combined with pagination and sorting

Search results can be very large, so search endpoints commonly support `page`, `size`, and `sort`:

```http
GET /api/orders/search?status=PENDING&page=0&size=20&sort=createdAt,desc
```

If you want to advertise these variables in the search template, the template can look like:

```text
/api/orders/search{?status,customerId,createdFrom,createdTo,page,size,sort}
```

However, do not assume `WebMvcLinkBuilder` automatically recognizes all query parameters added by Spring Data from `Pageable`. If a controller accepts `Pageable`, the resolver mechanism can map multiple query parameters without them appearing as individual `@RequestParam` arguments in the method signature. Inspect the actual generated template or declare variables using an approach suited to your API.

After the client executes a search, the server should return a `PagedModel` and `self`, `next`, `prev`, `first`, and `last` navigation links where applicable. Page links must preserve the filters and sorting of the current query. Clients follow `next.href` instead of manually incrementing `page` or reconstructing the query.

## URI templates are not form metadata

A URI template only describes how to construct a URI from variables. It does not tell the client by itself:

- Which enum values `status` supports.
- Which date format `createdFrom` requires.
- Whether `customerId` is a UUID or a business code.
- Which filters are required or only valid in a particular state.
- Minimum/maximum values or prompts for rendering a form.

For example, the template `{?status,createdFrom}` only reveals variable names. If the client needs form metadata, HAL-FORMS can describe the HTTP method, content type, and properties such as `name`, `prompt`, `type`, `required`, `options`, and constraints. The two mechanisms complement each other: URI templates help expand search URIs; HAL-FORMS describes operations and inputs in richer detail.

Do not confuse a GET search link with a POST/PATCH form. Search is normally a read operation, whereas HAL-FORMS templates can describe many kinds of operations and request bodies.

## Naming query variables stably

Variable names in a URI template are part of the contract. Choose concise, meaningful names and keep them consistent across endpoints, documentation, and links:

| Variable | Meaning | Suggested format |
| --- | --- | --- |
| `status` | Order status | Stable enum code such as `PENDING` |
| `customerId` | Customer identifier | UUID or API-published identifier |
| `createdFrom` | Creation start date | `yyyy-MM-dd` |
| `createdTo` | Creation end date | `yyyy-MM-dd` |
| `page` | Page index | Integer, typically zero-based in Spring Data |
| `size` | Page size | Positive integer within server limits |
| `sort` | Sort order | Allowlisted field and direction |

Do not rename `customerId` to `customer` only in the template without updating the controller or documentation. If a rename is needed, keep the old alias during a transition period or release a versioned change.

## Security and performance

A search template is not a permissions list. Having a variable appear in a template does not mean every user is allowed to query every value. The server must authenticate, authorize, and scope the result set on every request.

Key considerations:

- Do not expose filters that leak sensitive data or internal structure.
- Allowlist sort fields; never pass arbitrary client-supplied column names into SQL.
- Limit page size and filter complexity.
- Apply tenant/user scoping in the query before pagination.
- Do not put secret tokens or sensitive data in the query string, as URIs can appear in logs, browser history, and caches.
- For GET searches, preserve safe semantics: requests must not mutate business state.
- Cache keys must account for query variables that affect results and authorization scope.

If permissions or resource states change, the server can advertise or omit the search link accordingly. Even so, the endpoint must still check permissions on the server side because clients can call the URI directly.

## Testing search templates

Tests should verify that the search link exists, has the proper relation, is marked templated, and contains the expected variables.

Example with MockMvc:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
        .value(org.hamcrest.Matchers.containsString("{?status")))
    .andExpect(jsonPath("$._links.search.href")
        .value(org.hamcrest.Matchers.containsString("customerId")))
    .andExpect(jsonPath("$._links.search.href")
        .value(org.hamcrest.Matchers.containsString("createdFrom")));
```

The example assumes the collection endpoint returns HAL and includes a `search` relation. The exact URI template string may vary in variable order or encoding; tests should assert the set of variables and `templated: true` without depending on query variable order unless order is part of the contract.

Next, test the search endpoint with combinations of variables:

```java
mockMvc.perform(get("/api/orders/search")
        .param("status", "PENDING")
        .param("customerId", customerId.toString())
        .param("createdFrom", "2026-11-01"))
    .andExpect(status().isOk());
```

Verify that the service receives the properly bound values, the response contains embedded items, and page links preserve the filters. Also test missing parameters, empty values, invalid formats, multiple values, special characters, oversized page requests, and unauthorized users.

## Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning a fixed search link without a template | Clients must know and assemble query parameters manually. | Advertise a URI template with supported variables. |
| Forgetting `templated: true` | Clients may treat curly braces as part of a literal URI. | Use a template-aware link builder and inspect HAL output. |
| Using variable names different from `@RequestParam` | Clients expand the template, but the server fails to bind values. | Declare `@RequestParam(name = ...)` explicitly. |
| Assuming templates describe types and validation | Clients do not know enums, formats, or value constraints. | Use API documentation or additional HAL-FORMS metadata. |
| Concatenating query strings manually | Incorrect encoding, delimiters, or dropped filters. | Use URI template expansion and URI builders. |
| Putting `Pageable` in a template without inspecting actual variables | Missing `page`, `size`, or `sort` even though the endpoint supports them. | Test the template and add variables using an appropriate mechanism. |
| Page links dropping search criteria | Clients switch to a different result set when following `next`. | Preserve query context in page links. |
| Treating a search link as access control | Clients can call the endpoint directly with arbitrary values. | Enforce server-side authorization and validation on every request. |

## Key takeaways

- A search link uses the `search` relation to advertise resource search or filtering capabilities.
- RFC 6570 URI templates describe expandable variables, such as `{?status,customerId}`.
- In HAL, templated links are marked with `templated: true`.
- `WebMvcLinkBuilder` can generate templates from controller mappings and optional `@RequestParam` arguments; use `methodOn(...)` to reference mappings without invoking business logic.
- Query variable names must match the endpoint contract and stay stable.
- URI templates do not fully describe types, prompts, options, or validation; use HAL-FORMS when form metadata is needed.
- With pagination, preserve filters and sorting in `self` and `next` links; clients should follow `href` rather than calculating pages manually.
- Test encoding, repeated values, malformed parameters, query limits, and server-side access control.

## References

- [Spring HATEOAS Reference Documentation – Links and URI Templates](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – WebMvcLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/mvc/WebMvcLinkBuilder.html)
- [Spring HATEOAS API – Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [RFC 6570 – URI Template](https://www.rfc-editor.org/rfc/rfc6570)
- [IANA Link Relations Registry – search](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
