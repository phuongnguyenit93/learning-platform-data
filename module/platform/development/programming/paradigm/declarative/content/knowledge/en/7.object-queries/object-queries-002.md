# JPQL: Entities, Attributes, and Query Result Semantics

JPQL (Jakarta Persistence Query Language) is a declarative query language that operates on **the object model mapped by Jakarta Persistence**. Instead of writing physical table and column names, authors write queries using entity names, persistent attributes, and relationships between entities. The persistence provider interprets JPQL, builds a plan, and translates it into statements suited to the database management system.

This means JPQL is not merely SQL written with a different syntax. Names in the query belong to the object model; the result type can be a managed entity, a scalar value, or a data projection object; and relationship navigation relies on mappings in the entity model. To understand a query properly, three questions must be answered:

1. **Which entities and attributes** in the persistence model is the query referencing?
2. Which objects are selected by the path expressions and joins?
3. Is the result an **entity**, a scalar value, or a projection structure?

This is the core of declarative thinking: the query describes the data to retrieve in terms of the domain model, while the provider is responsible for mapping that request down to the database.

## 1. JPQL Queries the Object Model, Not Table Names

Suppose an application has a customer entity:

~~~java
@Entity
@Table(name = "customer")
public class Customer {
    @Id
    private Long id;

    @Column(name = "customer_name")
    private String name;

    @Enumerated(EnumType.STRING)
    private CustomerStatus status;

    // getters, setters, constructors
}
~~~

The mapping states that the `Customer` class corresponds to the `customer` table, the `name` attribute corresponds to the `customer_name` column, and `status` is stored as declared. Yet JPQL uses the Java entity and attribute names:

~~~sql
SELECT c
FROM Customer c
WHERE c.status = :status
~~~

In the query:

- `Customer` is the entity name.
- `c` is an identification variable (alias) representing an entity in the query scope.
- `c.status` is a persistent attribute of the entity.
- `:status` is a named parameter bound to a value at execution time.

JPQL does not require the author to know the actual table named `customer` or the physical column named `customer_name`. The provider uses mapping metadata to generate the corresponding SQL.

### How Is the Entity Name Determined?

If no custom name is specified, the entity name defaults to the unqualified entity class name. A custom name can be set in the annotation:

~~~java
@Entity(name = "CustomerRecord")
@Table(name = "customer")
public class Customer {
    // persistent attributes
}
~~~

Then JPQL references `CustomerRecord`:

~~~sql
SELECT c
FROM CustomerRecord c
~~~

The entity name in JPQL is a logical name in the persistence model, not necessarily identical to the class name, table name, or view name in the database. When renaming an entity name, JPQL queries using the old name must be updated.

### Persistent Attributes and Field/Property Access

JPQL references attributes recognized by the persistence mapping. With field access, mapping annotations are typically placed on fields; with property access, they are typically placed on getters. The location of the `@Id` annotation usually determines the default access type unless the application explicitly declares `@Access`.

For example, if mappings are placed on getters:

~~~java
@Entity
public class Customer {
    private Long id;
    private String displayName;

    @Id
    public Long getId() {
        return id;
    }

    @Column(name = "customer_name")
    public String getDisplayName() {
        return displayName;
    }
}
~~~

JPQL uses `displayName`, not the column name `customer_name`. Java attributes that are not persistently mapped, such as a field annotated with `@Transient`, are not state fields that can be queried as stored data.

## 2. FROM, Aliases, and Entity Scope

A JPQL query typically begins with `FROM` to declare the entity source:

~~~sql
SELECT c
FROM Customer c
WHERE c.status = :status
~~~

`FROM Customer c` creates an identification variable named `c`. This alias is used in `SELECT`, `WHERE`, `ORDER BY`, `JOIN`, and other expressions. Alias names should be short yet clearly reflect their role.

Multiple independent sources can be declared:

~~~sql
SELECT c, o
FROM Customer c, Order o
WHERE o.customer = c
~~~

Two range variables are combined as a Cartesian product before the `WHERE` condition filters matching pairs. When a relationship is already mapped, an explicit join is usually easier to read and states intent more clearly:

~~~sql
SELECT c, o
FROM Customer c
JOIN c.orders o
~~~

JPQL typically queries an entity type polymorphically: entities of matching subclasses can also appear in the results, depending on the inheritance mapping. When restricting to a specific type is needed, type expressions such as `TYPE` or `TREAT` can be used depending on the capabilities and version of Jakarta Persistence in use.

## 3. Semantics of SELECT: Entity, Scalar, and Projection

A key aspect of JPQL is that the `SELECT` clause determines the result data type. The same entity source can produce several different result types.

### Selecting an Entity

~~~sql
SELECT c
FROM Customer c
WHERE c.status = :status
~~~

When selecting an entity, the results are `Customer` objects managed by the persistence context within the corresponding transaction/context scope. The provider is responsible for entity identity consistency within the persistence context: the same persistent identity referenced in the same context corresponds to the same managed instance.

This is useful when the application needs to read or update entities using dirty checking. However, querying entities can entail loading additional relationships if dictated by the mapping or access pattern; consider the fetch plan and the risk of N+1 queries.

Execution example using `EntityManager`:

~~~java
TypedQuery<Customer> query = entityManager.createQuery(
    "SELECT c FROM Customer c WHERE c.status = :status",
    Customer.class
);

query.setParameter("status", CustomerStatus.ACTIVE);
List<Customer> customers = query.getResultList();
~~~

### Selecting a Scalar Attribute

~~~sql
SELECT c.name
FROM Customer c
WHERE c.status = :status
~~~

The result consists of `String` values, not `Customer` entities. Scalar values such as `String`, `Long`, `BigDecimal`, enums, dates/times, or booleans can be selected depending on the attribute and expression type.

~~~java
TypedQuery<String> query = entityManager.createQuery(
    "SELECT c.name FROM Customer c WHERE c.status = :status",
    String.class
);
query.setParameter("status", CustomerStatus.ACTIVE);
List<String> names = query.getResultList();
~~~

Scalar results are not managed entities. Modifying a `String` in the list does not modify the `Customer` entity in the persistence context.

### Selecting Multiple Expressions

~~~sql
SELECT c.id, c.name
FROM Customer c
WHERE c.status = :status
~~~

When a JPQL query selects multiple expressions without using a constructor expression, each result row is typically represented as an `Object[]` matching the order of expressions in `SELECT`. The caller must know the position and type of each element.

~~~java
TypedQuery<Object[]> query = entityManager.createQuery(
    "SELECT c.id, c.name FROM Customer c WHERE c.status = :status",
    Object[].class
);

for (Object[] row : query.getResultList()) {
    Long id = (Long) row[0];
    String name = (String) row[1];
}
~~~

This approach can be useful for small queries, but it is error-prone when column order changes or types are not handled carefully. For results used broadly across an application, a DTO projection is usually clearer.

### Constructor Expressions for Creating DTOs

JPQL supports `SELECT NEW` expressions to invoke a class constructor:

~~~sql
SELECT NEW com.example.dto.CustomerSummary(c.id, c.name)
FROM Customer c
WHERE c.status = :status
ORDER BY c.name, c.id
~~~

The DTO must have a constructor matching the order and types of the expressions:

~~~java
public class CustomerSummary {
    private final Long id;
    private final String name;

    public CustomerSummary(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

A constructor expression requires the fully qualified class name. DTO objects are instantiated to carry data; they do not automatically become managed entities. This approach reduces the amount of data fetched and separates read models from updatable entities.

### Which Result Type Should You Choose?

| Need | SELECT Form | Meaning |
|---|---|---|
| Read or update entities | `SELECT c` | Returns managed entities |
| Retrieve a single value | `SELECT c.name` | Returns scalar values |
| Retrieve a few loose columns | `SELECT c.id, c.name` | Typically returns `Object[]` per row |
| Build a dedicated read model | `SELECT NEW ...` | Returns DTOs via constructor |
| Compute aggregates | `SELECT COUNT(c), SUM(...)` | Returns scalar aggregate values |

Select entities only when subsequent steps genuinely need entities. If a screen only displays ID, name, and status, a DTO projection can avoid loading unnecessary attributes or relationships.

## 4. Path Expressions: Navigating Attributes and Relationships

JPQL allows following attribute paths using dot notation:

~~~sql
SELECT c.department.name
FROM Customer c
WHERE c.status = :status
~~~

Here `c.department` is the association from `Customer` to `Department`, and `name` is an attribute of `Department`. Path expressions keep queries close to the object model without needing to write foreign key join conditions manually.

However, navigating across an association carries join semantics. For a single-valued association, implicit path navigation typically has inner join semantics. If a customer has no department, the path `c.department.name` produces no `name` value for that row and the customer may be excluded from the result.

If you need to retain customers who do not yet have a department, use an explicit `LEFT JOIN`:

~~~sql
SELECT c.name, d.name
FROM Customer c
LEFT JOIN c.department d
~~~

The result can include customers with `null` for `d.name` when no corresponding `Department` exists.

### Single-Valued Attributes and Collection-Valued Paths

Path expressions can traverse single-valued attributes such as `customer.department` or basic attributes such as `customer.name`. Collection relationships such as `customer.orders` must be handled using `JOIN` or collection-specific expressions.

For example:

~~~sql
SELECT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :status
~~~

Each matching order produces a joined pair with the customer. If a customer has multiple matching orders, the same customer can appear multiple times in the result bag. When the goal is a list of unique customers, `DISTINCT` can be used:

~~~sql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :status
~~~

This is an important distinction between entity semantics and result row count: one entity can participate in multiple joined rows. Never assume a collection join always returns one row per root entity.

### Checking Collections

JPQL provides expressions to inspect collection relationships:

~~~sql
SELECT c
FROM Customer c
WHERE c.orders IS EMPTY
~~~

The query above selects customers with no orders. You can check whether an element belongs to a collection:

~~~sql
SELECT c
FROM Customer c
WHERE :order MEMBER OF c.orders
~~~

`SIZE(c.orders)` returns the number of elements in the collection according to JPQL semantics:

~~~sql
SELECT c
FROM Customer c
WHERE SIZE(c.orders) >= 3
~~~

Collection expressions let you state business conditions directly without manually writing counting queries or joins in every case. However, actual performance still depends on the provider, mapping, and generated SQL.

## 5. JOIN and ON: Expressing Relationships Explicitly

JPQL supports joins over mapped associations:

~~~sql
SELECT o
FROM Order o
JOIN o.customer c
WHERE c.status = :status
~~~

`JOIN` without `LEFT` defaults to an inner join. Only `Order`s with a matching customer are retained. Use `LEFT JOIN` when you want to keep left-side objects even if there is no matching relationship:

~~~sql
SELECT o, c
FROM Order o
LEFT JOIN o.customer c
~~~

Since Jakarta Persistence 2.1, JPQL supports `ON` conditions on association joins:

~~~sql
SELECT c, o
FROM Customer c
LEFT JOIN c.orders o ON o.status = :status
~~~

The `ON` condition restricts which orders are joined while still retaining customers with no matching orders. If you move that condition down to `WHERE`:

~~~sql
SELECT c, o
FROM Customer c
LEFT JOIN c.orders o
WHERE o.status = :status
~~~

rows where `o` is null will fail the `WHERE` condition; the result can therefore effectively take on inner join semantics with respect to this condition. Where a condition is placed is part of the query's meaning, not merely a stylistic choice.

## 6. JOIN FETCH and Relationship Loading Strategies

Standard JPQL selects entities or projections. When selecting entities with lazy relationships, accessing those relationships afterward can trigger many additional queries. This situation is commonly called an N+1 query: one query fetches the parent list, and then each parent entity triggers another query to load its collection or association.

`JOIN FETCH` instructs the provider to load the relationship together with the root entity in the query:

~~~sql
SELECT c
FROM Customer c
LEFT JOIN FETCH c.orders
WHERE c.status = :status
~~~

A fetch join is an instruction about loading an association; it is not a mechanism for adding arbitrary extra columns to the result. Its goal is to avoid additional queries when the application needs to use the `orders` of the selected `Customer`s.

Several points to keep in mind:

- Fetch joins are usually only appropriate when the association is needed immediately in the current use case.
- Fetching a collection can multiply SQL rows because a single customer has many orders.
- Entity results may need `DISTINCT` to remove duplicate entity references in the list according to query semantics.
- According to the Jakarta Persistence specification, applying `setFirstResult` or `setMaxResults` to a query with a collection fetch join has undefined behavior. Some providers warn or load many rows and paginate in memory; check provider documentation and choose another pagination strategy if correctness and stable performance are required.
- Avoid fetching multiple large collections in a single query because the row product can bloat the result.

If you need to paginate root entities and load collections, a common strategy is to query a page of IDs first and then issue a fetch query for that set of IDs; or use batch fetching / entity graphs depending on the provider. Preserve page ordering in the final query with an explicit `ORDER BY` because `IN (:ids)` does not inherently preserve order.

## 7. WHERE, Parameters, and Expressions

`WHERE` filters entities or result rows based on conditions. Comparison operators, logical operators, `BETWEEN`, `IN`, `LIKE`, `EXISTS`, and other expressions can be combined.

~~~sql
SELECT o
FROM Order o
WHERE o.amount BETWEEN :minAmount AND :maxAmount
  AND o.status IN :statuses
  AND o.customer.name LIKE :namePattern
~~~

### Named and Positional Parameters

Named parameters begin with a colon:

~~~sql
SELECT o
FROM Order o
WHERE o.status = :status
  AND o.createdAt >= :fromDate
~~~

Bind values using the API:

~~~java
TypedQuery<Order> query = entityManager.createQuery(
    "SELECT o FROM Order o " +
    "WHERE o.status = :status AND o.createdAt >= :fromDate",
    Order.class
);

query.setParameter("status", OrderStatus.PAID);
query.setParameter("fromDate", fromDate);
List<Order> result = query.getResultList();
~~~

JPQL also supports positional parameters such as `?1`, `?2`:

~~~sql
SELECT o
FROM Order o
WHERE o.status = ?1
~~~

Never concatenate user input strings directly into JPQL. Parameter binding lets the provider handle values with proper types and prevents input data from turning into query syntax. Parameters are for expression values; entity names, attribute names, or keywords cannot be replaced by a parameter.

### LIKE and Wildcards

~~~sql
SELECT c
FROM Customer c
WHERE LOWER(c.name) LIKE LOWER(:pattern)
~~~

The application can pass a pattern such as `%an%`. If user-provided search values contain wildcard characters and business rules require treating them as literal characters, escape them according to `LIKE` syntax and supported escape rules.

### Built-in Functions and Expressions

JPQL defines many standard functions, for example:

- String: `CONCAT`, `SUBSTRING`, `TRIM`, `LOWER`, `UPPER`, `LENGTH`, `LOCATE`.
- Numeric: `ABS`, `SQRT`, `MOD`, `SIZE`.
- Date/time: `CURRENT_DATE`, `CURRENT_TIME`, `CURRENT_TIMESTAMP`.
- Value: `COALESCE`, `NULLIF`.
- Conditional: `CASE WHEN ... THEN ... ELSE ... END`.

Example:

~~~sql
SELECT c.id,
       CASE WHEN c.status = :active THEN 'ACTIVE'
            ELSE 'OTHER'
       END
FROM Customer c
~~~

Some databases have vendor-specific functions. You can use `function(...)` in Jakarta Persistence versions that support this expression or provider extension mechanisms, though the query then becomes more dependent on the dialect/implementation. If portability is needed, prefer standard expressions and test on the target provider.

## 8. NULL and Three-Valued Logic

JPQL follows SQL's `NULL` semantics. Comparing a value with `NULL` using `=` or `<>` does not yield normal `true`/`false`, but `unknown`. Therefore, to check for null, you must use `IS NULL` or `IS NOT NULL`:

~~~sql
SELECT c
FROM Customer c
WHERE c.department IS NULL
~~~

The `WHERE` clause only keeps rows where the expression evaluates to `true`; both `false` and `unknown` are excluded. This affects negation and combined `AND`/`OR` expressions.

For example, the condition:

~~~sql
WHERE c.status <> :inactive
~~~

will not retain entities whose `status` is `null`. If business logic treats `null` as "not inactive", express it explicitly:

~~~sql
WHERE c.status <> :inactive OR c.status IS NULL
~~~

Avoid using `COALESCE` to replace `null` with a default value if that default could collide with a real business value without considering the consequences.

## 9. GROUP BY, HAVING, and Aggregates

JPQL supports common aggregate operations:

- `COUNT`: count items.
- `SUM`: compute sum.
- `AVG`: compute average.
- `MIN` and `MAX`: minimum/maximum value.

For example, calculating revenue per customer:

~~~sql
SELECT o.customer.id, SUM(o.amount), COUNT(o)
FROM Order o
WHERE o.status = :status
GROUP BY o.customer.id
HAVING SUM(o.amount) >= :minimum
ORDER BY SUM(o.amount) DESC
~~~

`WHERE` filters individual `Order`s before grouping; `GROUP BY` defines the groups; `HAVING` filters results after aggregation. This is an important distinction: per-record conditions belong in `WHERE`, while conditions on aggregated values belong in `HAVING`.

Aggregate results are usually scalars or multiple scalars. If multiple expressions are selected, the caller must handle the corresponding result types or use a constructor expression to build a statistics DTO.

~~~sql
SELECT NEW com.example.dto.CustomerRevenue(
    o.customer.id,
    SUM(o.amount),
    COUNT(o)
)
FROM Order o
WHERE o.status = :status
GROUP BY o.customer.id
~~~

When using `GROUP BY`, non-aggregated selected expressions generally must obey JPQL grouping rules. Do not rely on a specific database allowing extra columns outside `GROUP BY`; the provider may generate non-portable SQL or reject the query.

## 10. DISTINCT, Ordering, and Result Limits

JPQL can return results with duplicate elements, especially when joining collections. If the goal is distinct root entities, you can use:

~~~sql
SELECT DISTINCT c
FROM Customer c
JOIN c.orders o
WHERE o.status = :status
~~~

`DISTINCT` is part of query result semantics. It can increase cost because the provider/database must deduplicate results. Do not add `DISTINCT` out of habit to mask an incorrect join or force a projection to be unique when duplicate records are meaningful.

If ordering is required, use `ORDER BY`:

~~~sql
SELECT c
FROM Customer c
WHERE c.status = :status
ORDER BY c.name ASC, c.id ASC
~~~

Adding a unique key such as `id` establishes deterministic ordering among customers sharing the same name. Without `ORDER BY`, never assume result order based on insertion order, primary keys, or SQL execution plans.

### Limiting Result Counts via API

Standard JPQL does not use `LIMIT` inside the query string like many SQL dialects. Limits are set through the API:

~~~java
TypedQuery<Customer> query = entityManager.createQuery(
    "SELECT c FROM Customer c ORDER BY c.name, c.id",
    Customer.class
);
query.setFirstResult(0);
query.setMaxResults(20);
List<Customer> firstPage = query.getResultList();
~~~

`setFirstResult` sets the starting position (zero-based), and `setMaxResults` sets the maximum number of results. For stable pagination, the query needs a sufficiently deterministic `ORDER BY`. Pagination combined with collection fetch joins requires special care as noted earlier.

## 11. Bulk UPDATE and DELETE: JPQL Still Has Side Effects

JPQL is not limited to reading data. It can perform bulk updates or deletes:

~~~sql
UPDATE Customer c
SET c.status = :inactive
WHERE c.lastActiveAt < :cutoff
~~~

Executed via:

~~~java
int updated = entityManager.createQuery(
    "UPDATE Customer c SET c.status = :inactive " +
    "WHERE c.lastActiveAt < :cutoff"
)
.setParameter("inactive", CustomerStatus.INACTIVE)
.setParameter("cutoff", cutoff)
.executeUpdate();
~~~

Bulk updates/deletes execute directly against stored data and bypass normal per-managed-entity update mechanisms. The persistence context does not automatically synchronize the state of managed entities with bulk changes; therefore, already-loaded objects can become stale. Applications generally need to flush pending changes before running a bulk operation, and then clear or refresh the persistence context appropriately to avoid reading stale state.

Bulk operations also do not apply full entity lifecycle processing like per-instance remove/update operations: do not assume entity callbacks, cascade removals, or dirty checking are executed as when manipulating individual entities. Under the Jakarta Persistence contract, bulk updates/deletes must execute within a transaction and should be treated as broad-scope data modification statements.

This serves as a reminder that a declarative language does not imply the absence of side effects. `SELECT` describes data to read; `UPDATE` and `DELETE` describe data changes to apply. Understand transactions, the persistence context, and lifecycles when using write queries.

## 12. How Does JPQL Differ from SQL?

| Aspect | JPQL | SQL |
|---|---|---|
| Query model | Entities, persistent attributes, associations | Tables, views, columns |
| Referenced names | Entity names and mapped attributes | Database object names |
| Relationship navigation | Path expressions and association joins | Joins via column conditions |
| Results | Entities, scalars, `Object[]`, or DTO projections | Data rows/columns |
| Mapping | Provider based on entity metadata | Application or ORM maps results |
| Portability | Jakarta Persistence standard, bounded by provider features | SQL standard and dialect differences |
| Execution optimization | Provider translates JPQL to SQL, then database optimizes | Database optimizes SQL directly |

JPQL is suitable when the application wants to query in terms of the domain/entity model and leverage the persistence context. Native SQL is suitable when database-specific features, complex queries not conveniently expressed in JPQL, or direct SQL control are needed. The choice should rest on requirements and the cost of provider/database coupling.

## 13. Testing Queries by Result Semantics

JPQL testing must verify both the query itself and the result type consumed by the application:

1. **Entity results:** Are entities of the expected type, identity, and managed state?
2. **Scalar results:** Are data types and values accurate? Are nulls handled properly?
3. **DTO projections:** Do the constructor, parameter order, and types match?
4. **Joins:** Are entities without associations unintentionally dropped? Do collection joins multiply rows?
5. **Distinct:** Is deduplication genuinely needed, and does it discard meaningful information?
6. **Aggregates:** Do empty datasets, empty groups, and null values produce accurate results?
7. **Pagination:** Is `ORDER BY` sufficiently deterministic? Do collection fetch joins cause issues?
8. **Bulk operations:** Is the persistence context resynchronized and are transactions properly controlled?

Integration tests should run against a persistence provider and database close to the deployment environment. A valid JPQL query can be translated into different SQL by different providers; testing solely with mock repositories does not prove actual mapping, joins, null semantics, or result types.

## 14. Workflow for Reading and Writing a JPQL Query

When starting a new query, proceed in order:

1. Identify the root entity by its entity name.
2. Identify persistent attributes needed for filtering, sorting, or display.
3. Identify which associations must be navigated and choose `JOIN`, `LEFT JOIN`, or fetch join appropriately.
4. Choose the result type: entity, scalar, multiple columns, or DTO.
5. Write conditions using parameter binding, checking `NULL` and collection semantics.
6. If aggregating, define `GROUP BY` and `HAVING`.
7. If ordering or pagination is needed, write a deterministic `ORDER BY` and limit results via the API.
8. Inspect the generated SQL, query count, loaded data volume, and persistence context state.

A good query clearly expresses business intent, returns the exact data type required, and avoids over-fetching. When performance issues arise, inspect the actual SQL, execution plan, round-trip count, and fetch strategy rather than merely judging by the brevity of the JPQL string.

## Conclusion

JPQL describes queries over entity names, persistent attributes, and associations in the object model. The `SELECT` clause determines whether results are managed entities, scalars, `Object[]`, or DTOs; `JOIN` and path expressions determine how relationships participate; parameters, `NULL`, aggregates, `DISTINCT`, and `ORDER BY` shape the query contract. Understanding these semantics decouples business logic from physical table structures while keeping data volume, persistence context state, and write-query side effects under control.
