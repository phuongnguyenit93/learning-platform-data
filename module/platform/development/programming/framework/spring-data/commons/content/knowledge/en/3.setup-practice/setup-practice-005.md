# Observe Shared Behavior and Store-Generated Queries

## 1. Goal: Go From a Java Call to a Data Store Operation

When calling a Spring Data repository, you typically see only a Java method:

```java
products.findByActiveTrueAndCategoryOrderByPriceAscSkuAsc("PHU_KIEN");
```

This call spans multiple layers of responsibility:

- The repository interface expresses the application's requirement.
- Spring Data Commons provides shared contracts and infrastructure.
- The store module interprets the request according to its data access technology.
- A provider or driver, if present, performs the next integration work.
- The data store executes the operation and returns the results.

In the **SPRING_DATA_COMMONS** module, the goal is to understand abstractions such as repositories, CRUD, derived queries, pagination, sorting, projections, and auditing. This practice lesson helps you observe the boundary between those abstractions and concrete execution.

After this lesson, you will be able to:

1. Read a repository method name as a query intent.
2. Verify that intent against actual data and executed queries.
3. Distinguish SQL logs from parameter bind logs.
4. Observe the differences among lists, `Page`, `Slice`, and projections.
5. Explain why one repository call does not always correspond to exactly one new query.

## 2. Choose a Store to Observe Each Layer Clearly

This practice lesson chooses Spring Data JPA, Hibernate, and H2. The reason is that you can inspect both the SQL statement and its parameters, and compare them against the repository contract.

| Layer | Responsibility in Example |
| --- | --- |
| Application | Declares domain, repository, and product lookup requests |
| Spring Data Commons | Repository contracts, metadata, derived query structure parsing, paging types, and projections |
| Spring Data JPA | Integrates repositories with JPA, building and executing queries via JPA APIs |
| Hibernate | JPA provider; handles mapping and generates dialect-specific SQL |
| JDBC driver and H2 | Transmits and executes SQL in the database |

Do not lump all of this together as "Commons generates SQL." With JPA, query construction happens through Spring Data JPA's mechanisms and is translated into concrete SQL by the provider.

If you replace JPA with MongoDB, the shared contracts may still look familiar, but the observed queries will be MongoDB filters, sorts, or commands. There is then no execution path through `EntityManager` and Hibernate.

## 3. Prepare the Practice Environment

### 3.1. Dependencies and Example Scope

The tests below use a Spring Boot 3.x structure, the `jakarta.persistence` API, Hibernate 6, and JUnit 5. This is a concrete example baseline; when using another version line, align packages and logger configurations accordingly.

In a project with an appropriate Boot parent or dependency management setup:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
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

Place entities and repositories under a scope discovered by the application or JPA test slice. The test sample assumes the project has a standard root Boot configuration class.

Use a dedicated embedded database for tests. Tests load fixtures within a transaction and roll back by default after each test, keeping observations independent of changes from previous runs.

Commons is normally brought in through the Spring Data JPA dependency. Adding only Commons does not provide an entity manager, JPA provider, or database connection.

### 3.2. Enable Query and Parameter Logging

In test configuration:

```yaml
spring:
  jpa:
    show-sql: false
    properties:
      hibernate:
        format_sql: true
        cache:
          use_second_level_cache: false
          use_query_cache: false

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

With Hibernate 6:

- `org.hibernate.SQL` lets you observe SQL statements.
- `org.hibernate.orm.jdbc.bind` lets you observe bound parameter values.
- `format_sql` makes SQL easier to read.

The bind logger name depends on the Hibernate version. Not seeing parameter values is not enough to conclude a query receives no parameters; you may have enabled the wrong logger group or an insufficient log level.

Disabling the second-level cache and query cache reduces noise. JPA's persistence context still exists and will be observed separately later.

In the test sample, `@DataJpaTest(showSql = false)` is used so SQL is not printed simultaneously via the `show-sql` mechanism. That makes it easier to read logs from a single source.

Parameter logging should only be enabled when observing on suitable test data. Bound values may contain emails or business data, so there is no need to keep `TRACE` enabled across all environments.

## 4. A Domain Small Enough to Verify by Eye

### 4.1. The Product Entity

Each public type in the example belongs in its own Java file, in the same practice package or with appropriate imports.

```java
import java.math.BigDecimal;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @Column(name = "product_name", nullable = false)
    private String name;

    @Column(name = "category_code", nullable = false)
    private String category;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean active;

    protected Product() {
    }

    public Product(
            String sku,
            String name,
            String category,
            BigDecimal price,
            boolean active
    ) {
        this.sku = sku;
        this.name = name;
        this.category = category;
        this.price = price;
        this.active = active;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public String getCategory() {
        return category;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public boolean isActive() {
        return active;
    }
}
```

Note two pairs of names:

- Java property `name` is stored in column `product_name`.
- Java property `category` is stored in column `category_code`.

Derived queries and `Sort` are declared using domain property names. JPA mapping determines the column names in SQL.

IDs are database-generated in this example. Do not rely on assuming IDs always start at 1 or are reassigned identically after each rollback.

### 4.2. Projection for a List Screen

```java
import java.math.BigDecimal;

public interface ProductCard {

    String getSku();

    String getName();

    BigDecimal getPrice();
}
```

In this scenario, the projection only describes the read result shape. It is not a new entity requiring its own table.

### 4.3. Repository Used for the Observations

```java
import java.util.List;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<Product, Long> {

    List<Product>
    findByActiveTrueAndCategoryOrderByPriceAscSkuAsc(
            String category
    );

    Page<Product> findPageByActiveTrueAndCategory(
            String category,
            Pageable pageable
    );

    Slice<Product> findSliceByActiveTrueAndCategory(
            String category,
            Pageable pageable
    );

    List<ProductCard>
    findByCategoryAndActiveTrueOrderByPriceAscSkuAsc(
            String category
    );
}
```

In the two names `findPageBy...` and `findSliceBy...`, the descriptive text between `find` and `By` helps distinguish the methods. Whether the contract returns `Page` or `Slice` is determined by the return type, not because the method name contains the word `Page` or `Slice`.

`JpaRepository` is an API of the JPA store. It reuses and extends Spring Data's shared contracts. Types such as `Page`, `Slice`, and `Pageable` belong to the shared part; `flush` is a capability tied to the JPA branch in this example.

## 5. Fixture and Expected Result Order

| SKU | Name | Category | Price VND | Active |
| --- | --- | --- | ---: | --- |
| KEY-001 | Mechanical Keyboard | PHU_KIEN | 1,200,000 | true |
| MOU-001 | Wireless Mouse | PHU_KIEN | 450,000 | true |
| MAT-001 | Mouse Pad | PHU_KIEN | 150,000 | true |
| HUB-001 | USB Hub | PHU_KIEN | 450,000 | true |
| MON-001 | 24-inch Monitor | MAN_HINH | 3,500,000 | true |
| MOU-OLD | Legacy Mouse | PHU_KIEN | 300,000 | false |

The condition `active = true` and `category = PHU_KIEN` selects exactly four products. Sorting by ascending price and then ascending SKU yields:

```text
MAT-001 → HUB-001 → MOU-001 → KEY-001
```

HUB-001 and MOU-001 have the same price. The unique SKU provides a tie-breaker so ordering is deterministic on this dataset.

SKUs in this example use simple ASCII characters. When applied to real data, database collation rules still affect sorting and comparisons.

## 6. Test Harness: Separate Data Loading From Observation

Create a test class in a package within the application's configuration scope:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;

import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;

@DataJpaTest(showSql = false)
class ProductRepositoryObservationTest {

    private static final Logger log =
            LoggerFactory.getLogger(
                    ProductRepositoryObservationTest.class
            );

    @Autowired
    private ProductRepository products;

    @Autowired
    private EntityManager entityManager;

    private Long mouseId;

    @BeforeEach
    void prepareFixture() {
        List<Product> saved = products.saveAll(List.of(
                new Product(
                        "KEY-001", "Mechanical Keyboard", "PHU_KIEN",
                        new BigDecimal("1200000"), true
                ),
                new Product(
                        "MOU-001", "Wireless Mouse", "PHU_KIEN",
                        new BigDecimal("450000"), true
                ),
                new Product(
                        "MAT-001", "Mouse Pad", "PHU_KIEN",
                        new BigDecimal("150000"), true
                ),
                new Product(
                        "HUB-001", "USB Hub", "PHU_KIEN",
                        new BigDecimal("450000"), true
                ),
                new Product(
                        "MON-001", "24-inch Monitor", "MAN_HINH",
                        new BigDecimal("3500000"), true
                ),
                new Product(
                        "MOU-OLD", "Legacy Mouse", "PHU_KIEN",
                        new BigDecimal("300000"), false
                )
        ));

        products.flush();

        mouseId = saved.stream()
                .filter(p -> p.getSku().equals("MOU-001"))
                .findFirst()
                .orElseThrow()
                .getId();

        entityManager.clear();
        log.info("FIXTURE_READY");
    }

    private Sort productOrder() {
        return Sort.by(
                Sort.Order.asc("price"),
                Sort.Order.asc("sku")
        );
    }

    // Insert the @Test methods from the following sections here.
}
```

The test harness performs two deliberate actions:

- `flush()` pushes pending changes from the persistence context to the database.
- `clear()` detaches loaded entities from the persistence context so the first read does not merely return an entity still managed from fixture loading.

Flush does not mean commit. Inside a default test transaction, changes can still roll back when the test finishes.

Pre-loaded application data or other test scripts could cause the fixture to no longer contain exactly six records. The practice environment should use a dedicated dataset and not automatically load extra data outside the fixture under study.

Begin reading logs for each observation at the `OBSERVE_...` marker, without counting insert statements prior to `FIXTURE_READY` as queries generated by the search method.

## 7. Observation A: Derived Query and Mapping

Add this method to the test class:

```java
@Test
void observeDerivedQuery() {
    log.info("OBSERVE_DERIVED_BEGIN");

    List<Product> result =
            products
                .findByActiveTrueAndCategoryOrderByPriceAscSkuAsc(
                        "PHU_KIEN"
                );

    log.info(
            "OBSERVE_DERIVED_END skus={}",
            result.stream().map(Product::getSku).toList()
    );

    assertThat(result)
            .extracting(Product::getSku)
            .containsExactly(
                    "MAT-001", "HUB-001", "MOU-001", "KEY-001"
            );
}
```

### 7.1. Read Intent Before Reading SQL

| Part of Method Name | Intent |
| --- | --- |
| `ActiveTrue` | Select only active products |
| `AndCategory` | Combine with product category condition |
| `OrderByPriceAscSkuAsc` | Ascending price, then ascending SKU |

Shared parsing infrastructure identifies the structure and domain properties. Spring Data JPA works with JPA mappings and query APIs to fulfill the request; Hibernate generates SQL for H2.

### 7.2. Compare the SQL Shape

The SQL may look similar to:

```sql
select
    p.id,
    p.active,
    p.category_code,
    p.product_name,
    p.price,
    p.sku
from products p
where p.active = true
  and p.category_code = ?
order by p.price, p.sku
```

This is an illustration, not a mandatory SQL string. Aliases, column order, boolean representation, quotes, and SQL structure can vary by version, provider, or dialect.

Things to verify:

1. There is a condition corresponding to `active = true`.
2. The value `PHU_KIEN` is supplied to the category condition.
3. Property `category` has been mapped to column `category_code`.
4. The final ordering corresponds to price then SKU.
5. Results match the exact four products from the fixture.

The boolean condition may be inlined directly into SQL or represented as a parameter. Do not count bind parameter positions from one illustrative example and assume every provider matches.

### 7.3. Two Types of Logs Must Be Read Together

The SQL log might only show:

```text
... category_code = ?
```

The bind log reveals that a parameter received the value `PHU_KIEN`. Only by combining both pieces of information do you see the full meaning of the call.

Do not conclude "SQL is missing a value" simply because you see `?`. Prepared statements separating command structure from parameter values are normal execution behavior.

## 8. Observation B: `Page` and the Total Element Count Requirement

```java
@Test
void observePage() {
    PageRequest request = PageRequest.of(
            0, 2, productOrder()
    );

    log.info("OBSERVE_PAGE_BEGIN");

    Page<Product> page =
            products.findPageByActiveTrueAndCategory(
                    "PHU_KIEN", request
            );

    log.info(
            "OBSERVE_PAGE_END rows={} total={} pages={}",
            page.getNumberOfElements(),
            page.getTotalElements(),
            page.getTotalPages()
    );

    assertThat(page.getContent())
            .extracting(Product::getSku)
            .containsExactly("MAT-001", "HUB-001");

    assertThat(page.getTotalElements()).isEqualTo(4);
    assertThat(page.getTotalPages()).isEqualTo(2);
    assertThat(page.hasNext()).isTrue();
}
```

### 8.1. The Shared Part Visible From Java

`PageRequest` expresses:

- First page, index 0.
- Size 2.
- Ordering by `price` and `sku`.

`Page` expresses page content and metadata such as total elements and total pages. These types belong to the shared layer.

### 8.2. The Part Executed by the Store and Provider

In a typical JPA configuration, with a four-result fixture and two elements on the first page, you usually observe:

- A content query with filter conditions and result limiting.
- A count query to determine the total number of elements.

One shape of a count query is:

```sql
select count(p.id)
from products p
where p.active = true
  and p.category_code = ?
```

Do not tie the `Page` contract to a rule that says "always exactly two SQL queries." Certain situations allow infrastructure to infer the total without executing a count query; other fetch plans or mappings may trigger additional operations.

The goal is to prove where the total count of 4 came from in that observation, rather than memorizing a fixed statement count.

### 8.3. Try Changing One Variable

Change the page size from 2 to 10 and observe again. The content has only four elements; infrastructure can derive the total from the result of a partially filled first page.

Keeping conditions and data unchanged helps you understand the effect of page size. If you change data, sort, and query at the same time, it becomes hard to pinpoint why behavior differs.

## 9. Observation C: `Slice` and the Question of Whether More Data Exists

```java
@Test
void observeSlice() {
    PageRequest request = PageRequest.of(
            0, 2, productOrder()
    );

    log.info("OBSERVE_SLICE_BEGIN");

    Slice<Product> slice =
            products.findSliceByActiveTrueAndCategory(
                    "PHU_KIEN", request
            );

    log.info(
            "OBSERVE_SLICE_END rows={} hasNext={}",
            slice.getNumberOfElements(),
            slice.hasNext()
    );

    assertThat(slice.getContent())
            .extracting(Product::getSku)
            .containsExactly("MAT-001", "HUB-001");

    assertThat(slice.hasNext()).isTrue();
}
```

The Java result still holds two products, but the contract does not provide a total element count.

In Spring Data JPA's typical `Slice` implementation, infrastructure fetches up to one element more than the requested size to detect whether more data remains. With size 2, the fetch limit may correspond to 3, while the returned `Slice` content still contains 2 elements.

In the logs, look for:

- Filter conditions and ordering equivalent to the `Page` observation.
- A read limit corresponding to the next-slice detection strategy.
- Presence or absence of a count query within that observation window.

Do not mistake a read limit of 3 for a bug returning too much data. That can be the mechanism serving `hasNext()`.

Compare `Page` and `Slice` according to UI requirements: if there is only a "load more" button, total page count may be unnecessary. Choosing which type to use should be based on functionality and observed cost.

## 10. Observation D: Projection and the List of Read Columns

```java
@Test
void observeProjection() {
    log.info("OBSERVE_PROJECTION_BEGIN");

    List<ProductCard> cards =
            products
                .findByCategoryAndActiveTrueOrderByPriceAscSkuAsc(
                        "PHU_KIEN"
                );

    log.info(
            "OBSERVE_PROJECTION_END skus={}",
            cards.stream().map(ProductCard::getSku).toList()
    );

    assertThat(cards)
            .extracting(ProductCard::getSku)
            .containsExactly(
                    "MAT-001", "HUB-001", "MOU-001", "KEY-001"
            );
}
```

In Observation A, the result is the `Product` entity. In Observation D, the result is the `ProductCard` shape.

With a simple JPA closed projection like this example, you may see the select list focus on `sku`, `product_name`, and `price`. Check the actual SQL to verify rather than inferring solely from the number of getters.

Comparison:

| Observation Point | Returning Entity | Returning ProductCard |
| --- | --- | --- |
| Java type caller receives | `Product` | `ProductCard` |
| Properties caller needs | Entire entity per mapping | SKU, name, price |
| SQL column list | Observe during query | Observe during query |
| Optimization capability | Per mapping and loading strategy | Per projection form and store support |

Interface projections are part of Spring Data's shared way of expressing read shapes. How the query is built and whether only specific fields are read still belong to the store's execution path.

A clean result in a flat example does not prove nested projections or projections with expressions will generate identical SQL. Expand one factor at a time when investigating further.

## 11. Observation E: Three `findById` Calls May Yield Only Two Reads

```java
@Test
void observePersistenceContext() {
    log.info("OBSERVE_ID_FIRST_BEGIN");

    Product first = products.findById(mouseId)
            .orElseThrow();

    log.info("OBSERVE_ID_SECOND_BEGIN");

    Product second = products.findById(mouseId)
            .orElseThrow();

    assertThat(second).isSameAs(first);

    log.info("OBSERVE_CLEAR_CONTEXT");
    entityManager.clear();

    log.info("OBSERVE_ID_THIRD_BEGIN");

    Product third = products.findById(mouseId)
            .orElseThrow();

    assertThat(third).isNotSameAs(first);
    assertThat(third.getSku()).isEqualTo("MOU-001");

    log.info("OBSERVE_ID_END");
}
```

### 11.1. Expected Behavior to Observe

Within the same persistence context, under this example's normal setup:

1. The first ID lookup reads data and places the entity into the context.
2. The second lookup can return the exact managed entity without needing a new SQL select.
3. After `clear()`, the third lookup must query again; with caches disabled, you typically see a new select.

Importantly, the Java method was still invoked three times. Absence of SQL on the second call does not mean the repository call was skipped.

### 11.2. Where Does Responsibility Lie?

- `findById` belongs to the identifier-based access contract.
- Spring Data JPA integrates that operation with `EntityManager`.
- The persistence context and entity management rules belong to JPA/the provider.
- Commons does not promise that every `findById` across every store has an identity cache like JPA's.

Nor should you assume every derived query is skipped when an entity already sits in the context. A query by other conditions may still require SQL to determine the result set.

### 11.3. Why Flush Before Clearing During Setup?

`clear()` detaches entities from the context. If unsynchronized changes remain, clearing may prevent those changes from being written automatically as you expected.

In the test harness, the fixture is flushed first and then cleared. In Observation E, entities are not modified between reads, so clearing serves solely to detach managed state for observation.

Do not use `clear` as a routine operation in business code just to "force SQL." It is an experimental tool for answering a specific question.

## 12. Additional Observation: QBE Shares Intent but Differs in Execution Path

Because `JpaRepository` supports Query by Example, you can test the same condition using a probe:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Product probe = new Product(
        null, null, "PHU_KIEN", null, true
);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withIgnorePaths("id");

Example<Product> example = Example.of(probe, matcher);

List<Product> result =
        products.findAll(example, productOrder());
```

Place this snippet inside a test method in the same harness and add the corresponding imports. The probe is used solely to describe filter criteria, not to be saved as a valid product.

In the probe:

- `category` is `PHU_KIEN`.
- `active` is `true`.
- `sku`, `name`, and `price` are `null`, so they are ignored per the matcher.
- `id` is explicitly ignored.

Expected results remain MAT-001, HUB-001, MOU-001, KEY-001. The SQL may have different aliases, predicate order, or structure compared to the derived query.

Two calls producing the same result set is not enough to conclude they use the exact same internal implementation. They are simply expressing the same condition on this fixture.

The `Product` class uses `boolean active`, so `false` is a real value on the probe rather than a `null` state. If you construct a probe with a default constructor and forget to set `active`, the filter condition may differ from what you intended. For optional filters, design a clear way to express "do not filter."

On another store, check its level of Query by Example, matcher, and property type support before repeating this experiment.

## 13. Record Evidence, Avoid Guessing From One Log Line

A useful observation log can include:

| Item | Example Content |
| --- | --- |
| Input | `PHU_KIEN`, page 0, size 2, sorted by price then SKU |
| Java contract | `Page<Product>` |
| Log markers | From `OBSERVE_PAGE_BEGIN` to `OBSERVE_PAGE_END` |
| Content query | Filters active, category, and limits results |
| Parameters | Actual category value and pagination parameters |
| Additional query | Presence or absence of count query in the observation |
| Result | MAT-001, HUB-001; total 4 |
| Interpretation | The Page contract is executed by the configured JPA path |

Note the exact versions of Commons, Spring Data JPA, Hibernate, and H2 in your practice environment. A dialect change can alter SQL shape while keeping the Java contract unchanged.

Verification questions should follow this order:

1. Is the returned data correct?
2. Does the query express the right conditions and ordering?
3. Do bound parameter values match the inputs?
4. Are there additional operations that need explanation?
5. Does the conclusion belong to Commons, the store module, the provider, or the database?

Do not treat whitespace, alias names, or column ordering chosen by the provider as a business contract. Those details are usually not what needs to be pinned down in an observation exercise.

## 14. Factors That Can Make Logs Misleading

### 14.1. Fixture-Loading SQL Counted Toward the Query Under Study

Inserts in `@BeforeEach` are setup data. Use log markers and read the exact span to avoid concluding that a lookup query generated a batch of inserts.

DDL creating tables, sequences, or connection setup operations are likewise not directly part of the derived query under examination.

### 14.2. Auto-Flush Triggered Before a Read Query

If an entity was modified without flushing, a subsequent query can cause the provider to synchronize changes before reading. Logs may then show an update appearing near a lookup call.

Do not assume a method name starting with `find` inherently contains update business logic. Check pending changes in the persistence context and the flush mode.

### 14.3. SQL Printed Twice

When both `show-sql` and the SQL logger are enabled, the same statement can appear through two output paths. The number of log lines then does not equal the number of times the database executed it.

The test sample disables `show-sql` and keeps the logger to reduce this confusion.

### 14.4. Logs Do Not Show Full Performance Characteristics

Short-looking SQL does not prove a query is fast. Performance also depends on data volume, indexes, execution plans, rows scanned, network load, and result fetching.

A six-product fixture is for checking semantics. It does not simulate production load or validate a pagination strategy at large scale.

### 14.5. Different Mappings Produce Different Queries

The `Product` entity here has no relationships to other entities, minimizing noise. If you add associations, fetch plans, callbacks, or listeners, a single call can trigger additional queries.

Similarly, when adding auditing, observe both field values after writes and the store's callback/listener path. Do not verify auditing merely by counting SQL statements.

## 15. If Repeating With Another Store

Keep the business requirements and logical fixture:

- Four active products belonging to `PHU_KIEN`.
- Sorted by price then SKU.
- First page has two products.
- Projection needs SKU, name, and price.

Swap the store-specific parts:

| Keep for Comparison | Adjust per Technology |
| --- | --- |
| Meaning of filter conditions | Entity, document, or storage structure mapping |
| Ordering and limit requirements | Store-specific repository interface and supported APIs |
| Desired result shape | How projections are implemented |
| Questions about total count or remaining data | Count strategy, limit, or corresponding mechanism |
| Controlled dataset | Appropriate driver, test environment, and loggers |

With MongoDB, observe commands/filters/sorts instead of SQL and JDBC binds. Log levels or monitoring tools must match the actual driver and version.

Do not carry conclusions about JPA's persistence context over to another store. Nor should you demand identical physical query shapes just because two methods share the same Java method name.

## 16. Expected Outcomes After This Practice Lesson

You have completed the lesson when you can explain the following using observed logs and results:

- Derived queries use Java property names, whereas physical queries use the store's mapping.
- `Pageable` expresses a general request, while limit, offset, and count are implemented according to the concrete access path.
- `Page` and `Slice` answer two different metadata needs.
- Projections describe the result shape; inspect the executed query to confirm how data is read.
- One repository method call may lead to zero, one, or multiple new query operations depending on state and underlying mechanisms.
- Commons provides shared contracts and infrastructure; the store module, provider, and data store determine concrete execution.

Carry this observation habit forward as you continue studying CRUD, pagination, projections, QBE, metadata, and auditing: start from the Java contract, verify the returned data, and then trace the evidence in the exact store you are using.
