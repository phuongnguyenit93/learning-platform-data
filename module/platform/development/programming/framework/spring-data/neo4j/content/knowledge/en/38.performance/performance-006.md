# Optimizing Queries with Indexes and Selective Anchor Points

A Cypher query can return very few results and still take a long time if the database has to scan too many nodes, check many properties, or expand high-degree graph branches. In Spring Data Neo4j (SDN), repositories and Neo4jClient send Cypher to Neo4j; the database's query planner decides how to pick starting points, traverse relationships, and filter results.

Two factors typically govern query cost: **suitable indexes** and **selective anchor points**. Indexes quickly locate nodes or relationships matching property predicates. Good anchor points bound the number of graph elements traversed before expanding subsequent relationships. Creating an index alone without checking the query plan is not enough to guarantee a fast query.

This lesson covers how to choose anchor nodes, select index types, design composite indexes, read EXPLAIN/PROFILE, and write index-friendly queries in SDN applications.

## How Does the Query Planner Choose a Starting Point?

Upon receiving Cypher, Neo4j parses the patterns and predicates, estimates intermediate row counts, and chooses an execution plan. For a graph query, the planner must find an initial set of nodes or relationships, then expand edges to match the rest of the pattern.

Consider an employee and department management system:

~~~text
(Person) -[:WORKS_IN]-> (Department)
~~~

Suppose there are:

- 2,000,000 Person nodes.
- 4,000 Department nodes.
- Each employee has a unique employeeCode.
- Each department has a unique departmentCode.

Query to find an employee by code and their department:

~~~cypher
MATCH (p:Person {employeeCode: $employeeCode})
      -[:WORKS_IN]->
      (d:Department)
RETURN p, d;
~~~

If an index or uniqueness constraint exists on Person.employeeCode, the database can locate a single Person directly via an index seek and then follow the WORKS_IN relationship. This is usually an effective starting point because the predicate matches only one node.

If the query starts from all Person nodes without a helpful index, the database may have to scan the label and filter properties. If it starts from a node with hundreds of thousands of relationships, the expansion step can still generate many intermediate rows before filtering.

An **anchor point** is the node or relationship used as the starting point from which the query continues traversing the graph. A good anchor typically has these traits:

- Has a specific label or relationship type.
- Has a predicate on an indexed property.
- Has a highly selective predicate, yielding few matches.
- Offers a short, clearly directed path from the anchor to the target subgraph.
- Avoids expanding a node with massive degree if a narrower starting point exists.

Simply picking the label with the fewest nodes is not always best. The planner weighs cardinality, indexes, statistics, expansion costs, and other predicates. You also cannot force a starting point merely by writing a pattern first in Cypher; the planner may reorder execution steps. Always inspect the actual plan.

## Indexes Help Locate Anchors Faster

An index is an auxiliary structure for finding graph elements by label/type and property values. Without an appropriate index, Neo4j may have to scan nodes carrying a label and then filter properties.

Example query:

~~~cypher
MATCH (p:Person)
WHERE p.email = $email
RETURN p;
~~~

If a range index or uniqueness constraint exists on Person.email, the planner can use the index to find matching nodes. Without one, the plan may show NodeByLabelScan and Filter.

Creating a range index:

~~~cypher
CREATE RANGE INDEX person_email_range
IF NOT EXISTS
FOR (p:Person)
ON (p.email);
~~~

For business identifier properties that must be unique, use a uniqueness constraint rather than a plain index:

~~~cypher
CREATE CONSTRAINT person_email_unique
IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS UNIQUE;
~~~

A uniqueness constraint enforces integrity, and Neo4j automatically creates a backing index for it. Do not create an extra duplicate range index on the same label/property just to speed up queries.

Indexes are not free caches. Neo4j must store and update indexes whenever properties are added, updated, or deleted. Every index increases storage footprint and write overhead; only create indexes serving real query patterns.

## Common Index Types

Neo4j offers several index types for different search patterns. Choose an index based on Cypher predicates and data types.

| Index Type | Primary Purpose | Example Use Case |
|---|---|---|
| Token lookup | Locate nodes by label or relationships by type | MATCH (p:Person) or MATCH ()-[:WORKS_IN]->() |
| Range | Equality, range, prefix, and ordered lookups on supported properties | email = $email, age >= $minAge, createdAt |
| Text | String content searches like CONTAINS or ENDS WITH | Finding names containing a word |
| Point | Spatial queries based on coordinates | Finding places within a radius |
| Full-text | Word/phrase search with analyzers and relevance scores | Searching documents or names close to a phrase |
| Vector | Vector similarity search | Finding products or content near an embedding |

Neo4j creates token lookup indexes automatically in standard databases to speed up label and relationship type lookups. Token lookup indexes do not replace property indexes: they find nodes labeled Person, but do not quickly look up a node by Person.email.

### Range Index

A range index is the standard choice for equality, range comparisons, and several property predicates:

~~~cypher
CREATE RANGE INDEX person_age_range
IF NOT EXISTS
FOR (p:Person)
ON (p.age);
~~~

Queries that can leverage the index:

~~~cypher
MATCH (p:Person)
WHERE p.age >= $minimumAge
  AND p.age < $maximumAge
RETURN p.employeeCode, p.fullName, p.age;
~~~

Range indexes are also helpful for queries on timestamps, codes, statuses, or comparable quantities. To verify whether a specific predicate uses the index, inspect the query plan rather than guessing from the index name.

### Text Index

Text indexes optimize string search predicates such as CONTAINS and ENDS WITH:

~~~cypher
CREATE TEXT INDEX person_name_text
IF NOT EXISTS
FOR (p:Person)
ON (p.fullName);
~~~

~~~cypher
MATCH (p:Person)
WHERE p.fullName CONTAINS $fragment
RETURN p.employeeCode, p.fullName
LIMIT 50;
~~~

Range indexes are generally better suited for equality or prefix lookups. Text indexes are better suited for substring searches. Compare plans against actual data; a text index alone does not solve natural-language search, stemming, ranking, or fuzzy matching requirements.

### Full-Text Index

Full-text indexes use analyzers to tokenize and process words and return relevance scores. Unlike range/text indexes chosen automatically by the planner in regular queries, full-text indexes are typically invoked explicitly via procedures.

Creating a full-text index:

~~~cypher
CREATE FULLTEXT INDEX person_name_fulltext
IF NOT EXISTS
FOR (p:Person)
ON EACH [p.fullName];
~~~

Querying:

~~~cypher
CALL db.index.fulltext.queryNodes(
    "person_name_fulltext",
    $searchText
)
YIELD node, score
RETURN node.employeeCode AS employeeCode,
       node.fullName AS fullName,
       score
ORDER BY score DESC
LIMIT 20;
~~~

Full-text indexes suit word search and relevance scoring. They do not replace uniqueness constraints or range indexes used for exact key lookups.

### Point Index

Point indexes accelerate spatial queries. For example, if a Place node has a point-typed location property:

~~~cypher
CREATE POINT INDEX place_location
IF NOT EXISTS
FOR (p:Place)
ON (p.location);
~~~

You can find places within a distance:

~~~cypher
MATCH (p:Place)
WHERE point.distance(p.location, $origin) <= $radiusMeters
RETURN p.name, p.location
ORDER BY point.distance(p.location, $origin)
LIMIT 50;
~~~

Point indexes are valuable when queries use supported spatial predicates. Check the query plan to confirm the index is actually used.

### Vector Index

Vector indexes support similarity searches over embeddings, such as finding content whose vector is closest to a query vector. This is a specialized index depending on Neo4j version and vector dimensions/similarity function settings. Do not use vector indexes for ID equality lookups or as a substitute for range indexes.

When using vector search, follow your specific Neo4j version's documentation on creating vector indexes, querying top-k results, and processing outputs. Do not assume vector indexes are automatically picked up by arbitrary MATCH clauses; use the version's corresponding vector API/procedure/query syntax.

## Choosing an Index by Predicate

Common patterns:

| Cypher Predicate | Usually Suitable Index |
|---|---|
| p.email = $email | Range or uniqueness constraint |
| p.age >= $minAge | Range |
| p.createdAt < $cutoff | Range |
| p.name STARTS WITH $prefix | Range or text depending on query/version |
| p.name CONTAINS $fragment | Text |
| p.name ENDS WITH $suffix | Text |
| point.distance(p.location, $point) < $radius | Point |
| Word/phrase search with relevance score | Full-text |
| Nearest embedding search | Vector |

Predicates may look similar while index eligibility differs by index type, version, and query phrasing. Inspect the execution plan. An index existing does not mean every predicate on that property can use it.

## Composite Indexes and Property Ordering

If the application frequently filters on multiple conditions together, a composite index can help the planner pinpoint the right subset of records immediately.

For instance, most employee list queries filter by tenant and status, and sort by creation date:

~~~cypher
MATCH (p:Person)
WHERE p.tenantId = $tenantId
  AND p.status = $status
RETURN p.employeeCode, p.fullName, p.createdAt
ORDER BY p.createdAt DESC
LIMIT 50;
~~~

You can create a composite range index:

~~~cypher
CREATE RANGE INDEX person_tenant_status_created
IF NOT EXISTS
FOR (p:Person)
ON (p.tenantId, p.status, p.createdAt);
~~~

Property order matters. A composite index is generally effective when the query has predicates on the leading properties of the index; trailing properties can narrow the range further. If a query filters only by status while the index leads with tenantId, that index may not be suitable.

Design guidelines:

1. Place properties frequently used in equality predicates with good selectivity first in the index.
2. Order properties according to real query patterns, not entity field declaration order.
3. If queries search solely by tenantId, a composite index leading with tenantId can serve them.
4. If queries search solely by status, consider a separate index leading with status if that workload is important.
5. Inspect plans before adding more indexes; avoid creating multiple composite indexes differing only in property order without matching queries.

Example uniqueness constraint on a composite business key:

~~~cypher
CREATE CONSTRAINT person_tenant_employee_unique
IF NOT EXISTS
FOR (p:Person)
REQUIRE (p.tenantId, p.employeeCode) IS UNIQUE;
~~~

This constraint both prevents duplicate composite business keys and provides an index supporting composite lookups. If business rules also require every property to exist, add existence constraints or use a node key constraint on supported editions/versions; uniqueness alone does not require properties to be present.

## Choosing a Selective Anchor Point

Suppose we need to find an employee in a department by employee code. There are two ways to write the pattern:

~~~cypher
MATCH (p:Person {employeeCode: $employeeCode})
      -[:WORKS_IN]->
      (d:Department)
RETURN p, d;
~~~

~~~cypher
MATCH (d:Department {departmentCode: $departmentCode})
      <-[:WORKS_IN]-
      (p:Person)
WHERE p.employeeCode = $employeeCode
RETURN p, d;
~~~

Both express the same relationship pattern. The planner can choose either Person or Department as the starting point based on indexes and statistics. If employeeCode is unique, starting from Person usually yields one row. If departmentCode has only a few values and each department has tens of thousands of employees, starting from Department can build a much larger set before filtering Person.

Anchor optimization workflow:

- Identify which predicate narrows results down the most.
- Ensure labels/types and properties are explicitly stated in the pattern.
- Create an index suited to that predicate.
- Keep relationship direction and type explicit to curb expansion.
- Use EXPLAIN or PROFILE to see which anchor the planner chose.
- Check intermediate row counts after each operator; if rows spike abruptly, revisit the anchor or traversal path.

Indexes help locate the anchor, but do not make subsequent steps free. If a node has millions of relationships, expanding from it remains expensive. You may need extra relationship predicates, bounded traversal depths, or a narrower input node.

## Reading EXPLAIN and PROFILE

These two commands reveal how Neo4j executes a query:

- EXPLAIN builds the execution plan and estimates cost without running the query.
- PROFILE executes the query and collects actual per-operator metrics.

Example:

~~~cypher
EXPLAIN
MATCH (p:Person)
WHERE p.email = $email
RETURN p;
~~~

After checking the estimated plan, run PROFILE on test or staging data:

~~~cypher
PROFILE
MATCH (p:Person)
WHERE p.email = $email
RETURN p;
~~~

Common operators:

| Operator | Meaning |
|---|---|
| NodeIndexSeek | Locates nodes using an index predicate |
| NodeUniqueIndexSeek | Locates nodes using a unique index/constraint |
| NodeByLabelScan | Scans nodes carrying a label for further processing |
| AllNodesScan | Scans every node |
| Expand(All) | Expands relationships from input nodes |
| Filter | Evaluates predicates on input rows |
| Sort | Sorts result rows |
| EagerAggregation | Buffers data before aggregating when materialization is needed |
| NodeIndexContainsScan | Uses a text index for supported substring predicates |

When reading a plan, focus on:

- **Rows:** rows received and emitted by the operator.
- **DB Hits:** storage/index data structure accesses by the operator.
- **Estimated Rows:** row count predicted by the planner.
- **Memory:** memory used by certain operators.
- **Page cache hits/misses:** whether data was served from page cache or had to be loaded from storage.

Operator names and metrics can vary across Neo4j versions and runtimes. Do not compare two plans directly if datasets, parameters, cache states, or versions differ.

### Spotting a Poor Anchor

A plan might start with NodeByLabelScan over a huge label and then apply Filter to retain just a few nodes. If the query runs frequently on a highly selective property, consider indexing that property.

Another plan might start with NodeIndexSeek, only for Expand(All) to produce hundreds of thousands of rows afterward. Here the index located the anchor, while the relationship pattern or high fan-out caused the real cost.

NodeByLabelScan is not always bad. If a query needs most nodes of a label, a label scan can be cheaper than index seeks followed by record lookups. The goal is lowering total cost, not forcing every query to display NodeIndexSeek.

## Writing Predicates So the Planner Can Use Indexes

Keep indexed properties in predicate forms supported by the index.

Use direct comparisons:

~~~cypher
MATCH (p:Person)
WHERE p.email = $email
RETURN p;
~~~

Avoid wrapping properties in functions unnecessarily:

~~~cypher
MATCH (p:Person)
WHERE toLower(p.email) = toLower($email)
RETURN p;
~~~

Transforming a property such as `toLower(p.email)` can prevent a standard range index from being used for seeks. If case-insensitive matching is needed, store a normalized property such as `emailNormalized`, index it, and normalize inputs at the application layer:

~~~cypher
MATCH (p:Person)
WHERE p.emailNormalized = $normalizedEmail
RETURN p;
~~~

For time predicates, transform the parameter instead of the property:

~~~cypher
MATCH (p:Person)
WHERE p.createdAt >= datetime($from)
  AND p.createdAt < datetime($to)
RETURN p;
~~~

This keeps the `createdAt` property directly inside the range predicate. Ensure stored types match passed parameter types.

Use parameters rather than concatenating values into Cypher strings. Parameters enable query plan reuse and avoid escaping/injection bugs:

~~~java
client.query("""
        MATCH (p:Person)
        WHERE p.email = $email
        RETURN p
        """)
    .bind(email).to("email")
    .fetchAs(Person.class)
    .one();
~~~

You cannot parameterize labels, relationship types, or property names like value parameters in arbitrary Cypher positions. If query structure must be chosen dynamically, use an allowlist of valid identifiers and never concatenate untrusted input directly.

## Combining Indexes with Relationship Traversal

In a graph, indexes usually locate the starting node, after which Neo4j follows relationships from it. Given an employeeCode, this query finds an employee and their department:

~~~cypher
MATCH (p:Person {employeeCode: $employeeCode})
      -[r:WORKS_IN]->
      (d:Department)
RETURN p.employeeCode, d.departmentCode, r.role;
~~~

If you need all employees in a department, start from the Department using its indexed code:

~~~cypher
MATCH (d:Department {departmentCode: $departmentCode})
      <-[r:WORKS_IN]-
      (p:Person)
RETURN p.employeeCode, p.fullName, r.role
ORDER BY p.employeeCode;
~~~

When queries need to start directly from a relationship property, you can index the relationship type:

~~~cypher
CREATE RANGE INDEX works_on_since_range
IF NOT EXISTS
FOR ()-[r:WORKS_ON]-()
ON (r.since);
~~~

~~~cypher
MATCH (p:Person)-[r:WORKS_ON]->(d:Department)
WHERE r.since >= date($fromDate)
RETURN p.employeeCode, d.departmentCode, r.since;
~~~

Relationship property indexes help when edge property predicates serve as the search entry point. If a query already starts from a selective node and expands only a few relationships, adjacency traversal can outperform looking up relationships via an index; compare both plans on real data.

When choosing traversal direction:

- Use a specific relationship type instead of untyped relationship patterns whenever the domain type is known.
- Specify direction if the relationship has clear business directionality.
- Avoid unbounded-depth traversals when only one or two hops are needed.
- If filtering on relationship properties, consider indexing the relationship type/property and verify with PROFILE.
- Return only required properties instead of the entire graph when full entity hydration is unnecessary.

Indexes do not substitute for a sound graph model. A selective anchor and clear relationship path often matter more than creating numerous indexes.

## Using Indexes in Spring Data Neo4j

Derived repository methods generate corresponding predicates from method names. Example:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<Person> findByEmail(String email);

    List<Person> findByAgeGreaterThanEqualAndActiveTrue(int minimumAge);
}
~~~

If the database has matching indexes on Person.email or age queries, the planner can leverage them. Repository method names do not create indexes automatically; schemas must be managed separately via Cypher migrations or administrative tools.

With custom queries, keep labels and property predicates explicit:

~~~java
@Query("""
    MATCH (p:Person {employeeCode: $employeeCode})
          -[:WORKS_IN]->
          (d:Department)
    RETURN p
    """)
Optional<Person> findPersonWorkingInDepartment(String employeeCode);
~~~

This example uses the relationship pattern to restrict matching Person nodes while returning only node `p`. It does not ask SDN to map Department into a separate result field. If both objects are needed, use an appropriate DTO/projection and return the matching fields.

Neo4jClient fits well when you need full control over Cypher and result mapping:

~~~java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import reactor.core.publisher.Flux;

public record PersonDepartment(
    String employeeCode,
    String departmentCode
) {
}
~~~

~~~java
private final ReactiveNeo4jClient neo4jClient;

Flux<PersonDepartment> findDepartmentForEmployee(String employeeCode) {
    return neo4jClient.query("""
            MATCH (p:Person {employeeCode: $employeeCode})
                  -[:WORKS_IN]->
                  (d:Department)
            RETURN p.employeeCode AS employeeCode,
                   d.departmentCode AS departmentCode
            """)
        .bind(employeeCode).to("employeeCode")
        .fetchAs(PersonDepartment.class)
        .mappedBy((typeSystem, record) ->
            new PersonDepartment(
                record.get("employeeCode").asString(),
                record.get("departmentCode").asString()
            )
        )
        .all();
}
~~~

Indexes are created in the Neo4j database, not by adding arbitrary annotations to repository methods. Version your CREATE INDEX or CREATE CONSTRAINT statements in a migration workflow so development, staging, and production share the same schema.

## Indexes and ORDER BY, LIMIT, Pagination

A range index can allow some queries to emit results ordered by the indexed property without a Sort operator, provided filter predicates and sort order align with the index. Example:

~~~cypher
MATCH (p:Person)
WHERE p.tenantId = $tenantId
  AND p.status = "ACTIVE"
RETURN p.employeeCode, p.createdAt
ORDER BY p.createdAt DESC
LIMIT 50;
~~~

A composite index `(tenantId, status, createdAt)` can help locate the subset and supply matching order once leading properties are pinned by equality predicates. Inspect the plan to verify whether Sort disappears.

LIMIT caps returned rows, yet does not automatically make a query cheap if the database still scans or sorts huge datasets before picking the first few rows. Combine indexes, selective predicates, and deterministic ordering.

For deep pagination, a large SKIP forces the database to skip over many rows. You can use keyset pagination on an indexed property:

~~~cypher
MATCH (p:Person)
WHERE p.tenantId = $tenantId
  AND p.employeeCode > $lastEmployeeCode
RETURN p.employeeCode, p.fullName
ORDER BY p.employeeCode
LIMIT $pageSize;
~~~

The `employeeCode > $lastEmployeeCode` condition must align with the sort order and index. If the business key is not unique, add a stable tie-breaker like id to both the predicate and sort order. Never reuse a cursor from one tenant for another; cursors must remain bound to the original filter and scope.

## Indexes Have a Cost: Do Not Over-Index

Every index consumes storage and must be updated whenever data changes. If a node has many indexed properties, write operations must maintain numerous auxiliary structures.

Before creating an index, ask:

- Which query will use this index?
- Is that query frequent or critical enough?
- Is the predicate selective?
- Can a uniqueness/key constraint replace a plain index?
- Does an existing composite index or constraint already cover this pattern?
- Will the index noticeably slow down writes under the current workload?

Avoid indexing every property on an entity. Fields rarely filtered on, low-cardinality fields, or fields only returned in projections rarely warrant indexes.

A low-selectivity index, such as a boolean `active` flag, may offer little benefit if most nodes share the same value. If queries always filter by `tenantId` and `status`, a composite index tailored to that pattern can outperform multiple single-property indexes; verify with real data.

## Monitoring Status and Managing Indexes

After creating an index, check its status:

~~~cypher
SHOW INDEXES;
~~~

You can project just the needed columns:

~~~cypher
SHOW INDEXES YIELD
    name, type, entityType, labelsOrTypes,
    properties, state, populationPercent
RETURN *;
~~~

Newly created indexes take time to populate. Only once online and populated can the planner utilize the index fully. If an index stays in the POPULATING state for a long time, check logs, system load, and population progress.

Drop indexes that are no longer needed:

~~~cypher
DROP INDEX person_email_range IF EXISTS;
~~~

Do not drop an index owned by a constraint; indexes backing uniqueness/key constraints are managed alongside the constraint. Before dropping an index, inspect query plans of related workloads to confirm no critical query depends on it.

After significant schema or data changes, monitor query plans and index statistics. Do not rebuild indexes on a fixed schedule without evidence of an issue; let Neo4j manage index lifecycles using its built-in mechanisms.

## When to Consider Index Hints

Neo4j has a cost- and statistics-based query planner. Normally, you should let the planner choose indexes automatically. Cypher does support index hints such as:

~~~cypher
MATCH (p:Person)
USING INDEX p:Person(email)
WHERE p.email = $email
RETURN p;
~~~

A hint instructs the planner to use the specified index if valid. Only consider hints after measuring with PROFILE, understanding why the planner picked a suboptimal plan, and verifying that the hinted index performs consistently well on real workloads.

Hints can hurt query performance as data, value distributions, or schemas evolve. Do not use hints to mask poorly designed indexes, stale statistics, or unselective predicates.

## Workflow for Optimizing a Real Query

When a repository method or Cypher query runs slowly, follow these steps in order:

1. **Measure baseline:** record p50/p95 latency, call frequency, record counts, and representative parameters.
2. **Inspect the query:** identify labels/types, predicates, relationship traversals, sorting, and aggregations.
3. **EXPLAIN:** examine the planner's estimated anchor, operators, and cardinality.
4. **PROFILE in an appropriate environment:** inspect Rows, DB Hits, memory, and page cache.
5. **Select an index:** range, text, point, or full-text/vector matching the predicate.
6. **Choose an anchor:** favor selective predicates and graph paths with manageable degree.
7. **Rewrite predicates:** avoid transforming indexed properties if pre-normalization is feasible.
8. **Re-measure:** use identical datasets, parameters, concurrency, and comparable cache state.
9. **Check write overhead:** measure write throughput and storage footprint after adding indexes.
10. **Version the schema:** put index/constraint statements into migrations and verify status across environments.

Do not tune only single-run query duration. A query that is fast on a single execution can become a bottleneck under hundreds of concurrent requests, so measure load and tail latency too.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating an index without checking the plan | Query may still scan or ignore the index | Confirm with EXPLAIN/PROFILE |
| Starting from an overly broad label | Many nodes inspected before filtering | Pick a selective predicate and matching index |
| Assuming the first pattern written is the anchor | Planner can reorder execution steps | Read the actual plan |
| Using a range index for substring search | CONTAINS predicate may not optimize as expected | Consider a text index |
| Confusing text index with full-text index | Lacks analyzers or relevance scoring as needed | Use a full-text index and appropriate procedure |
| Creating separate single indexes for multi-predicate queries | Raises write cost without yielding the desired plan | Design composite indexes around the workload |
| Ordering composite index properties poorly | Query cannot use the expected index prefix | Lead with properties used in frequent equality predicates |
| Wrapping properties in toLower() or functions | Standard index seek may be bypassed | Store and index a normalized property |
| Indexing low-selectivity properties | Index seek can cost more than a scan | Measure cardinality and compare plans |
| Assuming indexes make traversals automatically fast | Expanding high-degree nodes still produces huge row sets | Choose better anchors and relationship paths |
| Using LIMIT while query still scans/sorts everything | Few rows returned yet DB Hits remain high | Combine selective predicates, indexes, and ordering |
| Creating an index duplicating a constraint | Redundant structures or schema conflict | Check indexes owned by uniqueness/key constraints |
| Running PROFILE on write queries in production | Real mutations can execute | Use EXPLAIN or a safe staging environment |
| Using index hints without measuring | Pinned plan can degrade as data shifts | Only use hints after measuring and monitoring |

## Hands-On Exercises

Using the Person, Department, and WORKS_IN graph, complete the following:

1. Create at least 100,000 Person nodes and 1,000 Department nodes with realistic data distribution.
2. Write a query finding Person by employeeCode; run EXPLAIN before adding any index.
3. Create a range index or uniqueness constraint on employeeCode, then re-run EXPLAIN and PROFILE.
4. Compare NodeByLabelScan against NodeIndexSeek and record Rows/DB Hits.
5. Write a query finding Person nodes by an age range and create a range index.
6. Write a query searching names containing a substring, create a text index, and verify the resulting operator.
7. Create a composite index `(tenantId, status, createdAt)` for tenant employee list queries.
8. Change the property order in the composite index on a test database and observe which queries still use it.
9. Compare a query starting from a unique Person employeeCode against one starting from a Department with many employees.
10. Find a query whose Expand(All) emits many rows and try picking a different anchor or relationship direction.
11. Implement keyset pagination on an indexed property and compare it against a large SKIP.
12. Measure read latency, write latency, and index storage before and after adding indexes; choose a configuration suited to the workload.

When tuning SDN with Neo4j, select indexes aligned with real predicates and selective anchor points. Use EXPLAIN to understand the plan, PROFILE to measure real data, and inspect both relationship expansion costs and index maintenance overhead on writes. Good indexes find anchors quickly; good queries keep intermediate row counts low and read only the portion of the graph required by business logic.

Official References:

- [Neo4j Cypher Manual - Search-performance indexes](https://neo4j.com/docs/cypher-manual/current/indexes/search-performance-indexes/)
- [Neo4j Cypher Manual - Indexes for search performance](https://neo4j.com/docs/cypher-manual/current/indexes/)
- [Neo4j Cypher Manual - EXPLAIN and PROFILE](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/)
- [Neo4j Cypher Manual - Query tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/query-tuning/)
- [Spring Data Neo4j - Repository query methods](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
