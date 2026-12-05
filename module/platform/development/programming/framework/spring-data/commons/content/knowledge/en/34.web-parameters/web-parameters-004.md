# @PageableDefault, @SortDefault, and Fallback Values

## 1. Where Do Web Parameter Defaults Live?

In the **Web Parameters** chapter of the **SPRING_DATA_COMMONS** module, the two annotations `@PageableDefault` and `@SortDefault` help an endpoint behave deterministically when a client does not send complete pagination or sorting information.

For example, an order list API needs to return the first page, 25 items per page, ordered newest-first. Clients can still request a different page or different sort order according to the API contract.

The processing flow to distinguish:

~~~text
HTTP request query string
    → Spring Data Web argument resolver
    → Pageable or Sort
    → controller/service
    → repository and store query capabilities
~~~

These annotations configure **controller input**. They do not automatically limit all repository calls, determine auditing mechanisms, or guarantee that every data store can execute every sort option.

This article uses Spring MVC with Spring Data Web registered. In manually configured applications, support can be enabled via `@EnableSpringDataWebSupport`; in Spring Boot, confirm that the corresponding auto-configuration is active. The parsing edge cases below are illustrated according to the standard resolver of Spring Data Commons **3.5.1**, without assuming your project's version. [Spring Data Web support](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)

## 2. Distinguishing Three Types of Default Values

| Mechanism | Scope | Meaning |
| --- | --- | --- |
| `@PageableDefault` | One `Pageable` parameter | Declares default page, size, and optionally default sort |
| `@SortDefault` | One `Sort` parameter, or the sort part of `Pageable` | Declares default property, direction, and sort options |
| Fallback on the resolver | Parameters handled by that resolver | Provides values when there is no corresponding local declaration |

Annotation defaults are not identical to resolver defaults:

- `@PageableDefault` with no attributes specified has `page = 0`, `size = 10`, and no sort properties declared.
- The standard resolver without annotations or customization uses a fallback equivalent to `PageRequest.of(0, 20)`.

Therefore, adding an empty `@PageableDefault` can change the page size from 20 to 10. When you want a clear API contract, specify `size` explicitly. [PageableDefault API](https://docs.spring.io/spring-data/commons/docs/3.5.1/api/org/springframework/data/web/PageableDefault.html), [web resolver defaults](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)

## 3. Using @PageableDefault for an Endpoint

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;

// Signature of a controller method.
public void list(
        @PageableDefault(
                page = 0,
                size = 25,
                sort = {"createdAt", "id"},
                direction = Sort.Direction.DESC)
        Pageable pageable) {

    // Pass pageable into the appropriate query service.
}
~~~

The values written on the annotation become the defaults for that parameter:

| Attribute | How to read it |
| --- | --- |
| `page = 0` | First page in the 0-based internal numbering model |
| `size = 25` | Uses 25 items when the request omits size |
| `sort = {"createdAt", "id"}` | Prioritizes `createdAt`, then `id` |
| `direction = DESC` | Applies DESC to both properties |

`value` is an alias for `size`, so `@PageableDefault(25)` can be used; writing `size = 25` is easier to read when multiple attributes are present. Do not set conflicting values on both aliases. [PageableDefault declaration](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PageableDefault.html)

Note that `size = 25` is a default, not a maximum size. If the contract permits, a request `?size=60` can still receive a page size of 60.

From a business perspective, a useful default should return meaningful data when users first open a screen. For an order list, the first page in descending chronological order is usually easier to understand than a default page in the middle of the result set.

## 4. Using @SortDefault When Each Property Has Its Own Direction

A single `direction` in `@PageableDefault` applies uniformly to the list of properties. If you need `createdAt DESC` but `id ASC`, separate the sort declaration:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.SortDefault;

public void list(
        @PageableDefault(page = 0, size = 25)
        @SortDefault.SortDefaults({
                @SortDefault(
                        sort = "createdAt",
                        direction = Sort.Direction.DESC),
                @SortDefault(
                        sort = "id",
                        direction = Sort.Direction.ASC)
        })
        Pageable pageable) {

    // Default: createdAt DESC, then id ASC.
}
~~~

In versions supporting repeatable annotations, two consecutive `@SortDefault` annotations can be written instead of the `SortDefaults` container. Pick one consistent style. `value` of `@SortDefault` is an alias for `sort`; the default direction is ASC. `caseSensitive = false` creates a case-insensitive sort request, though actual effectiveness still needs verification at the store. [SortDefault API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/SortDefault.html)

A parameter accepting only `Sort` can also use the annotation:

~~~java
public void listForExport(
        @SortDefault(sort = "id", direction = Sort.Direction.ASC)
        Sort sort) {

    // Sort only describes ordering; it does not provide an item count limit.
}
~~~

For exports, you must separately design data limits, streaming, or batching. Declaring a default sort does not make a full-data read bounded.

## 5. Precedence Order: page/size and sort Have Two Processing Branches

### 5.1. Page and size

For requests with valid values:

1. Sent page or size values are used for their corresponding component.
2. A missing component comes from `@PageableDefault`, if the parameter has the annotation.
3. If there is no annotation, the missing component comes from the pageable resolver's fallback.

Do not think of `@PageableDefault` as a sparse property set merged field-by-field with global config. As soon as the annotation is present, the annotation's own defaults participate as well.

For example, if the application sets a global fallback of `PageRequest.of(0, 50)`:

~~~java
// A request missing size still uses the annotation's size = 10.
public void list(
        @PageableDefault(sort = "id")
        Pageable pageable) {
}
~~~

If the endpoint needs size 50, write `@PageableDefault(size = 50, sort = "id")`. Invalid requests also go through a separate normalization step, illustrated in Section 8. [Annotation or fallback selection branch, version 3.5.1](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/web/PageableHandlerMethodArgumentResolverSupport.java)

### 5.2. Sort

In the standard MVC resolver, sort is resolved separately and then combined into the pageable:

- When the request sends syntactically valid orders, they replace the default sort list.
- When no sort is sent, the sort resolver checks `@SortDefault` or its own sort fallback.
- If the sort resolver returns a result with orders, the pageable uses that result.
- If the sort resolver returns `Sort.unsorted()`, the pageable keeps the sort already present from `@PageableDefault` or the fallback pageable.

Therefore, when `@SortDefault` with properties and `@PageableDefault.sort` both appear, the sort with orders from the `@SortDefault` branch is used. The two lists do not concatenate automatically.

Similarly, a global fallback sort with orders can replace the sort in `@PageableDefault`. To keep declarations easy to follow, use `@PageableDefault` for page/size and `@SortDefault` for orders when an endpoint needs multiple directions. Do not use an empty sort annotation as a guaranteed way to clear all other sorts. [How sort is combined into pageable](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/web/PageableHandlerMethodArgumentResolver.java), [how default sort is constructed](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/web/SortHandlerMethodArgumentResolverSupport.java)

## 6. Reading Results Across Specific Requests

Suppose an endpoint uses:

~~~java
@PageableDefault(page = 0, size = 25)
@SortDefault.SortDefaults({
        @SortDefault(sort = "createdAt", direction = Sort.Direction.DESC),
        @SortDefault(sort = "id", direction = Sort.Direction.ASC)
})
Pageable pageable
~~~

The resolver uses standard parameter names, 0-based numbering, and has not hit any size limit:

| Query string | Internal page | Size | Resolved sort |
| --- | ---: | ---: | --- |
| No query | 0 | 25 | createdAt DESC, id ASC |
| `?page=2` | 2 | 25 | createdAt DESC, id ASC |
| `?size=8` | 0 | 8 | createdAt DESC, id ASC |
| `?page=1&size=8` | 1 | 8 | createdAt DESC, id ASC |
| `?sort=total,asc` | 0 | 25 | total ASC |
| `?sort=total,desc&sort=id,asc` | 0 | 25 | total DESC, id ASC |

The `?sort=total,asc` row is an easily misunderstood case: `id ASC` from the default **is not automatically retained**.

If the API requires a secondary key to distinguish equal `total` values, the application must append that key via its own policy. Annotations only supply the initial choice when the client does not select a sort.

The names `createdAt`, `total`, and `id` in the example are properties the query path intends to support. Do not assume they must be replaced with column names like `created_at` across all repositories.

## 7. Configuring Global Fallback and Size Limits

In a Spring Data Web configuration that supports customizers, you can declare:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.web.config
        .PageableHandlerMethodArgumentResolverCustomizer;

@Configuration
class PagingWebConfiguration {

    @Bean
    PageableHandlerMethodArgumentResolverCustomizer pagingDefaults() {
        return resolver -> {
            resolver.setFallbackPageable(PageRequest.of(0, 50));
            resolver.setMaxPageSize(100);
            resolver.setOneIndexedParameters(false);
        };
    }
}
~~~

In this configuration, an endpoint without annotations receives fallback size 50; an endpoint declaring `@PageableDefault(size = 25)` still has default size 25. The size limit of 100 is a separate setting.

Choose a single place to manage global policy to avoid duplicate configurations that are hard to trace. When using Spring Boot's configuration mechanism, consider interactions with manual web configuration rather than assuming all settings apply simultaneously. [Extension points for web resolvers](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.web)

An appropriate page size limit helps control the amount of data per read. It does not automatically bound the cost of:

- The count query used to produce `Page` total elements.
- A sort lacking a suitable index.
- Very large offsets on deep pages.
- Entity-to-DTO conversion that triggers additional queries.
- A query accessing large amounts of data before applying the limit.

For APIs requiring stable performance, evaluate both the actual query and the data module's capabilities. Choose `Page`, `Slice`, or another strategy based on the API's metadata needs.

## 8. Missing, Empty, and Malformed Inputs Are Not Entirely Identical

Do not publish a rule stating "invalid parameters will always return 400" if you are only using the standard resolver.

This section's example uses `@PageableDefault(page = 3, size = 25)`, 0-based numbering, and max size 100. The following results reflect parsing behavior in version 3.5.1:

| Request | Page | Size |
| --- | ---: | ---: |
| No query | 3 | 25 |
| `?page=` | 3 | 25 |
| `?page=abc` | 0 | 25 |
| `?page=-2` | 0 | 25 |
| `?size=abc` | 3 | 25 |
| `?size=0` | 3 | 25 |
| `?size=500` | 3 | 100 |

A page string that cannot be parsed as a number may be normalized to 0 instead of falling back to the default page 3. For an invalid or non-positive size, the resolver uses the appropriate fallback size. This is why inputs must be validated per the application's contract rather than treating all unusable inputs as the same fallback branch. [Parsing and limit enforcement, version 3.5.1](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/web/PageableHandlerMethodArgumentResolverSupport.java)

For sort, a request with no parameter or only an empty `sort=` enters the default branch of the standard sort resolver in the illustrated version. Do not use `sort=` as an implicit convention to request unsorted results. If the API needs that mode, design an explicit option. [Handling missing and empty sort](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.1/src/main/java/org/springframework/data/web/SortHandlerMethodArgumentResolver.java)

If the contract requires rejecting `page=abc`, validate raw values or use a custom resolver before information is normalized. By the time the controller only receives `Pageable`, it may no longer be able to distinguish page 0 sent by the client from page 0 caused by a parsing error.

Invalid values placed in annotations are programmer configuration errors. For example, `@PageableDefault(size = 0)` is not a way to request "unpaged".

## 9. Defaults Do Not Replace Sort Property Validation

Consider the request:

~~~http
GET /orders?sort=internalRiskScore,desc
~~~

Even when the endpoint defaults to sorting by `createdAt`, the client requested a different property. The fact that the resolver can build a `Sort` does not prove that the property exists, is allowed to be exposed, or is efficient to query.

An example policy:

- Accept only `createdAt`, `total`, and `id`.
- Always include `id` as a tie-breaker key when earlier keys are equal.
- Reject out-of-contract properties with a clear error response.
- Set explicit policies for sort options not yet supported by the backend.

You can normalize after resolution:

~~~java
import java.util.Set;

import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

final class OrderPagingPolicy {

    private static final Set<String> ALLOWED =
            Set.of("createdAt", "total", "id");

    private OrderPagingPolicy() {
    }

    static Pageable normalize(Pageable incoming) {
        if (incoming.isUnpaged()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Endpoint requires pagination");
        }

        Sort sort = incoming.getSort();

        for (Sort.Order order : sort) {
            if (!ALLOWED.contains(order.getProperty())) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_REQUEST,
                        "Unsupported sort property");
            }
        }

        if (sort.getOrderFor("id") == null) {
            sort = sort.and(Sort.by(Sort.Order.asc("id")));
        }

        return PageRequest.of(
                incoming.getPageNumber(),
                incoming.getPageSize(),
                sort);
    }
}
~~~

This is an illustrative policy chosen by the application, not behavior generated automatically by `@SortDefault`. It needs to be called before passing `pageable` to a service or repository.

The function preserves accepted orders and appends `id` if missing. With request `sort=total,desc`, the result has `total DESC, id ASC`. When the request already includes `id`, the function does not change `id`'s direction.

A unique secondary key makes ordering deterministic among equal values at query time. It does not guarantee data will not shift between two reads when concurrent inserts, updates, or deletes occur. Pagination strategy and consistency level must be chosen according to actual requirements.

## 10. Controller Example to Observe Binding Results

The controller below only returns resolved metadata, convenient for testing annotations without needing database access. The example uses Java 17 or later:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.SortDefault;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PagingProbeController {

    @GetMapping("/paging-probe")
    PagingView inspect(
            @PageableDefault(page = 0, size = 25)
            @SortDefault.SortDefaults({
                    @SortDefault(
                            sort = "createdAt",
                            direction = Sort.Direction.DESC),
                    @SortDefault(
                            sort = "id",
                            direction = Sort.Direction.ASC)
            })
            Pageable pageable) {

        List<OrderView> orders = new ArrayList<>();
        pageable.getSort().forEach(order ->
                orders.add(new OrderView(
                        order.getProperty(),
                        order.getDirection().name())));

        return new PagingView(
                pageable.getPageNumber(),
                pageable.getPageSize(),
                orders);
    }

    public record PagingView(
            int page, int size, List<OrderView> sort) {
    }

    public record OrderView(String property, String direction) {
    }
}
~~~

Example output when there is no query string:

~~~json
{
  "page": 0,
  "size": 25,
  "sort": [
    {"property": "createdAt", "direction": "DESC"},
    {"property": "id", "direction": "ASC"}
  ]
}
~~~

When connecting to business logic, the controller should pass `pageable` through the endpoint's policy and then invoke the service. The repository must provide a query path supporting the corresponding pagination and sorting. Projections that change the returned data type also do not automatically make every property sortable; evaluate the specific query.

The probe example demonstrates how to inspect binding results; it does not prove execution capability for a query in JPA, MongoDB, JDBC, or another module.

## 11. Testing Annotation Contracts

You can test the resolver with standalone MockMvc without starting a database:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.data.web.PageableHandlerMethodArgumentResolver;
import org.springframework.data.web.SortHandlerMethodArgumentResolver;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

class PagingProbeControllerTest {

    private MockMvc mvc;

    @BeforeEach
    void setUp() {
        var sortResolver = new SortHandlerMethodArgumentResolver();
        var pageableResolver =
                new PageableHandlerMethodArgumentResolver(sortResolver);
        pageableResolver.setMaxPageSize(100);

        mvc = MockMvcBuilders
                .standaloneSetup(new PagingProbeController())
                .setCustomArgumentResolvers(pageableResolver)
                .build();
    }

    @Test
    void missingParametersUseEndpointDefaults() throws Exception {
        mvc.perform(get("/paging-probe"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.page").value(0))
                .andExpect(jsonPath("$.size").value(25))
                .andExpect(jsonPath("$.sort.length()").value(2))
                .andExpect(jsonPath("$.sort[0].property")
                        .value("createdAt"))
                .andExpect(jsonPath("$.sort[0].direction").value("DESC"))
                .andExpect(jsonPath("$.sort[1].property").value("id"))
                .andExpect(jsonPath("$.sort[1].direction").value("ASC"));
    }

    @Test
    void explicitSortReplacesDefaultOrders() throws Exception {
        mvc.perform(get("/paging-probe")
                        .param("page", "2")
                        .param("size", "8")
                        .param("sort", "total,asc"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.page").value(2))
                .andExpect(jsonPath("$.size").value(8))
                .andExpect(jsonPath("$.sort.length()").value(1))
                .andExpect(jsonPath("$.sort[0].property").value("total"))
                .andExpect(jsonPath("$.sort[0].direction").value("ASC"));
    }

    @Test
    void sizeCannotExceedResolverMaximum() throws Exception {
        mvc.perform(get("/paging-probe").param("size", "500"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.size").value(100));
    }
}
~~~

The code snippets are test design examples, not confirmation of having run successfully in a specific environment. Tests require JUnit 5, Spring Test, and corresponding JSON libraries in the project using them.

Besides the three scenarios above, an application's test matrix should consider:

| Group | Evidence needed |
| --- | --- |
| Missing parameters | Endpoint defaults are used |
| Only page or only size sent | The remaining component has the correct value |
| Multi-direction sort | Order sequence is preserved properly |
| Empty sort | Behavior matches the chosen contract |
| Malformed page/size | Normalized or rejected per actual policy |
| Disallowed property | Does not reach queries outside the API scope |
| Global configuration | Customizer is registered and actually applied |
| Integration query | Store executes sort, pagination, and expected result type |

Standalone MockMvc in the example manually registers the resolver. It does not prove Spring Boot loaded the customizer in the application context. To test that configuration part, you need a test using the application's appropriate context.

## 12. Common Design Mistakes

| Practice | Consequence | Adjustment |
| --- | --- | --- |
| Using `@PageableDefault(size = 25)` as a hard limit | Clients can still request a larger size | Configure max size or an endpoint policy |
| Adding only `@PageableDefault(sort = "id")` expecting global size | Size may become 10 | Specify size explicitly per contract |
| Expecting request sort to append to default sort | Tie-breaker key may disappear | Normalize allowed orders and add required tie-breaker key |
| Treating successful parsing as valid property | Errors may appear in query or expose out-of-contract choices | Validate against supported property list |
| Catching query errors and returning an empty list | Clients misinterpret it as no data | Keep meaningful error responses |
| Placing annotation on a service expecting auto-binding | No argument resolution step happens at service layer | Place on handler parameter or construct `Pageable` manually |
| Using default sort to guarantee immutable pages | Concurrent data can still shift | Design an appropriate reading and consistency strategy |
| Testing by calling the Java method directly | Bypasses the web resolver | Use tests that include the HTTP binding step |

## 13. Self-Check

1. Why might `Pageable pageable` without annotations use size 20, while adding an empty `@PageableDefault` uses size 10?
2. How should annotations be declared if an endpoint needs `createdAt DESC, id ASC`?
3. With the defaults above, does the request `?sort=total,asc` still include the `id` order?
4. What should be done if `id` must appear even when the client sends its own sort?
5. Why does `size = 25` not replace `setMaxPageSize(100)`?
6. After receiving a normalized `Pageable`, can a controller always tell whether the client sent `page=abc`?
7. Why is testing binding not sufficient to conclude the store can execute the query?
8. How does a standalone test that registers resolvers differ from a test of the application's real web configuration?

A clear endpoint must separately define defaults when clients omit values, client override permissions, and mandatory limits. `@PageableDefault` together with `@SortDefault` express the defaults; the resolver, application policy, and data module together determine the final behavior.
