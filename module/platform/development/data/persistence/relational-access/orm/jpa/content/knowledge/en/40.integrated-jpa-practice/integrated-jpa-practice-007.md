# Building Dynamic Search with JPQL and Criteria

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge Group:** Integrated Practice

A product listing page typically has a keyword box, category filter, price range, status, creation date, sorting, and pagination. If every combination of conditions were written as a separate repository method, the number of queries would grow rapidly, logic would be duplicated, it would be hard to guarantee that every query applies security conditions like tenant scope, and testing would become difficult.

**Dynamic search** means constructing the set of conditions from the criteria the user actually provides. In JPA, there are two common approaches:

- **Dynamic JPQL:** Assemble fixed syntax fragments controlled by the developer, then bind **all client-supplied values** via named parameters.
- **Criteria API:** Represent the query using Java objects such as CriteriaBuilder, CriteriaQuery, Root, Predicate, Join, and Order. This fits cases where many conditional branches, AND/OR operators, joins, and projections are systematically composed.

This lab builds **both search approaches for the same filter set**, tests edge cases, and compares their strengths and trade-offs across security, performance, and maintainability.

Example request:

~~~text
GET /products?keyword=keyboard
    &categoryId=20
    &minPrice=500000
    &maxPrice=2000000
    &status=ACTIVE
    &sort=PRICE_ASC
    &page=0
    &size=20
~~~

Expected result requirements:
1. Only Products **belonging to the authenticated tenant** and not soft-deleted.
2. Add predicates only for filters that have values.
3. Never concatenate raw input into JPQL syntax or ORDER BY.
4. Search keywords case-insensitively, escaping wildcard characters when literal matching is intended.
5. Deterministic sorting using a unique tie-breaker.
6. The count query and data query use the **same conditions**.
7. Return DTOs; do not automatically serialize the JPA entity graph.
8. Test NULL handling, price boundaries, timestamps, AND/OR combinations, cross-tenant isolation, and pagination.

## 1. Lab Objectives

- Know how to separate **mandatory conditions** (tenant, soft delete, permissions) from **optional conditions** (keyword, category, price, status, date).
- Design a typed SearchFilter with validation and normalization at the application boundary.
- Write safe dynamic JPQL using named parameters.
- Use CriteriaBuilder.and/or/equal/like/greaterThanOrEqualTo/lessThan.
- Create DTO constructor projections and a LEFT JOIN for an optional category.
- Build an accurate count query across multiple conditions, pagination, and a sort allowlist.
- Understand the differences among to-many joins, countDistinct, fetch joins, and projections.
- Know when to use Spring Data Specification, Criteria, JPQL, or alternative solutions.
- Measure SQL query shape, optimize indexes/EXPLAIN, and avoid N+1 and resource-heavy requests.
- Write integration tests verifying real results and authorization.

## 2. Multi-Tenant Product Problem

Two main tables:

~~~text
categories
  id             PK
  tenant_id
  name

products
  id             PK
  tenant_id
  category_id    FK nullable
  name
  sku
  price
  status
  deleted
  created_at
~~~

Illustrative dataset:

| ID | Tenant | Name | Category | Price | Status | Deleted |
|---:|---|---|---|---:|---|---|
| 101 | tenant-a | Mechanical Keyboard | 20 | 1.500.000 | ACTIVE | false |
| 102 | tenant-a | Office Keyboard | 20 | 400.000 | ACTIVE | false |
| 103 | tenant-a | Wireless Mouse | 30 | 700.000 | ACTIVE | false |
| 104 | tenant-a | Gaming Keyboard | 20 | 2.500.000 | DRAFT | false |
| 105 | tenant-a | Legacy Keyboard | 20 | 900.000 | ACTIVE | true |
| 201 | tenant-b | Mechanical Keyboard Pro | 20 | 1.100.000 | ACTIVE | false |

Searching keyword=keyboard, categoryId=20, minPrice=500000, maxPrice=2000000, status=ACTIVE for tenant-a must return **Product 101**. Soft-deleted Product 105 must be excluded, and Product 201 belonging to tenant-b must not appear even though it matches the data conditions.

### 2.1. Filter Rules

- **keyword:** trim; blank is treated as no filter; case-insensitive, searches name or SKU; %, _, and the escape character are treated literally.
- **categoryId:** matches the specified ID; if omitted, Products without a Category are still allowed to appear.
- **minPrice:** price greater than or equal to.
- **maxPrice:** price less than or equal to.
- **status:** member of the enum and a status the user is permitted to view.
- **createdFromInclusive:** createdAt starting from the lower timestamp, inclusive.
- **createdToExclusive:** createdAt less than the upper timestamp, exclusive.
- **sort:** one of the allowlisted keys, with an ID tie-breaker.
- **page/size:** 0-based page, size bounded safely.

### 2.2. Tenant ID Is Not an Arbitrary Filter

The effective tenant must come from an authenticated principal or trusted tenant context, never merely from a client-supplied query parameter. Both data and count queries must include p.tenantId = :tenantId. A query with complete business logic that omits the tenant condition is still an authorization vulnerability.

### 2.3. Entities Are Not Request DTOs

Do not instantiate an empty Product entity and use its nullable fields as filters. A Search DTO describes **search criteria**, whereas an Entity represents persistent state and the JPA lifecycle.

## 3. Entities and Output DTO

### 3.1. ProductStatus

~~~java
package com.example.catalog.domain;

public enum ProductStatus {
    DRAFT,
    ACTIVE,
    ARCHIVED
}
~~~

### 3.2. Category

~~~java
package com.example.catalog.persistence;

import jakarta.persistence.*;

@Entity
@Table(name = "categories")
public class Category {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(nullable = false, length = 150)
    private String name;

    protected Category() {}

    public Category(String tenantId, String name) {
        this.tenantId = tenantId;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getName() { return name; }
}
~~~

### 3.3. Product

~~~java
package com.example.catalog.persistence;

import com.example.catalog.domain.ProductStatus;
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(
    name = "products",
    indexes = {
        @Index(
            name = "idx_product_tenant_visible_date",
            columnList = "tenant_id, deleted, created_at"
        ),
        @Index(
            name = "idx_product_tenant_category",
            columnList = "tenant_id, category_id"
        )
    },
    uniqueConstraints = @UniqueConstraint(
        name = "uk_product_tenant_sku",
        columnNames = {"tenant_id", "sku"}
    )
)
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 24)
    private ProductStatus status;

    @Column(nullable = false)
    private boolean deleted;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "category_id")
    private Category category;

    protected Product() {}

    public Product(
            String tenantId,
            String name,
            String sku,
            BigDecimal price,
            ProductStatus status,
            Instant createdAt,
            Category category) {

        this.tenantId = tenantId;
        this.name = name;
        this.sku = sku;
        this.price = price;
        this.status = status;
        this.createdAt = createdAt;
        this.category = category;
        this.deleted = false;
    }

    public Long getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getName() { return name; }
    public String getSku() { return sku; }
    public BigDecimal getPrice() { return price; }
    public ProductStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public Category getCategory() { return category; }
    public boolean isDeleted() { return deleted; }
}
~~~

This is an illustrative model, not a complete production schema. Tenant/referential constraints, migrations, auditing, domain getters/setters, uniqueness policies, and generator strategies must be chosen according to your real system.

### 3.4. ProductListItem DTO

~~~java
package com.example.catalog.api;

import java.math.BigDecimal;

public record ProductListItem(
    Long id,
    String name,
    String sku,
    BigDecimal price,
    String categoryName
) {}
~~~

The response selects only the required fields. Do not return the Product entity directly or expose tenantId/deleted/internalCost/lazy collections.

### 3.5. SearchPage DTO

~~~java
package com.example.catalog.api;

import java.util.List;

public record SearchPage<T>(
    List<T> items,
    long total,
    int page,
    int size
) {}
~~~

Total counts the records matching **all filters prior to pagination**.

## 4. Normalizing and Validating Filters

### 4.1. Sort Keys Are Enums, Not Client-Supplied SQL Fragments

~~~java
package com.example.catalog.api;

public enum ProductSort {
    NEWEST,
    OLDEST,
    PRICE_ASC,
    PRICE_DESC,
    NAME_ASC
}
~~~

Suppose the client sends sort=PRICE_ASC; the application maps it to ProductSort.PRICE_ASC. If the client sends raw text like PRICE_ASC; DELETE FROM ..., it is not a valid enum and is rejected instead of ever becoming JPQL.

### 4.2. SearchFilter

~~~java
package com.example.catalog.api;

import com.example.catalog.domain.ProductStatus;
import java.math.BigDecimal;
import java.time.Instant;

public record ProductSearchFilter(
    String keyword,
    Long categoryId,
    BigDecimal minPrice,
    BigDecimal maxPrice,
    ProductStatus status,
    Instant createdFromInclusive,
    Instant createdToExclusive,
    ProductSort sort,
    int page,
    int size
) {
    public ProductSearchFilter {

        if (page < 0) {
            throw new IllegalArgumentException("page < 0");
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException(
                "size must be 1..100"
            );
        }
        if (categoryId != null && categoryId <= 0) {
            throw new IllegalArgumentException(
                "categoryId must be positive"
            );
        }
        if (minPrice != null && minPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "minPrice must be nonnegative"
            );
        }
        if (maxPrice != null && maxPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "maxPrice must be nonnegative"
            );
        }
        if (minPrice != null && maxPrice != null
                && minPrice.compareTo(maxPrice) > 0) {
            throw new IllegalArgumentException(
                "minPrice > maxPrice"
            );
        }
        if (createdFromInclusive != null
                && createdToExclusive != null
                && !createdFromInclusive.isBefore(
                    createdToExclusive
                )) {
            throw new IllegalArgumentException(
                "createdFrom must precede createdTo"
            );
        }
        if (keyword != null) {
            keyword = keyword.trim();

            if (keyword.isEmpty()) {
                keyword = null;
            } else if (keyword.length() > 100) {
                throw new IllegalArgumentException(
                    "keyword too long"
                );
            }
        }
        if (sort == null) {
            sort = ProductSort.NEWEST;
        }
    }
}
~~~

A compact record constructor can normalize keyword and sort before fields are assigned. Do not confuse filter validation with authorization: tenant and resource visibility are enforced separately.

### 4.3. Price Bounds

Use BigDecimal instead of float/double for monetary amounts. With min=500000, max=2000000, the condition is:

~~~text
p.price >= :minPrice
AND
p.price <= :maxPrice
~~~

min > max is invalid input and should not silently return an empty list. If business requirements allow min or max to be negative (e.g., loss reports), adjust validation per domain rules.

### 4.4. Half-Open Time Intervals

For a time interval:

~~~text
[startInclusive, endExclusive)
~~~

generate the predicates:

~~~text
p.createdAt >= :createdFromInclusive
p.createdAt < :createdToExclusive
~~~

This avoids having to guess timestamp precision when a UI selects calendar dates. If the UI allows searching by date in Asia/Ho_Chi_Minh, convert the start of that day and the start of the next day into Instant using the corresponding ZoneId before querying.

### 4.5. NULL and "No Filter" Are Two Different Requirements

In this problem:
- categoryId=null means **do not filter by category**.
- categoryId=20 means only Products belonging to Category#20.
- Finding Products without a category is a separate criterion; it requires a field such as categoryMode=UNCATEGORIZED or boolean uncategorizedOnly.

Do not assume categoryId=null means SQL IS NULL, as that would make categorized Products disappear whenever the user leaves the filter unselected.

## 5. Keyword Search and Avoiding Unintended Wildcards

### 5.1. LIKE Is Pattern Matching

In SQL/JPQL, the percent sign normally matches zero or more characters, and underscore matches a single character. If a client searches for the literal string 100%, an unescaped pattern will return broader results than intended.

### 5.2. Choose an Explicit Escape Character

You can use an exclamation mark as the escape character:

~~~java
package com.example.catalog.search;

import java.util.Locale;

public final class LikePatterns {

    private LikePatterns() {}

    public static String containsLiteral(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "keyword must be provided"
            );
        }

        String normalized =
            value.trim().toLowerCase(Locale.ROOT);

        String escaped = normalized
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");

        return "%" + escaped + "%";
    }
}
~~~

Examples:
- keyword=Keyboard → pattern=%keyboard%
- keyword=100% → pattern=%100!%%
- keyword=A_B → pattern=%a!_b%
- keyword=Wow! → pattern=%wow!!%

This is **LIKE literal escaping**, not HTML escaping or a replacement for SQL parameter binding. You must still bind the pattern as a parameter.

### 5.3. JPQL LIKE with an Escape Character

~~~java
String jpql = """
    select p from Product p
    where lower(p.name) like :keyword escape '!'
    """;

List<Product> products =
    em.createQuery(jpql, Product.class)
      .setParameter(
          "keyword",
          LikePatterns.containsLiteral("100%")
      )
      .getResultList();
~~~

If you want to search in name **or** sku:

~~~text
(
  lower(p.name) like :keyword escape '!'
  OR
  lower(p.sku) like :keyword escape '!'
)
~~~

You must **parenthesize the OR** so it combines properly via AND with tenant/deleted/other filters. If written without parentheses:

~~~text
p.tenantId = :tenant
AND lower(p.name) LIKE :keyword
OR lower(p.sku) LIKE :keyword
~~~

because AND has higher precedence than OR, the SKU branch can bypass the tenant filter → **cross-tenant data leak**.

### 5.4. LOWER Is Not Full Linguistic Search

LOWER enables case-insensitive search in many cases, but:
- Unicode case-folding rules may differ between JVM and DB;
- Vietnamese diacritics, collation, and accent normalization may produce differing results;
- LOWER(column) can prevent ordinary B-tree indexes from being used easily;
- LIKE '%word%' has a leading wildcard, so many DBs cannot use B-trees effectively;
- Consider full-text, trigram, or a dedicated search engine for large datasets.

This guide uses LOWER+LIKE to illustrate portable JPQL, not as a full linguistic text search engine.

## 6. Dynamic JPQL: Only Assemble Fixed Syntax Fragments

### 6.1. Two Common Approaches

**Approach A — static query with null checks:**

~~~java
@Query("""
    select p
    from Product p
    where p.tenantId = :tenant
      and p.deleted = false
      and (:status is null or p.status = :status)
      and (:minPrice is null or p.price >= :minPrice)
    """)
List<Product> search(
    String tenant,
    ProductStatus status,
    BigDecimal minPrice
);
~~~

Easy to read when there are very few filters, but:
- All null guards remain in the SQL;
- The provider/database may struggle to infer types for null parameters;
- Optimizer/index selectivity may be suboptimal;
- With many filters and OR groups, the query becomes long and hard to maintain.

**Approach B — assemble WHERE from present filters:**

~~~text
base predicates:
  tenantId = :tenantId
  deleted = false

if keyword:
  and (name like :keyword or sku like :keyword)

if categoryId:
  and categoryId = :categoryId

if minPrice:
  and price >= :minPrice

if maxPrice:
  and price <= :maxPrice
~~~

Approach B sends the database only the predicates actually needed. The next section implements this fully with named parameters, projection, sorting, and count.

### 6.2. Minimum Safety Rules

**You may assemble developer-defined syntax:**

~~~java
if (filter.minPrice() != null) {
    conditions.add("p.price >= :minPrice");
}
~~~

**Do not concatenate raw input as an expression:**

~~~java
conditions.add("p.price >= " + rawRequestValue);
~~~

**Do not do:**

~~~java
String order = " order by " + sortFromHttp;
~~~

**Use an enum allowlist instead:**

~~~java
String order = switch (filter.sort()) {
    case NEWEST -> "p.createdAt desc, p.id desc";
    case OLDEST -> "p.createdAt asc, p.id asc";
    case PRICE_ASC -> "p.price asc, p.id asc";
    case PRICE_DESC -> "p.price desc, p.id desc";
    case NAME_ASC -> "p.name asc, p.id asc";
};
~~~

The sort fragment comes from **fixed string literals**, never from a raw client-supplied property name.

## 7. Compiling the WHERE Clause and Named Parameters

We want to use **the exact same set of predicates and parameters** for both the data query and the count query, avoiding bugs where a page returns rows from one dataset while total counts another.

### 7.1. Record Holding Generated JPQL Parts

~~~java
package com.example.catalog.search;

import java.util.Map;

public record JpqlSearchParts(
    String whereClause,
    Map<String, Object> parameters
) {}
~~~

### 7.2. ProductJpqlPredicateBuilder

~~~java
package com.example.catalog.search;

import com.example.catalog.api.ProductSearchFilter;
import java.util.*;

public final class ProductJpqlPredicateBuilder {

    private ProductJpqlPredicateBuilder() {}

    public static JpqlSearchParts build(
            String authorizedTenantId,
            ProductSearchFilter filter) {

        Objects.requireNonNull(filter, "filter");

        if (authorizedTenantId == null
                || authorizedTenantId.isBlank()) {
            throw new IllegalArgumentException(
                "Missing authorized tenant"
            );
        }

        List<String> predicates = new ArrayList<>();
        Map<String, Object> params = new LinkedHashMap<>();

        // Mandatory conditions, independent of client filters.
        predicates.add("p.tenantId = :tenantId");
        predicates.add("p.deleted = false");
        params.put("tenantId", authorizedTenantId);

        if (filter.keyword() != null) {
            predicates.add(
                """
                (
                    lower(p.name) like :keyword escape '!'
                    or lower(p.sku) like :keyword escape '!'
                )
                """
            );
            params.put(
                "keyword",
                LikePatterns.containsLiteral(filter.keyword())
            );
        }

        if (filter.categoryId() != null) {
            predicates.add(
                "p.category.id = :categoryId"
            );
            params.put("categoryId", filter.categoryId());
        }

        if (filter.minPrice() != null) {
            predicates.add("p.price >= :minPrice");
            params.put("minPrice", filter.minPrice());
        }

        if (filter.maxPrice() != null) {
            predicates.add("p.price <= :maxPrice");
            params.put("maxPrice", filter.maxPrice());
        }

        if (filter.status() != null) {
            predicates.add("p.status = :status");
            params.put("status", filter.status());
        }

        if (filter.createdFromInclusive() != null) {
            predicates.add("p.createdAt >= :from");
            params.put(
                "from", filter.createdFromInclusive()
            );
        }

        if (filter.createdToExclusive() != null) {
            predicates.add("p.createdAt < :to");
            params.put(
                "to", filter.createdToExclusive()
            );
        }

        return new JpqlSearchParts(
            " where " + String.join(" and ", predicates),
            Map.copyOf(params)
        );
    }
}
~~~

Only **fixed** JPQL fragments live inside the builder. Client-supplied values are stored in params and passed through setParameter.

### 7.3. Why Is the Keyword Group Parenthesized?

The WHERE clause must mean:

~~~text
tenant = :tenant
AND deleted = false
AND (name LIKE :keyword OR sku LIKE :keyword)
AND price >= :min
~~~

If written without parentheses:

~~~text
tenant = :tenant AND name LIKE :keyword
OR sku LIKE :keyword
~~~

then the SKU branch is no longer constrained by tenant. This is both a logic bug and a potential **authorization vulnerability**.

### 7.4. Map.copyOf

The builder adds params only for present filters, so the Map contains no null values. Map.copyOf creates an immutable copy so callers cannot accidentally mutate values after the WHERE clause has been compiled. If a design permits null parameter values, use a different collection since Map.copyOf rejects nulls.

## 8. Sort Allowlist and Deterministic Ordering

~~~java
package com.example.catalog.search;

import com.example.catalog.api.ProductSort;

public final class ProductJpqlSorts {

    private ProductJpqlSorts() {}

    public static String orderBy(ProductSort sort) {
        return switch (sort) {
            case NEWEST ->
                "p.createdAt desc, p.id desc";
            case OLDEST ->
                "p.createdAt asc, p.id asc";
            case PRICE_ASC ->
                "p.price asc, p.id asc";
            case PRICE_DESC ->
                "p.price desc, p.id desc";
            case NAME_ASC ->
                "p.name asc, p.id asc";
        };
    }
}
~~~

Notes:
- Never accept raw ORDER BY fragments from the client.
- Named parameters cannot replace property names or SQL identifiers.
- ID serves as a tie-breaker because multiple Products can share the same price/name/createdAt.
- Deterministic ordering alone does not prevent row shifts caused by concurrent inserts/deletes between two page requests.

## 9. Complete Dynamic JPQL Repository

### 9.1. Interface

~~~java
package com.example.catalog.search;

import com.example.catalog.api.*;

public interface ProductSearchRepository {
    SearchPage<ProductListItem> search(
        String authorizedTenantId,
        ProductSearchFilter filter
    );
}
~~~

### 9.2. Implementation Using EntityManager

~~~java
package com.example.catalog.search;

import com.example.catalog.api.*;
import jakarta.persistence.*;
import org.springframework.stereotype.Repository;
import java.util.Map;

@Repository
public class ProductJpqlSearchRepository
        implements ProductSearchRepository {

    @PersistenceContext
    private EntityManager em;

    @Override
    public SearchPage<ProductListItem> search(
            String authorizedTenantId,
            ProductSearchFilter filter) {

        JpqlSearchParts parts =
            ProductJpqlPredicateBuilder.build(
                authorizedTenantId, filter
            );

        String dataJpql = """
            select new com.example.catalog.api.ProductListItem(
                p.id, p.name, p.sku, p.price, c.name
            )
            from Product p
            left join p.category c
            """
            + parts.whereClause()
            + " order by "
            + ProductJpqlSorts.orderBy(filter.sort());

        String countJpql =
            "select count(p) from Product p"
            + parts.whereClause();

        TypedQuery<ProductListItem> data =
            em.createQuery(
                dataJpql, ProductListItem.class
            );

        TypedQuery<Long> count =
            em.createQuery(countJpql, Long.class);

        for (Map.Entry<String, Object> entry
                : parts.parameters().entrySet()) {
            data.setParameter(
                entry.getKey(), entry.getValue()
            );
            count.setParameter(
                entry.getKey(), entry.getValue()
            );
        }

        long offset =
            (long) filter.page() * filter.size();

        if (offset > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                "Page offset too large"
            );
        }

        data.setFirstResult((int) offset);
        data.setMaxResults(filter.size());

        return new SearchPage<>(
            data.getResultList(),
            count.getSingleResult(),
            filter.page(),
            filter.size()
        );
    }
}
~~~

### 9.3. Roles of Each Component

- **ProductJpqlPredicateBuilder:** centralized location for mandatory security predicates and optional filters.
- **ProductJpqlSorts:** single place translating sort enum values into JPQL fragments.
- **Data query:** selects the ProductListItem DTO with a LEFT JOIN to to-one Category, ordering, offset, and limit.
- **Count query:** counts over the exact same WHERE clause without ordering, offset, or limit.
- **EntityManager:** binds typed parameters and executes queries.

Category is a many-to-one relationship, so LEFT JOIN Category does not duplicate Product rows. If the query later joins a to-many collection, count and pagination must be handled differently.

### 9.4. Why Doesn't the Count Query Have LEFT JOIN Category?

Count does not need categoryName, so there is no need to join solely for projection. When the categoryId filter is present, the expression p.category.id may generate an implicit join depending on how the provider builds SQL; the result includes only products belonging to that Category. When categoryId is absent, products without a category are still counted.

### 9.5. Service Retrieving Tenant from a Trusted Context

~~~java
@Service
public class ProductSearchService {

    private final ProductSearchRepository repository;
    private final TenantAccess tenantAccess;

    public ProductSearchService(
            ProductSearchRepository repository,
            TenantAccess tenantAccess) {
        this.repository = repository;
        this.tenantAccess = tenantAccess;
    }

    @Transactional(readOnly = true)
    public SearchPage<ProductListItem> search(
            ProductSearchFilter filter) {

        String tenantId =
            tenantAccess.requirePermission(
                "PRODUCT_READ"
            );

        return repository.search(tenantId, filter);
    }
}
~~~

TenantAccess is an application-implemented abstraction. If both ProductJpqlSearchRepository and ProductCriteriaSearchRepository implement the interface, Spring must resolve the desired bean via @Qualifier or appropriate configuration.

### 9.6. A Read-Only Transaction Does Not Automatically Guarantee One Snapshot Across Both Queries

Under PostgreSQL READ COMMITTED, the data query and count query can read separate snapshots. If concurrent INSERT/DELETE operations occur between them, total and items may reflect different points in time. readOnly=true is a transaction hint; if business requirements demand a consistent read snapshot, configure the appropriate isolation/snapshot strategy with the actual DB.

## 10. Dynamic JPQL: Test Cases to Verify

| Filter | Predicate | What to Verify |
|---|---|---|
| keyword=null | No LIKE | Still retrieves valid Products |
| keyword="  " | Normalized to null | Avoids pointless LIKE '%%' |
| keyword="mouse" | name OR sku | Proper AND/OR parentheses |
| keyword="100%" | Escaped LIKE | % character is treated literally |
| categoryId=20 | category.id = 20 | Excludes uncategorized items |
| No categoryId | No category predicate | Uncategorized items still appear |
| minPrice=500000 | >= minPrice | Boundary 500000 is included |
| maxPrice=2000000 | <= maxPrice | Boundary 2000000 is included |
| status=ACTIVE | enum parameter | No raw SQL string |
| from/to | >= from, < to | Half-open range |
| deleted=true | Always excluded | Mandatory filter |
| tenant-b | Always excluded for tenant-a | Mandatory tenant predicate |
| sort=NAME_ASC | name asc, id asc | Tie-breaker |
| page=1,size=20 | offset 20, limit 20 | Never returns outside page bounds |

## 11. When Dynamic JPQL String Building Becomes Hard to Maintain

Dynamic JPQL works well when:
- The number of filter branches is moderate;
- The query shape is relatively stable;
- AND/OR groups are clear and not deeply nested;
- Projection and count are straightforward.

However, consider Criteria when:
- Many AND/OR groups are composed across multiple modules;
- Joins are conditionally added or omitted depending on filter groups;
- EXISTS, subqueries, or aggregates/HAVING are involved;
- Multiple repository queries reuse predicate rules;
- Property names are refactored frequently.

Criteria constructs an **expression tree via Java API**, reducing the risk of mismatched parentheses in JPQL strings, though you still must verify query shape, authorization, and provider-generated SQL.

## 12. Criteria API: Turning Queries into Expression Trees

Criteria API is part of Jakarta Persistence and lets you build queries through an object model instead of raw JPQL strings.

### 12.1. Core Components

| Component | Role | Example |
|---|---|---|
| EntityManager | Provides CriteriaBuilder | em.getCriteriaBuilder() |
| CriteriaBuilder | Creates Predicates, Orders, expressions | cb.equal(...), cb.like(...) |
| CriteriaQuery<T> | Query typed to result T | cb.createQuery(ProductListItem.class) |
| Root<Product> | Root entity in FROM | cq.from(Product.class) |
| Path<X> | Accesses property | root.get("price") |
| Predicate | Boolean condition | cb.greaterThanOrEqualTo(...) |
| Join<X,Y> | Joins an association | root.join("category", JoinType.LEFT) |
| Order | Ordering specification | cb.asc(root.get("price")) |
| Selection | Projection specification | cb.construct(ProductListItem.class, ...) |

### 12.2. Simple Criteria Query

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Product> cq =
    cb.createQuery(Product.class);

Root<Product> p = cq.from(Product.class);

cq.select(p);

cq.where(
    cb.and(
        cb.equal(p.get("tenantId"), authorizedTenantId),
        cb.isFalse(p.get("deleted")),
        cb.greaterThanOrEqualTo(
            p.<BigDecimal>get("price"),
            new BigDecimal("500000")
        )
    )
);

cq.orderBy(
    cb.desc(p.get("createdAt")),
    cb.desc(p.get("id"))
);

List<Product> result =
    em.createQuery(cq).getResultList();
~~~

This example returns managed Product entities, suitable when business logic needs entities. For public listing pages, subsequent sections use DTO projections to avoid loading unnecessary associations and state.

### 12.3. root.get Uses Persistent Attribute Names

~~~java
root.get("createdAt")
~~~

uses the Java property name, not the SQL column name created_at. This string-literal approach is still error-prone during refactoring; you can adopt the **JPA static metamodel** for stronger type safety when your project configures the corresponding annotation processor.

### 12.4. Criteria Is Not Automatically Safe If the Tenant Predicate Is Omitted

Criteria queries avoid raw SQL concatenation, but authorization is still broken if tenant scoping is missing. The query builder should enforce mandatory conditions on **every branch**, and the service must supply the trusted tenantId.

## 13. Writing Reusable Predicate Builders

Extract the WHERE conditions into a function accepting CriteriaBuilder, Root, and filter. Benefit: both the data query and count query share the **exact same rules** even though their Roots are two separate instances.

### 13.1. ProductCriteriaPredicates

~~~java
package com.example.catalog.search;

import com.example.catalog.api.ProductSearchFilter;
import com.example.catalog.persistence.Product;
import jakarta.persistence.criteria.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.*;

public final class ProductCriteriaPredicates {

    private ProductCriteriaPredicates() {}

    public static List<Predicate> build(
            CriteriaBuilder cb,
            Root<Product> root,
            String authorizedTenant,
            ProductSearchFilter filter) {

        Objects.requireNonNull(cb);
        Objects.requireNonNull(root);
        Objects.requireNonNull(filter);

        if (authorizedTenant == null
                || authorizedTenant.isBlank()) {
            throw new IllegalArgumentException(
                "Missing authorized tenant"
            );
        }

        List<Predicate> parts = new ArrayList<>();

        // Mandatory predicates.
        parts.add(
            cb.equal(
                root.get("tenantId"),
                authorizedTenant
            )
        );
        parts.add(
            cb.isFalse(root.get("deleted"))
        );

        if (filter.keyword() != null) {
            String pattern = LikePatterns.containsLiteral(
                filter.keyword()
            );

            Predicate nameMatches = cb.like(
                cb.lower(root.get("name")),
                pattern,
                '!'
            );

            Predicate skuMatches = cb.like(
                cb.lower(root.get("sku")),
                pattern,
                '!'
            );

            parts.add(
                cb.or(nameMatches, skuMatches)
            );
        }

        if (filter.categoryId() != null) {
            parts.add(
                cb.equal(
                    root.get("category").get("id"),
                    filter.categoryId()
                )
            );
        }

        if (filter.minPrice() != null) {
            parts.add(
                cb.greaterThanOrEqualTo(
                    root.<BigDecimal>get("price"),
                    filter.minPrice()
                )
            );
        }

        if (filter.maxPrice() != null) {
            parts.add(
                cb.lessThanOrEqualTo(
                    root.<BigDecimal>get("price"),
                    filter.maxPrice()
                )
            );
        }

        if (filter.status() != null) {
            parts.add(
                cb.equal(
                    root.get("status"),
                    filter.status()
                )
            );
        }

        if (filter.createdFromInclusive() != null) {
            parts.add(
                cb.greaterThanOrEqualTo(
                    root.<Instant>get("createdAt"),
                    filter.createdFromInclusive()
                )
            );
        }

        if (filter.createdToExclusive() != null) {
            parts.add(
                cb.lessThan(
                    root.<Instant>get("createdAt"),
                    filter.createdToExclusive()
                )
            );
        }

        return parts;
    }
}
~~~

In current JPA versions, the CriteriaBuilder.like overload with an escape char is supported directly; if a provider/database dialect handles LIKE escaping differently, write an integration test against the target DB. The pattern is still produced by the trusted **LikePatterns** routine rather than raw SQL concatenation.

### 13.2. AND All Predicates

~~~java
List<Predicate> predicates =
    ProductCriteriaPredicates.build(
        cb, root, authorizedTenant, filter
    );

cq.where(
    cb.and(predicates.toArray(Predicate[]::new))
);
~~~

You can pass an array directly to cq.where. Using cb.and makes it explicit that all predicates in the set must **simultaneously hold**, while keyword already encapsulates its own OR group.

### 13.3. A Predicate Is Bound to Its Query Context

Never create a Predicate with Root A and try to attach it to CriteriaQuery B with a different Root B. The data query and count query must invoke the builder with their **own separate Roots**, because expressions and paths are bound to their originating query tree.

### 13.4. Mandatory Conditions vs. Optional Conditions

Placing tenant/deleted at the top of the builder is an important convention, yet security review must still inspect **all query paths** in the project to verify they go through the builder. Do not treat this builder as database-wide protection if another repository still exposes an unscoped findAll() or native SQL missing the tenant filter.

## 14. Sorting with Criteria Order

### 14.1. ProductCriteriaOrders

~~~java
package com.example.catalog.search;

import com.example.catalog.api.ProductSort;
import com.example.catalog.persistence.Product;
import jakarta.persistence.criteria.*;
import java.util.List;

public final class ProductCriteriaOrders {

    private ProductCriteriaOrders() {}

    public static List<Order> by(
            CriteriaBuilder cb,
            Root<Product> root,
            ProductSort sort) {

        return switch (sort) {
            case NEWEST -> List.of(
                cb.desc(root.get("createdAt")),
                cb.desc(root.get("id"))
            );
            case OLDEST -> List.of(
                cb.asc(root.get("createdAt")),
                cb.asc(root.get("id"))
            );
            case PRICE_ASC -> List.of(
                cb.asc(root.get("price")),
                cb.asc(root.get("id"))
            );
            case PRICE_DESC -> List.of(
                cb.desc(root.get("price")),
                cb.desc(root.get("id"))
            );
            case NAME_ASC -> List.of(
                cb.asc(root.get("name")),
                cb.asc(root.get("id"))
            );
        };
    }
}
~~~

CriteriaBuilder generates SQL ordering from **properties chosen in code**, never from raw client sort expressions. The ProductSort enum is validated at the API boundary.

### 14.2. Nullable Sort Keys

For nullable fields such as categoryName, NULLS FIRST/LAST ordering can vary across databases/dialects. If the API contract requires a fixed rule, handle it via an expression/case or provider/DB-specific ordering and test it. In our example, price/name/createdAt are NOT NULL, so this issue does not arise yet.

### 14.3. Sorting by Category Name

If you add a CATEGORY_NAME sort option, the data query already has LEFT JOIN Category and can order by categoryJoin.get("name"), while the count query needs no sorting. In some databases, sorting on a nullable Category places uncategorized Products differently (first vs. last). Specify null placement explicitly in the API contract.

## 15. Complete Criteria Repository with DTO and Count

### 15.1. Search Implementation

~~~java
package com.example.catalog.search;

import com.example.catalog.api.*;
import com.example.catalog.persistence.*;
import jakarta.persistence.*;
import jakarta.persistence.criteria.*;
import org.springframework.stereotype.Repository;
import java.util.List;

@Repository("productCriteriaSearchRepository")
public class ProductCriteriaSearchRepository
        implements ProductSearchRepository {

    @PersistenceContext
    private EntityManager em;

    @Override
    public SearchPage<ProductListItem> search(
            String authorizedTenant,
            ProductSearchFilter filter) {

        CriteriaBuilder cb = em.getCriteriaBuilder();

        // DATA QUERY
        CriteriaQuery<ProductListItem> cq =
            cb.createQuery(ProductListItem.class);

        Root<Product> root = cq.from(Product.class);
        Join<Product, Category> category =
            root.join("category", JoinType.LEFT);

        cq.select(cb.construct(
            ProductListItem.class,
            root.get("id"),
            root.get("name"),
            root.get("sku"),
            root.get("price"),
            category.get("name")
        ));

        List<Predicate> conditions =
            ProductCriteriaPredicates.build(
                cb, root, authorizedTenant, filter
            );

        cq.where(
            conditions.toArray(Predicate[]::new)
        );

        cq.orderBy(
            ProductCriteriaOrders.by(
                cb, root, filter.sort()
            )
        );

        TypedQuery<ProductListItem> data =
            em.createQuery(cq);

        long offset =
            (long) filter.page() * filter.size();

        if (offset > Integer.MAX_VALUE) {
            throw new IllegalArgumentException(
                "Page offset too large"
            );
        }

        data.setFirstResult((int) offset);
        data.setMaxResults(filter.size());

        // COUNT QUERY: NEW ROOT, SAME RULES
        CriteriaQuery<Long> countCq =
            cb.createQuery(Long.class);

        Root<Product> countRoot =
            countCq.from(Product.class);

        countCq.select(cb.count(countRoot));

        List<Predicate> countConditions =
            ProductCriteriaPredicates.build(
                cb,
                countRoot,
                authorizedTenant,
                filter
            );

        countCq.where(
            countConditions.toArray(Predicate[]::new)
        );

        long total =
            em.createQuery(countCq)
              .getSingleResult();

        return new SearchPage<>(
            data.getResultList(),
            total,
            filter.page(),
            filter.size()
        );
    }
}
~~~

### 15.2. Key Takeaways

- Data query and count query create **distinct Roots** and call the shared predicate builder.
- Data query performs LEFT JOIN Category to populate categoryName; count query omits unnecessary projection joins.
- Because Category is many-to-one, joining it does not duplicate Product rows.
- Never fetch-join a collection in a query using setFirstResult/setMaxResults.
- Do not return managed Product entities from a public list API when only five fields are needed.
- The application service remains responsible for authorization before calling the repository.
- If both implementations are registered in the same Spring context, choose the bean via @Qualifier or a strategy configuration.

### 15.3. Two Queries and Consistent Snapshot Requirements

Count and data execute separately; on a READ COMMITTED database with concurrent writes, they may observe database state at two different instants. That is a normal pagination consistency trade-off, not a Criteria-specific bug.

If a strict snapshot is required, evaluate database isolation/snapshot semantics and overhead. If an exact total is unnecessary, returning Slice/hasNext can eliminate the count query altogether.

### 15.4. Comparing JPQL and Criteria Queries

| Aspect | Dynamic JPQL | Criteria API |
|---|---|---|
| WHERE structure | List of fixed string condition fragments | List of Predicate objects |
| Named parameters | Must bind via setParameter | Typed expressions in query tree |
| Keyword OR | Parentheses in string | cb.or() |
| Price/Instant | JPQL comparison | cb.greaterThanOrEqualTo/lessThan |
| Join Category | LEFT JOIN p.category c | root.join("category", LEFT) |
| DTO | select new ... | cb.construct(...) |
| Order | String allowlist | Criteria Order allowlist |
| Count | Second JPQL string | Second CriteriaQuery<Long> |
| Property refactoring | String literals prone to typos | String Paths still prone to typos; metamodel is safer |
| Complex queries | Strings become unwieldy | Explicit expression tree, though verbose |
| Actual SQL | Generated by provider/dialect | Generated by provider/dialect |

Criteria API does not automatically generate faster SQL than JPQL; both are compiled into SQL by the JPA provider. Evaluate **query plans** and code clarity rather than assuming one is inherently faster.

## 16. AND, OR, and Parentheses in Complex Filters

### 16.1. A Search with Two Conditional Branches

Suppose the requirement is:

- Always belongs to tenant-a and not deleted.
- Price falls within the specified range.
- Simultaneously satisfies **either of two branches**:
  - Status ACTIVE and name contains "keyboard"; or
  - Status DRAFT and SKU starts with "PRE-".

Logical expression:

~~~text
tenant = :tenant AND deleted = false
AND price BETWEEN :min AND :max
AND (
    (status = ACTIVE AND name matches keyword)
    OR
    (status = DRAFT AND sku starts with PRE-)
)
~~~

Without grouping the OR properly, the DRAFT branch could bypass price, deleted, or tenant filters.

### 16.2. Building the Structure Directly with Criteria

~~~java
Predicate activeName = cb.and(
    cb.equal(root.get("status"), ProductStatus.ACTIVE),
    cb.like(
        cb.lower(root.get("name")),
        "%keyboard%"
    )
);

Predicate draftSku = cb.and(
    cb.equal(root.get("status"), ProductStatus.DRAFT),
    cb.like(root.get("sku"), "PRE-%")
);

Predicate specialGroup = cb.or(
    activeName,
    draftSku
);

Predicate finalCondition = cb.and(
    cb.equal(root.get("tenantId"), authorizedTenant),
    cb.isFalse(root.get("deleted")),
    cb.greaterThanOrEqualTo(
        root.<BigDecimal>get("price"), minPrice
    ),
    cb.lessThanOrEqualTo(
        root.<BigDecimal>get("price"), maxPrice
    ),
    specialGroup
);
~~~

The literals "%keyboard%" and "PRE-%" here are **developer-fixed patterns** for illustration; user-entered strings must be normalized, escaped, and bound/typed properly. Never concatenate raw user input into a JPQL expression.

### 16.3. Distinguishing OR Inside Keyword vs. OR Across Filters

- Keyword matching name/sku: **internal OR** within one filter.
- Across distinct filters: **AND** with tenant, deleted, price, status.
- If the user selects multiple statuses: normally **IN** or OR over statuses, not AND status=ACTIVE AND status=DRAFT.
- If requiring at least one among multiple tags: usually EXISTS or IN/OR over tag IDs, not requiring all tags simultaneously on a single join alias.

### 16.4. Empty Logic of AND/OR

In boolean algebra:
- AND of an empty set evaluates to true.
- OR of an empty set evaluates to false.

CriteriaBuilder provides conjunction()/disjunction() for these cases. However, **never** leave the entire WHERE clause empty when optional filters are absent: tenant/deleted must still be applied.

## 17. NULL, IN, EXISTS, and Three-State Search Patterns

### 17.1. "No Filter" Differs from "Search for NULL"

If categoryId is omitted, Products without a Category remain valid matches. If a user explicitly wants only uncategorized Products, design a dedicated filter.

Example enum:

~~~java
public enum CategoryMode {
    ANY,
    ASSIGNED,
    UNASSIGNED
}
~~~

Criteria predicate:

~~~java
switch (categoryMode) {
    case ANY -> {
        // No predicate added.
    }
    case ASSIGNED -> predicates.add(
        cb.isNotNull(root.get("category"))
    );
    case UNASSIGNED -> predicates.add(
        cb.isNull(root.get("category"))
    );
}
~~~

Equivalent JPQL:

~~~text
p.category is not null
p.category is null
~~~

If a specific categoryId is provided alongside mode=UNASSIGNED, **reject the contradictory combination** or define explicit precedence instead of returning confusing empty results silently.

### 17.2. Why Is `= NULL` Wrong in JPQL/SQL?

NULL represents unknown/missing; writing:

~~~text
p.category = null
~~~

is neither safe nor standard for matching NULLs. Use **IS NULL**:

~~~text
p.category is null
~~~

In Criteria API, use cb.isNull(...) and cb.isNotNull(...).

### 17.3. IN for Multiple Statuses

If the client can select multiple status values:

~~~java
List<ProductStatus> statuses =
    List.of(ProductStatus.ACTIVE, ProductStatus.DRAFT);

Predicate condition =
    root.get("status").in(statuses);
~~~

JPQL:

~~~text
p.status in :statuses
~~~

with setParameter("statuses", statuses) as supported by the provider. Validate that every status in the list is allowed to be viewed.

### 17.4. An Empty IN List Must Have Explicit Semantics

An empty list could mean:
1. **Do not filter by status**; or
2. **Match zero records**.

Never emit raw JPQL "IN ()" assuming every database accepts it. Pick a clear policy:
- If empty = no filter → add no predicate.
- If empty = match none → cb.disjunction() or an always-false predicate.

### 17.5. Filtering a To-Many Association Can Use EXISTS

Suppose Product is extended with a tags association:

~~~java
@ManyToMany(fetch = FetchType.LAZY)
@JoinTable(
    name = "product_tags",
    joinColumns = @JoinColumn(name = "product_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id")
)
private Set<Tag> tags = new HashSet<>();
~~~

To find Products having at least one tag in tagIds:

~~~text
exists (
  select 1
  from Product sub
  join sub.tags tag
  where sub.id = p.id
    and tag.id in :tagIds
)
~~~

JPQL EXISTS expresses **existence**, without joining Product to tags at the top level and multiplying rows.

### 17.6. Criteria Correlated Subquery

Given CriteriaQuery<?> query and Root<Product> root:

~~~java
Subquery<Long> tagSubquery =
    query.subquery(Long.class);

Root<Product> correlated =
    tagSubquery.correlate(root);

Join<Product, Tag> tagJoin =
    correlated.join("tags", JoinType.INNER);

tagSubquery.select(cb.literal(1L));
tagSubquery.where(
    tagJoin.get("id").in(tagIds)
);

Predicate hasTag = cb.exists(tagSubquery);
~~~

Here Tag and the tags association must be mapped in the entity model; this snippet shows an **extension** of the problem. To use it in both data and count queries, the predicate builder must accept the current query to create the subquery per **individual CriteriaQuery**, never reusing a Subquery/Root from another query.

### 17.7. EXISTS and Security Scope

If tags/related entities are tenant-scoped, verify authorization of those references. Depending on the model, the outer correlated Product is tenant-scoped, yet the tags association could still point cross-tenant if the DB permits it; the system should enforce referential integrity across both application and DB layers.

## 18. To-Many JOIN, DISTINCT, and COUNT DISTINCT

### 18.1. When a Join Multiplies Rows

Suppose one Product has 3 tags. The query:

~~~text
select p
from Product p
join p.tags t
where ...
~~~

relationally produces three rows for the same Product. Providers may deduplicate entity identity in certain cases, but **never assume** the result list and SQL count will automatically match the exact Product count.

### 18.2. JPQL DISTINCT

~~~java
String jpql = """
    select distinct p
    from Product p
    join p.tags t
    where p.tenantId = :tenant
      and p.deleted = false
      and t.id in :tagIds
    """;
~~~

For count:

~~~java
String countJpql = """
    select count(distinct p.id)
    from Product p
    join p.tags t
    where p.tenantId = :tenant
      and p.deleted = false
      and t.id in :tagIds
    """;
~~~

JPA providers/dialects generate different SQL and incur DISTINCT overhead. For many-to-many/tag filtering, **EXISTS** is often worth considering to avoid duplicates in the outer query altogether.

### 18.3. Criteria Distinct

~~~java
cq.select(root).distinct(true);

CriteriaQuery<Long> countCq =
    cb.createQuery(Long.class);

Root<Product> countRoot =
    countCq.from(Product.class);

countCq.select(
    cb.countDistinct(countRoot.get("id"))
);
~~~

If joins exist in the count query, recreate the corresponding joins/predicates on countRoot. Do not copy a Predicate attached to the data query's Root.

### 18.4. Pagination with a Collection Join

If a query runs SELECT Product JOIN FETCH p.tags alongside setFirstResult/setMaxResults, the database returns multiple rows per Product; the provider may paginate in memory or throw an error depending on configuration. This is both a correctness and performance problem.

Common solution:
1. Page over **Product IDs** using filters and a stable ORDER BY.
2. Fetch entities/related collections for that small set of IDs.
3. Assemble DTOs and **restore the page's ID order**.
4. Run a separate count using the same filters if needed.

Alternatively, use DTO projections or tailored multiple queries rather than blindly fetch-joining collections.

### 18.5. Criteria LEFT JOIN vs. INNER JOIN

- LEFT JOIN Category: preserves Products with no Category assigned.
- INNER JOIN Category: excludes Products without a Category.
- JOIN tags: can multiply rows when a product has multiple tags.
- LEFT JOIN tags followed by WHERE t.id=... usually filters out tagless rows, making it behave like an inner join.
- Every join impacts execution plan and cardinality.

Design joins according to **business requirements**, rather than adding joins "just in case".

## 19. Multi-Valued Data and Logical Filter Ordering

### 19.1. Filtering by Multiple Category IDs

~~~java
if (!categoryIds.isEmpty()) {
    Predicate oneOfCategories =
        root.get("category").get("id")
            .in(categoryIds);

    predicates.add(oneOfCategories);
}
~~~

Decide explicit semantics for an empty categoryIds list; enforce an upper bound on ID count (e.g., max 50) to avoid IN lists with tens of thousands of elements.

### 19.2. Discrete Price Ranges

If the UI supports checkboxes for ranges:
- Under 500,000;
- 500,000–1,500,000;
- Over 1,500,000;

you can compose an OR group:

~~~java
Predicate low = cb.lessThan(
    root.<BigDecimal>get("price"),
    new BigDecimal("500000")
);

Predicate mid = cb.between(
    root.<BigDecimal>get("price"),
    new BigDecimal("500000"),
    new BigDecimal("1500000")
);

Predicate high = cb.greaterThan(
    root.<BigDecimal>get("price"),
    new BigDecimal("1500000")
);

Predicate anyRange = cb.or(low, mid, high);
~~~

cb.between is inclusive on both endpoints; if adjacent ranges must not overlap, use half-open intervals or define boundary ownership explicitly.

### 19.3. User-Facing Filters Require Visibility Policies

A user permitted to see only ACTIVE Products must not arbitrarily request status=DRAFT. A client-supplied status filter is a **search narrowing preference**, not an access grant; the service should constrain allowed statuses via mandatory permission predicates.

### 19.4. Never Apply "Visibility" After Pagination

If a page fetches 20 rows and the application then filters out 15 unauthorized rows, the page ends up with only 5 items, total count is wrong, and unauthorized data was already loaded into the JVM. Push access control/tenant/visibility predicates into the query before offset and limit.

## 20. Spring Data JPA Specification

Spring Data JPA provides the **Specification<T>** abstraction to compose Criteria-based predicates. It works well for multi-part entity filters when repositories already extend JpaSpecificationExecutor.

### 20.1. Repository

~~~java
public interface ProductJpaRepository
        extends JpaRepository<Product, Long>,
                JpaSpecificationExecutor<Product> {
}
~~~

### 20.2. Single-Responsibility Specifications

~~~java
public final class ProductSpecifications {

    private ProductSpecifications() {}

    public static Specification<Product> visibleTo(
            String tenantId) {

        return (root, query, cb) -> cb.and(
            cb.equal(root.get("tenantId"), tenantId),
            cb.isFalse(root.get("deleted"))
        );
    }

    public static Specification<Product> hasStatus(
            ProductStatus status) {

        return (root, query, cb) ->
            cb.equal(root.get("status"), status);
    }

    public static Specification<Product> minPrice(
            BigDecimal price) {

        return (root, query, cb) ->
            cb.greaterThanOrEqualTo(
                root.<BigDecimal>get("price"),
                price
            );
    }

    public static Specification<Product> keyword(
            String keyword) {

        return (root, query, cb) -> {
            String pattern =
                LikePatterns.containsLiteral(keyword);

            return cb.or(
                cb.like(
                    cb.lower(root.get("name")),
                    pattern,
                    '!'
                ),
                cb.like(
                    cb.lower(root.get("sku")),
                    pattern,
                    '!'
                )
            );
        };
    }
}
~~~

These snippets require imports for org.springframework.data.jpa.domain.Specification, Product, BigDecimal, and ProductStatus; they illustrate a Spring Data JPA composition style. Do not call keyword() if keyword is null/blank since LikePatterns rejects blanks; the caller appends specs only when the filter is present.

### 20.3. Combining with Pageable

~~~java
Specification<Product> spec =
    ProductSpecifications.visibleTo(authorizedTenant);

if (filter.status() != null) {
    spec = spec.and(
        ProductSpecifications.hasStatus(
            filter.status()
        )
    );
}

if (filter.minPrice() != null) {
    spec = spec.and(
        ProductSpecifications.minPrice(
            filter.minPrice()
        )
    );
}

if (filter.keyword() != null) {
    spec = spec.and(
        ProductSpecifications.keyword(
            filter.keyword()
        )
    );
}

Pageable pageable = PageRequest.of(
    filter.page(),
    filter.size(),
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

Page<Product> result =
    repository.findAll(spec, pageable);
~~~

Note that this example **composes only a subset of filters** to illustrate Specification; production code must include category/maxPrice/date and the allowlisted sort enum to match the earlier search contract.

### 20.4. When Does Specification Fit Well?

- The project uses Spring Data JPA;
- Predicates are reused across repository methods;
- Filters primarily return Entities;
- You want and/or composition without building full query classes.

### 20.5. When Do You Need a Custom Criteria Repository Instead of Simple Specifications?

- Output requires a complex DTO projection;
- Queries use aggregates/grouping/HAVING;
- The count query differs structurally from the data query;
- Numerous joins/subqueries are added conditionally;
- A specialized keyset/cursor protocol is needed;
- Tight control over the SELECT list is required to avoid over-fetching.

### 20.6. Avoid Arbitrary Collection Fetch Joins in Specifications

A Specification calling root.fetch("orders") may be applied to both the count query and pagination queries, causing errors or multi-row fetching. Separate the fetch plan/query shape from filter predicates, or use custom Criteria/DTO projections.

### 20.7. Page<Product>.map() Can Trigger N+1 Queries

~~~java
Page<ProductListItem> dtoPage =
    result.map(product -> new ProductListItem(
        product.getId(),
        product.getName(),
        product.getSku(),
        product.getPrice(),
        product.getCategory() == null
            ? null
            : product.getCategory().getName()
    ));
~~~

If category is lazy, mapping each Product can fire a separate SELECT. Use a projection JOIN or a controlled EntityGraph/fetch plan, and measure actual SQL. Never assume "using Specification" automatically optimizes lazy relationships.

## 21. Which Query Structures Should Be Reused?

Reuse **business predicate rules**:
- Tenant visibility;
- Deleted=false;
- Allowed status;
- Category filter;
- Literal keyword matching;
- Price/date ranges.

Do not force reuse of:
- SELECT fields (public list DTO differs from admin detail);
- Order lists (each endpoint defines its sort contract);
- Fetch graphs (each use case needs different data);
- Count query shapes (to-many joins may require distinct);
- Limit/cursor mechanics.

Bundling everything into a massive "UniversalSearchBuilder" often makes code harder to understand than separate repository queries. Organize by **search use case** instead of inventing an unnecessary generic DSL.

## 22. Offset Pagination and Resource Limits

### 22.1. OFFSET + LIMIT in JPA

In JPQL/Criteria, use:

~~~java
query.setFirstResult(page * size);
query.setMaxResults(size);
~~~

Do not embed raw LIMIT/OFFSET syntax into portable JPQL. setFirstResult takes an int; for client-supplied page and size:
1. Require page >= 0;
2. Bound size between 1 and max;
3. Compute offset using long to prevent integer overflow;
4. Reject offsets larger than Integer.MAX_VALUE;
5. Enforce a max page/cost policy if the workload requires it.

### 22.2. Why Is a Large OFFSET Slow?

For an ORDER BY query, the database may have to scan and discard 1,000,000 rows before returning the next 20 rows. It must also evaluate filters and potentially sort a large dataset. Incrementing the page number does not mean constant-time query complexity.

### 22.3. Concurrent Inserts/Deletes Destabilize Pages

Suppose page one fetches Product IDs [30,29,28] ordered by createdAt desc. While the user requests page two, a new Product is inserted at the top. Offset=3 may cause Product#28 to appear again.

An ID tie-breaker prevents nondeterministic ordering among equal timestamps, but **cannot prevent positional shifts from concurrent writes**.

### 22.4. Count Queries Can Be Very Expensive

With multiple joins, '%term%' keywords, large tenants, or numerous predicates, an exact COUNT(*) may cost as much as scanning a large dataset. For infinite scroll UIs, consider returning:
- Items;
- hasNext;
- Trailing cursor;

instead of an exact total on every request. If the UI requires an exact total, measure cost and select appropriate indexes/caching.

### 22.5. Building a Slice by Fetching size + 1

~~~java
int fetchLimit = Math.addExact(filter.size(), 1);

List<ProductListItem> fetched =
    dataQuery.setMaxResults(fetchLimit)
             .getResultList();

boolean hasNext = fetched.size() > filter.size();

List<ProductListItem> items = fetched.subList(
    0,
    Math.min(fetched.size(), filter.size())
);
~~~

Apply this only when business requirements allow omitting an exact total. If returning a subList into async/long-lived structures, copy with List.copyOf(...) to avoid retaining a large backing list.

## 23. Keyset Pagination: Fetching the Next Page by Sort Key

When datasets are large or frequently updated, keyset/cursor pagination is often preferable to OFFSET. The idea: the next page begins **after the last record of the previous page** in a deterministic sort order.

### 23.1. NEWEST Example: createdAt DESC, id DESC

Page one:

~~~text
Product 105: 2026-11-15T10:00:00Z, id=105
Product 104: 2026-11-15T09:00:00Z, id=104
Product 103: 2026-11-15T09:00:00Z, id=103
~~~

Cursor extracted from the last Product:

~~~text
cursorCreatedAt = 2026-11-15T09:00:00Z
cursorId        = 103
~~~

The next page requires:

~~~text
p.createdAt < :cursorCreatedAt
OR
(
    p.createdAt = :cursorCreatedAt
    AND p.id < :cursorId
)
~~~

These predicates must be ANDed with tenant, deleted, status, keyword, and all other active filters.

### 23.2. JPQL Keyset Query

~~~java
String jpql = """
    select new com.example.catalog.api.ProductListItem(
        p.id, p.name, p.sku, p.price, c.name
    )
    from Product p
    left join p.category c
    where p.tenantId = :tenantId
      and p.deleted = false
      and (
          p.createdAt < :cursorTime
          or (
              p.createdAt = :cursorTime
              and p.id < :cursorId
          )
      )
    order by p.createdAt desc, p.id desc
    """;

List<ProductListItem> page =
    em.createQuery(jpql, ProductListItem.class)
      .setParameter("tenantId", authorizedTenant)
      .setParameter("cursorTime", lastCreatedAt)
      .setParameter("cursorId", lastId)
      .setMaxResults(21)
      .getResultList();
~~~

This condensed snippet shows only mandatory filters plus the cursor; production code must include **all other active filters** consistently and maintain identical filter state across requests.

### 23.3. Criteria Keyset Predicate

~~~java
Predicate olderTimestamp = cb.lessThan(
    root.<Instant>get("createdAt"),
    lastCreatedAt
);

Predicate sameTimeSmallerId = cb.and(
    cb.equal(root.get("createdAt"), lastCreatedAt),
    cb.lessThan(
        root.<Long>get("id"),
        lastId
    )
);

Predicate afterCursor = cb.or(
    olderTimestamp,
    sameTimeSmallerId
);
~~~

Then append afterCursor to the mandatory/optional predicates alongside ORDER BY createdAt DESC, ID DESC.

### 23.4. Cursors Must Bind to the Sort and Filter Contract

A cursor generated for sort=NEWEST must not be applied directly to sort=PRICE_ASC. Cursors should encode the corresponding keys (e.g., price+id for PRICE_ASC) and optionally a filter version/hash.

If clients might tamper with cursors, validate/canonicalize or sign the token/HMAC according to your threat model so it cannot bypass tenant/visibility restrictions. Tenant must still come from the trusted context in the query—never trust tenant metadata embedded inside a cursor.

### 23.5. Cursors Do Not Always Provide a Frozen Snapshot

Keyset avoids many OFFSET anomalies without magically "freezing" the dataset. A Product whose price/status/createdAt changes while browsing may still shift position or visibility. If an export requires an exact point-in-time snapshot, use a snapshot ID, staging table, or appropriate query isolation.

### 23.6. Composite Cursors Across Multiple Sort Fields

When sorting PRICE_ASC, ID_ASC, the after-cursor predicate is:

~~~text
price > :cursorPrice
OR
(
  price = :cursorPrice
  AND id > :cursorId
)
~~~

For PRICE_DESC, ID_DESC, flip the comparator operators accordingly. With nullable sort fields, keyset grows more complex because you must define NULLS FIRST/LAST and handle nulls in the cursor predicate.

### 23.7. When Is OFFSET Still Appropriate?

- Admin screens with modest data volume;
- Users need to jump directly to page N;
- Dataset is relatively stable;
- Exact total count is required;
- Cursor complexity outweighs benefits.

Choose based on workload and API contract rather than treating keyset as a universal dogma.

## 24. SQL and Database Indexes for Fast Search

### 24.1. Query Plans Matter More Than "JPQL vs. Criteria"

Both query approaches can produce virtually identical SQL from the JPA provider. When a search query is slow:
- Inspect generated SQL and bound parameter values;
- Inspect the EXPLAIN plan;
- Check index selectivity, row estimates, and join strategies;
- Measure COUNT and ORDER BY costs;
- Measure DB CPU, I/O, wall time, and lock waits;
- Separate DB query cost from JSON serialization and network time.

Never assume Criteria is faster than JPQL simply because it uses Java objects.

### 24.2. Indexing by Tenant and Visibility

For the common query pattern:

~~~sql
WHERE tenant_id = ?
  AND deleted = false
  AND status = ?
ORDER BY created_at DESC, id DESC
LIMIT 20
~~~

a candidate composite index on PostgreSQL is:

~~~sql
CREATE INDEX idx_products_visible_status_recent
ON products(
    tenant_id,
    deleted,
    status,
    created_at DESC,
    id DESC
);
~~~

This is only a **candidate**. If filters, status selectivity, deleted ratio, or ORDER BY differ, the optimizer may pick another index. Measure on production-like data and avoid excessive indexes that slow down INSERT/UPDATE operations.

### 24.3. Index for Category

~~~sql
CREATE INDEX idx_products_tenant_category
ON products(tenant_id, category_id);
~~~

This can accelerate tenant + category filters, though effectiveness depends on data distribution and the query planner. Never assume creating an index guarantees every query will use it.

### 24.4. Leading Wildcards with LIKE

~~~sql
WHERE lower(name) LIKE '%keyboard%'
~~~

typically cannot use a standard B-tree index efficiently because of the leading wildcard. On PostgreSQL, consider the **pg_trgm** extension:

~~~sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX idx_products_lower_name_trgm
ON products
USING gin (lower(name) gin_trgm_ops);
~~~

This is **PostgreSQL-specific** and requires appropriate privileges/migrations/policies. You may also index lower(sku) or opt for full-text search. Verify with EXPLAIN on real patterns and data sizes before committing.

### 24.5. Functional Indexes and LOWER

A query using lower(name) may need a matching functional index. If search applies accent-insensitive normalization, the index expression and query expression must match; do not apply one normalization rule in Java while the DB index uses another.

### 24.6. Controlled EXPLAIN

On PostgreSQL staging/test:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, name, price
FROM products
WHERE tenant_id = 'tenant-a'
  AND deleted = false
  AND status = 'ACTIVE'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

EXPLAIN ANALYZE **executes the query** to gather timing; never run side-effecting statements or unbounded heavy queries carelessly on production. For sensitive data, mask parameter values in shared logs/plan reports as needed.

### 24.7. N+1 Queries and DTO Projections

Loading 100 Product entities and calling product.getCategory().getName() inside a mapper can trigger up to 100 extra SELECTs. Constructor projection with LEFT JOIN Category fetches categoryName in the main query, eliminating N+1 for that attribute.

DTO projections do not magically fix all N+1 issues if code subsequently accesses other lazy relations. Select only the data the UI actually requires.

### 24.8. Never Fetch Everything and Filter in Java

Wrong:

~~~java
List<Product> all = repository.findAll();

return all.stream()
    .filter(p -> p.getPrice().compareTo(min) >= 0)
    .toList();
~~~

This can load millions of rows, breaks pagination and counts, and brings cross-tenant data into memory before filtering. Let the database execute filters, ORDER BY, and pagination before transferring rows to the application.

### 24.9. Limiting Filter Complexity

A search API can be abused through:
- Very long keywords;
- Thousands of category IDs;
- Huge page numbers or page sizes;
- Unbounded nested OR groups;
- Expensive regex or full-text queries;
- Sorting by unindexed expressions;
- Counting across wide join graphs.

Apply validation, size caps, rate limits, query timeouts, circuit breakers/backpressure, and observability per your threat model; never mistake "bound parameters" for DoS protection.

## 25. Caching and Query Correctness

### 25.1. Cache Keys Must Include Security Scope

If a cache key contains only:

~~~text
search:keyword=keyboard&page=0
~~~

then tenant-b can receive tenant-a's cached results in a shared cache. The key must include at least:
- Trusted tenant/resource visibility scope;
- Normalized filters;
- Sort;
- Page/cursor;
- Audience/permission scope if responses vary by role;
- API version when response shapes change.

### 25.2. Search Results Reflect Mutable Data

When a Product changes price/status/deleted or a Category is renamed, cached search results become stale. Define a TTL/invalidation strategy and confirm whether eventual consistency is acceptable.

### 25.3. Never Cache Managed JPA Entities for HTTP Responses

A cached Product entity/proxy can become detached, retain uninitialized lazy state, or leak fields if serialization evolves. Cache DTOs/projections or search IDs with explicit contracts, and never reuse cached data across unauthorized tenants/roles.

### 25.4. Query Caching Does Not Replace Authorization

Enabling Hibernate's query cache or second-level cache neither enforces permissions nor automatically speeds up all dynamic searches. Cache hit rates can be low when filter combinations are diverse. Measure in practice and ensure visibility policies are always enforced in queries and keys.

## 26. Designing an HTTP API Accepting Filters

### 26.1. Mapping HTTP Params into a Typed Filter

A Spring Web controller skeleton:

~~~java
@RestController
@RequestMapping("/products")
public class ProductSearchController {

    private final ProductSearchService service;

    public ProductSearchController(
            ProductSearchService service) {
        this.service = service;
    }

    @GetMapping
    public SearchPage<ProductListItem> search(
            @RequestParam(required = false)
            String keyword,

            @RequestParam(required = false)
            Long categoryId,

            @RequestParam(required = false)
            BigDecimal minPrice,

            @RequestParam(required = false)
            BigDecimal maxPrice,

            @RequestParam(required = false)
            ProductStatus status,

            @RequestParam(required = false)
            @DateTimeFormat(
                iso = DateTimeFormat.ISO.DATE_TIME
            )
            Instant createdFrom,

            @RequestParam(required = false)
            @DateTimeFormat(
                iso = DateTimeFormat.ISO.DATE_TIME
            )
            Instant createdTo,

            @RequestParam(defaultValue = "NEWEST")
            ProductSort sort,

            @RequestParam(defaultValue = "0")
            int page,

            @RequestParam(defaultValue = "20")
            int size) {

        ProductSearchFilter filter =
            new ProductSearchFilter(
                keyword, categoryId,
                minPrice, maxPrice,
                status, createdFrom, createdTo,
                sort, page, size
            );

        return service.search(filter);
    }
}
~~~

Add imports for Spring Web, formatting, BigDecimal, Instant, and application types per your package structure. Notice this intentionally does not accept a raw tenantId parameter from HTTP; ProductSearchService obtains the trusted tenant from TenantAccess.

### 26.2. Input Validation and Error Mapping

If the client sends:
- page=-3;
- size=100000;
- minPrice>maxPrice;
- sort=someUntrustedExpression;
- status not in enum;
- createdFrom after createdTo;

binding/validation must return a controlled API error without leaking stack traces, SQL, or provider internals. Use @ControllerAdvice and stable error codes such as INVALID_SEARCH_FILTER.

### 26.3. Do Not Skip Validation Because Defaults Exist

Default values like size=20 and sort=NEWEST do not replace upper-bound checks and enum validation. For optional filters, distinguish between absent parameters, blank strings, and invalid values.

### 26.4. Controllers Should Not Assemble JPQL

Controllers only convert HTTP params into DTOs and call services. Authorization belongs in the application layer; query logic belongs in repository adapters. This allows you to:
- Test HTTP binding independently;
- Test repository JPQL/Criteria against real data;
- Swap query engines without altering the API contract;
- Reduce the risk of controllers omitting the tenant predicate.

### 26.5. Define an Explicit Contract for Keyword Input

If keywords are literal strings, % and _ carry no wildcard intent from users. If business requires an advanced wildcard search mode, design a separate mode with its own parser, allowlisted grammar, and length/cost caps—never expose raw JPQL.

## 27. Setting Up PostgreSQL Integration Tests

Tests mocking EntityManager do not prove that JPQL parses under the provider, Criteria joins correctly, counts match, or LEFT JOIN preserves uncategorized items. For dynamic search, integration tests should run against a production-like database seeded across multiple tenants and statuses.

### 27.1. Dependency Groups

For Spring Boot 3/Jakarta and Java 17:
- spring-boot-starter-data-jpa;
- postgresql JDBC driver;
- spring-boot-starter-test;
- org.testcontainers:postgresql;
- org.testcontainers:junit-jupiter;
- spring-boot-starter-web if testing the HTTP layer.

Use BOM/versions aligned with your Spring Boot version. Testcontainers requires a working container runtime (Docker or equivalent). Never mix legacy javax.persistence with Boot 3's jakarta.persistence.

### 27.2. Testcontainers Fixture

~~~java
@SpringBootTest
@Testcontainers
class ProductSearchIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgres(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            POSTGRES::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            POSTGRES::getUsername
        );
        registry.add(
            "spring.datasource.password",
            POSTGRES::getPassword
        );
        registry.add(
            "spring.jpa.hibernate.ddl-auto",
            () -> "create-drop"
        );
    }

    @Autowired
    @Qualifier("productJpqlSearchRepository")
    ProductSearchRepository jpqlRepository;

    @Autowired
    @Qualifier("productCriteriaSearchRepository")
    ProductSearchRepository criteriaRepository;

    @Autowired
    PlatformTransactionManager txManager;

    @PersistenceContext
    EntityManager em;

    private TransactionTemplate tx;
    private String tenantId;
    private Long categoryId;

    @BeforeEach
    void seedData() {
        tx = new TransactionTemplate(txManager);
        tenantId = "test-" + UUID.randomUUID();

        tx.executeWithoutResult(status -> {
            Category category =
                new Category(tenantId, "Keyboards");

            em.persist(category);
            em.flush();
            categoryId = category.getId();

            Instant base =
                Instant.parse("2026-01-01T00:00:00Z");

            em.persist(new Product(
                tenantId,
                "Mechanical Keyboard",
                "MK-" + UUID.randomUUID(),
                new BigDecimal("1500000"),
                ProductStatus.ACTIVE,
                base,
                category
            ));

            em.persist(new Product(
                tenantId,
                "Office Keyboard",
                "OK-" + UUID.randomUUID(),
                new BigDecimal("400000"),
                ProductStatus.ACTIVE,
                base.plusSeconds(60),
                category
            ));

            em.persist(new Product(
                tenantId,
                "Gaming Keyboard",
                "GK-" + UUID.randomUUID(),
                new BigDecimal("2500000"),
                ProductStatus.DRAFT,
                base.plusSeconds(120),
                category
            ));

            em.persist(new Product(
                tenantId,
                "Wireless Mouse",
                "WM-" + UUID.randomUUID(),
                new BigDecimal("700000"),
                ProductStatus.ACTIVE,
                base.plusSeconds(180),
                null
            ));

            em.persist(new Product(
                "another-" + tenantId,
                "Mechanical Keyboard Pro",
                "OTHER-" + UUID.randomUUID(),
                new BigDecimal("1100000"),
                ProductStatus.ACTIVE,
                base.plusSeconds(240),
                category
            ));
        });
    }
}
~~~

**This is a test skeleton:** add imports for Jakarta Persistence, Spring Test, Testcontainers, JUnit Jupiter, TransactionTemplate, UUID, BigDecimal, Instant, and your entities/DTOs/repositories. Place the test methods below inside this class.

### 27.3. Note on Cross-Tenant Category in Fixture

In strict multi-tenant schemas, a Product in one tenant should not reference a Category from another tenant. The fixture above tests the **Product tenant predicate**, but if your schema/DB enforces composite FKs or RLS, create a separate Category for "another-" + tenantId and link it accordingly.

In production, actively enforce all tenant reference invariants; never mistake a relaxed test fixture for a schema design recommendation.

### 27.4. Why Use a Separate Seed Transaction?

tx.executeWithoutResult commits the seeded transaction before query tests run, ensuring:
- Records are committed;
- Queries in fresh contexts see the data;
- Tests do not rely solely on a rollback-only @Transactional test method;
- DB fixture state is cleanly separated from read query results.

For pure read tests you can use @DataJpaTest rollback, but when verifying commit boundaries, concurrency, or multiple connections, explicit transaction boundaries are clearer.

### 27.5. Fixture Isolation

Each test uses a random tenantId to avoid data collisions across test cases. If a suite accumulates many rows under a class-scoped create-drop schema, add cleanup/retention policies so tests do not grow the DB indefinitely. Never run tests against production databases or shared public tenants.

## 28. Integration Tests: JPQL and Criteria Must Be Equivalent

### 28.1. Filter Helper

~~~java
private ProductSearchFilter filter(
        String keyword,
        Long categoryId,
        BigDecimal minPrice,
        BigDecimal maxPrice,
        ProductStatus status) {

    return new ProductSearchFilter(
        keyword,
        categoryId,
        minPrice,
        maxPrice,
        status,
        null,
        null,
        ProductSort.NEWEST,
        0,
        20
    );
}
~~~

### 28.2. Combined Filter Test: keyword + category + price + status

~~~java
@Test
void bothEnginesFindSameMatchingProduct() {
    ProductSearchFilter f = filter(
        "keyboard",
        categoryId,
        new BigDecimal("500000"),
        new BigDecimal("2000000"),
        ProductStatus.ACTIVE
    );

    SearchPage<ProductListItem> a =
        jpqlRepository.search(tenantId, f);

    SearchPage<ProductListItem> b =
        criteriaRepository.search(tenantId, f);

    assertEquals(1L, a.total());
    assertEquals(1L, b.total());

    assertEquals(
        List.of("Mechanical Keyboard"),
        a.items().stream().map(
            ProductListItem::name
        ).toList()
    );

    assertEquals(
        a.items().stream().map(
            ProductListItem::id
        ).toList(),
        b.items().stream().map(
            ProductListItem::id
        ).toList()
    );
}
~~~

### 28.3. No Category Filter Keeps Uncategorized Products

~~~java
@Test
void noCategoryFilterKeepsUncategorizedProduct() {
    ProductSearchFilter f = filter(
        "mouse",
        null,
        null,
        null,
        ProductStatus.ACTIVE
    );

    SearchPage<ProductListItem> result =
        criteriaRepository.search(tenantId, f);

    assertEquals(1, result.items().size());
    assertEquals(
        "Wireless Mouse",
        result.items().get(0).name()
    );
    assertNull(
        result.items().get(0).categoryName()
    );
}
~~~

If the data query accidentally uses an INNER JOIN on Category, this test will fail.

### 28.4. Other Tenant Never Appears

~~~java
@Test
void otherTenantIsNeverReturned() {
    ProductSearchFilter f =
        filter(null, null, null, null, null);

    SearchPage<ProductListItem> result =
        jpqlRepository.search(tenantId, f);

    assertEquals(4L, result.total());

    assertTrue(
        result.items().stream()
            .noneMatch(p ->
                p.name().equals(
                    "Mechanical Keyboard Pro"
                )
            )
    );
}
~~~

In the current fixture there are four Products for the active tenant and one for the other tenant. In production, pair this with an HTTP authorization test confirming callers cannot spoof raw tenantId.

### 28.5. Price Boundary Test

~~~java
@Test
void inclusivePriceBounds() {
    ProductSearchFilter f = filter(
        null,
        null,
        new BigDecimal("700000"),
        new BigDecimal("1500000"),
        ProductStatus.ACTIVE
    );

    SearchPage<ProductListItem> result =
        jpqlRepository.search(tenantId, f);

    assertEquals(
        Set.of(
            "Mechanical Keyboard",
            "Wireless Mouse"
        ),
        result.items().stream()
            .map(ProductListItem::name)
            .collect(Collectors.toSet())
    );
}
~~~

Min and max are both included when prices match the boundary exactly. Monetary use cases should maintain consistent BigDecimal scale policies.

### 28.6. Count and Data Use the Same Filters

~~~java
@Test
void countMatchesFilteredItemsWhenPageLargeEnough() {
    ProductSearchFilter f = filter(
        "keyboard",
        null,
        null,
        null,
        ProductStatus.ACTIVE
    );

    SearchPage<ProductListItem> result =
        criteriaRepository.search(tenantId, f);

    assertEquals(2L, result.total());
    assertEquals(2, result.items().size());
}
~~~

With size=20 exceeding the match count, total must equal items.size() absent concurrent writes. If the status filter were omitted from the count query, this test would catch it.

### 28.7. Pagination Does Not Repeat IDs

~~~java
@Test
void twoPagesDoNotRepeatIdsOnStaticData() {
    ProductSearchFilter first =
        new ProductSearchFilter(
            null, null, null, null, null,
            null, null, ProductSort.NEWEST, 0, 2
        );

    ProductSearchFilter second =
        new ProductSearchFilter(
            null, null, null, null, null,
            null, null, ProductSort.NEWEST, 1, 2
        );

    List<Long> a = jpqlRepository.search(
        tenantId, first
    ).items().stream().map(
        ProductListItem::id
    ).toList();

    List<Long> b = jpqlRepository.search(
        tenantId, second
    ).items().stream().map(
        ProductListItem::id
    ).toList();

    assertEquals(2, a.size());
    assertEquals(2, b.size());
    assertTrue(
        Collections.disjoint(a, b)
    );
}
~~~

This tests a static dataset; it does not prove OFFSET avoids duplicates when rows change between page requests. Add dedicated keyset pagination tests with concurrent inserts/deletes if the API adopts keysets.

### 28.8. Literal Percent Sign Search Test

~~~java
@Test
void percentSignInKeywordIsNotAnUnrestrictedWildcard() {
    tx.executeWithoutResult(status -> {
        em.persist(new Product(
            tenantId,
            "100% Compatible Keyboard",
            "PCT-" + UUID.randomUUID(),
            new BigDecimal("100000"),
            ProductStatus.ACTIVE,
            Instant.parse("2026-01-02T00:00:00Z"),
            null
        ));

        em.persist(new Product(
            tenantId,
            "1000 Compatible Keyboard",
            "NUMBER-" + UUID.randomUUID(),
            new BigDecimal("100000"),
            ProductStatus.ACTIVE,
            Instant.parse("2026-01-03T00:00:00Z"),
            null
        ));
    });

    ProductSearchFilter f =
        filter("100%", null, null, null, null);

    SearchPage<ProductListItem> result =
        jpqlRepository.search(tenantId, f);

    assertEquals(1L, result.total());
    assertEquals(
        "100% Compatible Keyboard",
        result.items().get(0).name()
    );
}
~~~

If LikePatterns did not escape %, keyword "100%" would match "1000" and return semantically wrong results. Run this test against both JPQL and Criteria implementations.

### 28.9. Soft-Deleted Products Are Always Excluded

~~~java
@Test
void deletedProductsAreNeverReturned() {
    tx.executeWithoutResult(status ->
        em.createQuery(
            """
            update Product p
            set p.deleted = true
            where p.tenantId = :tenant
              and p.name = :name
            """
        )
        .setParameter("tenant", tenantId)
        .setParameter("name", "Office Keyboard")
        .executeUpdate()
    );

    ProductSearchFilter f =
        filter(null, null, null, null, null);

    SearchPage<ProductListItem> result =
        criteriaRepository.search(tenantId, f);

    assertEquals(3L, result.total());

    assertTrue(
        result.items().stream()
            .noneMatch(p ->
                p.name().equals("Office Keyboard")
            )
    );
}
~~~

This bulk JPQL statement is only for test fixture setup, not a recommendation to always soft-delete via bulk DML. Bulk DML bypasses per-entity lifecycle/dirty checking of managed entities, so verify inside a **fresh read transaction** after updating the fixture.

### 28.10. Half-Open Date Range Test

~~~java
@Test
void createdToIsExclusive() {
    Instant start =
        Instant.parse("2026-01-01T00:00:00Z");

    Instant end =
        start.plusSeconds(60);

    ProductSearchFilter f =
        new ProductSearchFilter(
            null, null, null, null, null,
            start, end,
            ProductSort.OLDEST, 0, 20
        );

    SearchPage<ProductListItem> result =
        jpqlRepository.search(tenantId, f);

    assertEquals(1L, result.total());

    assertEquals(
        "Mechanical Keyboard",
        result.items().get(0).name()
    );
}
~~~

Office Keyboard created exactly at end is excluded. The lesson of [start,end) intervals is never having to invent synthetic timestamps like 23:59:59.999.

### 28.11. Invalid Input Test

~~~java
@Test
void invalidPriceRangeIsRejected() {
    assertThrows(
        IllegalArgumentException.class,
        () -> new ProductSearchFilter(
            null, null,
            new BigDecimal("200"),
            new BigDecimal("100"),
            null, null, null,
            ProductSort.NEWEST, 0, 20
        )
    );
}
~~~

Similar cases to cover:
- negative page;
- size=0;
- size above limit;
- negative categoryId;
- from >= to;
- keyword exceeding max length;
- unknown sort when parsed from HTTP.

### 28.12. Testing JPQL-Injection Strings as Ordinary Data

~~~java
@Test
void keywordTextDoesNotChangeJpqlStructure() {
    ProductSearchFilter f = filter(
        "' or 1=1 --",
        null, null, null, null
    );

    SearchPage<ProductListItem> result =
        jpqlRepository.search(tenantId, f);

    assertEquals(0, result.total());
}
~~~

This test checks that the given string is bound as a literal pattern rather than altering the query's OR structure. No single test proves immunity to all injections; the **design of assembling only fixed fragments + parameter binding + sort allowlist** is the root control.

### 28.13. Testing Criteria and JPQL Parity Across Filter Combinations

Build table-driven tests:

| Keyword | Category | Min | Max | Status | Expected |
|---|---|---:|---:|---|---|
| null | null | null | null | null | 4 |
| keyboard | null | null | null | null | 3 |
| keyboard | category | 500000 | 2000000 | ACTIVE | 1 |
| mouse | null | null | null | ACTIVE | 1 |
| null | category | null | null | DRAFT | 1 |
| never-match | null | null | null | null | 0 |

For each row:
1. Build ProductSearchFilter;
2. Run both the JPQL repository and Criteria repository against the same committed fixture;
3. Assert equal totals;
4. Assert identical ordered Product IDs;
5. Assert equivalent output fields;
6. Inspect SQL counts and data filters if instrumentation allows.

Never assert only counts; two queries can both return count=2 while returning **two different Products**.

### 28.14. COUNT DISTINCT Test with Tags

If extending Product with tags, create a Product with 3 tags matching the same filter. A JOIN query may yield 3 rows, yet the API must treat it as **one Product**. Verify:
- Count=1, not 3;
- The page has no duplicate items;
- No other Products are pushed off the page because limit was applied to joined rows;
- Compare EXISTS vs. COUNT DISTINCT;
- Enforce tenant/visibility filters in both queries.

### 28.15. HTTP Layer Tests

Using MockMvc or WebTestClient per your stack:
- GET /products?size=100000 → 4xx;
- GET /products?sort=rawSqlExpression → 4xx;
- GET /products?minPrice=200&maxPrice=100 → 4xx;
- Authenticated tenant-a cannot see tenant-b;
- Response omits deleted/tenant/internal fields;
- Pagination metadata adheres to the contract;
- Unknown status or invalid date format maps to a safe ApiError.

These are HTTP binding/authorization tests and do not replace repository integration tests.

## 29. Diagnosing and Fixing Query Bugs by Symptom

| Symptom | Common Root Cause | Resolution |
|---|---|---|
| Keyword matches rows from another tenant | Unparenthesized OR or missing tenant filter | Group OR predicates, enforce mandatory predicates |
| Uncategorized Products missing | INNER JOIN instead of LEFT JOIN | Use LEFT JOIN for optional associations |
| Count exceeds actual Product count | To-many join multiplies rows | Use EXISTS or COUNT DISTINCT |
| Pagination repeats IDs | Missing ID tie-breaker or mutating dataset | Stable ordering, consider keyset |
| Total disagrees with returned data | Data/count use different WHERE clauses | Share one predicate builder |
| Criteria throws invalid path | Wrong Java persistent property name | Use correct property / static metamodel |
| JPQL constructor projection fails | Mismatched class/package/order/types | Verify DTO constructor signature |
| Searching "%" returns too many rows | Unescaped wildcards | Escape wildcards + bind parameters |
| Query skips indexes | LOWER/leading wildcard, unsuitable index | Check EXPLAIN, functional/trigram index |
| Very slow on deep pages | Large OFFSET | Cursor/keyset or cap max page |
| Soft-deleted rows returned | Forgot mandatory deleted=false | Shared mandatory predicate |
| User changes tenant query param | Tenant read from request input | Use trusted security context |
| Native query vulnerable to injection | Concatenating raw values/order | Bind parameters, allowlist identifiers |
| Sorting by disallowed property | Unvalidated sort parameter | Enum allowlist |
| Nondeterministic sort order | Ordering only by price/name | Append ID tie-breaker |
| ClassCastException on projection | Query/constructor type mismatch | Typed query/projection |
| Slow or N+1 COUNT query | Unnecessary joins/subqueries | Dedicated lean count query |
| @EntityGraph does not cut queries | Fetch plan mismatched with result shape | Measure SQL, consider projection |
| @Transactional readOnly sees skewed total | Different statement snapshots | Choose isolation/snapshot policy |
| Dynamic query returns empty unexpectedly | Min>max or contradictory filters | Validate filters prior to querying |
| Unbounded search overloads DB | Uncapped size/filter complexity | Quotas, caps, timeouts |
| Reusing Criteria Predicate fails | Root belongs to another CriteriaQuery | Rebuild predicates per Root |
| Tenant-a cache served to tenant-b | Cache key missing scope | Tenant/permission-aware cache keys |
| Collection join + pagination warning | Fetch join to-many with offset | Two-stage IDs/fetch |
| Product's Category has wrong tenant | Unscoped FK/reference | Validate association + DB constraints |

## 30. Differences Between Search and Business Updates

### 30.1. Search Projections Are Read Models

ProductListItem is purely **read output data**. It is not a managed JPA entity. Never pass it to em.merge(dto) or try to use a projection DTO carrying an ID to update a Product directly.

### 30.2. Updates Require Managed Entities and Business Methods

When a user finds a Product in search results and wants to change its price:
1. Receive UpdateProductPriceRequest;
2. Load Product by ID + tenant scope;
3. Verify update permissions and version;
4. Invoke domain methods on the managed entity;
5. Commit the transaction.

Never assume that because a Product appeared in search results, the user is authorized to modify it.

### 30.3. Search Results Are Not Permanent Authorization Proof

A user may see an ACTIVE Product today, yet by tomorrow when clicking Activate/Delete, its state or permissions may have changed. Each write use case must revalidate authorization and state inside its own transaction.

### 30.4. Exports/Reports May Require Dedicated Mechanisms

Exporting 500,000 Products should use streaming/chunked reads, keyset paging, and asynchronous jobs with resource limits rather than GET list with size=500000. Transaction snapshots, tenant scope, and sensitive fields require dedicated design.

## 31. Practice Exercises

Every exercise should include a **query contract**, **code or pseudocode**, **expected input/output**, and **how to test**. Whenever tenant is involved, take the authorized tenant from the server—never trust raw HTTP tenantId. Never write only a WHERE clause while ignoring count, sort, and pagination.

### Exercise 1. Minimal Filter

Design ProductSearchFilter with only keyword, page, and size. When keyword is blank, the query must return all allowed Products for a tenant with deleted=false, without adding a pointless LIKE.

### Exercise 2. Price Range

Add minPrice/maxPrice using BigDecimal. Specify endpoint inclusivity and write min <= max validation. For a Product priced at exactly 500000, should minPrice=500000 return it?

### Exercise 3. Creation Date by Local Calendar Date

The UI picks 2026-11-15 in Asia/Ho_Chi_Minh. Convert to an Instant interval [start,end) and build >=start and <end predicates. Why avoid 23:59:59.999?

### Exercise 4. Product Status

Add status as a ProductStatus enum. Why must raw status strings never be concatenated into JPQL? If a user is not permitted to view DRAFT, how should a DRAFT filter be handled?

### Exercise 5. Category Filter

If categoryId null means "no filter", verify Products with category=null are still returned. If "uncategorized only" is needed, design a separate CategoryMode enum.

### Exercise 6. Keyword Trimming

What filter value should keyword="   " produce? Should LIKE '%%' be added? Describe the impact on query plan and results.

### Exercise 7. Wildcard Escaping

For keyword "100%", build a LIKE pattern matching literal %. Write a unit test proving it does not match "1000" when no percent sign is present.

### Exercise 8. Escape Character

With escape='!', what LIKE pattern does input "Hi!_%" become? Explain why ! must be escaped before % and _.

### Exercise 9. Case-Insensitive Search

Write lower(p.name) LIKE :keyword and cb.lower(root.get("name")). List differences that can occur with accented Vietnamese words, Unicode case folding, and DB collations.

### Exercise 10. Request Limits

Propose caps such as keyword <=100, size <=100, and category IDs <=50. What happens if an endpoint permits size=1,000,000?

### Exercise 11. Mandatory Tenant Predicate

Write a JPQL query that always applies p.tenantId=:tenantId and p.deleted=false. If all client search criteria are empty, do these two predicates still remain?

### Exercise 12. Unparenthesized OR Bug

Compare:

~~~text
tenant=:tenant AND name LIKE :q OR sku LIKE :q
~~~

against:

~~~text
tenant=:tenant AND (name LIKE :q OR sku LIKE :q)
~~~

Give an example of a Product from another tenant matching only SKU, and write a regression test.

### Exercise 13. JPQL String Injection

A client sends keyword="' OR 1=1 --". Show proper parameter binding and explain why the SQL/JPQL structure remains unaltered. Never treat manual string escaping as a replacement for parameter binding.

### Exercise 14. Sort Injection

A client sends sort="price desc; delete ...". Create a ProductSort enum and switch returning fixed ORDER BY fragments. Can named parameters bind SQL column names?

### Exercise 15. Deterministic Ordering

Two Products share the exact same price. If PRICE_ASC sorts only by price, what pagination bug can happen? Add id ASC as a tie-breaker and test across two pages.

### Exercise 16. JPQL WHERE Builder

Write a builder producing List<String> predicates and Map<String,Object> params. Every optional filter adds a condition only when its field is present.

### Exercise 17. Count Query Sharing Filters

The data query filters by categoryId and status, while the count query omits status. What symptom does the UI show? Reuse a single JpqlSearchParts across data and count.

### Exercise 18. JPQL DTO Projection

Write select new ProductListItem(p.id,p.name,p.sku,p.price,c.name) with LEFT JOIN Category. Why is ProductListItem not a managed entity?

### Exercise 19. Missing Category in Query

A Product has no Category assigned. If LEFT JOIN is replaced with INNER JOIN in the data projection, how do results change? Write a test asserting categoryName=null.

### Exercise 20. Count and LEFT JOIN

With many-to-one Category, does counting over the Product root duplicate rows? How does cardinality change if switching to a tags collection?

### Exercise 21. Criteria WHERE

Write CriteriaBuilder.and combining tenant, deleted, status, and price >= min. Why must mandatory predicates stay intact even when all optional filters are empty?

### Exercise 22. Criteria OR Keyword

Use cb.or(nameMatches, skuMatches) and place that group inside cb.and alongside tenant/deleted. Contrast with the OR precedence bug in JPQL strings.

### Exercise 23. Typed Path for BigDecimal

Write root.<BigDecimal>get("price") and cb.lessThanOrEqualTo. Why does root.get("price") use the Java property name rather than SQL column price_amount?

### Exercise 24. Separate Count Root

Create CriteriaQuery<ProductListItem> and CriteriaQuery<Long>. Can a Predicate built with the data query's Root be reused in the count query? Explain why predicates must be rebuilt from shared rules.

### Exercise 25. Criteria DTO Constructor

Use cb.construct(ProductListItem.class, ...) with Category LEFT JOIN. What errors occur when constructor parameter types or order mismatch?

### Exercise 26. Static Metamodel

Explore generating the JPA static metamodel Product_.price, Product_.createdAt. Compare refactoring safety against string property paths. Describe the annotation processor setup without rewriting the whole project.

### Exercise 27. NULL Semantics

A filter categoryId=null means no filter. Write a separate filter finding category IS NULL. Why must you avoid writing category = null?

### Exercise 28. Multi-Select Statuses

The user picks ACTIVE and DRAFT. Use an IN/list Predicate rather than status=ACTIVE AND status=DRAFT. Define whether an empty list means no filter or match none.

### Exercise 29. Nested AND/OR

Design the query:

~~~text
tenant AND deleted=false AND
(
    (ACTIVE AND price<=1000000)
    OR
    (DRAFT AND name LIKE '%preview%')
)
~~~

Build it with CriteriaBuilder.and/or and verify tenant sits outside the OR group.

### Exercise 30. Tag Filter and EXISTS

A Product has many tags. Write an EXISTS correlated subquery finding Products with at least one Tag ID in the list. Why does EXISTS avoid duplicate Product rows better than a top-level JOIN in many scenarios?

### Exercise 31. CountDistinct

One Product has 3 matching tags. Counting count(p) over the join yields 3; what should count(distinct p.id) return? Create a test fixture with two Products having different numbers of tags.

### Exercise 32. Collection Fetch Join and Pagination

A repository runs JOIN FETCH p.tags with setFirstResult/setMaxResults. Why can this trigger in-memory pagination or duplicates? Design a two-stage strategy paging IDs first, then fetching associations.

### Exercise 33. Spring Data Specification

Create visibleTo(tenantId), hasStatus(status), and minPrice(price) Specifications and combine them with and. Why should you avoid adding a public collection fetch join inside a specification reused for count?

### Exercise 34. Specification and N+1

Page<Product> is mapped to a DTO via product.getCategory().getName(). If Category is lazy, how many SELECT statements might run? Choose measurement methods and fixes.

### Exercise 35. Deep Offset Pages

Page=50000, size=20. Compute the offset and explain database cost. When is keyset pagination a better fit?

### Exercise 36. Keyset NEWEST

Given sort createdAt DESC, id DESC and cursor (T,100), write the predicate:

~~~text
createdAt < T
OR
(createdAt = T AND id < 100)
~~~

Explain why both createdAt and ID are required.

### Exercise 37. Keyset PRICE_ASC

Given sort price ASC, id ASC and cursor (500000,101), write the predicate for the next page. If a row has price=500000 and id=102, will it be returned?

### Exercise 38. Cursor Filter Mismatch

A client obtains a cursor under status=ACTIVE, then passes that cursor with status=DRAFT. Should the API permit this? Design cursor metadata/filter hashing and validation.

### Exercise 39. Count vs. Slice

An infinite scroll UI only needs hasNext, not total. Fetch size+1 rows and return hasNext with items trimmed to size. Explain the trade-off against exact total.

### Exercise 40. Index for Tenant/Status/Date

Propose a candidate index for WHERE tenant,deleted,status and ORDER BY createdAt DESC,id DESC. Use EXPLAIN to verify effectiveness rather than assuming the index is always chosen.

### Exercise 41. Leading-Wildcard LIKE

Search keyword with pattern '%keyboard%'. Why does a standard B-tree index help little here? Discuss PostgreSQL pg_trgm/full-text and dialect trade-offs.

### Exercise 42. Slow Query Investigation

A search API returns 20 rows yet takes 5 seconds. Design a measurement plan: SQL logs, EXPLAIN, query count, count query, joins, indexes, pool wait, serialization, cache hit rate.

### Exercise 43. Cross-Tenant Cache

A cache key contains only keyword/page. Can user B see user A's results? Design a key covering tenant + normalized filters + sort + page + permissions.

### Exercise 44. Testcontainers Integration Test

Design a PostgreSQL fixture containing Products from tenant-a, tenant-b, deleted=true, category=null, boundary prices, and varied statuses. Run both repository implementations and compare Product IDs + totals.

### Exercise 45. Comprehensive Test Matrix

Write a test matrix covering:
- Blank keyword and literal "%";
- Min/max inclusive bounds;
- Exclusive created-to timestamp;
- Missing/null Category;
- ACTIVE/DRAFT statuses;
- To-many JOIN count distinct;
- Sort tie-breakers;
- Page sizes;
- Cross-tenant and soft-deleted isolation;
- Invalid parameters;
- Injection-like strings;
- Keyset cursors;
- DTO field exposure.

### Exercise 46. Status-Based Visibility Control

Public users may view only ACTIVE items, while admins can also view DRAFT. If the status filter is null, should both audiences receive the same row count? Where should the visibility predicate live?

### Exercise 47. Soft Delete and Count

A Product is marked deleted=true. The data query excludes it, yet count still counts it. Where is the bug? Write a regression test covering soft deletion.

### Exercise 48. Search vs. Business Updates

A user sees a Product in search results and wants to edit its price. Can you pass the ProductListItem DTO to EntityManager.merge to update it? Design the proper update use case.

### Exercise 49. Refactoring from JPQL to Criteria

Migrate a ProductJpqlSearchRepository to Criteria API without altering the HTTP API. Which integration tests prove equivalence? What SQL differences should you inspect?

### Exercise 50. Capstone Mini-Project

Build a complete Product search endpoint:

1. Product/Category JPA entities with tenantId and soft delete.
2. Typed SearchFilter, price/date validation, sort enum.
3. Keyword matching name OR SKU, lowercase and LIKE-escaped.
4. Dynamic JPQL repository with bound parameters.
5. Equivalent Criteria repository using a Predicate builder.
6. Data DTO projection + count query.
7. Category LEFT JOIN and optional category filter.
8. Page/size upper bounds and ID tie-breaker.
9. Mandatory tenant/visibility predicates.
10. Spring service reading tenant from authenticated context.
11. Safe error responses on invalid input.
12. PostgreSQL Testcontainers fixtures and parity tests.
13. Workload-driven EXPLAIN/index proposals.
14. Criteria for deciding when to switch to keyset pagination.
15. Trade-off report comparing JPQL, Criteria, Specification, and native search.

**Success criteria:** JPQL and Criteria must return **identical Product IDs, identical total, and identical ordering for the same filter/sort/page on a static dataset**, never leak cross-tenant data, resist keyword/sort injection, and handle NULLs, wildcards, ranges, and soft deletions accurately.

## 32. Dynamic Search Implementation Checklist

### 32.1. Business Requirements and Input Contract

1. **Have mandatory and optional search conditions been listed?**
2. **Are tenant/permissions retrieved from a trusted server context?**
3. **Has it been defined which properties keyword searches?**
4. **Is blank keyword defined to mean no filter?**
5. **Are casing, Unicode, and Vietnamese diacritics handling specified?**
6. **Are %, _, and the escape character handled in LIKE?**
7. **Is keyword length capped?**
8. **Is categoryId=null clearly distinguished as no filter vs. uncategorized?**
9. **Are negative/invalid category IDs rejected?**
10. **Is BigDecimal used with explicit min/max inclusivity rules?**
11. **Is minPrice > maxPrice rejected?**
12. **Is the timezone for date filters defined?**
13. **Are date filters converted into Instant in the proper timezone?**
14. **Are half-open [start,end) date intervals used where appropriate?**
15. **Is start >= end rejected?**
16. **Are status/category/tag list sizes capped?**
17. **Is empty IN list behavior explicitly defined?**
18. **Are page/size bounded?**
19. **Is integer overflow prevented when calculating offset?**
20. **Is a sort enum/key allowlist enforced?**

### 32.2. Security and Query Correctness

21. **Does every query include the mandatory tenant predicate?**
22. **Is deleted=false or policy-based visibility enforced?**
23. **Do data and count queries share the same security scope?**
24. **Are keyword OR conditions parenthesized inside mandatory ANDs?**
25. **Is all user input bound via parameters/typed expressions?**
26. **Is raw input concatenation into JPQL/SQL avoided?**
27. **Is ORDER BY never taken directly from raw user strings?**
28. **Is post-pagination filtering of unauthorized rows avoided?**
29. **Are permissions checked when public vs. admin users see different statuses?**
30. **Is cross-tenant existence leakage via total/count prevented?**
31. **Are nested relation IDs validated against tenant when used as filters?**
32. **Are appropriate rate limits and query complexity caps in place?**
33. **Are safe error responses returned instead of raw JPA/SQL exceptions?**
34. **Are raw credentials, PII, and sensitive search terms kept out of logs?**
35. **Do cache keys segregate by tenant/role/filter/sort/page?**

### 32.3. Dynamic JPQL

36. **Are JPQL fragments fixed, code-controlled literals?**
37. **Do named parameters match identically between WHERE and the params map?**
38. **Are parameters bound only for active predicates?**
39. **Are enum, BigDecimal, and Instant bound using their exact Java types?**
40. **Do data and count share a single predicate builder?**
41. **Is LEFT JOIN used when an association may be NULL?**
42. **Do JPQL queries use exact JPA entity and Java property names?**
43. **Do constructor projection packages, types, and parameter order match?**
44. **Does the separate count query omit ORDER BY and OFFSET?**
45. **Do AND/OR groups preserve proper operator precedence?**
46. **Is filter copy-pasting avoided so count never misses a branch?**

### 32.4. Criteria API and Specification

47. **Do data and count CriteriaQueries create separate Roots?**
48. **Are predicates built anew for countRoot?**
49. **Are cb.and/cb.or used with proper logical grouping?**
50. **Are cb.isNull/isNotNull used instead of equality checks against NULL?**
51. **Are typed Paths used for Comparable comparisons?**
52. **Are JOIN direction and JoinType specified properly?**
53. **Is cb.construct used for DTO projections where appropriate?**
54. **Are Criteria Orders built from the sort allowlist?**
55. **Is static metamodel considered when entity properties change frequently?**
56. **Are to-many fetch joins kept out of count and paginated queries?**
57. **Are reusable Specifications guaranteed not to alter query shape unexpectedly?**
58. **Are predicate rules decoupled from output/fetch plans where suitable?**
59. **Is it understood that Criteria neither authorizes nor automatically optimizes SQL?**

### 32.5. JOIN, Count, and Pagination

60. **Is awareness maintained that to-many joins can multiply Product rows?**
61. **Are DISTINCT/COUNT DISTINCT/EXISTS applied properly when needed?**
62. **Do data and count apply identical semantic filters?**
63. **Is count=1 tested when a Product has multiple matching tags?**
64. **Is an ID tie-breaker included when sorting on non-unique fields?**
65. **Is NULLS FIRST/LAST defined if sort fields are nullable?**
66. **Are very deep OFFSETs capped or replaced by keyset where appropriate?**
67. **Does the keyset cursor align with sort fields and comparators?**
68. **Is the cursor bound to normalized filters and security scope?**
69. **Is page drift under concurrent writes accepted or explicitly addressed?**
70. **If consistent snapshots are required, is a transaction/isolation policy defined?**
71. **If the UI omits total, is Slice/size+1 considered?**
72. **Is direct paging over a to-many JOIN FETCH avoided?**

### 32.6. Performance and Operability

73. **Has generated SQL been inspected for both JPQL and Criteria?**
74. **Have N+1 queries been checked when mapping relations?**
75. **Are DTO projections used instead of loading full entity graphs for summary views?**
76. **Are data query and count query timings measured separately?**
77. **Has EXPLAIN been run with representative filters and sorts?**
78. **Do indexes support tenant/visibility/status/date predicates as needed?**
79. **Is it understood that leading-wildcard LIKE and LOWER limit B-tree efficiency?**
80. **Are trigram/full-text solutions evaluated for large search workloads?**
81. **Are request/filter complexity limits enforced to protect DB stability?**
82. **Are query timeouts, observability, and metrics configured?**
83. **Is over-indexing avoided so writes do not degrade needlessly?**
84. **Have tests run with production-like row counts and cardinality?**
85. **Is query latency distinguished from connection pool wait and response serialization?**

### 32.7. Integration Testing and Regression

86. **Do tests run against a production-equivalent database?**
87. **Do fixtures span multiple tenants, statuses, categories, and price ranges?**
88. **Does a Product with category=null exist to test LEFT JOIN?**
89. **Do soft-deleted Products exist to test the mandatory filter?**
90. **Are literal %, _, and ! characters tested in keywords?**
91. **Are invalid page/size/min>max/date ranges tested?**
92. **Are sort injection and keyword injection strings tested as literal input?**
93. **Are ordered IDs compared between JPQL and Criteria?**
94. **Are totals compared between JPQL and Criteria?**
95. **Are price and date inclusivity/exclusivity boundaries tested?**
96. **Is COUNT DISTINCT tested with multi-tag Products?**
97. **Are non-overlapping IDs across two pages verified on static data?**
98. **Are cross-tenant visibility and count leakage tested?**
99. **Are response DTOs checked not to expose internal fields?**
100. **Are regression tests run whenever upgrading JPA provider, DB dialect, or index/query strategies?**

## 33. Decision Flow for Choosing a Search Implementation

~~~text
                 API requires dynamic filtered search
                                   |
                                   v
                         Define the contract
                 keyword, ranges, category, status,
                       tenant, sort, pagination
                                   |
                                   v
                          How many filters?
                        /                  \
                      Few                  Many
                       |                    |
                       v                    v
               Static JPQL or         Need many AND/OR
               simple JPQL            groups, joins, or
               builder?                 subqueries?
                       |                 /         \
                       |               Yes          No
                       |                |            |
                       |                v            v
                       |          Criteria API   JPQL builder
                       |          or Querydsl    / Specification
                       |                |            |
                       +----------------+------------+
                                        |
                                        v
                         Mandatory security predicates
                         tenant + visibility + deleted
                                        |
                                        v
                              Bind input values
                           and allowlist sorting
                                        |
                                        v
                         Data query + DTO projection
                                        |
                                        v
                        Count query or Slice/cursor
                                        |
                                        v
                          Integration test fixtures
                            JPQL/Criteria parity
                                        |
                                        v
                              EXPLAIN, indexes,
                            query count, timeout
                                        |
                                        v
                         Monitoring + regression tests
~~~

### 33.1. If the Project Already Uses Spring Data Specifications

Continue using Specifications for simple Entity-returning filters. When a use case requires specialized projections or separate query shapes, writing a custom Criteria repository is completely reasonable. Do not force one abstraction to own filtering, fetching, pagination, authorization, and output mapping once the architecture grows unwieldy.

### 33.2. When Full-Text or Advanced Fuzzy Search Is Needed

If search requires relevance ranking, Vietnamese stemming, autocomplete, typo tolerance, faceting, or scanning millions of long text documents, JPQL LIKE may be insufficient. Consider PostgreSQL full-text/trigram search or a dedicated search engine while preserving:
- Tenant/permission scope;
- Filter correctness;
- Pagination consistency;
- Index/state synchronization;
- Data minimization;
- Security tests.

Switching search backends never eliminates these core requirements.

## 34. Quick Reference Table

| Requirement | JPQL | Criteria |
|---|---|---|
| Mandatory tenant | p.tenantId = :tenantId | cb.equal(root.get("tenantId"), tenant) |
| Soft-delete | p.deleted = false | cb.isFalse(root.get("deleted")) |
| Literal keyword match | LIKE :q ESCAPE '!' | cb.like(cb.lower(path), pattern, '!') |
| Name OR SKU | (A OR B) | cb.or(A, B) |
| Minimum price | p.price >= :min | cb.greaterThanOrEqualTo(...) |
| Maximum price | p.price <= :max | cb.lessThanOrEqualTo(...) |
| Date from | p.createdAt >= :from | cb.greaterThanOrEqualTo(...) |
| Date to exclusive | p.createdAt < :to | cb.lessThan(...) |
| Unassigned category | p.category is null | cb.isNull(root.get("category")) |
| Multiple statuses | p.status in :statuses | root.get("status").in(statuses) |
| Tag existence | EXISTS (subquery) | cb.exists(subquery) |
| Category LEFT JOIN | left join p.category c | root.join("category", LEFT) |
| DTO projection | select new ...ProductListItem | cb.construct(ProductListItem.class, ...) |
| Count Products | count(p) | cb.count(root) |
| Count after to-many join | count(distinct p.id) | cb.countDistinct(root.get("id")) |
| Sort PRICE_ASC | order by p.price asc, p.id asc | cb.asc(price), cb.asc(id) |
| Offset pagination | setFirstResult/setMaxResults | setFirstResult/setMaxResults |
| Cursor NEWEST | createdAt < T OR (=T AND id<cursorId) | cb.or(...) |
| No filter | Omit optional WHERE clauses | Omit optional Predicates |
| Invalid filter | Reject before query | Reject before query |

## 35. Summary

**Building dynamic search with JPQL and Criteria** combines **business filter semantics, JPA querying, authorization, projection, pagination, and testing**. It takes more than "concatenating WHERE clauses from input"; queries must also be accurate with respect to tenant isolation, NULLs, AND/OR precedence, joins, counts, sorting, and resource caps.

### 35.1. Three Core Principles

**First: client data is always data, never query syntax.**

~~~java
// Good: fixed query fragment + bound parameter.
conditions.add("p.price >= :minPrice");
params.put("minPrice", filter.minPrice());

// Avoid: raw input concatenated into JPQL.
conditions.add(
    "p.price >= " + untrustedInput
);
~~~

For sorting, use only an enum/map allowlist; raw column names cannot be bound via named parameters.

**Second: authorization and visibility belong inside the query.**

~~~text
tenantId = authorizedTenant
AND deleted = false
AND optionalConditions...
~~~

Omitting OR parentheses or dropping the tenant predicate from the count query can leak data even when JPQL/Criteria is syntactically valid.

**Third: data query, count query, and pagination must share a single contract.**

- Query DTO projections selecting exact fields.
- Count calculates accurately over the filtered Product set.
- To-many JOINs handle row multiplication via EXISTS/DISTINCT when needed.
- ORDER BY includes a tie-breaker.
- Pagination enforces size caps; keyset fits better for deep offsets or rapidly changing datasets.
- Test with fixtures covering multiple tenants, deleted rows, null categories, price/date boundaries, and multiple tags.

### 35.2. Dynamic JPQL and Criteria Are Not Mutual Adversaries

~~~text
Dynamic JPQL:
    fixed WHERE fragments
    + named params
    + sort allowlist
    + DTO projection

Criteria:
    Predicate tree
    + typed expressions
    + joins
    + CriteriaQuery DTO/count

Both:
    mandatory security scope
    + domain validation
    + stable pagination
    + SQL plan measurement
    + integration tests
~~~

JPQL is concise and readable for simpler queries. Criteria shines when many conditions compose, joins/subqueries appear conditionally, or expression rules are reused. Spring Data Specification offers a middle ground built on Criteria API that fits many entity-filtering use cases.

### 35.3. Pre-Production Checklist Questions

1. Could a user infer another tenant's data via returned items or count?
2. Can a keyword containing %, _, or JPQL-like syntax alter query structure?
3. When no Category is selected, do uncategorized Products still appear properly?
4. Do joins multiply rows and distort counts or pages?
5. Do price bounds, time intervals, and NULLs match business semantics?
6. When all filters are empty, what protective predicates remain on the query?
7. Is sorting deterministic, allowlisted, and backed by an ID tie-breaker?
8. Do the COUNT query and data query apply identical filters and visibility?
9. Does the query perform efficiently at scale without N+1 selects?
10. Do integration tests prove JPQL and Criteria return identical results on real data?

**Conclusion:** Separate the filter contract from entities, normalize input early, enforce immutable security predicates, apply semantically accurate JPQL parameters or Criteria predicates, select appropriate DTO projections and pagination, and verify everything through integration tests. Done properly, dynamic search can grow to support many criteria while remaining clear, secure, and maintainable.
