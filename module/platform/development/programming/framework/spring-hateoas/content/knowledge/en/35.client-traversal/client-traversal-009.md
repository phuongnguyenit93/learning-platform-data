# Clients and URI Changes

## Objectives

After this lesson, you will be able to explain why resource URIs can change as an API evolves, build clients that navigate via hypermedia links instead of constructing URLs from internal structure, use relations to discover subsequent resources, handle legacy URIs with redirects, and execute phased migrations. You will also be able to use Spring HATEOAS Traverson to traverse APIs and test behavior when URIs change.

## 1. Why Can URIs Change?

A URI often reflects how the server organizes and exposes resources at a given point in time. As a system evolves, that structure can change for many reasons:

- Reorganizing the API under a new base path, such as from `/orders` to `/api/orders`.
- Moving a service to a different hostname or gateway.
- Changing route structures after extracting a module into a microservice.
- Changing identifier formats, such as from integers to UUIDs.
- Merging two legacy endpoints into a single collection resource.
- Migrating the API to a new version or media type.

Suppose the first version of an API returns:

```json
{
  "id": "42",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "https://api.example.com/v1/orders/42"
    },
    "collection": {
      "href": "https://api.example.com/v1/orders"
    }
  }
}
```

After reorganizing routes, the resource may be published at a new URI:

```json
{
  "id": "42",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "collection": {
      "href": "https://api.example.com/api/orders"
    }
  }
}
```

The data and relation semantics remain the same; the target URI has changed. When the client obtains URIs from link relations, the server can update the href without requiring the client to know the new route.

## 2. Hypermedia Reduces Coupling to URI Structure

A client tightly coupled to URIs typically builds paths manually:

```java
URI orderUri = URI.create(
        apiBaseUrl + "/v1/orders/" + orderId
);
```

This approach forces the client to know:

- The current base path.
- The collection name.
- How IDs are formatted.
- The item URI structure.
- Rules for appending query parameters or API versions.

When the server changes `/v1/orders/{id}` to `/api/orders/{id}`, the client must update code or configuration everywhere URLs are constructed.

With hypermedia, the client starts from a known entry point, reads the representation, looks up links by relation, and follows the href provided by the server:

```mermaid
flowchart TD
    A[Configured API entry point] --> B[Read orders relation]
    B --> C[GET collection URI from href]
    C --> D[Read item self relation]
    D --> E[GET item URI from href]
    E --> F[Read next relation or affordance]
```

The client still needs to know the entry point, media type, and the relation semantics it relies on. However, once inside the API, the client does not need to infer paths for individual resources.

This is a meaningful reduction in coupling: the server can change resource URIs as long as representations continue publishing meaningful relations and the updated links point to valid targets.

## 3. Relations Remain Stable While Hrefs Can Change

Within a link, two components serve different roles:

| Component | Role | Example |
|---|---|---|
| Relation | Describes the meaning of the relationship | `self`, `orders`, `next` |
| Href | Concrete URI of the target resource | `/api/orders/42` |

A relation is the vocabulary the client uses to understand the link. An href is the current address of the target.

Example before migration:

```json
{
  "_links": {
    "self": {
      "href": "/v1/orders/42"
    },
    "collection": {
      "href": "/v1/orders"
    }
  }
}
```

After migration:

```json
{
  "_links": {
    "self": {
      "href": "/api/orders/42"
    },
    "collection": {
      "href": "/api/orders"
    }
  }
}
```

The client continues looking up the `self` or `collection` relation; it does not need to know which controller or route produced the href.

Do not change a relation just because a URI changed. If the semantics of the relationship stay the same, keep the relation stable. Conversely, if a target carries a different meaning, do not reuse an old relation merely to avoid changing clients.

## 4. Clients Need a Stable Entry Point

Hypermedia does not eliminate all client-side configuration. The client still needs to know a starting URI, for example:

```properties
api.entry-point=https://api.example.com/
```

From the entry point, the client reads the API root:

```http
GET / HTTP/1.1
Host: api.example.com
Accept: application/hal+json
```

The response can publish collections:

```json
{
  "_links": {
    "orders": {
      "href": "https://api.example.com/api/orders"
    }
  }
}
```

The client follows the `orders` relation to reach the collection. If the collection later moves to `/commerce/orders`, the server only needs to publish the new href at the entry point or related representation.

Therefore, the entry point is a bootstrap address that must be maintained or distributed via configuration, DNS, service discovery, or an appropriate deployment mechanism. Do not confuse discoverability after the entry point with the client not needing an initial address.

An API can keep a stable base path like `/` or `/api` while changing routes behind it. Whichever approach is chosen, publish links from the entry point so clients have a clear starting path.

## 5. Traversing an API with Spring HATEOAS Traverson

Spring HATEOAS provides `Traverson` so Java clients can traverse an API via a chain of relations. Instead of constructing URLs at every step, the client declares the relations to follow.

Suppose the API root publishes the `orders` relation; the collection publishes the `search` relation; and the search resource publishes the `byStatus` relation:

```java
import java.net.URI;
import java.util.Map;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

Traverson traverson = new Traverson(
        URI.create("https://api.example.com/"),
        MediaTypes.HAL_JSON
);

Map<String, Object> parameters = Map.of(
        "status", "PAID"
);

CollectionModel<EntityModel<Order>> orders = traverson
        .follow("orders", "search", "byStatus")
        .withTemplateParameters(parameters)
        .toObject(new ParameterizedTypeReference<
                CollectionModel<EntityModel<Order>>>() {});
```

In this example:

1. `Traverson` starts from the API entry point and sends a request with `Accept: application/hal+json`.
2. `follow("orders")` finds the link with the `orders` relation in the API root.
3. `follow("search")` finds the search link in the collection.
4. `follow("byStatus")` finds the status query link.
5. `withTemplateParameters(...)` supplies values to expand the URI template if the link contains variables.
6. `toObject(...)` reads the final representation into the requested Java type.

Relation names and traversal steps must match the actual API. `Traverson` executes requests step by step, so a multi-relation traversal can issue multiple HTTP requests. If the client needs the final link rather than deserializing the body, it can use the builder API to retrieve the link or response entity as needed.

Relations are part of the contract that the client must understand. When the server changes URIs while continuing to publish these relations, the traversal chain does not need to know the new routes.

## 6. Following the self Link Instead of Building URIs from IDs

After receiving an order's representation, the client can retrieve the `self` link:

```java
import java.net.URI;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;

EntityModel<Order> order = /* representation read from HAL */;

URI selfUri = URI.create(
        order.getRequiredLink(IanaLinkRelations.SELF).getHref()
);
```

The client uses `selfUri` for subsequent operations. Do not replace it with:

```java
URI selfUri = URI.create(
        apiBaseUrl + "/orders/" + order.getContent().getId()
);
```

Concatenating URLs assumes the ID sits directly in the path and the route always has the form `/orders/{id}`. The server can switch to UUIDs, slugs, nested routes, or a gateway URI without changing the meaning of the `self` relation.

In Spring HATEOAS, `getRequiredLink(...)` is appropriate when the contract guarantees the relation must exist. If a link may be absent due to state or permissions, use `getLink(...)` and handle the missing-link case:

```java
order.getLink("cancel").ifPresent(link -> {
    URI cancelUri = URI.create(link.getHref());
    // Display or invoke the cancellation capability when the link is published.
});
```

Do not assume every item has the same set of links. A delivered order may not have a `cancel` link; an unprivileged user may not receive administrative action links.

## 7. Handling Server-Published URI Templates

Collection or search links can be URI templates:

```json
{
  "_links": {
    "search": {
      "href": "/orders{?status,from,to,page,size}",
      "templated": true
    }
  }
}
```

The client does not need to know how the server embeds query parameters into paths. It reads the template and supplies the published variables.

With Traverson:

```java
Map<String, Object> parameters = Map.of(
        "status", "PAID",
        "page", 0,
        "size", 20
);

CollectionModel<EntityModel<Order>> result = traverson
        .follow("orders", "search", "byStatus")
        .withTemplateParameters(parameters)
        .toObject(new ParameterizedTypeReference<
                CollectionModel<EntityModel<Order>>>() {});
```

Only pass variables supported by the template. Do not invent unpublished parameter names or assume every endpoint accepts `page`, `size`, and `sort`.

A URI template is not a ready-to-call endpoint. The client must expand the template with appropriate values before sending the request. If the template changes, the client can keep working as long as it uses the published metadata and understands the semantics of the variables.

## 8. Phased URI Migration

A safe URI migration typically requires time for both server and clients to transition.

**Phase 1 – Publish the New URIs**

The server deploys the new routes and updates links in the API root, collections, and item representations. Newer clients immediately start following the new hrefs. Old routes remain active during the transition period.

**Phase 2 – Keep Old Routes Working via Redirects**

When a client calls an old URI, the server returns a redirect to the new URI if both URIs genuinely represent the same resource or target according to the contract. The `Location` header carries the new URI.

**Phase 3 – Monitor and Migrate Clients**

Monitor access logs on old routes, update controlled clients, and announce deprecation deadlines. Hypermedia clients naturally pick up the new URIs from representations; legacy clients can continue using old routes during the compatibility window.

**Phase 4 – Retire Old Routes**

Only remove old routes after evaluating the compatibility window, remaining traffic, caches, and external bookmarks or integrations. If an old route cannot be kept, return an appropriate error and provide migration guidance instead of leaving clients with confusing failures.

Migration diagram:

```mermaid
flowchart TD
    A[Client calls API entry point] --> B[Server publishes new URI links]
    B --> C[New client follows new href]
    D[Legacy client calls old URI] --> E[Server redirects to new URI]
    C --> F[Monitor old URI traffic]
    E --> F
    F --> G{Any clients still relying on old URI?}
    G -->|Yes| F
    G -->|No, after support window| H[Retire old route]
```

Updating links and maintaining redirects serve two distinct groups of clients: clients discovering fresh links and clients still holding old URIs.

## 9. Choosing the Appropriate HTTP Redirect

The 3xx status codes have different semantics. When changing URIs, choose a status based on whether the change is temporary or permanent and whether the HTTP method must be preserved.

| Status | Meaning | Migration notes |
|---|---|---|
| `301 Moved Permanently` | URI has moved permanently | Clients are advised to use the new URI for future references; for POST, some clients may change the method to GET |
| `308 Permanent Redirect` | URI has moved permanently | Preserves the HTTP method during automatic redirects; suitable when method and body must be retained |
| `307 Temporary Redirect` | URI temporarily moved to another location | Preserves the method; clients continue using the old URI in future requests |
| `302 Found` | Temporary redirect with historical semantics | Do not assume all clients preserve the HTTP method |
| `303 See Other` | Redirects to another resource to retrieve a result | Subsequent request uses GET or HEAD per status semantics |

For GET requests to an old URI, `301` or `308` can generally be used for permanent migration. For state-changing requests such as POST or PATCH, pay close attention to method semantics. If you want a permanent redirect that preserves both the method and request body, `308` is defined for that purpose. If the move is only temporary and must preserve the method, use `307`.

Example response:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.com/api/orders/42
Cache-Control: max-age=3600
```

`Location` specifies the new URI. Choose caching policies carefully because permanent redirects can be cached; if the migration is still experimental, avoid emitting long cache lifetimes before confirming the new route is stable.

Redirects do not replace updating links inside representations. Hypermedia clients should receive the new href directly from the server, while redirects act as a compatibility layer for clients still using old URIs.

## 10. URI Changes Do Not Mean Relation Changes

When a route changes while the target keeps the same meaning, preserve the relation:

- `self` continues pointing to the current resource.
- `collection` continues pointing to the collection containing the resource.
- `next` continues pointing to the next page.
- `search` continues pointing to the search capability.

If the target changes meaning, evaluate a separate relation. Do not use the `customer` relation for an aggregated resource containing customer, invoices, and history simply because the new endpoint has a similar name.

Also distinguish URI changes from representation changes:

| Change | Does a hypermedia client adapt automatically? |
|---|---|
| Path changes while relation and media type stay the same | Usually yes, if the client follows hrefs |
| Hostname changes while the new link is valid and client is allowed to access that origin | Possibly, depending on network and authentication policies |
| Relation name changes | No, clients looking for the old relation will fail to find it |
| Incompatible media type or schema change | Not automatically |
| Relation semantics change | Unsafe even if the relation name stays the same |
| Optional link is removed | Client must handle the missing-link case |

Hypermedia reduces coupling to URIs, but it does not automatically guarantee compatibility when vocabularies, media types, schemas, or semantics change.

## 11. Stale URIs, Caching, and Stored Links

Clients may store representations or hrefs in caches, databases, logs, bookmarks, or job queues. When URIs change, stored references can become stale.

A well-behaved client should:

- Prefer fresh links from newly fetched representations.
- Have a refresh strategy when receiving 404 or 410 from a stored href.
- Not cache links longer than permitted by the API's caching policy.
- Not treat received URIs as permanent unless the API guarantees it.
- Follow redirects according to the client's security policy.
- Limit redirect hops and detect redirect loops.

The server should consider cache control headers both for responses containing links and for redirects. If the API updates hrefs while representations are cached for too long, clients may continue receiving old URIs even after the server deploys new routes.

For systems with long-running jobs, avoid storing a temporary URI and reusing it indefinitely. Store business IDs or reference keys together with the entry point, then re-discover the representation when needed. This works cleanly when the API provides a stable discovery path for that resource.

## 12. Cross-Origin Redirects and Credentials

A new URI may reside on a different hostname, such as moving from `api.example.com` to `orders.example.net`. Clients must handle cross-origin changes deliberately:

- Verify whether the new origin is on an allowed list.
- Do not forward `Authorization`, cookies, or sensitive information to untrusted origins.
- Update token audiences or authentication mechanisms if the new service requires it.
- Handle TLS and CORS policies appropriately in the client.
- Do not assume automatic redirects are safe for every HTTP method.

HTTP Semantics recommends that clients consider stripping sensitive headers during redirects, especially across origin boundaries. For unsafe requests, clients must pay attention to redirect status codes and body-resending behavior. Verify how your HTTP client library behaves rather than assuming all redirects are handled as expected.

## 13. Testing Clients When URIs Change

Migration tests should confirm two behaviors: new representations publish the new hrefs, and legacy URIs redirect properly.

Checking the new link in a HAL response:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(endsWith("/api/orders/" + orderId)));
```

Checking that the old route returns a permanent redirect:

```java
mockMvc.perform(get("/v1/orders/{id}", orderId))
    .andExpect(status().isPermanentRedirect())
    .andExpect(header().string(
            HttpHeaders.LOCATION,
            endsWith("/api/orders/" + orderId)
    ));
```

`isPermanentRedirect()` corresponds to HTTP 308 in MockMvc. If your migration uses 301, assert status 301 and check your client's method behavior separately.

Checking method-preserving redirects for write requests:

```java
mockMvc.perform(post("/v1/orders/{id}/cancel", orderId)
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "reason": "Customer request"
            }
            """))
    .andExpect(status().isPermanentRedirect())
    .andExpect(header().exists(HttpHeaders.LOCATION));
```

This test only verifies that the server returns 308 and `Location`. To prove the client actually resends the POST with its body to the new URI, run an integration test with your actual HTTP client and a test server receiving the target request.

Also verify:

1. The API root still provides the required entry point relations.
2. `self`, `collection`, `search`, and `next` links point to the new URIs.
3. Relation-based client traversal works after routes change.
4. Missing optional links are handled gracefully by the client.
5. Redirects do not form loops.
6. Cross-origin redirects do not leak credentials.
7. Caches do not retain stale links longer than the published compatibility window.

## 14. Common Mistakes

**Building URLs from a base path and ID.** The client becomes coupled to routes and ID formats. Follow the `self` link provided by the server.

**Changing server routes without updating links.** New clients still receive old URIs and are forced to rely on redirects. Update the API root and all related representations.

**Removing old URIs as soon as new routes work.** Legacy clients, bookmarks, or caches may still reference old URIs. Maintain redirects or an appropriate compatibility window.

**Using 301 for POST requests without considering method preservation.** Clients may switch POST to GET. Use 308 when a permanent redirect must preserve the method.

**Assuming HATEOAS automatically solves every breaking change.** Clients still depend on relations, media types, schemas, and semantics. Keep those parts of the contract compatible or version them deliberately.

**Keeping the old relation while replacing the target with a differently meaning resource.** Clients may perform unintended actions on the new target. Relations must accurately reflect semantics.

**Trusting cross-origin redirects without validation.** Credentials could be sent to untrusted hosts. Validate origins and handle sensitive headers carefully.

**Caching links indefinitely.** Clients may keep calling obsolete URIs. Apply cache policies and refresh when needed.

## 15. Design Principles

- Provide a clear API entry point for clients to start traversal.
- Use stable relations and let the server publish current hrefs.
- Do not assemble URIs from IDs, controller names, or route structures.
- Use the `self` link for discovered resources.
- Republish links in the API root, collections, and items when URIs change.
- Maintain legacy URIs with redirects during the compatibility phase whenever possible.
- Choose 301/308 or 307 based on permanence and method-preservation requirements.
- Test redirects, caching, and origin changes.
- Handle optional links that may be absent.
- Remember that relations, media types, schemas, and semantics must remain compatible.
- Use Traverson or an equivalent hypermedia client to test traversal across multiple URIs.

## Conclusion

A URI is a resource's address at a point in time; a relation describes the meaning of the link to that resource. Hypermedia clients should start from the entry point, look up links by relation, and follow server-published hrefs instead of assembling URLs manually. When URIs change, the server updates the new links and can preserve old URIs with redirects during the transition period. Spring HATEOAS Traverson helps Java clients navigate by relation. Hypermedia reduces coupling to URI structure, yet clients still must manage compatibility across relations, media types, schemas, caching, redirects, and security when origins change.

## References

- [Spring HATEOAS Reference – Client-side Support and Traverson](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client.traverson)
- [Spring HATEOAS API – Traverson](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.html)
- [Spring HATEOAS API – Traverson.TraversalBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.TraversalBuilder.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
- [RFC 9110 – HTTP Semantics, Redirection](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4)
