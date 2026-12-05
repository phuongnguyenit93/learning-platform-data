# Scalar Values, Projections, and Non-Entity Results

Repositories are not required to always return entities. A screen may only need a total amount, an existence flag, a list of reference codes, or report rows consisting of a few fields. Choosing the right result type helps express the exact data to fetch and avoids carrying entity contracts when the problem only calls for read data.

In the **Query Result Types** chapter of the `SPRING_DATA_COMMONS` module, this lesson distinguishes scalars, projections, and other non-entity results; it explains how to combine them with result cardinality, nullability, and the mapping mechanisms of each store.

Commons provides the shared repository abstraction and result metadata. Selecting specific fields, computing aggregations, creating projections, or converting concrete types still requires support from a module such as JPA, MongoDB, or another store. The examples with JPQL and JPA's `@Query` below explicitly note their scope and are not universal query syntax for every Spring Data repository.

## 1. Viewing Result Types Along Two Dimensions

A return type carries at least two distinct pieces of information:

1. **What is a single element?** An entity, a scalar, or some form of projection.
2. **How many elements and how are they accessed?** A single result, at most one result, a collection, a page, or a stream.

| Illustrative declaration | Element form | Result shape |
| --- | --- | --- |
| `Purchase` | Entity | Single result per nullability contract |
| `Optional<Purchase>` | Entity | At most one result |
| `long` | Numeric scalar | Single value |
| `Optional<BigDecimal>` | Monetary scalar | At most one present value |
| `List<String>` | String scalar | Multiple elements |
| `List<PurchaseSummary>` | Projection | Multiple elements |
| `Page<PurchaseRow>` | DTO projection | One page with total-count metadata |

`List` or `Optional` does not decide whether the element inside is an entity. Conversely, a DTO does not decide whether the query returns one row or many.

Therefore, when reading a repository signature, separate the wrapper from the element type. `Optional<PurchaseSummary>` and `List<PurchaseSummary>` may describe the same read-data shape, yet have different cardinality contracts.

## 2. Model Used in the Examples

Suppose `Purchase` has the following Java properties:

```text
Purchase
  id: Long
  reference: String
  customerId: Long
  status: PurchaseStatus
  total: BigDecimal
  currency: String
```

And the enum:

```java
enum PurchaseStatus {
    NEW,
    PAID,
    CANCELLED
}
```

In the JPA examples, assume `Purchase` is an entity with entity name `Purchase`, `id` is the identifier, `status` is mapped appropriately, and the remaining properties can be used in JPQL. `total` can be missing a value to illustrate aggregate behavior with `null`.

The code snippets are the declarations needed for the topic, not the full persistence, entity, package scanning, or transaction configuration of an application. Repository interfaces across different sections can be combined when method names and return types do not conflict.

Because monetary amounts accompany a currency unit, the summing examples all filter by `currency`. A valid `BigDecimal` type does not make summing multiple currencies valid in business terms.

## 3. Scalars: A Single Value Instead of a Domain Object

A scalar is a value such as a number, string, boolean, or single-value type supported by the store and conversion mechanism. Common examples include:

- Number of records matching criteria.
- Flag indicating whether data exists.
- Reference code of a transaction.
- Total amount or maximum value.
- A timestamp selected by a query.

### 3.1. `count` and `exists` Have Distinct Semantics

Derived query example, assuming the store supports the corresponding subjects:

```java
import org.springframework.data.repository.Repository;

interface PurchaseRepository extends Repository<Purchase, Long> {

    long countByStatus(PurchaseStatus status);

    boolean existsByCustomerIdAndStatus(
        Long customerId,
        PurchaseStatus status
    );
}
```

`countByStatus` expresses a count, while `existsByCustomerIdAndStatus` expresses existence. They do not require the application to load a list of entities and compute `size()` or check `isEmpty()`.

How the store executes the two operations may differ. Do not assume an `exists` method always runs the exact same query as `count` and checks if the result is greater than zero; this is the result contract, whereas the algorithm belongs to the implementation.

### 3.2. A Single Property Must Be Selected Properly

Spring Data JPA-specific example:

```java
import java.util.Optional;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

interface PurchaseReferenceRepository extends Repository<Purchase, Long> {

    @Query("select p.reference from Purchase p where p.id = :purchaseId")
    Optional<String> findReferenceByPurchaseId(
        @Param("purchaseId") Long purchaseId
    );
}
```

The query selects `p.reference`, so each result element is a `String`, not a `Purchase`. Filtering by identifier guarantees at most one matching entity in this model.

Two things must align:

```text
What does SELECT pick?           -> p.reference
What does the repository expect? -> Optional<String>
```

Merely changing the return type while still selecting `p` does not turn an entity query into a single-property query.

### 3.3. The Descriptive Name Before `By` Is Not a SELECT Clause

There is no general rule in Commons that:

```java
List<String> findReferenceByStatus(PurchaseStatus status);
```

will automatically select the `reference` property simply because the word `Reference` appears in the name. The subject description is not an arbitrary column-selection language.

If you want a property scalar, use a mechanism supported by the module, such as a query explicitly declaring the selection expression, field projection configuration, or an appropriate projection. Do not conclude the store will pick the right field merely because the method name looks descriptive of the data.

## 4. Aggregate Values: Right Cardinality and Right Numeric Type

JPA sum example:

```java
import java.math.BigDecimal;
import java.util.Optional;

@Query("""
    select sum(p.total)
    from Purchase p
    where p.status = :status and p.currency = :currency
    """)
Optional<BigDecimal> sumTotalByStatusAndCurrency(
    @Param("status") PurchaseStatus status,
    @Param("currency") String currency
);
```

This method snippet is assumed to reside in a JPA repository for `Purchase`, using the `@Query` and `@Param` imports from earlier. Text blocks require a compatible Java level.

### 4.1. Numeric Type Is Determined by the Query Expression

In JPQL, several typical rules are:

| Expression | Typical JPQL result type |
| --- | --- |
| `count(p)` | `Long` |
| `sum(p.total)` where `total` is `BigDecimal` | `BigDecimal` |
| `avg` over numeric values | `Double` |
| `min` or `max` on a valid property | Type of the selected property |

This table reflects JPQL semantics. Native SQL queries, document store aggregations, and other APIs may return different numeric types depending on the database, driver, and mapping mechanism.

Do not cast every numeric result to `Long`, and do not assume `SUM` always has the exact same type as every input numeric property type. For example, summing an integer property does not necessarily preserve that smaller integer type.

If type conversion is needed, verify value ranges, precision, and rounding rules. Replacing `BigDecimal` with `double` just to make casting easier can alter the monetary contract.

### 4.2. `COUNT` Equal to 0 Differs from `SUM` Equal to `null`

For an aggregate without `GROUP BY`:

- `COUNT` over a set with no matching data yields `0`.
- `SUM`, `AVG`, `MIN`, and `MAX` can yield `null` when there are no matching input values.
- `null` property values do not participate in aggregate calculations under standard JPQL semantics.

Therefore, `Optional<BigDecimal>` is a way to express that the sum may have no value in the JPA example above. A primitive type cannot represent `null`; do not use a primitive for an expression that can return `null` without explicitly handling that case.

### 4.3. Do Not Equate Missing Data with 0 by Default

The application can choose:

```java
BigDecimal total = repository
    .sumTotalByStatusAndCurrency(PurchaseStatus.PAID, "VND")
    .orElse(BigDecimal.ZERO);
```

This approach fits when business logic wants to represent the sum of an empty set as `0`. It also removes the ability to distinguish certain cases where no aggregate value exists.

For instance, "no transactions exist" and "transactions exist but all `total` values are null" can both lead to a `null` aggregate. If distinguishing them is necessary, also retrieve the record count or non-null value count, rather than looking solely at the `SUM` result.

Fallback values can be handled directly in the query if the store supports it. Even then, ensure the fallback expression's type is compatible with the result type, especially for monetary values and native queries.

## 5. Interface Projections: A Named View for Read Data

Suppose a screen only needs the reference code and amount:

```java
import java.math.BigDecimal;

interface PurchaseAmounts {
    String getReference();
    BigDecimal getTotal();
}
```

JPA example with explicit aliases:

```java
@Query("""
    select p.reference as reference, p.total as total
    from Purchase p
    where p.status = :status
    """)
List<PurchaseAmounts> findAmountsByStatus(
    @Param("status") PurchaseStatus status
);
```

The aliases correspond to the projection's property names:

```text
reference -> getReference()
total     -> getTotal()
```

This is a way to return a row of multiple named values, instead of returning the full entity or making callers remember indices in an array.

### 5.1. Closed Projection

An interface whose accessors correspond to properties of the domain type can be a closed projection:

```java
interface PurchaseSummary {
    Long getId();
    String getReference();
    BigDecimal getTotal();
}
```

Illustrative derived query declaration:

```java
List<PurchaseSummary> findByStatus(PurchaseStatus status);
```

When supported by the module, closed projection metadata can help optimize which data is selected. However, do not treat this as a guarantee that every query reads only the exact columns visible on the interface.

Explicitly declared queries, nested projections, relationships, and store implementations all affect whether entities or extra data are loaded. With nested projections in some query paths, a relationship may be joined or materialized more broadly than someone reading the interface might imagine.

### 5.2. Open Projection

A projection with an accessor computed via an expression, such as SpEL in Spring Data's projection mechanism, is no longer simply a list of properties to select.

Conceptual example:

```java
@Value("#{target.reference + ' / ' + target.currency}")
String getLabel();
```

This is an accessor inside a projection using `org.springframework.beans.factory.annotation.Value`, not a standalone repository method. The expression requires data from the target, so it does not share the same query-optimization assumptions as a closed projection.

Do not assume that an interface with only a `getLabel()` accessor means the store only needs to read a single field. Computing at the projection level also differs from selecting an expression already computed by the database directly in the query.

### 5.3. A Projection Does Not Guarantee No Entity Exists Internally

The caller receiving an interface projection does not mean the implementation never created or used an entity. A projection can be built from a value tuple, or wrap another target, depending on the query and store.

Distinguish between:

```text
The public data type returned to the caller
and
The data loaded, mapped, or managed internally
```

If the goal is to reduce loaded data, inspect the actual query and how the module handles projections. Looking only at the return type is insufficient to conclude column counts, query counts, or the managed state of internal data.

## 6. DTO Projections: Representing Results with a Dedicated Data Type

A DTO is useful when you want a concrete data contract with a constructor and without coupling callers to the entity.

Record example using Java 17 or higher:

```java
package com.example.reporting;

import java.math.BigDecimal;

public record PurchaseRow(
    Long id,
    String reference,
    BigDecimal total
) {
}
```

With JPA, an explicit constructor expression can be used:

```java
@Query("""
    select new com.example.reporting.PurchaseRow(
        p.id, p.reference, p.total
    )
    from Purchase p
    where p.status = :status
    """)
List<PurchaseRow> findRowsByStatus(
    @Param("status") PurchaseStatus status
);
```

The example assumes the repository has imported `com.example.reporting.PurchaseRow`, `java.util.List`, and the query annotations. JPQL requires the fully qualified class name in a constructor expression; argument order and types must match the constructor.

### 6.1. Constructor Expressions Differ from Interface Projection Aliases

In the earlier interface example, the query used:

```text
p.reference as reference
p.total as total
```

to name the values for accessors. In a JPQL constructor expression, data is passed positionally as constructor arguments:

```text
new PurchaseRow(p.id, p.reference, p.total)
```

Do not copy aliases like `as reference` or `as total` inside the constructor expression argument list as a general rule. The two mechanisms map differently.

Some modules and versions may support DTO projections from derived queries or query rewriting. This lesson uses an explicit constructor expression to make the selection clear; do not assume every store performs the same rewrite automatically.

### 6.2. DTOs Do Not Inherently Have an Entity Lifecycle

`PurchaseRow` is not a renamed `Purchase`. It does not become a managed entity merely because it has an `id` component.

Practical consequences:

- With a mutable DTO, changing data does not mean changes are automatically written to the store.
- A repository `save` for entity `Purchase` does not accept an arbitrary DTO as a substitute.
- Entity callbacks or auditing do not run just because a report row was created.
- If the DTO needs data the query does not supply or the constructor cannot accept, mapping can fail.

A DTO can still contain an entity if the query itself selects and passes the entity into the constructor. Therefore, to obtain a result composed purely of read values, check both the DTO structure and the query selection expressions, not just annotations on the DTO class.

## 7. Dynamic Projections: Choosing the Result Shape Per Call

Where supported by the module, a repository can declare:

```java
<T> List<T> findByStatus(PurchaseStatus status, Class<T> type);
```

The caller chooses the data shape:

```java
List<PurchaseSummary> summaries = repository.findByStatus(
    PurchaseStatus.PAID,
    PurchaseSummary.class
);

List<Purchase> entities = repository.findByStatus(
    PurchaseStatus.PAID,
    Purchase.class
);
```

This is the same condition shape with two requested element types. Passing `Purchase.class` can request entity results; passing a valid projection requests the corresponding projection shape.

`Class<T>` is recognized as a dynamic projection parameter when it meets Spring Data's metadata rules. It is not treated by default as a value to bind into a query predicate. Conversely, not every `Class` parameter appearing in any method serves a projection role.

Dynamic projection does not mean the caller can pass any unrelated class and the framework will figure out how to construct it. Constructors, accessors, properties, and the query must still align with the store's mechanism.

In particular, passing `String.class` is not a property-selection language: the framework cannot know whether the caller wants `reference`, `currency`, or another string solely from the `String` class.

## 8. Grouped Reports: Each Result Row Is Not an Entity

An aggregated report by status can return rows that do not correspond one-to-one with `Purchase`.

Projection:

```java
interface PurchaseStatusReport {
    PurchaseStatus getStatus();
    Long getPurchaseCount();
    BigDecimal getGrossTotal();
}
```

JPA query:

```java
@Query("""
    select p.status as status,
           count(p) as purchaseCount,
           sum(p.total) as grossTotal
    from Purchase p
    where p.currency = :currency
    group by p.status
    """)
List<PurchaseStatusReport> summarizeByStatus(
    @Param("currency") String currency
);
```

Each row represents **one status group** in the selected currency. There is no need to assign a synthetic entity identifier to a report row just to return it through a repository.

### 8.1. `COUNT` per Group Differs from Total Number of Groups

`count(p)` in a report row counts the number of `Purchase` instances in that group. It does not count the number of report rows.

If the result has two groups `NEW` and `PAID`, the total number of report rows is two, even if the groups contain thousands of transactions.

When paginating a grouped report, total-element metadata needs to refer to the number of matching groups. A count query counting all transactions can produce wrong metadata for the report page. Do not assume the framework always generates a correct count query automatically for every complex grouped query.

### 8.2. `GROUP BY` Can Change the Row Count

An ungrouped aggregate without `GROUP BY`, such as `count(p)`, produces one value, even when that value is `0`.

With `GROUP BY`, each group with data produces one row. If there is no matching data, there may be zero groups, resulting in an empty report collection. There is no rule that automatically generates a `count = 0` row for every status enum value.

If a screen must display all statuses even with no transactions, design the query or an appropriate data-enrichment step. The projection type does not create missing groups on its own.

### 8.3. `COUNT` of Entity vs. `COUNT` of Property Are Not Identical

In JPQL, `count(p)` counts matching entities; `count(p.total)` counts only non-null `total` values.

A group with three transactions where only two have a `total` will yield different numbers for those two counts. Aliases and accessor names should accurately describe the type of count being returned, such as `purchaseCount` versus `totalValueCount`.

## 9. Result Cardinality and Nullability Are Separate Contracts

| Declared type | When no results exist | When multiple results exist |
| --- | --- | --- |
| `T` for single result | Depends on nullability contract and repository mechanism | Usually throws an error if exceeding the allowed count |
| `Optional<T>` | `Optional.empty()` | Usually throws an error if exceeding the allowed count |
| `List<T>` | Empty collection per repository collection contract | Contains the result elements |
| Primitive such as `long` | Requires a query producing a valid value, such as count `0` | Not used to represent multiple rows |

This table does not replace query semantics. A query selecting `SUM` may have one row whose value is `null`; a query selecting a property may have zero rows; a grouped query may have multiple rows.

### 9.1. `Optional` Does Not Mask Too-Many-Rows Errors

If a scalar or projection query can return multiple rows, changing the return type to `Optional` does not make it automatically pick the first row.

If multiple results are needed, use a supported collection or multi-element wrapper. If strictly the first result is genuinely needed, express a limit and ordering through an appropriate mechanism, or ensure the condition is unique in the data.

Do not rely on multiple records happening to share the same scalar value to treat a query as unique. Explicitly design the query and data constraints to fit a single-result contract.

### 9.2. No Row and a `null` Value Can Collapse Together

For a query fetching `reference` by identifier:

```text
No matching Purchase exists            -> no reference
Purchase exists, but reference is null -> also no reference value
```

An `Optional<String>` result may not retain enough information to distinguish these two cases.

If distinguishing them is necessary, also select the non-null identifier alongside the nullable value in a projection or DTO. Then the caller can preserve the fact that the row actually exists, even if one property of the row has no value yet.

### 9.3. A Non-Null Collection Does Not Make Every Property Non-Null

A repository returning an empty `List<PurchaseAmounts>` when no data exists does not mean `getTotal()` on each element is always non-`null`.

Similarly, a non-null collection and each selected value being non-null are two different contracts. Use boxed types or appropriate nullable wrappers for data that can be missing, and clarify the nullability of accessors and DTO constructors.

Nullability annotation conventions depend on the version and package configuration. Do not conclude every method returning `T` is permitted to return `null` just because it does not use `Optional`.

## 10. `Object[]`, Tuples, and `Map`: Raw Results Need Clear Contracts

Some queries and store adapters can return multiple values as arrays, tuples, or maps. This is not a uniform default multi-column result type applying identically across every Commons module.

Details to determine include:

| Result form | What the caller must know |
| --- | --- |
| `Object[]` | Order of each expression and actual runtime type at each position |
| Tuple | Tuple API, aliases, and provider support |
| Map | Key naming rules, aliases, and value types returned by the adapter |

For example, reordering selected expressions in a query can silently break code reading `row[0]` semantically even though the code still compiles. Native queries may also return numeric types different from what a direct cast expects.

When results are consumed steadily by multiple callers, named interface projections or DTOs usually express the contract more clearly. If using raw results for flexible reports, still document aliases, numeric types, nullability, and order; do not push mapping responsibility to callers while losing that contract.

## 11. Affected Row Counts and `void` Are Not Regular `SELECT` Queries

Non-entity results can also come from data-modifying operations.

JPA-specific example:

```java
@Modifying
@Query("""
    update Purchase p
    set p.status = :nextStatus
    where p.status = :previousStatus
    """)
int changeStatus(
    @Param("previousStatus") PurchaseStatus previousStatus,
    @Param("nextStatus") PurchaseStatus nextStatus
);
```

This snippet uses `org.springframework.data.jpa.repository.Modifying` and JPA query annotations. The operation must run inside an appropriate transaction, typically arranged at the service or corresponding transaction configuration.

The `int` value represents the affected count per the update API's contract, not a scalar selected from a `SELECT`, nor a list of entities whose status changed.

JPA bulk updates have different semantics from loading each entity and calling a setter. Entity state already in the persistence context and per-entity lifecycle callbacks/auditing must be considered separately; a returned number does not prove those mechanisms ran as they would for single-entity operations.

A `void` method can be appropriate when an operation allows discarding the result. It does not turn a multi-column read query into a valid operation merely by hiding the return type. Choose the exact operation type, annotations, and contract supported by the module.

## 12. Combining with Collections, Pagination, and Streams

After choosing the element type, choose the wrapper based on data-access needs:

| Need | Result shape to consider |
| --- | --- |
| One aggregated value | Scalar or wrapper depending on nullability |
| At most one read row | `Optional<Projection>` or `Optional<DTO>` |
| List of read data | `List<Projection>` or `List<DTO>` |
| Page with total element count | `Page<Projection>` or `Page<DTO>` |
| Only need to know if a next chunk exists | `Slice` within the store's supported scope |
| Stream-based processing | Stream/reactive type supported by the store |

A projection query returning `Page` still needs accurate pagination metadata. An extra count query may be required, though not every call must execute exactly two queries; the infrastructure can infer totals in valid cases.

A small projection does not make `List` paginate automatically. Conversely, switching to a stream does not make a query resource-free: a stream tied to store resources may require a transaction and must be closed according to its lifecycle.

With reactive repositories, use wrappers and result types supported by the reactive module. Do not wrap a synchronous API arbitrarily and treat it as reactive store capability, nor assume all combinations like `Page`, projections, and publishers are supported identically.

## 13. Practice Dataset to Distinguish Cases

Suppose the data contains:

| `id` | `reference` | `customerId` | `status` | `total` | `currency` |
| --- | --- | --- | --- | --- | --- |
| 1 | `P-001` | 7 | `PAID` | 100.00 | `VND` |
| 2 | `P-002` | 8 | `PAID` | 250.00 | `VND` |
| 3 | `P-003` | 7 | `NEW` | `null` | `VND` |
| 4 | `P-004` | 7 | `PAID` | 9.00 | `USD` |

Monetary amounts follow the model's decimal type. When creating data in Java, decimal strings such as `new BigDecimal("100.00")` can be used to express the intended values.

### 13.1. Scalars and Existence

| Call | Result to verify |
| --- | --- |
| `countByStatus(PAID)` | `3` |
| `existsByCustomerIdAndStatus(7L, CANCELLED)` | `false` |
| `findReferenceByPurchaseId(1L)` | Present with value `P-001` |
| `findReferenceByPurchaseId(999L)` | Empty |

In the table, `PAID` and `CANCELLED` are shorthand for the corresponding `PurchaseStatus` enum constants.

### 13.2. Total Amount and Missing Values

| Sum criteria | SUM query result |
| --- | --- |
| `PAID`, `VND` | 350.00 |
| `PAID`, `USD` | 9.00 |
| `NEW`, `VND` | `null` because there are no non-null total values |
| `CANCELLED`, `VND` | `null` because there is no matching data |

With a return type of `Optional<BigDecimal>`, the last two rows can both be represented by `Optional.empty()`. If business logic needs to distinguish them, a single SUM result is insufficient.

Do not add 350.00 VND and 9.00 USD just because both are `BigDecimal`. The query must enforce currency scope, or use a specifically designed conversion rule.

### 13.3. Report Projection

`summarizeByStatus("VND")` has two groups:

| `status` | `purchaseCount` | `grossTotal` |
| --- | --- | --- |
| `NEW` | 1 | `null` |
| `PAID` | 2 | 350.00 |

There is no automatic `CANCELLED` group with count zero. In the `NEW` group, `count(p)` is 1 whereas `count(p.total)` will be 0.

The tables above describe expected result sets and do not guarantee order when the query lacks `ORDER BY`. This is a practical design scenario, not the output of a test suite executed inside this lesson.

## 14. Diagnosing Errors by Result Contract

When a method returning a scalar or projection fails, inspect both the query and the return type instead of blindly swapping Java types until the error disappears.

| Symptom | What to verify |
| --- | --- |
| Query selects entity yet method expects `String` | Does the SELECT expression actually pick the scalar property? |
| Projection accessor lacks expected value | Alias names, property names, and how the module builds projections |
| Cannot instantiate DTO | Class name, constructor, argument order, and types |
| Cannot convert numeric type | Actual aggregate/native result type vs. declared type |
| Primitive receives no result | Can the expression return null? |
| Multiple-result error on a single method | Criteria, GROUP BY, uniqueness, and limit |
| Page reports wrong total | Is the count query counting entities, distinct values, or groups? |
| Small projection yet store access remains heavy | Actual query, nested projections, and data-loading strategy |

A useful reading sequence:

1. Identify the exact expressions selected by the query.
2. Identify how many rows exist and how many values each row holds.
3. Identify the runtime type and nullability of each value.
4. Match against the declared scalar, accessor, or constructor.
5. Match against the single/multi-result wrapper and the store module's rules.

If using native queries, verify aliases and types returned by the driver/provider. Do not use JPQL type rules as proof that a native value is guaranteed to have the same Java class.

## 15. Choosing a Contract by Purpose

| Purpose | Typically suitable choice |
| --- | --- |
| Only need count | Count query returning numeric scalar |
| Only need to know if data exists | Exists query returning boolean |
| Only need one property | Query explicitly selecting a scalar |
| List screen with a few fields | Closed projection or DTO per store capabilities |
| Read result needing a stable structure | DTO with an appropriate constructor |
| Report with multiple aggregates and group keys | Projection/DTO naming each value |
| Need to work with entity state and lifecycle | Return entity within appropriate business scope and store |

Do not pick a projection solely because it looks lighter in the signature and assume performance goals are met. Likewise, do not load entities just to obtain a count if the store supports an appropriate aggregate query.

For complex queries, a declared query or custom repository fragment may be needed. Abstractions like Query by Example help express certain criteria within supported limits, but do not provide a general-purpose SELECT or GROUP BY language for every store.

## 16. Self-Check Questions

1. How does `List<String>` differ from `Optional<String>` in cardinality, and what must the query select to yield a string scalar?
2. Why does `findReferenceByStatus` not automatically guarantee selecting the `reference` property across every Commons module?
3. In JPQL, how does `COUNT` over an empty set differ from `SUM` over a set with no input values?
4. When does `Optional<BigDecimal>` lose the ability to distinguish two business situations?
5. How do interface projection aliases differ from DTO constructor arguments?
6. Why does an interface projection not prove that an entity was never loaded?
7. How does the transaction count within a group differ from the report row count when paginating?
8. What must be re-verified when migrating a query from JPQL to native SQL or to another store?

A clear result contract must connect the **selected data expression**, the **type of a single element**, the **result cardinality**, and **missing-value handling**. When these four parts align, repositories can serve scalars, projections, and reports without returning entities for every read need.
