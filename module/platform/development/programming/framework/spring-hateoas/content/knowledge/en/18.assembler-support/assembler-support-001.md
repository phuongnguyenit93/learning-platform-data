# RepresentationModelAssemblerSupport

`RepresentationModelAssemblerSupport<T, D>` is a utility base class in Spring HATEOAS for assemblers that convert a domain object into a representation model. This class implements the `RepresentationModelAssembler<T, D>` contract and provides helper methods to instantiate the model along with a `self` link based on the controller and resource identifier.

When using `RepresentationModelAssembler` directly, the application creates the model and attaches the required links itself. When extending `RepresentationModelAssemblerSupport`, the assembler declares the controller managing the resource and the target model type once; the `createModelWithId(...)` method helps create the model along with a self link. This approach is suitable when item URIs follow controller mapping conventions and you want to reduce boilerplate code in each assembler.

## Role of the assembler in Spring HATEOAS

The assembler sits between the domain model and the HTTP representation:

1. The controller or service retrieves the domain object, for example `Order`.
2. The assembler selects the data to expose and converts it into a model, for example `OrderModel`.
3. The assembler adds a `self` link and other relation links such as `orders` or `customer`.
4. The controller returns the model; Spring HATEOAS and the message converter serialize it into HAL JSON or the selected hypermedia media type.

`RepresentationModelAssemblerSupport` assists with the model creation and self-link steps. It does not replace a domain service, decide access permissions, execute business logic itself, or automatically define all action links for the resource.

## Generic type structure

The class has two type parameters:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `T` | Source object type, usually a domain entity or DTO | `Order` |
| `D` | Target representation model type, must extend `RepresentationModel` | `OrderModel` |

For example, `RepresentationModelAssemblerSupport<Order, OrderModel>` accepts an `Order` and returns an `OrderModel`. `OrderModel` typically extends `RepresentationModel<OrderModel>` so it can carry hypermedia links.

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;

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

This model exposes only the ID, status, and total amount. The domain entity may contain additional persistence relationships, internal data, or business logic; the assembler decides which fields are included in the representation.

## Declaring RepresentationModelAssemblerSupport

The assembler extends `RepresentationModelAssemblerSupport` and calls the constructor with two classes:

- The controller exposing the resource.
- The representation model type that the assembler creates.

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.server.mvc.RepresentationModelAssemblerSupport;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler
        extends RepresentationModelAssemblerSupport<Order, OrderModel> {

    public OrderModelAssembler() {
        super(OrderController.class, OrderModel.class);
    }

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = createModelWithId(order.getId(), order);

        model.add(linkTo(methodOn(OrderController.class).all())
            .withRel("orders"));

        return model;
    }

    @Override
    protected OrderModel instantiateModel(Order order) {
        return new OrderModel(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );
    }
}
```

`createModelWithId(order.getId(), order)` creates an `OrderModel` using `instantiateModel(...)` and adds a `self` link based on the controller and ID. Then the assembler adds the `orders` link pointing to the collection. `instantiateModel(...)` is overridden to create the model using a parameterized constructor; this approach does not depend on the model having a no-arg constructor.

In the example, `Order`, `OrderController`, and the getters are application components. `OrderController` needs a corresponding item mapping, typically `GET /orders/{id}`, and a collection mapping `GET /orders`. `methodOn(...)` creates a mock invocation for Spring HATEOAS to read the mapping; it does not execute the controller method.

## How does createModelWithId() work?

`createModelWithId(...)` is the key utility method of the support class. From a usage perspective, it performs two tasks:

1. Creates an instance of the target model type via `instantiateModel(entity)`.
2. Adds a `self` link to the item resource based on the controller declared in the constructor and the ID passed in.

There are two commonly used forms:

```java
OrderModel model = createModelWithId(order.getId(), order);
```

Use this form when the item route only needs the resource ID.

```java
OrderModel model = createModelWithId(order.getId(), order, customerId);
```

The overload with additional parameters is for controller mappings that require extra path variables, such as routes under `/customers/{customerId}/orders/{id}`. The extra values must match the controller mapping variables and the order that the Spring HATEOAS version's API uses to expand the URI. Verify the generated `href` in tests when a route has multiple variables.

This method only creates the self link according to the controller and ID convention. It does not automatically add a collection link, a `customer` link, a `cancel` link, or business affordances. Those links must be added explicitly by the assembler.

## Role of instantiateModel()

`instantiateModel(T entity)` is the extension point for creating the target model. The default mechanism instantiates the model type using its default constructor; when the model only has a parameterized constructor or needs custom field mapping rules, override this method.

For example:

```java
@Override
protected OrderModel instantiateModel(Order order) {
    return new OrderModel(
        order.getId(),
        order.getStatus().name(),
        order.getTotal()
    );
}
```

Separating `instantiateModel` from `toModel` keeps the two responsibilities clear:

- `instantiateModel` creates the representation model from the source data.
- `toModel` decides how to complete the representation, including the self link and additional relation links.

Do not place database queries or mutate business state inside `instantiateModel`. The assembler should focus on data mapping and hypermedia construction.

## Integrating the assembler into a controller

The controller injects the assembler and returns the created model:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.UUID;
import java.util.List;
import java.util.stream.Collectors;

import org.springframework.hateoas.CollectionModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository repository;
    private final OrderModelAssembler assembler;

    OrderController(OrderRepository repository, OrderModelAssembler assembler) {
        this.repository = repository;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    OrderModel one(@PathVariable UUID id) {
        Order order = repository.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));
        return assembler.toModel(order);
    }

    @GetMapping
    CollectionModel<OrderModel> all() {
        List<OrderModel> models = repository.findAll().stream()
            .map(assembler::toModel)
            .collect(Collectors.toList());

        return CollectionModel.of(models,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
```

The controller snippet illustrates item and collection endpoints. `OrderRepository` and `OrderNotFoundException` belong to the application. The example uses `Collectors.toList()` for compatibility with Java versions prior to `Stream.toList()`.

Each element in the collection is mapped through the same assembler, so it has its own self link. The collection has its own `self` link. If the endpoint needs pagination, `PagedResourcesAssembler` can be used to create a `PagedModel` and page links; `RepresentationModelAssemblerSupport` can still be used to map each element.

## Controller mapping and nested paths

The `RepresentationModelAssemblerSupport` constructor takes the controller class because the support class needs to know which controller exposes the item resource. The controller mapping must be consistent with how `createModelWithId` builds the self URI.

Example of a nested route:

```java
@RestController
@RequestMapping("/customers/{customerId}/orders")
class CustomerOrderController {

    @GetMapping("/{id}")
    OrderModel one(@PathVariable UUID customerId, @PathVariable UUID id) {
        // Query the order belonging to the right customer.
        return orderService.findModel(customerId, id);
    }
}
```

The assembler can pass additional path variable values to `createModelWithId`:

```java
@Override
public OrderModel toModel(Order order) {
    OrderModel model = createModelWithId(
        order.getId(), order, order.getCustomerId());
    return model;
}
```

In this example, `customerId` is an additional path variable of the parent route. Verify the mapping and resulting URI in integration tests, especially when the controller has multiple path variables, a base path, or an API version. If the URI structure is too specialized or does not fit the support class's conventions, you can use `RepresentationModelAssembler` directly with `WebMvcLinkBuilder` for explicit link control.

## Comparison with using RepresentationModelAssembler directly

Both approaches create representation models, but they offer different levels of support:

| Criterion | `RepresentationModelAssembler` | `RepresentationModelAssemblerSupport` |
| --- | --- | --- |
| Usage | Implement the interface | Extend the base class |
| Model instantiation | Written manually in `toModel` | Can override `instantiateModel` |
| Self link creation | Add link manually | Assisted by `createModelWithId` |
| Controller dependency | Not required | Declare controller in constructor |
| Level of control | Explicit, flexible | Convenient via controller/item ID convention |
| Best suited for | Special URIs, multiple link strategies, custom representation logic | Clear controller mapping and ID-based item URI |

Choose the support class when the controller and ID convention is sufficient to generate the self link consistently. Choose the interface directly when you want full control over model instantiation, URIs, relations, or when links cannot be derived from a simple controller mapping.

`RepresentationModelAssemblerSupport` resides in the `org.springframework.hateoas.server.mvc` package and is designed around the link-building mechanism for Spring MVC. For WebFlux controllers, implement `RepresentationModelAssembler` directly and use `WebFluxLinkBuilder`, because the reactive builder returns `Mono<Link>` and needs to be composed in a Reactor pipeline. Do not introduce the support class's `WebMvcLinkBuilder` into a WebFlux controller just to reuse the same assembler type.

## Testing RepresentationModelAssemblerSupport

Both the created model and the HTTP response after serialization should be tested. A unit test can verify the data and self link:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.hateoas.IanaLinkRelations;

Order order = new Order(orderId, OrderStatus.PENDING, total);

OrderModel model = assembler.toModel(order);

assertThat(model.getId()).isEqualTo(orderId);
assertThat(model.getStatus()).isEqualTo("PENDING");
assertThat(model.getLink(IanaLinkRelations.SELF)).isPresent();
assertThat(model.getLink("orders")).isPresent();
```

For an integration test using MockMvc and HAL JSON:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists());
```

Tests should confirm that the self link ends at the right item route and ID; the collection link points to the right collection; the exposed data does not contain internal fields; and any additional path variables are expanded accurately. If the application runs behind a reverse proxy or has a context path, check the public base URI in the deployment configuration.

## Common pitfalls

- **Declaring the wrong controller class:** the self link is generated using a controller that does not manage the resource.
- **Model cannot be instantiated:** the model type requires a parameterized constructor, but `instantiateModel` is not overridden appropriately.
- **Forgetting to call `createModelWithId`:** the assembler instantiates the model manually without the expected self link.
- **Assuming a collection link is added automatically:** `createModelWithId` assists with the self link; other relations must be added separately.
- **Missing additional path variables:** a nested route needs `customerId`, but only the item ID is passed.
- **Putting business logic into the assembler:** the assembler queries or mutates data instead of only mapping the representation.
- **Duplicate links:** the assembler manually adds the self link again after `createModelWithId` has already added it.
- **Using the support class for overly specialized URIs:** when URI rules do not fit the controller mapping, use the assembler directly with an explicit builder.

`RepresentationModelAssemblerSupport` is a convenient choice when each domain type has a clearly exposed controller and the item URI can be derived from the ID and mapping. Combining `createModelWithId`, overriding `instantiateModel` when needed, adding the remaining relations, and testing HAL responses enables assemblers to produce consistent representations without repeating self-link construction logic everywhere.
