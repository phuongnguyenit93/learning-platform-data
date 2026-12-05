# Inheriting models in Spring HATEOAS

Spring HATEOAS provides `RepresentationModel` as the base class for resource representations with hypermedia links. When a representation type requires its own structure, you can create a class extending this base class, declare the attributes the API wants to expose, and add links with `Link`. That approach yields a dedicated representation that can be reused across assemblers and controllers.

This lesson focuses on how to extend `RepresentationModel`, the meaning of the generic self type, how to organize a shared base class, and how to test the model after serialization. The examples throughout use an order management API. The goal is to choose a model structure that fits the API contract while keeping the domain model and persistence data independent from the public representation.

## 1. Why extend RepresentationModel?

In Spring HATEOAS, `EntityModel<T>` can wrap a data object together with links. This is a compact option when the representation only needs to hold an existing DTO. However, some APIs need a custom-designed representation type, for instance:

- The resource consists of fields aggregated from multiple data sources.
- The representation needs to expose a stable structure that differs from a domain object's DTO.
- Multiple endpoints need to share a model type with consistent properties and link-building behavior.
- The team wants to define a base class for models sharing a resource ID, audit information, or metadata.

In those cases, a class extending `RepresentationModel` lets you declare representation attributes directly while still receiving Spring HATEOAS's link-management capabilities.

For example, an orders API can return the order ID, status, total, and `self`, `cancel` links. These fields form a dedicated `OrderModel` type:

```java
public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;
    private final BigDecimal total;

    public OrderModel(UUID id, String status, BigDecimal total) {
        this.id = id;
        this.status = status;
        this.total = total;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
```

`OrderModel` inherits link-management capabilities from `RepresentationModel` and adds order properties. Getters allow Jackson to read values for serializing the response. This is an API-facing model; it does not need to be a JPA entity and should not carry database query responsibilities.

## 2. Understanding the generic self type of RepresentationModel

The declaration `RepresentationModel<OrderModel>` may look unusual if you are new to generics. The `OrderModel` argument tells Spring HATEOAS the concrete model type extending the base class. This is a self-referential generic pattern, commonly called a *self type*.

The idea is that fluent operations on the model can return the concrete subtype. When adding a link to `OrderModel`, the result type stays bound to `OrderModel` instead of being downgraded to a generic parent type. As a result, chaining operations or building models becomes more strongly typed.

```java
OrderModel model = new OrderModel(id, "PENDING", total);

model.add(Link.of("/orders/" + id, "self"));
model.add(Link.of("/orders/" + id + "/cancel", "cancel"));
```

The generic parameter should point to the actual subtype. For another model, declare the corresponding self type:

```java
public class CustomerModel extends RepresentationModel<CustomerModel> {
    // Customer representation properties.
}
```

Do not declare all models with an arbitrary common type argument if doing so breaks the relationship between the subtype and the return type of operations. Self types help the model API preserve concrete types across inheritance.

## 3. Distinguishing extending RepresentationModel vs using EntityModel

Both approaches produce representations that can contain links, but they serve different data-organization needs.

| Criterion | `EntityModel<T>` | Class extending `RepresentationModel<T>` |
| --- | --- | --- |
| Data structure | Wraps an existing object, e.g., `OrderView`. | Declares the custom model type's properties directly. |
| Customization level | Suitable when the object structure already satisfies the contract. | Suitable when a specialized representation structure or shared base class is needed. |
| Boilerplate | Usually less code; can be created via `EntityModel.of(...)`. | Requires defining a class, constructor, and appropriate getters or accessors. |
| Reusability | Reuses the wrapped DTO. | Can be reused via inheritance and specialized model types. |
| When to choose | A DTO with links is sufficient. | The representation has a custom structure or multiple models need a common base class. |

Example using `EntityModel`:

```java
OrderView view = new OrderView(order.getId(), order.getStatus().name(), order.getTotal());
EntityModel<OrderView> model = EntityModel.of(view);
model.add(linkTo(methodOn(OrderController.class).one(order.getId())).withSelfRel());
```

Example using a subclass:

```java
OrderModel model = new OrderModel(
        order.getId(),
        order.getStatus().name(),
        order.getTotal()
);
model.add(linkTo(methodOn(OrderController.class).one(order.getId())).withSelfRel());
```

Choose the representation style based on the contract clients need to read and the level of reuse in the application. You do not need to create a separate class for every endpoint if `EntityModel` with a DTO is already clear enough. Conversely, do not force a single DTO to be shared across representations with different meanings just to reduce class count.

## 4. Organizing a shared base class

When multiple resources share attributes, you can create a base class extending `RepresentationModel`, then have concrete models extend that base class. For example, several representations might expose a resource ID:

```java
public abstract class ResourceModel<T extends ResourceModel<T>>
        extends RepresentationModel<T> {

    private final UUID id;

    protected ResourceModel(UUID id) {
        this.id = id;
    }

    public UUID getId() {
        return id;
    }
}
```

The order model extends the base class:

```java
public class OrderModel extends ResourceModel<OrderModel> {

    private final String status;
    private final BigDecimal total;

    public OrderModel(UUID id, String status, BigDecimal total) {
        super(id);
        this.status = status;
        this.total = total;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
```

Here `ResourceModel<T>` also uses a self type to preserve type relationships across inheritance. `OrderModel` passes itself as the generic parameter: `ResourceModel<OrderModel>`. Another model can use the same base class with its own type.

Only create a base class when models genuinely share meaning and behavior. If two resources merely happen to have a similarly named field with different semantics, inheritance can make the API contract harder to understand. When shared data is an independent group of properties, composition (embedding a metadata object) may be more appropriate.

Java only allows a class to directly extend one other class. If a model needs behavior from multiple groups, consider interfaces, composition, or helper components rather than trying to build a deep inheritance hierarchy. The model API should stay easy to read and reflect the representation structure clients need.

## 5. Converting domain objects to models in an assembler

Once `OrderModel` is defined, centralize the conversion in `RepresentationModelAssembler`. The assembler takes a domain object, extracts the data to expose, constructs the model, and adds the appropriate links.

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        UUID id = order.getId();
        OrderModel model = new OrderModel(
                id,
                order.getStatus().name(),
                order.getTotal()
        );

        model.add(linkTo(methodOn(OrderController.class).one(id)).withSelfRel());

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("cancel"));
        }

        return model;
    }
}
```

In the example, `Order` is the domain object and `OrderModel` is the representation. The assembler does not return the entity directly and does not let the model access repositories itself. The `canBeCancelled()` rule should be determined by the domain or service; the assembler uses that result to decide which relations to expose.

For a collection, the assembler can use the `toCollectionModel` method provided by the interface to convert multiple domain objects into a collection model. When collection-level links are needed, add them after creating the collection and test those relations independently of individual item links.

## 6. Returning the model from a controller

The controller receives the request, invokes the service, and uses the assembler to build the representation:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    OrderModel one(@PathVariable UUID id) {
        return assembler.toModel(service.getRequired(id));
    }

    @GetMapping
    CollectionModel<OrderModel> all() {
        return assembler.toCollectionModel(service.findAll());
    }

    @PostMapping("/{id}/cancel")
    ResponseEntity<Void> cancel(@PathVariable UUID id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

Spring HATEOAS can serialize `OrderModel` as a hypermedia representation when the application is configured with the corresponding media type. Clients request HAL using the `Accept: application/hal+json` header. The model's attributes are emitted alongside the links section in HAL format.

A sample response might look like:

```json
{
  "id": "42",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "cancel": {
      "href": "/orders/42/cancel"
    }
  }
}
```

This is an illustrative structure for the HAL contract; the actual response depends on relation names, serialization configuration, and the model's fields. Verify both the content type and the emitted JSON rather than only checking that the Java object was instantiated successfully.

## 7. Testing inherited models

Testing should cover two layers of responsibility: testing the assembler to verify that data and links are built properly, and HTTP testing to verify that the representation serializes according to the contract.

### Testing the assembler

An assembler test can verify that the model contains the expected data and the `self` relation:

```java
@Test
void createsOrderModelWithSelfLink() {
    Order order = anOrderWithId(UUID.fromString("00000000-0000-0000-0000-000000000042"));

    OrderModel model = assembler.toModel(order);

    assertThat(model.getId()).isEqualTo(order.getId());
    assertThat(model.getStatus()).isEqualTo(order.getStatus().name());
    assertThat(model.getLinks()).anyMatch(link -> link.getRel().value().equals("self"));
}
```

The `anOrderWithId` function represents a project fixture or factory. When testing links, you can assert both the relation and `href` to confirm the URI is generated from the right mapping. For business relations, create test data in both states that permit and prohibit the action.

### Testing the HAL response

With Spring MVC and MockMvc, test the response from the endpoint:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists());
```

If the order is in a cancellable state, assert that the `cancel` relation appears. If the order is already shipped, assert that the relation does not appear. JSON field names and UUID formatting must match the application's serializer configuration.

Also test that the cancel endpoint rejects requests when the user lacks sufficient permissions or the order has already transitioned state. The presence of a link only advertises navigation capability at the time the representation is created; the endpoint must still validate permissions and state when the actual request arrives.

## 8. Limitations and common design mistakes

**Exposing domain entities directly in the model.** This easily leaks internal fields, triggers lazy-loaded relationships, or couples the API schema to persistence storage structures. Map the required data into a dedicated representation model.

**Inheriting too deeply.** Multiple base classes with overlapping responsibilities make models hard to understand and change. Only create a parent class when properties or behaviors are genuinely shared; prefer composition for independent groups of data.

**Using the wrong self type.** If a subclass passes a generic type that does not reflect itself, inherited fluent methods may no longer preserve the concrete subtype as expected. Use `RepresentationModel<ConcreteModel>` for concrete models and check generic bounds when creating base classes.

**Confusing the model with business rules.** The model should describe public data and links. Deciding whether an order can be cancelled, approved, or paid belongs in the domain/service; the assembler simply uses the result to construct the representation.

**Building links by concatenating URI strings.** Manual URIs break easily when mappings change or the application uses a context path. In Spring MVC, prefer `WebMvcLinkBuilder` with `linkTo` and `methodOn`.

**Assuming a link's presence grants permission to act.** Links help clients discover the API. Authentication, authorization, and state validation must still take place at the endpoint for every request.

**Using inheritance in every situation.** If you only need to wrap a DTO and add a few links, `EntityModel<T>` is usually simpler. Also, Java records cannot extend `RepresentationModel` because records implicitly extend `java.lang.Record`; if you want to use a record for data, wrap the record with `EntityModel<RecordType>` or use a separate representation class.

## 9. Hands-on exercises

Complete the following exercises in a Spring Boot application with Spring HATEOAS:

1. Create `OrderModel extends RepresentationModel<OrderModel>` with `id`, `status`, `total` fields and corresponding getters.
2. Create `CustomerModel extends RepresentationModel<CustomerModel>` and add a `self` link for the customer resource.
3. Write `OrderModelAssembler` to convert `Order` into `OrderModel`, adding `self` and only adding `cancel` when the state allows.
4. Create a generic base class `ResourceModel<T>` containing the resource ID, then have `OrderModel` extend it. Verify that the return type of link-adding operations still preserves the concrete model type.
5. Return `OrderModel` from a controller and verify that the response contains the data fields along with `_links` when the client requests HAL.
6. Write tests for cancellable and non-cancellable orders; check both links and endpoint behavior.
7. Try changing the URI mapping of the detail endpoint, then verify that the `self` link is generated from the new mapping and clients relying on relations can still navigate.

When finished, you should be able to explain why `OrderModel` extends `RepresentationModel<OrderModel>`, when to choose `EntityModel<OrderView>`, and why an assembler is the right place to convert domain objects into representations.

## 10. Pre-production project checklist

- The model only exposes fields needed by clients.
- The generic self type points to the concrete model type.
- Base classes contain only genuinely shared properties or behaviors.
- Domain entities and representation models have separate responsibilities.
- Assemblers construct models and links; domain/services decide business rules.
- Link URIs are constructed from appropriate mappings.
- Relations have stable names and meanings in the API contract.
- HAL responses have the proper content type and `_links` structure.
- Tests cover data, relations, URIs, state transitions, and access control.

Extending `RepresentationModel` lets you define hypermedia representation types tailored to your application's contract. When combined with proper self types, assemblers with clear responsibilities, and both model-level and HTTP-level tests, specialized representations can evolve while keeping links and API structure consistent.
