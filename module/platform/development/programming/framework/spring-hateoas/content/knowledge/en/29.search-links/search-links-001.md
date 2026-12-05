# Search Resource

A REST API often needs to allow clients to search for resources by keyword or filter criteria. A client might need to find orders by status, customer, date range, or description. If the client has to know the search endpoint in advance and manually append query parameter names to the URL, it becomes coupled to the server's URI structure.

Spring HATEOAS lets you advertise a search link using the `search` relation. This link can contain a URI template with query parameter variables that the client expands based on its search criteria. When you need a richer description of the GET operation and its input parameters, you can attach an affordance to the link. As a result, the client discovers where to search and how to pass criteria without hardcoding endpoints.

This lesson covers how to design a search resource in Spring HATEOAS, how to use the IANA `search` relation, build URI templates, describe query parameters with affordances, handle search results, and test search links.

## 1. What is a search resource?

A search resource is an entry point that clients use to discover or execute queries over a collection of resources. For example, an orders API can provide:

- Collection resource: list of orders.
- Search resource: endpoint to find orders by criteria.
- Item resource: a specific order.

The client does not need to know the search path beforehand if the collection advertises the `search` link relation.

~~~mermaid
flowchart TD
    A["API root"] --> B["orders collection"]
    B -->|"search"| C["search resource"]
    C -->|"query parameters"| D["filtered result collection"]
    D -->|"self"| E["order item"]
~~~

A search resource can be a dedicated endpoint such as `/api/orders/search`, or the same collection URI `/api/orders` supporting query parameters. What matters is that the link relation and parameter contract tell the client how to discover the search operation.

## 2. The IANA search relation

Spring HATEOAS provides `IanaLinkRelations.SEARCH`, corresponding to the `search` relation in the IANA registry. This relation indicates a resource that can be used to search within the context of the current link and its related resources.

You can create a simple link:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link search = Link.of(
        "/api/orders/search",
        IanaLinkRelations.SEARCH
);
~~~

In a HAL representation, the link is displayed as follows:

~~~json
{
  "_links": {
    "search": {
      "href": "https://api.example.com/api/orders/search"
    }
  }
}
~~~

The `search` relation tells the client the meaning of the link. It does not by itself describe query parameters, data types, valid values, or how to expand the URI. To describe that information, use a URI template or an affordance.

## 3. Why use a URI template?

A search endpoint typically accepts optional query parameters. For example:

~~~http
GET /api/orders/search?q=spring&status=PAID&customerId=7
~~~

If the client had to assemble the URI manually, it would need to know:

- The endpoint path `/api/orders/search`.
- The parameter names `q`, `status`, `customerId`.
- How to join multiple parameters with `?` and `&`.
- How to encode values containing spaces, `&`, or special characters.

A URI template advertises the parameter structure directly in the link. The client only needs to provide values for the variables:

~~~text
/api/orders/search{?q,status,customerId}
~~~

The `{?q,status,customerId}` notation indicates that the variables are query parameters. The client does not have to guess the URI structure; it simply expands the template with the values it wants to search for.

## 4. Creating a URI template with Spring HATEOAS

Spring HATEOAS provides `UriTemplate`, `TemplateVariable`, and `Link` to build a link with variables. For example:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;

UriTemplate template = UriTemplate.of("/api/orders/search")
        .with(TemplateVariable.requestParameter("q"))
        .with(TemplateVariable.requestParameter("status"))
        .with(TemplateVariable.requestParameter("customerId"));

Link search = Link.of(template, IanaLinkRelations.SEARCH);
~~~

`TemplateVariable.requestParameter(...)` creates an optional query parameter variable. `Link.of(UriTemplate, LinkRelation)` combines the template with the `search` relation.

You can verify the link:

~~~java
assertThat(search.getRel()).isEqualTo(IanaLinkRelations.SEARCH);
assertThat(search.isTemplated()).isTrue();
assertThat(search.getVariableNames())
        .containsExactly("q", "status", "customerId");
~~~

When serialized as HAL, the link is represented as:

~~~json
{
  "_links": {
    "search": {
      "href": "https://api.example.com/api/orders/search{?q,status,customerId}",
      "templated": true
    }
  }
}
~~~

`templated: true` lets the client know that `href` contains variables that must be expanded before sending a request.

## 5. Expanding a URI template on the client side

The client can expand the link by passing a map of values:

~~~java
import java.util.Map;

Link concreteSearch = search.expand(Map.of(
        "q", "spring hateoas",
        "status", "PAID",
        "customerId", 7
));
~~~

The result is a concrete URI link, equivalent to:

~~~text
/api/orders/search?q=spring%20hateoas&status=PAID&customerId=7
~~~

Values containing special characters are encoded according to URI template rules. Do not concatenate strings manually like `"?q=" + query`, because that easily produces invalid URIs when values contain spaces, `&`, `+`, or Unicode characters.

If you omit an optional variable when expanding, that variable will not appear in the resulting URI:

~~~java
Link paidOrders = search.expand(Map.of(
        "status", "PAID"
));
~~~

The expanded URI contains only `status=PAID`. The other criteria do not have to be sent.

## 6. Using the IANA search relation in a collection resource

Suppose `OrderController` manages the orders collection. The collection can advertise the search link alongside the `self` link:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler orderAssembler
    ) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public CollectionModel<EntityModel<OrderDto>> all() {
        CollectionModel<EntityModel<OrderDto>> model =
                orderAssembler.toCollectionModel(orderService.findRecent());

        String searchUri = linkTo(OrderController.class)
                .slash("search")
                .toUri()
                .toString();

        UriTemplate searchTemplate = UriTemplate.of(searchUri)
                .with(TemplateVariable.requestParameter("q"))
                .with(TemplateVariable.requestParameter("status"))
                .with(TemplateVariable.requestParameter("customerId"));

        Link search = Link.of(searchTemplate, IanaLinkRelations.SEARCH);

        return model.add(search);
    }
}
~~~

This example assumes `OrderService`, `OrderDto`, and `OrderModelAssembler` are already declared in the application. `linkTo(OrderController.class)` resolves the controller's root mapping; `slash("search")` appends the search segment. `UriTemplate` adds the optional query parameters.

Simplified types used by the subsequent examples:

~~~java
public enum OrderStatus {
    PENDING,
    PAID,
    SHIPPED,
    CANCELLED
}

public record Order(
        Long id,
        OrderStatus status,
        Long customerId
) {
}

public record OrderDto(
        Long id,
        String status
) {
}
~~~

`OrderService` can declare the queries used in the examples:

~~~java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface OrderService {
    List<Order> findRecent();

    List<Order> search(
            String query,
            OrderStatus status,
            Long customerId
    );

    Page<Order> search(
            String query,
            OrderStatus status,
            Pageable pageable
    );
}
~~~

`OrderModelAssembler` is assumed to implement `RepresentationModelAssembler<Order, EntityModel<OrderDto>>` to convert each `Order` into an `EntityModel<OrderDto>` and attach a `self` link.

If the controller has the `/api/orders` mapping, the link is derived from that mapping instead of repeating the URL across multiple places. When the controller mapping changes, links built from the controller update accordingly.

## 7. Declaring the endpoint that accepts search criteria

The search endpoint needs to accept parameters matching the template:

~~~java
import java.util.List;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

// Placed in OrderController with the /api/orders mapping declared.
@GetMapping(
        value = "/search",
        produces = MediaTypes.HAL_JSON_VALUE
)
public CollectionModel<EntityModel<OrderDto>> search(
        @RequestParam(name = "q", required = false) String query,
        @RequestParam(name = "status", required = false) OrderStatus status,
        @RequestParam(name = "customerId", required = false) Long customerId
) {
    List<Order> results = orderService.search(query, status, customerId);

    return orderAssembler.toCollectionModel(results)
            .add(linkTo(methodOn(OrderController.class)
                    .search(query, status, customerId)).withSelfRel());
}
~~~

Spring MVC binds the query parameters to the method parameters:

| Query parameter | Java parameter | Meaning |
| --- | --- | --- |
| q | String query | Search keyword |
| status | OrderStatus status | Order status |
| customerId | Long customerId | Related customer |

`required = false` allows clients to send only a subset of criteria. The service must properly handle missing parameters, empty strings, or invalid values. For enums, Spring MVC returns a conversion error if the client sends a value that cannot be mapped.

The `self` link in the results should reflect the actual criteria used. That way, the client can revisit the exact current query.

## 8. Keeping query parameters consistent in links

When creating a search link, variable names in the URI template must match the names accepted by the endpoint. If the template advertises `customerId` while the controller accepts `customer`, the client may expand a URI that the endpoint does not understand.

Maintain a clear mapping table:

| Name advertised in template | Name on @RequestParam |
| --- | --- |
| q | q |
| status | status |
| customerId | customerId |

You can give the Java parameter a different name from the query parameter as long as `name` or `value` is explicitly declared in `@RequestParam`. The HTTP contract still relies on the advertised query parameter name.

When adding a new filter, add both the endpoint parameter and the template variable. If you only add the parameter to the controller without advertising it in the link, HATEOAS clients have no way to discover that parameter through the search link.

## 9. Search affordances describing GET operations

A URI template tells the client which query variables can be filled in. An affordance provides additional metadata about the operation, such as the HTTP method, output model, and input parameters.

Spring HATEOAS allows building affordances manually using `Affordances`:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.QueryParameter;
import org.springframework.hateoas.mediatype.Affordances;
import org.springframework.http.HttpMethod;

Link searchWithAffordance = Affordances.of(search)
        .afford(HttpMethod.GET)
        .withOutput(OrderDto.class)
        .addParameters(
                QueryParameter.optional("q"),
                QueryParameter.optional("status"),
                QueryParameter.optional("customerId")
        )
        .withName("searchOrders")
        .toLink();
~~~

`QueryParameter.optional(...)` describes an optional search parameter. If a criterion is mandatory, you can use `QueryParameter.required(...)`. `withOutput(...)` describes the result data type; `withName(...)` names the affordance so clients can distinguish operations.

`QueryParameter` focuses on the name, default value if any, and whether the parameter is required. It does not carry the full Java type of the parameter. Therefore, when building affordances manually, do not assume the client will receive `type: number` simply because the query parameter maps to `Long` in the controller. If the UI needs detailed input type metadata, use an affordance derived from a handler method or a separate metadata mechanism supported by the media type. The server must still convert and validate values upon receiving requests.

The example above assumes the `search` variable is the search link created in the previous section. You can attach this affordance to the collection representation so that media types supporting affordances render the corresponding metadata.

When advertising an affordance, add `searchWithAffordance` to the collection instead of the plain `search` link created in section 6. Do not add two links with the same `search` relation unless the client has a reason to distinguish between them.

## 10. How HAL and HAL-FORMS represent search links

With plain HAL, the client receives the `search` link relation and a URI template:

~~~json
{
  "_links": {
    "search": {
      "href": "https://api.example.com/api/orders/search{?q,status,customerId}",
      "templated": true
    }
  }
}
~~~

HAL-FORMS can render a GET affordance as a template with input properties. Simplified example:

~~~json
{
  "_links": {
    "search": {
      "href": "https://api.example.com/api/orders/search"
    }
  },
  "_templates": {
    "searchOrders": {
      "method": "get",
      "properties": [
        {
          "name": "q",
          "required": false
        },
        {
          "name": "status",
          "required": false
        },
        {
          "name": "customerId",
          "required": false
        }
      ]
    }
  }
}
~~~

These are two complementary representations:

- HAL URI templates advertise the variables available to expand `href`.
- HAL-FORMS templates describe a GET operation and its input fields for user interfaces.

If the API requires an automatically generated search UI, advertise an affordance and support the HAL-FORMS media type. If clients only need to know parameter names and construct requests themselves, a URI template is usually sufficient.

## 11. Searching with collection parameters

Some filters accept multiple values, such as finding orders matching one of several statuses:

~~~http
GET /api/orders/search?status=PAID&status=SHIPPED
~~~

The controller can accept a collection:

~~~java
@GetMapping("/search")
public CollectionModel<EntityModel<OrderDto>> search(
        @RequestParam(name = "status", required = false)
        List<OrderStatus> statuses
) {
    // Find orders having one of the submitted statuses.
}
~~~

In a URI template, a collection-valued request parameter can be represented in composite form, repeating the parameter name:

~~~text
status=PAID&status=SHIPPED
~~~

Spring MVC supports both repeated-name and comma-separated forms. Spring HATEOAS generates the composite form by default. If you want the comma-separated form, you can use `@NonComposite`:

~~~java
import org.springframework.hateoas.NonComposite;

@GetMapping("/search")
public CollectionModel<EntityModel<OrderDto>> search(
        @NonComposite
        @RequestParam(name = "status", required = false)
        List<OrderStatus> statuses
) {
    // ...
}
~~~

When using collection parameters, keep the representation consistent across the controller, link template, and client. Do not assume that every client automatically treats commas inside a single query value as multiple values.

## 12. Combining pagination and search

Search endpoints often return many results, so you can combine `Pageable` and `PagedResourcesAssembler`:

~~~java
@GetMapping("/search")
public PagedModel<EntityModel<OrderDto>> search(
        @RequestParam(name = "q", required = false) String query,
        @RequestParam(name = "status", required = false) OrderStatus status,
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler
) {
    Page<Order> results = orderService.search(query, status, pageable);
    return pagedAssembler.toModel(results, orderAssembler);
}
~~~

When search is paginated, the `first`, `prev`, `self`, `next`, and `last` links must preserve the filter criteria. If the `next` link only changes `page` and drops `q` or `status`, the client will switch to a different result set.

Spring Data web support and `PagedResourcesAssembler` can generate page links based on the current request. Test that search query parameters are preserved in pagination links, especially when custom sorting or filters are involved.

## 13. Testing search links and URI templates

You can verify the relation, templated state, and variable list with a unit test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;

class SearchLinkTest {

    @Test
    void exposesSearchRelationWithOptionalQueryVariables() {
        UriTemplate template = UriTemplate.of("/api/orders/search")
                .with(TemplateVariable.requestParameter("q"))
                .with(TemplateVariable.requestParameter("status"));

        Link search = Link.of(template, IanaLinkRelations.SEARCH);

        assertThat(search.getRel()).isEqualTo(IanaLinkRelations.SEARCH);
        assertThat(search.isTemplated()).isTrue();
        assertThat(search.getVariableNames())
                .containsExactly("q", "status");

        Link expanded = search.expand(Map.of("status", "PAID"));
        assertThat(expanded.getHref()).contains("status=PAID");
        assertThat(expanded.getHref()).doesNotContain("{");
    }
}
~~~

The test verifies that the client can recognize the search link and expand a subset of variables. For values containing spaces or special characters, test the encoded URI rather than concatenating strings manually.

## 14. Testing search links in HAL responses with MockMvc

An MVC test can verify that the collection advertises the `search` relation:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderSearchLinkMvcTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void exposesTemplatedSearchLink() throws Exception {
        when(orderService.findRecent()).thenReturn(List.of());

        mockMvc.perform(get("/api/orders")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.search.href")
                        .value(org.hamcrest.Matchers.containsString(
                                "/api/orders/search{?q,status,customerId}"
                        )))
                .andExpect(jsonPath("$._links.search.templated")
                        .value(true));
    }
}
~~~

This is an illustrative slice test. The service used to load the recent list must be mocked or configured in the test context. If the application produces absolute URIs, assert on the path and template portion rather than hardcoding the hostname or port.

## 15. Testing the search endpoint

Test the endpoint to confirm query parameters are bound and passed to the service:

~~~java
import static org.mockito.Mockito.verify;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void acceptsSearchQueryParameters() throws Exception {
    mockMvc.perform(get("/api/orders/search")
                    .param("q", "spring hateoas")
                    .param("status", "PAID")
                    .param("customerId", "7")
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk());

    verify(orderService).search(
            "spring hateoas",
            OrderStatus.PAID,
            7L
    );
}
~~~

The test above assumes `OrderService.search` has a signature taking the three corresponding criteria. You can add a test passing only `status` to ensure optional parameters work independently.

Cases to test:

- No query parameters sent: the endpoint applies defaults or returns all matching results.
- Only one criterion sent: remaining criteria are treated as absent.
- Invalid enum or ID sent: returns an appropriate conversion/validation error.
- Value with spaces or Unicode sent: URI template expands and encodes properly.
- Empty result: the response still has a valid hypermedia collection structure.
- Search link keeps the `search` relation and includes all variables supported by the endpoint.
- Pagination links preserve search criteria.

## 16. Designing safe and stable search queries

Query parameters are part of the API contract. Use meaningful names, keep them stable, and avoid coupling clients to database column names.

For example, advertise `createdAfter` instead of the internal column name `created_at_utc`. The service can map query parameters to an appropriate specification or repository criteria.

Key considerations:

- Limit the length of search keywords.
- Validate enums, IDs, and date ranges.
- Limit the number of elements in collection parameters.
- Apply appropriate page size limits and timeouts.
- Do not include sensitive data in the query string, as URLs can appear in logs, browser history, or observability systems.
- Do not rely on the search link as an authorization mechanism; the endpoint must still enforce access control.

GET is suitable for safe, cacheable queries that do not mutate state. If a query is very complex or contains sensitive data that should not appear in the URL, consider designing a POST search operation with an appropriate input model and affordance.

## 17. Common mistakes

**Using an arbitrary relation instead of search.** If the link actually leads to a search resource, the IANA `search` relation helps clients understand its standard meaning.

**Advertising a search link without variables.** The client knows the endpoint but still has to guess query parameter names. Use a URI template or affordance to advertise parameters.

**Confusing a URI template with an executable endpoint.** A template is only a URI pattern. The server still needs a controller mapping that accepts the corresponding query parameters.

**Variable names not matching @RequestParam.** Advertising `customerId` in the template while the controller accepts `customer` causes clients to send requests violating the contract. Keep parameter names synchronized.

**Manually concatenating query strings.** This easily causes encoding and separator bugs. Use `UriTemplate` and `Link.expand(...)`.

**Failing to distinguish links and affordances.** A `search` link advertises the target; an affordance describes the method and query parameters. Use affordances when clients need detailed operation metadata.

**Losing filters during pagination.** The `next` link must preserve search criteria, sorting, and related query parameters.

**Putting sensitive data in URLs.** Query strings can be logged or stored in history. Choose an HTTP method and input model appropriate to the sensitivity of the query.

## 18. Key takeaways

A search resource is the entry point for clients to search within a collection of resources. Spring HATEOAS provides `IanaLinkRelations.SEARCH` to advertise links with search semantics. The link can contain a URI template with optional query parameters; clients expand the template with actual values instead of manually constructing URLs.

`UriTemplate`, `TemplateVariable.requestParameter(...)`, and `Link.of(...)` build templated search links. If you need to clearly describe the GET operation, output model, and parameters, use `Affordances` with `QueryParameter.optional(...)` or `required(...)`. HAL represents templated links; HAL-FORMS can render affordances as templates with input properties.

The search endpoint must accept the exact advertised parameters, validate input, and preserve filter criteria in pagination links. Test the relation, variable names, URI expansion, query binding, and hypermedia output. Clients should discover search through server-advertised links rather than depending on internal URI structures.

## References

- [Spring HATEOAS Reference – URI Templates](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.uri-templates)
- [Spring HATEOAS Reference – Link Relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.link-relations)
- [Spring HATEOAS Reference – Affordances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.affordances)
- [IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [UriTemplate API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/UriTemplate.html)
- [QueryParameter API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/QueryParameter.html)
