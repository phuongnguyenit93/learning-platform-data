# Search Sort

Spring Data REST exposes repository query methods as search resources. Each search method has its own link under the `search` resource; clients follow that link to run the query. When a finder method supports pagination, clients can also pass sorting criteria via the `sort` parameter.

When building controllers or services that integrate with repositories exported by Spring Data REST, Spring Data REST provides `RepositoryEntityLinks` to build links to search resources. Overloads accepting `Sort` or `Pageable` embed sorting criteria into the generated link. As a result, links advertised to clients already carry the desired result ordering while still adhering to the repository mappings managed by Spring Data REST.

## Objectives

After this lesson, you will be able to:

- Explain search resources and query method resources in Spring Data REST.
- Declare finder methods accepting `Pageable` to enable sorting search results.
- Use `RepositoryEntityLinks.linkToSearchResource()` to create a link to a specific finder.
- Use `linksToSearchResources()` to retrieve links for all finders in a repository.
- Pass `Sort` or `Pageable` to pre-expand sorting information in links.
- Verify the relation, URI template, and sorting results of a query method resource.
- Recognize the limitations when sorting by domain properties.

## Search resources and query method resources

Spring Data REST creates a collection resource for an exported repository. If the repository has exported query methods, the collection resource exposes a `search` link pointing to the search resource. The search resource returns a list of links to each query method resource. Search resources and query method resources are read-only resources accessed via HTTP `GET`.

The navigation flow looks like this:

```mermaid
flowchart TD
    A["Collection resource /orders"] -->|"search"| B["Search resource /orders/search"]
    B -->|"byStatus"| C["Query method resource /orders/search/by-status"]
    C -->|"GET + query parameters"| D["Search results"]
```

Example repository with a finder searching orders by status:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.PagingAndSortingRepository;
import org.springframework.data.repository.query.Param;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;
import org.springframework.data.rest.core.annotation.RestResource;

@RepositoryRestResource(path = "orders", collectionResourceRel = "orders")
public interface OrderRepository
        extends PagingAndSortingRepository<Order, Long> {

    @RestResource(path = "by-status", rel = "byStatus")
    Page<Order> findByStatus(
        @Param("status") String status,
        Pageable pageable
    );
}
```

In this example:

- The repository is exported at the `/orders` collection resource.
- The search resource is located at `/orders/search`.
- `@RestResource(path = "by-status", rel = "byStatus")` sets the path and relation of the finder.
- The finder returns `Page<Order>` and takes `Pageable`, so the query method resource supports pagination and sorting.
- `@Param("status")` publishes the query parameter name used to pass the status.

Clients can discover the finder from the search resource instead of guessing the path:

```http
GET /orders/search
Accept: application/hal+json
```

Illustrative HAL response:

```json
{
  "_links": {
    "byStatus": {
      "href": "https://api.example.test/orders/search/by-status{?status,page,size,sort}",
      "templated": true
    }
  }
}
```

Relation names and paths in the response come from repository mappings. The URI template tells the client it can supply `status`, `page`, `size`, and `sort`. The exact template structure depends on finder parameters and Spring Data REST configuration.

## Sort syntax for query method resources

For finders supporting pagination, Spring Data REST accepts the following parameters:

| Parameter | Meaning |
|---|---|
| `page` | Page number, starting at `0` |
| `size` | Number of items per page |
| `sort` | One or more sorting criteria |

A sort criterion has the form `property,direction`, where direction is `asc` or `desc`. For example:

```http
GET /orders/search/by-status?status=NEW&sort=createdAt,desc
```

You can send multiple `sort` parameters to sort by multiple properties:

```http
GET /orders/search/by-status?status=NEW&sort=createdAt,desc&sort=id,asc
```

The example above orders newest orders first. If multiple orders share the same creation timestamp, ascending `id` serves as a tie-breaker to produce a more stable order.

The query method must accept `Pageable` for Spring Data REST to advertise pagination and the `page`, `size`, and `sort` parameters. A finder that only takes plain search parameters and returns `List<T>` does not automatically get this pagination/sorting contract.

## Creating sorted search links with RepositoryEntityLinks

`RepositoryEntityLinks` is a Spring Data REST component that implements `EntityLinks` and understands mappings of exported repositories. Use it when creating links to resources managed by Spring Data REST, especially search resources.

Spring Data REST provides two groups of methods:

| Method | Result |
|---|---|
| `linkToSearchResource(type, relation)` | Link to the finder with the specified relation |
| `linkToSearchResource(type, relation, Sort)` | Link to the finder, pre-expanding sort variables if the finder supports them |
| `linkToSearchResource(type, relation, Pageable)` | Link to the finder, pre-expanding pagination and sort info if available |
| `linksToSearchResources(type)` | Collection of links to all exported finders |
| `linksToSearchResources(type, Sort)` | Collection of finder links with sort info pre-expanded where applicable |
| `linksToSearchResources(type, Pageable)` | Collection of finder links with pagination and sort info pre-expanded where applicable |

Example creating a link to the `byStatus` finder ordered newest first:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.rest.webmvc.support.RepositoryEntityLinks;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;
import org.springframework.stereotype.Component;

@Component
class OrderSearchLinks {

    private final RepositoryEntityLinks entityLinks;

    OrderSearchLinks(RepositoryEntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    Link newestByStatus() {
        Sort sort = Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.asc("id")
        );

        return entityLinks.linkToSearchResource(
            Order.class,
            LinkRelation.of("byStatus"),
            sort
        );
    }
}
```

`LinkRelation.of("byStatus")` must match the relation published by the finder via `@RestResource(rel = "byStatus")`. `Sort` describes the desired order; `RepositoryEntityLinks` uses repository metadata to look up the search resource and generate a URI matching the active mappings.

The passed relation must map to an exported finder. If the finder is hidden or the relation does not match a mapping, the corresponding search link cannot be generated as intended. Some overloads are annotated as nullable in the API; check the signatures for your Spring Data REST version and handle nullable results before adding links to models. A common mistake is passing the Java method name such as `findByStatus` when the relation has been customized to `byStatus`.

### Dependencies and the RepositoryEntityLinks bean

For a Spring Boot application using Spring Data REST and JPA, add the corresponding starters:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-rest'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
}
```

Spring Boot auto-configures Spring Data REST and provides `RepositoryEntityLinks` in the application context. You can inject this bean via constructor injection as shown above. If using a different Spring Data store, replace the JPA starter with the starter for that store.

## What does pre-expanding sort mean?

A link to a query method resource can be a URI template because the finder accepts search or pagination parameters. When passing `Sort` to `linkToSearchResource()`, Spring Data REST uses the sort object to pre-expand the corresponding template variables if present.

Sort example:

```java
Sort sort = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.asc("id")
);

Link link = entityLinks.linkToSearchResource(
    Order.class,
    LinkRelation.of("byStatus"),
    sort
);
```

For a finder taking a `status` parameter, the link can remain a template for the `status` value while sort directives are already baked into the URI. The response may look similar to:

```json
{
  "_links": {
    "byStatus": {
      "href": "https://api.example.test/orders/search/by-status{?status,page,size}&sort=createdAt,desc&sort=id,asc",
      "templated": true
    }
  }
}
```

This is a structural illustration, not a fixed URI string across all versions or configurations. Parameter ordering, comma percent-encoding, and remaining variables depend on template variable providers and Spring Data REST configuration. Check the actual `href` produced in your application.

Pre-expanding sort lets the server advertise a preselected order in the link. The client still supplies missing search variables such as `status`; it does not need to resend the sort already included in the link. If the API wants clients to pick sort criteria dynamically, advertise an unexpanded template using the overload without `Sort`.

## Using Pageable when page, size, and sort are all needed

If you want to create a link with a predetermined page, page size, and sort order, use the overload accepting `Pageable`:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Sort sort = Sort.by(
    Sort.Order.desc("createdAt"),
    Sort.Order.asc("id")
);

Pageable pageable = PageRequest.of(0, 25, sort);

Link firstPage = entityLinks.linkToSearchResource(
    Order.class,
    LinkRelation.of("byStatus"),
    pageable
);
```

The `Pageable` overload is useful when a link needs to carry fuller query state. It pre-expands the pagination and sort template variables supported by the finder. Finder parameters such as `status` can still remain template variables for the client to fill in.

If you only want to attach a sort order without fixing the page or page size, the `Sort` overload expresses intent more clearly. If you want a link to the first page with a specific size and sort, use `Pageable`.

## Retrieving all sorted search links

A repository can have multiple finders:

```java
@RestResource(path = "by-status", rel = "byStatus")
Page<Order> findByStatus(@Param("status") String status, Pageable pageable);

@RestResource(path = "by-customer", rel = "byCustomer")
Page<Order> findByCustomerEmail(
    @Param("email") String email,
    Pageable pageable
);
```

If you want to advertise all search links of a repository with the same sort criterion, use `linksToSearchResources()`:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.rest.webmvc.support.RepositoryEntityLinks;
import org.springframework.hateoas.Links;

class OrderSearchNavigation {

    private final RepositoryEntityLinks entityLinks;

    OrderSearchNavigation(RepositoryEntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    Links searchesByNewest() {
        Sort sort = Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.asc("id")
        );

        return entityLinks.linksToSearchResources(Order.class, sort);
    }
}
```

The result is a `Links` instance containing links to the exported finders of `OrderRepository`. Finders supporting sort can be pre-expanded with the provided sort; finders lacking pagination/sort capability do not gain it merely because the caller passed `Sort`.

If you only need a single finder, `linkToSearchResource()` states the target relation clearly and avoids filtering the entire link set afterward.

## Adding search links to a representation

You can attach search links to an application representation, such as an order navigation page:

```java
import java.util.List;

import org.springframework.data.domain.Sort;
import org.springframework.data.rest.webmvc.support.RepositoryEntityLinks;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.Links;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderNavigationController {

    private final RepositoryEntityLinks entityLinks;

    OrderNavigationController(RepositoryEntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    @GetMapping("/order-search-options")
    CollectionModel<Object> searchOptions() {
        Sort newestFirst = Sort.by(
            Sort.Order.desc("createdAt"),
            Sort.Order.asc("id")
        );

        Links searchLinks =
            entityLinks.linksToSearchResources(Order.class, newestFirst);

        return CollectionModel.of(List.of(), searchLinks);
    }
}
```

This representation merely illustrates attaching finder links to a navigation resource. In a real application, you can use a dedicated model describing search options and add links to that model. This controller does not replace the search resource published automatically by Spring Data REST; it reuses links to the exported finders.

## Finder configuration and limitations

For search sorting to work, check the following requirements:

1. The repository is exported by Spring Data REST.
2. The finder method is exported and has the right relation.
3. The finder accepts `Pageable` or an equivalent pagination mechanism.
4. Properties used in `Sort` are valid domain model properties.
5. The repository implementation supports paginated and sorted queries.

Spring Data REST lets you customize paths and relations via `@RestResource`. If a method is annotated with `exported = false`, the finder does not appear in the search resource and `RepositoryEntityLinks` cannot create a link to it.

Example:

```java
@RestResource(path = "by-status", rel = "byStatus")
Page<Order> findByStatus(
    @Param("status") String status,
    Pageable pageable
);
```

If `Pageable` is omitted:

```java
@RestResource(path = "by-status", rel = "byStatus")
List<Order> findByStatus(@Param("status") String status);
```

The second finder does not declare pagination capability via `Pageable`, so you should not expect the query method resource to expose `page`, `size`, and `sort` parameters. Choose the return type and method signature according to the capabilities the API needs to advertise.

### Allow sorting only on appropriate properties

Spring Data REST uses domain model property names to build sorts. You can sort by top-level properties and nested properties using property paths. You cannot use an association link as if it were a sortable scalar field.

Example:

```http
GET /orders/search/by-status?status=NEW&sort=createdAt,desc
```

If `customer` is an association to another resource, do not assume `sort=customer,asc` will sort by the linked resource's content. If you need to sort by a property on a related object, specify a property path supported by the persistence layer and verify the generated query.

For public APIs, restrict and document the properties supported for sorting. This avoids coupling clients to internal field names or letting clients ask the database to sort on unsuitable columns.

## Testing search sort

Integration tests should verify that the search resource advertises the finder, the query method resource accepts multiple sort criteria, and results come back in the expected order.

Example request finding orders by status:

```http
GET /orders/search/by-status?status=NEW&sort=createdAt,desc&sort=id,asc
Accept: application/hal+json
```

Testing the search resource can verify the finder relation:

```java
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
class OrderSearchResourceTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void exposesByStatusFinder() throws Exception {
        mockMvc.perform(get("/orders/search").accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.byStatus.href").exists());
    }
}
```

To verify actual sorting, seed several orders with distinct `createdAt` timestamps and call the query method resource with two `sort` parameters. Then assert that the first item has the newest creation timestamp; when timestamps match, assert ordering by `id`. Test data should be isolated or cleaned up after each test to avoid order-dependent failures.

When verifying links generated by `RepositoryEntityLinks`, parse the URI and query parameters instead of comparing the full `href` string. This keeps tests resilient to changes in parameter ordering or comma percent-encoding.

## Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Finder does not accept `Pageable` but sorting is expected | Query method resource does not advertise pagination/sort as expected | Add `Pageable` and return `Page<T>` or another supported type |
| Passing the Java method name instead of the custom relation | `linkToSearchResource()` does not find the finder | Pass a `LinkRelation` matching `@RestResource(rel = "...")` |
| Concatenating `/search/...` paths manually | Links break when repository or finder paths change | Use `RepositoryEntityLinks` |
| Assuming passing `Sort` enables sorting for every finder | Finders without paging/sort still lack that capability | Check finder signature and advertised URI template |
| Confusing the `Sort` and `Pageable` overloads | Links lack the desired page or size state | Use `Sort` for ordering only; use `Pageable` when page, size, and sort are all needed |
| Ignoring nullable results from `linkToSearchResource()` | May add a null link or cause a runtime error | Verify the relation and handle cases where the finder is not exported |
| Sorting by an association like a normal field | Query may fail or behave unexpectedly | Use a supported property path and verify the query |
| Comparing the entire `href` string in tests | Tests become brittle when query order or encoding changes | Parse the URI and assert on individual query parameters |

## Key takeaways

Spring Data REST creates a search resource so clients can discover exported finders. Finders accepting `Pageable` can support `page`, `size`, and multiple `sort` parameters. `RepositoryEntityLinks.linkToSearchResource()` creates a link to a finder by domain type and relation; the `Sort` overload pre-expands the sort order, while the `Pageable` overload can also pre-expand pagination parameters. `linksToSearchResources()` creates links for all finders of a repository. Match the relation with `@RestResource`, verify the finder supports pagination, restrict sortable properties to valid ones, and test query parameters on the generated links.

## References

- [Spring Data REST – Repository resources and search resources](https://docs.spring.io/spring-data/rest/reference/repository-resources.html)
- [Spring Data REST – Programmatic links](https://docs.spring.io/spring-data/rest/reference/integration.html)
- [RepositoryEntityLinks API](https://docs.spring.io/spring-data/rest/reference/api/java/org/springframework/data/rest/webmvc/support/RepositoryEntityLinks.html)
- [Spring Data Commons – Pageable and Sort web support](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html)
