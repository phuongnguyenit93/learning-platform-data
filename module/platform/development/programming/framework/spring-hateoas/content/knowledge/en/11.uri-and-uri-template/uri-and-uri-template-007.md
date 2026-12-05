# Templates and Query Parameters

In REST APIs, a URI template describes a URI containing variables whose values have not yet been filled in. For example, `/orders{?status,page,size}` represents a path to an orders collection along with optional query parameters for filtering and pagination. Clients can expand the template with appropriate values to produce a complete URI.

Spring HATEOAS can publish a URI template as a hypermedia link. When serialized to HAL JSON, a templated link is represented with `templated: true`. This enables clients to discover the parameters supported by the API instead of guessing query parameters or constructing URLs by internal convention.

## URI Structure and Query Parameters

A URI typically has the following components: scheme, authority, path, query, and fragment. Example:

```text
https://api.example.com/orders/42?expand=customer#summary
```

- `https` is the scheme.
- `api.example.com` is the authority/host.
- `/orders/42` is the path, typically identifying order resource `42`.
- `expand=customer` is the query, supplying an additional parameter for the request.
- `summary` is the fragment, processed on the client side and not sent in the HTTP request to the server.

A **path parameter** usually identifies a resource or part of a path hierarchy, such as `/orders/42`. A **query parameter** usually selects a subset, sorts, paginates, or adjusts how the server returns the representation, such as `/orders?status=PENDING&page=0&size=20`.

Query parameters do not automatically carry fixed meanings in REST. The semantics of `status`, `page`, `size`, `sort`, or `expand` are defined by the API contract. The server needs to document parameter names, data types, default values, limits, and how parameters combine.

## URI Templates and RFC 6570

URI Templates are specified in RFC 6570. A template combines a base URI with variable expressions. Expressions in curly braces `{...}` indicate where and how variables are expanded. Common forms:

| Syntax | Meaning | Example Result |
| --- | --- | --- |
| `/orders{/id}` | Expands variable as a path segment | `/orders/42` |
| `/orders{?status}` | Adds query parameter `status` | `/orders?status=PENDING` |
| `/orders{?status,page,size}` | Adds multiple query parameters | `/orders?status=PENDING&page=0&size=20` |
| `/orders{&sort}` | Appends query parameter to existing query | `/orders?page=0&sort=createdAt` |
| `/orders{?tag*}` | Expands a list into repeated parameters | `/orders?tag=java&tag=spring` |

The `?` operator starts the query section; the `&` operator appends parameters to an existing query; `{/...}` expands variables in the path. The `*` (explode modifier) allows a list to be expanded into multiple name/value pairs, useful when the API accepts repeated query parameters.

A template is not a complete URI. The client must populate variables according to the template syntax before sending a request. If an optional variable has no value, its corresponding expression can be omitted during expansion. Clients should not replace curly braces with arbitrary strings or concatenate query strings by hand.

## Templates for Optional Query Parameters

Suppose an API has an order search endpoint with these parameters:

| Parameter | Type/Values | Meaning |
| --- | --- | --- |
| `status` | String or absent | Filter by order status |
| `page` | Integer, default `0` | Zero-based page index |
| `size` | Positive integer, bounded | Maximum items per page |
| `sort` | One or more sort rules | Field and sort direction, e.g. `createdAt,desc` |

The template link might be:

```text
/orders{?status,page,size,sort}
```

Clients can expand only `status`, or also pass `page`, `size`, and `sort`. If `status` is absent, that parameter is omitted. The server still applies default values for `page` and `size` according to the endpoint contract.

Examples of URIs generated from the same template:

```text
/orders
/orders?status=PENDING
/orders?status=PENDING&page=0&size=20
/orders?page=2&size=50&sort=createdAt,desc
```

The template tells clients which variables can be provided. It does not mean every variable is required or every combination of values is valid; the server still validates and enforces business rules on each request.

## Creating Templated Links with Spring HATEOAS

Spring HATEOAS allows creating a `Link` with a URI template. `search` is a standard relation in the IANA Link Relation Registry that clients can use to recognize search links:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.LinkRelation;

class OrderLinks {

    static final LinkRelation SEARCH = IanaLinkRelations.SEARCH;

    Link searchTemplate() {
        return Link.of("/orders{?status,page,size,sort}", SEARCH);
    }
}
```

When `Link` contains template expressions, Spring HATEOAS recognizes it as a templated link. If the response is serialized as HAL JSON, the link will include `templated: true` so clients know to expand the URI before using it.

You can attach a template link to a collection model:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import java.util.List;

CollectionModel<EntityModel<OrderRepresentation>> toCollectionModel(
        List<EntityModel<OrderRepresentation>> orders) {

    Link self = linkTo(methodOn(OrderController.class)
        .list(null, 0, 20, null)).withSelfRel();

    Link search = Link.of("/orders{?status,page,size,sort}", IanaLinkRelations.SEARCH);

    return CollectionModel.of(orders, self, search);
}
```

`OrderRepresentation` and `OrderController` are application-specific types. Here `self` is a concrete URI for a single collection access with the passed arguments. `search` is a template allowing clients to choose query parameters. The two links serve different purposes: one identifies the current view, and the other describes how to construct other search URIs.

If the application has a context path, reverse proxy, or API version prefix, build templates from a base URI matching the deployment configuration. Do not assume a relative path starting with `/` works in every environment if the API is deployed under a different base path.

## Declaring Query Parameters on the Controller

Parameters in the template should match the names and semantics accepted by the controller. Example:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderQueryService orderQueryService;

    OrderController(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderRepresentation>> list(
            @RequestParam(required = false) String status,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(required = false) String sort) {

        // Convert parameters into query criteria and return a collection model.
        return orderQueryService.search(status, page, size, sort);
    }
}
```

`@RequestParam` binds query parameters to method parameters. Default names are inferred from Java parameter names if compiled with parameter-name metadata; you can specify `name` explicitly so the contract does not depend on compiler settings. The example assumes `orderQueryService.search(...)` performs the query, validates input, and builds the representation.

`WebMvcLinkBuilder` combined with `linkTo(methodOn(...))` can build a URI from a mapping and concrete argument values. For instance, `methodOn(OrderController.class).list("PENDING", 0, 20, "createdAt,desc")` produces a link for one specific search call. When you want to publish unselected query variables for clients to fill in, use an explicit URI template like `Link.of("/orders{?status,page,size,sort}", SEARCH)`.

## Expanding Templates with UriTemplate

Spring HATEOAS provides `UriTemplate` for working with URI templates in Java. You can expand a template with a map of variable names and values:

```java
import java.net.URI;
import java.util.Map;

import org.springframework.hateoas.UriTemplate;

UriTemplate template = UriTemplate.of("/orders{?status,page,size}");

URI uri = template.expand(Map.of(
    "status", "PENDING",
    "page", 1,
    "size", 20
));

// The URI expands to /orders?status=PENDING&page=1&size=20
```

The map uses variable names matching the template. For string values containing spaces, `&`, `?`, non-ASCII characters, or other reserved characters, expansion must percent-encode them per URI Template rules so those characters are treated as value data rather than URI structure.

Do not manually concatenate strings like `"?status=" + status + "&page=" + page` when values may contain special characters. Manual concatenation easily creates broken URIs or exposes bugs when values contain spaces, `&`, `#`, or Unicode characters. Use `UriTemplate` or Spring's URI builders to handle encoding and URI structure.

## Lists and Repeated Query Parameters

Some APIs allow multiple values for the same query parameter, such as filtering by multiple tags:

```text
/orders{?tag*}
```

If the client expands `tag` with a list of `java` and `spring`, the result can be:

```text
/orders?tag=java&tag=spring
```

This representation differs from a single parameter containing a comma-separated string like `tag=java,spring`. The API must clearly define how lists are received, and the server must handle repeated values consistently. Clients should not be left to choose between the two forms if the contract does not document them.

In Spring MVC, repeated parameters can be bound as a collection:

```java
@GetMapping
CollectionModel<EntityModel<OrderRepresentation>> listByTags(
        @RequestParam(name = "tag", required = false) List<String> tags) {
    return orderQueryService.searchByTags(tags);
}
```

This example assumes the API defines `tag` as a repeated query parameter and the service processes the list. Define limits on the number of tags, how duplicates are handled, and behavior when the list is empty.

## HAL JSON Representation of Templated Links

When serializing a template link to HAL JSON, the `templated` attribute tells the client that `href` is not yet the final URI:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders?status=PENDING&page=0&size=20"
    },
    "search": {
      "href": "https://api.example.com/orders{?status,page,size,sort}",
      "templated": true
    }
  }
}
```

`self` points to the current search results; `search` provides a way to construct other search URIs. Clients must read `templated: true`, expand variables per RFC 6570, and only then send the request. Ignoring the templated flag and sending `href` verbatim sends curly braces to the server instead of a valid search URI.

## Testing URI Templates and Query Parameters

You should test both the template at the Java level and the serialized HTTP response. Example testing the link model:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.hateoas.Link;

Link search = model.getLink(OrderLinks.SEARCH).orElseThrow();

assertThat(search.isTemplated()).isTrue();
assertThat(search.getHref()).contains("{?status,page,size,sort}");
```

With MockMvc, verify that HAL JSON exposes the expected `href` and `templated` flag:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
        .value(containsString("{?status,page,size,sort}")));
```

In template expansion tests, verify omitting optional variables, supplying all variables, values with spaces or Unicode characters, repeated lists, and invalid values. Also confirm the server enforces defaults, `size` limits, allowed sort fields, and access permissions according to the contract.

## Design Principles

- **Only publish meaningful variables:** every variable in the template must be supported and documented by the endpoint.
- **Match variable names to query parameters:** avoid declaring `state` in the template while the controller accepts `status`.
- **Distinguish concrete URIs from URI templates:** `self` links typically identify the current request; `search` links typically describe query options.
- **Use the right operators:** `?` starts a query, `&` appends to a query, and `{/var}` expands a path segment.
- **Let the library encode URIs:** do not manually assemble or double-encode input values.
- **Validate values:** validate `page`, `size`, `sort`, and filters; cap query size and complexity.
- **Keep relations stable:** relations like `search` help clients recognize link purpose, while the template and `href` describe current usage.
- **Do not treat templates as security:** clients can alter query parameters directly; the server must always enforce authorization and input validation.

URI templates help Spring HATEOAS advertise search, filtering, and pagination capabilities under a discoverable contract. By choosing the right variables, using RFC 6570 syntax, building links with `Link`/`UriTemplate`, handling encoding, and testing HAL responses, clients can construct valid URIs with minimal coupling to the server's internal URL structure.
