# What Is an Embedded Resource?

An **embedded resource** is a representation of a related resource embedded directly inside the response of the current resource. Instead of only providing a URI for the client to send a separate request, the server includes the representation data of the related resource in the response, often accompanied by the embedded resource's own links.

In HAL JSON, embedded resources are placed inside the **_embedded** property and grouped by link relation. For example, an order collection response can embed order representations under the **orders** relation. Each order can still carry its own self link in **_links**.

Spring HATEOAS uses models such as **CollectionModel**, **EntityModel**, and **RepresentationModel** to build hypermedia responses. When serialized as HAL, a collection model is represented using an embedded resources structure; relations help clients identify the type of embedded resource.

In the SPRING_HATEOAS module, embedded resources are a way to organize representations so clients can discover related data through hypermedia. This lesson explains the concept of embedded resources, HAL's _embedded structure, the difference between embedding and linking, how Spring HATEOAS builds collection representations, how relation naming works, and the trade-offs of embedding data.

After this lesson, you will be able to:

- Explain embedded resources and their role in hypermedia.
- Distinguish embedded resources from links and ordinary nested objects.
- Read the _embedded and _links structures in HAL JSON.
- Use CollectionModel and item models to create embedded resources.
- Customize relation names with @Relation and understand the role of LinkRelationProvider.
- Decide when to embed data and when to provide only links.
- Test the relations, content, and links of embedded resources.

## What Problem Do Embedded Resources Solve?

Suppose an API returns a list of orders. If the response only contains IDs or links to each order, the client needs to send additional requests to fetch the details of each item. With a page containing many items, the number of network calls can increase significantly.

Link-only response:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders"
    },
    "orders": [
      { "href": "/orders/42" },
      { "href": "/orders/43" }
    ]
  }
}
~~~

The client must call each URI if it needs the content of each order. With embedded resources, the server can return the item content directly inside the collection response:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "description": "Mechanical keyboard",
        "status": "PAID",
        "_links": {
          "self": { "href": "/orders/42" }
        }
      },
      {
        "id": 43,
        "description": "Wireless mouse",
        "status": "PENDING_PAYMENT",
        "_links": {
          "self": { "href": "/orders/43" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/orders" }
  }
}
~~~

The client can read the required data directly from the response while still having a self link to access each item individually when needed. This approach reduces sequential requests and produces a rich collection representation.

## Embedded Resources as a Hypermedia Concept

An embedded resource is a resource representation placed inside another representation. It has semantic identity through a relation and can have its own links. It does not necessarily correspond to an object stored nested inside the same database record.

For example, an order may reference a customer. The API can return the order along with an embedded customer representation. The customer remains an independent resource that may have its own URI and lifecycle; embedding is simply how the current response provides an additional representation of the customer.

### Embedded Resources Differ from Ordinary Nested Objects

JSON can contain nested objects without using hypermedia:

~~~json
{
  "id": 42,
  "shippingAddress": {
    "city": "Ho Chi Minh City",
    "postalCode": "700000"
  }
}
~~~

In this example, shippingAddress may simply be a value object belonging to the order. It does not necessarily represent a resource with an independent URI or a link relation.

An embedded resource in HAL has explicit resource semantics and is placed under _embedded:

~~~json
{
  "id": 42,
  "_embedded": {
    "customer": {
      "id": 7,
      "name": "An Nguyen",
      "_links": {
        "self": { "href": "/customers/7" }
      }
    }
  },
  "_links": {
    "self": { "href": "/orders/42" }
  }
}
~~~

Here, customer is a related embedded resource with the customer relation and its own self link. The embedded data can be loaded independently via its own URI.

### Embedded Resources Are Not JPA @Embedded

Do not confuse hypermedia embedded resources with JPA's @Embedded annotation:

| Concept | Layer | Meaning |
| --- | --- | --- |
| Embedded resource | HTTP representation / hypermedia | Embeds a related resource's representation inside a response |
| JPA @Embedded | Persistence | Maps an embeddable value object onto an entity |
| JSON nested object | Data structure | An object inside another object; has no hypermedia semantics by itself |

An embedded resource in HAL can be fetched from another table, another service, or an aggregated projection. Conversely, a JPA embeddable value object may simply be serialized as an ordinary JSON property.

## _embedded and _links in HAL JSON

HAL JSON uses two key properties:

- **_links** contains links to other resources or navigation targets.
- **_embedded** contains resource representations embedded in the current response.

These two sections complement each other. _embedded carries content; _links provides navigation capabilities. An embedded resource can also contain its own _links.

Example:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PAID",
        "_links": {
          "self": { "href": "/orders/42" },
          "customer": { "href": "/customers/7" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/orders" },
    "profile": { "href": "/profiles/order-list" }
  }
}
~~~

In this response:

- _embedded.orders identifies the order resources embedded in the collection.
- _links.self at the outer level points to the order collection.
- _links.self inside the item points to that specific order.
- _links.customer inside the item provides a path to the related customer.

The orders relation is the relationship name of the embedded resource, not a URI. Each item's URI is found in the self link inside the embedded representation.

### Relations in _embedded

Each embedded resource or group of embedded resources is placed under a relation. Relations help clients identify what type of resource the key represents.

Examples:

| Relation | Embedded Content | Meaning |
| --- | --- | --- |
| orders | List of orders | The orders in the collection |
| customer | A customer | The customer related to the current resource |
| items | List of line items | The line items belonging to the order |
| reviews | List of reviews | The reviews for the product |

Relation names should have clear semantics, be consistent, and remain stable. Clients should select content by relation rather than relying on JSON property order.

## Embedded Resources in Spring HATEOAS

Spring HATEOAS uses models to represent resources and collections:

| Type | Role |
| --- | --- |
| RepresentationModel<T> | Custom model that can carry links |
| EntityModel<T> | Wraps a content object along with links |
| CollectionModel<T> | Wraps a collection of elements along with collection-level links |
| PagedModel<T> | Represents a page of results, including content, metadata, and links |

When returning a CollectionModel in HAL, the elements of the collection are serialized as embedded resources under _embedded. The type of each element determines what is embedded:

- CollectionModel<OrderResponse> embeds order DTOs. A DTO does not automatically have its own links if it is not a representation model.
- CollectionModel<EntityModel<OrderResponse>> embeds each EntityModel, allowing each item to have its own links.
- CollectionModel<OrderModel> embeds custom models extending RepresentationModel, where each item can contain data and links.

If clients need to access individual items independently, you should provide a self link for each embedded resource.

## Creating Embedded Resources with CollectionModel

Suppose the API has a domain object Order and a public DTO OrderResponse:

~~~java
public record OrderResponse(
    Long id,
    String description,
    String status
) {}
~~~

The assembler converts each order into an EntityModel:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        OrderResponse content = new OrderResponse(
            order.id(), order.description(), order.status());

        return EntityModel.of(content,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel());
    }
}
~~~

The controller creates the collection:

~~~java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderResponse>> all() {
        List<EntityModel<OrderResponse>> items = orderService.findAll().stream()
            .map(assembler::toModel)
            .toList();

        return CollectionModel.of(items,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
~~~

The example assumes OrderService.findAll() returns List<Order>, Order has accessors id(), description(), and status(), and OrderController.one(id) is the detail endpoint.

CollectionModel contains EntityModels. When serialized as HAL, each EntityModel is embedded under the collection's relation and carries its own self link. CollectionModel has a self link at the outer level.

The HAL response may look like:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "description": "Mechanical keyboard",
        "status": "PAID",
        "_links": {
          "self": { "href": "https://api.example.com/orders/42" }
        }
      },
      {
        "id": 43,
        "description": "Wireless mouse",
        "status": "PENDING_PAYMENT",
        "_links": {
          "self": { "href": "https://api.example.com/orders/43" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "https://api.example.com/orders" }
  }
}
~~~

The relation name orders depends on the relation provider and the embedded representation type. You can customize this name to keep the public contract stable.

## Customizing Embedded Relation Names with @Relation

Spring HATEOAS uses LinkRelationProvider to determine relations for representation models and collections. The default provider may infer the relation name from the model type. When an API requires a stable name per contract, you can use the @Relation annotation on a custom model class.

Order model example:

~~~java
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(value = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {

    private final Long id;
    private final String description;
    private final String status;

    public OrderModel(Long id, String description, String status) {
        this.id = id;
        this.description = description;
        this.status = status;
    }

    public Long getId() {
        return id;
    }

    public String getDescription() {
        return description;
    }

    public String getStatus() {
        return status;
    }
}
~~~

The two annotation attributes mean:

- value specifies the relation used for a single item representation.
- collectionRelation specifies the relation used when a collection of items is embedded.

With this configuration, a collection of OrderModel can be represented under the orders relation. Explicitly declaring relation names avoids letting Java class names or pluralization rules become an unintended part of the API contract.

The assembler can return OrderModel directly:

~~~java
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(
            order.id(), order.description(), order.status());

        model.add(linkTo(methodOn(OrderController.class)
            .one(order.id())).withSelfRel());

        return model;
    }
}
~~~

The controller can return:

~~~java
@GetMapping
CollectionModel<OrderModel> all() {
    return assembler.toCollectionModel(orderService.findAll())
        .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
}
~~~

RepresentationModelAssembler provides toCollectionModel to convert each entity into a model and wrap them in a CollectionModel. The collection relation is used when the HAL serializer places the models in _embedded.

### Empty Collections and Fallback Type

When a collection has no elements, the serializer cannot rely on an actual item to infer the relation of the embedded type. If the relation name must remain consistent between non-empty and empty responses, provide a fallback type:

~~~java
CollectionModel<OrderModel> empty = CollectionModel.<OrderModel>empty()
    .withFallbackType(OrderModel.class)
    .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
~~~

The fallback type tells the serializer the expected representation type even when the collection is empty. Test empty responses on the Spring HATEOAS version your application uses to ensure the relation in _embedded or collection structure is generated according to the contract.

## Embedded Resources vs. Links: Which Should You Choose?

Embedding and linking serve two different needs:

- **Embed:** the client needs the related resource's data immediately in the current response.
- **Link:** the client needs to know where the related resource is and can load it when needed.

| Criterion | Embedded resource | Link |
| --- | --- | --- |
| Response content | Contains the related resource's representation | Contains the target URI |
| Client requests | Can reduce follow-up requests | Client may need separate requests |
| Payload size | Usually larger | Usually smaller |
| Independence | Parent response contains a snapshot at creation time | Resource is loaded independently |
| Data freshness | May be stale when the related resource changes | New request fetches the latest representation |
| Suitable when | Related data is small and frequently read together | Data is large, independent, or rarely needed |

You do not need to embed every related resource. A large response can increase transfer time, memory usage, and serialization cost. If the client only needs a small subset of information, you can embed a compact projection; if full data is needed, expose a link for the client to fetch when required.

### Example Combining Embed and Link

An order collection can embed summary fields of each order while still exposing links to details:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PAID",
        "_links": {
          "self": { "href": "/orders/42" },
          "invoice": { "href": "/orders/42/invoice" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "/orders" }
  }
}
~~~

The client can use status immediately without reloading the item. When it needs the invoice, the client follows the invoice relation. When it needs a more detailed representation, the client follows self.

## Benefits and Costs of Embedded Resources

### Benefits

- Reduces the number of requests when clients frequently need related data at the same time.
- Reduces latency caused by multiple sequential requests.
- Provides a context-rich representation in a single response.
- Allows clients to render lists or overview screens faster.
- Preserves navigability if each embedded resource has its own links.

### Costs and Risks

- Larger payloads, increasing bandwidth and serialization/deserialization overhead.
- Can cause N+1 queries if the server loads each related resource individually.
- Embedded data can become stale compared to the standalone resource.
- The parent response becomes more tightly coupled to the structure of child resources.
- Circular relationships can produce recursive or overly deep responses.
- Sensitive data can be exposed if authorization is not enforced at the embedded resource level.

Embedding reduces client requests, but it does not automatically make server queries efficient. Use appropriate projections, batch queries, fetch strategies, or caching to avoid N+1 problems.

## Designing Embedded Resources Responsibly

### Embed Only What Clients Actually Need

Before embedding, identify the screen or client flow being served. If a collection only needs the ID, status, and creation date, do not embed the entire customer profile, address, and transaction history.

DTOs or projections help control which fields are exposed:

~~~java
import java.time.Instant;

public record OrderSummary(
    Long id,
    String status,
    Instant createdAt
) {}
~~~

OrderSummary can be used as the content of the item representation. When clients need details, provide a self link to the item endpoint.

### Avoid Unbounded Embedded Collections

Do not embed an entire transaction history or thousands of elements in a single response. Use CollectionModel or PagedModel for pagination, or embed only a bounded subset along with a link to the full collection.

### Avoid Resource Cycles

Suppose Order embeds Customer, while Customer embeds all Orders. If both directions expand fully, the response could loop infinitely or grow very large.

Define the embedding depth:

~~~text
Order
  └── customer (embedded summary)
        └── self link

Customer
  └── orders (link to collection)
~~~

One direction can embed a summary representation; the reverse direction only provides a link. This keeps responses predictable and prevents resource graph cycles.

### Respect Access Permissions

The fact that a user can read a parent resource does not mean they are allowed to read all data of child resources. Before embedding:

- Check access permissions for the related resource.
- Include only fields that the current user is permitted to view.
- Do not embed tokens, credentials, or internal data.
- Consider tenant boundaries and ownership rules.
- Do not rely on hiding links or omitting embeds as a substitute for endpoint-level authorization checks.

The server must apply the same security policy to standalone requests and to data embedded inside another response.

### Consider Caching and Data Freshness

An embedded resource is part of the parent response at the time the response is generated. If a child resource changes, the embedded copy in a cached parent response may be out of date.

Determine:

- The cache duration of the parent response.
- How frequently the child data changes.
- Whether ETags or cache validators are needed to detect changes.
- When child data changes, whether the parent resource's cache needs to be refreshed or invalidated.

If child data changes frequently and high freshness is required, providing only a link may be better so the client fetches a fresh representation.

## Embedded Resources in Controllers and Assemblers

Controllers generally should not manually construct `_embedded` JSON by manipulating maps. Return Spring HATEOAS models so the serializer generates the HAL structure.

A more complete example:

~~~java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        OrderResponse content = new OrderResponse(
            order.id(), order.description(), order.status());

        return EntityModel.of(content,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel());
    }
}

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderAssembler assembler;

    OrderController(OrderService orderService, OrderAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderResponse>> all() {
        List<EntityModel<OrderResponse>> items = orderService.findAll().stream()
            .map(assembler::toModel)
            .toList();

        return CollectionModel.of(items,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> one(@PathVariable Long id) {
        Order order = orderService.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return assembler.toModel(order);
    }
}
~~~

The example assumes OrderService provides findAll() and findById(), OrderResponse is a public DTO, and the imports for Order, OrderService, HttpStatus, PathVariable, and ResponseStatusException are declared in the application. The controller returns a CollectionModel containing EntityModels; the HAL serializer generates _embedded for the collection and preserves each item's links.

## Testing Embedded Resources

Tests should verify the collection relation, the embedded item data, and each item's links. Simply checking HTTP 200 or the item count is not enough to guarantee the hypermedia contract.

Example with Spring MVC Test:

~~~java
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
class OrderEmbeddedResourcesTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void collectionEmbedsOrdersWithSelfLinks() throws Exception {
        mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._embedded.orders").isArray())
            .andExpect(jsonPath("$._embedded.orders[0].id").exists())
            .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
    }
}
~~~

The test assumes the test data contains at least one order and the collection relation is named orders. If the application uses @Relation or a custom LinkRelationProvider, the JSONPath must match the actual relation.

Additional tests should cover:

1. Collections with multiple items where each item contains only the permitted public fields.
2. Stable _embedded relations that do not accidentally depend on Java class names.
3. Each embedded resource's self link pointing to the correct item endpoint.
4. Empty collections still producing a valid response with the expected relation if required by the contract.
5. Restricted child resources not being exposed through embedded representations.
6. Embedded data not containing internal or sensitive fields.
7. Collection and payload sizes being bounded or paginated.
8. Clients still being able to follow links to load standalone resources when needed.

## Common Pitfalls

**Confusing _embedded with _links.** _embedded contains representations of related resources; _links contains URIs for navigation. Embedded resources can have their own links.

**Assuming every nested JSON object is an embedded resource.** A nested object may simply be a value object. An embedded resource in HAL is placed under _embedded and has a defined relation.

**Confusing embedded resources with JPA @Embedded.** One belongs to hypermedia responses, while the other belongs to persistence mapping.

**Embedding all related data.** Large payloads, N+1 queries, and data leaks can occur. Embed only what clients need.

**Omitting item self links.** Clients can read the item but lack a canonical URI to reload the standalone resource. Add a self link when the item has its own endpoint.

**Not stabilizing relation names.** Relation names in _embedded are part of the API contract. Use @Relation when you need control over item and collection relation names.

**Not handling empty collections.** When there are no items, the serializer may lack information to infer the relation. Consider a fallback type and test empty responses.

**Creating embed cycles.** Bidirectional relationships can make responses overly deep or bloated. Limit depth and choose one direction to use links.

**Treating embedding as authorization.** Embedded data must still obey authentication, authorization, and field-filtering rules just like standalone endpoints.

## Summary

An embedded resource is a representation of a related resource embedded within the current response. In HAL JSON, it resides under _embedded and is identified by a relation; _links provides navigation, and each embedded resource can carry its own links. Spring HATEOAS uses CollectionModel to represent collections and EntityModel or custom RepresentationModel classes so each item has both data and links.

Embed when clients frequently need related data immediately alongside the response and payload size remains reasonable. Use links when resources are independent, large, change frequently, or are accessed only on demand. Control relations with @Relation when a stable contract is needed, limit depth and size, avoid N+1 queries, protect embedded data, and test both content and links.
