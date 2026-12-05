# Link deprecation

In a REST API with hypermedia, URI structures and link relations may need to change over time. An old endpoint may be replaced by a new endpoint, or a previously published relation may no longer be the recommended choice for new clients. If the link is removed immediately, clients relying on the old contract may break. Spring HATEOAS supports marking a link as deprecated using `deprecation` metadata.

With Spring HATEOAS, you can call `Link.withDeprecation(...)` to attach the URI of a document explaining the deprecation to a link. This URI helps clients or integrators learn the reason, impact, and migration path. The metadata is informational; it does not automatically disable the endpoint, does not automatically redirect requests, and does not replace an API compatibility plan.

## 1. What is link deprecation?

Suppose an API originally published a `legacy-order` relation pointing to an old order-details endpoint. Later, the API provides a new endpoint with a more consistent representation. The server can keep emitting the old link while marking it deprecated, and publish the new link alongside it:

```json
{
  "id": "ORD-2048",
  "status": "PROCESSING",
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/ORD-2048"
    },
    "legacy-order": {
      "href": "https://api.example.test/v1/order-details/ORD-2048",
      "deprecation": "https://api.example.test/docs/deprecations/legacy-order"
    },
    "order": {
      "href": "https://api.example.test/orders/ORD-2048"
    }
  }
}
```

In the example:

- `legacy-order` is the relation of the old link.
- `href` is the URI that the old link currently points to.
- `deprecation` is the URI leading to documentation explaining the link's deprecation.
- `order` is the relation of the new link that clients should migrate to using.

Here, `deprecation` is a metadata attribute of the link. It is not a relation that clients follow to reach the replacement resource. Clients should read the deprecation documentation or use the replacement link published separately.

## 2. Attaching metadata with Spring HATEOAS

Spring HATEOAS `Link` supports the `withDeprecation(String)` method to create a new link with deprecation information. Methods such as `withRel(...)`, `withTitle(...)`, and `withType(...)` also return a new link with their corresponding metadata, so they can be chained when constructing representations.

Example creating an order representation with both the new link and the marked legacy link:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

private static final String LEGACY_ORDER_DEPRECATION =
        "https://api.example.test/docs/deprecations/legacy-order";

EntityModel<OrderRepresentation> toModel(Order order) {
    Link currentLink = linkTo(methodOn(OrderController.class)
            .one(order.getId())).withRel("order");

    Link legacyLink = linkTo(methodOn(OrderController.class)
            .legacyDetails(order.getId()))
            .withRel("legacy-order")
            .withDeprecation(LEGACY_ORDER_DEPRECATION);

    return EntityModel.of(
            OrderRepresentation.from(order),
            linkTo(methodOn(OrderController.class)
                    .one(order.getId())).withSelfRel(),
            currentLink,
            legacyLink);
}
```

`legacyDetails(...)` is the old handler assumed to still exist in the controller. The `one(...)` method is the new handler. The example keeps the old link so clients have time to migrate and publishes the new link with the `order` relation. Relation names and paths must be aligned in the application's API contract.

`withDeprecation(...)` takes the URI of a document explaining the deprecation, not a sunset date. If you need to announce when an endpoint will stop being provided, describe the timeline in the documentation and use appropriate HTTP mechanisms per your API policy. Do not interpret the `deprecation` value as an automatic date or deadline.

## 3. Meaning of the deprecation URI

The deprecation URI should lead to an accessible document that clearly explains the change. That document should typically provide:

- The relation or endpoint being deprecated.
- The reason for the change and the problem the API aims to solve.
- The replacement link relation or endpoint.
- Request/response examples before and after migration.
- Changes in data, HTTP method, parameters, or access permissions, if any.
- The expected end-of-support timeline, if determined.
- Guidance for clients that need extra time to migrate or require assistance.

For example, documentation at `https://api.example.test/docs/deprecations/legacy-order` might explain that the `legacy-order` relation will be replaced by `order`, indicate the new URI, show new response examples, and state the planned retirement timeline for the old endpoint. This URI can point to an HTML page, API documentation, or a deprecation resource maintained by the development team.

Keep the deprecation URI stable for as long as the old link continues to be published. If that URI returns an error, clients lose the place to look up migration instructions, reducing the value of the metadata.

## 4. Distinguishing deprecation from removing a link

Marking a link as deprecated and removing it are two different steps in the API lifecycle:

| Status | How the server responds | Meaning for clients |
| --- | --- | --- |
| Supported | Publishes the link normally | Clients can use it according to the contract |
| Deprecated | Still publishes the link and adds `deprecation` metadata | Clients are notified to plan migration |
| No longer published | The old link no longer appears in new representations | Clients should use the replacement link |
| Endpoint retired | Requests to the old URI receive responses per the retirement policy | Clients still using the old endpoint may stop working |

The `deprecation` metadata does not automatically change the operational state of the endpoint. During the deprecation period, the server can continue serving old requests so clients have time to migrate. How long to keep the endpoint is an operational and compatibility decision for the API team.

Clients may also have cached an old link from an earlier response. Therefore, removing a link from new responses does not mean every client has stopped calling the old URI. Before retiring an endpoint, assess usage levels, communicate the schedule, and provide appropriate handling guidance.

## 5. Safe migration workflow

A deprecation workflow can follow these steps:

1. **Identify the change:** choose the link relation or endpoint to replace and clarify the reason.
2. **Design the new target:** publish the new URI and relation with clear semantics; preserve data and permission compatibility where possible.
3. **Announce the deprecation:** continue emitting the old link, attach `deprecation` pointing to the guide document, and emit the new link at the same time.
4. **Communicate and monitor:** update API documentation, notify client teams, and monitor traffic to the old endpoint if telemetry is available.
5. **Assess migration progress:** confirm that critical clients have switched to the new link or have a compatibility plan.
6. **Stop publishing, then retire:** remove the old link from new representations and only shut down the endpoint according to the announced schedule.

The duration between steps depends on the number of clients, how much control you have over clients, and the impact of the change. Public APIs serving multiple organizations generally need a longer transition window than internal APIs where teams can coordinate directly.

## 6. Publishing a replacement link

The `deprecation` metadata only points to explanatory documentation, so the representation should provide a replacement link if the API already has a new target. Example:

```java
EntityModel<OrderRepresentation> model = EntityModel.of(
        OrderRepresentation.from(order),
        linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel(),
        linkTo(methodOn(OrderController.class)
                .one(order.getId())).withRel("order"),
        linkTo(methodOn(OrderController.class)
                .legacyDetails(order.getId()))
                .withRel("legacy-order")
                .withDeprecation(LEGACY_ORDER_DEPRECATION));
```

Here, old clients can continue recognizing the `legacy-order` relation, while new clients use `order`. Do not change the meaning of a published relation without a compatibility plan. If you keep the same relation while changing the target URI, hypermedia clients can follow the new URI without knowing the URL structure; however, changes to the representation or endpoint behavior still require separate compatibility review.

If no replacement endpoint exists yet, the deprecation documentation should clearly state the current options, such as whether clients should use another existing relation, stop calling that action, or wait for a new API version. Avoid emitting a deprecated link without providing actionable guidance.

## 7. How Link deprecation differs from @Deprecated

The following concepts have different scopes:

| Mechanism | Scope | Effect |
| --- | --- | --- |
| `Link.withDeprecation(uri)` | A hypermedia link in a representation | Attaches the URI of a document explaining the link's deprecation |
| `@Deprecated` in Java | Class, method, field, or API at source-code level | Informs developers that a Java element is no longer recommended for use |
| HTTP `Deprecation` response header | HTTP response of a resource | Advertises deprecation information at the HTTP level via header conventions |

Attaching `deprecation` to a link does not mark the Java method as `@Deprecated`. Conversely, adding `@Deprecated` to a handler does not automatically inject deprecation metadata into hypermedia representations. If both are needed, implement each mechanism for its intended purpose.

## 8. How should clients handle deprecated links?

Hypermedia clients can choose how to handle deprecated links depending on the criticality of the action and upgrade capabilities:

- When detecting the `deprecation` attribute, a client can log or emit telemetry so operations teams know the client is still using an old link.
- User-facing applications can hide or flag the old action, depending on product policy.
- SDKs or automated clients can surface developer warnings and provide a pointer to the deprecation documentation.
- Clients can prefer the replacement relation once they support the new contract.
- If a client does not understand `deprecation` metadata, it can still process `href` and the relation as before, provided the endpoint remains supported.

Do not assume every client understands or automatically switches to the URI mentioned in the deprecation documentation. This is advisory metadata; migration behavior depends on client logic and the new contract.

## 9. Testing link deprecation

Tests should verify that the old link is still published during the transition period, that the `deprecation` metadata contains the exact documentation URI, and that the replacement link is present. With Spring MVC and HAL, you can use `MockMvc`:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.legacy-order.href").exists())
    .andExpect(jsonPath("$._links.legacy-order.deprecation")
            .value("https://api.example.test/docs/deprecations/legacy-order"))
    .andExpect(jsonPath("$._links.order.href").exists());
```

Real tests need proper controller, data, and HAL converter configuration. In addition to the JSON response, verify:

- The URI in `deprecation` leads to still-accessible documentation.
- The old link continues to work during the transition period according to the published policy.
- The new link points to the right replacement resource or action.
- Different responses continue using relations and metadata consistently.
- After the transition period ends, link removal and endpoint retirement follow the API schedule.

Do not only verify that the metadata string appears in JSON; confirm that the deprecation documentation content and actual endpoint behavior match as well.

## 10. Common mistakes

**Confusing the deprecation URI with the replacement URI:** `deprecation` points to documentation explaining the change. The replacement URI must be published with a separate link relation.

**Thinking the metadata automatically disables the endpoint:** `withDeprecation(...)` only attaches information to the link. The endpoint remains active or is turned off according to server implementation logic.

**Removing the link immediately when deprecating:** old clients may lose the ability to discover the link they currently rely on. Provide a transition window and publish the new link.

**Failing to keep deprecation documentation stable:** clients and integrators cannot look up the reason or upgrade path if the documentation URI is removed too early.

**Changing a relation without notice:** a relation is part of the hypermedia contract. Renaming or changing the meaning of a relation can impact clients even if the URI still works.

**Assuming clients will migrate automatically:** metadata does not force clients to fetch documentation or choose the new link. Communicate and support upgrades according to system capabilities.

## 11. Deprecation checklist for Spring HATEOAS

- Identify the exact link relation or endpoint to deprecate.
- Use `Link.withDeprecation(...)` to attach the URI of explanatory documentation.
- Maintain stable deprecation documentation with the rationale and migration instructions.
- Publish the replacement link relation once the new target is available.
- Keep the old link during the transition period per your compatibility policy.
- Monitor usage of the old link or endpoint.
- Distinguish link metadata from `@Deprecated` and HTTP response headers.
- Test `href`, `deprecation`, the replacement relation, and endpoint behavior.
- Only stop publishing or stop serving the old link according to the announced schedule.

`Link.withDeprecation(...)` helps an API advertise information about a link that is no longer recommended while supporting a controlled transition process. When metadata is accompanied by clear documentation and a replacement link, clients can detect the change, plan upgrades, and continue discovering the API through the hypermedia contract.
