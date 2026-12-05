# DomainClassConverter for Converting an ID to an Entity

## 1. The Problem in the Web Parameters Chapter

Suppose an application has an endpoint for reading a product:

```http
GET /products/42
```

The value `42` in the URL is a string. The controller needs a product object stored in the data store. The familiar approach is accepting the ID and looking it up:

```java
@GetMapping("/products/{id}")
public ProductView detail(@PathVariable("id") Long id) {
    return productService.findById(id);
}
```

`productService` and `ProductView` above are application components. For simple lookup cases, Spring Data can perform the conversion step as Spring MVC prepares the parameter:

```java
@GetMapping("/products/{id}")
public ProductView detail(@PathVariable("id") Product product) {
    return ProductView.from(product);
}
```

The component enabling that mechanism is `DomainClassConverter`, belonging to the package:

```java
org.springframework.data.repository.support.DomainClassConverter
```

The converter accepts an input convertible to a domain class's ID type, then uses that domain class's repository to look up the object. This is a feature of **SPRING_DATA_COMMONS**, described in the [DomainClassConverter API](https://docs.spring.io/spring-data/jpa/reference/data-commons/3.5/api/java/org/springframework/data/repository/support/DomainClassConverter.html).

In the lesson title, "entity" refers to a domain object managed by a repository. This concept is not exclusive to JPA. Storage capability, identifier mapping, and query execution still belong to the specific data module.

After this lesson, you can:

- Explain the two steps: converting a string to an ID, then an ID to an entity.
- Configure the necessary MVC integration and repository.
- Use a domain object in `@PathVariable` or `@RequestParam`.
- Distinguish malformed ID errors from nonexistent resources.
- Choose between the converter and a service accepting an ID when explicit authorization, tenancy, or transaction boundaries are needed.

## 2. Mechanism: Type Conversion and Lookup Are Two Distinct Steps

With a repository managing `Product` whose ID type is `Long`, the main flow can be visualized as follows:

```text
GET /products/42
        |
        v
Spring MVC extracts path variable value: "42"
        |
        v
Conversion infrastructure receives target type: Product
        |
        v
Repository metadata identifies ID type: Long
        |
        v
ConversionService converts "42" -> 42L
        |
        v
Repository performs lookup by ID
        |
        v
Product or not-found result
        |
        v
MVC checks parameter requirement
        |
        v
Invoke controller method if binding succeeds
```

`DomainClassConverter` participates in Spring's conversion infrastructure. It differs from the resolver dedicated to creating `Pageable`: here the parameter is still a path variable or request parameter read by MVC, while the target conversion type is a domain class.

You can use the following pseudocode to remember the idea; this is not the framework implementation:

```java
Long id = conversionService.convert(rawValue, Long.class);
Product product = productRepository.findById(id).orElse(null);
```

The Commons 3.5 implementation uses repository metadata, `ConversionService`, and the intermediate `RepositoryInvoker` helper; when the ID lookup yields no result, the entity conversion branch returns `null`. See the [official DomainClassConverter source code](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/repository/support/DomainClassConverter.java).

Three practical consequences:

1. **Conversion can trigger data access.** This is not merely in-memory string parsing.
2. **The ID type comes from metadata.** The controller does not decide whether the ID is `Long`, `UUID`, or another type based solely on variable name.
3. **The controller runs after parameter resolution.** If conversion fails, a breakpoint inside the controller body may never be hit.

The query result is a domain object according to the repository's contract. With JPA, whether it is managed or detached depends on the active persistence context and transaction; that is not a property guaranteed by the converter.

## 3. Prerequisites for Use

### 3.1. Web Support Must Be Active

For a manually configured Spring MVC application, you can enable it with:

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

The configuration class must be loaded into the application context serving MVC. Controllers and repositories must also be registered by the application.

The web support annotation registers integration that helps MVC convert request parameters or path variables to domain types. Activation and repository requirements are stated in the [Commons web support documentation](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions-web.html).

If a Spring Boot application on the Servlet stack already has Spring Data web support configured by auto-configuration, manual activation configuration is usually unnecessary. Do not add `@EnableWebMvc` just to use the converter in Boot; keep MVC management consistent with the application. This lesson focuses on the MVC processing path and does not assume that configuration applies verbatim to WebFlux.

### 3.2. A Suitable Repository Must Exist

The example uses the common contract:

```java
package example.catalog;

import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository extends CrudRepository<Product, Long> {

    Optional<Product> findByIdAndTenantId(Long id, Long tenantId);
}
```

Current web support documentation states that the repository must implement `CrudRepository` to be eligible for discovery by the converter. Using this contract makes the ID lookup operation the example relies on explicit.

Merely declaring a `Product` class is not enough. The storage module must create the repository bean with the right domain and ID metadata. Enabling web support does not automatically configure a database or generate repositories when persistence configuration is missing.

The `findByIdAndTenantId` method in the example is an application-specific query. The converter does not automatically choose it simply because it exists; a later section uses this method to illustrate scoped lookup through a service.

### 3.3. Concrete Domain Example with JPA

To give the code snippets a consistent model throughout, the following example chooses JPA and application-assigned IDs:

```java
package example.catalog;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    private Long id;

    private Long tenantId;

    private String name;

    protected Product() {
    }

    public Product(Long id, Long tenantId, String name) {
        this.id = id;
        this.tenantId = tenantId;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getName() {
        return name;
    }
}
```

A working practice application still needs compatible JPA dependencies, persistence configuration, entity and repository scanning, and sample data. The constructor above takes an ID directly because the example does not configure ID generation.

The `jakarta.persistence` annotations are a choice for the JPA example. When using MongoDB or JDBC, replace them with the appropriate model and mapping. Commons's identifier-to-domain-object conversion contract still needs to be evaluated alongside that module's capabilities.

## 4. Using in Controllers and Returning DTOs

### 4.1. Response DTO

```java
package example.catalog;

public record ProductView(Long id, String name) {

    public static ProductView from(Product product) {
        return new ProductView(product.getId(), product.getName());
    }
}
```

The example uses a Java record to represent read data. The DTO only exposes `id` and `name`; the `tenantId` field remains for internal data scoping within the application.

The converter resolves the controller's **input**. Converting an entity to a response DTO is a separate decision, keeping the HTTP contract from depending directly on the entire persistence model.

### 4.2. Path Variables and Request Parameters

```java
package example.catalog;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/products")
public class ProductController {

    @GetMapping("/{id}")
    public ProductView detail(@PathVariable("id") Product product) {
        return ProductView.from(product);
    }

    @GetMapping("/lookup")
    public ProductView lookup(@RequestParam("id") Product product) {
        return ProductView.from(product);
    }
}
```

Two illustrative requests:

```http
GET /products/42
GET /products/lookup?id=42
```

Both supply an identifier to convert to `Product`. The static mapping `/lookup` expresses a lookup endpoint using a query parameter; the `/{id}` mapping expresses an identifier in the path.

Writing names explicitly in `@PathVariable("id")` and `@RequestParam("id")` makes the relationship to the request easy to read and avoids relying on inferring Java parameter names from compiler settings.

The controller does not inject a repository, yet a query still occurs in the processing flow. When reading code, inspect parameter signatures as well to recognize this data access.

Both methods above illustrate the found-data case. Not-found behavior must be designed as in Section 6, especially because these parameters are currently `required` by default.

## 5. Which Identifier Does the Converter Always Look Up By?

The path variable name does not determine which property is used to find the data.

Example:

```java
@GetMapping("/products/by-code/{code}")
public ProductView byCode(@PathVariable("code") Product product) {
    return ProductView.from(product);
}
```

This snippet does not automatically call `findByCode`. With `ProductRepository` managing `Product` and ID type `Long` above, the string in `code` must still be convertible to `Long` and is used as the ID.

If you want to look up by a business code such as `SKU-001`, accept the string and call a service using a code-based query:

```java
@GetMapping("/products/by-code/{code}")
public ProductView byCode(@PathVariable("code") String code) {
    return productService.findByBusinessCode(code);
}
```

This is an alternative option; do not register two methods with the same mapping at the same time. `productService` and `findByBusinessCode` are application components to implement.

Nor must the identifier field in Java always be named `id`. If the domain has a property `pk` marked as the identifier and an ordinary property named `id`, the CRUD `findById` operation targets the `pk` identifier. This reserved method rule is explained in the [defining query methods documentation](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html).

Distinguish three things:

| Component | Role |
| --- | --- |
| HTTP variable name, such as `id` or `code` | Identifies the value extracted from the request |
| ID type in repository metadata | Determines how conversion works and which identifier CRUD uses |
| Derived query, such as `findByCode` | Expresses a query the application chooses to invoke explicitly |

Renaming an HTTP parameter does not make the converter switch automatically from CRUD to a derived query, Query by Example, or projection.

## 6. Malformed IDs and Nonexistent Entities

### 6.1. Cases That Are Not Identical

Suppose the repository has ID type `Long`:

| Scenario | What happens | Decision needed |
| --- | --- | --- |
| `/products/42`, product exists | Converts ID and lookup succeeds | Map entity to appropriate response |
| `/products/abc` | Cannot convert string to `Long` | Return input error via exception handling mechanism |
| `/products/999`, no product | Converts ID successfully but lookup finds nothing | Define nonexistent resource policy |
| Omitting `id` for `/products/lookup` | Missing required request parameter | Handle missing parameter error |
| Calling `/products` when only `/{id}` is declared | No segment to match that mapping | Depends on other mappings in the application |

`CrudRepository.findById` returns `Optional.empty()` when the object is not found. That is a lookup result, not an HTTP decision. See the [findById contract](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html).

### 6.2. Why Doesn't 404 Happen Automatically?

The converter does not automatically throw a business-meaning exception saying "product does not exist". With the implementation described, a not-found result can become `null`.

MVC also checks parameter requirements after conversion. A required `@PathVariable` or `@RequestParam` parameter can be rejected before the controller is invoked if conversion produces `null`. The [MVC type conversion documentation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/typeconversion.html) describes checking for missing values after conversion.

Specifically, in Spring Framework 6.2, `MissingPathVariableException` has status `400` when the value was present yet became `null` after conversion. An exception caused by a path variable name not matching the template is a different situation. See [MissingPathVariableException 6.2 source code](https://raw.githubusercontent.com/spring-projects/spring-framework/6.2.x/spring-web/src/main/java/org/springframework/web/bind/MissingPathVariableException.java).

Therefore, do not write an API contract assuming "an ID not found via the converter always returns 404". Actual HTTP status is also affected by Framework version, annotations, and exception handlers in the application.

### 6.3. Explicit Null Handling in a Simple Endpoint

When accepting automatic lookup while wanting to decide `404` directly in the controller, you can use an alternative signature:

```java
@GetMapping("/{id}")
public ResponseEntity<ProductView> detail(
        @PathVariable(value = "id", required = false) Product product) {

    if (product == null) {
        return ResponseEntity.notFound().build();
    }

    return ResponseEntity.ok(ProductView.from(product));
}
```

Additional import:

```java
import org.springframework.http.ResponseEntity;
```

This signature replaces the `detail` method in Section 4. For paths matching the mapping, the controller accepts a `null` conversion result and returns `404` itself.

Keep the following distinctions in mind:

- `required = false` does not make `/products` match `/products/{id}`.
- A malformed ID can still fail conversion; that is not a case where lookup returns `null`.
- Exceptions caused by lost connections or failed queries should not be turned wholesale into `404`.
- Tenancy policies and read permissions are still not added merely by handling `null`.

Centralized handling can also be designed, but it must properly distinguish exceptions and context. Mapping every binding error to "product not found" hides request errors or configuration errors.

## 7. When Accepting the ID and Querying via a Service Is Needed

### 7.1. The Converter Does Not Automatically Apply Business Scope

In a multi-tenant system, a valid ID is not enough to allow reading a resource. The query must be scoped to the authenticated tenant.

The repository in Section 3 has both the inherited `findById` and the application-declared `findByIdAndTenantId`. The signature `@PathVariable Product product` does not make the converter choose the second method automatically.

The same applies to:

- Checking that the resource is not soft-deleted.
- Business status conditions permitting viewing.
- Ownership by the current user.
- Relationship between a child resource and parent resource in the URL.

Example:

```http
GET /shops/7/products/42
```

If MVC converts `42` into a `Product`, that does not prove the product belongs to shop `7`. The application must verify the relationship or query with both identifiers.

Separately configured persistence filters may affect lookup results, but that is application or provider behavior; the converter does not infer them from the URL structure.

### 7.2. Service Querying by Tenant

An explicit approach using the declared repository:

```java
package example.catalog;

import java.util.Optional;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductQueryService {

    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Optional<ProductView> findForTenant(
            Long productId, Long tenantId) {

        return repository.findByIdAndTenantId(productId, tenantId)
                .map(ProductView::from);
    }
}
```

This example continues using JPA, with a transaction manager and appropriate transaction infrastructure. The service returns a DTO after applying data scoping.

The controller can accept the ID and call the service:

```java
package example.catalog;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/products")
public class ScopedProductController {

    private final ProductQueryService queries;
    private final CurrentTenant currentTenant;

    public ScopedProductController(
            ProductQueryService queries,
            CurrentTenant currentTenant) {
        this.queries = queries;
        this.currentTenant = currentTenant;
    }

    @GetMapping("/{id}")
    public ResponseEntity<ProductView> detail(
            @PathVariable("id") Long id) {

        return ResponseEntity.of(
                queries.findForTenant(id, currentTenant.requiredId()));
    }

    public interface CurrentTenant {
        Long requiredId();
    }
}
```

This is an **alternative to the previous controller**; do not register two controllers with the same mapping simultaneously. `CurrentTenant` is an application contract that must be implemented by a bean retrieving the tenant from the authenticated context. Do not use an arbitrary tenant value sent by the client as proof of access rights.

In this approach:

1. MVC converts the string to `Long`, without loading `Product` yet.
2. The controller obtains the valid tenant for the request.
3. The service queries by both ID and tenant.
4. A present result becomes `200`; `Optional.empty()` is represented by the controller as `404`.

Returning `404` for an out-of-scope resource is an illustrative policy. If the application needs to distinguish `403` from `404`, design separate checks and error contracts.

## 8. Transactions, Lazy Loading, and Writing Data

### 8.1. Lookup May Occur Before the Service's Transaction

With a signature receiving an entity via the converter, the order is typically:

```text
MVC resolves parameter
    -> converter looks up entity
    -> invoke controller
    -> controller calls service
    -> start service transaction if any
```

A `@Transactional` annotation on a service method called later does not retroactively pull the earlier lookup into the same transaction.

The repository or an existing transaction may establish its own scope for the lookup. With JPA, open-session-in-view style persistence context handling during the request can also alter how long the entity remains attached to the context. Do not infer that state from the controller signature alone.

If you need to load associations, check permissions, and map to a DTO within the same transaction boundary, having the service accept the ID is usually easier to control.

### 8.2. A Resolved Entity Does Not Guarantee the Whole Graph Is Loaded

For example, a controller accessing `product.getCategory().getName()` can:

- Trigger additional queries when associations are lazily loaded.
- Fail if the required persistence context is no longer active.
- Make endpoint cost depend on how the domain object gets serialized.

These situations belong to persistence mechanics and query design, not something solved by the converter. Choose an appropriate fetch plan or projection at the data layer, then convert to a response DTO within the defined scope.

Do not rely on Jackson serializing an entity to decide what data is loaded or permitted to be exposed.

### 8.3. Reading an Entity Does Not Mean Updating Data

The converter performs a lookup to supply a parameter. It does not call `save`, validate all business invariants, or turn an input object into an update command.

For write endpoints, it is usually better to accept an ID and a request DTO, then let the service:

1. Load the resource within the right scope.
2. Check permissions and business state.
3. Apply changes inside an appropriate transaction.
4. Save according to the module contract and handle concurrency control if needed.

An entity read earlier is not guaranteed to still be fresh at write time. If the system uses optimistic locking or an equivalent mechanism, enforce versioning rules at the business and persistence layers.

Auditing fields are also not populated merely because the converter loaded the entity. Auditing belongs to the configuration and write lifecycle of the corresponding module.

## 9. Custom IDs, DTOs, and Related Abstractions

### 9.1. The ID Type Must Be Convertible

For `Long` or `UUID`, the request needs a format accepted by the application's conversion service. For an application-defined ID type, such as `ProductKey`, you must have:

- An ID mapping compatible with the storage module.
- A repository declaring the right ID type.
- A converter or formatter able to read the HTTP representation into that ID type.

The following example only illustrates ID type conversion for an alternative model:

```java
public record ProductKey(java.util.UUID value) {
}
```

Registering into MVC via configuration:

```java
import java.util.UUID;

import org.springframework.context.annotation.Configuration;
import org.springframework.format.FormatterRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class ProductKeyWebConfiguration implements WebMvcConfigurer {

    @Override
    public void addFormatters(FormatterRegistry registry) {
        registry.addConverter(
                String.class,
                ProductKey.class,
                text -> new ProductKey(UUID.fromString(text)));
    }
}
```

This snippet does not turn the JPA model using `Long` from earlier into a model using `ProductKey`. For real use, domain mapping and repository must be designed consistently with the custom ID, and the chosen module must support that mapping.

Registering a converter into a conversion service not used by MVC will not resolve controller inputs. Customizing MVC conversion is described in the [type conversion documentation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/typeconversion.html).

### 9.2. DomainClassConverter Is Not a General-Purpose Mapping Engine

| Need | Suitable mechanism |
| --- | --- |
| Read an ID and find a domain object via repository | `DomainClassConverter` in suitable scenarios |
| Read request JSON into a DTO | HTTP message conversion and body binding |
| Validate input DTO | Validation alongside business rules |
| Fetch a subset of data via projection | Repository query supporting projections |
| Query by example | Query by Example explicitly built by the application |
| Convert entity to response | Application mapper or DTO conversion function |

Writing `@PathVariable("id") ProductView view` does not teach the converter to load `Product` and then apply `ProductView.from`. The target type normally must be a domain class managed by a repository; a response DTO does not automatically become a domain type.

Similarly, the converter does not pick arbitrary derived queries and does not give every store identical query capabilities. Spring Data Commons provides the shared abstraction, while the application must apply the contract of the actual repository and data store.

## 10. Lookup Cost and Observability

An entity parameter can hide a query operation during binding. For a controller accepting multiple domain objects, account for all lookups occurring before entering the method body.

Do not promise that every conversion always corresponds to exactly one SQL statement or one request to the data store. Caching, persistence contexts, and repository implementations can affect the number of physical accesses. What to remember is that conversion can lead to repository read operations and must be accounted for in endpoint cost.

When handling multiple IDs, a service receiving a list of IDs can organize batch queries, such as using an operation suitable for `findAllById`, instead of relying on multiple separate entity conversions.

When observing behavior:

- Set a breakpoint or log at the repository layer to see lookups happening before the controller.
- Distinguish ID parsing errors, empty lookup results, and data access exceptions.
- Inspect additional queries triggered when building DTOs or serializing responses.
- Verify tenant scoping on the actual query, not just in the URL.

The converter does not replace measuring query cost, designing indexes, or choosing efficient projections.

## 11. Practice and Choosing an Implementation Approach

### 11.1. Illustrative Dataset

Prepare data in a learning environment:

| ID | Tenant | Name |
| --- | --- | --- |
| `42` | `7` | Keyboard |
| `43` | `8` | Mouse |

Assume there is no product with ID `999`. With each controller approach, observe separately:

| Request | What to verify |
| --- | --- |
| `GET /products/42` | ID converts; lookup occurs before the body of the entity-receiving controller |
| `GET /products/abc` | Error converting to `Long`; do not treat as lookup not found |
| `GET /products/999` | Compare required parameter with the approach accepting `null` and returning `404` |
| `GET /products/lookup?id=42` | Request parameters can also use domain conversion |
| `GET /products/lookup` | Behavior when required parameter is missing |
| `GET /products/43`, current tenant is `7` | Scoped service approach does not return tenant `8`'s data |

Register only one controller approach per mapping when practicing. You can use an HTTP client and inspect repository logs; do not assume the controller is invoked in every error case.

If using MVC tests with a minimal context, ensure web support, repository metadata, and needed beans are actually present. Instantiating the controller directly and calling the Java method does not test request conversion.

### 11.2. When Should You Use the Converter?

| Scenario | Usually easier-to-control choice |
| --- | --- |
| Simple read page where ID lookup suffices and access rights are already handled properly | Can use domain parameter |
| API requiring tenant, parent/child relationship, or soft-delete conditions | Accept ID, perform scoped query via service |
| Need explicit control over `404`, `403`, and business errors | Service accepting ID with explicit error policy |
| Multi-step update endpoint | Service managing transactions and state checks |
| Domain with lazy associations or response needing custom projection | Query and map to DTO within designed scope |
| Processing multiple IDs or needing batch query optimization | Service orchestrating collection queries |

Using the converter is an option to reduce lookup boilerplate in fitting situations. The decision should be based on data scope, error contract, and transaction boundaries of the endpoint.

## 12. Common Pitfalls and How to Reason About Them

| Symptom | Cause to check | How to handle |
| --- | --- | --- |
| Cannot convert string to domain class | Web support not active, missing repository, or mismatched metadata | Check MVC configuration and registered repositories |
| Custom ID is always rejected | Missing converter for ID type or MVC does not use the customized conversion service | Register ID conversion into the right MVC infrastructure |
| Controller is not called when ID does not exist | Conversion returns `null` while parameter is still required | Design `null` handling or use a service accepting ID |
| Expecting `404` but getting binding error | Relying on Framework default instead of resource contract | Handle resource errors explicitly |
| Renaming variable to `code` does not look up by business code | Converter still uses repository identifier | Call code-based query via service |
| Reading another tenant's data | Lookup uses only ID, missing authenticated scope | Query by ID and tenant or equivalent access control |
| Accessing associations causes errors or extra queries | Entity lacks a data graph suited to the response | Choose fetch plan or projection, build DTO within proper scope |
| Receiving entity and mutating it does not save data as expected | Confusing conversion with persistence update flow | Organize writes through service and transaction |

When reading a `@PathVariable Product product` signature, check four questions: what ID type is the HTTP value converted to, which repository is called, where is data scope enforced, and how is a nonexistent result represented? Answering them helps use `DomainClassConverter` in its proper role within Spring Data Commons.
