# Set Operations When Supported by the Version

When querying data, you sometimes need to combine the results of multiple independent `SELECT` queries into a single result set. For example, a search screen needs to display both customer emails and supplier emails; a report needs product codes appearing in both sources; or a process needs accounts present in the active list but absent from the blocked list.

SQL solves this class of requirements using **set operations**: `UNION`, `INTERSECT`, and `EXCEPT`. Modern Hibernate Query Language (HQL) supports these operators, along with their `ALL` variants, when the Hibernate version and database dialect are compatible. Jakarta Persistence 3.2 also incorporates these operators into standard JPQL. On older JPA versions, you must not assume set-operation syntax is portable JPQL.

This lesson belongs to the **Advanced HQL** chapter of the *Data Persistence Relational Access ORM Hibernate* module. It focuses on set semantics, the difference between eliminating and retaining duplicates, compatibility conditions across `SELECT` branches, combining queries, version limitations, and fallback options when an environment does not yet support them.

## 1. Set Operations Work on Entire `SELECT` Results

A `SELECT` statement produces a result set. A set operation takes the results of two or more `SELECT` queries and combines them according to set rules.

~~~text
Query A ──► Result set A ──┐
                           ├── Set operation ──► Final result set
Query B ──► Result set B ──┘
~~~

SQL example:

~~~sql
SELECT email FROM customers
UNION
SELECT email FROM suppliers;
~~~

The statement above does not `JOIN` two tables via foreign keys. It retrieves email values from two results and combines them.

In HQL/JPQL, you query **Java entities and attributes** instead of SQL table/column names:

~~~hql
select c.email
from Customer c
union
select s.email
from Supplier s
~~~

The operators apply to **entire result rows** of each branch, not single-expression comparisons like `=`, `IN`, or `LIKE`.

## 2. Core Concepts to Understand

| Concept | Meaning |
| --- | --- |
| Result set | Rows produced by a `SELECT` query |
| Projection | Values/columns selected in each result row |
| Duplicate elimination | Removing duplicate rows across the entire projection |
| Multiplicity | Number of times a row appears in the result |
| Set | A collection where occurrence counts do not matter |
| Bag/multiset | A result set that can contain multiple occurrences of the same value |

An important point: whether two rows are duplicates is determined across **all selected columns**, not just an ID or a single column the developer cares about.

For example, two rows:

| email | source |
| --- | --- |
| an@example.test | CUSTOMER |
| an@example.test | SUPPLIER |

are not duplicates if the query selects both `email` and `source`, even though the emails match. If only `email` is selected, they are treated as the same row by duplicate-eliminating operators.

## 3. Supported Operators

Modern HQL and Jakarta Persistence 3.2 define the following variants:

| Operator | Meaning | Duplicate handling |
| --- | --- | --- |
| `UNION` | Union of two results | Eliminates duplicates |
| `UNION ALL` | Union of two results | Keeps all occurrences |
| `INTERSECT` | Intersection of two results | Eliminates duplicates |
| `INTERSECT ALL` | Intersection by multiplicity | Keeps minimum match count |
| `EXCEPT` | Rows in left but not in right | Eliminates duplicates |
| `EXCEPT ALL` | Difference by multiplicity | Subtracts right occurrence count from left |

Operators without `ALL` eliminate duplicates by default. `ALL` instructs the query to retain or compute occurrence counts according to multiset rules.

Do not confuse `EXCEPT` with `MINUS` used in some SQL dialects. In HQL/JPQL, the keyword for set difference is `EXCEPT`.

## 4. Data Example to Visualize Results

Suppose two queries each return one column `code`.

**Result A:**

| code |
| --- |
| A |
| A |
| A |
| B |
| B |
| C |

**Result B:**

| code |
| --- |
| A |
| B |
| B |
| B |
| D |

We can describe the outcomes:

| Operation | Result | Explanation |
| --- | --- | --- |
| A `UNION` B | A, B, C, D | Each value appears only once |
| A `UNION ALL` B | A, A, A, A, B, B, B, B, C, D | Keeps all occurrences |
| A `INTERSECT` B | A, B | Keeps values in both, eliminates duplicates |
| A `INTERSECT ALL` B | A, B, B | Occurrence count equals min(countA, countB) |
| A `EXCEPT` B | C | Only in A and not in B |
| A `EXCEPT ALL` B | A, A, C | Occurrence count equals max(countA - countB, 0) |

In the example:

- A has three `A`s and B has one `A`, so `INTERSECT ALL` keeps one `A` and `EXCEPT ALL` keeps two `A`s.
- A has two `B`s and B has three `B`s, so the intersection keeps two `B`s and the difference leaves no `B`.
- `C` appears only in A, so it appears in A minus B.
- `D` appears only in B, so it does not appear in A minus B.

This is the key mindset when choosing `ALL`: **do not ask only which values appear—ask how many times each value is allowed to appear.**

## 5. Version Compatibility: HQL, JPQL, and Database Dialects

The lesson title includes "when supported by the version" because set operation syntax depends on multiple layers.

| Platform | Capability |
| --- | --- |
| Hibernate ORM 5.x and older HQL | Do not assume HQL supports set operators; usually requires native SQL or alternative queries |
| Hibernate ORM 6.x | Modern HQL supports `UNION`, `INTERSECT`, `EXCEPT`, and `ALL` variants in documented versions; verify your exact minor version |
| Hibernate ORM 7.x | HQL continues supporting set operators; API/query compiler and dialect must be compatible |
| Jakarta Persistence 3.1 and earlier | Standard JPQL does not define set operators; this syntax is not portable under older specs |
| Jakarta Persistence 3.2 | Standard JPQL adds `UNION`, `UNION ALL`, `INTERSECT`, `INTERSECT ALL`, `EXCEPT`, and `EXCEPT ALL`; Criteria API is also extended |
| Database/dialect | Must support the corresponding SQL operator or have a suitable translation |

HQL documentation for Hibernate 6.2, 6.3, 6.4, 6.5, 6.6, and 7.x covers set operations. Jakarta Persistence 3.2 brought these operators into the standard query language; the provider must support the 3.2 specification for an application to be portable under JPQL 3.2.

### Separating Three Compatibility Questions

When a query fails to run, determine:

1. **Parser/query language:** Does this Hibernate version understand that HQL/JPQL syntax?
2. **Compliance mode:** Does the application enable strict JPA query compliance that rejects HQL extensions?
3. **Database dialect:** Do the dialect and database support the generated SQL operator?

For example, Hibernate may understand `INTERSECT ALL` at the HQL layer while a specific database/dialect does not support that variant. The result is an error during SQL translation or database execution, even though the parser accepted the syntax.

### Strict JPA Query Compliance

Hibernate provides the setting:

~~~properties
hibernate.jpa.compliance.query=true
~~~

This option requires HQL to adhere strictly to the language subset supported by the JPA standard. An HQL extension outside the JPA version used by the application can be rejected.

With Hibernate paired with Jakarta Persistence 3.2, set operations are part of standard JPQL. On older stacks using JPA 3.1 or lower, do not assume set operations are portable merely because a particular Hibernate version accepts the HQL extension.

**Cross-check your Hibernate version, Jakarta Persistence API, compliance settings, and actual dialect.** Do not upgrade only the API dependency while overlooking the provider or database.

## 6. Requirements for Combining Two Queries

`SELECT` branches must have compatible result structures.

According to Jakarta Persistence 3.2, providers are required to support cases where:

- Branches have the same number of select items.
- Corresponding items share the same type under specification rules; or
- Items are entity types sharing a common parent entity type in an inheritance hierarchy.

Valid example in count and type:

~~~jpql
select c.email
from Customer c
union
select s.email
from Supplier s
~~~

Both branches return a single `String` value.

Incompatible example:

~~~jpql
select c.email, c.displayName
from Customer c
union
select s.email
from Supplier s
~~~

The first branch returns two columns, while the second returns only one.

Another potentially incompatible example:

~~~jpql
select c.email
from Customer c
union
select p.createdAt
from PurchaseOrder p
~~~

One branch returns `String`, the other returns `LocalDateTime`. Even if a database might implicitly cast in certain SQL queries, the query language checks type compatibility under JPA/Hibernate rules.

### Both Column Count and Column Order Matter

Suppose:

~~~jpql
select c.id, c.email
from Customer c
union
select s.id, s.email
from Supplier s
~~~

Both branches have the same arity and matching types. Yet if you swap the order:

~~~jpql
select c.id, c.email
from Customer c
union
select s.email, s.id
from Supplier s
~~~

the first and second positions are no longer compatible. Set operations align columns **by position**, not by alias name.

### Aliases Do Not Fix Type Compatibility

Aliases name projections for display or `order by`, but they cannot make two different data types compatible. Align select lists in meaning, order, and type before adding aliases.

## 7. `UNION`: Merging Results and Eliminating Duplicates

A screen needs a list of emails from active customers and approved suppliers. The two entity types reside in different tables, yet both have a `String` `email` attribute.

~~~java
List<String> emails = em.createQuery(
    """
    select c.email
    from Customer c
    where c.active = true

    union

    select s.email
    from Supplier s
    where s.approved = true
    """,
    String.class
).getResultList();
~~~

If `an@example.test` appears in both branches, `UNION` returns that email value only once.

The translated SQL might resemble:

~~~sql
SELECT c.email
FROM customers c
WHERE c.active = true

UNION

SELECT s.email
FROM suppliers s
WHERE s.approved = true;
~~~

The database usually has to perform duplicate elimination, such as sorting or hash aggregation. Consequently, `UNION` can be more expensive than `UNION ALL`.

### When Is `UNION` Appropriate?

- Multiple data sources share the same projection structure.
- Business logic requires a list of distinct values.
- You want to merge independent `SELECT` branches without writing merging and deduplication logic in Java.
- You want the database to enforce set semantics on large datasets.

If business logic wants each source to contribute its own record even when emails match, `UNION` is wrong; use `UNION ALL`.

## 8. `UNION ALL`: Retaining Every Occurrence

Suppose a report needs to count all email occurrences across two sources without removing duplicates:

~~~java
List<String> allEmails = em.createQuery(
    """
    select c.email
    from Customer c
    where c.createdAt >= :fromTime

    union all

    select s.email
    from Supplier s
    where s.createdAt >= :fromTime
    """,
    String.class
)
.setParameter("fromTime", fromTime)
.getResultList();
~~~

If the same email appears in both tables, the result can include that email twice.

### Why Is `UNION ALL` Usually Faster Than `UNION`?

`UNION ALL` does not require global duplicate elimination. The database can concatenate branch results without a global distinct pass.

If the application subsequently counts entries, `UNION ALL` preserves exact occurrence counts. Using `UNION` reduces counts when duplicates exist, altering statistical meaning.

**Do not default to `UNION` out of habit.** Choose the operator based on whether duplicates carry business meaning.

## 9. `INTERSECT`: Finding Common Elements

Suppose an application has two sources:

- Active customers subscribed to newsletters.
- Marketing contacts granted outreach consent.

You want emails present in both sources:

~~~java
List<String> eligibleEmails = em.createQuery(
    """
    select c.email
    from Customer c
    where c.active = true

    intersect

    select m.email
    from MarketingContact m
    where m.consentGranted = true
    """,
    String.class
).getResultList();
~~~

`INTERSECT` returns only values present in both results and eliminates duplicates.

~~~text
Customer emails:  an@x.test, binh@x.test, chi@x.test
Marketing list:   an@x.test, chi@x.test, dung@x.test

INTERSECT:
                  an@x.test, chi@x.test
~~~

### How Does `INTERSECT` Differ from `JOIN`?

`JOIN` combines rows based on a join condition between sources. `INTERSECT` compares the full projection of two result sets under set semantics.

If you only need to check whether a `Customer` entity has at least one related row matching a condition, `EXISTS` or `JOIN` may fit better. `INTERSECT` shines when two independent result sets themselves need set-semantic comparison.

## 10. `INTERSECT ALL`: Intersection by Occurrence Count

`INTERSECT ALL` retains multiplicity equal to the smaller occurrence count between the two branches.

~~~text
A = [A, A, A, B, B, C]
B = [A, B, B, B, D]

A INTERSECT ALL B = [A, B, B]
~~~

Count of each value in the result:

~~~text
count(result, x) = min(count(A, x), count(B, x))
~~~

Use this when duplicates matter and match counts must be preserved—for example, a reconciliation report comparing two sources containing repeated rows where occurrence counts are part of the comparison.

Not every database dialect supports `INTERSECT ALL`. Check your specific database/version; if unavailable, design an alternative query or process the data in a suitable pipeline.

## 11. `EXCEPT`: Rows on the Left Absent from the Right

A system has an active customer list and a blocked email list. You want active emails not present in the block list:

~~~java
List<String> allowedEmails = em.createQuery(
    """
    select c.email
    from Customer c
    where c.active = true

    except

    select b.email
    from BlockedEmail b
    """,
    String.class
).getResultList();
~~~

`EXCEPT` is directional: the result is **left branch minus right branch**.

~~~text
Active:   an@x.test, binh@x.test, chi@x.test
Blocked:  binh@x.test, dung@x.test

Active EXCEPT Blocked:
          an@x.test, chi@x.test
~~~

Reversing the branches produces a different result:

~~~text
Blocked EXCEPT Active:
  dung@x.test
~~~

### How Does `EXCEPT` Differ from `NOT IN`/`NOT EXISTS`?

`EXCEPT` operates on full result sets and applies duplicate semantics. `NOT EXISTS` or `NOT IN` are predicates within a single query.

When comparing a single key across two branches, `NOT EXISTS` can often express equivalent membership and integrates easily with an entity root. However, keep in mind:

- `NOT IN` can behave unexpectedly when the subquery contains `NULL`.
- `NOT EXISTS` generally provides cleaner null semantics.
- `EXCEPT` eliminates duplicates by default; entity/projection queries retain multiplicity if `ALL` is used.
- Execution plans and index usage can differ.

Do not mechanically replace `EXCEPT` with `NOT IN` if the compared column can be `NULL`.

## 12. `EXCEPT ALL`: Subtracting Multiplicity

`EXCEPT ALL` retains remaining occurrences in the left branch after subtracting occurrences in the right branch:

~~~text
A = [A, A, A, B, B, C]
B = [A, B, B, B, D]

A EXCEPT ALL B = [A, A, C]
~~~

Rule:

~~~text
count(result, x) = max(count(A, x) - count(B, x), 0)
~~~

This differs from `EXCEPT`:

- `EXCEPT` only cares whether `A` is on the left and absent on the right, so the result is `C`.
- `EXCEPT ALL` tracks occurrence counts, so two copies of `A` remain after subtracting one copy of `A` on the right.

`EXCEPT ALL` also depends on database dialect support.

## 13. Combining Three or More Branches

Set operations can combine multiple queries:

~~~java
List<String> contacts = em.createQuery(
    """
    select c.email from Customer c where c.active = true
    union
    select s.email from Supplier s where s.approved = true
    union
    select p.email from Partner p where p.enabled = true
    """,
    String.class
).getResultList();
~~~

The result is the unique set of emails across all three sources.

If you need to retain duplicates from every source:

~~~hql
select c.email from Customer c
union all
select s.email from Supplier s
union all
select p.email from Partner p
~~~

When combining multiple branches, verify:

- Do all select lists have the same item count?
- Are corresponding types compatible?
- Does each branch have the right filter conditions?
- Should duplicates be retained?
- Are parentheses needed to specify evaluation order?
- Is `ORDER BY` needed on the final result?

Never rely on the physical order returned by the database when a query omits `ORDER BY`.

## 14. Combining Branches with the Same Entity Type

Set operations can also return entities instead of scalars when branches select compatible entity types.

~~~java
List<Customer> customers = em.createQuery(
    """
    select c
    from Customer c
    where c.active = true

    union

    select c
    from Customer c
    where c.vip = true
    """,
    Customer.class
).getResultList();
~~~

A customer who is both active and VIP matches both branches, yet `UNION` eliminates duplicate entity results under set semantics.

Inside a persistence context, returned entities remain subject to JPA/Hibernate identity rules. However, when the goal is merging ID sets or generating reports, scalar/DTO projections are usually easier to control than merging entity graphs.

Jakarta Persistence 3.2 allows providers to support branches returning entity types sharing a common parent entity type in a hierarchy, provided specification conditions are met. That does not mean any two arbitrary entities can be `UNION`ed.

Verify clearly:

- Do the entities share a suitable mapped entity superclass/root entity?
- What is the final result entity type?
- Does your provider/version support that projection?
- Can the database mapping/inheritance strategy translate the query?

When unsure, return a DTO with common columns such as ID, object kind, and display name.

### Do Entity Results Automatically Fetch Associations?

No. Set operations only combine result sets. Associations on returned entities still follow fetch mappings, entity graphs, and query fetch plans. Do not confuse `UNION` of entities with `JOIN FETCH` of associations.

## 15. Combining Different Entities into a Shared DTO

A common use case is searching both `Customer` and `Supplier` by name. The two entities have different fields yet must appear in a unified result list.

~~~java
public record ContactRow(
    String sourceType,
    Long sourceId,
    String displayName,
    String email
) {
}
~~~

JPQL 3.2/HQL can express projections with matching structure:

~~~java
List<Object[]> rows = em.createQuery(
    """
    select 'CUSTOMER', c.id, c.displayName, c.email
    from Customer c
    where c.active = true

    union all

    select 'SUPPLIER', s.id, s.displayName, s.email
    from Supplier s
    where s.approved = true
    """,
    Object[].class
).getResultList();
~~~

Each row has four columns with matching types: `String`, `Long`, `String`, `String`. Map each row to the DTO explicitly in Java code.

Some providers/versions support constructor expressions inside each branch of a set query; however, for portability and strict type control, scalar projections with matching arity are simpler. Verify constructor expressions on your exact stack before relying on them.

## 16. Parameters Across Multiple Branches

Named parameters prevent concatenating user input directly into query strings.

~~~java
List<String> emails = em.createQuery(
    """
    select c.email
    from Customer c
    where c.createdAt >= :cutoff

    union

    select s.email
    from Supplier s
    where s.createdAt >= :cutoff
    """,
    String.class
)
.setParameter("cutoff", cutoff)
.getResultList();
~~~

The same named parameter is used in both branches and bound once.

When each branch has its own condition:

~~~java
List<String> results = em.createQuery(
    """
    select c.email
    from Customer c
    where c.region = :customerRegion

    union

    select s.email
    from Supplier s
    where s.country = :supplierCountry
    """,
    String.class
)
.setParameter("customerRegion", region)
.setParameter("supplierCountry", country)
.getResultList();
~~~

Never concatenate user input directly into the query string. Use clear parameter names with types matching the expressions in each branch.

## 17. `ORDER BY` Applies to the Combined Result

A set result has no guaranteed default order. To sort the combined list, place `ORDER BY` at the end of the overall query expression:

~~~java
List<String> emails = em.createQuery(
    """
    select c.email as address
    from Customer c
    where c.active = true

    union

    select s.email as address
    from Supplier s
    where s.approved = true

    order by address
    """,
    String.class
).getResultList();
~~~

The trailing `ORDER BY` sorts the combined result set. Never assume branch order dictates output order.

Some databases require sort expressions on set queries to reference a selected item or alias. For better portability:

- Give aliases to projections.
- Sort only by selected columns when required by the database.
- Avoid referencing an expression that exists in only one branch.
- Inspect the SQL Hibernate generates on your actual dialect.

### `ORDER BY` Inside Individual Branches

If you need to limit or sort a single branch before combining, syntax generally requires parentheses and support from the query language/dialect. Not every database allows arbitrary `ORDER BY`/`LIMIT` inside each operand of a set operation.

Usually, filter inside each branch using `WHERE`/`GROUP BY`, then apply `ORDER BY` once at the end. If per-branch top-N is needed, use derived queries/CTEs/subqueries where supported by Hibernate and the dialect, or split into separate queries.

## 18. `LIMIT`/`OFFSET` and Paginating Combined Results

After combining branches, you may need pagination:

~~~java
List<String> page = em.createQuery(
    """
    select c.email as address
    from Customer c
    where c.active = true

    union

    select s.email as address
    from Supplier s
    where s.approved = true

    order by address
    """,
    String.class
)
.setFirstResult(0)
.setMaxResults(50)
.getResultList();
~~~

`setFirstResult` and `setMaxResults` apply to the final query result. A deterministic `ORDER BY` is required so subsequent pages do not shift between runs.

With offset pagination, if data changes between requests, records can drift across pages. For large result sets, keyset pagination or a dedicated pagination strategy may fit better.

If a branch needs its own limit before `UNION`, do not set `setMaxResults` on the outer Java `Query` expecting it to apply per branch; it limits the final combined result set.

## 19. Operator Precedence and Parentheses

When combining multiple operators, evaluation order can change the result. Per SQL and Jakarta Persistence 3.2 semantics:

- `INTERSECT` and `INTERSECT ALL` have higher precedence than `UNION`, `UNION ALL`, `EXCEPT`, and `EXCEPT ALL`.
- `UNION` and `EXCEPT` share the same precedence level and associate left-to-right.
- Parentheses clarify which sub-results are evaluated first.

Example:

~~~sql
A UNION B INTERSECT C
~~~

is interpreted by precedence as:

~~~text
A UNION (B INTERSECT C)
~~~

Do not rely on memory for long queries. Explicitly parenthesize groups to evaluate first:

~~~hql
select x.code from SourceA x
union
(
    select y.code from SourceB y
    intersect
    select z.code from SourceC z
)
~~~

Parenthesized syntax for operands must fit the parser/dialect. When portability matters, test the query on your exact Hibernate/JPA version.

Another example:

~~~text
(A UNION B) EXCEPT C
~~~

and:

~~~text
A UNION (B EXCEPT C)
~~~

do not necessarily return the same result. Use parentheses to express business intent rather than letting default precedence decide for you.

## 20. `NULL` and Duplicate Elimination

In SQL, `NULL` does not equal a regular value under `=`. However, duplicate elimination in set operations uses SQL row-comparison rules, where rows containing `NULL` in the same position are considered equal for deduplication.

Example:

~~~text
A = [NULL, NULL, "x"]
B = [NULL, "y"]

A UNION B
  → [NULL, "x", "y"]  (per set semantics)
~~~

For `INTERSECT` and `EXCEPT`, `NULL` also participates according to the database's set-comparison rules.

This differs from a predicate:

~~~sql
WHERE email = NULL
~~~

That predicate is incorrect; you must use `IS NULL`. Never extrapolate `WHERE`'s `NULL` rules directly to how databases deduplicate `UNION`/`INTERSECT`/`EXCEPT`.

If results must distinguish two sources that both have a `NULL` email, include a source discriminator in the projection. Then two rows with different sources are no longer duplicates across the full select list.

## 21. `DISTINCT` Inside Branches vs. Set Operators

You can write:

~~~hql
select distinct c.email
from Customer c
union
select distinct s.email
from Supplier s
~~~

Yet `UNION` already eliminates duplicates over the combined result. Per-branch `DISTINCT` may be redundant if your only goal is final deduplication.

Conversely:

~~~hql
select distinct c.email
from Customer c
union all
select distinct s.email
from Supplier s
~~~

still preserves one copy of an email from `Customer` and one from `Supplier` if they match. `DISTINCT` deduplicates **within each branch**, whereas `UNION ALL` retains all branch outputs.

Identify the scope of deduplication needed:

- Duplicates within each source?
- Duplicates across sources?
- Full deduplication after merging?
- Or preserving full multiplicity?

Pick `DISTINCT`/`UNION`/`UNION ALL` according to the exact answer.

## 22. Criteria API in Jakarta Persistence 3.2

Jakarta Persistence 3.2 extends the Criteria API to express set operations alongside string-based JPQL. These set query APIs rely on types and interfaces introduced in 3.2; do not copy a Criteria example from a Hibernate-specific API and assume it works on every JPA version.

Design principles match JPQL:

- Each query operand has a compatible select list.
- Corresponding select items have compatible types.
- Use `union`, `intersect`, or `except` per required semantics.
- Choose `ALL` variants when multiplicity must be kept.
- Apply ordering/limits as supported by the API/provider.

If a project uses Jakarta Persistence 3.1, the 3.2 Criteria set-operation methods are unavailable. When upgrading, align both the API version and the implementation/provider.

For static queries, JPQL is easier to read. Criteria fits dynamic queries built from many conditions where type-safe construction is desired. Do not rewrite a simple query into Criteria just to use a set operator.

## 23. Database Dialects Can Restrict Set Operators

Hibernate translates HQL/JPQL into SQL per dialect. Support does not depend on the parser alone.

Common differences:

- A database supports `UNION` and `UNION ALL` but not `INTERSECT ALL`.
- A database supports `INTERSECT`/`EXCEPT` without `ALL` variants.
- Set operators work at top-level but are restricted inside subqueries/CTEs.
- Limit/sort syntax within individual branches varies.
- Some dialects require explicit casts so branches share the same SQL type.
- Hibernate dialects may expose methods indicating operator support or render SQL differently.

Execution pipeline:

~~~text
HQL / JPQL
    ↓ parser + type checking
Hibernate query model
    ↓ SQL translation per Dialect
SQL UNION / INTERSECT / EXCEPT
    ↓
Database version
~~~

If the database lacks support for the operator, errors occur during Hibernate translation or when the SQL hits the server. Check dialect docs and your database version; never assume a query running on PostgreSQL runs verbatim on every database.

### What Should You Test When Switching Databases?

- Does the HQL/JPQL parser accept the query?
- Does the generated SQL contain the right operator?
- Does each branch share the same SQL types?
- Are `ORDER BY`, `LIMIT`/`OFFSET`, and parentheses valid for the dialect?
- Do duplicate semantics match business requirements?
- Does the query plan use sensible indexes/strategies?

## 24. Executing HQL/JPQL via `EntityManager`

Example executing `UNION`:

~~~java
TypedQuery<String> query = em.createQuery(
    """
    select c.email from Customer c where c.active = true
    union
    select s.email from Supplier s where s.approved = true
    """,
    String.class
);

List<String> result = query.getResultList();
~~~

Parameters can be bound just like regular JPQL queries:

~~~java
TypedQuery<String> query = em.createQuery(
    """
    select c.email from Customer c where c.createdAt >= :start
    union all
    select s.email from Supplier s where s.createdAt >= :start
    """,
    String.class
);

query.setParameter("start", start);
List<String> result = query.getResultList();
~~~

Use `TypedQuery<T>` to specify the projection type for a single select item. With multiple select items, use `Object[]` or `Tuple`, depending on result structure and provider.

### Using Hibernate `Session`

~~~java
List<String> result = session.createQuery(
    """
    select c.email from Customer c where c.active = true
    union
    select s.email from Supplier s where s.approved = true
    """,
    String.class
).getResultList();
~~~

The `Session` API uses the same HQL parser/translator. API method differences do not alter set-operator semantics.

## 25. When Your Version Lacks Support: Alternatives

If your stack uses an older JPA or Hibernate HQL version without support, several options exist.

### Approach A — Two Queries Merged in Java

~~~java
List<String> customerEmails = em.createQuery(
    "select c.email from Customer c where c.active = true",
    String.class
).getResultList();

List<String> supplierEmails = em.createQuery(
    "select s.email from Supplier s where s.approved = true",
    String.class
).getResultList();

List<String> combined = new ArrayList<>(customerEmails);
combined.addAll(supplierEmails);
~~~

This mirrors `UNION ALL` in keeping duplicates. If `UNION` semantics are needed, use an order-preserving deduplicating structure:

~~~java
Set<String> unique = new LinkedHashSet<>(customerEmails);
unique.addAll(supplierEmails);

List<String> combinedDistinct = new ArrayList<>(unique);
~~~

Note that two separate queries may read data at different points in time without suitable transaction/isolation settings. Merging in Java also pulls data across the network and consumes memory; unsuitable for very large result sets.

### Approach B — Native SQL

If the database supports set operators even though the JPQL/provider version lacks them:

~~~java
@SuppressWarnings("unchecked")
List<String> emails = em.createNativeQuery(
    """
    SELECT email FROM customers WHERE active = true
    UNION
    SELECT email FROM suppliers WHERE approved = true
    """
).getResultList();
~~~

Native SQL uses actual table/column names and depends on the schema and dialect. If returning entities or DTOs, configure suitable result mappings; the example above returns scalar emails only.

### Approach C — `OR` Predicate When Both Branches Query the Same Source

If both branches query the exact same entity/table and have identical projections:

~~~jpql
select c.email
from Customer c
where c.active = true or c.vip = true
~~~

can replace:

~~~jpql
select c.email from Customer c where c.active = true
union
select c.email from Customer c where c.vip = true
~~~

Be careful with semantics: `OR` returns one row per source row matching the predicate, whereas `UNION` deduplicates across the projection. If multiple entities share the same email, results between the two forms can differ.

### Approach D — `EXISTS` / `NOT EXISTS` for Membership

`INTERSECT` can sometimes be expressed using `EXISTS`:

~~~jpql
select c.email
from Customer c
where exists (
    select m.id
    from MarketingContact m
    where m.email = c.email
)
~~~

`EXCEPT` can use `NOT EXISTS`:

~~~jpql
select c.email
from Customer c
where not exists (
    select b.id
    from BlockedEmail b
    where b.email = c.email
)
~~~

These work well when fetching entities/scalars from one source and testing membership in another. However, they are not automatically equivalent to every `UNION`/`INTERSECT`/`EXCEPT`, especially when duplicate multiplicity is required. Compare semantics before substituting.

## 26. Performance: `UNION` or `UNION ALL`?

`UNION` must remove duplicates. The database may use sorting, hashing, or another strategy. `UNION ALL` skips deduplication, so it usually consumes fewer resources.

Actual speed depends on:

- Row counts of each branch.
- Number of columns and projection data size.
- Indexes and `WHERE` predicates.
- Database optimizer.
- Parallelism capabilities.
- Cardinality and duplicate distribution.
- Whether the set operation sits inside a subquery or CTE.
- Whether the result requires sorting or pagination.

A common optimization is selecting only the columns needed for comparison. If merging emails, do not fetch entire entities with dozens of columns just to read the email field afterward.

### Do Not Deduplicate Prematurely

If a report needs to preserve occurrence counts, `UNION` will corrupt the metrics. Conversely, if a UI expects unique emails, `UNION ALL` will expose unwanted duplicates to users.

Performance must follow **correct semantics**. Never pick `ALL` purely for speed when business requirements demand deduplication.

## 27. Combining Set Operations with Pagination and Counts

When paginating a merged result, compute counts under the exact final semantics:

~~~hql
select c.email from Customer c
union
select s.email from Supplier s
order by 1
~~~

If you need the total row count after deduplication, counting each branch and summing them **does not equal** the count of `UNION`:

~~~text
count(A UNION B) != count(A) + count(B)
~~~

because values overlapping across branches are counted only once.

With `UNION ALL`, absent complex limits or conditions, total rows equal the sum of branch multiplicities. With `INTERSECT`/`EXCEPT`, counts must follow intersection/difference rules.

A count query over a set expression may require a derived table/CTE plus Hibernate/dialect support. If the query becomes overly complex, consider native SQL or a dedicated reporting design instead of writing a semantically wrong count.

## 28. Set Operations Are Not `JOIN`s

The two mechanisms are often confused because both combine data.

| Aspect | `JOIN` | Set operation |
| --- | --- | --- |
| Combines by | Relationship conditions between rows | Results of multiple `SELECT` statements |
| Row structure | Adds columns horizontally from multiple tables | Branches must have compatible select lists |
| Example | Order JOIN Customer on `customer_id` | Customer emails UNION Supplier emails |
| Used for | Object graphs, relational associations, filtering | Union/intersection/difference of result sets |
| Duplicates | Can multiply rows due to join cardinality | Governed by set/bag operator rules |
| Predicates | `ON`/`WHERE` and associations | Independent conditions inside each branch |

If two tables share a foreign key and the goal is fetching customer names alongside orders, `JOIN` fits. If merging code lists from two independent tables, a set operation fits better.

## 29. Common Errors

| Error or unexpected result | Possible cause | Resolution |
| --- | --- | --- |
| Parser error at `UNION` | Unsupported Hibernate/JPQL version or strict compliance | Check Hibernate, Jakarta Persistence, and compliance settings |
| Query parses, but DB reports syntax error | Dialect/database lacks operator support | Verify database version and dialect |
| `UNION` returns fewer rows than expected | `UNION` removes duplicates | Use `UNION ALL` if multiplicity must be retained |
| `UNION ALL` returns repeated rows | `ALL` keeps every occurrence | Use `UNION` for distinct values |
| Incompatible `SELECT` branches | Mismatched column count or types | Align projections and item ordering |
| Combining entity types throws error | Entities lack a common compatible type | Use scalar/DTO projections or the same entity type |
| `EXCEPT` gives opposite results | Left/right branches swapped | Remember `EXCEPT` is left minus right |
| `INTERSECT ALL` fails | Dialect does not support the `ALL` variant | Use a fallback or alternative query |
| `ORDER BY` error | Invalid sort item after set operation | Use selected aliases/columns and sort at the end |
| Unstable result ordering | Missing `ORDER BY` | Add an appropriate `ORDER BY` |
| Wrong count | Summing individual branch counts instead of the final set | Count over the query expression after set semantics |
| `OR` instead of `UNION` has different duplicates | Different deduplication semantics | Compare projections and multiplicity |
| `NOT IN` drops rows due to `NULL` | Subquery contains `NULL` | Consider `NOT EXISTS` |
| Slow query after `UNION` | Sort/hash deduplication or wide projection | Inspect execution plan, narrow columns, consider `ALL` if valid |
| Native query runs, but entity state mismatches | Result mapping or out-of-sync persistence context | Use scalar mapping or refresh/clear as appropriate |

## 30. Diagnostic Workflow for Set Operation Queries

~~~mermaid
flowchart TD
    A["Write query with UNION / INTERSECT / EXCEPT"] --> B{"Supported by Hibernate / JPQL version?"}
    B -- "No" --> C["Native SQL, separate queries, or EXISTS/OR as appropriate"]
    B -- "Yes" --> D{"Allowed by strict JPA compliance?"}
    D -- "No" --> C
    D -- "Yes" --> E{"Same column count & compatible types across branches?"}
    E -- "No" --> F["Align projections / valid casts"]
    E -- "Yes" --> G{"Supported by dialect and database?"}
    G -- "No" --> C
    G -- "Yes" --> H["Bind parameters, ORDER BY, pagination"]
    H --> I["Inspect SQL, results, and execution plan"]
~~~

When errors occur, separate parser errors, type-checking errors, and database SQL errors. They arise at different layers and require different fixes.

## 31. Practice Exercises

**Exercise 1 — Two email sources.** Both `Customer` and `Supplier` have `String` emails. You want unique emails across both sources. Which operator do you choose?

**Answer:** `UNION`, because duplicates across the two branches must be removed.

**Exercise 2 — Registration occurrence report.** An email may appear multiple times and every occurrence must be counted. What do you choose?

**Answer:** `UNION ALL`, because multiplicity carries statistical meaning.

**Exercise 3 — Two user lists.** You want emails present in both the active list and the authorized list. What do you choose?

**Answer:** `INTERSECT` for unique common values; `INTERSECT ALL` if multiplicity matching occurrence counts must be kept.

**Exercise 4 — Customers not on the block list.** Which operation applies?

**Answer:** `CustomerEmails EXCEPT BlockedEmails`. Branch order is critical.

**Exercise 5 — Branches returning `String` and `LocalDateTime`.** Can you `UNION` them directly?

**Answer:** No. Corresponding select items require compatible types; align projections/casts per provider and database rules.

**Exercise 6 — One branch returns two columns, the other returns one.** Can they be combined?

**Answer:** No. Branches must have the same number of select items.

**Exercise 7 — Hibernate 6.x runs `UNION`, yet JPA 3.1 compliance mode rejects it. Why?**

**Answer:** Hibernate HQL can support extensions beyond older JPQL; strict compliance restricts queries to the active JPA standard. JPA 3.2 standardized set operators.

**Exercise 8 — `UNION ALL` runs, yet `INTERSECT ALL` fails on the database. Why?**

**Answer:** A database/dialect may support one variant and not another. Check support for the exact operator.

**Exercise 9 — You want customers who are active or VIP. Do you need `UNION`?**

**Answer:** If querying the same entity/table with identical projection, `WHERE ... OR ...` is usually simpler. However, compare duplicate semantics if the projection is not unique.

**Exercise 10 — `EXCEPT` returns different results from `NOT IN`. What could cause this?**

**Answer:** `NULL` and duplicate semantics. `NOT IN` can be affected by `NULL`s in the subquery; consider `NOT EXISTS` and inspect the value set.

**Exercise 11 — Used `UNION`, yet the order is wrong.**

**Answer:** Set results have no default order. Add `ORDER BY` to the final query expression.

**Exercise 12 — Counting rows by summing counts of two `UNION` branches.**

**Answer:** Incorrect when branches overlap. Count the final `UNION` result after deduplication.

**Exercise 13 — Merging `Customer` and `Supplier` into one common entity list.**

**Answer:** Only when both entities have a compatible/common entity type per mapping and provider. Otherwise, use a DTO projection with shared columns.

**Exercise 14 — JPA 3.1 lacks portable set operations.**

**Answer:** Use native SQL if the database supports it, two queries merged in Java, or `EXISTS`/`OR` when semantics match.

## 32. Quick Operator Selection Table

| Requirement | Operator | Duplicates |
| --- | --- | --- |
| Merge two lists, each value once | `UNION` | Eliminated |
| Merge two lists, keep every record | `UNION ALL` | Retained |
| Only values appearing in both | `INTERSECT` | Eliminated |
| Intersection keeping minimum match count | `INTERSECT ALL` | Retains intersection multiplicity |
| Values on left absent from right | `EXCEPT` | Eliminated |
| Subtract right counts from left counts | `EXCEPT ALL` | Retains remaining multiplicity |
| Check whether an entity has related rows | `EXISTS` / `JOIN` | Per entity query |
| Filter a single source by multiple conditions | `OR` | Per source row |
| Query older stack without HQL set support | Native SQL or separate queries | Determined by implementation |

## 33. Key Principles to Remember

1. **Set operations combine whole result sets**, rather than joining rows by foreign keys.
2. **`UNION` removes duplicates; `UNION ALL` keeps duplicates.** Choose according to business meaning and multiplicity.
3. **`INTERSECT` finds common rows; `EXCEPT` takes left minus right.** Swapping `EXCEPT` branches changes the result.
4. **`ALL` alters how occurrence counts are handled.** `INTERSECT ALL` takes the minimum multiplicity; `EXCEPT ALL` subtracts multiplicity.
5. **Branches must have equal select-item counts and compatible positional types.** Aliases do not fix type mismatches.
6. **JPA 3.2 standardizes `UNION`, `INTERSECT`, and `EXCEPT`.** Older JPA lacks the same portability; modern HQL provides extensions depending on Hibernate version.
7. **Parser, strict compliance, and dialect are three distinct compatibility layers.** A query that parses is not guaranteed to execute on the database.
8. **Set results have no default ordering.** Use a final `ORDER BY` if deterministic order is needed.
9. **Do not sum branch counts to replace counting `UNION` distinct.** Duplicates change totals.
10. **When an older stack lacks support, choose a semantically equivalent fallback.** Native SQL, two queries merged in Java, `OR`, `EXISTS`, or `NOT EXISTS` each have trade-offs.
11. **Do not pick `UNION ALL` solely for speed.** It is correct only when duplicates must be kept.
12. **Measure execution plans on the real database.** Sorting, hashing, indexes, dialect, and data size determine performance.

By understanding union, intersection, and difference across result sets, you can express multi-source queries directly in HQL/JPQL. The key is choosing the right duplicate semantics, ensuring type-compatible branches, and verifying provider/database support before deploying the query into production.
