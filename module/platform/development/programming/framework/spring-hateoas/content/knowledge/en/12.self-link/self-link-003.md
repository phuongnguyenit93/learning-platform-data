# Item Self Links in Spring HATEOAS

When an API returns a collection, each item typically represents a distinct resource that can be read or operated on independently. To allow clients to go from the list to the right resource, each item should include a `self` link pointing to its own identifying URI. In Spring HATEOAS, this link is created using `Link` and the standard `self` relation, usually via `WebMvcLinkBuilder`.

An item's self link has a different meaning from the collection's self link. The collection-level link points to the list; the item-level link points to a specific resource. When both levels are published properly, clients can browse the collection, pick an item, and continue following the URI provided by the server without assembling paths from identifiers manually.

## 1. What is an item self link?

A self link is a link with the `self` relation pointing to the resource currently being represented. For an order with ID `42`, the self link might be `/orders/42`. For a customer with ID `7`, the self link might be `/customers/7`.

Example representation of an order:

```json
{
  "id": "42",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
```

Clients read the `self` relation to obtain the URI of the item itself. They can use this URI to fetch the latest representation, share the resource, or follow other links published by that resource.

A self link is neither a copy of the data nor an internal database identifier. It is the URI published by the API for clients to access the resource. The URI may contain a path, query, or host depending on API design; what matters is that it accurately identifies the resource.

## 2. Distinguishing a collection self link from an item self link

A collection response can have a self link at the top level and a self link inside each element. The two links have different scopes:

| Location | Example URI | Meaning |
| --- | --- | --- |
| Collection `self` | `/orders` | Points to the list of orders. |
| First item `self` | `/orders/42` | Points to the order with ID `42`. |
| Second item `self` | `/orders/43` | Points to the order with ID `43`. |

HAL can represent the collection as follows:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "/orders/42"
          }
        }
      },
      {
        "id": "43",
        "status": "SHIPPED",
        "_links": {
          "self": {
            "href": "/orders/43"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders"
    }
  }
}
```

In this example, the outer `_links.self` points to the collection, while `_embedded.orders[n]._links.self` points to each individual order. Clients should never treat the collection's self link as if it were the URI of an item.

## 3. Creating a self link with Link and withSelfRel

Spring HATEOAS provides `Link` to describe a URI alongside a relation. When a URI is already known, you can create a link with `Link.of(...)` and attach the `self` relation via `withSelfRel()`:

```java
Link self = Link.of("/orders/42").withSelfRel();
```

Then add the link to the model:

```java
OrderModel model = new OrderModel(order.getId(), order.getStatus().name());
model.add(Link.of("/orders/" + order.getId()).withSelfRel());
```

This is a short illustration when the URI is already known. In a Spring MVC controller, you should build URIs from mappings rather than concatenating strings by hand. If a mapping changes, a handwritten string may no longer point to the real endpoint.

The `self` relation is a standard relation. You can use `IanaLinkRelations.SELF` when querying or checking the relation to avoid repeating string literals:

```java
boolean hasSelf = model.hasLink(IanaLinkRelations.SELF);
```

## 4. Creating a self link from a controller mapping

`WebMvcLinkBuilder` helps construct URIs based on Spring MVC mappings. The two most commonly used methods are `linkTo(...)` and `methodOn(...)`.

Example controller with an endpoint to read a single order:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        // Load order and build representation.
    }
}
```

Create the self link for the order with ID `id`:

```java
Link self = linkTo(methodOn(OrderController.class).one(id))
        .withSelfRel();
```

`methodOn` creates a reference so Spring HATEOAS can inspect the mapping and parameters. It does not invoke the controller method to execute queries or business logic. `linkTo` uses the mapping metadata to generate the corresponding URI.

When the class mapping is `@RequestMapping("/orders")` and the method mapping is `@GetMapping("/{id}")`, the generated link points to the item's detail path. If the path changes later, the link-building code automatically reflects the updated mapping as long as the referenced method is updated accordingly.

## 5. Using RepresentationModelAssembler to add a self link to each item

In real-world APIs, collections are commonly built from a list of domain objects. `RepresentationModelAssembler<T, D>` converts each object into a representation model. When building an item in `toModel`, add that item's own self link.

Example public DTO:

```java
public record OrderView(UUID id, String status, BigDecimal total) {}
```

Assembler converting `Order` into `EntityModel<OrderView>`:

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
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
        );
    }
}
```

Each time the assembler processes an `Order`, it builds an `EntityModel` containing the DTO and a self link with the corresponding identifier. As a result, when the assembler converts multiple items into a collection model, every item already carries its own URI.

The controller can return the collection as follows:

```java
@GetMapping
CollectionModel<EntityModel<OrderView>> all() {
    CollectionModel<EntityModel<OrderView>> model =
            orderAssembler.toCollectionModel(orderService.findAll());

    model.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    return model;
}
```

The assembler creates the self link for each item; the controller adds the self link for the collection. These are two separate responsibilities. The `Order`, `OrderService`, `OrderView`, and controller types in this example are illustrative application components.

## 6. When to use EntityModel vs. extending RepresentationModel?

There are two common ways to model an item with a self link:

**Wrapping a DTO with `EntityModel<T>`.** This fits when you already have a DTO and only need to attach links:

```java
EntityModel<OrderView> model = EntityModel.of(
        view,
        linkTo(methodOn(OrderController.class).one(view.id())).withSelfRel()
);
```

**Creating a custom class extending `RepresentationModel<T>`.** This fits when the representation has a custom structure or you need to reuse a specialized model type:

```java
public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;

    public OrderModel(UUID id, String status) {
        this.id = id;
        this.status = status;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
```

The assembler creates the model and then adds the self link:

```java
OrderModel model = new OrderModel(id, order.getStatus().name());
model.add(linkTo(methodOn(OrderController.class).one(id)).withSelfRel());
return model;
```

Both approaches allow an item to carry links. Choose the model type based on representation structure and reusability; there is no need to create a dedicated class if `EntityModel` with a DTO already satisfies the contract.

## 7. Self link in HAL

When a controller returns an `EntityModel` or a class extending `RepresentationModel` and the application configures Spring HATEOAS with HAL, links are serialized under `_links`.

Example of a single item:

```json
{
  "id": "42",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
```

For a collection, items are placed under `_embedded` keyed by the collection relation. The relation name can be customized with `@Relation` or a relation provider configuration. The JSON example uses `orders` to illustrate the collection name; check your application's actual configuration.

A HAL client should look up `_links.self.href` on the item it cares about. The client should not derive the URI from the `id` field, because the server may change routing or URI formatting without changing the business identifier.

## 8. Should a self link point to a GET endpoint?

Normally, a resource's self link points to the URI the client uses to retrieve a representation of that resource itself. In HTTP APIs, a `GET` endpoint is the standard way to read a resource. Thus, if an item has the self link `/orders/42`, clients generally expect they can send `GET /orders/42` to fetch the order's representation.

A self link does not have to describe every operation available on the item. Business operations such as cancel, approve, or pay are typically advertised via separate relations, such as `cancel`, `approve`, and `pay`. This helps clients distinguish the resource-identifying URI from URIs or affordances meant for an action.

If an item in a collection is only a summary that cannot be accessed independently or has no dedicated URI, do not fabricate a fake self link. You can return summary data as an embedded representation and publish a self link only when the resource genuinely has a clear navigable endpoint or identifier.

## 9. Self links and URI evolution

Self links free clients from assembling URIs out of IDs and path structures. The server can change a mapping from `/orders/{id}` to another path, and clients can still obtain the new URI from the `self` relation in the representation.

To gain this benefit:

- Always build self links from mappings or a shared link-building mechanism.
- Use a consistent `self` relation for the URI of the resource itself.
- Avoid requiring clients to append an ID to a hardcoded path.
- Test self links after mappings or context paths change.
- Test that clients read `href` from the representation and call the received URI.

HATEOAS will not keep a client compatible automatically if the client ignores links and keeps calling hardcoded URLs. Changing URIs also does not eliminate the need to manage other contract changes such as relations, media types, or data structure.

## 10. Self links, proxies, and public URIs

In deployments with a reverse proxy, ingress, or load balancer, the application may receive requests on an internal host or port while clients connect through a public host. If forwarded headers are misconfigured, generated self links may expose internal hostnames or the wrong scheme.

Verify URIs in an environment close to production and configure Spring to process forwarded headers from trusted proxies. Do not trust forwarded headers from uncontrolled sources, as they could cause the application to generate links pointing to spoofed hosts.

A self link is also not a security mechanism. Seeing a URI does not mean a client is authorized to access it. The target endpoint must still perform authentication, authorization, and resource-level permission checks when requests arrive.

## 11. Testing item self links

Tests should cover two levels: the in-memory assembler/model and the serialized HTTP response.

### Testing the assembler

```java
@Test
void createsSelfLinkForEachOrder() {
    Order order = anOrderWithId(orderId);

    EntityModel<OrderView> model = orderAssembler.toModel(order);

    assertThat(model.hasLink("self")).isTrue();
    assertThat(model.getRequiredLink("self").getHref())
            .endsWith("/orders/" + orderId);
}
```

`anOrderWithId` represents a project fixture or factory helper. If the assembler uses `WebMvcLinkBuilder`, pure unit tests may need a request context to construct URIs; you can assert the relation in unit tests and verify the exact `href` in web tests.

### Testing the collection response with MockMvc

```java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href")
            .value(endsWith("/orders/" + orderId)));
```

The first assertion checks the collection's self link; the second checks the first item's self link. `orders` must match the collection relation configured in your application.

A solid test suite should verify:

- Each item has a self link pointing to its own ID.
- Two different items do not accidentally receive the same `href`.
- Items can be fetched via their self link URIs per the API contract.
- The collection's self link points to the list, not to an individual item.
- The response has the right media type and HAL structure.
- Clients can read the `self` relation and navigate via `href` without building URIs themselves.

Avoid comparing entire JSON payloads as strings or depending on link ordering. Assert the relations, `href` values, and fields that clients are permitted to rely on.

## 12. Common mistakes

**Adding a self link only to the collection.** Clients know the list URI but have no dedicated URI for individual items. Add a self link whenever an item is an independently accessible resource.

**Using the collection URI as the self link for every item.** Each item must point to its own URI, typically containing its own identifier.

**Assembling URIs manually from IDs.** This couples clients or assemblers to path structures. Use `linkTo(methodOn(...))` so links follow controller mappings.

**Using a self link as an action link.** A self link identifies the resource. Business actions should be published with dedicated relations and their corresponding operation contracts.

**Creating self links for items without independent URIs.** A summary row is not necessarily an independently accessible resource. Only publish a self link when the target URI is meaningful and functional.

**Not testing URIs generated behind a proxy.** Links may point to an internal host or use the wrong scheme. Test forwarded-header configuration in a realistic deployment environment.

**Assuming a self link grants access.** Endpoints must still enforce authentication and authorization independently of whether a link appears in a response.

## 13. Hands-on exercise and completion criteria

Implement the `GET /orders` endpoint with a self link for each item:

1. Create `OrderView` to expose the fields required by clients.
2. Implement `OrderModelAssembler` returning `EntityModel<OrderView>`.
3. Inside `toModel`, build the self link from `OrderController.one(id)` using `linkTo(methodOn(...)).withSelfRel()`.
4. Use `toCollectionModel` to convert the list of orders into a collection.
5. Add a collection-level self link and distinguish it from the self links on individual items.
6. Request HAL JSON and verify `_embedded` contains the correct self link for each order.
7. Use the `href` from a self link to call an item's detail endpoint.
8. Change the detail endpoint mapping and confirm the self link updates to the new mapping.
9. Verify that the endpoint still enforces authentication and authorization when clients call the self URI.

You have mastered item self links when you can build URIs from controller mappings, attach the `self` relation to each representation, distinguish item links from collection links, verify HAL responses, and let clients navigate via `href`. This forms the foundation for Spring HATEOAS collections to guide clients to individual resources clearly and reliably.
