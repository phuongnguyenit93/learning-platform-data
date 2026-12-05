# Nested CollectionModel

An API sometimes needs to return data across multiple levels. For example, a product catalog page displays a list of categories; each category contains a list of products inside it. With Spring HATEOAS, you can use `CollectionModel` for the outer collection and place another `CollectionModel` inside each category's resource model. Each level has its own data, relations, and self link, helping clients understand which collection is being represented and access that exact level again.

It is important to define resource boundaries before nesting models. The categories collection and a category's products collection are two distinct resources. The outer collection needs a self link to the category list; the inner collection needs a self link to the products list belonging to that specific category. Each product can in turn have its own self link.

## Multi-Level Data Model

Suppose a store has categories such as `Electronics` and `Home Appliances`. Each category contains a set of products. The API wants to return the list of categories along with a compact product collection for each category.

The structure diagram can be visualized as follows:

```mermaid
flowchart TD
    A[CollectionModel<CategoryResource>] --> B[CategoryResource: Electronics]
    A --> C[CategoryResource: Home Appliances]
    B --> D[CollectionModel<Product>]
    C --> E[CollectionModel<Product>]
    D --> F[Product 1]
    D --> G[Product 2]
    E --> H[Product 3]
```

Here:

- The outer collection contains category resources.
- Each `CategoryResource` contains category information and a product collection.
- The product collection contains `EntityModel<ProductDto>` elements, each of which can have its own self link.
- Both the category collection and the product collection have their own self links.

`CollectionModel<T>` represents a collection of `T` along with links. When nesting collections, place the inner collection inside a domain-meaningful resource, such as `CategoryResource`, rather than using deeply nested generics with hard-to-resolve relations like `CollectionModel<CollectionModel<T>>`. An intermediate resource establishes a clear name and boundary for the inner collection.

## Defining DTOs and the Resource Holding the Inner Collection

The product DTO describes the data the API wants to expose. `@Relation` provides relation names when products are embedded in a HAL collection:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "product", collectionRelation = "products")
public record ProductDto(
        UUID id,
        String name,
        BigDecimal price
) {
}
```

The category resource contains category data and the product collection. Since this is its own resource model, it extends `RepresentationModel` so it can carry the category's own links:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "category", collectionRelation = "categories")
public class CategoryResource extends RepresentationModel<CategoryResource> {

    private final UUID id;
    private final String name;
    private final CollectionModel<EntityModel<ProductDto>> products;

    public CategoryResource(
            UUID id,
            String name,
            CollectionModel<EntityModel<ProductDto>> products) {
        this.id = id;
        this.name = name;
        this.products = products;
    }

    public UUID getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public CollectionModel<EntityModel<ProductDto>> getProducts() {
        return products;
    }
}
```

`CategoryResource` is not a JPA entity. It is a representation designed for clients. The `products` property is an independent `CollectionModel`, so the inner collection can contain its own `_embedded` and `_links` when serialized using Spring HATEOAS hypermedia configuration.

## Creating Models for Each Product

Before creating the inner collection, convert each product into a model containing data and links. You can use `RepresentationModelAssembler`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class ProductModelAssembler
        implements RepresentationModelAssembler<Product, EntityModel<ProductDto>> {

    @Override
    public EntityModel<ProductDto> toModel(Product product) {
        ProductDto dto = new ProductDto(
                product.getId(), product.getName(), product.getPrice());

        return EntityModel.of(dto,
                linkTo(methodOn(ProductController.class)
                        .one(product.getId())).withSelfRel());
    }
}
```

`ProductController.one(UUID)` is the product detail endpoint. `methodOn` describes the method and ID, and `linkTo` constructs the URI from the controller mapping. Thus, each product has a self link pointing to its exact resource.

## Assembling the Inner Collection into the Category Resource

The category assembler creates the product collection first, then places that collection into `CategoryResource`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class CategoryResourceAssembler
        implements RepresentationModelAssembler<Category, CategoryResource> {

    private final ProductService productService;
    private final ProductModelAssembler productAssembler;

    CategoryResourceAssembler(
            ProductService productService,
            ProductModelAssembler productAssembler) {
        this.productService = productService;
        this.productAssembler = productAssembler;
    }

    @Override
    public CategoryResource toModel(Category category) {
        List<EntityModel<ProductDto>> productModels = productService
                .findByCategoryId(category.getId())
                .stream()
                .map(productAssembler::toModel)
                .toList();

        CollectionModel<EntityModel<ProductDto>> products = CollectionModel.of(
                productModels,
                linkTo(methodOn(CategoryController.class)
                        .products(category.getId())).withSelfRel());

        CategoryResource resource = new CategoryResource(
                category.getId(), category.getName(), products);

        resource.add(linkTo(methodOn(CategoryController.class)
                .one(category.getId())).withSelfRel());

        return resource;
    }
}
```

This snippet creates two levels of self links:

1. `products` has a self link to the product collection of the category being processed.
2. `resource` has a self link to the category itself.

The products inside already have self links created by `ProductModelAssembler`. Therefore, clients can reopen the category, open the category's product collection, or open a specific product.

## Returning the Outer Collection from a Controller

The controller returns `CollectionModel<CategoryResource>` for the list of categories. Each element already contains its own product collection:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/categories")
class CategoryController {

    private final CategoryService categoryService;
    private final ProductService productService;
    private final CategoryResourceAssembler assembler;
    private final ProductModelAssembler productAssembler;

    CategoryController(
            CategoryService categoryService,
            ProductService productService,
            CategoryResourceAssembler assembler,
            ProductModelAssembler productAssembler) {
        this.categoryService = categoryService;
        this.productService = productService;
        this.assembler = assembler;
        this.productAssembler = productAssembler;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    CollectionModel<CategoryResource> all() {
        List<CategoryResource> categories = categoryService.findAll().stream()
                .map(assembler::toModel)
                .toList();

        return CollectionModel.of(categories,
                linkTo(methodOn(CategoryController.class).all()).withSelfRel());
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    CategoryResource one(@PathVariable UUID id) {
        return assembler.toModel(categoryService.findById(id));
    }

    @GetMapping(value = "/{id}/products", produces = MediaTypes.HAL_JSON_VALUE)
    CollectionModel<EntityModel<ProductDto>> products(@PathVariable UUID id) {
        List<EntityModel<ProductDto>> products = productService.findByCategoryId(id)
                .stream()
                .map(productAssembler::toModel)
                .toList();

        return CollectionModel.of(products,
                linkTo(methodOn(CategoryController.class).products(id)).withSelfRel());
    }
}
```

`all()` returns the outer collection. `CategoryResourceAssembler` builds the nested product collection and adds the category's self link. The `products(id)` endpoint exposes the same inner collection at a dedicated URI; it is also the target of the inner collection's self link. The `Category` and `Product` services and models are application domain components.

## Shape of the HAL Response

With the structure above, the response can look like the following illustration. The outer collection has `_links.self`; each category has `_links.self`; the `products` property is a nested hypermedia collection with its own `_embedded` and `_links`:

```json
{
  "_embedded": {
    "categories": [
      {
        "id": "c1",
        "name": "Electronics",
        "products": {
          "_embedded": {
            "products": [
              {
                "id": "p1",
                "name": "Keyboard",
                "price": 450000,
                "_links": {
                  "self": {
                    "href": "https://shop.example/api/products/p1"
                  }
                }
              }
            ]
          },
          "_links": {
            "self": {
              "href": "https://shop.example/api/categories/c1/products"
            }
          }
        },
        "_links": {
          "self": {
            "href": "https://shop.example/api/categories/c1"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://shop.example/api/categories"
    }
  }
}
```

This is a hypermedia collection nested inside the `products` property of the category resource. The name `categories` in the outer collection comes from `CategoryResource`'s relation; the name `products` in the inner collection comes from `ProductDto`'s relation. The final JSON shape should be confirmed against the application's serializer and HAL configuration, especially when custom Jackson modules or naming strategies are present.

## When Should You Nest Collections?

Nesting collections gives clients multi-level data in a single response, but increases payload size and query cost. Decide based on how clients use the data:

| Scenario | Appropriate Design |
| --- | --- |
| Each category has only a few featured products and the screen always displays them together | You can embed the small product collection inside the category resource. |
| Categories have thousands of products | Return a link to the products collection and paginate it separately. |
| Clients need category data first and may view products later | Only advertise the `products` relation; clients load the inner collection when needed. |
| Quick summary data is needed with the option to open full details | Embed a few summary fields while providing a link to the full collection. |

`CollectionModel` does not automatically limit element counts or create pagination. If the inner collection is large, use `PagedModel` or a paginated endpoint so clients can follow `next`, `prev`, `first`, and `last` links. Avoid loading all products for every category in a single request.

## Performance and Consistency

When an assembler creates an inner collection for each category, the application can accidentally execute one query for the category list plus one query per category. With many categories, this causes an N+1 problem. You can improve it by:

- Fetching product data in batches for the entire list of category IDs.
- Using projections or aggregate queries that only fetch fields required for the resource.
- Limiting the number of embedded products per category.
- Using a link to a sub-endpoint if clients do not need child data immediately.
- Avoiding direct serialization of JPA entities and lazy relationships; intentionally mapping to DTOs/resource models.

Each collection level also needs consistent rules. The product collection's self link must contain the exact category ID; the `products` relation must always carry the same meaning; a product's self link must lead to the product detail endpoint. If access permissions vary by category or product, the assembler should only advertise capabilities appropriate for the current user. Endpoints must still verify permissions when clients follow links.

## Testing Nested Collection Structures

Testing with MockMvc verifies that both the outer collection and the inner collection are serialized in HAL:

```java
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
class CategoryControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void categoriesContainNestedProductCollection() throws Exception {
        mockMvc.perform(get("/api/categories").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._embedded.categories[0]._links.self.href").exists())
                .andExpect(jsonPath("$._embedded.categories[0].products._links.self.href").exists())
                .andExpect(jsonPath("$._embedded.categories[0].products._embedded.products").isArray())
                .andExpect(jsonPath("$._embedded.categories[0].products._embedded.products[0]._links.self.href").exists());
    }
}
```

The test assumes the fixture has at least one category and one product. If the collection is empty, check `_embedded` according to the serializer rules in use and do not access element `[0]`. Add tests for a category with no products, a paginated inner collection, a user lacking permissions, and switching from an embedded collection to a separate link.

Common mistakes:

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using one self link for every level | Clients cannot tell whether they are on the outer collection or the inner collection. | Create a distinct self link for each collection and each resource. |
| Nesting collections without clear relations | `_embedded` names are hard to predict or unstable. | Use an intermediate resource and declare `@Relation` for each resource type. |
| Embedding an entire large collection | Heavy responses, slow queries, and high memory consumption. | Use pagination or a link to the inner collection endpoint. |
| Running queries inside an assembler loop | Easily causes N+1 queries. | Batch fetch, use projections, or provide only links. |
| Relying on an untested JSON structure | Clients depend on incorrect JSON paths. | Test the actual HAL response using JSONPath. |

## Design Principles

- Define each collection as a resource with its own relation and self link.
- Place inner collections inside a meaningful intermediate resource, such as a category containing products.
- Use `CollectionModel` for each collection and `EntityModel` or `RepresentationModel` for items.
- Use assemblers to convert domain models into resources and build links consistently.
- Only embed small, bounded collections; use `PagedModel` or links when data volume is large.
- Test `_embedded`, `_links`, media types, and all relation levels after serialization.

Nested CollectionModel is useful when clients need a hierarchical representation. Each level should have clear boundaries, relations, and URIs. When child data is large or accessed independently, advertising a link to a separate collection keeps responses lean and allows clients to load only the data they need.
