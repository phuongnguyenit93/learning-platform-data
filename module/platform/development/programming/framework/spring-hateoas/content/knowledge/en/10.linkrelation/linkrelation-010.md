# Managing Relations Consistently

In a REST API built with Spring HATEOAS, a link relation (`rel`) is the name describing the relationship between the current resource and the link's target. When multiple controllers and assemblers generate links, relations must be managed consistently so clients can recognize the exact same semantics in every response.

Spring HATEOAS provides `LinkRelation` as a dedicated type for relations, alongside `IanaLinkRelations` for standard relationships. Instead of scattering strings like `"customer"`, `"invoice"`, or `"cancel"` across many classes, the application can define a centralized vocabulary and reuse it across assemblers and contract tests. This reduces typos, prevents different names from representing the same meaning, and keeps the hypermedia contract stable as the API evolves.

## Why Manage Relations Consistently?

Suppose a sales API has `Order`, `Invoice`, and `Customer` resources. Multiple endpoints may create links to the same resource type. If the development team uses `customer`, `client`, `buyer`, and `customer-info` inconsistently in different places, clients have to understand multiple names for the exact same relationship.

A consistent vocabulary helps:

- **Improve client discoverability:** the same meaning is published with the same relation across related responses.
- **Reduce string-related bugs:** constants or the `LinkRelation` type curb typos and casing/naming discrepancies.
- **Enable controlled change:** the team has a single place to see which relations the API publishes.
- **Clarify contract testing:** tests can verify that key relations appear under the right conditions.
- **Support multiple teams:** controllers, assemblers, and submodules share a common convention.

For example, an API might agree on the following vocabulary:

| Relation | Consistent Meaning | Usage Example |
|---|---|---|
| `self` | The current resource | Self link of an order |
| `customer` | Customer related to the resource | From an order to its customer |
| `orders` | Collection of orders | From a customer to their orders list |
| `invoice` | Invoice of the resource | From an order to its invoice |
| `cancel` | Order cancellation interaction target | From a pending order |
| `next` | Next part of a collection | Next page |

A relation must be understood from the perspective of the source resource. `customer` can be used on both an order and an invoice if both lead to the related customer. If two links have different semantics, give them distinct relations and document the difference clearly.

## What Is LinkRelation?

`LinkRelation` is Spring HATEOAS's value type representing a relation name. You can create a relation from a string using `LinkRelation.of(...)`:

```java
import org.springframework.hateoas.LinkRelation;

LinkRelation customer = LinkRelation.of("customer");
LinkRelation invoice = LinkRelation.of("invoice");
```

Once you have a relation, use it when building links:

```java
Link customerLink = linkTo(
        methodOn(OrderController.class).customer(orderId)
).withRel(customer);
```

`LinkRelation` lets you express relations with a dedicated type instead of passing arbitrary strings across classes. It does not generate URLs or verify that an endpoint exists. The link target is still created separately, typically with `linkTo(methodOn(...))`; the relation only defines the link's meaning.

## Using IanaLinkRelations for Standard Relationships

Standard relations are registered in the IANA Link Relation Types Registry. Spring HATEOAS provides `IanaLinkRelations` so you can use standard names without typing raw strings.

Example:

```java
import org.springframework.hateoas.IanaLinkRelations;

Link self = linkTo(methodOn(OrderController.class).one(orderId))
        .withRel(IanaLinkRelations.SELF);

Link next = linkTo(methodOn(OrderController.class).page(1))
        .withRel(IanaLinkRelations.NEXT);
```

For self-referencing links, `withSelfRel()` is a concise shorthand:

```java
Link self = linkTo(methodOn(OrderController.class).one(orderId))
        .withSelfRel();
```

Only use a standard relation when the actual meaning matches its definition. For example, `next` is meant for the next part in a navigation sequence; do not use `next` to represent a payment operation. When no standard relation fits, define an extension relation.

## Creating a Shared Relation Vocabulary

For application-specific relations, gather definitions into a dedicated class or package. Example:

```java
package com.example.api.hypermedia;

import org.springframework.hateoas.LinkRelation;

public final class ApiRelations {

    public static final LinkRelation CUSTOMER =
            LinkRelation.of("customer");

    public static final LinkRelation ORDERS =
            LinkRelation.of("orders");

    public static final LinkRelation INVOICE =
            LinkRelation.of("https://api.example.com/rels/invoice");

    public static final LinkRelation CANCEL =
            LinkRelation.of("https://api.example.com/rels/cancel");

    private ApiRelations() {
    }
}
```

The `ApiRelations` class serves as the API's vocabulary. Short relations like `customer` or `orders` are suitable when client and server follow an agreed internal contract. For public APIs or multi-organization integrations, extension relations should use absolute URIs to prevent naming collisions and provide global identifiers. The URI identifying a relation does not have to be an endpoint URL; the link's `href` still holds the target resource address.

Avoid creating a giant constants class holding every string in the application. In a large API, you can organize the vocabulary by domain such as `OrderRelations`, `CustomerRelations`, and `CatalogRelations`, while maintaining shared naming rules and avoiding duplicate definitions. Only split classes when relation groups genuinely have different scopes and owners.

## Using the Vocabulary in Assemblers

An assembler is the right place to convert domain objects into representations and attach links according to business rules. Using defined relations ensures assemblers publish a consistent contract.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        var id = order.getId();

        EntityModel<OrderResponse> model = EntityModel.of(
                new OrderResponse(id, order.getStatus().name(), order.getTotal()),
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
                linkTo(methodOn(OrderController.class).customer(id))
                        .withRel(ApiRelations.CUSTOMER)
        );

        if (order.hasInvoice()) {
            model.add(linkTo(methodOn(OrderController.class).invoice(id))
                    .withRel(ApiRelations.INVOICE));
        }

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel(ApiRelations.CANCEL));
        }

        return model;
    }
}
```

The `customer(...)`, `invoice(...)`, and `cancel(...)` methods are illustrative controller endpoints. The assembler uses the shared vocabulary for every order. The `invoice` and `cancel` links only appear when their corresponding business conditions hold. Centralized relations do not replace permission and state checks on the endpoint when requests arrive.

If a relation is used across multiple assemblers, all usage sites should reference the same definition. When a relation changes, the development team can locate all usages via the constant name rather than scanning for string literals.

## Using Relations to Inspect Links on Models

`RepresentationModel` provides methods to check and retrieve links by relation. You can use your defined vocabulary directly to avoid scattered string checks:

```java
boolean hasCustomer = model.hasLink(ApiRelations.CUSTOMER);
boolean hasInvoice = model.hasLink(ApiRelations.INVOICE);

Optional<Link> invoiceLink = model.getLink(ApiRelations.INVOICE);
```

`hasLink(...)` is useful when verifying whether a model advertises a capability. `getLink(...)` returns an `Optional`, fitting state-dependent links. For relations that must always be present by contract, use `getRequiredLink(...)` to get a clear error if the model is missing the link.

Do not use `getRequiredLink(...)` for optional relations like `cancel` or `invoice` if those links only appear when business conditions are met.

## Distinguishing LinkRelation from Collection Relations

In HAL, key names inside `_links` are link relations. Key names inside `_embedded` are collection relations used to identify embedded representation sets. The two concepts are related but serve different purposes.

Example:

```java
@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {
    // Order representation fields.
}
```

`collectionRelation = "orders"` names the embedded list inside `_embedded`. A link from a customer to the orders list can still use `ApiRelations.ORDERS` inside `_links`. Naming should align between the two places, but do not confuse `@Relation` with `LinkRelation`: the annotation controls relation names for representations/collections, while `LinkRelation` represents the relation of a link.

## Managing Relation Changes and Client Compatibility

Relations are part of the API contract. Clients typically locate links by relation, so renaming or changing the semantics of a relation can prevent older clients from discovering capabilities.

Guidelines when making changes:

1. **Never reuse an old name for a new meaning.** If `invoice` used to mean an invoice, never repurpose it for a delivery slip.
2. **Keep the old relation during a transition period when needed.** You can publish both the old and new relations while clients upgrade, provided both point to the same capability and maintaining both causes no ambiguity.
3. **Define a new relation when semantics change.** Give the new relation a distinct name or URI so clients can clearly tell them apart.
4. **Document the relation lifecycle.** Note the version in which a relation was added, superseded, or discontinued.
5. **Test critical client contracts.** Ensure essential relations still appear and links still point to the right resources.

Changing `href` does not necessarily break the contract as long as `rel` and semantics stay intact. This is one of hypermedia's key benefits: clients follow relationships and server-provided URLs instead of hardcoding path construction. However, changes to resource content, media types, or endpoint behavior can still affect clients and must be managed separately.

## Testing the Relation Vocabulary

Tests should verify both the relation and the link's appearance conditions. Example with MockMvc:

```java
mockMvc.perform(get("/api/orders/{id}", pendingOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists())
    .andExpect(jsonPath("$._links['https://api.example.com/rels/cancel'].href")
            .exists());
```

For a delivered order, verify that the `cancel` link does not appear:

```java
mockMvc.perform(get("/api/orders/{id}", deliveredOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links['https://api.example.com/rels/cancel']")
            .doesNotExist());
```

If the API uses the short relation `customer`, tests can inspect `_links.customer.href`. If it uses an extension URI relation, verify the exact relation name or CURIE published by HAL. These tests catch unintended vocabulary changes, though you should also have dedicated tests for the target endpoints to ensure links lead to genuinely reachable resources.

## Common Mistakes When Managing Relations

| Mistake | Consequence | How to Handle |
|---|---|---|
| Scattering `rel` strings across assemblers | Prone to typos and inconsistency | Centralize in a shared vocabulary |
| Using multiple names for the same meaning | Clients must handle multiple cases | Pick one stable relation per semantic concept |
| Using a standard relation against its definition | Clients misinterpret the link | Use `IanaLinkRelations` in the right context |
| Using short names in public integrations without convention | Risk of name collisions | Use extension URI relations |
| Changing the meaning of a published relation | Breaks client behavior | Introduce a new relation and manage the transition |
| Using `getRequiredLink` on optional links | Errors occur when the link is legitimately absent | Use `getLink` or `hasLink` |
| Confusing collection relations with link relations | Wrong naming placement in HAL | Distinguish `@Relation` and `LinkRelation` |

## Workflow for Managing Relations in a Project

When adding a new relation, the team can follow this workflow:

1. Clearly identify the source resource, target resource, and relationship meaning.
2. Check the IANA registry to see if a suitable standard relation exists.
3. If it is a custom relation, choose a consistent name; use an absolute URI when cross-system interoperability is needed.
4. Add the relation to a shared vocabulary such as `ApiRelations`.
5. Use that relation in assemblers or link builders, avoiding new string literals.
6. Update contract documentation and rules for when the link appears.
7. Add tests verifying the relation, link target, and business conditions.
8. When changing a published relation, establish a compatibility and migration plan for clients.

## Conclusion

Managing relations consistently gives a hypermedia API a stable vocabulary for clients to discover resources and actions. Spring HATEOAS provides `LinkRelation` for custom relations and `IanaLinkRelations` for standard relationships. Centralizing relation definitions in a vocabulary, reusing them in assemblers, distinguishing link relations from collection relations, and testing the contract help reduce bugs while letting the API evolve without coupling clients to internal URL structures.
