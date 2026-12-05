# Building Query Methods with QBE or Querydsl Filters

This practice belongs to the **Capstone Practice** chapter of **SPRING_DATA_COMMONS**. You will build a product search feature using Spring Data's shared abstractions: repositories, derived queries, Query by Example (QBE), `Pageable`, `Sort`, and Querydsl predicates. The final section maps paginated results to DTOs and shows how to prevent technical properties, such as auditing timestamps, from accidentally becoming search criteria.

The goal is to choose an appropriate predicate representation, preserve filter semantics during pagination, and explain why the results are correct on a defined dataset.

## 1. Problem Statement and Implementation Scope

Build a product catalog lookup feature for a tenant—that is, an organizational unit with its own dataset inside the same application. In this exercise's design, `tenantId` comes from the context already resolved by the application; it is not part of the filter DTO arbitrarily submitted by the user.

Core requirements:

- Provide a query method to find products by tenant and status.
- Provide a dynamic filter by partial name, category, and status; each field may be left blank.
- Always restrict results by tenant, even when all optional fields are blank.
- Paginate at the storage layer, with a secondary sort by ID to break ties between products with identical prices.
- An extended variant supports price ranges and `OR` condition groups using Querydsl.

Choose **QBE as the primary approach**. Implement Querydsl when requirements genuinely need price ranges or grouped expressions. Both approaches solve the search problem; they are not two mandatory filtering layers run sequentially.

The examples use Java 17 syntax and select **Spring Data JPA with Jakarta Persistence** as the concrete storage adapter. Repository configuration, entity scanning, and an application datasource must be set up before execution. `Example`, `ExampleMatcher`, executors, `Pageable`, and `Sort` are Spring Data contracts; entity annotations and JPA query generation belong to the adapter. Do not assume every storage module supports all equivalent features. See [QBE in Spring Data JPA](https://docs.spring.io/spring-data/jpa/reference/repositories/query-by-example.html).

```mermaid
flowchart TD
    A["Filter + tenant from application context"] --> B["Normalize and validate input"]
    B --> C{"Predicate shape"}
    C -->|"Fixed, concise"| D["Derived query method"]
    C -->|"Optional properties combined with AND"| E["Probe + ExampleMatcher"]
    C -->|"Price range or AND / OR groups"| F["Querydsl Predicate"]
    D --> G["Repository + Pageable"]
    E --> G
    F --> G
    G --> H["Result Page, optionally mapped to DTO"]
```

## 2. Practice Model and Dataset

Product status:

```java
public enum ProductStatus {
    ACTIVE,
    INACTIVE
}
```

The minimal entity below uses pre-assigned IDs from the practice dataset to make result verification straightforward. In a real application, choose an ID strategy suited to the project's storage design.

```java
import java.math.BigDecimal;
import java.time.Instant;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "catalog_product")
public class Product {
    @Id
    private Long id;

    @Column(nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private String category;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private ProductStatus status;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private Instant createdAt;

    protected Product() {}

    public Product(Long id, String tenantId, String name,
                   String category, ProductStatus status,
                   BigDecimal price, Instant createdAt) {
        this.id = id;
        this.tenantId = tenantId;
        this.name = name;
        this.category = category;
        this.status = status;
        this.price = price;
        this.createdAt = createdAt;
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getName() { return name; }
    public String getCategory() { return category; }
    public ProductStatus getStatus() { return status; }
    public BigDecimal getPrice() { return price; }
    public Instant getCreatedAt() { return createdAt; }

    public void setTenantId(String tenantId) { this.tenantId = tenantId; }
    public void setName(String name) { this.name = name; }
    public void setCategory(String category) { this.category = category; }
    public void setStatus(ProductStatus status) { this.status = status; }
}
```

Types in this lesson are assumed to belong to the same package. Therefore, the probe builder class can invoke the entity's `protected` no-arg constructor.

Use the following dataset in a dedicated test database. Assign a non-`null` `createdAt` to all records; the example results below sort by price and therefore do not depend on that timestamp.

| id | tenantId | name | category | status | price |
| --- | --- | --- | --- | --- | --- |
| 101 | tenant-a | Coffee Beans | beverage | ACTIVE | 150000 |
| 102 | tenant-a | Coffee Cup | accessories | ACTIVE | 90000 |
| 103 | tenant-a | Tea Cup | accessories | INACTIVE | 70000 |
| 104 | tenant-a | Tea Leaves | beverage | ACTIVE | 120000 |
| 105 | tenant-a | Coffee Filter | accessories | ACTIVE | 90000 |
| 201 | tenant-b | Coffee Cup | accessories | ACTIVE | 90000 |

Record `201` intentionally matches several criteria of `102`. It helps detect queries that accidentally omit the tenant predicate. Records `102` and `105` share the same price to test secondary ordering and page boundaries.

## 3. Query Methods for Fixed Query Shapes

Repository declaration for the QBE approach:

```java
import java.util.Optional;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface ProductRepository
        extends CrudRepository<Product, Long>,
                QueryByExampleExecutor<Product> {

    Page<Product> findByTenantIdAndStatus(
        String tenantId,
        ProductStatus status,
        Pageable pageable
    );

    Optional<Product> findByTenantIdAndId(String tenantId, Long id);
}
```

`findByTenantIdAndStatus` expresses the fixed predicate `tenantId = ? AND status = ?`. The `tenantId`, `status`, and `id` tokens in method names refer to domain properties, not SQL column names. Query method parsing mechanics and operators depend on store support; see [Defining Query Methods](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html).

With the dataset above, calling the status method for `tenant-a`, `ACTIVE`, sorted `price ASC, id ASC`, must return IDs in the order **102, 105, 104, 101**.

When adding three optional fields, do not create one method for every combination of present or absent fields. Long method names only address one fixed predicate shape. A filter DTO with QBE or a predicate builder centralizes input-handling rules.

One distinction to keep clear: **a derived query method does not automatically compose its predicates into other executor methods**. Calling `findAll(example, pageable)` is a separate query path. The tenant condition must be present in the passed `Example`, not expected to be inherited from `findByTenantIdAndStatus`.

## 4. Defining the Filter and Blank-Value Semantics

DTO for the QBE version:

```java
public record ProductFilter(
    String name,
    String category,
    ProductStatus status
) {}
```

Exercise contract:

| Field | When a value is provided | When left blank |
| --- | --- | --- |
| `name` | Contains substring after trimming leading/trailing whitespace, case-insensitive per matcher config | Do not add name condition |
| `category` | Exact match on category code | Do not add category condition |
| `status` | Enum match | Do not add status condition |
| `tenantId` | Always match the resolved tenant | Reject query when missing |

Here, "left blank" for strings includes `null`, `""`, and whitespace-only strings. Normalize them to `null` before building the probe so empty strings are not treated as literal search values.

Do not bind requests directly onto an entity and use the whole entity as a probe. The DTO above deliberately limits which properties users can filter by and separates them from ID, price, creation timestamp, or other internal fields.

## 5. Building the Probe and ExampleMatcher

```java
import java.util.Objects;
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

final class ProductExamples {
    private static final ExampleMatcher MATCHER =
        ExampleMatcher.matchingAll()
            .withIgnoreNullValues()
            .withIgnorePaths("id", "price", "createdAt")
            .withStringMatcher(ExampleMatcher.StringMatcher.EXACT)
            .withMatcher("tenantId", m -> m.exact())
            .withMatcher("category", m -> m.exact())
            .withMatcher("name", m -> m.contains().ignoreCase());

    private ProductExamples() {}

    static Example<Product> of(String tenantId, ProductFilter filter) {
        Objects.requireNonNull(filter, "filter");

        Product probe = new Product();
        probe.setTenantId(requireTenant(tenantId));
        probe.setName(optionalText(filter.name()));
        probe.setCategory(optionalText(filter.category()));
        probe.setStatus(filter.status());

        return Example.of(probe, MATCHER);
    }

    static String optionalText(String value) {
        if (value == null) {
            return null;
        }
        String normalized = value.strip();
        return normalized.isEmpty() ? null : normalized;
    }

    static String requireTenant(String tenantId) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing tenantId");
        }
        return tenantId;
    }
}
```

QBE consists of a probe object, a matcher, and an `Example` combining them. `null` fields are typically ignored; primitive fields still carry default values, so handle them carefully when included in a probe. String-matching capabilities depend on the store. See [Query by Example concepts](https://docs.spring.io/spring-data/commons/reference/query-by-example.html).

In this design:

- `matchingAll()` combines all participating criteria with `AND`.
- `name` has its own contains and ignore-case rules; tenant and category are not affected by a global substring rule.
- `id`, `price`, and `createdAt` are excluded from this QBE filter's property set.
- The matcher is shared, while a fresh probe is created for each search.

`ExampleMatcher` is immutable; `with...` methods return a new configuration. Therefore, chain calls or retain the return value when modifying configuration. See [ExampleMatcher Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/ExampleMatcher.html).

Do not reuse a probe and mutate its fields across requests. A fresh probe avoids leaking leftover criteria from a previous search and avoids sharing mutable objects across threads.

### Three Common Probe Pitfalls

**Primitives cannot express "unfiltered".** If an entity has `boolean available`, a new probe already holds `false`. Without excluding that property, `false` can become a search predicate. Use wrappers where appropriate in the model, or add the path to `withIgnorePaths` when the property does not participate in the filter.

**Default initialization generates unintended predicates.** If a constructor assigns `createdAt = Instant.now()` or `status = ACTIVE`, the probe is no longer empty for those properties. Audit default fields when extending an entity. An auditing-managed timestamp generally does not belong in a form filter like this.

**Include-null is different from ignoring a field.** Enabling `withIncludeNullValues()` means including `null` values in predicate construction (`IS NULL`); it does not mean "optional". For this form, keep the ignore-null policy.

## 6. Sharing Pagination and Sorting Rules

Construct `Pageable` from validated inputs:

```java
import java.util.Objects;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

final class ProductPages {
    private ProductPages() {}

    static Pageable of(int page, int size, String sortKey,
                       Sort.Direction direction) {
        if (page < 0) {
            throw new IllegalArgumentException("page must be >= 0");
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException("size must be in range 1..100");
        }
        Objects.requireNonNull(direction, "direction");
        Objects.requireNonNull(sortKey, "sortKey");

        String property = switch (sortKey) {
            case "price" -> "price";
            case "name" -> "name";
            case "createdAt" -> "createdAt";
            default -> throw new IllegalArgumentException(
                "Unsupported sort key: " + sortKey
            );
        };

        Sort sort = Sort.by(direction, property)
            .and(Sort.by(Sort.Direction.ASC, "id"));
        return PageRequest.of(page, size, sort);
    }
}
```

The `size` limit and allowlisted keys are API decisions of this exercise. Do not pass an arbitrary property name from the client directly as an internal sort path.

`id` is a unique key in the dataset, so `id ASC` determines the order among products with equal prices. This makes comparing pages reproducible on a static dataset. It does not create a multi-request snapshot if records are added, deleted, or repriced between reads.

Do not fetch all data and filter in Java after pagination. Filtering afterward can yield underfilled pages while `totalElements` reflects the pre-filter dataset. Criteria must be passed into the query before applying page limits.

## 7. Completing the QBE Search Flow

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductSearchService {
    private final ProductRepository repository;

    public ProductSearchService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Page<Product> search(String tenantId, ProductFilter filter,
                                int page, int size, String sortKey,
                                Sort.Direction direction) {
        var example = ProductExamples.of(tenantId, filter);
        Pageable pageable = ProductPages.of(
            page, size, sortKey, direction
        );
        return repository.findAll(example, pageable);
    }
}
```

Illustrative call from a component with the service injected:

```java
Page<Product> result = service.search(
    "tenant-a",
    new ProductFilter(" COFFEE ", "accessories", ProductStatus.ACTIVE),
    0,
    1,
    "price",
    Sort.Direction.ASC
);
```

The semantically equivalent conditions are:

```text
 tenantId = tenant-a
 AND name contains coffee, case-insensitive per matcher
 AND category = accessories
 AND status = ACTIVE
 ORDER BY price ASC, id ASC
```

With the given dataset, page `0` contains ID `[102]`, page `1` contains ID `[105]`, and total results is `2`. Record `201` does not belong to the result set despite matching name, category, status, and price.

`QueryByExampleExecutor` provides an overload accepting `Example` and `Pageable`, along with `exists`, `count`, and `findOne`. `findOne` is unsuitable for forms that may match multiple products: it can throw an error when more than one result matches. See [QueryByExampleExecutor Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/QueryByExampleExecutor.html).

## 8. Recognizing QBE Limits Before Extending

Suppose a new requirement is:

```text
 tenantId = current tenant
 AND status = ACTIVE
 AND (name contains text OR category contains text)
 AND price >= minPrice
 AND price <= maxPrice
```

This shape is well suited for moving to Querydsl in this exercise. Standard QBE does not express arbitrary `AND`/`OR` groupings and does not turn numeric values on a probe into range operators.

Do not work around this by setting `price = minPrice` on the probe: that matches an exact value, not a `>=` condition. Nor should you switch `matchingAll()` to `matchingAny()` just to create an `OR` group for name and category. `matchingAny()` applies to all participating criteria, including `tenantId` if tenant remains in the probe.

In the multi-tenant example, the following expression has the wrong meaning:

```text
 tenantId = tenant-a OR name contains coffee OR category = accessories
```

A product belonging to `tenant-b` only needs a matching category to satisfy this expression. What must be preserved is keeping the tenant outside the `OR` group and combining it with `AND`.

Expression grouping limits do not mean all nested property paths are disallowed. A path like `address.city`, if supported by the store, is different from a parenthesized logical group.

## 9. The Querydsl Approach for Advanced Criteria

### 9.1. Prerequisites

The repository implementation must support Querydsl. The project needs Querydsl libraries, Jakarta Persistence-compatible JPA integration, and an annotation processor to generate the `QProduct` metamodel from the entity.

Select artifacts and versions compatible with the application's dependency stack. Do not hand-write the `QProduct` class just to silence IDE errors, as the generated class must accurately reflect entity property names and types. If the metamodel is missing, finish configuring code generation before applying this snippet. Executor support is described in [Spring Data Querydsl Extension](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html#core.extensions.querydsl).

Repository choice for the advanced approach:

```java
import org.springframework.data.querydsl.QuerydslPredicateExecutor;
import org.springframework.data.repository.Repository;

public interface ProductQuerydslRepository
        extends Repository<Product, Long>,
                QuerydslPredicateExecutor<Product> {
}
```

You can use this interface for a dedicated Querydsl flow in the practice exercise, or mix the executor into the existing repository if that is your project's chosen structure. There is no need to rewrite every fixed query method in Querydsl.

### 9.2. Filter DTO and Predicate Builder

```java
import java.math.BigDecimal;

public record ProductAdvancedFilter(
    String text,
    ProductStatus status,
    BigDecimal minPrice,
    BigDecimal maxPrice
) {}
```

The builder locks in the mandatory tenant right at the start, then appends optional conditions:

```java
import java.util.Objects;
import com.querydsl.core.BooleanBuilder;
import com.querydsl.core.types.Predicate;

final class ProductPredicates {
    private ProductPredicates() {}

    static Predicate of(String tenantId, ProductAdvancedFilter filter) {
        Objects.requireNonNull(filter, "filter");
        String requiredTenant = ProductExamples.requireTenant(tenantId);
        validatePriceRange(filter);

        QProduct p = QProduct.product;
        BooleanBuilder builder = new BooleanBuilder(
            p.tenantId.eq(requiredTenant)
        );

        if (filter.status() != null) {
            builder.and(p.status.eq(filter.status()));
        }

        String text = ProductExamples.optionalText(filter.text());
        if (text != null) {
            builder.and(
                p.name.containsIgnoreCase(text)
                    .or(p.category.containsIgnoreCase(text))
            );
        }

        if (filter.minPrice() != null) {
            builder.and(p.price.goe(filter.minPrice()));
        }
        if (filter.maxPrice() != null) {
            builder.and(p.price.loe(filter.maxPrice()));
        }

        return builder;
    }

    private static void validatePriceRange(ProductAdvancedFilter filter) {
        if (filter.minPrice() != null && filter.minPrice().signum() < 0) {
            throw new IllegalArgumentException("minPrice must be >= 0");
        }
        if (filter.maxPrice() != null && filter.maxPrice().signum() < 0) {
            throw new IllegalArgumentException("maxPrice must be >= 0");
        }
        if (filter.minPrice() != null && filter.maxPrice() != null
                && filter.minPrice().compareTo(filter.maxPrice()) > 0) {
            throw new IllegalArgumentException("minPrice must be <= maxPrice");
        }
    }
}
```

`Predicate` here is **`com.querydsl.core.types.Predicate`**, distinct from `java.util.function.Predicate`. It is not a function executed in memory over each loaded entity.

The expression `.and(nameCondition.or(categoryCondition))` intentionally constructs the `OR` group first before combining it with mandatory conditions. A new builder is instantiated per call; never retain it as a shared field mutable across requests.

### 9.3. Executing with Pageable

In an application service with `ProductQuerydslRepository querydslRepository` injected:

```java
var filter = new ProductAdvancedFilter(
    "accessories",
    ProductStatus.ACTIVE,
    new java.math.BigDecimal("90000"),
    new java.math.BigDecimal("90000")
);

var predicate = ProductPredicates.of("tenant-a", filter);
var pageable = ProductPages.of(0, 20, "price", Sort.Direction.ASC);

Page<Product> result = querydslRepository.findAll(predicate, pageable);
```

`QuerydslPredicateExecutor` provides a `findAll(Predicate, Pageable)` overload returning `Page`. You do not need to load the full result set via `findAll(predicate)` and slice pages manually. See [QuerydslPredicateExecutor Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/querydsl/QuerydslPredicateExecutor.html).

With the practice dataset, the resulting IDs are **[102, 105]**. The product names do not contain `accessories`, but the category does, so the `OR` group matches. Record `103` fails status and price range; record `201` fails the tenant filter.

Price bounds in this example are closed: `goe` includes prices equal to the lower bound, and `loe` includes prices equal to the upper bound. Inputs with `minPrice > maxPrice` are rejected rather than silently returning an empty page and masking user input errors.

## 10. How Derived Queries, QBE, and Querydsl Work Together

In this lesson's design, they are three repository entry points suited to three distinct needs:

| Need | Choice | Reason in the exercise |
| --- | --- | --- |
| Find one product by tenant and ID | Query method | Fixed predicate, concise method name |
| List active products of a tenant | Query method | Clear and stable query shape |
| Search form with optional name, category, status | QBE | Builds a probe from entered values |
| Price range or `name OR category` group | Querydsl | Needs explicit operators and logical grouping |

You cannot "call a query method first and then apply an Example to the Page" to get a query with all predicates and accurate pagination metadata. If an endpoint uses QBE or Querydsl, put all mandatory constraints of that endpoint into that query expression.

When two mechanisms can express the same requirement, you can cross-check them on the same data. For instance, QBE with only tenant and `ACTIVE` must return the same ID set as `findByTenantIdAndStatus` when using the same `Pageable`. Do not compare two filters with fundamentally different semantics and conclude one API is broken.

## 11. Mapping Results to DTOs and Auditing Considerations

A simple output DTO:

```java
import java.math.BigDecimal;

public record ProductRow(Long id, String name, BigDecimal price) {}
```

In the application service:

```java
Page<ProductRow> rows = result.map(product -> new ProductRow(
    product.getId(),
    product.getName(),
    product.getPrice()
));
```

This maps already-fetched entities into DTOs while preserving pagination metadata. It does not automatically restrict the columns fetched from the database. If query-level projection is needed, check the capabilities of the fluent API or repository implementation in use.

In this example, `createdAt` is populated when seeding practice data; the lesson does not assume auditing is already enabled. If you later switch this field to auditing, continue keeping it out of probes when the form has no time criteria. If searching by a creation time range is required, design a dedicated DTO and range operators instead of accidentally matching on a default timestamp.

## 12. Verification Scenarios to Complete the Practice

The following scenarios are verification criteria for an implementation project, not test run outputs from this document. Load the described dataset into an isolated test database before verifying.

| Scenario | Key inputs | Expectation |
| --- | --- | --- |
| Derived status query | `tenant-a`, `ACTIVE`, ascending price | IDs `102, 105, 104, 101` |
| Full QBE | name `COFFEE`, category `accessories`, `ACTIVE` | IDs `102, 105` |
| Whitespace normalization | name with leading/trailing spaces | Same results as normalized name |
| No optional fields | `ProductFilter(null, null, null)`, `tenant-a` | Only the five `tenant-a` records |
| No matches | non-existent name | Page with empty content, total `0` |
| Paging across equal prices | full QBE, size `1` | Page `0` is `102`; page `1` is `105` |
| Other tenant with matching data | full filter for `tenant-a` | ID `201` excluded |
| Querydsl `OR` group and price bounds | text `accessories`, `ACTIVE`, `90000..90000` | IDs `102, 105` |
| Inverted price range | `minPrice` greater than `maxPrice` | Error thrown before calling repository |
| Missing tenant | `null` or blank string | Query rejected |
| Invalid paging or sort | negative page, size over `100`, unknown key | Input rejected |

Example JUnit method in an integration test with `ProductRepository repository` injected and fixture data loaded:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Sort;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void qbeKeepsTenantAndStablePages() {
    var example = ProductExamples.of(
        "tenant-a",
        new ProductFilter(" COFFEE ", "accessories", ProductStatus.ACTIVE)
    );

    var first = repository.findAll(example,
        ProductPages.of(0, 1, "price", Sort.Direction.ASC));
    var second = repository.findAll(example,
        ProductPages.of(1, 1, "price", Sort.Direction.ASC));

    assertEquals(List.of(102L), first.getContent().stream()
        .map(Product::getId).toList());
    assertEquals(List.of(105L), second.getContent().stream()
        .map(Product::getId).toList());
    assertEquals(2L, first.getTotalElements());
    assertEquals(2, first.getTotalPages());
}
```

This test verifies content and metadata on a real query. A mock returning an expected `Page` only tests invocation wiring; it does not verify how the adapter translates the matcher or predicate into a store query.

Add data with casing differences, boundary prices, and out-of-range prices whenever those rules affect the contract. When production uses a different database engine than a lightweight test database, also verify collations, string matching behavior, and numeric types on the target engine.

## 13. Diagnosing Errors from Results and Evaluating Performance

| Symptom | Cause to check |
| --- | --- |
| QBE always returns empty | Probe retains ID, timestamp, empty string, or unintended default values |
| Name filter matches too broadly across other fields | Substring or ignore-case configuration applied globally |
| Products from another tenant appear | Tenant missing in one query path or `OR` grouped incorrectly |
| Only matches prices equal to lower bound | Price placed on probe instead of using range operators |
| `QProduct` not found | Annotation processor did not run, output not recognized, or incompatible dependencies |
| Page has fewer items while total remains large | Java-side filtering applied after repository pagination |
| Equally priced products change order | Missing unique secondary sort or data changed between requests |
| Queries with ranges and `OR` become unreadable | Split builder into small helper expressions named by business intent |

Once behavior is correct, inspect generated queries and execution plans on representative data volumes. Substring containment searches often cannot leverage standard indexes; switching from QBE to Querydsl does not automatically change that characteristic. Appropriate indexes depend on tenant distribution, status selectivity, search predicates, and return ordering.

`Page` needs to provide total counts and may incur an additional count query. When totals do not serve the UX, evaluate APIs returning `Slice` or another traversal form supported by your version and store; do not assume an executor overload returning `Slice` exists simply because `Page` does.

The practice is complete when every query path enforces the right tenant, optional fields have consistent semantics, ordering and page boundaries are explained by data, and the choice between query methods, QBE, or Querydsl stems directly from actual predicate shape.
