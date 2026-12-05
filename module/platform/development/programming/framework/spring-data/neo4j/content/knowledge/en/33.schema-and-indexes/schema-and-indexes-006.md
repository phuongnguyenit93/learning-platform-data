# Composite Indexes and Property Order in Predicates

## Lesson Objectives

After this lesson, you will be able to:

- Explain composite range indexes and when to use them in Neo4j.
- Create composite indexes for nodes or relationships using Cypher.
- Distinguish the property order declared in an index from the order of `AND` predicates in `WHERE`.
- Choose property order appropriate for equality, `IN`, range, and prefix predicates.
- Recognize why a composite index is not used when a query lacks a predicate on one of the indexed properties.
- Inspect query plans with `EXPLAIN` and `PROFILE`, and manage indexes in a Spring Data Neo4j (SDN) deployment workflow.

## 1. Why Do We Need Composite Indexes?

A Spring Data Neo4j application often looks up nodes using multiple conditions at once. For instance, a user administration page might need to find people belonging to a tenant, having an active status, and created after a certain timestamp:

```cypher
MATCH (p:Person)
WHERE p.tenantId = $tenantId
  AND p.status = $status
  AND p.createdAt >= $from
RETURN p
```

If there is only an individual index on `tenantId`, Neo4j can use that index to find a candidate set and then evaluate `status` and `createdAt`. If the workload frequently filters all three properties together, a composite index lets Neo4j resolve multiple predicates directly during the index lookup step.

A composite index is a range index created on multiple properties of the same node label or relationship type. For example:

```cypher
CREATE INDEX person_tenant_status_created_idx
FOR (p:Person)
ON (p.tenantId, p.status, p.createdAt)
```

This index stores combinations of values in the order `tenantId`, `status`, `createdAt`. That order affects how the query planner uses the index to resolve predicates. Two indexes containing the same set of properties declared in different orders can yield different query plans.

A composite index fits when an application has a set of queries that frequently filter on the same property combination. It is not the default choice for every entity or every possible condition combination.

## 2. Creating Composite Range Indexes for Nodes and Relationships

In modern Neo4j, composite indexes are created with Cypher. If no index type is specified in `CREATE INDEX`, Neo4j creates a range index:

```cypher
CREATE INDEX person_tenant_status_created_idx
IF NOT EXISTS
FOR (p:Person)
ON (p.tenantId, p.status, p.createdAt)
```

The index applies to nodes carrying the `Person` label that contain all three properties: `tenantId`, `status`, and `createdAt`. A node missing any of these three properties will not have an entry in the composite index.

You can create a composite index for properties on a relationship:

```cypher
CREATE INDEX membership_tenant_status_since_idx
IF NOT EXISTS
FOR ()-[r:MEMBER_OF]-()
ON (r.tenantId, r.status, r.since)
```

Only relationships of type `MEMBER_OF` that possess all declared properties are included in the index.

Key points to remember:

- Current composite indexes are composite **range indexes**.
- Text indexes and point indexes are single-property index types; you cannot create a composite text or composite point index using the syntax above.
- Index names must be unique across all indexes and constraints.
- You can use `IF NOT EXISTS` to avoid errors when an index with the same name or schema already exists.
- A newly created index may start in the `POPULATING` state; the query planner can only use it once its state is `ONLINE`.

## 3. Property Order in an Index vs. Predicate Order in WHERE

This is the most important point of this lesson.

When creating an index:

```cypher
CREATE INDEX person_lookup_idx
FOR (p:Person)
ON (p.tenantId, p.status, p.createdAt)
```

the key order of the index is:

1. `tenantId`
2. `status`
3. `createdAt`

However, the order of expressions in `WHERE` is not how index access order is controlled. These two queries express the exact same set of conditions:

```cypher
MATCH (p:Person)
WHERE p.tenantId = $tenantId
  AND p.status = $status
  AND p.createdAt >= $from
RETURN p
```

```cypher
MATCH (p:Person)
WHERE p.createdAt >= $from
  AND p.status = $status
  AND p.tenantId = $tenantId
RETURN p
```

Reordering `AND` predicates in the query statement does not change the property order defined in the index. The Cypher planner analyzes the conditions and decides how to use indexes based on schema, predicate types, statistics, and estimated cost.

Therefore, when you want to improve how a composite index resolves conditions, review the property order in the index creation statement and the shape of the predicates. Merely reordering expressions in `WHERE` cannot replace redesigning the index.

## 4. Rules for Using Predicates with Composite Indexes

Composite range indexes support predicate groups such as:

| Predicate type | Example |
| --- | --- |
| Equality | `p.status = $status` |
| List membership | `p.status IN $statuses` |
| Existence | `p.status IS NOT NULL` |
| Range | `p.createdAt >= $from` |
| Prefix | `p.name STARTS WITH $prefix` |

However, predicate resolution capability depends on the property order in the index.

Core rules:

1. If a query has equality or list membership predicates, those predicates should correspond to the leading properties in the index order.
2. A query using a composite index can have at most one range or prefix predicate resolved as a range/prefix seek.
3. Multiple existence predicates are allowed.
4. Predicates appearing after a range, prefix, or existence predicate are handled by the planner as existence checks; the specific comparison condition may still be applied afterward via a `Filter`.
5. Suffix and substring searches such as `ENDS WITH` and `CONTAINS` are not resolved as efficiently as equality seeks in a composite range index. For string searches like these, a single-property text index may be more suitable.

A composite index is only used when the query filters on **all properties declared in the index**. If a query filters only a subset of the properties, that composite index does not match the query; consider an individual index or another composite index aligned with the workload.

## 5. Placing Equality Before Range

A useful design rule is to place properties frequently filtered with equality or `IN` first, and place properties with range or prefix predicates afterward.

Example index:

```cypher
CREATE INDEX person_tenant_status_created_idx
FOR (p:Person)
ON (p.tenantId, p.status, p.createdAt)
```

Query:

```cypher
MATCH (p:Person)
WHERE p.tenantId = $tenantId
  AND p.status = $status
  AND p.createdAt >= $from
RETURN p
```

Corresponding predicate structure:

| Property | Predicate | Role in index |
| --- | --- | --- |
| `tenantId` | Equality | First equality condition |
| `status` | Equality | Next equality condition |
| `createdAt` | Range | Range condition after equalities |

This organization lets the index use both equality predicates before applying the range on `createdAt`.

If the index is created in this order instead:

```cypher
CREATE INDEX person_created_tenant_status_idx
FOR (p:Person)
ON (p.createdAt, p.tenantId, p.status)
```

then the range predicate on `createdAt` appears before the equality predicates. Predicates following the range may only be handled as existence checks and filters. The index may still participate in the query, yet it will not resolve the trailing equalities as efficiently as putting equality before range.

There is no rule saying every index must put timestamps last. Base the decision on real queries and commonly used predicate types. If queries frequently search by tenant, status, and then time range, the order `tenantId, status, createdAt` is a sensible candidate.

## 6. Example: How Property Order Affects Prefix Search

Suppose a UI searches for people by tenant, a name starting with a prefix, and status:

```cypher
MATCH (p:Person)
WHERE p.tenantId = $tenantId
  AND p.name STARTS WITH $prefix
  AND p.status = $status
RETURN p
```

First index:

```cypher
CREATE INDEX person_tenant_name_status_idx
FOR (p:Person)
ON (p.tenantId, p.name, p.status)
```

With this order:

- `tenantId` is resolved via equality.
- `name` is resolved via prefix search.
- `status` sits after the prefix, so it is handled as an existence check and the equality condition is applied via a filter.

If the workload frequently filters tenant and status with equality before the name prefix, consider this order:

```cypher
CREATE INDEX person_tenant_status_name_idx
FOR (p:Person)
ON (p.tenantId, p.status, p.name)
```

Now:

- `tenantId` is the first equality.
- `status` is the next equality.
- `name` is the prefix search at the end.

The second index fits this predicate shape better because equalities are resolved prior to the prefix search.

These two indexes contain the same three properties in different orders. Do not create both out of habit; inspect the workload and query plans to determine whether maintaining both is necessary.

## 7. Composite Indexes Require Predicates on All Properties

Suppose you have this index:

```cypher
CREATE INDEX person_tenant_status_created_idx
FOR (p:Person)
ON (p.tenantId, p.status, p.createdAt)
```

A query with all three predicates:

```cypher
MATCH (p:Person)
WHERE p.tenantId = $tenantId
  AND p.status = $status
  AND p.createdAt >= $from
RETURN p
```

This query can use the composite index.

However, a query with only:

```cypher
MATCH (p:Person)
WHERE p.tenantId = $tenantId
  AND p.status = $status
RETURN p
```

has no predicate on `createdAt`, so the three-property composite index cannot be used under current composite index rules.

If both queries are important workloads, you may need another index:

```cypher
CREATE INDEX person_tenant_status_idx
FOR (p:Person)
ON (p.tenantId, p.status)
```

When designing, list your primary query patterns:

| Query pattern | Potentially suitable index |
| --- | --- |
| Tenant + status + time range | `(tenantId, status, createdAt)` |
| Tenant + status | `(tenantId, status)` |
| Lookup by email only | `(email)` or unique constraint if email must be unique |
| Tenant + name prefix + status equality | Consider `(tenantId, status, name)` |

You do not need to create an index for every possible combination. Pick query patterns whose frequency and cost justify the index storage and update overhead.

## 8. Applying Composite Indexes in Spring Data Neo4j

SDN does not require specifying indexes on repository methods. When a repository generates Cypher from derived queries or when the application writes custom Cypher with `@Query`, the Neo4j query planner chooses appropriate indexes automatically.

Suppose the `Person` entity is mapped with `@Node("Person")`, having `tenantId`, `status`, `createdAt` properties and a `String` ID. The repository can declare a custom query like this:

```java
import java.time.ZonedDateTime;
import java.util.Collection;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person)
        WHERE p.tenantId = $tenantId
          AND p.status = $status
          AND p.createdAt >= $from
        RETURN p
        ORDER BY p.createdAt DESC
        """)
    Collection<Person> findRecentByTenantAndStatus(
        @Param("tenantId") String tenantId,
        @Param("status") String status,
        @Param("from") ZonedDateTime from
    );
}
```

The corresponding index can be created via a migration:

```cypher
CREATE INDEX person_tenant_status_created_idx
IF NOT EXISTS
FOR (p:Person)
ON (p.tenantId, p.status, p.createdAt)
```

The repository merely expresses the business query. The index is a schema object managed by Neo4j; the query planner decides whether to use it. Do not add hints or assume that simply having an index guarantees every query will use it.

### 8.1. Managing Indexes with Migrations

`@Index` and `@CompositeIndex` from the older Neo4j-OGM model were removed from modern Spring Data Neo4j. Do not reuse those legacy examples in modern SDN.

SDN recommends managing schemas via controlled migrations, such as Neo4j Migrations. Migrations record schema change history and enable consistent index deployment across development, testing, and production environments.

Example content of a Cypher migration:

```cypher
CREATE INDEX person_tenant_status_created_idx
IF NOT EXISTS
FOR (p:Person)
ON (p.tenantId, p.status, p.createdAt)
```

Do not let every application startup arbitrarily create or drop indexes via entity scanning. Indexes are schema components that should be versioned and deployed according to plan.

## 9. Composite Uniqueness Constraints vs. Composite Indexes

A composite range index serves queries. It does not guarantee that a combination of properties is unique.

If business rules forbid two people in the same tenant from sharing an email, create a composite uniqueness constraint:

```cypher
CREATE CONSTRAINT person_tenant_email_unique
IF NOT EXISTS
FOR (p:Person)
REQUIRE (p.tenantId, p.email) IS UNIQUE
```

This constraint ensures no two `Person` nodes share the same combination of `tenantId` and `email`. Neo4j creates a backing index for the constraint; there is no need to create a schema-duplicate composite range index just to query that same combination.

Distinguish them:

| Component | Purpose |
| --- | --- |
| Composite range index | Accelerates queries across multiple properties |
| Composite uniqueness constraint | Ensures a combination of properties is not duplicated |
| `@Id` in SDN entity | Defines entity identity for object mapping |
| `@Version` | Supports optimistic locking, not an index |

Do not use an index as a mechanism to guarantee uniqueness. If uniqueness is a data requirement, declare a constraint.

## 10. Checking That Indexes Are Created and Ready

After a migration runs, inspect the indexes:

```cypher
SHOW INDEXES
```

Important columns include:

- `name`: index name.
- `type`: index type, such as `RANGE`.
- `entityType`: whether the index applies to nodes or relationships.
- `labelsOrTypes`: label or relationship type.
- `properties`: property list in declared order.
- `state`: current state of the index.

A new index may be in the `POPULATING` state. During that time, the query planner cannot use the index yet. Wait until the state transitions to `ONLINE` before evaluating query performance.

You can filter indexes by type:

```cypher
SHOW RANGE INDEXES
```

If the index does not appear, check whether the migration ran against the right database and environment. If the index is in a failed state, inspect the failure details in the index status output and fix the root cause before evaluating query plans.

## 11. Using EXPLAIN and PROFILE to Verify

You cannot conclude an index is used merely because it exists. Inspect the query plan.

`EXPLAIN` asks Neo4j to plan the query without executing it:

```cypher
EXPLAIN
MATCH (p:Person)
WHERE p.tenantId = $tenantId
  AND p.status = $status
  AND p.createdAt >= $from
RETURN p
```

`PROFILE` executes the query and collects actual metrics:

```cypher
PROFILE
MATCH (p:Person)
WHERE p.tenantId = $tenantId
  AND p.status = $status
  AND p.createdAt >= $from
RETURN p
```

In the execution plan, pay attention to:

- `NodeIndexSeek`: the planner retrieves nodes via an index.
- `NodeIndexScan`: the planner scans entries of an index.
- `Filter`: conditions checked after a prior retrieval step.
- `Rows`: actual rows passing through each operator.
- `DB Hits`: number of storage engine accesses by the operator.
- `Estimated Rows`: row count predicted by the planner.

For composite indexes, the details of `NodeIndexSeek` indicate which properties were used as equality, range, prefix, or existence predicates. If a condition shows up in `Filter`, it may indicate that the index only resolved part of the conditions and the rest are checked afterward.

When using `PROFILE`, remember that the statement actually executes. Only use read-only examples in safe environments; never `PROFILE` an unintended write or delete query.

## 12. Notes on Nulls and Nodes Missing Properties

Neo4j indexes do not store `null` values. With a composite index, a node or relationship must have all declared properties to be indexed.

Example index:

```cypher
CREATE INDEX person_tenant_status_created_idx
FOR (p:Person)
ON (p.tenantId, p.status, p.createdAt)
```

A node with `tenantId` and `status` but without `createdAt` will have no entry in this index.

This affects both queries and data:

- If a query requires `p.createdAt >= $from`, nodes lacking `createdAt` do not satisfy the range condition anyway.
- If the business expects every `Person` to have `createdAt`, ensure data is written completely.
- If a property is only present on a subset of nodes, a composite index may not fit queries that must cover nodes missing that property.
- An `IS NOT NULL` predicate can help the planner prove a property exists, but does not replace proper data design.

Do not add dummy properties just to force index usage if doing so distorts domain semantics. Clearly decide which properties are mandatory and which are optional.

## 13. Choosing Property Order by Workload

A practical workflow for designing composite indexes:

1. Collect frequent and costly queries.
2. Record the label or relationship type and all properties used for filtering.
3. Classify each predicate: equality, `IN`, range, prefix, existence, suffix, or substring.
4. Put eligible equality/`IN` predicates at the beginning of the index.
5. Place a range or prefix predicate next; avoid expecting predicates after it to still be resolved as equalities.
6. Verify that queries contain predicates on all properties of the composite index.
7. Create the index via migration.
8. Wait until the index reaches the `ONLINE` state.
9. Run `EXPLAIN` and `PROFILE` with representative data.
10. Compare row counts, DB Hits, operators, and latency before and after creating the index.

Property selectivity also matters. An equality predicate on a low-cardinality property may eliminate fewer nodes than a highly selective predicate. Test query plans on production-like data rather than choosing property order based solely on property names.

## 14. Avoiding Over-Indexing

Every index adds storage footprint and maintenance cost whenever data is created, updated, or deleted. Creating indexes for every property combination can slow down write workloads and lengthen migration times.

Guidelines:

- Prioritize indexes serving high-frequency or high-cost queries.
- Avoid creating composite indexes just because an entity has many fields.
- Do not create indexes duplicating the schema of an index-backed constraint.
- Review indexes that are rarely read or no longer used by any query.
- Monitor index maintenance overhead during heavy write workloads.
- Use `SHOW INDEXES` and monitoring metrics to spot redundant indexes.
- Re-evaluate indexes when query patterns or the data model change.

A good index serves a specific workload at a reasonable cost, not the index with the most properties.

## 15. Common Mistakes

| Mistake | Cause | How to fix |
| --- | --- | --- |
| Reordering predicates in `WHERE` and expecting the query plan to change | Order of `AND` expressions does not control index key order | Review property order when creating the index |
| Creating a three-property index when the query only filters two | Composite indexes require predicates on all indexed properties | Create an index matching the two-property query pattern |
| Placing range before equality in the index | Predicates after range may degrade to existence + filter | Put equality/`IN` ahead of range or prefix |
| Placing prefix before equality | Predicates after prefix may only be checked via filter | Consider placing equality before prefix |
| Creating two indexes with the same properties in different orders without measuring | Increases storage and write cost | Keep only indexes serving verified workloads |
| Nodes missing one property of the index | Those nodes are excluded from the composite index | Check data completeness |
| Assuming a composite index enforces uniqueness | Indexes only serve queries | Use a composite uniqueness constraint |
| Using the legacy `@CompositeIndex` annotation from Neo4j-OGM | Annotation was removed from modern SDN | Manage indexes via Cypher migrations |
| Newly created index is not used yet | Index is still in the `POPULATING` state | Wait for the `ONLINE` state |
| Seeing an index and concluding the query is fast | Planner might choose another plan or apply filters after the index | Check `EXPLAIN` and `PROFILE` |
| Creating indexes for every property combination | Over-indexing raises write and storage costs | Prioritize critical query workloads |

## 16. Self-Check Questions

1. How does a composite range index differ from a single-property range index?
2. Why does property order in the index creation statement affect the query plan?
3. Does reordering `AND` predicates in `WHERE` change the index's key order?
4. Why should equality and `IN` usually precede range or prefix?
5. How many range or prefix predicates can a composite index resolve as range/prefix seeks?
6. What happens to predicates placed after a range or prefix predicate?
7. Why does a query need predicates on all properties of a composite index?
8. Are nodes missing one property of the index included in the index?
9. When should you use a composite uniqueness constraint instead of a composite index?
10. Does modern SDN manage composite indexes via annotations or migrations?
11. How do `EXPLAIN` and `PROFILE` differ?
12. How can you tell whether a query plan uses `NodeIndexSeek` and leaves remaining conditions to a `Filter`?
13. Why should you avoid creating too many composite indexes?

## References

- [Neo4j Cypher Manual – The impact of indexes on query performance](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/using-indexes/)
- [Neo4j Cypher Manual – Create indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/create-indexes/)
- [Neo4j Operations Manual – Index configuration](https://neo4j.com/docs/operations-manual/current/performance/index-configuration/)
- [Spring Data Neo4j – Migration off Neo4j-OGM schema annotations](https://docs.spring.io/spring-data/data-neo4j/docs/7.1.x/reference/html/)

## Conclusion

A composite index is a range index over multiple properties of the same node label or relationship type. It is helpful when queries frequently filter on the same combination of properties. The property order declared in the index directly affects how the Neo4j planner resolves predicates; the order of `AND` expressions in `WHERE` does not change the index key order.

When designing, place equality or `IN` predicates at the leading keys, then consider range or prefix predicates. A composite index requires predicates on all declared properties; nodes or relationships missing a property will have no entry in the index. Use `EXPLAIN` and `PROFILE` to verify query plans, manage schemas via migrations in modern SDN applications, and keep only indexes that serve measured workloads.
