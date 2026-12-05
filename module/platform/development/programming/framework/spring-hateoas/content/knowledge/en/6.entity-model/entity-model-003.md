# Content and Links

`EntityModel<T>` is a Spring HATEOAS representation type used to combine a content object with hypermedia links. The content describes the resource's data; the links describe what the current resource is related to and what next steps the client can discover.

For example, a product management API might return product information along with a self link, a link to the product collection, and a publish link if the product is in draft status. Clients read the data to display the product while relying on link relations to discover available actions. Clients do not need to construct URIs from IDs or infer endpoints from status names.

In Spring HATEOAS, `EntityModel` is typically used when you already have a DTO or representation object and want to wrap it together with links. If you want the representation class itself to carry links, you can extend `RepresentationModel`. This lesson focuses on how to organize content and links in `EntityModel`, how to create links from controller mappings, how to emit links based on state, and how to test HAL representations.

After this lesson, you will be able to:

- Explain the role of `EntityModel<T>` in Spring HATEOAS.
- Distinguish resource content from hypermedia links.
- Create an `EntityModel` using `EntityModel.of(...)` and attach links using `add(...)`.
- Use `linkTo(...)` and `methodOn(...)` to generate URIs from controller mappings.
- Choose appropriate relations for self, collection, and business-action links.
- Emit conditional links based on state or permissions.
- Test the content, relations, hrefs, and media type of a HAL response.

## 1. EntityModel combines content and links

In a typical API, a controller might return a DTO:

~~~java
public record ProductRepresentation(
    UUID id,
    String name,
    BigDecimal price,
    String status
) {}
~~~

This DTO describes the product data. If the client only receives plain JSON, the client may need to know URI construction rules in advance to read details, open reviews, or perform a publish operation.

`EntityModel<T>` wraps the DTO together with links:

~~~java
EntityModel<ProductRepresentation> model =
    EntityModel.of(productRepresentation);
~~~

After adding links, the model carries both data and navigability:

~~~java
model.add(selfLink);
model.add(collectionLink);
model.add(publishLink);
~~~

An illustrative HAL response might look like this:

~~~json
{
  "id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
  "name": "Mechanical Keyboard",
  "price": 1850000,
  "status": "DRAFT",
  "_links": {
    "self": {
      "href": "https://api.example.com/products/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
    },
    "products": {
      "href": "https://api.example.com/products"
    },
    "publish": {
      "href": "https://api.example.com/products/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa/publication"
    }
  }
}
~~~

In HAL, data properties sit at the representation level, while links reside inside `_links`. The relation is the semantic name of the link, such as `self`, `products`, or `publish`; href is the target URI.

### 1.1. EntityModel is not a JPA entity

The name `EntityModel` can easily cause beginners to confuse it with a JPA entity. The two concepts serve different purposes:

| Concept | Role |
|---|---|
| JPA entity | Object model mapped to stored data |
| DTO / representation | Data selected to be exposed via the API |
| `EntityModel<T>` | Wraps a representation object along with hypermedia links |

The type parameter `T` should usually be a DTO or a controlled API data type. Do not pass a JPA entity directly into `EntityModel` by default, as doing so can expose internal fields, persistence relationships, or data structures unsuitable for the API contract.

Example:

~~~java
ProductRepresentation content = new ProductRepresentation(
    product.getId(),
    product.getName(),
    product.getPrice(),
    product.getStatus().name()
);

EntityModel<ProductRepresentation> model = EntityModel.of(content);
~~~

This approach cleanly separates converting domain data into a public representation from attaching links.

### 1.2. When to use EntityModel vs. RepresentationModel?

Two common approaches:

- Use `EntityModel<T>` when you already have a DTO or content object and want to wrap it with links.
- Extend `RepresentationModel<T>` when the representation class itself needs to declare its data structure and links.

Example of a self-extending representation class:

~~~java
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
~~~

With `EntityModel<ProductRepresentation>`, Spring HATEOAS manages the wrapper and link collection. With `ProductModel`, an application-defined representation class inherits the ability to hold links. Choose the approach that fits your DTO structure and project conventions; there is no need to create a subclass just to add a few simple links.

## 2. Creating EntityModel and adding links

Spring HATEOAS provides factory methods to create `EntityModel`. The most common one is `EntityModel.of(...)`.

### 2.1. Creating a model with content only

~~~java
ProductRepresentation content = new ProductRepresentation(
    id,
    "Mechanical Keyboard",
    new BigDecimal("1850000"),
    "DRAFT"
);

EntityModel<ProductRepresentation> model = EntityModel.of(content);
~~~

At this point, the model contains content but no links yet. You can add links after creating the model or pass links directly in the `of` call.

### 2.2. Creating a model with multiple links

~~~java
EntityModel<ProductRepresentation> model = EntityModel.of(
    content,
    selfLink,
    collectionLink
);
~~~

The factory method accepts the content and initial links. Afterward, you can add links conditionally:

~~~java
if (product.canBePublished()) {
    model.add(publishLink);
}
~~~

`add(...)` returns the model itself so calls can be chained. For example:

~~~java
EntityModel<ProductRepresentation> model = EntityModel.of(content)
    .add(selfLink)
    .add(collectionLink);
~~~

If you have a pre-built group of links, you can add them using overloads that accept multiple links or a collection of links. What matters is that each relation has a clear meaning appropriate for the resource being represented.

### 2.3. Manually created links

You can create a link from a known URI:

~~~java
Link selfLink = Link.of(
    "https://api.example.com/products/42",
    "self"
);
~~~

This is useful when the URI comes from an external source or is not managed by a Spring MVC mapping. However, if the endpoint belongs to a controller in the application itself, prefer creating links from mappings to avoid repeating paths in source code.

### 2.4. Creating links from mappings using linkTo and methodOn

Spring HATEOAS provides `WebMvcLinkBuilder` with two commonly used methods:

- `linkTo(...)` determines the URI based on a controller's mapping.
- `methodOn(...)` describes the controller method and arguments so Spring HATEOAS can build the corresponding URI.

For example, creating a self link for a product:

~~~java
Link selfLink = linkTo(
    methodOn(ProductController.class).one(product.getId())
).withSelfRel();
~~~

Creating a link to the collection:

~~~java
Link productsLink = linkTo(
    methodOn(ProductController.class).all()
).withRel("products");
~~~

Creating a link to the publish operation:

~~~java
Link publishLink = linkTo(
    methodOn(ProductController.class).publish(product.getId())
).withRel("publish");
~~~

The `methodOn` call does not execute the controller's business logic. It creates a proxy invocation so Spring HATEOAS can determine the mapping and arguments needed when constructing the URI.

This is especially useful when controllers have path variables, context paths, or nested mappings. When a mapping changes, links generated from the new mapping update accordingly, provided the method and parameter bindings still correspond.

## 3. Designing link relations

A link is not just a URL. The relation (rel) describes the role of the link relative to the current resource. Clients should rely on the relation to understand what a link means and use href as the target URI.

### 3.1. Self link

The `self` relation points to the current resource being represented. Spring HATEOAS provides the `withSelfRel()` helper:

~~~java
Link self = linkTo(
    methodOn(ProductController.class).one(id)
).withSelfRel();
~~~

A self link lets clients know the canonical URI to re-access the representation. It also spares clients from having to build URIs from IDs.

### 3.2. Collection link

A member typically has a link back to the collection that contains it:

~~~java
Link collection = linkTo(
    methodOn(ProductController.class).all()
).withRel(IanaLinkRelations.COLLECTION);
~~~

Standard relations should be preferred when their meaning fits. Spring HATEOAS provides `IanaLinkRelations` for a number of standardized relations, such as `SELF`, `COLLECTION`, `NEXT`, `PREV`, `FIRST`, and `LAST`.

### 3.3. Custom relations

Domain-specific operations can use custom relations:

- `publish`: publish a product.
- `archive`: archive a product.
- `reviews`: view reviews.
- `approve`: approve a request.
- `cancel`: cancel a transaction or booking.

Example:

~~~java
Link publish = linkTo(
    methodOn(ProductController.class).publish(id)
).withRel("publish");
~~~

Custom relation names must have stable semantics. If the API is consumed by multiple independent clients, document the relations; for public contracts, you can use URI relations or CURIEs to avoid naming collisions and provide a place to look up semantics.

Do not change the meaning of a published relation. If `publish` means transitioning a product from DRAFT to PUBLISHED, do not reuse that relation for a product deletion action.

### 3.4. Multiple links with the same relation

A resource may have multiple links sharing the same relation, such as multiple related documents or multiple navigation options. When serialized, the hypermedia format may represent that relation as an array of links. Clients need to handle both single links and multiple links if the contract allows it.

Do not depend on the ordering of links unless the format or contract explicitly specifies it. Every link should have a valid URI and share the same relation semantics.

## 4. Building EntityModel with an assembler

When a resource is returned from multiple endpoints, building content and links should be centralized to prevent each controller from emitting a different structure. `RepresentationModelAssembler` is the right mechanism for this.

Suppose a product management application has a domain class `Product`, `ProductService`, and DTO:

~~~java
public record ProductRepresentation(
    UUID id,
    String name,
    BigDecimal price,
    String status
) {}
~~~

The assembler creates content and links:

~~~java
@Component
public class ProductModelAssembler
        implements RepresentationModelAssembler<Product, EntityModel<ProductRepresentation>> {

    @Override
    public EntityModel<ProductRepresentation> toModel(Product product) {
        UUID id = product.getId();

        ProductRepresentation content = new ProductRepresentation(
            id,
            product.getName(),
            product.getPrice(),
            product.getStatus().name()
        );

        EntityModel<ProductRepresentation> model = EntityModel.of(
            content,
            linkTo(methodOn(ProductController.class).one(id)).withSelfRel(),
            linkTo(methodOn(ProductController.class).all())
                .withRel(IanaLinkRelations.COLLECTION)
        );

        if (product.canBePublished()) {
            model.add(
                linkTo(methodOn(ProductController.class).publish(id))
                    .withRel("publish")
            );
        }

        return model;
    }
}
~~~

The assembler is responsible for:

1. Converting domain data into a public DTO.
2. Creating the self link for the member.
3. Creating the link to the collection.
4. Adding business action links when conditions are met.

Because the logic is centralized, every endpoint using the assembler can return the same representation structure and relation semantics.

### 4.1. Integrating the assembler into a controller

The controller returns `EntityModel<ProductRepresentation>` instead of a plain DTO:

~~~java
@RestController
@RequestMapping("/products")
public class ProductController {

    private final ProductService service;
    private final ProductModelAssembler assembler;

    public ProductController(
            ProductService service,
            ProductModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping
    public CollectionModel<EntityModel<ProductRepresentation>> all() {
        return assembler.toCollectionModel(service.findAll())
            .add(linkTo(methodOn(ProductController.class).all()).withSelfRel());
    }

    @GetMapping("/{id}")
    public EntityModel<ProductRepresentation> one(@PathVariable UUID id) {
        return assembler.toModel(service.getRequired(id));
    }

    @PostMapping("/{id}/publication")
    public ResponseEntity<Void> publish(@PathVariable UUID id) {
        service.publish(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

Key imports for the example:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
~~~

The `Product` and `ProductService` types are domain components of the illustrative application. In a real project, replace them with your corresponding models and services. The `publish` method needs to check business conditions and access permissions in the service or domain layer.

## 5. Links based on state and permissions

A key advantage of hypermedia is that links can vary according to the current state of the resource. For example:

| Product status | Links that may appear |
|---|---|
| DRAFT | self, collection, publish |
| PUBLISHED | self, collection, reviews, archive |
| ARCHIVED | self, collection |

This is an illustrative contract. Actual actions depend on the application's business rules.

### 5.1. Creating links based on business state

The assembler can check state before adding a link:

~~~java
if (product.canBePublished()) {
    model.add(
        linkTo(methodOn(ProductController.class).publish(id))
            .withRel("publish")
    );
}

if (product.isPublished()) {
    model.add(
        linkTo(methodOn(ProductController.class).reviews(id))
            .withRel("reviews")
    );
}
~~~

While the product is still a draft, clients can discover the publish action. After publishing, the publish link disappears and the reviews link can appear.

Link creation conditions should rely on clearly named domain rules such as `canBePublished()`, rather than scattering repeated status comparisons across the assembler. This makes business rules easier to read and test.

### 5.2. Creating links based on user permissions

Capabilities can also depend on the user calling the API. For example, an administrator might see an archive link, whereas a regular reader sees only self and reviews.

You can pass a permissions or policy object into the assembler:

~~~java
if (permissions.canArchive(product)) {
    model.add(
        linkTo(methodOn(ProductController.class).archive(id))
            .withRel("archive")
    );
}
~~~

This example assumes `permissions` is supplied by the application layer. Do not let the assembler reach arbitrarily into the security context or run complex business queries. Pass the required information explicitly or use a dedicated service/policy.

### 5.3. Links do not replace authorization checks

A link only describes capabilities advertised in the representation at the time the server generates the response. It is not an authorization token. Clients might cache an old href or send a request directly without reading links.

Therefore, the endpoint executing the action must still verify:

- Does the user have permission to perform the operation?
- Is the resource still in a state that allows it?
- Are other business conditions satisfied?
- Is the request valid and equipped with all required data?

If conditions no longer hold, the server must return an appropriate HTTP error. Omitting a link helps clients avoid displaying unavailable actions, while server-side validation protects the resource.

## 6. Reading and transforming EntityModel content

`EntityModel` provides methods to access content and links. This is useful in components that process representations or in tests.

Example:

~~~java
EntityModel<ProductRepresentation> model = assembler.toModel(product);

ProductRepresentation content = model.getContent();
Iterable<Link> links = model.getLinks();

boolean hasPublish = model.hasLink("publish");
Optional<Link> self = model.getLink("self");
~~~

With explicit type declarations, `Link` is imported from `org.springframework.hateoas`; `Optional` belongs to `java.util`, and `Iterable` belongs to `java.lang`.

Common operations:

| API | Meaning |
|---|---|
| `EntityModel.of(content)` | Creates a model from content |
| `EntityModel.of(content, links...)` | Creates a model with content and initial links |
| `model.add(link)` | Adds a link |
| `model.getContent()` | Gets the content |
| `model.getLinks()` | Gets the link collection |
| `model.getLink(rel)` | Looks up a link by relation, returning an Optional |
| `model.hasLink(rel)` | Checks whether a relation exists |
| `model.getRequiredLink(rel)` | Gets a required link; throws an error if missing |

When retrieving an optional link, handle the case where the relation is absent:

~~~java
model.getLink("publish")
    .ifPresent(link -> logger.info("Publish URI: {}", link.getHref()));
~~~

Do not assume every model has a `publish` link, as this link may appear only in the DRAFT state or for users with the corresponding permission.

### 6.1. Transforming content with mapContent

If you need to change the content type while keeping the existing links, `EntityModel` provides `mapContent(...)`:

~~~java
EntityModel<ProductSummary> summary = model.mapContent(content ->
    new ProductSummary(content.id(), content.name())
);
~~~

The result is a new `EntityModel<ProductSummary>` containing the transformed content and the links from the original model. This is useful when creating a condensed representation while preserving navigation.

Keeping existing links only makes sense when those links remain meaningful for the new representation. If the condensed content no longer supports a certain action or the user has different permissions, rebuild the link set rather than keeping them mechanically.

## 7. Serializing EntityModel to HAL

Spring HATEOAS integrates with Spring Web to serialize hypermedia models. When a client requests HAL:

~~~http
GET /products/42 HTTP/1.1
Accept: application/hal+json
~~~

The controller returns `EntityModel<ProductRepresentation>`; Spring can serialize it to HAL JSON. Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": "42",
  "name": "Mechanical Keyboard",
  "price": 1850000,
  "status": "DRAFT",
  "_links": {
    "self": {
      "href": "https://api.example.com/products/42"
    },
    "collection": {
      "href": "https://api.example.com/products"
    },
    "publish": {
      "href": "https://api.example.com/products/42/publication"
    }
  }
}
~~~

Distinguish the two parts:

- Content is the data describing the product.
- `_links` are the links with semantic relations.

A HAL client should look up the relation it needs and then follow href. It should not parse URI strings to guess IDs or routing rules.

The Spring Boot HATEOAS starter provides common built-in configuration for HAL. If the API does not return the expected media type, check the application's dependencies, content negotiation, and message converter configuration.

## 8. Testing content and links with MockMvc

Testing an endpoint that returns `EntityModel` should verify both content and links. For example, for a product in the DRAFT state, the response must include the publish link:

~~~java
@WebMvcTest(ProductController.class)
@Import(ProductModelAssembler.class)
class ProductControllerTest {

    @Autowired
    MockMvc mvc;

    @MockBean
    ProductService service;

    @Test
    void returnsProductContentAndPublishLinkForDraft() throws Exception {
        UUID id = UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        given(service.getRequired(id)).willReturn(draftProduct(id));

        mvc.perform(get("/products/{id}", id)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.id").value(id.toString()))
            .andExpect(jsonPath("$.name").value("Mechanical Keyboard"))
            .andExpect(jsonPath("$._links.self.href")
                .value(endsWith("/products/" + id)))
            .andExpect(jsonPath("$._links.publish.href").exists());
    }
}
~~~

For an already published product, verify that the publish link does not appear:

~~~java
.andExpect(jsonPath("$._links.publish").doesNotExist());
~~~

Common imports used in tests:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.endsWith;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
~~~

In the example, `draftProduct(id)` is a fixture defined by the test suite. Beyond the test above, you should verify:

- The self link is generated properly when the mapping has path variables.
- The collection link has the right relation and points to the collection.
- Business links appear or disappear based on state.
- Links are emitted accurately based on user permissions.
- Content negotiation returns the appropriate media type.
- Action requests are still rejected if the state or permissions are no longer valid.
- Public links have the correct host, scheme, and context path when running behind a proxy or gateway.

MockMvc tests the integration between Spring MVC, the assembler, and response serialization in the test environment. If the API is deployed behind a gateway or reverse proxy, integration tests are needed to confirm the external URIs seen by clients.

## 9. Common mistakes when using EntityModel

| Mistake | Consequence | How to handle |
|---|---|---|
| Confusing EntityModel with JPA entity | Exposes persistence structure in the API | Use a DTO as content |
| Returning only content without links | Clients must construct URIs themselves | Add self and required relation links |
| Creating URIs with repeated strings | Links easily drift when mappings change | Use linkTo and methodOn |
| Using unclear relation names | Clients do not know what the link does | Define stable relations |
| Always emitting every link | Clients see unavailable operations | Create links based on state and permissions |
| Assuming having a link means permission is granted | Direct requests can bypass client assumptions | Validate permissions and business rules on the server |
| Keeping links after changing content without review | Links may no longer fit the new representation | Re-evaluate links during mapContent or DTO conversion |
| Testing only data fields | Relation or href errors go undetected | Test content, links, and media type |

## 10. Workflow for building EntityModel

When adding `EntityModel` for a resource, you can follow this sequence:

1. Identify which data is permitted to be exposed through the API.
2. Create a dedicated DTO or representation for that data.
3. Create `EntityModel.of(content)` or `EntityModel.of(content, links...)`.
4. Build the self link from the controller mapping.
5. Add collection links or links to related resources.
6. Add action links based on state and permissions.
7. Return the model from the controller and configure the appropriate hypermedia media type.
8. Test content, relations, hrefs, conditional links, and cases where links are absent.
9. Ensure the endpoint still verifies permissions and business rules upon receiving a request.

## 11. Conclusion

`EntityModel<T>` combines a content object with hypermedia links within a single representation. The content describes the resource's public data; the links provide a way for clients to discover related resources and next actions. Spring HATEOAS supports creating models with `EntityModel.of(...)`, adding links with `add(...)`, and building URIs from mappings via `linkTo(...)` and `methodOn(...)`.

By using DTOs as content, defining clear relations, and emitting links based on state or permissions, an API enables clients to navigate along a stable hypermedia contract. Assemblers centralize representation creation, HAL provides a widely used exchange format, and MockMvc helps verify both data and links. The server must still check permissions and business conditions on every operation.
