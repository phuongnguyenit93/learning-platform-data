# Relations for Associations in Spring HATEOAS

In a domain model, resources typically relate to each other: an order belongs to a customer, an order has many line items, a product belongs to many categories, or a user participates in many groups. When exposing those relationships via a REST API, Spring HATEOAS uses link relations (`rel`) to describe the meaning of each link in a representation.

A relation tells the client what kind of resource or capability a link leads to. For example, the `customer` relation can lead from an order to the customer who owns it; the `items` relation leads to the line-item collection. Clients rely on relations to explore the API without constructing URIs from Java property names or database structures.

This lesson explains how to choose relations for one-to-one, many-to-one, one-to-many, and many-to-many associations; how to build links with Spring HATEOAS; when to embed data; and how to keep relation names stable in the API contract.

## 1. Relations Describe the Relationship Between Resource and Target Link

A hypermedia link has two essential parts:

- `href`: the URI of the target resource.
- `rel`: the relationship between the current representation and the resource at that URI.

Example order representation:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "customer": {
      "href": "/customers/7"
    },
    "items": {
      "href": "/orders/42/items"
    }
  }
}
```

Here, `self` points to the order itself; `customer` describes the relationship from the order to the customer; `items` describes the relationship to the order's collection of line items. A relation is not a table name, field name, or ORM relationship annotation. It is part of the hypermedia contract that clients use to interpret links.

A relation also does not describe full HTTP operations on its own. A plain HAL link provides a relation and a URI; clients need an API contract or suitable affordances to learn the method, payload, and preconditions when those details are not self-evident.

## 2. Domain Associations Do Not Directly Dictate API Relations

A relationship in Java/JPA describes how the application stores or accesses data. A relation in a representation describes how clients discover resources. The two concepts are related, yet do not have to mirror each other.

Example domain model:

```java
class Order {
    private Customer customer;
    private List<OrderItem> items;
}

class Customer {
    private List<Order> orders;
}
```

The API can expose:

- From `Order` to `Customer` with relation `customer`.
- From `Order` to the `OrderItem` collection with relation `items`.
- From `Customer` to the `Order` collection with relation `orders`.

There is no need to serialize the bidirectional object graph directly. The order representation can have a `customer` link; the customer representation can have an `orders` link. Clients only fetch related resources when needed.

```mermaid
flowchart LR
    O[Order representation] -->|customer| C[Customer resource]
    O -->|items| I[Order items collection]
    C -->|orders| OC[Customer orders collection]
```

## 3. Choosing Relations for One-to-One and Many-to-One Associations

For a one-to-one or many-to-one relationship, the current resource usually links to a single target resource. Use a relation name that describes the target resource's role in the current context.

Examples:

| Current resource | Association | Suggested relation | Target URI |
| --- | --- | --- | --- |
| Order | Owning customer | `customer` | `/customers/7` |
| Order | Shipping address | `shipping-address` | `/addresses/18` |
| Invoice | Related order | `order` | `/orders/42` |
| Employee | Department | `department` | `/departments/3` |

Relations should use nouns that are meaningful to clients. For example, `customer` is clearer than `customerId`, because the link leads to the customer resource rather than merely providing an ID value.

If the association is optional, only add the link when the related resource actually exists and the client is permitted to discover it. If the association is required, the link can usually appear on every representation of that resource type.

## 4. Choosing Relations for One-to-Many Associations

For a one-to-many relationship, the current resource links to a collection. Use a plural relation or collection name representing the target set of resources.

Examples:

| Current resource | Association | Suggested relation | Target URI |
| --- | --- | --- | --- |
| Order | Line items | `items` | `/orders/42/items` |
| Customer | Orders | `orders` | `/customers/7/orders` |
| Department | Department employees | `employees` | `/departments/3/employees` |
| Blog | Articles | `articles` | `/blogs/5/articles` |

A link to a collection does not mean every item must be embedded in the current representation. Clients can follow the relation to fetch the collection, then follow each item's self link.

If a collection is embedded directly, define the embedded relation and bound item count or nesting depth. For large lists, linking to a collection endpoint is usually preferable to embedding everything.

## 5. Choosing Relations for Many-to-Many Associations

For a many-to-many relationship, each side can link to the collection of resources on the other side. For example, a product belongs to many categories and a category contains many products:

```mermaid
flowchart LR
    P[Product] -->|categories| PC[Product categories]
    C[Category] -->|products| CP[Category products]
```

Relations should be named from the viewpoint of the current resource:

- From a product to its category collection: `categories`.
- From a category to its product collection: `products`.

Do not use a generic relation such as `associations` for every relationship if clients need to distinguish their meanings. Specific relations let clients tell which link leads to categories and which leads to products without guessing from URIs.

If a many-to-many association has its own attributes, such as a user's role in a group or a product's position in a category, consider representing that association as its own resource. Links can then point to the collection of association resources rather than only to the two endpoints of the relationship.

## 6. Using Standard Relations When Semantics Match

Spring HATEOAS provides `IanaLinkRelations` for common registered relations such as `SELF`, `NEXT`, `PREV`, and `RELATED`. Use standard relations when a link's semantics truly match that relation's definition.

Example self link:

```java
model.add(linkTo(methodOn(OrderController.class).one(orderId))
        .withRel(IanaLinkRelations.SELF));
```

For specific associations like customer or line items, a domain-specific relation such as `customer` or `items` usually communicates better than the generic `related` relation. `related` works when you only need to indicate a resource is related without a more specific role, but when clients need to understand the association, prefer explicit domain relations.

Never assign `self` to a link pointing to a related resource. `self` always points to the resource currently being represented; a link from an order to a customer needs the `customer` relation.

## 7. Creating Association Links with WebMvcLinkBuilder

In Spring MVC, `WebMvcLinkBuilder` builds URIs from controller mappings. Example endpoints for reading orders, customers, and line items:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        // Return order representation.
    }
}

@RestController
@RequestMapping("/customers")
class CustomerController {

    @GetMapping("/{id}")
    EntityModel<CustomerView> one(@PathVariable UUID id) {
        // Return customer representation.
    }
}

@RestController
@RequestMapping("/orders/{orderId}/items")
class OrderItemController {

    @GetMapping
    CollectionModel<EntityModel<OrderItemView>> byOrder(
            @PathVariable UUID orderId) {
        // Return order's line-item collection.
    }
}
```

The assembler creates links for the associations:

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        UUID id = order.getId();
        OrderView view = new OrderView(
                id,
                order.getStatus().name(),
                order.getTotal()
        );

        return EntityModel.of(
                view,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(order.getCustomer().getId())).withRel("customer"),
                linkTo(methodOn(OrderItemController.class)
                        .byOrder(id)).withRel("items")
        );
    }
}
```

`methodOn(...)` references the controller method to construct the URI from its mapping and parameters. It does not execute the endpoint. When mappings change, generated links reflect the updated mappings. The DTO and domain classes in the example represent application types.

## 8. Relation Names Should Describe Roles, Not Expose Implementation Details

Relation names are part of the contract between server and client. Good relation names share these traits:

- Describe the target resource's role in the current context.
- Stay stable when classes, fields, tables, or repositories are renamed.
- Are used consistently across endpoints.
- Distinguish different associations clearly.
- Do not contain internal details like table names or Java package names.

Examples to follow:

| Names to avoid | Clearer relation |
| --- | --- |
| `customerEntity` | `customer` |
| `order_customer_fk` | `customer` |
| `orderItemsList` | `items` |
| `productCategoryJoin` | `categories` or `products` depending on association direction |
| `getCustomerById` | `customer` |

A relation does not have to match a Java property name. If the domain field is `buyerAccount`, the API can still use `customer` if that is the stable term clients understand. What matters is that contract documentation explains the meaning and the server does not rename it arbitrarily.

## 9. Custom Relations and Interoperability

Relations like `customer`, `items`, or `orders` are commonly used in internal APIs or client ecosystems controlled by the same team. When designing public APIs requiring broad interoperability, consider registered relations or extension relations with absolute URI identifiers following Web Linking conventions.

Extension relations using URIs prevent naming collisions across different APIs. With HAL, CURIEs can provide shorthand syntax for long relation URIs. Spring HATEOAS supports configuring a `CurieProvider` to map short prefixes to relation documentation URIs. When using CURIEs, ensure clients understand the prefix and that relation documentation explains association semantics.

Do not switch a short relation to a new URI or prefix without considering existing clients consuming the old contract. If renaming is necessary, maintain the old relation during a transition period or release a new contract version according to your API compatibility policy.

## 10. Relations for Association Links and Embedded Resources

Links and embedded resources address two different needs:

| Representation style | Meaning | When appropriate |
| --- | --- | --- |
| `customer` link | Exposes the URI of the related customer. | Clients can fetch the customer when needed. |
| Embedded customer summary | Includes partial customer data in the current response. | Clients frequently need a few summary fields. |
| `items` link | Exposes the URI of the line-item collection. | The collection may be large or need pagination. |
| Embedded item collection | Includes items directly in the current representation. | The collection is small, bounded, and needed immediately in the same response. |

A single representation can both embed summary data and expose a link to the full resource. In that case, the embedded relation and link relation must have consistent semantics. Avoid embedding entire bidirectional object graphs, which can cause reference cycles, bloated responses, and redundant ORM queries.

When using HAL, embedded resources reside under `_embedded`; association links reside under `_links`. Not every nested object property automatically becomes a HAL embedded resource. Inspect the serializer configuration and actual response output.

## 11. Handling Optional Associations and Access Control

Not every association always exists or is always visible to every client. For instance, an order might not yet have a shipping address attached; a customer might not be allowed to view an order's payment details.

Some principles:

- If an association does not exist, do not create links to fake URIs or nonexistent resources.
- If the related resource exists yet the client is not allowed to discover it, apply a link-exposure policy consistent with application security.
- If clients need to know an association is unassigned, express that state with a data field or appropriate affordance; never create a `self` link to a nonexistent resource.
- Target endpoints must always authenticate and authorize incoming requests. A link's presence grants no access rights.

Example adding the customer link when the association has a value:

```java
OrderView view = new OrderView(
        order.getId(),
        order.getStatus().name(),
        order.getTotal()
);
EntityModel<OrderView> model = EntityModel.of(
        view,
        linkTo(methodOn(OrderController.class).one(order.getId())).withSelfRel()
);

if (order.getCustomer() != null) {
    model.add(linkTo(methodOn(CustomerController.class)
            .one(order.getCustomer().getId())).withRel("customer"));
}

return model;
```

If models are built for users with varying permissions, deciding which links to expose may need a dedicated policy/service. Avoid scattering complex authorization conditionals across many assemblers.

## 12. Testing Association Relations

Tests should verify both the relation and the target URI. Checking only `hasLink("customer")` is insufficient if the link could point to the wrong customer.

Assembler unit test:

```java
@Test
void exposesCustomerAndItemsAssociations() {
    Order order = anOrderWithCustomerAndItems(orderId, customerId);

    EntityModel<OrderView> model = assembler.toModel(order);

    assertThat(model.getRequiredLink("customer").getHref())
            .endsWith("/customers/" + customerId);
    assertThat(model.getRequiredLink("items").getHref())
            .endsWith("/orders/" + orderId + "/items");
}
```

`anOrderWithCustomerAndItems` represents a project test fixture. If link builders require a request context, set up the context in unit tests or verify URIs via HTTP tests.

Testing HAL responses with MockMvc:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href")
            .value(endsWith("/customers/" + customerId)))
    .andExpect(jsonPath("$._links.items.href")
            .value(endsWith("/orders/" + orderId + "/items")));
```

In addition, test missing associations, empty collections, access permissions, and links on individual items inside collections. If a relation has multiple links under the same name, HAL may serialize them as an array; tests must assert cardinality and contents according to the contract.

## 13. Common Mistakes When Naming Association Relations

**Using `self` for related resources.** A link from an order to a customer is not the order's self link; use the `customer` relation.

**Using one generic relation for all associations.** `related` does not help clients distinguish customer, line items, and shipping address. Use specific names whenever possible.

**Naming relations after database tables or fields.** That couples the API contract to implementation details. Name relations by resource semantics.

**Using singular for collections or plural for single items without convention.** Keep naming consistent: `customer` for one customer, `items` for a collection of line items.

**Assuming relations describe cardinality or HTTP methods.** A relation only describes the relationship; target URIs and endpoint contracts define the resource and how to access it.

**Confusing association links with embedded data.** Links publish navigation paths; embedded resources inline data into the response. Choose based on client needs and payload size.

**Changing relations arbitrarily.** Clients look up links by relation name. Renaming is a contract change and requires a compatibility policy.

**Exposing links without checking permissions.** Target endpoints must still protect resources regardless of whether a link appears.

## 14. Practice Exercise and Completion Criteria

Design an API for `Order`, `Customer`, `OrderItem`, `Product`, and `Category`:

1. Identify one-to-one, many-to-one, one-to-many, and many-to-many associations in the domain.
2. Choose relations from each resource's perspective: `customer`, `items`, `orders`, `product`, `categories`, `products`.
3. Write GET controllers for related resources and corresponding collections.
4. Use `WebMvcLinkBuilder` to create links via `linkTo(methodOn(...))`.
5. Add association links to representations in assemblers.
6. Distinguish collection links from embedded collections.
7. Handle optional associations without creating links to nonexistent resources.
8. Verify relations and `href` values with JUnit and MockMvc.
9. Rename a controller mapping and confirm new URIs are generated automatically while relations remain stable.
10. Write short documentation explaining each relation's meaning to clients.

You have mastered association relations when you can pick relation names reflecting the target resource's role, accurately represent single and multi-resource relationships, generate URIs from controller mappings, distinguish links from embedded resources, and test the HAL contract. Well-chosen relations let clients explore business relationships without depending on the server's domain or database structure.
