# When to Use EntityModel

In Spring HATEOAS, `EntityModel<T>` is the right choice when an API needs to represent **a single resource**, holding one content object `T` and attaching hypermedia links to that resource. Instead of creating a new class just to hold data alongside a list of links, you can wrap an existing DTO or object with `EntityModel` and then add `self`, links to collections, and available actions.

`EntityModel` belongs to the `org.springframework.hateoas` package and extends `RepresentationModel<EntityModel<T>>`. As a result, it shares the link-management API of `RepresentationModel` while adding the wrapped content (`content`) inside. The type `T` can be a DTO, a projection, or a domain object; the class name does not mean you must pass a JPA entity into it.

This lesson belongs to the **EntityModel** chapter in the **SPRING_HATEOAS** module and focuses on criteria for choosing `EntityModel`, how to use it in controllers and assemblers, and when to switch to another model type.

After this lesson, you will be able to:

- Recognize cases where a single resource fits `EntityModel<T>`.
- Create a model with `EntityModel.of(...)` and add links by relation.
- Combine `EntityModel` with DTOs and `RepresentationModelAssembler`.
- Distinguish `EntityModel` from `RepresentationModel`, `CollectionModel`, and `PagedModel`.
- Avoid common mistakes when wrapping JPA entities and designing hypermedia responses.
- Test response content, links, and media type.

## 1. Criteria for choosing EntityModel

Start from the shape of the resource that the endpoint needs to return. If the result is **a single object** and you want to attach links to that object itself, `EntityModel<T>` is usually the simplest option:

```java
EntityModel<OrderResponse> model = EntityModel.of(orderResponse);
model.add(selfLink);
model.add(ordersLink);
```

The model has two logical parts:

| Part | Role |
|---|---|
| `content` | The data object being represented, of type `T`. |
| `links` | Links describing relationships and operations associated with the resource. |

In HAL JSON, the content typically appears at the resource level, while links reside under `_links`:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/orders"
    },
    "cancel": {
      "href": "https://api.example.com/orders/42/cancellation"
    }
  }
}
```

Signs that `EntityModel` fits well:

- The endpoint returns a single resource, such as an order, product, profile, or account.
- The data already has a type suitable for serialization; you only need to add hypermedia.
- The links belong to that resource itself, such as `self`, `orders`, `reviews`, or `cancel`.
- You do not need to create a custom representation structure with many extra fields outside the wrapped content.

For example, `GET /orders/42` returning one order can use `EntityModel<OrderResponse>`. Meanwhile, `GET /orders` returning multiple orders should use `CollectionModel<EntityModel<OrderResponse>>`, or `PagedModel<EntityModel<OrderResponse>>` when paginated.

## 2. Creating EntityModel with factory methods

`EntityModel` provides the `of(...)` factory method to create a wrapper. You can create a model with content only, or pass links directly at creation time:

```java
import org.springframework.hateoas.EntityModel;

EntityModel<OrderResponse> withoutLinks = EntityModel.of(orderResponse);

EntityModel<OrderResponse> withLinks = EntityModel.of(
        orderResponse,
        selfLink,
        ordersLink
);
```

You can also create it first and add links afterward:

```java
EntityModel<OrderResponse> model = EntityModel.of(orderResponse);

model.add(selfLink);
model.add(ordersLink);

if (orderResponse.status().equals("PENDING")) {
    model.add(cancelLink);
}
```

`EntityModel` inherits link operations from `RepresentationModel`, such as `add`, `getLinks`, `getLink`, `hasLink`, and `removeLinks`, while also providing `getContent()` to access the wrapped object. Checking by relation lets code clearly express the meaning of each link:

```java
if (model.hasLink("cancel")) {
    model.getLink("cancel").ifPresent(link -> log.info(
            "Cancellation link: {}", link.getHref()));
}
```

In an application, clients typically read relations from the response. Do not require clients to rely on link ordering or build URIs from IDs themselves.

## 3. Using a DTO as EntityModel content

Despite the name `EntityModel`, the content type does not have to be a JPA entity. A good choice is creating a DTO containing only the fields the API intends to expose:

```java
import java.math.BigDecimal;

public record ProductResponse(
        Long id,
        String name,
        BigDecimal price
) {}
```

The service can return a `Product` entity, and then a mapper converts it to `ProductResponse`. `EntityModel<ProductResponse>` both maintains the API's data boundary and provides hypermedia links:

```java
ProductResponse response = new ProductResponse(
        product.getId(),
        product.getName(),
        product.getPrice()
);

EntityModel<ProductResponse> model = EntityModel.of(response);
```

Benefits of DTO content:

- Avoids accidentally exposing every property of the entity.
- Prevents unintended JPA relationship serialization or circular references between entities.
- Allows renaming API fields without altering the persistence schema.
- Enables aggregating data from multiple sources before creating the representation.
- Keeps data transformation separate from link creation.

You can still use `EntityModel<Product>` when the entity is simple, serialized fields are strictly controlled, and there are no association or lazy-loading risks. For public APIs or complex domain models, DTOs usually make the contract easier to govern.

## 4. Building controller-based links

When endpoints are declared with Spring MVC, `WebMvcLinkBuilder` helps construct URIs from controller mappings. `linkTo(methodOn(...))` is usually preferred to avoid scattering raw URL strings across source code.

Suppose the application has `Product` and `ProductService`. The following assembler converts a product into `EntityModel<ProductResponse>`:

```java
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
        ProductResponse content = new ProductResponse(
                product.getId(), product.getName(), product.getPrice());

        EntityModel<ProductResponse> model = EntityModel.of(
                content,
                linkTo(methodOn(ProductController.class).one(product.getId()))
                        .withSelfRel(),
                linkTo(methodOn(ProductController.class).all())
                        .withRel("products")
        );

        if (product.isAvailable()) {
            model.add(linkTo(methodOn(ProductController.class).purchase(product.getId()))
                    .withRel("purchase"));
        }

        return model;
    }
}
```

Here `self` points to the current product, `products` points to the collection, and `purchase` appears only if the product is currently available for purchase. `RepresentationModelAssembler` applies the same conversion rules across multiple endpoints or each element of a collection.

The controller can use the assembler as follows:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;

@RestController
@RequestMapping("/products")
public class ProductController {

    private final ProductService service;
    private final ProductModelAssembler assembler;

    public ProductController(ProductService service, ProductModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<ProductResponse> one(@PathVariable Long id) {
        Product product = service.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return assembler.toModel(product);
    }

    @GetMapping
    public CollectionModel<EntityModel<ProductResponse>> all() {
        List<EntityModel<ProductResponse>> items = service.findAll().stream()
                .map(assembler::toModel)
                .toList();

        return CollectionModel.of(items);
    }

    @PostMapping("/{id}/purchase")
    public ResponseEntity<Void> purchase(@PathVariable Long id) {
        service.purchase(id);
        return ResponseEntity.noContent().build();
    }
}
```

The example assumes `ProductService` provides `findById`, `findAll`, and `purchase`, and `Product` has getters along with `isAvailable()`. In a real application, the `purchase` endpoint should return status codes and responses appropriate to business rules while validating permissions and inventory availability.

## 5. When should you use EntityModel?

The following scenarios typically fit `EntityModel<T>`:

### A single resource detail

For example, `GET /customers/15` returns a customer profile. The content can be `CustomerResponse`, while links include `self`, `orders`, and `addresses`. Each link represents a relationship clients can follow to discover related parts.

### A resource with state-dependent actions

For example, `GET /orders/42` returns an order and adds `cancel` only when the status is `PENDING`. The model remains a single object; the extra links describe actions available at response-generation time.

### An existing object that just needs hypermedia

If the DTO already has the right structure and needs no new representation fields, `EntityModel.of(dto, links...)` avoids creating an extra class just to carry links.

### An element in a collection or page

Each element in a list can be an `EntityModel<T>` to retain its own links. The entire list is wrapped in `CollectionModel` or `PagedModel`, creating the proper hierarchy at both resource and collection levels.

## 6. When should you not use EntityModel?

`EntityModel` is not the default wrapper for every kind of response. Choose another model when the data structure requires it:

| Scenario | Suitable type | Reason |
|---|---|---|
| One object along with links | `EntityModel<T>` | Fits the single-resource model. |
| Need a representation class with custom fields, aggregated data, or specialized presentation rules | Subclass of `RepresentationModel<T>` | Gives direct control over data structure and links. |
| A collection of multiple elements and collection-level links | `CollectionModel<T>` | Represents multiple elements and can attach collection-wide links. |
| A collection with page metadata and `next`, `prev` links | `PagedModel<T>` | Includes pagination metadata and navigation. |
| Non-hypermedia response, such as a scalar or file download | Appropriate response type like `ResponseEntity<byte[]>` or a plain DTO | No hypermedia wrapper needed when there is no navigation semantics. |

Avoid wrapping a list inside `EntityModel<List<T>>` just to add links. Doing so turns the entire list into the content of a single entity model; clients get no standard collection model and individual elements have no clear place to carry their own links. Use `CollectionModel<EntityModel<T>>` or `PagedModel<EntityModel<T>>`.

If you need to add multiple top-level properties such as `summary`, `permissions`, `calculatedTotal`, or `warnings` alongside content, consider a dedicated DTO extending `RepresentationModel`. `EntityModel` is designed to wrap one content object; do not use serialization tricks to twist the wrapper into an obscure structure.

## 7. Quick comparison of models

| Criterion | `EntityModel<T>` | `RepresentationModel<T>` | `CollectionModel<T>` | `PagedModel<T>` |
|---|---|---|---|---|
| Data shape | One content object | Custom representation class | Multiple elements | Multiple elements with page metadata |
| How data is supplied | Wraps an existing object | Subclass declares its own fields | Collection of element models | Collection along with pagination metadata |
| Links | Yes | Yes | At collection level and per item if items carry links | Page navigation links and item links |
| Typical use case | Single-resource detail | Specialized hypermedia DTO | Unpaginated list | Paginated list |

Example of type structures:

```java
EntityModel<ProductResponse> oneProduct;

CollectionModel<EntityModel<ProductResponse>> productCollection;

PagedModel<EntityModel<ProductResponse>> productPage;
```

All of the types above belong to Spring HATEOAS's model hierarchy, but at different representation levels. Choosing according to the actual response shape helps clients distinguish what is a resource, what is a collection, and what is page navigation.

## 8. Serializing EntityModel to HAL

With Spring Boot, the `spring-boot-starter-hateoas` dependency provides Spring HATEOAS integration and hypermedia converter configuration. Clients can request HAL JSON via the header:

```http
Accept: application/hal+json
```

Example of `ProductResponse` content and links serialized as:

```json
{
  "id": 10,
  "name": "Mechanical Keyboard",
  "price": 1500000,
  "_links": {
    "self": {
      "href": "https://api.example.com/products/10"
    },
    "products": {
      "href": "https://api.example.com/products"
    },
    "purchase": {
      "href": "https://api.example.com/products/10/purchase"
    }
  }
}
```

With an `EntityModel`, content is represented at the resource level; `_links` holds links keyed by relation. Meanwhile, collection models use `_embedded` to hold elements. This structure allows clients to read current data and look up related actions or resources by relation.

If the application does not use Spring Boot auto-configuration, register the appropriate hypermedia configuration and message converters. Do not just check that JSON contains `_links`; verify that the response uses the media type requested by the client and that relations carry the intended semantics.

## 9. Testing EntityModel in controllers

Tests should confirm three things: correct content, correct links, and correct media type. The example below uses MockMvc and JSONPath:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ProductControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void productResponseContainsContentAndLinks() throws Exception {
        mockMvc.perform(get("/products/10").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").value(10))
                .andExpect(jsonPath("$.name").exists())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.products.href").exists())
                .andExpect(jsonPath("$._links.purchase.href").exists());
    }
}
```

The example assumes fixture data for product `10` has `available = true`. Prepare test fixtures or mock services so results do not depend on environment data. For an unavailable product, add a test verifying that the `purchase` relation does not appear:

```java
mockMvc.perform(get("/products/11").accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.purchase").doesNotExist());
```

In tests, you can check links by the `href` property, but when testing contract evolvability, prioritize verifying relations and client behavior. Avoid hardcoding host, port, or full URLs if they depend on deployment environments.

## 10. Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Assuming `EntityModel` only accepts JPA entities | DTOs or projections are overlooked even though they work well as content. | Use any content type suited to the API contract. |
| Wrapping a `List<T>` inside `EntityModel` | The collection lacks a standard hypermedia structure. | Use `CollectionModel` or `PagedModel`. |
| Using an entity with complex relationships as content unchecked | Can leak internal fields, trigger circular references, or cause lazy loading. | Use DTOs or projections. |
| Creating links with scattered URL strings | Route changes leave links out of sync. | Use `linkTo(methodOn(...))`. |
| Adding action links in all states | Clients see unavailable operations. | Add links based on state and business rules. |
| Treating links as a security mechanism | Clients can still call known URIs. | Check permissions at the endpoint. |
| Testing only content while ignoring `_links` | The API can lose navigability while tests stay green. | Verify relations, hrefs, and media types. |

## 11. Decision and implementation workflow

When designing an endpoint, answer these questions in order:

1. Does the endpoint return a single resource, a collection, or a page? If it is a single resource, proceed to consider `EntityModel`.
2. Does the existing data type already match the API contract? If not, convert to a DTO before wrapping.
3. Which relations does the resource need? Identify `self` and meaningful domain links.
4. Which links depend on state? Add only currently available actions.
5. Is the conversion logic reused in multiple places? If so, move it into a `RepresentationModelAssembler`.
6. Is the response serialized with the right media type? Test HAL or the chosen format.
7. Can clients navigate by relation without constructing URLs manually? Test the contract by relation.

`EntityModel<T>` fits when you want to wrap an existing content object and add hypermedia links for a single resource. Using it alongside DTOs and assemblers helps the API maintain clean data structures, consistent links, and lets clients discover next steps via relations. When the response is a collection, a page of data, or a specialized representation structure, pick the corresponding model type instead of forcing everything into one wrapper.

## References

- [Spring HATEOAS – Representation Models](https://docs.spring.io/spring-hateoas/reference/server/representation-models.html)
- [Spring HATEOAS – Building links](https://docs.spring.io/spring-hateoas/reference/server/links.html)
- [Spring HATEOAS – Hypermedia representations](https://docs.spring.io/spring-hateoas/reference/mediatypes.html)
