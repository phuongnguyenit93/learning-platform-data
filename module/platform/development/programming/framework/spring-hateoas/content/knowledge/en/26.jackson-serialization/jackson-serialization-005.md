# Serializing embedded resources

In HAL, an embedded resource is the representation of a related resource placed directly inside the current response under the `_embedded` key. This representation allows clients to read related data in the same request while still being able to navigate to the original resource via links in `_links`.

Spring HATEOAS integrates Jackson to serialize `EntityModel`, `CollectionModel`, and representation models into HAL JSON. For top-level collections, `CollectionModel` is converted into `_embedded` according to the element type's relation. For nested resources, `HalModelBuilder` provides a dedicated API to build embedded documents, link-bound previews, and embedded collections. Therefore, it is normally unnecessary to manually construct an `_embedded` object or write a custom Jackson serializer.

## What is an embedded resource in HAL?

Suppose an order has a customer and multiple order items. A response with only links to related resources:

```json
{
  "id": "ORD-2048",
  "status": "PENDING",
  "_links": {
    "self": { "href": "/api/orders/ORD-2048" },
    "customer": { "href": "/api/customers/C-100" },
    "items": { "href": "/api/orders/ORD-2048/items" }
  }
}
```

The client must send separate requests to fetch the customer and the items. If the client frequently needs part of the customer details along with the item list to display the order, the server can embed those representations:

```json
{
  "id": "ORD-2048",
  "status": "PENDING",
  "_links": {
    "self": { "href": "/api/orders/ORD-2048" },
    "customer": { "href": "/api/customers/C-100" },
    "items": { "href": "/api/orders/ORD-2048/items" }
  },
  "_embedded": {
    "customer": {
      "id": "C-100",
      "displayName": "Nguyen An",
      "_links": {
        "self": { "href": "/api/customers/C-100" }
      }
    },
    "items": [
      {
        "id": "ITEM-1",
        "productName": "Keyboard",
        "quantity": 1
      },
      {
        "id": "ITEM-2",
        "productName": "Mouse",
        "quantity": 2
      }
    ]
  }
}
```

In this example:

- `_links.customer` and `_links.items` indicate where to access the full resources.
- `_embedded.customer` contains a preview of customer information.
- `_embedded.items` contains the related line items directly in the response.
- Each embedded resource may itself contain `_links` so the client can continue navigating.

An embedded resource is part of the current representation. It does not have to be a full copy of the target resource; it can be a condensed DTO, a snapshot, or a representation with its own links.

## How do Jackson and Spring HATEOAS serialize embedded resources?

Plain Jackson knows how to serialize objects and collections into JSON, but does not inherently understand HAL conventions such as `_links`, `_embedded`, and relations. Spring HATEOAS provides the HAL Jackson module along with mixins/serializers to turn representation models into the HAL structure.

When hypermedia support is enabled, Spring HATEOAS registers the required Jackson modules for `EntityModel` and `CollectionModel`. In Spring Boot, auto-configuration usually handles this when the Spring HATEOAS dependency is present. With manually managed Spring MVC configuration, HAL can be enabled using `@EnableHypermediaSupport`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
public class HypermediaConfiguration {
}
```

When a controller returns a representation model and the client requests `application/hal+json`, the hypermedia converter uses the HAL Jackson module for serialization. Do not manually instantiate `new ObjectMapper()` inside a controller to convert a model to a JSON string, because a manually created mapper may lack the application's hypermedia configuration.

## Naming relations for embedded resources

The key name in `_embedded` is determined from the resource type's relation or an explicitly specified relation. Spring HATEOAS uses `LinkRelationProvider`; names can be configured using the `@Relation` annotation on the representation type:

```java
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "orderItem", collectionRelation = "items")
public record OrderItemSummary(
        UUID id,
        String productName,
        int quantity
) {}
```

`collectionRelation = "items"` specifies the relation used for collections. `itemRelation = "orderItem"` specifies the relation for a single item. For representation types without `@Relation`, the relation provider may infer a name from the class name; the inferred name might not match the business terminology the API wants to expose.

If a relation is a stable part of the client contract, declare it explicitly rather than relying on naming inference rules. Relations should remain consistent across endpoints and across API versions.

## Serializing top-level collections with CollectionModel

`CollectionModel<T>` is the representation model for a collection. When serialized as HAL, the collection content is placed under `_embedded` with the relation determined by `LinkRelationProvider`.

Model example:

```java
import java.util.UUID;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

Order order = orderService.findRequired(orderId);

List<EntityModel<OrderItemSummary>> items = order.getItems().stream()
        .map(item -> EntityModel.of(
                new OrderItemSummary(
                        item.getId(),
                        item.getProductName(),
                        item.getQuantity()
                )
        ))
        .toList();

CollectionModel<EntityModel<OrderItemSummary>> model =
        CollectionModel.of(items);
```

When returning the model from a controller with `Accept: application/hal+json`, the HAL serializer places the items under the `items` collection relation:

```json
{
  "_embedded": {
    "items": [
      {
        "id": "ITEM-1",
        "productName": "Keyboard",
        "quantity": 1
      }
    ]
  }
}
```

If each element is an `EntityModel`, it can carry its own links and those links are also serialized inside the embedded item. If only DTOs without links are needed, `CollectionModel<OrderItemSummary>` can be used.

### Empty collections and type information

An empty collection creates a problem due to Java type erasure: the runtime cannot infer the element type from a collection with no elements. If you need to ensure the collection relation still appears with an empty array, provide a fallback type:

```java
CollectionModel<OrderItemSummary> emptyItems =
        CollectionModel.<OrderItemSummary>empty()
                .withFallbackType(OrderItemSummary.class);
```

The HAL serializer can use this type to determine the relation and produce:

```json
{
  "_embedded": {
    "items": []
  }
}
```

If the API contract treats an empty collection as a known and valid collection, preserve the relation along with an empty array. Without `_embedded.items`, clients may not be able to distinguish an empty collection from the server not exposing that relation.

## Embedding nested resources with HalModelBuilder

When a representation needs multiple embedded resources or link-bound previews, `HalModelBuilder` is the HAL-idiomatic API provided by Spring HATEOAS. The builder lets you define the primary payload, embedded documents, previews, and links within a single structure.

For example, an order with a customer preview and embedded line items:

```java
import java.util.List;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

var customer = new CustomerSummary(
        order.getCustomer().getId(),
        order.getCustomer().getDisplayName()
);

Link customerLink = linkTo(methodOn(CustomerController.class)
        .one(order.getCustomer().getId()))
        .withRel("customer");

List<OrderItemSummary> items = order.getItems().stream()
        .map(item -> new OrderItemSummary(
                item.getId(),
                item.getProductName(),
                item.getQuantity()
        ))
        .toList();

Link self = linkTo(methodOn(OrderController.class)
        .one(order.getId())).withSelfRel();

OrderSummary summary = new OrderSummary(
        order.getId(),
        order.getStatus().name(),
        order.getTotal()
);

var representation = HalModelBuilder.halModelOf(summary)
        .preview(customer)
        .forLink(customerLink)
        .embed(items, LinkRelation.of("items"))
        .link(self)
        .build();
```

In this example:

- `halModelOf(...)` sets `OrderSummary` as the primary payload of the representation.
- `preview(customer)` declares preview data for the customer resource.
- `forLink(customerLink)` completes the preview: Spring HATEOAS adds the `customer` link to `_links` and uses the same relation as the key in `_embedded`.
- `embed(items, LinkRelation.of("items"))` adds the line item collection into `_embedded.items`.
- `link(self)` adds the `self` link at the main representation level.
- `build()` produces the representation model for Spring to serialize as HAL.

`CustomerSummary`, `OrderSummary`, and `OrderItemSummary` are application DTOs. In a real application, fetch the data to be embedded via an appropriate service or projection, avoiding letting the builder trigger multiple lazy-loading queries while assembling the response.

### Preview vs. standalone embed

`preview(...).forLink(...)` represents a preview attached to a link. Spring HATEOAS generates both `_links[rel]` and `_embedded[rel]` for the same relation. This is the right approach when you want the client to have summary data immediately while still providing a link to the full resource.

`embed(...)` adds a standalone embedded resource. It does not automatically create a link to that resource. If the client also needs a path to the resource, add the corresponding link using `link(...)` or use `preview(...).forLink(...)` when the embedded resource is a preview for a link.

## Embedding empty collections with HalModelBuilder

When calling `embed(collection)` with an empty collection, the builder cannot infer the relation from any element, so it does not add an entry to `_embedded`. If you want to expose an empty array, pass the element type or an explicit relation:

```java
import java.util.List;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

Link self = Link.of("/api/orders/ORD-2048").withSelfRel();

var model = HalModelBuilder.emptyHalModel()
        .embed(List.of(), OrderItemSummary.class)
        .link(self)
        .build();
```

Or pass the relation:

```java
var model = HalModelBuilder.emptyHalModel()
        .embed(List.of(), LinkRelation.of("items"))
        .link(self)
        .build();
```

These two overloads let the serializer know the relation name even when there are no elements to infer from. Use the element type when you want the relation derived via `LinkRelationProvider`; use `LinkRelation` when the contract requires a directly specified relation name.

## Choosing between link, preview, and embedded

These three forms address three different needs:

| Approach | HAL output | When appropriate |
|---|---|---|
| Link | Only `_links.customer.href` | Client only needs to know where to fetch the related resource |
| Preview | Both `_links.customer` and `_embedded.customer` | Client commonly needs an immediate summary as well as a link to the full resource |
| Standalone embed | `_embedded.items`, no automatic corresponding link | Related data needs to travel with the response and does not need independent navigation via that relation |

Do not embed every relationship of a domain object. Large embedded payloads can slow down responses, increase memory usage, and cause related data to be duplicated across many responses. Embed only the data clients genuinely need for a specific screen or workflow; use links for data that can be fetched separately, has separate authorization, or changes frequently.

## Avoiding cycles and excessive nesting

A domain graph may have bidirectional relationships: `Order` references `Customer`, and `Customer` has a list of `Orders`. If both directions are fully embedded, the response can loop infinitely or bloat.

Control representation depth using summary DTOs:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record CustomerSummary(UUID id, String displayName) {}

public record OrderSummary(UUID id, String status, BigDecimal total) {}
```

In the order response, embed `CustomerSummary` rather than embedding a customer representation containing the entire order list. If the client needs the customer's list of orders, provide an `orders` link to fetch that collection separately.

Do not serialize JPA entities with bidirectional relationships directly. Doing so can cause Jackson cycles, trigger unintended lazy loading, or create N+1 queries. Create DTOs/projections for embedded data and control queries in the service layer.

## Security and consistency of embedded data

Embedded resources are returned alongside the parent resource's response, so access permissions must be evaluated for the current user and request context. Do not embed sensitive fields just because the source object contains them. Preview DTOs should only contain information the client is authorized to view.

If a related resource has different access permissions from the parent resource, consider providing only a link or embedding a filtered summary. Links do not replace authorization at the target endpoint; clients can call URIs directly, and permissions may change after the response is created.

Embedded data is also a snapshot at the time of the response. If related data changes independently or requires high freshness, clients can follow the link to the source resource to fetch the latest version.

## Testing embedded serialization with MockMvc

Integration tests should verify the relation, `_embedded` structure, and accompanying links. Example:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._embedded.customer.id").value(customerId.toString()))
    .andExpect(jsonPath("$._embedded.items").isArray())
    .andExpect(jsonPath("$._links.customer.href").exists())
    .andExpect(jsonPath("$._links.self.href").exists());
```

Test empty collections to ensure the relation still appears if the contract requires an empty array:

```java
mockMvc.perform(get("/api/orders/{id}/items", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.items").isArray())
    .andExpect(jsonPath("$._embedded.items.length()").value(0));
```

If using `HalModelBuilder.embed(emptyCollection, Item.class)` or `CollectionModel.withFallbackType(Item.class)`, this test protects relation preservation when the collection has no elements.

Beyond JSONPath checks, test cases where optional relations are absent, previews and links sharing the same relation, and embedded data excluding internal fields. If embedded items carry their own links, verify those links at the proper level inside `_embedded`.

## Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Manually building `_embedded` with a JSON map | Easy to drift from relations and HAL structure | Use `HalModelBuilder`, `CollectionModel`, and HAL Jackson support |
| Thinking `EntityModel` automatically embeds all associations | Associations may only serialize as content or with unintended relations | Use `HalModelBuilder` to define embeds explicitly |
| Not declaring stable relations | `_embedded` names depend on class names or providers | Use `@Relation` or explicit `LinkRelation` |
| Calling `embed(emptyCollection)` without a type | Cannot infer the relation; entry may disappear | Pass a `Class` or `LinkRelation` |
| Using embed instead of a link | Client has no path to the original resource | Combine with links or previews when navigation is needed |
| Embedding the entire entity graph | Cycles, large payloads, and N+1 queries | Use summary DTOs, limit depth, and batch queries |
| Using a manually created `ObjectMapper` | Missing HAL Jackson module | Return representation models through the configured converter |
| Checking only parent content | Fails to catch relation or nested link errors | Assert `_embedded` and `_links` with MockMvc |

## Workflow for serializing embedded resources

1. Determine which related data the client needs immediately in the response.
2. Create summary DTOs/representations for embedded resources, avoiding direct serialization of persistence entities.
3. Choose stable relations using `@Relation`, `LinkRelationProvider`, or an explicit `LinkRelation`.
4. Use `CollectionModel` for top-level collections.
5. Use `HalModelBuilder.preview(...).forLink(...)` when embedded data serves as a link preview.
6. Use `HalModelBuilder.embed(...)` for standalone embedded documents.
7. Provide a type or explicit relation for empty collections if empty arrays must be preserved.
8. Enable HAL Jackson support and return representation models via the Spring MVC converter.
9. Test relations, `_embedded` structure, corresponding links, empty collections, and authorized data exposure.

## Conclusion

Serializing embedded resources in Spring HATEOAS is the process of transforming related representations into `_embedded` keyed by relation in HAL JSON. `CollectionModel` fits top-level collections; `@Relation` and `LinkRelationProvider` control relation names; `HalModelBuilder` builds embedded documents, link-bound previews, and nested collections. The HAL Jackson module handles serialization when hypermedia support is configured. By choosing the right data to embed, keeping relations stable, handling empty collections, and controlling cycles, authorization, and data queries, HAL responses remain helpful to clients while staying maintainable.

## References

- [Spring HATEOAS Reference – HAL representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal): `HalModelBuilder`, previews, embedded documents, and empty collections.
- [HalModelBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalModelBuilder.html): `preview`, `forLink`, `embed`, `link`, and `build` methods.
- [Relation API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/Relation.html): `itemRelation` and `collectionRelation` configuration.
- [EmbeddedWrappers API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/EmbeddedWrappers.html): wrappers for embedded values and empty collections.
