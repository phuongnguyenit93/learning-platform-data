# Links for Sorting

When a REST API returns a collection, clients often need to view the data in different orders: newest orders first, ascending total amount, or customers by name. Query parameters such as `sort=createdAt,desc` tell the server the desired order. With hypermedia, the server can publish links so clients can discover the supported sort options and follow the corresponding links.

Spring Data provides `Sort` and `Pageable` to receive sorting criteria from requests. When integrated with Spring HATEOAS, HATEOAS-aware resolvers include sort criteria in URIs built from controller methods. For paginated collections, `PagedResourcesAssembler` builds navigation links while preserving the current sort state. This lesson explains how to create links for sorting, combine them with pagination, and control the allowed criteria.

## Objectives

After this lesson, you will be able to:

- Explain the sort syntax in query parameters.
- Receive `Sort` or `Pageable` in a Spring MVC controller.
- Create links with sort query parameters using `WebMvcLinkBuilder`.
- Expose links for common sort options.
- Use `PagedResourcesAssembler` to build pagination links that preserve sorting.
- Configure default sorting using `@SortDefault` and `@PageableDefault`.
- Restrict allowed sort properties and test links in HAL.

## Why Do We Need Links for Sorting?

A collection can have multiple views. If clients construct query strings manually, they must know the parameter names, sort syntax, and accepted properties in advance. When the server changes mappings or restricts options, clients building URIs manually can break.

Hypermedia allows the server to expose links representing views of a collection. Clients follow a link to retrieve the corresponding representation without guessing the URI structure.

For example, a HAL response might expose:

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.test/orders?sort=createdAt,desc"
    },
    "newest": {
      "href": "https://api.example.test/orders?sort=createdAt,desc"
    },
    "lowestTotal": {
      "href": "https://api.example.test/orders?sort=total,asc"
    }
  }
}
```

`newest` and `lowestTotal` are API-defined link relations that advertise sort options. Relation names should be stable and documented in the API contract. Clients simply follow the corresponding link to receive the sorted collection.

## Spring Data Sort Syntax

Spring Data Web receives the `sort` parameter by default in the form:

```http
GET /orders?sort=createdAt,desc
```

Here, `createdAt` is the property to sort by and `desc` is descending order. If no direction is specified, the default is ascending.

Multiple `sort` parameters can be sent to sort by multiple properties:

```http
GET /orders?sort=status,asc&sort=createdAt,desc
```

The example above sorts by `status` ascending first, and then by `createdAt` descending for orders with the same status.

When combined with pagination, the default parameters are:

| Parameter | Meaning | Default |
|---|---|---|
| `page` | Page number, zero-based | `0` |
| `size` | Number of items per page | `20` |
| `sort` | One or more sort criteria | No sort unless a default is configured |

Example:

```http
GET /orders?page=0&size=20&sort=createdAt,desc&sort=total,asc
```

Applications can customize parameter names, prefixes, delimiters, or page size limits through resolver configuration. Therefore, clients should use links published by the server rather than assuming default names always apply.

## Receiving Sort in a Controller

Spring Data Web registers `SortHandlerMethodArgumentResolver` to convert query parameters into a `Sort` object. A controller can accept `Sort` directly:

```java
import java.util.List;
import org.springframework.data.domain.Sort;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository orders;

    OrderController(OrderRepository orders) {
        this.orders = orders;
    }

    @GetMapping
    List<Order> all(Sort sort) {
        return orders.findAll(sort);
    }
}
```

Assume `OrderRepository` is a Spring Data repository supporting `findAll(Sort)`. When a client sends `GET /orders?sort=createdAt,desc`, Spring MVC resolves the query into a `Sort` instance and passes it to the controller.

With Spring Data JPA, you can extend `JpaRepository` to inherit query methods accepting `Sort` and `Pageable`:

```java
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<Order, Long> {
}
```

If an endpoint only needs sorting without pagination, accepting `Sort` directly is sufficient. If you need to limit item counts and navigate across pages, use `Pageable`.

## Creating Sort Links with WebMvcLinkBuilder

When Spring Data Web is integrated with Spring HATEOAS, HATEOAS-aware resolvers can participate in URI construction:

- `HateoasSortHandlerMethodArgumentResolver` extends the sort resolver and implements `UriComponentsContributor`.
- `HateoasPageableHandlerMethodArgumentResolver` extends the pagination resolver and also implements `UriComponentsContributor`.

When `WebMvcLinkBuilder` creates a link to a controller method that takes a `Sort` or `Pageable` parameter, the resolver can append the corresponding query parameters. You do not need to concatenate query strings manually.

Example controller exposing two common sort links:

```java
import java.util.List;
import org.springframework.data.domain.Sort;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository orders;

    OrderController(OrderRepository orders) {
        this.orders = orders;
    }

    @GetMapping
    CollectionModel<Order> all(Sort sort) {
        List<Order> content = orders.findAll(sort);

        Link self = linkTo(methodOn(OrderController.class).all(sort))
            .withSelfRel();

        Link newest = linkTo(methodOn(OrderController.class).all(
                Sort.by(Sort.Order.desc("createdAt"))))
            .withRel("newest");

        Link lowestTotal = linkTo(methodOn(OrderController.class).all(
                Sort.by(Sort.Order.asc("total"))))
            .withRel("lowestTotal");

        return CollectionModel.of(content, self, newest, lowestTotal);
    }
}
```

In this example:

1. `all(Sort sort)` lets Spring Data parse the sort parameter from the request.
2. `methodOn(OrderController.class).all(sort)` creates a proxy invocation so Spring HATEOAS can inspect the handler method's mapping and arguments.
3. The HATEOAS-aware resolver participates in building a URI with the sort query parameter.
4. The `newest` and `lowestTotal` links are built from specific `Sort` objects, so they point to two different collection views.

`methodOn()` does not execute the controller method and does not call the repository. It records the call on a proxy so the link builder can analyze the mapping. Parameters supported by resolvers, such as `Sort` or `Pageable`, can be used to populate the URI; do not assume every method parameter automatically becomes a query parameter.

The HAL response may contain links similar to:

```json
{
  "_embedded": {
    "orders": [
      { "id": 42, "status": "NEW", "total": 1250000 }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.test/orders?sort=createdAt,desc"
    },
    "newest": {
      "href": "https://api.example.test/orders?sort=createdAt,desc"
    },
    "lowestTotal": {
      "href": "https://api.example.test/orders?sort=total,asc"
    }
  }
}
```

The collection relation name `orders` in the example depends on the relation provider or `@Relation` on the representation type. The illustrated URIs are shortened to focus on the sort parameters.

## Link Templates for Sorting

When you want clients to choose sort criteria from a server-supported set, the API can advertise a link as a URI template:

```json
{
  "_links": {
    "sort": {
      "href": "https://api.example.test/orders{?sort}",
      "templated": true,
      "title": "Sort orders"
    }
  }
}
```

Clients expand the `sort` variable with a value matching the API syntax, such as `createdAt,desc`. The URI template indicates the required parameter and its position.

`HateoasSortHandlerMethodArgumentResolver` has a method to generate template variables for the sort parameter. With HATEOAS-aware integration, the link builder can produce a URI template based on a controller method signature that accepts `Sort`. This is suitable when allowing clients to pick sorting dynamically.

For a handler method accepting `Sort`, you can generate a template link by passing a `null` placeholder for that parameter:

~~~java
Link sortTemplate = linkTo(methodOn(OrderController.class).all(null))
    .withRel("sort");
~~~

Here `null` is only used to select the method and ask the resolver to describe the sort variable. It is not a default sort value and does not execute the handler method.

A URI template only describes variables and URI structure. It does not advertise the list of valid properties, supported sort directions, or the default sort order. If the API only allows a few choices, expose concrete links like `newest` and `lowestTotal`, or describe the allowed choices in a profile or API documentation.

## Sort Links Combined with Pagination

In many APIs, sorting and pagination go together. Clients choose a sort order and then browse through pages of the same collection. If the `next` link drops the sort parameter, the next page may return results in the default order and create an inconsistent client experience.

Spring Data provides `Pageable` to carry page, size, and sort together:

```java
Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(Sort.Order.desc("createdAt"))
);
```

The controller receives `Pageable` and passes it to the repository:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping
Page<Order> all(
        @PageableDefault(
            size = 20,
            sort = "createdAt",
            direction = Sort.Direction.DESC
        ) Pageable pageable) {
    return orders.findAll(pageable);
}
```

Clients can change the sort via query parameters:

```http
GET /orders?page=0&size=20&sort=total,asc
```

The `Pageable` created from the request contains the page position, size, and sort order. When moving to the next page, these values must remain consistent.

## Creating Pagination Links That Preserve Sort with PagedResourcesAssembler

Spring HATEOAS integrates with Spring Data via `PagedResourcesAssembler`. The assembler converts a `Page<T>` into a `PagedModel<EntityModel<T>>`, adding page metadata and navigation links such as `prev` or `next` depending on the page state.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderRepository orders;

    OrderController(OrderRepository orders) {
        this.orders = orders;
    }

    @GetMapping
    PagedModel<EntityModel<Order>> all(
            Pageable pageable,
            PagedResourcesAssembler<Order> pagedAssembler) {

        Page<Order> page = orders.findAll(pageable);
        return pagedAssembler.toModel(page);
    }
}
```

`PagedResourcesAssembler.toModel(page)` performs the following:

- Wraps each item in an `EntityModel`.
- Attaches metadata such as page size, total elements, total pages, and current page number.
- Generates `prev` and `next` links when there is a previous or next page.
- Uses the `PageableHandlerMethodArgumentResolver` configuration to create navigation parameters compatible with the controller.

Because `Pageable` contains `Sort`, the generated navigation links follow the resolver configuration and preserve the sort parameters of the current request. For example, if a client calls:

```http
GET /orders?page=0&size=20&sort=createdAt,desc&sort=total,asc
```

the `next` link may point to:

```text
/orders?page=1&size=20&sort=createdAt,desc&sort=total,asc
```

The actual values follow the application's resolver configuration, including parameter names, prefixes, delimiters, and page numbering. Do not build `next` links manually by only incrementing `page` and dropping the remaining parameters.

`PagedResourcesAssembler` generates pagination links automatically, but it does not decide which sort options the API should advertise. If you want preset links like `newest` or `lowestTotal`, add them to the model according to your endpoint contract.

When the response is serialized as HAL, the links and metadata of `PagedModel` are represented according to the media type requested by the client, such as `application/hal+json`.

## Configuring Spring Data Web and HATEOAS

In a Spring Boot application with Spring Data and Spring HATEOAS, auto-configuration usually registers the necessary integration components. With manually managed Spring MVC configuration, you can enable Spring Data Web support:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration
@EnableSpringDataWebSupport
class DataWebConfiguration {
}
```

When Spring HATEOAS is on the classpath, `@EnableSpringDataWebSupport` registers HATEOAS-aware components instead of the basic resolvers, including:

- `HateoasSortHandlerMethodArgumentResolver` to resolve and build URIs with sort parameters.
- `HateoasPageableHandlerMethodArgumentResolver` to resolve and build URIs with pagination parameters.
- `PagedResourcesAssembler` to convert a `Page` into a `PagedModel`.

You do not need to instantiate these resolvers manually if Spring Data Web configuration already registers them. When changing parameter names or delimiters, customize the resolver through the extension points provided by Spring Data and re-test the generated links.

## Default Sort Values

Not every request needs to specify a sort order. You can set a default order using `@SortDefault` on a `Sort` parameter:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.web.SortDefault;

@GetMapping
CollectionModel<Order> all(
        @SortDefault(
            sort = "createdAt",
            direction = Sort.Direction.DESC
        ) Sort sort) {
    // Query and build the representation.
}
```

If the controller accepts `Pageable`, use `@PageableDefault`:

```java
@GetMapping
PagedModel<EntityModel<Order>> all(
        @PageableDefault(
            size = 20,
            sort = "createdAt",
            direction = Sort.Direction.DESC
        ) Pageable pageable,
        PagedResourcesAssembler<Order> assembler) {
    return assembler.toModel(orders.findAll(pageable));
}
```

Default values are used when the client omits the corresponding parameter. When the client sends `sort` explicitly, the resolver creates `Sort` according to the client's choice. Document the default sort in your API documentation if it affects how clients interpret results.

## Allowing Safe Sorting

You should not pass every `sort` string from clients directly into a query without validation. Spring Data describes `Sort.Order` by property name; the resolver does not automatically verify whether that name is on the API's allowed property list. Applications must validate it to avoid exposing internal fields or allowing expensive sort queries.

Allow-list example:

```java
import java.util.Set;
import org.springframework.data.domain.Sort;

class OrderSortPolicy {

    private static final Set<String> ALLOWED_PROPERTIES =
        Set.of("createdAt", "total", "status");

    Sort validate(Sort requested) {
        for (Sort.Order order : requested) {
            if (!ALLOWED_PROPERTIES.contains(order.getProperty())) {
                throw new IllegalArgumentException(
                    "Unsupported sort property: " + order.getProperty()
                );
            }
        }
        return requested;
    }
}
```

In a real application, translate this error into an appropriate HTTP response, such as `400 Bad Request`, using an exception handler. You can use an enum or a mapping from public API names to internal query properties if you do not want to expose entity field names.

When using offset pagination, you should have a stable sort order. If multiple records share the same `createdAt`, add a unique tie-breaker key such as `id`:

```java
Sort stableSort = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.asc("id")
);
```

Stable sorting helps reduce items shifting positions across pages when sort values collide. With continuously changing data, offset pagination can still shift results between requests; consider cursor/keyset pagination if high consistency is required.

## Testing Sort Links with MockMvc

Tests should verify that generated links have the expected relations and that URIs contain the intended sort parameters. The example below checks two preset links:

```java
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.data.domain.Sort;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderSortingLinksTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderRepository orders;

    @Test
    void exposesLinksForSupportedSortOrders() throws Exception {
        given(orders.findAll(org.mockito.ArgumentMatchers.any(Sort.class)))
            .willReturn(List.of());

        mockMvc.perform(get("/orders"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.newest.href").exists())
            .andExpect(jsonPath("$._links.lowestTotal.href").exists())
            .andExpect(jsonPath("$._links.self.href").exists());
    }
}
```

This is a test skeleton for a controller using `Sort` and returning `CollectionModel` as in the earlier example. In real tests, declare mocks and model types according to your project's repository and controller. You can also parse the URI to inspect the href value and verify the `sort` parameter and direction, avoiding fragility around how commas are percent-encoded.

For paginated endpoints, test a request with multiple sort criteria and verify that the `next` link still contains all of them:

```java
mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "20")
        .param("sort", "createdAt,desc")
        .param("sort", "total,asc"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.next.href").exists());
```

After extracting the `next` href, parse the query string to confirm that `page` is incremented, `size` is preserved, and the `sort` values are not lost. You should also test that the first page has no `prev` link, the last page has no `next` link, and invalid sort requests are rejected.

## Common Pitfalls

| Pitfall | Consequence | How to Fix |
|---|---|---|
| Manually concatenating `?sort=...` to a controller URI | Links break easily when mappings or parameter names change | Use `WebMvcLinkBuilder` and HATEOAS-aware resolvers |
| Using basic sort resolvers when building hypermedia links | Link builder may miss template variables or fail to handle sort as expected | Enable Spring Data Web support with Spring HATEOAS |
| Building `next` links that only keep `page` | Next page loses current sort and filter state | Use `PagedResourcesAssembler` or preserve full query state |
| Assuming `PagedResourcesAssembler` advertises all sort options automatically | Clients do not know the API's sort presets | Add explicit links for supported sort options |
| Passing every client-supplied property directly into `sort` | May expose internal fields or allow expensive queries | Validate properties against an allow-list |
| Sorting only by properties with duplicate values | Results across pages may become unstable | Add a unique secondary key as a tie-breaker |
| Renaming query parameters without updating links | Clients following links send the wrong parameters | Customize resolvers centrally and test generated hrefs |
| Not documenting custom sort relations | Clients cannot tell which order a link represents | Use stable relation names with clear documentation |

## Key Takeaways

Sorting links let clients discover the collection views supported by the server. Spring Data accepts criteria through `Sort` or `Pageable`, with default parameters such as `sort=createdAt,desc` and support for multiple `sort` parameters for multi-property sorting. When integrated with Spring HATEOAS, `HateoasSortHandlerMethodArgumentResolver` and `HateoasPageableHandlerMethodArgumentResolver` help link builders include those parameters in URIs. `PagedResourcesAssembler` creates pagination links while preserving the current sort; preset links such as `newest` or `lowestTotal` still need to be advertised separately by the API. Always restrict allowed sort properties and use a stable sort order when paginating.

## References

- [Spring Data Commons – Web support for Pageable and Sort](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html)
- [HateoasSortHandlerMethodArgumentResolver API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/web/HateoasSortHandlerMethodArgumentResolver.html)
- [HateoasPageableHandlerMethodArgumentResolver API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/web/HateoasPageableHandlerMethodArgumentResolver.html)
- [PagedResourcesAssembler API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedResourcesAssembler.html)
- [Spring Data JPA – Hypermedia support for Page and Slice](https://docs.spring.io/spring-data/jpa/reference/repositories/core-extensions.html)
- [Spring HATEOAS – Building links in Spring MVC](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.mvc.links)
