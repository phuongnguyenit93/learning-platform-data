# Custom Repository Endpoints

Spring Data REST automatically publishes repositories as REST resources: collection resources, item resources, and query methods exposed under `search`. However, there are cases where an endpoint needs to combine multiple queries, apply business rules, post-process results, or return a custom representation. When that endpoint belongs to the URI space of a published repository, Spring Data REST provides `@RepositoryRestController` to write custom handlers while still using Spring Data REST's base path, message converters, exception handling, and CORS configuration.

A custom repository endpoint typically has three parts: a repository or repository fragment performing the query, a controller receiving and coordinating the HTTP request, and a Spring HATEOAS model/assembler creating the representation with links. The controller returns `EntityModel`, `CollectionModel`, or `PagedModel` so clients can continue discovering the API via hypermedia.

## When Do You Need a Custom Repository Endpoint?

Not every new query requires a custom controller. Spring Data REST can automatically publish repository query methods under the `search` resource. For example:

```java
@RepositoryRestResource(path = "orders")
public interface OrderRepository extends JpaRepository<Order, UUID> {

    Page<Order> findByStatus(OrderStatus status, Pageable pageable);
}
```

The query method can be published under `/orders/search/findByStatus`. Clients can discover query resources through the collection's `search` link.

A custom controller is a better fit when you need an endpoint with its own HTTP contract, such as:

- Combining multiple business conditions without exposing internal query method structure.
- Querying data and then grouping, computing, or post-processing before returning a response.
- Returning a composite DTO aggregated from multiple aggregates or repositories.
- Building a custom response with pagination metadata, custom links, or affordances.
- Maintaining a compatible URI while the query implementation evolves.

For example, an order management system needs an `/orders/search/overdue` endpoint returning overdue orders with only the fields needed by the operations dashboard, plus links to the original order resources. This is a custom search endpoint within `OrderRepository`'s URI space.

## Distinguishing Query Methods, Repository Fragments, and Custom Controllers

These mechanisms are often used together, yet they solve different layers of the problem:

| Mechanism | Responsibility | Creates an HTTP Endpoint? |
|---|---|---|
| Repository query method | Declares a query by naming convention or `@Query` | Can be auto-published by Spring Data REST under `search` |
| Repository fragment | Encapsulates custom query logic or data operations | Does not create an HTTP endpoint by itself |
| `@RepositoryRestController` | Defines an HTTP handler inside Spring Data REST's URI space | Yes |
| `@BasePathAwareController` | Defines a custom endpoint under the base path, not necessarily tied to a repository resource | Yes |

If a simple query and default representation suffice, a query method takes less code. If the query logic is complex, a repository fragment keeps that logic in the persistence layer. If a custom HTTP contract is needed, a controller ties those pieces together and defines the response.

## What is @RepositoryRestController?

`@RepositoryRestController` marks a Spring MVC controller handled by Spring Data REST. This controller is served under the base path configured in `RepositoryRestConfiguration`, just like other repository endpoints. For example, if the base path is `/api`, the mapping `/orders/search/overdue` becomes `/api/orders/search/overdue`.

Unlike a standard `@RestController`, `@RepositoryRestController` places the handler into Spring Data REST's request-mapping infrastructure. As a result, the handler can use the same message converter, exception handling, and CORS configuration as repositories. With a regular `@Controller` or `@RestController`, the endpoint belongs to the application's general Spring MVC scope, outside some Spring Data REST-specific integrations.

Example declaring the base path in Spring Boot:

```yaml
spring:
  data:
    rest:
      base-path: /api
```

Do not add `/api` to `@GetMapping` when using `@RepositoryRestController`; the base path is prepended automatically. Repeating the prefix produces an invalid double-prefixed URI such as `/api/api/orders/...`.

## Creating a Query Method for a Custom Endpoint

Suppose `Order` has `dueDate`, `status`, and `customerId`. The repository needs to return orders due before a given date:

```java
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;
import org.springframework.data.rest.core.annotation.RestResource;

@RepositoryRestResource(path = "orders")
public interface OrderRepository extends JpaRepository<Order, UUID> {

    @RestResource(exported = false)
    Page<Order> findByDueDateBeforeAndStatus(
            LocalDate dueDate,
            OrderStatus status,
            Pageable pageable
    );
}
```

`@RestResource(exported = false)` prevents Spring Data REST from publishing this query method as a standalone search resource. The controller can still call it via the `OrderRepository` bean. This is useful when you want to expose an endpoint with a cleaner name and parameters than the raw query method name.

If the query method requires logic that cannot be expressed cleanly via query derivation, you can move the query logic into a repository fragment:

```java
import java.time.LocalDate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface OrderSearchRepository {

    Page<Order> findOverdue(
            LocalDate dueDate,
            OrderStatus status,
            Pageable pageable
    );
}
```

With the fragment approach, the main repository is declared as shown below instead of an interface using only derived queries as in the previous example:

```java
@RepositoryRestResource(path = "orders")
public interface OrderRepository extends
        JpaRepository<Order, UUID>, OrderSearchRepository {
}
```

The fragment implementation can use `EntityManager`, the Criteria API, or other repositories to execute the query. The implementation name must follow the repository fragment naming convention of the Spring Data version in use. The controller does not need to know query details; it simply calls the business method provided by the repository.

When using a fragment, replace the call to `orders.findByDueDateBeforeAndStatus(...)` in the controller with `orders.findOverdue(...)`. There is no need to keep both methods if they run the same query.

## Building a Custom Endpoint with @RepositoryRestController

The controller below publishes `/api/orders/search/overdue`. It accepts a due date, status, and `Pageable`, invokes the repository, and converts the result to a `PagedModel`:

```java
import java.time.LocalDate;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.PagedModel;
import org.springframework.data.rest.webmvc.RepositoryRestController;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@RepositoryRestController
public class OrderSearchController {

    private final OrderRepository orders;
    private final OrderModelAssembler orderAssembler;

    public OrderSearchController(
            OrderRepository orders,
            OrderModelAssembler orderAssembler
    ) {
        this.orders = orders;
        this.orderAssembler = orderAssembler;
    }

    @GetMapping(
            path = "/orders/search/overdue",
            produces = MediaTypes.HAL_JSON_VALUE
    )
    public ResponseEntity<PagedModel<EntityModel<OrderResponse>>> overdue(
            @RequestParam
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate before,
            @RequestParam OrderStatus status,
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler
    ) {
        Page<Order> result = orders.findByDueDateBeforeAndStatus(
                before, status, pageable);

        PagedModel<EntityModel<OrderResponse>> model =
                pagedAssembler.toModel(result, orderAssembler);

        return ResponseEntity.ok(model);
    }
}
```

`@RepositoryRestController` places the handler under Spring Data REST's base path. `ResponseEntity` ensures the body is written through Spring MVC's message conversion mechanism. `PagedResourcesAssembler` converts `Page<Order>` into a `PagedModel` with metadata and pagination links; `OrderModelAssembler` converts each `Order` into an `EntityModel<OrderResponse>`.

Example endpoint call:

```http
GET /api/orders/search/overdue?before=2026-11-01&status=OPEN&page=0&size=20 HTTP/1.1
Accept: application/hal+json
```

The response can contain the result collection, page metadata, and navigation links:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "ORD-2048",
        "status": "OPEN",
        "_links": {
          "self": {
            "href": "/api/orders/ORD-2048"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/api/orders/search/overdue?before=2026-11-01&status=OPEN&page=0&size=20"
    },
    "next": {
      "href": "/api/orders/search/overdue?before=2026-11-01&status=OPEN&page=1&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 21,
    "totalPages": 2,
    "number": 0
  }
}
```

The relation name `orders` depends on the `LinkRelationProvider` and the representation type used. If the relation name is a stable part of the contract, configure it explicitly using `@Relation` on the DTO or representation model.

## Using EntityModel and CollectionModel for Custom Responses

Not every endpoint needs pagination. If the result is a single resource, return `EntityModel<T>` or `RepresentationModel<T>` to attach links. If returning an unpaginated collection, use `CollectionModel<T>`.

Example endpoint returning a normalized list of suppliers from a repository:

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.ResponseEntity;
import org.springframework.data.rest.webmvc.RepositoryRestController;
import org.springframework.web.bind.annotation.GetMapping;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RepositoryRestController
public class SupplierController {

    private final SupplierRepository repository;

    public SupplierController(SupplierRepository repository) {
        this.repository = repository;
    }

    @GetMapping(path = "/suppliers/search/active-names",
            produces = MediaTypes.HAL_JSON_VALUE)
    public ResponseEntity<CollectionModel<String>> activeNames() {
        List<String> names = repository.findActiveNames();

        CollectionModel<String> model = CollectionModel.of(names);
        model.add(linkTo(methodOn(SupplierController.class)
                .activeNames()).withSelfRel());

        return ResponseEntity.ok(model);
    }
}
```

`CollectionModel` indicates the body is a hypermedia collection, while the `self` link tells clients the search resource URI. If each element needs its own links, use `CollectionModel<EntityModel<T>>` and create item links through an assembler.

## Creating Links to Published Repository Resources

When a custom endpoint needs links to resources managed by Spring Data REST, use `RepositoryEntityLinks` instead of concatenating URL strings manually. This component knows the repository mapping, base path, and item resource URI configuration.

```java
import org.springframework.data.rest.webmvc.support.RepositoryEntityLinks;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    private final RepositoryEntityLinks entityLinks;

    public OrderModelAssembler(RepositoryEntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        OrderResponse content = new OrderResponse(
                order.getId(),
                order.getStatus().name()
        );

        return EntityModel.of(
                content,
                entityLinks.linkToItemResource(Order.class, order.getId())
                        .withSelfRel()
        );
    }
}
```

`RepositoryEntityLinks` provides commonly used methods:

| Method | Result |
|---|---|
| `linkToCollectionResource(Order.class)` | Link to the repository's collection resource |
| `linkToItemResource(Order.class, id)` | Link to an item resource |
| `linkToPagedResource(Order.class, pageable)` | Link to the collection with pagination parameters |
| `linksToSearchResources(Order.class)` | Links to published search resources |
| `linkToSearchResource(Order.class, relation)` | Link to a query resource by relation |

For links to custom controllers, `WebMvcLinkBuilder.linkTo(methodOn(...))` remains the right choice. For links to repository resources published by Spring Data REST, `RepositoryEntityLinks` avoids coupling to paths and item identifier formatting.

## @RepositoryRestController and @BasePathAwareController

Both annotations place a controller under Spring Data REST's base path, but their purposes differ:

| Annotation | Appropriate Scope |
|---|---|
| `@RepositoryRestController` | Handler tied to the URI space of a published repository; inherits repository CORS configuration and the JPA Open EntityManager in View interceptor |
| `@BasePathAwareController` | Custom endpoint under the base path that is not specifically tied to a repository resource, such as general views or cross-cutting resources |

Spring Data REST only routes requests to `@RepositoryRestController` when the controller mapping falls inside a URI space managed by a repository. If you want to create `/api/reports/monthly` independent of `/orders` or `/customers`, `@BasePathAwareController` usually expresses the intent more clearly.

With a standard `@RestController`, the endpoint still works as a Spring MVC endpoint, but it does not automatically participate in Spring Data REST-specific integrations. Choose the annotation based on URI scope and the behavior you want to inherit.

## Configuring CORS for Custom Endpoints

A controller annotated with `@RepositoryRestController` can inherit the corresponding repository's CORS configuration. You can also use `@CrossOrigin` on a method when an endpoint needs specific restrictions:

This snippet illustrates annotation configuration on the handler; the query body can reuse the logic from `OrderSearchController` above.

```java
import org.springframework.web.bind.annotation.CrossOrigin;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.data.domain.Pageable;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.ResponseEntity;

@RepositoryRestController
public class OrderSearchController {

    @CrossOrigin(
            origins = "https://console.example.com",
            methods = RequestMethod.GET,
            maxAge = 3600
    )
    @GetMapping(path = "/orders/search/overdue",
            produces = MediaTypes.HAL_JSON_VALUE)
    public ResponseEntity<?> overdue(Pageable pageable) {
        // Query and build PagedModel as in the OrderSearchController example.
        PagedModel<?> model = createOverdueModel(pageable);
        return ResponseEntity.ok(model);
    }
}
```

If global CORS configuration for Spring Data REST is needed, use `RepositoryRestConfigurer` and `configureRepositoryRestConfiguration(...)`. Standard MVC CORS configuration does not automatically apply to endpoints managed by Spring Data REST because they go through a separate handler mapping.

Do not broaden `allowedOrigins` or `allowedMethods` beyond actual needs. If credentials are enabled, the origin cannot be the wildcard `*`; declare specific origins and required headers explicitly.

## Error Handling and Validation

Custom endpoints still must validate requests just like regular controllers. For query parameters, use explicit types and format annotations so Spring converts inputs properly:

```java
@GetMapping("/orders/search/overdue")
public ResponseEntity<?> overdue(
        @RequestParam @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
        LocalDate before,
        @RequestParam OrderStatus status,
        Pageable pageable
) {
    // Check authorization and execute query.
}
```

If a parameter is invalid, Spring can return `400 Bad Request` due to type conversion failure or validation failure. For invalid business input, throw domain exceptions and map them to appropriate statuses via `@ExceptionHandler` or the application's exception handling mechanism.

Do not return persistence entities directly when a response needs restricted fields or custom links. Use DTOs and assemblers to control exposed data. Also enforce authorization in the controller/service; placing an endpoint inside Spring Data REST does not automatically guarantee every query method shares the same permission policy as CRUD handlers.

## Testing Custom Repository Endpoints

Integration tests should confirm the endpoint is registered under the base path, returns the right media type, and publishes the required links.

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
class OrderSearchControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsPagedHalForOverdueOrders() throws Exception {
        mockMvc.perform(get("/api/orders/search/overdue")
                .param("before", "2026-11-01")
                .param("status", "OPEN")
                .param("page", "0")
                .param("size", "20")
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$.page.size").value(20))
            .andExpect(jsonPath("$._embedded.orders").isArray());
    }
}
```

Tests should be tailored to the application's base path, collection relation, and test data. If the endpoint uses `@RepositoryRestController`, call the URL including the configured base path, such as `/api`. If the controller is not registered in the right URI space, tests will catch a `404` or another handler intercepting the request.

Additional cases to include:

- Invalid date format parameter returns `400 Bad Request`.
- Invalid status values are handled per the chosen error contract.
- The next page preserves filters and sorts.
- Empty collections still contain a `self` link and appropriate pagination metadata.
- Unauthorized users cannot query restricted data.
- Item links point to valid repository resource URIs.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `@RestController` for endpoints that need Spring Data REST integration | Does not share Spring Data REST's handler mapping, message converters, or exception handling | Use `@RepositoryRestController` when the endpoint belongs to a repository's URI space |
| Repeating the base path in `@GetMapping` | URL gets prefixed twice | Declare only the path relative to the base path |
| Using a custom controller for simple queries | Adds boilerplate and maintenance burden | Consider auto-published query methods under `search` |
| Assuming repository fragments auto-create HTTP endpoints | Clients cannot find the URI | Pair the fragment with an exported query method or controller |
| Concatenating item URI strings manually | Links break when the base path or repository mapping changes | Use `RepositoryEntityLinks` |
| Returning entities directly | Exposes internal fields or couples to persistence models | Use DTOs, `EntityModel`, and assemblers |
| Forgetting to wrap collections in a HATEOAS model | Responses lack proper collection/link structure | Use `CollectionModel` or `PagedModel` |
| Colliding paths with another resource/search handler | Ambiguous handler mapping or shadowed endpoints | Inspect the URI space and pick a distinct path in the repository namespace |
| Assuming MVC CORS applies automatically | Browser requests get blocked | Configure CORS through Spring Data REST when endpoints belong to SDR |
| Skipping access control checks | Custom queries may return unauthorized data | Enforce authorization in services/controllers and queries |

## Implementation Workflow

1. Determine whether the endpoint belongs to the URI space of a published repository.
2. If only a simple query is needed, consider a query method and `@RestResource` first.
3. If a custom HTTP contract is needed, use `@RepositoryRestController`; if the endpoint simply needs to sit under the base path without tying to a repository, consider `@BasePathAwareController`.
4. Set mappings relative to the base path and repository path, avoiding duplicate prefixes.
5. Place query logic in a repository method or repository fragment.
6. Use DTOs/assemblers to build `EntityModel`, `CollectionModel`, or `PagedModel`.
7. Use `RepositoryEntityLinks` for links to repository resources and `WebMvcLinkBuilder` for custom controllers.
8. Verify CORS, validation, authorization, and exception mapping.
9. Write MockMvc tests for base path, media type, links, pagination, invalid inputs, and access control.

## Conclusion

Custom repository endpoints extend Spring Data REST when automatic query methods are not enough to express the HTTP contract or business logic. `@RepositoryRestController` brings the handler into the URI space and infrastructure of published repositories; repository query methods or fragments execute the query; Spring HATEOAS assemblers create representations with links. `RepositoryEntityLinks` links to resources published by Spring Data REST without hardcoding URLs. By choosing the right controller annotation, keeping the base path consistent, controlling returned data, and testing endpoints with MockMvc, custom endpoints can expand the API while keeping a uniform hypermedia experience.

## References

- [Spring Data REST – Overriding Response Handlers](https://docs.spring.io/spring-data/rest/reference/customizing/overriding-sdr-response-handlers.html): `@RepositoryRestController`, base path, URI space, and `@BasePathAwareController`.
- [Spring Data REST – Integration](https://docs.spring.io/spring-data/rest/reference/integration.html): using `RepositoryEntityLinks` to build links to collections, items, pages, and search resources.
- [Spring Data REST – Configuring the REST URL Path](https://docs.spring.io/spring-data/rest/reference/customizing/configuring-the-rest-url-path.html): `@RepositoryRestResource`, `@RestResource`, and query method exposure.
- [Spring Data REST – CORS Configuration](https://docs.spring.io/spring-data/rest/reference/customizing/configuring-cors.html): configuring CORS for repositories and custom REST controllers.
- [RepositoryRestController API](https://docs.spring.io/spring-data/rest/reference/api/java/org/springframework/data/rest/webmvc/RepositoryRestController.html): annotation and path/value attributes.
