# Migrating Typed Sorting APIs When TypedSort Is Replaced in Newer Versions

In the **Versions and AOT** chapter of **SPRING_DATA_COMMONS**, this lesson explains how to migrate `Sort` creation from `Sort.TypedSort` to the typed property path API. The goal is to preserve repository query behavior, pagination, and data ordering when upgrading Spring Data. This is part of the shared abstractions: the API for building sort criteria belongs to the Commons layer, while execution is handled by the storage module.

After this lesson, you will be able to read deprecation notices with the right version context, replace method references with the new API, represent nested paths, and identify behaviors that must be verified on the JVM or native image.

## 1. Distinguishing Deprecated, Replaced, and Removed APIs

In the 4.1 API Javadoc, both `Sort.TypedSort<T>` and the `Sort.sort(Class<T>)` factory are marked deprecated as of **4.1**. The replacement is indicated as `Sort.by(org.springframework.data.core.TypedPropertyPath...)`. The older API still appears in this Javadoc; do not infer that it was removed in 4.1 or deprecated since 4.0. See [TypedSort Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Sort.TypedSort.html).

| Status in Target Version | Meaning for the Application | How to Handle |
| --- | --- | --- |
| Old API still supported, new API does not exist yet | Cannot copy examples using the new overloads into the project | Keep the appropriate API or use `Sort` by property name |
| Old API deprecated, new API available | Code migration needs to be planned; warnings do not equal compile errors | Migrate `Sort` creation while keeping the repository contract |
| Old API actually removed in a target version | Sites still referencing the old API fail to compile | Remove those references before completing the upgrade |

The new API examples in this lesson require **Spring Data 4.1 APIs with the corresponding overloads or a later compatible version**. Check the actual dependencies managed by the BOM instead of guessing from the Java version or only the Spring Boot version name. Do not upgrade a single Spring Data library in isolation just to fix import errors while ignoring compatibility across the dependency set.

Links containing `current` may redirect to newer versions over time. When applying to a project, select the Javadoc matching the dependency in use.

## 2. Recognizing the Legacy TypedSort Pattern

Suppose the domain has the following accessors. This is a Java type skeleton for sorting examples; object mapping and instantiation depend on your application's storage module.

```java
import java.math.BigDecimal;
import java.time.Instant;

class Product {
    private Long id;
    private String name;
    private BigDecimal price;
    private Instant updatedAt;
    private Address address;

    public Long getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public Instant getUpdatedAt() { return updatedAt; }
    public Address getAddress() { return address; }
}

class Address {
    private String city;

    public String getCity() { return city; }
}
```

Code using the legacy API looks like this:

```java
import org.springframework.data.domain.Sort;

Sort.TypedSort<Product> product = Sort.sort(Product.class);

Sort oldSort = product.by(Product::getName).ascending()
    .and(product.by(Product::getPrice).descending())
    .and(product.by(Product::getId).ascending());
```

The business requirement here is `name ASC`, then `price DESC`, and finally `id ASC`. Only when names are equal is price considered; only when both name and price are equal is ID considered.

The older `TypedSort` records property access via a runtime proxy, typically using CGLIB. That mechanism can pose obstacles when compiling a GraalVM Native Image. This is why the expression-building mechanism matters even though the final output is still a `Sort`. See [Paging and Sorting in the repository documentation](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.paging-and-sorting).

Do not treat `Product::getPrice` inside the sort expression as fetching all products and computing prices in Java. It describes the property that the storage layer needs to use when building the query.

## 3. Migrating Directly to Sort.by with Method References

With the new API, you can eliminate the `Sort.TypedSort<Product>` variable:

```java
import org.springframework.data.domain.Sort;

Sort migratedSort = Sort.by(Product::getName).ascending()
    .and(Sort.by(Product::getPrice).descending())
    .and(Sort.by(Product::getId).ascending());
```

The overloads accepting `TypedPropertyPath` were added in 4.1. With direct method references, Java infers the target parameter type; the factory return type remains `Sort`. See the `by(TypedPropertyPath...)` signatures in [Sort Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Sort.html).

If multiple properties share the same direction, you can write:

```java
Sort newestFirst = Sort.by(
    Sort.Direction.DESC,
    Product::getUpdatedAt,
    Product::getId
);
```

This example requests `updatedAt DESC, id DESC`. It differs from the case needing `updatedAt DESC, id ASC`:

```java
Sort newestWithAscendingId = Sort.by(Product::getUpdatedAt).descending()
    .and(Sort.by(Product::getId).ascending());
```

Before editing, record the list of criteria in exact priority order. For instance, the original expression corresponds to the triple:

```text
(name, ASC)
(price, DESC)
(id, ASC)
```

This triple is the behavioral contract to verify after migration. Clearing deprecation warnings in the new code confirms only part of the work.

## 4. Extracting Typed Paths for Reuse

When a property needs to be reused across multiple expressions, declare an explicit `TypedPropertyPath<T, P>`:

```java
import java.math.BigDecimal;
import org.springframework.data.core.PropertyPath;
import org.springframework.data.core.TypedPropertyPath;
import org.springframework.data.domain.Sort;

TypedPropertyPath<Product, String> name =
    PropertyPath.of(Product::getName);

TypedPropertyPath<Product, BigDecimal> price =
    PropertyPath.of(Product::getPrice);

Sort sort = Sort.by(name).ascending()
    .and(Sort.by(price).descending())
    .and(Sort.by(Product::getId).ascending());
```

`T` represents the root type, and `P` represents the property value type. The `PropertyPath.of(...)` factory creates a typed path from an accessor. Be careful to import **`org.springframework.data.core.PropertyPath`** in the example rather than picking a same-named class from another package via IDE auto-import. See [PropertyPath Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/core/PropertyPath.html).

For nested properties:

```java
TypedPropertyPath<Product, String> city =
    PropertyPath.of(Product::getAddress)
        .then(Address::getCity);

Sort byCity = Sort.by(city).ascending()
    .and(Sort.by(Product::getId).ascending());

String propertyName = city.toDotPath(); // address.city
```

Chain individual accessors to describe the path. Do not replace it with an expression containing logic such as `p -> p.getAddress().getCity().toUpperCase()` expecting it to become a database sort function.

The API recommends direct method references to accessors. Constructor references, methods with parameters, and complex expressions are not valid ways to describe properties; lambdas may require bytecode analysis at the declaration site. See the limitations in [TypedPropertyPath](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/core/TypedPropertyPath.html).

Type safety catches renamed accessors or mismatched types in Java. It does not prove that the property is persisted, sortable in the current query, or supported by the storage module. For `address.city`, separately verify your store's ability to query nested structures.

## 5. Preserving Direction, ignoreCase, and Null Handling

You can use the typed overloads on `Sort.Order` to express each criterion individually:

```java
import org.springframework.data.domain.Sort;

Sort detailedSort = Sort.by(
    Sort.Order.asc(Product::getName).ignoreCase().nullsLast(),
    Sort.Order.desc(Product::getPrice),
    Sort.Order.asc(Product::getId)
);
```

In this example, case-insensitivity and the hint to place `null` last apply only to the `name` criterion. `nullsLast()` is a **hint**; the store might not honor it. Check the actual database's collation and null-ordering behavior whenever they affect results. See [Sort.Order Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Sort.Order.html).

Two common migration mistakes:

```java
// The result of and(...) is not retained.
Sort incomplete = Sort.by(Product::getName);
incomplete.and(Sort.by(Product::getPrice).descending());
```

Way to write it that retains the new expression:

```java
Sort complete = Sort.by(Product::getName)
    .and(Sort.by(Product::getPrice).descending());
```

The second mistake is calling a direction method after combining multiple criteria:

```java
Sort changedDirections = Sort.by(Product::getName).ascending()
    .and(Sort.by(Product::getPrice).descending())
    .ascending();
```

The trailing `ascending()` call applies to all existing criteria. If you need to keep `price DESC`, set the direction on each component or use `Sort.Order` as shown above.

## 6. Passing the New Sort to Repositories and Pageable

The repository still accepts the familiar abstraction:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

interface ProductRepository extends Repository<Product, Long> {
    Page<Product> findByNameContaining(String text, Pageable pageable);
}
```

Caller code creating a `PageRequest` with the new `Sort`:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(Product::getName).ascending()
    .and(Sort.by(Product::getPrice).descending())
    .and(Sort.by(Product::getId).ascending());

Pageable pageable = PageRequest.of(0, 20, sort);
// In a service that already has ProductRepository:
// Page<Product> result = repository.findByNameContaining("An", pageable);
```

Page indices start at `0`, page size must be greater than `0`, and the passed `Sort` must not be `null`. See [PageRequest Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/PageRequest.html).

In this example design, `id` is a unique, non-null key. Appending it at the end establishes deterministic ordering among records with equal name and price. This is especially helpful when page boundaries fall inside a group of equal values.

If `updatedAt` is an auditing property, multiple records may share the same update timestamp; adding a unique key still makes sense. However, deterministic ordering over a fixed dataset does not create a snapshot across multiple page reads. When data is inserted, deleted, or updated between requests, offset pagination can still shift results.

If the query returns a projection, determine sort properties according to the query contract and root domain. Do not blindly replace `Product::getName` with a DTO accessor merely because the DTO has a field of the same name; name or alias mapping must be verified on the specific query.

## 7. Translating Client Parameters Through an Allowlist

In the following API design example, clients may only choose `name`, `price`, or `updatedAt`. Server code maps that selection to domain accessors:

```java
import java.util.Objects;
import org.springframework.data.domain.Sort;

final class ProductSorts {
    private ProductSorts() {}

    static Sort fromClient(String field, Sort.Direction direction) {
        Objects.requireNonNull(field, "field");
        Objects.requireNonNull(direction, "direction");

        Sort primary = switch (field) {
            case "name" -> Sort.by(direction, Product::getName);
            case "price" -> Sort.by(direction, Product::getPrice);
            case "updatedAt" -> Sort.by(direction, Product::getUpdatedAt);
            default -> throw new IllegalArgumentException(
                "Unsupported sort property: " + field
            );
        };

        return primary.and(Sort.by(Product::getId).ascending());
    }
}
```

This example deliberately appends `id ASC` for every choice; that is a contract decision to align on with API consumers. Missing or invalid inputs should be handled by the web layer according to the application's error conventions.

The string `"price"` here is a public contract key. If the domain renames `getPrice()` to another accessor, the server can update the mapping while preserving the published API key. Using a typed API internally does not replace validating which fields clients are permitted to request.

## 8. When the New Overloads Cannot Be Used Yet

If the target version does not yet provide `TypedPropertyPath`, an interim option is `Sort.Order` expressions by property name:

```java
Sort compatibleSort = Sort.by(
    Sort.Order.asc("name"),
    Sort.Order.desc("price"),
    Sort.Order.asc("id")
);
```

This describes properties using strings. Java does not catch typos like `"pirce"` or automatically update strings when accessors are refactored. With this option, centralize property names and test the queries using them.

If the application already uses Querydsl and the store supports it, the Querydsl metamodel is another option for typed expressions. Introducing a metamodel, annotation processing, and dependencies into a project is a larger change than replacing `TypedSort`; evaluate query needs before choosing that route.

Do not turn domain properties into column names just because the final expression executes as SQL. For example, accessor `getUpdatedAt()` corresponds to property `updatedAt`; physical names like `updated_at` belong to mapping responsibility or a native query's own contract.

## 9. Relationship to AOT and Native Image

The new typed paths move property description away from `TypedSort`'s proxy-based access recording mechanism. The older API using `MethodInvocationRecorder` was also deprecated in 4.1, in favor of `PropertyReference` and `TypedPropertyPath` infrastructure; the Javadoc notes the limitations of subclass proxies. See [Spring Data utilities Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/util/package-summary.html).

Commons release 4.1.0 includes changes related to `TypedPropertyPathFeature` and lambda reachability metadata. That shows typed paths have their own native integration rather than implying all metadata needs disappear. See [Spring Data Commons release notes](https://github.com/spring-projects/spring-data-commons/releases).

When a project targets native, the verification plan should exercise the exact paths that construct `Sort` and execute queries. Simply booting the application does not prove a rarely used sorting branch will work. JVM run results are also insufficient to draw conclusions about native images.

Clearly separate three layers of responsibility when troubleshooting: property path creation, store query mapping, and application native configuration. Do not add reflection hints wholesale based solely on a deprecation warning without identifying which layer fails.

## 10. Designing Post-Migration Behavioral Verification

These scenarios are intended to be applied in your project during migration; the illustrative snippets in this lesson are not test execution reports.

For the requirement `name ASC, price DESC, id ASC`, prepare data intentionally containing duplicate values:

| id | name | price |
| --- | --- | --- |
| 11 | An | 100 |
| 12 | An | 200 |
| 13 | Binh | 80 |
| 14 | An | 200 |
| 15 | Binh | 80 |

With the example's name comparison placing `An` before `Binh`, the expected ID order is **12, 14, 11, 13, 15**. Fetching two-element pages on a fixed dataset yields pages `[12, 14]`, `[11, 13]`, `[15]`.

This dataset detects reversed price direction, a missing ID tiebreaker, or altered priority order. If every name and price were distinct, a bug missing the secondary sort key might stay hidden.

| Verification Layer | What to Observe |
| --- | --- |
| `Sort` expression | Correct property paths, criterion order, direction, and per-`Order` flags |
| Repository query | IDs returned in the right order on the real store |
| Pagination | Accurate page boundaries with duplicate values |
| Nested paths | Property mapped and sorted properly by the store |
| Special values | `null`, casing, collation, and published API rules |
| Native image if applicable | Path-building and repository-calling branches work in the executable |

When comparing two expressions, you can compare the list of `Sort.Order` instances instead of just inspecting string output. For nested paths, inspecting `toDotPath()` helps catch accidentally turning `address.city` into a flat property.

## 11. Quick Troubleshooting When Migration Hits Errors

| Symptom | Possibilities to Check | Resolution |
| --- | --- | --- |
| Cannot import `TypedPropertyPath` | Actual dependency lacks the new API | Check resolved versions and BOM |
| Overload accepting method reference not found | Version or imports do not match the example | Check version-matched Javadoc before changing syntax |
| Accessor reference does not compile | Accessor was renamed or wrong domain type | Update method reference to match current model |
| Property path builds but query fails | Property is unpersisted or store rejects path | Check mapping and query contract |
| Every criterion unexpectedly becomes ascending | Trailing `ascending()` call after combining | Set direction per component |
| Order among equal-price records changes | Missing unique key at the end | Add tiebreaker order per API contract |
| Runs on JVM, fails in native | Processing branch or native metadata unverified | Reproduce on executable with the same inputs |

At the end of migration, expression construction uses the API matching the target version, while repository callers continue working with `Sort` or `Pageable`. The key acceptance criterion is that queries preserve the exact sorting and pagination contract in the application's target environment.
