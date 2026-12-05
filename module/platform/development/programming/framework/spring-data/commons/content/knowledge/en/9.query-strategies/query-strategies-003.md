# Derived Queries, Annotated Queries, and Named Queries

A repository method such as `findByStatus(...)` only describes the operation the application wants to perform. To execute it, Spring Data still has to determine where the query comes from, how to bind parameters, and hand execution off to the underlying data store. In the **Query Strategies** chapter of **SPRING_DATA_COMMONS**, this lesson distinguishes the three ways of supplying a query: deriving from the method name, declaring via an annotation, and declaring under a name for the repository to look up.

The goal is to choose the right way to express a query, understand what happens when a declared query is missing, and avoid mistakenly applying JPA-specific capabilities to all Spring Data modules. The examples also connect queries with pagination, sorting, and preserving the repository contract.

## 1. Distinguishing Shared Abstractions from Store-Specific Capabilities

Spring Data Commons provides shared abstractions such as `Repository`, query method metadata, parameters, `Pageable`, `Sort`, and `QueryLookupStrategy`. The module integrating with a specific data store decides the query language, which annotations are understood, and which lookup strategies are supported.

| Query Supply Approach | Source Describing Conditions | Strengths | Limits to Remember |
| --- | --- | --- | --- |
| Derived query | Method name and parameters | Concise for simple filters, tied directly to model properties | Long names when conditions grow complex; actual operators depend on the module |
| Annotated query | Metadata directly on the method, such as the current module's `@Query` | Method signature and query content appear together | Syntax, binding capabilities, pagination, and write queries depend on the module |
| Named query | Query declared under a name and looked up by that name | Reuses or manages queries in a separate location | Must keep declaration names and lookup conventions aligned; not all stores support the same mechanism |

There is no single `@Query` annotation in Commons that works interchangeably across all data stores. For instance, `org.springframework.data.jpa.repository.Query` belongs to Spring Data JPA; an annotation with the same short name in another module does not share the same semantics just because the name matches.

Similarly, `@NamedQuery` is a JPA mechanism, not a universal repository annotation in Spring Data Commons. The JPQL, `@NamedQuery`, and `@EnableJpaRepositories` examples below are all marked as **Spring Data JPA examples**. When using another module, check that module's own capabilities and conventions.

> Moving an interface to a different store module does not automatically convert JPQL strings, SQL, physical field names, or named query mechanisms. The abstraction may look the same while the query semantics remain different.

## 2. How Is a Repository Method Resolved?

You can picture the workflow for a query method as follows:

```text
Query method on the repository
                |
                v
Module's query lookup strategy
                |
                +--> Look up declaration: annotation / named query / supported source
                |
                +--> Parse method name, if permitted by the strategy
                |
                v
Bind condition parameters and handle Pageable / Sort
                |
                v
Execute via the specific storage technology
                |
                v
Convert results to the method's return type
```

This is a conceptual model, not a guarantee that every step happens only at method invocation time. Query resolution and validation are typically tied to repository initialization; when an error is detected also depends on bootstrap mode, the module, and the provider.

You also need to distinguish **query methods** from methods that already have implementations from the base repository or a repository fragment. For example, when extending `CrudRepository`, `findById(ID)` is a built-in operation with identifier semantics, and should not be treated as an arbitrary name to re-derive conditions from.

## 3. Running Model Throughout the Lesson

Suppose an application needs to read orders with the following Java properties:

| Property | Java Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Order identifier |
| `customerEmail` | `String` | Customer email |
| `status` | `OrderStatus` | Business status |
| `createdAt` | `Instant` | Creation timestamp |
| `total` | `BigDecimal` | Total amount |

```java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

In the JPA examples, the domain class is named `PurchaseOrder`, the entity is also named `PurchaseOrder`, and the physical table is `purchase_orders`. Example mapping, omitting constructors and accessors:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.Instant;

@Entity(name = "PurchaseOrder")
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "customer_email")
    private String customerEmail;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Column(name = "created_at")
    private Instant createdAt;

    private BigDecimal total;

    // Add a no-arg constructor as required by JPA and the accessors.
}
```

Three layers of names must be kept separate:

- Java property names, such as `createdAt`, used when deriving from method names and passing `Sort` by property.
- Entity names and entity property names, such as `PurchaseOrder` and `o.createdAt`, used in JPQL.
- Table and column names, such as `purchase_orders` and `created_at`, used in native SQL.

This is the foundation for reading the subsequent examples accurately; they are alternative declaration options for illustration, not a requirement to place every option in a single repository.

## 4. Derived Queries: Using the Method Name as the Description

### 4.1. Simple Filter Example

Spring Data JPA example using Commons' `Repository` interface:

```java
import java.time.Instant;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    Page<PurchaseOrder> findByStatusAndCreatedAtGreaterThanEqual(
            OrderStatus status,
            Instant since,
            Pageable pageable);
}
```

Meaning of the method name:

| Component | How to Read It |
| --- | --- |
| `find` | Perform a read query |
| `By` | Begins the criteria section |
| `Status` | Compares the `status` property with the corresponding parameter |
| `And` | Combines two conditions with AND |
| `CreatedAtGreaterThanEqual` | Compares `createdAt >= since` |

`Pageable` is a special parameter controlling pagination and sorting; it is not a third value in the filter expression. Regular condition parameters must match the order and count of arguments required by the operators in the method name.

Invocation example:

```java
import java.time.Instant;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Sort sort = Sort.by(Sort.Direction.DESC, "createdAt")
        .and(Sort.by(Sort.Direction.DESC, "id"));
Pageable pageable = PageRequest.of(0, 20, sort);

Page<PurchaseOrder> page = repository
        .findByStatusAndCreatedAtGreaterThanEqual(
                OrderStatus.PAID,
                Instant.parse("2026-01-01T00:00:00Z"),
                pageable);
```

Page indices start at `0`. The secondary sort field `id` makes ordering more deterministic when multiple orders share the same `createdAt`; it does not create a data snapshot. When data changes between page reads, offset-based pagination can still shift.

### 4.2. Common Method Names

The examples below illustrate usage with Spring Data JPA and the properties listed earlier:

```java
List<PurchaseOrder> findByCustomerEmailIgnoreCase(String email);

boolean existsByStatus(OrderStatus status);

long countByStatus(OrderStatus status);

List<PurchaseOrder> findTop5ByStatusOrderByCreatedAtDescIdDesc(
        OrderStatus status);
```

- `IgnoreCase` requests case-insensitive comparison on a string property; exact SQL details, collation, and index usability must be checked against the actual data store.
- `existsBy...` expresses an existence check, sparing callers from loading a list just to call `isEmpty()`.
- `countBy...` expresses a counting operation, rather than loading entities and counting in memory.
- `Top5` limits results; `OrderByCreatedAtDescIdDesc` declares static ordering in the name.

Do not conclude from these examples that every module supports every keyword. Even if the parser recognizes a method name, the store module must still be able to execute the corresponding operator.

### 4.3. Limits of Naming Conventions

Method names reflect property structure, not free-form business prose. With derived queries, renaming `createdAt` to `submittedAt` requires updating methods referencing that property. The Java compiler may still compile the old interface because the method name is a valid Java identifier; the error surfaces when the framework parses it.

A long name is not an error in itself, but the following requirements are usually signs that you should choose a declared query or another suitable query abstraction:

- Multiple AND/OR groups needing explicit parentheses.
- Joins, aggregations, subqueries, or expressions not clearly expressible in a name.
- Many optional filters causing a combinatorial explosion of method names.
- Readers having to decode an overly long name to understand business rules.

With Spring Data's standard parser, an expression like `AOrBAndC` is grouped by OR parts, with AND conditions inside each part: `A OR (B AND C)`. Method names do not provide arbitrary parentheses to ask for `(A OR B) AND C`. When condition grouping matters, a query with an explicit expression is easier to verify.

A large set of dynamic filters also does not automatically mean writing one gigantic `@Query`. Depending on the module, you may need a repository fragment, Query by Example, Specification, or another query-building API. These are extension avenues, not uniformly available features across every repository.

## 5. Annotated Queries: Placing Query Content Next to the Method

### 5.1. JPQL Example in Spring Data JPA

When conditions need to be expressed directly, you can use the JPA module's `@Query` annotation:

```java
import java.time.Instant;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    @Query(
        value = """
            select o
            from PurchaseOrder o
            where o.status = :status
              and o.createdAt >= :since
            """,
        countQuery = """
            select count(o)
            from PurchaseOrder o
            where o.status = :status
              and o.createdAt >= :since
            """
    )
    Page<PurchaseOrder> searchOrders(
            @Param("status") OrderStatus status,
            @Param("since") Instant since,
            Pageable pageable);
}
```

Here, the name `searchOrders` does not need to encode filter conditions. The condition description lives inside `@Query`; the method name can state its business role more concisely.

`PurchaseOrder` is the entity name, and `createdAt` is the entity property name. This is JPQL, not a SQL query reading the `purchase_orders` table directly.

`@Param("status")` and `@Param("since")` link Java parameters to named placeholders in the query. Writing this explicitly frees readers from depending on whether the build preserves Java parameter names. Parameter name inference may be available depending on configuration, but there is no need to rely on it in this example.

`countQuery` is written explicitly to show total record counting for `Page`. For a simple query, Spring Data JPA can derive a count query; that capability is not guaranteed for every join, `distinct`, grouping, or native SQL query.

### 5.2. Do Not Confuse Declared Queries with String Concatenation

User-supplied values must go through parameter binding. Never concatenate an email, status, or search string directly into the query text.

```java
@Query("""
    select o
    from PurchaseOrder o
    where o.customerEmail = :email
    """)
List<PurchaseOrder> findForEmail(@Param("email") String email);
```

Binding passes a value according to the query mechanism. It does not mean the caller can pass a table name, column name, or arbitrary `order by` fragment into a value placeholder. For user-selected sorting, the application layer should map valid choices onto allowed property names and then construct a `Sort`.

### 5.3. Native SQL Is a JPA-Module-Specific Option

Minimal example, returning a list without pagination:

```java
@Query(
    value = """
        select o.*
        from purchase_orders o
        where o.status = :status
        """,
    nativeQuery = true
)
List<PurchaseOrder> findUsingSql(@Param("status") String status);
```

This example assumes the `status` column stores the exact enum name as a string and that entity mapping matches the SQL result. SQL uses physical table and column names, whereas JPQL uses the entity model. Choosing native SQL means accounting for database dialect syntax, data types, and result mapping.

Support for pagination, dynamic sorting, and count-query derivation for native SQL depends on query parsing capabilities, module version, and the shape of the SQL statement. Do not flip a JPQL example to `nativeQuery = true` and assume every behavior remains identical.

Nor does the annotation automatically turn a read query into a write query. For instance, bulk updates or deletes in Spring Data JPA have separate requirements around `@Modifying`, transactions, and persistence context state. That is a different kind of operation from the read examples in this lesson.

## 6. Named Queries: Declare Once and Look Up by Name

### 6.1. Declaring via the JPA Mechanism

A named query is an identified query, not merely a Java method with a readable name. The Spring Data JPA example uses Jakarta Persistence's `@NamedQuery`.

Place the following annotation on the `PurchaseOrder` class from the model; keep the existing fields and mappings intact:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.NamedQuery;
import jakarta.persistence.Table;

@Entity(name = "PurchaseOrder")
@Table(name = "purchase_orders")
@NamedQuery(
    name = "PurchaseOrder.findForReview",
    query = """
        select o
        from PurchaseOrder o
        where o.status = :status
          and o.total >= :minTotal
        order by o.createdAt desc, o.id desc
        """
)
public class PurchaseOrder {
    // Keep the fields, mappings, constructors, and accessors from the model above.
}
```

This is JPQL. If declaring a named native query, you must use the corresponding JPA mechanism and handle the separate SQL mapping requirements.

Repository:

```java
import java.math.BigDecimal;
import java.util.List;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    List<PurchaseOrder> findForReview(
            @Param("status") OrderStatus status,
            @Param("minTotal") BigDecimal minTotal);
}
```

Under Spring Data JPA's standard lookup convention, the name searched for is:

```text
<Simple domain class name>.<Repository method name>

PurchaseOrder.findForReview
```

In this example, the domain class and entity share the same name, making correspondence straightforward. Do not replace the domain class name with the SQL table name in the lookup identifier. If using a custom entity name different from the class name, also distinguish the named-query naming convention from the entity name appearing in JPQL.

Spring Data JPA also lets you specify the query name explicitly via the module's annotation:

```java
import org.springframework.data.jpa.repository.Query;

@Query(name = "PurchaseOrder.findForReview")
List<PurchaseOrder> findForReview(
        @Param("status") OrderStatus status,
        @Param("minTotal") BigDecimal minTotal);
```

Here, `name` points to an existing declaration. It does not create query content in place of the `@NamedQuery` declaration.

### 6.2. Declaration Placement and Reuse Scope

In JPA, a named query can be declared via an annotation on the entity or via XML mappings loaded by the persistence unit. That is a JPA mechanism; other named-query sources supported by a given Spring Data module must be checked per module.

The benefit of naming is being able to reference the same declaration from multiple places through supported mechanisms. However, the name string and placeholders still form a contract to maintain:

- Renaming the method can change the convention-based lookup name.
- Renaming the declaration requires updating explicit references.
- Changing conditions or parameter types requires updating all affected callers.
- JPA named queries are scoped to the persistence unit, so do not treat that name as private and local to a single repository interface.

Separating queries from the repository helps organize declarations, though readers must navigate to the declaration site to see the full behavior. For a query used by only one method, placing `@Query` right on the method is often easier to follow.

### 6.3. Avoid Putting the Same Query in Two Places

In Spring Data JPA, a query string declared directly with `@Query` on a method takes precedence over a corresponding named query. Therefore, if you add `@Query` while keeping a named query for the same purpose, editing the named query may not change the method's behavior as a maintainer might assume.

This is a rule of the JPA module, not a universal precedence order across all data stores. A method should have one clear source describing its conditions; only keep multiple sources when there is a specific reason and tests for the expected behavior.

## 7. Query Lookup Strategy: Deciding Between Looking Up Declarations or Deriving from Names

Commons defines the options in `QueryLookupStrategy.Key`. The repository module determines their implementation and support.

| Strategy | Conceptual Behavior | When No Declared Query Is Found |
| --- | --- | --- |
| `CREATE` | Creates query from method name | Does not use the declaration lookup step as the query resolution source; the name must express the query |
| `USE_DECLARED_QUERY` | Uses only a query declared via a supported mechanism | Fails instead of falling back to derivation |
| `CREATE_IF_NOT_FOUND` | Looks up a declared query first; if absent, derives from the name | Attempts derivation; fails if the name cannot produce a valid query |

In Spring Data JPA, `CREATE_IF_NOT_FOUND` is the default when nothing else is configured. Do not take this to mean every module and every repository configuration behaves identically.

Configuration example for **Spring Data JPA**, with an illustrative application package:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.repository.query.QueryLookupStrategy;

@Configuration
@EnableJpaRepositories(
    basePackages = "com.example.orders.repository",
    queryLookupStrategy = QueryLookupStrategy.Key.CREATE_IF_NOT_FOUND
)
public class OrderRepositoryConfiguration {
}
```

This configuration only expresses the strategy for the repositories scanned here; the application still needs appropriate JPA infrastructure setup. If `USE_DECLARED_QUERY` is chosen, query methods within the configured scope must have appropriate declarations. Implementations already provided by the base repository or fragments do not turn into derived queries just because this setting is present.

### 7.1. Not Found Is Different from Found but Invalid

Consider two situations:

1. The expected named query is missing: `CREATE_IF_NOT_FOUND` can fall back to deriving from the method name.
2. A declared query exists, but its syntax, property, or binding is wrong: fallback must not be treated as a way to silently ignore a broken declaration and try a different query.

Fallback is a query-source selection policy, not a recovery mechanism for all query errors. Some errors are caught when building repositories or the entity manager; provider- or data-dependent errors only surface at execution time.

### 7.2. Fallback Can Mask a Missing Declaration

Suppose a named query is intended for the method:

```java
List<PurchaseOrder> findByStatus(OrderStatus status);
```

However, the named query `PurchaseOrder.findByStatus` was not loaded. With `CREATE_IF_NOT_FOUND`, the method can still run using the derived condition `status = ?`. If the intended named query also had another business filter, such as `total > 0`, the derived behavior does not match the intended behavior.

Conversely, `findForReview(status, minTotal)` in the named query example does not encode full conditions under the derivation grammar. When its corresponding declaration is missing, there is no reason to expect fallback to understand what "for review" means.

If a repository group requires every query to be explicitly declared, `USE_DECLARED_QUERY` helps catch missing declarations. This decision should consider every query method in the configuration scope rather than changing the strategy just to patch a single method.

## 8. Contracts That Do Not Change with Declaration Style

### 8.1. Parameters and Result Cardinality

Choosing derived query, `@Query`, or named query only determines the source of the query description. The return type still must match the result count and caller intent.

| Typical Return Type | Intent | What to Check |
| --- | --- | --- |
| `List<PurchaseOrder>` | Multiple results | Unbounded lists can load large volumes of data |
| `Optional<PurchaseOrder>` | Zero or one result | If data matches multiple rows, it does not silently pick the first row |
| `Page<PurchaseOrder>` | A page and total count metadata | May require an additional count query |
| `Slice<PurchaseOrder>` | A slice and whether a next slice exists | Does not provide a total count like `Page`; typically fetches an extra element to detect remaining data |
| `boolean` with existence query | Only need to know yes or no | Choose a query form supported by the module for this intent |

`Optional` does not enforce uniqueness in the database. If email must be unique per business rules, use an appropriate constraint or data design to guarantee it. When the real goal is to retrieve the latest order, express the limit and ordering explicitly, such as a derived query like `findFirstBy...OrderBy...` if supported by the module.

### 8.2. Pagination and Sorting

`Pageable` already holds both page information and `Sort`. Do not design a method that accepts both `Pageable` and a separate `Sort` parameter to control the same query.

For queries joining a one-to-many relationship, a single root entity can produce multiple intermediate rows. Therefore:

- Result size is not always identical to the root entity count under a naive count.
- The count query must count the right business unit being displayed.
- `distinct`, fetch joins, and pagination have specific interactions that must be evaluated per module and provider.

Converting a method from a derived query to a hand-written query must not drop filters from the count query or unintentionally alter page ordering.

### 8.3. Projections and Auditing Remain Separate Concerns

Replacing an entity with a projection changes the result shape the repository must map. With hand-written queries, make sure columns, aliases, or constructor expressions fit the projection type and the module's mapping mechanism; an annotation does not make every result compatible with every projection.

Auditing records metadata such as creator or creation timestamp when infrastructure and mappings are configured appropriately. It does not automatically add user, tenant, access-control, or soft-delete filters to every query. If such a filter is mandatory, express or configure it via a mechanism effective for the query type in use.

## 9. Choosing a Declaration Style by Scenario

| Scenario | Reasonable Starting Point | Reason |
| --- | --- | --- |
| Look up by email or status with few conditions | Derived query | Short name, directly readable |
| Conditions with logic grouping or joins needing clarity | Module query annotation | Query sits right next to the method contract |
| JPA system already managing queries by name in entities/XML | Named query | Fits existing declaration management |
| Multiple places need to reference one JPA declaration by name | Named query | Shared identifier for reference and maintenance |
| Dynamic filters with many optional combinations | Module-supported query builder API or fragment | Avoids method-name explosion and hard-to-maintain condition strings |
| Need database-specific syntax | Module's native query mechanism | Allows specialized expressions while managing store dependency |
| Repository group requires explicit query declarations | Consider `USE_DECLARED_QUERY` in the appropriate scope | Missing declarations must be detected, not silently derived into different behavior |

There is no basis for concluding that named queries are always faster than `@Query`, or that derived queries always generate worse queries than hand-written ones. Actual cost comes from the generated query, data, indexes, relation loading, round-trips, and the database engine's execution plan. Declaration style is a decision about expressing and managing queries; performance must be evaluated on the actual query.

## 10. Common Mistakes and How to Check Them

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Property not found in derived query | Typo or SQL column name used in method name | Compare against Java properties and actual property paths |
| `@Query` does not behave as expected | Imported annotation does not belong to the active module | Inspect full package imports and repository type |
| JPQL reports missing entity or property | Physical table/column names used in JPQL | Distinguish `PurchaseOrder.createdAt` from `purchase_orders.created_at` |
| Parameter is not bound | Placeholder and `@Param` name mismatch or missing argument | Match every placeholder against the method signature |
| Named query not found | Wrong name, wrong convention, or declaration not loaded by persistence unit | Check domain name, method name, and declaration source |
| Added named query but behavior did not change | Direct `@Query` takes precedence in JPA | Determine which query source is actually being used |
| Repository still runs despite missing named query | `CREATE_IF_NOT_FOUND` succeeded in deriving from name | Check lookup strategy and condition equivalence |
| `Page` has wrong total count | Count query missing filters or miscounting due to joins | Compare filters and counting unit with the data query |
| Single-result query fails | Actual data matches multiple rows | Review uniqueness or ordered limiting |

Isolating an issue should start from the method contract: which module is in use, which source provides the query, which parameters are bound, how many results are expected, and what the framework actually sends to the data store. Reading only the method name is not enough to diagnose a method that has a custom declaration.

## 11. Practice Exercises

### Exercise 1: Choosing an Expression Style

For each requirement, pick a starting point and explain why:

1. Find orders by `customerEmail`, case-insensitively.
2. Find orders with status `PAID`, total above a given threshold, and satisfying `(email = :email OR createdAt >= :since)`.
3. A JPA persistence unit already has the query `PurchaseOrder.findForReview`; it needs to be exposed through the repository.

Answer hints:

- Requirement 1 fits `findByCustomerEmailIgnoreCase`, after confirming comparison semantics and module support.
- Requirement 2 should express parentheses explicitly with a declared query or an appropriate criteria-building API. If using JPQL, `OrderStatus.PAID` can be passed as an enum parameter instead of string concatenation.
- Requirement 3 fits a convention-based named query or an explicit name reference. Keep the parameter contract of the existing declaration intact.

### Exercise 2: Predicting Lookup Strategy Outcomes

Assume a query method with no custom implementation and a module supporting all three strategies. Fill in the outcome for the following cases:

| Scenario | Predicted Outcome |
| --- | --- |
| `CREATE`, valid derivable method name | Creates query from name |
| `USE_DECLARED_QUERY`, no declaration | Fails during query resolution |
| `CREATE_IF_NOT_FOUND`, no declaration, valid name | Falls back to deriving from name |
| `CREATE_IF_NOT_FOUND`, found declaration with errors | Do not treat fallback as ignoring declaration errors |
| `CREATE_IF_NOT_FOUND`, missing declaration and unparseable name | Fails; framework cannot infer business intent from free-form names |

### Exercise 3: Identifying Behaviors to Test When Switching Declaration Style

Switch the derived method filtering by status and creation time in Section 4 to `@Query` in Section 5. When integrating into a JPA application, meaningful tests should prove that:

1. Orders with other statuses do not enter the results.
2. Orders with `createdAt` equal to `since` are included, while earlier ones are not.
3. Ordering by `createdAt`, then `id`, remains correct when multiple orders share the same timestamp.
4. `totalElements` reflects the same filters as the page content.
5. A page with no matching results returns empty content and appropriate metadata.

If the system chooses a named query to add a business filter, add a test case proving that extra filter actually takes effect. Checking only that the repository initializes successfully is not enough to catch a technically valid fallback that violates business intent.

## 12. Key Takeaways

- Derived queries express queries through method names; operator support still belongs to the specific store module.
- Annotated queries place query content near the method; use the right annotation and language for the module.
- Named queries use an identifier to look up a declaration; the name, parameters, and declaration source are part of the contract.
- `CREATE`, `USE_DECLARED_QUERY`, and `CREATE_IF_NOT_FOUND` govern how the query source is located, not auto-fixing a broken declaration.
- Pagination, sorting, cardinality, projections, and mandatory business filters must remain accurate when changing declaration styles.
- Commons provides the shared foundation; JPQL, JPA named queries, and native capabilities are details to evaluate per module and actual data store.
