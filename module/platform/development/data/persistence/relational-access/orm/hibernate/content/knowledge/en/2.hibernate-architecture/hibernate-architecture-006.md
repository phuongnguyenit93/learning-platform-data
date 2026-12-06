# From HQL to the Semantic Query Model, Query Plan, and SQL

In Hibernate's architecture, the HQL query a developer writes is only **object-model-level input**. Hibernate must interpret that query using entities and ORM mappings, translate it into a relational representation suitable for the database, generate dialect-specific SQL, bind parameters over JDBC, and turn results into Java objects or scalar data.

The core transformation pipeline in Hibernate ORM 6.x/7.x is:

```mermaid
flowchart TD
    A["HQL / JPQL"] --> B["HQL Parsing"]
    B --> C["Semantic Query Model (SQM)"]
    C --> D["SQL Abstract Syntax Tree (SQL AST)"]
    D --> E["SQL AST Translator + Dialect"]
    E --> F["SQL and JDBC parameter bindings"]
    F --> G["PreparedStatement / JDBC"]
    G --> H["Database: optimizer and execution plan"]
    H --> I["ResultSet"]
    I --> J["Row processing / entity loading / DTO projection"]
    J --> K["Java Results"]
```

These are distinct **layers of responsibility**. SQM expresses *what the query means* in terms of the domain model; SQL AST describes *which relational structures the query needs*; the SQL translator chooses *concrete SQL syntax*; finally, the database optimizer decides *which indexes, join orders, and algorithms to run*. Understanding these boundaries explains why the same HQL can produce different SQL, why `join fetch` changes how entities are loaded, and why syntactically valid SQL can still run slowly.

## 1. HQL Is a Query Language Over the Domain Model

**Hibernate Query Language (HQL)** is Hibernate's object-oriented query language. JPQL (Jakarta Persistence Query Language) is the standard subset specified by Jakarta Persistence; Hibernate supports JPQL and extends it with additional HQL features. When an application calls `Session.createSelectionQuery(...)` or `EntityManager.createQuery(...)` with an HQL/JPQL string, Hibernate does not forward that raw string directly to the database.

Consider two entities used throughout this lesson:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "departments")
public class Department {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @OneToMany(mappedBy = "department")
    private List<Employee> employees = new ArrayList<>();

    protected Department() {}
    // Business constructors, getters/setters omitted.
}

@Entity
@Table(name = "employees")
public class Employee {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 15, scale = 2)
    private BigDecimal salary;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id")
    private Department department;

    protected Employee() {}
    // Business constructors, getters/setters omitted.
}
```

Assume they map to two tables:

| Java/HQL model | Relational/SQL model |
|---|---|
| Entity `Employee` | Table `employees` |
| Entity `Department` | Table `departments` |
| `e.department` | Foreign key column `employees.department_id` |
| `d.name` | Column `departments.name` |
| `d.employees` | One-to-many association via `employees` foreign key |
| `e.salary` | Column `employees.salary` |

A valid HQL query:

```hql
select e
from Employee e
join e.department d
where d.name = :departmentName
  and e.salary >= :minimumSalary
order by e.salary desc
```

The names `Employee`, `department`, `name`, and `salary` in HQL are **mapped Java entity and property names**, not physical table/column names. For instance, `join e.department d` tells Hibernate to interpret the `@ManyToOne` association and infer the join condition from mapping metadata. `:departmentName` and `:minimumSalary` are query parameters bound to values at execution time.

The query can be executed using Hibernate `Session`:

```java
List<Employee> employees = session
    .createSelectionQuery("""
        select e
        from Employee e
        join e.department d
        where d.name = :departmentName
          and e.salary >= :minimumSalary
        order by e.salary desc
        """, Employee.class)
    .setParameter("departmentName", "Engineering")
    .setParameter("minimumSalary", new BigDecimal("25000000"))
    .getResultList();
```

The result is `List<Employee>`. Hibernate is responsible for generating SQL and materializing the returned data. `getResultList()` is when the query executes; creating the `Query` and binding parameters does not automatically read data.

### Why Is an Object-Level Query Layer Needed?

If Hibernate replaced entity names with table names via simple string substitution, it would fail to handle cases such as:

- An entity mapped across multiple tables, inheritance hierarchies, or composite primary keys.
- An association path `e.department.name` requiring a SQL join.
- Polymorphic queries on a parent entity potentially needing discriminator conditions or multiple tables.
- `join fetch` expressing an instruction to load an object graph, not merely a join to filter rows.
- Mapping filters, tenant conditions, soft-delete rules, or extra mappings affecting SQL.
- Different dialects having different pagination syntax, type handling, and SQL functions.

Hibernate therefore parses the query into meaningful structures first, and only then translates them into relational structures.

## 2. Parsing Phase: From HQL String to Syntax Tree

The first step is **parsing**: Hibernate analyzes tokens such as `select`, `from`, `join`, dots, operators, identifiers, and parameters to verify whether they follow HQL grammar.

Example:

```hql
select e from Employee e where e.salary >= :minimumSalary
```

The parser recognizes this as a `select` query with root `Employee e` and a comparison predicate. It builds a syntax structure for subsequent stages. In Hibernate 6+, the HQL parser is generated from an ANTLR grammar; internal class names like `HqlParser` or `SemanticQueryBuilder` are helpful when reading source code and stack traces, not application APIs to depend on.

**Syntax errors** occur when the HQL query structure violates grammar rules:

```hql
select from Employee e
where e.salary >
```

This statement lacks a required expression. Hibernate can report the error before sending any SQL.

However, a **syntactically valid** query can still be **semantically invalid**:

```hql
select e
from Employee e
where e.unknownField = :value
```

The parser can recognize the query shape, yet `unknownField` is not in `Employee`'s mapping. This is an error caught when validating against the domain model.

## 3. Semantic Query Model (SQM): Understanding What HQL Means

After parsing, Hibernate constructs the **Semantic Query Model (SQM)**, a typed query tree bound to entity metadata. SQM is a central intermediate representation in modern Hibernate.

For `select e from Employee e join e.department d ...`, SQM represents concepts such as:

- This is a `select` query; the `from` clause has root entity `Employee`, alias `e`.
- `join e.department d` is a join across a mapped association to `Department`.
- `d.name` is a path of type `String`; `e.salary` has type `BigDecimal`.
- `:departmentName` appears in a `String` comparison context; `:minimumSalary` in a `BigDecimal` comparison context.
- The `select` clause returns entity `Employee`; `order by` sorts descending by property `salary`.

A simplified mental picture (not Hibernate's actual `toString()` output):

```text
SqmSelectStatement<Employee>
├── selection: SqmRoot<Employee> (e)
├── from:
│   └── root: Employee (e)
│       └── join: e.department -> Department (d)
├── where:
│   └── AND
│       ├── d.name = :departmentName
│       └── e.salary >= :minimumSalary
└── order by: e.salary DESC
```

SQM answers the question: **“What is the query author asking for in terms of the Java model?”**

### Where Does SQM Get Semantic Information?

Hibernate uses metadata built when `SessionFactory` starts up, including entity names, property types, associations, primary keys, column mappings, inheritance strategies, and related mapping rules.

Using this metadata, Hibernate can:

1. **Resolve names and paths.** `Employee` must be a known entity; `e.department` must be a valid property on that entity.
2. **Validate and infer types.** Comparisons must have compatible types; HQL parameter types can be inferred from context.
3. **Give semantics to joins.** Joining over an association differs from joining two tables by a hand-written condition.
4. **Represent selections.** Results can be entities, scalars, tuples, aggregates, or DTO projections.
5. **Preserve polymorphism.** Querying a parent entity can include child entities depending on mapping and the HQL query.

For instance, with the mapping above:

```hql
select e
from Employee e
where e.department.name = :name
```

The expression `e.department.name` is an association navigation. Hibernate can generate an **implicit join** when translating to SQL. The HQL author does not have to manually write `e.department_id = d.id`.

Conversely, the expression:

```hql
select e
from Employee e
where e.department = :department
```

compares **an association to an entity**. Hibernate can often translate this condition into a foreign-key comparison against `Department`'s identifier without joining the `departments` table, because only the target entity's identifier key is needed.

> **Note:** SQM is neither the SQL AST nor the database execution plan tree. SQM stays close to entities/properties; choosing table structures, joins, and SQL happens in later stages.

## 4. Translating SQM to SQL AST: From Domain Model to Relational Model

In the next stage, Hibernate walks the SQM tree and builds the **SQL Abstract Syntax Tree (SQL AST)**. In Hibernate 6+, the internal component often referenced is the SQM-to-SQL-AST converter, such as `BaseSqmToSqlAstConverter`.

SQL AST represents the query in relational concepts: tables, table references, table groups, joins, column expressions, predicates, projections, grouping, ordering, and JDBC parameter nodes. It is an SQL structural tree **before** being rendered into a specific DBMS's SQL string.

For our initial query, translation handles at least four tasks:

**First, mapping entities to tables.** Root `Employee` maps to table `employees`; join `e.department` maps to table `departments`. If an entity uses `JOINED` inheritance, secondary tables, or composite keys, this mapping becomes more involved.

**Second, generating join conditions.** `@JoinColumn(name = "department_id")` together with `Department`'s primary key yields a relational condition equivalent to:

```sql
employees.department_id = departments.id
```

**Third, generating column expressions.** `d.name` becomes column `departments.name`; `e.salary` becomes `employees.salary`. Selection `e` must include all columns needed to hydrate `Employee`, not only properties appearing in `where`.

**Fourth, determining SQL parameter representation.** HQL named parameters like `:departmentName` generally become JDBC `?` placeholders in SQL, paired with type and binding metadata. One HQL parameter can correspond to multiple JDBC placeholders in the case of tuples or list parameters.

A simplified SQL AST visualization:

```text
SelectStatement
├── querySpecification
│   ├── selectClause: Employee columns
│   ├── fromClause
│   │   └── TableGroup(employees e)
│   │       └── TableGroupJoin(departments d)
│   │           └── predicate: e.department_id = d.id
│   ├── whereClause
│   │   └── d.name = JdbcParameter
│   │       AND e.salary >= JdbcParameter
│   └── orderByClause: e.salary DESC
└── result mapping: selected columns -> Employee
```

The tree above illustrates node concepts; Hibernate uses its own internal SQL AST class hierarchy, and the actual shape depends on mappings, configuration, and version.

### HQL, SQM, and SQL AST: Quick Comparison

| Aspect | HQL | SQM | SQL AST |
|---|---|---|---|
| Representation | Query language string | Entity-oriented semantic tree | Relational structure tree |
| Primary abstractions | `Employee`, `e.department` | Entity roots, paths, associations, types | Table groups, columns, joins, predicates |
| Knows physical table/column names? | Usually unnecessary | Based on domain mappings | Realizes relational mappings |
| Tied to database dialect? | Minimal | Minimal | Interpreted by translator per dialect |
| Role | States **what data is wanted** | Validates and represents **meaning** | Prepares **SQL structure** |

## 5. SQL AST Translator, Dialect, and Final SQL

Hibernate uses the **SQL AST Translator** to turn the SQL AST into a concrete SQL string. `Dialect` supplies differences among PostgreSQL, MySQL, SQL Server, Oracle, and other engines.

With a typical schema, *illustrative* SQL for our initial query might be:

```sql
select
    e.id,
    e.name,
    e.salary,
    e.department_id
from employees e
join departments d
    on e.department_id = d.id
where d.name = ?
  and e.salary >= ?
order by e.salary desc
```

This is illustrative SQL, **not a guarantee that Hibernate emits this exact string**. Aliases, column order, extra conditions, placeholder style, and join counts can vary by mapping, Hibernate version, dialect, filters, and configuration.

Why does dialect matter? The same request to limit to 10 rows may be rendered as `limit ?`, `fetch first ? rows only`, or another form depending on database, dialect, and query context. Hibernate must also handle differences in SQL functions, data types, locking, pagination, and advanced query constructs.

`setMaxResults(10)` in the Java API expresses intent to limit results. How that limit is pushed into SQL is decided by the SQL translation layer; in particular, certain collection fetches prevent database-level pagination from being applied in the usual way.

### SQL Executes with Parameter Bindings

Parameters `:departmentName` and `:minimumSalary` should not be substituted by manual SQL string concatenation. Hibernate/JDBC uses typed parameters:

```text
HQL:   d.name = :departmentName AND e.salary >= :minimumSalary
Java:  "Engineering"             BigDecimal("25000000")
SQL:   d.name = ?                 AND e.salary >= ?
Bind:  String "Engineering"       DECIMAL 25000000
```

This separates query structure from data, enforces type handling, and reduces SQL injection risk. When dynamic structures such as column names in `order by` are needed, choose from an allowlist of valid property names rather than concatenating user input directly into HQL.

## 6. What Does “Query Plan” Mean in Hibernate?

The term **query plan** is easily confused because there are at least three distinct layers:

| Layer | Purpose | Who manages it? |
|---|---|---|
| **Hibernate query interpretation/plan** | Caches and reuses parsing, modeling, or execution-preparation work for HQL/SQM when eligible | Hibernate |
| **SQL AST and JDBC execution plan** | Represents SQL, parameters, results, and work required to invoke JDBC | Hibernate |
| **Database execution plan** | Chooses index scan vs. table scan, join algorithms, join order, sorting, aggregation, estimated costs | Database optimizer |

Class names containing `QueryPlan` or `JdbcOperation` in Hibernate source code refer only to **Hibernate's** query-management objects. They are **not** the database's `EXPLAIN PLAN`.

### 6.1. Plans on the Hibernate Side

When running the same HQL repeatedly with different parameter values:

```java
var query = session.createSelectionQuery("""
    select e from Employee e where e.salary >= :min
    """, Employee.class);

query.setParameter("min", new BigDecimal("20000000"));
List<Employee> first = query.getResultList();

query.setParameter("min", new BigDecimal("30000000"));
List<Employee> second = query.getResultList();
```

Hibernate can reuse previously interpreted or prepared metadata instead of repeating the full pipeline from scratch every time. Hibernate provides a **query interpretation / query plan cache** for this purpose.

Note that reuse scope depends on version, query shape, parameters, query options, fetch configuration, filters, and other conditions. For example, `where e.id in :ids` with lists of different lengths may need different numbers of placeholders; the generated SQL/JDBC operations are not necessarily identical.

**Hibernate's plan cache does not store result data.** If the statement runs twice, the database is still queried twice unless a separate eligible data-caching mechanism is enabled.

### 6.2. Plans on the Database Side

Upon receiving SQL and parameters, the database optimizes the query based on schema, indexes, statistics, and cost estimates. For example, with:

```sql
select e.id, e.name
from employees e
where e.department_id = ?
order by e.salary desc
```

The database may consider a full table scan plus sort, an index scan followed by row lookups, or other strategies. For a join, it may pick nested loop, hash join, merge join, or reorder joins when transformations are valid.

That is the **execution plan** observed via the database's `EXPLAIN` or `EXPLAIN ANALYZE`. The SQL generated by Hibernate is the **input** to the optimizer; Hibernate does not directly control individual database execution steps.

Distinguish `EXPLAIN` (estimated, engine-dependent) from `EXPLAIN ANALYZE` (which may **actually execute the query** to collect runtime metrics). For write queries, thoroughly understand engine behavior and transaction scope before using an analyzing mode that executes statements.

### 6.3. Three Non-Equivalent Types of Cache

| Cache | What does it store? | Effect |
|---|---|---|
| Hibernate query plan/interpretation cache | Query representation and preparation work | Reduces Hibernate-side overhead |
| Database statement/plan cache | Prepared SQL plans, depending on database/driver mechanisms | Can reduce SQL optimization cost |
| Hibernate query result cache (if enabled and configured) | Query result info to serve subsequent reads | Can avoid data queries under suitable conditions |

There are also the **first-level cache** (per-`Session` persistence context) and **second-level cache** (optional configuration). They relate primarily to entity identity and entity state, not caching an HQL translation or a database execution plan.

## 7. Execution via JDBC and Building Java Results

Once SQL and parameter bindings are ready, Hibernate executes via JDBC, typically using `PreparedStatement`. On the select path, internal Hibernate 6+ components such as `JdbcSelectExecutor`, `JdbcValues`, row readers/initializers, and the persistence context manager collaborate to process the `ResultSet`.

```mermaid
sequenceDiagram
    participant App as Application
    participant H as Hibernate Session/Query
    participant DB as Database
    App->>H: getResultList()
    H->>H: Prepare SQL and bind parameters
    H->>DB: JDBC PreparedStatement.executeQuery()
    DB->>DB: Optimize and execute execution plan
    DB-->>H: ResultSet
    H->>H: Read columns, construct or look up entities, wire associations
    H-->>App: List<Employee>
```

Reading a `ResultSet` is not simply calling `new Employee()` per row. For entity results, Hibernate also accounts for:

- **Identity:** the entity identifier is the logical key to look up an already-managed instance in the persistence context.
- **Hydration and initialization:** reading and converting JDBC values to Java types; populating attributes and associations per mappings.
- **Persistence context:** if an entity with the same identity is already in the `Session`, Hibernate enforces one managed object per identity in that context.
- **Fetch strategy:** determining which associations were loaded by the query and which may be loaded later.
- **Dirty checking:** for managed entities, Hibernate maintains information needed to detect changes at flush, according to mechanism and configuration.

If `select` returns only scalars or DTOs, Hibernate does not necessarily create managed entities. For instance:

```hql
select e.name, e.salary
from Employee e
where e.department.name = :name
```

Results can be retrieved as `Object[]`/`Tuple` or another projection matching the query API. That differs from `select e`, where Hibernate must construct `Employee` and manage identity.

### DTO Projections

With a Java record:

```java
public record EmployeeSummary(
    String name,
    BigDecimal salary
) {}
```

You can query:

```java
List<EmployeeSummary> result = session
    .createSelectionQuery("""
        select new com.example.EmployeeSummary(e.name, e.salary)
        from Employee e
        where e.department.name = :name
        """, EmployeeSummary.class)
    .setParameter("name", "Engineering")
    .getResultList();
```

The class name in the `new` expression must be the fully qualified name of the actual DTO class in the project. Hibernate selects the columns needed by the constructor and instantiates the record/DTO from the data; these DTOs do not automatically become managed entities. Thus DTO projections fit well when displaying specific fields without editing entities.

## 8. One HQL, Multiple Ways to Generate SQL: Join and Fetch

The following two queries look similar yet have **different data-loading intents**.

**Join for filtering:**

```hql
select e
from Employee e
join e.department d
where d.name = :name
```

Hibernate uses `departments` to filter matching `Employee` rows. Whether the `e.department` association is initialized at the same time depends on mappings, persistence context state, and fetch options. `join` alone does not request fetching the association.

**Join fetch for loading the association:**

```hql
select e
from Employee e
join fetch e.department d
where d.name = :name
```

`join fetch` instructs Hibernate to load `department` in the same query alongside `Employee`. SQL must usually select columns from `departments` as well in order to construct `Department`, even though HQL still says `select e`.

Illustrative SQL for the second query:

```sql
select
    e.id, e.name, e.salary, e.department_id,
    d.id, d.name
from employees e
join departments d
    on d.id = e.department_id
where d.name = ?
```

In SQM, a fetch join carries **fetch semantics**. When translating to SQL AST and processing `ResultSet`, Hibernate coordinates both column selection and association initialization. Looking only at SQL containing a join without checking HQL fetch semantics can lead to misunderstanding why Hibernate loaded certain data.

### Collection Fetching Can Multiply Row Counts

Example:

```hql
select d
from Department d
left join fetch d.employees
where d.name = :name
```

One `Department` with 100 `Employee` records can produce up to 100 SQL rows for that same department. Hibernate 6+ deduplicates root entities in fetch-join query results when needed, yet **the number of rows returned by the database can still grow dramatically**.

Therefore, do not treat `join fetch` on collections as unconditionally optimal. Fetching multiple collections or large collections at once can trigger join row explosion; with multiple bags there are also specific Hibernate restrictions.

### Pagination Combined with Collection Fetching

An example requiring caution:

```java
session.createSelectionQuery("""
    select d from Department d
    left join fetch d.employees
    order by d.id
    """, Department.class)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

Limiting to 20 **SQL rows** could cut across a department's collection, leaving objects incomplete. Hibernate may therefore log a warning and fall back to in-memory pagination when collection fetching makes SQL pagination unsafe. That can be very expensive in memory and CPU.

You can set `hibernate.query.fail_on_pagination_over_collection_fetch=true` to make such queries fail rather than silently paginating in memory. A common design pattern is fetching a **page of root entity IDs** in one query, then fetching the needed data for that ID list; the practical choice depends on collection size and display goals.

## 9. Implicit Joins, N+1, and Real Impact on the Pipeline

### 9.1. Implicit Joins Are Not Text Substitution

Two HQL queries often express similar filtering:

```hql
-- Property navigation:
select e from Employee e
where e.department.name = :name
```

```hql
-- Explicit join:
select e from Employee e
join e.department d
where d.name = :name
```

Hibernate can generate the appropriate join for `e.department.name` without the author writing foreign-key conditions manually. Implicit joins via association paths typically carry inner-join semantics; in some cases where only the ID is needed, Hibernate can optimize using the foreign-key column directly. If you need to keep rows lacking an association, think carefully about `left join` and `where` predicates.

Example:

```hql
select e
from Employee e
left join e.department d
where d.name = :name
```

Despite `left join`, the predicate `where d.name = :name` still eliminates rows with no department, because `NULL = :name` is not true under three-valued SQL logic. To genuinely preserve those rows, the filter predicate must be structured accordingly.

### 9.2. Why Does N+1 Happen After the Initial Query?

Suppose:

```java
List<Employee> employees = session.createSelectionQuery(
    "from Employee e", Employee.class
).getResultList();

for (Employee e : employees) {
    // Assumes getDepartment() and getName() exist.
    System.out.println(e.getDepartment().getName());
}
```

The initial HQL only queries `Employee`. If the `department` association is lazy and unloaded, subsequent accesses can trigger extra queries. The result can be 1 initial query plus N association queries, though the exact count depends on entities sharing departments, first-level cache, second-level cache, and batching strategy.

Key takeaway: **N+1 does not necessarily show up inside one “bad SQL” statement.** It is a consequence of *multiple SQL executions* triggered by subsequent object graph traversal. Remedies include:

- `join fetch` when the association is genuinely needed in the same query and cardinality is appropriate.
- Entity graphs or fetch profiles tailored to the use case.
- Batch fetching (such as configuring `hibernate.default_batch_fetch_size`) or subselect fetching where appropriate.
- DTO projections when the screen only needs specific fields.

Observe the actual number of SQL statements executed to choose the right fix; inspecting only the initial HQL misses the whole picture.

## 10. How HQL, Criteria API, and Native SQL Enter the Pipeline

Hibernate has multiple query entry points; they do not follow the exact same path.

```mermaid
flowchart LR
    H["HQL / JPQL"] --> P["Parser"]
    P --> S["SQM"]
    C["Criteria API"] --> S
    S --> T["SQL AST"]
    T --> L["Dialect SQL translator"]
    L --> J["JDBC"]
    N["Native SQL"] --> NJ["Native query processing / result mappings"]
    NJ --> J
```

**HQL/JPQL** passes through the parser into SQM. **Criteria API** is a structured way to build queries in Java; in modern Hibernate, this path also ties into the semantic query model, without needing to parse an HQL string as text-based queries do.

Criteria example:

```java
CriteriaBuilder cb = session.getCriteriaBuilder();
CriteriaQuery<Employee> cq = cb.createQuery(Employee.class);
Root<Employee> root = cq.from(Employee.class);

cq.select(root)
  .where(cb.greaterThanOrEqualTo(
      root.get("salary"),
      new BigDecimal("25000000")
  ));

List<Employee> result = session.createQuery(cq).getResultList();
```

`root.get("salary")` is an entity property path, not an SQL column name. Using the static metamodel improves type safety and refactoring support compared to string property names.

**Native SQL** is an SQL statement written directly by the application, for example:

```java
List<?> rows = session.createNativeQuery(
    "select id, name from employees where salary >= :min",
    Object[].class
).setParameter("min", new BigDecimal("25000000"))
 .getResultList();
```

The native query path skips turning HQL into SQM and then SQL AST via the same workflow. Hibernate still manages parameters, JDBC, and result mapping; native SQL is typically more database-dependent and puts responsibility for tables, columns, and dialect syntax on the developer.

**Version note:** Internal class names, Criteria translation details, query-plan caching, and native syntax support can change across Hibernate versions. This diagram illustrates conceptual architectural flow rather than asserting every query traverses identical classes.

## 11. Cases Showing How Semantic Information Shapes SQL

### 11.1. Entity Queries vs. Aggregate Queries

```hql
select e
from Employee e
where e.salary >= :min
```

Hibernate needs the columns to construct entities. Yet for:

```hql
select count(e)
from Employee e
where e.salary >= :min
```

SQL can simplify roughly to:

```sql
select count(e.id)
from employees e
where e.salary >= ?
```

Hibernate does not need to instantiate `Employee` objects to compute `count`. SQM indicates the selection is a scalar aggregate and result mapping reads a number rather than hydrating entities. Whether `count(*)` or `count(id)` is emitted is decided by SQL translation.

### 11.2. Different Associations Require Different Join Handling

With `@ManyToOne` like `Employee.department`, one employee row normally relates to at most one department. Join-fetching this association typically does not multiply root rows when the FK points validly to one row.

Conversely, with `@OneToMany` like `Department.employees`, joining can multiply root rows by collection element count. Mapping cardinality thus directly affects SQL shape, data volume read, and how Hibernate assembles results.

### 11.3. Inheritance and Polymorphic Queries

Suppose `Payment` is a parent entity with subclasses `CardPayment` and `BankTransferPayment`. The HQL:

```hql
select p from Payment p where p.amount > :min
```

may require subtype data according to the inheritance mapping strategy:

- `SINGLE_TABLE`: typically uses one table with a discriminator.
- `JOINED`: may have to join multiple tables in the hierarchy.
- `TABLE_PER_CLASS`: may need a union-style query or equivalent relational representation.

One HQL statement stays unchanged, while SQL can vary substantially by mapping. This demonstrates that SQM carries polymorphic semantics while SQL AST realizes the relational mapping strategy.

### 11.4. Parameter Lists and SQL Shape

HQL:

```hql
select e from Employee e where e.id in :employeeIds
```

Java:

```java
query.setParameterList("employeeIds", List.of(10L, 20L, 30L));
```

Illustrative SQL might be:

```sql
select ...
from employees e
where e.id in (?, ?, ?)
```

A single named list parameter can expand into multiple JDBC placeholders. Placeholder count and padding optimizations depend on Hibernate, dialect, padding config, and actual list size. Never conclude “the same HQL string always produces the same SQL string.” For empty lists, verify exact version behavior and application logic, especially when `IN`/`NOT IN` conditions carry special business meaning.

## 12. Observing Each Layer at Runtime

To answer “What did Hibernate do with this HQL?”, trace **one concrete query** from HQL, emitted SQL, parameters, and execution count down to the database execution plan.

### 12.1. Enabling SQL Logging

Example Logback configuration:

```xml
<configuration>
    <logger name="org.hibernate.SQL" level="DEBUG"/>
    <logger name="org.hibernate.orm.jdbc.bind" level="TRACE"/>
    <root level="INFO">
        <appender-ref ref="CONSOLE"/>
    </root>
</configuration>
```

In a complete Logback setup, define the `CONSOLE` appender or use an existing application appender. The snippet illustrates **logger names and log levels**. With Hibernate ORM 6+, `org.hibernate.SQL` logs SQL while `org.hibernate.orm.jdbc.bind` lets you inspect bind values at TRACE level. Older versions may use a different bind logger.

Do not leave TRACE parameter logging enabled long-term in production when parameters can hold sensitive data; restrict scope and duration to diagnosis needs.

### 12.2. Using StatementInspector to See SQL Right Before JDBC

Hibernate provides the `StatementInspector` SPI to observe SQL before it is sent to JDBC:

```java
import org.hibernate.resource.jdbc.spi.StatementInspector;

public class QueryInspector implements StatementInspector {
    @Override
    public String inspect(String sql) {
        System.out.println("Hibernate SQL: " + sql);
        return sql;
    }
}
```

It can be registered via `hibernate.session_factory.statement_inspector` or corresponding bootstrap APIs. `inspect` receives the **rendered SQL**; it does not expose a public dump of the entire SQM or SQL AST tree. Carefully avoid modifying SQL arbitrarily because bind parameter order, types, and count must still match.

### 12.3. Hibernate Statistics

When `hibernate.generate_statistics=true` is enabled, `SessionFactory.getStatistics()` provides counters for queries, entity accesses, collections, and caches. This is useful for spotting N+1 symptoms or unexpected SQL counts. Hibernate statistics and database performance/IO metrics complement each other; they measure different layers.

### 12.4. Inspecting the Database Execution Plan

Take the **actual SQL** from logs, substitute bind values in a manner appropriate for your DBMS, and run tools like:

```sql
-- Illustrative PostgreSQL syntax:
EXPLAIN (ANALYZE, BUFFERS)
select e.id, e.name, e.salary, e.department_id
from employees e
join departments d on d.id = e.department_id
where d.name = 'Engineering'
  and e.salary >= 25000000
order by e.salary desc;
```

Compare:

- Estimated rows vs. actual rows; large skews may mean statistics do not reflect data distribution.
- Table scan vs. index scan, chosen join algorithm, and sort cost.
- Intermediate row count vs. expected Java object count, especially with collection fetches.
- Total database time vs. data transfer, entity hydration, and application logic time.

For instance, an index on `employees(department_id, salary)` might be considered when workloads commonly filter by department and salary. Actual effectiveness still depends on predicate order, data, selectivity, join type, sorting, and database engine. **You cannot conclude which index is best from HQL alone**; measure against the target DBMS and representative dataset.

### 12.5. Reading Hibernate Source or Debugging Internals

When studying Hibernate 6+ architecture deeply, useful starting points in the matching source version include:

| Stage | Source landmarks |
|---|---|
| HQL parsing | HQL grammar, `HqlParser` |
| HQL → SQM | `SemanticQueryBuilder`, `org.hibernate.query.sqm.tree.*` nodes |
| SQM → SQL AST | `BaseSqmToSqlAstConverter` and `org.hibernate.sql.ast.tree.*` structures |
| SQL AST → JDBC SQL | SQL AST translator, dialect, `JdbcOperation` |
| Select execution and row reading | `JdbcSelectExecutor`, `JdbcValues`/row processing components |
| Query interpretation cache | Query engine, query interpretation cache, query plan interfaces |

These are **internal APIs/SPIs**, not stable contracts for business code. Class names, cache scope, and extension points can change across minor or major versions. For application observability, SQL logging and database `EXPLAIN` are usually more direct starting points.

## 13. A Performance Analysis Workflow from HQL to Database

Suppose a screen needs the top 20 employees in Engineering, sorted by salary descending, displaying the department name.

**Step 1 — Express the right intent in HQL.** If `Employee` entities and `Department` info are wanted:

```hql
select e
from Employee e
join fetch e.department d
where d.name = :name
order by e.salary desc, e.id desc
```

Join-fetching the to-one association loads department info together. Adding `e.id` as a tie-breaker keeps ordering deterministic when multiple employees share the same salary.

**Step 2 — Use the pagination API.**

```java
List<Employee> page = session.createSelectionQuery("""
        select e
        from Employee e
        join fetch e.department d
        where d.name = :name
        order by e.salary desc, e.id desc
        """, Employee.class)
    .setParameter("name", "Engineering")
    .setMaxResults(20)
    .getResultList();
```

Here `department` is a to-one association. In-memory pagination risks caused by **collection fetching** do not apply the same way to this association. Actual pagination SQL should still be verified in the running environment.

**Step 3 — Observe the SQL.** Check that SQL joins the two tables properly, binds the department name, sorts by both columns, and limits row count according to the dialect. Do not rely on a guessed SQL string to assert Hibernate's behavior.

**Step 4 — Measure SQL and the database plan.** If SQL runs once yet is slow, inspect the execution plan, indexes, and processed row count. If SQL is fast while Java is slow, inspect returned row count, hydration, object graph, or post-query logic.

**Step 5 — Verify query count when accessing associations.** If after returning the list the UI accesses `e.getDepartment().getName()` without triggering secondary queries, the fetch strategy is serving that need. If other associations are accessed per item, N+1 may lie along those other paths.

**Step 6 — Choose projections matching the goal.** If the screen only reads employee name, salary, and department name, a DTO projection can reduce columns and avoid managing unnecessary entities:

```java
public record EmployeeCard(String employeeName,
                           BigDecimal salary,
                           String departmentName) {}

List<EmployeeCard> cards = session.createSelectionQuery("""
    select new com.example.EmployeeCard(e.name, e.salary, d.name)
    from Employee e
    join e.department d
    where d.name = :name
    order by e.salary desc, e.id desc
    """, EmployeeCard.class)
    .setParameter("name", "Engineering")
    .setMaxResults(20)
    .getResultList();
```

Both approaches are valid with different semantics: one returns managed entities with a fetched association; the other returns read-only DTOs.

## 14. Common Misconceptions

| Claim | Accurate understanding |
|---|---|
| “HQL is SQL with table names written as class names.” | HQL carries entity, association, polymorphism, and fetch semantics; Hibernate does not translate via text substitution. |
| “SQM is the SQL AST.” | SQM is about the domain model; SQL AST is about tables, columns, and relational SQL structure. |
| “A Hibernate query plan is an `EXPLAIN` plan.” | Hibernate's plan/interpretation cache serves query preparation; the database optimizer creates SQL execution plans. |
| “A `join` means the association is fetched.” | Regular joins only serve filtering/query expression; `join fetch` instructs loading the association with the query. |
| “One HQL always produces identical SQL.” | SQL depends on dialect, mapping, query options, parameters, filters, fetches, and version. |
| “The plan cache returns previous query results.” | Plan cache and query result cache are two different concepts. |
| “If SQL runs once, N+1 cannot happen.” | N+1 can occur after the first query when Java code traverses lazy associations. |
| “`distinct` fixes collection join cost.” | Deduplicating results does not eliminate intermediate rows that SQL may still have to transfer and process. |
| “Optimizing HQL alone is enough for fast queries.” | You must consider real SQL, execution plans, indexes, cardinality, round trips, and object hydration costs. |

## 15. Remembering the Architecture Through One Query

Return to:

```hql
select e
from Employee e
join e.department d
where d.name = :departmentName
  and e.salary >= :minimumSalary
order by e.salary desc
```

- **HQL:** Fetch `Employee` entities in the matching department meeting the salary threshold, sorted by descending salary.
- **Parser:** Validates query syntax and builds the input structure.
- **SQM:** Resolves `Employee`, `Department`, the `department` association, attribute types, predicates, and result type; from here the query has domain-model meaning.
- **SQL AST:** Converts entity and association meaning into tables, columns, joins, predicates, selections, and ordering.
- **SQL Translator/Dialect:** Renders valid SQL for the current DBMS along with parameter bind slots.
- **Hibernate query/JDBC plan:** Prepares execution, binding, and result mapping work; can reuse prepared work when eligible.
- **Database execution plan:** Database chooses scan, join, and sort strategies to run the received SQL.
- **Result processing:** Hibernate reads the JDBC `ResultSet`, constructs or looks up `Employee` instances in the persistence context, and returns Java results.

The durable mental model is: **HQL states entity-level intent → SQM establishes semantics → SQL AST models relational structure → dialect emits SQL → database decides execution → Hibernate builds Java results.** When a query is wrong or slow, identify which layer has the issue before changing HQL, mappings, fetch strategies, or indexes.
