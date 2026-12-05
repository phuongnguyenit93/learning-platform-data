# Trade-offs Between Read Performance, Write Cost, and Index Storage

In Neo4j, indexes help the database quickly find nodes or relationships matching query conditions without scanning the entire dataset. However, every index also consumes storage space and must be maintained whenever data changes. Therefore, adding an index can speed up read queries while increasing write cost, schema initialization time, and storage footprint.

Good schema design is not about creating an index on every property. The goal is to choose the right indexes for critical queries based on read/write frequency, predicate selectivity, data volume, and actual execution plans. This lesson focuses on evaluating those trade-offs in Spring Data Neo4j applications.

## 1. Which Part of a Graph Query Does an Index Solve?

A graph query typically begins by locating one or more anchor nodes and then traversing relationships to retrieve the needed subgraph. Indexes can speed up finding the starting nodes. Once anchor nodes are found, Neo4j can traverse relationships using the graph's index-free adjacency structure.

Example:

~~~cypher
MATCH (person:Person {email: $email})-[:MEMBER_OF]->(team:Team)
RETURN person, team
~~~

Without a suitable index on Person.email, the database may have to inspect many nodes carrying the Person label to find the requested email. With an appropriate range index, the planner can use an index seek to locate the node before traversing MEMBER_OF.

Indexes do not make every traversal step faster automatically. If a query has already found a highly selective starting node and only traverses a handful of relationships, adding indexes on properties not used for filtering may bring no benefit.

~~~mermaid
flowchart LR
    A["Predicate on Person.email"] --> B{"Suitable index exists?"}
    B -->|Yes| C["Index seek to locate starting node"]
    B -->|No| D["Label scan and property filter"]
    C --> E["Traverse MEMBER_OF relationship"]
    D --> E
    E --> F["Return graph result"]
~~~

Identify the expensive part of a query before creating an index. An index optimizes finding starting points or filtering properties; it does not replace designing sensible traversal patterns.

## 2. Common Index Types in Neo4j

Neo4j provides several index types for different query patterns. In modern Neo4j 5.x releases, the common categories include:

| Index type | Suitable data / queries | Notes |
| --- | --- | --- |
| Range index | Equality, range, comparisons, IN, prefix, and ordering on supported properties | The standard choice for typical property lookups |
| Text index | String searches with CONTAINS or ENDS WITH | Built for string predicates that range indexes do not optimize |
| Full-text index | Word/phrase search with text analysis, scoring, and tokenization | Invoked explicitly via full-text procedures; not auto-selected by the Cypher planner like range indexes |
| Point index | Spatial queries such as distance or intersecting areas | Built for point-typed properties |
| Vector index | Nearest-neighbor search over embeddings/vectors | Serves similarity search, typically returning approximate results per configuration |
| Token lookup index | Looking up nodes by label or relationships by type | Neo4j manages these system lookup indexes automatically in default configurations |

Do not pick an index solely by its type name. Choose based on the predicates and property types your queries actually use.

Example range index on email:

~~~cypher
CREATE RANGE INDEX person_email IF NOT EXISTS
FOR (person:Person)
ON (person.email)
~~~

Range indexes support common property lookups such as:

~~~cypher
MATCH (person:Person)
WHERE person.email = $email
RETURN person
~~~

~~~cypher
MATCH (person:Person)
WHERE person.age >= $minimumAge
RETURN person
~~~

~~~cypher
MATCH (person:Person)
WHERE person.name STARTS WITH $prefix
RETURN person
~~~

Text indexes are better suited for substring or suffix predicates:

~~~cypher
CREATE TEXT INDEX person_name_text IF NOT EXISTS
FOR (person:Person)
ON (person.name)
~~~

~~~cypher
MATCH (person:Person)
WHERE person.name CONTAINS $fragment
RETURN person
~~~

Do not create a text index in place of full-text search if your use case requires word analysis, relevance scoring, or multi-field search. Conversely, you do not need a full-text index just for simple equality or prefix checks.

Example full-text index across two properties:

~~~cypher
CREATE FULLTEXT INDEX person_fulltext IF NOT EXISTS
FOR (person:Person)
ON EACH [person.name, person.bio]
~~~

Full-text indexes are called explicitly via procedures:

~~~cypher
CALL db.index.fulltext.queryNodes("person_fulltext", $searchText)
YIELD node, score
RETURN node, score
ORDER BY score DESC
~~~

The procedure returns nodes along with relevance scores. This is a different search flow from standard property predicates; benchmark both result quality and index population cost when text volumes are large.

## 3. Choosing Indexes by Selectivity

Selectivity expresses how strongly a predicate narrows down the input dataset. A condition returning 1 node out of millions is typically far more selective than one returning hundreds of thousands of nodes.

Examples:

- Person.id = $id is typically highly selective if IDs are unique.
- Person.email = $email is typically selective if emails are nearly unique.
- Person.status = "ACTIVE" may have low selectivity if most users are active.
- Person.country = "VN" may return a large slice of the dataset if many nodes share that country.

An index on a low-selectivity property can still be useful, especially when combined with other predicates or reducing properties read. However, do not assume every index improves queries. The planner may choose a scan if it estimates that scanning costs less than an index lookup plus fetching results.

Consider two queries:

~~~cypher
MATCH (person:Person)
WHERE person.email = $email
RETURN person
~~~

~~~cypher
MATCH (person:Person)
WHERE person.status = $status
RETURN person
~~~

If email is nearly unique, a range index can drastically cut the number of nodes inspected. If status only has two values and most nodes hold the same value, an index may not significantly reduce the amount of data processed.

Selectivity depends on actual data distribution. Do not evaluate based on a few dozen records in development and extrapolate directly to production.

## 4. Composite Indexes and Property Order

A composite index includes multiple properties on the same label or relationship type. It fits when queries frequently filter on a combination of conditions.

For example, a multi-tenant application frequently looks up Person nodes by tenant and email:

~~~cypher
CREATE RANGE INDEX person_tenant_email IF NOT EXISTS
FOR (person:Person)
ON (person.tenantId, person.email)
~~~

Corresponding query:

~~~cypher
MATCH (person:Person)
WHERE person.tenantId = $tenantId
  AND person.email = $email
RETURN person
~~~

Property order in a composite index matters. Place the property commonly used as a leading predicate first to match the query set. Composite range indexes typically exploit predicates on leading index properties efficiently; exact seek behavior also depends on the equality/range combination, property order, and planner version.

For example, if the application frequently runs both query shapes:

~~~cypher
MATCH (person:Person)
WHERE person.tenantId = $tenantId
RETURN person
~~~

~~~cypher
MATCH (person:Person)
WHERE person.tenantId = $tenantId
  AND person.email = $email
RETURN person
~~~

The composite index `(tenantId, email)` can serve both tenant-only queries and tenant + email queries. If the application looks up solely by email without tenantId, do not assume this composite index substitutes well for an index starting with email. Inspect the execution plan for that exact query pattern.

Do not create both `(tenantId)` and `(tenantId, email)` indexes automatically. A composite index can make the single-property index redundant for certain queries, though the decision should rest on plans, query frequencies, and write costs.

## 5. Indexes Can Support ORDER BY

A range index can allow certain queries to return data ordered by property without a separate sort step, provided the predicates, sort direction, and index structure align.

Example:

~~~cypher
MATCH (person:Person)
WHERE person.tenantId = $tenantId
RETURN person.id, person.name
ORDER BY person.email
LIMIT 50
~~~

An index starting with tenantId followed by email may match this filter and ordering pattern:

~~~cypher
CREATE RANGE INDEX person_tenant_email IF NOT EXISTS
FOR (person:Person)
ON (person.tenantId, person.email)
~~~

However, you cannot conclude that creating this index guarantees Neo4j will eliminate sorting. The planner must be able to leverage the index order for that exact predicate and ordering. Use EXPLAIN/PROFILE to verify whether a sort operator remains and how many actual rows are processed.

If a query has ORDER BY on a different property from the indexed property or includes incompatible conditions, the database may still need to sort. Do not create indexes based solely on reading a Cypher snippet without inspecting the plan.

## 6. Indexes for Relationship Properties

Node indexes are typically used to locate starting nodes for traversal. If a query needs to filter directly on a relationship property, consider a relationship range index in Neo4j versions that support it.

For example, a PURCHASED relationship with a purchasedAt property:

~~~cypher
CREATE RANGE INDEX purchased_at IF NOT EXISTS
FOR ()-[purchase:PURCHASED]-()
ON (purchase.purchasedAt)
~~~

Query:

~~~cypher
MATCH (customer:Customer)-[purchase:PURCHASED]->(product:Product)
WHERE purchase.purchasedAt >= $from
  AND purchase.purchasedAt < $to
RETURN customer, product, purchase
~~~

A relationship index is only worth considering if the workload actually starts from or filters by relationship properties at sufficient frequency and scale. If queries always start from a Customer via a highly selective ID and only traverse a few relationships, an index on PURCHASED.purchasedAt may be unnecessary.

Verify your Neo4j version and supported index syntax before using relationship indexes, as capabilities and syntax have evolved across releases.

## 7. Constraints and Indexes Do Not Serve the Same Purpose

Constraints protect data integrity; indexes optimize queries. Some constraints have backing indexes managed by Neo4j.

Example uniqueness constraint for email:

~~~cypher
CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (person:Person)
REQUIRE person.email IS UNIQUE
~~~

This constraint guarantees Person nodes do not share the same email value under uniqueness rules. Neo4j creates and manages a backing range index to enforce the constraint; there is no need to create a duplicate range index for the same purpose.

Distinguishing common schema rules:

| Schema rule | Purpose | Relationship to indexes |
| --- | --- | --- |
| Range index | Speeds up property lookups | Standalone index |
| Uniqueness constraint | Guarantees property uniqueness | Has a backing range index |
| Key constraint | Guarantees property existence and uniqueness per edition/version capability | Backed by an index |
| Property existence constraint | Guarantees property existence | Should not be assumed to provide a lookup backing index |
| Property type constraint | Guarantees property has the right type | Does not imply an index to speed up queries |

Constraint capabilities depend on Neo4j edition and version. Check the documentation for your deployed database version before adding constraints to migrations.

If a uniqueness constraint already provides a backing index, do not create an additional standalone index on the same label/property just for equality lookups. Duplicate indexes waste storage and increase update work.

## 8. Write Cost: Every Index Must Be Maintained

Whenever nodes or relationships are created, updated, or deleted, Neo4j must update the indexes associated with affected labels, relationship types, and properties. Consequently, adding indexes can make write operations take more time and resources.

Suppose a Person node has four indexed properties:

- email
- status
- tenantId
- createdAt

When creating a Person, the database must update all corresponding indexes. When changing email or status, the corresponding indexes must also be updated. If you maintain many indexes on properties rarely used in queries, write costs increase while read benefits stay low.

| Data change | Possible index impact |
| --- | --- |
| Create a node with an indexed label | Insert entries into matching indexes |
| Update an indexed property | Update old and new entries |
| Delete an indexed node or relationship | Remove corresponding entries |
| Change label or relationship type | Adjust the set of applicable indexes |
| Create a new index | Database must scan/populate existing data and maintain the index concurrently |

Indexes affect more than CREATE statements. A workload that continuously updates indexed properties also pays maintenance overhead. Consider update frequency and read/write ratios when deciding on indexes.

## 9. Storage Space and Memory

Each index has its own on-disk data structure. Footprint depends on entry count, value lengths, number of properties in composite indexes, index type, and real data.

Implications to weigh:

- Indexes consume additional disk space.
- An index's working set can occupy page cache and compete with graph data.
- Composite indexes and overlapping indexes increase storage footprint.
- Full-text and vector indexes use specialized structures that can have different memory/resource demands than range indexes.
- Index population must read existing data and consumes resources during initialization.

There is no fixed ratio between index size and graph size. Measure on representative data, monitor database storage and page cache usage, and plan for growth.

An index does not have to reside entirely in RAM to be used, though when its working set stays cached, queries can reduce I/O significantly. Conversely, adding too many indexes can raise cache pressure and degrade other queries too.

## 10. Index Population and the ONLINE State

When creating an index on a database that already holds data, Neo4j must populate the index from existing nodes or relationships. An index may exist in an unready state during population. Do not assume a newly created index serves queries immediately.

You can check status:

~~~cypher
SHOW INDEXES
YIELD name, type, entityType, labelsOrTypes, properties,
      state, populationPercent, owningConstraint
RETURN name, type, entityType, labelsOrTypes, properties,
       state, populationPercent, owningConstraint
ORDER BY name
~~~

Before evaluating query performance after adding an index, confirm that the index state is ONLINE. While an index is POPULATING, query plans or execution times may not reflect steady-state behavior.

Creating indexes in production should be treated as a schema change with real cost. On large graphs, plan the rollout window, monitor resources, and verify index status after migration.

## 11. Measuring Effectiveness with EXPLAIN and PROFILE

Do not conclude an index is good just because a query ran faster once on a developer laptop. Use execution plans to see what Neo4j is doing.

EXPLAIN builds the execution plan without running the query. PROFILE executes the query and reports actual operator metrics. For write queries, PROFILE performs data mutations; only use it in test environments or on safe data.

~~~cypher
EXPLAIN
MATCH (person:Person)
WHERE person.email = $email
RETURN person
~~~

~~~cypher
PROFILE
MATCH (person:Person)
WHERE person.email = $email
RETURN person
~~~

Common operators include:

| Operator | General meaning |
| --- | --- |
| NodeByLabelScan | Scans all nodes with a label |
| NodeIndexSeek | Uses an index to locate nodes matching a seek condition |
| NodeIndexScan | Scans index entries |
| Filter | Filters rows according to a predicate |
| Expand(All) | Traverses relationships from incoming nodes |
| Sort | Sorts results |
| ProduceResults | Streams results back to the client |

When comparing before and after adding an index, look for:

- Was a scan operator replaced by an index seek?
- Did row counts emitted by each operator drop?
- Did DB Hits drop in the node-lookup/property-filter steps?
- Do large sorts or expands still dominate the cost?
- Do total execution time and returned data volume meet your goals?

An index seek does not automatically prove a query is optimal. If the index returns hundreds of thousands of nodes and then expands into a huge subgraph, the bottleneck may lie downstream.

## 12. Example: Designing Indexes by Workload

Suppose a membership management platform has this graph:

- Person(tenantId, email, status, createdAt)
- Team(tenantId, slug, name)
- Person -[:MEMBER_OF {joinedAt}]-> Team

Workload:

| Query | Assumed frequency | Goal |
| --- | --- | --- |
| Find Person by tenant and email | Very high | Fast lookup, nearly unique result |
| List Persons by tenant and status | High | Filter by tenant/status |
| Look up Team by tenant and slug | Medium | Lookup by business key |
| Find a Person's newest memberships | High | Traversal from Person, ordered by joinedAt |
| Search names containing a phrase | Low | Text search |

An initial candidate index set could be:

~~~cypher
CREATE RANGE INDEX person_tenant_email IF NOT EXISTS
FOR (person:Person)
ON (person.tenantId, person.email);

CREATE RANGE INDEX person_tenant_status IF NOT EXISTS
FOR (person:Person)
ON (person.tenantId, person.status);

CREATE RANGE INDEX team_tenant_slug IF NOT EXISTS
FOR (team:Team)
ON (team.tenantId, team.slug);

CREATE TEXT INDEX person_name_text IF NOT EXISTS
FOR (person:Person)
ON (person.name);
~~~

If tenantId + email must be unique per tenant, consider a uniqueness constraint matching the composite uniqueness capabilities of your Neo4j version. The constraint both protects data and provides a backing index.

Example composite uniqueness constraint across two properties:

~~~cypher
CREATE CONSTRAINT person_tenant_email_unique IF NOT EXISTS
FOR (person:Person)
REQUIRE (person.tenantId, person.email) IS UNIQUE
~~~

This constraint enforces uniqueness of the `(tenantId, email)` combination under Neo4j semantics; it does not mean each individual property must be unique across the whole graph.

For memberships, if queries always start from a Person by ID and traverse MEMBER_OF relationships, an index on the relationship's joinedAt property may be unnecessary. If the workload includes queries searching memberships across a time range graph-wide, measure and consider a relationship index.

The index set above is only an initial hypothesis. Run representative queries, inspect plans, and benchmark on data with production-like distributions. A composite index `(tenantId, status, createdAt)` might serve certain queries better, or a single index might turn out redundant; keep indexes only after measuring.

## 13. Signs of Redundant or Ineffective Indexes

An index deserves reconsideration when:

- No important query uses it.
- Another composite index already covers the same filtering pattern.
- The property has low cardinality and queries still read most of the data.
- The index was created for a rare query while the write workload is heavy.
- The index nearly duplicates the backing index of a uniqueness constraint.
- The index significantly increases storage or write times without improving read SLAs.

Do not drop an index just because a single PROFILE run did not use it. The planner might skip an index due to current statistics, parameters, or data size. Check multiple query shapes, statistics, and real workloads before removing it.

You can list indexes and constraints with:

~~~cypher
SHOW INDEXES;
~~~

~~~cypher
SHOW CONSTRAINTS;
~~~

Once confirmed that an index is no longer needed, drop it by name:

~~~cypher
DROP INDEX person_name_text IF EXISTS
~~~

Do not drop an index owned by a constraint. For constraint backing indexes, manage the constraint through proper schema workflows instead of trying to drop the internal index.

## 14. Index Selection Process for SDN Applications

1. Collect real query patterns from repositories, @Query, Cypher-DSL, and Neo4jClient.
2. Record read, write, and update frequencies along with latency requirements for each query.
3. Identify labels/relationship types, property predicates, sorting, and result row counts.
4. Inspect the current schema to avoid creating indexes that duplicate constraints or existing indexes.
5. Choose the index type matching the predicate: range, text, full-text, point, or vector.
6. Evaluate property selectivity and property order for composite indexes.
7. Create indexes/constraints through migrations or controlled schema workflows.
8. Wait until indexes are ONLINE and verify their status.
9. Use EXPLAIN/PROFILE to compare operators, DB Hits, and row counts.
10. Benchmark both reads and writes on representative data.
11. Monitor storage, page cache, and update costs after deployment.
12. Remove redundant indexes once workload evidence confirms they are unneeded.

In Spring Data Neo4j, entity mapping annotations do not mean every property will be indexed automatically. Manage indexes and constraints via schema migrations or your project's schema management tool. Do not rely on application startup to auto-create all production indexes without a deployment plan.

## 15. Self-Check Exercises

1. Why do indexes make reads faster yet potentially make writes slower?
2. When is a range index more suitable than a text index or full-text index?
3. How does property selectivity influence the decision to use an index?
4. Why does property order matter in a composite index?
5. How does a uniqueness constraint relate to its backing range index?
6. Why shouldn't you create an index duplicating one already managed by a constraint?
7. What does an index's ONLINE state indicate?
8. How does EXPLAIN differ from PROFILE?
9. Why can a query with NodeIndexSeek still be slow?
10. When can a relationship property index be useful?
11. Which metrics should you compare when benchmarking before and after adding an index?
12. Why shouldn't you create indexes on every property of an entity?

After completing this lesson, you should be able to choose indexes based on query workload and selectivity, anticipate write maintenance costs, check storage footprint, and verify benefits via execution plans. This is how you balance read performance, write cost, and index storage in Spring Data Neo4j applications.

## References

- [Neo4j Manual – Indexes for search performance](https://neo4j.com/docs/cypher-manual/current/indexes/)
- [Neo4j Manual – Range indexes](https://neo4j.com/docs/cypher-manual/current/indexes/search-performance-indexes/using-indexes/)
- [Neo4j Manual – Indexes and query tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/)
- [Neo4j Manual – Constraints](https://neo4j.com/docs/cypher-manual/current/constraints/)
- [Spring Data Neo4j – Object mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping.html)
