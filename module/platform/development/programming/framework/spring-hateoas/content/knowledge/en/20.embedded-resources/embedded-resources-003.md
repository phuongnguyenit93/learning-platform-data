# Embedded Item

In a HAL representation, an embedded item is a related resource placed directly inside the `_embedded` section of the parent representation. For example, when a client reads an order, the API can embed a summary of the customer who placed the order directly in the response. The client can display the customer's name without sending an additional request to fetch the customer resource.

An embedded item is useful when one resource is frequently consumed together with a related resource, the embedded data is reasonably sized, and the API wants to reduce round-trips. Even so, an embedded item still carries its own relational semantics. In HAL, the key under `_embedded` is a link relation; if the client needs to access the full resource or refresh the data, the response should provide the corresponding link in `_links`.

Spring HATEOAS provides `HalModelBuilder` to build HAL representations with embedded resources. For a related resource that has both a URI and a preview, the chained call `preview(...).forLink(...)` creates both the link and the embedded content under the same relation. For an object that needs to be embedded without an accompanying navigation link, you can use `embed(...)`.

After this lesson, you will be able to:

- Explain embedded items and distinguish them from links to other resources.
- Read `_embedded` and `_links` structures in HAL.
- Use `HalModelBuilder` to build a parent representation with an embedded item.
- Use `preview(...).forLink(...)` to expose a link along with a preview.
- Use `embed(..., LinkRelation)` to specify the relation of an embedded item.
- Control relation names with `@Relation` or `LinkRelationProvider`.
- Embed a hypermedia representation with its own links and nested embedded resources.
- Evaluate payload size, data consistency, access permissions, and HAL contract testing.

## 1. What Is an Embedded Item?

Suppose an order management API has the following resources:

- Order: `/orders/4711`.
- Customer: `/customers/42`.

A response containing only a link to the customer:

~~~json
{
  "id": "4711",
  "status": "AWAITING_PAYMENT",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/4711"
    },
    "customer": {
      "href": "https://api.example.com/customers/42"
    }
  }
}
~~~

The client knows there is a related `customer` resource, but to display the customer's name it must send another request to that href.

If the API embeds a customer preview, the response might look like:

~~~json
{
  "id": "4711",
  "status": "AWAITING_PAYMENT",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/4711"
    },
    "customer": {
      "href": "https://api.example.com/customers/42"
    }
  },
  "_embedded": {
    "customer": {
      "id": "42",
      "displayName": "An Nguyen",
      "tier": "GOLD"
    }
  }
}
~~~

The client can use the data in `_embedded.customer` for quick display. When it needs the latest information or more detailed fields, the client follows `_links.customer`.

An embedded item typically has these characteristics:

- Resides inside the parent resource's representation.
- Placed under a meaningful relation, such as `customer`, `shippingAddress`, or `owner`.
- Can be a simple DTO or a hypermedia representation with its own links.
- Can be accompanied by a link to the full resource.

### 1.1. Embedded Items Differ from Nested JSON Properties

A DTO may have a property:

~~~json
{
  "id": "4711",
  "customer": {
    "id": "42",
    "displayName": "An Nguyen"
  }
}
~~~

This is ordinary nested JSON. HAL uses `_embedded` to express a related representation under a link relation:

~~~json
{
  "id": "4711",
  "_embedded": {
    "customer": {
      "id": "42",
      "displayName": "An Nguyen"
    }
  }
}
~~~

The distinction matters to hypermedia clients. `customer` inside `_embedded` is the relation of an embedded resource; it can correspond to the `customer` link relation in `_links`. Clients can treat the embedded data as a preview of the target resource.

### 1.2. Embedded Items vs. Embedded Collections

HAL uses `_embedded` for both single resources and collections:

| Case | Typical Structure |
|---|---|
| A single customer | `_embedded.customer: { ... }` |
| Multiple line items | `_embedded.lineItems: [ ... ]` |
| A shipping address | `_embedded.shippingAddress: { ... }` |

Single and collection relations should be clearly named. For a given resource type, Spring HATEOAS can obtain relation names from `@Relation` or `LinkRelationProvider`.

## 2. When Should You Embed an Item?

Embedding a related resource is beneficial when that data is frequently used alongside the parent resource. For example:

- An order embeds a customer summary.
- An article embeds author information.
- A support ticket embeds an assignee summary.
- A product embeds a thumbnail or category information.
- An appointment embeds a location summary.

Do not embed an entire related resource just because you can. Consider:

- **Usage frequency:** Does the client frequently need that data immediately when reading the parent resource?
- **Size:** Does the embedded item inflate the response too much?
- **Volatility:** Does the embedded data change frequently and always need to be fresh?
- **Access permissions:** Is someone reading the parent resource allowed to view the embedded fields?
- **Navigability:** Does the client need a link to access the full resource?

A common design pattern is to embed a summary DTO and provide a link to the full resource. The summary DTO should contain only the fields needed for the parent response's use case.

## 3. HAL Structure When Embedding an Item

In HAL, `_links` contains links and `_embedded` contains embedded representations. Example:

~~~json
{
  "id": "4711",
  "status": "AWAITING_PAYMENT",
  "_links": {
    "self": {
      "href": "/orders/4711"
    },
    "customer": {
      "href": "/customers/42"
    }
  },
  "_embedded": {
    "customer": {
      "id": "42",
      "displayName": "An Nguyen"
    }
  }
}
~~~

Here:

- `self` points to the current order.
- `customer` in `_links` points to the customer resource.
- `customer` in `_embedded` is the embedded customer data.
- The same `customer` relation links the preview to the target resource.

Not every embedded item is required to have a corresponding link. If you only want to include a snapshot or a slice of data in the parent representation, you can embed it under a relation without adding a link. However, if the item represents a resource with an independent URI and clients need to navigate to it, provide an explicit link.

### 3.1. A Relation Can Appear in Both Sections

You can see the same relation name in both `_links` and `_embedded`:

~~~json
{
  "_links": {
    "customer": {
      "href": "/customers/42"
    }
  },
  "_embedded": {
    "customer": {
      "id": "42",
      "displayName": "An Nguyen"
    }
  }
}
~~~

These two sections complement each other:

- The link provides the navigation URI.
- The embedded item provides content for immediate use by the client.

Clients should not assume embedded data is always the latest version. If data may change between when the response was created and when the client uses it, the client can follow the link to refresh.

## 4. Building an Embedded Item with HalModelBuilder

`HalModelBuilder` is Spring HATEOAS's dedicated API for constructing representations in HAL's idiom. It supports a primary payload, multiple embedded documents, and HAL patterns such as previews.

For example, the primary payload is an order:

~~~java
OrderRepresentation order = new OrderRepresentation(
    orderId,
    "AWAITING_PAYMENT",
    total
);
~~~

The customer preview:

~~~java
CustomerPreview customer = new CustomerPreview(
    customerId,
    "An Nguyen",
    "GOLD"
);
~~~

Creating the link to the customer:

~~~java
Link customerLink = linkTo(
    methodOn(CustomerController.class).one(customerId)
).withRel("customer");
~~~

In the example, `orderId`, `customerId`, and `total` are values obtained from the loaded order data and customer relationship.

Then build the HAL representation:

~~~java
RepresentationModel<?> model = HalModelBuilder
    .halModelOf(order)
    .preview(customer)
    .forLink(customerLink)
    .link(
        linkTo(methodOn(OrderController.class).one(orderId))
            .withSelfRel()
    )
    .build();
~~~

The `preview(customer).forLink(customerLink)` chain means:

1. `preview(customer)` provides the embedded payload.
2. `forLink(customerLink)` completes the preview configuration with the target link.
3. The link's relation is used as the key in `_embedded`.
4. That link is also added to `_links` of the parent representation.

The resulting HAL structure:

~~~json
{
  "id": "4711",
  "status": "AWAITING_PAYMENT",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "/orders/4711"
    },
    "customer": {
      "href": "/customers/42"
    }
  },
  "_embedded": {
    "customer": {
      "id": "42",
      "displayName": "An Nguyen",
      "tier": "GOLD"
    }
  }
}
~~~

Key imports:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

### 4.1. Enabling HAL Support

In a Spring MVC application not using Spring Boot auto-configuration, you can enable HAL with `@EnableHypermediaSupport`:

~~~java
@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
public class HypermediaConfiguration {
}
~~~

Imports:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
~~~

A Spring Boot application may already have hypermedia auto-configured. Use the existing configuration and avoid registering duplicate converters or HAL modules.

`HalModelBuilder` is a HAL-specific API. If an endpoint supports multiple media types, consider how to build representations suitable for each format rather than assuming a HAL structure can be used verbatim for all media types.

## 5. Integrating into a Controller

Suppose the API has DTOs:

~~~java
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}

public record CustomerPreview(
    UUID id,
    String displayName,
    String tier
) {}
~~~

The controller fetches order data and the customer preview:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;
    private final CustomerQueryService customerQueryService;

    public OrderController(
            OrderService orderService,
            CustomerQueryService customerQueryService) {
        this.orderService = orderService;
        this.customerQueryService = customerQueryService;
    }

    @GetMapping("/{id}")
    public RepresentationModel<?> one(@PathVariable("id") UUID id) {
        Order order = orderService.getRequired(id);
        CustomerPreview customer =
            customerQueryService.getPreview(order.getCustomerId());

        OrderRepresentation content = new OrderRepresentation(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );

        Link self = linkTo(
            methodOn(OrderController.class).one(id)
        ).withSelfRel();

        Link customerLink = linkTo(
            methodOn(CustomerController.class).one(customer.id())
        ).withRel("customer");

        return HalModelBuilder.halModelOf(content)
            .preview(customer)
            .forLink(customerLink)
            .link(self)
            .build();
    }
}
~~~

The example assumes `OrderService` loads the order, while `CustomerQueryService` returns only a preview DTO. There is no need to load the full customer aggregate if the response only needs the name and membership tier.

Additional imports:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

The controller coordinates data fetching and representation assembly. If the preview-building rules are reused across multiple endpoints, you can move the HAL model creation into an assembler or dedicated component to avoid duplication.

## 6. Embedding an Item Without a Link Using embed

An embedded item does not always have its own URI or require navigation. For example, an order may contain a copy of the shipping address at the time of purchase. This address is a transaction snapshot; it is not necessarily an independent resource that clients can update.

Use `embed(entity, relation)` to add a payload to `_embedded` with an explicit relation:

~~~java
ShippingAddressSnapshot address = new ShippingAddressSnapshot(
    "12 Nguyen Hue",
    "District 1",
    "Ho Chi Minh City"
);

RepresentationModel<?> model = HalModelBuilder
    .halModelOf(order)
    .embed(address, LinkRelation.of("shippingAddress"))
    .link(self)
    .build();
~~~

The generated HAL has the structure:

~~~json
{
  "id": "4711",
  "_links": {
    "self": {
      "href": "/orders/4711"
    }
  },
  "_embedded": {
    "shippingAddress": {
      "street": "12 Nguyen Hue",
      "district": "District 1",
      "city": "Ho Chi Minh City"
    }
  }
}
~~~

In this example there is no `_links.shippingAddress`, because the snapshot is not an independently navigable resource. Clients read it as part of the order data.

Imports:

~~~java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;
~~~

### 6.1. Choosing an Explicit Relation

The overload:

~~~java
.embed(address, LinkRelation.of("shippingAddress"))
~~~

lets you choose a relation without depending on the Java class name. This is useful when:

- The internal class name does not fit the API contract.
- A single DTO is reused across multiple contexts.
- You want relation names to remain stable when refactoring classes.
- Multiple payload types need to be clearly distinguished.

If a relation is used in multiple places, define it as a constant:

~~~java
public final class OrderRelations {

    public static final LinkRelation CUSTOMER =
        LinkRelation.of("customer");

    public static final LinkRelation SHIPPING_ADDRESS =
        LinkRelation.of("shippingAddress");

    private OrderRelations() {}
}
~~~

Then use `OrderRelations.SHIPPING_ADDRESS` in the builder. Relations are part of the API contract, so avoid renaming them arbitrarily once clients depend on them.

## 7. Naming Relations with @Relation

When embedding an object with `embed(entity)` without passing an explicit relation, Spring HATEOAS must determine the relation name from the object's type. `LinkRelationProvider` is responsible for looking up the relation. A common way to declare it is using `@Relation`.

Example:

~~~java
@Relation(
    itemRelation = "customer",
    collectionRelation = "customers"
)
public record CustomerPreview(
    UUID id,
    String displayName,
    String tier
) {}
~~~

Attributes:

- `itemRelation` defines the relation when referring to a single resource.
- `collectionRelation` defines the relation when referring to a collection.
- `value` is an alias for `itemRelation`, so `value = "customer"` can also be used for the item relation.

Once declared, you can use:

~~~java
HalModelBuilder.halModelOf(order)
    .embed(customerPreview)
    .link(self)
    .build();
~~~

Spring HATEOAS looks up the relation for `CustomerPreview` and uses it as the embedded key. If you need absolute control over the relation name at the call site, use the `embed(customerPreview, LinkRelation.of("customer"))` overload.

Import:

~~~java
import org.springframework.hateoas.server.core.Relation;
~~~

### 7.1. Default Relation Inference Rules

Without `@Relation` or a custom `LinkRelationProvider`, Spring HATEOAS can infer the relation from the class name. The default rule uses the lowercased class name for items and appends the `List` suffix for collections; if the EVO Inflector library is on the classpath, it can compute plural forms algorithmically.

Because the default rules depend on class names and classpath configuration, public APIs should explicitly declare relations for important embedded types. This prevents relation names from changing merely because a DTO was refactored or a dependency changed.

## 8. Embedding a Representation with Its Own Links

An embedded item does not have to be a plain DTO. It can be a hypermedia representation with its own links or even contain other embedded resources.

For example, creating a customer representation:

~~~java
EntityModel<CustomerPreview> customerModel = EntityModel.of(
    customerPreview,
    linkTo(methodOn(CustomerController.class).one(customerPreview.id()))
        .withSelfRel()
);
~~~

Related imports:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.LinkRelation;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

You can embed that representation into the parent model with an explicit relation:

~~~java
RepresentationModel<?> orderModel = HalModelBuilder
    .halModelOf(orderRepresentation)
    .embed(customerModel, LinkRelation.of("customer"))
    .link(orderSelf)
    .build();
~~~

Then the embedded customer can include both its data and its own `_links.self`. A link at the parent level can still be kept if clients need to navigate directly from the order to the customer.

Conceptual structure:

~~~json
{
  "id": "4711",
  "_links": {
    "self": {
      "href": "/orders/4711"
    }
  },
  "_embedded": {
    "customer": {
      "id": "42",
      "displayName": "An Nguyen",
      "_links": {
        "self": {
          "href": "/customers/42"
        }
      }
    }
  }
}
~~~

Use nested representations when clients need to discover relationships of the embedded item. If only a few fields are needed for display, a plain preview DTO is lighter and simpler.

## 9. Embedding an Item vs. Link Previews

The two operations `embed(...)` and `preview(...).forLink(...)` serve different purposes:

| API | Main Result | When to Use |
|---|---|---|
| `embed(item, rel)` | Adds item to `_embedded` | Snapshots or nested data without needing a link |
| `preview(item).forLink(link)` | Adds link to `_links` and preview to `_embedded` | The item is a preview of the target resource |
| `embed(collection, rel)` | Adds multiple items under the relation | Collection nested inside a representation |
| `preview(collection).forLink(link)` | Collection link plus collection preview | Related collection with its own URI |

If clients can access the target resource, a preview is usually the right choice: the response supplies data for immediate use and a link for navigation. If the payload is purely a snapshot tied to the parent resource, a standalone embed may be semantically more accurate.

Do not use `embed(...)` just to avoid designing endpoints for data that genuinely needs independent access, updates, or authorization.

## 10. Embedded Collections and Empty Cases

This lesson focuses on a single item, but it is important to understand how the builder distinguishes an item from a collection. For a collection:

~~~java
HalModelBuilder.halModelOf(order)
    .embed(reviews, ReviewPreview.class)
    .link(self)
    .build();
~~~

Spring HATEOAS infers the collection relation from `ReviewPreview`. If the collection has elements, they are placed into an array inside `_embedded`.

If the collection is empty and only a collection without a fallback type is passed, the builder has no data to infer the relation; in that case, the relation may be omitted. You can pass an explicit type or relation:

~~~java
HalModelBuilder.halModelOf(order)
    .embed(Collections.emptyList(), ReviewPreview.class)
    .link(self)
    .build();
~~~

Import for the empty collection example:

~~~java
import java.util.Collections;
~~~

Or:

~~~java
HalModelBuilder.halModelOf(order)
    .embed(Collections.emptyList(), LinkRelation.of("reviews"))
    .link(self)
    .build();
~~~

This allows the response to explicitly advertise an empty embedded collection:

~~~json
{
  "_embedded": {
    "reviews": []
  }
}
~~~

For a single item, if no related data exists, decide whether the API contract should omit the embedded relation or return a dedicated empty representation. Do not turn a non-existent item into a fake object with null fields if that misleads clients about the resource's state.

## 11. Testing Embedded Items with MockMvc

Tests should verify:

- Media type is HAL JSON when requested by the client.
- The embedded item appears under the correct relation.
- The preview content contains the expected public fields.
- The corresponding link points to the target resource.
- Internal fields are not serialized.
- When no relationship exists, the response follows the chosen convention.

Example:

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    OrderService orderService;

    @MockBean
    CustomerQueryService customerQueryService;

    @Test
    void embedsCustomerPreviewAndExposesItsLink() throws Exception {
        UUID orderId = UUID.fromString(
            "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
        );
        UUID customerId = UUID.fromString(
            "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
        );

        given(orderService.getRequired(orderId))
            .willReturn(orderWithCustomer(orderId, customerId));

        given(customerQueryService.getPreview(customerId))
            .willReturn(new CustomerPreview(
                customerId,
                "An Nguyen",
                "GOLD"
            ));

        mvc.perform(get("/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._embedded.customer.id")
                .value(customerId.toString()))
            .andExpect(jsonPath("$._embedded.customer.displayName")
                .value("An Nguyen"))
            .andExpect(jsonPath("$._embedded.customer.tier")
                .value("GOLD"))
            .andExpect(jsonPath("$._links.customer.href")
                .value(endsWith("/customers/" + customerId)));
    }
}
~~~

The `orderWithCustomer(...)` fixture and services are test components of the application. Common imports:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

### 11.1. Testing Relations and Data Fields

If the `customer` relation is renamed to `buyer`, the JSONPath also changes from `$._embedded.customer` to `$._embedded.buyer`. This is an API contract change, so tests should guard the published relation names.

Also verify that the embedded DTO only includes permitted fields. Accidentally embedding a JPA entity directly can expose internal fields or cause serialization loops through bidirectional relationships.

### 11.2. Testing When the Item Does Not Exist

If an order has no associated customer or the customer has been deleted, the API should define clear behavior:

- Omit both the link and the embedded item if the relationship no longer exists.
- Keep the link but omit the preview if the target resource cannot be read.
- Return a relationship status representation if business rules require an explicit explanation.

Do not return a fake embedded object just to preserve the JSON shape. Test this case to ensure clients accurately recognize the relationship's state.

## 12. Performance, Consistency, and Security

Embedding an item reduces extra requests but increases response size. It can also cause data in the embedded item to be older than data at the target resource.

Key principles:

- Embed only fields required for the parent representation's use case.
- Use preview DTOs instead of directly serializing JPA entities.
- Avoid deep multi-level embedding if it makes payloads heavy and hard to control.
- Consider caching and the timestamp when preview data is generated.
- If clients need the latest data, provide a link to fetch the target resource.
- Embed only fields that the current user is permitted to read.
- Do not treat hiding an embedded item or link as the sole security mechanism; the target endpoint must still enforce authorization.

For example, a customer may have a private email address. A user permitted to read an order may not be permitted to read the customer's email. The preview DTO must be constructed according to the current request's permissions and include only disclosable data.

If many requests read orders and customers together, avoid N+1 queries when building previews for a large collection. Use projections, batch queries, or optimized queries to fetch relational data in bulk.

## 13. Common Mistakes When Embedding Items

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing embedded items with ordinary JSON properties | Clients do not receive HAL relation semantics | Place items in `_embedded` via the HAL model builder |
| Embedding data without a link when the resource has its own URI | Clients struggle to access the full version or refresh | Use `preview(...).forLink(...)` |
| Using the wrong relation | Clients cannot locate the embedded item | Declare `@Relation` or an explicit relation |
| Embedding a full JPA entity | Exposes internal fields, causes cycles, or bloats payloads | Use a preview DTO |
| Nesting too many levels | Heavy and hard-to-maintain responses | Embed only frequently used data |
| Assuming previews are always fresh | Clients rely on stale data | Follow the link to refresh when needed |
| Not checking permissions for embedded data | Information leakage via the parent resource | Enforce authorization before building previews |
| Using an embedded snapshot as a navigable resource | Clients expect a non-existent URI | Add a link only when a target resource exists |
| Not testing relation names | Relation changes break clients | Test `_embedded` and `_links` |

## 14. Workflow for Designing Embedded Items

When embedding a related resource in HAL, follow this sequence:

1. Identify the parent resource and related item that clients frequently need together.
2. Decide whether the item is a preview of an independent resource or a snapshot belonging to the parent resource.
3. Create a DTO containing only the fields that should be exposed.
4. Choose a stable relation using `@Relation` or `LinkRelation`.
5. If the item has its own URI, create a link to it and use `preview(item).forLink(link)`.
6. If only a snapshot is needed, use `embed(item, relation)` without creating a fake link.
7. If the item has its own relationships and links, consider embedding a hypermedia representation.
8. Review payload size, access permissions, and data refresh strategy.
9. Test media type, relation, embedded content, href, and missing-item cases.
10. Monitor response sizes and query counts when embedding inside large collections.

## 15. Summary

An embedded item enables a HAL representation to include a related resource directly under `_embedded`. It helps clients use frequently needed data without sending extra requests. When the target resource has its own URI, expose a link in `_links` and optionally embed a corresponding preview.

Spring HATEOAS provides `HalModelBuilder` for this purpose. `preview(...).forLink(...)` creates both a link and an embedded preview; `embed(..., LinkRelation)` embeds a payload under an explicit relation. `@Relation` helps manage item and collection relation names. When choosing the right data, relations, and access policies, embedded resources make responses more convenient while preserving hypermedia navigability.

## References

- [Spring HATEOAS Reference — Building HAL representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal): `HalModelBuilder`, previews, and embedded documents.
- [Spring HATEOAS API — HalModelBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalModelBuilder.html): `halModelOf`, `preview`, `forLink`, `embed`, and `build` APIs.
- [Spring HATEOAS API — Relation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/Relation.html): configuring item relations and collection relations.
- [Spring HATEOAS API — LinkRelationProvider](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/LinkRelationProvider.html): how relations are determined for resources and collections.
