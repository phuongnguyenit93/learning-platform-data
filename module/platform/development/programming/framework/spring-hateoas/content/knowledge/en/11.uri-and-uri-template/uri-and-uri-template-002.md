# Absolute URIs

An **absolute URI** is a URI with a scheme that specifies how to identify or access a resource, such as `https://api.example.test/orders/42`. In REST APIs, absolute URIs are commonly used when the server publishes hypermedia links that need to work independently of the address of the page or resource the client is currently on.

Spring HATEOAS can generate links from controller mappings or from an explicitly constructed URI. Understanding absolute URI structure helps an application generate links with the right host, scheme, port, path, and query, while avoiding common mistakes when running behind a reverse proxy, gateway, or across multiple deployment environments.

## 1. What Is an Absolute URI?

A URI (*Uniform Resource Identifier*) is a string that identifies a resource. According to URI syntax, an absolute URI begins with a scheme and a colon. For HTTP APIs, the common form is:

```text
https://api.example.test:8443/v1/orders/42?view=summary#details
```

This URI can be broken down into components:

| Component | Example Value | Role |
| --- | --- | --- |
| Scheme | `https` | Specifies the access mechanism; web APIs commonly use `http` or `https` |
| Authority | `api.example.test:8443` | Identifies the host and port |
| Host | `api.example.test` | Target hostname |
| Port | `8443` | Connection port; can be omitted when using the default port |
| Path | `/v1/orders/42` | Path identifying the resource on the server |
| Query | `view=summary` | Additional parameters for selecting or filtering the representation |
| Fragment | `details` | Client-side location or component identifier |

In an HTTP URI, the authority typically contains the host and optionally a port. General URI syntax allows many different forms; not every absolute URI is an HTTP URL. For example, `mailto:team@example.test` and `urn:isbn:...` are also absolute URIs, even though they do not have a host-and-port authority.

For REST APIs, we usually need an absolute HTTP(S) URI with a valid scheme and host so the client can send requests to the server.

## 2. Distinguishing Between Absolute URIs and Relative URIs

An absolute URI has a scheme, whereas a relative URI is interpreted relative to a *base URI*. For example:

| Form | Example | Characteristics |
| --- | --- | --- |
| Absolute | `https://api.example.test/orders/42` | Has a scheme and identifies the server |
| Path-relative (from root) | `/orders/42` | Requires knowing the origin to determine the full address |
| Directory-relative | `orders/42` | Depends on the path of the base URI as well |
| Query-only | `?page=2` | Keeps the base path, replaces the query |
| Fragment-only | `#details` | References a section within the current resource |

In hypermedia responses, absolute links are useful when the client is on a different origin, stores links for later use, or needs to open a resource without inferring the host. Relative links are also valid in many web contracts and can be convenient when an application runs across multiple domains or prefixes. Which form to choose should be consistent with how clients resolve URIs and how the API is deployed.

For example, if a response contains a relative link `/orders/42`, the client needs a base URI such as `https://api.example.test` to form the full address. If the response contains an absolute link `https://api.example.test/orders/42`, the host and scheme are already explicit.

## 3. How Does a URI Differ from a URL?

URI is the general identification concept. A URL (*Uniform Resource Locator*) is a type of URI that provides the location or mechanism to access a resource. In web development, many people use the two terms interchangeably because HTTP URIs are usually also URLs.

When working with Spring HATEOAS, `Link` holds an `href` whose value is a URI. That value can be either an absolute or relative URI. Therefore, you should not assume that every link returned by an API is an absolute URI; inspect the contract and actual responses.

An absolute URI does not by itself guarantee that the resource exists or that the caller has permission to access it. It only provides a complete identifier according to URI syntax. The server must still handle authentication, authorization, routing, and HTTP responses as usual.

## 4. Structure and Interpretation of HTTP(S) URIs

An HTTP(S) URI typically has the form:

```text
scheme://authority/path?query#fragment
```

Where:

- `scheme` is usually `http` or `https`.
- `authority` may include user information, host, and port. You should not put usernames, passwords, or tokens in a URI.
- `path` usually contains hierarchical segments, such as `/v1/orders/42`.
- `query` contains parameter pairs, such as `?status=PENDING&page=0`.
- `fragment` is processed on the client side and is not sent in the HTTP request to the server.

Example:

```text
https://api.example.test/v1/orders/42?status=PENDING&page=0
```

The client connects over HTTPS to host `api.example.test`, accesses path `/v1/orders/42`, and sends a query containing `status=PENDING` and `page=0`. Any fragment, if present, is not included in the HTTP request like the path or query.

## 5. Creating Absolute URIs in Java

Java provides `java.net.URI` to represent, parse, and validate URIs. A URI can be created from a string:

```java
import java.net.URI;

URI orderUri = URI.create(
        "https://api.example.test/v1/orders/42?view=summary");

System.out.println(orderUri.isAbsolute()); // true
System.out.println(orderUri.getScheme()); // https
System.out.println(orderUri.getHost());   // api.example.test
System.out.println(orderUri.getPath());   // /v1/orders/42
System.out.println(orderUri.getQuery());  // view=summary
```

`isAbsolute()` checks whether the URI has a scheme. If you need to verify an HTTP(S) address usable for an API, checking `isAbsolute()` alone is not enough: you must check that the scheme is acceptable and that the host is non-null.

A simple validation helper might look like this:

```java
import java.net.URI;
import java.util.Locale;

static URI requireAbsoluteHttpUri(String value) {
    URI uri = URI.create(value);
    String scheme = uri.getScheme();

    boolean httpScheme = scheme != null
            && (scheme.toLowerCase(Locale.ROOT).equals("http")
                || scheme.toLowerCase(Locale.ROOT).equals("https"));

    if (!httpScheme || uri.getHost() == null) {
        throw new IllegalArgumentException("Expected an absolute HTTP(S) URI");
    }

    return uri;
}
```

This function checks the basic shape of an API URI. A real-world application may also need policies for mandatory HTTPS, ports, allowed domains, or internal addresses. You should not rely on a syntax check as protection against SSRF or untrusted host access; those controls must be designed specifically for the context in which the URI is used.

## 6. Building Parameterized URIs with UriComponentsBuilder

In Spring, `UriComponentsBuilder` helps build URIs component by component. This approach is safer and more maintainable than string concatenation, especially when path segments or query parameters contain characters that require encoding.

```java
import java.net.URI;

import org.springframework.web.util.UriComponentsBuilder;

URI uri = UriComponentsBuilder
        .fromUriString("https://api.example.test")
        .pathSegment("v1", "orders", "{id}")
        .queryParam("view", "{view}")
        .encode()
        .buildAndExpand(orderId, "full")
        .toUri();
```

If `orderId` is `42`, the resulting URI is:

```text
https://api.example.test/v1/orders/42?view=full
```

Each method has a distinct role:

- `fromUriString(...)` sets the base URI.
- `pathSegment(...)` adds individual path segments; the builder handles segment boundaries.
- `queryParam(...)` adds query parameters.
- `encode()` instructs the builder to encode values according to URI rules.
- `buildAndExpand(...)` substitutes URI variables with actual values.
- `toUri()` converts the result into a `java.net.URI`.

You should encode per component rather than encoding the entire URI string. Characters such as `/`, `?`, `&`, and `#` have structural meaning; if input data contains them, the builder needs to place them in the appropriate path segment or query value and encode them properly.

## 7. Publishing Absolute URIs in Spring HATEOAS

Spring HATEOAS uses `Link` to represent relationships between resources. You can create a link from an existing URI:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

Link self = Link.of(
        "https://api.example.test/v1/orders/42")
        .withSelfRel();

EntityModel<OrderRepresentation> model = EntityModel.of(
        orderRepresentation,
        self);
```

`Link.of(...)` accepts a URI string, and `withSelfRel()` attaches the `self` relation. In real applications, URIs are usually generated from controller mappings or `UriComponentsBuilder` rather than hardcoded as in the example.

With Spring MVC, `WebMvcLinkBuilder` creates links based on controller mappings:

```java
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderRepresentation> toModel(Order order) {
    return EntityModel.of(
            OrderRepresentation.from(order),
            linkTo(methodOn(OrderController.class)
                    .one(order.getId())).withSelfRel());
}
```

When invoked within a Spring MVC request context, `linkTo(methodOn(...))` can use the current request information to create a link with the appropriate scheme, host, port, and context path. This ensures links reflect the address through which the application is being accessed, including the controller mapping.

Links generated from the request context must be verified when the application runs behind a reverse proxy or API gateway. If the proxy terminates TLS or rewrites the external host/prefix, the internal server may observe a different scheme, host, or port than the public address. Configure forwarded header handling only from trusted proxies so Spring detects the correct external address. When there is no request context—such as generating links in a background job—use a public base URI taken from application configuration.

## 8. Absolute URIs and Deployment Addresses

Do not scatter hardcoded domains like `https://api.example.test` across multiple assemblers. Dev, staging, and production may use different hosts; an API can also sit behind a gateway with its own prefix.

You can configure a base URI per environment:

```properties
api.public-base-uri=https://api.example.test
```

Then inject the configured value into the link-building component and use `UriComponentsBuilder` to build the URI. For example:

```java
import java.net.URI;

import org.springframework.web.util.UriComponentsBuilder;

URI orderUri = UriComponentsBuilder
        .fromUriString(publicBaseUri)
        .pathSegment("v1", "orders", "{id}")
        .encode()
        .buildAndExpand(order.getId())
        .toUri();
```

In this example, `publicBaseUri` comes from application configuration. Separating the base URI lets you deploy the same codebase across multiple environments without modifying assemblers. For links that depend on the current request, prefer building links from controller mappings with appropriate forwarded headers configuration.

Do not take the host from an arbitrary client-sent header to build absolute links. If an application trusts the `Host` or `Forwarded` header without restricting the source, a client can manipulate the URIs emitted by the server. Only accept forwarded headers from managed reverse proxies with a properly configured proxy chain.

## 9. Absolute URIs and URI Templates

An absolute URI is a concrete address with a scheme, such as `https://api.example.test/orders/42`. A URI template contains variables or expressions that need to be substituted, for example:

```text
https://api.example.test/orders/{id}
```

Templates describe an address pattern that can produce many concrete URIs. When sending a request to a resource, the client must supply values for the variables and expand the template according to the corresponding rules. Spring HATEOAS supports template links for cases where an API wants to advertise undetermined parameters, such as query expressions for search. Do not confuse an unexpanded template with a concrete absolute URI ready to be called.

For example, after substituting `id` with `42`, the URI template `https://api.example.test/orders/{id}` becomes the absolute URI `https://api.example.test/orders/42`.

## 10. URI Encoding and Normalization

URIs allow only a specific set of characters in literal form. Characters outside the allowed set or characters with structural meaning in a component must be percent-encoded. For example, a space in a query value is typically encoded as `%20`; `&` in a query acts as a parameter delimiter, so it must be encoded if it is part of a value.

Some practical guidelines:

- Use `pathSegment(...)` to add individual segments instead of concatenating data into the path with strings.
- Use `queryParam(...)` to add query parameters and let the builder encode the values.
- Do not encode an entire URI after it has already been constructed, as that can turn structural delimiters into literal data.
- Do not manually decode and encode multiple times; this can produce double encoding such as `%252F` instead of `%2F`.
- Use `URI.normalize()` if you need to remove relative segments like `.` or `..` per URI rules, but do not treat this operation as an access-control check.

For example, if an order ID contains special characters, pass it as a path variable or path segment so the builder encodes it in the right place. Avoid assembling `"/orders/" + id` manually when `id` may contain delimiter characters.

## 11. Testing Absolute URIs and HATEOAS Links

Tests should verify that the generated URI has the right scheme and host, that path/query are properly encoded, and that links published in the response have the appropriate relations. In Java, you can assert directly against `URI`:

```java
URI uri = buildOrderUri("42");

assertThat(uri.isAbsolute()).isTrue();
assertThat(uri.getScheme()).isEqualTo("https");
assertThat(uri.getHost()).isEqualTo("api.example.test");
assertThat(uri.getPath()).isEqualTo("/v1/orders/42");
```

In controller tests with `MockMvc`, verify that the `self` link is serialized correctly:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value("https://api.example.test/orders/42"));
```

Expected values depend on host, context path, and test configuration. If the application generates links from the request context, set host/proxy headers in your tests to match real deployment conditions. Additionally, include tests for when the application is mounted under a context path or runs behind a gateway to catch links with the wrong origin or missing prefix.

## 12. Common Pitfalls

**Assuming `isAbsolute()` guarantees a valid HTTP URL:** URIs like `mailto:team@example.test` are also absolute. For REST APIs, verify both the HTTP(S) scheme and the host according to your policy.

**Hardcoding the host in assemblers:** Domains can differ between environments. Use the request context or a base URI from configuration.

**Generating wrong links behind a proxy:** The server may see an internal host or HTTP scheme even though the external connection is HTTPS. Configure forwarded headers from trusted proxies and test the generated URIs.

**Concatenating strings to build paths and queries:** Input containing special characters can corrupt URI structure. Use `UriComponentsBuilder` and encode per component.

**Confusing fragments with queries:** Fragments are not sent in HTTP requests to the server. Use queries for API parameters that the server needs to process.

**Confusing a URI template with a complete URI:** Templates still contain variables that must be expanded before calling them as a concrete address, unless the API intentionally publishes a template link for clients to populate parameters.

## 13. Checklist for Creating Absolute URIs

- The URI has a valid scheme and host when the contract requires an absolute HTTP(S) URI.
- The scheme matches the environment, preferring HTTPS for public APIs.
- The authority does not contain sensitive credentials.
- Path segments and query parameters are built with the proper APIs, without arbitrary string concatenation.
- Dynamic values are encoded per component without double encoding.
- The base URI comes from a trusted request context or environment configuration.
- Forwarded headers are trusted only when coming from managed proxies.
- Links in `RepresentationModel` or `EntityModel` have the right relation and a resolvable `href`.
- Tests cover host, scheme, context path, query, and running behind a gateway.

Absolute URIs provide complete addresses for resources, while Spring HATEOAS helps publish those addresses as meaningful links. By building URIs component by component, choosing the right base URI source, and testing in realistic deployment conditions, an API can emit reliable hypermedia links for clients.
