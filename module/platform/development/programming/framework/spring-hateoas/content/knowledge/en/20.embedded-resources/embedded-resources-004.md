# Embedded Collection

## Objectives

A HAL representation can contain a primary resource along with related resources embedded in `_embedded`. When a related resource is a list, Spring HATEOAS lets you embed the entire collection into the root representation. For example, an order response can include order details, a list of order lines, and a list of payments within the same document.

Spring HATEOAS provides `HalModelBuilder` to construct such HAL documents. The builder supports embedding single objects, collections, streams, and link-bound previews. A collection's relation determines its property name in `_embedded`, so relations must be designed clearly and kept stable.

After this lesson, you will be able to:

- Distinguish a top-level collection resource from a collection embedded inside another representation.
- Use `HalModelBuilder` to embed one or more collections.
- Control relation names with `@Relation` or `LinkRelation`.
- Represent empty collections while preserving the relation in HAL.
- Use `preview` to expose both a link to the collection and embedded preview data.
- Test `_embedded` structures and relations in HAL JSON.

## What Is an Embedded Collection in HAL?

HAL uses `_embedded` to hold representations of related resources directly inside the current document. If the embedded resource is a collection, the value of the corresponding relation is an array of representations.

For example, an order response may have the following structure:

~~~json
{
  "id": "order-42",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "/api/orders/order-42"
    },
    "customer": {
      "href": "/api/customers/customer-7"
    }
  },
  "_embedded": {
    "orderLines": [
      {
        "sku": "BOOK-01",
        "quantity": 2
      },
      {
        "sku": "PEN-02",
        "quantity": 3
      }
    ]
  }
}
~~~

Here:

- The root data describes the order.
- `_links.customer` gives the URI to access the customer resource.
- `_embedded.orderLines` contains the related line items directly in the response.

Embedding a collection gives clients the data needed for a screen or workflow step without sending extra requests for each related collection. Each embedded item can be a plain data DTO or a representation model with its own links.

An embedded collection is still data belonging to related resources. It does not turn those items into domain attributes of the root entity in the persistence model, nor does it replace a standalone collection endpoint when clients need to access, filter, or paginate that collection independently.

## Distinguishing CollectionModel from Embedded Collections

Both representations can produce `_embedded` in HAL, but they serve different purposes:

| CollectionModel<T> | HalModelBuilder.embed(...) |
|---|---|
| Represents a collection resource as the endpoint's primary representation. | Embeds a collection into a HAL representation that may already have a primary resource. |
| Collection-level links such as self, next, or search belong to the root collection. | Document-level links belong to the root representation; the collection is placed under a relation in `_embedded`. |
| Suitable for `GET /api/orders` returning a list of orders. | Suitable for `GET /api/orders/{id}` returning an order along with its related line items. |
| Can use `PagedModel` when pagination metadata is needed. | Does not automatically provide page metadata or pagination links for the embedded collection. |

Collection resource example:

~~~java
import org.springframework.hateoas.CollectionModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

CollectionModel<OrderLineModel> lines =
        CollectionModel.of(orderLineModels)
                .add(linkTo(methodOn(OrderController.class)
                        .findLines(orderId)).withSelfRel());
~~~

This is a representation of the order lines collection. If you want an order document to also include the line items collection, use `HalModelBuilder` to embed the list inside the order representation. If the collection can grow large or needs independent filtering, sorting, and pagination, expose a link to the collection resource and let clients fetch it on demand.

## Using HalModelBuilder to Embed Collections

`HalModelBuilder` is in the `org.springframework.hateoas.mediatype.hal` package. You can start with `halModelOf(...)` if the representation has a primary resource, or `emptyHalModel()` if the document contains only embedded resources and links.

Suppose the application has a model for an order line:

~~~java
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "orderLine", collectionRelation = "orderLines")
public class OrderLineModel {

    private final String sku;
    private final int quantity;

    public OrderLineModel(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }
}
~~~

`@Relation` declares the item relation and the collection relation. For an embedded collection, `collectionRelation = "orderLines"` is used as the key name in `_embedded`.

Creating an order document with an embedded line items collection:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

OrderSummary summary = OrderSummary.from(order);

Link self = linkTo(methodOn(OrderController.class)
        .findById(order.getId())).withSelfRel();

var representation = HalModelBuilder.halModelOf(summary)
        .embed(orderLineModels, OrderLineModel.class)
        .link(self)
        .build();
~~~

`embed(orderLineModels, OrderLineModel.class)` places the list into `_embedded` using the relation inferred from `OrderLineModel`. `link(self)` adds a link at the document level. `build()` produces the representation model containing the root resource, embedded collection, and links.

When a document has embedded entries, `HalModelBuilder` marks HAL JSON and HAL-FORMS JSON as preferred media types for the created representation. The controller must still return the representation through an HTTP message converter that supports hypermedia; clients should send an appropriate `Accept` header, such as `application/hal+json`, to receive the HAL structure.

When embedding multiple collections, call `embed(...)` multiple times:

~~~java
var representation = HalModelBuilder.halModelOf(summary)
        .embed(orderLineModels, OrderLineModel.class)
        .embed(paymentSummaries, PaymentSummary.class)
        .embed(shipmentSummaries, ShipmentSummary.class)
        .link(self)
        .build();
~~~

Each collection is placed under its own relation supplied by the element type. This lets clients look up `orderLines`, `paymentSummaries`, or `shipmentSummaries` by relation rather than relying on JSON property order.

## Determining Relations for Collections

The relation name is the key name in `_embedded`. Spring HATEOAS uses `LinkRelationProvider` to determine the relation from the element type. `@Relation` lets you explicitly declare `itemRelation` and `collectionRelation`; without the annotation, the relation provider applies default rules or pluralization depending on classpath configuration.

There are two ways to control the relation when embedding a collection:

~~~java
// Infer the collection relation from the OrderLineModel type and @Relation.
builder.embed(orderLineModels, OrderLineModel.class);

// Specify the relation directly according to the API contract.
builder.embed(orderLineModels, LinkRelation.of("orderLines"));
~~~

Example using an explicit relation:

~~~java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

var representation = HalModelBuilder.halModelOf(summary)
        .embed(orderLineModels, LinkRelation.of("orderLines"))
        .build();
~~~

Use `@Relation` when the relation name is a stable property of a representation type reused across multiple places. Use `LinkRelation` when a document needs a contextual relation or when you want direct control over that document's contract.

Do not rely on arbitrary class names. If clients are reading `_embedded.orderLines`, changing the relation to `_embedded.orderLineModelList` can break clients even though the endpoint and data have not changed. Test relations as part of the API contract.

## Handling Empty Collections

When calling `embed(collection)` without providing a type or relation, the builder needs an element to infer the relation. If the collection is empty, there is no element type to infer from and no corresponding field is added to `_embedded`.

~~~java
var withoutTypedRelation = HalModelBuilder.emptyHalModel()
        .embed(Collections.emptyList())
        .build();
~~~

The snippet above cannot generate a specific collection key in `_embedded`. If clients need to distinguish an empty collection from an omitted collection, pass the element type or relation:

~~~java
import java.util.Collections;

import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

var emptyWithType = HalModelBuilder.emptyHalModel()
        .embed(Collections.emptyList(), OrderLineModel.class)
        .build();

var emptyWithRelation = HalModelBuilder.emptyHalModel()
        .embed(Collections.emptyList(), LinkRelation.of("orderLines"))
        .build();
~~~

The representation will look like:

~~~json
{
  "_embedded": {
    "orderLines": []
  }
}
~~~

The overload taking `Class<?>` infers the relation from the provided type; the overload taking `LinkRelation` uses the exact relation passed in. This clearly represents a collection that exists but currently has no items.

For `Stream`, the builder also provides `embed(stream, type)` and `embed(stream, relation)` overloads. The stream is consumed immediately when the method is called; the builder collects the results into the representation. The overloads with a type or relation also preserve the key for empty streams. Do not reuse the same `Stream` after embedding because a `Stream` can only be consumed once.

## Combining Embedded Collections with Links Using preview

Sometimes clients need both: a link to load the collection independently and a preview of the collection directly in the current response. `preview(...).forLink(...)` expresses this exact pattern.

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

Link linesLink = linkTo(methodOn(OrderController.class)
        .findLines(order.getId())).withRel("orderLines");

var representation = HalModelBuilder.halModelOf(summary)
        .preview(orderLineModels, OrderLineModel.class)
        .forLink(linesLink)
        .link(self)
        .build();
~~~

`preview(...)` starts declaring the preview data. `forLink(linesLink)` finishes the preview configuration with the target link. Spring HATEOAS adds the link to `_links` and places the preview data in `_embedded` under the same `orderLines` relation.

Illustrative result:

~~~json
{
  "id": "order-42",
  "_links": {
    "self": {
      "href": "/api/orders/order-42"
    },
    "orderLines": {
      "href": "/api/orders/order-42/lines"
    }
  },
  "_embedded": {
    "orderLines": [
      {
        "sku": "BOOK-01",
        "quantity": 2
      }
    ]
  }
}
~~~

Difference between the two approaches:

- `embed(collection, ...)` only adds the collection to `_embedded`; it does not automatically create a link to the collection endpoint.
- `preview(collection, ...).forLink(link)` adds both the link and the preview data under the same relation.

If the preview might be empty, use the `preview(collection, type)` overload so the builder has a fallback type to determine the relation. This keeps the relation consistent even when there are no preview elements.

## When Should You Embed a Collection?

Embedding a collection is useful when the related items are small, frequently displayed alongside the root resource, and needed immediately in a single read. Examples:

- An order with its line items.
- A project with a handful of participating members.
- A customer profile with a few shipping addresses.
- An article with its list of tags or lightweight attachments.

Consider providing only a link to the collection when:

- The collection may contain very many items.
- Clients need independent filtering, sorting, or pagination.
- The data changes frequently and should not be duplicated across multiple representations.
- Clients only need the collection in specific user flows.
- Response size grows significantly when embedding.

You can combine a link and a preview: clients receive a common subset of data immediately in the response and then follow the link to fetch the full or latest collection when needed.

Do not embed entire persistence entities directly. Convert elements into DTOs or representation models containing only permitted public fields. If items need independent navigation, use a model type with links; if only summary data is needed, a plain DTO is usually sufficient.

## Testing Embedded Collections

MockMvc can verify relations, item data, and document-level links:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._embedded.orderLines").isArray())
        .andExpect(jsonPath("$._embedded.orderLines[0].sku")
                .value("BOOK-01"))
        .andExpect(jsonPath("$._embedded.orderLines[0].quantity")
                .value(2));
~~~

For empty collections, verify that the relation still exists and the array has no elements:

~~~java
mockMvc.perform(get("/api/orders/{id}", emptyOrderId)
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._embedded.orderLines").isArray())
        .andExpect(jsonPath("$._embedded.orderLines").isEmpty());
~~~

If using `preview`, assert both `$._links.orderLines.href` and `$._embedded.orderLines`. If embedding multiple collections, verify each relation contains the expected element type. These tests catch accidental changes to `@Relation`, changes to explicit relations, or unintentionally omitting the collection from the document.

## Common Pitfalls

- **Confusing embedded collections with collection resources:** an embedded collection lives inside another representation; a collection resource is the endpoint's primary representation. Choose `CollectionModel` or `HalModelBuilder` according to purpose.
- **Assuming embed automatically creates a link:** `embed(...)` only adds data to `_embedded`. Use `preview(...).forLink(...)` if both a link and a preview are needed.
- **Not defining stable relations:** key names in `_embedded` are part of the contract that clients may depend on.
- **Losing empty collections:** `embed(collection)` cannot infer a relation when the collection has no elements. Pass an explicit type or `LinkRelation`.
- **Embedding overly large collections:** produces heavy responses that are hard to cache and keep fresh. Consider linking to a paginated collection.
- **Putting JPA entities directly into the document:** can expose internal fields or trigger lazy loading. Convert them into public DTOs/models.
- **Expecting plain item DTOs to have links automatically:** plain DTOs carry data only. Use `RepresentationModel` or `EntityModel` if each item needs links.
- **Not distinguishing document-level links from item-level links:** links added with `HalModelBuilder.link(...)` belong to the root document; item links must live inside each item's representation.

## Workflow for Building Embedded Collections

1. Determine whether the collection is the primary resource or related data embedded within another resource.
2. Choose a DTO or representation model for each item and include only fields meant to be public in the response.
3. Define the collection relation using `@Relation` or choose an explicit `LinkRelation`.
4. Use `HalModelBuilder.halModelOf(...)` to create a document with a root resource, or `emptyHalModel()` if only embedded parts are needed.
5. Call `embed(collection, type/relation)` to embed the collection; use `preview(...).forLink(...)` when a link to the collection is also needed.
6. Pass a type or relation for empty collections so the key in `_embedded` is preserved.
7. Test relations, item data, preview links, empty collections, and response size.

`HalModelBuilder` provides a clean way to combine a root resource with one or more embedded collections. When relations are kept stable and collections are chosen based on real client needs, a HAL document can deliver sufficient related data in one response while preserving navigability to standalone resources.
