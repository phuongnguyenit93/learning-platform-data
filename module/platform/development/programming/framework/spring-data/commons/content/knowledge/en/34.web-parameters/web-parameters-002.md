# PageableHandlerMethodArgumentResolver and SortHandlerMethodArgumentResolver

## Purpose and Scope

A list endpoint typically receives page number, page size, and sort order from the URL. In Spring Data Commons, the two classes connecting those web parameters to the data access abstraction are:

- `PageableHandlerMethodArgumentResolver`: creates the `Pageable` argument for a controller method.
- `SortHandlerMethodArgumentResolver`: creates the `Sort` argument and also provides the sorting part to the pageable resolver.

This lesson belongs to the **Web Parameters** chapter of the **SPRING_DATA_COMMONS** module. The focus is Spring MVC: how binding works, request syntax, default values, configuration, and responsibility boundaries. The examples use Java 17 or later and assume Spring MVC and Spring Data Web Support are already set up.

After this lesson, you can design an endpoint that accepts pagination and sorting, explain the result produced by the resolver, and pass that metadata to the appropriate repository. You will also distinguish Commons's shared abstraction from the execution capabilities of individual modules such as JPA, JDBC, or MongoDB.

## 1. Where Does the Resolver Sit in a Request?

Consider the request:

~~~http
GET /products?page=2&size=15&sort=price,desc&sort=id,asc
~~~

The processing flow can be visualized as follows:

~~~mermaid
flowchart LR
    A["HTTP Request"] --> B["Spring MVC selects handler"]
    B --> C["Resolvers create Pageable and Sort"]
    C --> D["Controller receives arguments"]
    D --> E["Apply query policy"]
    E --> F["Store module repository"]
    F --> G["Result and response DTO"]
~~~

There are three distinct objects:

| Object | What information does it carry? | Does it contain query data yet? |
|---|---|---|
| `Sort` | Sort properties, directions, and options | No |
| `Pageable` | Pagination request and accompanying `Sort` | No |
| `Page<T>` | Contents of one page and result metadata, including total elements/pages | Yes |

The resolver does not call a repository to look up products. Nor does it know in advance how many matching products exist. The resolver's job is to produce input values for the handler; the data access layer then interprets them into operations supported by the store.

A controller having `Pageable` does not mean the data has already been paginated. If the code ignores that argument and calls an operation that fetches all data, successful binding will not limit the results.

Refer to the contracts of [Pageable](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Pageable.html) and [Page](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html).

## 2. Enabling Spring Data Web Support

In a Spring MVC application configured in Java, you can enable Spring Data web support:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;

@Configuration
@EnableSpringDataWebSupport
public class DataWebConfiguration {
}
~~~

This snippet assumes Spring MVC infrastructure already exists. The annotation registers web support components, including the two resolvers under discussion. It does not configure a database or automatically create implementations for every repository.

In a Spring Boot application, auto-configuration may already provide the corresponding support when classpath and configuration conditions are met. Check the actual configuration before adding another set of resolvers. Having the Spring Data Commons dependency on the classpath alone does not prove that any given MVC configuration has registered the resolvers.

Controller parameters are usually declared directly with the interface:

~~~java
public Object list(Pageable pageable) {
    // Handle the list request.
}
~~~

This is only a signature illustration, not a complete implementation. You do not need to add `@RequestParam` to `Pageable` for this mechanism to work. `@RequestParam` serves a different parameter resolution mechanism; nor do you use `@RequestBody` if the contract is to read `page`, `size`, and `sort` from the query string.

Registration details are in [EnableSpringDataWebSupport](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/config/EnableSpringDataWebSupport.html). The rest of the lesson assumes the resolvers are properly registered in the application.

## 3. A Controller to Directly Observe Binding Results

The controller below returns metadata for learning and testing without querying a database. Save the types in the example into appropriate Java source units when practicing.

~~~java
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/probe")
public class PagingProbeController {

    @GetMapping("/page")
    public PageView page(Pageable pageable) {
        return new PageView(
            pageable.getPageNumber(),
            pageable.getPageSize(),
            pageable.getOffset(),
            describe(pageable.getSort())
        );
    }

    @GetMapping("/sort")
    public List<OrderView> sort(Sort sort) {
        return describe(sort);
    }

    private static List<OrderView> describe(Sort sort) {
        return sort.stream()
            .map(order -> new OrderView(
                order.getProperty(),
                order.getDirection().name(),
                order.isIgnoreCase()
            ))
            .toList();
    }

    public record OrderView(
        String property,
        String direction,
        boolean ignoreCase
    ) {
    }

    public record PageView(
        int page,
        int size,
        long offset,
        List<OrderView> orders
    ) {
    }
}
~~~

With the request:

~~~http
GET /probe/page?page=2&size=15&sort=price,desc&sort=id,asc
~~~

the expected metadata is:

~~~json
{
  "page": 2,
  "size": 15,
  "offset": 30,
  "orders": [
    {
      "property": "price",
      "direction": "DESC",
      "ignoreCase": false
    },
    {
      "property": "id",
      "direction": "ASC",
      "ignoreCase": false
    }
  ]
}
~~~

With a standard paged pageable:

~~~text
offset = pageNumber × pageSize
~~~

Page 2 in 0-based indexing is the third page. `offset = 30` only represents the requested starting position. It is not evidence that the resolver has read or skipped 30 records in the database.

This controller example assumes the fallback is a paged pageable. If you intentionally configure a `Pageable.unpaged()` fallback, you must handle `isUnpaged()` before calling accessors that only make sense for paged requests.

## 4. Syntax of page and size

When the resolver has not been customized and there is no custom default annotation on the parameter:

| Query string | Request represented |
|---|---|
| No parameters passed | Page 0, size 20 |
| `?page=0&size=10` | First page, at most 10 items as requested |
| `?page=1&size=10` | Second page, offset 10 |
| `?page=3` | Page 3, using default size |
| `?size=50` | First page, size 50 if within configured limit |

These are the defaults of Spring Data Web Support; application configuration can change them. Do not assume every Spring Boot project uses these exact values.

`size` is the requested size, not a guarantee that the result will always have that many elements. The last page can be shorter. A page outside the data range can be empty; the resolver does not know the actual data to automatically raise a "page not found" error.

The default query string contract is described in [Spring Data Commons Web Support](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html).

### Pageable Already Contains the Sort Part

If a controller receives `Pageable pageable`, read the sort orders with:

~~~java
Sort sort = pageable.getSort();
~~~

Usually there is no need to add a separate `Sort` argument just to re-read that same `sort` parameter. If both are declared without distinguishing namespaces, they may read from the same query string source. Clarify the purpose of each argument.

Defaulting to no sort does not mean the database guarantees returning data ordered by ID. Natural order or the order observed across a few runs is not a stable contract.

## 5. Sort Syntax and Precedence

A common expression is `sort=property,direction`:

~~~http
GET /probe/sort?sort=name,asc
GET /probe/sort?sort=price,desc
~~~

Multiple `sort` parameters can be used:

~~~http
GET /probe/sort?sort=price,desc&sort=id,asc
~~~

Intended meaning:

1. Primary sort by price descending.
2. When prices are equal, secondary sort by ID ascending.

The order of `Sort.Order` entries matters. Two lists `price DESC, id ASC` and `id ASC, price DESC` are not equivalent.

Properties sharing the same direction can be placed in one expression:

~~~http
GET /probe/sort?sort=name,id,asc
~~~

When different directions are desired, use separate parameters like the `price` and `id` example. Do not arbitrarily combine multiple property–direction pairs into a single value and expect the parser to interpret them pairwise.

### Case-Insensitive Sorting Is a Conditional Request

The syntax can express a request to ignore case:

~~~http
GET /probe/sort?sort=name,asc,ignorecase
~~~

The resolver creates the corresponding metadata. Whether the store can apply that request to the data type, collation, or query expression in use must be verified at the integration layer. Do not assume this option makes sense for every property, such as a numeric field.

`Sort.Order` also has options in the Java API. The existence of a Java method does not automatically turn its name into a valid query string token. When designing URL syntax, use the syntax actually supported by the configured resolver.

See the [Sort](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Sort.html) abstraction and parser configuration options in [SortHandlerMethodArgumentResolverSupport](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/SortHandlerMethodArgumentResolverSupport.html).

## 6. Accepting Sort Standalone

An endpoint that only needs sorting can accept `Sort` directly, like `/probe/sort` in the first example:

~~~http
GET /probe/sort?sort=name,asc&sort=id,desc
~~~

In that endpoint, the client sending `page` and `size` as well does not trigger pagination, because the handler neither accepts nor uses `Pageable`.

A repository method accepting `Sort` usually expresses a request to retrieve results in that order, while limiting the count must be designed separately. Therefore, do not replace a paginated endpoint with a sort-only endpoint when the dataset can be large.

Another mistake is a controller receiving `Sort` while the service creates a new `Sort.by("id")` and ignores the input. The resolver still works; the bug is that metadata is not propagated across layers.

If the application intentionally enforces a fixed order, document that contract instead of advertising that the endpoint lets clients choose arbitrary sorting.

## 7. Setting Endpoint-Specific Defaults

### 7.1. PageableDefault

`@PageableDefault` configures default values for one argument:

~~~java
import java.util.Map;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.web.bind.annotation.GetMapping;

// Method placed inside a @RestController.
@GetMapping("/products/defaults")
public Map<String, Object> defaults(
    @PageableDefault(
        page = 0,
        size = 25,
        sort = "name",
        direction = Sort.Direction.ASC
    ) Pageable pageable
) {
    return Map.of(
        "page", pageable.getPageNumber(),
        "size", pageable.getPageSize(),
        "sort", pageable.getSort().toString()
    );
}
~~~

When no parameters are passed, this endpoint receives the first page, size 25, and defaults to sorting by name. When valid values are passed for individual parts, the resolver uses the corresponding inputs.

Two different defaults must be distinguished:

- The resolver's fallback when there is no custom configuration: typically page 0, size 20.
- The default value of the `size` attribute in the `@PageableDefault` annotation itself: 10.

Therefore, adding `@PageableDefault` without declaring `size` can change the endpoint's default size. Explicitly declaring `size` usually makes the contract easier for readers to understand.

This annotation provides defaults; it does not lock the page size to 25 and is not a maximum limit. See [PageableDefault](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PageableDefault.html).

### 7.2. SortDefault and Multiple Default Directions

When defaults involve multiple properties with different directions, use `@SortDefault.SortDefaults`:

~~~java
import java.util.Map;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.SortDefault;
import org.springframework.web.bind.annotation.GetMapping;

// Method placed inside a @RestController.
@GetMapping("/products/recent")
public Map<String, Object> recent(
    @PageableDefault(size = 25)
    @SortDefault.SortDefaults({
        @SortDefault(
            sort = "createdAt",
            direction = Sort.Direction.DESC
        ),
        @SortDefault(
            sort = "id",
            direction = Sort.Direction.ASC
        )
    }) Pageable pageable
) {
    return Map.of(
        "page", pageable.getPageNumber(),
        "size", pageable.getPageSize(),
        "sort", pageable.getSort().toString()
    );
}
~~~

In this example, the default size and the default order are declared separately. `@SortDefault` can also be used on a standalone `Sort` argument.

A sort default is not a mandatory appended order after the client's sort. If the client sends `sort=price,desc`, do not expect `id ASC` in the annotation to always be appended automatically. If business logic needs a final tie-breaker key, add it via application policy.

Avoid declaring the same sort policy across multiple annotations in overlapping, confusing ways. The annotation contract is in [SortDefault](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/SortDefault.html).

## 8. Multiple Pageables or Sorts in One Handler

One screen may display two tables requiring independent pagination. Use `@Qualifier` to distinguish them:

~~~java
import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.domain.Pageable;
import org.springframework.web.bind.annotation.GetMapping;

// Method placed inside a @RestController.
@GetMapping("/dashboard")
public Map<String, Object> dashboard(
    @Qualifier("products") Pageable products,
    @Qualifier("suppliers") Pageable suppliers
) {
    return Map.of(
        "productPage", products.getPageNumber(),
        "productSize", products.getPageSize(),
        "productSort", products.getSort().toString(),
        "supplierPage", suppliers.getPageNumber(),
        "supplierSize", suppliers.getPageSize(),
        "supplierSort", suppliers.getSort().toString()
    );
}
~~~

The corresponding request with the default underscore delimiter:

~~~http
GET /dashboard?products_page=1&products_size=10&products_sort=name,asc&suppliers_page=0&suppliers_size=5&suppliers_sort=id,desc
~~~

`products_sort` goes into `products.getSort()`; `suppliers_sort` goes into the suppliers pageable. The namespace principle also applies to multiple standalone `Sort` arguments.

The query name is not implicitly derived from the Java variable name `products`; in the example, the namespace is specified by `@Qualifier("products")`. Renaming the variable while keeping the qualifier does not change the API.

Do not declare two undistinguished `Pageable` parameters and expect Spring to automatically know which parameter controls which table. Having the controller receive two objects does not replace a clear URL contract.

The qualifier mechanism and resolver coordination are shown in the [PageableHandlerMethodArgumentResolver](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/web/PageableHandlerMethodArgumentResolver.java) source code.

## 9. Customizing Resolvers with Customizers

You can register customizer beans when using a Spring Data Web Support configuration that supports them:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.web.config.PageableHandlerMethodArgumentResolverCustomizer;
import org.springframework.data.web.config.SortHandlerMethodArgumentResolverCustomizer;

@Configuration
public class PagingPolicyConfiguration {

    @Bean
    PageableHandlerMethodArgumentResolverCustomizer pageableCustomizer() {
        return resolver -> {
            resolver.setFallbackPageable(PageRequest.of(0, 20));
            resolver.setMaxPageSize(100);
        };
    }

    @Bean
    SortHandlerMethodArgumentResolverCustomizer sortCustomizer() {
        return resolver -> resolver.setSortParameter("order");
    }
}
~~~

In this illustrative configuration:

- Requests providing no pagination information use the corresponding fallback if there is no parameter-specific default annotation.
- Page size is capped at 100.
- The sort parameter is renamed from `sort` to `order`.

The following request uses the customized name:

~~~http
GET /probe/page?page=1&size=30&order=price,desc
~~~

This is an alternative configuration to the examples using defaults, not a requirement to change contracts mid-way within the same API.

Customizers must be applied to the exact resolver instances serving requests. If the application creates its own resolver outside Spring Data configuration, the mere existence of customizer beans does not guarantee that instance was customized.

Group related settings into one clear policy instead of relying on unmanaged ordering across multiple customizer beans of the same type. The two corresponding callbacks are [PageableHandlerMethodArgumentResolverCustomizer](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/config/PageableHandlerMethodArgumentResolverCustomizer.html) and [SortHandlerMethodArgumentResolverCustomizer](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/config/SortHandlerMethodArgumentResolverCustomizer.html).

### Customizations to Understand Correctly

| Setting | Effect |
|---|---|
| `setPageParameterName("p")` | Reads page number from `p` |
| `setSizeParameterName("limit")` | Reads size from `limit` |
| `setOneIndexedParameters(true)` | Interprets the first HTTP page as 1 |
| `setMaxPageSize(100)` | Sets the upper cap on accepted page size |
| `setPrefix("search_")` on pageable resolver | Adds a prefix to page and size parameters |
| `setQualifierDelimiter("_")` | Controls the qualifier namespace separator |
| `setSortParameter("order")` on sort resolver | Renames the sort parameter |
| `setPropertyDelimiter(";")` on sort resolver | Changes the delimiter within sort expressions |

The prefix on the pageable resolver does not automatically change the prefix of the sort parameter. If you change the qualifier delimiter, keep both resolvers consistent so the same pageable reads the expected parameters.

Pageable-side setters are described in [PageableHandlerMethodArgumentResolverSupport](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PageableHandlerMethodArgumentResolverSupport.html).

## 10. 1-Indexed Pages in HTTP, 0-Indexed in Pageable

Suppose we add to the pageable customizer:

~~~java
resolver.setOneIndexedParameters(true);
~~~

Then:

| HTTP Request | `pageable.getPageNumber()` | With `size=10`, offset |
|---|---:|---:|
| `page=1` | 0 | 0 |
| `page=2` | 1 | 10 |
| `page=3` | 2 | 20 |

This setting changes how the index is read from the request. It does not change `PageRequest`'s internal convention to 1-based indexing.

A common mistake is enabling this mode and then subtracting 1 again in the controller. Once the argument has already been built correctly by the resolver, the extra subtraction shifts to the wrong page.

If the API response also needs to use 1-based page numbers, define it explicitly in the response DTO and convert intentionally. Do not assume changing HTTP input automatically changes all output metadata.

Also document clearly which convention the frontend uses to send page numbers. An API whose requests are 1-based while responses silently remain 0-based easily causes bugs when users switch pages or copy URLs.

## 11. Binding Does Not Mean Strict Validation

Standard resolvers may normalize some values instead of always returning `400 Bad Request`:

- A page value that cannot be parsed as a number may be handled as 0.
- An invalid page size may fall back to the default size.
- A size exceeding the cap may be reduced to the configured ceiling.

Do not build a contract that says "every invalid input returns 400" solely based on using `Pageable`. If the contract requires rejecting invalid raw input, handle it at a layer that still sees the original request values before normalization, or via an appropriate custom resolver.

Validation on the `Pageable` object after binding only sees the normalized result. For example, if a client sends size 100000 and the resolver caps it to 100, downstream layers cannot tell from 100 what the original request actually sent.

Specific behavior should be tested against your application's version and configuration. The source code of [PageableHandlerMethodArgumentResolverSupport](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/web/PageableHandlerMethodArgumentResolverSupport.java) helps cross-check fallback and capping mechanisms.

### Sort Property Names Also Need Their Own Policy

The parser creating `Sort.Order` is not responsible for ensuring property names are allowed on a specific endpoint. Nor should a mistyped direction token be assumed to always cause an immediate binding error.

Unexpected input can become a property name and only be discovered when the query layer processes it. Therefore, define an allowlist of permitted sort names and test invalid cases rather than using database errors as your validation contract.

You can cross-check parameter reading in [SortHandlerMethodArgumentResolver](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/web/SortHandlerMethodArgumentResolver.java) and expression parsing in [SortHandlerMethodArgumentResolverSupport](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/web/SortHandlerMethodArgumentResolverSupport.java).

## 12. Applying an Endpoint Sort and Pagination Policy

The following example is a custom-designed application policy, not a Spring Data default:

- Allow only the public keys `id`, `name`, `price`, and `created`.
- Map the public key `created` to the `createdAt` property.
- Reject duplicate sorting on the same property and reject case-insensitive requests.
- Append `id ASC` if the client did not select ID to break ties among equal values.
- Limit size and offset according to the example's query budget.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public final class ProductPagePolicy {

    private static final int MAX_SIZE = 100;
    private static final long MAX_OFFSET = 100_000L;

    private static final Map<String, String> PROPERTIES = Map.of(
        "id", "id",
        "name", "name",
        "price", "price",
        "created", "createdAt"
    );

    private ProductPagePolicy() {
    }

    public static Pageable normalize(Pageable requested) {
        if (requested.isUnpaged()) {
            throw badRequest("Pagination is required");
        }

        if (requested.getPageSize() > MAX_SIZE) {
            throw badRequest("Page size exceeds the endpoint limit");
        }

        if (requested.getOffset() > MAX_OFFSET) {
            throw badRequest("Requested offset is too large");
        }

        List<Sort.Order> orders = new ArrayList<>();
        Set<String> seen = new HashSet<>();

        for (Sort.Order order : requested.getSort()) {
            String property = PROPERTIES.get(order.getProperty());

            if (property == null) {
                throw badRequest("Unsupported sort property");
            }

            if (!seen.add(property)) {
                throw badRequest("Duplicate sort property");
            }

            if (order.isIgnoreCase()) {
                throw badRequest("Ignore-case sorting is not supported");
            }

            orders.add(new Sort.Order(
                order.getDirection(),
                property
            ));
        }

        if (!seen.contains("id")) {
            orders.add(Sort.Order.asc("id"));
        }

        return PageRequest.of(
            requested.getPageNumber(),
            requested.getPageSize(),
            Sort.by(orders)
        );
    }

    private static ResponseStatusException badRequest(String message) {
        return new ResponseStatusException(
            HttpStatus.BAD_REQUEST,
            message
        );
    }
}
~~~

With `sort=price,desc`, the policy produces `price DESC, id ASC`. With `sort=created,desc`, the property passed down to the repository is `createdAt`. With `sort=internalCost,asc`, the endpoint rejects it according to the example's contract.

When using this policy, the endpoint's default annotation must also use public keys, such as `sort = "created"`. If the annotation used `createdAt` while the mapping table only accepts `created`, the default input itself would be rejected.

The thresholds 100 and 100000 should be chosen based on real requirements, not copied as a general performance guarantee. The policy does not replace tenant filtering or data access permission checks; those belong in the query or appropriate business layer.

An ID key creates deterministic ordering when primary values are equal, but offset pagination can still shift when data is inserted or deleted between two requests. If the business case requires traversing a continuously changing set with stricter guarantees, consider snapshot, cursor, or keyset mechanisms as supported by the store.

## 13. Passing Metadata Down to the Repository Properly

In the Commons abstraction, a repository capable of pagination can provide the contract:

~~~java
import org.springframework.data.repository.PagingAndSortingRepository;

// Product is a domain type mapped according to the store module in use.
public interface ProductRepository
    extends PagingAndSortingRepository<Product, Long> {
}
~~~

This is an illustrative signature for the repository layer; it assumes the `Product` type and store module configuration already exist. A service can apply the policy and call:

~~~java
Pageable effective = ProductPagePolicy.normalize(requested);
Page<Product> page = repository.findAll(effective);
~~~

The variables `requested` and `repository` above are service input and dependency. Do not manually fetch all data and then use `subList` to simulate pagination for a large query.

`PagingAndSortingRepository` provides the contract, while implementation generation and query execution depend on the store module. Do not assume that adding this interface creates paging support for infrastructure that does not support it.

In modern Spring Data generations, paging repositories and CRUD repositories are contracts to be combined as needed. Do not rely on assuming every paging interface automatically provides all CRUD methods. See [PagingAndSortingRepository](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/PagingAndSortingRepository.html).

### Request Metadata vs. Result Metadata

The input `Pageable` does not yet have `totalElements`. When a service needs a `Page<T>` with the total number of elements, the store module may need extra work to determine the total; it is not always just a single simple read operation.

If you only need to know whether a next slice exists, you can consider `Slice` in supported repository contracts. This is a query design decision, not an option that makes the resolver compute the total automatically.

For public responses, proactively define the JSON structure. For example:

~~~java
import java.util.List;

import org.springframework.data.domain.Page;

public record PageResponse<T>(
    List<T> content,
    int page,
    int size,
    long totalElements,
    int totalPages
) {
    public static <T> PageResponse<T> from(Page<T> source) {
        return new PageResponse<>(
            source.getContent(),
            source.getNumber(),
            source.getSize(),
            source.getTotalElements(),
            source.getTotalPages()
        );
    }
}
~~~

`T` should be a DTO/projection that the API intentionally exposes publicly. This response example uses 0-based page numbering. If the contract chooses a different numbering scheme, perform the conversion in one explicit place.

## 14. Testing Resolvers with MockMvc

Merely calling `controller.page(PageRequest.of(...))` directly does not test reading the query string. To test the HTTP boundary, you can use MockMvc.

In standalone setup, you must register the resolvers to be used. The example below uses `PagingProbeController` from Section 3:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.data.web.PageableHandlerMethodArgumentResolver;
import org.springframework.data.web.SortHandlerMethodArgumentResolver;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.standaloneSetup;

class PagingResolverTest {

    private MockMvc mvc;

    @BeforeEach
    void setUp() {
        SortHandlerMethodArgumentResolver sortResolver =
            new SortHandlerMethodArgumentResolver();

        PageableHandlerMethodArgumentResolver pageableResolver =
            new PageableHandlerMethodArgumentResolver(sortResolver);

        pageableResolver.setMaxPageSize(100);

        mvc = standaloneSetup(new PagingProbeController())
            .setCustomArgumentResolvers(
                pageableResolver,
                sortResolver
            )
            .build();
    }

    @Test
    void bindsPageAndSeveralSortOrders() throws Exception {
        mvc.perform(get("/probe/page")
                .param("page", "2")
                .param("size", "15")
                .param("sort", "price,desc", "id,asc"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.page").value(2))
            .andExpect(jsonPath("$.size").value(15))
            .andExpect(jsonPath("$.offset").value(30))
            .andExpect(jsonPath("$.orders[0].property")
                .value("price"))
            .andExpect(jsonPath("$.orders[0].direction")
                .value("DESC"))
            .andExpect(jsonPath("$.orders[1].property")
                .value("id"))
            .andExpect(jsonPath("$.orders[1].direction")
                .value("ASC"));
    }

    @Test
    void usesResolverFallback() throws Exception {
        mvc.perform(get("/probe/page"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.page").value(0))
            .andExpect(jsonPath("$.size").value(20));
    }

    @Test
    void capsPageSize() throws Exception {
        mvc.perform(get("/probe/page")
                .param("page", "1")
                .param("size", "1000"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.size").value(100))
            .andExpect(jsonPath("$.offset").value(100));
    }
}
~~~

The example requires JUnit, spring-test, and the ability to convert responses to appropriate JSON. This is practice code for learners, not proof that a specific store application has been tested.

An important detail is passing the same `sortResolver` into the pageable resolver and registering it for standalone `Sort` arguments. If the two places use two differently configured instances, an endpoint accepting `Sort` and an endpoint accepting `Pageable` may interpret the same URL differently.

Standalone setup tests the resolvers passed directly into the test. It does not prove that the real application's customizer beans or auto-configuration were applied. When you need to test bean registration, use a test with the corresponding application context.

Both setup approaches are presented in [Spring Framework — Configuring MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc/hamcrest/setup.html).

## 15. Additional Cases to Cover When Practicing

| Scenario | What to verify |
|---|---|
| No parameters passed | Fallback matches the endpoint contract |
| `@PageableDefault` present | Custom defaults are applied |
| Only `page` or only `size` passed | The remaining part uses the correct default |
| Multiple `sort` parameters | Precedence order and direction of each order are preserved |
| 1-based HTTP indexing enabled | HTTP page 1 yields internal page 0 |
| `sort` renamed to `order` | Both `Sort` arguments and sort inside `Pageable` follow the same contract |
| Two qualifiers | Each namespace controls the right argument |
| Very large or mistyped size | Normalization behavior matches the published policy |
| Disallowed sort property | Policy rejects before invoking the query |
| Sorting via public key | Maps to the right domain property |
| Page with no data | Empty response still preserves contract metadata |
| Query on real store | Sorting, limits, totals, and mapping work properly |

The final checks require a real repository integration layer. MockMvc does not prove suitable database indexes, good query plans, or that a store supports every sort option.

A reasonable size limit also does not automatically make every query cheap. Deep offsets, unindexed sorting, or complex filter conditions can still consume significant resources.

## 16. Distinguishing Spring MVC from WebFlux

The two classes in the title are resolvers belonging to the Spring MVC branch. Spring Data has corresponding classes for WebFlux, such as `ReactivePageableHandlerMethodArgumentResolver` and `ReactiveSortHandlerMethodArgumentResolver`.

Do not take MVC configuration and assume it applies to WebFlux. Inspect the web infrastructure in use and the resolvers actually registered.

Whether the request is handled by MVC or WebFlux, `Pageable` and `Sort` remain metadata. Creating them does not turn a synchronous repository into a reactive one and does not add pagination capability to a store.

Refer to [ReactivePageableHandlerMethodArgumentResolver](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/ReactivePageableHandlerMethodArgumentResolver.html) to recognize this boundary.

## 17. Quick Diagnostics and Practice Exercises

| Symptom | What to check |
|---|---|
| Spring cannot create the `Pageable` argument | Is the resolver registered in the right MVC context? |
| Adding annotation changes default size | Are you hitting `PageableDefault`'s default of 10? |
| Frontend is always off by one page | Are HTTP and internal page numbering conventions aligned? |
| Sort in `Pageable` differs from standalone `Sort` | Do both resolvers share the same configuration? |
| Client sends large size without receiving 400 | Is the resolver capping to the ceiling instead of strict validation? |
| Sorting by unknown property causes query error | Was a sort allowlist enforced before the repository? |
| Multiple tables paginate together | Are qualifiers and per-table query names properly separated? |
| Ordering shifts between pages | Is there a tie-breaker key and concurrent data changes? |
| Endpoint has `Pageable` but still loads everything | Does the service actually pass `pageable` into the query? |
| Standalone test passes, real app fails | Did the test skip the application's bean registration configuration? |

Practice exercises:

1. Build a metadata-observing controller and call a URL with two sort parameters.
2. Set endpoint-specific defaults, then compare with the resolver's fallback.
3. Cap size at 100 and verify behavior when the client sends 1000.
4. Create a handler with two pageables distinguished by qualifiers.
5. Enable 1-based HTTP page indexing, and check the internal page and response.
6. Add a public sort key policy, key mapping, and append ID when needed.
7. Connect a repository of a supported store, and verify metadata is used in the query.
8. Explicitly document the contract for invalid requests, empty pages, and data changing between reads.

What you should be able to explain after practicing is: **the resolver converts web parameters into pagination/sorting requests; the application decides the permitted policy; the store module repository executes the query; and the response presents the results according to the API contract**.
