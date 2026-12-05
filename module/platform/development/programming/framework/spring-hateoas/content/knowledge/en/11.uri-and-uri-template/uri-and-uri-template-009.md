# Template Expansion

A REST API often provides links with parameters that vary per request. For example, a client might search for orders by status, choose a page and page size, or open an order's details by ID. If the server only returned a fixed URI for each case, the client would have to manually concatenate query parameters or substitute path segments. That approach couples the client to URI structure and easily produces invalid URLs.

URI Templates allow representing a URI with unassigned variables. The server can publish a template in a hypermedia link; the client or application can expand the template with concrete values to produce a complete URI. Spring HATEOAS supports templated links via Link and provides expansion with variable values.

This lesson focuses on reading URI Template syntax, creating templated links in Spring HATEOAS, calling Link.expand, handling path and query variables, and testing expansion results.

## 1. URIs and URI Templates

A URI (Uniform Resource Identifier) is an identifier used to reference a resource. A concrete URI might be:

~~~text
https://api.example.com/api/orders/42
~~~

The URI above points to the order with ID 42. When referencing different orders, the ID portion can be replaced with a variable:

~~~text
https://api.example.com/api/orders/{id}
~~~

This is a URI Template. The variable id does not yet have a concrete value. When expanded with id = 42, the template produces the URI:

~~~text
https://api.example.com/api/orders/42
~~~

A template can also contain query variables:

~~~text
https://api.example.com/api/orders{?status,page,size}
~~~

When expanded with status = PENDING, page = 0, and size = 20, the resulting URI can be:

~~~text
https://api.example.com/api/orders?status=PENDING&page=0&size=20
~~~

URI Templates are specified in RFC 6570. It defines expression syntax for inserting variables into different parts of a URI, such as path, query, or fragment. A template is not a complete URI to be sent verbatim in all contexts; the application must expand the needed variables before calling the endpoint.

## 2. Why Do APIs Publish URI Templates?

Suppose an API has an order search endpoint:

~~~http
GET /api/orders?status=PENDING&page=0&size=20
~~~

If the client had to construct the query string itself, it would need to know parameter names, value encoding rules, and pagination rules. When the server renames a parameter or adds a filter parameter, many clients might need to be updated.

The server can publish a template:

~~~text
/api/orders{?status,page,size,sort}
~~~

The client reads the template to discover which variables can be supplied. The server still controls the endpoint and parameter semantics; the client simply fills values into the published placeholders.

URI Templates are useful when:

- A link can lead to multiple URIs depending on variable values.
- The API supports filtering, pagination, or sorting via query parameters.
- The client needs to build a sub-resource URI based on an identifier.
- The server wants to advertise how to reference resources without forcing clients to concatenate URL strings.

Templates reduce coupling to URI structure, but they do not replace semantic documentation. Clients still need to understand the meaning of rel and the variables published by the template.

## 3. Common URI Template Expression Syntax

URI Templates use curly braces to denote variables and operators to determine expansion behavior. Common forms:

| Syntax | Meaning | Example After Expansion |
| --- | --- | --- |
| {id} | Inserts variable at the current position | /orders/42 |
| {/id} | Prepends a slash before the variable | /orders/42 |
| {?page,size} | Starts query string with the variables | /orders?page=0&size=20 |
| {&sort,status} | Appends variables to an existing query string | /orders?page=0&sort=createdAt |
| {#section} | Appends a fragment | /orders#summary |
| {+path} | Expands variable under rules allowing reserved characters | /files/a/b |

In REST APIs, the two most frequently used forms are path variables and query variables:

~~~text
/api/orders/{id}
/api/orders{?status,page,size,sort}
~~~

Path variables typically represent the identifier of a resource. Query variables are typically used to filter, sort, or paginate a collection.

The operator affects how values are encoded. For standard query expressions, special characters in values are percent-encoded so they are not mistaken for URI structural delimiters. Therefore, applications should use a template expansion library rather than manual string concatenation.

## 4. Creating Templated Links with Spring HATEOAS

In Spring HATEOAS, Link represents a hypermedia link. When href contains a URI Template, the Link can be recognized as templated. HAL represents this using the templated: true attribute.

Example of creating a search link:

~~~java
import org.springframework.hateoas.Link;

Link searchLink = Link
        .of("/api/orders{?status,page,size,sort}")
        .withRel("search");
~~~

You can add the link to an EntityModel:

~~~java
import org.springframework.hateoas.EntityModel;

EntityModel<OrderSummary> model = EntityModel.of(summary)
        .add(searchLink);
~~~

In this example, the search rel describes the link's purpose. The URI Template indicates that the client can supply status, page, size, and sort. The Link does not call the endpoint by itself, nor does it validate whether values are valid according to business rules.

An illustrative HAL response:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "search": {
      "href": "https://api.example.com/api/orders{?status,page,size,sort}",
      "templated": true
    }
  }
}
~~~

The templated attribute informs the client that href is a template. The client must expand the variables before sending a request to the resulting URI. The client should not treat curly braces as literal characters of the endpoint's query string.

## 5. Expanding Templates with Link.expand

Spring HATEOAS provides the expand method on Link to substitute variables in a URI Template with concrete values. You can pass a map of variable names and corresponding values:

~~~java
import java.util.Map;

import org.springframework.hateoas.Link;

Link searchTemplate = Link
        .of("/api/orders{?status,page,size,sort}")
        .withRel("search");

Link concreteLink = searchTemplate.expand(Map.of(
        "status", "PENDING",
        "page", 0,
        "size", 20,
        "sort", "createdAt,desc"
));

System.out.println(concreteLink.getHref());
~~~

The result is an expanded Link. Variables are replaced with their respective values and the query string is built according to URI Template rules. Once fully expanded, the link no longer needs the templated flag for the substituted variables.

You can check the state of a link:

~~~java
boolean templated = searchTemplate.isTemplated();
boolean expanded = concreteLink.isTemplated();
~~~

In this example, searchTemplate is templated; concreteLink is a concrete URI after variables have been expanded. The expand method produces a new link for use; it does not send an HTTP request and does not change resource state on the server.

When expanding, supply the exact variable names appearing in the template. Variable names are part of the navigation contract. If the template advertises page, the client should not pass p or pageNumber instead unless the API defines a separate template.

## 6. Expanding Path Variables

Path variables are typically used to identify a specific resource. Example:

~~~java
Link orderTemplate = Link
        .of("/api/orders/{id}")
        .withRel("item");

Link orderLink = orderTemplate.expand(Map.of("id", 42));
~~~

The template /api/orders/{id} expands to /api/orders/42. The client can use the item link to reference a specific order.

With a template containing multiple variables:

~~~java
Link itemTemplate = Link
        .of("/api/orders/{orderId}/items/{itemId}")
        .withRel("item");

Link itemLink = itemTemplate.expand(Map.of(
        "orderId", 42,
        "itemId", 3
));
~~~

Resulting URI:

~~~text
/api/orders/42/items/3
~~~

Variable values must be encoded for the URI context. If an identifier contains spaces or special characters, use the library's expansion mechanism to avoid breaking path structure. Do not replace `{id}` manually with an arbitrary string, because `/`, `?`, `#`, or `%` characters can alter how the URI is parsed.

## 7. Expanding Query Variables

Query variables are commonly used for collection search:

~~~java
Link template = Link
        .of("/api/orders{?status,page,size}")
        .withRel("search");

Link pendingOrders = template.expand(Map.of(
        "status", "PENDING",
        "page", 0,
        "size", 20
));
~~~

Corresponding result:

~~~text
/api/orders?status=PENDING&page=0&size=20
~~~

If a query value contains characters requiring encoding, such as a customer name with spaces or `&`, the library encodes the value according to template rules. This prevents a data value from accidentally acting as a delimiter between parameters.

For example, a search value might be:

~~~java
Link search = Link.of("/api/orders{?customerName}")
        .withRel("search");

Link expanded = search.expand(Map.of(
        "customerName", "Alice & Bob"
));
~~~

The expanded value must be percent-encoded per URI Template rules. When reading the resulting URI, the server decodes query parameters according to HTTP framework rules.

A template can have multiple optional variables. If the client does not need to filter by status, it can expand the template with page and size without supplying status. Variables without values are handled according to the expression's expansion rules; clients should test the variable combinations the API is expected to support.

## 8. Creating Templates from Spring MVC Mappings

When links are generated from controller mappings, Spring HATEOAS can infer the path and parameter metadata from the referenced method. Example:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

// This method lives inside OrderController, which already has orderAssembler and orderService.
@GetMapping("/api/orders")
public CollectionModel<EntityModel<OrderDto>> search(
        @RequestParam(required = false) String status,
        @RequestParam(required = false) Integer page,
        @RequestParam(required = false) Integer size
) {
    return orderAssembler.toCollectionModel(
            orderService.search(status, page, size)
    );
}

Link searchLink = linkTo(methodOn(OrderController.class)
        .search(null, null, null))
        .withRel("search");
~~~

When creating links from methodOn, null arguments can be preserved as template variables based on mapping metadata. This keeps links aligned with the controller method when paths change. Verify the actual href and templated flag in your project's version of Spring HATEOAS, especially when methods have many optional parameters or complex mapping rules.

If you need precise control over the set of published variables, create a Link with an explicit template as in previous examples. Either way, ensure the template only advertises parameters that the endpoint actually supports.

## 9. Combining Templates with RepresentationModelAssembler

An assembler can add a template link to a representation so clients discover search functionality:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.stereotype.Component;

@Component
public class OrderSummaryAssembler {

    public EntityModel<OrderSummary> toModel(OrderSummary summary) {
        Link search = Link
                .of("/api/orders{?status,page,size,sort}")
                .withRel("search");

        return EntityModel.of(summary)
                .add(search);
    }
}
~~~

This illustrative snippet focuses on publishing the template. In a real application, the base URI should be generated according to the request configuration and controller mapping, especially when the application runs behind a reverse proxy or has a context path. Avoid hardcoding hostnames in assemblers.

If a template link depends on a parent resource, build href from the mapping or an appropriate URI builder to preserve the parent identifier. For example, a line-items collection template for order 42 might be /api/orders/42/items{?page,size}. When the client expands page and size, the order identifier stays intact.

## 10. Templates Do Not Replace Affordances

A URI Template shows which variables can be inserted into a URI. It does not fully describe the HTTP method, request body schema, or business preconditions of an operation.

For example, the template:

~~~text
/api/orders{?status,page,size}
~~~

shows that the client can supply query variables. It does not state whether the endpoint supports GET or POST, does not specify valid values for status, and does not describe required permissions.

If clients need to discover how to execute an operation, the API can publish affordances or an appropriate media type contract. Affordances can describe HTTP methods and input payloads. The server must still verify authentication, authorization, resource state, and parameter validity upon receiving requests.

Do not confuse a template having a status variable with allowing clients to set an order's status to any arbitrary value. Variable names only describe URI placeholders; business rules are enforced by the endpoint and service.

## 11. URI Encoding and Protection Rules

Expanding a URI Template must respect each variable's context:

- Path variables represent an identifier segment; do not let input data inject extra segments.
- Query variables represent parameter values; characters such as &, =, #, and spaces must be properly encoded.
- Do not construct query strings via concatenation, which easily causes malformed URLs or URI-layer injection bugs.
- Do not decode and re-encode repeatedly; doing so can alter values or cause double encoding.
- Do not put secrets such as access tokens, passwords, or sensitive personal information in URIs, as URIs commonly appear in logs, browser history, and monitoring systems.

Templates published by a server should also be treated as untrusted remote input. Clients should only follow URIs compliant with the application's security policy, such as checking scheme, host, or domain scope if an API can return links to external systems.

## 12. Testing URI Templates and Link.expand

Tests should verify that the template has the right variables, expands to the expected values, and produces a safe URI.

Example of testing Link directly:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.Link;

class OrderLinkTemplateTest {

    @Test
    void expandsSearchTemplate() {
        Link template = Link
                .of("/api/orders{?status,page,size}")
                .withRel("search");

        assertThat(template.isTemplated()).isTrue();

        Link expanded = template.expand(Map.of(
                "status", "PENDING",
                "page", 0,
                "size", 20
        ));

        assertThat(expanded.isTemplated()).isFalse();
        assertThat(expanded.getHref())
                .contains("/api/orders?")
                .contains("status=PENDING")
                .contains("page=0")
                .contains("size=20");
        assertThat(expanded.getRel()).isEqualTo(template.getRel());
    }
}
~~~

Example of testing links in a HAL response with MockMvc:

~~~java
mockMvc.perform(get("/api/orders/42")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
            .value(org.hamcrest.Matchers.containsString(
                    "{?status,page,size,sort}"
            )));
~~~

These tests are illustrative examples; place them in your project's test class and provide the controller, assembler, and required dependencies. Additional cases to test:

- Path templates with one variable and multiple variables.
- Query templates with some variables omitted.
- Values containing spaces, &, non-ASCII characters, or special characters.
- Templates with multiple variables where the client supplies only a subset.
- Links preserving their rel after expansion.
- HAL href having templated: true before expansion.
- Expanded URIs leaving no required variables unsubstituted.

Do not assert only a single absolute URL string if hostname and context path vary by environment. You can assert the path, query parameters, and templated status; for encoding cases, verify values after parsing or decoding the URI according to standard rules.

## 13. Common Pitfalls

**Manually assembling URIs via string concatenation.** Concatenation can corrupt ?, &, delimiters, or encoding. Use Link.expand or an appropriate URI builder.

**Confusing a template with a complete URI.** An href with unexpanded variables cannot always be sent directly as a request. Expand the required variables first.

**Not advertising the templated flag.** Clients need to know href is a template. When using Spring HATEOAS Link with a URI Template, check that HAL output includes templated: true.

**Wrong variable names.** If the template advertises page but the client expands with pageNumber, the right variable will not be substituted. Variable names must be consistent between server and client.

**Encoding values in the wrong context.** Data containing /, ?, &, #, or spaces can alter the URI if replaced manually as strings. Use the library's template expansion mechanism.

**Treating a template as a complete action contract.** Templates describe URI variables, not HTTP methods, request bodies, or permissions. Use affordances and endpoint contracts when more information is needed.

**Hardcoding the host in assemblers.** Hostname, scheme, and context path can differ across environments. Generate links from mappings or request context.

## 14. Key Takeaways

A URI Template is a URI pattern with unassigned variables. Expression syntax such as {id}, {?page,size}, and {&sort} specifies how variables expand in the path or query. Spring HATEOAS lets you create a templated Link and expand it via Link.expand with a map of values.

A templated link in HAL has the templated: true attribute. The client reads rel and href, supplies the needed variables, and expands the template to get a concrete URI. Expansion only constructs a URI; it does not send requests, grant permissions, or replace affordances describing methods or input payloads.

Create templates matching the parameters the endpoint supports, let the library handle encoding, avoid manual URI string concatenation, and test both templates and expanded URIs. When combining Link, RepresentationModelAssembler, and controller mappings, Spring HATEOAS helps APIs advertise flexible resource references without forcing clients to guess URL structures.
