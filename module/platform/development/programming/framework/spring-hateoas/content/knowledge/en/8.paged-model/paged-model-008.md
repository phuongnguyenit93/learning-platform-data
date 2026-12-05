# Serializing PagedModel

`PagedModel<T>` is Spring HATEOAS's representation type for a collection with pagination metadata and hypermedia links. When serialized to HAL JSON, a paginated response typically has three main parts: embedded elements in `_embedded`, navigation links in `_links`, and page info in `page`.

The key distinction is that Spring Data's `Page<T>` describes the server-side query result, whereas `PagedModel<T>` describes the HTTP representation received by the client. `PagedResourcesAssembler` handles converting from `Page<T>` to `PagedModel` and generating pagination links; Spring HATEOAS along with message converters are responsible for serializing the model according to the negotiated media type.

## From Page to PagedModel

`Page<T>` is typically returned by a repository when querying with `Pageable`. It holds the current page's content and metadata such as element count, total elements, total pages, and current page number. This is an object for server-side data processing.

`PagedModel<T>` is a representation model that can hold element models, `PageMetadata`, and links. It provides the information clients need to understand which page of the collection they are on and navigate to other pages. Clients do not need to know about repositories, SQL queries, or how the server computes offsets.

| Type | Purpose | Where typically used |
| --- | --- | --- |
| `Page<T>` | Paginated query result, containing content and page metadata | Repository and service |
| `Pageable` | Describes requested page, size, and sorting | Controller/service input parameter |
| `PagedModel<T>` | Hypermedia representation for a paginated collection | Controller and HTTP response |
| `PagedModel.PageMetadata` | Page metadata exposed to the client | Inside `PagedModel` |
| `PagedResourcesAssembler<T>` | Converts `Page<T>` into `PagedModel` and builds pagination links | Controller or presentation layer |

With Spring Data, `Page<T>` usually needs to know total elements to calculate `totalPages`; depending on the repository and query, this may trigger an extra count query. If the application does not need total page count, consider a `Slice`-style model or cursor pagination and design appropriate representations/links rather than exposing fake totals the server does not have.

## HAL JSON structure when serialized

With the `application/hal+json` media type, a paginated representation typically has the following structure:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": 42,
        "status": "PENDING",
        "total": 125000,
        "_links": {
          "self": {
            "href": "https://api.example.com/orders/42"
          }
        }
      },
      {
        "id": 43,
        "status": "PAID",
        "total": 89000,
        "_links": {
          "self": {
            "href": "https://api.example.com/orders/43"
          }
        }
      }
    ]
  },
  "_links": {
    "first": {
      "href": "https://api.example.com/orders?page=0&size=20"
    },
    "self": {
      "href": "https://api.example.com/orders?page=0&size=20"
    },
    "next": {
      "href": "https://api.example.com/orders?page=1&size=20"
    },
    "last": {
      "href": "https://api.example.com/orders?page=2&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 45,
    "totalPages": 3,
    "number": 0
  }
}
```

Meaning of each part:

- `_embedded.orders` holds the elements of the current page. Each element can be an `EntityModel` with its own data and links.
- `_links` at the outer level describes the current collection/page and pages that can be navigated to.
- `page` holds pagination metadata. `size` is the page size, `totalElements` is the total element count, `totalPages` is the total page count, and `number` is the current page index, typically starting from `0`.

`prev` or `next` links only appear when a corresponding page exists to navigate to. For example, the first page has no `prev`; the last page has no `next`. `first` and `last` links also depend on whether the first and last pages can be determined. Clients should check for relation existence rather than assuming every response has all links.

The name `orders` inside `_embedded` depends on the relation provider and the application's relation configuration. You can explicitly declare item and collection names using `@Relation` on the representation type:

```java
import java.math.BigDecimal;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderRepresentation(
    Long id,
    String status,
    BigDecimal total
) {}
```

When using `EntityModel<OrderRepresentation>` inside `PagedModel`, the collection relation is used as the embedded key name. Keep the relation stable since clients may rely on it to locate the list of elements inside `_embedded`.

## Building element representations

Each element should be mapped to its own model, typically via a `RepresentationModelAssembler`. The assembler builds the content and `self` link for each order, reusing `OrderRepresentation` defined above:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        OrderRepresentation body = new OrderRepresentation(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );

        return EntityModel.of(body,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel());
    }
}
```

`Order` and `OrderController` are types belonging to the illustrative application. The assembler controls exposed data and each element's links. `PagedResourcesAssembler` invokes this assembler for page content when building the paginated representation.

## Serializing with PagedResourcesAssembler in a controller

The controller receives `Pageable`, queries `Page<Order>`, and converts the page into `PagedModel`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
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

    @GetMapping(produces = "application/hal+json")
    PagedModel<EntityModel<OrderRepresentation>> all(
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> page = repository.findAll(pageable);
        return pagedAssembler.toModel(page, assembler);
    }

    @GetMapping("/{id}")
    EntityModel<OrderRepresentation> one(@PathVariable Long id) {
        Order order = repository.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));
        return assembler.toModel(order);
    }
}
```

The example assumes `OrderRepository` supports `findAll(Pageable)` and `OrderModelAssembler` implements `RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>>`. `PagedResourcesAssembler.toModel(page, assembler)` performs two key tasks: mapping each element using the assembler and creating metadata plus pagination links for `PagedModel`.

Clients can call `/orders?page=0&size=20&sort=createdAt,desc`. `Pageable` captures page, size, and sort parameters; the response is returned as HAL JSON as specified by `produces`. In a Spring Boot setup with Spring Data web support, the resolver converts query parameters into `Pageable`. In non-Boot setups, enable the appropriate Spring Data web configuration to get resolvers for `Pageable` and `PagedResourcesAssembler`.

There is no need to build JSON strings manually, add `page` manually, or compute `next` links manually. Return `PagedModel` from the controller and let Spring HATEOAS's hypermedia converters serialize the model.

## Media type and serializer configuration

Hypermedia serialization depends on media types and the Jackson modules provided by Spring HATEOAS. In Spring Boot applications, `spring-boot-starter-hateoas` is the standard way to integrate Spring HATEOAS with Spring MVC and configure HAL support. Requests can ask for HAL using a header:

```http
GET /orders?page=0&size=20 HTTP/1.1
Accept: application/hal+json
```

The corresponding response should have `Content-Type: application/hal+json`. The `Accept` header expresses the format the client wants; `Content-Type` indicates the actual response format. If the endpoint declares `produces = "application/hal+json"`, Spring MVC can use that information during content negotiation.

In applications without Spring Boot, HAL hypermedia support can be enabled via configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;

@Configuration
@EnableHypermediaSupport(type = EnableHypermediaSupport.HypermediaType.HAL)
class HypermediaConfiguration {
}
```

If serializing manually outside Spring MVC's flow, do not create an empty `new ObjectMapper()` and expect it to understand `PagedModel`, `_links`, and `_embedded` automatically. Use an `ObjectMapper` configured with the application's hypermedia modules. In standard controllers, returning the model so message converters handle serialization keeps configuration more consistent.

## Pagination metadata and links

`PagedModel.PageMetadata` provides selected page information to expose. The fields have the following meanings:

| JSON Field | Meaning | Example |
| --- | --- | --- |
| `size` | Requested/applied page size | `20` |
| `totalElements` | Total number of elements matching the query criteria | `45` |
| `totalPages` | Total number of pages for the page size | `3` |
| `number` | Current page index, starting from `0` | `0` |

Navigation links typically include:

- `first`: return to the first page.
- `prev`: go to the previous page if the current page is greater than the first page.
- `self`: revisit the current page with matching filters, sorting, and page parameters.
- `next`: go to the next page if more data remains.
- `last`: go to the last page when total pages are determined.

Links are a more reliable navigation source than having clients build URLs themselves. The server can change query parameter names, pagination mechanisms, or route structures while preserving relations and updating `href` accordingly. If cursor pagination is used, link URIs can carry a cursor instead of `page`; clients still follow `next` or `prev` relations.

## Testing PagedModel responses

Tests should go through HTTP to verify both model creation and serialization. Example with MockMvc:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$.page.size").value(20))
    .andExpect(jsonPath("$.page.number").value(0))
    .andExpect(jsonPath("$._links.self.href").exists());
```

Depending on fixture data, you can also assert `totalElements`, `totalPages`, the `next` link on the first page, and the `prev` link on subsequent pages. For the last page, verify `next` is no longer present. Also check whether `self` and `next` links preserve required filter/sort parameters.

Do not depend on JSON property order. Assert via JSON paths and relation semantics. If the embedded relation is `orders`, tests must match the relation configuration advertised by the application; when renaming a relation, treat it as a contract change and update clients/tests intentionally.

## Common mistakes when serializing PagedModel

- **Returning `Page<T>` directly:** the response can leak Spring Data's internal structure and lack expected hypermedia links. Convert to `PagedModel` when the API contract requires a hypermedia representation.
- **Serializing manually with a blank ObjectMapper:** missing hypermedia modules can cause `_links`, `_embedded`, or metadata to be represented improperly. Use Spring HATEOAS's configured Jackson setup.
- **Choosing the wrong media type:** client asks for HAL but server returns plain JSON or fails content negotiation. Check `Accept`, `produces`, and `Content-Type`.
- **Missing relation for embedded items:** `_embedded` gets an unsuitable or unstable default name. Define relations explicitly and test responses.
- **Manually concatenating pagination links:** easily drops filters, sorting, or context paths. Use `PagedResourcesAssembler` or an appropriate URI builder mechanism.
- **Confusing page index:** `number` usually starts at `0`; UIs can display 1-based ordinal numbers, but do not alter the API's metadata semantics.
- **Advertising unnecessary total counts:** count queries can be expensive on large datasets. Choose `Page`, `Slice`, or cursor pagination according to real needs.

Serializing `PagedModel` properly lets clients receive current page data, understand metadata, and discover subsequent pages via hypermedia. When using `PagedResourcesAssembler`, stable relations, proper media types, and HTTP response tests, Spring HATEOAS keeps the pagination contract clear even when querying strategies or internal server structures evolve.
