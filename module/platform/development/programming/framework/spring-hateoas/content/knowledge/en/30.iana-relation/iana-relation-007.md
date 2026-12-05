# Relation related in Spring HATEOAS

A hypermedia representation can provide multiple links to related resources. When a relationship has a specific role, the API should use a relation that clearly expresses that role, such as `customer`, `items`, or `invoice`. However, sometimes a target resource is related to the current resource without having a suitable specialized relation. The IANA link relation `related` is used for this general case.

Spring HATEOAS provides `IanaLinkRelations.RELATED` to create links using the registered relation. This relation tells the client that the target link points to a resource related to the current context. It does not by itself specify the association type, relationship direction, HTTP method, or business rules. This lesson explains the semantics of `related`, how to create links in Spring HATEOAS, how to distinguish it from specialized relations, and how to test HAL representations.

## 1. What is the IANA link relation related?

IANA registers common link relations used across the Web. The `related` relation has the short description: “Identifies a related resource.” It is registered with reference to RFC 4287 (Atom Syndication Format).

In a link, you can think of it as:

- Context is the resource containing the link.
- Target is the resource pointed to by `href`.
- The `related` relation describes a general relationship between the target and the context.

For example, an order representation may link to a related support information page:

```json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "related": {
      "href": "/support/orders/pending-delivery",
      "title": "Support information for pending delivery orders"
    }
  }
}
```

Here, the `related` link points to a support resource related to the order. The client can follow that URI if it needs additional information. The relation does not say that the support resource is a parent, child, collection, or alternative version of the order.

## 2. Meaning of related and what it does not assert

`related` is a broad relation. It is useful when the server knows the target resource is related, but the relationship does not fit a registered type or a specific business relation that the API wishes to advertise.

This relation **does not by itself assert** that:

- The target resource is a parent or child of the current resource.
- The target resource is a collection or an item.
- The target resource is an alternative, description, or preview.
- The link corresponds to a GET, POST, PUT, or DELETE operation.
- The client has permission to access the target resource.
- The target resource should be embedded in the current response.

The client can only infer that the target is related to the context. If the client needs to distinguish the exact type of relationship to drive logic, the server should advertise a more specific relation or provide additional metadata.

## 3. When should related be used?

Choose `related` when a relationship is real and helpful for navigation, yet no more specific relation fits better.

Some situations where it can be used:

| Context | Target | Why related fits |
| --- | --- | --- |
| Order | Guide page for handling delayed orders | Support documentation is related, but is not a policy, invoice, or parent/child resource. |
| Employee profile | Information page on related benefit programs | That page relates to the profile, yet is not part of the profile itself. |
| Report | Resource explaining the source data | Contextually connected, though not necessarily a formal descriptive specification. |
| Product | Supplementary content resource | Related to the product, yet not a variant or alternative resource. |

Ask yourself: “If the client only reads the relation, does it need to know the exact association type to function?” If yes, `related` may be too generic. If the client only needs to know a related resource exists for optional discovery, `related` may be appropriate.

## 4. When should a specialized relation be used instead of related?

Do not use `related` as a catch-all label for every non-`self` link. Specialized relations help clients clearly understand the role of the target.

| Actual meaning | Relation to consider | Do not use related when… |
| --- | --- | --- |
| The current resource itself | `self` | The target is the context itself. |
| The order's customer resource | `customer` (API extension relation) | Clients need to know the target is the customer. |
| Collection of line items | `items` (API extension relation) | Clients need to know the target is the line-item collection. |
| Parent resource in a hierarchy | `up` | A parent relationship is already defined. |
| Resource describing the context | `describedby` | The target provides a description of the context. |
| Resource that is the subject of the context | `about` | The context is about the target. |
| Alternative version of the context | `alternate` | The target is an alternative representation or resource. |
| Attached, potentially large resource | `enclosure` | The target is an enclosed resource needing special handling. |
| Preview resource for the context | `preview` | The target is a preview. |

For example, if an order belongs to a customer, using the `customer` relation is clearer than `related`. If a document has a supplementary help page with no more specific relationship concept, `related` can express it sufficiently.

## 5. Using IanaLinkRelations.RELATED in Spring HATEOAS

Spring HATEOAS represents relations with `LinkRelation`. IANA relations are provided as constants in `IanaLinkRelations`. For `related`, use `IanaLinkRelations.RELATED` instead of typing the string in multiple places.

Example creating a link to a related support resource:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link relatedLink = linkTo(methodOn(SupportController.class)
        .orderHelp(order.getId()))
        .withRel(IanaLinkRelations.RELATED)
        .withTitle("Order support guide");
```

`methodOn(...)` references the controller method so Spring HATEOAS can build the URI from the mapping and arguments. It does not execute the `orderHelp(...)` endpoint. `withRel(IanaLinkRelations.RELATED)` attaches the standard IANA relation; `withTitle(...)` adds a human-readable label for the link.

`IanaLinkRelations.RELATED` has type `LinkRelation`. If the corresponding string is needed, Spring HATEOAS also provides `IanaLinkRelations.RELATED_VALUE`, which has the value `related`. When creating links in code, prefer the `LinkRelation` constant to avoid typos and preserve type consistency.

## 6. Attaching a related link to RepresentationModel or EntityModel

An assembler can create a resource model, add the `self` link, and add the `related` link:

```java
@Component
class OrderModelAssembler {

    EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        Link self = linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel();

        Link related = linkTo(methodOn(SupportController.class)
                .orderHelp(order.getId()))
                .withRel(IanaLinkRelations.RELATED)
                .withTitle("Related support information");

        return EntityModel.of(view, self, related);
    }
}
```

In this example, `self` identifies the order representation; `related` leads to the support resource. The two links have distinct semantics even though both appear in `_links`.

If the model has already been created, links can be added with `model.add(relatedLink)`. This works well when an assembler or processor has extra context to decide whether to advertise the link.

## 7. Related in HAL JSON

In HAL JSON, the link relation becomes a property name inside `_links`. A simple response can look like this:

```json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "related": {
      "href": "/support/orders/order-42",
      "title": "Related support information"
    }
  }
}
```

`href` is the URI the client follows when it wants to discover the related resource. `title` is an optional label; it helps humans understand the link without replacing the relation's semantics. If a client needs machine logic based on the target resource type, use an explicit relation instead of relying on `title`.

HAL can represent a single link as an object and multiple links with the same relation as an array. Clients should therefore accept both shapes when a relation may appear multiple times.

## 8. A context can have multiple related links

A resource can relate to several different resources. For example, an order might link to a delivery guide, a return policy, and a payment support page. If the API does not need to distinguish those types with separate relations, it can advertise multiple links sharing the `related` relation.

```java
EntityModel<OrderView> model = EntityModel.of(view, selfLink);

model.add(
        linkTo(methodOn(SupportController.class)
                .deliveryHelp(order.getId()))
                .withRel(IanaLinkRelations.RELATED)
                .withTitle("Delivery guide"),
        linkTo(methodOn(SupportController.class)
                .returnPolicy(order.getId()))
                .withRel(IanaLinkRelations.RELATED)
                .withTitle("Return policy"),
        linkTo(methodOn(SupportController.class)
                .paymentHelp(order.getId()))
                .withRel(IanaLinkRelations.RELATED)
                .withTitle("Payment support")
);
```

A HAL response can represent multiple links as an array:

```json
{
  "_links": {
    "related": [
      {
        "href": "/support/orders/order-42/delivery",
        "title": "Delivery guide"
      },
      {
        "href": "/support/orders/order-42/returns",
        "title": "Return policy"
      },
      {
        "href": "/support/orders/order-42/payment",
        "title": "Payment support"
      }
    ]
  }
}
```

If the client needs to pick a link based on a specific role, multiple links sharing the `related` relation may not provide enough information. In that case, use specialized relations such as `delivery-help`, `return-policy`, or `payment-help` following the API's extension relation convention. You can continue using `title` to display user-friendly labels.

## 9. A related link is not an embedded resource

Links and embedded resources serve different purposes:

| Representation | Location in HAL | Meaning |
| --- | --- | --- |
| Related link | `_links.related` | Advertises the URI of a related resource. |
| Embedded resource | `_embedded` | Includes the representation of a child/related resource in the current response. |

For example, `related` can point to a support page without including the support page's content in the order response. The client only fetches that resource when needed.

Do not embed a resource merely because it has the `related` relation. Embedding decisions should be based on client needs, payload size, caching, and representation boundaries. Conversely, if a resource is embedded, the API can still provide a link so clients can access that resource directly.

## 10. Related does not describe an HTTP method or affordance

A relation states the relationship between the link target and the context. It does not tell the client whether to send GET, POST, PATCH, or DELETE. With a `related` link, clients typically follow the URI to retrieve the resource, yet the relation's semantics do not guarantee a specific method or payload.

If a link represents an actionable operation, consider Spring HATEOAS affordances to describe the method, target, and input metadata. The relation can be an action name matching the API contract, or a standard relation like `edit` when the semantics fit. Do not use `related` as a generic substitute for action links.

For example, an order resource may have a `related` link to a support guide and a `cancel` affordance describing the cancellation operation. The two serve different purposes and should not be collapsed into the same relation.

## 11. Combining related with other Link attributes

Spring HATEOAS `Link` supports additional Web Linking attributes depending on the API's needs:

```java
Link related = linkTo(methodOn(SupportController.class)
        .orderHelp(order.getId()))
        .withRel(IanaLinkRelations.RELATED)
        .withTitle("Order handling guide")
        .withType(MediaType.TEXT_HTML_VALUE);
```

Some attributes that may be useful:

| Attribute | Purpose |
| --- | --- |
| `title` | Human-readable label describing the link. |
| `type` | Hint for the media type of the representation at the target. |
| `hreflang` | Hint for the language of the target resource. |
| `name` | Distinguishes links sharing a relation in certain formats/applications. |
| `deprecation` | URI providing information about the relation/link being deprecated. |
| `profile` | Reference to a profile describing the semantics of the target representation. |

These attributes add metadata to the link; they do not change the definition of the IANA `related` relation. For example, `title` does not turn `related` into `customer`, and `type` does not guarantee the server will always return that media type.

## 12. Conditionally using related based on state or data

Not every resource has the same related links. You can advertise a link only when the target exists or when it is helpful for the current state.

```java
EntityModel<OrderView> model = EntityModel.of(view, selfLink);

if (order.getSupportCaseId() != null) {
    model.add(linkTo(methodOn(SupportCaseController.class)
            .one(order.getSupportCaseId()))
            .withRel(IanaLinkRelations.RELATED)
            .withTitle("Related support case"));
}
```

If there is no support case, do not generate a link to a fake URI. If a link depends on user permissions, decide whether to advertise it according to an appropriate policy. However, the target endpoint must still authenticate and authorize incoming requests on its own; exposing a link does not grant access permission.

When multiple distinct resource types are advertised using `related`, clients need a way to differentiate them if the workflow requires it. You can use specialized relations, `name`, `title`, or resource metadata depending on the level of automation the client needs.

## 13. Checking related links in the model with Java

Spring HATEOAS allows querying links by relation:

```java
assertThat(model.hasLink(IanaLinkRelations.RELATED)).isTrue();

List<Link> relatedLinks = model.getLinks(IanaLinkRelations.RELATED);
assertThat(relatedLinks).hasSize(2);
```

`getLinks(...)` returns all links carrying the specified relation. This is useful when a model has multiple `related` links. If only a single link is expected, `getLink(...)` can be used to obtain an `Optional<Link>`; do not assume a relation appears only once if the contract allows multiple targets.

Tests should verify both `href` and the relation. A link might have the right relation with the wrong URI, or the right URI with the relation mistakenly set to `self` or `customer`.

## 14. Testing related in HAL with MockMvc

An integration test can verify that the relation and URI serialize properly:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(endsWith("/orders/" + orderId)))
    .andExpect(jsonPath("$._links.related.href")
            .value(endsWith("/support/orders/" + orderId)));
```

If the response has multiple `related` links, assert each element in the array or parse the JSON into a `JsonNode` and iterate through `related`. Do not write tests that depend on array ordering unless the API guarantees link order.

Cases that should be tested:

- Model with a single `related` link.
- Model with multiple links sharing the same relation.
- Related target does not exist so the link is omitted.
- Link is advertised only when policy permits.
- Specialized relation is used when clients need to distinguish the target type.
- `_links.related` is not confused with `_embedded`.
- Target link works and the endpoint still enforces authorization independently.

## 15. Common mistakes when using the related relation

**Using related for every association.** If clients need to know the target is a customer, line item, or invoice, use specialized relations such as `customer`, `items`, or `invoice`.

**Using related instead of self.** A link pointing to the current resource itself requires the `self` relation.

**Assuming related defines a parent/child relationship.** This relation only states that the target is related; use `up` or a specialized relation when a hierarchy is defined.

**Assuming related is an action.** Relations do not describe HTTP methods or payloads. Use affordances when advertising how to execute an operation.

**Confusing a related link with an embedded resource.** `_links.related` only advertises a URI; `_embedded` contains embedded representations.

**Using title in place of semantics.** `title` is a display label; clients needing stable semantics should rely on specialized relations.

**Assuming there is only one related link.** A context can link to multiple resources with the same relation; clients and tests must support the HAL array form.

**Treating a link as access permission.** The target endpoint must still authenticate and authorize every request.

## 16. Practice exercise and completion criteria

Add related links to an order management API:

1. Create `OrderModelAssembler` returning `EntityModel<OrderView>` with a `self` link.
2. Create an order support endpoint and add a link to that endpoint using `IanaLinkRelations.RELATED`.
3. Add `title` so clients have a display label.
4. Create two or three related support resources and test multiple links sharing the relation.
5. Verify how HAL represents a single link and multiple links in `_links.related`.
6. Try an association with a specialized relation such as `customer` and compare client clarity against `related`.
7. Confirm that a `related` link does not unintentionally create an embedded resource.
8. Advertise the link only when the target resource exists and the user is permitted to discover it.
9. Write unit tests using `hasLink`/`getLinks` and integration tests using MockMvc.
10. Verify that the target endpoint still protects the resource with authorization independent of the link.

You understand the `related` relation when you can explain its general semantics, choose the right situations to link to related resources, use `IanaLinkRelations.RELATED`, distinguish it from `self` and specialized relations, handle multiple links with the same relation, and test HAL responses. Using `related` within its proper scope helps an API provide supplemental navigation without assigning a misleadingly specific meaning to the relationship.

## Official references

- [IANA Link Relations Registry](https://www.iana.org/assignments/link-relations)
- [RFC 4287 – Atom Syndication Format, link relation types](https://www.rfc-editor.org/rfc/rfc4287)
- [Spring HATEOAS Reference Documentation – Link relations](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.link-relations)
- [IanaLinkRelations API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [LinkRelation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
