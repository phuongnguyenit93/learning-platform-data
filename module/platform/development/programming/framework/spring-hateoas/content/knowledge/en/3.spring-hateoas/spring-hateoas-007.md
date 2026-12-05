# Spring Data Integration

Spring Data provides repositories for querying and persisting data. Spring HATEOAS adds the hypermedia representation layer so clients can discover resources and navigate through links. When combining the two technologies, an application can fetch data from a repository, transform results into models with links, and return pages of data that clients can continue browsing.

Within the scope of **Spring HATEOAS**, this lesson focuses on two common integration approaches:

1. **Application-managed controllers:** using Spring Data repositories for queries, `RepresentationModelAssembler` to build representations for individual items, and `PagedResourcesAssembler` to build paginated models with links.
2. **Spring Data REST:** exporting repositories as discoverable REST resources, typically using HAL as the default hypermedia format.

Both approaches can combine Spring Data and Spring HATEOAS, but they offer different levels of API control. Custom controllers fit when you need business orchestration and fine-grained response shaping. Spring Data REST fits when you want to quickly expose repository operations by convention and then customize paths, relations, and representations.

After this lesson, you will be able to:

- Distinguish the roles of repositories, controllers, and hypermedia models.
- Convert `Page<T>` into `PagedModel` using `PagedResourcesAssembler`.
- Use `RepresentationModelAssembler` to keep link creation consistent for individual items.
- Understand how `Pageable`, `Page`, and `Slice` affect navigation.
- Configure repository exports with Spring Data REST and adjust link relations.
- Test links, pagination metadata, and the boundaries of repository-backed APIs.

## 1. Layers of Responsibility When Integrating

An application typically follows this processing flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[Controller / Spring Data REST]
    B --> C[Spring Data Repository]
    C --> D[(Database)]
    D --> C
    C --> E[Entity or Page / Slice]
    E --> F[Assembler / Hypermedia exporter]
    F --> G[RepresentationModel / PagedModel]
    G --> H[HAL JSON response]
```

Each component has a specific job:

| Component | Responsibility |
|---|---|
| Spring Data repository | Queries, paginates, sorts, and persists data. |
| Controller or Spring Data REST | Receives HTTP requests, applies business rules, and selects results to return. |
| `RepresentationModelAssembler` | Converts a domain object into a model with the required links. |
| `PagedResourcesAssembler` | Converts `Page<T>` into `PagedModel`, attaching metadata and page links. |
| Spring HATEOAS / HAL | Serializes models into hypermedia representations readable by clients. |

A repository does not dictate the entire REST contract on its own. For instance, `findAll(Pageable)` returns a `Page<Product>` containing data and page metadata; the controller decides which `self`, `product`, `category`, or `purchase` links belong in the response. When using Spring Data REST, the exporter handles creating resources and links according to its conventions.

## 2. Preparing Dependencies and Repositories

For custom controllers using Spring MVC, Spring Data JPA, and Spring HATEOAS, you can start with the following starters. The example uses Maven and assumes the project inherits Spring Boot dependency management:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-hateoas</artifactId>
    </dependency>
</dependencies>
```

If you want to export repositories directly via Spring Data REST, add `spring-boot-starter-data-rest`. A database driver matching your target system is also required. Let Spring Boot manage compatible versions across Spring Data, Spring HATEOAS, and Spring Framework; avoid upgrading a single library independently without verifying the version alignment.

Example entity and repository:

```java
import java.math.BigDecimal;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;
    private BigDecimal price;

    protected Product() {
    }

    public Product(String name, BigDecimal price) {
        this.name = name;
        this.price = price;
    }

    public Long getId() {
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

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository extends JpaRepository<Product, Long> {
}
```

`JpaRepository` inherits basic repository capabilities and supports paginated queries via `Pageable`. For other data stores, use the corresponding Spring Data repository; the hypermedia integration at the web layer follows the same approach.

## 3. Converting an Entity into a Hypermedia Model

When writing custom controllers, separate link-building logic from querying. `RepresentationModelAssembler<T, D>` defines how to convert an object of type `T` into a representation model `D`. For a product, the assembler can add a `self` link and a link to the product collection.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class ProductModelAssembler
        implements RepresentationModelAssembler<Product, EntityModel<Product>> {

    @Override
    public EntityModel<Product> toModel(Product product) {
        return EntityModel.of(
                product,
                linkTo(methodOn(ProductController.class).one(product.getId()))
                        .withSelfRel(),
                linkTo(ProductController.class).withRel("products")
        );
    }
}
```

`toModel` focuses solely on building the representation. If business rules allow viewing pricing, reviews, or placing an order depending on state, the assembler or a dedicated helper can add the corresponding links. Keep link relations stable according to business semantics so clients do not depend on class names or internal entity structure.

The controller can use the same assembler for the detail endpoint:

```java
import org.springframework.http.HttpStatus;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/products")
public class ProductController {

    private final ProductRepository repository;
    private final ProductModelAssembler assembler;

    public ProductController(
            ProductRepository repository,
            ProductModelAssembler assembler) {
        this.repository = repository;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<Product> one(@PathVariable Long id) {
        Product product = repository.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        return assembler.toModel(product);
    }
}
```

When both the controller and assembler use `linkTo(methodOn(...))`, links are derived from the controller's mappings. If the product detail path changes, link generation still references the `one` method rather than requiring manual URL string updates.

## 4. Hypermedia Pagination with `PagedResourcesAssembler`

Spring Data commonly returns paginated results as `Page<T>`. This object holds page content, current page number, page size, total elements, and total pages. Returning `Page` or `PageImpl` directly through Jackson couples the JSON structure to a Spring Data implementation class. For hypermedia APIs, convert `Page` to `PagedModel`.

Spring Data provides `PagedResourcesAssembler<T>` for this conversion. The class name still retains the word `Resources` for API compatibility, while its `toModel` method returns `org.springframework.hateoas.PagedModel`.

Note that there are two types named `PagedModel` in two different packages. `org.springframework.hateoas.PagedModel` is the Spring HATEOAS model capable of carrying navigation links. Since Spring Data 3.3, `org.springframework.data.web.PagedModel` is also provided as a simple DTO to stabilize the serialization structure of `Page`, but that DTO does not provide hypermedia links on its own. If your goal is link-based navigation, use the Spring HATEOAS type.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;

// Place this method inside ProductController from the previous example.
@GetMapping
public PagedModel<EntityModel<Product>> all(
        @PageableDefault(size = 20, sort = "name") Pageable pageable,
        PagedResourcesAssembler<Product> pagedAssembler) {

    Page<Product> page = repository.findAll(pageable);
    return pagedAssembler.toModel(page, assembler);
}
```

When calling `toModel(page, assembler)`, Spring Data and Spring HATEOAS work together to:

1. Convert each `Product` in the page into an `EntityModel<Product>` using the provided assembler.
2. Attach `PageMetadata` containing page size, page number, total elements, and total pages.
3. Generate pagination links such as `self`, `prev`, and `next` as appropriate for the page position.
4. Use the application's `Pageable` resolver configuration to build navigation parameters consistent with the request.

Example request:

```http
GET /products?page=0&size=2&sort=name,asc
Accept: application/hal+json
```

A condensed HAL response might look like this (extra product fields omitted):

```json
{
  "_embedded": {
    "products": [
      {
        "name": "Keyboard",
        "price": 750000,
        "_links": {
          "self": { "href": "https://api.example.com/products/10" },
          "products": { "href": "https://api.example.com/products" }
        }
      },
      {
        "name": "Monitor",
        "price": 4200000,
        "_links": {
          "self": { "href": "https://api.example.com/products/11" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "https://api.example.com/products?page=0&size=2&sort=name,asc" },
    "next": { "href": "https://api.example.com/products?page=1&size=2&sort=name,asc" }
  },
  "page": {
    "size": 2,
    "totalElements": 5,
    "totalPages": 3,
    "number": 0
  }
}
```

The relation inside `_embedded` depends on the relation configuration of the representation type. If stable names are needed, use `@Relation` on the appropriate representation type to declare `itemRelation` and `collectionRelation`, then test the actual relation name in HAL.

`PagedResourcesAssembler` is typically configured by Spring Data Web so it can be injected as a controller parameter. In Spring applications not using Spring Boot auto-configuration, Spring Data web support can be enabled with `@EnableSpringDataWebSupport`. If you need to specify a base link different from the current method's URI, use the `toModel(page, assembler, link)` overload to pass an appropriate `Link`.

### Pagination and Sorting Parameters

Spring Data Web typically binds request parameters into `Pageable`:

| Parameter | Meaning |
|---|---|
| `page` | Page number, zero-based by default. |
| `size` | Requested number of items per page. |
| `sort` | Sort property and direction, e.g., `sort=name,asc`. Multiple criteria can be passed. |

`@PageableDefault` sets defaults for an endpoint. The application can also configure parameter names, default page size, and maximum page size on the resolver. Avoid allowing clients to request excessively large pages or sort arbitrarily on every entity property. Cap page sizes, define supported sort fields, and consider database indexes for frequent queries.

### Choosing `Page` vs. `Slice`

`Page<T>` provides total elements and total pages. To compute these values, queries may need an extra count query depending on the repository and query. If the UI only needs to know whether a next page exists, `Slice<T>` is often sufficient and avoids requiring total element counts.

Spring Data supports `SlicedResourcesAssembler` to convert `Slice<T>` into a `SlicedModel` with appropriate navigation links. This model focuses on whether a previous or next page exists rather than publishing total page counts like `PagedModel`. Choose the model type based on what clients actually need, especially for large datasets.

## 5. Direct Integration with Spring Data REST

Spring Data REST automatically exports Spring Data repositories as REST resources. With default configuration, clients can start from the application's root URL, read links in HAL, and discover collection resources, item resources, or search resources. This is an exporter-level HATEOAS integration without writing CRUD controllers for each repository.

To enable Spring Data REST in a Spring Boot application, add the dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-rest</artifactId>
</dependency>
```

A repository can declare its path and collection relation:

```java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;

@RepositoryRestResource(
        path = "products",
        collectionResourceRel = "products"
)
public interface ProductRepository extends JpaRepository<Product, Long> {
}
```

Spring Data REST can expose the collection at `/products` and item resources at `/products/{id}`. When a client calls the root URL, the HAL response contains links to collections. The client follows the `products` link to retrieve the list, then follows an item's `self` link to view a specific product.

Example root resource structure:

```json
{
  "_links": {
    "products": {
      "href": "https://api.example.com/products"
    },
    "profile": {
      "href": "https://api.example.com/api/alps"
    }
  }
}
```

A repository's collection resource supports pagination if the repository provides the corresponding capability. The `page`, `size`, and `sort` parameters are used to request data pages. Spring Data REST generates navigation links and page metadata in the HAL response.

### Customizing Paths and Relations

`path` determines the exported URI; `collectionResourceRel` determines the collection relation name seen by clients. These two values serve different roles. For example, `/products` is the path, whereas `products` is the link relation. For query methods, you can use `@RestResource` to customize paths and relations:

```java
import java.util.List;

import org.springframework.data.repository.query.Param;
import org.springframework.data.rest.core.annotation.RestResource;

@RepositoryRestResource(path = "products", collectionResourceRel = "products")
public interface ProductRepository extends JpaRepository<Product, Long> {

    @RestResource(path = "by-name", rel = "by-name")
    List<Product> findByNameContainingIgnoreCase(@Param("name") String name);
}
```

Query resources can be discovered from the collection's `search` link. Clients follow the `by-name` link and pass the `name` parameter according to the contract. Avoid having clients guess search URLs from Java method names.

### Relationships Between Entities

For associations such as a `Product` belonging to a `Category`, Spring Data REST can advertise association links to related resources. Clients can follow those links to read related resources and use association endpoints with the HTTP methods permitted by the exporter to update links. Default path and relation names are derived from association property names and can be customized with `@RestResource`.

Having an association link does not mean the entire related object is embedded in the response. HAL typically represents relationships as URIs in `_links`, letting clients follow links actively when they need the data. If you want to reshape the data view, consider projections.

## 6. Projections and Excerpts for Spring Data REST Representations

Repository REST exporters typically represent entities using their exposed properties. Sometimes clients only need a subset of data—for example, a product listing page only needs names and prices. Spring Data REST supports projections to define data views.

```java
import java.math.BigDecimal;

import org.springframework.data.rest.core.config.Projection;

@Projection(name = "summary", types = Product.class)
public interface ProductSummary {
    Long getId();
    String getName();
    BigDecimal getPrice();
}
```

A projection is marked with `@Projection` and declares the getters to expose. Clients can use the `projection` query parameter to request an advertised view, or you can configure an excerpt projection on a collection if you want a default summary representation. Projections should be placed in a package scanned by Spring Data REST—typically the same package as the entity or a subpackage—or registered via configuration.

Projections are part of the API contract. Adding or changing an excerpt projection after an API is released can cause clients to receive a different structure. In particular, review sensitive data carefully: a projection can expose properties that the default representation hid through serialization settings. Never include secret fields such as passwords, tokens, or private data in a projection.

## 7. Choosing Between Custom Controllers and Spring Data REST

| Criterion | Controller + Spring HATEOAS | Spring Data REST |
|---|---|---|
| Endpoint control | Define methods, status codes, and business flows yourself. | Convention-based repository export with customization hooks. |
| Link creation | Use assemblers and `linkTo` bound to controllers. | Exporter automatically creates repository, item, search, and association links. |
| Pagination | Use `Pageable` with `PagedResourcesAssembler` or `SlicedResourcesAssembler`. | Exporter generates pagination based on repository capabilities. |
| Complex business logic | Suited for multi-step workflows, state checks, and service orchestration. | Suited for convention-based CRUD and query resources. |
| Representation control | Design DTOs and relations per use case. | Use annotations, projections, excerpts, and exporter configuration. |

Both can be used within one application, provided endpoints are clearly separated. Avoid having custom controllers and Spring Data REST map the same path or expose two conflicting contracts for the same operation. If a repository only serves business controllers, disable repository export with `@RepositoryRestResource(exported = false)`.

Spring Data REST can automatically expose CRUD operations based on exported repository methods. Explicitly decide which repositories are accessible over HTTP and which methods should be hidden with `@RestResource(exported = false)`. For critical business logic, place authorization checks, invariants, and transactions in the service/domain layer rather than relying on whether a client sees a link.

## 8. Testing Repository and Hypermedia Integration

When using custom controllers, tests should verify query results, HAL structure, and pagination links together. The following example assumes test data contains more than two products:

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
    void productPageContainsItemsMetadataAndNavigationLinks() throws Exception {
        mockMvc.perform(get("/products")
                        .param("page", "0")
                        .param("size", "2")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.next.href").exists())
                .andExpect(jsonPath("$.page.size").value(2))
                .andExpect(jsonPath("$._embedded.products").isArray());
    }
}
```

The relation name inside `_embedded` must match the actual configuration of the representation type. If using custom relations, update JSONPath assertions to match the published contract. For stable tests, prepare data via fixtures or repository test setup; do not depend on leftover data in the environment.

With Spring Data REST, testing from the root URL verifies repository discoverability:

```java
mockMvc.perform(get("/").accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.products.href").exists());
```

Then test collection resources, item resources, and search resources by following link relations. If the API allows updating associations or CRUD operations, test both advertised HTTP methods and cases rejected due to permissions or business state.

Questions an integration test suite should answer:

- Can a client start from the entry point and discover collections without assembling URLs?
- Does each item have a `self` link pointing to the right resource?
- Do first, middle, last, and empty pages have proper navigation links?
- Do `page`, `size`, and `sort` in the next link honor the resolver configuration?
- Are collection, query, and association relation names stable?
- Do projections expose only permitted data?
- Which CRUD operations are exposed, and does the server enforce authentication/authorization accordingly?

## 9. Common Integration Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Returning `PageImpl` directly from a controller | JSON depends on a Spring Data implementation class, making contracts hard to keep stable. | Convert to `PagedModel` using `PagedResourcesAssembler`. |
| Building pagination URLs via string concatenation | Links can break when base paths or `Pageable` parameter settings change. | Use an assembler to build links from the request and resolver. |
| Returning raw entities without an assembler | Endpoints may produce inconsistent relations or omit `self`. | Use a shared `RepresentationModelAssembler` for the resource type. |
| Confusing `org.springframework.data.web.PagedModel` with `org.springframework.hateoas.PagedModel` | May return page metadata without hypermedia links. | Pick the right type for your goal; use HATEOAS `PagedModel` for navigation. |
| Assuming Spring Data REST only creates read endpoints | Repositories may expose create, update, and delete operations based on configuration and exported methods. | Review and restrict exported repositories and methods. |
| Using projections without reviewing sensitive data | Fields hidden in the default representation may reappear. | Review each projection as part of the public contract. |
| Computing total pages for large queries when clients do not need them | Can trigger expensive count queries. | Consider `Slice` and `SlicedResourcesAssembler`. |
| Treating hidden links as access control | Clients can still call known or previously saved URIs. | Enforce permissions and state checks on the server for every request. |

## 10. Recommended Integration Workflow

When bringing a repository into a hypermedia API, follow this sequence:

1. Choose the API publishing model: custom controllers or Spring Data REST.
2. Identify the repository data to return and whether results are `Page`, `Slice`, or a single entity.
3. Define link relations by business semantics and choose a `RepresentationModelAssembler` per resource type if using controllers.
4. For pagination, accept `Pageable` from requests and convert results with `PagedResourcesAssembler`; use `SlicedResourcesAssembler` when total element counts are unnecessary.
5. With Spring Data REST, intentionally configure paths, collection relations, query relations, associations, and projections.
6. Review exported repository methods, authentication, authorization, and business invariants.
7. Test entry points, media types, relations, pagination metadata, and data states.

Spring Data handles querying and pagination; Spring HATEOAS shapes how clients discover and navigate results. When the two are connected via assemblers or the Spring Data REST exporter, APIs can deliver data alongside links reflecting current capabilities while retaining contract control at the application layer.

## References

- [Spring Data Commons – Web support and hypermedia for Page/Slice](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html)
- [Spring Data Commons – PagedResourcesAssembler API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html)
- [Spring Data REST – Repository resources](https://docs.spring.io/spring-data/rest/reference/repository-resources.html)
- [Spring Data REST – Projections and excerpts](https://docs.spring.io/spring-data/rest/reference/projections-excerpts.html)
- [Spring Data REST – Configuring REST URL paths and relations](https://docs.spring.io/spring-data/rest/reference/customizing/configuring-the-rest-url-path.html)
