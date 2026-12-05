# Comparing an Equivalent Use Case on Another Store

## 1. Practice Objectives

This lesson belongs to the **Capstone Practice** chapter of the `SPRING_DATA_COMMONS` module, focusing on Spring Data's shared abstractions such as Repository, CRUD, derived queries, pagination, sorting, projections, and auditing.

We will implement the exact same product catalog read use case in two ways:

- Spring Data JPA, storing data in a relational database.
- Spring Data MongoDB, storing data in a document collection.

The goal is to identify which parts of the contract can remain shared and which must be designed per store. Simply having two repositories share `Pageable` or identical derived query names is not enough to prove both applications behave equivalently.

In this lesson, **equivalent** means that given identical valid inputs and identical fixed business data, both implementations produce the exact same result list, ordering, pagination metadata, and tenant isolation guarantees. It does not require SQL and MongoDB queries to share the same syntax, internal operation count, or transaction characteristics.

The illustrative snippets assume Java with `record` support, a compatible Spring Data release train, and configured store modules. The JPA example uses the `jakarta.persistence` namespace. Do not mix arbitrary versions of Commons, JPA, MongoDB, and providers merely because source code shares abstractions.

## 2. Finalizing the Use Case Before Choosing a Repository

### 2.1. Business Requirements

The catalog API must return products that:

1. Belong to the current tenant.
2. Have status `ACTIVE`.
3. Are sorted by `createdAt` descending; if timestamps tie, by `id` descending.
4. Are paginated with 0-based page indexing.
5. Return ID, name, and creation timestamp, along with the total count of products matching the filter.

Page size is bounded from `1` to `100`. Blank tenants, negative page indexes, or invalid sizes are rejected before calling the repository.

In a real application, the tenant must come from an authenticated context or verified access check. Having a `tenantId` parameter on a method does not create authorization enforcement on its own.

### 2.2. Assumptions Making the Comparison Meaningful

- The dataset is not mutated during verification.
- IDs are application-assigned strings, globally unique across the dataset, and identical across both stores.
- IDs in the example use ASCII characters of equal length; the chosen collation must yield matching sort order.
- Status and tenant are stored under matching conventions, with no `null` values in filter or sort fields.
- Sample timestamps are UTC at second precision to avoid storage-precision differences.
- No custom converters alter business values in the baseline example.

These are conditions of this practice exercise. If an application requires nulls, locale collation, different ID types, or continuously mutating data, expand the contract and test separately.

## 3. Sample Dataset and Expected Answers

Use the exact same business dataset in both stores:

| ID | Tenant | Name | Status | `createdAt` |
| --- | --- | --- | --- | --- |
| `p001` | `acme` | Mouse | `ACTIVE` | `2026-01-10T08:00:00Z` |
| `p002` | `beta` | Monitor | `ACTIVE` | `2026-01-10T12:00:00Z` |
| `p003` | `acme` | Keyboard | `ACTIVE` | `2026-01-10T09:00:00Z` |
| `p004` | `acme` | Headset | `INACTIVE` | `2026-01-10T11:00:00Z` |
| `p005` | `acme` | Speaker | `ACTIVE` | `2026-01-10T10:00:00Z` |
| `p006` | `acme` | Webcam | `ACTIVE` | `2026-01-10T10:00:00Z` |
| `p007` | `acme` | Microphone | `ACTIVE` | `2026-01-10T09:00:00Z` |

For tenant `acme`, the correct list after filtering and sorting is:

```text
p006, p005, p007, p003, p001
```

With page size `2`:

| Page | IDs in content | Total elements | Total pages |
| --- | --- | --- | --- |
| `0` | `p006`, `p005` | `5` | `3` |
| `1` | `p007`, `p003` | `5` | `3` |
| `2` | `p001` | `5` | `3` |
| `3` | Empty | `5` | `3` |

Two pairs share identical `createdAt` values to catch missing secondary sort keys. `p002` catches cross-tenant data leaks; `p004` catches missing status filters.

Do not check only whether both stores return identical outputs. If both forgot the tenant filter, their outputs would still match while both being wrong. Compare each implementation against the independent business answer above.

## 4. Defining the Shared Contract with Commons

The following types are shared at the use-case layer:

```java
public enum ProductStatus {
    ACTIVE,
    INACTIVE
}
```

```java
import java.time.Instant;

public record ProductView(
        String id,
        String name,
        Instant createdAt) {
}
```

```java
import org.springframework.data.domain.Page;

public interface CatalogSearch {

    Page<ProductView> findActive(String tenantId, int page, int size);
}
```

`CatalogSearch` is the use-case port, not a repository interface implemented automatically by Spring Data. Each adapter will use a repository suited to its store.

Share the pagination-request construction rules:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

public final class CatalogPages {

    private CatalogPages() {
    }

    public static PageRequest request(
            String tenantId, int page, int size) {

        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId must not be blank");
        }
        if (page < 0) {
            throw new IllegalArgumentException("page must be >= 0");
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException("size must be in [1, 100]");
        }

        return PageRequest.of(
                page,
                size,
                Sort.by(
                        Sort.Order.desc("createdAt"),
                        Sort.Order.desc("id")));
    }
}
```

Property names in `Sort` are Java property names of the repository model. JPA may map `createdAt` to column `created_at`; MongoDB may map `id` to `_id`. Do not replace `Sort` across both adapters with SQL column names.

The use case fixes the sort properties rather than accepting arbitrary property names from requests. If expanding to dynamic sorting, enforce an allowlist and equivalence rules across both stores.

## 5. Implementation A: Spring Data JPA

### 5.1. JPA-Specific Persistence Model

```java
import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "catalog_product")
public class ProductRow {

    @Id
    private String id;

    @Column(name = "tenant_id", nullable = false)
    private String tenantId;

    @Column(nullable = false)
    private String name;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private ProductStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected ProductRow() {
    }

    public ProductRow(
            String id,
            String tenantId,
            String name,
            ProductStatus status,
            Instant createdAt) {
        this.id = id;
        this.tenantId = tenantId;
        this.name = name;
        this.status = status;
        this.createdAt = createdAt;
    }

    public String getId() {
        return id;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getName() {
        return name;
    }

    public ProductStatus getStatus() {
        return status;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

JPA annotations are on fields, so the example uses field access. The no-arg constructor satisfies JPA entity instantiation; the full constructor serves sample fixture creation.

IDs are application-assigned without `@GeneratedValue`. When seeding fixtures via `save`, understand the module and provider's new-entity detection; do not assume `save` always equals an `INSERT`. With pre-assigned IDs, `merge` paths may be used depending on mapping and newness detection.

What matters for the read comparison is that the final seeded dataset is accurate, not that both stores share the exact same fixture-writing algorithm.

### 5.2. JPA Repository

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface JpaProductRepository
        extends JpaRepository<ProductRow, String> {

    Page<ProductRow> findByTenantIdAndStatus(
            String tenantId,
            ProductStatus status,
            Pageable pageable);
}
```

The derived query uses entity property names, not `tenant_id`. Semantically, the predicate requires both tenant and status to match; sorting and pagination come from `Pageable`.

A conceptually equivalent JPQL representation:

```sql
select p
from ProductRow p
where p.tenantId = :tenantId
  and p.status = :status
order by p.createdAt desc, p.id desc
```

This describes semantic intent, not a promise of the exact SQL generated by the provider. Actual SQL limit/offset syntax, parameter binding, and timestamp types depend on provider, dialect, and database.

### 5.3. JPA Adapter

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;

public final class JpaCatalogSearch implements CatalogSearch {

    private final JpaProductRepository repository;

    public JpaCatalogSearch(JpaProductRepository repository) {
        this.repository = repository;
    }

    @Override
    public Page<ProductView> findActive(
            String tenantId, int page, int size) {

        PageRequest request = CatalogPages.request(tenantId, page, size);

        return repository.findByTenantIdAndStatus(
                        tenantId, ProductStatus.ACTIVE, request)
                .map(row -> new ProductView(
                        row.getId(),
                        row.getName(),
                        row.getCreatedAt()));
    }
}
```

The adapter converts the persistence model into DTOs. `Page.map` transforms content while preserving pagination metadata and total element counts from the source page.

## 6. Implementation B: Spring Data MongoDB

### 6.1. Dedicated Document Model

```java
import java.time.Instant;

import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.FieldType;
import org.springframework.data.mongodb.core.mapping.MongoId;

@Document(collection = "catalog_products")
public record ProductDocument(
        @MongoId(FieldType.STRING) String id,
        String tenantId,
        String name,
        ProductStatus status,
        Instant createdAt) {
}
```

This example uses a `record` as an immutable document. Spring Data MongoDB's mapper invokes the record's canonical constructor; this is a separate model and does not require the JPA entity to become a record as well.

`@MongoId(FieldType.STRING)` explicitly expresses the intent to store the ID as a string. This avoids assuming all string IDs map identically to `ObjectId`. The ID in MongoDB maps to the `_id` field.

Do not rely on JPA constraints to assume MongoDB enforces the same constraints. The baseline example ensures valid data during fixture creation; real applications need validation and, where appropriate, MongoDB schema validation rules.

### 6.2. MongoDB Repository

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface MongoProductRepository
        extends MongoRepository<ProductDocument, String> {

    Page<ProductDocument> findByTenantIdAndStatus(
            String tenantId,
            ProductStatus status,
            Pageable pageable);
}
```

The method shares the same name and parameter shape as the JPA side, while the domain type and base repository differ.

Under the example's default mapping, the corresponding conceptual MongoDB query is:

```javascript
db.catalog_products
  .find({ tenantId: "acme", status: "ACTIVE" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(0)
  .limit(2)
```

This is an illustrative query explaining filters and ordering. During verification, inspect actual stored representations of enums, timestamps, and IDs in your active configuration. Custom converters or mappings can change those representations.

### 6.3. MongoDB Adapter

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;

public final class MongoCatalogSearch implements CatalogSearch {

    private final MongoProductRepository repository;

    public MongoCatalogSearch(MongoProductRepository repository) {
        this.repository = repository;
    }

    @Override
    public Page<ProductView> findActive(
            String tenantId, int page, int size) {

        PageRequest request = CatalogPages.request(tenantId, page, size);

        return repository.findByTenantIdAndStatus(
                        tenantId, ProductStatus.ACTIVE, request)
                .map(document -> new ProductView(
                        document.id(),
                        document.name(),
                        document.createdAt()));
    }
}
```

Both adapters implement the same `CatalogSearch`. The application can select one implementation via configuration or qualifiers.

The adapters in these snippets are not annotated as components. If registering both as beans, specify explicitly which bean gets injected at each call site rather than leaving resolution ambiguous.

## 7. Module and Repository Configuration Must Be Explicit

For practice, you can use two separate applications or two independent verification configurations. This separates the JPA datasource/provider from the MongoDB connection and makes observations easier.

If placing both modules inside the same application:

- Separate repository and persistence-model packages between the two stores.
- Scope repository scanning appropriately for each module.
- Use store-specific base repositories like `JpaRepository` and `MongoRepository` for clear store identification.
- Never place both JPA and MongoDB annotations on a single class merely to reuse a model.
- Explicitly specify which adapter bean each flow injects.

When multiple repository modules are active, repository classification needs sufficient signal. A generic interface extending only `Repository` or `CrudRepository` does not automatically supply enough information to route to the right store in all configurations.

Nor is there an atomic cross-store transaction simply because two adapters share an interface. This practice compares two independent implementations; it does not implement dual-writes as a substitute for a migration system.

## 8. Verifying by Contract Rather Than API Names

### 8.1. Applying Identical Criteria to Each Implementation

After loading the exact fixture, invoke each adapter separately and verify:

- Page `0`, size `2` contains IDs `p006`, `p005`.
- Page `1` contains IDs `p007`, `p003`.
- Page `2` contains `p001` and is the last page with content.
- Page `3` is empty while total elements remains `5` on the static dataset.
- Neither `p002` nor `p004` appears on any page for tenant `acme`.
- DTO content has exact names and timestamps, not just matching IDs.
- A tenant with no data returns an empty page and total `0`.
- Invalid inputs are rejected under identical rules.

An assertion helper can be reused across separate integration suites:

```java
import java.util.List;

import org.springframework.data.domain.Page;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

public final class CatalogContractAssertions {

    private CatalogContractAssertions() {
    }

    public static void verify(CatalogSearch search) {
        Page<ProductView> first = search.findActive("acme", 0, 2);
        Page<ProductView> second = search.findActive("acme", 1, 2);
        Page<ProductView> third = search.findActive("acme", 2, 2);
        Page<ProductView> beyond = search.findActive("acme", 3, 2);

        assertEquals(List.of("p006", "p005"), ids(first));
        assertEquals(List.of("p007", "p003"), ids(second));
        assertEquals(List.of("p001"), ids(third));
        assertTrue(beyond.isEmpty());

        for (Page<ProductView> result
                : List.of(first, second, third, beyond)) {
            assertEquals(5L, result.getTotalElements());
            assertEquals(3, result.getTotalPages());
        }

        assertTrue(first.hasNext());
        assertFalse(third.hasNext());

        Page<ProductView> missing = search.findActive("missing", 0, 2);
        assertTrue(missing.isEmpty());
        assertEquals(0L, missing.getTotalElements());

        assertThrows(IllegalArgumentException.class,
                () -> search.findActive(" ", 0, 2));
        assertThrows(IllegalArgumentException.class,
                () -> search.findActive("acme", -1, 2));
        assertThrows(IllegalArgumentException.class,
                () -> search.findActive("acme", 0, 101));
    }

    private static List<String> ids(Page<ProductView> page) {
        return page.getContent().stream()
                .map(ProductView::id)
                .toList();
    }
}
```

This illustrative helper focuses on filtering, ordering, and metadata. A complete verification suite must also check names, timestamps, and the other input boundaries noted above. It must run against adapters backed by real test stores, not mocks returning canned answers.

### 8.2. Cross-Checking Both Outputs

Once both implementations pass the independent answer key, you can compare:

```text
JPA DTO content == MongoDB DTO content
JPA page number == MongoDB page number
JPA page size == MongoDB page size
JPA total elements == MongoDB total elements
```

This provides evidence for the scoped fixture and use case. It does not prove every future query or every capability of both stores is equivalent.

The verification snippets in this lesson are practice guides, not reports claiming they were executed on a specific project.

## 9. Observing Queries and Execution Cost

Because it returns `Page`, the application requests total element counts. Stores may execute an extra count query or apply optimizations to infer totals in certain situations.

Do not use "every call always runs exactly two queries" as an equivalence criterion. Verify contracted outcomes and observe actual operations to evaluate cost.

What to inspect:

| Aspect | JPA | MongoDB |
| --- | --- | --- |
| Filter representation | Entity properties translated by provider into SQL | Document properties mapped into filter predicates |
| Pagination | Provider/dialect applies limit and offset | Typically expressed via skip/limit for this query shape |
| Secondary sort | Mapped ID column | `_id` field with chosen type |
| Total elements | Count or optimization suited to execution path | Count or optimization suited to execution path |
| Object instantiation | JPA provider materializes entities | Mapping converter instantiates document objects |
| Returning DTOs | Adapter uses `Page.map` | Adapter uses `Page.map` |

Do not equate "same results" with "same performance". Database engine, indexes, drivers, network, document size, and caching can all produce different costs.

## 10. Indexes Must Be Designed for Each Store's Representation

The fixed filter covers tenant and status, followed by sorting on timestamp and ID. An appropriate composite index is worth evaluating in both stores.

Illustrative SQL example for PostgreSQL:

```sql
create index idx_catalog_filter_order
on catalog_product (
    tenant_id,
    status,
    created_at desc,
    id desc
);
```

MongoDB example:

```javascript
db.catalog_products.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
})
```

Both indexes express the same query-serving intent, yet do not guarantee identical execution plans or performance. Inspect execution plans, selectivity, data volume, and index maintenance overhead on writes.

Count queries can still be significant. Deep offsets can also remain expensive despite indexes. Moving to scrolling or keyset pagination is a contract change requiring re-verification; do not merely swap a repository return type and consider it done.

## 11. Projections: Separating Output Shape from Query Optimization

In the baseline example, the repository loads entities/documents and the adapter uses `Page.map` to build `ProductView`. This is an application-layer transformation, **not proof the database returned only three fields**.

This choice lets you focus on the business contract first. Once results are accurate, you can optimize using per-module projections.

An interface projection has the shape:

```java
import java.time.Instant;

public interface ProductSummary {

    String getId();

    String getName();

    Instant getCreatedAt();
}
```

You can evaluate a method like this in each repository if the store and release support this scope:

```java
Page<ProductSummary> findByTenantIdAndStatus(
        String tenantId,
        ProductStatus status,
        Pageable pageable);
```

This replaces the return type of the baseline method; you cannot declare two methods with identical names and parameter lists differing only in return type on the same Java interface.

After making that change, re-verify:

- Getters map accurately and ID is present.
- Sorting still applies on the requested properties.
- Counts still reflect identical filters.
- Actual queries reduce transferred fields as expected.
- If using native queries, proxy paths or projection instantiation work as supported.

Support for interface projections, DTO projections, and dynamic projections must be evaluated individually. Do not use one successful projection case to conclude all variants behave equivalently across both stores.

## 12. Auditing and Optimistic Locking Do Not Transfer Automatically

### 12.1. Auditing

If extending the use case to record `createdBy`, `lastModifiedBy`, or update timestamps, several auditing annotations are shared abstractions. However, activation and persistence integration still differ.

JPA requires JPA auditing configuration and an appropriate entity listener. MongoDB requires MongoDB auditing configuration and corresponding callbacks/mappings. Both need an auditor provider if recording actors.

In the current fixture, `createdAt` is statically assigned for comparison. When adding auditing, do not let current wall-clock time accidentally overwrite fixture timestamps and cause datasets between the two stores to diverge. Use a controllable time source during verification or separate auditing tests from the read comparison.

### 12.2. Optimistic Locking

If adding concurrent updates, choose the right version annotation for each model:

- JPA entities use `jakarta.persistence.Version`.
- MongoDB documents use `org.springframework.data.annotation.Version` per module mechanics.

Do not merely swap imports and assume all behavior, initial version values, and concurrency errors match. Define the business outcome when two users edit the same product, then verify each store separately.

The read use case in this lesson does not prove equivalence for transactions, locking, or multi-object writes.

## 13. Differences That Commonly Cause Divergence

| Difference | Symptom | How to check |
| --- | --- | --- |
| Missing secondary sort | Two products with identical timestamps swap positions across pages | Compare full ID order on a dataset with duplicate values |
| Inconsistent ID types | String in one store, `ObjectId` in the other | Inspect stored representation and ID mapping |
| Timestamp precision | DTOs differ by fractions of a second | Standardize precision and compare values after re-reading |
| Missing tenant filter | `p002` appears in results | Verify against independent answer key, not only cross-implementation equality |
| Enum stored differently | Query fails to match despite matching enum names | Inspect converters and actual stored values |
| Null or missing fields | Sorting and filtering diverge unexpectedly | Define explicit semantics and add fixtures for those cases |
| Different collations | Strings sort or compare differently | Fix collation and character set in the contract |
| Data mutated between reads | Totals and page contents drift | Freeze fixture or design dedicated concurrency tests |
| Wrong repository scan | Bean fails to instantiate or binds to wrong module | Check packages, base repository types, and module configuration |
| Comparing only via mocks | All assertions pass yet real queries fail | Run integration checks with real stores and mappings |

`null` values and missing fields should not be assumed identical by default between relational and document databases. The baseline example avoids them intentionally; when business rules need them, document expected behavior explicitly.

## 14. Page Stability Is Not a Snapshot

Sorting by `createdAt`, `id` creates a deterministic order for a static dataset. It does not automatically create a snapshot across multiple requests.

Suppose a user reads page `0`, and then a new product is inserted at the top of the list before they read page `1`. Offsets shift; the user may see duplicate or skipped items even though every query sorted accurately.

Therefore, separate two requirements:

1. **Deterministic ordering:** the same dataset yields the same order.
2. **Consistent traversal under mutating data:** requires an intentional design, potentially involving cursors, cutoffs, or store transaction/snapshot capabilities.

Do not extend conclusions from this lesson to the second requirement. If needed, add a dedicated use case and acceptance criteria for both implementations.

## 15. Recording Comparison Results

After running the practice in a real project, organize your report across these dimensions:

| Item | What to record |
| --- | --- |
| Contract | Filters, sorting, result types, and error rules |
| JPA environment | Module versions, provider, driver, database, and relevant configuration |
| MongoDB environment | Module versions, driver, server, and relevant mapping |
| Dataset | IDs, enums, timestamps, and no-concurrent-writes condition |
| Functional results | Verified pages, total counts, and DTO fields |
| Queries | Observed SQL/document queries and count queries if present |
| Performance | Measured metrics, dataset, and scope limitations |
| Limitations | Other projection variants, auditing, native image, or concurrent writes unverified |

Use three simple statuses for practice results: passed criteria, failed criteria, or unverified. Never apply the label "equivalent" to untested aspects.

Example conclusion after a hypothetical run:

> Both implementations satisfy the contract for finding ACTIVE products by tenant on the fixed fixture, including ordering and Page metadata. No conclusions are made regarding concurrent writes, cross-store transactions, dynamic projections, or native images.

This is solely a reporting template, not an execution result from running the snippets in this document.

## 16. Extension Exercises

### Exercise 1: Adding User-Selected Sorting

Allow ascending `name` or descending `createdAt`. Build a finite choice list and always append ID as the tie-breaker. Pick an appropriate collation before claiming Vietnamese name ordering is equivalent.

### Exercise 2: Switching to `Slice`

Suppose the UI only needs to know whether a next page exists, not total product count. Check how each active module supports this return type and query, update the output contract, and verify `hasNext` on the same dataset.

Do not keep `Page` total-element assertions after changing the requirement to `Slice`.

### Exercise 3: Optimizing with Projections

Replace loading full entities/documents with projections supported by each store. Keep the `ProductView` contract, observe which fields are actually fetched, and re-run functional checks.

### Exercise 4: Adding Audited Updates

Define a product rename operation, an auditor provider, and expected behavior when two updates conflict. Verify each store against the same business rules while documenting persistence-mechanism differences.

### Exercise 5: Evaluating AOT/Native Artifacts

Pin the version set and build target artifacts for each implementation. Verify real query, mapping, and projection paths. Do not promote "passed on JVM" to "passed on native" without executing the corresponding tests.

## 17. Self-Check Questions

1. Why do identical derived query names not prove two repositories are equivalent?
2. Why does the fixture need two products with the same `createdAt`?
3. Why were application-assigned string IDs chosen for the baseline comparison?
4. Does `Page.map` guarantee the database fetches only DTO fields?
5. Why must each implementation be verified against an independent answer key before comparing them against each other?
6. Does a tie-breaker sort order solve data changing between two paginated requests?
7. Which parts can be shared and which must remain store-specific?

### Suggested Answers

1. Query translation, mapping, data types, and store capabilities can differ; observable behavior must be tested.
2. To catch missing secondary sort keys and prove correct ordering on ties.
3. To remove differences in ID generation mechanics from the comparison so identical data shares identical identifiers.
4. No. In the baseline example, it transforms page items in the application after the repository returns entities/documents.
5. Both implementations could share the exact same bug; matching each other does not guarantee business correctness.
6. No. A tie-breaker defines order for a given dataset; it does not create a cross-request snapshot.
7. Use-case contracts, DTOs, input rules, `Pageable`/`Sort`, and verification criteria can be shared; mappings, base repositories, configuration, physical queries, indexes, and transaction mechanics must be handled per store.

## 18. Target Learning Outcomes

After this lesson, you should be able to articulate one concrete boundary: **shared abstractions keep invocation and requirement expression consistent; equivalence must be confirmed by contracts and data on each store**.

A complete comparison has two implementations meeting identical business rules, explains differences in persistence mechanics, and clearly states the verified scope. It does not need to force two storage engines to share identical internal mechanics.
