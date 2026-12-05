# Link href

## Objectives

After this lesson, you will be able to explain the meaning of the `href` attribute in a hypermedia link, distinguish between absolute URIs and relative URIs, read URI templates with query variables, create links from Spring MVC mappings using Spring HATEOAS, and test link targets in responses.

## 1. What does href tell the client?

A hypermedia link typically has two key components:

- **Relation** indicates what the link means in context, such as `self`, `orders`, `next`, or `cancel`.
- **href** provides the URI reference that the client can use to access the link target.

HAL example:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/orders"
    }
  }
}
```

Here, `self` and `orders` are relations; the strings in `href` are the link targets. The client should not infer URLs from relation names. It reads the exact `href` provided by the server and sends a request to that target.

`href` is a URI reference. It can be an absolute URI like `https://api.example.com/orders/42`, or a relative URI like `/orders/42`. What matters is that the client can resolve the URI reference according to the response context to determine the target.

## 2. Absolute URI and relative URI

An **absolute URI** contains a scheme and authority, for example:

```text
https://api.example.com/orders/42
```

It explicitly specifies the protocol and host. This form is useful when the API needs to publish a full address or link to another service.

A **relative URI** relies on the base URI of the document or known context:

```text
/orders/42
../orders/42
orders/42
```

Relative forms can help an API work across multiple environments or under different base paths. Clients must resolve them according to URI rules before sending requests.

In a HAL response, both forms can appear:

```json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "documentation": {
      "href": "https://docs.example.com/orders"
    }
  }
}
```

The `self` link uses a relative path against the current host; the `documentation` link points to a different host. The application should choose a representation consistent with the deployment environment and client capabilities.

## 3. Creating href from controller mappings

You should not concatenate URL strings manually when the link target is already mapped by Spring MVC. Spring HATEOAS provides `WebMvcLinkBuilder` with `linkTo(...)` and `methodOn(...)` to generate links based on controller mappings.

Controller example:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public EntityModel<Order> getOrder(@PathVariable UUID id) {
        Order order = orderService.getRequired(id);

        Link self = linkTo(methodOn(OrderController.class)
                .getOrder(id))
                .withSelfRel();

        return EntityModel.of(order, self);
    }
}
```

Related imports:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

`methodOn(OrderController.class).getOrder(id)` references the controller method so Spring HATEOAS can read the mapping and parameter values. `linkTo(...)` creates a link builder from that information; `withSelfRel()` attaches the `self` relation.

The resulting link follows the controller mapping. If the path changes from `/orders/{id}` to another path, referencing the method allows the link builder to use the new mapping when the application is updated.

## 4. Creating explicit href when needed

Sometimes the link target does not correspond to a controller method in the current application, such as external documentation or a configured URI. In that case, you can create a `Link` directly:

```java
Link documentation = Link.of(
        "https://docs.example.com/orders"
).withRel("documentation");

Link self = Link.of("/orders/42")
        .withRel(IanaLinkRelations.SELF);
```

Imports:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
```

Use direct links when the URI is genuinely an intentional configuration or contract element. For internal endpoints managed by controllers, the link builder is usually safer because it tracks the actual mapping and request context.

Avoid hardcoding environment-specific URLs like `http://localhost:8080` in shared assemblers. Such URLs will be wrong when running in staging, production, HTTPS, or behind a reverse proxy. If external links are needed, obtain the base URI from appropriate environment configuration.

## 5. href with path variables and query parameters

A URI can contain path variables and query parameters. For example:

```text
/orders/42
/orders?status=PENDING
/orders?page=1&size=20
/orders/42/items?sort=price,desc
```

When a controller has declared a mapping, the link builder can generate `href` from the method and arguments:

```java
@GetMapping("/{id}/items")
public CollectionModel<EntityModel<OrderItem>> getItems(
        @PathVariable UUID id,
        @RequestParam(required = false) String sort) {
    // Return the list of items.
}
```

A method reference can provide path variable and query parameter values to the link builder:

```java
Link items = linkTo(methodOn(OrderController.class)
        .getItems(orderId, "price,desc"))
        .withRel("items");
```

If you want to publish a search link with variables for the client to fill in, you can use a URI template:

```java
Link search = Link.of("/orders{?status,page,size}")
        .withRel("search");
```

The URI template `/orders{?status,page,size}` describes the query variables that can be substituted, such as `status`, `page`, and `size`. In HAL, a template link can be marked with the `templated` attribute:

```json
{
  "_links": {
    "search": {
      "href": "/orders{?status,page,size}",
      "templated": true
    }
  }
}
```

Clients that understand template syntax can supply values for the variables and expand it into a concrete URI, such as `/orders?status=PENDING&page=0&size=20`. A template describes how to construct a URI; it does not send requests on its own and does not replace server-side input validation.

## 6. URI encoding and avoiding string concatenation

Path or query values may contain spaces, Vietnamese diacritics, `&`, `?`, `#`, or other characters with special meaning in a URI. Direct string concatenation can produce an invalid `href` or alter the meaning of the URI.

For example, the search value `cà phê & trà` should not be appended directly to a query string:

```java
// Avoid concatenating URI strings with input data.
String href = "/products?keyword=" + keyword;
```

Use a URI building API or link builder to handle structure and encoding. When creating links from controller mappings with `methodOn`, Spring HATEOAS knows the positions of path variables and query parameters. When building URIs manually, use `UriComponentsBuilder` to add path segments and query parameters component by component:

```java
URI uri = UriComponentsBuilder
        .fromPath("/products")
        .queryParam("keyword", "{keyword}")
        .encode()
        .buildAndExpand(keyword)
        .toUri();
```

Imports:

```java
import java.net.URI;

import org.springframework.web.util.UriComponentsBuilder;
```

Encoding must be performed exactly once according to the position of the data. Avoid manually replacing spaces with `%20` or encoding the entire URL before passing it to the builder; doing so can cause double encoding or encode structural delimiters.

You also need to distinguish path segments from query parameters. `/` in a path separates segments; `&` in a query separates parameters. Data values containing these characters must be encoded so they are not misinterpreted as structural components.

## 7. href when the application runs behind a reverse proxy

In production environments, a Spring application may run behind a load balancer or reverse proxy. Clients access it via a public host and HTTPS, while the connection from the proxy to the application may use an internal host or HTTP.

If the application generates an absolute `href` based on the request without handling proxy information, the link may contain an internal host or scheme. For example, the client accesses `https://api.example.com` while the response generates the link `http://service-internal:8080/orders/42`.

You must configure both the application and the proxy to handle forwarded headers appropriately for the deployment platform. Spring supports handling headers such as `Forwarded` or `X-Forwarded-Host` and `X-Forwarded-Proto`. Only trust these headers when they are set by a trusted proxy and the proxy strips values sent directly by external clients.

You should test `href` in an environment with a proxy configuration similar to production. If the application uses only relative URIs, ensure the base URI and how clients resolve links also match the public path, especially when the application is deployed under a context path.

## 8. href and other Link attributes

`href` only identifies the target URI. A Spring HATEOAS `Link` can carry additional metadata as needed:

| Attribute | Meaning |
|---|---|
| `rel` | Role of the link in the representation |
| `href` | URI reference of the target |
| `title` | Human-readable title for the link |
| `type` | Media type hint for the target |
| `hreflang` | Language of the target resource |
| `templated` | Indicates whether `href` contains URI template variables |
| `deprecation` | URI providing information about the link being deprecated |

HAL example:

```json
{
  "_links": {
    "documentation": {
      "href": "https://docs.example.com/orders",
      "title": "Order API documentation",
      "type": "text/html",
      "hreflang": "en"
    }
  }
}
```

Additional attributes do not change the meaning of `href`. Clients still use `href` to access the target; the other metadata aids understanding and link presentation.

## 9. Testing href in responses

Tests should verify that the link exists, has the right relation, points to the right target, and does not unintentionally depend on an internal host. Example with MockMvc:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.endsWith(
                    "/orders/" + orderId)));
```

If tests run across different context paths or hosts, verify the part of the URI that must remain stable under the contract rather than hardcoding the entire absolute URL. For links with query parameters, check both parameter names and values after encoding.

For URI templates, test the `templated` attribute and the variables published by the API:

```java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
            .value(org.hamcrest.Matchers.containsString("{?status,page,size}")));
```

In addition, verify that important links point to real endpoints and that requests following those links are handled properly. Testing that an `href` string matches expectations is not enough to prove the target works or the user has access permissions.

## 10. href design principles

- **Use link builders for internal mappings:** reference controller methods instead of manually concatenating URLs.
- **Use relative or absolute URIs intentionally:** ensure clients can resolve links in the deployment environment.
- **Place query parameters appropriately:** use URI templates when clients need to supply variables and builders when constructing concrete URIs.
- **Encode data properly:** prevent input characters from breaking path or query structure.
- **Handle forwarded headers in a controlled manner:** avoid generating absolute `href` values with internal hosts or schemes behind a reverse proxy.
- **Test link targets:** verify relations, `href`, template variables, and actual reachability.

## Conclusion

In Spring HATEOAS, `href` is the URI reference pointing to the target a client can follow, while the relation explains the meaning of the link. Use `linkTo(methodOn(...))` to create `href` from controller mappings, `Link.of(...)` for explicit URIs, and URI templates when clients need to supply variables. Encoding, base URIs, and forwarded headers directly affect link correctness; therefore, test `href` in the proper deployment context and treat them as part of the hypermedia contract.
