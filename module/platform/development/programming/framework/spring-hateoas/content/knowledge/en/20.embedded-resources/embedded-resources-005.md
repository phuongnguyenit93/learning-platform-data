# Nested Embedded in Spring HATEOAS

Nested embedding is a way of representing a resource embedded inside another resource, where the embedded resource can itself contain more deeply embedded resources. In HAL, this structure is expressed with nested `_embedded` objects. It allows clients to receive a portion of related data in the same response and continue discovering relationships at each level.

In Spring HATEOAS, **HalModelBuilder** is designed to build complex HAL representations. The builder can embed ordinary objects or an already constructed HAL representation that has its own links and embedded resources. As a result, an order can embed a customer, the customer can embed an address, and the order can also embed a list of items. Each level retains its own relations and links.

## 1. What Is Nested Embedding?

Suppose an API returns an order resource. Clients often need the order details, the buyer, and the list of line items. If only links are returned, the client must call additional endpoints to fetch customer and item information. By embedding pieces of data that are frequently consumed together, the client can receive a richer response.

A HAL structure might look like this:

~~~json
{
  "id": 42,
  "status": "PAID",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_embedded": {
    "customer": {
      "id": 7,
      "name": "An Nguyen",
      "_links": {
        "self": {
          "href": "/customers/7"
        }
      },
      "_embedded": {
        "address": {
          "city": "Ho Chi Minh City",
          "_links": {
            "self": {
              "href": "/customers/7/address"
            }
          }
        }
      }
    },
    "items": [
      {
        "id": 3,
        "sku": "KB-01",
        "quantity": 2,
        "_links": {
          "self": {
            "href": "/orders/42/items/3"
          }
        }
      }
    ]
  }
}
~~~

There are three resource levels:

1. **order** is the root resource.
2. **customer** and **items** are resources embedded directly inside order.
3. **address** is embedded inside customer.

Each embedded relation has its own name. In the example, `customer`, `items`, and `address` are relation keys located under `_embedded`. Child resources can also have their own `_links` so clients can open them independently.

Nested embedding is a structure of the hypermedia representation. It does not require domain objects or JPA entities to share the same nested structure.

## 2. Distinguishing Embedded Resources from Ordinary Nested Objects

A nested object in JSON is just a piece of data:

~~~json
{
  "id": 42,
  "customer": {
    "id": 7,
    "name": "An Nguyen"
  }
}
~~~

This structure does not indicate that `customer` is a hypermedia resource. It has no relation in `_embedded` and does not necessarily have a link to access the customer independently.

In HAL, an embedded resource is placed under `_embedded` and associated with a link relation:

~~~json
{
  "id": 42,
  "_embedded": {
    "customer": {
      "id": 7,
      "name": "An Nguyen",
      "_links": {
        "self": {
          "href": "/customers/7"
        }
      }
    }
  }
}
~~~

This helps clients recognize `customer` as a related embedded resource that can be accessed via its `self` link. When the child representation also has `_embedded`, the structure becomes nested embedding.

## 3. When Should You Embed Multiple Levels?

Not every domain relationship should become an embedded resource. The decision to embed should be based on how clients consume the data.

| Scenario | Typically Appropriate Representation |
|---|---|
| Small data almost always displayed with the parent resource | Embed |
| Summary of a related resource | Embed a preview |
| Resource that can be accessed independently | Provide a link; optionally embed if the use case requires it |
| Large collection needing pagination or filtering | Link to a collection endpoint |
| Sensitive data or data with separate view permissions | Embed only after checking permissions and restricting fields |
| Relationship that may grow into a deep graph or cycle | Limit depth and use links for the rest |

For example, customer details can be embedded in an order if the order screen always needs the customer's name and basic contact info. The customer's transaction history list may be too large to embed; expose a link to the transactions collection and let the client load it on demand.

## 4. Using HalModelBuilder to Build Multi-Level Representations

Spring HATEOAS provides **HalModelBuilder** in the `org.springframework.hateoas.mediatype.hal` package. This is the dedicated API for creating a HAL representation with a primary payload, embedded documents, and links.

Commonly used methods:

| Method | Role |
|---|---|
| `halModelOf(entity)` | Creates a builder with a primary payload |
| `emptyHalModel()` | Creates a builder without a primary payload |
| `embed(entity, relation)` | Embeds an object with the specified relation |
| `embed(collection, relation)` | Embeds a collection under the specified relation |
| `embed(collection, type)` | Infers the relation from the element type; also supports empty collections |
| `link(link)` | Adds a link to the current representation level |
| `preview(entity).forLink(link)` | Embeds a preview attached to a link with the same relation |
| `build()` | Creates the final `RepresentationModel` |

The key point is that `embed(...)` can accept a previously constructed HAL representation. When embedding a child representation, its links and embedded resources remain inside that child resource. This is the mechanism for building multi-level structures.

## 5. Build Child Resources First, Then Embed into the Parent

Consider an order with a customer and an address. Each child resource is built with its own `HalModelBuilder`:

~~~java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.mediatype.hal.HalModelBuilder;

RepresentationModel<?> addressModel =
    HalModelBuilder.halModelOf(addressDto)
        .link(addressSelfLink)
        .build();

RepresentationModel<?> customerModel =
    HalModelBuilder.halModelOf(customerDto)
        .link(customerSelfLink)
        .embed(addressModel, LinkRelation.of("address"))
        .build();

RepresentationModel<?> orderModel =
    HalModelBuilder.halModelOf(orderDto)
        .link(orderSelfLink)
        .embed(customerModel, LinkRelation.of("customer"))
        .build();
~~~

The variables `addressDto`, `customerDto`, and `orderDto` are DTOs mapped from domain objects. `addressSelfLink`, `customerSelfLink`, and `orderSelfLink` are `Link` instances built from controller mappings or appropriate URIs.

Model construction flow:

1. Create the address representation and add its `self` link.
2. Embed the address representation into customer under the `address` relation.
3. Create the customer representation and add its `self` link.
4. Embed the customer representation into order under the `customer` relation.
5. Create the root order representation and add its `self` link.

When the HAL serializer processes the root representation, it can produce `_embedded.customer._embedded.address`. Each level's `self` link resides in its respective representation.

## 6. Embedding a Collection at a Child Level

An order typically has multiple line items. You can build a separate representation for each item and embed the list under the `items` relation.

~~~java
import java.util.List;

List<?> itemModels = order.getItems().stream()
    .map(item -> HalModelBuilder.halModelOf(itemMapper.toDto(item))
        .link(itemLink(item))
        .build())
    .toList();

RepresentationModel<?> orderModel =
    HalModelBuilder.halModelOf(orderDto)
        .link(orderSelfLink)
        .embed(itemModels, LinkRelation.of("items"))
        .build();
~~~

Here, each item model has its DTO data and its own `self` link. `embed(itemModels, LinkRelation.of("items"))` places the entire list under the `items` relation.

HAL serializes the collection as an array:

~~~json
{
  "_embedded": {
    "items": [
      {
        "id": 3,
        "sku": "KB-01",
        "_links": {
          "self": {
            "href": "/orders/42/items/3"
          }
        }
      },
      {
        "id": 4,
        "sku": "MS-02",
        "_links": {
          "self": {
            "href": "/orders/42/items/4"
          }
        }
      }
    ]
  }
}
~~~

If the list can grow large, do not embed all of it. Instead, embed a few preview items or provide only a link to the `/orders/{id}/items` collection so the client can paginate.

## 7. Combining Nested Embeds in a Complete Representation

You can combine customer, address, and items into a single order representation:

~~~java
List<?> itemModels = order.getItems().stream()
    .map(item -> HalModelBuilder.halModelOf(itemMapper.toDto(item))
        .link(itemLink(item))
        .build())
    .toList();

RepresentationModel<?> addressModel =
    HalModelBuilder.halModelOf(addressDto)
        .link(addressSelfLink)
        .build();

RepresentationModel<?> customerModel =
    HalModelBuilder.halModelOf(customerDto)
        .link(customerSelfLink)
        .embed(addressModel, LinkRelation.of("address"))
        .build();

RepresentationModel<?> orderModel =
    HalModelBuilder.halModelOf(orderDto)
        .link(orderSelfLink)
        .embed(customerModel, LinkRelation.of("customer"))
        .embed(itemModels, LinkRelation.of("items"))
        .build();
~~~

The result has the general shape:

~~~json
{
  "id": 42,
  "status": "PAID",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_embedded": {
    "customer": {
      "id": 7,
      "_links": {
        "self": {
          "href": "/customers/7"
        }
      },
      "_embedded": {
        "address": {
          "city": "Ho Chi Minh City",
          "_links": {
            "self": {
              "href": "/customers/7/address"
            }
          }
        }
      }
    },
    "items": [
      {
        "id": 3,
        "_links": {
          "self": {
            "href": "/orders/42/items/3"
          }
        }
      }
    ]
  }
}
~~~

This example illustrates the HAL structure. Actual data fields depend on the DTOs and serializer; links must be created according to the mappings or URIs exposed by the API.

## 8. Using @Relation for Consistent Embedded Relation Naming

When relations are inferred from representation types, Spring HATEOAS can use **@Relation** to determine item relation and collection relation names.

~~~java
import org.springframework.hateoas.server.core.Relation;

@Relation(
    itemRelation = "orderItem",
    collectionRelation = "items"
)
public record OrderItemDto(
    Long id,
    String sku,
    Integer quantity
) {}
~~~

`itemRelation` describes the relation name for a single element; `collectionRelation` describes the relation name for a collection. This is especially helpful when the serializer or assembler needs to infer relation names from data types.

When using `HalModelBuilder.embed(collection, LinkRelation.of("items"))`, the relation is passed directly and does not need to be inferred from the annotation. Choose a consistent convention across the entire API to avoid having the same resource type appear under different relation names across endpoints.

## 9. Previews for Resources with Their Own Links

Sometimes clients need partial information about a related resource while still needing a link to open the full version. HAL supports previews: the representation embeds a summary under the same relation as the link pointing to the full resource.

With `HalModelBuilder`, you can write:

~~~java
import org.springframework.hateoas.Link;

Link customerLink = Link.of(
    "/customers/7",
    "customer"
);

RepresentationModel<?> orderModel =
    HalModelBuilder.halModelOf(orderDto)
        .link(orderSelfLink)
        .preview(customerSummaryDto)
        .forLink(customerLink)
        .build();
~~~

The builder adds the `customer` link at the order level and places the customer preview under `_embedded.customer`. Clients receive the summary immediately in the response and can follow the link to fetch the full resource.

A preview differs from embedding the entire customer representation. Select the minimal fields needed for the use case, such as display name and customer tier, rather than embedding the full profile.

## 10. Empty Collections When the Relation Still Needs to Appear

An empty collection can still be part of the API contract. The overload taking only a collection has no type or relation to infer the name when the collection is empty, so no embedded entry is added. When you want `_embedded.items` to always appear as an empty array, use an overload accepting an explicit type or `LinkRelation`.

Example:

~~~java
import java.util.List;

RepresentationModel<?> orderModel =
    HalModelBuilder.halModelOf(orderDto)
        .link(orderSelfLink)
        .embed(List.of(), OrderItemDto.class)
        .build();
~~~

Or specify the relation directly:

~~~java
RepresentationModel<?> orderModel =
    HalModelBuilder.halModelOf(orderDto)
        .link(orderSelfLink)
        .embed(List.of(), LinkRelation.of("items"))
        .build();
~~~

The result can preserve the structure:

~~~json
{
  "id": 42,
  "_embedded": {
    "items": []
  }
}
~~~

This helps clients clearly distinguish an empty collection from an unpublished relation. The API should choose and maintain a consistent convention.

## 11. Placing Relations and Links at the Right Level

In nested embedding, links must be placed on the proper representation. Order links belong at the order level; customer links belong inside customer; address links belong inside address.

Example:

~~~java
RepresentationModel<?> customerModel =
    HalModelBuilder.halModelOf(customerDto)
        .link(customerSelfLink)
        .build();

RepresentationModel<?> orderModel =
    HalModelBuilder.halModelOf(orderDto)
        .link(orderSelfLink)
        .embed(customerModel, LinkRelation.of("customer"))
        .build();
~~~

`HalModelBuilder.link(...)` adds a link to the representation currently being built. If a link belongs to a child resource, add it when creating the child resource's builder before embedding it into the parent.

Do not add all links to the root builder and expect the serializer to sort them into child objects automatically. Each link must be added to the representation at the level where it belongs.

## 12. Ensuring HAL Serialization

`HalModelBuilder` creates a `RepresentationModel` structured for HAL, but the application still needs hypermedia serialization configuration so Spring converts the model into JSON with `_links` and `_embedded`. In Spring Boot MVC, Spring HATEOAS configuration is usually auto-configured when using the appropriate starter. For manually configured applications, enable HAL support with `@EnableHypermediaSupport` and `HypermediaType.HAL`.

The controller can return the constructed representation:

~~~java
@GetMapping("/{id}")
public RepresentationModel<?> one(@PathVariable Long id) {
    Order order = orderService.findById(id);
    return orderHalAssembler.toModel(order);
}
~~~

Clients can request HAL JSON using the header:

~~~http
Accept: application/hal+json
~~~

If the application has a custom Jackson `ObjectMapper` or message converter, verify that the HAL module remains registered. Testing the HTTP response catches cases where the Java model holds embedded data, yet the output JSON lacks the HAL structure expected by the contract.

`HalModelBuilder` is a HAL-specific API. If the application must output multiple hypermedia media types, consider separating data and link assembly logic from the HAL representation-building step so the entire application layer is not locked into one format.

## 13. Nested Embedding and Performance

Deep embedding makes responses more convenient for clients, but it also causes payload sizes to grow rapidly. If each resource embeds multiple child resources, the total number of objects can grow exponentially.

For example:

- An order embeds a customer and 10 items.
- Each item embeds a product and category.
- The product embeds an inventory summary and supplier.

A response that appears to fetch a single order can pull in dozens or hundreds of objects. This increases query time, JSON size, memory usage, and serialization cost.

Key principles:

- Limit embedding depth according to the use case.
- Embed only truly necessary fields.
- Do not embed large collections if pagination is needed.
- Use previews for related data that only needs a summary.
- Use links for independent or rarely accessed resources.
- Avoid relationship cycles, such as an order embedding a customer and the customer embedding all orders.

Nested embedding should be a curated representation, not a copy of the entire domain object graph.

## 14. Access Permissions and Sensitive Data

Every embedded resource is data published inside the parent resource's response. A user authorized to view an order does not necessarily have permission to view all customer, address, or payment information.

Before embedding a child resource, check:

- Does the caller have permission to view the child resource?
- Are there sensitive fields that must be removed from the DTO?
- Does the data belong to the caller's tenant or access scope?
- Does embedding expose relationships or information protected by a standalone endpoint?

Do not rely on hiding links to child resources to treat embedded data as safe. If information is not permitted to be viewed, do not include it in the embedded representation.

## 15. Caching and Data Consistency

A response containing nested embeds combines data from multiple resources. When a customer's name or address changes, a new order response may differ even though the order itself has not changed.

This affects caching:

- A cached order representation may contain a stale customer snapshot.
- The combined response's ETag may change when a child resource changes.
- Caching policies of the parent and child resources may differ.
- Caching one large response loses the advantage of caching each resource independently.

If child data changes frequently or requires independent caching, linking to the child resource may be more appropriate. If data needs to be synchronized as a snapshot for a screen, nested embedding can be a good choice.

## 16. Testing Nested Embeds with MockMvc

Tests should verify the `_embedded` structure at every level, relation names, and each resource's links.

~~~java
mockMvc.perform(
        get("/orders/42").accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.customer.id").value(7))
    .andExpect(jsonPath(
        "$._embedded.customer._links.self.href"
    ).exists())
    .andExpect(jsonPath(
        "$._embedded.customer._embedded.address._links.self.href"
    ).exists())
    .andExpect(jsonPath("$._embedded.items").isArray())
    .andExpect(jsonPath(
        "$._embedded.items[0]._links.self.href"
    ).exists());
~~~

Add additional tests for:

- `customer`, `address`, and `items` relations having the exact expected names.
- Empty collections still appearing as empty arrays when required by the contract.
- Previews containing only permitted public fields.
- Unauthorized child resources not appearing in the response.
- Self links at each level pointing to the right endpoints.
- Embedded counts being bounded as required.
- Responses containing no cycles or sensitive data.

Testing at the HTTP level is important because the final structure depends on the HAL serializer and relation provider, not just the Java objects created in memory.

## 17. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Confusing ordinary nested objects with embedded resources | Clients do not receive hypermedia relations | Use `_embedded` and explicit relations |
| Embedding raw DTOs and expecting child links | Child resources have no links of their own | Build a HAL representation for the child resource and then embed it |
| Adding child links to the parent builder | Links appear at the wrong level | Add links while building the child representation |
| Using inconsistent inferred relations | Clients struggle to locate embedded resources | Use `@Relation` or explicit `LinkRelation` |
| Embedding large collections | Heavy responses and difficult pagination | Link to a collection endpoint |
| Not declaring a type for empty collections | The relation may be omitted | Use the `embed(collection, type)` or relation overload |
| Embedding entire JPA entities | Exposes internal fields and pulls in unnecessary relationships | Map to DTOs first |
| Not checking permissions on child resources | Data leakage through the parent response | Apply authorization before embedding |
| Creating unbounded embedded graphs | Huge payloads or cycles | Limit depth and convert the rest into links |

## 18. Workflow for Designing Nested Embeds

When building nested embeds with Spring HATEOAS, follow this sequence:

1. Identify the root resource and the relationships clients frequently need.
2. Decide which relationships to embed and which only need links.
3. Design dedicated DTOs for each level to restrict public data.
4. Build child representations with `HalModelBuilder` and add each child resource's own links.
5. Embed child representations into the parent representation with explicit relations.
6. Use `@Relation` or `LinkRelation` to maintain stable relation names.
7. Handle empty collections with an explicit type or relation if required by the contract.
8. Limit depth, payload size, and sensitive data.
9. Test `_embedded` and `_links` structures at all levels via real HTTP responses.

Nested embedding allows a single HAL representation to describe related resources across multiple levels while preserving the relations and links of each child resource. `HalModelBuilder` supports constructing this structure by building child representations first and then embedding them into the parent representation. By choosing the right data, limiting depth, and enforcing access controls, nested embedding gives clients enough information for their use cases while preserving hypermedia navigability.
