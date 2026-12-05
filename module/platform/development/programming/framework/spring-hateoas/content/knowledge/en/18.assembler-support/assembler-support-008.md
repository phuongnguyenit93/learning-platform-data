# Customizing instantiateModel

**RepresentationModelAssemblerSupport<T, D>** is the Spring HATEOAS base class that helps implement an assembler for a resource type. It assists with creating the representation model, adding a self link based on the controller mapping, and converting a collection of entities into a collection model. By default, it instantiates the model class via reflection and requires the model to have a no-arg constructor.

When a model needs a parameterized constructor, is created by a custom factory, or requires a different instantiation strategy, you can override **instantiateModel(T entity)**. This is the extension point dedicated to the object-creation step. **createModelWithId(...)** calls this method and then attaches the self link to the model. As a result, the assembler can control how the model is instantiated while preserving automatic link generation.

In Spring HATEOAS, an assembler converts a domain object into a representation containing data and hypermedia links. This lesson focuses on the model creation lifecycle, reasons to override instantiateModel, using parameterized constructors, coordinating with createModelWithId and toModel, as well as performance, immutability, and testing considerations.

After this lesson, you can:

- Explain the role of RepresentationModelAssemblerSupport.
- Describe how instantiateModel(T entity) is invoked during representation creation.
- Understand the limitations of the default no-arg constructor instantiation mechanism.
- Override instantiateModel to use a parameterized constructor or factory.
- Preserve automatic self-link creation with createModelWithId(...).
- Distinguish the responsibilities of instantiateModel, toModel, and toCollectionModel.
- Test that the model is instantiated properly and carries the required links.

## What problem does RepresentationModelAssemblerSupport solve?

A Spring HATEOAS application often needs to convert a domain object into a representation model. That process typically involves two tasks:

1. Creating an instance of the API's model class.
2. Populating data and adding hypermedia links, especially the self link pointing to the current resource.

If every assembler writes its own self-link construction logic, the codebase easily becomes repetitive and inconsistent. RepresentationModelAssemblerSupport consolidates model instantiation and self-link generation into a single base class.

For example, the domain object Order is converted into OrderModel:

~~~java
public class OrderModel extends RepresentationModel<OrderModel> {

    private Long id;
    private String orderNumber;
    private String status;

    public OrderModel() {}

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
~~~

The assembler can extend RepresentationModelAssemblerSupport:

~~~java
import org.springframework.hateoas.server.mvc.RepresentationModelAssemblerSupport;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        extends RepresentationModelAssemblerSupport<Order, OrderModel> {

    OrderModelAssembler() {
        super(OrderController.class, OrderModel.class);
    }

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = createModelWithId(order.id(), order);
        model.setId(order.id());
        model.setOrderNumber(order.orderNumber());
        model.setStatus(order.status());
        return model;
    }
}
~~~

The base class constructor accepts:

- controllerClass: the controller used to derive the resource URI.
- resourceType: the representation model class that the assembler will instantiate.

createModelWithId(order.id(), order) creates an OrderModel and adds a self link based on OrderController's mapping. The assembler only needs to populate the remaining properties.

## What does instantiateModel do?

instantiateModel(T entity) is a protected method in RepresentationModelAssemblerSupport. It is responsible for creating an instance of type D, where D is a subtype of RepresentationModel.

Conceptual signature:

~~~java
protected D instantiateModel(T entity)
~~~

The entity parameter is the domain object being converted. By default, the method uses reflection to create an instance from the resourceType passed into the base class constructor. The default approach assumes the model class has a no-arg constructor.

In the normal flow, the assembler calls createModelWithId(...); this method creates the model via instantiateModel(entity) and then attaches the self link. You can visualize the flow as:

~~~text
toModel(entity)
    |
    v
createModelWithId(id, entity)
    |
    v
instantiateModel(entity)
    |
    v
create instance of D
    |
    v
attach self link from controller mapping + id
    |
    v
assembler populates remaining properties
    |
    v
return RepresentationModel
~~~

The key point is that instantiateModel is only responsible for object instantiation. It is not the place to query repositories, check permissions, run business logic, or manually build self links.

### Default behavior

If the model has a no-arg constructor, you may not need to override it:

~~~java
public class OrderModel extends RepresentationModel<OrderModel> {

    private Long id;
    private String status;

    public OrderModel() {
    }

    // Getters and setters
}
~~~

The base class can instantiate the object via reflection. Then the assembler populates fields inside toModel.

The advantage of the default behavior is minimal code and ease of use with JavaBean models. The drawback is that the model must satisfy the no-arg constructor requirement, and instantiation relies on reflection.

### When should you override it?

Override instantiateModel when:

- The model only provides a parameterized constructor to ensure the object is initialized in a valid state.
- The model uses final fields and has no setters.
- The model needs to be created via a dedicated factory or builder.
- You want to pre-populate certain values from the entity.
- Significant reflection overhead has been measured on a hot path and you want direct instantiation.

Do not override it just to populate fields on the model. If the model has a no-arg constructor and data can be assigned in toModel, keep the implementation simple.

## Overriding instantiateModel with a parameterized constructor

Suppose OrderModel is a representation that only has a constructor accepting required values:

~~~java
import org.springframework.hateoas.RepresentationModel;

public class OrderModel extends RepresentationModel<OrderModel> {

    private final Long id;
    private final String orderNumber;
    private String status;

    public OrderModel(Long id, String orderNumber) {
        this.id = id;
        this.orderNumber = orderNumber;
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
~~~

This model has no no-arg constructor. Therefore, instantiateModel must be overridden:

~~~java
import org.springframework.hateoas.server.mvc.RepresentationModelAssemblerSupport;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        extends RepresentationModelAssemblerSupport<Order, OrderModel> {

    OrderModelAssembler() {
        super(OrderController.class, OrderModel.class);
    }

    @Override
    protected OrderModel instantiateModel(Order order) {
        return new OrderModel(order.id(), order.orderNumber());
    }

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = createModelWithId(order.id(), order);
        model.setStatus(order.status());
        return model;
    }
}
~~~

When toModel calls createModelWithId, the base class calls instantiateModel(order). The overridden method instantiates the model with the parameterized constructor, and then the base class attaches the self link. toModel continues by setting status and returning the model.

This flow preserves both benefits:

- The model is initialized according to the invariants enforced by its constructor.
- The self link is still generated automatically from the controller mapping.

Do not manually call new OrderModel(...) inside toModel and bypass createModelWithId if you want to take advantage of the base class's automatic self-link generation.

## Distinguishing instantiateModel and createModelWithId

The two methods are related, but they have distinct responsibilities:

| Method | Responsibility | When to customize |
| --- | --- | --- |
| instantiateModel(entity) | Creates an instance of the representation model type | When a parameterized constructor, factory, or custom instantiation is needed |
| createModelWithId(id, entity) | Creates the model and adds a self link by ID | Used inside toModel to retain automatic self-link creation |
| createModelWithId(id, entity, parameters...) | Creates the model and builds a self link with extra URI parameters | When the mapping needs additional path parameters |
| toModel(entity) | Coordinates converting an entity into a complete representation | Override to populate data and add links |
| toCollectionModel(entities) | Converts an iterable of entities into a collection model | Usually uses the default; override if the collection needs custom handling |

instantiateModel does not take a separate ID because it only needs the source entity to instantiate the object. The ID is passed to createModelWithId to build the self link.

### Why shouldn't you add the self link inside instantiateModel?

instantiateModel may be called from createModelWithId, where the base class already knows the controller, resource type, and ID. Adding a self link manually inside instantiateModel risks:

- Duplicating URI construction logic already present in the base class.
- Generating wrong links when the assembler supports multiple ID forms or path parameters.
- Making consistency harder to maintain when controller mappings change.

Let instantiateModel create the object. Use createModelWithId to attach the self link. Other business links can be added in toModel.

## Using a factory to create models

You do not have to invoke a constructor directly. If a model needs to be created via a factory, the assembler can receive the factory through constructor injection and call it inside instantiateModel.

Factory example:

~~~java
@Component
class OrderModelFactory {

    OrderModel create(Order order) {
        return new OrderModel(order.id(), order.orderNumber());
    }
}
~~~

Assembler:

~~~java
@Component
class OrderModelAssembler
        extends RepresentationModelAssemblerSupport<Order, OrderModel> {

    private final OrderModelFactory modelFactory;

    OrderModelAssembler(OrderModelFactory modelFactory) {
        super(OrderController.class, OrderModel.class);
        this.modelFactory = modelFactory;
    }

    @Override
    protected OrderModel instantiateModel(Order order) {
        return modelFactory.create(order);
    }

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = createModelWithId(order.id(), order);
        model.setStatus(order.status());
        return model;
    }
}
~~~

A factory is useful when model creation involves multiple rules or needs to be reused. However, do not put repositories or business logic into a factory just to build a DTO. Data fetching and business decisions belong in services; the factory should focus on constructing the representation model.

If the factory is a Spring bean, inject it into the assembler. Do not call new to manually create Spring-managed dependencies. The model itself should generally be a data object and should not hold services or repositories.

## Combining instantiateModel in a complete assembler

The example below clearly shows the roles of the base class, the overridden method, and additional links:

~~~java
import org.springframework.hateoas.server.mvc.RepresentationModelAssemblerSupport;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        extends RepresentationModelAssemblerSupport<Order, OrderModel> {

    OrderModelAssembler() {
        super(OrderController.class, OrderModel.class);
    }

    @Override
    protected OrderModel instantiateModel(Order order) {
        return new OrderModel(order.id(), order.orderNumber());
    }

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = createModelWithId(order.id(), order);
        model.setStatus(order.status());

        model.add(linkTo(methodOn(OrderController.class).all())
            .withRel("orders"));

        if (order.isEditable()) {
            model.add(linkTo(methodOn(OrderController.class)
                .patch(order.id(), null))
                .withRel("edit"));
        }

        return model;
    }
}
~~~

In the example:

1. instantiateModel creates the model with ID and order number via the constructor.
2. createModelWithId invokes the overridden method and automatically adds the self link.
3. toModel populates the status and adds the link to the collection.
4. The edit link only appears when the domain object indicates the order is editable.

The example assumes Order has id(), orderNumber(), status(), and isEditable(), and OrderController has all() and patch(id, request) methods. The edit link only advertises interaction capability; the server must still check permissions and state when handling the request.

## Creating a collection model

RepresentationModelAssemblerSupport also supports converting a collection of entities into CollectionModel<D> via toCollectionModel(...). This method calls toModel for each entity, so the instantiation logic in instantiateModel is applied to every item.

Controller example:

~~~java
@GetMapping
CollectionModel<OrderModel> all() {
    return assembler.toCollectionModel(orderService.findAll());
}
~~~

If the service returns List<Order>, each element is converted to OrderModel via toModel. Because toModel calls createModelWithId, each item gets a self link.

If the collection needs outer-level links such as self, add them after creation:

~~~java
CollectionModel<OrderModel> collection =
    assembler.toCollectionModel(orderService.findAll())
        .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
~~~

instantiateModel only creates individual items; it does not create the collection wrapper and does not determine collection-level links.

## Performance and model design considerations

Default reflection reduces boilerplate initialization code, though it can introduce minor overhead when every entity requires creating a representation model. Overriding with a direct constructor call can avoid reflection overhead, though it should only be done when there is a clear reason or measured performance data.

Some guiding principles:

- Models should be lightweight and contain no heavy business logic.
- Do not query the database inside instantiateModel; if data is needed, load it in the service before the assembler runs.
- Do not inject services or repositories into a representation model.
- Prefer constructors that express mandatory properties, without forcing every model to be immutable if doing so adds unnecessary complexity.
- If using a factory to build models, keep the factory focused on assembling the representation.
- Do not override instantiateModel just to add links; use createModelWithId and toModel.

For large collections, instantiateModel is called many times during assembly. Avoid expensive operations here and consider pagination to limit how many models are constructed per response.

## Testing instantiateModel

Tests should verify two aspects: the model is created using the custom logic, and the self link is still attached accurately. You can unit test the assembler directly to verify data, then use MVC tests to verify serialization.

Unit test example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class OrderModelAssemblerTest {

    private final OrderModelAssembler assembler = new OrderModelAssembler();

    @Test
    void instantiateModelUsesConstructorValues() {
        Order order = new Order(42L, "ORD-0042", "DRAFT");

        OrderModel model = assembler.instantiateModel(order);

        assertThat(model.getId()).isEqualTo(42L);
        assertThat(model.getOrderNumber()).isEqualTo("ORD-0042");
    }
}
~~~

The example assumes Order has a matching constructor, the test is in the same package as the assembler to access the protected method, and OrderModelAssembler needs no additional dependencies. If the assembler takes a factory via its constructor, provide a fake factory or appropriate test configuration. This test focuses on instantiation; status is populated later in toModel.

### Testing the self link via MVC

~~~java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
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
class OrderControllerHypermediaTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void responseContainsSelfLink() throws Exception {
        mockMvc.perform(get("/orders/{id}", 42)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/orders/42")));
    }
}
~~~

The test assumes order ID 42 exists, the controller uses the /orders/{id} mapping, and it returns a HAL representation. The MVC test verifies the self link once the request context has been set up. When the application uses a context path or proxy prefix, verify URIs against the actual deployment configuration.

Cases that should be tested:

1. Models with parameterized constructors are instantiated accurately from the entity.
2. Properties populated in toModel have the expected values.
3. createModelWithId still generates the self link with the right ID.
4. Business links are added according to the appropriate state.
5. toCollectionModel applies the same instantiation rules to each element.
6. Invalid input entities are handled per the assembler contract.
7. The model does not require a no-arg constructor when instantiateModel is overridden.

## Common mistakes

**Thinking instantiateModel is where the entire entity is converted.** This method only instantiates the instance. Populate remaining data and add links in toModel.

**Forgetting to override when the model lacks a no-arg constructor.** The default mechanism uses reflection and assumes a no-arg constructor. Override instantiateModel if the model requires another constructor.

**Instantiating the model manually in toModel and skipping createModelWithId.** This prevents the automatic self link from being added. Use createModelWithId if you want to leverage the controller mapping.

**Adding the self link manually inside instantiateModel.** This mixes object instantiation with link creation. Let createModelWithId handle the self link.

**Putting queries or business logic in instantiateModel.** An assembler should not become a data access layer. Prepare data in services before conversion.

**Using complex reflection or factories without reason.** If the model has a no-arg constructor, the default is usually sufficient. Only customize when model structure or measured requirements call for it.

**Putting business dependencies inside the model.** A representation model should be serializable data, not a Spring service. Keep dependencies in the assembler or factory.

## Conclusion

instantiateModel(T entity) is an extension point of RepresentationModelAssemblerSupport used to instantiate representation models. By default, Spring HATEOAS creates objects using reflection and requires a no-arg constructor. When a model needs a parameterized constructor, a factory, or custom initialization, override this method to control object creation.

Inside toModel, call createModelWithId(id, entity) so the base class invokes instantiateModel and adds the self link according to the controller mapping. Then populate properties and business links. This separation of responsibilities keeps models easy to control, avoids duplicating URI construction logic, and lets the same instantiation rule be reused when assembling collections.

Reference: [Spring HATEOAS Reference — Representation model assembler support](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.link-relation-assembler).
