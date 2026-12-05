# Enabling @EnableSpringDataWebSupport

## 1. Role in the Web Parameters Chapter

A product listing API typically receives requests like:

```http
GET /products?page=1&size=15&sort=name,asc&sort=id,asc
```

The controller needs to understand the page index, page size, and sort order, then pass those requirements down to the query layer. If every controller manually parses strings, converts types, and constructs pagination objects, endpoints easily end up using inconsistent conventions.

In the **SPRING_DATA_COMMONS** module, `@EnableSpringDataWebSupport` is the activation point for integration between **Spring MVC** and Spring Data abstractions. The annotation belongs to the package:

```java
import org.springframework.data.web.config.EnableSpringDataWebSupport;
```

Once the configuration is loaded, the integrated components can convert HTTP parameters into `Pageable` and `Sort`, and support converting identifiers into domain objects via repositories. The activation scope is described in [EnableSpringDataWebSupport API](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/web/config/EnableSpringDataWebSupport.html).

This lesson focuses on configuration and behavior at the HTTP boundary. Concepts such as CRUD, derived queries, projections, Query by Example, metadata, and auditing still apply at the data layer according to the capabilities of each storage module. The web annotation does not automatically add those query capabilities to repositories.

After this lesson, you can:

- Choose the appropriate activation approach for manually configured MVC or Spring Boot.
- Explain the path from query parameters to `Pageable` and `Sort`.
- Configure defaults, page size limits, and page numbering conventions.
- Distinguish between parameter binding, repository querying, and response representation.
- Identify cases where sort validation or explicit ID handling is needed.

## 2. Enabled Components

| Component | Role at the web layer | Conditions or limitations |
| --- | --- | --- |
| `PageableHandlerMethodArgumentResolver` | Builds `Pageable` for a controller parameter from the request | Must be registered into MVC's argument resolver infrastructure |
| `SortHandlerMethodArgumentResolver` | Builds `Sort` from sort parameters | The application still needs to validate sort keys against the API contract |
| `DomainClassConverter` | Converts an identifier into a repository-managed domain object | Requires an eligible repository and ID type conversion capability |
| Spring HATEOAS integration when the library is present | Supports resolvers and assemblers for link-bearing representations | Does not automatically add links to every response |

JSON support components may also be registered depending on dependencies and data modules. Do not assume that adding the annotation makes every data type of every store readable or writable over HTTP. See the [annotation Javadoc](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/web/config/EnableSpringDataWebSupport.html).

Pagination processing flow:

```text
HTTP request: page, size, sort
               |
               v
Spring MVC selects controller and resolves method parameters
               |
               v
Pageable resolver coordinates with Sort resolver
               |
               v
Pageable(pageNumber=1, pageSize=15, sort=name ASC)
               |
               v
Controller -> service -> appropriate repository
               |
               v
Query result -> DTO and pagination metadata -> HTTP response
```

Creating a `Pageable` does not yet execute a data query. A service or repository must receive this object and apply it to a read operation.

There are three separate configuration parts:

| Responsibility | Responsible part |
| --- | --- |
| Receiving requests and invoking controllers | Spring MVC |
| Reading `Pageable`, `Sort`, or converting IDs to domain objects | Spring Data web support |
| Creating repositories and accessing the database | Storage module together with persistence configuration |

Enabling web support does not automatically create a `DataSource`, `EntityManager`, MongoDB connection, or repository beans. The annotation also does not automatically expose repositories as REST endpoints; the application still needs controllers or another API publishing mechanism.

## 3. Enabling in Manually Configured Spring MVC

### 3.1. Dependencies and Application Context

The application needs Spring MVC and Spring Data Commons in compatible versions. If accessing real data, you must add the corresponding storage module and configure its repositories. Use your platform's dependency management to keep versions aligned.

Example for an application that manages MVC configuration explicitly:

```java
package example.catalog;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.web.config.EnableSpringDataWebSupport;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

@Configuration
@EnableWebMvc
@EnableSpringDataWebSupport
public class CatalogWebConfiguration {
}
```

The class must be registered in the application context serving `DispatcherServlet`, such as through the application's import or configuration registration mechanism. A class outside the scope loaded into the context enables nothing.

`@EnableWebMvc` sets up explicit MVC infrastructure; `@EnableSpringDataWebSupport` adds Spring Data integration to that infrastructure. This configuration approach is illustrated in the [Commons web support documentation](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html).

If the application already has an MVC configuration, integrate the annotation into the existing configuration. Controllers, services, and repositories still must be registered separately; the class above only illustrates enabling web support.

### 3.2. Spring MVC Scope

This lesson covers Spring MVC on the Servlet stack. For WebFlux, you must use the resolver and configuration mechanism appropriate for the reactive stack of your version. You cannot assume that simply adding an MVC configuration annotation properly configures a reactive application.

Similarly, being able to resolve `Pageable` does not prove that a reactive repository has a method returning `Page<T>` like a synchronous repository. Check the query contract for each storage module.

## 4. The Spring Boot Case

In a Boot application using Servlet MVC, when the required dependencies are present and auto-configuration conditions are met, Boot typically configures Spring Data web support out of the box. A controller can then receive `Pageable` without adding the annotation manually. [Boot 3.x SpringDataWebAutoConfiguration](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/autoconfigure/data/web/SpringDataWebAutoConfiguration.html) describes this auto-configuration as equivalent to enabling Spring Data web support.

How to choose:

1. With manually configured MVC, explicitly use `@EnableSpringDataWebSupport`.
2. With Boot where auto-configuration is active, prefer the configuration provided by Boot.
3. When replacing with manual configuration, verify the actual resolvers and which settings remain applied.

Do not add `@EnableWebMvc` to a Boot application just to receive `Pageable`. That annotation switches to explicit MVC management and can alter the MVC conveniences that Boot is configuring.

Boot's auto-configuration has conditions related to the presence of `PageableHandlerMethodArgumentResolver`. If manual configuration creates the resolver, part of the auto-configuration may back off. Therefore, do not assume Boot properties still control a manually registered resolver. See the [auto-configuration conditions](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/autoconfigure/data/web/SpringDataWebAutoConfiguration.html).

Example properties when using the auto-configuration approach:

```yaml
spring:
  data:
    web:
      pageable:
        default-page-size: 20
        max-page-size: 100
        one-indexed-parameters: false
      sort:
        sort-parameter: sort
```

The limit `100` is an application policy in the example, not a framework default. Property names are described in the [Boot 3.5 configuration appendix](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

This YAML snippet is a learning example; it is not the content of a lesson metadata file.

## 5. From Query Parameters to Pageable and Sort

### 5.1. Basic Conventions

When the resolver has not been customized and there is no default annotation on the method parameter:

| Parameter | Meaning | Basic convention |
| --- | --- | --- |
| `page` | Page index | Starts at `0`, default `0` |
| `size` | Maximum number of items per page | Default `20` |
| `sort` | Property and sort direction | Can be repeated to express multiple orders |

Request:

```http
GET /products?page=1&size=15&sort=name,asc&sort=id,desc
```

Carries information equivalent to:

```java
PageRequest.of(
    1,
    15,
    Sort.by(
        Sort.Order.asc("name"),
        Sort.Order.desc("id")
    )
);
```

`PageRequest` and `Sort` belong to package `org.springframework.data.domain`. Page `1` is the second page. With offset-based pagination, the corresponding starting position is `1 * 15 = 15`.

The parameter `sort=name,id,asc` expresses the same ascending direction for both properties. When different directions are needed, use separate `sort` parameters. Conventions are presented in the [argument resolver section of the Commons documentation](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html).

In a typical controller signature, you do not need `@RequestBody` or `@RequestParam` on `Pageable`. The object is constructed from the request by a dedicated resolver rather than read as a JSON object.

### 5.2. Defaults at the Endpoint

Illustrative signature snippet:

```java
@GetMapping("/products")
public Object list(
        @PageableDefault(size = 20, sort = "id") Pageable pageable) {
    return productQueries.findPage(pageable);
}
```

`productQueries` here is an injected query dependency. Section 7 presents a fuller web layer. `@PageableDefault` belongs to `org.springframework.data.web.PageableDefault`.

The annotation provides defaults when the request lacks corresponding information; it does not force every request to use that exact size. For example, a client can still send `size=5` unless another policy prevents it.

Two easily confused defaults:

- A standard resolver without an annotation on the parameter uses a default size of `20`.
- `@PageableDefault` itself without specifying `size` has a value of `10`.

Therefore, `@PageableDefault(sort = "id")` can simultaneously change the default size to `10`. Write `size` explicitly when the endpoint contract wants `20`. See the [PageableDefault API](https://docs.spring.io/spring-data/jpa/reference/data-commons/3.5/api/java/org/springframework/data/web/PageableDefault.html).

When only sorting is needed, you can accept `Sort` on its own:

```java
@GetMapping("/product-options")
public Object options(
        @SortDefault(sort = "name", direction = Sort.Direction.ASC)
        Sort sort) {
    return productQueries.findOptions(sort);
}
```

This is another illustrative snippet; `findOptions` is an application operation, not a default Spring Data method. The related imports are `org.springframework.data.domain.Sort` and `org.springframework.data.web.SortDefault`.

`Sort` does not contain a page number or page size. `Pageable` already has `getSort()`, so you usually do not need to accept an extra `Sort` for the same list. The resolver reading information from the request or annotation is described in the [SortHandlerMethodArgumentResolver API](https://docs.spring.io/spring-data/commons/reference/3.5/api/java/org/springframework/data/web/SortHandlerMethodArgumentResolver.html).

## 6. Customizing Resolvers and Input Limits

### 6.1. Customizer When Explicitly Using the Annotation

You can use a customizer to adjust the built-in resolver:

```java
package example.catalog;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.web.config.EnableSpringDataWebSupport;
import org.springframework.data.web.config.PageableHandlerMethodArgumentResolverCustomizer;

@Configuration
@EnableSpringDataWebSupport
public class CatalogDataWebConfiguration {

    @Bean
    PageableHandlerMethodArgumentResolverCustomizer pageableCustomizer() {
        return resolver -> {
            resolver.setFallbackPageable(PageRequest.of(0, 20));
            resolver.setMaxPageSize(100);
            resolver.setOneIndexedParameters(false);
        };
    }
}
```

This is an alternative to the minimal activation section, integrated into a consistent MVC configuration. If choosing Boot auto-configuration, start with the corresponding properties and add a customizer when specific needs arise.

| Setting | Effect |
| --- | --- |
| `setFallbackPageable(...)` | Chooses the fallback pagination when there is no suitable default on the parameter |
| `setMaxPageSize(100)` | Limits the page size accepted by the resolver |
| `setOneIndexedParameters(false)` | Keeps the convention that requests start at page `0` |

The API also allows changing parameter names and the delimiter. See [PageableHandlerMethodArgumentResolverSupport](https://docs.spring.io/spring-data/commons/docs/3.5.5/api/org/springframework/data/web/PageableHandlerMethodArgumentResolverSupport.html).

Resolver limits only affect input passing through that resolver. Background jobs or internal services that manually construct `PageRequest.of(0, 10000)` are not constrained by this HTTP configuration.

### 6.2. The 1-Indexed Convention Applies Only to HTTP Input

If you choose `setOneIndexedParameters(true)`, a request with `page=1` represents the first page. The internal `Pageable` still has a `0`-based index.

Do not subtract `1` again in the controller when the resolver has already converted it. Also do not assume response metadata will automatically switch entirely to a `1`-based convention; the application needs to explicitly design the response contract.

### 6.3. Binding Does Not Replace Validation

The resolver may fall back to defaults or normalize certain unsuitable values. Therefore, you should not advertise that every invalid `page` or `size` value automatically receives `400 Bad Request`.

If the contract requires returning `400` for any `size` exceeding `100`, an explicit request validation layer is required. `setMaxPageSize(100)` is intended to cap the resolved size; the controller may only see the capped value rather than the original value.

Decide on the behavior for invalid requests first, then verify it at the HTTP level. Do not use internal persistence provider errors as your public contract.

## 7. Controller with an Explicit Sort Policy

The example assumes the application has a bean implementing `ProductQueries`. This is the application's query port, implemented by a service or data adapter; web support does not create that bean automatically.

The adapter can use a repository from JPA, MongoDB, or another module, as long as the chosen operation supports the pagination contract. The example uses a Java record and `org.springframework.data.web.PagedModel`, available since Commons 3.3. Older projects need an equivalent custom response DTO.

```java
package example.catalog;

import java.util.Set;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedModel;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/products")
public class ProductController {

    private static final Set<String> ALLOWED_SORTS =
            Set.of("id", "name", "createdAt");

    private final ProductQueries queries;

    public ProductController(ProductQueries queries) {
        this.queries = queries;
    }

    @GetMapping
    public PagedModel<ProductView> list(
            @PageableDefault(size = 20, sort = "id") Pageable pageable) {

        Sort sort = pageable.getSort();

        for (Sort.Order order : sort) {
            if (!ALLOWED_SORTS.contains(order.getProperty())) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_REQUEST,
                        "Unsupported sort property: "
                                + order.getProperty());
            }
        }

        if (sort.getOrderFor("id") == null) {
            sort = sort.and(Sort.by("id"));
        }

        Pageable effectivePageable = PageRequest.of(
                pageable.getPageNumber(),
                pageable.getPageSize(),
                sort);

        Page<ProductView> result = queries.findPage(effectivePageable);
        return new PagedModel<>(result);
    }

    public record ProductView(Long id, String name) {
    }

    public interface ProductQueries {
        Page<ProductView> findPage(Pageable pageable);
    }
}
```

Four application decisions in the example:

1. Requests that do not specify pagination info use size `20` and sort `id ASC`.
2. The API accepts only the three published sort keys.
3. If `id` is missing, the controller appends `id ASC` to break ties among equal values.
4. The result is wrapped in `PagedModel<ProductView>` to represent content alongside pagination metadata.

`id` must be unique in the dataset to act as a tie-breaker for ordering. This makes pagination more stable when many records share the same name, though it does not create a snapshot across multiple requests. Data changes between two reads can still cause offset pagination results to shift.

The example assumes `id`, `name`, and `createdAt` are also property names understood by the query layer. If the API uses different names, such as `created_at`, the adapter needs to map them to supported properties. The allowed key list and mapping must be maintained together with the API contract.

`Sort` only contains sorting instructions. Receiving it does not prove that the property exists, is allowed to be accessed, or is efficiently supported by the data store. Validating early avoids passing unsupported requests down to the query layer.

If calling controller methods directly instead of over HTTP, you must ensure pagination preconditions yourself. The page size limit from the previous section resides in the web resolver.

## 8. Connecting Pageable Down to the Repository

Commons provides the shared contract; execution resides in the storage module. For a synchronous repository supporting both CRUD and pagination, the interface shape can be:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.PagingAndSortingRepository;

interface ProductRepository
        extends CrudRepository<Product, Long>,
                PagingAndSortingRepository<Product, Long> {
}
```

`Product` represents a domain model mapped to the data store. Declaring the interface is not enough to configure persistence. In modern Spring Data versions, explicitly declare the needed contracts rather than assuming every paging interface also provides all CRUD operations.

An adapter implementing `ProductQueries` can call `repository.findAll(pageable)`, then use `Page.map(...)` to convert domain objects to `ProductView`. If using a conditional derived query, the adapter must choose a method accepting `Pageable` and apply both the condition and pagination.

A request that also includes `status=ACTIVE` does not automatically become a repository condition just because the controller has `Pageable`. The application still needs to read the filter, validate its value, and pass it down to the appropriate query. Similarly, web support does not automatically build Query by Example, select projections, or populate auditing fields.

Evaluate separately:

- Does the query apply pagination and sorting at the data layer?
- Does returning `Page<T>` require a count query, and is its cost acceptable?
- If you only need to know whether more data exists, is the `Slice<T>` contract more suitable?
- Does the data store support the sort fields and case-sensitivity handling advertised by the API?

Successful binding only confirms parameter reading. Correctness of the result also depends on querying, mapping, and business policies.

## 9. DomainClassConverter: From ID to Domain Object

Web support can also support a signature like:

```java
@GetMapping("/products/{id}")
public ProductView detail(@PathVariable("id") Product product) {
    return new ProductView(product.getId(), product.getName());
}
```

This is another illustrative snippet, assuming the `Product` domain class, DTO, and matching repository have already been declared. `@PathVariable` belongs to `org.springframework.web.bind.annotation.PathVariable`.

With the request `/products/42`, the conversion process essentially needs to convert the string `"42"` to the ID type, locate the repository for `Product`, perform an ID lookup, and supply the result to the MVC parameter.

Current documentation states the repository must implement `CrudRepository` to be eligible for discovery by the converter. See the [DomainClassConverter section in the Commons documentation](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html).

This style reduces lookup boilerplate in suitable scenarios. However, the application still must define behavior when the ID has the wrong type, the object does not exist, or the user lacks read permission.

The converter does not enforce tenant isolation, resource ownership, or business rules. The conversion query may run before the controller method body executes. When you need to query by both ID and tenant or explicitly control `404` and `403`, it is usually better to accept the ID explicitly:

```java
@GetMapping("/products/{id}")
public ProductView detail(@PathVariable("id") Long id) {
    return productService.findVisibleProduct(id);
}
```

`productService` is an application service that performs a properly scoped lookup and converts to a DTO. This keeps the business flow explicit in code.

## 10. Multiple Pageables and Response Representation

### 10.1. Distinguishing Multiple Parameter Sets

A screen with two lists can use `@Qualifier` from `org.springframework.beans.factory.annotation.Qualifier`:

```java
@GetMapping("/dashboard")
public Object dashboard(
        @Qualifier("products") Pageable productPage,
        @Qualifier("orders") Pageable orderPage) {
    return dashboardService.load(productPage, orderPage);
}
```

`dashboardService` represents an application dependency. Request using the default delimiter:

```http
GET /dashboard?products_page=0&products_size=5&products_sort=name,asc&orders_page=2&orders_size=10&orders_sort=id,desc
```

Do not add two undistinguished `Pageable` parameters and expect the resolver to guess they belong to two tables. Qualifier prefix rules are described in the [web support documentation](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html).

### 10.2. Separating Parameter Reading from JSON Writing

Argument resolvers decide how a request is converted into `Pageable` or `Sort`. Serialization decides how data and metadata are sent back. These two directions are configured separately.

Since Commons 3.3, you can wrap `Page<T>` with `org.springframework.data.web.PagedModel<T>`, as in the controller in Section 7. This is a simple pagination DTO described in the [PagedModel API](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/web/PagedModel.html).

Illustrative response with `37` total records, page size `15`, reading the second page:

```json
{
  "content": [
    { "id": 21, "name": "Keyboard" },
    { "id": 35, "name": "Mouse" }
  ],
  "page": {
    "size": 15,
    "number": 1,
    "totalElements": 37,
    "totalPages": 3
  }
}
```

`content` lists only two representative items to keep the example short. Metadata must be generated from actual query results, not inferred merely from query parameters.

With explicit annotation configuration, you can automatically convert `PageImpl` representation:

```java
import static org.springframework.data.web.config.EnableSpringDataWebSupport
        .PageSerializationMode.VIA_DTO;

@Configuration
@EnableSpringDataWebSupport(pageSerializationMode = VIA_DTO)
class CatalogWebConfiguration {
}
```

This snippet reuses the `Configuration` and `EnableSpringDataWebSupport` imports from the earlier configuration section; this is an alternative option, not a second configuration class to declare with the same name.

`pageSerializationMode` has existed since Commons 3.3. The API describes the backward-compatible default as `DIRECT` and recommends DTO representation or explicit conversion. See the [annotation API](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/web/config/EnableSpringDataWebSupport.html).

Wrapping explicitly with `PagedModel` makes the response type clear at the endpoint and does not require changing the activation mode just because one endpoint needs a different representation.

Do not confuse `org.springframework.data.web.PagedModel` with `org.springframework.hateoas.PagedModel`. The Commons type serves simple representation; the HATEOAS type serves hypermedia models. Having HATEOAS in dependencies is not enough for every response to automatically include links; an appropriate model or assembler is needed.

## 11. Hands-on Observation of HTTP Behavior

With the controller from Section 7, an active `ProductQueries` bean, and a page size limit of `100`, send the following requests in turn:

| Request | What to observe |
| --- | --- |
| `GET /products` | Page `0`, size `20`, sort `id ASC` |
| `GET /products?page=1&size=5` | Second page, at most `5` items |
| `GET /products?sort=name,desc` | Application policy appends `id ASC` |
| `GET /products?sort=name,asc&sort=id,desc` | Keeps `name ASC`, then `id DESC` |
| `GET /products?sort=internalCost,desc` | Example controller returns `400` before calling the query port |
| `GET /products?size=10000` | Observe resolver cap; do not assume `400` by default |

In a learning environment, set a breakpoint at the start of the controller to inspect `getPageNumber()`, `getPageSize()`, and `getSort()`. Then inspect `effectivePageable` to see the sort policy appended by the application.

To test activation in isolation, you can use a dummy query bean in your practice configuration that returns a `Page` constructed from fixed data. When switching to a real repository, verify additionally that pagination and sorting reach the query layer.

Observing binding helps isolate MVC issues; it does not replace verifying data store capabilities.

## 12. Common Pitfalls

| Symptom | Cause to check | How to handle |
| --- | --- | --- |
| MVC cannot resolve `Pageable` | Configuration not loaded or resolver not registered | Check the context serving `DispatcherServlet` |
| Annotation is present but endpoint still fails | Controller, service, or repository is not registered | Check beans and persistence configuration separately |
| Boot properties do not take effect as expected | Manual resolver or auto-configuration backed off | Identify the active resolver and customization source |
| First page is off by one | Mixing `0`-based and `1`-based conventions | Unify the contract; do not convert twice |
| Default size becomes `10` | `@PageableDefault` without `size` declared | Specify the value explicitly at the endpoint |
| Sort binds successfully but query fails | Sort key is not on the model or not supported | Validate keys and map before querying |
| Converting ID to domain fails | Missing eligible repository or ID type cannot be converted | Check mapping; consider accepting ID explicitly |
| Pagination JSON changes after upgrade | Depending on implementation structure | Use appropriate `PagedModel` or a DTO with a clear contract |

When implementing a new endpoint, ask yourself: who activates the resolver, which parameters are accepted, where do defaults come from, which limits are enforced, where is sorting validated, and which repository actually receives `Pageable`? These questions connect `@EnableSpringDataWebSupport` configuration to the API behavior observed by users.
