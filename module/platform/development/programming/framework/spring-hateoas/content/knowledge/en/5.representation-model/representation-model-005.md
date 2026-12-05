# Generic models

Spring HATEOAS uses generic types in its representation models to preserve type safety when an application adds hypermedia links and transforms resources. A key point to understand clearly is that the generic parameter of `RepresentationModel<T>` denotes the concrete model type, whereas the generic parameter of `EntityModel<T>` denotes the wrapped content type. These two meanings are different, even though both are written with the symbol `T`.

This lesson explains the self-referential generic structure of `RepresentationModel`, how to declare custom models, how to distinguish the generics of `EntityModel`, `CollectionModel`, and `PagedModel`, and how to use generics in assemblers and utility methods. The examples use an order resource to illustrate how the compiler preserves the exact type while building representations.

## 1. Why does Spring HATEOAS use generics?

A representation typically consists of public data and links. For example, an order representation may contain the order ID, status, and total amount along with `self` and `cancel` links.

Spring HATEOAS provides multiple model classes to represent different resource shapes. These classes share a common API for adding, reading, and removing links. When adding a link to a model, an application usually wants to keep working with the exact original model type.

Consider a custom model:

~~~java
public class OrderModel {
    private UUID id;
    private String status;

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
~~~

If a model extends a base class that does not retain subtype information, fluent methods on the base class can usually return only the base type. In that case, chained calls easily lose the concrete type or require casting.

Spring HATEOAS solves this problem with self-referential generics. A model declares its own type when extending `RepresentationModel`. Consequently, link-adding methods can return the exact subclass type and the compiler checks types at compile time.

## 2. The self-referential generic structure of RepresentationModel

The general declaration of `RepresentationModel` has the form:

~~~java
public class RepresentationModel<T extends RepresentationModel<T>> {
    // Link management methods
}
~~~

The `T extends RepresentationModel<T>` part is a self-referential generic bound, often called *F-bounded polymorphism*. It requires the type argument `T` to be a `RepresentationModel` whose generic parameter is that very type itself.

For a concrete model, the declaration is typically:

~~~java
public class OrderModel extends RepresentationModel<OrderModel> {
    // Order fields and methods
}
~~~

Here:

- `OrderModel` is the concrete model type.
- `RepresentationModel<OrderModel>` is that model's base class.
- The `OrderModel` argument states that fluent operations on the base class operate on `OrderModel` itself.

You can visualize the type relationship as follows:

~~~text
OrderModel
    |
    +-- extends RepresentationModel<OrderModel>
                                  |
                                  +-- T = OrderModel
~~~

The generic parameter is not a business data type such as `OrderDto`, `Order`, or `String`. It describes the model type extending `RepresentationModel`.

### 2.1. Adding links and preserving the model type

Order model example:

~~~java
import org.springframework.hateoas.RepresentationModel;

import java.math.BigDecimal;
import java.util.UUID;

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
~~~

When adding a link, the return type remains `OrderModel`:

~~~java
OrderModel model = new OrderModel(orderId, "PROCESSING", total);

OrderModel linkedModel = model.add(selfLink);
~~~

Because `add(...)` returns the self-type parameter, the `linkedModel` variable has type `OrderModel`. No cast from `RepresentationModel` back to `OrderModel` is needed.

You can continue calling methods of the subclass after adding links:

~~~java
model.add(selfLink)
     .add(ordersLink)
     .getTotal();
~~~

This call chain illustrates the benefit of self-referential generics: link-management operations preserve the concrete model type, so methods such as `getTotal()` continue to be recognized by the compiler.

`RepresentationModel` also provides operations to read and manage links, such as `getLinks()`, `getLink(rel)`, `getRequiredLink(rel)`, `hasLink(rel)`, and `removeLinks()`. These operations work on the model's link set; they do not replace the resource's business data.

### 2.2. Declaring the wrong generic parameter

A common mistake is using the content type as the type argument for `RepresentationModel`:

~~~java
// Invalid if OrderDto does not extend RepresentationModel<OrderDto>
public class OrderModel extends RepresentationModel<OrderDto> {
}
~~~

The compiler rejects this declaration because `OrderDto` does not satisfy the `T extends RepresentationModel<T>` bound. The generic parameter must be an appropriate self-referential model type, such as `OrderModel`.

If the goal is to wrap a DTO as content, consider `EntityModel<OrderDto>`. That is the model type designed for that scenario.

## 3. Distinguishing generics across Spring HATEOAS models

Model classes may all extend `RepresentationModel`, yet each class's generic parameter has its own meaning. Always check the declaration of the class being used rather than assuming every `T` is a DTO type.

| Model type | Meaning of the generic parameter | Example |
|---|---|---|
| `RepresentationModel<T>` | Self-referential model type | `OrderModel extends RepresentationModel<OrderModel>` |
| `EntityModel<T>` | Wrapped content type | `EntityModel<OrderDto>` |
| `CollectionModel<T>` | Type of each element in the collection | `CollectionModel<EntityModel<OrderDto>>` |
| `PagedModel<T>` | Type of each element in the page | `PagedModel<EntityModel<OrderDto>>` |

This distinction matters when reading method signatures or designing return types for controllers.

### 3.1. EntityModel<T>: T is the content type

`EntityModel<T>` wraps a single content object and attaches links for a single resource. For example:

~~~java
public record OrderDto(
    UUID id,
    String status,
    BigDecimal total
) {}

OrderDto dto = new OrderDto(orderId, "PROCESSING", total);

EntityModel<OrderDto> model = EntityModel.of(dto);
model.add(selfLink);
~~~

In `EntityModel<OrderDto>`, `OrderDto` is the type of the wrapped content. `EntityModel` implements the base class's self type internally, so the application does not need to declare `EntityModel<EntityModel<OrderDto>>`.

You can retrieve the content with `getContent()`:

~~~java
OrderDto content = model.getContent();
~~~

This is an essential distinction: `RepresentationModel<T>` uses `T` to describe the subclass model type; `EntityModel<T>` uses `T` to describe the content.

### 3.2. CollectionModel<T>: T is the element type

`CollectionModel<T>` represents a collection. Each element can be a DTO or a linked model, depending on how the API wants to expose its content.

Example of a collection of wrapped order resources:

~~~java
List<EntityModel<OrderDto>> orders = List.of(
    EntityModel.of(firstOrder),
    EntityModel.of(secondOrder)
);

CollectionModel<EntityModel<OrderDto>> collection =
    CollectionModel.of(orders);

collection.add(ordersLink);
~~~

Here, the element type is `EntityModel<OrderDto>`. The collection can have collection-level links, while each individual item has its own links.

An alternative is using `CollectionModel<OrderDto>` if you want the collection to hold DTOs directly. The choice depends on the desired hypermedia structure and how the serializer renders elements. With HAL, if each element needs its own relations and links, wrapping each element in `EntityModel` usually makes the intent clearer.

### 3.3. PagedModel<T>: T is the page element type

`PagedModel<T>` extends the collection model to represent pagination metadata. The parameter `T` is still the element type, not the metadata type.

Structural example:

~~~java
List<EntityModel<OrderDto>> items = loadPageItems();

PagedModel.PageMetadata metadata =
    new PagedModel.PageMetadata(20, 0, 42, 3);

PagedModel<EntityModel<OrderDto>> page =
    PagedModel.of(items, metadata);
~~~

The example metadata describes the page size, page number, total elements, and total pages. The application still needs to build navigation links such as `next` or `prev` based on actual query results. The generic type only ensures each item in the page has a consistent type; it does not generate pagination logic or navigation links on its own.

## 4. Generics in RepresentationModelAssembler

Generics also appear in `RepresentationModelAssembler<S, D>`. This interface converts a source object into a representation model.

The two parameters mean:

- `S` is the source object type, typically an entity or domain object.
- `D` is the returned representation type, which must be a `RepresentationModel` subtype.

Example using a DTO wrapped with `EntityModel`:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderDto>> {

    @Override
    public EntityModel<OrderDto> toModel(Order order) {
        var dto = new OrderDto(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );

        return EntityModel.of(
            dto,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel()
        );
    }
}
~~~

In the declaration:

`RepresentationModelAssembler<Order, EntityModel<OrderDto>>`

- `Order` is the input accepted by the assembler.
- `EntityModel<OrderDto>` is the output type.
- `toModel(Order order)` returns the exact declared type.

When the controller invokes the assembler, the compiler knows the result type:

~~~java
@GetMapping("/{id}")
public EntityModel<OrderDto> one(@PathVariable UUID id) {
    Order order = service.findById(id);
    return assembler.toModel(order);
}
~~~

If using a custom `OrderModel`, the corresponding assembler type is:

~~~java
public class OrderAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        var model = new OrderModel(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );

        model.add(
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel()
        );

        return model;
    }
}
~~~

Choosing between `EntityModel<OrderDto>` and `OrderModel` depends on how representations are organized. `EntityModel` fits when you just need to wrap a DTO; a custom model is useful when the representation has a specialized structure, behavior, or data fields encapsulated in an explicit type.

## 5. Creating a generic model with a custom content type

In some applications, multiple resources share the same wrapper structure while differing in content type. You can create a custom generic class. In that case, the wrapper class uses one type parameter for the content and still passes the wrapper type itself as the self type to `RepresentationModel`.

~~~java
import org.springframework.hateoas.RepresentationModel;

public class ResourceModel<C>
        extends RepresentationModel<ResourceModel<C>> {

    private final C content;

    public ResourceModel(C content) {
        this.content = content;
    }

    public C getContent() {
        return content;
    }
}
~~~

You can create wrappers for multiple content types:

~~~java
ResourceModel<OrderDto> orderResource =
    new ResourceModel<>(orderDto);

ResourceModel<CustomerDto> customerResource =
    new ResourceModel<>(customerDto);
~~~

In `ResourceModel<C>`:

- `C` is the content type.
- `ResourceModel<C>` is the concrete model type.
- `RepresentationModel<ResourceModel<C>>` preserves the self type for link-management methods.

Links can be added while preserving the wrapper type:

~~~java
ResourceModel<OrderDto> linkedOrder =
    orderResource.add(orderLink);
~~~

A generic wrapper type is useful when multiple resources genuinely share the same representation structure. However, do not create a generic wrapper just to reduce class count if each resource has a different contract, relations, or display rules. Dedicated models with business names usually make the API easier to read and evolve.

## 6. Using wildcards when working with multiple model types

When a method only needs to read common information across different models, it can accept `RepresentationModel<?>`. The `?` wildcard indicates that the specific self type does not need to be known at that call site.

~~~java
import org.springframework.hateoas.RepresentationModel;

public void printLinks(RepresentationModel<?> model) {
    model.getLinks().forEach(System.out::println);
}
~~~

The method can accept `OrderModel`, `EntityModel<OrderDto>`, or another representation model. It only operates on the common API of the base class.

If a method needs to add a link and return the exact input model type, use a generic method to preserve the self type:

~~~java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.RepresentationModel;

public static <M extends RepresentationModel<M>> M addLink(
        M model, Link link) {
    return model.add(link);
}
~~~

How to call it:

~~~java
OrderModel orderModel = new OrderModel(orderId, "PROCESSING", total);

OrderModel result = addLink(orderModel, selfLink);
~~~

The type `M` is inferred from the passed argument, so the method returns the exact concrete model type. This is a more type-safe way to write helpers than accepting `RepresentationModel<?>` and casting the result.

### 6.1. Wildcards and generic invariance

Generics in Java are invariant. For example, `EntityModel<OrderDto>` is not a subtype of `EntityModel<Object>`, even though `OrderDto` is a subtype of `Object`.

Similarly, you cannot assign a `CollectionModel<EntityModel<OrderDto>>` directly to a variable of type `CollectionModel<RepresentationModel<?>>`. The two type arguments differ and generics do not automatically translate into an inheritance relationship.

If you need to accept multiple element model types, consider an appropriately bounded wildcard, for example:

~~~java
CollectionModel<? extends RepresentationModel<?>> resources;
~~~

The wildcard type indicates that the collection holds some specific type extending `RepresentationModel<?>`, without the caller needing to know that exact type. Because the exact element type is unknown, adding new elements to the collection is restricted; wildcards are generally better suited for reading or passing data rather than mutating the collection.

## 7. Generics enforce compile-time type safety, not JSON structure

Generics help the compiler check how the program uses models. They do not automatically determine field names, JSON structure, or HAL relations.

For example:

~~~java
EntityModel<OrderDto> model = EntityModel.of(orderDto);
~~~

The compiler ensures `getContent()` returns `OrderDto` in strongly typed code. During serialization, Jackson and Spring HATEOAS's hypermedia configuration inspect the content object and links to produce a response in the selected media type.

The following aspects must be designed explicitly:

- JSON field names depend on properties/getters, Jackson annotations, and serializer configuration.
- Link relations such as `self`, `orders`, or `cancel` come from the `Link` instances added to the model.
- Relation names in HAL embedded elements may need configuration via `@Relation` or a relation provider.
- The media type determines the returned hypermedia format, such as HAL JSON.

Because Java uses type erasure, generic type arguments do not exist as separate runtime type objects in every operation. Therefore, do not rely on `T` expecting the serializer to infer JSON rules automatically. Declare DTOs, getters, annotations, and media type configuration explicitly according to the API contract.

## 8. Testing generic models and representations

Generics are checked by the compiler at compile time, yet tests still need to confirm that actual responses contain the right content and links. With Spring MVC controllers, use MockMvc; with WebFlux, use WebTestClient.

Example testing a HAL response:

~~~java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

You can unit test the assembler separately to verify:

1. The source `Order` object is converted into the expected model type.
2. The DTO content retains the expected public fields.
3. The `self` link is generated for the resource.
4. Action links appear only when business conditions allow.
5. The collection assembler returns the expected element type and collection-level links.

If the model uses `EntityModel<OrderDto>`, assert that `getContent()` contains the expected DTO. If it uses `OrderModel`, check the subclass getters and inherited links. This testing verifies both the internal type structure and the JSON contract visible to clients.

## 9. Common mistakes when declaring generic models

| Mistake | Why it is wrong or problematic | How to handle |
|---|---|---|
| Using `RepresentationModel<OrderDto>` | `OrderDto` does not satisfy the self-type bound unless it extends `RepresentationModel<OrderDto>` | Use `RepresentationModel<OrderModel>` for subclasses |
| Thinking `T` in `RepresentationModel<T>` is the payload | This parameter describes the self-referential model type | Use `EntityModel<OrderDto>` when wrapping a DTO |
| Using raw types like `EntityModel` | Loses content type checking and can introduce unsafe casts | Declare `EntityModel<OrderDto>` |
| Swapping assembler generics | Reverses source type and representation type | Use `RepresentationModelAssembler<Order, EntityModel<OrderDto>>` |
| Assigning generic collections with different type arguments | Java generics are invariant | Use bounded wildcards when polymorphic reading is needed |
| Creating a generic wrapper for every resource | Can obscure business semantics and make contracts harder to understand | Only use a common wrapper when representation structures are genuinely identical |
| Expecting generics to determine HAL structure | Generics are a compile-time type check | Design DTOs, Links, relations, and media types explicitly |

## 10. Process for choosing generic types

When designing a representation with Spring HATEOAS, you can follow these steps:

1. Determine whether the response represents a single resource, a collection, or a page.
2. If you only need to wrap a DTO, choose `EntityModel<Dto>`.
3. If you need a custom representation class, create `MyModel extends RepresentationModel<MyModel>`.
4. If you need a collection, choose `CollectionModel<ElementModel>`; if pagination metadata is present, consider `PagedModel<ElementModel>`.
5. When writing an assembler, place the source type in the first generic parameter and the representation type in the second.
6. Use `RepresentationModel<?>` for general operations that only read a model; use a self-bounded generic method when you need to return the exact concrete type.
7. Verify the JSON/HAL response to ensure content and advertised relations match the contract.

Understanding generics properly leads to clearer model designs, fewer casts, and earlier compile-time detection of incompatible types. In Spring HATEOAS, the easiest rule to remember is: `RepresentationModel<T>` uses `T` for the self-referential model type; `EntityModel<T>` uses `T` for the content type; `CollectionModel<T>` and `PagedModel<T>` use `T` for the element type.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [RepresentationModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/RepresentationModel.html)
- [EntityModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/EntityModel.html)
- [CollectionModel API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html)
- [RepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
