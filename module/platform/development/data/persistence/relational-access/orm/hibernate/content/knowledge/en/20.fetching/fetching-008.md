# FetchMode.SUBSELECT and Conditions Requiring Verification

## 1. The problem: avoiding N+1 when loading collections for multiple parent entities

In Hibernate ORM, an entity often has a collection-valued association. For example, a department has many employees:

```java
@Entity
public class Department {
    @Id
    private Long id;

    private String name;

    @OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
    private List<Employee> employees = new ArrayList<>();
}
```

If an application loads 30 departments and then accesses `department.getEmployees()` one by one, the ordinary `SELECT` strategy can emit:

- One `SELECT` fetching the list of `Department`s.
- One `SELECT` fetching `employees` for each `Department` when its collection initializes.

In total, that can become **1 + 30 SQL statements**. This is a form of the **N+1 select** problem.

Hibernate provides the **`FetchMode.SUBSELECT`** strategy for collections. When multiple parent entities are loaded by the same query and one entity's collection in that group is initialized, Hibernate can use **a secondary query with a subquery re-selecting the parent entities' IDs** to load the corresponding collections for the entire group.

Conceptual example:

```text
Initial query:
  SELECT departments
  WHERE active = true

When accessing one Department's employees:
  SELECT employees
  WHERE department_id IN (
      SELECT id
      FROM departments
      WHERE active = true
  )

Result:
  The employees collections of the Departments in that group
  are loaded together in one secondary SELECT.
```

`FetchMode.SUBSELECT` can cut SQL statement counts compared to `SELECT`-per-collection, yet **it is not a switch you flip to turn every scenario into just two queries**. You need to understand which owner group Hibernate tracks, when collections initialize, `Session` scope, result set sizes, and the actual generated SQL.

After this lesson, you should be able to distinguish `SUBSELECT` from `SELECT`, `BATCH`, and `JOIN`; understand the conditions required for Hibernate to use a query's owner group; recognize why pagination, complex queries, large collections, and the Persistence Context can alter results; and verify behavior using SQL logs and query plans.

## 2. What is FetchMode.SUBSELECT?

`FetchMode.SUBSELECT` is a **Hibernate-specific** fetch strategy applicable to collection-valued associations. It allows Hibernate to load collections for multiple owners via a secondary select conditioned on the query that loaded those owners.

Declaration:

```java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<Employee> employees = new ArrayList<>();
```

These annotations serve different responsibilities:

| Declaration | Responsibility |
|---|---|
| `@OneToMany` | Describes the relationship between `Department` and `Employee` |
| `fetch = FetchType.LAZY` | Declares when the collection must be initialized under Jakarta Persistence semantics |
| `@Fetch(FetchMode.SUBSELECT)` | Selects the SQL strategy Hibernate uses when the collection is loaded |

**`FetchMode.SUBSELECT` is not a value of `FetchType`.** Jakarta Persistence defines `LAZY` and `EAGER` for fetch types, while `SUBSELECT` is a Hibernate fetch mode option.

### Distinguishing from @Subselect

The two feature names look quite similar:

- `@Fetch(FetchMode.SUBSELECT)`: strategy for fetching collections across multiple owners.
- `@Subselect`: Hibernate annotation used to map an entity from an SQL `SELECT` statement embedded in the mapping.

They solve two completely different problems. `FetchMode.SUBSELECT` does not create a read-only entity, does not create a database view, and does not replace `@Subselect`.

## 3. Complete mapping example

Suppose there are two tables:

```sql
CREATE TABLE departments (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    active BOOLEAN NOT NULL
);

CREATE TABLE employees (
    id BIGINT PRIMARY KEY,
    department_id BIGINT NOT NULL
        REFERENCES departments(id),
    full_name VARCHAR(150) NOT NULL
);

CREATE INDEX ix_employees_department_id
    ON employees(department_id);
```

`Department` entity:

```java
package com.example.organization;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "departments")
public class Department {

    @Id
    private Long id;

    private String name;
    private boolean active;

    @OneToMany(
        mappedBy = "department",
        fetch = FetchType.LAZY
    )
    @Fetch(FetchMode.SUBSELECT)
    private List<Employee> employees = new ArrayList<>();

    protected Department() {}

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

`Employee` entity:

```java
package com.example.organization;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "employees")
public class Employee {

    @Id
    private Long id;

    private String fullName;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "department_id", nullable = false)
    private Department department;

    protected Employee() {}

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }
}
```

In this example, `Employee.department` is the side owning the foreign key; `Department.employees` is the inverse side because of `mappedBy`. `@Fetch(FetchMode.SUBSELECT)` is placed on `Department`'s collection.

`FetchMode.SUBSELECT` is typically used with eligible collection mappings such as `@OneToMany`, `@ManyToMany`, or `@ElementCollection`. Always verify the SQL and semantics of the specific mapping.

## 4. How it works through a query

The application loads active departments:

```java
List<Department> departments = session.createQuery(
    "from Department d where d.active = true",
    Department.class
).getResultList();
```

At this point, the `employees` collection remains `LAZY`. No SQL fetching employees needs to run yet.

When the application accesses:

```java
Department first = departments.get(0);
int employeeCount = first.getEmployees().size();
```

Hibernate can issue one secondary select to retrieve employees for **the group of `Department`s loaded by the preceding query**.

Illustrative SQL:

```sql
SELECT d.id, d.name, d.active
FROM departments d
WHERE d.active = true;

SELECT e.department_id, e.id, e.full_name
FROM employees e
WHERE e.department_id IN (
    SELECT d.id
    FROM departments d
    WHERE d.active = true
);
```

Actual SQL may differ in aliases, joins, parameters, query wrapping, and syntax depending on Hibernate version, dialect, filters, pagination, and the initial query. This is an **explanatory model**, not a fixed SQL string.

Key points:

- Hibernate does not need to emit a separate query for each `Department` in the group.
- The subquery condition represents the set of owners loaded by the prior query.
- When one owner's collection in the group is initialized, Hibernate can initialize the corresponding collections for the remaining owners in that group.
- Subsequent collection accesses can use the already-initialized data in the Persistence Context without re-querying the collection.

`SUBSELECT` is a **secondary select**, not an immediate `JOIN` on the first query. The parent query still runs first; the collection query runs only when a collection needs initialization. This preserves `LAZY` timing while avoiding multiplying parent rows in the first query's result set as some join fetches do.

## 5. Crucial condition: owners must be loaded in an eligible query group

`SUBSELECT` fetching relies on metadata about the query that loaded the owners. Typical case:

```java
List<Department> departments = session.createQuery(
    "from Department d where d.active = true",
    Department.class
).getResultList();

// Access collection in the same Session.
departments.get(0).getEmployees().size();
```

Things to verify:

1. Were the owners actually loaded from the same Hibernate query?
2. Is the collection initialized within the **same Session / Persistence Context**?
3. Was the collection already initialized earlier?
4. Did the owner query use HQL/JPQL, Criteria, or some special loading path?
5. Are pagination, filters, joins, or native SQL causing the generated subselect to differ from expectations?

### What if owners are loaded one by one with find()?

```java
Department a = session.find(Department.class, 1L);
Department b = session.find(Department.class, 2L);

a.getEmployees().size();
b.getEmployees().size();
```

Do not assume this scenario achieves the same effect as loading the whole group via an HQL query. `find()` loads each owner by identifier and does not necessarily form the same subselect fetch group as a query returning multiple owners.

When loading by individual IDs, **batch fetching** may be a more suitable strategy. Enable SQL logs and measure query counts on your exact Hibernate version rather than guessing from annotations.

### What if owners come from different queries?

```java
List<Department> active = session.createQuery(
    "from Department d where d.active = true",
    Department.class
).getResultList();

List<Department> inactive = session.createQuery(
    "from Department d where d.active = false",
    Department.class
).getResultList();
```

The two owner sets were loaded by two separate queries. Do not assume collections from both sets will always be combined into a single fetch. Subselect fetching ties to **the query result batch** tracked by Hibernate; each group can emit its own secondary select.

## 6. How does SUBSELECT prevent N+1?

Suppose a query retrieves `N` departments and the application accesses collections for all of them:

### Standard SELECT fetching

```text
SELECT departments ...          1 query
SELECT employees WHERE dept=1   1 query
SELECT employees WHERE dept=2   1 query
...
SELECT employees WHERE dept=N   1 query

Total: 1 + N queries
```

### SUBSELECT fetching

```text
SELECT departments ...                    1 query
SELECT employees WHERE dept_id IN
    (SELECT id FROM departments ...)      1 query

Typical total: 2 queries
```

This is the standout benefit when a page or use case needs the collection for **many owners loaded in the same query**.

### Do not treat "two queries" as an absolute guarantee

Total SQL statements can differ when:

- Multiple collection roles are accessed.
- Owners originate from multiple different queries.
- A collection was already initialized earlier.
- Entities/collections are served from cache.
- Other associations also require separate queries.
- Hibernate must run additional SQL due to mappings or inheritance.

`SUBSELECT` reduces query counts for a specific collection group; it does not eliminate all N+1 across an entire object graph.

## 7. Comparing SELECT, SUBSELECT, BATCH, and JOIN

| Strategy | How it loads | Strengths | Limitations |
|---|---|---|---|
| **SELECT** | Each collection loads with a separate `SELECT` on access | Simple, loads only collections actually needed | Can cause N+1 |
| **SUBSELECT** | One secondary `SELECT` loads collections for the owner group from the prior query | Cuts query count when collections are needed for many owners in the group | Can load more collections than needed |
| **BATCH** | One `SELECT` loads collections for up to a batch of owners via an `IN`-list | Flexible for scattered owner loads; bounds batch size | Can emit multiple batch queries |
| **JOIN** | Uses SQL `JOIN` to fetch owners and collection elements in one query | Can load collections immediately in one round-trip | Multiplies result rows; pagination and multiple collections can get complex |

### BATCH example

Hibernate annotation:

```java
import org.hibernate.annotations.BatchSize;

@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
@BatchSize(size = 20)
private List<Employee> employees = new ArrayList<>();
```

When one owner's collection is accessed, Hibernate can group pending uninitialized collections of the same owner type in the Persistence Context into batches of up to 20 owners:

```sql
SELECT e.*
FROM employees e
WHERE e.department_id IN (?, ?, ?, ...);
```

`BATCH` generally fits when:

- Owners are loaded in varied ways, including individual lookups.
- The application accesses only a subset of collections among managed owners.
- You want to bound how many collections are loaded per query.

### JOIN fetch example

```java
List<Department> departments = session.createQuery(
    "select distinct d " +
    "from Department d " +
    "left join fetch d.employees " +
    "where d.active = true",
    Department.class
).getResultList();
```

`JOIN` fetch can retrieve collections immediately with the query. Yet if each `Department` has many `Employee`s, the SQL result will have many rows repeating `Department` data. Hibernate has to merge them into entities/collections in memory.

Do not default to `JOIN`-fetching multiple bag collections simultaneously; some mappings hit multiple-bag-fetch errors or produce huge Cartesian products.

## 8. SUBSELECT and FetchType.LAZY

A common declaration:

```java
@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<Employee> employees = new ArrayList<>();
```

`FetchType.LAZY` indicates the collection does not need to be loaded immediately when `Department` is fetched. `FetchMode.SUBSELECT` selects how Hibernate loads the collection when it initializes.

### LAZY does not guarantee zero SQL

Operations such as:

```java
department.getEmployees().size();
department.getEmployees().iterator().hasNext();
department.getEmployees().stream().count();
```

can initialize the collection and emit SQL, depending on collection type and operation. Merely calling the getter to obtain the wrapper/proxy may not hit the database yet; accessing its contents typically triggers initialization.

### EAGER is not a substitute

Switching to `FetchType.EAGER` does not cleanly solve N+1. The provider must guarantee eager data is ready per mapping semantics, yet the concrete SQL strategy may still emit multiple queries or joins. **Do not flip all `LAZY` mappings to `EAGER` just to avoid `LazyInitializationException` or N+1.**

## 9. SUBSELECT applies to collections, not all associations

`FetchMode.SUBSELECT` is normally used with collection associations:

- `@OneToMany`.
- `@ManyToMany`.
- `@ElementCollection`.

Do not treat it as a general option for `@ManyToOne` or `@OneToOne`. Entity-valued to-one associations have other strategies like `SELECT`, `JOIN`, and batch fetching depending on mapping/version.

Example:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;
```

Do not put `@Fetch(FetchMode.SUBSELECT)` on a to-one field expecting Hibernate to batch-load a group of `Department`s the same way as a collection. When optimizing many to-one references, look at entity batch fetching or appropriate join fetches.

## 10. When can SUBSELECT load too much data?

Suppose a query fetches 500 `Department`s:

```java
List<Department> departments = session.createQuery(
    "from Department d where d.region = :region",
    Department.class
)
.setParameter("region", "NORTH")
.getResultList();
```

The application only needs the employee list for **one single `Department`**, the first one:

```java
List<Employee> employees =
    departments.get(0).getEmployees();
```

With `SUBSELECT`, initializing one collection can load collections for the entire group of 500 `Department`s. This can cause:

- Reading far more rows than needed.
- Higher network transfer volume.
- Higher memory and more managed entities/collections in the Persistence Context.
- Longer hydration and subsequent dirty-checking times.
- A secondary query producing a huge, hard-to-control result.

### How to decide

`SUBSELECT` fits when the use case genuinely needs collections for most or all owners in the group. If you frequently need collections for only a few owners, `BATCH` with an appropriate batch size or a separate query by ID can be more efficient.

Do not count only queries. Measure:

- Rows returned.
- Bytes transferred.
- Database execution time.
- Hibernate entity hydration time.
- Managed entities/collections count.
- Heap and GC during the request/job.

**Two massive queries can cost more than many small queries**, depending on data size and query plans.

## 11. SUBSELECT and pagination: verify the actual SQL

A paginated screen:

```java
List<Department> page = session.createQuery(
    "from Department d " +
    "where d.active = true " +
    "order by d.name, d.id",
    Department.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

Then accessing the collection:

```java
page.get(0).getEmployees().size();
```

Never assume the secondary subselect will always:

- Fetch only the exact 20 owners on the page.
- Preserve every filter/ordering identically to the original query across all versions.
- Avoid repeating parts of a complex query.
- Be optimized by the database as well as a simple ID-list query.

Hibernate needs to reuse owner query information to build the subselect; actual SQL may embed parts of the owner query and be affected by pagination, dialect, and version.

### Points to observe

1. Does the parent query have `LIMIT`/`OFFSET` or dialect-specific pagination syntax?
2. Does the secondary select use the page's ID set or execute a differently shaped subquery?
3. Does the owner query join multiple tables or use `DISTINCT`?
4. Does the database produce a good query plan for the subselect?
5. When a page is empty or has few results, does collection fetching emit unneeded SQL?
6. Is the actual child count across the 20 owners excessively large?

If a screen needs only a small page and collections can be huge, **DTO projections or separate paginated child queries** usually control data better than initializing full collections.

## 12. Subselect queries can repeat complex predicates

Suppose the owner query is:

```java
List<Department> departments = session.createQuery(
    "select distinct d " +
    "from Department d " +
    "join d.company c " +
    "where c.country = :country " +
    "and d.active = true " +
    "and exists (" +
    "  select 1 from Employee e " +
    "  where e.department = d and e.fullName like :prefix" +
    ")",
    Department.class
)
.setParameter("country", "VN")
.setParameter("prefix", "Nguyen%")
.getResultList();
```

When the collection initializes, the secondary query may need to include the owner set inside the subselect predicate. Thus, part of the complex query logic can reappear in SQL.

Impact:

- The database may have to optimize a long subquery.
- Joins/`EXISTS`/filters may be re-evaluated.
- The secondary select's query plan may differ from the parent query's.
- Parameter bindings and session filters must be preserved accurately per provider.

Inspect SQL logs and `EXPLAIN`/query plans on your real database. If the repeated subquery is too expensive, `BATCH` or a separate child query by ID list may be better.

## 13. Session and Persistence Context must remain valid when the collection initializes

`SUBSELECT` is a lazy collection-fetching strategy, so collections must be initialized while Hibernate still has an active Persistence Context and the required owner-query metadata.

Example:

```java
Department department;

try (Session session = sessionFactory.openSession()) {
    department = session.find(Department.class, 1L);
}

// Session is closed.
department.getEmployees().size();
```

If the collection was not initialized before the `Session` closed, accessing it afterwards can cause `LazyInitializationException`.

### Do not solve the error by always enabling EAGER

Instead of loading every collection upfront:

- Choose clear transaction/service boundaries.
- Build DTOs inside the transaction when returning data.
- Use fetch joins/entity graphs for specific use cases.
- Use `SUBSELECT` or `BATCH` when lazy collections need grouped loading.

`SUBSELECT` **does not allow lazy collections to query the database after the `Session` closes**.

## 14. Multiple collections on the same entity: each role is a separate problem

Suppose `Department` has:

```java
@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<Employee> employees = new ArrayList<>();

@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<DepartmentProject> projects = new ArrayList<>();
```

If the application accesses both `employees` and `projects`, do not expect a single secondary query to load both collection roles. Each collection has its own table/relationship and data; Hibernate may need one secondary query per role.

If each `Department` has 50 employees and 100 projects, initializing both collections across 100 `Department`s can load:

- 5,000 employee rows.
- 10,000 project-link rows.

A low SQL query count does not mean small data. Consider splitting queries/use cases or selecting only needed columns via projections.

### Multiple bag fetch vs. SUBSELECT

The error/limitation when join-fetching multiple bags is a separate issue. `SUBSELECT` avoids joining multiple collections into the same result set, yet it can still load large data volumes and emit multiple secondary queries. Do not treat it as an excuse to initialize the entire object graph on every screen.

## 15. What if a collection is already initialized?

If a collection is already initialized in the same Persistence Context:

```java
List<Employee> employees = department.getEmployees();
employees.size(); // Initializes the first time.
employees.size(); // Uses the already-loaded collection.
```

Subsequent accesses generally do not re-load the collection via `SUBSELECT`. Hibernate tracks initialized state inside the collection wrapper.

If child data changes from another `Session` after the collection initialized, `SUBSELECT` does not automatically refresh the collection. You need refresh/clear/reload aligned with transactions and caches; **`FetchMode.SUBSELECT` is an initial-load strategy, not a real-time sync mechanism**.

Similarly, if the collection is served from the second-level cache, SQL counts may differ from expectations. Never assume from the annotation alone that the database definitely executed a secondary select.

## 16. Filters, soft deletes, and multi-tenancy: owner/child conditions must hold

An application may use:

- Hibernate filters.
- Soft-delete conditions.
- Tenant discriminators or schema/database per tenant.
- Status restrictions.
- Security/visibility predicates.

When `SUBSELECT` fetches a collection, verify that **both the owner set and visible children** remain accurate in the secondary query.

For instance, `Department` is loaded only for a tenant:

```java
List<Department> departments = session.createQuery(
    "from Department d where d.tenantId = :tenantId",
    Department.class
)
.setParameter("tenantId", tenantId)
.getResultList();
```

The `employees` collection must also carry appropriate tenant/ownership predicates. Do not rely solely on the owner subselect to protect children if data and mappings allow cross-tenant references.

Hibernate filters, `@SQLRestriction`, soft deletes, and multi-tenancy have version-specific semantics. **Inspect the secondary select SQL and verify data permissions at the database**, especially when this forms a security boundary.

## 17. @BatchSize is often an alternative worth comparing

`SUBSELECT` fits when Hibernate has an owner group from a query. `BATCH` works differently:

```java
@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
@BatchSize(size = 16)
private List<Employee> employees = new ArrayList<>();
```

When one collection initializes, Hibernate can select pending collections of the same role in the Persistence Context and load up to a batch using an `IN`-list.

### Comparison by use case

| Use case | SUBSELECT | BATCH |
|---|---|---|
| Load 100 `Department`s via one query, then need employees for nearly all | Usually worth trying | Requires multiple batch queries per size |
| Load 100 `Department`s yet access employees of only 2 `Department`s | Can over-fetch heavily | Loads only a small group around requested collection |
| Load owners individually via `find()` | Should not assume the same subselect grouping | Usually more suitable |
| Very complex owner query | Secondary SQL may repeat expensive subquery | `IN`-list by ID can be simpler |
| Need to cap owner count per secondary query | No equivalent batch-size knob on this annotation | Configurable batch size |

`@BatchSize` can go on an entity to batch entity proxies or on a collection role to batch collections. Usage and effects must be distinguished by annotation placement.

## 18. When should you use JOIN fetch instead of SUBSELECT?

If a screen always needs employees for a single `Department`, a `JOIN` fetch can be simple:

```java
Department department = session.createQuery(
    "select d from Department d " +
    "left join fetch d.employees " +
    "where d.id = :id",
    Department.class
)
.setParameter("id", departmentId)
.uniqueResult();
```

Pros:

- One query retrieves owner and collection.
- No waiting for lazy initialization.
- No secondary subselect needed.

However, if loading multiple `Department`s:

```java
select distinct d
from Department d
left join fetch d.employees
where d.active = true
```

SQL can return multiple rows for the same `Department`. When paginating over collection fetch joins, Hibernate/databases require special handling; some configurations log warnings and paginate in memory, loading huge data.

**`SUBSELECT` avoids multiplying parent rows in the initial owner query**, at the cost of a secondary query that may load collections for the entire group. The choice depends on owner count, child count, pagination, and query plans.

## 19. SUBSELECT and EntityGraph / Fetch Profiles

Jakarta Persistence `EntityGraph` lets a use case specify associations to fetch:

```java
EntityGraph<Department> graph =
    entityManager.createEntityGraph(Department.class);
graph.addAttributeNodes("employees");

Department department = entityManager.find(
    Department.class,
    departmentId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

`EntityGraph` specifies **which attributes must be fetched** under JPA semantics; it is not portable syntax to mandate `FetchMode.SUBSELECT`. The provider chooses an appropriate SQL execution strategy.

Hibernate Fetch Profiles are also a Hibernate-specific mechanism to choose how to fetch per use case. When using these alongside `@Fetch` annotations, check **which strategy actually gets applied** to the running query.

Do not assume `EntityGraph` requests `SUBSELECT` or uniformly overrides every mapping fetch strategy.

## 20. Native SQL and DTO projections are not default SUBSELECT scenarios

`SUBSELECT` fetching relies on metadata about Hibernate-managed owner entities and the query that loaded the owner group.

If an application runs a native query returning a DTO:

```java
List<DepartmentRow> rows = session.createNativeQuery(
    "select id, name from departments where active = true",
    DepartmentRow.class
).getResultList();
```

`DepartmentRow` is not an owner entity with a managed collection per mapping. There is no reason to expect `@Fetch(FetchMode.SUBSELECT)` on `Department` to apply automatically.

If a native query returns the `Department.class` entity, Hibernate can manage hydrated entities, yet whether `SUBSELECT` works as with an HQL entity query **must be verified against your version, query mapping, and supplied metadata**. Do not rely on assumptions.

With DTOs/projections, if employees are needed, you can:

- Write a separate query fetching employee rows for the set of department IDs.
- Use an aggregate DTO query.
- Batch by ID list.
- Use native SQL/CTEs when a special query shape is needed.

## 21. SQL logs and query plans are the evidence to inspect

Adding an annotation does not prove `SUBSELECT` is helping. Inspect:

### 21.1. Enable SQL logging in development

Spring Boot / Hibernate 6 example:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

In other environments, configure the corresponding loggers. Bind parameter logging may contain personal information; enable it only in controlled environments.

### 21.2. SQL pattern to expect

For the owner query:

```sql
SELECT d.id, d.name, d.active
FROM departments d
WHERE d.active = ?;
```

After accessing the collection:

```sql
SELECT e.department_id, e.id, e.full_name
FROM employees e
WHERE e.department_id IN (
    SELECT d.id
    FROM departments d
    WHERE d.active = ?
);
```

If actual logs show:

```text
SELECT departments ...
SELECT employees WHERE department_id = ?
SELECT employees WHERE department_id = ?
SELECT employees WHERE department_id = ?
...
```

then `SUBSELECT` may not have applied to the owner group as expected, the collection was loaded via another path, or another mapping/fetch override took precedence.

### 21.3. Inspect query plans

On the target database, use tools such as `EXPLAIN` or `EXPLAIN ANALYZE` (careful since `ANALYZE` executes the statement in some DBMSs).

Check:

- Does the owner subquery use an appropriate index?
- Does the join/filter on the child use the `department_id` index?
- Are there large sorts, hashes, materializations, or scans?
- Do estimated rows diverge sharply from actual rows?
- Does the secondary query re-read a large portion of the parent table?
- Does loading full collections exceed what the use case needs?

Sometimes `BATCH` with an `IN`-list or a separate child query has a better query plan than `SUBSELECT`, even with more queries.

## 22. Conditions to verify before choosing SUBSELECT

| Condition to verify | Specific question | Sign of poor fit |
|---|---|---|
| **Owner query grouping** | Were owners loaded by the same query? | Loading owners individually across multiple `find` calls |
| **Session scope** | Are collections initialized in the same Persistence Context? | Accessed after `Session` has closed |
| **Collection usage ratio** | How many owners in the group need their collections? | Only 1/100 collections needed |
| **Owner set size** | How many entities does the owner query return? | Thousands of owners with large collections |
| **Children per owner** | What is the total child count across the group? | Secondary select result is huge |
| **Query complexity** | Does the owner query have complex joins/`EXISTS`/filters? | Expensive repeated subquery |
| **Pagination** | Does the secondary SQL bound strictly to the page? | Loads children for off-page owners or bad query plan |
| **Multiple collections** | Are multiple collection roles accessed? | Multiple large secondary queries |
| **Caching** | Are L2/query caches affecting measurements? | False conclusions from one run's SQL count |
| **Native queries / fetch overrides** | How were owners loaded? | Annotation does not apply as expected |
| **Database indexes** | Are FKs and filter predicates indexed? | Full scan on child table |
| **Concurrency / consistency** | Can collections change while queries run? | Snapshot expectations without matching isolation |

Not all conditions are strict requirements of the annotation; these are points to verify to understand real-world scope and effectiveness.

## 23. Testing SUBSELECT with a small scenario

Create 3 `Department`s:

```text
Department 1: 2 employees
Department 2: 3 employees
Department 3: 1 employee
```

Query all `Department`s:

```java
List<Department> departments = session.createQuery(
    "from Department order by id",
    Department.class
).getResultList();
```

Before accessing the collection, confirm `LAZY`:

```java
boolean initialized = Hibernate.isInitialized(
    departments.get(0).getEmployees()
);
```

In tests, you can use `org.hibernate.Hibernate.isInitialized(...)` to observe collection state. Do not call `size()` before checking, because that operation can trigger initialization.

Afterwards:

```java
int total = departments.get(0).getEmployees().size();
```

Observe:

- Is there a separate query fetching employees?
- Does the secondary query use an owner-set subquery?
- Are collections of the other `Department`s initialized together?
- Does accessing the second `Department`'s collection emit extra SQL?

You can verify further:

```java
for (Department department : departments) {
    System.out.println(
        department.getId() + ": " + department.getEmployees().size()
    );
}
```

If collections for the whole group were initialized by the secondary select, this loop typically emits no collection query per owner.

### Comparing with SELECT and BATCH

Create three separate mapping/test variants:

1. No `@Fetch(SUBSELECT)` and no batch size.
2. With `@Fetch(FetchMode.SUBSELECT)`.
3. With `@BatchSize(size = 2)`.

Run with the same data, same owner query, and same access pattern. Measure **SQL count, row count, duration, heap**. Never measure only a single run's timing; warm-up and caches can skew results.

## 24. Common mistakes when using SUBSELECT

### Mistake 1: Thinking SUBSELECT always reduces queries to exactly two

With multiple collection roles, multiple owner groups, other queries, or other associations, total SQL counts can be higher. `SUBSELECT` affects only the configured collection mapping.

### Mistake 2: Loading owners one by one and expecting one shared subselect

Individual `find()` calls do not necessarily establish the same owner group as one query returning multiple entities. Consider `BATCH` if owners are loaded individually.

### Mistake 3: Accessing one collection yet loading a huge group

`SUBSELECT` can initialize collections for the entire owner group. Measure child row counts; if only one collection is needed, use batching or a separate query.

### Mistake 4: Thinking LAZY and SUBSELECT conflict

No. `LAZY` describes when the collection is required; `SUBSELECT` describes the SQL strategy when initializing the collection.

### Mistake 5: Thinking SUBSELECT is a JOIN

No. It is a secondary select with an owner subquery; it does not retrieve parent and child in the same initial result set.

### Mistake 6: Using it for @ManyToOne or @OneToOne

Do not treat `SUBSELECT` as a general strategy for every association. Stick to supported collection mappings.

### Mistake 7: Forgetting a closed Session

`SUBSELECT` does not fix `LazyInitializationException`. Lazy collections still need an active Persistence Context to initialize.

### Mistake 8: Not checking pagination and query plans

Subqueries can repeat complex owner queries or produce unexpected SQL. Inspect SQL logs and real query plans.

### Mistake 9: Assuming an initialized collection stays automatically updated

No. `FetchMode` affects only initial collection loading; subsequent data changes require refresh/reload per transactions and caches.

### Mistake 10: Counting only queries

Two huge queries loading millions of child rows can be slower than many small queries. Measure data volume, memory, and DB work.

## 25. Guide for choosing a strategy per use case

| Use case | Strategy to try first | Reason |
|---|---|---|
| List page of 50 `Department`s needing employees for most `Department`s | `SUBSELECT` | One secondary query can load collections for the owner group |
| Report loading 1,000 `Department`s yet showing employees for only 3 selected `Department`s | `BATCH` or separate query | Avoids loading collections for all 1,000 owners |
| Opening detail of one `Department` always needing employees | `JOIN` fetch or entity graph | One owner, collection needed immediately |
| Owners loaded individually by ID across multiple service calls | `BATCH` | Does not depend on one shared owner query |
| Only needing employee totals per `Department` | DTO projection with `COUNT`/`GROUP BY` | Avoids hydrating full `Employee`s |
| Collection with tens of thousands of children | Separate paginated child query | Avoids loading entire collection |
| Multiple large collections on the same owner | Separate queries/projections per use case | Avoids loading huge object graph |
| Owner query has complex conditions and expensive subquery | `BATCH` or child query by ID | Can yield simpler query plan |

### No single fetch mode fits every screen

One mapping can serve many different use cases:

- Detail screens need one collection.
- List screens need collections for multiple owners.
- Reports need only aggregates.
- Mobile APIs need only a few fields.

You can keep associations `LAZY` by default and pick fetch plans per use case via query fetch joins, `EntityGraph`, batch fetching, or `SUBSELECT` when appropriate. If a completely different query shape is needed, a DTO projection is usually clearer.

## 26. Comprehensive practice exercise

Build a company organization page:

- Load a list of `Department`s by active status.
- Each `Department` has an `employees` collection.
- Some `Department`s have very many employees.
- The main page shows department name and employee count; the detail page shows a paginated employee list.

### Part A — SUBSELECT for a list needing full collections

1. Map `Department.employees` as `LAZY`.
2. Add `@Fetch(FetchMode.SUBSELECT)`.
3. Query 20 `Department`s.
4. Access `employees` for all 20 `Department`s.
5. Observe SQL statement count and secondary select.

### Part B — Only count needed

Instead of initializing the collection:

```java
List<Object[]> counts = session.createQuery(
    "select d.id, count(e.id) " +
    "from Department d " +
    "left join d.employees e " +
    "where d.active = true " +
    "group by d.id",
    Object[].class
).getResultList();
```

Compare data volume and duration against loading entire collections and calling `size()`. When a use case needs only counts, a projection is usually more appropriate.

### Part C — Child pagination

Write a separate query fetching employees for one `Department`:

```java
List<Employee> page = session.createQuery(
    "from Employee e " +
    "where e.department.id = :departmentId " +
    "order by e.fullName, e.id",
    Employee.class
)
.setParameter("departmentId", departmentId)
.setFirstResult(0)
.setMaxResults(25)
.getResultList();
```

No need to initialize all of `Department.employees` just to render the first 25 rows.

### Part D — Compare with BATCH

Switch `SUBSELECT` to `@BatchSize(size = 10)`. Load `Department`s across multiple queries or individual `find()` calls by ID and access `employees`. Compare query count and total rows against `SUBSELECT`.

### Part E — Verify Session lifecycle

1. Query `Department` inside a `Session`.
2. Close the `Session` before accessing `employees`.
3. Observe lazy initialization failure.
4. Fix by initializing the collection within the transaction or converting to a DTO before closing the `Session`.

## 27. Self-check questions

1. How does `FetchMode.SUBSELECT` differ from `FetchType.LAZY`?
2. Why can loading multiple `Department`s in one query and then accessing collections reduce N+1?
3. Why shouldn't loading `Department`s one by one with `find()` be assumed to have the same effect?
4. How does `SUBSELECT` differ from `BATCH` in determining the owner set?
5. Why can `SUBSELECT` load too much data when only one owner's collection is needed?
6. Does `SUBSELECT` allow accessing a collection after the `Session` closes?
7. Why can `JOIN` fetching cause row multiplication or pagination issues?
8. If the owner query has multiple joins/filters/`EXISTS`, what must be inspected on the secondary select?
9. Once a collection is initialized, do data changes from another `Session` update it automatically?
10. If only employee counts are needed, why can a DTO projection outperform `SUBSELECT`?

Hints: (1) `LAZY` is timing, `SUBSELECT` is an SQL strategy; (2) one secondary query can load collections for the entire owner group; (3) lacks the same owner-query grouping; (4) `SUBSELECT` uses a subquery from the owner query, `BATCH` uses a batch of IDs in an `IN`-list; (5) it can initialize collections for the whole group; (6) no; (7) each child creates a result row and pagination over collection fetches is complex; (8) generated SQL and query plan; (9) no; (10) avoids hydrating full child entities.

## 28. Principles to remember

1. **`FetchMode.SUBSELECT` is a Hibernate-specific strategy for collection fetching**, commonly used to avoid N+1 when multiple owners are loaded by the same query.
2. **`LAZY` and `SUBSELECT` answer two different questions:** when the collection must initialize and what SQL Hibernate uses to load it.
3. **Owner query grouping is an essential condition to understand.** Never assume loading owners individually via `find()` behaves identically to one query returning multiple owners.
4. **Initializing collections for the entire owner group** can cut query counts while loading more data than needed.
5. **`SUBSELECT` differs from `BATCH`:** `SUBSELECT` uses an owner-query subquery; `BATCH` groups owner IDs into an `IN`-list by batch size.
6. **`SUBSELECT` differs from `JOIN` fetch:** it emits a secondary select, avoiding parent row multiplication in the initial query while still potentially producing large result sets.
7. **Pagination, complex queries, filters, caches, and native queries must be verified with real SQL.** Annotations do not replace query plans.
8. **The Persistence Context must remain valid when lazy collections initialize.** `SUBSELECT` does not fix collections accessed after `Session` close.
9. **No single fetch mode suits every use case.** Use DTOs/projections for aggregates and paginated queries for large collections.
10. **Measure both query count and row counts, duration, memory, and DB work.** Fewer queries does not automatically mean faster.

When considering `FetchMode.SUBSELECT`, answer four questions: **"Did the owners come from the same query?", "How many owners' collections does the use case need?", "Will the secondary SQL bloat due to pagination/filters/complex queries?", and "Is the query plan genuinely better than `BATCH`/`SELECT`?"**. Verifying these on your project's Hibernate version and database tells you whether `SUBSELECT` is the right fetch strategy.

### Official references

- [Hibernate ORM User Guide — Fetching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching)
- [Hibernate ORM User Guide — Fetching strategies](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching-strategies)
- [Hibernate ORM User Guide — Batch fetching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching-batch)
- [Hibernate ORM User Guide — Subselect fetching](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#fetching-subselect)
- [Hibernate ORM Javadocs — Fetch](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/annotations/Fetch.html)
- [Hibernate ORM Javadocs — FetchMode](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/annotations/FetchMode.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
