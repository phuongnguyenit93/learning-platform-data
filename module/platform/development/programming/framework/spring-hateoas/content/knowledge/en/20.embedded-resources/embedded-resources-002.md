# `_embedded` in HAL

In HAL (Hypertext Application Language), the `_embedded` property contains representations of resources embedded directly inside the current response. Each group of embedded resources is placed under a link relation, such as `_embedded.orders`, `_embedded.customer`, or `_embedded.lineItems`. As a result, clients can read related data directly in the response instead of sending additional requests for each resource.

Spring HATEOAS supports this structure through `CollectionModel`, `EntityModel`, and especially `HalModelBuilder`. `HalModelBuilder` allows combining a primary payload, embedded resources, and links into a single HAL representation. This lesson focuses on organizing `_embedded`, defining stable relations, and choosing which data to embed.

## Objectives

After this lesson, you will be able to:

- Explain the role of `_embedded` and its relationship with `_links` in HAL.
- Read single, collection, and nested embedded resource structures.
- Use `HalModelBuilder` to build representations with embedded resources.
- Use `preview()` to return a preview attached to a link.
- Use `@Relation` or `LinkRelation` to control property names in `_embedded`.
- Handle empty collections and test HAL structures with MockMvc.
- Weigh response size, data freshness, and caching when embedding resources.

## What Is `_embedded` Used For?

HAL separates two ways of providing related information:

- `_links` contains navigation links. Each link specifies a target URI and a relation describing the link's meaning.
- `_embedded` contains representations of related resources directly in the response. These representations can also have their own `_links` and `_embedded`.

For example, an order detail response can contain customer data and line items:

```json
{
  "id": 42,
  "status": "NEW",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/42"
    },
    "customer": {
      "href": "https://api.example.test/orders/42/customer"
    }
  },
  "_embedded": {
    "customer": {
      "id": 7,
      "name": "Nguyen An",
      "_links": {
        "self": {
          "href": "https://api.example.test/customers/7"
        }
      }
    },
    "lineItems": [
      {
        "productId": 301,
        "name": "Keyboard",
        "quantity": 1
      },
      {
        "productId": 412,
        "name": "Mouse",
        "quantity": 2
      }
    ]
  }
}
```

Here:

- `customer` is the relation of the embedded customer resource.
- `lineItems` is the relation of the line item collection.
- `customer` appears in both `_links` and `_embedded`: the link lets the client navigate to the customer resource, while the embedded representation provides a data snapshot for immediate use.
- Each embedded resource can carry its own links, such as `customer._links.self`.

HAL does not require every related resource to be embedded. The server may expose only a link in `_links`, embed a representation in `_embedded`, or provide both depending on how clients interact with the API.

## Structure and Relation Rules

`_embedded` is a JSON object. Each of its properties is named after a link relation. The value can be:

| Value in `_embedded` | Used When | Example |
|---|---|---|
| An object | Embedding a single resource | `"customer": { ... }` |
| An array | Embedding a collection of resources | `"lineItems": [{ ... }, { ... }]` |
| An empty array | Explicitly representing a collection with no items currently | `"orders": []` |

Relation names are part of the API contract. In Spring HATEOAS, relations for embedded resources are typically determined by `LinkRelationProvider` and can be customized with `@Relation`. If a relation is domain-specific, choose a stable name and document it so clients can reliably locate the right group of data.

Example declaring relations for DTOs:

```java
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
record OrderView(long id, String status, long total) {
}

@Relation(itemRelation = "lineItem", collectionRelation = "lineItems")
record LineItemView(long productId, String name, int quantity) {
}
```

When Spring HATEOAS needs to determine the relation for a collection of `OrderView`, the collection relation `orders` is used. For `LineItemView`, the collection relation is `lineItems`. Explicit declarations avoid relying on automatic singular/plural rules, especially for domain terms or irregular words.

## Building HAL Representations with `HalModelBuilder`

`HalModelBuilder` is located in the `org.springframework.hateoas.mediatype.hal` package. It is a HAL-specific builder that lets you construct a representation with a primary payload, embedded resources, and links.

Clients typically request representations using the `application/hal+json` media type. Example request:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Accept: application/hal+json
```

Spring Boot applications using `spring-boot-starter-hateoas` are usually already configured to serialize models as HAL. For custom-managed Spring MVC configurations, enable HAL support with `@EnableHypermediaSupport(type = HypermediaType.HAL)` or register the corresponding message converter configuration. When `HalModelBuilder` creates a representation with embedded entries, the builder also marks HAL and HAL-FORMS as the preferred media types of the model.

Commonly used methods:

| API | Role |
|---|---|
| `halModelOf(entity)` | Creates a builder with `entity` as the primary payload |
| `emptyHalModel()` | Creates a builder without a primary payload, typically used for root-level collections |
| `embed(entity, relation)` | Embeds an entity under the specified relation |
| `embed(collection, type)` | Embeds a collection and infers the relation from the element type |
| `embed(collection, relation)` | Embeds a collection under the specified relation |
| `preview(entity).forLink(link)` | Adds a link and embeds a preview under the link's relation |
| `link(link)` | Adds a link at the outermost representation level |
| `build()` | Builds the complete `RepresentationModel` |

Simple example creating a representation with an order as the primary payload and an embedded customer:

```java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

var model = HalModelBuilder.halModelOf(orderView)
    .embed(customerSummary, LinkRelation.of("customer"))
    .build();
```

`orderView` is the primary content of the representation. `customerSummary` is embedded under the `customer` relation, so when serialized as HAL, it appears at `_embedded.customer`.

For collections, pass the element type so Spring HATEOAS can determine the relation:

```java
var model = HalModelBuilder.emptyHalModel()
    .embed(orderViews, OrderView.class)
    .build();
```

With `@Relation(itemRelation = "order", collectionRelation = "orders")` on `OrderView`, the collection is placed under `_embedded.orders`.

## Combining Links and Embedded Resources

A relationship often needs both navigation capability and preview data. For instance, a client needs to display the customer's name directly on the order page while still allowing the user to open the full customer resource when selected.

Spring HATEOAS provides `preview()` to create both a link and an embedded preview simultaneously:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

Link customerLink = Link.of(
    "/orders/42/customer",
    "customer"
);

var model = HalModelBuilder.halModelOf(orderView)
    .preview(customerSummary)
    .forLink(customerLink)
    .build();
```

The result includes both `_links.customer` and `_embedded.customer`. The embedded preview's relation is derived from the link's relation, ensuring both sections always describe the same relationship. `preview()` is suitable when the embedded representation is a preview of a resource accessible through the link.

If no corresponding link is needed, use `embed(...)` directly. If a link is needed without sending a preview, add only `link(...)` or attach a link to the model. Choose based on client needs rather than embedding everything that can be fetched.

## Complete Example: Order, Customer, and Line Items

The example below builds a response for an order. The order is the primary payload; the customer is a preview attached to a link; and the line items are embedded as a collection.

```java
import java.util.List;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Relation(itemRelation = "lineItem", collectionRelation = "lineItems")
record LineItemView(long productId, String name, int quantity) {
}

record CustomerSummary(long id, String name) {
}

@Relation(itemRelation = "order", collectionRelation = "orders")
record OrderView(long id, String status, long total) {
}

record OrderDetails(
    OrderView order,
    CustomerSummary customer,
    List<LineItemView> lineItems
) {
}

interface OrderService {
    OrderDetails findDetails(long id);
}

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    RepresentationModel<?> one(@PathVariable long id) {
        OrderDetails details = orders.findDetails(id);

        Link self = linkTo(methodOn(OrderController.class).one(id))
            .withSelfRel();
        Link customer = linkTo(methodOn(OrderController.class).customer(id))
            .withRel("customer");
        EntityModel<CustomerSummary> customerPreview = EntityModel.of(
            details.customer(),
            linkTo(methodOn(OrderController.class).customer(id)).withSelfRel()
        );

        return HalModelBuilder.halModelOf(details.order())
            .link(self)
            .preview(customerPreview).forLink(customer)
            .embed(details.lineItems(), LineItemView.class)
            .build();
    }

    @GetMapping("/{id}/customer")
    CustomerSummary customer(@PathVariable long id) {
        return orders.findDetails(id).customer();
    }
}
```

In a real application, avoid calling `findDetails(id)` repeatedly across multiple endpoints if doing so triggers unnecessary queries. You can extract a `CustomerService` or use an appropriate query service. The key point here is that the builder constructs a representation with three parts: the order payload, the customer preview, and the line items collection.

Illustrative HAL response structure:

```json
{
  "id": 42,
  "status": "NEW",
  "total": 1250000,
  "_links": {
    "self": { "href": "https://api.example.test/orders/42" },
    "customer": { "href": "https://api.example.test/orders/42/customer" }
  },
  "_embedded": {
    "customer": {
      "id": 7,
      "name": "Nguyen An",
      "_links": {
        "self": {
          "href": "https://api.example.test/orders/42/customer"
        }
      }
    },
    "lineItems": [
      { "productId": 301, "name": "Keyboard", "quantity": 1 },
      { "productId": 412, "name": "Mouse", "quantity": 2 }
    ]
  }
}
```

This is an illustrative HAL payload; the actual host and scheme are generated from the current request. Clients can use the `customer` preview to immediately display the customer's name or follow `href` to access the customer resource.

## Embedding Root-Level Collections

HAL also uses `_embedded` to represent root-level collections. With `CollectionModel`, Spring HATEOAS serializes elements under the corresponding collection relation. A collection model can be built with a standard assembler:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

CollectionModel<EntityModel<OrderView>> model =
    orderAssembler.toCollectionModel(orders)
        .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

When you need to manually construct a HAL document containing only an embedded collection, use `emptyHalModel()`:

```java
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

var model = HalModelBuilder.emptyHalModel()
    .embed(orderViews, OrderView.class)
    .link(linkTo(methodOn(OrderController.class).all()).withSelfRel())
    .build();
```

If `orderViews` has elements, the collection relation is inferred from `OrderView`. If the list is empty, the `embed(collection, type)` overload still preserves the relation and produces an empty array in `_embedded`. This is useful when clients need to distinguish between an empty collection and the server not exposing that relation.

Note: `embed(collection)` without a type or relation parameter will not add an embedded entry when the collection is empty, because the builder has no metadata to infer the relation. Use an overload taking `Class<?>` or `LinkRelation` if you need to represent empty collections explicitly.

```java
import java.util.List;

var emptyOrders = HalModelBuilder.emptyHalModel()
    .embed(List.of(), OrderView.class)
    .build();
```

With `OrderView` declaring `collectionRelation = "orders"`, the representation above preserves `_embedded.orders` as an empty array.

## Nested Embedded Resources

An embedded resource can itself be a representation model containing its own links and embedded resources. This enables multi-level structures, such as an order containing a customer preview, and the customer preview containing an embedded shipping address or link to it.

```java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

var customerModel = HalModelBuilder.halModelOf(customerSummary)
    .link(customerSelf)
    .embed(addressSummary, LinkRelation.of("shippingAddress"))
    .build();

var orderModel = HalModelBuilder.halModelOf(orderView)
    .embed(customerModel, LinkRelation.of("customer"))
    .build();
```

Here, `customerModel` is a HAL representation nested inside `orderModel`. It can contain its own `_links` and `_embedded`. When serialized, clients can explore data level by level without immediately making extra requests.

Avoid unbounded nesting depth. Overly deep structures make responses hard to read, inflate payload sizes, and cause clients to download data they may never use. Only embed parts that serve the primary usage flow.

## Embedded Resource Relations

Relation names determine where data is placed inside `_embedded`. There are three common ways to control relations:

1. Use `@Relation` on the representation type to define `itemRelation` and `collectionRelation`.
2. Pass an explicit `LinkRelation` to `embed(entity, relation)` or `embed(collection, relation)`.
3. Configure a `LinkRelationProvider` if the application requires centralized naming rules.

Example passing an explicit relation:

```java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

var model = HalModelBuilder.halModelOf(orderView)
    .embed(customerSummary, LinkRelation.of("customer"))
    .embed(lineItems, LinkRelation.of("lineItems"))
    .build();
```

Custom relations should be kept stable and documented in the API contract or profile. Short names like `customer` and `lineItems` in the examples are readable relation names within the scope of this lesson; for public HAL APIs, use registered relations or absolute relation URIs. If you want to display short names for custom relation URIs, configure CURIEs so clients can expand those names back to their base URIs. Do not silently change the meaning or name of a relation if existing clients look up `_embedded.customer`.

## When to Embed vs. Link Only?

Embedding data can reduce the number of requests a client needs to send. However, each embedded representation makes the response larger and reflects a snapshot from the moment the server handled the request.

| Scenario | Recommended Approach | Reason |
|---|---|---|
| Client always needs the customer name when viewing an order | Embed a customer preview and keep the `customer` link | Reduces extra requests while still allowing access to the full resource |
| Related resource is large or rarely opened | Provide a link only | Avoids sending data the client does not use |
| Collection may contain thousands of items | Use a link to a paginated endpoint | Avoids oversized payloads and caching difficulties |
| Related data changes frequently | Consider link-only or a preview with clear caching/TTL | Prevents clients from relying on stale snapshots |
| Client needs a few fields to display a list | Embed a small preview DTO | Limits data size and keeps representations compact |

An embedded resource does not replace the canonical resource. When clients need the latest data or need to perform actions on the related resource, they can follow the link to the canonical URI. The server must design appropriate cache headers because the parent response may contain copies of child resource data.

## Testing `_embedded` with MockMvc

Endpoint tests should assert both `_links` and `_embedded`, including relation names and object/array shapes:

```java
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderEmbeddedResourcesTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @Test
    void embedsCustomerPreviewAndLineItems() throws Exception {
        given(orders.findDetails(42L)).willReturn(new OrderDetails(
            new OrderView(42L, "NEW", 1_250_000L),
            new CustomerSummary(7L, "Nguyen An"),
            List.of(new LineItemView(301L, "Keyboard", 1))
        ));

        mockMvc.perform(get("/orders/{id}", 42).accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.customer.href").exists())
            .andExpect(jsonPath("$._embedded.customer.name").value("Nguyen An"))
            .andExpect(jsonPath("$._embedded.lineItems").isArray())
            .andExpect(jsonPath("$._embedded.lineItems[0].productId").value(301));
    }
}
```

This test slice requires `OrderController` to use `HalModelBuilder` as in the example and mocks `OrderService`. If the application requires manual HAL configuration, import the corresponding hypermedia configuration; Spring Boot with the HATEOAS starter typically auto-configures HAL. You should also test empty collections using `embed(emptyList, OrderView.class)` to verify that `_embedded.orders` exists as an empty array.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing `_embedded` with `_links` | Clients look for data in links or URIs in embedded objects | Use `_links` for navigation URIs and `_embedded` for inline representations |
| Not declaring stable relations | Key names may change based on inference rules | Use `@Relation`, `LinkRelation`, or `LinkRelationProvider` |
| Embedding every related resource | Large responses, higher latency, and redundant data | Embed only data clients frequently need |
| Using `embed(collection)` with an empty collection | The relation does not appear in `_embedded` | Use `embed(collection, Type.class)` or an explicit relation |
| Assuming embedded representations are always fresh | Clients may use stale snapshots | Follow the canonical link when fresh data is needed and configure caching appropriately |
| Embedding large unpaginated collections | Huge payloads and high memory usage | Provide a link to a paginated collection |
| Using `preview()` without a corresponding link | Fails to express full navigation semantics | Use `preview(entity).forLink(link)` or `embed()` if only inline data is needed |
| Not testing `_embedded` | Relation changes can break clients undetected | Assert relation names and object/array structures in HAL responses |

## Key Takeaways

`_embedded` in HAL contains representations of related resources grouped by link relation. `_links` provides navigation URIs, while `_embedded` provides inline data; a relationship can appear in both places. Spring HATEOAS supports building this structure with `HalModelBuilder`: use `halModelOf()` for the primary payload, `embed()` for resources or collections, `preview().forLink()` when both a link and preview are needed, and `emptyHalModel()` for root-level collections. Use `@Relation` or `LinkRelation` to keep relation names stable, handle empty collections explicitly, and embed only data that genuinely benefits clients.

## References

- [Spring HATEOAS – HAL representation models and embedded resources](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
- [HalModelBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalModelBuilder.html)
- [HAL specification](https://stateless.group/hal_specification.html)
