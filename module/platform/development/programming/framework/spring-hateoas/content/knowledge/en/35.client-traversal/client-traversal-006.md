# Following Templated Links with Spring HATEOAS

In a hypermedia API, a link can point directly to a complete URI or describe a **URI template** containing variables. The client reads the template from the representation, supplies values for the variables, and expands it into a URI that can be requested. This is especially useful for search endpoints, filters, pagination, and resources with path parameters.

Spring HATEOAS supports two levels of handling. The `Link` and `UriTemplate` classes allow clients to inspect variables and expand templates. `Traverson` supports navigating across link relations, automatically locating links in HAL representations and expanding templates while traversing the API.

This lesson uses an order API to illustrate how to discover a `search` link, pass search criteria, and follow links published by the server without constructing paths manually.

## 1. What Is a URI Template?

A URI template is a URI containing variable expressions according to RFC 6570 rules. Variables allow the client to supply parts of the URI at the time of use.

Examples:

~~~text
/orders/{orderId}
/orders{?status,page,size}
/orders/{orderId}{?projection}
~~~

Meaning:

- `/orders/{orderId}` has a path variable `orderId`.
- `/orders{?status,page,size}` has optional query parameters.
- `/orders/{orderId}{?projection}` combines path and query variables.

If the client supplies `orderId=42`, the first URI expands to:

~~~text
/orders/42
~~~

If the client supplies `status=PAID` and `page=0` for the second template, the resulting URI is:

~~~text
/orders?status=PAID&page=0
~~~

A template is not a separate endpoint. It is a specification for constructing a URI from input values.

## 2. Why Does the Server Publish Templates Instead of Clients Building URLs?

Suppose a client needs to find paid orders. If the API only publishes a collection link:

~~~json
{
  "_links": {
    "orders": {
      "href": "/api/orders"
    }
  }
}
~~~

the client still has to know the query parameter names, such as `status`, `page`, and `size`. When the server renames a parameter or moves a route, the client may keep sending requests under the old convention.

If the server publishes a templated link:

~~~json
{
  "_links": {
    "search": {
      "href": "/api/orders{?status,createdFrom,page,size,sort}",
      "templated": true
    }
  }
}
~~~

the client can discover the variable names from the link itself. The server controls the target URI and advertises the variables supported by the endpoint.

Key benefits:

- Clients do not have to guess the URI structure.
- The server can change routes without forcing clients to assemble new URLs.
- A single link can describe multiple requests based on different values.
- Search and pagination parameters become a discoverable part of the hypermedia contract.

A template only advertises the URI shape. It does not by itself fully describe data types, limits, business meaning, or access permissions for each variable. If the client needs form metadata such as input types, required flags, options, or HTTP methods, the API can additionally publish HAL-FORMS affordances or profile documentation.

## 3. Identifying Templated Links in HAL

In HAL, a templated link is indicated by the `templated: true` property.

Example:

~~~json
{
  "_links": {
    "search": {
      "href": "/api/orders{?status,customer,page,size,sort}",
      "templated": true
    }
  }
}
~~~

The client needs to check this property before deciding whether to expand the link. A plain link containing no variables can be used directly.

Two concepts to distinguish:

| Link | Meaning |
|---|---|
| Plain link | `href` is already a usable URI |
| Templated link | `href` contains variables that must be expanded |

Do not assume every `href` containing braces is a valid template. Rely on the link metadata provided by the media type and use a hypermedia library to parse it.

## 4. Common Template Expressions

RFC 6570 defines various expansion operators. When working with Spring APIs, the most common forms are path and query variables.

| Expression | Purpose | Example after expansion |
|---|---|---|
| `{id}` | Inserts variable into the URI | `/orders/42` |
| `{/id}` | Appends a path segment | `/orders/42` |
| `{?status,page}` | Builds a query string | `/orders?status=PAID&page=0` |
| `{&size}` | Appends query parameters | `/orders?status=PAID&size=20` |
| `{?tag*}` | Expands a collection into multiple parameters | `/orders?tag=urgent&tag=gift` |

Combined template example:

~~~text
/orders/{orderId}{?projection,locale}
~~~

With `orderId=42`, `projection=summary`, and `locale=vi`, the URI becomes:

~~~text
/orders/42?projection=summary&locale=vi
~~~

Stick to common expressions supported by both client and server. Do not invent placeholder syntax such as `:id` or `[status]` and expect Spring HATEOAS to interpret them as RFC 6570.

## 5. Link and UriTemplate in Spring HATEOAS

`Link` is a value object containing the href, relation, and link metadata. When the href is a URI template, Spring HATEOAS can:

- Check whether the link is a template using `isTemplated()`.
- Read variable names using `getVariableNames()`.
- Retrieve detailed `TemplateVariable` objects using `getVariables()`.
- Expand the link using `expand(...)`.

`UriTemplate` represents a standalone template and provides `expand(...)` to produce a URI.

Example:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.UriTemplate;

Link searchLink = Link.of(
    UriTemplate.of("/api/orders{?status,page,size}"),
    IanaLinkRelations.SEARCH
);
~~~

In this example, the link carries the `search` relation and its href is a URI template. The client can inspect metadata or expand it when executing a query.

## 6. Reading Variable Names Before Expanding

Do not hardcode variable names in the client when the client can discover them from the link.

~~~java
Link searchLink = Link.of(
    UriTemplate.of("/api/orders{?status,createdFrom,page,size,sort}"),
    IanaLinkRelations.SEARCH
);

if (searchLink.isTemplated()) {
    List<String> variables = searchLink.getVariableNames();

    System.out.println(variables);
}
~~~

The output may be:

~~~text
[status, createdFrom, page, size, sort]
~~~

The application can use this list to inspect endpoint capabilities or build a simple search UI.

`getVariableNames()` only reveals variable names. It does not definitively tell whether a variable is required, what data type is expected, or which values are accepted by the server. For such metadata, an additional contract is needed.

## 7. Expanding a Link with a Map

A common approach is passing a `Map<String, ?>` to `Link.expand`.

~~~java
import java.util.Map;

Map<String, Object> parameters = Map.of(
    "status", "PAID",
    "page", 0,
    "size", 20
);

Link expanded = searchLink.expand(parameters);
~~~

Given the template:

~~~text
/api/orders{?status,page,size}
~~~

the expanded link has an href equivalent to:

~~~text
/api/orders?status=PAID&page=0&size=20
~~~

You can convert the expanded link to a `URI`:

~~~java
URI requestUri = expanded.toUri();
~~~

Once all required variables are expanded, the link is no longer templated. The client can pass this URI to an HTTP client such as `RestClient`, `RestTemplate`, or `WebClient`.

Using a Map makes the code readable and independent of the declaration order of variables in the template. Passing arguments as varargs requires values to be supplied in the exact variable order discovered in the template.

For optional query variables, you can omit the key from the Map entirely if you do not want to send that parameter. `Map.of(...)` does not accept `null` values; therefore, only place filters that the client actually wants to apply into the map.

## 8. Expanding UriTemplate Directly

When you only need a URI and do not need to keep the relation or link metadata, you can expand `UriTemplate` directly.

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.hateoas.UriTemplate;

UriTemplate template = UriTemplate.of(
    "/api/orders/{orderId}{?projection}"
);

URI uri = template.expand(Map.of(
    "orderId", 42,
    "projection", "summary"
));
~~~

Result:

~~~text
/api/orders/42?projection=summary
~~~

Use `Link.expand` when you need to preserve the relation and hypermedia metadata. Use `UriTemplate.expand` when you only need to generate a URI from an existing template.

## 9. Optional Variables and Required Variables

A template can contain optional query variables or variables required to form a valid URI.

Example:

~~~text
/orders{?status,page,size}
~~~

This is a query template. The client can provide a subset of variables matching the contract.

Path example:

~~~text
/orders/{orderId}
~~~

`orderId` must have a value to produce a complete URI. If a required variable is missing, expansion can fail.

Spring HATEOAS's `Link.toUri()` expands a link without passing any arguments. Optional variables are omitted; if the template still has required variables, creating the URI throws `IllegalStateException`.

Therefore, do not call `toUri()` directly on a template that still has required variables. Expand the link with all necessary values first:

~~~java
URI uri = link.expand(Map.of("orderId", 42)).toUri();
~~~

Do not treat the presence of a variable in a query template as proof that the value is required. Rely on the endpoint contract or affordance metadata to understand input rules.

## 10. Values Are Encoded During Expansion

Variable values must be inserted into the URI following encoding rules. For example, a keyword containing spaces or special characters:

~~~java
Link search = Link.of(
    UriTemplate.of("/orders{?customer}"),
    IanaLinkRelations.SEARCH
);

Link expanded = search.expand(
    Map.of("customer", "Nguyen Van An & Sons")
);
~~~

The client should not concatenate strings:

~~~java
String uri = "/orders?customer=" + customer;
~~~

Because the value may contain `&`, `+`, spaces, Unicode characters, or characters with special meaning in URIs. Manual concatenation can corrupt the query string structure or alter the actual value received by the server.

Use `Link.expand`, `UriTemplate.expand`, or an appropriate URI builder. Also do not encode the entire href before expanding, as doing so can turn template delimiters into literal data.

## 11. Following Templated Links with Traverson

`Traverson` is Spring HATEOAS's client-side API for navigating across link relations. It takes a root URI and media types, locates links in representations, follows relations, and expands templates as needed.

Suppose the API publishes:

Root resource:

~~~json
{
  "_links": {
    "orders": {
      "href": "/api/orders"
    }
  }
}
~~~

Orders collection:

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

The client needs to fetch orders with status `PAID`:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

Traverson traverson = new Traverson(
    URI.create("https://api.example.com/api"),
    MediaTypes.HAL_JSON
);

Object totalElements = traverson
    .follow("orders")
    .follow("search")
    .withTemplateParameters(Map.of(
        "status", "PAID",
        "page", 0,
        "size", 20
    ))
    .toObject("$.page.totalElements");
~~~

What happens:

1. Traverson sends a GET request to the API root.
2. It finds the `orders` relation and follows that link's href.
3. It reads the orders collection representation.
4. It finds the `search` relation.
5. Because the search link is templated, Traverson expands it with the supplied parameters.
6. It sends a request to the expanded URI and reads `page.totalElements` from the final response.

Each relation in `follow(...)` corresponds to a navigation hop and requires a request to discover the next representation. The client does not have to parse HAL JSON or concatenate hrefs manually.

## 12. Passing Parameters for the Entire Traversal

`withTemplateParameters(Map)` attaches a parameter map to the traversal. Whenever the traversal encounters a templated link, that map is used to expand the link.

~~~java
Map<String, Object> parameters = Map.of(
    "status", "PAID",
    "page", 0,
    "size", 20
);

Object total = traverson
    .follow("orders", "search")
    .withTemplateParameters(parameters)
    .toObject("$.page.totalElements");
~~~

This approach is concise when templates along the journey use the same set of variables or when the map only contains variables relevant to those templates.

Note: traversal-level parameters apply to every templated link encountered during the traversal. If two hops have different templates and need separate values, use `Hop` to attach parameters to the specific relation.

## 13. Using Hop to Pass Parameters for Individual Hops

`Hop` represents a customized navigation step. It lets you attach query parameters or headers to a specific relation.

~~~java
import static org.springframework.hateoas.client.Hop.rel;

Object total = traverson
    .follow("orders")
    .follow(
        rel("search")
            .withParameter("status", "PAID")
            .withParameter("page", 0)
            .withParameter("size", 20)
    )
    .toObject("$.page.totalElements");
~~~

If you need to pass multiple parameters, you can use `withParameters(Map)`:

~~~java
Hop searchHop = rel("search").withParameters(Map.of(
    "status", "PAID",
    "page", 0,
    "size", 20
));

Object total = traverson
    .follow("orders")
    .follow(searchHop)
    .toObject("$.page.totalElements");
~~~

`Hop` is appropriate when each hop has a different set of parameters or headers. It avoids putting all values into a global map and accidentally applying them to unrelated templates.

## 14. Retrieving a Templated Link Without Executing the Final Request

Sometimes the client wants to discover the templated link first, show a form to the user, and only send the request once the user picks criteria.

Traverson provides `asTemplatedLink()` to retrieve the templated link at the final relation of the traversal:

~~~java
Link searchTemplate = traverson
    .follow("orders")
    .follow("search")
    .asTemplatedLink();
~~~

Then the client can inspect the variables:

~~~java
List<String> variableNames = searchTemplate.getVariableNames();
~~~

When the user enters search criteria, the client expands the link:

~~~java
Link requestLink = searchTemplate.expand(Map.of(
    "status", "PAID",
    "page", 0,
    "size", 20
));

URI requestUri = requestLink.toUri();
~~~

`asTemplatedLink()` is useful when you want to keep the template and reuse it multiple times with different values. `asLink()` returns the final link after applying the template parameters provided to the traversal.

Do not call `asTemplatedLink()` if the goal is to fetch the content of the final representation; in that case use `toObject(...)` or `toEntity(...)`.

## 15. Reading Results into Java Types Instead of JSONPath

`toObject(String jsonPath)` is useful when you only need part of the data in the final representation. If you need to deserialize the entire response into a Java type, you can use `toObject(Class<T>)` or `toObject(ParameterizedTypeReference<T>)`.

Example of reading a single value:

~~~java
Integer totalPages = traverson
    .follow("orders", "search")
    .withTemplateParameters(Map.of(
        "status", "PAID",
        "page", 0,
        "size", 20
    ))
    .toObject("$.page.totalPages");
~~~

Example of reading the response as a generic object:

~~~java
ParameterizedTypeReference<PagedModel<EntityModel<OrderDto>>> responseType =
    new ParameterizedTypeReference<>() {};

PagedModel<EntityModel<OrderDto>> result = traverson
    .follow("orders", "search")
    .withTemplateParameters(Map.of(
        "status", "PAID",
        "page", 0,
        "size", 20
    ))
    .toObject(responseType);
~~~

The target type must match the actual representation and the message converter configured for that media type. If the client only needs the links or HTTP headers of the final response, use `toEntity(...)`.

## 16. Sending Headers When Following Templated Links

Some APIs require authentication or additional headers. Traverson supports passing headers for the entire traversal or for an individual hop.

Headers for the traversal:

~~~java
HttpHeaders headers = new HttpHeaders();
headers.setBearerAuth(accessToken);

PagedModel<EntityModel<OrderDto>> result = traverson
    .follow("orders", "search")
    .withHeaders(headers)
    .withTemplateParameters(Map.of(
        "status", "PAID",
        "page", 0,
        "size", 20
    ))
    .toObject(responseType);
~~~

Headers for a specific hop:

~~~java
Hop authenticatedSearch = rel("search")
    .withParameter("status", "PAID")
    .header(HttpHeaders.ACCEPT_LANGUAGE, "vi");

Object total = traverson
    .follow("orders")
    .follow(authenticatedSearch)
    .toObject("$.page.totalElements");
~~~

Do not place access tokens inside URI templates or query parameters. Tokens should be sent via appropriate headers. Only trust forwarded headers or host information provided by trusted proxy infrastructure.

## 17. Customizing the HTTP Client and LinkDiscoverer

By default, Traverson uses a `RestTemplate` and `HalLinkDiscoverer` for HAL. You can replace `RestOperations` when the application needs custom timeouts, proxies, interceptors, or authentication configuration.

~~~java
Traverson traverson = new Traverson(
    URI.create("https://api.example.com/api"),
    MediaTypes.HAL_JSON
);

RestTemplate restTemplate = new RestTemplate(
    Traverson.getDefaultMessageConverters(MediaTypes.HAL_JSON)
);

traverson.setRestOperations(restTemplate);
~~~

When creating a `RestTemplate` manually, make sure it has message converters that understand HAL. `getDefaultMessageConverters(...)` provides default converters suitable for the passed media types; if the application already has its own converter configuration, preserve that configuration and add the corresponding hypermedia support.

If the API uses another hypermedia media type, the client needs a matching `LinkDiscoverer` to read link relations from that representation.

~~~java
traverson.setLinkDiscoverers(customLinkDiscoverers);
~~~

Only replace the link discoverer when the media type actually requires it. For standard HAL JSON, Traverson's default discoverer is already registered.

## 18. Handling Templates with Collection Parameters

A query parameter can accept multiple values. For instance, an API allows filtering by multiple statuses:

~~~text
/orders{?status*}
~~~

If the `status` variable is a collection containing `PAID` and `SHIPPED`, exploded expansion can generate repeated query parameters:

~~~text
/orders?status=PAID&status=SHIPPED
~~~

This fits endpoints that accept multiple values under the same query parameter name.

Do not assume every API uses the same collection convention. Another API may require comma-separated values:

~~~text
/orders?status=PAID,SHIPPED
~~~

The client must follow the template and contract published by the server. If the template only has `{?status}`, verify how the server defines collection values before passing a List.

## 19. Templates Do Not Replace Validation and Authorization

A templated link specifies how to build a URI, not a guarantee that every value is valid or that the caller has access permissions.

For example, the template:

~~~text
/orders{?status,page,size,sort}
~~~

can still receive invalid values:

- `status=UNKNOWN` does not exist in the enum.
- `page=-1` is out of range.
- `size=1000000` exceeds the server limit.
- `sort=internalSecretField,desc` is not allowed.
- The caller is not permitted to view orders belonging to another tenant.

The server must still validate every request, cap page size, allow-list sort keys, and enforce resource-level authorization. The client should also handle HTTP errors such as `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, and `404 Not Found`.

Do not treat a template as an input validation schema. It only describes how a URI is formed.

## 20. Common Mistakes When Following Templated Links

| Mistake | Consequence | Solution |
|---|---|---|
| Ignoring `templated: true` | Client sends the raw template as a URI | Check `Link.isTemplated()` or use Traverson |
| Building query strings manually | Incorrect encoding or duplicate delimiters | Use `Link.expand` or `UriTemplate.expand` |
| Guessing variable names | Request does not match contract | Read `getVariableNames()` |
| Calling `toUri()` when required variables remain | May throw `IllegalStateException` | Provide all required variables before creating the URI |
| Using one map for all hops despite differing variables | Values get applied to the wrong hop | Use `Hop.withParameter(...)` |
| Thinking `follow()` makes only one request | Underestimates network call count | Each relation must be discovered through a request |
| Using a JSONPath that mismatches the response | Cannot extract the result | Inspect the actual representation structure |
| Sending tokens in query parameters | Tokens may appear in logs or history | Send credentials in headers |
| Assuming templates guarantee valid input | Server still receives bad values or unauthorized calls | Validate and authorize on the server |
| Not configuring LinkDiscoverer for a custom media type | Traverson fails to find relations | Register the corresponding discoverer |

## 21. Testing Template Expansion

You can test `Link` independently without calling an HTTP server:

~~~java
@Test
void expandsSearchLink() {
    Link search = Link.of(
        UriTemplate.of("/orders{?status,page,size}"),
        IanaLinkRelations.SEARCH
    );

    Link expanded = search.expand(Map.of(
        "status", "PAID",
        "page", 0,
        "size", 20
    ));

    assertThat(search.isTemplated()).isTrue();
    assertThat(search.getVariableNames())
        .containsExactly("status", "page", "size");

    assertThat(expanded.isTemplated()).isFalse();
    assertThat(expanded.getHref())
        .isEqualTo("/orders?status=PAID&page=0&size=20");
}
~~~

You can test the integrated API using a mock HTTP server or `MockRestServiceServer` to verify that Traverson:

- Sends the request to the right API root.
- Finds the relation in the HAL representation.
- Follows relations in the right order.
- Expands templates with the provided values.
- Sends the right `Accept` header.
- Deserializes the final response into the Java type or JSONPath value.
- Reports clear errors when a relation or variable does not exist.

Testing both the expanded URI and the final request helps catch encoding bugs, variable name mismatches, or relation structure errors.

## 22. Workflow for Following a Templated Link

When a client needs to use a templated link, follow this sequence:

1. Receive the hypermedia representation from the server.
2. Find the link by the needed relation, such as `search`.
3. Check whether the link is templated.
4. Read the variable names and metadata published by the API.
5. Collect appropriate values from the client or user.
6. Expand the link using `Link.expand` or `UriTemplate.expand`.
7. If you need to traverse multiple resources, use `Traverson.follow`.
8. Use `withTemplateParameters` for a shared parameter set or `Hop` for per-hop parameters.
9. Send the request using an HTTP client and read the final representation.
10. Handle errors, validate data, and never assume a template guarantees access permissions.

Following templated links lets clients construct requests from information published by the server. Spring HATEOAS provides `Link` and `UriTemplate` for reading variables and expanding URIs; `Traverson` helps follow relations and automatically handle templated links during navigation. When clients rely on relations and templates instead of assembling URLs, both sides can evolve routes and query contracts in a more controlled way.

## References

- [Spring HATEOAS Reference — URI templates](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.uri-templates)
- [Spring HATEOAS Reference — Client-side support and Traverson](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client.traverson)
- [Spring HATEOAS API — Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [Spring HATEOAS API — UriTemplate](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/UriTemplate.html)
- [Spring HATEOAS API — Traverson](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.html)
- [Spring HATEOAS API — Hop](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Hop.html)
- [RFC 6570 — URI Template](https://www.rfc-editor.org/rfc/rfc6570)
