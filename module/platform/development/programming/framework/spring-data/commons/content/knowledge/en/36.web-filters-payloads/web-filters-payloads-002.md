# QuerydslBindings and Default Binding Conditions

## 1. Role in the Web Filters and Payloads Chapter

A product search endpoint might receive a request such as:

```http
GET /products?name=Keyboard&status=ACTIVE&status=ARCHIVED&page=0&size=20
```

Values in the query string need to be converted into typed query conditions. With Querydsl integration in **SPRING_DATA_COMMONS**, an application can let Spring MVC construct a `Predicate` from the request and pass that predicate down to a Querydsl-capable repository.

`QuerydslBindings` describes **which properties are bound and what conditions their values become**. It does not execute queries on its own or define the entire search language of an API.

This lesson focuses on binding query parameters. JSON payloads in the request body use a different binding path and are not automatically converted into a predicate simply because `QuerydslBindings` is configured.

After this lesson, you will be able to:

- Distinguish the three default binding rules: `eq`, collection `contains`, and `in`.
- Understand how conditions are combined across properties.
- Customize bindings by type or by specific path.
- Choose `first(...)` or `all(...)` based on the number of values the API accepts.
- Restrict filterable fields and enforce mandatory business conditions on the server side.

## 2. Participating Components

| Component | Responsibility |
| --- | --- |
| `@QuerydslPredicate` | Marks a controller parameter for predicate construction from the request |
| `QuerydslBindings` | Stores rules for paths, data types, aliases, and bindability |
| `QuerydslBinderCustomizer<QProduct>` | Where the application configures binding rules for the domain |
| `QuerydslPredicateExecutor<Product>` | Repository contract for executing operations that accept a Querydsl predicate |
| `QProduct` | Generated Querydsl type for the `Product` domain |
| `ConversionService` | Converts HTTP strings into the property's data type |

Main flow:

```text
Query string
    |
    v
MVC receives @QuerydslPredicate(root = Product.class)
    |
    v
Select QuerydslBindings for Product
    |
    v
Check path -> convert value type -> apply binding
    |
    v
Combine conditions into Predicate
    |
    v
Controller/service adds business scope
    |
    v
Querydsl-supporting repository executes query
```

`QuerydslBindings` belongs to the package `org.springframework.data.querydsl.binding`. The `Predicate` used in this lesson is `com.querydsl.core.types.Predicate`, not `java.util.function.Predicate`.

The examples use Java 17, Commons 3.5 APIs, and a data module with corresponding Querydsl support. Before applying them, the application needs compatible dependencies, domain mappings, a repository, and Q-type generation configured. Adding annotations alone does not generate `QProduct`.

With manually configured MVC, `@EnableSpringDataWebSupport` can enable Querydsl integration when the required components are present on the classpath. In Boot, verify whether auto-configuration or explicit configuration is actually active. The integration and bindings are described in the [Commons web support documentation](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/core-extensions-web.html).

Predicate execution capability belongs to the storage module. Do not assume that every repository in every store supports `QuerydslPredicateExecutor` or the same set of operations.

## 3. Example Model

Suppose the `Product` domain has the following properties:

| Property | Java Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Product identifier |
| `name` | `String` | Display name |
| `sku` | `String` | Product code |
| `price` | `BigDecimal` | Price |
| `status` | `ProductStatus` | Status |
| `tags` | `Set<String>` | Product tags |
| `tenantId` | `Long` | Tenant scope |
| `internalNote` | `String` | Internal note |

Illustrative enum:

```java
package example.catalog;

public enum ProductStatus {
    ACTIVE,
    ARCHIVED
}
```

The following code snippets assume `Product` is already mapped for the chosen data store, has appropriate getters, and has generated Q-type `QProduct`. This is the context of the example, not a claim that Commons automatically provides entities or mappings for every store.

Basic repository before adding a customizer:

```java
package example.catalog;

import org.springframework.data.querydsl.QuerydslPredicateExecutor;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long>,
                QuerydslPredicateExecutor<Product> {
}
```

DTO class used for reading results:

```java
package example.catalog;

import java.math.BigDecimal;

public record ProductView(
        Long id,
        String name,
        BigDecimal price,
        ProductStatus status) {

    public static ProductView from(Product product) {
        return new ProductView(
                product.getId(),
                product.getName(),
                product.getPrice(),
                product.getStatus());
    }
}
```

The response DTO is an application choice. Input filter binding does not determine which fields appear in the resulting JSON.

## 4. Three Default Binding Rules

The rules below apply when a path is allowed to be bound and no custom binding is selected for it.

| Target property | Input value | Default condition |
| --- | --- | --- |
| Scalar property, such as `name` | Single value | `eq` |
| Scalar property, such as `status` | Multiple values | `in` |
| Collection property, such as `tags` | Element value | `contains` on collection |

The main rules are listed in the [Querydsl web support documentation](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/core-extensions-web.html); implementation details are in [QuerydslDefaultBinding 3.5](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/querydsl/binding/QuerydslDefaultBinding.java).

### 4.1. Single Value on a Scalar Property: eq

```http
GET /products?name=Keyboard
```

Conceptual condition:

```java
product.name.eq("Keyboard")
```

Default binding does not automatically switch to substring matching. A name containing the word `Keyboard` that does not equal the requested value will not match merely because it contains that substring.

Actual case sensitivity also depends on the operation, collation, and store. What is guaranteed at the binding level is that the API chooses `eq`, not `containsIgnoreCase` by default.

For price:

```http
GET /products?price=100.00
```

The value is converted to the matching property type, then compared for equality. This is not a minimum price condition.

### 4.2. Multiple Values on a Scalar Property: in

```http
GET /products?status=ACTIVE&status=ARCHIVED
```

Conceptual condition:

```java
product.status.in(ProductStatus.ACTIVE, ProductStatus.ARCHIVED)
```

A product only needs one of the two statuses. For the same scalar property, this represents multiple valid choices, not a requirement that one record simultaneously hold both values.

Similarly:

```http
GET /products?price=100.00&price=500.00
```

by default expresses a price equal to one of the two values. It does not automatically become a range from `100` to `500`.

This lesson uses repeated parameters to make multiple values explicit. If an API wants to support comma-separated strings, define and test the application's own conversion rules rather than assuming all types behave identically.

### 4.3. Collection Property: element contains

```http
GET /products?tags=java
```

Conceptual condition:

```java
product.tags.contains("java")
```

Here `contains` means the collection contains the element. It differs from `StringPath.contains(...)`, which searches for a substring within a string.

In Commons 3.5 default binding, multiple values for a collection are combined with `AND` across contains conditions. For example:

```http
GET /products?tags=java&tags=spring
```

conceptually corresponds to:

```java
product.tags.contains("java")
        .and(product.tags.contains("spring"))
```

If business logic wants a collection containing at least one requested tag, use a custom binding or an explicit query. Do not infer collection behavior from the scalar `in` rule.

### 4.4. Multiple Properties Are Combined with AND

The request:

```http
GET /products?name=Keyboard&status=ACTIVE&status=ARCHIVED
```

conceptually means:

```text
name = "Keyboard"
AND status IN (ACTIVE, ARCHIVED)
```

Each path's condition is combined by the builder using `AND`. A custom binding may return an expression containing an internal `OR`, but that differs from turning the entire request into an `OR`. See [QuerydslPredicateBuilder](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/querydsl/binding/QuerydslPredicateBuilder.java).

## 5. Customizing by Type and by Path

### 5.1. Customizer on the Repository

Replace the basic repository with a version carrying a filter policy:

```java
package example.catalog;

import org.springframework.data.querydsl.QuerydslPredicateExecutor;
import org.springframework.data.querydsl.binding.QuerydslBinderCustomizer;
import org.springframework.data.querydsl.binding.QuerydslBindings;
import org.springframework.data.repository.CrudRepository;

import com.querydsl.core.types.dsl.StringPath;

public interface ProductRepository
        extends CrudRepository<Product, Long>,
                QuerydslPredicateExecutor<Product>,
                QuerydslBinderCustomizer<QProduct> {

    @Override
    default void customize(
            QuerydslBindings bindings,
            QProduct product) {

        bindings.excludeUnlistedProperties(true);

        bindings.including(
                product.name,
                product.sku,
                product.status,
                product.price);

        bindings.bind(String.class).first(
                (StringPath path, String value) ->
                        path.containsIgnoreCase(value));

        bindings.bind(product.sku).first(
                (path, value) -> path.eq(value));
    }
}
```

The application keeps only one `ProductRepository` declaration; the two repository snippets represent two steps in evolving the example.

A customizer on the repository is discovered by the web integration when selecting bindings for the corresponding domain. It configures how predicates are built from HTTP; calling `repository.findAll(predicate)` with a manually constructed predicate elsewhere does not rerun these HTTP rules.

### 5.2. Binding Selection Order

The order for a bindable path can be understood as:

```text
Is there a path-specific binding?
    -> Yes: use the path-specific binding
    -> No: look up binding for the property type
        -> Found: use the type-based binding
        -> Not found: use default binding
```

With the example above:

| Request | Interpretation |
| --- | --- |
| `name=key` | Searches for names containing `key`, case-insensitively per the chosen operation |
| `sku=KB-001` | Equality comparison because `sku`'s path-specific binding takes precedence over the `String` binding |
| `status=ACTIVE&status=ARCHIVED` | Still uses default `in` because no custom binding is defined for status |
| `price=100&price=500` | Still uses default `in`, not a price range |
| `tags=java` | Excluded from the predicate under the example's allowed path list |

The precedence of path-specific bindings over type-based bindings is shown in [QuerydslBindings](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/querydsl/binding/QuerydslBindings.java).

A binding on `String.class` applies broadly across eligible filterable paths. For identifiers, business codes, or data requiring exact comparison, consider a path-specific binding instead of turning everything into substring search.

## 6. first and all: Value Count Is Part of the Contract

### 6.1. first Uses Only the First Value to Build the Condition

The binding:

```java
bindings.bind(product.name).first(
        (path, value) -> path.containsIgnoreCase(value));
```

with the request:

```http
GET /products?name=key&name=mouse
```

passes only the first value into this binding's expression. It does not automatically generate `name contains key OR name contains mouse`.

This characteristic also applies when using `bind(String.class).first(...)`. Therefore, adding a custom default for `String` can also change the behavior of repeated parameters, not just case sensitivity.

Values still pass through the builder's conversion stage before the binding is invoked. Do not treat `first` as a mechanism that ignores formatting errors in the remaining values.

### 6.2. all Receives All Values for a Path

To match names against at least one keyword, replace the path-specific `name` binding with:

```java
bindings.bind(product.name).all((path, values) -> {
    BooleanBuilder alternatives = new BooleanBuilder();

    for (String value : values) {
        alternatives.or(path.containsIgnoreCase(value));
    }

    return Optional.ofNullable(alternatives.getValue());
});
```

Additional imports:

```java
import java.util.Optional;
import com.querydsl.core.BooleanBuilder;
```

With the two names in the request above, the binding returns an expression conceptually matching:

```text
name contains "key"
OR name contains "mouse"
```

If the request also includes `status=ACTIVE`, the builder combines:

```text
(name contains "key" OR name contains "mouse")
AND status = ACTIVE
```

The name `all` means the callback receives the collection of values for the bound path. It does not mean the framework always combines with `AND`, nor does it mean the callback receives all parameters from the entire request. The callback itself decides how to combine the values for that path.

The difference between single-value and multi-value bindings is described in the [QuerydslBindings API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/querydsl/binding/QuerydslBindings.html).

### 6.3. Do Not Infer Operators from Parameter Names

A request like:

```http
GET /products?priceMin=100&priceMax=500
```

does not automatically create a price range when the domain only has a `price` property and no matching binding or filter reader is configured.

If using `all` to express a range, the API must clearly define what one value means, how two values are ordered, whether bounds are inclusive, and how extra values are handled. For complex contracts, an explicit filter DTO used to build the predicate in the service may be easier to read.

Similarly, the string `null` in a URL does not automatically become an `IS NULL` condition. If the API supports filtering null values, design the syntax and conversion explicitly.

## 7. Controlling Bindable Paths

### 7.1. Allowlist

Explicitly configuring:

```java
bindings.excludeUnlistedProperties(true);
bindings.including(product.name, product.status);
```

ensures the API exposes only the selected paths. In the section 5 repository example, the list also includes `sku` and `price`.

When using this policy, explicitly declare the paths you want to expose rather than just writing one binding and assuming all properties will be opened as intended.

If `internalScore` is added to the domain later, the API should not accidentally expose a new filter simply because that field appeared in the persistence model.

### 7.2. Denylist

Another policy is:

```java
bindings.excluding(product.internalNote);
```

This is an alternative example using a denylist approach. Without other restriction policies, the remaining properties can continue to be considered under the default mechanism.

A denylist must be maintained as the domain evolves. For public APIs, an allowlist usually makes the supported surface easier to control.

Do not intentionally put a path in both an allowlist and a denylist and rely on guesses about precedence. Choose one consistent policy and test the exact paths exposed by the endpoint.

### 7.3. Ignoring vs. Rejecting Requests

In the Commons 3.5 builder, unavailable paths contribute no condition to the predicate. Consequently, a request with a misspelled parameter or one not open for binding is not rejected with `400` by default.

For example, with the section 5 configuration:

```http
GET /products?tenantId=8
```

does not produce a `tenantId=8` condition from binding, because that path is not in the allowlist. However, this alone does not enforce any tenant condition on the server side.

If an API wants to reject all unknown keys, validate the request key set separately. When checking, make sure to include other valid parameters such as `page`, `size`, and `sort`.

Path checking and skipping unavailable paths can be seen in [QuerydslPredicateBuilder](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/querydsl/binding/QuerydslPredicateBuilder.java).

## 8. Aliases and Where to Place Customizers

### 8.1. A Dedicated Customizer for the Web Layer

You can create a binding configuration class instead of placing the policy on the repository:

```java
package example.catalog;

import org.springframework.data.querydsl.binding.QuerydslBinderCustomizer;
import org.springframework.data.querydsl.binding.QuerydslBindings;

public class ProductWebBindings
        implements QuerydslBinderCustomizer<QProduct> {

    @Override
    public void customize(QuerydslBindings bindings, QProduct product) {
        bindings.excludeUnlistedProperties(true);
        bindings.including(product.status, product.price);

        bindings.bind(product.name)
                .as("q")
                .first((path, value) ->
                        path.containsIgnoreCase(value));
    }
}
```

Then specify it on the controller parameter:

```java
@QuerydslPredicate(
        root = Product.class,
        bindings = ProductWebBindings.class)
Predicate filters
```

This is a parameter declaration to integrate into a controller method, not a complete standalone method.

Corresponding request:

```http
GET /products?q=key&status=ACTIVE
```

In this illustrative configuration, `q` is an alias for the `name` path. It still searches only on `name` and does not automatically become a search across all properties.

Aliases hide the original path name by default unless the original path is explicitly added back to the allowlist. If reusing the previous example's `including(product.name, ...)` list, keep in mind that the original name may remain open. Alias details are documented in [QuerydslBindings](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/querydsl/binding/QuerydslBindings.java).

### 8.2. Do Not Assume Customizers Always Stack

In the Commons 3.5 factory, binding creation applies shared default customizers first, then selects a specific customizer. When the annotation specifies a particular customizer class, the factory selects that class; when none is specified, it can discover a customizer on the repository.

Thus, when switching to `bindings = ProductWebBindings.class`, do not assume the entire section 5 repository policy will automatically run on top of it. The dedicated class must declare all options that the endpoint relies on.

Applications can also register a `QuerydslBinderCustomizerDefaults` bean for shared defaults. Distinguish this shared default layer from selecting a specific customizer and from path/type binding precedence within a `QuerydslBindings` object.

The creation and selection mechanism is shown in [QuerydslBindingsFactory 3.5](https://raw.githubusercontent.com/spring-projects/spring-data-commons/3.5.x/src/main/java/org/springframework/data/querydsl/binding/QuerydslBindingsFactory.java).

## 9. Controller Accepting Predicate and Pageable

The following controller uses the repository customizer from section 5. It explicitly declares the domain root because the response type is a DTO, not the domain:

```java
package example.catalog;

import java.util.Set;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.querydsl.binding.QuerydslPredicate;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedModel;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import com.querydsl.core.types.Predicate;

@RestController
@RequestMapping("/products")
public class ProductController {

    private static final Set<String> SORT_FIELDS =
            Set.of("id", "name", "price");

    private final ProductSearchService service;
    private final CurrentTenant currentTenant;

    public ProductController(
            ProductSearchService service,
            CurrentTenant currentTenant) {
        this.service = service;
        this.currentTenant = currentTenant;
    }

    @GetMapping
    public PagedModel<ProductView> search(
            @QuerydslPredicate(root = Product.class) Predicate filters,
            @PageableDefault(size = 20, sort = "id") Pageable pageable) {

        for (Sort.Order order : pageable.getSort()) {
            if (!SORT_FIELDS.contains(order.getProperty())) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_REQUEST,
                        "Unsupported sort property");
            }
        }

        return new PagedModel<>(
                service.search(
                        currentTenant.requiredId(),
                        filters,
                        pageable));
    }

    public interface CurrentTenant {
        Long requiredId();
    }
}
```

`CurrentTenant` is an application contract that must be implemented by a bean reading the tenant from the authenticated context. It must return a valid tenant identifier or terminate the request per authentication policy; never accept an arbitrary client parameter as proof of access rights.

`ProductSearchService` is presented in the next section. All required beans must still be registered in the context.

Three configuration parts have distinct responsibilities:

- `@QuerydslPredicate` with bindings reads the filters.
- The `Pageable` resolver reads pagination and sort.
- `PagedModel` represents the returned result.

The filterable path list in `QuerydslBindings` does not automatically restrict sort. That is why the example validates sort separately before calling the service. Page size limits also need to be configured separately in the resolver or application policy.

The `root` attribute is explained in the [QuerydslPredicate API](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/querydsl/binding/QuerydslPredicate.html): it should be specified explicitly when the domain type is not appropriately represented by the method's return type.

## 10. Mandatory Conditions Must Be Combined on the Server

The allowlist of paths only controls the conditions the client is permitted to request. In multi-tenant applications, a server condition is still required to scope the data.

Synchronous service example:

```java
package example.catalog;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.stereotype.Service;

import com.querydsl.core.BooleanBuilder;
import com.querydsl.core.types.Predicate;

@Service
public class ProductSearchService {

    private final ProductRepository repository;

    public ProductSearchService(ProductRepository repository) {
        this.repository = repository;
    }

    public Page<ProductView> search(
            Long tenantId,
            Predicate clientFilters,
            Pageable pageable) {

        QProduct product = QProduct.product;

        BooleanBuilder effective = new BooleanBuilder(
                product.tenantId.eq(tenantId));

        effective.and(clientFilters);

        return repository.findAll(effective, pageable)
                .map(ProductView::from);
    }
}
```

The example assumes the storage module supports these paths and operations, and that the required transaction scope has been configured by the application per module.

The condition takes the form:

```text
tenantId = authenticated tenant
AND (predicate built from client filters)
```

Even when the client sends no filters or every submitted path is ignored, the tenant condition remains intact.

If the `name` binding itself returns an `OR` expression, combining with `AND` on the outside preserves the scope:

```text
tenantId = 7
AND (name contains "key" OR name contains "mouse")
```

This approach can also be extended for soft-delete conditions, readable statuses, or ownership checks. Never place mandatory conditions solely in request defaults, as requests can omit or alter them.

In particular, do not merely block the client from sending `tenantId` and conclude the data is tenant-scoped. Blocking a path and enforcing a query scope are two independent steps.

## 11. Empty Values, Type Conversion, and API Contracts

### 11.1. HTTP Strings Must Be Properly Type-Converted

Values like `price=100.50` or `status=ACTIVE` must be converted to the property type before applying the binding.

If a value cannot be converted to a number, enum, or date, that is an input formatting error, not a valid condition that simply happens to yield no results.

Enum, number, and date formats depend on the conversion service and configured formatters or converters. The API should publish supported formats and test error behavior through the actual HTTP path.

### 11.2. Empty Values Can Drop Conditions

In the Commons 3.5 builder, a parameter with only a single empty value may be skipped. Therefore:

```http
GET /products?name=
```

should not be assumed by default to mean `name = ""`. A repeated request containing both empty and non-empty values should likewise not be assumed to behave identically to the single empty value case.

The application must decide:

- Whether to normalize whitespace?
- Whether a field requires at least one character?
- Whether multiple values are allowed for fields using `first`?
- What is the maximum number of values?
- Whether to ignore the condition or return an error when values are invalid?

With `all`, returning `Optional.empty()` means no predicate is generated for that path. Do not use this to silently swallow invalid input if dropping the condition widens results beyond what the user intended.

### 11.3. Bindable Does Not Mean Efficient to Query

A `containsIgnoreCase` filter can have a different cost profile than an equality check. Many values in `in`, multiple `OR` branches, or paths traversing relationships can also make queries expensive.

Place reasonable limits on string length, value counts, page size, and exposed paths. Also check module capabilities, indexes, and query plans against realistic data.

Querydsl provides typed expressions; it does not guarantee that every expression performs well on every store.

## 12. Practicing Reading Conditions from Requests

Practice stage by stage in configuration so default rules and custom rules are not mixed up.

### 12.1. Without Custom Bindings

| Request | Condition to identify |
| --- | --- |
| `name=Keyboard` | `name.eq("Keyboard")` |
| `status=ACTIVE&status=ARCHIVED` | `status.in(...)` |
| `price=100&price=500` | Matches either of the two prices |
| `tags=java` | Collection contains tag `java` |
| `tags=java&tags=spring` | In 3.5 default binding, collection must contain both tags |
| `name=Keyboard&status=ACTIVE` | Name and status conditions combined with `AND` |

### 12.2. With the Section 5 Repository Customizer

| Request | What to observe |
| --- | --- |
| `name=key` | String binding searches substring case-insensitively |
| `sku=KB-001` | Path-specific binding preserves equality comparison |
| `name=key&name=mouse` | Only the first value enters the `first` binding of name |
| `tags=java` | Path is not in the example's allowlist |
| `tenantId=8` | Does not create a client condition for the tenant path |
| No filters | Service still enforces the authenticated tenant |
| `sort=internalNote` | Example controller rejects it via its separate sort policy |

### 12.3. After Switching name to all

With the `all` binding from section 6, resend:

```http
GET /products?name=key&name=mouse&status=ACTIVE
```

Observe that the predicate has the name group combined with `OR`, while status and tenant are combined on the outside with `AND`.

You can place breakpoints in the customizer, binding callback, and service to see the selected configuration, converted values, and final predicate in turn. When verifying results, use data with names matching only the first keyword, only the second keyword, and neither.

Inspecting the predicate helps understand binding. To confirm execution capability, observe actual results and queries in the target data module.

## 13. Common Pitfalls

| Symptom | Cause to check | Remediation |
| --- | --- | --- |
| `QProduct` does not exist | Q-type not configured or generated properly for the domain | Check toolchain and compatible module dependencies |
| Predicate imports fine but controller fails to resolve | Wrong `Predicate` type or missing Querydsl web integration | Use `com.querydsl.core.types.Predicate` and proper MVC configuration |
| Framework infers wrong domain when returning DTO | Appropriate domain root not specified | Use `@QuerydslPredicate(root = Product.class)` |
| Name search misses partial input | Using default `eq` | Choose a substring binding if the contract requires it |
| Only one value used despite sending multiple | Custom binding uses `first` | Design with `all` or reject repeated parameters |
| Two price values do not create a range | Default multi-value on scalar property is `in` | Define a custom binding or filter DTO for ranges |
| Misspelled parameter does not return an error | Unavailable paths are ignored | Add request key validation when the API needs strict mode |
| Both alias and original name work | Original path is still explicitly allowed | Review path allowlist and alias contract |
| Repository customizer does not run as expected | Endpoint specifies a separate customizer class | Check which configuration source the factory actually selects |
| Blocking `tenantId` still reads multi-tenant data | Server condition not added to the query | Combine mandatory tenant predicate with `AND` |
| Filter allowlist fails to block sort | Filter binding and sort resolver have separate roles | Validate sort independently |
| Binding succeeds but query fails or is slow | Operation or path unsuitable for module and data | Check store capabilities, mappings, and actual queries |

When publishing a filter, document which paths are permitted, what types values are converted to, which comparison operations are applied, what repeated parameters mean, and which server conditions are always enforced. That is the foundation for using `QuerydslBindings` consistently with your repository contract and application data scope.
