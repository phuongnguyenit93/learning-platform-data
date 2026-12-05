# Adding links to a model

In Spring HATEOAS, a representation model contains resource data and hypermedia links that describe how clients can navigate further. When adding links to a model, the server advertises relations such as `self`, `products`, `category`, or `activate` along with their target URLs. Clients read the relation (`rel`) to understand the meaning of the link and follow the URL (`href`) provided by the server.

`RepresentationModel` is the base class for creating representations with links. Types such as `EntityModel` and `CollectionModel` also inherit this mechanism, so the same `add(...)` approach can be used to attach links. Spring HATEOAS provides `WebMvcLinkBuilder` to build URLs from controller mappings, ensuring that links reflect the endpoints exposed by the application.

## Structure of a link

A hypermedia link has two fundamental parts:

- `rel` (relation): the relation name, indicating where the link leads or what it means for the current resource.
- `href`: the target address that the client can access.

For example, a product resource might contain these relations:

| Relation | Meaning | Example target |
|---|---|---|
| `self` | The current resource itself | `/api/products/42` |
| `products` | The product collection | `/api/products` |
| `category` | The product's category | `/api/categories/7` |
| `reviews` | Related reviews | `/api/products/42/reviews` |
| `activate` | Interaction direction to activate the product | `/api/products/42/activate` |

`self` is a standard relation typically present in a resource representation. Relations like `products`, `category`, or `activate` are relations chosen by the API; they should be named stably with clear semantics so clients can rely on them over time.

The `activate` relation only states that the server advertises an interaction direction with activation semantics. On their own, `rel` and `href` in basic HAL do not fully describe the HTTP method or request payload. If clients need to discover form details or input data, the API needs to expose affordances using an appropriate media type.

## Building links from controllers with WebMvcLinkBuilder

Spring HATEOAS provides `WebMvcLinkBuilder` to construct URLs from Spring MVC mappings. Two commonly used methods are `linkTo(...)` and `methodOn(...)`:

- `methodOn(Controller.class).method(arguments)` creates a reference to the controller method and supplies the required path arguments.
- `linkTo(...)` reads the mapping from that reference to create a link builder.
- `withSelfRel()` attaches the `self` relation.
- `withRel("name")` attaches an API-defined relation.

For example, a controller with an endpoint to read a product:

```java
@RestController
@RequestMapping("/api/products")
public class ProductController {

    private final ProductService productService;
    private final ProductModelAssembler assembler;

    public ProductController(ProductService productService,
                             ProductModelAssembler assembler) {
        this.productService = productService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public ProductModel one(@PathVariable UUID id) {
        Product product = productService.findRequired(id);
        return assembler.toModel(product);
    }

    @GetMapping
    public CollectionModel<ProductModel> all() {
        List<ProductModel> products = productService.findAll().stream()
                .map(assembler::toModel)
                .collect(Collectors.toList());

        return CollectionModel.of(products,
                linkTo(methodOn(ProductController.class).all()).withSelfRel());
    }

    @GetMapping(params = "page")
    public CollectionModel<ProductModel> page(@RequestParam int page) {
        List<ProductModel> products = productService.findPage(page).stream()
                .map(assembler::toModel)
                .collect(Collectors.toList());

        return CollectionModel.of(products,
                linkTo(methodOn(ProductController.class).page(page)).withSelfRel());
    }
}
```

Two links can be created as follows:

```java
Link self = linkTo(methodOn(ProductController.class).one(productId))
        .withSelfRel();

Link products = linkTo(methodOn(ProductController.class).all())
        .withRel("products");
```

`methodOn(...)` lets Spring HATEOAS derive the path from the mapping instead of concatenating strings like `"/api/products/" + productId`. When a route changes, links generated from the controller automatically follow the new mapping. Clients also do not need to parse URL string structures to infer IDs or resource types.

### Using standard relations

Spring HATEOAS defines `IanaLinkRelations` for several standard relations. For example, constants such as `SELF`, `NEXT`, `PREV`, `FIRST`, and `LAST` can be used when they match the link's meaning. The `page(int page)` method in the controller example above illustrates an endpoint with a page parameter:

```java
import org.springframework.hateoas.IanaLinkRelations;

Link next = linkTo(methodOn(ProductController.class).page(1))
        .withRel(IanaLinkRelations.NEXT);
```

For application-specific relations, use names that clearly describe the business meaning, such as `reviews`, `category`, or `activate`. Do not reuse the same `rel` name for different meanings across endpoints.

## Adding links to EntityModel

`EntityModel<T>` wraps a content object together with links. This is a convenient choice when the response data already exists in a DTO and only hypermedia needs to be added.

```java
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

ProductResponse response = new ProductResponse(
        product.getId(),
        product.getName(),
        product.getPrice()
);

EntityModel<ProductResponse> model = EntityModel.of(response);

model.add(
        linkTo(methodOn(ProductController.class).one(product.getId()))
                .withSelfRel(),
        linkTo(methodOn(ProductController.class).all())
                .withRel("products")
);
```

The `add(...)` method accepts one or more `Link` instances. You can create links first and add them one by one, or add multiple links in a single call. The model holds both the `ProductResponse` content and the link list so Spring HATEOAS can serialize it into a hypermedia representation.

## Adding links to a subclass of RepresentationModel

When you want direct control over the representation structure, you can create a custom class extending `RepresentationModel<T>`. The generic parameter is usually the subclass itself, such as `RepresentationModel<ProductModel>`.

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;

public class ProductModel extends RepresentationModel<ProductModel> {

    private final UUID id;
    private final String name;
    private final BigDecimal price;

    public ProductModel(UUID id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public UUID getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
```

After instantiating `ProductModel`, links can be attached directly:

```java
ProductModel model = new ProductModel(
        product.getId(),
        product.getName(),
        product.getPrice()
);

model.add(linkTo(methodOn(ProductController.class)
        .one(product.getId())).withSelfRel());

model.add(linkTo(methodOn(ProductController.class)
        .all()).withRel("products"));
```

Because `ProductModel` extends `RepresentationModel`, it already has the mechanism to store and manage links. Data fields are still defined by the subclass; links are added via `add(...)` and handled by the hypermedia serializer when the controller returns the model.

Choose `EntityModel` when you only need to wrap a DTO. Choose a `RepresentationModel` subclass when the representation has a custom structure or needs reusable presentation behavior. Both approaches allow clients to receive data together with links.

When link-building rules are reused across multiple endpoints, they can be consolidated into an assembler:

```java
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class ProductModelAssembler
        implements RepresentationModelAssembler<Product, ProductModel> {

    @Override
    public ProductModel toModel(Product product) {
        ProductModel model = new ProductModel(
                product.getId(),
                product.getName(),
                product.getPrice()
        );

        model.add(linkTo(methodOn(ProductController.class)
                .one(product.getId())).withSelfRel());
        model.add(linkTo(methodOn(ProductController.class)
                .all()).withRel("products"));

        if (product.canBePublished()) {
            model.add(linkTo(methodOn(ProductController.class)
                    .publish(product.getId())).withRel("publish"));
        }

        return model;
    }
}
```

The assembler converts the domain object into `ProductModel` and centralizes link-addition rules. A controller can call `assembler.toModel(product)` in the detail endpoint or use the same assembler for each element in a collection. The `publish(...)` method is an illustrative action endpoint and needs to be declared in the application's controller.

## Using Link.of when a URI is already available

When a URI is provided from configuration or an external source, you can create a link directly using `Link.of(href, rel)`:

```java
import org.springframework.hateoas.Link;

model.add(Link.of("https://catalog.example.com/products", "catalog"));
```

This approach is useful for a fixed target or a resource in another system. For endpoints belonging to the Spring MVC application itself, prefer `linkTo(methodOn(...))` so URLs follow mappings and the request context. Do not construct unexpected URLs manually or accept untrusted URIs from user input and place them directly into the response.

## Attaching links based on business state

A key benefit of hypermedia is that the server can advertise only the interactions appropriate for the resource state and the caller's permissions. For example, a product in `DRAFT` status might have a `publish` link; a `PUBLISHED` product might have a `reviews` link.

```java
ProductModel model = new ProductModel(
        product.getId(),
        product.getName(),
        product.getPrice()
);

model.add(linkTo(methodOn(ProductController.class)
        .one(product.getId())).withSelfRel());

if (product.canBePublished()) {
    model.add(linkTo(methodOn(ProductController.class)
            .publish(product.getId())).withRel("publish"));
}

if (product.hasReviews()) {
    model.add(linkTo(methodOn(ProductController.class)
            .reviews(product.getId())).withRel("reviews"));
}
```

The conditions in the example represent the application's business rules. User permissions can also be checked before advertising action links. The absence of a link tells the client that the operation is currently not offered; however, the endpoint must still validate permissions and state when handling a request because data can change after the response was created.

Do not add every action link to every resource and leave the client to guess which operation is valid. Nor should the absence of a link be treated as the sole security mechanism. The server is always where access permissions and business rules are enforced.

## Adding links for collections and pagination

`CollectionModel<T>` also extends `RepresentationModel`, so links can be added for the entire collection:

```java
List<ProductModel> products = productService.findAll().stream()
        .map(productAssembler::toModel)
        .toList();

CollectionModel<ProductModel> collection = CollectionModel.of(products);

collection.add(linkTo(methodOn(ProductController.class).all())
        .withSelfRel());
```

The `self` link here describes the current collection. If the API supports pagination, the response can also include `next`, `prev`, `first`, and `last`. Spring HATEOAS supports `PagedModel` and integrates with Spring Data to generate page navigation links. Clients should follow the returned links instead of assembling `page` and `size` parameters themselves.

When adding links to a collection, distinguish collection-level links from individual item links. The collection's `self` points to the list; each `ProductModel`'s `self` points to a specific product.

## HAL response after adding links

When a controller returns a representation model and the client requests HAL JSON, Spring HATEOAS converts the links into the `_links` property:

```http
GET /api/products/42
Accept: application/hal+json
```

Sample response:

```json
{
  "id": "42",
  "name": "Mechanical Keyboard",
  "price": 1850000,
  "_links": {
    "self": {
      "href": "/api/products/42"
    },
    "products": {
      "href": "/api/products"
    },
    "reviews": {
      "href": "/api/products/42/reviews"
    }
  }
}
```

In the example, each key under `_links` is a relation; `href` is the link URL. The client can look up `_links.reviews.href` to navigate to reviews without building the URL from the product ID. For collection responses, elements are typically placed inside `_embedded`, depending on the collection relation and hypermedia configuration.

Basic HAL represents link relations and targets. If you need to describe the HTTP method, content type, or input fields of an operation, add affordances and use a media type that clients support, such as HAL-FORMS.

## Reading and checking links on a model

`RepresentationModel` provides methods to check or retrieve added links:

```java
boolean hasSelf = model.hasLink("self");
boolean hasReviews = model.hasLink("reviews");

Optional<Link> reviewsLink = model.getLink("reviews");
Link selfLink = model.getRequiredLink("self");
```

- `add(...)`: adds one or more links to the model.
- `hasLinks()`: checks whether the model has any links.
- `hasLink(rel)`: checks whether a link exists for the specified relation.
- `getLink(rel)`: retrieves the link for the relation as an `Optional`.
- `getRequiredLink(rel)`: retrieves a required link; throws an error if the relation does not exist.
- `getLinks()`: retrieves the model's link collection.

When retrieving a relation that may be absent depending on state, use `getLink(...)` or `hasLink(...)` to handle the missing-link case. Only use `getRequiredLink(...)` when the model contract guarantees that the relation always exists.

## Testing added links

Tests should verify that important relations are properly serialized in the response. With MockMvc, you can verify both content and `_links`:

```java
import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/products/{id}", publishedProductId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.products.href").exists())
    .andExpect(jsonPath("$._links.reviews.href").exists());
```

For a product not yet allowed to be published, another test should confirm that the `publish` link does not appear. For a published product, verify that the link appears if business rules allow it. State-based tests protect the navigation contract that clients rely on.

When an API changes mappings, tests should also confirm that clients still receive meaningful relations such as `self`, `products`, or `reviews`. Do not depend on the URL always having the exact same string if the goal is to allow the server to change routes; what matters is that the link points to the right target and preserves relation semantics.

## Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Concatenating URL strings with IDs | Links easily break when mappings change | Use `linkTo(methodOn(...))` |
| Forgetting to add `self` | Clients cannot easily identify the current resource URI | Add a link with `withSelfRel()` |
| Using `rel` names without stable semantics | Clients struggle to use links across API versions | Choose clear relation names and document them |
| Adding action links regardless of state | Clients see inappropriate actions | Only add links when business rules and permissions allow |
| Thinking action links replace authorization | Endpoints can still be called directly when state changes | Validate permissions and conditions in service/controller |
| Using `getRequiredLink` for optional relations | Errors can occur when the link is missing | Use `getLink` or `hasLink` |
| Assuming HAL links describe the whole request | Clients do not know the method or payload | Use affordances and an appropriate media type when needed |

## Practical workflow

When adding links to a representation, you can follow this order:

1. Identify the resource and the relations clients need to discover.
2. Choose `EntityModel` to wrap a DTO or create a custom class extending `RepresentationModel`.
3. Use `linkTo(methodOn(...))` to build URLs from controller mappings.
4. Attach `self` and related links using `model.add(...)`.
5. Only add action links when current business state and permissions allow.
6. Return the model from the controller and negotiate the appropriate media type.
7. Test the relations in `_links`, including both when links appear and when they do not.

## Conclusion

Adding links to a model is the step that turns response data into a navigable representation. `RepresentationModel` provides the link storage mechanism; `EntityModel` wraps DTOs; `WebMvcLinkBuilder` builds URLs from controller mappings; and `add(...)` attaches relations to the model. When relations are named stably, links are advertised according to business state, and responses are tested via HAL, clients can discover resources and actions without constructing URL structures themselves.
