# Inspecting Relations

A HAL response from an order API might contain the links `self`, `orders`, `customer`, and `next`. The client needs to know which link points to the order itself, which leads back to the list, which opens the customer profile, and which moves to the next page. That information lives in the **link relation** (`rel`). In Spring HATEOAS, `LinkRelation` represents the relation name, while `Link` holds the relation along with the target URI and other metadata.

Inspecting a relation means verifying that a link carries the exact relation expected by the API contract. You can check it directly in Java using `LinkRelation`, `IanaLinkRelations`, and `RepresentationModel` methods, or verify serialized HAL JSON using MockMvc. This catches cases where a link exists but is attached to the wrong `rel`, causing clients to navigate incorrectly or fail to recognize capabilities.

## What Does a Relation Describe?

A link represents a relationship between the current resource and a target resource. A link typically has these components:

| Component | Question | Example |
| --- | --- | --- |
| `rel` | How does the target relate to the current resource? | `self`, `next`, `orders`, `customer` |
| `href` | Where does the client access the target? | `/api/orders/ord-1042` |
| `title` | What label can describe the link? | `Order details` |
| `type` | Which media type is expected at the target? | `application/hal+json` |

`rel` is the semantic part of a link. For example, two links can have completely different URIs yet share the `orders` relation, because both lead to an order collection in different contexts. Conversely, two links with very similar URIs can carry completely different relations.

Clients should identify links by relation and follow the provided `href`. Do not infer relationships solely from the path, title, or position of a link in JSON. URIs may change when the server reorganizes endpoints; relations can maintain stable semantics so clients continue working.

## LinkRelation in Spring HATEOAS

`LinkRelation` is a value type representing a relation. It separates the relation identifier from the `Link` object, enabling application code to compare and process relationships without string manipulation everywhere.

You can create a custom relation with `LinkRelation.of(...)`:

```java
import org.springframework.hateoas.LinkRelation;

LinkRelation ordersRelation = LinkRelation.of("orders");
```

A link can be created with that relation:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

LinkRelation ordersRelation = LinkRelation.of("orders");

Link orders = Link.of("/api/orders")
    .withRel(ordersRelation.value());
```

`Link.getRel()` returns a `LinkRelation`; `value()` extracts the relation string for logging, display, or integration with string-based APIs. When comparing in Java code, prefer comparing relation objects rather than manually normalizing strings.

```java
boolean isOrdersLink = orders.getRel().equals(ordersRelation);
```

Relations are part of the hypermedia contract. Relation names should be agreed upon between server and client, have clear semantics, and never be reused for a different meaning.

## IANA Standard Relations and Extension Relations

Many common relations are registered by IANA in the Web Link Relations registry. Spring HATEOAS provides `IanaLinkRelations` with constants for standard relations. Using these constants avoids typos and makes intent clear in code.

Some commonly used relations:

| Spring HATEOAS Constant | Relation Value | Common Meaning |
| --- | --- | --- |
| `IanaLinkRelations.SELF` | `self` | The current resource |
| `IanaLinkRelations.NEXT` | `next` | The next page or item |
| `IanaLinkRelations.PREV` | `prev` | The previous page or item |
| `IanaLinkRelations.FIRST` | `first` | The first page |
| `IanaLinkRelations.LAST` | `last` | The last page |
| `IanaLinkRelations.RELATED` | `related` | A related resource |
| `IanaLinkRelations.SEARCH` | `search` | Related search entry point |
| `IanaLinkRelations.EDIT` | `edit` | Edit link according to media type/contract semantics |

Example of creating a next-page link:

```java
Link next = Link.of("/api/orders?page=2")
    .withRel(IanaLinkRelations.NEXT.value());
```

Domain relations like `orders`, `customer`, or `cancel` can be extension relations defined by the API. `LinkRelation.of("orders")` lets Spring HATEOAS represent this short name. However, according to Web Linking rules, an extension relation used as a relation type should be identified by an absolute URI; HAL can use CURIEs to represent URI relations in a shorter form. For public APIs or those needing cross-organization interoperability, prefer URI relations with documented, stable semantics. If using internal short names, establish clear conventions between server and client.

Do not invent custom names that collide with registered IANA relations while carrying a different meaning. When an extension relation is needed, API documentation should explain the relationship, the target resource, and how clients should use it.

## Inspecting an Individual Link

Since `Link.getRel()` returns a `LinkRelation`, you can compare it with the expected relation:

```java
Link self = Link.of("/api/orders/ord-1042").withSelfRel();

boolean isSelf = self.getRel().equals(IanaLinkRelations.SELF);
boolean isNext = self.getRel().equals(IanaLinkRelations.NEXT);
```

In this example, `isSelf` is `true` and `isNext` is `false`. Checking the relation does not verify that the target URI is correct; if the contract requires both, check `getHref()` separately.

```java
assertThat(self.getRel()).isEqualTo(IanaLinkRelations.SELF);
assertThat(self.getHref()).isEqualTo("/api/orders/ord-1042");
```

For extension relations, create the expected `LinkRelation` and compare:

```java
LinkRelation customerRelation = LinkRelation.of("customer");

assertThat(customerLink.getRel()).isEqualTo(customerRelation);
```

Do not inspect `title` to conclude that a relation is correct. Titles can be translated or reworded without changing the relation.

## Inspecting Relations in RepresentationModel

Spring HATEOAS models such as `EntityModel`, `CollectionModel`, and subclasses of `RepresentationModel` can all contain links. `RepresentationModel` provides convenience methods to check and retrieve links by relation.

Example with `EntityModel<OrderView>`:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;

EntityModel<OrderView> model = orderAssembler.toModel(order);

boolean hasSelf = model.hasLink(IanaLinkRelations.SELF);

model.getLink(IanaLinkRelations.SELF).ifPresent(link -> {
    System.out.println("Self URI: " + link.getHref());
});
```

`hasLink(...)` is suitable when you only need to know whether the relation exists. `getLink(...)` returns an `Optional<Link>`, fitting cases where the link may be absent depending on resource state or caller permissions.

If the contract mandates that a `self` link must exist, you can use `getRequiredLink(...)`. This method explicitly signals that a missing link is a contract violation and throws an exception if not found:

```java
Link self = model.getRequiredLink(IanaLinkRelations.SELF);
```

Only use `getRequiredLink(...)` when a missing relation is truly an error. For optional links such as `cancel`, `next`, or `returns`, use `hasLink(...)` or `getLink(...)` to handle the unavailable case gracefully.

## Iterating and Inspecting Multiple Links

A model can have multiple links with different relations. You can iterate over the link collection to inspect the published relations:

```java
for (Link link : model.getLinks()) {
    System.out.printf("rel=%s href=%s%n",
        link.getRel().value(),
        link.getHref());
}
```

This is useful when debugging responses or inspecting the relation set. In business code, query specific relations using `hasLink(...)` or `getLink(...)` instead of relying on link ordering.

If the API allows multiple links with the same relation, never assume every relation has exactly one target. When you need to process all links, iterate over `model.getLinks()` and filter by `link.getRel()`. This is helpful for documentation links, multiple download variants, or multiple related resources of the same kind.

## Relations in CollectionModel

For collections, relations can exist at two levels:

- **Collection-level relations:** `self`, `search`, `create`, `next`, or `profile`.
- **Item-level relations:** `self`, `customer`, `cancel`, or other relations added to each `EntityModel`.

Example verifying collection-level and item-level links:

```java
CollectionModel<EntityModel<OrderView>> collection =
    orderAssembler.toCollectionModel(orders);

assertThat(collection.hasLink(IanaLinkRelations.SELF)).isTrue();

EntityModel<OrderView> first = collection.getContent().iterator().next();
assertThat(first.hasLink(IanaLinkRelations.SELF)).isTrue();
```

A collection may be empty, so do not call `iterator().next()` without first checking that elements exist. In real tests, verify collection links independently of whether the collection has items; only assert item-level links when elements are present.

An easily confused concept is the `_embedded` relation in HAL. `@Relation` and relation provider settings can control the collection name used when embedding items. That name is not the same as a link relation inside `_links`. For instance, `_embedded.orders` names the embedded item array, whereas `_links.orders` is a link relation with its own `href`.

## Inspecting Relations in HAL JSON

When responses use HAL (`application/hal+json`), relations become key names in the `_links` object. Example:

```json
{
  "id": "ord-1042",
  "_links": {
    "self": {
      "href": "/api/orders/ord-1042"
    },
    "orders": {
      "href": "/api/orders"
    },
    "customer": {
      "href": "/api/customers/cus-73"
    }
  }
}
```

In this response, `self`, `orders`, and `customer` are relations. `href` is the link target. Clients read the right relation to decide which link to follow.

With MockMvc, you can inspect relations using JSONPath:

```java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists());
```

If the `cancel` relation only appears when the order is `PENDING`, test both states:

```java
mockMvc.perform(get("/api/orders/{id}", pendingOrderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel.href").exists());

mockMvc.perform(get("/api/orders/{id}", shippedOrderId)
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

These tests safeguard the hypermedia contract: the relation appears when the action is available and disappears when it is no longer valid. However, the server must still enforce authorization and state checks when the endpoint is called directly; omitting a link is not a security mechanism.

## Relations and CURIEs in HAL

For APIs with many extension relations, CURIEs (*Compact URIs*) can write URI relations in a shorter form in HAL. For example, the full relation might be `https://api.example.com/rels/orders`, while the compacted form is `ex:orders`.

CURIEs keep responses concise and tie relations to a documentable namespace. Clients need to know how to expand CURIEs or follow the corresponding profile link; do not treat `ex:orders` as a standard IANA relation.

Spring HATEOAS supports CURIEs via `CurieProvider` and appropriate hypermedia configuration. Use them only when the API genuinely has multiple extension relations needing a namespacing convention. For just a few simple relations, stable relation names with API documentation can be easier to manage.

## Naming Relations Stably

Relations are part of a contract clients may depend on long-term. When designing relations:

1. **Prefer IANA relations when semantics match:** use `self`, `next`, `prev`, `first`, or `last` for standardized roles.
2. **Choose domain-meaningful custom names:** such as `orders`, `customer`, or `cancel`; avoid vague names like `link1` or `data2`.
3. **Use URI relations when interoperability is needed:** URIs allow global identification and provide documentation for extension relationships.
4. **Never change the meaning of a published relation:** if semantics must change, introduce a new relation or follow a clear migration path.
5. **Do not let clients depend on URLs:** paths can change while relations and navigation contracts remain intact.
6. **Do not use `title` as a key:** titles may be localized; the relation is the semantic identifier.

A relation should describe the relationship between the current resource and the target resource, not just the action of a UI button. When you need to describe operation details such as the HTTP method or request body, use affordances and supporting media types rather than stuffing everything into the relation name.

## Common Pitfalls When Inspecting Relations

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Inspecting `href` to infer the relation | Path changes break clients even when semantics are unchanged. | Check `Link.getRel()` or the relation in `_links`. |
| Using `title` to identify the relationship | Localization or wording changes break client logic. | Use `LinkRelation` and `rel`. |
| Scattering raw IANA relation strings | Prone to typos and hard to standardize. | Use `IanaLinkRelations` constants. |
| Calling `getRequiredLink` for optional relations | Valid state-dependent responses missing the link cause exceptions. | Use `hasLink` or `getLink` for optional links. |
| Assuming collections are always non-empty | Tests or code fail on empty collections. | Check for emptiness before accessing items. |
| Confusing `_embedded` relations with `_links` relations | Clients access the wrong part of the HAL structure. | Distinguish embedded collection names from navigation link relations. |
| Changing a published relation without transition | Older clients cannot locate expected links. | Keep old relations during a deprecation period or roll out new relations cleanly. |

## Key Takeaways

- `LinkRelation` represents a relation; `Link` holds the relation, `href`, and link metadata.
- Use `IanaLinkRelations` for standard relations such as `SELF`, `NEXT`, `PREV`, `FIRST`, and `LAST`.
- Use `LinkRelation.of(...)` for extension relations and compare relations rather than parsing titles or paths.
- `RepresentationModel.hasLink(...)`, `getLink(...)`, and `getRequiredLink(...)` inspect links by relation.
- `CollectionModel` has collection-level relations and can contain items with their own links.
- In HAL, relations appear as keys in `_links`; `_embedded` relations name embedded collections and serve a different role.
- Test both present and absent relations by state, and verify `href` when required by the contract.
- Keep relations stable so clients can evolve with the API without depending on internal URL structures.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – LinkRelation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/LinkRelation.html)
- [Spring HATEOAS API – IanaLinkRelations](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/IanaLinkRelations.html)
- [Spring HATEOAS API – RepresentationModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html)
- [IANA – Link Relations](https://www.iana.org/assignments/link-relations/link-relations.xhtml)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288)
