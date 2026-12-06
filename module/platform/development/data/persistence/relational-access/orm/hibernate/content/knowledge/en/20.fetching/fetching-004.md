# N+1 in Both Single-Valued and Collection-Valued Relationships in Hibernate

## 1. What is the N+1 problem?

The **N+1 query problem** occurs when an application runs one query to retrieve a list of root entities and then issues an additional query for each entity or accessed association. If there are N root entities, the total number of queries often becomes **1 + N** instead of a small, predictable count.

For example, suppose there are 100 employees. The application retrieves the employee list with one `SELECT`, then iterates through each employee to read their department name:

```java
List<Employee> employees = em.createQuery(
        "select e from Employee e order by e.id",
        Employee.class
    )
    .getResultList();

for (Employee employee : employees) {
    System.out.println(employee.getDepartment().getName());
}
```

If the `department` association is not yet loaded and Hibernate has to initialize it individually for each employee, the SQL can look like:

```sql
-- 1. Fetch the list of employees.
SELECT e.id, e.full_name, e.department_id
FROM employees e
ORDER BY e.id;

-- Subsequent SELECTs fetch unloaded departments.
SELECT d.id, d.name
FROM departments d
WHERE d.id = ?;

SELECT d.id, d.name
FROM departments d
WHERE d.id = ?;
```

If 100 employees reference 100 different departments and no cache satisfies them, there can be 1 root query plus 100 association queries. If many employees reference the same department, the first-level cache can reduce the `SELECT` count down to the number of **distinct department IDs**. Hence, N+1 is a potential behavior pattern; the actual query count also depends on the data, persistence context, caches, and fetch plan.

N+1 does not appear only with single-valued relationships such as `@ManyToOne` or `@OneToOne`. It is also common with `@OneToMany` and `@ManyToMany` collections, when an application fetches multiple parent entities and then accesses each entity's collection one by one.

## 2. Why does N+1 cause slowdowns?

A single `SELECT` may be fast, yet many round-trips between the application and the database create cumulative overhead:

- **Network latency:** each query typically requires a round-trip exchange between the JDBC client and the database.
- **Parse/plan/execute:** the database has to process many statements or many prepared statement executions.
- **Connection and driver overhead:** numerous JDBC operations increase application-tier overhead.
- **Fragmented data loading:** small `SELECT`s miss opportunities to join or batch.
- **Unpredictable scaling as data grows:** code that runs fine with 5 entities becomes noticeably slow with hundreds or thousands.

N+1 is usually not a syntax error or a mapping bug. It is a **data-loading plan problem**: the code asked for an object graph, and the ORM fetched parts of that graph using too many separate SQL queries.

## 3. Single-valued relationships: N+1 with `@ManyToOne`

### 3.1. Employee–Department example

An employee belongs to a department; a department can have many employees:

```mermaid
erDiagram
    DEPARTMENT ||--o{ EMPLOYEE : contains
    DEPARTMENT {
        bigint id PK
        varchar name
    }
    EMPLOYEE {
        bigint id PK
        varchar full_name
        bigint department_id FK
    }
```

Mapping:

```java
@Entity
@Table(name = "departments")
public class Department {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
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
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false)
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

With `FetchType.LAZY`, Hibernate can hold a proxy or lazy reference for `Department`. When code accesses `getName()`, the proxy may be initialized and emit a `SELECT`.

```java
List<Employee> employees =
        em.createQuery("select e from Employee e", Employee.class)
          .getResultList();

for (Employee employee : employees) {
    System.out.println(employee.getDepartment().getName());
}
```

If the list has N employees and each references a distinct `Department`, the SQL pattern is typically:

```text
1 SELECT fetching N Employees
N SELECTs fetching corresponding Departments
--------------------------------
Total: 1 + N SELECTs
```

### 3.2. Query count can be less than N

Suppose 100 employees belong to only 4 departments. Within the same persistence context, Hibernate usually needs to initialize each `Department` identity only once. When other employees reference an already-managed ID, Hibernate can reuse that same instance from the first-level cache.

The query count can be around:

```text
1 SELECT fetching Employees
4 SELECTs fetching 4 distinct Departments
-------------------------------
Total: 1 + 4 SELECTs
```

This is still an N+1 pattern structurally in the code, though the specific data and cache make the association `SELECT` count smaller than N. When the number of departments approaches the number of employees, the cost rises again.

### 3.3. `@ManyToOne` defaults to EAGER in JPA

An easily overlooked detail: the default for `@ManyToOne` in Jakarta Persistence is `FetchType.EAGER`, not `LAZY`. However, `EAGER` **does not mean Hibernate is forced to use a single `JOIN`**.

JPQL example:

```java
List<Employee> employees = em.createQuery(
        "select e from Employee e",
        Employee.class
    )
    .getResultList();
```

If an `EAGER` association needs to be loaded and the query does not join-fetch it, Hibernate may issue secondary `SELECT`s to fetch the `Department`s. With many employees referencing many departments, this can still trigger N+1 even though the mapping is `EAGER`.

Therefore, switching every relationship to `EAGER` is not a cure for N+1. `EAGER` only states that the association must be loaded per mapping semantics; it is not an optimal SQL plan for every use case.

### 3.4. `@OneToOne` can also encounter N+1

A one-to-one relationship can be accessed similarly:

```java
@Entity
class EmployeeProfile {

    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "employee_id")
    private Employee employee;
}
```

If many `EmployeeProfile` entities are loaded and `profile.getEmployee().getFullName()` is read sequentially, uninitialized associations can trigger additional `SELECT`s.

Lazy loading for `@OneToOne`, especially on the inverse side that does not own the foreign key, has particular nuances. Hibernate sometimes needs to know whether the association exists before deciding to create a proxy. Bytecode enhancement and mapping optionality can affect lazy capability. Do not assume every `@OneToOne(fetch = LAZY)` defers loading identically to `@ManyToOne`.

## 4. Collection-valued relationships: N+1 with `@OneToMany`

### 4.1. Department–Employee example

A department has many employees. Common bidirectional mapping:

```java
@Entity
@Table(name = "departments")
public class Department {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    @OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
    private List<Employee> employees = new ArrayList<>();

    protected Department() {
    }

    public List<Employee> getEmployees() {
        return employees;
    }
}
```

The `Employee` side owns the foreign key:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;
```

`@OneToMany` collections default to `LAZY` in Jakarta Persistence. If you fetch 50 departments and call `getEmployees()` on each, Hibernate may emit a separate `SELECT` for each collection:

```java
List<Department> departments =
        em.createQuery("select d from Department d", Department.class)
          .getResultList();

for (Department department : departments) {
    System.out.println(
        department.getName() + ": "
        + department.getEmployees().size()
    );
}
```

The SQL looks like:

```sql
-- 1. Query the department list.
SELECT d.id, d.name
FROM departments d;

-- 2. Each collection is initialized individually.
SELECT e.id, e.full_name, e.department_id
FROM employees e
WHERE e.department_id = ?;

SELECT e.id, e.full_name, e.department_id
FROM employees e
WHERE e.department_id = ?;
```

For N departments, the number of `SELECT` statements can be 1 + N. Even a department with zero employees may require a query so Hibernate can verify the collection is empty when initialized.

### 4.2. Why can calling `size()` trigger a query?

A lazy collection is typically represented by a Hibernate wrapper. When code calls:

```java
department.getEmployees().size();
```

Hibernate may have to initialize the collection to know all its elements, depending on the mapping and operation. Thus, simply calling `size()` inside a loop can cause N+1.

If you only need the count, you can run an aggregate query:

```java
List<Object[]> counts = em.createQuery(
        """
        select d.id, count(e)
        from Department d
        left join d.employees e
        group by d.id
        """,
        Object[].class
    )
    .getResultList();
```

In real APIs, map the result to a DTO instead of returning `Object[]` where possible.

### 4.3. `@ManyToMany` also causes N+1 when loading collections

Example of students enrolling in multiple courses:

```java
@Entity
class Student {

    @Id
    private Long id;

    @ManyToMany(fetch = FetchType.LAZY)
    @JoinTable(
        name = "student_courses",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();

    public Set<Course> getCourses() {
        return courses;
    }
}
```

If N students are fetched and `student.getCourses()` is accessed, Hibernate may emit a join-table query for each student. The SQL typically joins `student_courses` with `courses` to populate the collection.

### 4.4. N+1 can occur across multiple levels

A use case may traverse multiple association levels:

```text
Department
  -> employees
       -> department
       -> projects
            -> tasks
```

If code iterates through the employee collection, each employee's projects, and each project's tasks, query counts can multiply at each level. You can end up with multiple N+1 groups or a combination of collection `SELECT`s and to-one `SELECT`s.

When investigating, inspect **the entire data traversal path of the use case**, not just the first association on the entity.

## 5. Approach 1: JOIN FETCH to load associations in the same query

For use cases where the needed associations are known upfront, `JOIN FETCH` is a direct way to tell Hibernate to load them within the query.

### 5.1. Fixing N+1 for single-valued relationships

```java
List<Employee> employees = em.createQuery(
        """
        select e
        from Employee e
        join fetch e.department
        order by e.id
        """,
        Employee.class
    )
    .getResultList();
```

Equivalent SQL might look like:

```sql
SELECT
    e.id,
    e.full_name,
    e.department_id,
    d.id,
    d.name
FROM employees e
JOIN departments d
    ON d.id = e.department_id
ORDER BY e.id;
```

Hibernate can construct both `Employee` and `Department` from the same result set. The loop calling `getDepartment().getName()` needs no separate `SELECT` per fetched `Department`.

If the association is optional, use `left join fetch` to preserve entities without a link:

```java
List<Employee> employees = em.createQuery(
        """
        select e
        from Employee e
        left join fetch e.department
        order by e.id
        """,
        Employee.class
    )
    .getResultList();
```

- `join fetch` uses an inner join, returning only rows with a matching association.
- `left join fetch` keeps root rows even when there is no association.

### 5.2. Fixing N+1 for collections

Fetching `Department` together with `Employee`:

```java
List<Department> departments = em.createQuery(
        """
        select distinct d
        from Department d
        left join fetch d.employees
        order by d.id
        """,
        Department.class
    )
    .getResultList();
```

Equivalent SQL might look like:

```sql
SELECT
    d.id,
    d.name,
    e.id,
    e.full_name,
    e.department_id
FROM departments d
LEFT JOIN employees e
    ON e.department_id = d.id
ORDER BY d.id;
```

Hibernate constructs the employee collection from the result set rows. `distinct` is commonly used in JPQL to express deduplicated root entity results; how Hibernate handles duplicate root results and SQL `DISTINCT` can vary by version. Even though the Java list is deduplicated, **the SQL row count can still grow** because one `Department` has multiple `Employee`s.

### 5.3. JOIN FETCH is not always faster

Join fetching reduces round-trips, but it can bloat the result set:

- One `Department` with 100 `Employee`s creates at least 100 result rows for that department.
- Two joined collections can create a Cartesian product between elements of the two collections.
- Many columns from tables are repeated across each row.
- The database, driver, and Hibernate must process more data.

The goal is not "one SQL statement at all costs". The goal is **a fetch plan that balances round-trips and data volume**.

### 5.4. Fetching multiple collections simultaneously

Example:

```java
select distinct d
from Department d
left join fetch d.employees
left join fetch d.projects
```

If one `Department` has 10 `Employee`s and 8 `Project`s, the join can generate 80 rows for that single department. Data grows rapidly when multiple collections are fetched concurrently.

For bag-style collections (common when using `List` without ordering/index mapping), Hibernate may also throw `MultipleBagFetchException` when trying to fetch multiple bags simultaneously. Switching `List` to `Set` just to avoid the exception does not always match domain semantics.

Better options:

- Fetch one collection and load the other in a separate query.
- Use batch fetching.
- Split into multiple controlled queries.
- Use a DTO projection to fetch only needed data.
- Redesign the endpoint so it does not return an overly large graph.

## 6. Approach 2: EntityGraph to declare a fetch plan per use case

Writing custom JPQL join fetches is not always desirable. Jakarta Persistence provides `EntityGraph` to describe which attributes need loading for an operation.

### 6.1. Creating a graph via the API

Example needing `Employee` with `Department`:

```java
EntityGraph<Employee> graph =
        em.createEntityGraph(Employee.class);

graph.addAttributeNodes("department");

List<Employee> employees = em.createQuery(
        "select e from Employee e",
        Employee.class
    )
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getResultList();
```

`fetchgraph` requests that attributes in the graph be fetched per the graph; attributes outside the graph are treated as `LAZY` under fetch graph semantics. With `loadgraph`, attributes in the graph are fetched, while attributes outside the graph retain their mapping fetch semantics.

### 6.2. Graph with a collection

Example needing `Department` and its `Employee` collection:

```java
EntityGraph<Department> graph =
        em.createEntityGraph(Department.class);

graph.addAttributeNodes("employees");

List<Department> departments = em.createQuery(
        "select d from Department d",
        Department.class
    )
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getResultList();
```

Subgraphs can be created for nested associations:

```java
EntityGraph<Department> graph =
        em.createEntityGraph(Department.class);

Subgraph<Employee> employeeGraph =
        graph.addSubgraph("employees");

employeeGraph.addAttributeNodes("department");
```

`EntityGraph` expresses **data requirements** per use case. It does not guarantee the provider will execute using exactly one SQL `JOIN`; Hibernate can select an appropriate SQL strategy. You still need to inspect SQL and measure query counts.

### 6.3. Named EntityGraph

A graph can be declared on an entity:

```java
@NamedEntityGraph(
    name = "Employee.withDepartment",
    attributeNodes = @NamedAttributeNode("department")
)
@Entity
public class Employee {
    // ...
}
```

Then retrieve the graph by name:

```java
EntityGraph<?> graph = em.getEntityGraph(
        "Employee.withDepartment"
);

List<Employee> employees = em.createQuery(
        "select e from Employee e",
        Employee.class
    )
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getResultList();
```

Named graphs are useful when a fetch plan is reused in multiple places. Dynamic graphs are useful when each use case needs a different set of associations.

## 7. Approach 3: Batch fetching to group loads into batches

If you do not want to join a large collection into the result set, Hibernate can group uninitialized lazy associations into a small number of batched queries.

### 7.1. Batch fetching for collections

```java
@Entity
public class Department {

    @Id
    private Long id;

    @OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
    @BatchSize(size = 32)
    private List<Employee> employees = new ArrayList<>();
}
```

When one collection is initialized, Hibernate can pick additional collections of the same role waiting in the persistence context and load them in batches. SQL may look like:

```sql
SELECT e.department_id, e.id, e.full_name
FROM employees e
WHERE e.department_id IN (?, ?, ?, ...);
```

Instead of N queries for N departments, a batch size of 32 can reduce this to roughly one query per group of up to 32 owners, depending on how many collections need loading and context state.

### 7.2. Batch fetching for to-one proxies

For `Employee.department`, `@BatchSize` can be placed on the target entity:

```java
@Entity
@BatchSize(size = 32)
public class Department {
    // ...
}
```

When multiple `Department` proxies are awaiting initialization, Hibernate can fetch multiple IDs in one `SELECT` with `IN` instead of one `SELECT` per proxy.

### 7.3. Global batch configuration

A global configuration can be set:

```properties
hibernate.default_batch_fetch_size=32
```

Or in `persistence.xml`:

```xml
<property name="hibernate.default_batch_fetch_size"
          value="32"/>
```

The value 32 is only an example. The appropriate batch size depends on database parameter limits, data size, JDBC driver, memory, and workload. Do not pick one number and assume it is optimal for every system.

### 7.4. Batch fetching vs. JOIN FETCH

| Criterion | JOIN FETCH | Batch fetching |
|---|---|---|
| Loading approach | Joins association into the root query | Loads lazy associations in batches via additional `SELECT`s |
| Round-trips | Possibly one query for that graph | Multiple queries per batch count |
| Result set size | Can multiply rows due to collections | Separates result sets per association |
| When suitable | Small graphs where associations are known to be needed | Many lazy associations, medium/large collections |
| Collection pagination | Prone to issues with fetch joins | Usually easier to combine with pagination |
| Configuration | Fetch plan in query | `@BatchSize` or default configuration |

Batch fetching reduces N+1, though it does not turn every scenario into a single query. It groups multiple lazy loads into batches.

## 8. Approach 4: Subselect fetching for collections

Hibernate provides the specific strategy `FetchMode.SUBSELECT` for collections:

```java
import org.hibernate.annotations.Fetch;
import org.hibernate.annotations.FetchMode;

@Entity
public class Department {

    @Id
    private Long id;

    @OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
    @Fetch(FetchMode.SUBSELECT)
    private List<Employee> employees = new ArrayList<>();
}
```

When the application loads a set of `Department`s via a query and then initializes one `Department`'s collection, Hibernate can use a subselect to load collections of the same role for related owners loaded by the prior query in the persistence context.

SQL can take a form like:

```sql
SELECT e.department_id, e.id, e.full_name
FROM employees e
WHERE e.department_id IN (
    SELECT d.id
    FROM departments d
    WHERE ...
);
```

Actual SQL and owner scope depend on the original query, Hibernate version, and mapping. `FetchMode.SUBSELECT` is Hibernate-specific, not a standard Jakarta Persistence annotation.

Subselect can be helpful when a query loads a set of parents and the use case needs the collection for most or all parents in the set. It is less suitable when only one parent's collection is needed or when the root query loads a very large set of parents. Observe actual SQL and measure data volume.

## 9. Approach 5: DTO projection when only display data is needed

Many endpoints do not need a full entity graph. For example, an employee list page only displays employee name and department name. Loading `Employee` entities and accessing `Department` can create unnecessary N+1.

Use a DTO projection:

```java
package com.example.company;

public record EmployeeRow(
        Long employeeId,
        String employeeName,
        String departmentName
) {
}
```

JPQL:

```java
List<EmployeeRow> rows = em.createQuery(
        """
        select new com.example.company.EmployeeRow(
            e.id,
            e.fullName,
            d.name
        )
        from Employee e
        left join e.department d
        order by e.id
        """,
        EmployeeRow.class
    )
    .getResultList();
```

SQL can fetch just the needed columns:

```sql
SELECT e.id, e.full_name, d.name
FROM employees e
LEFT JOIN departments d
    ON d.id = e.department_id
ORDER BY e.id;
```

No need to hydrate both entities and collections merely to produce a response row.

### 9.1. DTO for employee count per department

```java
public record DepartmentSummary(
        Long departmentId,
        String departmentName,
        long employeeCount
) {
}
```

```java
List<DepartmentSummary> summaries = em.createQuery(
        """
        select new com.example.company.DepartmentSummary(
            d.id,
            d.name,
            count(e)
        )
        from Department d
        left join d.employees e
        group by d.id, d.name
        order by d.name
        """,
        DepartmentSummary.class
    )
    .getResultList();
```

The aggregate query returns one summary row per department. It avoids loading the entire `Employee` collection just to call `size()`.

### 9.2. DTO for many-to-many

If a student page only needs course names, you can query directly:

```java
public record StudentCourseRow(
        Long studentId,
        String studentName,
        String courseName
) {
}
```

```java
List<StudentCourseRow> rows = em.createQuery(
        """
        select new com.example.school.StudentCourseRow(
            s.id,
            s.name,
            c.name
        )
        from Student s
        join s.courses c
        order by s.id, c.name
        """,
        StudentCourseRow.class
    )
    .getResultList();
```

DTO projections fit read models/APIs, reports, and lists. If you need to modify an entity or perform business logic on an aggregate, you can still load managed entities in another use case.

## 10. Pagination and collection fetch joins

A common design mistake is combining pagination with a collection fetch join:

```java
List<Department> page = em.createQuery(
        """
        select distinct d
        from Department d
        left join fetch d.employees
        order by d.id
        """,
        Department.class
    )
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

The database paginates over **joined result rows**, while the application expects pagination over `Department`s. A `Department` with multiple `Employee`s produces more SQL rows than parents. Therefore, paginating directly on a collection fetch join can produce unexpected results or force Hibernate to handle pagination in memory. Hibernate can be configured to warn or fail when encountering this.

Do not use collection fetch joins directly with pagination on large parent sets.

### 10.1. Two-step approach: paginate IDs first

Step 1: retrieve the IDs for the page to display:

```java
List<Long> ids = em.createQuery(
        """
        select d.id
        from Department d
        order by d.name, d.id
        """,
        Long.class
    )
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
```

Step 2: if the page has IDs, load associations for that exact parent group:

```java
List<Department> departments = ids.isEmpty()
    ? List.of()
    : em.createQuery(
        """
        select distinct d
        from Department d
        left join fetch d.employees
        where d.id in :ids
        """,
        Department.class
    )
    .setParameter("ids", ids)
    .getResultList();
```

`IN (:ids)` does not guarantee preserving the initial ID list order. If the API needs page ordering by `name`, re-sort the results according to the retrieved ID order or use an appropriately ordered query/DTO.

### 10.2. Two steps can still load a very large collection

Even when loading only 20 `Department`s, each `Department` could have tens of thousands of `Employee`s. Fetch-joining still creates a large result set. In that case, you should:

- Load only summaries/counts on the page.
- Load the `Employee` list via a separate paginated endpoint/query.
- Use batch fetching when appropriate.
- Design responses that do not require the entire graph.

Paginating parents does not automatically limit the number of children in a collection.

## 11. Why should you not fix N+1 by setting everything to EAGER?

A common reaction is changing:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Department department;
```

to:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Department department;
```

or setting `EAGER` on multiple collections. This can make data load earlier, yet it does not dictate that Hibernate must use a single optimal `JOIN`. The provider may still issue secondary `SELECT`s to satisfy `EAGER` semantics.

Risks of widespread `EAGER`:

- Every use case loading the entity must satisfy the fetch requirement, even when the association is unneeded.
- Querying a list can trigger numerous secondary `SELECT`s.
- Nested `EAGER` graphs are hard to predict and can pull in massive data.
- Easy to cause redundant queries when only a few columns are needed.
- Hard to control pagination and result sets.

Usually keep collection mappings `LAZY`, consider `LAZY` for to-one associations, and define fetch plans per use case via join fetch, `EntityGraph`, batch fetching, or projections.

Note: `FetchType.LAZY` for to-one is a hint under the JPA specification; actual execution depends on the provider, proxy/bytecode enhancement, and mapping. Inspect actual SQL rather than only reading annotations.

## 12. N+1 from serialization, templates, and logging

N+1 does not only originate in service code. It can appear where entities are accessed indirectly.

### 12.1. JSON serialization

Example controller returning entities directly:

```java
@GetMapping("/departments")
public List<Department> list() {
    return departmentRepository.findAll();
}
```

The serializer can call the `employees` collection getter on each `Department`. If the persistence context is still open, serialization can trigger N+1. If the context has closed, it may hit `LazyInitializationException` instead of N+1.

Use DTOs to explicitly control response data. Convert entities to DTOs inside a transaction/query with a clear fetch plan. Do not rely on serializers to decide which graph to load.

### 12.2. Templates and mappers

Template engines, object mappers, or view-conversion libraries can invoke nested getters. A rendering loop displaying multiple records with associations can still cause N+1 even if the service has no explicit loop.

When investigating, also check JSON serializers, mappers, template/view rendering, `toString()` logging, `equals()`/`hashCode()` touching associations, and event listeners accessing lazy fields.

### 12.3. Open Session in View is not a fix

Open Session in View (OSIV) keeps the persistence context open across part of a request so lazy loading keeps working during response rendering. It can avoid lazy initialization errors, yet **it does not eliminate N+1**. Queries may even fire late during serialization, making it harder to spot where cost originates.

Design clear fetch plans and DTOs. OSIV is an architectural decision about persistence context lifecycle, not a query optimization solution.

## 13. Does caching solve N+1?

First-level cache (persistence context) prevents reloading the same entity identity multiple times within the same context. Second-level cache can help reduce `SELECT`s hitting the database if entities/associations are already cached and configured properly.

However, caching does not replace a fetch plan:

- Each collection owner may still need collection state checked or loaded.
- Cache misses still cause queries.
- Cache invalidation and data freshness must be managed.
- Production environments may have cold caches or different data distributions than dev.
- Frequent cache lookups also carry cost.

A test that only runs fast because caches are warm does not prove N+1 is solved. Measure query counts with controlled caching and sufficiently large datasets.

## 14. How to detect N+1

### 14.1. Enable SQL logging in development

In Hibernate configuration, you can enable:

```xml
<property name="hibernate.show_sql" value="true"/>
<property name="hibernate.format_sql" value="true"/>
<property name="hibernate.use_sql_comments" value="true"/>
<property name="hibernate.generate_statistics" value="true"/>
```

Or configure your logging backend for SQL and bind parameters. In Hibernate 6.x, the bind parameter category is typically `org.hibernate.orm.jdbc.bind` at `TRACE` level; avoid logging sensitive data in production.

Common symptoms:

- One `SELECT` fetching many root entities.
- Many `SELECT`s with identical structure differing only in bound FK/ID.
- Repeated `SELECT`s appearing as a loop calls association getters.
- Query count growing roughly linearly with root entity count.

### 14.2. Using Hibernate Statistics

Prepared statement counts can be obtained from `SessionFactory`:

```java
SessionFactory sessionFactory =
        emf.unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();
statistics.setStatisticsEnabled(true);
statistics.clear();

// Run the use case to measure here.

long preparedStatements =
        statistics.getPrepareStatementCount();

System.out.println(
        "Prepared statements: " + preparedStatements
);
```

Statistics are `SessionFactory`-scoped and can be affected by other concurrently running tests/requests. When measuring in integration tests, isolate the workload, reset statistics at the right point, and avoid running parallel tests against the same factory if accurate query counts are needed.

### 14.3. Using datasource proxies or SQL inspectors

Tools like datasource-proxy, P6Spy, or Hibernate `StatementInspector` can record SQL, count statements, and correlate queries with requests/tests. When using them, avoid logging credentials, tokens, or personal data.

### 14.4. Test with data containing many associations

A test with just one `Department` and one `Employee` will not expose N+1. Seed data with many parents and associations, then run the exact use case:

1. Create 30 `Department`s and corresponding `Employee`s.
2. Flush and clear so entities remaining in the first-level cache are not reused.
3. Reset query statistics.
4. Load the parent list.
5. Access associations just as production does.
6. Read query counts and SQL logs.
7. Try an alternative fetch plan and compare.

You do not necessarily need to assert an exact fixed query count if Hibernate versions, dialects, or cache policies can change; however, you can set reasonable thresholds to catch unintended linear query growth.

## 15. Choosing a strategy by association kind and use case

| Requirement | Commonly suitable approach | Points to watch |
|---|---|---|
| `Employee` list needing `Department` | To-one `JOIN FETCH` or `EntityGraph` | Usually avoids N+1 |
| `Department` list needing all `Employee`s and small sets | Collection `LEFT JOIN FETCH` | SQL rows multiply by child count |
| Many lazy collections accessed in groups | `@BatchSize` / default batch fetch | Still runs multiple batched queries |
| Loading collections for many parents from one query | `FetchMode.SUBSELECT` | Hibernate-specific, check subselect scope |
| Only needing `Department` name in an `Employee` list | DTO projection with join | Avoids hydrating unnecessary entity graphs |
| Only needing `Employee` count per `Department` | Aggregate `COUNT` query | Does not load collections |
| `Department` page with large collections | Paginate IDs then query children separately | Preserves page order, bounds children |
| Multiple collections simultaneously | Controlled multiple queries or DTOs | Avoids Cartesian product / multiple bags |
| Association only used on certain screens | `LAZY` mapping + per-use-case fetch plan | Do not set `EAGER` globally |
| API returning nested data | Explicitly designed DTOs | Prevents serializers from triggering lazy loads |

No single fetch strategy is optimal for everything. A use case reading 20 `Department`s with all `Employee`s may suit join fetch; a page showing counts may suit an aggregate DTO; a report with thousands of parents may suit batching or separate queries.

## 16. Comprehensive example: comparing three loading approaches

Suppose a screen displays a list of `Department`s and employee counts.

### 16.1. Approach prone to N+1

```java
List<Department> departments = em.createQuery(
        "select d from Department d order by d.name",
        Department.class
    )
    .getResultList();

for (Department d : departments) {
    System.out.println(
        d.getName() + " - " + d.getEmployees().size()
    );
}
```

If N collections are uninitialized, there can be 1 + N `SELECT`s.

### 16.2. Join fetch approach

```java
List<Department> departments = em.createQuery(
        """
        select distinct d
        from Department d
        left join fetch d.employees
        order by d.name
        """,
        Department.class
    )
    .getResultList();

for (Department d : departments) {
    System.out.println(
        d.getName() + " - " + d.getEmployees().size()
    );
}
```

This may need only one SQL query, yet the result set contains data for every `Employee`. If the collection is large, this can be far too much data for a screen needing only counts.

### 16.3. Aggregate DTO approach

```java
public record DepartmentCount(
        Long id,
        String name,
        long employeeCount
) {
}
```

```java
List<DepartmentCount> result = em.createQuery(
        """
        select new com.example.company.DepartmentCount(
            d.id,
            d.name,
            count(e)
        )
        from Department d
        left join d.employees e
        group by d.id, d.name
        order by d.name
        """,
        DepartmentCount.class
    )
    .getResultList();
```

This returns one summary row per `Department` and avoids initializing the `Employee` collection. If the screen only displays counts, this is usually a much leaner fetch plan.

## 17. Common anti-patterns

| Anti-pattern | Problem | Resolution |
|---|---|---|
| Looping over entities and calling lazy getters per iteration | Each association can trigger a separate `SELECT` | Join fetch, `EntityGraph`, or batching |
| Changing every association to `EAGER` | `EAGER` does not guarantee one `JOIN`; over-fetches data | Intentional `LAZY` and per-use-case fetching |
| Using collection fetch joins for every query | Result sets multiply rows, can cause pagination issues | Fetch only when graph and sizes fit |
| Fetching multiple large collections at once | Cartesian product or `MultipleBagFetchException` | Split queries or use DTO/batching |
| Using collection fetch joins with pagination | Paginating on joined rows can break / run in memory | Two-step: page IDs then fetch |
| Calling `collection.size()` in a loop | Can initialize each collection | Aggregate count or fetch plan |
| Returning entities directly to JSON | Serializer can trigger lazy loads | DTO projection/response |
| Relying on OSIV so all lazy fields work | N+1 can occur late at rendering tier | Fetch explicitly in service/query |
| Testing with only one parent | Cannot observe N+1 pattern | Seed multiple parents/associations |
| Trusting warm caches have solved N+1 | Cache misses or cold starts still issue many queries | Measure with controlled caches |
| Using join fetch to retrieve all children when only count is needed | Loads too many rows and objects | `COUNT` / group by DTO |
| Using `distinct` thinking SQL row multiplication disappears | Entity results may be deduplicated yet join data stays large | Choose an appropriate fetch plan |

## 18. Practice exercises

**Exercise 1 — N+1 with ManyToOne.** Create 100 `Employee`s belonging to 100 distinct `Department`s. Load the `Employee` list and access each `Department` name. Enable SQL logging and record `SELECT` counts. Repeat when 100 `Employee`s belong to only 5 `Department`s to observe the effect of the identity map.

**Exercise 2 — N+1 with OneToMany.** Create 30 `Department`s, each with multiple `Employee`s. Load `Department`s and call `getEmployees().size()` in a loop. Inspect the SQL.

**Exercise 3 — JOIN FETCH to-one.** Write JPQL `select e from Employee e join fetch e.department`. Compare query count and data volume against lazy access.

**Exercise 4 — JOIN FETCH collection.** Write `left join fetch d.employees`. Observe the SQL row count when one `Department` has many `Employee`s and distinguish SQL row count from root entity count in the Java result.

**Exercise 5 — EntityGraph.** Create a graph for `Employee` with `Department`. Compare SQL with `JOIN FETCH` and explain why `EntityGraph` describes a fetch plan rather than guaranteeing a single `JOIN`.

**Exercise 6 — Batch fetching.** Configure `@BatchSize(size=16)` on a collection or target entity. Load multiple parents and access lazy associations. Observe the number of `SELECT` batches.

**Exercise 7 — Subselect fetching.** Use `@Fetch(FetchMode.SUBSELECT)` on `Department.employees`. Load a group of `Department`s and initialize a collection. Compare SQL against batch fetching.

**Exercise 8 — Pagination.** Try a collection fetch join with `setFirstResult`/`setMaxResults` in a dev environment. Observe warnings/behavior. Then paginate IDs first and fetch collections by ID.

**Exercise 9 — DTO projection.** Write a query returning employee name and department name. Compare hydrated entity counts and SQL against loading an entity graph.

**Exercise 10 — Serialization.** Create an endpoint returning entities and enable SQL logging during JSON serialization. Identify which getter triggers N+1; switch to a DTO and compare.

**Exercise 11 — Multiple collections.** Create `Department` with `employees` and `projects`. Try fetching both collections simultaneously; observe row counts, Cartesian products, or `MultipleBagFetchException`. Redesign using multiple queries.

**Exercise 12 — Query-count test.** Use Hibernate Statistics or a datasource proxy to measure query counts with 5, 20, and 100 parents. Identify which use cases scale query counts linearly with N.

## 19. Self-check questions

**1. What is N+1?**

One query retrieving the root list, followed by multiple queries loading individual associations; the total is typically 1 + N.

**2. Does N+1 happen only with collections?**

No. `@ManyToOne` and `@OneToOne` can also cause N+1 when each association is loaded via a separate `SELECT`.

**3. Is `@ManyToOne` LAZY or EAGER by default?**

Jakarta Persistence defaults it to `EAGER`. However, `EAGER` does not guarantee the provider uses a single `JOIN`.

**4. Why might 100 Employees across 4 Departments only need 5 SELECTs?**

The first-level cache can reuse the 4 already-loaded `Department` identities; association query count may follow distinct IDs rather than the number of `Employee`s.

**5. What does `JOIN FETCH` solve?**

It requests loading the association within the same query, eliminating separate `SELECT`s caused by lazy loading.

**6. Should you fetch all collections simultaneously?**

No. It can cause Cartesian products, large result sets, or `MultipleBagFetchException`.

**7. Does EntityGraph guarantee a single SQL JOIN?**

No. It describes the attributes to fetch; the provider decides how to execute it.

**8. How does batch fetching differ from join fetch?**

Batching groups multiple lazy loads into batched `SELECT`s; join fetch combines the association into the root query.

**9. Why are collection fetch joins difficult to use with pagination?**

The database paginates over joined rows rather than directly over parent entities; row counts can exceed parent counts.

**10. If you only need child counts, should you fetch the whole collection?**

Usually not. Use `COUNT`/aggregate DTOs to avoid loading every child.

**11. Does caching eliminate N+1?**

Caches can reduce database queries, yet they do not replace fetch plans and can miss or become stale.

**12. Does OSIV cure N+1?**

No. It keeps the context open so lazy loading continues working, yet those lazy loads can still produce N+1.

## 20. Key takeaways

- N+1 is the pattern of **one root query plus many association queries**, typically growing with the number of entities or collections accessed.
- It appears in both **single-valued relationships** (`@ManyToOne`, `@OneToOne`) and **collection-valued relationships** (`@OneToMany`, `@ManyToMany`).
- `EAGER` is not synonymous with a single SQL `JOIN`; `LAZY` only defers loading and does not automatically eliminate N+1.
- `JOIN FETCH` works well when required associations are known and the graph is not overly large.
- `EntityGraph` describes a fetch plan; batch fetching and subselect group multiple lazy loads into batches.
- DTO projections and aggregate queries fit when only specific columns or counts are needed.
- Collection fetch joins can multiply rows and cause pagination and multiple-bag issues.
- Serializers, templates, mappers, logging, and OSIV can all trigger lazy loads.
- Use SQL logs, Hibernate Statistics, and multi-parent datasets to detect issues; measure both query count and data volume.
- Choose fetch plans per use case, avoid global `EAGER`, and do not optimize solely on SQL statement count.

### References

- [Hibernate ORM 6.6 User Guide — Fetching](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#fetching)
- [Hibernate ORM 6.6 User Guide — Batch fetching](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#batch-fetching)
- [Hibernate ORM 6.6 User Guide — Subselect fetching](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#fetching-subselect)
- [Jakarta Persistence 3.1 Specification — Fetching and entity graphs](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [Jakarta Persistence API — EntityGraph](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/EntityGraph.html)
