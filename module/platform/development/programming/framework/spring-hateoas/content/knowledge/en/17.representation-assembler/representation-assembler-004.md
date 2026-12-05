# Assembler for Items

In Spring HATEOAS, an item assembler converts a business object into the representation of a single resource. The assembler is responsible for selecting the public data for clients, building hypermedia links, and deciding which action links to expose based on resource state.

`RepresentationModelAssembler<T, D>` is the common abstraction for this job. `T` is the source object type, usually a domain object; `D` is the target representation type, such as `EntityModel<ProductResponse>` or a custom class extending `RepresentationModel`. The `toModel(T)` method performs single-item conversion. The controller calls the assembler and returns the representation to Spring MVC for serialization into HAL or the configured hypermedia media type.

## What Problem Does an Item Assembler Solve?

If each controller converts domain objects, selects fields, and builds links on its own, representation logic becomes duplicated across multiple endpoints. When the API renames a field, adds a relationship, or changes the condition for an action link, the team has to edit multiple places and risks producing inconsistent responses.

An item assembler gathers decisions related to a single resource type into one component:

- Converts the domain object into a DTO or representation model.
- Creates a `self` link so clients can identify the current resource.
- Adds links to related resources such as `customer`, `category`, or `reviews`.
- Exposes action links such as `activate`, `cancel`, or `archive` when the current state and permissions allow.
- Keeps the representation consistent whether the item is returned from a detail, search, or collection endpoint.

For example, multiple endpoints may return a product. All of them should use the same rules to build `ProductResponse`, `self`, `category`, and `activate` instead of each controller assembling the response separately.

## Distinguishing Domain Objects and Representations

A domain object serves business rules and persistence. A representation serves the HTTP contract that clients see. These two structures can differ.

Domain object example:

```java
import java.math.BigDecimal;
import java.util.UUID;

public class Product {

    private UUID id;
    private String name;
    private BigDecimal price;
    private ProductStatus status;
    private UUID categoryId;
    private String internalSupplierCode;

    public UUID getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public ProductStatus getStatus() { return status; }
    public UUID getCategoryId() { return categoryId; }
    public String getInternalSupplierCode() { return internalSupplierCode; }

    public boolean canBeActivated() {
        return status == ProductStatus.DRAFT;
    }
}
```

The API might only expose the ID, name, price, and status. The internal supplier code does not need to appear in the response. Create a dedicated DTO to clearly define the public content:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record ProductResponse(
        UUID id,
        String name,
        BigDecimal price,
        String status
) {}
```

The assembler converts `Product` into `ProductResponse` and wraps it in `EntityModel<ProductResponse>`. This separation avoids accidentally exposing internal fields or coupling the response to the persistence entity structure.

## Implementing RepresentationModelAssembler

The `RepresentationModelAssembler<T, D>` interface is in the `org.springframework.hateoas.server` package. For a product, it can be implemented as follows:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class ProductModelAssembler
        implements RepresentationModelAssembler<Product, EntityModel<ProductResponse>> {

    @Override
    public EntityModel<ProductResponse> toModel(Product product) {
        UUID id = product.getId();

        ProductResponse content = new ProductResponse(
                id,
                product.getName(),
                product.getPrice(),
                product.getStatus().name()
        );

        EntityModel<ProductResponse> model = EntityModel.of(
                content,
                linkTo(methodOn(ProductController.class).one(id)).withSelfRel(),
                linkTo(methodOn(ProductController.class).all()).withRel("products")
        );

        return model;
    }
}
```

In this example:

- `Product` is the source type `T`.
- `EntityModel<ProductResponse>` is the target type `D`.
- `toModel(...)` converts one product into content and links.
- `linkTo(methodOn(...))` builds URIs from controller mappings, eliminating manual URL string concatenation with IDs.
- `withSelfRel()` attaches the standard `self` relation; `withRel("products")` attaches the relation to the collection.

`@Component` registers the assembler so controllers can receive it via constructor injection. The assembler does not query the database or execute business operations; it receives an object already retrieved by the service and defines how to represent it.

## Adding Links Based on Item State

An item can have different capabilities depending on its state. For instance, a product in `DRAFT` status can be activated; an already `ACTIVE` product no longer has that capability.

Add the action link in the assembler:

```java
if (product.canBeActivated()) {
    model.add(linkTo(methodOn(ProductController.class).activate(id))
            .withRel("activate"));
}
```

The complete assembler can then create both related links and action links:

```java
if (product.getCategoryId() != null) {
    model.add(linkTo(methodOn(CategoryController.class)
            .one(product.getCategoryId())).withRel("category"));
}

if (product.canBeActivated()) {
    model.add(linkTo(methodOn(ProductController.class)
            .activate(id)).withRel("activate"));
}
```

Clients can check the `activate` relation to decide whether to display the activation action. The absence of the link means the server is not currently advertising that capability in the representation. However, the `activate` endpoint must still authorize permissions and validate state when receiving a request because the state can change after the response was generated.

Do not add every action link to every item and let the client guess which operations are valid. Link creation conditions should be based on clear business rules; if capability also depends on user permissions, the service or authorization layer should provide the appropriate information to the assembler.

## Using the Item Assembler in a Controller

The controller receives the service and assembler through its constructor. The detail endpoint fetches the domain object from the service, then converts it into a representation:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/products")
public class ProductController {

    private final ProductService service;
    private final ProductModelAssembler assembler;

    public ProductController(ProductService service,
                             ProductModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<ProductResponse> one(@PathVariable UUID id) {
        Product product = service.findRequired(id);
        return assembler.toModel(product);
    }

    @GetMapping
    public CollectionModel<EntityModel<ProductResponse>> all() {
        return assembler.toCollectionModel(service.findAll())
                .add(linkTo(methodOn(ProductController.class).all()).withSelfRel());
    }

    @PostMapping("/{id}/activate")
    public ResponseEntity<Void> activate(@PathVariable UUID id) {
        service.activate(id);
        return ResponseEntity.noContent().build();
    }
}
```

The controller coordinates HTTP and data retrieval; the assembler defines the representation. If you need to change JSON fields or product relations, you can centralize changes in the DTO and assembler without bloating the controller.

An item assembler can also be used in other endpoints returning the same resource type, such as looking up a single product by SKU or an endpoint returning featured products. The condition is that those endpoints want to expose the same representation contract. If an endpoint truly has different semantics, create a separate representation/assembler instead of adding confusing branches to a shared assembler.

## Reusing the Item Assembler When Building Collections

The item assembler focuses on converting a single item. `RepresentationModelAssembler` also provides a default `toCollectionModel(Iterable)` method to apply the same rule to multiple items and wrap the result in a `CollectionModel`.

Example:

```java
import org.springframework.hateoas.CollectionModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@GetMapping
public CollectionModel<EntityModel<ProductResponse>> all() {
    Iterable<Product> products = service.findAll();

    return assembler.toCollectionModel(products)
            .add(linkTo(methodOn(ProductController.class).all()).withSelfRel());
}
```

Each element is converted via `toModel(...)`, so `self`, `category`, and `activate` links are still created by the same rules. The `self` link added afterwards belongs to the collection level, pointing to the product list.

Distinguish the two levels:

| Level | `self` link points to | Created by |
|---|---|---|
| Item | A specific product | `toModel(Product)` |
| Collection | The product list | Controller or collection-building logic |

When the collection needs pagination, `PagedResourcesAssembler` can be used to create a `PagedModel`; the item assembler remains responsible for representing each element.

## Testing the Item Assembler

Unit tests can verify the content and relations of an item. Example using JUnit:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;

class ProductModelAssemblerTest {

    private final ProductModelAssembler assembler = new ProductModelAssembler();

    @Test
    void createsProductContentAndSelfLink() {
        Product product = ProductFixtures.draftProduct();

        EntityModel<ProductResponse> model = assembler.toModel(product);

        assertEquals(product.getId(), model.getContent().id());
        assertEquals(product.getName(), model.getContent().name());
        assertTrue(model.hasLink(IanaLinkRelations.SELF));
        assertTrue(model.hasLink("products"));
    }
}
```

`ProductFixtures.draftProduct()` represents a test data factory in the project. Because the assembler uses `WebMvcLinkBuilder`, unit tests calling `toModel(...)` directly need an appropriate request context or Spring test configuration. A straightforward way to verify actual mappings and URIs is testing the endpoint with MockMvc.

Testing action link conditions:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.EntityModel;

class ProductActionLinkTest {

    private final ProductModelAssembler assembler = new ProductModelAssembler();

    @Test
    void addsActivateLinkForDraftProduct() {
        Product product = ProductFixtures.draftProduct();

        EntityModel<ProductResponse> model = assembler.toModel(product);

        assertTrue(model.hasLink("activate"));
    }

    @Test
    void omitsActivateLinkForActiveProduct() {
        Product product = ProductFixtures.activeProduct();

        EntityModel<ProductResponse> model = assembler.toModel(product);

        assertFalse(model.hasLink("activate"));
    }
}
```

These tests protect state-based representation rules. Additional controller tests are needed to verify that the final JSON and `href` values are generated properly.

## Testing the Item Response with MockMvc

Integration tests call the endpoint like a client and verify the content along with `_links`:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/products/{id}", productId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(productId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.products.href").exists());
```

For a draft product, verify that `activate` is present; for an active product, verify that this link does not exist. Relation-based assertions help catch assembler bugs before clients are affected.

## When Should You Create a Dedicated Assembler?

An assembler typically fits one representation type and a stable set of linking rules. Create a dedicated assembler when:

- Multiple endpoints return the same resource type and need the same representation.
- Converting the domain object to a DTO and adding links has enough logic to separate from the controller.
- Multiple controllers or workflows need to reuse a single item representation.
- You need to independently test state-driven link generation rules.

It is not strictly necessary to create an assembler for every simple DTO. If an endpoint only returns a small response without links and without reusable conversion logic, adding another abstraction can make code harder to follow. Extract an assembler when it establishes a clear representation boundary or enables practical reuse.

## Common Pitfalls

| Mistake | Consequence | Solution |
|---|---|---|
| Putting link-creation logic in multiple controllers | Responses for the same resource type become inconsistent | Centralize in an item assembler |
| Returning persistence entities directly | Can expose internal fields or unwanted relationships | Map to a dedicated DTO/representation |
| Manually concatenating URL strings | Links easily break when mappings change | Use `linkTo(methodOn(...))` |
| Having the assembler query the database | Hard to control performance and responsibilities | Load data via the service before calling the assembler |
| Adding action links regardless of state | Clients see invalid operations | Check business rules before adding links |
| Treating links as a security mechanism | Direct requests can bypass the client UI | Enforce authorization at the endpoint/service |
| Using the item assembler to create collection links | `self` may point to the wrong resource level | Add collection links at the `CollectionModel` level |
| Writing an overly generic assembler | Many confusing conditional branches | Split representations when semantics differ |

## Workflow for Building an Item Assembler

1. Identify the source domain object and the fields the API is allowed to expose.
2. Create a DTO or representation model for one item.
3. Implement `RepresentationModelAssembler<T, D>` and write `toModel(T)`.
4. Build the `self` link from the controller mapping using `linkTo(methodOn(...))`.
5. Add links to related resources and conditional action links based on state/permissions.
6. Inject the assembler into the controller and return representations instead of building links in each endpoint.
7. Use `toCollectionModel(...)` when reusing item rules in collections.
8. Test content, relations, URIs, and action link visibility conditions.

## Conclusion

An item assembler converts a domain object into a hypermedia representation for a single resource. `RepresentationModelAssembler<T, D>` separates content selection and link building from the controller; `toModel(...)` defines the item representation, while `toCollectionModel(...)` reuses those rules for collections. When the DTO exposes only necessary data, links are generated from controller mappings, and action links accurately reflect business state, the API produces consistent and more easily testable responses.
