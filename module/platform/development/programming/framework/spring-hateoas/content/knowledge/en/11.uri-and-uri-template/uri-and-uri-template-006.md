# Optional Parameters

## Objectives

After this lesson, you will be able to describe optional query parameters in a URI template, distinguish an absent parameter from an empty or default value, publish a search link with optional variables using Spring HATEOAS, expand a template into a concrete URI, and test the behavior of those variables.

## 1. Why Are Optional Parameters Needed?

A search endpoint often lets the client combine multiple criteria. For example, an orders API can filter by status, customer, and date range while also supporting pagination:

```text
/orders?status=PENDING&customer=acme&page=0&size=20
```

Not every request needs every criterion. A user might filter only by status, or apply no filter at all and just view the default list. If the API required all parameters, clients would have to send dummy values just to satisfy syntax.

URI templates allow describing query variables that clients can supply as needed. Variables that are not provided are omitted from the expanded URI. Thus, a single search link can describe many ways to call the endpoint without publishing a separate URL for each filter combination.

## 2. Optional Query Variable Syntax

In a URI template, the `{?...}` operator introduces the query part and lists variables that may appear:

```text
/orders{?status,customer,from,to,page,size}
```

Where:

- `status` is the status filter.
- `customer` is the customer ID or name.
- `from` and `to` are date bounds.
- `page` and `size` control pagination.

When expanding the template, only variables with supplied values appear in the query string.

| Supplied Variables | Expanded URI |
|---|---|
| `status=PENDING`, `page=0`, `size=20` | `/orders?status=PENDING&page=0&size=20` |
| `customer=acme`, `page=0`, `size=20` | `/orders?customer=acme&page=0&size=20` |
| Only `page=0`, `size=20` | `/orders?page=0&size=20` |
| No variables supplied | `/orders` |

The order of variables in the template determines the order in which they are expanded in the query string. Clients do not need to send unused parameters; the server receives requests containing only the criteria actually provided.

## 3. Distinguishing Absent, Empty, and Default

These three situations have different meanings in an API contract:

| Situation | Request Example | Common Meaning |
|---|---|---|
| Absent parameter | `/orders` | Client did not specify that criterion |
| Empty parameter value | `/orders?status=` | Parameter is present with an empty string value |
| Default parameter value | `/orders?page=0&size=20` | Client or server uses an agreed-upon default value |

Under URI template rules, a variable that is not provided is skipped during expansion. If a variable is provided as an empty string, it can still produce an empty-valued parameter, such as `status=`. Therefore, do not populate the map with empty strings for every variable if the intent is to omit filters.

Default values are business rules or API rules. A URI template does not decide on its own that `page` defaults to 0 or `size` defaults to 20. Server and client must agree on those defaults. You can let the server apply defaults when parameters are absent, or have the client explicitly put default values into the URI.

An easy-to-control rule is:

- Omit the variable from the map if the client did not select that criterion.
- Put an empty string in the map only when the API defines an empty string as a meaningful value.
- Put default values in the map when you want the URI to make the client's choice explicit.
- Validate input on the server even when the URI was built from a server-published template.

## 4. Publishing a Search Link with Spring HATEOAS

Spring HATEOAS can publish a URI template as a link. Example:

```java
Link search = Link.of("/orders{?status,customer,from,to,page,size}")
        .withRel("search");
```

You can add this link to a collection representation:

```java
@GetMapping
public CollectionModel<EntityModel<Order>> getOrders() {
    CollectionModel<EntityModel<Order>> model =
            orderAssembler.toCollectionModel(orderService.findAll());

    model.add(Link.of("/orders{?status,customer,from,to,page,size}")
            .withRel("search"));

    model.add(linkTo(methodOn(OrderController.class)
            .getOrders()).withSelfRel());

    return model;
}
```

When serialized to HAL, the template link is marked with `templated: true`:

```json
{
  "_links": {
    "self": {
      "href": "/orders"
    },
    "search": {
      "href": "/orders{?status,customer,from,to,page,size}",
      "templated": true
    }
  }
}
```

Clients can read the `search` relation, recognize that it is a template, and supply the variables selected by the user. The template link describes the criteria that can be passed; it does not mean all parameters are required.

In applications where the context path or base path varies by environment, ensure the template is constructed from a base URI matching the deployment. The example using `/orders` above assumes the endpoint is exposed at the host root.

## 5. Declaring Optional Parameters in the Controller

A template link must match the server's actual mapping. Spring MVC lets you declare optional query parameters with `@RequestParam(required = false)`.

```java
@GetMapping
public PagedModel<EntityModel<Order>> searchOrders(
        @RequestParam(required = false) String status,
        @RequestParam(required = false) String customer,
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> result = orderService.search(
            status,
            customer,
            PageRequest.of(page, size)
    );

    return pagedAssembler.toModel(result, orderAssembler);
}
```

In this example:

- `status` and `customer` may be absent. When no value is sent, Spring MVC assigns `null` to the `String` parameter.
- `page` and `size` have default values when the client omits them.
- The service receives the search criteria and page info to produce the result.
- `PagedResourcesAssembler` converts `Page<Order>` into a `PagedModel` with metadata and navigation links.

Related imports:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
```

If you use `defaultValue` on a parameter, Spring MVC applies the default value when the parameter is missing or has an empty value. If you need to clearly distinguish an empty string from an absent parameter, do not set `defaultValue` on that parameter; handle that rule in the application layer.

Data types also matter. With `int page`, a request like `page=abc` cannot be converted to a number and normally causes a binding error. Validate bounds such as non-negative `page` and a `size` not exceeding an allowed maximum to avoid overly large queries.

## 6. Expanding a Template into a Concrete URI

On the client side or in a component that needs to build a concrete URI, you can expand a template using Spring HATEOAS's `UriTemplate`.

```java
import java.net.URI;
import java.util.HashMap;
import java.util.Map;

import org.springframework.hateoas.UriTemplate;

Map<String, Object> variables = new HashMap<>();
variables.put("page", 0);
variables.put("size", 20);
variables.put("status", "PENDING");

URI target = UriTemplate
        .of("/orders{?status,customer,from,to,page,size}")
        .expand(variables);
```

The resulting URI looks like:

```text
/orders?status=PENDING&page=0&size=20
```

The `customer`, `from`, and `to` variables were not added to the map, so they are omitted from the URI. If there is no status criterion, simply omit `status`:

```java
Map<String, Object> variables = new HashMap<>();
variables.put("page", 0);
variables.put("size", 20);

URI target = UriTemplate
        .of("/orders{?status,customer,from,to,page,size}")
        .expand(variables);
```

Result:

```text
/orders?page=0&size=20
```

Do not add keys with `null` values to indicate unused variables. Omit the key from the map instead. If an empty string is a valid value under the contract, explicitly add the key with an empty string and test the resulting URI.

## 7. Encoding Optional Values

Query values may contain spaces, non-ASCII characters, `&`, `?`, or special characters. When expanding a URI template, data must be encoded according to URI rules so it is not misinterpreted as structural delimiters.

For example, if `customer` is `Café & Bakery`, the `&` character must be encoded so it does not create an unintended extra query parameter. Use the URI template expansion API instead of manual string concatenation:

```java
Map<String, Object> variables = new HashMap<>();
variables.put("customer", "Café & Bakery");
variables.put("page", 0);
variables.put("size", 20);

URI target = UriTemplate
        .of("/orders{?status,customer,page,size}")
        .expand(variables);
```

Clients should use the expanded URI through their proper URI library. Avoid manually encoding the entire template before expansion, as that can alter curly braces or cause double encoding. At the same time, the server must still validate and normalize data upon receiving the request.

## 8. Organizing Multiple Groups of Optional Parameters

A template can publish multiple groups of variables, but it should stay easy to read. For example:

```text
/orders{?status,customer,from,to,page,size,sort}
```

You can group them by purpose:

| Group | Variables | Role |
|---|---|---|
| Business filters | `status`, `customer` | Select orders by attributes |
| Time range | `from`, `to` | Bound creation timestamps |
| Pagination | `page`, `size` | Select a slice of results |
| Sorting | `sort` | Choose result ordering |

Do not include a variable in the template if the endpoint does not support it. Each published variable needs rules covering its data type, format, valid values, and behavior when absent. For dates, state the format explicitly, such as ISO-8601 `yyyy-MM-dd`; for sorting, specify the accepted field names and sort directions.

As the API evolves, you can add new optional variables while keeping older clients working if the server continues accepting requests without the new variables. However, renaming or changing the meaning of an already published variable can break clients. Treat template variable names and semantics as part of the API contract.

## 9. Testing Templates and Optional Parameters

Response tests should verify that the search link has the exact template and is marked as templated:

```java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.search.templated").value(true))
    .andExpect(jsonPath("$._links.search.href")
            .value(containsString("{?status,customer,from,to,page,size}")));
```

Test the endpoint with multiple parameter combinations:

```java
mockMvc.perform(get("/orders")
        .param("status", "PENDING")
        .param("page", "0")
        .param("size", "20"))
    .andExpect(status().isOk());
```

And the case with no filters:

```java
mockMvc.perform(get("/orders"))
    .andExpect(status().isOk());
```

Additional cases to include:

1. Omitting optional parameters does not cause the request to fail.
2. Parameters with empty values are handled according to published rules.
3. Absent pagination parameters receive the expected default values.
4. Invalid values are rejected or normalized per API policy.
5. Values with special characters are properly encoded and decoded.
6. The template link and controller mapping use the same variable names and semantics.

You can test `UriTemplate` expansion separately to confirm that absent variables do not appear in the query string. These tests help prevent common bugs such as trailing `&` characters, unintended empty query parameters, or templates advertising a variable the controller does not accept.

## 10. Design Principles

- **Only publish variables the endpoint actually supports:** the template and controller must share the same vocabulary.
- **Omit unused variables:** do not add keys to the map when the client does not choose a filter.
- **Distinguish absent from empty:** clearly define what each case means.
- **Publish default values:** state which defaults the server applies when the client omits parameters.
- **Encode in the right place:** use URI template expansion or a builder; avoid building query strings by hand.
- **Keep semantics stable:** variable names, data types, and default rules belong to the client contract.

## Conclusion

URI templates with the `{?...}` operator let you advertise optional query parameters in a single search link. Spring HATEOAS can emit a template link with the `search` relation, while `UriTemplate.expand(...)` constructs a concrete URI from client-supplied variables. Omitting unused keys, distinguishing empty strings from absent parameters, aligning defaults with the controller, and testing encoding keep a search API flexible while preserving a clear hypermedia contract.
