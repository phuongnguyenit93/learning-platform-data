# Self Links and Canonical URLs

In a REST API, a **self link** is a link with the `self` relation pointing to the resource currently being represented. It tells the client the URI it can use to reference the resource again. With Spring HATEOAS, a self link is usually created via the `withSelfRel()` method based on controller mappings.

A **canonical URL** is the preferred URI for identifying or accessing a resource when that resource has multiple equivalent URIs, such as aliases, legacy paths, or multiple routing options. In hypermedia, you can publish this preferred URI using the standard `canonical` relation. The self link and canonical link may point to the same URI, yet they answer two different questions: `self` identifies the current resource; `canonical` indicates which URI is considered the standard version when alternative URIs exist.

In Spring HATEOAS, both links are represented with `Link` and `LinkRelation`. When serialized to HAL JSON, the relation becomes a key inside `_links`. This lesson explains how to choose and generate self links, when to publish canonical URLs, how to handle aliases and redirects, and how to test the hypermedia contract.

After completing this lesson, you will be able to:

- Explain the meaning of the `self` and `canonical` relations.
- Distinguish the current request URI from a resource's canonical URI.
- Create self links using `linkTo`, `methodOn`, and `withSelfRel()`.
- Publish canonical links using `IanaLinkRelations.CANONICAL`.
- Design aliases, redirects, and stable URIs for resources.
- Test self links and canonical links in HAL JSON.

## What is a self link?

A self link is a link with the `self` relation pointing to the resource that the response describes. It is one of the foundational hypermedia links because it gives the client the URI to re-access the current resource.

Example response for an order:

~~~json
{
  "id": 42,
  "description": "Mechanical keyboard",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    }
  }
}
~~~

In this example, `self` is the relation and `href` is the order's URI. Clients can follow this link to reload the latest representation or reference the resource in an interaction flow.

A self link is not a domain data field like `id` or `status`. It belongs to the hypermedia section of the representation. Including a self link frees clients from manually concatenating `/orders/` with an ID to build the URI.

### Creating a self link in Spring HATEOAS

Spring HATEOAS provides `WebMvcLinkBuilder` to build links from controller mappings. The common pattern combines `linkTo`, `methodOn`, and `withSelfRel()`:

~~~java
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderResponse> toModel(OrderResponse order) {
    return EntityModel.of(order,
        linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel());
}
~~~

Here:

- `methodOn(OrderController.class).one(order.id())` creates a simulated call so Spring HATEOAS can inspect the method's mapping and arguments.
- `linkTo(...)` builds the URI from that mapping.
- `withSelfRel()` attaches the standard `self` relation to the link.

`methodOn` does not send an HTTP request and does not execute controller business logic like a real API invocation. It supplies method metadata so the link builder can derive the URI.

If the controller mapping changes, links generated from the mapping automatically follow the new path. This reduces errors caused by duplicating URL strings in multiple places.

### Self links on items and collections

Self links can appear at multiple levels:

- `EntityModel<T>` typically carries a self link to the item.
- `CollectionModel<T>` typically carries a self link to the collection.
- `PagedModel<T>` carries a self link to the current page, including the relevant pagination parameters.

Example of an order collection:

~~~java
CollectionModel<EntityModel<OrderResponse>> all() {
    List<EntityModel<OrderResponse>> items = orderService.findAll().stream()
        .map(order -> EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel()))
        .toList();

    return CollectionModel.of(items,
        linkTo(methodOn(OrderController.class).all()).withSelfRel());
}
~~~

The collection's `self` link points to the list endpoint; each item's `self` link points to its corresponding detail endpoint. Clients must read the right level so they do not confuse the collection URI with an individual item URI.

## What is a canonical URL?

A single resource can be accessible via multiple URIs. This can happen when:

- The API exposes a friendly alias such as `/customers/me` alongside `/customers/42`.
- A legacy path remains supported after an API restructuring.
- A resource has both a nested URI and a standalone URI.
- The system exposes multiple equivalent hosts or routes through a gateway.
- Content has differing URLs due to parameters that do not alter the resource's identity.

A canonical URL is the URI published as the preferred address among equivalent URIs. The IANA `canonical` relation is used to indicate the preferred version or URI of a resource.

For example, the current customer may be accessible via the `/customers/me` alias, while the customer's canonical URI is `/customers/42`:

~~~json
{
  "id": 42,
  "name": "An Nguyen",
  "_links": {
    "self": {
      "href": "https://api.example.com/customers/me"
    },
    "canonical": {
      "href": "https://api.example.com/customers/42"
    }
  }
}
~~~

Here:

- `self` reflects the URI currently used to access this representation.
- `canonical` publishes the stable URI chosen as the resource's canonical address.

This is a valid design when an API wants to retain an alias while still informing clients of the canonical URI. If an alias is unnecessary, the API can redirect to the canonical URI instead of maintaining two long-lived addresses.

## Distinguishing self links and canonical links

These two relations can point to the same URI, yet their semantics are different:

| Aspect | self | canonical |
| --- | --- | --- |
| Meaning | Reference URI for the resource currently represented | Preferred URI when multiple equivalent URIs exist |
| Purpose | Tells the client where the current resource lives | Tells the client the resource's canonical address |
| Is it required? | Commonly published in resource representations | API-dependent; useful when aliases or alternate URIs exist |
| Can they point to the same URI? | Yes | Yes |
| Example | /customers/me | /customers/42 |

If a resource has only one stable URI, a self link is usually sufficient. There is no need to add an identical `canonical` link merely to increase the link count. `canonical` is most meaningful when the API genuinely wants to advertise one preferred URI among multiple URIs that reach the same resource.

### Canonical is not a redirect

A canonical link is purely hypermedia metadata about the preferred URI. It does not automatically forward requests, force clients to follow it, or replace HTTP redirect mechanisms.

If the API wants all requests to an alias forwarded to the canonical URI, the server can return a redirect such as `301 Moved Permanently` or `308 Permanent Redirect` depending on semantics and method preservation requirements. If the API wants to keep serving the alias while hinting at the canonical URI, it can return a normal response with the `canonical` relation.

These two strategies have different impacts on clients and caches. Choose a clear policy and avoid both redirecting and advertising an alias as though it were a permanent address if that confuses API consumers.

### Canonical in APIs vs. canonical for web pages

The `canonical` relation is also used in HTML or HTTP `Link` headers to designate the preferred version of a web resource. In REST APIs, the core meaning remains publishing the canonical URI. However, API clients can use the relation for navigation or storing references; do not assume every client handles it the same way a search crawler does.

`canonical` is not a versioning mechanism. If `/v1/customers/42` and `/v2/customers/42` represent two different API contracts, selecting the default version should be governed by a versioning policy. Do not use `canonical` to paper over incompatible differences between versions.

## Publishing a canonical link with Spring HATEOAS

Spring HATEOAS provides the `IanaLinkRelations.CANONICAL` constant to create the standard relation:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link canonical = Link.of("/customers/42")
    .withRel(IanaLinkRelations.CANONICAL);
~~~

You can use the link builder to create the canonical URI from controller mappings:

~~~java
Link canonical = linkTo(methodOn(CustomerController.class)
    .one(customer.id()))
    .withRel(IanaLinkRelations.CANONICAL);
~~~

In practice, the canonical link should be generated from a stable identification rule. If the same resource has multiple aliases, every alias should publish the same canonical URI so clients observe consistent behavior.

## Example: alias and canonical URL for the current customer

Suppose an API supports two endpoints:

- `/customers/me`: retrieves the customer tied to the authenticated identity.
- `/customers/{id}`: retrieves a customer by public identifier.

The `/customers/me` endpoint is a convenient alias. The resource's canonical URI remains `/customers/{id}`.

DTO and service:

~~~java
import java.util.Optional;

public record CustomerResponse(Long id, String name) {}

public interface CustomerService {
    CustomerResponse findCurrent(String username);
    Optional<CustomerResponse> findById(Long id);
}
~~~

The controller can return a self link pointing to the current alias and a canonical link pointing to the ID-based URI:

~~~java
import java.security.Principal;
import java.util.Optional;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/customers")
class CustomerController {

    private final CustomerService customerService;

    CustomerController(CustomerService customerService) {
        this.customerService = customerService;
    }

    @GetMapping("/me")
    EntityModel<CustomerResponse> current(Principal principal) {
        CustomerResponse customer =
            customerService.findCurrent(principal.getName());

        return EntityModel.of(customer,
            linkTo(methodOn(CustomerController.class).current(null))
                .withSelfRel(),
            linkTo(methodOn(CustomerController.class).one(customer.id()))
                .withRel(IanaLinkRelations.CANONICAL));
    }

    @GetMapping("/{id}")
    EntityModel<CustomerResponse> one(@PathVariable Long id) {
        CustomerResponse customer = customerService.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        return EntityModel.of(customer,
            linkTo(methodOn(CustomerController.class).one(id)).withSelfRel());
    }
}
~~~

This example assumes the service has verified the current identity and returns an appropriate DTO. `current(null)` is a simulated invocation for link creation; the `Principal` parameter does not participate in the URI. Under some configurations, you can use another builder method to construct a link to an endpoint without URI parameters; what matters is generating the link from mappings instead of manual string concatenation.

The HAL response from `/customers/me` might look like this:

~~~json
{
  "id": 42,
  "name": "An Nguyen",
  "_links": {
    "self": {
      "href": "https://api.example.com/customers/me"
    },
    "canonical": {
      "href": "https://api.example.com/customers/42"
    }
  }
}
~~~

Clients can keep using the `self` link to call the alias again, or use the `canonical` link when they need to store the resource's canonical URI. The ID-based endpoint also publishes a `self` link to its canonical URI.

In production code, if calling `current(null)` does not fit your controller signature or parameter configuration, use a builder approach suited to your mapping or build the link from a method that does not depend on `Principal`. Never pass user credentials into a URI.

## Designing stable canonical URIs

A canonical URL is only helpful if it is truly stable. Choose identifiers that do not depend on mutable attributes such as display name, email, or status.

~~~text
Unstable:    /customers/an-nguyen
More stable: /customers/42
Or:          /customers/8f2c6d80-6c6d-4a22-9c4d-7d4d20a0d101
~~~

Key principles:

- Use public IDs with a stable lifecycle.
- Do not let canonical URIs depend on display names or mutable personal details.
- Maintain consistent casing, hyphens, trailing slashes, and encoding.
- Determine the external host, scheme, and prefix when running behind a reverse proxy or API gateway.
- If the URI structure changes, publish the new canonical URI and keep aliases/redirects per compatibility policy.
- Never reuse an old URI for a different resource if clients might still hold old references.

### Absolute URIs and reverse proxies

A self or canonical link can be a relative or absolute URI depending on the API contract and configuration. An absolute URI includes scheme, host, and path; a relative URI can be resolved by clients against the response's base URI.

In production environments, the application often runs behind a reverse proxy. If Spring does not recognize forwarded headers properly, generated links may contain an internal host, internal port, or `http` scheme instead of the public HTTPS address.

Configure forwarded headers and trusted proxies for your deployment environment. Use link builders to obtain the URI from the request context; never blindly trust `Host` or forwarded headers sent arbitrarily by clients unless the infrastructure validates them.

## Canonical URLs and representation variants

A single resource can have multiple representations depending on media type, language, or presentation parameters. Distinguish between:

- Multiple URIs pointing to the same resource.
- A single URI serving multiple representations via content negotiation.
- Different resources that hold similar data.

If the same URI returns JSON or XML based on the `Accept` header, the self link can still point to that URI; the response `Content-Type` indicates the current representation. If the API publishes an alternate URI for a different format, the `alternate` relation may be more appropriate than `canonical`.

Example:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/42",
      "type": "application/hal+json"
    },
    "alternate": {
      "href": "/orders/42.xml",
      "type": "application/xml"
    }
  }
}
~~~

Avoid marking every variant with `canonical` just because they describe the same underlying data. `canonical` states which URI is preferred; `alternate` indicates an alternative representation or resource.

### Query parameters and canonical policy

Query parameters can alter the semantics of the requested resource. For example, `/orders?page=0&size=20` and `/orders?page=1&size=20` are two different pages of the same collection. Each page's self link must preserve the current `page` and `size`.

Conversely, tracking parameters that do not change content, such as certain analytics parameters, may not belong in a canonical URI if the API policy treats them as auxiliary. Do not strip query parameters mechanically: filter, sort, page, locale, or any parameter affecting the representation can be an essential part of the current URI.

## Self links, canonical links, and API evolution

Self links ensure clients always know the URI of the resource in the current response. Canonical links let an API advertise the canonical URI when multiple routes represent one resource. Combining both relations can support route restructuring while keeping clients working.

For example, an API can keep `/customers/me` for convenience while the canonical URI remains `/customers/42`. Later, the API can retire the alias and return redirects to the canonical URI. Clients designed to read the `canonical` link can update their references per the contract.

When changing URIs:

1. Define the new canonical URI and resource semantics.
2. Publish the new `canonical` link in alias or transition responses.
3. Maintain the old URI via alias or redirect during an appropriate migration window.
4. Test links from known entry points and clients.
5. Retire the alias only when the compatibility policy permits.

Canonical links do not replace versioning or breaking-change management. If the response schema or semantics change incompatibly, you need a dedicated API versioning strategy.

## Security when publishing self and canonical links

Self links and canonical links are public URIs in the response. Do not treat a client's lack of knowledge of a URI as a security layer.

- Always authenticate and authorize every request on the server.
- Never place tokens, passwords, or sensitive data in URIs.
- Never expose canonical URIs across tenant boundaries or access privileges.
- Ensure the `/me` alias resolves strictly from the authenticated principal, never accepting another user's ID from the client.
- Avoid using canonical links in ways that accidentally leak internal identifiers or admin routes.

If the same resource has tenant-specific URIs, determine the canonical URI within the proper tenant scope and check permissions before building the response.

## Testing self links and canonical links

Tests must verify both the relations and target URIs. On a standard endpoint, the self link typically points to the item. On an alias endpoint, the self link may point to the alias while the canonical link points to the canonical URI.

Example with Spring MVC Test:

~~~java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CustomerControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void currentCustomerExposesSelfAndCanonicalLinks() throws Exception {
        mockMvc.perform(get("/customers/me")
                .principal(() -> "customer-user")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/customers/me")))
            .andExpect(jsonPath("$._links.canonical.href")
                .value(endsWith("/customers/42")));
    }
}
~~~

This test assumes test configuration authenticates the `customer-user` principal and test data maps it to customer ID `42`. If host or prefix varies by environment, assert the path portion or parse the URI rather than hardcoding the full host.

Additional tests to include:

1. Standard endpoint `/customers/42` has a self link pointing to the resource itself.
2. Alias endpoint `/customers/me` publishes a canonical link pointing to the canonical URI.
3. Both the alias and canonical URI return the same resource within appropriate permission boundaries.
4. Redirects behave properly if the API chooses to redirect aliases.
5. Meaningful query parameters are preserved in collection or page self links.
6. Absolute links use the right scheme, host, and prefix behind a reverse proxy.
7. Unauthorized users cannot access resources by altering the URI.

## Common pitfalls

**Assuming `self` and `canonical` are always identical.** They may point to the same URI, yet `self` identifies the current resource whereas `canonical` designates the preferred URI among multiple equivalents.

**Assuming a `canonical` link redirects requests automatically.** `canonical` only advertises the preferred URI. To redirect, the server must return an appropriate redirect status.

**Building links by string concatenation.** This breaks easily when mappings, path variables, context paths, or proxies change. Use `linkTo`, `methodOn`, and URI builders.

**Using names or emails as canonical IDs.** Those attributes can change or contain personal data. Use stable, suitably public identifiers instead.

**Dropping important query parameters from self links.** Filter, sort, and page parameters can alter results. The self link must refer to the exact current representation or query.

**Treating canonical as a security mechanism.** URIs can be shared or guessed. The server must still enforce access control on every request.

**Using canonical to solve versioning.** `canonical` does not replace a versioning policy and does not make incompatible schema changes safe.

## Conclusion

A self link tells clients the URI of the resource currently being represented. A canonical link publishes the preferred URI when a resource has multiple equivalent URIs. In Spring HATEOAS, use `withSelfRel()` for self links and `IanaLinkRelations.CANONICAL` for canonical links; build URIs from controller mappings to avoid relying on handwritten path strings.

When an API has only one stable URI, a self link is usually enough. When aliases or alternative routes exist, canonical links help clients recognize the standard address. Define redirect policies clearly, keep URIs stable, configure proxies properly, and test both relations and URIs so the hypermedia contract can evolve safely.
