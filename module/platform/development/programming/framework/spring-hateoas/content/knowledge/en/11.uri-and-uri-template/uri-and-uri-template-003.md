# Relative URIs

A relative URI (relative URI reference) is a URI reference that does not contain the full scheme and authority of the target. The client determines the target URI by resolving that reference against a known base URI. In REST APIs, relative URIs allow the server to publish links without repeating the scheme and host in every representation.

Spring HATEOAS supports both links with absolute URIs and links with relative URIs. When creating links directly with `Link.of(...)`, the application can keep hrefs such as `/orders/42`, `42`, or `?page=2`. A client reading the link resolves `href` against the URI of the representation containing the link and standard URI rules. If you use `WebMvcLinkBuilder` such as `linkTo(methodOn(...))`, the URI is typically constructed from the Spring MVC mapping and the current request information; the result may be an absolute URI.

This lesson focuses on understanding, creating, and using relative URIs in hypermedia representations. You will distinguish between absolute, root-relative, and path-relative URIs; understand the role of the base URI; create relative links with Spring HATEOAS; and avoid pitfalls related to context paths, query strings, reverse proxies, and testing.

After this lesson, you will be able to:

- Explain what a relative URI is and how it is resolved against a base URI.
- Distinguish between an absolute URI, root-relative reference, path-relative reference, and query-relative reference.
- Use `Link.of(...)` to create links with relative hrefs.
- Use `UriComponentsBuilder` to safely build relative URIs.
- Understand the difference between manually created links and links generated from controller mappings.
- Design relative links that work properly when the API is deployed under a context path or different domain.
- Test relative hrefs and URI resolution results.

## 1. Absolute URIs vs. Relative URIs

An absolute URI contains a scheme; for HTTP(S), it also has an authority identifying the host and optionally a port. Example:

~~~text
https://api.example.com/orders/42
~~~

This URI specifies the HTTPS protocol, host `api.example.com`, and path `/orders/42`. The client can use that URI directly to send a request.

A relative URI does not contain all of this information:

~~~text
/orders/42
~~~

To determine the full target URI, the client needs a base URI. If the base URI is `https://api.example.com/api/orders`, the reference `/orders/42` is resolved to:

~~~text
https://api.example.com/orders/42
~~~

Note that the leading slash causes the reference to start from the root of the authority. It does not preserve the `/api` context path. This is one of the most important differences when designing links for an application deployed under a context path.

### 1.1. URI Reference and Base URI

In URI terminology, the value placed in the `href` attribute is typically treated as a URI reference. It can be an absolute URI or a relative reference. Resolution follows the standard URI algorithm, usually performed by combining the reference with the base URI.

Example base URI:

~~~text
https://api.example.com/api/orders/42
~~~

Different references produce different targets:

| Href in link | Reference type | Resolved URI |
|---|---|---|
| `https://other.example/items/7` | Absolute URI | `https://other.example/items/7` |
| `/orders/43` | Root-relative | `https://api.example.com/orders/43` |
| `43` | Path-relative | `https://api.example.com/api/orders/43` |
| `../customers/8` | Path-relative | `https://api.example.com/api/customers/8` |
| `?page=2` | Query-relative | `https://api.example.com/api/orders/42?page=2` |
| `#history` | Fragment-relative | `https://api.example.com/api/orders/42#history` |

The examples above assume the exact base URI stated. The same href can lead to a different URI when the base URI changes.

### 1.2. Where Does the Base URI Come From?

The client must know the base URI of the representation before resolving a relative href. For an HTTP response, the base URI is normally determined from the URI used to retrieve the representation; the media format or an enclosing mechanism may specify a different base URI. The client must follow the rules of the protocol and representation format being used.

For example, a client sends a request:

~~~http
GET https://api.example.com/api/orders/42 HTTP/1.1
Accept: application/hal+json
~~~

If the response contains:

~~~json
{
  "_links": {
    "next": {
      "href": "43"
    }
  }
}
~~~

The client resolves `43` against the representation's base URI to obtain the next URI. The client should not take the URL of the currently displayed web UI page and use it as the base URI for an API response, because the two URIs may belong to different path spaces.

### 1.3. A Relative URI Is Not a URI Template

These two concepts solve two different problems:

- A relative URI requires a base URI to determine the target.
- A URI template contains variables or expressions that must be expanded before or during use.

Examples:

~~~text
orders/42
/orders/{id}
~~~

`orders/42` is a path-relative reference. `/orders/{id}` is a URI template with variable `id`; after supplying a value for the variable, the result may still be a relative URI.

You should not treat curly braces in a URI template as syntax for base URI resolution. These are two separate steps: expand the template to substitute variables, then resolve the URI reference if the result is relative.

## 2. Common Forms of Relative URIs

It is important to clearly understand the position of the leading slash and how URIs are resolved.

### 2.1. Root-Relative Reference

A root-relative reference starts with `/`:

~~~text
/orders/42
~~~

It preserves the scheme and authority of the base URI but replaces the entire path from the root. If the base is:

~~~text
https://api.example.com/service/v1/orders
~~~

then `/orders/42` resolves to:

~~~text
https://api.example.com/orders/42
~~~

This form is easy to read and does not depend on the current path of the resource. However, it drops context paths like `/service/v1`. If the application is deployed under a context path, root-relative links must include the public context path or be generated in a way that matches the deployment configuration.

### 2.2. Path-Relative Reference

A path-relative reference does not start with `/`:

~~~text
42
../customers/8
orders/42
~~~

The URI is resolved relative to the directory of the base URI. For example:

| Base URI | Href | Result |
|---|---|---|
| `https://api.example.com/api/orders/42` | `43` | `https://api.example.com/api/orders/43` |
| `https://api.example.com/api/orders/42` | `../customers/8` | `https://api.example.com/api/customers/8` |
| `https://api.example.com/api/` | `orders/42` | `https://api.example.com/api/orders/42` |

Path-relative links can preserve the context path when the base URI is chosen appropriately. However, they are also sensitive to trailing slashes and the path structure of the base URI. Always test with the exact representation URI instead of assuming the base is the application directory.

### 2.3. Query-Relative Reference

A reference containing only a query string can point to another variant of the same path:

~~~text
?page=2&size=20
~~~

With the base URI:

~~~text
https://api.example.com/api/orders?status=OPEN&page=1
~~~

the reference `?page=2&size=20` produces the URI:

~~~text
https://api.example.com/api/orders?page=2&size=20
~~~

The query in the reference replaces the current query. It does not automatically merge old query parameters. If you need to keep a filter like `status=OPEN`, the new link must include that filter:

~~~text
?status=OPEN&page=2&size=20
~~~

For pagination, preserving filters and sorting is the server's responsibility when generating the `next` link. The client should follow the href intact rather than appending query parameters manually.

### 2.4. Fragment-Relative Reference

A reference starting with `#` identifies a fragment:

~~~text
#history
~~~

Fragments are usually processed on the client side and are not sent as part of the HTTP request to the server. They are useful for in-document navigation or certain browser-side applications, but are not a common choice for navigating to another REST resource.

### 2.5. Network-Path Reference

A reference starting with two slashes:

~~~text
//cdn.example.com/assets/book.json
~~~

preserves the scheme of the base URI while replacing the authority. For example, with an HTTPS base, the result is:

~~~text
https://cdn.example.com/assets/book.json
~~~

This form can be useful in certain web scenarios, but APIs should use it intentionally because it can direct the client to a different host. The client must apply trust and security policies for the target host.

## 3. Resolving Relative URIs in Java

Java provides `java.net.URI` with the `resolve(...)` method to resolve a URI reference against a base URI.

Example:

~~~java
URI base = URI.create(
    "https://api.example.com/api/orders/42"
);

URI target = base.resolve("43");

System.out.println(target);
// https://api.example.com/api/orders/43
~~~

With a root-relative reference:

~~~java
URI target = base.resolve("/orders/43");

// https://api.example.com/orders/43
~~~

With a parent-directory reference:

~~~java
URI target = base.resolve("../customers/8");

// https://api.example.com/api/customers/8
~~~

This shows that the server can send a relative href, while the client needs to know the base URI to turn it into a full target URI.

### 3.1. Validating URIs Before Use

When processing links received from another API, the client can validate the URI after resolution:

~~~java
URI base = URI.create(responseUri);
URI target = base.resolve(link.getHref());

if (!"https".equalsIgnoreCase(target.getScheme())) {
    throw new IllegalArgumentException("Unsupported URI scheme");
}
~~~

The example above only checks the scheme for illustration. A real application may need to validate allowed hosts, ports, schemes, and other access policies. You should not assume every received link is safe or belongs to the same API.

### 3.2. Normalizing and Comparing URIs

You should not compare two URIs using plain string comparison before considering normalization. URIs may be written differently yet represent the same target under URI rules. However, do not arbitrarily normalize paths or decode characters, as doing so can change the meaning of the URI.

Use proper URI APIs and apply canonicalization only under a clear contract. In most hypermedia clients, the simplest and safest approach is to follow the href provided by the server instead of parsing and reconstructing paths.

## 4. Creating Relative Links with Spring HATEOAS

Spring HATEOAS represents links using the `Link` class. When you already have a relative href, you can create a link directly with `Link.of(...)`.

### 4.1. Creating Root-Relative Links

~~~java
Link self = Link.of("/orders/42").withSelfRel();

Link collection = Link.of("/orders")
    .withRel("orders");

Link customer = Link.of("/customers/8")
    .withRel("customer");
~~~

The hrefs remain in root-relative form. When serialized to HAL, the server can return:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "orders": {
      "href": "/orders"
    },
    "customer": {
      "href": "/customers/8"
    }
  }
}
~~~

The client will resolve the hrefs against the representation's base URI. If the API lives under a context path, ensure the root-relative href includes the proper public path prefix.

### 4.2. Creating Path-Relative Links

You can create a link without a leading slash:

~~~java
Link sibling = Link.of("43").withRel("next");
~~~

If the current representation was retrieved from:

~~~text
https://api.example.com/api/orders/42
~~~

then the client resolves href `43` to:

~~~text
https://api.example.com/api/orders/43
~~~

This approach is useful when member resources share the same collection path. However, it depends on the representation's base URI. If the current URI or deployment layout changes, the resolved result may change as well.

### 4.3. Creating Query-Relative Links

Example of a link to the next page:

~~~java
Link next = Link.of("?status=OPEN&page=2&size=20")
    .withRel("next");
~~~

This is a relative link containing only a query. It replaces the current query when resolved by the client. The server must preserve all required filters and sorting in the href.

If the endpoint uses complex query parameters, avoid manual string concatenation. Use a builder to encode values and construct queries consistently.

## 5. Building Relative URIs with UriComponentsBuilder

Spring Framework provides `UriComponentsBuilder` to build URIs component by component. When starting with `fromPath(...)`, the result can remain a relative URI because no scheme or host is set.

Example of building a root-relative href:

~~~java
String href = UriComponentsBuilder
    .fromPath("/orders/{id}")
    .queryParam("view", "summary")
    .encode()
    .buildAndExpand(orderId)
    .toUriString();

Link self = Link.of(href).withSelfRel();
~~~

The result has the form:

~~~text
/orders/42?view=summary
~~~

You can build a query link without string concatenation:

~~~java
String nextHref = UriComponentsBuilder
    .fromPath("/orders")
    .queryParam("status", status)
    .queryParam("page", nextPage)
    .queryParam("size", pageSize)
    .queryParam("sort", "createdAt,desc")
    .encode()
    .build()
    .toUriString();

Link next = Link.of(nextHref).withRel("next");
~~~

When using `fromPath`, no scheme or host is added automatically. This is appropriate when the contract calls for a path reference. If an absolute URI is needed, supply a scheme and authority or use a request-based link builder.

Imports:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.web.util.UriComponentsBuilder;
~~~

### 5.1. Encoding Paths and Query Parameters

Do not concatenate user input directly into a URI:

~~~java
// Avoid uncontrolled string concatenation
String href = "/orders?customer=" + customerName;
~~~

If the customer name contains spaces, `&`, `#`, or special characters, the URI may be parsed incorrectly. Use a builder:

~~~java
String href = UriComponentsBuilder
    .fromPath("/orders")
    .queryParam("customer", customerName)
    .encode()
    .build()
    .toUriString();
~~~

The builder encodes each URI component according to its role. Do not encode the entire URI after assembling it, as doing so can encode structural delimiters like `/`, `?`, and `&`.

### 5.2. Building Path-Relative URIs

If the contract requires a path-relative href, use `fromPath` without a leading slash:

~~~java
String href = UriComponentsBuilder
    .fromPath("43")
    .queryParam("view", "summary")
    .encode()
    .build()
    .toUriString();

Link next = Link.of(href).withRel("next");
~~~

Result:

~~~text
43?view=summary
~~~

Choose this form only when the representation's base URI is controlled and the resolution rules have been tested. Root-relative links are generally easier to read, though you must account for context paths at deployment time.

## 6. Relative Links vs. Links Generated from Controller Mappings

Spring HATEOAS can generate links based on Spring MVC mappings:

~~~java
Link self = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();
~~~

Main imports for the link builder:

~~~java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

This approach keeps URIs aligned with controller mappings and avoids duplicating paths. Inside an MVC request, the link builder typically uses the current request information to construct a full URI, including the scheme, host, and context path observed by the application. The exact result depends on the request and the application's proxy/header configuration.

By contrast:

~~~java
Link self = Link.of("/orders/" + orderId).withSelfRel();
~~~

creates a root-relative href matching the provided string. It does not automatically add a scheme, host, or context path.

| Creation Method | Characteristics | When Appropriate |
|---|---|---|
| `Link.of("/orders/42")` | Keeps href root-relative | Contract expects a path from root |
| `Link.of("42")` | Keeps href path-relative | Target is relative to current URI |
| `UriComponentsBuilder.fromPath(...)` | Builds path/query without requiring a host | Creating relative hrefs with queries |
| `linkTo(methodOn(...))` | Generates URI from MVC mapping and request | Want links coupled to controller mappings |

Do not switch all links to relative just to deploy across multiple domains. Decide on the URI format based on the client contract, context paths, proxies, and the client's ability to determine the base URI.

## 7. Context Paths and Reverse Proxies

An application may be deployed across multiple environments:

~~~text
Local:       http://localhost:8080/orders
Staging:     https://staging.example.com/api/orders
Production:  https://api.example.com/v2/orders
~~~

If a link is hardcoded as:

~~~text
https://staging.example.com/api/orders/42
~~~

then the link may break in production. Relative URIs can help avoid hardcoding domains and schemes.

However, a root-relative link:

~~~text
/orders/42
~~~

still does not automatically preserve `/api` or `/v2`. If the API is exposed under a context path, the href must reflect the public path or be resolved against an appropriately structured base URI.

### 7.1. Choosing Root-Relative or Path-Relative?

Root-relative works well when the API has a stable root path and either the client preserves the context path from the base URI or generated hrefs include the full context path.

Path-relative can preserve the deployment path when the link is resolved from a current URI within the same collection path. However, it is sensitive to the current resource's URI, trailing slashes, and how the client selects the base URI.

A practical guideline for choosing:

- Use an absolute URI if the client needs a target independent of the base URI or the resource resides on another host.
- Use root-relative if you want a fixed path from the root of the current host.
- Use path-relative when the path relationship between source and target resources is a stable part of the contract.
- Use query-relative when moving to another variant of the same path and the server already preserves all filters/sorting.

### 7.2. Forwarded Headers When Generating Absolute URIs

When an application runs behind a reverse proxy, internal requests may carry a different host or scheme than the public URL. If `linkTo(...)` builds an absolute URI from the request without the application properly handling forwarded headers, links may point to internal addresses.

If you want absolute links, configure the application and proxy to handle headers such as `Forwarded` or `X-Forwarded-Host`, `X-Forwarded-Proto`, and corresponding prefixes reliably. Only trust these headers from controlled proxies. If using relative hrefs, still verify the context path and base URI that clients will use.

### 7.3. Avoiding Unintended Cross-Host Links

A root-relative link such as `/orders/42` preserves the authority of the base URI. An absolute URI or network-path reference can send the client to a different host.

When clients follow links automatically, enforce appropriate policies on allowed hosts, schemes, authentication, and credential forwarding. Do not send sensitive tokens or cookies to another host just because a link appeared in a response.

## 8. Integrating Relative Links into EntityModel

Suppose a controller returns an order representation:

~~~java
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

You can create an `EntityModel` with relative links:

~~~java
@GetMapping("/{id}")
public EntityModel<OrderRepresentation> one(@PathVariable UUID id) {
    Order order = service.getRequired(id);

    OrderRepresentation content = new OrderRepresentation(
        order.getId(),
        order.getStatus().name(),
        order.getTotal()
    );

    Link self = Link.of(
        UriComponentsBuilder.fromPath("/orders/{id}")
            .encode()
            .buildAndExpand(id)
            .toUriString()
    ).withSelfRel();

    Link collection = Link.of("/orders")
        .withRel("orders");

    return EntityModel.of(content, self, collection);
}
~~~

These links remain root-relative. If the API is deployed under context path `/api`, ensure the public path includes the context path, such as `/api/orders/{id}`, or choose a relative-path strategy based on a controlled base URI.

Related imports in the example:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.util.UriComponentsBuilder;
~~~

In a real application, you can move link creation into an assembler so every endpoint produces order representations using the same rules.

### 8.1. Collections with a Relative Next Link

A paginated collection can emit a query-relative `next` link:

~~~java
Link next = Link.of(
    UriComponentsBuilder.fromPath("/orders")
        .queryParam("status", status)
        .queryParam("page", nextPage)
        .queryParam("size", pageSize)
        .encode()
        .build()
        .toUriString()
).withRel(IanaLinkRelations.NEXT);
~~~

Standard relation import:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
~~~

If using `PagedResourcesAssembler`, Spring Data Web typically generates pagination links from the current request. When building links manually, preserve filters, sorting, and meaningful parameters within the same collection.

### 8.2. Do Not Assume Href Is Absolute

A well-behaved hypermedia client should handle both absolute and relative links. Clients should not assume `href` always starts with `https://`, nor should they concatenate a base URI as a raw string.

Example in Java:

~~~java
URI base = URI.create(responseUri);
URI target = base.resolve(link.getHref());
~~~

This follows URI resolution rules. Checking the scheme and host after resolving still depends on the client's security policy.

## 9. Testing Relative URIs

Tests should verify both the serialized `href` string and the target URI after resolving against the appropriate base URI.

### 9.1. Testing Href Values in HAL

Example of an endpoint returning a root-relative link:

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    OrderService service;

    @Test
    void returnsRootRelativeSelfLink() throws Exception {
        UUID id = UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        given(service.getRequired(id)).willReturn(order(id));

        mvc.perform(get("/orders/{id}", id)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href")
                .value("/orders/" + id));
    }
}
~~~

Fixture `order(id)` is the application's test data. The example assumes the controller creates links using `Link.of(...)`; if using `linkTo(methodOn(...))`, the href may be an absolute URI based on the request.

Common imports:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

### 9.2. Testing URI Resolution

You can test how a relative URI resolves separately:

~~~java
@Test
void resolvesPathRelativeLinkAgainstRepresentationUri() {
    URI base = URI.create(
        "https://api.example.com/api/orders/42"
    );

    URI target = base.resolve("43");

    assertEquals(
        URI.create("https://api.example.com/api/orders/43"),
        target
    );
}
~~~

With a root-relative href:

~~~java
URI target = base.resolve("/orders/43");

assertEquals(
    URI.create("https://api.example.com/orders/43"),
    target
);
~~~

This test helps catch bugs where the context path is lost due to a leading slash.

Imports for the URI resolution example:

~~~java
import java.net.URI;

import static org.junit.jupiter.api.Assertions.assertEquals;
~~~

### 9.3. Testing Context Paths and Proxies

If the application is deployed under a context path or reverse proxy, add integration tests with the corresponding configuration. Verify:

- Do relative hrefs preserve the proper public path prefix?
- Do absolute links have the accurate public scheme, host, and port?
- Are filter/sort query parameters preserved when following the `next` link?
- Does the client resolve hrefs against the response URI?
- Do links to other hosts avoid receiving credentials outside allowed policy?

MockMvc can test serialization inside an MVC application, but it does not replace proxy or gateway testing in the deployment environment.

## 10. Common Pitfalls When Using Relative URIs

| Pitfall | Consequence | Fix |
|---|---|---|
| Confusing `/orders/42` with `orders/42` | URI resolves to a different path | Explicitly choose root-relative vs. path-relative |
| Forgetting the base URI | Client cannot determine full target | Resolve href against the representation URI |
| Using root-relative when API has a context path | Link drops `/api` or `/v2` | Include context path in href or choose an appropriate path-relative form |
| Concatenating URIs as strings | Queries and special characters break | Use `UriComponentsBuilder` |
| Using query-relative without preserving filters | Client switches to a different result set | Keep filters and sorting in the href |
| Treating a URI template as a relative URI | Variables expanded in wrong order or step | Separate template expansion and URI resolution |
| Assuming `linkTo` always produces root-relative | Href may be an absolute URI | Check behavior based on request and configuration |
| Trusting forwarded headers from any source | Can generate absolute links with forged hosts | Only trust headers from controlled proxies |
| Assuming relative links always stay on the same host after resolve | Network-path or absolute references can switch hosts | Validate scheme and authority when needed |

## 11. Workflow for Designing Relative Links

When deciding to use a relative URI for a link, follow this sequence:

1. Identify the URI of the representation containing the link and the base URI the client will use.
2. Choose the reference type: root-relative, path-relative, query-relative, or absolute URI.
3. Verify resolution results when a context path and trailing slash are present.
4. Use `Link.of(...)` to keep relative hrefs or `UriComponentsBuilder.fromPath(...)` to build paths/queries.
5. Use `linkTo(methodOn(...))` when you want links generated from Spring MVC mappings and the current request.
6. Preserve filters, sorting, and required parameters in pagination links.
7. Validate the URI after resolving and apply appropriate host/scheme policies.
8. Test HAL serialization, base URI resolution, context paths, and reverse proxies.

## 12. Conclusion

Relative URIs allow hypermedia representations to reference resources without repeating the scheme and authority. However, an href only identifies a target when resolved against a base URI. Root-relative references start from the host root, path-relative references depend on the current path, and query-relative references replace the query on the same path.

In Spring HATEOAS, `Link.of(...)` can preserve relative hrefs; `UriComponentsBuilder.fromPath(...)` helps construct encoded paths and queries; and `linkTo(methodOn(...))` generates links based on Spring MVC mappings and request context. By choosing the right URI form, checking context paths, and keeping resolution rules clear, an API can publish flexible links across multiple deployment environments while clients continue to navigate reliably.

## References

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI references, base URIs, and resolution algorithm.
- [Spring HATEOAS Reference](https://docs.spring.io/spring-hateoas/docs/current/reference/html/): link creation, link builders, and Spring MVC integration.
- [Spring Framework — UriComponentsBuilder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/UriComponentsBuilder.html): building and encoding URI components.
- [Java URI API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): `resolve` and handling URI references.
