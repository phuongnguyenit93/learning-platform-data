# `@BatchSize` and Configuring Batch Fetch Size

In Hibernate ORM, `@BatchSize` is a **batch fetching** mechanism that reduces query counts when an application accesses multiple lazy entity proxies or collections within the same `Session`/`EntityManager`. Instead of sending a separate `SELECT` each time a proxy or collection is initialized, Hibernate can group multiple pending identifiers into a single query, typically using an `IN` predicate.

This mechanism is especially useful when an application reads a list of entities and sequentially accesses lazy relationships, leading to the **N+1 SELECT** problem. For instance, loading 100 `Department`s and then reading `department.getEmployees()` can trigger one query for departments plus 100 queries for employees. If the collection is configured with a batch size of 16, Hibernate can load collections for multiple departments in a single `SELECT`, significantly cutting round-trips.

`@BatchSize` can be declared at two scopes:

- **On an entity class:** groups pending entity proxies of the same type awaiting initialization, such as multiple `Department`s referenced by `Employee`s.
- **On a collection-valued association:** groups multiple pending collections of the same role awaiting initialization, such as `Department.employees` across multiple departments.

In addition to the annotation, a global default size can be configured via `hibernate.default_batch_fetch_size`. Distinguish batch fetching on **reads** from JDBC batching on **writes**; these two mechanisms solve completely different problems.

## 1. N+1 SELECT: the problem batch fetching targets

Suppose there are 100 departments, each with many employees. The application loads the department list:

```java
List<Department> departments = em.createQuery(
    "select d from Department d order by d.name",
    Department.class
).getResultList();
```

Then it accesses the lazy collection:

```java
for (Department department : departments) {
    System.out.println(
        department.getName() + ": " + department.getEmployees().size()
    );
}
```

If `employees` uses `SELECT` fetching and is not yet initialized, a typical query sequence looks like:

```sql
-- First query: fetch the department list
SELECT d.id, d.name
FROM departments d
ORDER BY d.name;

-- Each access to a collection can trigger a separate SELECT
SELECT e.id, e.department_id, e.full_name
FROM employees e
WHERE e.department_id = 1;

SELECT e.id, e.department_id, e.full_name
FROM employees e
WHERE e.department_id = 2;

SELECT e.id, e.department_id, e.full_name
FROM employees e
WHERE e.department_id = 3;

-- ... continuing for the remaining departments
```

With 100 departments, the total query count can approach 101: one query for departments and 100 queries for collections.

This is the **N+1** problem:

- 1 query loading the root entity list.
- N queries loading related data per entity.

The entity count does not always equal the query count: collections might already be loaded, caches might serve them, or some owners might have no elements. Yet the pattern above is the classic sign of N+1.

### 1.1. N+1 does not appear only on collections

Suppose `Employee` references `Department` via a lazy to-one relationship:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;
```

The application loads many employees and then reads each department name:

```java
List<Employee> employees = em.createQuery(
    "select e from Employee e",
    Employee.class
).getResultList();

for (Employee employee : employees) {
    System.out.println(employee.getDepartment().getName());
}
```

If each `Department` is an uninitialized proxy, Hibernate may have to load each proxy individually. This is the **entity batch fetching** scenario where `@BatchSize` on the `Department` class helps reduce `SELECT`s.

### 1.2. Why does N+1 hurt performance?

One small `SELECT` may run quickly, yet dozens or hundreds of round-trips add up to substantial latency:

- Every query incurs network send/receive and database processing overhead.
- A connection may sit waiting through many sequential statements.
- The database must parse/execute many similar statements.
- Transactions can stretch longer, holding connections and snapshots longer.
- Under high load, elevated query counts increase contention and monitoring overhead.

Batch fetching reduces **the number of fetch round-trips**, though it does not necessarily reduce the total number of data rows read. If the application truly needs all 100 collections, the database still has to return the corresponding employees.

## 2. How does batch fetching work?

Hibernate tracks uninitialized entity proxies and persistent collections within the persistence context. When the application accesses one proxy or collection, Hibernate can pick additional pending objects of the same type/role and fetch them together.

Conceptual view:

```text
Persistence Context
  ├─ Department#1.employees  (uninitialized)
  ├─ Department#2.employees  (uninitialized)
  ├─ Department#3.employees  (uninitialized)
  ├─ Department#4.employees  (uninitialized)
  └─ Department#5.employees  (uninitialized)
                  |
                  | first collection accessed
                  v
        Batch fetch, size = 5
                  |
                  v
SELECT ... FROM employees
WHERE department_id IN (1, 2, 3, 4, 5)
                  |
                  v
Hibernate groups returned rows
into each Department.employees collection
```

With a batch size of 16, Hibernate can load **at most a group of 16 eligible identifiers** in one query. When remaining objects are accessed, subsequent batches can run.

Key points to remember:

- Batch fetching is an optimization of **lazy loading**.
- It does not automatically turn a relationship into `EAGER`.
- It does not necessarily load every entity/collection immediately when the root query runs.
- It groups lazy objects already present in the persistence context that are eligible for loading.
- The actual number of identifiers in a single SQL statement may be smaller than the configured size.

Batch fetching is typically executed using one or more `SELECT`s filtering by multiple keys, such as `IN (?, ?, ...)`. The exact SQL shape depends on mapping, identifier type, database dialect, and Hibernate version.

## 3. `@BatchSize` on an entity class

Used when Hibernate has multiple **entity proxies of the same type** awaiting initialization.

Example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import org.hibernate.annotations.BatchSize;

@Entity
@Table(name = "departments")
@BatchSize(size = 16)
public class Department {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    protected Department() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

And the `Employee` entity:

```java
@Entity
@Table(name = "employees")
public class Employee {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String fullName;

    @ManyToOne(fetch = FetchType.LAZY)
    private Department department;

    protected Employee() {
    }

    public Department getDepartment() {
        return department;
    }

    public String getFullName() {
        return fullName;
    }
}
```

When loading many employees:

```java
List<Employee> employees = em.createQuery(
    "select e from Employee e",
    Employee.class
).getResultList();

for (Employee employee : employees) {
    Department department = employee.getDepartment();
    System.out.println(department.getName());
}
```

Suppose Hibernate has 16 uninitialized `Department` proxies in the same persistence context. When the application accesses one proxy, Hibernate can load a group using SQL equivalent to:

```sql
SELECT d.id, d.name
FROM departments d
WHERE d.id IN (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
```

Instead of 16 individual `SELECT`s by ID, one `SELECT` initializes multiple proxies simultaneously.

### 3.1. The annotation lives on the target entity

In the example above, `@BatchSize` is placed on the `Department` class, because that is **the entity type whose proxies Hibernate needs to batch-load**.

Do not mistakenly think the annotation belongs on the `Employee.department` field to batch department proxies. For entity batch fetching, configuring it on the entity type clearly expresses the target.

### 3.2. Only eligible proxies are batched

Hibernate cannot arbitrarily batch every entity in the database. Proxies to be loaded must:

- Belong to the same eligible entity type/role.
- Exist in the associated persistence context/session.
- Be uninitialized or still lack needed state.
- Not already be satisfied by current managed/cached state.
- Have a valid identifier to build a batch-load query.

If each employee references a distinct department and proxies are created when materializing the root query, batch fetching has an opportunity to group them. If the application loads just one proxy and closes the session immediately, there is no group to batch together.

### 3.3. Not every to-one association is guaranteed to create a proxy

Entity batch fetching helps only when Hibernate has lazy references/proxies or a suitable representation to defer loading. A relationship that is eagerly fetched, already join-fetched, already initialized, or handled differently by the provider may not create pending proxies.

In particular, lazy behavior for some `@OneToOne` mappings depends on optionality, ownership, and bytecode enhancement. Do not add `@BatchSize` and assume every to-one becomes a lazy proxy.

## 4. `@BatchSize` on a collection-valued association

When the issue is multiple lazy collections of the same association role, place the annotation on the collection field/property.

Example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import org.hibernate.annotations.BatchSize;

import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "departments")
public class Department {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    @OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
    @BatchSize(size = 16)
    private List<Employee> employees = new ArrayList<>();

    protected Department() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public List<Employee> getEmployees() {
        return employees;
    }
}
```

Suppose a query loads 50 departments. When accessing:

```java
departments.get(0).getEmployees().size();
```

Hibernate can initialize collections for a group of unloaded departments, up to the batch size. Conceptual SQL:

```sql
SELECT e.id, e.department_id, e.full_name
FROM employees e
WHERE e.department_id IN (?, ?, ?, ..., ?);
```

Hibernate receives the rows and distributes them into the corresponding collections based on `department_id`.

Afterwards, when code accesses the collection of another department already loaded in that same batch, Hibernate may not need a new `SELECT`.

### 4.1. Collection batch size batches owner keys

If the annotation is on `Department.employees`, the batched identifiers are **the IDs of the `Department`s owning the collections**, not the IDs of individual `Employee`s.

Example:

```text
Department#10.employees
Department#11.employees
Department#12.employees
```

One collection batch query loads employees for multiple `department_id` values at once.

This differs from entity batch fetching:

| Configuration | Batched targets | Key typically appearing in SQL predicate |
| --- | --- | --- |
| `@BatchSize` on entity class | Entity proxies of the same type | Primary key of the entity |
| `@BatchSize` on collection field/property | Collections of the same role across multiple owners | Foreign key / owner key of the collection |

### 4.2. Collection roles must match

Hibernate batches collections belonging to the same mapping role. Two collections with identical field names belonging to different association roles are not automatically batched into a single query.

For example, `Department.employees` and `Project.tasks` are two separate collection roles. Configuring a batch size on `Department.employees` does not automatically apply to `Project.tasks`.

## 5. Global default configuration with `hibernate.default_batch_fetch_size`

Instead of annotating every entity/collection, you can configure a global default size:

```properties
hibernate.default_batch_fetch_size=16
```

This setting provides a default batch fetch size for entities/collections without an explicit configuration. A value of `1` or leaving batch size unconfigured generally means batch fetching is disabled by default.

Spring Boot example:

```properties
spring.jpa.properties.hibernate.default_batch_fetch_size=16
```

Or in `persistence.xml`:

```xml
<properties>
    <property name="hibernate.default_batch_fetch_size" value="16"/>
</properties>
```

The Hibernate property name remains `hibernate.default_batch_fetch_size`; Spring Boot uses the `spring.jpa.properties.` prefix to pass properties down to the provider.

### 5.1. Specific annotations and global defaults

They can be combined:

```java
@Entity
@BatchSize(size = 32)
public class Department {
    // ...
}
```

and:

```properties
hibernate.default_batch_fetch_size=16
```

The goal is to set a sensible baseline default, while picking a custom batch size for entities/collections with special workloads. A specific mapping-level configuration can override the corresponding default.

Do not slap an annotation onto every entity with the same value just because one query hit N+1. Identify which proxy/collection types are loaded heavily and measure query counts before widening scope.

### 5.2. When to use annotations vs. global settings?

| Configuration method | Suitable when | Pros | Considerations |
| --- | --- | --- | --- |
| `@BatchSize` on entity | One entity type is often lazily referenced across many rows | Co-located right on the mapping | Hibernate-specific annotation in model |
| `@BatchSize` on collection | One collection role is often accessed per owner | Tuned per individual relationship | Must be placed on the exact field/property |
| `hibernate.default_batch_fetch_size` | Want a default across many lazy mappings | Easy deployment-level config | Broad impact; could fetch unneeded data |
| Combined default + annotation | System shares a common pattern yet a few roles need custom tuning | Flexible | Document rationale so configs stay understandable |

### 5.3. There is no single optimal batch size for all applications

Values like 16, 32, or 64 are merely starting points for experimentation. A sensible batch size depends on:

- How many proxies/collections typically coexist in one persistence context.
- How many owners/associations are actually accessed.
- Row size and number of hydrated columns.
- Network latency to the database.
- DBMS and JDBC driver limits on bind parameters / `IN` expressions.
- Query parse/plan overhead and database cache efficiency.
- Heap memory and persistence context lifetime.
- Duplicate ID access frequency, L2 cache hit rate, and relationship cardinality.

Too small a batch size leaves many round-trips. Too large a batch size can load unneeded data, produce huge `IN` lists, spike bind parameter counts, increase memory footprint, or hurt query plans.

## 6. Complete example: reducing N+1 for the `Department.employees` collection

Suppose there are 100 departments. Using the mapping:

```java
@Entity
@Table(name = "departments")
public class Department {

    @Id
    private Long id;

    private String name;

    @OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
    @BatchSize(size = 16)
    private List<Employee> employees = new ArrayList<>();

    // constructors/getters...
}
```

Query:

```java
List<Department> departments = em.createQuery(
    "select d from Department d order by d.id",
    Department.class
).getResultList();

for (Department department : departments) {
    int employeeCount = department.getEmployees().size();
    System.out.println(employeeCount);
}
```

With standard collection select fetching and no batch size:

```text
1 SELECT fetching 100 Departments
100 SELECTs fetching 100 employees collections

Illustrative total: 101 SELECTs
```

With batch size 16:

```text
1 SELECT fetching 100 Departments
1 SELECT fetching employees for one group of departments
1 SELECT fetching employees for the next group
...
remaining groups until needed collections are initialized

Collection queries may be near ceil(100 / 16) = 7
Illustrative total: roughly 8 SELECTs
```

This is an **explanatory estimate**, not an exact guarantee. Actual `SELECT` counts can differ due to already-initialized collections, owners without children, caches, access order, dialect, Hibernate's batch selection, and other fetched associations.

Illustrative SQL for one batch:

```sql
SELECT e.id, e.department_id, e.full_name
FROM employees e
WHERE e.department_id IN (10, 11, 12, 13, 14, 15, 16, 17,
                          18, 19, 20, 21, 22, 23, 24, 25);
```

One query can return multiple rows per department. Hibernate distributes them into each corresponding collection; employees are not lumped into a single collection.

### 6.1. Why doesn't batch size 16 guarantee exactly 7 queries?

Some departments may have no employees; some collections may already be initialized; some owners may be skipped; L2 cache may satisfy part of the data; and the final batch rarely fills all 16 IDs.

Therefore, the formula:

\[
\text{Collection SELECT count} \approx
\left\lceil \frac{\text{Collections to initialize}}{\text{Batch size}} \right\rceil
\]

is only an estimation model. Do not use it as a rigid assertion across all versions/providers.

## 7. Complete example: batch fetching entity proxies

Consider `Employee.department` as a lazy to-one:

```java
@Entity
@Table(name = "departments")
@BatchSize(size = 16)
public class Department {

    @Id
    private Long id;

    private String name;

    protected Department() {
    }

    public String getName() {
        return name;
    }
}
```

```java
@Entity
@Table(name = "employees")
public class Employee {

    @Id
    private Long id;

    private String fullName;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id")
    private Department department;

    protected Employee() {
    }

    public String getFullName() {
        return fullName;
    }

    public Department getDepartment() {
        return department;
    }
}
```

The application loads employees:

```java
List<Employee> employees = em.createQuery(
    "select e from Employee e order by e.id",
    Employee.class
).getResultList();

for (Employee employee : employees) {
    System.out.println(
        employee.getFullName() + " / " +
        employee.getDepartment().getName()
    );
}
```

When hydrating employees, Hibernate can create proxies for referenced departments. If multiple `Department` proxies await initialization in the same session, batch fetching may emit:

```sql
SELECT d.id, d.name
FROM departments d
WHERE d.id IN (?, ?, ?, ?, ?, ?, ?, ?);
```

If 100 employees reference only 5 departments, the number of **unique** proxies needing loading is only 5, not 100. The Hibernate persistence context keeps one managed representation per persistent identity, so employees sharing a department can share the same proxy/instance.

### 7.1. Batch size applies per entity type, not employee count

In the example, `@BatchSize` on `Department` batches `Department` proxies. If `Employee` also has a lazy association to `Manager`, that is a different entity type/association with its own candidate queue.

Do not interpret batch size 16 as "process 16 `Employee`s at a time". It is a cap on the group of eligible **lazy entity/collection instances** awaiting loading.

## 8. Batch fetching is still a lazy SELECT, not a JOIN FETCH

When using `@BatchSize`, Hibernate typically issues secondary `SELECT`s with multiple IDs/owner keys. It does not turn the initial query into a single `JOIN`.

Comparison:

| Mechanism | How it loads | Strengths | Points to weigh |
| --- | --- | --- | --- |
| Default lazy `SELECT` | Each proxy/collection loads individually on access | Simple, loads only when needed | Can cause N+1 |
| `@BatchSize` | Groups multiple lazy instances into batched `SELECT`s | Cuts round-trips, minimal change to root query | Still runs secondary queries |
| `JOIN FETCH` | Joins association into root query | Retrieves needed data in one query | Can multiply rows, impact pagination |
| Entity Graph | Specifies fetch plan per use case | Reusable across mappings and queries | Provider chooses SQL; must inspect |
| `@Fetch(FetchMode.SUBSELECT)` | Can load collections of the same role for an owner group via subselect | Useful for collections of a previously queried owner set | Can load more collections than needed |
| DTO projection | Directly selects needed return data | Avoids hydrating unnecessary entity graphs | Must design projection/query |

Batch fetching is a strong option when an application wants to retain lazy loading while still accessing many associations object by object.

### 8.1. Use `JOIN FETCH` when required data is known upfront

```java
List<Department> departments = em.createQuery(
    "select distinct d " +
    "from Department d " +
    "left join fetch d.employees",
    Department.class
).getResultList();
```

This query requests loading departments alongside employees in the query. For a small page and suitable collection sizes, `JOIN FETCH` can outperform batch fetching because it takes a single round-trip.

However, joining a collection can make a department appear on multiple SQL rows, one per employee. `distinct` in JPQL handles duplicate root entities per query/provider semantics; it does not eliminate the transmission overhead of repeated department columns in the SQL result.

### 8.2. Pagination and collection fetch joins

Do not combine pagination with a large collection `JOIN FETCH` by default. Limiting SQL rows can truncate child rows or force the provider to handle pagination in memory / log warnings. Check the SQL and logs of your Hibernate version.

A common approach is:

1. Query a page of IDs/root entities.
2. Load association data for that ID group via batch fetching or a second query.
3. Use a DTO projection if the endpoint only needs a specific set of fields.

Batch fetching can fit well when loading a page of entities and then accessing lazy collections on the entities in that page.

## 9. Comparison with `@Fetch(FetchMode.SUBSELECT)`

Hibernate provides `@Fetch(FetchMode.SUBSELECT)` for certain collection mappings:

```java
@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
@org.hibernate.annotations.Fetch(
    org.hibernate.annotations.FetchMode.SUBSELECT
)
private List<Employee> employees = new ArrayList<>();
```

When one collection of that role is initialized, Hibernate can use a subselect query to load collections for the owners fetched by the preceding query.

Illustrative SQL may resemble:

```sql
SELECT e.id, e.department_id, e.full_name
FROM employees e
WHERE e.department_id IN (
    SELECT d.id
    FROM departments d
    WHERE d.active = true
);
```

Actual shape depends on the original query, mapping, and dialect.

Distinction:

- `@BatchSize(size=16)` groups a **bounded batch of owner keys** per batch.
- `FetchMode.SUBSELECT` can load collections of the same role for the owner set tied to the preceding query via one subselect.

Subselect can be very helpful when you are certain collections are needed for most owners in a result. If only a few collections are accessed, it can over-fetch. Batch fetching is usually more flexible when the application accesses only part of a list.

Do not attach both annotations to the same collection assuming their effects stack. Pick one clear strategy and inspect the SQL.

## 10. Batch fetching and second-level cache

L1 cache is the persistence context of a single session. L2 cache can store entities/collections across sessions if configured.

When batch fetching occurs:

- Entities/collections already in L1 do not need reloading.
- L2 cache may satisfy some candidates if mapping/cache strategy supports it.
- Remaining missing candidates can be loaded via an SQL batch.
- The actual number of IDs in SQL may be less than the batch size.
- Cache hits/misses and invalidation affect benchmark numbers.

Do not conclude `@BatchSize` always emits a `SELECT` with all N parameters. Hibernate can skip entities/collections already initialized or available from cache.

### 10.1. L2 cache does not replace fetch plans

L2 cache can reduce database reads, yet it does not automatically solve problems around:

- Queries needing lists of IDs by predicate.
- N+1 on non-cacheable associations.
- Fetching too many columns/rows.
- Lazy loading outside a session.
- Object graph size and memory usage.

Batch fetching and L2 cache can complement each other, though you must measure under cache states resembling production.

## 11. What does batch size affect?

Batch size is **a cap on the number of identifiers/collection keys Hibernate tries to load together**, not a guarantee of how many entities will be returned.

Example with 50 collections to load:

| Batch size | Theoretical batch count | Meaning |
| ---: | ---: | --- |
| 1 | 50 | Effectively no batch fetching |
| 8 | 7 | More smaller queries |
| 16 | 4 | Balanced starting point to test |
| 32 | 2 | Fewer round-trips, larger batches |
| 64 | 1 | Can load all 50 in one batch if eligible |

This table shows theoretical division; real query counts can vary.

### 11.1. Small batches

Pros:

- Fewer bind parameters per query.
- Avoids loading too many collections/entities at once.
- Can suit constrained DBs or very large associations.

Cons:

- More round-trips.
- N+1 is reduced yet suboptimal for workloads with many candidates.
- Higher statement parse/execute count.

### 11.2. Large batches

Pros:

- Fewer queries when many proxies/collections are pending.
- Leverages network latency better.
- Reduces statement overhead on suitable workloads.

Cons:

- Large `IN` lists and many bind parameters.
- Can load collections that are not actually needed.
- Large collections can sharply spike heap usage.
- Database query plan/statement caches can be affected.
- Some dialects limit the number of elements in an `IN` expression or bind parameter count.

### 11.3. Choosing batch size via benchmarks

A sound workflow:

1. Measure baseline SQL count and latency with batch fetching disabled.
2. Choose a moderate starting value, e.g., 16.
3. Re-measure statement counts, total rows, query time, and heap.
4. Test lower/higher levels such as 8, 16, 32.
5. Run with realistic data distributions: owners with empty, small, and very large collections.
6. Verify on the exact production DBMS/driver.
7. Choose a balanced value, not simply whichever yields the fewest `SELECT`s.

A single large query returning hundreds of thousands of rows is not automatically better than multiple smaller queries if an endpoint needs only a slice of data.

## 12. Limits of SQL `IN` and composite identifiers

Batch fetching typically places multiple IDs in an SQL condition:

```sql
WHERE id IN (?, ?, ?, ...)
```

For databases/drivers with limits on bind parameters or expressions in `IN`, overly large batches may be split or capped by dialect. Hibernate uses dialect metadata to generate compatible SQL, though you should never assume all DBMSs share the same limits.

### 12.1. Composite identifiers

Entities using `@EmbeddedId`/composite keys have multiple components. Batch SQL may require tuple comparisons or equivalent expressions depending on dialect support:

```sql
WHERE (tenant_id, document_no) IN (
    (?, ?),
    (?, ?),
    (?, ?)
)
```

Not all DBMSs support tuple `IN` syntax identically. Hibernate may have to fall back to another SQL shape or split batches based on dialect capabilities.

If your system uses composite keys, test batch fetching against **the real target database** rather than checking only on H2.

### 12.2. Do not set batch size to the theoretical limit

If each ID comprises multiple bind parameters, a batch size of 64 can consume more parameters than expected. Moreover, queries also include other parameters, tenant filters, or soft-delete conditions. Inspect real SQL and DBMS/driver limits.

## 13. Interaction with filters, multi-tenancy, and soft deletes

In multi-tenant systems or applications using Hibernate filters, batch queries must preserve data-protection predicates.

For example, SQL may include additional conditions:

```sql
SELECT d.id, d.name
FROM departments d
WHERE d.id IN (?, ?, ?, ...)
  AND d.tenant_id = ?;
```

Batch fetching is only a way of grouping queries; it must not bypass tenant isolation, soft-delete restrictions, or business filters configured on mappings.

Additional filters/parameters can affect bind parameter counts and SQL plans. Multi-tenant tests should verify that batches never return entities from another tenant.

## 14. Lazy collections must be accessed while the persistence context is open

Batch fetching does not remove the lifecycle requirement of lazy loading.

Example:

```java
List<Department> departments;

try (EntityManager em = emf.createEntityManager()) {
    departments = em.createQuery(
        "select d from Department d",
        Department.class
    ).getResultList();
}

// Persistence context is closed.
for (Department department : departments) {
    System.out.println(department.getEmployees().size());
}
```

If collections are uninitialized before closing `EntityManager`, accessing them can throw `LazyInitializationException`.

`@BatchSize` does not reopen a session and does not automatically load data before entities leave the context. You need to:

- Fetch required data within the transaction/service.
- Use DTOs to return data outside.
- Use `JOIN FETCH`/entity graphs when an endpoint knows the required data upfront.
- Or explicitly initialize collections within the persistence context if required by the use case.

Do not rely on Open Session In View merely to cover up an unclear fetch plan.

## 15. Batch fetching does not mean batch insert/update

The word "batch" appears in two different Hibernate mechanisms.

### 15.1. Batch fetching — grouped reads

```java
@BatchSize(size = 16)
@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
private List<Employee> employees;
```

Goal: reduce `SELECT` counts when initializing multiple lazy proxies/collections.

Configuration:

```properties
hibernate.default_batch_fetch_size=16
```

Typical SQL looks like:

```sql
SELECT ...
FROM employees
WHERE department_id IN (?, ?, ...);
```

### 15.2. JDBC batching — grouped writes

```properties
hibernate.jdbc.batch_size=30
hibernate.order_inserts=true
hibernate.order_updates=true
```

Goal: group compatible `INSERT`/`UPDATE`/`DELETE` statements into JDBC batches to cut write round-trips.

For example, multiple statements:

```sql
INSERT INTO employees (...);
INSERT INTO employees (...);
INSERT INTO employees (...);
```

can be sent as a JDBC batch when mappings, drivers, and ID generators support it.

### 15.3. Quick comparison

| Criterion | Batch fetching | JDBC batching |
| --- | --- | --- |
| Task | Reading lazy entities/collections | Writing DML |
| Common annotation | `@BatchSize` | Does not use `@BatchSize` |
| Configuration | `hibernate.default_batch_fetch_size` | `hibernate.jdbc.batch_size` |
| Typical SQL | `SELECT` with multiple IDs/owner keys | Multiple `INSERT`/`UPDATE`/`DELETE` in one batch |
| Problem solved | N+1 `SELECT`s | Round-trip cost when writing many rows |
| Timing | When lazy proxy/collection initializes | When Hibernate flushes DML |
| Changes fetch type? | No, still lazy fetching | Unrelated to fetch type |

Do not change `hibernate.jdbc.batch_size` expecting N+1 `SELECT`s to disappear; nor use `@BatchSize` expecting bulk inserts to get faster.

## 16. Batch fetching does not alter fetch type

Example:

```java
@OneToMany(fetch = FetchType.LAZY)
@BatchSize(size = 16)
private List<Employee> employees;
```

The association remains `LAZY`. The annotation only optimizes **how Hibernate loads when the collection is requested**.

Similarly:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Department department;
```

If the `Department` entity type has a batch size, proxies can be batch-loaded when the application needs state.

Do not change `LAZY` to `EAGER` solely to eliminate N+1. `EAGER` can load unneeded data and spawn hard-to-control secondary queries. Batch fetching preserves deferred loading while cutting query counts when multiple associations are genuinely needed.

## 17. Batch fetching and paginated queries

A common use case is loading a page of departments and reading each department's employee count:

```java
List<Department> page = em.createQuery(
        "select d from Department d order by d.id",
        Department.class
    )
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();

for (Department department : page) {
    System.out.println(department.getEmployees().size());
}
```

If `employees` has `@BatchSize(size=16)`, Hibernate can load collections for owners in the page in batches. This is one way to avoid a collection `JOIN FETCH` directly on a paginated query.

However, note:

- Whether each page has its own persistence context or shares one affects candidate counts.
- If collections are huge, batch fetching still loads many rows.
- If only counts are needed, use a grouped `count` DTO/projection query instead of hydrating full `Employee` entities.
- If the endpoint needs only a few fields, a DTO projection is usually leaner than an entity graph.
- Do not assume batch fetching solves pagination for every association or every query shape.

## 18. Batch fetching when some owners have zero elements

Suppose 16 departments are grouped into a batch, yet only 5 departments have employees.

One query can return the rows for those 5 departments; the remaining 11 collections are initialized as empty collections from the query result. Hibernate does not need to emit a separate `SELECT` to verify each empty collection if the batch query already covered those owner keys.

This keeps batch fetching helpful even when data distribution is uneven. Still, returned row count depends on cardinality; 5 collections might hold 500,000 employees and still produce a huge result.

## 19. Watch out for very large collections

If a single `Department` has millions of employees, batch size 16 does not mean Hibernate loads only 16 employees. It means loading collections for up to 16 owners in one batch; each collection can still contain huge numbers of elements.

For example:

```java
department.getEmployees().size();
```

may require initializing the full collection per mapping. For extremely large collections, consider:

- Querying `Employee` with direct pagination by `departmentId`.
- DTO projections fetching only needed columns.
- A `COUNT(*)` query if only the count is needed.
- Appropriate keyset pagination or streaming.
- Never returning giant entity collections via APIs.

`@BatchSize` reduces round-trips; **it does not shrink a large collection into small data**.

## 20. Impact of persistence context and access order

Batch fetching leverages pending proxies/collections within the same persistence context. Therefore, behavior depends on how candidates are created and how the application accesses them.

Example:

```java
List<Department> departments = ...;

// Access only the first 3 collections.
for (int i = 0; i < 3; i++) {
    departments.get(i).getEmployees().size();
}
```

Hibernate can load collections of other owners in the same batch even though code never directly called `getEmployees()` on every owner. This is intentional: one query fetches the batch to save round-trips.

If the application needs only one collection while the batch size is large, other collections may be loaded earlier than expected. Thus, batch fetching trades off **query count** against **over-fetched data**.

### 20.1. Persistence context too short

If each department is loaded in a separate `EntityManager` before accessing its collection, sessions share no candidates to group. A batch size of 32 cannot batch 32 collections across 32 independent persistence contexts into a single query.

### 20.2. Persistence context too long

Keeping a session open too long can accumulate many managed entities/proxies and collections, bloating the batch candidate queue and memory footprint. Do not hold sessions open merely to form larger batches; scope persistence contexts to proper units of work.

## 21. Measuring batch fetching effectiveness

Do not just look at annotations and assume N+1 is solved. Measure SQL in real use cases.

### 21.1. Enable Hibernate Statistics in tests

```properties
hibernate.generate_statistics=true
```

Retrieve `Statistics` from `SessionFactory`:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    emf.unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();
statistics.clear();

try (EntityManager em = emf.createEntityManager()) {
    List<Department> departments = em.createQuery(
        "select d from Department d",
        Department.class
    ).getResultList();

    for (Department department : departments) {
        department.getEmployees().size();
    }
}

System.out.println(
    "Prepared statements: " + statistics.getPrepareStatementCount()
);
System.out.println(
    "Collection fetches: " + statistics.getCollectionFetchCount()
);
System.out.println(
    "Entity fetches: " + statistics.getEntityFetchCount()
);
```

Counters are scoped to `SessionFactory` and can be skewed by concurrent tests, startup SQL, caching, or unrelated association fetches. Isolate tests and reset statistics carefully.

`getPrepareStatementCount()` counts prepared statements prepared by Hibernate; it does not count only collection `SELECT`s. To inspect individual SQL statements, use the `org.hibernate.SQL` logger, `StatementInspector`, datasource proxies, or JDBC tracing tools.

### 21.2. Enable SQL logging

Example configuration:

```properties
hibernate.show_sql=true
hibernate.format_sql=true
```

Or in Spring Boot:

```properties
logging.level.org.hibernate.SQL=DEBUG
```

Enable only in development/test where appropriate. Bind parameter logging can expose emails, personal info, tokens, or sensitive data; never enable it indiscriminately in production.

### 21.3. Measure multiple metrics

A good benchmark should record:

| Metric | Why it matters |
| --- | --- |
| `SELECT` count | Shows whether round-trips decreased |
| Total rows returned | Detects over-fetching |
| Query time and total request time | Measures actual benefit |
| Heap / GC | Large batches may hydrate more objects |
| Lock / transaction duration | Fetch plans can extend unit-of-work time |
| Cache hits / misses | Separates L1/L2 benefit from batch fetching |
| DB CPU and query plan | Large `IN` lists can shift DB cost |

Fewer `SELECT`s does not always mean a faster endpoint if batches are oversized and pull unused data.

## 22. Integration test for collection batch fetching

A test needs a real database and Hibernate mapping. Suppose the fixture seeds 20 departments, each with at least one employee.

```java
@Test
void batchSizeReducesCollectionFetchStatements() {
    SessionFactory sessionFactory =
        emf.unwrap(SessionFactory.class);

    Statistics statistics = sessionFactory.getStatistics();
    statistics.clear();

    try (EntityManager em = emf.createEntityManager()) {
        List<Department> departments = em.createQuery(
            "select d from Department d order by d.id",
            Department.class
        ).getResultList();

        for (Department department : departments) {
            department.getEmployees().size();
        }
    }

    long statements = statistics.getPrepareStatementCount();

    // Do not hardcode an exact query number across all providers/versions.
    assertTrue(statements < 21);
}
```

This is an **illustrative test body**, requiring a JUnit fixture creating `EntityManagerFactory`, seeding data, and isolating `Statistics`. If the database has bootstrap SQL or other fetched associations, adjust assertions accordingly. In real projects, measure specific `SELECT`s using an SQL inspector and compare against a baseline with batch fetching off.

### 22.1. Testing entity proxy batching

Create many employees referencing departments, load employees in one context, then access `getDepartment().getName()`. Measure entity fetch statement counts with `@BatchSize` on `Department`.

Do not assert only `employees.size()`, because that does not initialize department proxies. You must access an attribute requiring proxy initialization.

### 22.2. Testing multiple collection roles

If you have both `Department.employees` and `Project.tasks`, test each role separately. A batch size on one role does not prove the other is optimized.

## 23. Recommended configuration by scenario

| Scenario | Approach to consider |
| --- | --- |
| Entity list then reading one lazy to-one of the same type | `@BatchSize` on target entity |
| Owner list then accessing many collections of the same role | `@BatchSize` on collection |
| Many lazy mappings sharing a similar pattern | `hibernate.default_batch_fetch_size` as baseline |
| Endpoint always needs one small association | `JOIN FETCH` or Entity Graph |
| Endpoint paginates parents and needs page collections | Batch fetching or second query by IDs |
| Need all collections for an owner set loaded from one query | Evaluate `FetchMode.SUBSELECT` |
| Only need counts/summaries | DTO or aggregate query |
| Extremely large collection | Separate paginated child query |
| Only writing many entities | JDBC batching, not `@BatchSize` |

No single fetch strategy fits all use cases. An application might use a moderate global default, `@BatchSize` on a few N+1-prone roles, and query-specific fetch joins/DTOs for endpoints needing fixed data shapes.

## 24. Common misconceptions

### "`@BatchSize` makes the association EAGER"

False. It optimizes loading lazy proxies/collections when accessed; the association can remain `LAZY`.

### "Batch size 16 means Hibernate always loads exactly 16 entities"

False. It is a maximum batch cap per mapping/load conditions. Actual candidate count may be smaller due to caches, already-initialized proxies, or the final batch.

### "`@BatchSize` on Department will batch the employees collection"

Not automatically. Placing the annotation on an entity class configures batch fetching for `Department` entity proxies; to batch `Department.employees` collections, annotate the collection role or configure an appropriate global default.

### "A batch is a JOIN FETCH"

False. Batch fetching typically emits secondary `SELECT`s with multiple IDs/owner keys; `JOIN FETCH` folds the association into the root query.

### "`hibernate.jdbc.batch_size` reduces N+1 SELECTs"

False. That configures JDBC batching for DML writes. Batch fetching uses `@BatchSize` or `hibernate.default_batch_fetch_size`.

### "Simply turning on L2 cache eliminates N+1"

No. L2 cache can reduce database hits for cacheable entities/collections, yet it does not solve all queries and fetch plans.

### "Keeping sessions open longer makes batch fetching more effective"

No. Overly long persistence contexts accumulate objects and stale data. Scope them appropriately.

### "Bigger batch size is always faster"

No. It can over-fetch, inflate bind parameters, heap, and result-processing time.

### "Batch fetching reduces how many rows the database must return"

Not necessarily. It mainly cuts query/round-trip count; total rows depend on the data the application needs to load.

### "A huge collection is split into pages by batch size"

No. Batch size is the number of collection owner keys in a group, not the number of elements inside each collection.

### "If N+1 isn't seen in unit tests, production won't have it"

No. Production data differs in cardinality, caching, session scope, and association access. Measure on representative workloads.

## 25. Process for choosing and rolling out batch size

A practical process:

1. **Identify N+1:** SQL logs show one root query followed by many `SELECT`s of the same shape per ID/owner key.
2. **Identify candidate kind:** entity proxy or collection role.
3. **Choose config scope:** annotation on entity/collection or global default.
4. **Preserve lazy loading:** do not flip associations to `EAGER` merely to cut query count.
5. **Pick an initial batch size:** use a moderate value like 16.
6. **Run with representative data:** include many owners, empty collections, small collections, and large ones.
7. **Measure SQL and rows:** compare baseline, query counts, latency, heap, and DB load.
8. **Tune:** try 8/16/32 or a value fitting DB limits.
9. **Check all fetch paths:** L2 cache, entity graphs, fetch joins, filters, tenants, and pagination.
10. **Document the rationale:** annotations/global settings need documented reasoning to prevent uncontrolled batch-size inflation later.

## 26. Scenario exercises

### Exercise 1 — Collection N+1

There are 40 departments. Load the list once and call `getEmployees().size()` on each department. Without batch fetching, how many `SELECT`s can occur?

**Answer:** Potentially 41: one department `SELECT` and 40 collection `SELECT`s, if all collections start uninitialized and there is no caching/fetch optimization.

### Exercise 2 — Where to place the annotation?

You want to batch `Department` proxies referenced by many `Employee`s. Where do you place `@BatchSize`?

**Answer:** On the `Department` entity class, because that is the entity type whose proxies need batching.

### Exercise 3 — Batching collections

You want to batch `Department.employees` collections across multiple departments. Where do you place the annotation?

**Answer:** On the `employees` collection field/property or configure the global `hibernate.default_batch_fetch_size`.

### Exercise 4 — Batch size 32

There are 10 eligible collections and size is configured to 32. Must Hibernate load 32?

**Answer:** No. There are at most 10 eligible candidates; batch size is a cap, not a mandatory count.

### Exercise 5 — JDBC batch

An application inserts 1,000 employees and wants to batch `INSERT`s. Should it use `@BatchSize`?

**Answer:** No. Use JDBC batching via `hibernate.jdbc.batch_size` and evaluate ID generators/drivers. `@BatchSize` is for lazy read fetching.

### Exercise 6 — Huge collection

One department has 500,000 employees. Does `@BatchSize(size=16)` cause each load to fetch only 16 employees?

**Answer:** No. It loads collections for up to 16 department owners; each collection can still hold hundreds of thousands of employees. Use paginated/count/projection queries if needed.

### Exercise 7 — Closed EntityManager

Departments were queried, `EntityManager` was closed, and only then was `employees` accessed. Can batch size initialize the collection?

**Answer:** No. Lazy collections need an active persistence context; accessing an uninitialized one after context close typically throws `LazyInitializationException`.

### Exercise 8 — JOIN FETCH vs. batch size

An endpoint always needs employees of 5 departments. Should batch size always be used instead of `JOIN FETCH`?

**Answer:** No universal answer. `JOIN FETCH` may take one query for a small set; batch fetching preserves lazy loading and helps with partial access / many owners. Measure SQL and consider pagination/cardinality.

### Exercise 9 — Global default

Setting `hibernate.default_batch_fetch_size=32`. Does this mean every association loads immediately when querying root entities?

**Answer:** No. It is a default for lazy batch fetching; proxies/collections still initialize only when the application needs them, in eligible groups.

### Exercise 10 — Why didn't query count match the formula?

There are 100 collections with batch size 16, yet only 4 `SELECT`s appear instead of 7. Why might that happen?

**Answer:** Some collections might already be initialized, caches might satisfy data, fewer than 100 owners actually needed loading, or some collections were never accessed. The `ceil` formula is only an estimate.

## 27. Official references

- [Hibernate ORM User Guide — Batch fetching](https://docs.hibernate.org/stable/orm/userguide/html_single/#fetching-batch): `@BatchSize`, entity/collection batch fetching, and lazy batch mechanisms.
- [Hibernate ORM Javadoc — `@BatchSize`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/annotations/BatchSize.html): annotation placement, `size` attribute, and batch scope.
- [Hibernate ORM User Guide — Fetching](https://docs.hibernate.org/stable/orm/userguide/html_single/#fetching): lazy/eager fetching, `SELECT`, `JOIN`, subselect, and N+1.
- [Hibernate ORM User Guide — Batch processing](https://docs.hibernate.org/stable/orm/userguide/html_single/#batch): JDBC batching and write batch configurations; contrast with batch fetching.
- [Hibernate ORM Javadoc — `FetchSettings`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/cfg/FetchSettings.html): fetch-related settings including default batch fetch size.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): fetch type, entity graphs, queries, and persistence contexts at the standard level.
- [Jakarta Persistence 3.2 — `FetchType`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/FetchType.html): meaning of `LAZY` and `EAGER` in standard mappings.

`@BatchSize` and `hibernate.default_batch_fetch_size` are Hibernate features/settings, not standard Jakarta Persistence annotations. Consult the User Guide/Javadoc for your exact deployed Hibernate version and verify SQL on your real DBMS/driver.

## Conclusion

`@BatchSize` lets Hibernate **group multiple lazy entity proxies or collections of the same type/role into a single fetch**, typically using a `SELECT` with multiple keys in an `IN` predicate. Place the annotation on an entity class to batch proxies of that entity; place it on a collection to batch that collection role. You can use `hibernate.default_batch_fetch_size` as a global default, then fine-tune individual mappings with distinct workloads.

Batch fetching cuts round-trips and often drastically reduces N+1 `SELECT`s, yet it does not make associations `EAGER`, does not automatically replace `JOIN FETCH`, does not limit element counts inside a collection, and is not JDBC batching for `INSERT`/`UPDATE`/`DELETE`. The right size depends on lazy candidate counts, cardinality, bind parameter limits, caches, memory, and your DBMS. Start with a moderate value, measure SQL/rows/latency on real use cases, and tune accordingly.
