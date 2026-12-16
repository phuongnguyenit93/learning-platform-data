# Building a Search Filter Using Specifications with Optional Conditions

## Exercise Objectives

In this hands-on exercise, you will build a product search API using Java and Spring Data JPA `Specification`. Upon completion, you will be able to:

- Model each search condition as a reusable specification.
- Add a condition only when the user actually provides a value.
- Combine conditions with `AND`, while using `OR` inside a multi-field search condition.
- Separate condition descriptions from database querying and execution.
- Add pagination, controlled sorting, and tests covering multiple filter combinations.

## 1. Problem and Expected Results

A store has a large product catalog. The search screen lets users combine arbitrary criteria: keyword, category, status, and price range. Some users search only by keyword; others filter by category and status; some combine all criteria.

We need to expose the endpoint:

```http
GET /api/products?keyword=bluetooth&category=audio&status=ACTIVE&minPrice=500000&maxPrice=2000000&page=0&size=20&sortBy=price&direction=asc
```

Every filter parameter is optional. If a parameter is omitted, the API does not apply the corresponding condition. When multiple conditions are supplied, a product must satisfy all of them. Specifically, `keyword` must match the product's name **or** description.

The response is a page of data containing the product list and pagination metadata. Abbreviated example:

```json
{
  "content": [
    {
      "id": 12,
      "name": "Tai nghe Bluetooth",
      "category": "audio",
      "price": 1250000.00,
      "status": "ACTIVE"
    }
  ],
  "number": 0,
  "size": 20,
  "totalElements": 1,
  "totalPages": 1
}
```

In this lesson, `Specification` is a way to express query predicates using the Criteria API. We describe *which products match*; Spring Data JPA converts the specification into a query, and the JPA provider generates SQL suited to the database.

## 2. Project and Data Model Setup

The example uses Java 17 or later, Spring Boot 3.x, Spring Data JPA, and Jakarta Persistence. The project requires dependencies managed by Spring Boot's dependency management:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>com.h2database</groupId>
        <artifactId>h2</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Create the status enum:

```java
package com.example.catalog.product;

public enum ProductStatus {
    DRAFT,
    ACTIVE,
    DISCONTINUED
}
```

Create the `Product` entity. The fields `name`, `description`, `category`, `price`, and `status` serve the filters; `createdAt` serves as the default sort field if you extend the API.

```java
package com.example.catalog.product;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.LocalDateTime;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 160)
    private String name;

    @Column(length = 2000)
    private String description;

    @Column(nullable = false, length = 80)
    private String category;

    @Column(nullable = false, precision = 12, scale = 2)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private ProductStatus status;

    @Column(nullable = false)
    private LocalDateTime createdAt;

    protected Product() {
        // JPA requires a no-arg constructor.
    }

    public Product(String name, String description, String category,
                   BigDecimal price, ProductStatus status,
                   LocalDateTime createdAt) {
        this.name = name;
        this.description = description;
        this.category = category;
        this.price = price;
        this.status = status;
        this.createdAt = createdAt;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public String getDescription() { return description; }
    public String getCategory() { return category; }
    public BigDecimal getPrice() { return price; }
    public ProductStatus getStatus() { return status; }
    public LocalDateTime getCreatedAt() { return createdAt; }
}
```

Keep prices as `BigDecimal` to avoid binary floating-point errors from `float`/`double` when comparing monetary amounts. Status is stored using `EnumType.STRING` so stored data does not depend on enum ordinal positions.

## 3. Declaring Search Input

Create a record to receive the filter parameters. Minimum and maximum prices may be absent; if provided, they must be non-negative.

```java
package com.example.catalog.product;

import jakarta.validation.constraints.DecimalMin;
import java.math.BigDecimal;

public record ProductSearchRequest(
    String keyword,
    String category,
    ProductStatus status,
    @DecimalMin(value = "0.00", message = "Minimum price must be non-negative")
    BigDecimal minPrice,
    @DecimalMin(value = "0.00", message = "Maximum price must be non-negative")
    BigDecimal maxPrice
) {}
```

This is input data, not a query string. Do not concatenate SQL from these values. We will convert each valid value into a `Specification` and let the Criteria API construct parameterized query expressions.

## 4. Writing Small Specifications

Create `ProductSpecifications`. Each method returns an independent condition. Keeping them small makes testing, reuse, and reading query intent easier.

```java
package com.example.catalog.product;

import org.springframework.data.jpa.domain.Specification;

import java.math.BigDecimal;
import java.util.Locale;

public final class ProductSpecifications {
    private ProductSpecifications() {}

    public static Specification<Product> nameOrDescriptionContains(String keyword) {
        String normalized = escapeLike(keyword.trim().toLowerCase(Locale.ROOT));
        String pattern = "%" + normalized + "%";

        return (root, query, cb) -> cb.or(
            cb.like(cb.lower(root.<String>get("name")), pattern, '\\'),
            cb.like(cb.lower(root.<String>get("description")), pattern, '\\')
        );
    }

    public static Specification<Product> categoryEquals(String category) {
        String normalized = category.trim().toLowerCase(Locale.ROOT);
        return (root, query, cb) -> cb.equal(
            cb.lower(root.<String>get("category")), normalized
        );
    }

    public static Specification<Product> statusEquals(ProductStatus status) {
        return (root, query, cb) -> cb.equal(root.get("status"), status);
    }

    public static Specification<Product> priceAtLeast(BigDecimal minPrice) {
        return (root, query, cb) -> cb.greaterThanOrEqualTo(
            root.<BigDecimal>get("price"), minPrice
        );
    }

    public static Specification<Product> priceAtMost(BigDecimal maxPrice) {
        return (root, query, cb) -> cb.lessThanOrEqualTo(
            root.<BigDecimal>get("price"), maxPrice
        );
    }

    private static String escapeLike(String value) {
        return value.replace("\\", "\\\\")
                    .replace("%", "\\%")
                    .replace("_", "\\_");
    }
}
```

Note two points:

- `nameOrDescriptionContains` uses `OR`: the keyword may appear in either the name or the description. Independent filters will be joined with `AND` in the next step.
- `escapeLike` treats user-entered `%` and `_` as literal characters. Without escaping, these two characters act as wildcards in `LIKE` expressions. The character `\\` is passed as the escape character to the Criteria API.

`root.get("name")` references the entity attribute, not the SQL column name. In larger projects, you can enable the JPA static metamodel to replace strings with `Product_` and catch attribute-name errors at compile time.

## 5. Combining Optional Conditions

Create a method that builds the composite specification. Start with `cb.conjunction()`, which is equivalent to a true condition, so when no filters are present the query returns all products permitted by the application's access control and data scope.

```java
public static Specification<Product> from(ProductSearchRequest filter) {
    Specification<Product> spec = (root, query, cb) -> cb.conjunction();

    if (filter.keyword() != null && !filter.keyword().isBlank()) {
        spec = spec.and(nameOrDescriptionContains(filter.keyword()));
    }
    if (filter.category() != null && !filter.category().isBlank()) {
        spec = spec.and(categoryEquals(filter.category()));
    }
    if (filter.status() != null) {
        spec = spec.and(statusEquals(filter.status()));
    }
    if (filter.minPrice() != null) {
        spec = spec.and(priceAtLeast(filter.minPrice()));
    }
    if (filter.maxPrice() != null) {
        spec = spec.and(priceAtMost(filter.maxPrice()));
    }

    return spec;
}
```

Place the `from` method inside the `ProductSpecifications` class from the previous section, right before the closing `}` of the class. The `if` statements here only decide which conditions are included in the specification; they do not generate SQL themselves or dictate row-reading order. At runtime, Spring Data JPA combines the predicates and sends the query to the database.

We can visualize the composite expression as follows:

```text
keyword (name LIKE ... OR description LIKE ...)
    AND category = ...
    AND status = ...
    AND price >= ...
    AND price <= ...
```

Lines corresponding to omitted parameters will not appear in the expression. This is the core idea of the exercise: the specification of the desired result is built from the set of conditions actually present.

## 6. Connecting Specifications to the Repository

Extend `JpaSpecificationExecutor<Product>` so the repository can accept specifications.

```java
package com.example.catalog.product;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

public interface ProductRepository extends
        JpaRepository<Product, Long>,
        JpaSpecificationExecutor<Product> {
}
```

When calling `findAll(specification, pageable)`, Spring Data JPA generates both the data query and the count query for the result page. We do not have to write a separate repository method for every combination of filters.

## 7. Handling Safe Pagination and Sorting

Create a service to validate business rules for the filter, enforce page size limits, and restrict allowed sort properties. Users may only choose published fields; never pass an arbitrary string directly as a property path.

```java
package com.example.catalog.product;

import org.springframework.data.domain.*;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

import java.util.Set;

@Service
public class ProductSearchService {
    private static final Set<String> SORTABLE_FIELDS =
        Set.of("name", "price", "createdAt");

    private final ProductRepository repository;

    public ProductSearchService(ProductRepository repository) {
        this.repository = repository;
    }

    public Page<Product> search(ProductSearchRequest filter,
                                int page, int size,
                                String sortBy, String direction) {
        if (page < 0) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                "page must be greater than or equal to 0");
        }
        if (size < 1 || size > 100) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                "size must be between 1 and 100");
        }
        if (filter.minPrice() != null && filter.maxPrice() != null
                && filter.minPrice().compareTo(filter.maxPrice()) > 0) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                "minPrice must not exceed maxPrice");
        }
        if (sortBy == null || !SORTABLE_FIELDS.contains(sortBy)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                "Unsupported sort field");
        }

        Sort.Direction sortDirection;
        try {
            sortDirection = Sort.Direction.fromString(direction);
        } catch (IllegalArgumentException ex) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST,
                "direction only accepts asc or desc");
        }

        Pageable pageable = PageRequest.of(
            page, size, Sort.by(sortDirection, sortBy)
        );
        return repository.findAll(ProductSpecifications.from(filter), pageable);
    }
}
```

Checking `minPrice` and `maxPrice` in the service layer handles a rule involving two fields simultaneously. Restricting `sortBy` prevents callers from sorting by internal or unsupported properties. Filter values remain handled as parameterized data by the Criteria API.

## 8. Exposing the Search Endpoint

Create a response DTO so the API does not return JPA entities directly:

```java
package com.example.catalog.product;

import java.math.BigDecimal;

public record ProductResponse(
    Long id,
    String name,
    String category,
    BigDecimal price,
    ProductStatus status
) {
    public static ProductResponse from(Product product) {
        return new ProductResponse(
            product.getId(), product.getName(), product.getCategory(),
            product.getPrice(), product.getStatus()
        );
    }
}
```

The controller binds the filter record from query parameters and returns a page of DTOs:

```java
package com.example.catalog.product;

import jakarta.validation.Valid;
import org.springframework.data.domain.Page;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/products")
public class ProductController {
    private final ProductSearchService searchService;

    public ProductController(ProductSearchService searchService) {
        this.searchService = searchService;
    }

    @GetMapping
    public Page<ProductResponse> search(
            @Valid @ModelAttribute ProductSearchRequest filter,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(defaultValue = "createdAt") String sortBy,
            @RequestParam(defaultValue = "desc") String direction) {

        return searchService.search(filter, page, size, sortBy, direction)
            .map(ProductResponse::from);
    }
}
```

Make sure Bean Validation is enabled via `spring-boot-starter-validation`. Under standard Spring MVC configuration, `@Valid` triggers `@DecimalMin` checks on the record. The service continues validating cross-field rules and pagination limits.

## 9. Testing Filter Combinations

Write repository integration tests using `@DataJpaTest`. We need to prove three behaviors: no filter does not accidentally exclude data; multiple conditions are joined with `AND`; keyword matches both name and description.

```java
package com.example.catalog.product;

import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

import java.math.BigDecimal;
import java.time.LocalDateTime;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class ProductSpecificationTest {
    @Autowired
    private ProductRepository repository;

    @Autowired
    private EntityManager entityManager;

    @BeforeEach
    void setUp() {
        LocalDateTime now = LocalDateTime.of(2026, 12, 1, 9, 0);
        entityManager.persist(new Product(
            "Tai nghe Bluetooth", "Chống ồn chủ động", "audio",
            new BigDecimal("1200000"), ProductStatus.ACTIVE, now));
        entityManager.persist(new Product(
            "Loa mini", "Kết nối Bluetooth 5.3", "audio",
            new BigDecimal("800000"), ProductStatus.ACTIVE, now.plusDays(1)));
        entityManager.persist(new Product(
            "Tai nghe có dây", "Dành cho chơi game", "audio",
            new BigDecimal("400000"), ProductStatus.ACTIVE, now.plusDays(2)));
        entityManager.persist(new Product(
            "Tai nghe Bluetooth Pro", "Phiên bản mới", "audio",
            new BigDecimal("1500000"), ProductStatus.DRAFT, now.plusDays(3)));
        entityManager.flush();
    }

    @Test
    void returnsAllProductsWhenNoFilterIsProvided() {
        ProductSearchRequest filter = new ProductSearchRequest(
            null, null, null, null, null);

        Page<Product> result = repository.findAll(
            ProductSpecifications.from(filter), PageRequest.of(0, 20));

        assertThat(result.getTotalElements()).isEqualTo(4);
    }

    @Test
    void combinesFiltersAndMatchesKeywordInNameOrDescription() {
        ProductSearchRequest filter = new ProductSearchRequest(
            "bluetooth", "audio", ProductStatus.ACTIVE,
            new BigDecimal("800000"), new BigDecimal("1200000"));

        Page<Product> result = repository.findAll(
            ProductSpecifications.from(filter),
            PageRequest.of(0, 20, Sort.by("price")));

        assertThat(result.getContent())
            .extracting(Product::getName)
            .containsExactly("Loa mini", "Tai nghe Bluetooth");
    }

    @Test
    void appliesOnlyTheMinimumPriceWhenMaximumIsAbsent() {
        ProductSearchRequest filter = new ProductSearchRequest(
            null, null, null, new BigDecimal("1000000"), null);

        Page<Product> result = repository.findAll(
            ProductSpecifications.from(filter), PageRequest.of(0, 20));

        assertThat(result.getTotalElements()).isEqualTo(2);
    }
}
```

In the second test, `Tai nghe Bluetooth` matches the keyword via its name, whereas `Loa mini` matches via its description. Both belong to the `audio` category, have `ACTIVE` status, and fall within the closed price interval `[800000, 1200000]`. Lower-priced and `DRAFT` products are excluded by their respective conditions.

Run the tests with Maven:

```bash
mvn test -Dtest=ProductSpecificationTest
```

If the project uses Gradle, run its corresponding test task. This exercise focuses on verifying query results at the repository layer; no production database connection is needed.

## 10. Testing the API with Scenarios

After starting the application and loading sample data, try the following requests:

| Scenario | Query string | Result to observe |
|---|---|---|
| No filter | `/api/products` | Returns all products the caller is allowed to view, on the default page |
| Keyword search only | `/api/products?keyword=bluetooth` | Searches in name or description, case-insensitively |
| Single category filter | `/api/products?category=audio` | Returns only products in category `audio` |
| Combining status and price | `/api/products?status=ACTIVE&minPrice=500000&maxPrice=2000000` | All conditions are applied simultaneously |
| Pagination and sorting | `/api/products?page=1&size=10&sortBy=price&direction=desc` | Returns the second page, up to 10 items, price descending |
| Invalid price range | `/api/products?minPrice=2000000&maxPrice=500000` | Returns HTTP 400 with the price range rule message |
| Unsupported sort field | `/api/products?sortBy=internalNote` | Returns HTTP 400; arbitrary properties are not passed to `Sort` |

Verify result count, ordering, `totalElements`, `totalPages`, and HTTP status codes. If your sample data differs from the example, record the loaded data before concluding a query is wrong.

## 11. Considerations When Scaling Up

**Empty and null filters.** Decide explicitly whether an empty string means no filter or a value to search for. In this exercise, blank or whitespace-only `keyword` and `category` are ignored; enums and numeric values are ignored only when `null`.

**Table relationships.** If category is a separate entity, you can use `root.join("category", JoinType.INNER)` and filter on attributes of the category entity. When joining one-to-many relationships, a product may appear multiple times in results; consider `query.distinct(true)` and verify the count query during pagination.

**Pagination and fetching.** Do not arbitrarily add fetch joins for collection relationships to paginated queries. Doing so can duplicate rows or force the ORM to paginate in memory. You can use projections, two-step queries, or a separate data-loading strategy after fetching the page of IDs.

**Performance.** Use `EXPLAIN` on a real database to inspect execution plans. Consider indexes for frequently filtered columns such as `status`, `category`, and `price`; `%keyword%` searches may not use standard B-tree indexes effectively. For heavy text search needs, consider full-text search or a dedicated search engine.

**Security and data scoping.** Parameter binding prevents filter values from becoming SQL syntax. However, filtering does not replace authorization. If users may only view products belonging to their own store or tenant, the tenant/authorization condition must always be added from the server-side authentication context rather than accepting an arbitrary `tenantId` from the query string. Sortable fields require an allow-list as shown in the example.

**Testing.** Beyond the sample cases, test strings containing `%`, `_`, backslashes, uppercase/lowercase, exact boundary values, zero results, invalid enums, out-of-range pages, and filters combining many conditions simultaneously.

## 12. Extension Exercises

Implement the following requirements in the project:

1. Add `createdFrom` and `createdTo` of type `LocalDate` to the request. Convert the start date to start-of-day and the end date to end-of-day using a clearly defined timezone, then build a Specification for the time range.
2. Add `hasDescription` of type `Boolean`. When `true`, keep only products with a non-null, non-empty description; when `false`, keep only products without a description. Note that `false` is an explicitly supplied value and must not be treated as absent.
3. Support filtering by multiple statuses. Use `IN` in the Criteria API and clearly define whether an empty list skips the filter or returns no results.
4. Write tests for inverted price ranges, whitespace-only keywords, `%`/`_` characters, out-of-bounds pages, and sort fields not in the allow-list.
5. Measure query plans with larger datasets; record indexes used, query time, and the impact of substring keyword search.

For each extension, keep the same principle: a clearly named business condition, expressed as its own Specification, composed into the query only when the input is meaningful, and tested both independently and in combination.

## 13. Completion Criteria

- [ ] Search API works with all optional parameters.
- [ ] Omitting filters does not add extra filter conditions beyond mandatory access scoping.
- [ ] Keyword matches name or description; other criteria are combined with `AND`.
- [ ] `minPrice` and `maxPrice` are inclusive bounds; an inverted range returns HTTP 400.
- [ ] Pagination enforces a size limit; sorting only accepts fields in the allow-list.
- [ ] Tests prove results with no filter, combined conditions, and a single price bound.
- [ ] User input is never directly concatenated into SQL or arbitrary sort property names.

## Conclusion

`Specification` turns search filters into composable conditions. Each condition describes a rule, while Spring Data JPA and the Criteria API handle translating them into queries. This structure lets you add or remove criteria without creating a repository method for every combination, while providing a clean boundary for semantic testing, input validation, and performance evaluation.
