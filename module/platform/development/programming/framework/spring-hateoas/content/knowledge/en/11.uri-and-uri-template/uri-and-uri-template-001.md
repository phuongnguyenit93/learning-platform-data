# URIs in Hypermedia

In a hypermedia API, a URI is the identifier address of a resource that a client can navigate to through links published by the server. Typically, the client only needs to know the initial entry point, then reads `href` from relations such as `self`, `orders`, `next`, or `customer` to discover the next step. This design reduces the client's coupling to the server's internal path structure.

Spring HATEOAS supports generating URIs from Spring MVC mappings, representing links with `Link`, and publishing URI templates when the client needs to supply parameters. To use it properly, you need to understand URI structure, the difference between a concrete URI and a URI template, how parameter encoding works, and how to keep links stable as the API evolves.

## 1. What Role Does a URI Play in Hypermedia?

A URI (Uniform Resource Identifier) is a string that identifies a resource. In hypermedia, the URI is typically placed in the `href` attribute of a link. The client reads the relation to understand the meaning of the link, and then uses the target URI to access the resource or perform the next step according to the API contract.

Example of an order representation:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "customer": {
      "href": "https://api.example.com/customers/7"
    },
    "cancel": {
      "href": "https://api.example.com/orders/42/cancel"
    }
  }
}
```

In this example:

- `href` in the `self` relation identifies the URI of the order itself.
- `customer` leads to the related customer resource.
- `cancel` points to a path associated with the ability to cancel the order.
- The relation tells the client the meaning of the link; the URI tells the client the target it can access.

A URI does not by itself describe the entire way to call an endpoint. The client still needs a contract for the HTTP method, request body, media type, access permissions, and possible errors. A `cancel` link in basic HAL, for example, does not by itself state that the client must send a `POST` or what body to send.

## 2. Structure of a URI

An absolute URI can consist of a scheme, authority, path, query, and fragment:

```text
https://api.example.com:8443/orders/42?expand=items#details
\___/   \_________________/ \________/ \___________/ \______/
scheme       authority          path       query       fragment
```

| Component | Role | Example |
| --- | --- | --- |
| Scheme | Identifies the access mechanism. | `https` |
| Authority | Host and optionally port or other authority information. | `api.example.com:8443` |
| Path | Path to the resource. | `/orders/42` |
| Query | Additional parameters for querying or representation. | `?status=PENDING&page=0` |
| Fragment | Locates a section within a representation or document. | `#details` |

In an HTTP API, the server receives the scheme, authority, path, and query via the request target or corresponding request information. The fragment is normally handled on the client side and is not sent in the HTTP request to the server. Therefore, you should not use a fragment as a parameter that the server needs to read to process the request.

## 3. Distinguishing Between URI and URL

A URL (Uniform Resource Locator) is a form of URI that includes resource location information. In REST API discussions, every URL is a URI, but not every URI is a URL in the strict sense. In everyday communication, the two terms are sometimes used interchangeably; when designing APIs, you can use the term URI to refer to the identifier placed in `href`.

Examples:

- `https://api.example.com/orders/42` is an absolute URI and also a URL.
- `/orders/42` is a URI reference in absolute-path form, without a scheme or authority.
- `urn:isbn:9780132350884` is a URN-form URI, used to identify by namespace rather than only an HTTP location.

With Spring HATEOAS, what matters is that the URI or URI reference in `Link` has a clear meaning and can be resolved by the client within the API context. You do not need to force every link to include the host if the contract allows relative URIs.

## 4. Absolute URIs vs. Relative URIs

An absolute URI contains a scheme and authority, for example:

```text
https://api.example.com/orders/42
```

A relative URI reference can be:

```text
/orders/42
orders/42
../customers/7
```

The client resolves a relative URI reference against the base URI of the document containing the link according to URI resolution rules. For example, `/orders/42` is a path starting from the root of the current authority; `orders/42` is resolved relative to the current path and may yield a different result.

Absolute URIs are useful when you need to publish an explicit target across multiple hosts or services. Relative URIs can allow a representation to work across multiple hosts, environments, or context paths. However, the client and server must agree on how URI references are resolved.

When building links in Spring MVC, `WebMvcLinkBuilder` normally uses the controller mapping and current request information to construct the URI. If the application runs behind a reverse proxy, ingress, or load balancer, check your forwarded headers configuration so that generated links reflect the public address accessed by clients. Avoid exposing internal hostnames or ports that only exist within the deployment network.

## 5. Creating URIs from Controller Mappings with Spring HATEOAS

In Spring MVC, the common way to build URIs is to use `WebMvcLinkBuilder` with `linkTo(...)` and `methodOn(...)`. This ties the link to the controller mapping, reducing errors when paths change.

Example controller:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        // Load the order and build the representation.
    }

    @PostMapping("/{id}/cancel")
    ResponseEntity<Void> cancel(@PathVariable UUID id) {
        // Execute the order cancellation rules.
    }
}
```

Creating a `self` link to the method that reads an order:

```java
Link self = linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel();
```

Creating a link for the cancel action:

```java
Link cancel = linkTo(methodOn(OrderController.class).cancel(orderId))
        .withRel("cancel");
```

`methodOn` creates a proxy reference so Spring HATEOAS can inspect the mapping and parameters. It does not invoke the controller method to execute business logic. When `@RequestMapping` or `@PathVariable` changes, the link is built based on the new mapping.

The examples assume `orderId` is already available and the controller is configured in Spring MVC. If the application uses WebFlux, use the link builder mechanism suited to the WebFlux stack instead of `WebMvcLinkBuilder`.

## 6. Creating URIs with Query Parameters

Query parameters are commonly used for searching, filtering, sorting, and pagination. When concrete values are known on the server, you can pass parameters through a controller mapping or use `UriComponentsBuilder` to build a properly encoded URI.

Example of building an order search URI:

```java
URI searchUri = UriComponentsBuilder.fromPath("/orders")
        .queryParam("status", "PENDING")
        .queryParam("page", 0)
        .queryParam("size", 20)
        .build()
        .encode()
        .toUri();
```

The result corresponds to a URI with path `/orders` and query parameters `status`, `page`, and `size`. You can attach this URI to a link:

```java
Link search = Link.of(searchUri.toString(), "search");
```

When possible, build links from controller mappings to avoid duplicating path or query parameter names in multiple places. `UriComponentsBuilder` is useful when you need to construct a dynamic URI from data or parameters that a mapping does not conveniently express.

Do not concatenate strings directly to build a query string, such as `"/orders?status=" + status`, because values containing special characters can break the URI or alter its meaning. Use the URI builder API and encode parameters. Also, never put passwords, secret tokens, or sensitive data into the query string, because URIs are often recorded in logs, browser history, and intermediary systems.

## 7. What Is a URI Template?

A concrete URI points to a specific, determined target, whereas a URI template describes a URI pattern with variables that the client can fill in when needed. URI templates are useful when the server wants to advertise a search endpoint or a resource with client-chosen parameters.

Examples:

```text
/orders/42
/orders/{id}
/orders{?status,page,size}
```

- `/orders/42` is a concrete URI.
- `/orders/{id}` is a template with a path variable `id`.
- `/orders{?status,page,size}` is a template with a group of optional query parameters.

URI templates per RFC 6570 define variable expansion syntax. Some common expressions:

| Expression | Meaning |
| --- | --- |
| `{id}` | Expands the variable into the corresponding path position or template component. |
| `{/id}` | Appends the variable as a path segment. |
| `{?page,size}` | Appends a query string with the `page` and `size` variables. |
| `{&sort}` | Appends a query parameter to an existing query string. |

The client must expand the template with variable values before sending the request. An unexpanded template is not a complete target URI to call directly.

## 8. Publishing URI Templates with Link

Spring HATEOAS supports URI templates in `Link`. For example, an API can publish a search link with client-selected parameters:

```java
Link search = Link.of("/orders{?status,page,size}", "search");
```

When serialized as HAL, a template link is marked with the `templated` attribute:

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

The client reads `templated: true` to know that `href` is a pattern that needs expansion. The client can fill in `status=PENDING`, `page=0`, and `size=20`, then call the resulting concrete URI.

A URI template should publish the exact variables that the endpoint supports. If the API requires `status` but the template does not describe that variable, the client may not know how to form a valid request. Conversely, you should not publish variables that the server does not accept or use.

## 9. When to Use Concrete URIs vs. URI Templates?

| Situation | Appropriate Approach | Example |
| --- | --- | --- |
| Server already knows the ID of the target resource | Concrete URI | `/orders/42` |
| Server publishes a link to the current resource | Concrete URI via `self` | `linkTo(methodOn(...))` |
| Client chooses filter criteria | URI template | `/orders{?status}` |
| Client chooses page and page size | URI template or concrete pagination links | `/orders{?page,size}` or `/orders?page=1&size=20` |
| Server already determined the next page | Concrete URI | `/orders?page=2&size=20` |
| Client needs to provide an identifier to query | URI template | `/customers/{id}` |

You do not need to use URI templates for every link. When the server already knows the target resource or the next page, a concrete URI is usually simpler. Templates are appropriate when the client needs to supply variables that the server wants to advertise explicitly.

## 10. URI Encoding and Handling Special Characters

URIs have rules for valid characters and percent-encoding. Values containing spaces, non-ASCII characters, `&`, `?`, `#`, or reserved characters must be handled appropriately for the URI component to which they belong.

For example, if the search value is `café & tea`, do not concatenate it directly into the URI. Pass the value into a query parameter via the builder:

```java
URI uri = UriComponentsBuilder.fromPath("/products")
        .queryParam("q", "café & tea")
        .build()
        .encode()
        .toUri();
```

When building paths, distinguish a single path segment from the full path. If a resource identifier is user-supplied, use a mechanism that adds a segment or an encoded path variable so that `/` characters in the value do not accidentally create extra path levels.

Do not encode an entire URI as a single plain string. Scheme, authority, path, query, and fragment each have their own rules. Use `URI`, `UriComponentsBuilder`, or a URI template API to handle the specific component that needs encoding.

## 11. URI Stability and API Evolvability

HATEOAS helps reduce client coupling to concrete URIs if clients actually follow the links published by the server. The server can change a mapping from `/orders/{id}` to a different structure and clients will still work if relations and representation rules remain stable.

To achieve this:

- Use relations with stable semantics, such as `self`, `next`, `customer`, or well-defined business relations.
- Generate links from controller mappings or a shared link builder component.
- Do not require clients to construct URIs manually from IDs and endpoint names.
- Keep URI templates synchronized with the parameters the endpoint actually accepts.
- Test client traversal after changing mappings.
- Treat changes to relations, media types, and data semantics as contract changes that must be managed.

HATEOAS does not make every change automatically backward-compatible. If clients ignore links and hardcode URIs, they will still break when mappings change. If the server changes a relation that clients look for, discoverability also breaks.

## 12. Security and Reliability of URIs

URIs published in a representation are data visible to the client. Do not place secrets into URIs or query strings. Do not assume that hiding a link protects an endpoint; the server must still enforce authentication, authorization, and state checks on every request.

For absolute URIs, avoid exposing internal hostnames or ports. In proxy environments, configure forwarded headers and trusted proxies appropriately so Spring generates links with the public address. Do not trust forwarded headers from untrusted sources, as they can cause the application to generate forged URIs.

If a link points to a resource requiring access permissions, being able to see the URI does not mean the user is allowed to access it. The target endpoint must still apply security policies independently of how the client discovered the link.

## 13. Testing URIs and URI Templates

Testing links should verify both the relation and the target. For an in-memory model:

```java
Link self = model.getRequiredLink("self");

assertThat(self.getRel().value()).isEqualTo("self");
assertThat(self.getHref()).endsWith("/orders/42");
assertThat(self.isTemplated()).isFalse();
```

For a template link:

```java
Link search = Link.of("/orders{?status,page,size}", "search");

assertThat(search.isTemplated()).isTrue();
assertThat(search.getHref()).contains("{?status,page,size}");
```

With Spring MVC, MockMvc can verify the final URI generated from a mapping:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").value(
            endsWith("/orders/" + orderId)));
```

For URI templates in HAL, verify `templated: true` and that the advertised variables are accurate. You should also add a test where a client expands the template with real values and calls the resulting URI. When testing URIs with query parameters, parse the URI and assert each parameter individually rather than relying on query string ordering.

Cases to test include:

- Path variables containing characters that require encoding.
- Query parameters with spaces or reserved characters.
- Relative URIs resolved properly against the base URI.
- Absolute URIs using the public host in a proxy environment.
- Controller mapping changes while relations remain stable.
- Templates containing only variables that the endpoint actually supports.

## 14. Practice Exercise and Completion Criteria

Extend the order management API with the following requirements:

1. Create a `self` link from the controller mapping for an order.
2. Create a `customer` link to the related customer resource.
3. Create a `search` link using the URI template `/orders{?status,page,size}`.
4. Send a search request with `status`, `page`, and `size`; verify that the parameters are properly encoded.
5. Compare absolute URIs and relative URIs in the HAL response, and define the policy used by the API.
6. Try changing the controller mapping and verify that the generated link reflects the new mapping.
7. Write tests so the client reads the relation and follows `href` instead of manually assembling paths.
8. Verify that no secret information appears in URIs and that the target endpoint still enforces authorization.

You have mastered URIs in hypermedia when you can distinguish concrete URIs from URI templates, understand the roles of `href` and relations, generate URIs from Spring MVC mappings, advertise templates for client-supplied parameters, properly encode queries and paths, and test client navigation when URI structures change. This forms the foundation for building discoverable Spring HATEOAS APIs that can evolve according to the hypermedia contract.
