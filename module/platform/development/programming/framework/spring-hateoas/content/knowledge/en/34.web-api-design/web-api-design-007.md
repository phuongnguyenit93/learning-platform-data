# Backward Compatibility

Backward compatibility is the ability of a newer API version to keep serving clients built against an older contract. When the server changes, an un-updated mobile app, partner service, or legacy frontend should still be able to call the API and understand responses as before. For a hypermedia REST API, compatibility applies not only to JSON fields, but also to HTTP statuses, media types, link relations, URI templates, and affordances.

Spring HATEOAS reduces client coupling to URL structures by letting clients discover and follow server-advertised links. However, hypermedia does not automatically make every change compatible. Removing a relation, changing a link's meaning, changing a data type, or stopping advertisement of an affordance clients rely on can still break integrations.

## What Does Backward Compatibility Mean?

Suppose a version 1 client reads an order response:

```json
{
  "id": "o-42",
  "status": "PAID",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    }
  }
}
```

The server wants to add the customer's name and a link to the invoice. If existing elements keep their original semantics, older clients still read `id`, `status`, and `total` and follow `self`, while newer clients can use the additional information:

```json
{
  "id": "o-42",
  "status": "PAID",
  "total": 125000,
  "customerName": "Nguyen An",
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    },
    "invoice": {
      "href": "https://shop.example/api/orders/o-42/invoice"
    }
  }
}
```

Adding fields and links is typically an additive change. Yet if an older client uses a JSON parser that rejects unknown properties, or treats links as a fixed set, even an additive change can cause failures. Therefore, compatibility must be evaluated from the perspective of actual clients, not solely from the server's response structure.

## Distinguishing Client-Side and Server-Side Compatibility

There are two directions to consider:

| Compatibility direction | Question | Example |
| --- | --- | --- |
| Old client with new server | Can already-released clients keep using the new server? | Client does not fail when response adds `customerName`. |
| New client with old server | Can a new client operate against a not-yet-upgraded server? | Client does not require the `invoice` link if an older server does not advertise it yet. |

In independently deployed systems, both directions matter. Mobile clients may update more slowly than servers; internal services may also roll out in waves. Good design allows a transition window where multiple client and server versions coexist.

## Classifying API Changes

Whether a change is compatible or breaking depends on the current contract and how clients consume it. The table below summarizes common practical guidelines:

| Change | Typical assessment | Reason |
| --- | --- | --- |
| Adding an optional response field | Usually compatible | Older clients can ignore new fields if parsers tolerate unknown fields. |
| Adding a new link relation | Usually compatible | Older clients can ignore unrecognized links. |
| Adding an optional affordance | Usually compatible | Older clients do not need to invoke the new action. |
| Adding an optional request parameter | Usually compatible | Older clients continue sending requests as before. |
| Adding an enum value in a response | Potentially breaking | Older clients may use exhaustive switches or strict enum parsers. |
| Removing or renaming a response field | Breaking | Older clients no longer receive data they depend on. |
| Changing a field type or unit of measure | Breaking | Clients may fail parsing or miscalculate values. |
| Changing a link's relation or meaning | Breaking | Clients can no longer find the link or misinterpret the capability. |
| Removing a query parameter or changing its default | Potentially breaking | Query results change even though the client request did not. |
| Changing HTTP status or media type | Potentially breaking | Clients may fail to pick the right parser or handling branch. |
| Making a previously optional request field required | Breaking | Older clients omit the field and requests get rejected. |

There is no rule that "merely adding a field is always safe." Identify where older clients might encounter the change: parsing, validation, business logic, caching, navigation, or error handling.

## Making Additive Changes to Response Representations

When adding data, preserve the name, type, meaning, and unit of already-published fields. For instance, adding `currency` can be useful if the API previously returned `total` with a contractually defined currency unit. If no unit was defined, adding a new field does not fix the old ambiguity; clarify semantics without altering how older clients interpret `total`.

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderRepresentation(
        UUID id,
        String status,
        BigDecimal total,
        String currency,
        String customerName) {
}
```

If new fields may lack values, clarify whether they can be absent or `null`. Clients should distinguish:

- Absent field: the server does not advertise that information in this representation.
- Field with `null` value: the server advertises the field, which currently has no value.
- Field with a value: the server advertises concrete data.

Never replace a numeric field with a string just to include units—for example changing `125000` to `"125.000 VND"`. That breaks the data type and prevents older clients from parsing it. Add a `currency` field or create a new representation if formatting changes are needed.

## Tolerant Reader on the Client Side

Clients should read the fields they need and ignore extension fields they do not understand when ignoring them is safe. With Jackson, a client DTO can be configured to ignore unknown properties:

```java
import java.math.BigDecimal;
import java.util.UUID;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderResponse(
        UUID id,
        String status,
        BigDecimal total) {
}
```

This annotation illustrates a consumer-side DTO. In a server application, avoid blindly ignoring all unknown request fields if doing so could mask client errors or expose mass-assignment risks. Request DTOs should accept only allowed fields and perform explicit validation.

Being a tolerant reader does not mean accepting arbitrary data. Clients must still verify required fields, types, value ranges, and invariants. If an unknown field could alter business behavior or access control, do not ignore it blindly.

## Keeping Enums and States Stable

Enums frequently cause compatibility issues when the server adds a new state. For instance, an older client knows only `PENDING`, `PAID`, and `SHIPPED`, while the server adds `REFUNDED`. A client using an exhaustive switch may fail or render incorrectly.

```java
String labelForStatus(String status) {
    return switch (status) {
        case "PENDING" -> "Pending";
        case "PAID" -> "Paid";
        case "SHIPPED" -> "Shipped";
        default -> "Other status";
    };
}
```

On the client side, provide a fallback branch for unknown enum values. On the server side, adding an enum value to a response may need advance notice, especially when clients are generated from OpenAPI or use closed enums. If the API needs to extend states frequently, consider modeling status as a string with documented semantics rather than assuming an immutable enum list.

Never rename a published enum value. If an old value must be retired, keep it during a transition period and mark it deprecated in schemas/docs before removing it in a breaking version.

## Hypermedia Reduces Client Dependence on URLs

A hypermedia REST client should start from a known entry point, inspect link relations, and follow `href`. If the server moves a route from `/api/orders/{id}` to `/commerce/orders/{id}`, clients keep working as long as the server continues advertising the same `self` and domain relations with unchanged semantics.

Spring HATEOAS supports building links from controller mappings:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;

EntityModel<OrderRepresentation> toModel(Order order) {
    OrderRepresentation body = toRepresentation(order);

    EntityModel<OrderRepresentation> model = EntityModel.of(body);
    model.add(linkTo(methodOn(OrderController.class)
            .one(order.getId())).withRel(IanaLinkRelations.SELF));

    return model;
}
```

`methodOn(...)` and `linkTo(...)` generate URIs from current mappings. Clients do not need to know the controller or route. The key requirement is that the relation keeps its exact semantics and the server still advertises it.

Hypermedia cannot save clients that hardcoded URLs, concatenated `/orders/{id}` from IDs, or assumed a relation always resolves to a fixed `href`. Clients must genuinely follow provided links.

## Adding New Link Relations Is Safer Than Changing Existing Ones

Suppose an order previously had `self` and `collection`. The server wants to add an `invoice` link:

```java
import org.springframework.hateoas.LinkRelation;

model.add(linkTo(methodOn(InvoiceController.class)
        .download(order.getId()))
        .withRel(LinkRelation.of(
                "https://api.example.com/rels/invoice")));
```

Older clients can ignore the new relation; newer clients can use it. When adding a relation, define its semantics, presence conditions, and target response. For extension relations, use a stable relation URI and document it.

Renaming an existing relation or reusing the same relation with a different meaning is usually a breaking change. For instance, if clients look up `https://api.example.com/rels/cancel` to cancel an order, never repurpose that relation to mean "request refund." Create a new relation for the new action and keep the old relation during a transition period.

## Keeping Affordances and Operation Behavior Stable

Affordances describe available operations, such as HTTP method, input type, and metadata. Clients can use affordances to render forms or construct requests accurately. Adding a new affordance is usually additive:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.Affordances;
import org.springframework.hateoas.Link;

Link self = linkTo(methodOn(OrderController.class)
        .one(order.getId())).withSelfRel();

Link link = Affordances.of(self)
        .afford(afford(methodOn(OrderController.class)
                .cancel(order.getId(), null))
                .withInput(CancelOrderRequest.class)
                .withName("cancel"))
        .toLink();
```

When serialized as HAL-FORMS, an affordance can appear as a template in `_templates`. Adding a `cancel` template does not disrupt older clients if they ignore unrecognized templates. However, changing the method from `POST` to `DELETE`, altering request properties, or changing the semantics of an existing template can break clients relying on it.

Affordances can appear or disappear depending on resource state and user permissions. Clients must treat them as the currently available capabilities rather than a static list valid in every state. Endpoints must still verify authorization and business rules upon receiving requests.

## Changing Pagination, Filtering, and Sorting

Pagination is part of the API contract. The following changes can break clients:

- Renaming `page`, `size`, or `sort` without maintaining aliases or a prior version.
- Changing page indexing from zero-based to one-based.
- Changing the default sort so results appear in a different order.
- Removing a filter or changing semantics from AND to OR.
- Dropping active filters from the `next` link.
- Replacing a paged response with a plain JSON array and removing metadata.

When adding a new filter, keep it optional. When changing pagination structure, preserve legacy link relations and metadata during a transition window or release a new representation version. Clients should follow server-generated `next`/`prev` links instead of calculating URLs themselves.

## Keeping Media Types and Error Contracts Stable

Clients select parsers via `Accept` and interpret bodies via `Content-Type`. If an endpoint currently returns `application/hal+json`, switching to another media type can cause older clients to reject responses. If changing representations, offer the new media type alongside the old one and let clients choose via content negotiation.

Error responses must also remain consistent. Changing `404` to `200` with an error body, changing `application/problem+json` to HTML, or removing a `code` extension that clients inspect can break integrations. Keep HTTP statuses and error types stable; you can add optional extension fields if consumers handle unknown fields safely.

Example Problem Details with a new extension:

```json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order cannot be cancelled in its current state.",
  "code": "ORDER_STATE_CONFLICT",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Adding `traceId` is additive if older clients ignore extensions. Changing `code` or `type` can break client branching logic.

## Deprecation and Sunset

When an endpoint, field, relation, or media type needs to be retired, do not remove it immediately once a replacement exists. A typical transition process includes:

1. Publish the replacement and migration documentation.
2. Introduce the new API alongside the old API.
3. Mark the old component as deprecated and announce the planned retirement date.
4. Monitor traffic to see which clients still use it.
5. Send reminders before the sunset date and assist clients with migration.
6. Remove it only after the support window expires and committed compatibility policies are met.

RFC 9745 defines the HTTP `Deprecation` response header to indicate a resource has been deprecated. RFC 8594 defines the `Sunset` header to communicate when a resource is expected to become unavailable. Illustrative example:

```http
HTTP/1.1 200 OK
Deprecation: @1798761599
Sunset: Thu, 31 Dec 2026 23:59:59 GMT
Link: <https://api.example.com/deprecations/orders-v1>; rel="deprecation"
Content-Type: application/hal+json
```

The `Deprecation` value uses Structured Fields Date syntax; `Sunset` uses HTTP-date. The `deprecation` link relation points to documentation explaining the reason, impact, and migration path. Send `Sunset` only when a concrete, actionable target date exists; the header does not automatically disable the endpoint on that date.

In hypermedia, you can keep advertising the old link during deprecation while adding the new link or a `successor-version` relation where semantically appropriate. Clients should be guided through docs and replacement links rather than guessing new endpoints.

## When Do You Need to Version an API?

You do not need a new version for every change. If you can add optional fields, links, or affordances while preserving existing semantics, evolve the current contract. A new version is warranted for incompatible changes, such as:

- Removing or renaming required fields, or changing data types.
- Changing the semantics of a relation or operation.
- Changing representation structure in a way older parsers cannot handle.
- Changing authentication rules or request contracts in a way older clients cannot satisfy.
- Changing pagination/query semantics that cannot coexist alongside the old behavior.

Common versioning approaches:

| Approach | Example | Characteristics |
| --- | --- | --- |
| URI path | `/api/v2/orders` | Easy to observe and route; version appears in the URL. |
| Media type | `application/vnd.example.order-v2+json` | Representation selected via `Accept`/`Content-Type`. |
| Custom header | `API-Version: 2` | Decouples version from URI but requires documentation and tooling support. |

No single versioning approach fits every system. Choose one consistent strategy, support multiple versions during migration windows, and avoid maintaining versions indefinitely once no consumers remain.

## Hypermedia and Versioning

A hypermedia API should help clients start from an entry point and follow links instead of building versioned URLs themselves. For example, a client gets the `orders` link relation from the API root and follows the server's `href`. When the server moves the route from `/api/v1/orders` to `/api/v2/orders`, clients may require no changes if the relation and representation they consume stay compatible.

However, if the v2 media type alters semantics or required fields, clients still need to select the appropriate representation. Link discovery solves URI coupling; content negotiation/versioning solves representation differences. Both mechanisms complement each other.

Do not bake versions into every custom relation if semantics have not changed. A relation URI should express stable meaning; versions can live in `href` or the media type. If a relation's semantics genuinely change, define a new relation instead of silently reusing the old name.

## Consumer-Driven Contract Testing

Contract tests confirm that what consumers actually depend on continues to be satisfied by the server. Instead of snapshotting the entire JSON payload and locking tests to every field, assert the key parts of the contract:

- Status codes and media types.
- Required fields, data types, and semantics.
- Link relations needed by clients, plus the ability to follow their hrefs.
- Affordances/templates used by clients, including methods and inputs.
- Pagination/filter behavior clients rely on.
- Published error types and extension codes.

MockMvc example verifying the legacy contract remains intact after the server adds a new field and link:

```java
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
class OrderCompatibilityTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void preservesV1FieldsAndLinks() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", "o-42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").value("o-42"))
                .andExpect(jsonPath("$.status").value("PAID"))
                .andExpect(jsonPath("$.total").exists())
                .andExpect(jsonPath("$._links.self.href").exists());
    }
}
```

This test intentionally does not require old clients to know about `customerName` or the `invoice` link. You can also write a consumer test using the legacy DTO to deserialize the new response and verify old fields still read properly.

In multi-service systems, consumer-driven contract tools like Spring Cloud Contract or Pact can capture consumer expectations and verify provider compliance. Pick tools suited to your stack; what matters is that contract tests reflect the behavior consumers depend on, not every implementation detail.

## Safe Change Workflow

Before modifying a live API, follow a review workflow:

1. Identify consumers and client versions using the affected endpoint, field, or relation.
2. Classify the change as additive, behavior-changing, or breaking.
3. Inspect requests, responses, statuses, media types, link relations, affordances, and pagination.
4. If compatible, make additions optional and preserve old semantics.
5. If breaking, design a version or transition period and publish deprecation/sunset notices as needed.
6. Write contract tests for key consumers and run them in the pipeline prior to release.
7. Monitor logs, metrics, and traffic by client/version after rollout.

Never rely solely on the server code compiling successfully. A change can build cleanly on the server while causing older clients to fail parsing, miss links, or submit invalid requests.

## Common Mistakes

| Issue | Consequence | Fix |
| --- | --- | --- |
| Removing a field because the server no longer uses it internally | Older clients may still depend on that field. | Keep the field during transition or release a breaking version. |
| Renaming a relation | Clients cannot find the link they used. | Add the new relation and maintain the old one for a defined window. |
| Changing semantics while keeping the relation name | Clients invoke the wrong action. | Define a new relation when semantics change. |
| Adding enum values without client fallback | Older clients fail on encountering the new state. | Use tolerant enum handling and contract tests. |
| Blindly ignoring unknown request fields | Hides client errors or raises mass-assignment risk. | Use allow-listed request DTOs and explicit validation. |
| Changing media type without notice | Clients cannot select a parser. | Use clear content negotiation or versioned representations. |
| Removing an endpoint as soon as its replacement is published | Unmigrated clients suffer outages. | Use deprecation, traffic monitoring, and planned sunsetting. |
| Overly rigid full-JSON snapshots | Tests break on harmless additive changes. | Assert only the contract elements consumers actually rely on. |

## Design Principles

- Keep the semantics of published fields, relations, methods, statuses, and media types stable.
- Prefer additive changes: optional fields, new links, and new affordances.
- Design clients as tolerant readers while still validating critical data.
- Provide fallbacks for unknown enums and relations; do not assume closed lists if the contract allows extension.
- Use hypermedia links rather than hardcoded URLs and query strings.
- Never alter the meaning of an existing relation; introduce a new relation when business capabilities change.
- Preserve pagination, filtering, and error contracts during transition periods.
- Use deprecation and sunset signals to announce end-of-support.
- Version only when changes cannot remain compatible.
- Test contracts from the consumer perspective before and after rollout.

Backward compatibility is the discipline of evolving an API contract over time. With Spring HATEOAS, links and affordances let clients discover current capabilities without coupling to routes, yet the server must still keep semantics stable and manage changes deliberately. By favoring compatible additions, communicating deprecations clearly, versioning truly breaking changes, and testing against consumer needs, multiple client versions can continue operating smoothly as the API grows.
