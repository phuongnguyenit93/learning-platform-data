# Documenting Parameters

Search APIs typically receive query parameters for filtering, sorting, and pagination. For example, clients can search orders by status, customer, and time range; choose a sort order; and then request the next page. If parameter names, types, and rules are not published clearly, clients must guess query strings or rely on out-of-band documentation.

In hypermedia REST APIs, the server can advertise a search link as a URI template. The template tells clients which query variables can be supplied. Spring MVC binds those variables with `@RequestParam` and `Pageable`; Spring HATEOAS places the template into `_links` so clients discover it directly from the representation. Static API documentation such as OpenAPI or Spring REST Docs supplements this with data types, meanings, default values, and detailed constraints.

## Query Parameters Are Part of the API Contract

Suppose an order search endpoint supports:

```http
GET /api/orders?status=PAID&customerId=3fa85f64-5717-4562-b3fc-2c963f66afa6&page=0&size=20&sort=createdAt,desc
Accept: application/hal+json
```

These parameters are not internal controller details. They are inputs that clients must understand to call the endpoint correctly. The contract should document at minimum:

- Exact parameter name and filtering/sorting/pagination purpose.
- Data type and URL wire format.
- Whether the parameter is required or optional.
- Default value when omitted by the client.
- Valid value domain, bounds, and supported values.
- How to pass multiple values or multiple sort criteria.
- Behavior when a parameter is malformed or unsupported.

Example parameter table for the endpoint above:

| Parameter | Type/format | Required | Defaults and rules |
| --- | --- | --- | --- |
| `status` | Enum: `PENDING`, `PAID`, `SHIPPED`, `CANCELLED` | No | Omits status filter when not provided. |
| `customerId` | UUID | No | Returns only orders belonging to this customer ID. |
| `createdAfter` | ISO-8601 date-time | No | Returns only orders created at or after this instant. |
| `createdBefore` | ISO-8601 date-time | No | Returns only orders created at or before this instant. |
| `page` | Non-negative integer | No | `0`, the first page. |
| `size` | Positive integer | No | `20`, maximum limit `100`. |
| `sort` | Field name and direction, `field,direction` | No | `createdAt,desc`; only whitelisted fields are allowed. |

If your API uses different names or rules, document the actual contract. Never document a parameter that the endpoint does not yet support.

## Distinguishing Query Parameters from Request Body Properties

Query parameters typically control selection of a resource set: filter, sort, page, size. Request body properties typically carry data to create or update a resource. Both groups may use similar data types yet are transmitted and processed differently.

| Input kind | Location | Example | How to describe |
| --- | --- | --- | --- |
| Query parameter | URL after `?` | `?status=PAID&page=0` | `@RequestParam`, `Pageable`, URI template. |
| Path variable | Part of the path | `/orders/{orderId}` | `@PathVariable` and path template. |
| Request body property | Body of POST/PUT/PATCH | `{ "note": "Morning delivery" }` | Request DTO, schema, and affordance/HAL-FORMS template. |

In Spring HATEOAS, a URI template link is the right way to advertise the query variables of a GET search operation. HAL-FORMS `_templates` usually describes operations with an input body; do not confuse it with the query parameter list of a search link.

## Publishing URI Templates in Hypermedia

A regular link points to a concrete URI. A URI template advertises a URI with variables that clients can fill in. With RFC 6570, the expression `{?status,customerId,page,size,sort}` indicates query variables that can be expanded into a query string.

HAL example:

```json
{
  "_links": {
    "search": {
      "href": "https://shop.example/api/orders{?status,customerId,createdAfter,createdBefore,page,size,sort}",
      "templated": true
    }
  }
}
```

Clients read the `search` relation, recognize the link as templated via `templated: true`, and expand whichever variables they need. For example, if a client only wants paid orders for a specific customer, it can expand the template into:

```text
/api/orders?status=PAID&customerId=3fa85f64-5717-4562-b3fc-2c963f66afa6
```

If the client wants the second page with 20 items per page, it can expand it into:

```text
/api/orders?page=1&size=20
```

Clients do not need to guess the `/api/orders` endpoint from class names or construct URLs by undocumented conventions. The server retains control over the base URI and supported variable names.

## Creating Search Links with Spring HATEOAS

Spring HATEOAS provides the `Link` type to represent links and support URI templates. You can create a search link with the `search` relation:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
class ApiRootController {

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    ApiRoot root() {
        ApiRoot model = new ApiRoot();
        model.add(Link.of(
                "/api/orders{?status,customerId,createdAfter,createdBefore,page,size,sort}",
                "search"));
        return model;
    }
}

class ApiRoot extends RepresentationModel<ApiRoot> {
}
```

`Link.of(...)` builds a link with a URI template; during HAL serialization, links with variables are marked `templated: true`. The `search` relation tells clients this is the starting point for search operations. In real applications, use a consistent URI configuration source or link builder if the base path varies by environment; do not let clients build URIs from internal structure.

A root response might look like:

```json
{
  "_links": {
    "search": {
      "href": "https://shop.example/api/orders{?status,customerId,createdAfter,createdBefore,page,size,sort}",
      "templated": true
    }
  }
}
```

Templates only advertise variable names. They do not fully describe data types, enum lists, defaults, or `size` limits; those details belong in API documentation or an appropriate profile.

## Binding Parameters with @RequestParam

Controllers declare query parameters with `@RequestParam`. Spring MVC converts string values in the URL to the corresponding Java types:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderSearchController {

    @GetMapping("/api/orders")
    Object search(
            @RequestParam(required = false) OrderStatus status,
            @RequestParam(required = false) UUID customerId,
            @RequestParam(required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME)
            Instant createdAfter,
            @RequestParam(required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME)
            Instant createdBefore) {

        return searchService.search(
                status, customerId, createdAfter, createdBefore);
    }
}
```

The example uses `Object` and `searchService` to focus on binding; real endpoints should return a resource model or `PagedModel` per the hypermedia contract. `OrderStatus` and `searchService` belong to the application.

Key points to keep in mind:

- `required = false` lets clients omit the filter.
- `UUID` instructs Spring to parse strings into UUIDs; malformed values typically trigger a binding error.
- `@DateTimeFormat` specifies accepted date-time formats.
- Enums restrict valid values at the Java type level, yet documentation still needs to list the values clients may use.
- If a default exists, use `defaultValue` or apply the default in the pagination/service layer and document it in the contract.

Never use `@RequestParam` without stating the parameter's meaning. Java variable names can change during refactoring; fix public query parameter names explicitly with `name` when needed:

```java
@RequestParam(name = "customerId", required = false) UUID customerId
```

## Binding page, size, and sort with Pageable

Spring Data Web can bind `page`, `size`, and `sort` parameters into `Pageable`. That avoids declaring and converting each pagination parameter manually in the controller:

```java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@GetMapping(value = "/api/orders", produces = MediaTypes.HAL_JSON_VALUE)
PagedModel<OrderResource> search(
        @RequestParam(required = false) OrderStatus status,
        @RequestParam(required = false) UUID customerId,
        @PageableDefault(
                size = 20,
                sort = "createdAt",
                direction = Sort.Direction.DESC) Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.search(status, customerId, pageable);
    return pagedAssembler.toModel(page, orderResourceAssembler);
}
```

With this configuration, the `page` query parameter defaults to `0`, `size` defaults to `20`, and default sorting is `createdAt` descending. You can set a maximum page size in the `PageableHandlerMethodArgumentResolver` configuration; documentation must state that limit so clients do not send requests exceeding API capacity.

Spring Data supports multiple sort criteria by repeating the `sort` parameter, for example:

```http
GET /api/orders?sort=status,asc&sort=createdAt,desc
```

Check your actual resolver and configuration to confirm how sorting is parsed in your version of Spring Data. If the API supports a different syntax, document that exact syntax instead of assuming clients know Spring conventions.

## Documenting Names, Types, and Constraints

A URI template only communicates variable names. Parameter documentation tables must describe semantics and constraints that clients cannot infer from variable names alone:

| Parameter | Description | Example | Constraints |
| --- | --- | --- | --- |
| `status` | Filter orders by status. | `PAID` | One of the published enum values. |
| `customerId` | Filter orders for a customer. | `3fa85f64-5717-4562-b3fc-2c963f66afa6` | Valid UUID. |
| `createdAfter` | Start timestamp. | `2026-01-01T00:00:00Z` | ISO-8601 date-time; inclusive if specified by contract. |
| `createdBefore` | End timestamp. | `2026-01-31T23:59:59Z` | ISO-8601 date-time; must be greater than or equal to `createdAfter`. |
| `page` | Page index. | `0` | Non-negative integer. |
| `size` | Maximum items per page. | `20` | From `1` to `100`. |
| `sort` | Sort field and direction. | `createdAt,desc` | Whitelisted fields only; direction `asc` or `desc`. |

State explicitly how filters combine. For instance, if `status` and `customerId` appear together, the API may combine them with AND. For time ranges, state whether endpoints are inclusive or exclusive and how `createdAfter` after `createdBefore` is handled.

State whether parameters are repeatable or single-valued. For example, `sort` may repeat multiple times while `status` accepts a single status. If the API supports multiple statuses, specify the exact syntax such as `status=PAID&status=SHIPPED` or `status=PAID,SHIPPED`.

## Whitelisting Sort Fields and Publishing Limits

Do not let clients sort by every entity property. Some internal properties can trigger expensive queries, lack indexes, or should not become part of the contract. Map public sort names to permitted properties in the query layer:

```java
import java.util.Map;

import org.springframework.data.domain.Sort;

class OrderSortPolicy {

    private static final Map<String, String> ALLOWED = Map.of(
            "createdAt", "createdAt",
            "status", "status",
            "totalAmount", "totalAmount");

    Sort validateAndBuild(String property, Sort.Direction direction) {
        String mappedProperty = ALLOWED.get(property);
        if (mappedProperty == null) {
            throw new IllegalArgumentException("Unsupported sort field: " + property);
        }
        return Sort.by(direction, mappedProperty);
    }
}
```

This policy illustrates a controller receiving sort parameters separately; if using `Pageable` directly, apply an equivalent whitelist before passing `Sort` to the repository. Never concatenate client sort strings straight into SQL. The server must validate field names and sort directions before querying.

Documentation must state:

- Sortable fields and their public names.
- Default direction and syntax for passing directions.
- Whether multiple sort criteria are supported.
- Page size limits and default value.
- Behavior for invalid field names: explicit error or ignored per documented policy.

## Preserving Parameters Across Page Navigation

When a client follows the `next` link, active filters and sort criteria must be preserved, changing only the page. Example:

```text
Current page:
/api/orders?status=PAID&customerId=3fa85f64-5717-4562-b3fc-2c963f66afa6&page=0&size=20&sort=createdAt,desc

Next link:
/api/orders?status=PAID&customerId=3fa85f64-5717-4562-b3fc-2c963f66afa6&page=1&size=20&sort=createdAt,desc
```

`PagedResourcesAssembler` builds pagination links from `Page` and the current request. When controllers accept separate filters, verify those parameters remain in `next`/`prev` links in real responses. If building links manually, preserve every filter and sort criterion that affects the result set.

A pagination link is a concrete URI for the current or next page; a `search` link on the root resource can be a URI template for clients to start a new query. Both link types serve distinct steps in API discovery.

## Supplementing Documentation with OpenAPI

URI templates help clients discover variable names at runtime. OpenAPI adds structured documentation for client generators, Swagger UI, and contract reviews. With springdoc-openapi, you can use `@Parameter` to describe each query parameter:

```java
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.media.Schema;
import org.springframework.web.bind.annotation.RequestParam;

@Parameter(
        name = "status",
        description = "Filter orders by status",
        schema = @Schema(implementation = OrderStatus.class),
        example = "PAID")
@RequestParam(name = "status", required = false) OrderStatus status
```

These annotations sit alongside controller method parameters. OpenAPI annotations belong to the springdoc/OpenAPI dependency, not Spring HATEOAS core. For `Pageable`, springdoc supports `@ParameterObject` to represent pagination query parameters; check your springdoc version and customize descriptions for `page`, `size`, and `sort` if needed.

Never let OpenAPI and runtime link templates drift apart. If OpenAPI states max `size` is 100 while the server allows 500, or the URI template omits `createdAfter`, clients receive two conflicting contracts. Test and review both documentation sources whenever endpoints change.

## Supplementing Documentation with Spring REST Docs

Spring REST Docs generates snippets from tested requests and responses. For query parameters, `requestParameters(...)` records names, descriptions, optional/required flags, and examples:

```java
import static org.springframework.restdocs.mockmvc.MockMvcRestDocumentation.document;
import static org.springframework.restdocs.request.RequestDocumentation.parameterWithName;
import static org.springframework.restdocs.request.RequestDocumentation.requestParameters;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api/orders")
        .param("status", "PAID")
        .param("page", "0")
        .param("size", "20"))
    .andExpect(status().isOk())
    .andDo(document("orders-search",
        requestParameters(
            parameterWithName("status")
                .optional()
                .description("Filter by order status"),
            parameterWithName("page")
                .optional()
                .description("Zero-based page index"),
            parameterWithName("size")
                .optional()
                .description("Number of items per page, maximum 100"))));
```

Snippets are generated only when tests pass. This ensures documentation reflects actual requests handled by the application. Spring REST Docs is a complementary tool; it does not inject metadata into HAL responses and does not replace hypermedia URI templates.

## Handling Invalid Parameters and Security

Documentation should describe behavior when clients send invalid values. Examples:

- `customerId=abc` is not a valid UUID.
- `status=UNKNOWN` is not in the supported enum.
- `createdAfter` has a malformed date-time format.
- `createdAfter` is later than `createdBefore`.
- `size=1000` exceeds the maximum limit.
- `sort=internalSecret,desc` uses an unpublished field.

Choose a consistent status code and error structure, typically `400 Bad Request` for malformed or out-of-range parameters. Never expose internal property names, SQL statements, or persistence details in error payloads.

Filters must also obey access controls. Knowing a parameter name or expanding a URI template grants no permission to read data. Services and repositories must enforce tenant scope, authorization, and row-level policies before returning results.

## Testing Parameter Documentation and URI Templates

Tests should verify three layers:

1. The `search` link advertises the right query variables and is marked `templated`.
2. The controller binds types accurately and applies filters, sorting, and pagination properly.
3. Pagination links preserve filters and sorting while changing `page`.

Example checking the HAL `search` link:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api").accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.search.templated").value(true))
        .andExpect(jsonPath("$._links.search.href")
                .value(org.hamcrest.Matchers.containsString(
                        "{?status,customerId,createdAfter,createdBefore,page,size,sort}")));
```

Example checking search parameters and pagination links:

```java
mockMvc.perform(get("/api/orders")
                .param("status", "PAID")
                .param("customerId", "3fa85f64-5717-4562-b3fc-2c963f66afa6")
                .param("page", "0")
                .param("size", "2")
                .param("sort", "createdAt,desc")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.next.href")
                .value(org.hamcrest.Matchers.allOf(
                        org.hamcrest.Matchers.containsString("status=PAID"),
                        org.hamcrest.Matchers.containsString(
                                "customerId=3fa85f64-5717-4562-b3fc-2c963f66afa6"),
                        org.hamcrest.Matchers.containsString("page=1"),
                        org.hamcrest.Matchers.containsString("sort=createdAt"))));
```

This snippet illustrates the assertions; complete tests need imports for MockMvc, `MediaTypes`, and `jsonPath`, plus a fixture with more than one page of results. Also include tests for invalid enum values, invalid UUIDs, out-of-range page sizes, and disallowed sort fields.

## Common Pitfalls

| Issue | Consequence | How to Fix |
| --- | --- | --- |
| Putting `@RequestParam` in code without publishing the contract | Clients do not know parameter names or usage. | Publish URI templates and detailed documentation. |
| URI templates without query variables | Clients must guess supported parameters. | Add RFC 6570 variables to the `search` link. |
| Assuming URI templates communicate types and bounds | Clients may send invalid values. | Add parameter tables, OpenAPI, or REST Docs. |
| Documentation drifting from runtime binding | Clients generate invalid requests. | Test and keep both contracts synchronized. |
| Allowing sorting on any entity property | Exposes internal structure or unsafe queries. | Whitelist sort properties. |
| `next` links dropping filters | Clients move to a different result set when paging. | Check hrefs and preserve active filters/sorting. |
| Using HAL-FORMS for every query parameter | Confuses search queries with action input bodies. | Use URI templates for GET queries; use HAL-FORMS for operations with input templates. |

## Design Principles

- Treat query parameter names, types, and constraints as part of the API contract.
- Use the `search` relation with a URI template so clients can discover query variables.
- Use `@RequestParam` for filters and `Pageable` for page, size, and sort.
- Clearly document types, required status, defaults, enums, formats, bounds, and repeatability.
- Whitelist sort fields and validate all parameters on the server.
- Preserve filters and sorting in pagination links.
- Use OpenAPI or Spring REST Docs to provide detailed documentation for developers and tooling.
- Test search templates, parameter binding, error responses, and pagination hrefs.

Good parameter documentation combines runtime discoverability with clear contract specifications. URI templates in Spring HATEOAS show which variables clients can use; `@RequestParam` and `Pageable` define how the server receives them; OpenAPI or Spring REST Docs explain types, defaults, and constraints. When all three align, clients can search and paginate via server-published links without guessing endpoint structures.
