# What Is UriTemplate

## Objectives

A regular URI identifies a specific target, such as /api/orders/42. A URI template describes a URI pattern with unsubstituted variables, such as /api/orders/{id} or /api/orders{?status,page,size}. The client can read the variable names, supply values, and expand the template into a concrete URI without having to guess the path structure or query string.

Spring HATEOAS supports URI templates according to RFC 6570. A Link can contain a concrete URI or a URI template; when a template is included in a hypermedia representation, the client can discover which parameters the server accepts for querying or navigation.

After this lesson, you will be able to:

- Distinguish a concrete URI from a URI template.
- Read common variable expressions in RFC 6570 syntax.
- Create and expand a UriTemplate in Spring HATEOAS.
- Identify a templated Link and its variables.
- Understand how URI templates appear in HAL and contract testing.

## Concrete URIs vs. URI Templates

A concrete URI already has all the values needed to identify a target:

~~~text
/api/orders/42
/api/orders?status=PENDING&page=0
~~~

A URI template contains one or more variables enclosed in curly braces:

~~~text
/api/orders/{id}
/api/orders{?status,page,size}
~~~

In the first example, id is a variable located in the path. In the second example, status, page, and size are optional query variables expanded via a query expression. A template is not yet the final URL; it is a pattern for producing a URI once values are provided.

Expansion examples:

| URI template | Variable values | Expanded URI |
|---|---|---|
| /api/orders/{id} | id = 42 | /api/orders/42 |
| /api/orders{?status} | status = PENDING | /api/orders?status=PENDING |
| /api/orders{?status,page,size} | status = PENDING, page = 0, size = 20 | /api/orders?status=PENDING&page=0&size=20 |

Templates allow the server to advertise the navigation structure along with variable names. The client does not need to manually assemble query strings or assume which parameters are supported; the client can read the template and expand the variables it needs to provide.

## URI Template Syntax per RFC 6570

RFC 6570 defines expressions used to insert variables into different parts of a URI. An expression consists of an optional operator followed by one or more variable names.

| Syntax | Purpose | Example |
|---|---|---|
| {id} | Inserts the variable value using simple expansion. | /orders/{id} |
| {/id} | Inserts the variable as a path segment. | /orders{/id} |
| {?status,page} | Builds a query string from the variables. | /orders{?status,page} |
| {&sort} | Appends a variable to an existing query string. | /orders{?status}{&sort} |
| {#section} | Inserts the variable into the fragment. | /docs{#section} |
| {+path} | Expands the variable while preserving reserved characters per RFC rules. | /files/{+path} |

In REST APIs, the two most common forms are path variables and query variables:

- Path variables typically identify a specific resource, such as id in /orders/{id}.
- Query variables typically filter, sort, or paginate a collection, such as /orders{?status,page,size,sort}.

An expression can contain multiple variables. For example, /orders{?status,page,size,sort} indicates that the collection endpoint can accept status, page, size, and sort parameters. The presence of a variable in a template does not mean every value is valid; the server still validates data types, limits, and business rules when receiving a request.

## UriTemplate in Spring HATEOAS

Spring HATEOAS provides the org.springframework.hateoas.UriTemplate type to represent and manipulate URI templates. This type supports creating templates, reading the list of variables, and expanding templates with supplied values.

~~~java
import java.net.URI;
import java.util.List;
import java.util.Map;

import org.springframework.hateoas.UriTemplate;

UriTemplate template = UriTemplate.of("/api/orders/{id}{?projection}");

List<String> variableNames = template.getVariableNames();
// ["id", "projection"]

URI uri = template.expand(Map.of(
        "id", 42,
        "projection", "summary"));

// /api/orders/42?projection=summary
~~~

Key APIs:

| API | Role |
|---|---|
| UriTemplate.of(String) | Creates a template from a URI template string. |
| UriTemplate.isTemplate(String) | Checks whether a string contains template expressions. |
| getVariableNames() | Gets the list of variable names discovered in the template. |
| getVariables() | Gets detailed TemplateVariable metadata. |
| expand(Map<String, ?>) | Expands the template using a map of variable names and values. |
| expand(Object...) | Expands the template using values in the order variables were discovered. |
| with(...) | Adds variable type metadata to the template. |

When using a Map to expand, the keys correspond to the variable names in the template. This approach is easier to read and less order-dependent than passing varargs values. If using varargs, the order of values must match the order of variables in the template.

Spring HATEOAS also provides TemplateVariable and TemplateVariables types to describe variable kinds, such as query parameter or fragment variables. This is useful when creating a template from a base URI and adding variables step by step:

~~~java
import org.springframework.hateoas.TemplateVariable;
import org.springframework.hateoas.UriTemplate;

import static org.springframework.hateoas.TemplateVariable.VariableType.REQUEST_PARAM;

UriTemplate template = UriTemplate.of("/api/orders")
        .with(new TemplateVariable("status", REQUEST_PARAM))
        .with(new TemplateVariable("page", REQUEST_PARAM));

// /api/orders{?status,page}
~~~

Spring HATEOAS has its own UriTemplate in the org.springframework.hateoas package. Do not confuse this type with Spring Framework's org.springframework.web.util.UriTemplate; they belong to different packages and have different API goals. When working with Spring HATEOAS Link, use Spring HATEOAS's UriTemplate.

## URI Templates Inside Link

In Spring HATEOAS, a Link can hold a URI template. When creating a link:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.hateoas.Link;

Link searchLink = Link.of(
        "/api/orders{?status,page,size}",
        "search");

boolean templated = searchLink.isTemplated();
// true

List<String> variables = searchLink.getVariableNames();
// ["status", "page", "size"]

Link expandedLink = searchLink.expand(Map.of(
        "status", "PENDING",
        "page", 0,
        "size", 20));

// href: /api/orders?status=PENDING&page=0&size=20
~~~

Common methods on Link:

- isTemplated() indicates whether href is a template.
- getVariableNames() returns the names of variables in href.
- getTemplate() returns the corresponding UriTemplate.
- expand(Map<String, ?>) creates a new Link with variables expanded.

A Link still has a relation such as self, search, or orders. The relation describes the purpose of the link; the template describes the parameters the client can provide to produce a concrete URI. These two concepts complement each other.

For example, the search relation states that the link is used to search the orders collection. The template shows that the search can accept status, page, and size. The client does not have to infer whether the endpoint has a query parameter named q or invent its own search path.

## Templated Links in HAL

When returning a Link with a URI template in HAL JSON, the serializer marks the link with the templated attribute:

~~~json
{
  "_links": {
    "self": {
      "href": "/api/orders"
    },
    "search": {
      "href": "/api/orders{?status,page,size}",
      "templated": true
    }
  }
}
~~~

The client reads the search relation, sees that the link is templated, and inspects the variables in href. When filtering pending orders, the client expands the template with status=PENDING; when requesting the next page, the client can provide page and size according to the contract.

The templated attribute does not indicate a different endpoint. It tells the client that href contains variables that must be expanded before sending a request. If a link has no variables, the serializer normally omits the templated flag.

Do not strip curly braces or replace a template with an example URI containing dummy values. Doing so prevents clients from discovering the parameters advertised by the server.

## Creating Templates for Collection Endpoints

An API can return a search link alongside the collection's self link. For example, a controller returns a collection model and adds a template link for filtering:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.Link;
import org.springframework.data.domain.Pageable;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/api/orders")
    CollectionModel<OrderModel> findAll(
            @RequestParam(required = false) String status,
            Pageable pageable) {
        CollectionModel<OrderModel> model = assembler.toCollectionModel(
                orderService.findAll(status, pageable));

        Link search = Link.of(
                "/api/orders{?status,page,size,sort}",
                "search");

        return model.add(search);
    }
}
~~~

This is a simplified example illustrating how to publish a URI template. In real applications, generate href from mappings or an appropriate link builder mechanism matching the application configuration to avoid repeating paths. Published variables must correspond to parameters the endpoint actually supports. If the endpoint does not accept sort, do not include sort in the template.

A template can represent optional parameters. Clients can expand only the variables they need according to URI Template syntax. Keep variable names, value types, and their semantics consistent across API versions.

## Encoding and Input Data

Variable values may contain spaces, &, /, or non-ASCII characters. When expanding a template, the library applies encoding rules according to the URI Template expression. Do not manually concatenate query strings or encode values multiple times, as doing so can produce invalid URIs.

For example, a search value such as North & South passed into a query parameter must be encoded so that the & inside the value is not misinterpreted as a separator between two parameters. Use the expansion API of UriTemplate or Link to avoid string concatenation and manual encoding errors.

Notes:

- Choose the right operator for a path segment or query parameter.
- Use a Map with exact variable names to avoid assigning values to the wrong variables.
- Do not pre-encode and then pass already-encoded values into expansion, unless the contract explicitly requires that handling.
- Do not place secret information into the query string just because a template allows that variable; URLs can appear in logs, browser history, or observability systems.
- Templates do not replace validation, authorization, or query limits on the server.

## Testing URI Templates

You can test UriTemplate directly to verify variable names and expanded URIs:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.springframework.hateoas.UriTemplate;

UriTemplate template = UriTemplate.of("/api/orders{?status,page,size}");

assertThat(template.getVariableNames())
        .containsExactly("status", "page", "size");

assertThat(template.expand(Map.of(
        "status", "PENDING",
        "page", 0,
        "size", 20)).toString())
        .isEqualTo("/api/orders?status=PENDING&page=0&size=20");
~~~

For controllers returning HAL, also test href and the templated attribute:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.search.templated").value(true))
        .andExpect(jsonPath("$._links.search.href")
                .value("/api/orders{?status,page,size,sort}"));
~~~

Beyond checking the href string, test the endpoint when receiving expanded values: valid filters, valid page and size, invalid values, and special characters. This confirms that the template advertised by the server matches the actual behavior of the endpoint.

## Common Pitfalls

- **Confusing a URI template with a complete URI:** The template still contains variables; the client must expand it before sending a request.
- **Treating variable names as relation names:** The relation describes the link's purpose, whereas variables describe values to supply.
- **Building query strings via concatenation:** Easy to get delimiters and encoding wrong. Use UriTemplate or Link.expand.
- **Advertising variables the endpoint does not support:** The template must match the handler's actual parameters.
- **Using the wrong operator:** Path and query variables have different syntax. Choose the expression matching the variable's position.
- **Relying on variable order with varargs:** Passing a Map by variable name is clearer and avoids misassigning values.
- **Forgetting to test the templated attribute in HAL:** An href with variables must be recognized as a template so clients handle it properly.
- **Assuming templates guarantee valid requests:** The server must still validate types, permissions, and data limits.

## Workflow for Working with UriTemplate

1. Decide whether a concrete URI or a URI template fits the navigation goal.
2. Choose path, query, or fragment variables according to the URI structure to be published.
3. Create a UriTemplate or Link using Spring HATEOAS APIs and assign a meaningful relation.
4. Check variable names with getVariableNames and expand with a Map when a concrete URI is needed.
5. Return the templated Link in the hypermedia representation; verify HAL includes templated=true.
6. Test expansion, encoding, and endpoint behavior with both valid and invalid values.

UriTemplate enables a server to advertise how to construct parameterized URIs without forcing clients to know URL structures in advance. When Spring HATEOAS combines templates with Link relations, clients can discover the link's purpose, supported variable names, and how to construct the next request according to the hypermedia contract.
