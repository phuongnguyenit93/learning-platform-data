# Paged Repository Responses

Spring Data REST can automatically publish repositories as REST endpoints. When a repository supports pagination and a query method returns `Page<T>`, Spring Data REST generates a collection response containing items, page metadata, and hypermedia links so clients can navigate between pages. Controllers do not need to manually write data-fetching loops, total-page calculations, or `next` URL assembly.

For example, a client calls `GET /orders?page=0&size=20&sort=createdAt,desc`. The server returns a HAL document containing `_embedded.orders`, `_links`, and a `page` object. The client reads the `next`, `prev`, `first`, and `last` links when present, and follows the appropriate link to continue browsing data. This is how Spring Data REST combines Spring Data pagination with Spring HATEOAS.

## Repositories Published as Collection Endpoints

Spring Data REST discovers repositories in the application and can automatically generate endpoints for collections and individual items. Repositories typically extend `JpaRepository` or an appropriate Spring Data interface:

```java
import java.util.UUID;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;

@RepositoryRestResource(
        path = "orders",
        collectionResourceRel = "orders")
public interface OrderRepository extends JpaRepository<Order, UUID> {
}
```

With default configuration and an exported repository, the collection endpoint can be accessed at `/orders`; item endpoints take the form `/orders/{id}`. `path` defines the public URL segment, while `collectionResourceRel` defines the relation used for the collection in HAL, usually the key name in `_embedded`.

`Order` is the application entity, assumed here to have fields such as `id`, `status`, `createdAt`, and appropriate persistence mappings. Do not let table names or persistence class names dictate the URL contract; use annotations to set stable, meaningful paths and relations.

The repository must support pagination. `JpaRepository` provides paging methods such as `findAll(Pageable)` through the Spring Data interfaces it extends. If a custom method only returns `List<T>`, the response lacks total element counts and total page counts like `Page<T>`.

## Sending Pagination Requests

Spring Data REST accepts pagination and sorting query parameters. Following common default conventions, clients use:

| Parameter | Meaning | Example |
| --- | --- | --- |
| `page` | Page index, starting at 0. | `page=0` is the first page. |
| `size` | Maximum number of elements per page. | `size=20` |
| `sort` | Property name and sort direction. | `sort=createdAt,desc` |

Example request:

```http
GET /orders?page=0&size=2&sort=createdAt,desc HTTP/1.1
Host: shop.example
Accept: application/hal+json
```

Here, `page=0` requests the first page, `size=2` requests at most two orders, and `sort=createdAt,desc` sorts by creation time descending. If `page`, `size`, or `sort` is omitted, the resolver uses the defaults configured in the application.

Multiple sort criteria can be sent by repeating the parameter:

```http
GET /orders?page=0&size=20&sort=status,asc&sort=createdAt,desc
```

Clients should not assume every repository allows sorting by every property. Property names must be valid against the domain/query model, and the application should restrict supported sort fields when needed to protect performance or preserve contract stability.

## Structure of a Paged HAL Response

Spring Data REST typically returns collections as HAL JSON. A first-page response might look like this:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "o-42",
        "status": "PAID",
        "createdAt": "2026-11-20T10:15:30Z",
        "_links": {
          "self": {
            "href": "https://shop.example/orders/o-42"
          },
          "order": {
            "href": "https://shop.example/orders/o-42"
          }
        }
      },
      {
        "id": "o-43",
        "status": "PENDING",
        "createdAt": "2026-11-19T08:00:00Z",
        "_links": {
          "self": {
            "href": "https://shop.example/orders/o-43"
          },
          "order": {
            "href": "https://shop.example/orders/o-43"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://shop.example/orders?page=0&size=2&sort=createdAt,desc"
    },
    "first": {
      "href": "https://shop.example/orders?page=0&size=2&sort=createdAt,desc"
    },
    "next": {
      "href": "https://shop.example/orders?page=1&size=2&sort=createdAt,desc"
    },
    "last": {
      "href": "https://shop.example/orders?page=4&size=2&sort=createdAt,desc"
    },
    "profile": {
      "href": "https://shop.example/profile/orders"
    }
  },
  "page": {
    "size": 2,
    "totalElements": 10,
    "totalPages": 5,
    "number": 0
  }
}
```

This is an illustrative structural example; the `profile` link, item relation, and specific navigation relations depend on configuration, repository metadata, and the Spring Data REST version.

### Embedded Collection

`_embedded.orders` contains the orders on the current page. The name `orders` comes from the collection relation published by the repository. Each item can include a self link so clients can open its detailed representation. Clients should follow item links rather than constructing URLs from IDs.

### Page Metadata

The `page` object provides summary information:

| Field | Meaning |
| --- | --- |
| `size` | Applied page size. |
| `totalElements` | Total number of elements matching the query. |
| `totalPages` | Total number of pages. |
| `number` | Current page index, typically starting at 0. |

Metadata helps clients display page numbers, result counts, and navigation state. `totalElements` and `totalPages` usually require count information from the repository/database; for large queries, the count query can carry significant cost.

### Navigation Links

`_links` publishes paths the client can follow:

| Relation | Role |
| --- | --- |
| `self` | Current page. |
| `first` | First page. |
| `prev` | Immediately preceding page, if it exists. |
| `next` | Immediately following page, if it exists. |
| `last` | Last page. |
| `search` | Discovery point for finder/search resources if declared by the repository. |
| `profile` | Profile document describing resource structure when published. |

Not every relation appears in every response. For example, the first page has no `prev`; the last page has no `next`. If there is only one page, boundary navigation links may point to the same page or be omitted depending on the representation generated by the framework.

## Following Links Instead of Calculating Next Page URLs

Clients can use page metadata to display status, but should follow `next` and `prev` to navigate. That keeps the client decoupled from server query parameter and route details.

For example, a first-page response includes:

```json
{
  "_links": {
    "next": {
      "href": "https://shop.example/orders?page=1&size=2&sort=createdAt,desc"
    }
  }
}
```

The client reads `href` and sends a new request to that URI. If the server changes its base path, renames query parameters, or adds a navigation token, the client can still follow the links published by the server. Avoid building URLs by adding `page + 1` and manually concatenating `size` and `sort`.

When following `next`, active filters and sorts must be preserved in the href. Clients should not drop these parameters while navigating, because results on the next page must belong to the same logical query.

## Finder Methods Can Also Return Page

Beyond the collection root, Spring Data REST can publish repository query methods under the search resource. A finder returning `Page<T>` accepts `Pageable` and produces a similar paged response:

```java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.repository.query.Param;
import org.springframework.data.rest.core.annotation.RepositoryRestResource;
import org.springframework.data.rest.core.annotation.RestResource;

@RepositoryRestResource(
        path = "orders",
        collectionResourceRel = "orders")
public interface OrderRepository extends JpaRepository<Order, UUID> {

    @RestResource(path = "by-status", rel = "byStatus")
    Page<Order> findByStatus(
            @Param("status") OrderStatus status,
            Pageable pageable);
}
```

Spring Data REST can expose the finder at the search resource, for example:

```http
GET /orders/search/by-status?status=PAID&page=0&size=20
Accept: application/hal+json
```

Because the method returns `Page<Order>`, the response includes items matching the `PAID` status, page metadata, and navigation links. `@RestResource(path = "by-status", rel = "byStatus")` sets the public path and relation for the finder. `@Param("status")` specifies the query parameter name.

The repository's search link lets clients discover finders without knowing Java method names. Clients should fetch the link from the collection/search representation when published, and then supply the query parameters described in the contract.

## Configuring Pagination in Spring Data REST

You can configure the default page size, maximum limit, and query parameter names using `RepositoryRestConfiguration`. A common approach is implementing `RepositoryRestConfigurer`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.rest.webmvc.config.RepositoryRestConfigurer;
import org.springframework.data.rest.core.config.RepositoryRestConfiguration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;

@Configuration
class DataRestConfiguration implements RepositoryRestConfigurer {

    @Override
    public void configureRepositoryRestConfiguration(
            RepositoryRestConfiguration config,
            CorsRegistry cors) {

        config.setDefaultPageSize(25);
        config.setMaxPageSize(100);
        config.setPageParamName("page");
        config.setLimitParamName("size");
        config.setSortParamName("sort");
    }
}
```

In the example, the server uses 25 elements as the default page size and caps it at 100. If a client requests `size=500`, the resolver applies the configured limit rather than allowing arbitrary load. Exact behavior when exceeding the limit should be tested on the Spring Data REST version in use.

The names `page`, `size`, and `sort` can be changed to match an API contract, but stick to common conventions unless there is a clear compatibility reason. When renaming them, clients must follow server-generated links and API documentation must be updated simultaneously.

`@PageableDefault` is typically used for `Pageable` parameters in custom Spring MVC controllers written by the application. For repository endpoints auto-published by Spring Data REST, pagination configuration belongs in `RepositoryRestConfiguration`; do not expect an annotation on a custom controller to alter the repository endpoint's resolver.

## Differences from PagedResourcesAssembler in Spring MVC

Both approaches can produce paged hypermedia responses, but they apply to two different kinds of endpoints:

| Spring Data REST Repository Endpoint | Spring MVC Custom Controller |
| --- | --- |
| The framework auto-publishes the repository. | The developer explicitly defines the controller and routes. |
| Repository method accepts `Pageable` and returns `Page<T>`. | Controller calls a service/repository, then converts `Page<T>` using `PagedResourcesAssembler`. |
| Paging configured via `RepositoryRestConfiguration`. | Configures `PageableHandlerMethodArgumentResolver` and controller/annotations. |
| HAL collection, metadata, and links are generated automatically by Spring Data REST. | Developer controls `PagedModel`, item assemblers, and extra links. |

When you need direct CRUD/search endpoints from a repository, Spring Data REST reduces controller code. When you need complex business workflows, responses aggregated from multiple sources, or deeply customized contracts, a custom controller with Spring HATEOAS may be a better fit.

There is no need to inject `PagedResourcesAssembler` into a repository interface. The repository only declares the query signature; Spring Data REST handles converting the `Page` result into a hypermedia response.

## Empty Collections and Out-of-Range Pages

If a query yields no results, the response can still carry page metadata and a self link describing the executed query. `_embedded` may be omitted or contain an empty collection depending on representation and version; clients should handle both cases rather than assuming a first element always exists.

If a client requests a `page` exceeding total pages, the framework may return an empty page with corresponding metadata. This is not necessarily a request syntax error. Decide whether the contract accepts out-of-range empty pages or normalizes behavior differently, and test consistently.

A page size of 0 or a negative value is not a valid request under normal pagination rules. The server should apply resolver/configuration rules to normalize or reject invalid values and document the behavior.

## Pagination Performance and Stability

Pagination avoids returning all data in one response, but `Page<T>` may require a count query to calculate `totalElements` and `totalPages`. On large tables or complex filters, the count query can become a substantial cost.

Offset pagination can also produce duplicate or skipped results when data changes between two requests. For example, a client reads page 0 and then a new order is inserted at the top of the list before the client reads page 1; an item at the page boundary may be repeated.

Useful practices:

- Cap the maximum page size and pick a sensible default.
- Use stable sorting; add a unique key as a tie-breaker when multiple records share the same sort value.
- Create indexes matching common filters and sorts.
- Inspect execution plans for both the query and count query with production-scale data.
- Consider `Slice` or keyset/cursor pagination when total page counts are unnecessary or data volume is very large.

Spring Data REST paged repository responses rely on `Page` to publish total elements/pages. If a use case switches to cursor pagination, do not fabricate an artificial `totalPages`; design responses and navigation links appropriate for cursors.

## Projections and Per-Item Payload

Even when paginated, a collection response can become large if each item carries too many fields or relationships. Spring Data REST supports projections and excerpt projections to control the data displayed in collection and item representations. Choose projections based on client needs to shrink payloads while keeping required navigation links.

Projections change representation data; they do not change the meaning of page metadata. Clients can still use `page` and `_links` to browse the collection. If changing a projection alters fields a client depends on, treat it as a contract change and test compatibility.

## Testing Paged Repository Responses with MockMvc

Tests should verify the media type, embedded relation, page metadata, and navigation links. The example below assumes a fixture with five orders and a repository exported at `/orders`:

```java
import static org.hamcrest.Matchers.containsString;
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
class OrderRepositoryPagingTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsPageMetadataAndNextLink() throws Exception {
        mockMvc.perform(get("/orders")
                        .param("page", "0")
                        .param("size", "2")
                        .param("sort", "createdAt,desc")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.page.size").value(2))
                .andExpect(jsonPath("$.page.totalElements").value(5))
                .andExpect(jsonPath("$.page.totalPages").value(3))
                .andExpect(jsonPath("$.page.number").value(0))
                .andExpect(jsonPath("$._embedded.orders").isArray())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.next.href")
                        .value(containsString("page=1")));
    }

    @Test
    void lastPageHasNoNextLink() throws Exception {
        mockMvc.perform(get("/orders")
                        .param("page", "2")
                        .param("size", "2")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.page.number").value(2))
                .andExpect(jsonPath("$._links.prev.href").exists())
                .andExpect(jsonPath("$._links.next").doesNotExist());
    }
}
```

The fixture must contain exactly five orders and a deterministic sort order so that `totalPages=3` with `size=2`. If the collection relation is configured to something other than `orders`, update the JSONPath to match the actual relation. The last-page test assumes only three pages exist.

Also add tests for finders returning `Page`, filters preserved in `next` links, out-of-bounds page sizes, empty collections, and invalid sort parameters. These tests protect both the data and the navigation contract clients use.

## Security and Query Limits

An exported repository does not mean every client is permitted to read every page. Spring Security and repository exposure configurations must restrict endpoints by role, tenant, and data policy. Never rely on clients not knowing a URI to protect a repository.

Query parameters are also untrusted input. You should:

- Cap maximum `size`.
- Support only sort fields aligned with the API and database performance.
- Apply tenant/security filters across all pages and finders.
- Avoid returning entities with sensitive data in collection representations.
- Monitor queries with large offsets and expensive count queries.

`next` and `last` links are merely navigation hints. The server must still re-authenticate and re-authorize every followed request.

## Common Mistakes

| Issue | Consequence | Fix |
| --- | --- | --- |
| Repository method returns `List<T>` when page metadata is needed | Clients do not know total pages or total elements. | Use a method returning `Page<T>` and accepting `Pageable`. |
| Manually assembling the next page URL | Easy to drop sorts/filters or break when parameter names change. | Follow `_links.next` generated by the server. |
| Assuming `page` is 1-based | Clients request the wrong first page. | Spring Data uses 0-based indexing by default; verify your specific configuration. |
| Not capping `size` | Requests can cause heavy database and memory load. | Configure default and max page sizes. |
| Finder returns `Page` without documenting query parameters | Clients do not know how filters and paging combine. | Set clear paths/relations and document `@Param` and `Pageable`. |
| Assuming `_embedded` always has elements | Clients crash on empty collections. | Handle both missing `_embedded` and empty collections. |
| Unstable sorting | Items may repeat or be skipped between pages when data changes. | Use an ordering with a unique tie-breaker. |
| Using `@PageableDefault` to configure repository endpoints | Configuration does not apply to Spring Data REST's resolver. | Use `RepositoryRestConfiguration`. |

## Design Principles

- Use repositories returning `Page<T>` so Spring Data REST builds paged collection responses.
- Set paths and collection relations explicitly with `@RepositoryRestResource`.
- Use `page`, `size`, and `sort` according to the published contract.
- Read `_embedded`, `page` metadata, and `_links` instead of building URLs manually.
- Use finder methods returning `Page<T>` when paginated collection search is needed.
- Configure default/max page sizes and query parameter names through `RepositoryRestConfiguration`.
- Distinguish auto-published repository endpoints from custom MVC controllers using `PagedResourcesAssembler`.
- Check count queries, stable sorting, projections, and query limits.
- Test page metadata, embedded relations, navigation links, and empty cases.
- Protect repositories and every request with server-side authorization/filters.

Paged repository responses are how Spring Data REST publishes a large collection page by page with hypermedia. The repository supplies `Page<T>`; Spring Data REST generates embedded items, page metadata, and navigation links in HAL. Clients can display pagination state and follow `next`/`prev` links without depending on how the server builds query strings. When page size, sorting, filtering, and access control are configured clearly, repository endpoints both reduce integration code and provide a discoverable REST contract.
