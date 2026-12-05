# Relations of Embedded Items

In HAL, related resources can be embedded directly inside the current representation under the `_embedded` property. Each embedded resource is placed under a relation key so clients know what relationship that content represents. For a single resource, the relation typically uses a singular name such as `customer`; for a collection, the relation typically uses a collection name such as `orderItems`.

Spring HATEOAS lets you define these relation names using `@Relation` or a `LinkRelationProvider`. When building a HAL document with multiple embedded resources, `HalModelBuilder` provides `embed(...)` and `preview(...).forLink(...)` APIs. These APIs keep relations in `_embedded` semantically stable and can bind an embedded preview to its corresponding navigation link.

## HAL Uses Relations to Name Embedded Resources

A HAL representation has two common hypermedia sections:

- `_links` contains URIs for clients to navigate to related resources.
- `_embedded` contains representations of related resources embedded in the current response.

For example, an order detail page can embed a customer summary and line items:

```json
{
  "id": "o-42",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    },
    "customer": {
      "href": "https://shop.example/api/customers/c-17"
    }
  },
  "_embedded": {
    "customer": {
      "id": "c-17",
      "displayName": "Nguyen An"
    },
    "orderItems": [
      {
        "id": "i-1",
        "productCode": "KB-100",
        "quantity": 2
      },
      {
        "id": "i-2",
        "productCode": "MS-200",
        "quantity": 1
      }
    ]
  }
}
```

In this example:

- `customer` is the relation for a single embedded customer.
- `orderItems` is the relation for the line items collection.
- `_links.customer.href` is the URI to fetch the full customer resource.
- `_embedded.customer` is the customer summary embedded into the order response.

A relation name is not a Java class name, table name, or database column name. It is part of the hypermedia contract that clients use to locate embedded content. Therefore, choose names according to domain meaning and keep them stable when internal structures change.

## Distinguishing Embedded Relations from Link Relations

A relation can appear in both `_links` and `_embedded`, though the two sections serve different roles:

| Location | Content | Example |
| --- | --- | --- |
| `_links.customer` | Link to the customer resource. | `href: /api/customers/c-17` |
| `_embedded.customer` | Embedded customer representation. | `{ "id": "c-17", "displayName": "..." }` |
| `_embedded.orderItems` | Array of line item representations. | `[{...}, {...}]` |

A link relation answers "where can I go and what is that relationship?". An embedded relation answers "which representation has been included in the response and under what relationship?". An embedded item does not necessarily have its own links; if clients need to fetch the full version or refresh data, provide a corresponding link.

In HAL, a single embedded item typically uses the item relation; a collection uses the collection relation. This is why Spring HATEOAS distinguishes `itemRelation` and `collectionRelation` in `@Relation`.

## Declaring Relations with `@Relation`

`@Relation` belongs to the `org.springframework.hateoas.server.core` package. This annotation tells `LinkRelationProvider` the relation name of a resource when represented as an item or as a collection.

```java
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "customer", collectionRelation = "customers")
public record CustomerSummary(
        UUID id,
        String displayName
) {
}

@Relation(itemRelation = "orderItem", collectionRelation = "orderItems")
public record OrderItemSummary(
        UUID id,
        String productCode,
        int quantity
) {
}
```

For these two types, `CustomerSummary` has item relation `customer` and collection relation `customers`; `OrderItemSummary` has item relation `orderItem` and collection relation `orderItems`. When a single `CustomerSummary` is embedded on its own, the item relation can be used. When a list of `OrderItemSummary` is embedded, the collection relation is used as the key in `_embedded`.

`@Relation` only specifies relation names. It does not automatically load related data, add embedded items, or generate links. The application still has to select the data to embed and build the appropriate representation.

## How Spring HATEOAS Resolves Relations

Spring HATEOAS uses `LinkRelationProvider` to determine relations for a resource type. The general rules are:

1. If the type has `@Relation`, use the names declared in the annotation.
2. Without the annotation, the provider applies default rules based on the Java type name.
3. If a pluralization library such as Evo Inflector is on the classpath, the corresponding provider can infer collection names using pluralization rules.

Names inferred from class names may not match API terminology or conventions. For instance, a class named `PersonSummary` may not produce the relation clients expect. For public APIs or APIs used by many clients, declaring `@Relation` explicitly prevents class renames from altering relations.

You can use `LinkRelationProvider` to verify the item and collection names configured in your application:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider;

@SpringBootTest
class EmbeddedRelationTest {

    @Autowired
    LinkRelationProvider relationProvider;

    @Test
    void resolvesConfiguredItemAndCollectionRelations() {
        assertThat(relationProvider.getItemResourceRelFor(CustomerSummary.class))
                .isEqualTo(LinkRelation.of("customer"));
        assertThat(relationProvider.getCollectionResourceRelFor(CustomerSummary.class))
                .isEqualTo(LinkRelation.of("customers"));

        assertThat(relationProvider.getItemResourceRelFor(OrderItemSummary.class))
                .isEqualTo(LinkRelation.of("orderItem"));
        assertThat(relationProvider.getCollectionResourceRelFor(OrderItemSummary.class))
                .isEqualTo(LinkRelation.of("orderItems"));
    }
}
```

This test verifies that the actual provider returns the expected relations. If the application registers a custom provider, the test catches configuration changes that alter relation names before clients are affected.

## Using HalModelBuilder to Embed Items and Link Previews

`HalModelBuilder` resides in `org.springframework.hateoas.mediatype.hal`. It is a HAL-specific builder useful when a representation has a primary payload, multiple embedded resources, and top-level links.

Suppose a service has loaded an order, customer summary information, and a list of line items. We create a `customer` link and attach the customer preview to that link:

The order DTO used as the primary payload can be defined as follows:

```java
import java.util.UUID;

public record OrderDto(UUID id, String status) {
}
```

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

class OrderRepresentationAssembler {

    RepresentationModel<?> toModel(Order order) {
        OrderDto orderDto = new OrderDto(
                order.getId(), order.getStatus().name());

        CustomerSummary customer = new CustomerSummary(
                order.getCustomer().getId(),
                order.getCustomer().getDisplayName());

        List<OrderItemSummary> items = order.getItems().stream()
                .map(item -> new OrderItemSummary(
                        item.getId(), item.getProductCode(), item.getQuantity()))
                .toList();

        Link self = linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel();

        Link customerLink = linkTo(methodOn(CustomerController.class)
                .one(customer.id())).withRel("customer");

        return HalModelBuilder.halModelOf(orderDto)
                .preview(customer)
                .forLink(customerLink)
                .embed(items)
                .link(self)
                .build();
    }
}
```

In this example:

- `halModelOf(orderDto)` sets the order DTO as the primary payload.
- `preview(customer).forLink(customerLink)` adds the `customer` link to `_links` and places the customer preview under `_embedded.customer`.
- `embed(items)` embeds the line items collection. The `orderItems` relation is resolved from `@Relation` on `OrderItemSummary` or the configured provider.
- `link(self)` adds the self link to the order representation at the outermost level.

`preview(...).forLink(...)` is especially useful when you want clients to both see summary data and have a URI to open the full representation. The preview's relation is taken from the link passed to `forLink`, so make sure the link's relation matches the embedded resource. `embed(...)` can add additional embedded resources that do not need a dedicated preview link.

In this example, the `customer` preview relation comes from `customerLink.withRel("customer")`. If `embed(customer)` is called directly elsewhere, the item relation is inferred from `@Relation(itemRelation = "customer", ...)` on `CustomerSummary`.

`HalModelBuilder` builds a `RepresentationModel` with embedded entries. When embedded content is present, the builder prefers HAL and HAL-FORMS media types. If the API needs multiple hypermedia formats, consider a format-neutral model/assembler and let appropriate message converters handle serialization.

## Embedding a Single Item Directly

If you only need to embed an item without a link-bound preview, use `embed(item)`:

```java
RepresentationModel<?> model = HalModelBuilder.halModelOf(orderDto)
        .embed(customerSummary)
        .link(orderSelfLink)
        .build();
```

The embedded customer's relation is inferred from `LinkRelationProvider`, typically taken from `@Relation(itemRelation = "customer", ...)`. You can specify an explicit relation if you want to override the inferred name:

```java
import org.springframework.hateoas.LinkRelation;

RepresentationModel<?> model = HalModelBuilder.halModelOf(orderDto)
        .embed(customerSummary, LinkRelation.of("customer"))
        .link(orderSelfLink)
        .build();
```

Specifying the relation directly is useful when a DTO type is embedded in multiple contexts under different names. However, if the same type always represents the same kind of resource, `@Relation` is usually easier to maintain.

## Embedding Collections and Handling Empty Collections

For collections, `embed(collection)` uses the collection relation inferred from the element type. For example, `List<OrderItemSummary>` is placed under `_embedded.orderItems` according to `OrderItemSummary`'s annotation.

```java
RepresentationModel<?> model = HalModelBuilder.halModelOf(orderDto)
        .embed(orderItems)
        .link(orderSelfLink)
        .build();
```

One important edge case is an empty collection. If you only call `embed(emptyList)`, the builder has no element to infer the type and relation; therefore, it may not create a key in `_embedded`. If the contract requires always exposing the collection even when it has no elements, pass the element type or an explicit relation:

```java
import java.util.List;

RepresentationModel<?> model = HalModelBuilder.halModelOf(orderDto)
        .embed(List.of(), OrderItemSummary.class)
        .link(orderSelfLink)
        .build();
```

When the collection is empty, this still produces:

```json
{
  "_embedded": {
    "orderItems": []
  }
}
```

Or you can specify the relation directly:

```java
.embed(List.of(), LinkRelation.of("orderItems"))
```

Choose consistently between the two approaches. Preserving `_embedded.orderItems: []` can be helpful if clients need to distinguish an empty collection from a relationship not provided in the response.

## Link-Bound Collection Previews

`HalModelBuilder` also supports previews for collections. This is useful when you want to embed some summary data while still providing a link to the full collection:

```java
Link itemsLink = linkTo(methodOn(OrderItemController.class)
        .allForOrder(order.getId())).withRel("orderItems");

RepresentationModel<?> model = HalModelBuilder.halModelOf(orderDto)
        .preview(itemSummaries)
        .forLink(itemsLink)
        .link(orderSelfLink)
        .build();
```

The `orderItems` relation from the link is used for both `_links.orderItems` and `_embedded.orderItems`. For empty collection previews, use the `preview(collection, OrderItemSummary.class)` overload so the builder knows the type to use when inferring the relation:

```java
HalModelBuilder.halModelOf(orderDto)
        .preview(itemSummaries, OrderItemSummary.class)
        .forLink(itemsLink)
        .link(orderSelfLink)
        .build();
```

Collection previews let clients display partial data immediately on the parent page. The link lets clients fetch the full collection, paginate, or access collection-specific operations.

## Choosing Embed vs. Link Only

Not every domain relationship needs to be embedded. Embedding reduces request counts, but increases response size and can cause embedded preview data to go stale quickly.

| Scenario | Appropriate Representation |
| --- | --- |
| Client almost always needs the customer name when viewing an order | Embed `customer` as a summary and provide a `customer` link to the full resource. |
| Small line items collection displayed alongside the order | Embed `orderItems` as a collection. |
| Collection with thousands of items or needing independent pagination | Provide only an `orderItems` link to the collection endpoint. |
| Related data is sensitive or permission-dependent | Embed only permitted fields; check permissions before adding links and payloads. |
| Client needs the latest data or performs frequent operations | Provide a link so clients fetch the current representation. |

Do not directly embed entire JPA entities. Create DTOs or summary models with only the fields intended to be public. This prevents accidentally exposing internal fields, triggering lazy loading, and causing serialization loops over bidirectional relationships.

## Relations and Contract Evolution

Relation names in `_embedded` are part of the contract that clients may rely on. Changing `customer` to `buyer` breaks clients looking for `_embedded.customer`. Changing `orderItems` to `items` forces clients to update how they read the collection.

Therefore:

- Choose relation names according to domain meanings that clients understand.
- Use `@Relation` to fix item and collection relations instead of relying on class names.
- Use relation URIs or CURIEs when defining extended relations with clear namespaces.
- Keep relations stable when refactoring packages, class names, or database schemas.
- Test both `_embedded` and `_links`, not just data payload fields.

If an API has multiple types of embedded items, avoid reusing the same relation for data types with different meanings. Each relation should carry consistent semantics across all responses.

## Testing Embedded Relations in HAL

MockMvc can verify the embedded customer relation, line items collection, and corresponding navigation links:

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
class OrderEmbeddedResourceTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void orderUsesConfiguredEmbeddedRelations() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", "o-42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._embedded.customer.id").value("c-17"))
                .andExpect(jsonPath("$._embedded.orderItems").isArray())
                .andExpect(jsonPath("$._links.customer.href").exists())
                .andExpect(jsonPath("$._links.self.href").exists());
    }
}
```

The test fixture needs to prepare order `o-42`, customer `c-17`, and at least one line item. For empty collections, add tests verifying whether the API intentionally returns `_embedded.orderItems: []` or omits the relation from `_embedded`. Both approaches carry different meanings for clients; choose according to the published contract.

Common mistakes:

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing embedded relations with DTO property names | Clients cannot find the item under `_embedded`. | Declare `@Relation` or an explicit relation in `HalModelBuilder`. |
| Thinking `@Relation` embeds data automatically | Response only has links or plain payload, with no `_embedded`. | Use `HalModelBuilder.embed` or `preview(...).forLink(...)` to add embedded content. |
| Mixing up `itemRelation` and `collectionRelation` | `_embedded` keys are inconsistent between single items and collections. | Use item relation for a single resource, collection relation for a collection. |
| Preview and link using different relations | Clients struggle to associate the embedded preview with the full link. | Use the same relation in `forLink` and test both sections. |
| Empty collection losing its relation key | Clients cannot distinguish an empty collection from an unprovided relation. | Use `embed(collection, ItemType.class)` or an explicit relation. |
| Embedding full entities | Data leakage, heavy responses, or N+1 queries. | Embed summary DTOs and bound sizes. |

## Design Principles

- Use a singular relation for embedded items and a collection relation for lists.
- Declare `@Relation(itemRelation = "...", collectionRelation = "...")` on resource types to be embedded.
- Use `HalModelBuilder.preview(...).forLink(...)` when an embedded preview represents a resource with a full link.
- Use `embed(...)` for additional embedded resources; pass an explicit type or relation if the collection may be empty.
- Distinguish keys in `_embedded` from link relations in `_links`.
- Embed only necessary DTOs/summaries; provide links for large or frequently refreshed data.
- Test actual HAL relations to protect the client contract.

The relation of an embedded item tells clients what type of resource is embedded and where to find it in the representation. When relations are defined stably, `HalModelBuilder` and `@Relation` allow responses to both deliver needed data immediately and preserve links for clients to continue navigating to full resources.
