# Testing Page, Slice, Sort, Limit, and Empty Results

## Goals and Scope

In Spring Data Commons, `Page`, `Slice`, `Sort`, `Pageable`, and `Limit` describe distinct retrieval contracts. Proper testing must verify both the returned data and the meaning of the metadata, rather than merely checking that a list is non-empty.

After this lesson, you can:

- Design test data that catches wrong offsets, wrong ordering, and wrong limits.
- Distinguish `Page` metadata from `Slice` navigation information.
- Test multi-field sorting and tie-breaking for equal values.
- Test finite limits, unlimited queries, and result sets smaller than the limit.
- Distinguish an empty result set from an empty page beyond the available range.
- Separate application-logic testing from store-specific repository integration testing.

Integration examples use Spring Data JPA for illustration. The abstractions belong to Commons, whereas query generation, limit application, null ordering, collation, and support for specific repository signatures belong to the store module. Apply the `Limit` examples only when your project's library version includes `Limit` and the store supports the corresponding signature.

## 1. Identify the Contract to Observe

| Type or parameter | What to verify | What not to assume |
|---|---|---|
| `Page<T>` | Content, requested page number, size, total elements, and page count | That every call always runs exactly two queries |
| `Slice<T>` | Content and whether a next slice exists | That total elements or total pages are available |
| `Sort` | Order by properties and sort direction | That order is always deterministic when sort keys tie |
| `Pageable` | Page index, page size, offset, and sort are passed accurately | That page index starts at 1 |
| `Limit` | Maximum number of elements when bounded | That it carries offset, total count, or page metadata |
| Empty result | Empty content and metadata matching the cause of emptiness | That every empty result has a total count of 0 |

A test using only `assertThat(result).isNotNull()` verifies almost none of the contracts above.

For queries returning collections, `Page`, or `Slice`, verify the empty representation promised by the repository. Never use `null` instead of an empty collection in a mock and treat that as standard repository behavior.

## 2. Choose the Right Testing Layer

### 2.1. Unit Tests for Application Logic

Use mock repositories to verify responsibilities such as:

- The service constructs the right `PageRequest`.
- An HTTP page index is converted to the right internal convention.
- Allowed sort fields are validated.
- DTOs preserve the metadata of a `Page`.
- The application handles an empty page while preserving total elements.
- Invalid input limits are rejected per application rules.

Mocks do not verify derived queries, SQL, database offsets, or whether the store supports `Limit`.

### 2.2. Integration Tests for the Real Repository

Use the framework-created repository together with a test backend to confirm:

- Filtering conditions are accurate.
- Pagination and sorting execute properly.
- Metadata reflects the real data.
- Limits do not allow excess elements to be returned.
- Mappings and return types work with the chosen store.

For backend-dependent behavior such as null ordering, case sensitivity, or store-specific queries, use an environment matching the target backend. An in-memory substitute database does not automatically prove another database's behavior.

### 2.3. Do Not Re-Test the Framework in Isolation

Creating a `PageImpl` and asserting its own getters typically does not verify application logic. `PageImpl` is useful as input data for testing actual mapping or response construction.

Similarly, asserting that `Sort.by("price")` contains the `price` property does not prove the repository sorts by price. Verify the results of the real query at the integration layer.

## 3. Test Data Must Create Observable Differences

Use the following dataset:

| ID | Name | Category | Price |
|---|---|---|---:|
| 101 | Cable | accessory | 10.00 |
| 102 | Mouse | accessory | 20.00 |
| 103 | Stand | accessory | 20.00 |
| 104 | Hub | accessory | 30.00 |
| 105 | Charger | accessory | 40.00 |
| 201 | Notebook | stationery | 5.00 |

These characteristics are chosen deliberately:

- Five items matching `accessory` create first, middle, and last pages with page size 2.
- The prices of IDs 102 and 103 are equal, enabling tie-breaker verification.
- ID 201 has a lower price than the other products but belongs to a different category, exposing missing filter conditions.
- ID values are controlled so expected results are unambiguous.
- The item count is not divisible by the page size, enabling testing of a partially filled last page.

With sort `price ASC, id ASC`, the expected order is:

```text
101, 102, 103, 104, 105
```

Do not treat insertion order as the expected order. When a query has no `ORDER BY` or equivalent store sorting mechanism, do not rely on physical record order.

## 4. Model and Repository for the JPA Example

Minimal entity dedicated to the example:

```java
import java.math.BigDecimal;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "paging_product")
public class PagingProduct {

    @Id
    private Long id;

    private String name;
    private String category;
    private BigDecimal price;

    protected PagingProduct() {
    }

    public PagingProduct(
            Long id,
            String name,
            String category,
            BigDecimal price) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.price = price;
    }

    public Long getId() {
        return id;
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
}
```

Repository:

```java
import java.util.List;

import org.springframework.data.domain.Limit;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<PagingProduct, Long> {

    Page<PagingProduct> findByCategory(
            String category,
            Pageable pageable);

    Slice<PagingProduct> findAllByCategory(
            String category,
            Pageable pageable);

    List<PagingProduct> findByCategory(
            String category,
            Sort sort);

    List<PagingProduct> findByCategory(
            String category,
            Sort sort,
            Limit limit);
}
```

The methods query the same `category` property while expressing different result contracts. The name `findAllByCategory` is used to give a distinct signature to the `Slice`-returning method.

Do not pass `Pageable` simultaneously with `Sort` or `Limit` into the same query method with overlapping responsibilities. `Pageable` already carries paging information and can carry sorting. Verify valid signatures against the module in use.

## 5. Integration Test Harness and Fixtures

The example uses JUnit Jupiter, AssertJ, and a Spring Boot test context. The `repository-test` profile must be configured to point to an isolated test database with an appropriate schema. The annotations below do not create that database configuration on their own.

This is a tutorial example; when applying it to a project, use the context-initialization mechanism and test backend chosen by the project.

```java
import java.math.BigDecimal;

import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.domain.Limit;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("repository-test")
@Transactional
class ProductRepositoryPagingTest {

    @Autowired
    ProductRepository products;

    @Autowired
    EntityManager entityManager;

    private final Sort stableSort = Sort.by(
            Sort.Order.asc("price"),
            Sort.Order.asc("id"));

    @BeforeEach
    void seed() {
        products.deleteAllInBatch();
        entityManager.clear();

        persist(105L, "Charger", "accessory", "40.00");
        persist(102L, "Mouse", "accessory", "20.00");
        persist(201L, "Notebook", "stationery", "5.00");
        persist(101L, "Cable", "accessory", "10.00");
        persist(104L, "Hub", "accessory", "30.00");
        persist(103L, "Stand", "accessory", "20.00");

        entityManager.flush();
        entityManager.clear();
    }

    private void persist(
            Long id,
            String name,
            String category,
            String price) {

        entityManager.persist(new PagingProduct(
                id,
                name,
                category,
                new BigDecimal(price)));
    }

    @Test
    void firstPageHasExpectedContentAndMetadata() {
        Page<PagingProduct> page = products.findByCategory(
                "accessory",
                PageRequest.of(0, 2, stableSort));

        assertThat(page.getContent())
                .extracting(PagingProduct::getId)
                .containsExactly(101L, 102L);

        assertThat(page.getNumber()).isZero();
        assertThat(page.getSize()).isEqualTo(2);
        assertThat(page.getNumberOfElements()).isEqualTo(2);
        assertThat(page.getTotalElements()).isEqualTo(5);
        assertThat(page.getTotalPages()).isEqualTo(3);
        assertThat(page.isFirst()).isTrue();
        assertThat(page.isLast()).isFalse();
        assertThat(page.hasPrevious()).isFalse();
        assertThat(page.hasNext()).isTrue();
    }
}
```

The test methods in the following sections are added to this same class, sharing the fixture and `stableSort`.

The fixture deletion command is strictly for an isolated test database. Never run this test class against a configuration pointing to real application data.

### Why Flush and Then Clear?

In the JPA example:

- Flushing synchronizes fixture data to the database within the current transaction.
- Clearing removes entities from the persistence context.
- Subsequent queries read data back via the query under test, reducing the risk of accidentally observing objects already sitting in memory.

Flushing is not committing. The tests above verify queries inside the test transaction and do not automatically prove post-commit behavior, concurrent locking, or interaction across multiple transactions.

For other stores, use the corresponding data preparation and isolation mechanisms; do not carry `EntityManager` over to every module.

## 6. Testing First, Middle, and Last Pages

With five items and page size 2:

| Page index | Expected content | Number of elements | Has previous | Has next |
|---:|---|---:|---|---|
| 0 | 101, 102 | 2 | false | true |
| 1 | 103, 104 | 2 | true | true |
| 2 | 105 | 1 | true | false |

`PageRequest` page indexes start at 0. With the pages above, total elements is 5 and total pages is 3.

Middle page example:

```java
@Test
void middlePageUsesTheCorrectOffset() {
    Page<PagingProduct> page = products.findByCategory(
            "accessory",
            PageRequest.of(1, 2, stableSort));

    assertThat(page.getContent())
            .extracting(PagingProduct::getId)
            .containsExactly(103L, 104L);

    assertThat(page.getNumber()).isEqualTo(1);
    assertThat(page.getSize()).isEqualTo(2);
    assertThat(page.getNumberOfElements()).isEqualTo(2);
    assertThat(page.getTotalElements()).isEqualTo(5);
    assertThat(page.getTotalPages()).isEqualTo(3);
    assertThat(page.hasPrevious()).isTrue();
    assertThat(page.hasNext()).isTrue();
}
```

Last page example:

```java
@Test
void lastPageCanContainFewerItemsThanThePageSize() {
    Page<PagingProduct> page = products.findByCategory(
            "accessory",
            PageRequest.of(2, 2, stableSort));

    assertThat(page.getContent())
            .extracting(PagingProduct::getId)
            .containsExactly(105L);

    assertThat(page.getSize()).isEqualTo(2);
    assertThat(page.getNumberOfElements()).isEqualTo(1);
    assertThat(page.getTotalElements()).isEqualTo(5);
    assertThat(page.getTotalPages()).isEqualTo(3);
    assertThat(page.isLast()).isTrue();
    assertThat(page.hasPrevious()).isTrue();
    assertThat(page.hasNext()).isFalse();
}
```

`getSize()` represents the requested page size, whereas `getNumberOfElements()` represents the actual number of elements on the page. Do not substitute one for the other when building responses.

## 7. Two Types of Empty Pages That Need Separate Tests

### 7.1. No Records Match the Condition

```java
@Test
void unmatchedCategoryHasZeroTotal() {
    Page<PagingProduct> page = products.findByCategory(
            "missing",
            PageRequest.of(0, 2, stableSort));

    assertThat(page.getContent()).isEmpty();
    assertThat(page.hasContent()).isFalse();
    assertThat(page.getNumber()).isZero();
    assertThat(page.getSize()).isEqualTo(2);
    assertThat(page.getNumberOfElements()).isZero();
    assertThat(page.getTotalElements()).isZero();
    assertThat(page.getTotalPages()).isZero();
    assertThat(page.hasPrevious()).isFalse();
    assertThat(page.hasNext()).isFalse();
}
```

### 7.2. Data Exists, but the Requested Page Is Out of Range

```java
@Test
void pageBeyondTheEndIsEmptyButKeepsTheTotal() {
    Page<PagingProduct> page = products.findByCategory(
            "accessory",
            PageRequest.of(3, 2, stableSort));

    assertThat(page.getContent()).isEmpty();
    assertThat(page.hasContent()).isFalse();
    assertThat(page.getNumber()).isEqualTo(3);
    assertThat(page.getSize()).isEqualTo(2);
    assertThat(page.getNumberOfElements()).isZero();
    assertThat(page.getTotalElements()).isEqualTo(5);
    assertThat(page.getTotalPages()).isEqualTo(3);
    assertThat(page.hasPrevious()).isTrue();
    assertThat(page.hasNext()).isFalse();
}
```

Key distinction:

```text
No matching results:
    content = []
    totalElements = 0

Page beyond range:
    content = []
    totalElements = 5
```

If a service sees empty content and constructs a response with total equal to 0, it will break the second case.

An application may choose to reject out-of-range pages or return an empty page. That is an application-layer contract; tests should confirm that choice rather than mislabeling it as a “no data in the entire set” failure.

## 8. Testing Slice by Content and Continuation Capability

`Slice` does not provide total element counts. The goal is typically knowing whether a next slice can be requested.

```java
@Test
void firstSliceReportsThatMoreDataExists() {
    Slice<PagingProduct> slice = products.findAllByCategory(
            "accessory",
            PageRequest.of(0, 2, stableSort));

    assertThat(slice.getContent())
            .extracting(PagingProduct::getId)
            .containsExactly(101L, 102L);

    assertThat(slice.getNumber()).isZero();
    assertThat(slice.getSize()).isEqualTo(2);
    assertThat(slice.getNumberOfElements()).isEqualTo(2);
    assertThat(slice.isFirst()).isTrue();
    assertThat(slice.hasPrevious()).isFalse();
    assertThat(slice.hasNext()).isTrue();
}
```

Final slice:

```java
@Test
void finalSliceReportsNoMoreData() {
    Slice<PagingProduct> slice = products.findAllByCategory(
            "accessory",
            PageRequest.of(2, 2, stableSort));

    assertThat(slice.getContent())
            .extracting(PagingProduct::getId)
            .containsExactly(105L);

    assertThat(slice.getNumberOfElements()).isEqualTo(1);
    assertThat(slice.hasPrevious()).isTrue();
    assertThat(slice.hasNext()).isFalse();
    assertThat(slice.isLast()).isTrue();
}
```

Unmatched result:

```java
@Test
void emptySliceHasNoNextSlice() {
    Slice<PagingProduct> slice = products.findAllByCategory(
            "missing",
            PageRequest.of(0, 2, stableSort));

    assertThat(slice.getContent()).isEmpty();
    assertThat(slice.getNumberOfElements()).isZero();
    assertThat(slice.hasPrevious()).isFalse();
    assertThat(slice.hasNext()).isFalse();
}
```

Do not call or simulate total-count metadata as if it were part of the `Slice` contract. If a UI needs total pages, switching from `Page` to `Slice` must accompany an application contract change.

### Why Include a Case with Exactly One Full Slice?

A slice containing two items does not by itself prove another slice follows. If the entire dataset contains only two items, `hasNext()` must be `false`.

Implementations supporting `Slice` commonly read one extra item to detect whether more data remains, but you should not hard-code that internal algorithm as a universal contract across every store.

## 9. Count Matrix Around the Page Size Boundary

Let `k` be the page or slice size, with `k > 0`. A useful set of cases includes:

| Matching count N | First page/slice content | Has next |
|---:|---:|---|
| 0 | 0 items | false |
| 1 | 1 item | false if k is greater than or equal to 1 |
| k - 1 | k - 1 items, for k greater than 1 | false |
| k | k items | false |
| k + 1 | k items | true |
| 2k | k items on the first page | true; the second page is full with no next page |
| 2k + 1 | k items on the first page | true; the last page has only one item |

When choosing `k = 2`, some values of N coincide; there is no need to create duplicate tests merely because row names differ. What matters is covering all distinct behaviors.

Example confirming a full slice can still be the last slice:

```java
@Test
void aFullSliceCanStillBeTheLastSlice() {
    persist(301L, "A", "exact", "1.00");
    persist(302L, "B", "exact", "2.00");
    persist(303L, "C", "exact", "3.00");
    persist(304L, "D", "exact", "4.00");
    entityManager.flush();
    entityManager.clear();

    Slice<PagingProduct> slice = products.findAllByCategory(
            "exact",
            PageRequest.of(1, 2, stableSort));

    assertThat(slice.getContent())
            .extracting(PagingProduct::getId)
            .containsExactly(303L, 304L);

    assertThat(slice.getNumberOfElements()).isEqualTo(2);
    assertThat(slice.hasNext()).isFalse();
}
```

This test catches an application bug that infers `hasNext = content.size() == pageSize`.

## 10. Testing Sort Must Verify Exact Order

### 10.1. Multiple Fields with Different Directions

```java
@Test
void sortUsesDirectionAndSecondaryProperty() {
    Sort sort = Sort.by(
            Sort.Order.desc("price"),
            Sort.Order.asc("id"));

    var result = products.findByCategory(
            "accessory",
            sort);

    assertThat(result)
            .extracting(PagingProduct::getId)
            .containsExactly(
                    105L, 104L, 102L, 103L, 101L);
}
```

Use `containsExactly` here because ordering is what is being tested. `containsExactlyInAnyOrder` would not catch reversed ordering.

Two items with the same price `20.00` are distinguished by `id ASC`. If sorting only by price, do not write a test forcing the database to always return ID 102 before ID 103.

### 10.2. When Intentionally Requesting No Order

```java
@Test
void unsortedQueryChecksMembershipWithoutInventingAnOrder() {
    var result = products.findByCategory(
            "accessory",
            Sort.unsorted());

    assertThat(result)
            .extracting(PagingProduct::getId)
            .containsExactlyInAnyOrder(
                    101L, 102L, 103L, 104L, 105L);
}
```

This test verifies the exact set of elements without imposing an order the query does not guarantee.

### 10.3. Rules to Verify Against the Target Store

If business logic depends on any of the following, provide corresponding fixtures and expected results:

- Whether null values sort first or last.
- Case sensitivity.
- Diacritics, locale, and collation.
- Nested properties.
- Sorting on computed fields or projections.
- Invalid property names.

Do not assume `ignoreCase` or a null-handling hint is applied identically by every backend. Nor should you lock in a single exception type at the exact same moment across all modules.

If an API permits only a specific set of sort fields, unit tests for the input-mapping layer should verify that allowlist. Repository integration tests verify translating valid sorts into real storage behavior.

## 11. Testing Continuity Across Pages

When data does not change and the sort has a stable tie-breaker key, consecutive pages must concatenate into the exact sorted set.

```java
@Test
void consecutivePagesHaveNoGapOrDuplicateForStableData() {
    java.util.List<Long> actual = new java.util.ArrayList<>();

    for (int pageNumber = 0; pageNumber < 3; pageNumber++) {
        Page<PagingProduct> page = products.findByCategory(
                "accessory",
                PageRequest.of(pageNumber, 2, stableSort));

        page.getContent().stream()
                .map(PagingProduct::getId)
                .forEach(actual::add);
    }

    assertThat(actual)
            .containsExactly(101L, 102L, 103L, 104L, 105L);

    assertThat(actual).doesNotHaveDuplicates();
}
```

The “when data does not change” condition is critical. With offset pagination, records inserted or deleted between reads can cause items to shift onto another page even when the sort has a tie-breaker key.

A test on a static fixture does not prove stability under concurrent updates. If the product needs to traverse live-changing data, specify isolation, snapshots, or a scroll/keyset strategy suited to the store's capabilities.

## 12. Testing Limit by Count and Order

`Limit` represents a cap on element count, not a page.

### 12.1. Limit Smaller Than the Result Set

```java
@Test
void finiteLimitReturnsTheFirstMatchingItemsInRequestedOrder() {
    var result = products.findByCategory(
            "accessory",
            stableSort,
            Limit.of(2));

    assertThat(result)
            .extracting(PagingProduct::getId)
            .containsExactly(101L, 102L);
}
```

Checking only `size <= 2` is insufficient. A broken implementation returning an empty list also satisfies that condition. A sufficiently populated fixture allows asserting both the exact count and which items must be selected.

### 12.2. Limit Larger Than the Result Set

```java
@Test
void finiteLimitDoesNotPadTheResult() {
    var result = products.findByCategory(
            "accessory",
            stableSort,
            Limit.of(10));

    assertThat(result)
            .extracting(PagingProduct::getId)
            .containsExactly(101L, 102L, 103L, 104L, 105L);
}
```

The result has only five items. There is no concept of padding elements to reach the limit.

### 12.3. Unlimited and Empty Results

```java
@Test
void unlimitedReturnsAllMatchingItems() {
    var result = products.findByCategory(
            "accessory",
            stableSort,
            Limit.unlimited());

    assertThat(result)
            .extracting(PagingProduct::getId)
            .containsExactly(101L, 102L, 103L, 104L, 105L);
}

@Test
void finiteLimitCanReturnAnEmptyList() {
    var result = products.findByCategory(
            "missing",
            stableSort,
            Limit.of(2));

    assertThat(result).isEmpty();
}
```

`Limit.unlimited()` does not mean querying the entire store; filtering conditions must still apply.

Nor should you use `Limit.of(2)` to express “the second page.” When an offset or page navigation is needed, choose the corresponding abstraction.

### 12.4. Which Contract Do Zero and Negative Numbers Belong To?

Do not write tests assuming `Limit.of(0)` or negative numbers are always rejected identically by Commons constructors. The `Limit` abstraction should not be treated as a validator for all application input rules; its meaning and applicability also depend on the operation and store.

If the business API requires limits from 1 up to a specific threshold, enforce that rule at the request-handling layer before building a query.

Tests should state clearly: “the application rejects non-positive limits,” rather than asserting a universal validation behavior across all repositories.

Do not arbitrarily combine `Top` or `First`, `Pageable`, and `Limit` to create an ambiguous test about which mechanism owns the bound. Pick one clear contract per method.

## 13. Testing Unpaged Differs from a Large Page Size

`Pageable.unpaged()` represents no pagination. It is not merely a `PageRequest` with a very large size.

```java
@Test
void unpagedQueryReturnsAllMatchingItems() {
    Page<PagingProduct> page = products.findByCategory(
            "accessory",
            Pageable.unpaged());

    assertThat(page.getContent())
            .extracting(PagingProduct::getId)
            .containsExactlyInAnyOrder(
                    101L, 102L, 103L, 104L, 105L);

    assertThat(page.getTotalElements()).isEqualTo(5);
}
```

The example does not request sorting, so it only asserts the set of elements.

When writing application code that handles `Pageable`, check `isPaged()` or `isUnpaged()` before reading properties meaningful only for paged requests. Do not assume every unpaged implementation permits accessing page number, page size, or offset as an ordinary paged request does.

Do not use `unpaged` on a small fixture to conclude an API can safely load unbounded data in production. That is a resource and retrieval-contract concern that must be evaluated separately.

## 14. Testing DTO Mapping Without Losing Metadata

A service often transforms `Page<Entity>` into `Page<DTO>`:

```java
Page<ProductRow> result = source.map(product ->
        new ProductRow(
                product.getId(),
                product.getName()));
```

This snippet assumes `ProductRow` is a DTO defined in the application.

When this logic belongs to a service under test, verify:

- Each entity is mapped to the right fields.
- Content preserves its order.
- Page number, size, and sort information are preserved per contract.
- Total elements and total pages are not recomputed from the current page's element count.
- An empty out-of-range page still retains a total greater than 0.

Common bug:

```text
source.content.size() = 0
source.totalElements = 5

service manually builds response:
    items = []
    totalElements = items.size() = 0
```

The unit test should have the mock repository return a `Page` with empty content, an out-of-range page request, and total equal to 5. Then verify the service's response still preserves total equal to 5.

If using `PageImpl` as a fixture, construct data and totals consistent with the scenario. Its constructor can adjust the total in some cases to avoid inconsistencies on the last page; do not rely on an inconsistent fixture and blame the service.

## 15. Count Queries and Query Cost Are a Separate Contract

Testing content and metadata does not require assuming the number of database statements.

Points to distinguish:

- `Page` normally needs the total result count, yet an implementation can infer the total in some cases and skip the count query.
- `Slice` typically avoids requesting the total count, yet it is not a promise that every store runs a single statement using the same algorithm.
- A list with `Limit` carries no total metadata.
- Complex queries with joins or `distinct` need tests ensuring totals are not miscounted by intermediate row counts.

If the project has concrete performance requirements, write dedicated tests or observations against the target store. State clearly which implementation's query contract you are testing.

Do not fail a functional test simply because an optimized implementation skips a count query while content and metadata remain accurate.

With declared queries and custom count queries, include data that exposes bugs easily: multiple related records for the same entity, filtering predicates that exclude entities, and a partially filled last page.

## 16. Isolate Data and Transactions for Repeatable Results

A pagination test needs to know exactly how many items match. Leftover data from an earlier test can skew totals or `hasNext`.

Practical principles:

- Use a dedicated database, schema, or namespace for tests.
- Create explicit fixtures for each test or test group.
- Do not depend on test execution order.
- When running in parallel, avoid letting two tests delete or write shared fixtures simultaneously.
- Use rollback or cleanup suited to the store's transaction model.
- Do not assume test rollback on one thread cleans up data written by an HTTP request, another thread, or an independent reactive pipeline.
- For stores with data-visibility lag, use a bounded condition-polling wait when required by the contract; never use a fixed sleep to hide an unready state.

The examples in this lesson use JPA test transactions. Do not copy that assumption over to MongoDB, R2DBC, or a search engine without verifying the corresponding mechanism.

If you want to verify post-commit behavior or behavior across two independent transactions, design dedicated tests for that boundary. A test running inside an outer wrapping transaction does not automatically test all production behaviors.

## 17. Assertion Mistakes to Avoid

| Assertion or practice | Why is it insufficient or wrong? | Proper way to verify |
|---|---|---|
| Only assert result is non-null | Does not verify data, order, or metadata | Assert each part of the contract |
| Assert size equals page size for all pages | The last page may have fewer items | Distinguish requested size from actual element count |
| Empty list means total must equal 0 | Out-of-range pages still have total > 0 | Write two separate empty-result tests |
| Use any-order for sort tests | Does not detect wrong ordering | Assert exact ID order |
| Assume insert order is query order | Backend makes no promise without sort | Request sorting or assert set membership only |
| Infer `hasNext` from a full page | The last page can happen to be completely full | Test cases where N equals `k` and `2k` |
| Use a mock to confirm query supports `Limit` | Mocks do not execute queries | Write an integration test with the store module |
| Only assert count does not exceed limit | Wrong empty results also pass | Assert the exact expected items |
| Assume `Page` always runs a count query | Implementations can optimize | Separate functional tests from performance requirements |
| Convert `Page` to list and drop total | Breaks the pagination contract | Verify DTO and response metadata |

Expected results should be derived from fixtures and business requirements. Never use the repository method under test to compute expected results, because the same bug can appear on both sides.

## 18. Practice Exercise

For a repository supported by your target store:

1. Prepare at least five matching records and one non-matching record.
2. Create at least two records tying on the primary sort key.
3. Test the first, middle, and last pages with page size 2.
4. Test both zero matching results and an out-of-range page request as two distinct scenarios.
5. Test `Slice` with N equal to `k` and N equal to `k + 1`.
6. Test ascending sort, descending sort, and a tie-breaker key.
7. Test `Limit.of(1)`, a limit larger than the result set, and `Limit.unlimited()`.
8. Test a query with `Limit` that matches zero records.
9. Test `unpaged` without imposing an unrequested order.
10. Write a unit test for a service mapping an empty page whose total is greater than 0.
11. Document clearly which behaviors were verified against a real backend and which were only mocked at the application layer.

For each test, answer: if the implementation dropped the filter condition, reversed the sort, dropped the offset, or computed total from content size, which test would fail?

## 19. Key Takeaways

A solid test suite for pagination and limits requires purposeful data, clear ordering, and assertions tailored to each abstraction.

`Page` needs verification of both content and total counts. `Slice` needs verification of continuation capability, especially at the boundary of a full slice. `Sort` requires exact expected order when ordering is promised. `Limit` requires confirming the selected items, not just the maximum count.

Empty results are a normal part of the query contract. What matters is distinguishing why a result is empty and preserving the exact metadata callers rely on.
