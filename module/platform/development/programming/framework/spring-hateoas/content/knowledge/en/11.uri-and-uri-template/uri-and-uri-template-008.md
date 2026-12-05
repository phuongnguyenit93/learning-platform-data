# Templates and Path Variables

A URI template is a URI pattern containing variables so that part of the address can be determined when needed. In REST APIs, templates are often used to advertise a path with search, filter, or pagination parameters. A path variable is a variable embedded in an endpoint's path, typically representing a resource identifier.

Spring HATEOAS supports representing links with URI templates. When a client receives a link like `/orders{?status,page,size}`, the client can fill in the appropriate values to construct a query URI. For concrete resources, the server typically builds already-populated links using `linkTo(methodOn(...))`, so the client does not have to concatenate IDs into paths itself.

## Objectives

After this lesson, you will be able to:

- Distinguish a full URI, a URI template, and a path variable.
- Identify path variables in Spring MVC mappings using `@PathVariable`.
- Describe query variables using URI template syntax.
- Create a `Link` containing a template and recognize the `templated` attribute in HAL.
- Use `UriTemplate` to expand variables into a concrete URI.
- Choose between expanded links and templated links when designing an API.

## URIs and URI Templates

A concrete URI identifies a destination. Example:

```text
https://api.example.test/orders/42
```

A URI template describes a group of URIs with the same structure:

```text
https://api.example.test/orders/{id}
```

`{id}` is a variable. Replacing `id` with `42` expands the template to the concrete URI `/orders/42`. A template can contain multiple variables:

```text
https://api.example.test/orders/{id}{?projection}
https://api.example.test/orders{?status,page,size,sort}
```

The first template has a path variable `id` and an optional query variable `projection`. The second template describes a list endpoint with query parameters that can be supplied when searching.

URI templates allow the server to advertise the parameter structure required for the client to complete a URI. The client does not have to infer parameter names or string-concatenation rules from endpoint documentation.

The order examples in this lesson use the following minimal DTO and service contract:

```java
import java.util.List;

public record OrderView(long id, String status) {
}

interface OrderService {
    OrderView findById(long id);
    OrderView findForCustomer(long customerId, long orderId);
    List<OrderView> search(String status, int page, int size);
    OrderView findById(long id, String projection, String locale);
}
```

## Path Variables in Spring MVC

A path variable is a variable segment within the mapping path. In Spring MVC, use `{name}` in the mapping and `@PathVariable` on the method parameter:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    OrderView one(@PathVariable("id") long id) {
        return orders.findById(id);
    }
}
```

The request `GET /orders/42` assigns the value `42` to the `id` parameter. The mapping identifies a single resource based on that identifier.

A mapping can have multiple path variables:

```java
@GetMapping("/customers/{customerId}/orders/{orderId}")
OrderView oneForCustomer(
        @PathVariable long customerId,
        @PathVariable long orderId) {
    return orders.findForCustomer(customerId, orderId);
}
```

In this case, the URI `/customers/7/orders/42` provides two independent values: `customerId=7` and `orderId=42`. Path variables are typically used for resource identifiers in the path hierarchy.

The variable name in the mapping and parameter can be bound explicitly with `@PathVariable("orderId")`. When omitting the name in the annotation, Spring must be able to resolve the parameter name from compiler metadata. Declaring the name explicitly is useful when the Java parameter name differs from the URI variable name or to improve readability.

## How Do Path Variables Differ from Query Parameters?

A path variable is part of the path, usually identifying a resource. A query parameter appears after `?`, usually for filtering, pagination, sorting, or selecting a projection.

| Characteristic | Path variable | Query parameter |
|---|---|---|
| Position | Within the path | After `?` |
| Example | `/orders/42` | `/orders?status=NEW&page=0` |
| Spring MVC | `@PathVariable` | `@RequestParam` |
| Common role | Identifying a resource or sub-resource | Filtering, searching, pagination, representation options |
| Requirement | Typically required to match the mapping | Can be optional or required depending on the endpoint |

Example order search endpoint:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import java.util.List;

@GetMapping
List<OrderView> search(
        @RequestParam(required = false) String status,
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size) {
    return orders.search(status, page, size);
}
```

Clients can call `/orders?status=NEW&page=0&size=20`. In a real API, validate `size` limits, `page` bounds, and allowed sort fields. A URI template can advertise the parameters that clients are allowed to supply.

## URI Template Syntax

Spring HATEOAS uses URI templates following RFC 6570 conventions. Expressions inside curly braces specify how variables are expanded into the URI. Some common forms:

| Syntax | Meaning | Template Example |
|---|---|---|
| `{id}` | Expands variable as a simple string | `/orders/{id}` |
| `{/id}` | Expands variable as a path segment with leading `/` | `/orders{/id}` |
| `{?page,size}` | Appends query string for variables with values | `/orders{?page,size}` |
| `{&sort}` | Appends additional query parameter to an existing query string | `/orders{?page}{&sort}` |

For example, `/orders{?status,page,size}` can expand to:

```text
/orders?status=NEW&page=0&size=20
```

If `status` is not supplied, that optional variable is omitted from the query during expansion. By contrast, a path variable like `{id}` needs a valid value to produce a URI pointing to a specific resource.

Values are expanded according to URI template rules and appropriate URI encoding. Do not concatenate strings manually with client-supplied input, because characters like spaces, `&`, `?`, or `/` can alter the URI structure if not properly encoded.

## Creating Templated Links with Spring HATEOAS

A `Link` can contain a URI template. When the template has unexpanded variables, Spring HATEOAS recognizes the link as templated. Example:

```java
import org.springframework.hateoas.Link;

Link search = Link.of(
    "/orders{?status,page,size,sort}",
    "search"
);

Link orderTemplate = Link.of(
    "/orders/{id}",
    "order"
);
```

`search` describes a list endpoint with optional query parameters. `orderTemplate` describes the detail path structure with variable `id`. Template links can be used when the client is allowed to choose variable values. In many APIs, a template link to a detail resource is only useful when the client genuinely needs to choose an ID; when the server is returning a representation of a specific order, provide an already-expanded `self` link for that ID.

HAL represents a template link using the `templated: true` attribute:

```json
{
  "_links": {
    "search": {
      "href": "/orders{?status,page,size,sort}",
      "templated": true
    }
  }
}
```

The client reads `href`, recognizes `templated`, and expands variables according to template syntax before sending the request. For links without `templated: true`, the client can use `href` directly as the target URI.

## Using `UriTemplate` to Expand Variables

Spring HATEOAS provides `UriTemplate` to work with templates instead of manual string manipulation. Example:

```java
import java.net.URI;
import java.util.Map;

import org.springframework.hateoas.UriTemplate;

UriTemplate template = UriTemplate.of(
    "/orders/{id}{?projection}"
);

URI detailUri = template.expand(Map.of(
    "id", 42,
    "projection", "summary"
));

// detailUri corresponds to /orders/42?projection=summary
```

With a search template, you can supply only the variables you need:

```java
UriTemplate searchTemplate = UriTemplate.of(
    "/orders{?status,page,size}"
);

URI searchUri = searchTemplate.expand(Map.of(
    "status", "NEW",
    "page", 0,
    "size", 20
));
```

The result is the URI `/orders?status=NEW&page=0&size=20`. Template expansion preserves value-encoding logic according to URI rules. If a required variable is missing or the template is invalid, handle the error before sending the request.

You can pass a `UriTemplate` directly into `Link` to keep the template in the representation:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.UriTemplate;

UriTemplate searchTemplate = UriTemplate.of("/orders{?status,page,size}");

Link searchLink = Link.of(
    searchTemplate,
    LinkRelation.of("search")
);
```

Here, `searchLink` retains the template to serialize for client discovery. If the application needs to construct a concrete URI on the server side, call `expand(...)` on the template and use the resulting URI.

## Creating Concrete URIs from Controllers with `linkTo` and `methodOn`

In Spring HATEOAS, `WebMvcLinkBuilder` creates links based on Spring MVC mappings. When passing path variable values into a `methodOn` call, the generated link contains the concrete URI of the resource:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable long id) {
        OrderView order = orders.findById(id);

        return EntityModel.of(
            order,
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
        );
    }
}
```

If `id=42`, the `self` link points to `/orders/42`. `methodOn` creates a proxy invocation so Spring HATEOAS can inspect the mapping and parameters; `linkTo` constructs a URI from that metadata. When the controller mapping changes, links are generated using the new mapping without code manually concatenating `"/orders/" + id`.

This is the preferred approach for links to the current resource because the server already knows the ID. URI templates are better suited for links where the client needs to supply values, such as searching, filtering, or selecting pages.

## Combining Path Variables and Query Templates

A template can contain both path variables and query variables at the same time. For example, an API allows reading an order by ID and selecting a projection:

```text
/orders/{id}{?projection,locale}
```

The client provides `id=42`, `projection=summary`, `locale=vi` to produce the URI:

```text
/orders/42?projection=summary&locale=vi
```

In Spring MVC, the endpoint can be declared as:

```java
@GetMapping("/{id}")
OrderView one(
        @PathVariable long id,
        @RequestParam(required = false) String projection,
        @RequestParam(required = false) String locale) {
    return orders.findById(id, projection, locale);
}
```

The path variable identifies the order. Query parameters alter how data is selected or represented. When publishing a template, variable names must match the endpoint contract so clients do not send meaningless parameters.

## Testing URI Templates and Links

You can test templates directly by expanding values and verifying the generated URI:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.UriTemplate;

class OrderUriTemplateTest {

    @Test
    void expandsPathAndQueryVariables() {
        UriTemplate template = UriTemplate.of(
            "/orders/{id}{?projection}"
        );

        var uri = template.expand(Map.of(
            "id", 42,
            "projection", "summary"
        ));

        assertThat(uri.toString())
            .isEqualTo("/orders/42?projection=summary");
    }

    @Test
    void marksSearchLinkAsTemplated() {
        Link link = Link.of("/orders{?status,page,size}", "search");

        assertThat(link.isTemplated()).isTrue();
    }
}
```

In controller tests, verify both the concrete URI of `self` and `templated: true` on the search link. If the API advertises a template to clients, an integration test can extract `href` from the response, expand the variables with test data, and invoke the resulting URI.

## Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Confusing path variables with query parameters | Sending requests with the wrong URI structure | Use `@PathVariable` for path variables and `@RequestParam` for queries |
| Manually concatenating IDs into URIs | Prone to encoding bugs and coupled to mappings | Use `linkTo(methodOn(...))` to create concrete links |
| Returning a template without marking `templated` | Client does not know variables need expansion | Use a `Link` containing a URI template so Spring HATEOAS serializes the attribute properly |
| Publishing variable names that do not match the endpoint | Client expands template but request misses mapping | Keep variable names consistent with the API contract |
| Not encoding query/path values | Special characters can corrupt the URI | Use template expansion instead of string concatenation |
| Using a template for a resource with a known ID | Client performs an unnecessary extra step | Return a concrete URI for `self` and the current resource |
| Assuming templates describe HTTP method and body | Client still does not know how to submit operations | Combine with affordances or a media type that describes actions when needed |

## Key Takeaways

A URI template is a URI pattern with variables; a path variable is a variable inside the path that typically identifies a resource. In Spring MVC, `@PathVariable` binds path variables to method parameters, while `@RequestParam` handles query parameters. Spring HATEOAS can publish templated links via `Link`, serialize them to HAL with `templated: true`, and use `UriTemplate` to expand variables into concrete URIs. Use `linkTo(methodOn(...))` when the server already knows the target resource; use templates when the client needs to provide filter, search, or pagination values.
