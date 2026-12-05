# Client Documentation

Clients integrating with a HATEOAS API need to understand how to start from the entry point, read representations, and follow relations advertised by the server to find the next resource or action. Client documentation must therefore describe how to use the API from the consumer's perspective: which requests to send, how to choose media types, how to discover links, how to handle affordances and errors, and compatibility rules as the API evolves.

With Spring HATEOAS, the server can build representations using `EntityModel`, `CollectionModel`, `RepresentationModel`, links, and affordances. Clients can use `Traverson`, `LinkDiscoverer`, or a standard HTTP client to follow relations. Documentation should guide stable communication rules while using realistic examples so integrators can verify navigation behavior.

This lesson belongs to the **HATEOAS Documentation** chapter in the **SPRING_HATEOAS** module, focusing on guiding clients to use a hypermedia API: discovering the entry point, choosing media types, following relations instead of building URLs, handling URI templates and affordances, traversing collections, handling errors, authentication, caching, versions/profiles, and building resilient clients.

After this lesson, you will be able to:

- Write API integration guides centered around client journeys.
- Start from the API root and discover resources via relations.
- Choose the proper `Accept` header and inspect response `Content-Type`.
- Use `Traverson` or `LinkDiscoverer` to navigate HAL.
- Handle URI templates without concatenating query strings manually.
- Read affordances/HAL-FORMS to learn action methods and inputs.
- Traverse collections, embedded resources, and pagination links.
- Handle Problem Details, authorization, retries, and cache validation.
- Design clients resilient to new fields, links, and profiles.
- Write integration tests protecting client navigation behavior.

## 1. How does client documentation differ from resource documentation?

Resource documentation describes a single resource: its fields, relations, affordances, and representations. Client documentation guides consumers through completing a goal using multiple resources and transitions.

For example, instead of merely listing the `Order` resource, a client guide can describe the journey:

1. Call the API root to obtain the `orders` relation.
2. Follow the `orders` link to fetch the order collection.
3. Select an embedded item and follow `self` to get the full representation.
4. Read `status` and advertised relations.
5. If the `cancel` relation is present, read the affordance or form template to submit a cancellation request.
6. Read the updated response to determine the new state and next actions.

Client documentation should answer "what must the consumer do next with this response?" instead of requiring clients to memorize internal route structures.

## 2. Starting from the entry point

Clients should be configured with an entry-point URI published by the API, for example:

```text
https://api.example.com/api
```

Initial request:

```http
GET /api HTTP/1.1
Accept: application/hal+json
Authorization: Bearer <access-token>
```

Example response:

```json
{
  "_links": {
    "self": { "href": "/api" },
    "orders": { "href": "/api/orders" },
    "customers": { "href": "/api/customers" },
    "profile": { "href": "/profiles/api" }
  }
}
```

The client locates the `orders` relation inside `_links` and uses the returned `href`. Documentation can mention the entry point for initial configuration, while subsequent steps follow links in responses.

Do not require clients to assemble `/api/orders`, `/api/orders/{id}`, or `/api/orders/{id}/cancellation` from a URL convention. When the server changes context paths, gateways, or routes, clients keep working as long as relation semantics and the link contract remain intact.

## 3. Describing a complete client journey

A helpful integration guide should describe a use case from start to finish. Example order creation and tracking flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    C->>A: GET API root
    A-->>C: HAL root + orders relation
    C->>A: GET link orders
    A-->>C: Collection + embedded order links
    C->>A: GET order self link
    A-->>C: Order + available affordances
    C->>A: POST cancel target (if offered)
    A-->>C: Updated order or Problem Details
```

Each step in documentation should include the request, an abbreviated response, the relation used, and the condition for moving to the next step. Add error branches or alternate state branches if the workflow can take multiple paths.

## 4. Choosing media types and content negotiation

The client sends `Accept` to tell the server the desired representation. The server returns `Content-Type` to confirm the actual format.

| Media type | When the client uses it | How to read |
|---|---|---|
| `application/hal+json` | Standard HAL resource | Read data fields, `_links`, and `_embedded`. |
| `application/prs.hal-forms+json` | Representation with form templates | Read `_links` and `_templates` to discover inputs/actions. |
| `application/problem+json` | Error response per RFC 9457 | Read `type`, `title`, `status`, `detail`, `instance`, and extension fields. |
| `application/json` | Plain JSON if supported by the API | Do not assume `_links` or `_embedded` exist. |

Example of a client requesting HAL:

```http
GET /api/orders/42 HTTP/1.1
Accept: application/hal+json
```

After receiving the response, the client must inspect `Content-Type` before selecting a parser. Failed requests may return `application/problem+json` even when the original request sent `Accept: application/hal+json`; API documentation should clarify how the server negotiates errors.

Do not parse every response into a fixed HAL DTO. Status and media type together determine how to read the body.

## 5. Following relations instead of building URLs

A relation identifies the meaning of a link; `href` is the current URI to access the target. The client looks up the needed relation and calls that URI.

Example response:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": { "href": "https://api.example.com/api/orders/42" },
    "customer": { "href": "https://api.example.com/api/customers/7" },
    "cancel": { "href": "https://api.example.com/api/orders/42/cancellation" }
  }
}
```

The client should look up `customer` or `cancel` by relation. Do not assume every order has `cancel`; the relation may be absent when the order has shipped or the principal lacks cancellation permission.

For standard relations, use semantics registered by IANA such as `self`, `next`, `prev`, `first`, `last`, or `collection`. For extension relations, documentation must provide the identifying URI or CURIE and explain semantics. Clients should not compare relations with arbitrary casing or shorten relation URIs themselves.

## 6. Resolving relative links and protecting origins

`href` may be an absolute URI or a relative URI reference. Clients must resolve relative URIs against the effective URI of the current response according to URI resolution rules, not against a working directory or guessed base URL.

For example, if a response was retrieved from `https://api.example.com/api/orders/42` and a link has `href: "../customers/7"`, the client resolves the link relative to the response URI:

```java
import java.net.URI;

URI responseUri = URI.create("https://api.example.com/api/orders/42");
URI customerUri = responseUri.resolve("../customers/7");
// https://api.example.com/api/customers/7
```

If the server returns a redirect, use the final response URI as the base when the HTTP library exposes it. When following links to a different origin, do not automatically forward bearer tokens, cookies, or credentials of the current API. Only send credentials to configured or explicitly allowlisted origins.

For server-side applications calling URIs supplied by another API, restrict allowed schemes, hosts, and ports to avoid turning links into unintended access paths to internal addresses. Links advertised by the server are external input; the client must still enforce its own trust policy.

## 7. Handling required and optional relations

Clients should distinguish contractually required relations from relations that only appear conditionally:

| Relation | Expectation | Client behavior |
|---|---|---|
| `self` on an item resource | Usually required | Missing relation means the response violates the item contract. |
| `orders` on API root | Required if the client workflow needs to browse orders | Report a contract error or use documented fallback. |
| `cancel` | Optional based on state and permissions | Only display the action if the link exists. |
| `next` | Optional when the collection has more pages | Stop iterating when the link is absent. |
| `customer` | Optional if the order has no customer or the API hides the relation | Handle the missing case per business rules. |

Do not use a "required link" API for every relation. Required relations cause the client to fail on contract violation when missing; optional relations should be handled using optional types and branching logic.

## 8. Using LinkDiscoverer to read HAL

Spring HATEOAS provides `LinkDiscoverer` to locate links by relation inside representations. This is a good fit when a client receives HAL JSON as a string and does not want to write custom `_links` parsing logic.

Example with discoverers configured in an application:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.LinkDiscoverer;
import org.springframework.hateoas.client.LinkDiscoverers;

class HalNavigation {

    private final LinkDiscoverers discoverers;

    HalNavigation(LinkDiscoverers discoverers) {
        this.discoverers = discoverers;
    }

    Link requiredLink(String relation, String halDocument) {
        LinkDiscoverer discoverer = discoverers
                .getRequiredLinkDiscovererFor(MediaTypes.HAL_JSON);

        return discoverer.findRequiredLinkWithRel(
                LinkRelation.of(relation), halDocument);
    }
}
```

`LinkDiscoverers` selects an implementation by media type. `findRequiredLinkWithRel(...)` fails if the relation does not exist; for optional relations, use `findLinkWithRel(...)` to get an `Optional<Link>`. If multiple links share the same relation, use `findLinksWithRel(...)`.

Applications using Spring Boot can inject the auto-configured registry when the appropriate hypermedia modules are on the classpath. If configuring manually, register discoverers for the media types the client actually receives.

## 9. Using Traverson for multi-step navigation

`Traverson` is Spring HATEOAS's client API for traversing chains of relations. Instead of grabbing a URL and appending the next segment manually, the client specifies which relations to follow.

Example fetching the `orders` collection from the API root:

```java
import java.net.URI;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

Traverson traverson = new Traverson(
        URI.create("https://api.example.com/api"),
        MediaTypes.HAL_JSON);

ParameterizedTypeReference<CollectionModel<EntityModel<OrderSummary>>> type =
        new ParameterizedTypeReference<>() {};

CollectionModel<EntityModel<OrderSummary>> orders = traverson
        .follow("orders")
        .toObject(type);
```

The example assumes the client is configured with suitable message converters to deserialize HAL into `CollectionModel` and `EntityModel`. The API root URI is the initial configuration; the `orders` relation is read from the root representation.

With a collection, the client can iterate over embedded items and follow each item's `self` link. If needing to load the full item, pass that link's URI to an HTTP client or start traversal from the received URI. Do not assume `self` at the collection root is the `self` of an item.

## 10. Following item and association links

A HAL collection typically contains embedded items:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PENDING",
        "_links": {
          "self": { "href": "/api/orders/42" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/api/orders" }
  }
}
```

Clients must distinguish:

- `self` at the collection root: URI of the collection.
- `self` inside an embedded item: URI of that specific item.
- `customer` on an order: URI of the customer association.

If the embedded item already has enough data for the current screen, the client can use it immediately. If more detailed fields are needed, follow the item's `self` link. For associations, follow relations such as `customer` instead of guessing `/customers/{id}` from an ID field.

## 11. URI templates and query parameters

A link may be a URI template rather than a complete URI:

```json
{
  "_links": {
    "search": {
      "href": "/api/orders{?status,page,size,sort}",
      "templated": true
    }
  }
}
```

Clients must check `templated` and expand variables following URI Template rules (RFC 6570). Do not manually concatenate `?status=` or `&page=` strings because the template may already include query expressions, encoding rules, or other variables.

Documentation must list variable names, types, valid values, defaults, and the meaning of each query parameter. For example, `status` might accept `PENDING`, `PAID`, `SHIPPED`; `page` starts at `0`; `size` is capped by the server.

With Traverson, template parameters can be passed into the traversal builder per the Spring HATEOAS version's API. With other HTTP clients, use an RFC 6570 compliant URI Template implementation and encode values exactly once.

## 12. Reading affordances and HAL-FORMS templates

A standard HAL link provides relation and target. Affordances can add methods and input/output descriptions; HAL-FORMS represents those templates inside `_templates`.

Example:

```json
{
  "_links": {
    "self": { "href": "/api/orders/42" },
    "cancel": { "href": "/api/orders/42/cancellation" }
  },
  "_templates": {
    "cancel": {
      "method": "POST",
      "target": "/api/orders/42/cancellation",
      "contentType": "application/json",
      "properties": [
        {
          "name": "reason",
          "type": "text",
          "required": true,
          "maxLength": 500
        }
      ]
    }
  }
}
```

Clients must read method, target, content type, and properties from the template. Do not assume every action is `POST` or the body is always JSON; use the advertised metadata. If the API only returns `application/hal+json`, the client may receive the link without the full form template.

An affordance reflects operations available at the moment the representation was created. The server may still reject the request if state or permissions change before the client sends the action.

## 13. Do not turn relations into button labels or internal roles

Relations are API semantics, not UI labels. A client may map the `cancel` relation to a "Cancel Order" button, while display labels can be localized separately.

Similarly, relations should not embed role names like `admin-cancel`. Clients do not need to know which internal role the server uses to permit an action; they only need to know whether the action is advertised.

Documentation should distinguish:

- Relation: identifier of an action or resource, e.g., `cancel`.
- Title/label: display text for users if supplied by the server.
- Affordance: metadata describing method, input, and output.
- Authorization: the server's decision when the actual request reaches the endpoint.

## 14. Traversing collections and pagination

Clients should not increment page numbers manually if the collection already advertises navigation links. Example:

```json
{
  "_links": {
    "self": { "href": "/api/orders?page=0&size=20" },
    "next": { "href": "/api/orders?page=1&size=20" },
    "last": { "href": "/api/orders?page=2&size=20" }
  },
  "page": {
    "size": 20,
    "totalElements": 57,
    "totalPages": 3,
    "number": 0
  }
}
```

The client can loop:

1. Process items on the current page.
2. Look up the `next` relation.
3. If `next` is absent, stop.
4. If present, call the URI in `next.href` and repeat.

Do not assume `last` or `prev` is always present. Empty collections, first pages, last pages, or server policies can cause certain relations to be omitted.

When iterating through many pages, limit concurrent requests and apply retry/backoff to avoid heavy load. If underlying data changes during pagination, the server may return a non-snapshot collection; documentation must state those semantics clearly if clients require consistent results.

## 15. Handling errors with Problem Details

Failed requests may return `application/problem+json` per RFC 9457:

```json
{
  "type": "https://api.example.com/problems/order-cannot-be-cancelled",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "The order has already been shipped.",
  "instance": "/api/orders/42/cancellation",
  "code": "ORDER_CANNOT_BE_CANCELLED"
}
```

Clients should:

- Rely on HTTP status for broad error handling categories.
- Use `type` or a stable `code` extension to identify the problem.
- Display `detail` to users when appropriate, but do not parse it for control flow.
- Preserve `instance` or `requestId` to assist incident lookup.
- Tolerate new extensions the client does not yet recognize.

Do not assume errors are always HAL documents with `_links`. Choose a parser based on `Content-Type` and handle fallbacks if the server returns an empty body or unexpected media type.

## 16. Authentication and authorization

Client documentation must describe how to obtain and send credentials according to the mechanism supported by the API, such as bearer tokens or session cookies. With bearer tokens:

```http
Authorization: Bearer <access-token>
```

Clients should never write tokens into logs, URLs, query parameters, or exception messages. When receiving `401`, execute the refresh/login flow per the authentication contract; when receiving `403`, do not repeat the same request with unchanged credentials.

A relation such as `cancel` may only appear for principals with sufficient permissions. If the link is absent, the client should hide the corresponding action. However, an absent link does not replace authorization; clients must still handle `403` if permissions change after the representation was fetched.

If the API uses `404` to hide resources, documentation must state clearly that clients cannot always distinguish a non-existent resource from a resource the principal is not permitted to see.

## 17. Retries and operation safety

Not every request can be retried automatically. Client documentation should distinguish safe methods, idempotent methods, and operations with side effects:

| Method | General semantics | Retry guidance |
|---|---|---|
| `GET` | Safe and idempotent | Can retry transient network failures with backoff. |
| `HEAD` | Safe and idempotent | Can retry per read policy. |
| `PUT` | Idempotent per HTTP semantics | Can retry if the request carries identical semantics and preconditions are handled properly. |
| `DELETE` | Idempotent per HTTP semantics | Can retry, though subsequent responses may differ because the resource is already deleted. |
| `POST` | Not idempotent by default | Do not retry blindly without knowing whether the server processed the earlier request. |

For creation or payment operations, the API may support an idempotency key. Documentation must specify the header, uniqueness scope, key retention window, and response when a client resends the same key.

If an affordance indicates an action uses `POST`, the client must not assume the action is safe to retry. Rely on documented semantics and idempotency mechanisms advertised by the API.

## 18. Caching and conditional requests

Clients can receive `Cache-Control`, `ETag`, and `Last-Modified` to cache representations:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
ETag: "order-42-v17"
Last-Modified: Thu, 26 Nov 2026 05:27:18 GMT
Cache-Control: private, no-cache
```

When revalidating, the client can send `If-None-Match` or `If-Modified-Since`. If the server returns `304 Not Modified`, the client reuses the cached body and updates metadata per the response.

For responses personalized per principal, do not share caches across different users. Respect `private`, `no-store`, `Vary`, and server validators. Do not cache sensitive action links longer than response policy permits.

Clients must never fabricate ETags or Last-Modified values for the server. Validators are issued by the origin server and sent back verbatim per HTTP semantics.

## 19. Profiles and versioning

A resource can advertise a `profile` relation pointing to semantic documentation. Clients can fetch the profile to understand descriptors, relations, or transitions used by the representation.

If a profile includes a `version` field, clients should verify whether the version falls within their supported set. Do not equate profile versions with API route versions or HAL media type versions; they can evolve independently.

When a client encounters new relations or fields:

- Ignore unneeded fields if permitted by the contract.
- Do not fail solely because an unknown relation was added.
- Only use relations whose semantics are understood.
- Do not invoke actions based on unfamiliar names or guesswork.
- Use profile/version metadata if needed to determine new semantics.

Documentation must describe how clients detect new profiles, how long old profiles remain supported, and fallback behavior when a version is unsupported.

## 20. Writing a Java client with Traverson and an HTTP client

A Spring application can use `Traverson` for relation navigation and an HTTP client for subsequent requests. The example below fetches a collection from the API root and then follows the `self` link of the first item:

```java
import java.net.URI;
import java.util.Optional;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;
import org.springframework.web.client.RestClient;

Traverson traverson = new Traverson(
        URI.create("https://api.example.com/api"),
        MediaTypes.HAL_JSON);

ParameterizedTypeReference<CollectionModel<EntityModel<OrderSummary>>> type =
        new ParameterizedTypeReference<>() {};

CollectionModel<EntityModel<OrderSummary>> collection = traverson
        .follow("orders")
        .toObject(type);

Optional<EntityModel<OrderSummary>> first = collection.getContent()
        .stream()
        .findFirst();

if (first.isPresent()) {
    URI orderUri = first.get()
            .getRequiredLink(IanaLinkRelations.SELF)
            .toUri();

    RestClient client = RestClient.builder().build();
    EntityModel<OrderRepresentation> order = client.get()
            .uri(orderUri)
            .accept(MediaTypes.HAL_JSON)
            .retrieve()
            .body(new ParameterizedTypeReference<>() {});
}
```

The example assumes Jackson is configured with the Spring HATEOAS module to deserialize `EntityModel` and `CollectionModel`. In a real application, reuse a shared `RestClient` configured with base settings, authentication interceptors, and message converters rather than creating a new client per request.

`getRequiredLink(IanaLinkRelations.SELF)` is suitable when the item contract mandates a self link. If a relation may be absent, use `getLink(...)` and handle `Optional`.

## 21. Building change-resilient clients

A resilient HATEOAS client should adhere to these principles:

- Start from the configured entry point.
- Follow relations and hrefs provided by the server.
- Ignore unknown fields or relations when not needed.
- Do not assume JSON property ordering or link ordering.
- Accept optional links and empty collections.
- Check media type before parsing the body.
- Use proper URI template expansion.
- Read affordances instead of guessing methods/inputs.
- Re-verify state and permissions from server responses.
- Handle errors and retries according to HTTP semantics.
- Respect cache headers and profile metadata.

Do not build a client "too flexible" to the point of invoking unknown relations. Ignoring unsupported semantics is safer than guessing the behavior of a new action.

## 22. Testing client contracts

Client tests should verify navigation behavior, not just compare URL strings:

1. API root contains required relations needed by the workflow.
2. Client follows the relation's `href`, even when host/path differ from previous fixtures.
3. Client handles absent optional relations.
4. Client traverses collections via `next` until the relation disappears.
5. Client picks parsers based on `Content-Type`.
6. Client reads affordances and sends the appropriate method/body.
7. Client handles `application/problem+json` by type/code.
8. Client does not blindly retry POST when request outcome is unknown.
9. Client respects `ETag`, `Last-Modified`, and `Cache-Control`.
10. Client ignores new unknown extension fields/relations when permitted by the contract.

You can use a mock HTTP server or WireMock to serve HAL fixtures and verify the client follows relations. Maintain at least one integration test against a real server or contract test generated from real responses to prevent fixtures from drifting from the API.

## 23. Client documentation structure template

A consumer guide can be organized as follows:

```markdown
# Client integration guide

## Prerequisites
- API entry point
- Authentication method
- Supported media types

## Discover the API
- Read the API root
- Follow the orders relation

## Read an order
- Follow self and customer links
- Understand the representation

## Perform an action
- Check for cancel relation
- Read the affordance or form template
- Submit the request

## Handle responses
- Success and state transitions
- Problem Details
- Retry and idempotency

## Production concerns
- Pagination
- Caching
- Version/profile compatibility
- Security and observability
```
```

Documentation should include at least one end-to-end example in the client language commonly used by consumer teams. If multiple SDKs exist, semantics and HTTP examples should serve as the shared canonical source; each SDK can add corresponding usage snippets.

## 24. Common mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Requiring clients to build URLs by route | Clients break when routes or gateways change. | Start from entry point and follow relations. |
| Providing only sample JSON without explaining the journey | Consumers do not know the next step. | Document step-by-step request/response workflows. |
| Assuming every relation always exists | Clients crash when optional links are absent. | Document required/optional status and state conditions. |
| Using the wrong parser for error responses | Clients parse Problem Details as HAL. | Select parser based on Content-Type. |
| Treating affordances as authorization guarantees | Requests may still be rejected when state/permissions change. | Handle `403`, `409`, and re-fetch resources. |
| Appending query strings manually to URI templates | Wrong encoding or duplicate query parameters. | Use URI Template expansion. |
| Retrying POST after timeout without idempotency | Can create duplicate operations. | Use idempotency keys or reconciliation workflows. |
| Ignoring cache headers | Stale data or leaked personalized responses. | Respect validators and cache directives. |
| Hard-coding every field/extension | Clients break when API adds compatible data. | Ignore unknown fields when permitted by contract. |
| Not testing navigation | Clients only pass against fixtures with fixed URLs. | Test relation-driven traversal with changing URIs. |

## 25. Workflow for writing client documentation

1. Identify the use case the consumer needs to complete.
2. Record API entry point, authentication, and supported media types.
3. Describe the initial request and the relation the client needs to follow.
4. Illustrate representations and how to look up required/optional links.
5. Describe URI templates, affordances, and form inputs if present.
6. Explain collections, embedded resources, and pagination.
7. Document success responses, state transitions, and Problem Details.
8. Describe security, retries, idempotency, and cache behavior.
9. Document profile/version compatibility and how to handle new relations.
10. Provide runnable client examples and test navigation behavior.
11. Generate documentation from real responses/tests and update when the contract changes.

Good client documentation helps consumers complete workflows using capabilities advertised by the server. When clients start from the entry point, follow relations, read affordances, and follow HTTP semantics properly, the server can change routes or deployment structures without forcing clients to re-encode all paths.

## References

- [Spring HATEOAS – Client Support and Traverson](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client)
- [Spring HATEOAS – LinkDiscoverer API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/LinkDiscoverer.html)
- [Spring HATEOAS – Traverson API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
- [RFC 6570 – URI Template](https://www.rfc-editor.org/rfc/rfc6570)
- [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
