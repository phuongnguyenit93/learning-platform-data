# Links to Search

An API often provides multiple ways to find a set of resources: filtering by status, customer, date range, keyword, or combining multiple conditions. If a client must know the endpoint upfront and assemble the query string manually, it becomes coupled to the server's URL structure. A **search link** solves this problem by advertising a link pointing to the search capability, along with information about the parameters the client can use.

In Spring HATEOAS, you can use the standard `search` relation (`IanaLinkRelations.SEARCH`) to indicate a search link. A URI template describes variable query parameters, while `Affordances` and `QueryParameter` can describe the GET operation along with its input parameters. The client reads the link from the representation, expands the template with search values, and follows that link to retrieve results.

## 1. What is a search link?

A search link is a hypermedia link pointing to an endpoint capable of searching a resource or related collection. A link has two key components:

- `href`: the URI or URI template of the search endpoint.
- `rel`: the relation describing the meaning of the link. For searching, use the standard `search` relation when the semantics match.

For example, the API root can advertise a link to search orders:

```json
{
  "_links": {
    "search": {
      "href": "https://api.example.test/orders{?status,customerId,page,size,sort}",
      "templated": true
    }
  }
}
```

The client knows it can search via the `search` link and the listed template variables. It does not need to guess the `/orders` endpoint or hardcode the query parameter order.

The `search` relation describes the relationship between the current resource and a resource that can be used to search within that context. It is not the name of an HTTP method, nor does it dictate a specific search algorithm.

## 2. Search endpoints and query parameters

A search endpoint typically uses HTTP `GET` when the operation is read-only and search criteria are expressed as query parameters. For example:

```http
GET /orders?status=PAID&customerId=7c180000-0000-0000-0000-000000000001&page=0&size=20&sort=createdAt,desc
Accept: application/hal+json
```

| Parameter | Meaning |
| --- | --- |
| `status` | Filter by order status |
| `customerId` | Filter by customer |
| `page` | Page to retrieve |
| `size` | Maximum number of items per page |
| `sort` | Sorting criteria |

Query parameters are part of the search endpoint contract. The server must publish their names, data types, accepted values, and how missing or invalid parameters are handled.

For complex search criteria or large payloads, the API can use a different design, such as `POST` to a search resource with a request body containing the criteria. In that case, the link still describes the search capability, but the affordance must reflect the proper HTTP method and payload type. Do not use `GET` with a request body because client, proxy, and cache behavior for `GET` bodies is inconsistent.

## 3. Declaring a search handler in Spring MVC

Example controller for searching orders by status and customer:

```java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderSearchService searchService;
    private final OrderModelAssembler orderAssembler;

    OrderController(
            OrderSearchService searchService,
            OrderModelAssembler orderAssembler) {
        this.searchService = searchService;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping
    PagedModel<EntityModel<OrderRepresentation>> search(
            @RequestParam(name = "status", required = false) OrderStatus status,
            @RequestParam(name = "customerId", required = false) UUID customerId,
            @PageableDefault(size = 20, sort = "createdAt",
                    direction = Sort.Direction.DESC) Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> result = searchService.search(status, customerId, pageable);
        return pagedAssembler.toModel(result, orderAssembler);
    }
}
```

`OrderRepresentation` is the response DTO, which can be concisely declared as:

```java
import java.util.UUID;

public record OrderRepresentation(UUID id, OrderStatus status) {
}
```

The example assumes `Order`, `OrderStatus`, `OrderSearchService`, and `OrderModelAssembler` are domain types and application components already implemented. The service interface may have the following signature:

```java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

interface OrderSearchService {
    Page<Order> search(OrderStatus status, UUID customerId, Pageable pageable);
}
```

`OrderSearchService` is responsible for applying search criteria; `OrderModelAssembler` converts each order into a representation with links. `Pageable` receives `page`, `size`, and `sort` from Spring Data Web. `PagedResourcesAssembler` converts `Page<Order>` into a `PagedModel` with metadata and navigation links.

Here, `status` and `customerId` are optional parameters. If the client omits them, the service returns the collection according to the API's default rules. Clearly define what omitting filters means: searching the entire collection, applying a business default, or rejecting the request. Do not let this behavior depend on an undocumented assumption.

## 4. Using the standard search relation

Spring HATEOAS provides `IanaLinkRelations.SEARCH` for the standard `search` relation. You can use it when creating a link to the search endpoint:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;

Link searchLink = linkTo(OrderController.class)
        .withRel(IanaLinkRelations.SEARCH);
```

`linkTo(OrderController.class)` reads the controller's class-level mapping to build the collection URI, eliminating the need to repeat `"/orders"` in the assembler. `withRel(IanaLinkRelations.SEARCH)` attaches search semantics to the link.

This snippet creates a link to the collection endpoint. It does not yet describe which query parameters the client can pass. To let clients discover the search criteria, add a URI template or an affordance as shown in the next sections.

## 5. Adding query parameters with a URI template

RFC 6570 URI templates allow a link to contain variables that the client can expand. Spring HATEOAS provides `UriTemplate`, `TemplateVariable`, and `TemplateVariable.VariableType.REQUEST_PARAM` to declare query parameters.

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.TemplateVariable.VariableType.REQUEST_PARAM;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;

@Component
class OrderSearchLinkProvider {

    Link searchLink() {
        String collectionUri = linkTo(OrderController.class).toUri().toString();

        UriTemplate template = UriTemplate.of(collectionUri)
                .with(new TemplateVariable("status", REQUEST_PARAM))
                .with(new TemplateVariable("customerId", REQUEST_PARAM))
                .with(new TemplateVariable("page", REQUEST_PARAM))
                .with(new TemplateVariable("size", REQUEST_PARAM))
                .with(new TemplateVariable("sort", REQUEST_PARAM));

        return Link.of(template.toString(), IanaLinkRelations.SEARCH);
    }
}
```

Each `TemplateVariable` declares a query parameter. Spring HATEOAS derives the base URI from the controller mapping; the template appends the variable parameters. The result is a `search` link of the form:

```text
https://api.example.test/orders{?status,customerId,page,size,sort}
```

Variables in the template do not need values when the server creates the link. The client can pass only the required criteria; remaining variables are omitted during URI expansion.

## 6. Expanding the URI template on the client

A `Link` can check whether its URI is a template, retrieve variable names, and expand with a map of values:

```java
// apiRoot is the representation the client read from the HAL response.
import java.util.Map;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

EntityModel<ApiRootRepresentation> apiRoot = readApiRoot();
Link searchLink = apiRoot.getRequiredLink(IanaLinkRelations.SEARCH);

Map<String, Object> parameters = Map.of(
        "status", "PAID",
        "customerId", "7c180000-0000-0000-0000-000000000001",
        "page", 0,
        "size", 20,
        "sort", "createdAt,desc");

Link concreteLink = searchLink.expand(parameters);
String requestUri = concreteLink.getHref();
```

`expand(...)` replaces the supplied variables with their corresponding values and returns a link with a concrete URI. The client does not need to manually join `?`, `&`, or encode individual query values.

`readApiRoot()` in the example represents the client's HTTP call and the step to deserialize the response into `EntityModel<ApiRootRepresentation>`; how it is implemented depends on whether the client uses `RestClient`, `WebClient`, or `Traverson`.

You can inspect the variable names advertised by the server:

```java
if (searchLink.isTemplated()) {
    System.out.println(searchLink.getVariableNames());
}
```

The client application can use the variable list to build a search form or verify which criteria are supported. Displaying labels, input types, and data constraints requires additional metadata if the client cannot infer them from variable names.

## 7. Describing search parameters with Affordances

A URI template indicates which variable names can be expanded. If you also need to describe the HTTP method, output model, and whether each parameter is required, Spring HATEOAS provides `Affordances` and `QueryParameter`.

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.QueryParameter;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.http.HttpMethod;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;

Link searchWithAffordance() {
    Link search = linkTo(OrderController.class)
            .withRel(IanaLinkRelations.SEARCH);

    return Affordances.of(search)
            .afford(HttpMethod.GET)
            .withOutput(OrderRepresentation.class)
            .addParameters(
                    QueryParameter.optional("status"),
                    QueryParameter.optional("customerId"),
                    QueryParameter.optional("page"),
                    QueryParameter.optional("size"),
                    QueryParameter.optional("sort"))
            .withName("searchOrders")
            .toLink();
}
```

`Affordances.of(search)` starts describing an operation on an existing link. `afford(HttpMethod.GET)` declares the HTTP method; `withOutput(...)` describes the output data type; `addParameters(...)` adds query parameters. `QueryParameter.optional(...)` indicates an optional parameter. If a criterion must be provided, use `QueryParameter.required(...)`.

This snippet is a method fragment that can be placed inside `OrderSearchLinkProvider`; it uses the same `/orders` base mapping while adding parameter descriptions for the GET operation.

The name `searchOrders` identifies the affordance. The specific media type determines how affordance metadata is serialized in the response. HAL-FORMS or another affordance-aware media type can render an operation template; plain HAL primarily renders links and URI templates.

## 8. Combining URI templates and affordances

The two mechanisms serve different needs:

| Mechanism | Information the client receives |
| --- | --- |
| URI template | Expandable URI variables, such as `status`, `page`, `sort` |
| Affordance | HTTP method, output type, and query parameter metadata |
| Search relation | Meaning of the link: this is a search capability |

In a real application, you can build the URI template from the controller mapping and then attach an affordance to the same link:

This is a method fragment inside `OrderSearchLinkProvider`, using `searchLink()` declared in the previous section.

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.QueryParameter;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.http.HttpMethod;

Link searchLinkWithAffordance() {
    Link templateLink = searchLink();

    return Affordances.of(templateLink)
            .afford(HttpMethod.GET)
            .withOutput(OrderRepresentation.class)
            .addParameters(
                    QueryParameter.optional("status"),
                    QueryParameter.optional("customerId"),
                    QueryParameter.optional("page"),
                    QueryParameter.optional("size"),
                    QueryParameter.optional("sort"))
            .withName("searchOrders")
            .toLink();
}
```

Then the link retains both the `search` relation and the URI template, while carrying the affordance describing the GET operation. Clients can use the URI template to expand the address; clients that understand an affordance media type can also use the metadata to render a search UI.

Not all media types serialize affordances. If clients only accept `application/hal+json`, rely on links and URI templates. If form metadata is needed, negotiate a media type that supports affordances, such as HAL-FORMS.

## 9. Attaching a search link to a representation

A search link is typically advertised on the API root or on a collection resource with a search context. Example root representation:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ApiRootController {

    private final OrderSearchLinkProvider orderSearchLinks;

    ApiRootController(OrderSearchLinkProvider orderSearchLinks) {
        this.orderSearchLinks = orderSearchLinks;
    }

    @GetMapping("/api")
    EntityModel<ApiRootRepresentation> root() {
        return EntityModel.of(
                new ApiRootRepresentation("Order service"),
                orderSearchLinks.searchLink());
    }
}
```

The root DTO can be:

```java
public record ApiRootRepresentation(String name) {
}
```

`ApiRootRepresentation` is a DTO describing the API root. `OrderSearchLinkProvider` is a component encapsulating how the search link is built with a URI template or affordance. The root response can be serialized as:

```json
{
  "name": "Order service",
  "_links": {
    "search": {
      "href": "https://api.example.test/orders{?status,customerId,page,size,sort}",
      "templated": true
    }
  }
}
```

The client starts from `/api`, reads the `search` relation, and expands the link to search orders. If an endpoint supports multiple kinds of searches, the API can advertise multiple relations or multiple links under a relation following a clear convention.

## 10. Searching with multiple criteria and sorting

A search endpoint can combine filtering, pagination, and sorting. Filter criteria determine the result set; `page` and `size` determine the slice of data to fetch; `sort` determines the ordering.

For example, a client searching for paid orders belonging to a customer:

```text
GET /orders?status=PAID&customerId=7c180000-0000-0000-0000-000000000001&page=0&size=20&sort=createdAt,desc
```

If `sort` supports multiple criteria, the API can accept repeated parameters:

```text
GET /orders?status=PAID&sort=createdAt,desc&sort=id,asc
```

When advertising a search link, list only the variables that the endpoint actually supports. Do not add `sort`, `page`, or filter variables to the template if the handler does not accept or process them. Conversely, if the handler supports a filter that the link does not advertise, clients will not be able to discover the full search capability.

For collection-style filters, agree on how multiple values are passed. Spring MVC supports both repeated query parameter names and comma-separated values; `@NonComposite` can control how Spring HATEOAS renders collection-valued request parameters when creating links from method invocations.

## 11. Paginating search results

When the search handler returns `Page<T>`, `PagedResourcesAssembler` converts the results into a `PagedModel`. The `self`, `first`, `prev`, `next`, and `last` links help clients navigate across the result set.

Pagination links must preserve the search criteria. For example, when the client is filtering by `status=PAID`, the `next` link must preserve this filter along with the current sort; if the filter is lost, the client switches to a different dataset.

Clients should follow the `next` link provided by the server rather than building URLs manually by incrementing `page`. This keeps clients decoupled from query parameter names, pagination rules, and server route structures.

For frequently changing data, offset-based pagination can cause items to shift between pages. Consider cursor/keyset pagination when search requires stable navigation over large or continuously changing datasets.

## 12. How clients use search links

A hypermedia client can follow this workflow:

1. Call the API root and read `_links.search`.
2. Check whether the link is a URI template and retrieve the variable list.
3. Use affordances or media-type metadata to build search fields.
4. Collect values from the user and expand the URI template.
5. Send a GET request to the expanded URI with an appropriate `Accept` header.
6. Read the response, display results, and follow pagination links if needed.

Clients should not assemble URLs manually from `"/orders"` or assume query parameters will always keep their current names. When the server changes routes while keeping the relation and contract metadata, clients can still discover the search capability.

If a client does not understand the `search` relation or the affordance media type, it must fall back according to its defined capabilities. Do not send requests to a link merely because an `href` string is present; the client must understand the relation and representation format advertised by the server.

## 13. Input validation and search security

A search link advertises search capability; it does not grant data access permission. The server must still:

- Validate data types and formats of query parameters.
- Limit page size and the number of filter criteria.
- Allow only explicitly exposed sort/filter fields.
- Enforce authorization to return only data the user is permitted to see.
- Avoid constructing dynamic queries from arbitrary field names or expressions sent by the client.
- Control query cost and execution time.

Do not place sensitive information in URI templates or query parameters. URLs commonly appear in logs, browser history, caches, and telemetry. For sensitive search data or large payloads, consider a POST search operation with a request body and corresponding affordance.

## 14. Testing search links

Tests should verify that the relation, URI template, and variables are advertised correctly. With Spring MVC, `MockMvc` provides a real request context for `WebMvcLinkBuilder` and lets you inspect the serialized response:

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
class ApiRootSearchLinkTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void publishesTemplatedSearchLink() throws Exception {
        mockMvc.perform(get("/api").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.search.href").exists())
                .andExpect(jsonPath("$._links.search.href")
                        .value(containsString("status")))
                .andExpect(jsonPath("$._links.search.href")
                        .value(containsString("customerId")))
                .andExpect(jsonPath("$._links.search.templated").value(true));
    }
}
```

Additionally, verify:

- Every template variable matches the query parameter accepted by the controller.
- Expanded URIs properly encode special characters.
- Filters are preserved in pagination links.
- Search returns accurate results with either a single filter or multiple filters.
- Invalid parameters return status codes and errors matching the API contract.
- Clients cannot search for data outside their authorization scope.
- The HAL-FORMS media type renders affordances when the endpoint needs form metadata.

## 15. Common mistakes

**Advertising only a collection URL without a relation:** clients do not know that the link represents a search capability. Use the `search` relation when appropriate.

**Using a plain link for an endpoint with many query parameters:** clients must know filter names in advance and assemble URLs manually. Use a URI template to advertise variables.

**Confusing URI templates with form metadata:** templates declare URI variables; affordances can describe the HTTP method, output, and parameters. Use the level of metadata clients need.

**Assuming plain HAL serializes all affordances:** affordances are rendered according to the media type. Choose a supporting media type if operation templates are needed.

**Advertising variables not supported by the endpoint:** clients construct invalid requests. Synchronize templates with handler signatures and test them.

**Losing filters in pagination links:** clients drift out of the current search result set. Preserve filters, sort order, and search context in subsequent links.

**Treating a search link as an access control check:** clients can still modify URLs or send direct requests. The server must authenticate and authorize every request.

**Placing sensitive data in query strings:** URLs can be logged or stored in history. Use a more suitable method when search criteria require protection.

## 16. Implementation checklist

- Declare a search endpoint with clear semantics and HTTP method.
- Use `IanaLinkRelations.SEARCH` to advertise the search relation.
- Use `WebMvcLinkBuilder` to build the base URI from controller mappings.
- Use `UriTemplate` and `TemplateVariable` for variable query parameters.
- Use `Affordances` and `QueryParameter` if detailed operation and parameter descriptions are needed.
- Advertise only the filters, `page`, `size`, and `sort` that the handler actually supports.
- Synchronize query parameters with `@RequestParam` and `Pageable`.
- Preserve filters and sort order in pagination links.
- Choose an affordance-supporting media type if clients need form metadata.
- Validate inputs, constrain queries, and enforce authorization on the server.
- Test relations, URI templates, variables, and navigation links with `MockMvc`.
- Guide clients to discover links instead of hardcoding endpoints.

Search links allow REST APIs to advertise search capabilities directly in hypermedia. When the `search` relation conveys the right meaning, URI templates list query parameters, and affordances add metadata where needed, clients can discover, render UIs, and send requests without depending on the server's internal URL structure.

## References

- [Spring HATEOAS Reference – URI templates](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.uri-templates)
- [Spring HATEOAS Reference – Building links in Spring MVC](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.mvc)
- [Spring HATEOAS Reference – Building affordances manually](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances)
- [Spring HATEOAS API – QueryParameter](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/QueryParameter.html)
- [Spring HATEOAS API – IanaLinkRelations](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
