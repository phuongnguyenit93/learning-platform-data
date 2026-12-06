# Common Table Expressions (CTEs) and Recursive Queries When Supported

A **Common Table Expression (CTE)** lets you name an intermediate query result using the `WITH` clause and reference it in the main query. In Hibernate's advanced HQL, CTEs help break complex computations into readable steps, reuse intermediate datasets, and—when both Hibernate and the database support it—express recursive queries over trees or graphs.

Recursive queries commonly appear in problems such as:

- Retrieving all sub-units under a department.
- Finding management chains or subordinate employees.
- Traversing a product category tree.
- Tracing dependent tasks or parent–child relationships.
- Computing depth, path, and traversal order over a hierarchy.

**Scope and compatibility notes:** CTEs are a major **HQL extension in Hibernate ORM 6.2 and later**, not portable JPQL syntax across all JPA providers. Hibernate can translate *non-recursive* CTEs into subqueries on some databases lacking native CTE support, yet it **cannot emulate recursive queries when the database lacks recursive CTE support**. Exact syntax, `SEARCH`/`CYCLE` support, and materialization hints must be verified against your Hibernate version, dialect, and database.

This lesson progresses from basic CTEs to recursive CTEs with `UNION ALL`, cycle detection, traversal ordering, Java examples with `EntityManager`, performance design, portability limits, and alternatives.

## 1. What Is a CTE and How Does It Differ from a Subquery?

Suppose you need customers whose total completed order value exceeds a threshold. Traditionally, you might use a subquery in `FROM` or a direct aggregate query. With a CTE, you name the intermediate result set:

~~~hql
with CustomerTotals as (
    select o.customer.id as customerId,
           sum(o.totalAmount) as amount
    from PurchaseOrder o
    where o.status = :status
    group by o.customer.id
)
select t.customerId, t.amount
from CustomerTotals t
where t.amount >= :minimum
order by t.amount desc
~~~

In this example:

1. `CustomerTotals` is the **CTE name**, not an `@Entity` name.
2. The parenthesized part is an HQL query producing an intermediate row set.
3. `customerId` and `amount` are aliases of the selected expressions.
4. The main query references the CTE as a data source in `FROM`.
5. `:status` and `:minimum` are named parameters bound from Java.

Depending on the dialect, generated SQL may use `WITH ... AS (...)` or a transformed query form. You do not need to declare a new entity named `CustomerTotals`.

### 1.1. Is a CTE a Physical Temporary Table?

Not necessarily. A CTE is a **logical query construct**. The database optimizer may inline, merge, reuse, or materialize the intermediate result depending on the DBMS, version, and query plan.

Do not assume every CTE always creates a physical table or executes exactly once. How it executes and caches results is up to the SQL engine, though it may be influenced by `MATERIALIZED`/`NOT MATERIALIZED` where supported.

### 1.2. When Is a CTE Worth Using?

CTEs are helpful when:

- A complex aggregation or filtering step needs a name and explicit reuse.
- Multiple calculation steps depend on one another.
- You want to break a query into blocks for readability.
- An intermediate result set must be reused within a single query.
- Recursion is needed—a capability ordinary subqueries cannot replace in all cases.

For simple queries, a direct `SELECT ... WHERE` is often clearer and more efficient. Do not add a CTE just because the syntax looks "advanced."

## 2. `WITH` Syntax in HQL

General structure:

~~~text
WITH CteName AS (
    <HQL query expression>
)
SELECT ...
FROM CteName alias
WHERE ...
~~~

Multiple CTEs can be comma-separated:

~~~hql
with
    PaidAmounts as (
        select p.order.id as orderId,
               sum(p.amount) as paid
        from Payment p
        group by p.order.id
    ),
    RequiredAmounts as (
        select l.order.id as orderId,
               sum(l.quantity * l.unitPrice) as required
        from OrderLine l
        group by l.order.id
    )
select r.orderId, r.required, p.paid
from RequiredAmounts r, PaidAmounts p
where r.orderId = p.orderId
  and p.paid < r.required
~~~

In this example, two CTEs are defined independently and logically joined by `r.orderId = p.orderId`. This illustrates structure, not a financial formula suitable for every payment state; real applications may need to handle `NULL`, refunds, and other constraints.

### 2.1. Placement and Naming of CTEs

The `WITH` clause precedes its corresponding query expression. Each CTE has an identifying name scoped to the query. Avoid ambiguous names colliding with entities, aliases, or reserved keywords.

A CTE name exists only for the duration of that query; it is not a permanently created and stored database table.

### 2.2. Declaring Referenced Columns

In HQL, select-item aliases inside a CTE are especially important:

~~~hql
with RankedCustomers as (
    select c.id as id,
           c.name as name,
           c.loyaltyPoints as points
    from Customer c
)
select r.id, r.name
from RankedCustomers r
where r.points > :threshold
~~~

The main query references `r.points` because the inner select item was aliased `points`. Do not confuse a CTE alias with an `@Entity` property; the CTE produces a row set carrying fields from its projection.

### 2.3. HQL Uses Entity and Property Names

When writing inside a CTE:

~~~hql
from PurchaseOrder o
where o.customer.id = :customerId
~~~

`PurchaseOrder` is the entity name and `customer` is an entity property. This is **HQL**, not native SQL using table `purchase_orders` or column `customer_id`.

If you want dialect-specific syntax from PostgreSQL, SQL Server, Oracle, or another DB, you can use `createNativeQuery()`, in which case you use physical schema/table/column names and manage portability yourself.

## 3. Non-Recursive CTEs via `EntityManager`

A complete Java example for an aggregate CTE:

~~~java
String hql = """
    with CustomerTotals as (
        select o.customer.id as customerId,
               sum(o.totalAmount) as amount
        from PurchaseOrder o
        where o.status = :status
        group by o.customer.id
    )
    select t.customerId, t.amount
    from CustomerTotals t
    where t.amount >= :minimum
    order by t.amount desc
    """;

List<Object[]> results = entityManager
    .createQuery(hql, Object[].class)
    .setParameter("status", OrderStatus.COMPLETED)
    .setParameter("minimum", new BigDecimal("1000000"))
    .getResultList();

for (Object[] row : results) {
    Long customerId = (Long) row[0];
    BigDecimal total = (BigDecimal) row[1];
    System.out.println(customerId + " : " + total);
}
~~~

The example assumes `PurchaseOrder.totalAmount` is `BigDecimal` and `PurchaseOrder.customer.id` is `Long`; actual aggregate return types must match your mapping/provider.

### 3.1. DTOs Instead of `Object[]`

Multi-column results can be mapped into a DTO in Java:

~~~java
public record CustomerTotalView(
    Long customerId,
    BigDecimal amount
) {}
~~~

After fetching `Object[]` from the query, map each row to the DTO. On Hibernate versions supporting suitable constructor projections, `select new ...` or typed result projections can be used per current APIs.

Do not assume every CTE can be returned directly as managed entities. CTE outputs often contain aggregates and computed fields that do not correspond to entity rows with persistent identity.

### 3.2. Can CTEs Replace Derived Subqueries?

Logically, a non-recursive CTE is close to a derived table/subquery in `FROM`. The advantages of a CTE are naming, structuring multi-step logic, and reuse.

However, whether rewriting is equivalent and efficient depends on:

- Correlation to the outer query.
- Grouping/aggregation clauses.
- `DISTINCT` or filtering.
- Optimizer plans.
- Whether the CTE is referenced once or multiple times.

Never assume every CTE is faster than a subquery.

## 4. Materialization Hints: `MATERIALIZED` and `NOT MATERIALIZED`

HQL supports materialization hints with this syntax:

~~~hql
with CustomerTotals as materialized (
    select o.customer.id as customerId,
           sum(o.totalAmount) as amount
    from PurchaseOrder o
    group by o.customer.id
)
select t.customerId, t.amount
from CustomerTotals t
~~~

And:

~~~hql
with CustomerTotals as not materialized (
    select o.customer.id as customerId,
           sum(o.totalAmount) as amount
    from PurchaseOrder o
    group by o.customer.id
)
select t.customerId, t.amount
from CustomerTotals t
~~~

Directional meanings:

| Hint | Intent |
| --- | --- |
| `MATERIALIZED` | Suggests the DB materialize the intermediate result |
| `NOT MATERIALIZED` | Suggests the DB inline/avoid materialization when suitable |
| Omitted | Lets the optimizer/provider decide by default |

These are **hints**, not mandatory directives across all dialects. Hibernate or the database may ignore or handle them differently. Some databases lack direct syntax for them; the provider may translate or omit the hint depending on capabilities.

### 4.1. When Can Hints Help?

When a CTE is referenced multiple times or performs expensive computation, materialization sometimes avoids recomputation. Conversely, materialization can block the optimizer from pushing outer filter predicates down into the query and add storage overhead for intermediate results.

Choose hints based on `EXPLAIN`/execution plans and measurements on real data, never a rigid rule that `MATERIALIZED` is always faster.

## 5. What Problems Do Recursive Queries Solve?

A tree structure consists of nodes in parent–child relationships:

~~~text
Company
├── Engineering
│   ├── Backend
│   │   ├── Platform
│   │   └── API
│   └── Frontend
└── Operations
    └── Support
~~~

To fetch all nodes under Engineering, a fixed query with one or two `JOIN`s breaks down whenever tree depth varies. You could issue repeated Java queries level by level, yet query round-trips increase.

A **Recursive CTE** lets the database iteratively query children of nodes found in the previous round, stopping when no new nodes remain.

A recursive CTE typically contains:

1. **Anchor/base query**: selects the initial set of nodes.
2. **`UNION ALL`**: combines anchor rows with recursive iterations.
3. **Recursive member**: references the CTE itself to find the next level of nodes.
4. **Termination condition**: no more children or an explicit bound.
5. **Cycle prevention**: required when the structure is not guaranteed to be a true tree.

~~~mermaid
flowchart TD
    A["Anchor: select root nodes"] --> B["Working set: newly discovered nodes"]
    B --> C["Recursive member: find child nodes"]
    C --> D{"New nodes found?"}
    D -->|"Yes"| E["Append results and continue"]
    E --> B
    D -->|"No"| F["Terminate, return complete set"]
~~~

## 6. Sample Entity for an Organization Tree

Assume entity `OrgUnit`:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "org_units")
public class OrgUnit {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "parent_id")
    private OrgUnit parent;

    protected OrgUnit() {}

    public OrgUnit(String name, OrgUnit parent) {
        this.name = name;
        this.parent = parent;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public OrgUnit getParent() {
        return parent;
    }
}
~~~

Illustrative schema:

~~~sql
CREATE TABLE org_units (
    id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    parent_id BIGINT NULL,
    CONSTRAINT fk_org_unit_parent
        FOREIGN KEY (parent_id) REFERENCES org_units(id)
);

CREATE INDEX idx_org_units_parent
    ON org_units(parent_id);
~~~

`parent_id` creates a self-referencing relationship. With this foreign key alone, the database ensures parents exist, yet it **does not automatically prove the data is cycle-free**.

For example, if business operations permit arbitrary parent updates:

~~~text
A.parent = B
B.parent = C
C.parent = A
~~~

That is a cyclic graph, no longer a true tree. Recursive queries must account for this scenario.

## 7. Recursive CTEs in HQL: Anchor + `UNION ALL`

Hibernate HQL supports recursive syntax structured as:

~~~hql
with Subtree as (
    select root.id as id,
           root.name as name,
           0 as depth
    from OrgUnit root
    where root.id = :rootId

    union all

    select child.id as id,
           child.name as name,
           parent.depth + 1 as depth
    from Subtree parent
    join OrgUnit child
      on child.parent.id = parent.id
)
select s.id, s.name, s.depth
from Subtree s
order by s.depth, s.id
~~~

This example targets **HQL CTE support in Hibernate 6.2+**, not plain JPQL. Notice property names like `child.parent.id` are HQL property paths; never write `child.parent_id` unless the entity actually has that property.

### 7.1. Anchor Query

~~~hql
select root.id as id,
       root.name as name,
       0 as depth
from OrgUnit root
where root.id = :rootId
~~~

The anchor selects the starting node and assigns depth 0.

To fetch all root nodes across the entire forest:

~~~hql
where root.parent is null
~~~

If the application uses tenants or tree-based authorization, the anchor must filter accurately to nodes the user is allowed to access; do not start from all roots unnecessarily.

### 7.2. Recursive Member

~~~hql
select child.id as id,
       child.name as name,
       parent.depth + 1 as depth
from Subtree parent
join OrgUnit child
  on child.parent.id = parent.id
~~~

`Subtree parent` is the CTE working set from the prior step, and `OrgUnit child` is a regular mapped entity. The `JOIN` condition finds nodes whose parent matches already-discovered nodes.

Each iteration produces new rows and increments depth by 1.

### 7.3. Why Use `UNION ALL`?

`UNION ALL` keeps rows from the anchor and recursive member without deduplicating full rows like `UNION`.

In a proper tree traversal, each node has one parent and row generation per level naturally aligns with `UNION ALL`, avoiding unnecessary deduplication overhead.

However, `UNION ALL` will loop infinitely or generate repeated rows if a cycle exists without a stopping mechanism. While `UNION` eliminates exact duplicate rows, it is **not a reliable cycle guard** when the projection includes `depth` changing every step, because the same node at different depths remains distinct rows.

### 7.4. Do Not Blindly Add `WITH RECURSIVE` in HQL

In PostgreSQL or some other SQL dialects, recursive CTEs are written:

~~~sql
WITH RECURSIVE ...
~~~

In Hibernate HQL, `WITH ... AS (...)` detects self-referencing CTEs automatically; the HQL example above **does not require the `RECURSIVE` keyword**. Hibernate generates dialect-appropriate SQL, adding `RECURSIVE` when the target database requires it.

Never paste native SQL verbatim into HQL without checking the HQL grammar.

## 8. Calling a Recursive CTE from Java

One way using `EntityManager`:

~~~java
public record OrgUnitTreeRow(
    Long id,
    String name,
    int depth
) {}
~~~

~~~java
String hql = """
    with Subtree as (
        select root.id as id,
               root.name as name,
               0 as depth
        from OrgUnit root
        where root.id = :rootId

        union all

        select child.id as id,
               child.name as name,
               parent.depth + 1 as depth
        from Subtree parent
        join OrgUnit child
          on child.parent.id = parent.id
    )
    select s.id, s.name, s.depth
    from Subtree s
    order by s.depth, s.id
    """;

List<Object[]> rows = entityManager
    .createQuery(hql, Object[].class)
    .setParameter("rootId", rootId)
    .getResultList();

List<OrgUnitTreeRow> result = rows.stream()
    .map(row -> new OrgUnitTreeRow(
        (Long) row[0],
        (String) row[1],
        ((Number) row[2]).intValue()
    ))
    .toList();
~~~

The example assumes `id` maps to `Long`. In real systems, the numeric type returned for computed expressions can vary by provider/dialect; `Number.intValue()` safely converts depth to `int` in the DTO.

The query returns a **projection**, not a list of fully managed `OrgUnit` entities. If you subsequently need to mutate entities, load the necessary entities inside a transaction rather than assuming the CTE hydrated a managed object graph.

### 8.1. What If `rootId` Does Not Exist?

The anchor returns 0 rows, so the recursive member has nothing to expand. The whole query returns an empty list. Depending on the API contract, return an empty list or distinguish a missing root via a prior check.

### 8.2. What If the Root Has Multiple Branches?

The recursive member generates all matching children for every parent in the working set. The CTE does not merely follow a single path to one leaf—it retrieves the **entire subtree**.

### 8.3. Depth in the Example

- Root: depth 0.
- Direct children: depth 1.
- Grandchildren: depth 2.
- Next level: depth 3, etc.

Depth is a logical result computed by the query; storing a physical `depth` column in `org_units` is not mandatory.

## 9. Protecting Recursion Against Cycles

If the data contains A → B → C → A, a recursive CTE using `UNION ALL` can produce:

~~~text
A depth 0
B depth 1
C depth 2
A depth 3
B depth 4
C depth 5
...
~~~

This consumes resources or causes the database to abort the query upon hitting recursion limits. **Never assume parent–child data is valid** solely because a foreign key exists.

### 9.1. The `CYCLE` Clause in HQL

Hibernate supports `CYCLE` syntax for recursive CTEs:

~~~hql
with Subtree as (
    select root.id as id,
           root.name as name,
           0 as depth
    from OrgUnit root
    where root.id = :rootId

    union all

    select child.id as id,
           child.name as name,
           parent.depth + 1 as depth
    from Subtree parent
    join OrgUnit child
      on child.parent.id = parent.id
)
cycle id set isCycle to true default false
select s.id, s.name, s.depth, s.isCycle
from Subtree s
order by s.depth, s.id
~~~

Here:

- `id` is the CTE column used as the cycle-detection key.
- `isCycle` is the synthetic marker column produced by `CYCLE`.
- `true` indicates a cycle according to the clause semantics.
- The engine stops expanding branches where a cycle is detected.

`CYCLE` syntax and generated SQL depend on Hibernate/dialect support. Hibernate can emulate `CYCLE` when the DB supports recursion but lacks native `CYCLE` syntax, depending on dialect capabilities.

### 9.2. `CYCLE` Does Not Replace Tree Validation

Best practice is still validating parent updates on write:

- Forbid a node from being its own parent.
- Forbid a node from pointing to any of its own descendants.
- Keep relationships within the same tenant/data domain.
- Enforce proper transaction and concurrency controls.

`CYCLE` makes queries safer when data is corrupt or genuinely graph-shaped, not an excuse to skip business validation.

### 9.3. Limiting Depth

An additional safeguard:

~~~hql
with Subtree as (
    select root.id as id,
           root.name as name,
           0 as depth
    from OrgUnit root
    where root.id = :rootId

    union all

    select child.id as id,
           child.name as name,
           parent.depth + 1 as depth
    from Subtree parent
    join OrgUnit child
      on child.parent.id = parent.id
    where parent.depth < :maxDepth
)
select s.id, s.name, s.depth
from Subtree s
~~~

`:maxDepth` bounds returned depth, e.g., 10. This blocks runaway recursion, yet **does not distinguish** a valid deep tree from a cycle and can truncate legitimate nodes if the tree exceeds the bound.

Pick limits fitting business rules and combine with cycle checks where appropriate.

## 10. `SEARCH`: Depth-First and Breadth-First Traversal Order

In tree queries, you sometimes want results ordered **depth-first** or **breadth-first**.

HQL supports `SEARCH` on recursive CTEs; for example:

~~~hql
with Tree as (
    select root.id as id,
           root.name as name
    from OrgUnit root
    where root.id = :rootId

    union all

    select child.id as id,
           child.name as name
    from Tree parent
    join OrgUnit child
      on child.parent.id = parent.id
)
search depth first by id set traversalOrder
select t.id, t.name
from Tree t
order by t.traversalOrder
~~~

Switching to breadth-first:

~~~hql
with Tree as (
    select root.id as id,
           root.name as name
    from OrgUnit root
    where root.id = :rootId

    union all

    select child.id as id,
           child.name as name
    from Tree parent
    join OrgUnit child
      on child.parent.id = parent.id
)
search breadth first by id set traversalOrder
select t.id, t.name
from Tree t
order by t.traversalOrder
~~~

Here `traversalOrder` is a synthetic column generated by `SEARCH` for sorting.

**Common pitfall:** `SEARCH` defines the logical traversal order and ordering column; the application must still include `ORDER BY traversalOrder` to guarantee a **deterministic result set order**. Never rely on arbitrary SQL engine row ordering.

### 10.1. `SEARCH` Differs from `ORDER BY depth`

`ORDER BY depth, id` sorts by level, approximating breadth-first for simple trees without encoding full traversal paths/order. `SEARCH DEPTH FIRST` constructs full depth-first traversal ordering over the specified columns.

When you only need level grouping, a computed depth column may suffice. When explicit traversal order is required, `SEARCH` is more meaningful.

### 10.2. Dialect-Dependent Support

Not every database supports native SQL `SEARCH` syntax. Hibernate can emulate the search clause on eligible databases in certain cases. However, if the database itself lacks recursive CTE support, emulating `SEARCH` cannot make a recursive query feasible.

Always inspect the generated SQL and test on your system's real database.

## 11. Combining `CYCLE` and `SEARCH`

Graph traversal problems often require both:

- Traversal ordering suitable for the UI.
- Cycle detection to avoid infinite recursion.

HQL can include both `SEARCH` and `CYCLE` after the CTE definition:

~~~hql
with Tree as (
    select root.id as id,
           root.name as name
    from OrgUnit root
    where root.id = :rootId

    union all

    select child.id as id,
           child.name as name
    from Tree parent
    join OrgUnit child
      on child.parent.id = parent.id
)
search breadth first by id set traversalOrder
cycle id set isCycle to true default false
select t.id, t.name, t.isCycle
from Tree t
order by t.traversalOrder
~~~

When combining `SEARCH` and `CYCLE`, verify your dialect's translation support and database limits. The synthetic columns `traversalOrder` and `isCycle` defined by the CTE are not real fields on the `OrgUnit` entity.

### 11.1. Which Row Receives the Cycle Marker?

When a repeated node is encountered along a path, the provider/database may emit the cycle-marked row and stop expanding from it, per clause semantics. Do not assume repeated rows are automatically omitted from the result. If the UI wants only non-cyclic rows, filter `isCycle = false` using compatible data types and HQL syntax.

### 11.2. Cycle Detection Key

In our example, each `OrgUnit` has a unique ID, so `cycle id` fits. For graphs carrying extra state, select a key sufficient to identify a node/state uniquely. Choosing a non-unique column can block valid branches; choosing a constantly changing column like depth prevents cycles from being detected as intended.

## 12. Distinguishing HQL CTEs from Native SQL

HQL example:

~~~hql
with Tree as (
    select n.id as id,
           n.name as name,
           0 as depth
    from OrgUnit n
    where n.id = :rootId

    union all

    select c.id as id,
           c.name as name,
           p.depth + 1 as depth
    from Tree p
    join OrgUnit c on c.parent.id = p.id
)
select id, name, depth
from Tree
~~~

On PostgreSQL, native SQL would be written:

~~~sql
WITH RECURSIVE tree(id, name, depth) AS (
    SELECT id, name, 0
    FROM org_units
    WHERE id = :rootId

    UNION ALL

    SELECT c.id, c.name, p.depth + 1
    FROM tree p
    JOIN org_units c ON c.parent_id = p.id
)
SELECT id, name, depth
FROM tree;
~~~

Key differences:

| Aspect | HQL | Native SQL |
| --- | --- | --- |
| Data source name | `OrgUnit` entity name | `org_units` table name |
| Parent relationship | `c.parent.id` property path | `c.parent_id` column |
| Recursion | Self-referencing `WITH Tree AS (...)` | Many DBs require `WITH RECURSIVE` |
| Portability | Depends on Hibernate HQL + dialect | Depends on DB SQL dialect |
| Results | HQL projection/entity per select | Native result mapping/projection |
| `SEARCH`/`CYCLE` support | Hibernate may translate/emulate | Depends on direct DB support |

If Hibernate/dialect cannot generate suitable recursive SQL for your database, native SQL still **cannot overcome a DB that lacks recursive CTEs**; in that case, use another strategy or a DB-specific feature.

### 12.1. When Is Native SQL More Appropriate?

Native SQL is worth considering when:

- Database-specific hints not expressible in HQL are needed.
- Vendor-specific path/array/JSON functions are required.
- Graph queries rely on proprietary features like `CONNECT BY` in a specific DBMS.
- Query optimization requires direct control over a specialized execution plan.
- Supporting an older Hibernate version lacking HQL CTE support.

In return, native SQL requires per-DB testing, manual management of table/column names, and explicit result mapping.

## 13. Does the Database Support CTEs?

Non-recursive CTEs and recursive CTEs are two different capability tiers. Hibernate can rewrite certain non-recursive CTEs into subqueries when a DB lacks native CTEs. Recursive CTEs, however, require an SQL engine capable of recursive execution.

Hibernate dialects may expose corresponding capabilities such as:

- `supportsRecursiveCTE()`
- `supportsRecursiveSearchClause()`
- `supportsRecursiveCycleClause()`

These are internal/dialect API indicators, not promises that every configuration across all versions behaves identically. Verify using your exact DB dialect and Hibernate version.

### 13.1. Step-by-Step Verification

1. Determine the Hibernate ORM version.
2. Determine the database product and version.
3. Identify the active Hibernate dialect.
4. Test a simple non-recursive CTE.
5. Test a recursive CTE on a small, cycle-free tree.
6. Test a cyclic case and `CYCLE` if needed.
7. Inspect the SQL generated by Hibernate.
8. Run integration tests on the real DB, not just an in-memory DB.
9. Check DB recursion limits.
10. Measure execution plans on large datasets.

### 13.2. JPQL Compliance Mode

CTEs are an HQL extension relative to traditional JPQL. If an application enables Hibernate's strict JPQL compliance mode, queries using extensions may be rejected.

Do not assume a query running via `EntityManager.createQuery()` is portable JPQL syntax. `EntityManager` executes Hibernate HQL extensions whenever Hibernate is the JPA provider.

## 14. Performance and Indexing for Tree Queries

Recursive CTEs can be efficient when properly designed, but they are not automatically cheap.

### 14.1. Indexing the Parent Key

In the recursive member:

~~~hql
join OrgUnit child
  on child.parent.id = parent.id
~~~

SQL typically looks up children by `parent_id`. An index:

~~~sql
CREATE INDEX idx_org_units_parent
ON org_units(parent_id);
~~~

can speed up child lookups depending on table size, data distribution, and the optimizer.

This index will not solve every performance bottleneck automatically; still check `EXPLAIN`, actual row counts, and lock/I/O overhead.

### 14.2. Restricting the Starting Point

If you only need the subtree of one root, use:

~~~hql
where root.id = :rootId
~~~

in the anchor rather than selecting all roots. Narrowing the seed early reduces the number of expanded nodes.

### 14.3. Limiting Depth When Business Rules Permit

Adding `parent.depth < :maxDepth` inside the recursive member bounds work. Ensure you know whether the UI expects the **entire tree** or only 2–3 levels. Implicit limits can silently hide deeper nodes from users.

### 14.4. Project Only Needed Columns

If you only need ID, name, and depth:

~~~hql
select s.id, s.name, s.depth
from Subtree s
~~~

Avoid loading full `OrgUnit` entities along with all associations/collections just to render a tree UI. Projection shrinks JDBC payload and prevents accidental N+1 queries caused by serializers touching lazy entities.

### 14.5. Outer `LIMIT` May Not Limit Recursion

Writing:

~~~hql
select s.id, s.name
from Subtree s
order by s.depth
limit 100
~~~

does not guarantee the database stops after expanding 100 nodes. Depending on the execution plan, the database may materialize or sort large recursive CTE outputs before applying `LIMIT`.

To guard against runaway queries, place predicates in the anchor/recursive member, limit depth, validate inputs, and apply appropriate query timeouts.

## 15. CTEs, Transactions, and Data Consistency

A recursive CTE reads a snapshot/set of rows under the active transaction's isolation level. If concurrent transactions modify the tree, result consistency depends on database MVCC, locking, and isolation level.

For instance, while reading descendants, another transaction might reparent a node. A recursive query does not automatically acquire pessimistic locks on every node merely by traversing the tree.

If using the results for critical mutations such as:

- Deleting an entire subtree.
- Changing branch permissions.
- Moving a category with many child nodes.
- Calculating tree-wide quota totals.

design transaction and concurrency controls that protect invariants, rather than relying solely on the ID list returned by a recursive CTE.

### 15.1. Reading via CTE Does Not Guarantee Freshness vs. Managed Entities

Hibernate's persistence context may already hold previously loaded managed entities. A CTE projection reading directly from the database can have different state semantics from managed entities. When mixing CTE queries with entity mutations in the same transaction, account for flush mode, isolation, and managed state.

### 15.2. CTEs Do Not Auto-Commit

`EntityManager.createQuery()` executing a read CTE does not end the transaction. If the application performs DML afterward, commit/rollback remains governed by the transaction boundary.

## 16. Multi-Tenancy and Query Safety

In multi-tenant systems, a tree table may hold nodes from multiple tenants. Filtering only the anchor may be insufficient if bad data or mappings allow cross-tenant links.

Suppose `OrgUnit` has `tenantId`:

~~~hql
with Subtree as (
    select root.id as id,
           root.tenantId as tenantId,
           0 as depth
    from OrgUnit root
    where root.id = :rootId
      and root.tenantId = :tenantId

    union all

    select child.id as id,
           child.tenantId as tenantId,
           parent.depth + 1 as depth
    from Subtree parent
    join OrgUnit child
      on child.parent.id = parent.id
    where child.tenantId = :tenantId
)
select s.id, s.depth
from Subtree s
~~~

Tenant predicates in both the anchor and recursive member prevent expanding across unintended tenants. The database schema should also enforce constraints forbidding cross-tenant parent–child links, rather than relying on queries alone.

### 16.1. Bind Parameters; Never Concatenate Input into HQL

Do not build queries by concatenating `rootId`, `tenantId`, or arbitrary client filters into HQL. Use named parameters:

~~~java
query.setParameter("rootId", rootId);
query.setParameter("tenantId", tenantId);
~~~

CTE names and aliases should be hardcoded, never letting user input dictate arbitrary HQL expressions.

### 16.2. Prevent Unbounded Requests

An API accepting any `rootId` and traversing an entire large graph can trigger very expensive queries. Apply safeguards:

- Authorize access to the root.
- Bound depth or node count per business rules.
- Set query timeouts.
- Use UI-level pagination or lazy expansion.
- Offload large analytical workloads to asynchronous jobs.
- Track slow-query metrics and alerts.

## 17. What to Do When Recursive CTEs Are Not Supported?

If the database lacks recursive CTE support, Hibernate cannot emulate recursion simply by rewriting HQL into a normal subquery.

Alternatives include:

### 17.1. Level-by-Level Traversal in Java

General breadth-first algorithm:

~~~text
result   = []
frontier = [rootId]
visited  = set()

while frontier is not empty:
    nextFrontier = []
    query all children WHERE parent_id IN frontier

    for child:
        if child.id not in visited:
            add child to result
            mark visited
            add child.id to nextFrontier

    frontier = nextFrontier
~~~

You can batch queries per level instead of querying per node, avoiding N+1. Maintain a `visited` set to handle cycles, cap depth/node count, and respect `IN`-clause parameter limits.

The downside is multiple network round-trips proportional to depth and maintaining a consistent read view across queries under concurrent updates.

### 17.2. Closure Table

Store ancestor–descendant pairs in a dedicated table:

~~~sql
CREATE TABLE org_unit_closure (
    ancestor_id BIGINT NOT NULL,
    descendant_id BIGINT NOT NULL,
    depth INTEGER NOT NULL,
    PRIMARY KEY (ancestor_id, descendant_id)
);
~~~

Fetching all descendants:

~~~sql
SELECT descendant_id, depth
FROM org_unit_closure
WHERE ancestor_id = ?;
~~~

Pros: very fast descendant/ancestor queries with proper indexes. Cons: adding or moving a branch requires updating many closure table rows consistently.

### 17.3. Materialized Path

Store the ancestor path, for example:

~~~text
/1/4/9/
~~~

Finding descendants by prefix can be fast with appropriate path data types and indexes. However, reparenting requires updating paths across the entire subtree; querying/indexing depends on the DB.

### 17.4. Nested Set

Store `left`/`right` values representing tree traversal order. Descendant queries become range queries, yet inserts, deletes, and node moves are complex and write-heavy.

### 17.5. Database-Specific Tree Features

Some databases provide proprietary hierarchical query syntax like `CONNECT BY`. Using them requires native SQL or provider-specific APIs, accepting vendor lock-in and dedicated tests. Hibernate HQL does not unify all proprietary tree features into a single portable syntax.

## 18. Comparing Tree Representation Approaches

| Approach | Reading descendants | Updating tree | Portability | Key notes |
| --- | --- | --- | --- | --- |
| Adjacency list + recursive CTE | Good if DB supports it | Usually updates `parent_id` | HQL depends on recursive CTE dialect | Simple, easy schema management |
| Level-by-level Java traversal | Multiple queries by depth | Usually updates `parent_id` | High with basic JPQL/SQL | Requires visited set, batching, consistency |
| Closure table | Fast descendant queries | Complex closure updates | High with standard SQL | Extra table and write overhead |
| Materialized path | Prefix/path queries | Moving branches can be write-heavy | Depends on path type/index | Good for read-heavy workloads |
| Nested set | Range queries | Expensive tree updates | Fairly standard SQL | Fits rarely modified trees |
| Native hierarchical SQL | Depends on DB capability | Model-dependent | Low | Relies on proprietary DB features |

No single model fits every system. Choose based on node count, depth, read/write ratio, move frequency, and database capabilities.

## 19. Common Errors When Writing HQL CTEs

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Parser rejects `WITH` | Hibernate too old or strict JPQL compliance | Check Hibernate version and HQL mode |
| HQL uses `WITH RECURSIVE` like PostgreSQL | Mixing native SQL syntax into HQL | Use `WITH ... AS (...)` per Hibernate HQL |
| `org_units` unrecognized in HQL | Using table name instead of entity | Use entity name `OrgUnit` |
| Using `parent_id` as an HQL property | Confusing SQL column with Java property | Use `child.parent.id` |
| Missing aliases on CTE fields | CTE fields cannot be referenced clearly | Declare `AS id`, `AS depth`, ... |
| `UNION`/`UNION ALL` column counts differ | Anchor and recursive member mismatch | Align expression count, order, and types |
| Does not terminate on cycles | Cyclic graph keeps expanding via `UNION ALL` | Use `CYCLE`, visited set, depth guard |
| Using `UNION` assuming it stops all cycles | Rows with differing depth are still distinct | Pick cycle detection on the right key |
| `SEARCH` declared but output unordered | Missing `ORDER BY` on search column | Add `ORDER BY traversalOrder` |
| Recursive CTE fails on DB | Dialect/DB lacks recursion support | Choose alternative DB, model, or algorithm |
| Materialization hint does not speed up query | Hint unsupported or optimizer chooses another plan | Measure with `EXPLAIN` instead of guessing |
| Very slow on large trees | Missing `parent_id` index or overly broad root | Add index, narrow anchor, limit scope |
| API leaks across tenants | Filtering only root or cross-tenant data | Constrain recursive member too |
| `LIMIT 100` still slow | DB executes recursion before `LIMIT` | Bound recursive member and redesign query |

## 20. Sample Service: Fetching a Depth-Bounded Subtree

For a tree display API, define a DTO:

~~~java
public record OrgUnitNodeView(
    Long id,
    String name,
    int depth
) {}
~~~

Illustrative service:

~~~java
@Service
public class OrgUnitQueryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public List<OrgUnitNodeView> findSubtree(
            Long rootId,
            int maxDepth) {

        if (rootId == null) {
            throw new IllegalArgumentException("rootId is required");
        }
        if (maxDepth < 0 || maxDepth > 20) {
            throw new IllegalArgumentException(
                "maxDepth is out of allowed range");
        }

        String hql = """
            with Subtree as (
                select root.id as id,
                       root.name as name,
                       0 as depth
                from OrgUnit root
                where root.id = :rootId

                union all

                select child.id as id,
                       child.name as name,
                       parent.depth + 1 as depth
                from Subtree parent
                join OrgUnit child
                  on child.parent.id = parent.id
                where parent.depth < :maxDepth
            )
            cycle id set isCycle to true default false
            select s.id, s.name, s.depth
            from Subtree s
            where s.isCycle = false
            order by s.depth, s.id
            """;

        List<Object[]> rows = em.createQuery(hql, Object[].class)
            .setParameter("rootId", rootId)
            .setParameter("maxDepth", maxDepth)
            .getResultList();

        return rows.stream()
            .map(r -> new OrgUnitNodeView(
                (Long) r[0],
                (String) r[1],
                ((Number) r[2]).intValue()
            ))
            .toList();
    }
}
~~~

**Example assumptions:** Hibernate version and dialect support recursive CTEs and the `CYCLE` clause, the database supports recursion, `OrgUnit` has the described mappings, and `rootId` is authorized at the proper layer. If the dialect cannot handle `CYCLE`, use another cycle-detection strategy or apply the query only to trees validated to be acyclic.

### 20.1. Why Is the `maxDepth` Bound Inside the Recursive Member?

The condition:

~~~hql
where parent.depth < :maxDepth
~~~

prevents expanding nodes at deeper levels. If you only filter `s.depth <= :maxDepth` in the outer query, the database may still perform many unnecessary recursion iterations before applying the outer filter.

### 20.2. What If You Want to Return `isCycle` Too?

Add `s.isCycle` to `SELECT` and the DTO to inform the client which branch was halted due to a cycle. This helps administrative tools fix broken trees, whereas normal APIs typically return only non-cyclic nodes.

### 20.3. Why Not Return `OrgUnit` Entities Directly?

A tree can contain thousands of nodes. Returning managed entities with lazy associations can cause serializers to trigger N+1 queries or pull in uncontrolled object graphs. A DTO carrying ID, name, and depth lets the UI render the tree without extra associations.

## 21. Testing CTEs and Recursive Queries

An integration test suite should include at least this minimal dataset:

~~~text
A (root)
├── B
│   └── D
└── C
    └── E

F (another root)
~~~

Test scenarios:

1. **Root A:** returns A, B, C, D, E; excludes F.
2. **Root B:** returns only B and D.
3. **Non-existent root:** returns empty result.
4. **`maxDepth = 0`:** returns only the root.
5. **`maxDepth = 1`:** root and direct children.
6. **Leaf node with no children:** returns exactly one row.
7. **Cycle:** does not hang; detects or rejects invalid data per contract.
8. **Multi-tenant:** does not read nodes from other tenants.
9. **Large dataset:** measure query duration and rows processed.
10. **Real DB:** verify exact SQL and dialect behavior.

If unit tests run on H2 or an in-memory DB while production runs PostgreSQL, SQL Server, or Oracle, add integration tests running on the production database product and major version, because recursive CTEs, materialization, and search/cycle support differ.

### 21.1. Verifying Depth Values

Expect A at depth 0, B/C at depth 1, D/E at depth 2. Assert both node counts and depths; do not assert row counts alone, since a query with duplicate paths can match expected row counts on small datasets.

### 21.2. Query Timeouts

With broken hierarchies or very wide roots, queries can run long. Alongside `CYCLE` and depth bounds, configure a query timeout:

~~~java
query.setHint("jakarta.persistence.query.timeout", 3000);
~~~

Timeout is in milliseconds under the standard JPA hint; enforcement and driver cancellation behavior depend on the provider and database. Timeouts are an extra safeguard, not a substitute for validation and query bounds.

## 22. Practice Exercises

### Exercise 1 — Distinguishing a CTE from a Real Table

Read this HQL:

~~~hql
with ActiveOrders as (
    select o.id as id, o.totalAmount as total
    from PurchaseOrder o
    where o.status = :status
)
select a.id, a.total
from ActiveOrders a
~~~

Is `ActiveOrders` an entity, table, view, or query-scoped intermediate result? Why does it not need an `@Entity` class?

### Exercise 2 — Two Sequential CTEs

Write an HQL query declaring one CTE summarizing order count per customer and another summarizing total amount per customer, then joining them by `customerId`. Which select items need aliases?

### Exercise 3 — Anchor and Recursive Member

Given tree A → B → D, A → C, write a recursive CTE returning all descendants of A with depth. What does the anchor select? How does the recursive member join?

### Exercise 4 — `UNION` vs. `UNION ALL`

Why is `UNION ALL` normally used for traversal? If data has cycle A → B → A and the projection increments `depth` each step, is `UNION` guaranteed to terminate?

### Exercise 5 — `SEARCH` and `CYCLE`

In a recursive CTE, how do `SEARCH BREADTH FIRST` and `CYCLE id` solve two different problems? Why is `ORDER BY traversalOrder` still needed?

### Exercise 6 — How Does HQL Differ from PostgreSQL SQL?

A developer pastes `WITH RECURSIVE ... FROM org_units ... parent_id` into `EntityManager.createQuery()`. Explain why the parser can reject it and how to rewrite it using `OrgUnit`/`parent` in HQL.

### Exercise 7 — Database Support

A database lacks recursive CTE support. Why can Hibernate not rewrite a recursive query into an ordinary subquery? Propose two alternatives.

### Exercise 8 — Performance and Security

An API lets users supply `rootId` to load an entire tree. List at least five measures to prevent oversized queries or cross-tenant data leaks.

### Exercise 9 — Materialization

Compare `AS MATERIALIZED` and `AS NOT MATERIALIZED`. Why use execution plans rather than assuming materialized CTEs are always faster?

### Exercise 10 — Testing Bad Data

An `OrgUnit` sets its parent to itself. Write a test scenario ensuring the query does not loop infinitely and the API returns an error or halts the cycle appropriately.

### Suggested Answers

- **Exercise 1:** `ActiveOrders` is a query-scoped CTE, not an entity or required physical table.
- **Exercise 2:** Alias `customerId`, `count`, and `total` and reference those names in the outer query.
- **Exercise 3:** The anchor selects A at depth 0; the recursive member finds children whose parent ID matches the ID from the previous CTE iteration.
- **Exercise 4:** `UNION ALL` avoids deduplication cost; `UNION` will not reliably stop a cycle if `depth` changes and rows are not identical.
- **Exercise 5:** `SEARCH` controls traversal ordering and `CYCLE` detects loops; `ORDER BY` guarantees result ordering.
- **Exercise 6:** HQL uses entities/properties and self-referencing `WITH`; native SQL uses tables/columns and may require `WITH RECURSIVE`.
- **Exercise 7:** Recursion requires iterative working-set execution in the engine; use batched Java BFS or closure tables/materialized paths.
- **Exercise 8:** Root authorization, tenant filters in both anchor and recursive branches, `maxDepth`, `maxNodes`, timeouts, indexes, metrics, and DTOs.
- **Exercise 9:** The two hints steer materialization vs. inlining; actual performance depends on the optimizer/dialect and must be measured.
- **Exercise 10:** Block self-parenting on write, and use `CYCLE` or visited sets plus timeouts/depth bounds on read.

---

## Summary

**Non-recursive CTEs** in HQL name intermediate result sets with `WITH`, making complex queries easier to read and reuse. **Recursive CTEs** expand result sets via an anchor query plus a recursive member using `UNION ALL`, fitting tree and graph data; HQL does not require SQL's `WITH RECURSIVE` keyword.

**Most critical limitation:** true recursive CTE capability depends on the Hibernate version, dialect, and database. Hibernate can rewrite ordinary CTEs, yet cannot emulate recursion when the DB lacks recursive execution. When using recursion, guard against cycles, cap depth, enforce access controls, and monitor performance; when unsupported, consider level-by-level traversal, closure tables, or another tree model.

**Official reference:** [Hibernate ORM 6.6 — HQL Guide, Common Table Expressions](https://docs.hibernate.org/orm/6.6/querylanguage/html_single/#hql-with).
