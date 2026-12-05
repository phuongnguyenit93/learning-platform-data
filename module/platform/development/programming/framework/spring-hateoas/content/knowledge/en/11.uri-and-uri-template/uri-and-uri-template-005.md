# URI Variables in Spring HATEOAS

URI variables allow a single address pattern to represent many concrete URIs. Instead of generating separate paths for every order ID, filter status, or page number, an API can publish a URI template containing variables. The client fills in the necessary values to open a resource or execute a query.

In Spring HATEOAS, **UriTemplate** supports declaring and expanding URI patterns, while **Link** can carry a URI template to advertise to clients. Combined with **WebMvcLinkBuilder**, an application can also generate URIs from controller mappings without manually concatenating path strings.

## 1. Concrete URIs vs. URI Templates

A concrete URI identifies a single target:

~~~
/orders/42
~~~

A URI template describes a group of URIs using variables:

~~~
/orders/{orderId}
~~~

When **orderId** is replaced with **42**, the pattern expands to **/orders/42**.

| Type | Example | Meaning |
|---|---|---|
| Concrete URI | /orders/42 | Points to a specific order |
| URI template | /orders/{orderId} | Pattern that can produce URIs for many orders |
| Concrete URI with query | /orders?status=PAID&page=2 | Queries a specific page with specific filters |
| URI template with query | /orders{?status,page,size} | Search pattern with optional parameters |

URI variables typically appear in two positions:

- **Path variable:** located in the path, used to identify a resource or part of a resource hierarchy.
- **Query variable:** located in the query string, typically used for filtering, searching, pagination, or sorting.

Examples:

~~~
/orders/{orderId}/items/{itemId}
/orders{?status,page,size,sort}
~~~

The first pattern contains two path variables. The second pattern contains query variables.

## 2. Variable Syntax in URI Templates

Spring HATEOAS supports RFC 6570 URI template syntax. Some common expressions:

| Expression | Expansion Behavior | Example |
|---|---|---|
| {id} | Simple variable | /orders/{id} |
| {/id} | Variable added as a path segment | /orders{/id} |
| {?page,size} | Starts the query string | /orders{?page,size} |
| {&sort,status} | Appends parameters to an existing query | /orders{?page}{&sort,status} |
| {+path} | Expands variable while allowing reserved characters | /files/{+path} |

In typical APIs, the two most frequently seen forms are **{id}** for path variables and **{?page,size}** for query variables.

Example of a search template:

~~~
/orders{?status,page,size,sort}
~~~

When the client supplies status=PAID, page=1, size=20, sort=createdAt,desc, the URI expands to:

~~~
/orders?status=PAID&page=1&size=20&sort=createdAt%2Cdesc
~~~

The exact encoding depends on URI template expansion rules. Commas or special characters may be percent-encoded within query values.

Do not substitute variables manually via string concatenation. URI templates handle expression syntax and value encoding according to the rules, reducing the risk of producing malformed URLs when data contains spaces, `&`, `?`, or Unicode characters.

## 3. Declaring and Expanding UriTemplate

Spring HATEOAS provides the org.springframework.hateoas.UriTemplate class to create and expand URI patterns.

Example with a path variable:

~~~java
import org.springframework.hateoas.UriTemplate;

import java.util.Map;

UriTemplate template = UriTemplate.of("/orders/{orderId}");

String uri = template.expand(
    Map.of("orderId", 42)
);

// /orders/42
~~~

**UriTemplate.of(...)** creates a template. **expand(...)** accepts values for the variables and returns the expanded URI.

Multiple variables can be passed using a Map:

~~~java
UriTemplate template =
    UriTemplate.of("/orders/{orderId}/items/{itemId}");

String uri = template.expand(
    Map.of(
        "orderId", 42,
        "itemId", 3
    )
);

// /orders/42/items/3
~~~

Key names in the Map must match the variable names in the template. Under URI Template rules, omitted variables may be skipped during expansion. If the business contract requires a value, the application must validate its presence before calling expand rather than relying on the template for validation.

## 4. Expanding Query Variables

URI templates can also contain query variables. The **{?name1,name2}** form builds a query string from the supplied values:

~~~java
import org.springframework.hateoas.UriTemplate;

import java.util.Map;

UriTemplate template =
    UriTemplate.of("/orders{?status,page,size}");

String uri = template.expand(
    Map.of(
        "status", "PAID",
        "page", 1,
        "size", 20
    )
);

// /orders?status=PAID&page=1&size=20
~~~

Query variables can be used to advertise flexible search capabilities. The client only needs to supply the values it needs; parameters without values can be omitted during expansion according to template rules.

When a query already exists, the **{&...}** operator appends additional parameters:

~~~java
UriTemplate template = UriTemplate.of(
    "/orders{?status}{&page,size}"
);

String uri = template.expand(
    Map.of(
        "status", "PAID",
        "page", 1,
        "size", 20
    )
);

// /orders?status=PAID&page=1&size=20
~~~

This form is useful when a template is split into an initial query part and additional query parts. When designing an API, keep templates short, give variables clear names, and only advertise parameters that the endpoint actually supports.

## 5. Inspecting Variables in a Template

You may need to know which variables a template contains before expanding it or validating a contract.

~~~java
import org.springframework.hateoas.UriTemplate;
import java.util.Set;

UriTemplate template =
    UriTemplate.of("/orders{?status,page,size}");

Set<String> variableNames = template.getVariableNames();

// status, page, size
~~~

The variable list helps verify whether the advertised template includes the exact parameters the client needs. It is also useful when writing tests or building generic client components.

Do not assume that every variable in a template is required. Template syntax and operators govern how variables participate in the URI; the API must document which variables are required, which are optional, and what values are valid.

## 6. Distinguishing URI Template Variables from Spring MVC Path Variables

These two concepts are related but serve different sides:

- **URI template variable** is a placeholder in a URI pattern, such as {orderId} in /orders/{orderId}.
- **Spring MVC path variable** is a controller parameter annotated with @PathVariable to receive a value from an incoming request.

Example controller mapping:

~~~java
@GetMapping("/orders/{orderId}")
public OrderDto one(@PathVariable Long orderId) {
    // orderId receives its value from the segment in the request URI.
    throw new UnsupportedOperationException("Illustrative example");
}
~~~

The {orderId} expression in the mapping and in the URI template share the same name to represent the same data slot, but they do not automatically generate one another. Declaring a URI template in a Link does not register an endpoint; the controller still needs the corresponding mapping and request handler. Conversely, declaring @PathVariable does not automatically publish a hypermedia link to clients.

## 7. Publishing URI Templates with Link

In Spring HATEOAS, **Link** can hold a URI template. When `href` contains variable expressions, the link is marked as templated so the client knows it must supply values before calling the URI.

Example:

~~~java
import org.springframework.hateoas.Link;

Link searchLink = Link.of(
    "/orders{?status,page,size,sort}",
    "search"
);
~~~

In HAL JSON, a template link is represented with the `templated=true` attribute:

~~~json
{
  "_links": {
    "search": {
      "href": "/orders{?status,page,size,sort}",
      "templated": true
    }
  }
}
~~~

The client reads the search relation, sees that the link is a template, and expands the appropriate variables before sending the request. The client does not need to guess endpoint names or query string conventions.

A path template can also be published:

~~~java
Link orderById = Link.of(
    "/orders/{orderId}",
    "item"
);
~~~

Template links are useful when a representation advertises search or navigation capabilities to a resource whose identifier is not yet known when the response is constructed.

## 8. Generating URIs from Controller Mappings

For a concrete resource, prefer **WebMvcLinkBuilder** to build links from Spring MVC mappings.

Example controller:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{orderId}")
    public OrderDto one(@PathVariable Long orderId) {
        // Find and return the order.
        throw new UnsupportedOperationException("Illustrative example");
    }
}
~~~

Creating a link to a specific order:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link self = linkTo(
    methodOn(OrderController.class).one(42L)
).withSelfRel();
~~~

Spring HATEOAS inspects the mapping and parameter values to generate the concrete URI /orders/42. When the controller mapping changes, links built from the method follow the new mapping.

This differs from publishing a URI template. When orderId is already known, the self link is normally a concrete URI. When you want clients to discover a search endpoint with multiple variables, you can publish a separate templated link.

## 9. Combining URI Templates with RepresentationModel

A representation model can contain both concrete links and template links. For example, an order resource has a concrete self link and a search link for finding other orders:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

OrderDto dto = new OrderDto(42L, "PAID", total);

EntityModel<OrderDto> model = EntityModel.of(dto);

model.add(
    Link.of("/orders/42", "self")
);

model.add(
    Link.of(
        "/orders{?status,page,size,sort}",
        "search"
    )
);
~~~

In this example:

- self points to the order currently being represented.
- search publishes a URI pattern for clients to search the orders collection.

Not every link needs to be a template. Use a concrete URI when the destination is already known; use a URI template when the client must supply variable values to determine the target.

## 10. Encoding and Controlling Variable Values

URI templates help handle structure and encoding, but they do not replace input validation.

For example, a search value may contain spaces or reserved characters:

~~~java
UriTemplate template =
    UriTemplate.of("/orders{?keyword}");

String uri = template.expand(
    Map.of("keyword", "keyboard & mouse")
);
~~~

The query value must be encoded so that the & inside the keyword is not mistaken for a parameter separator. When the server receives the request, the framework decodes the query parameter into the corresponding value.

Principles to follow:

- Do not concatenate user-supplied values directly into paths or query strings.
- Use a URI template or URI builder to handle encoding.
- Validate data types and value ranges after receiving the request.
- Limit keyword length, item counts, and page size.
- Allow only sort parameters supported by the API.
- Do not use URI variable values to bypass authorization or resource ownership checks.

For path variables, pay attention to delimiter characters such as slashes. If a value may contain reserved characters, explicitly define how it is encoded and handled by the server. Never treat an arbitrary path value as safe simply because it was placed in a template.

## 11. Templates, Optional Parameters, and the API Contract

A URI template only describes how to construct a URI. It does not define the endpoint's business rules.

Example:

~~~
/orders{?status,page,size,sort}
~~~

The template indicates that the endpoint has those query variables, but the API contract must still document:

| Variable | Rules to Publish |
|---|---|
| status | Valid statuses and how they combine |
| page | Page index, default value, and bounds |
| size | Maximum page size |
| sort | Supported field names and sort directions |

If a variable is omitted, the server must have documented default behavior. For instance, omitting page might select the first page; omitting size might use a default size. Clients should not have to guess these defaults.

A URI template also does not advertise the HTTP method, request body, or input data schema. To describe a complex operation, an API can combine affordances or a hypermedia format supporting forms, such as HAL-FORMS.

## 12. Testing URI Templates

Unit tests can verify that a template expands to the expected URI:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.UriTemplate;

import java.util.Map;

class UriTemplateTest {

    @Test
    void expandsPathVariables() {
        UriTemplate template =
            UriTemplate.of("/orders/{orderId}/items/{itemId}");

        String uri = template.expand(
            Map.of("orderId", 42, "itemId", 3)
        );

        assertThat(uri).isEqualTo("/orders/42/items/3");
    }

    @Test
    void expandsQueryVariables() {
        UriTemplate template =
            UriTemplate.of("/orders{?status,page,size}");

        String uri = template.expand(
            Map.of(
                "status", "PAID",
                "page", 1,
                "size", 20
            )
        );

        assertThat(uri)
            .isEqualTo("/orders?status=PAID&page=1&size=20");
    }
}
~~~

In addition to expansion tests, verify the serialized links:

~~~java
mockMvc.perform(
        get("/orders/42").accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.search.href")
        .value("/orders{?status,page,size,sort}"))
    .andExpect(jsonPath("$._links.search.templated").value(true));
~~~

Cases to test:

- The template has the exact variable names and operators.
- Path variable values expand properly.
- Query variables are encoded when containing special characters.
- Optional parameters are omitted according to the rules.
- HAL links have templated=true when expected.
- Invalid parameters are rejected or normalized per the contract.
- Clients cannot use URI variables to access resources outside their authorized scope.

## 13. Common Pitfalls When Using URI Variables

| Pitfall | Consequence | Fix |
|---|---|---|
| Confusing a URI template with a concrete URI | Sending a request while variables are still unexpanded | Expand the template or let a hypermedia client handle it |
| Substituting variables via string concatenation | Broken encoding and delimiters | Use UriTemplate or a URI builder |
| Wrong variable name during expand | Fails to produce the right URI | Cross-check variable names between the template and Map |
| Using {?a,b} after an existing query without knowing the operator | Query string structure may break | Use {&a,b} for subsequent parameters |
| Publishing variables without documentation | Clients do not know valid values | Document types, value ranges, and defaults |
| Assuming templates validate input automatically | Invalid values can still reach the server | Validate in the controller/service |
| Publishing a template instead of a concrete link when the target is known | Clients perform unnecessary extra steps | Use a concrete URI for already-identified resources |

## 14. Workflow for Designing URI Variables

When publishing URI templates in Spring HATEOAS, follow this sequence:

1. Determine whether the target is a specific resource or an endpoint requiring parameters.
2. Choose path variables for identification and query variables for filtering, searching, pagination, or sorting.
3. Write the template using appropriate RFC 6570 syntax.
4. Use UriTemplate to expand and test patterns on the server side when needed.
5. Use templated Links to advertise navigation capabilities to hypermedia clients.
6. Use WebMvcLinkBuilder to generate concrete URIs from controller mappings when parameters are already known.
7. Document required and optional variables, data types, defaults, and limits.
8. Test encoding, HAL links, and access permissions on the target endpoint.

URI variables help an API advertise flexible navigation without having to pre-generate a URL for every combination of parameters. Spring HATEOAS supports this through UriTemplate, templated Links, and controller link builders. When variable names, semantics, and expansion rules are clearly designed, clients can discover and consume the API via the hypermedia contract instead of constructing paths themselves.
