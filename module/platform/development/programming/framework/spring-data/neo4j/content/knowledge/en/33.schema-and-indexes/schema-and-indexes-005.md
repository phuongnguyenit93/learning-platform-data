# Range, Text, Point, and Token Lookup Indexes by Query Need

In Neo4j, a query typically starts by finding matching nodes or relationships and then traversing edges to retrieve the needed subgraph. Indexes help the database locate starting points faster by creating access paths from labels, relationship types, or property values to the corresponding entities.

Neo4j has four main performance index types: **range**, **text**, **point**, and **token lookup**. Each serves a different kind of condition. Choosing the right index helps the Cypher planner find data efficiently; creating unsuitable indexes only adds storage and write overhead without improving queries.

With Spring Data Neo4j (SDN), repositories and `@Query` methods still send Cypher to Neo4j. The database automatically selects appropriate indexes based on the query and existing schema. Therefore, index design should start from the application's real queries and then be managed as part of the database schema.

## 1. Which Part of a Graph Query Does an Index Solve?

Suppose an application manages movies, actors, places, and reviews:

- Find movies by `status`, `releaseYear`, or `title`.
- Find movie titles containing a substring.
- Find places within a radius around a user's coordinates.
- Scan all `Movie` nodes or `ACTED_IN` relationships.

These queries have different shapes. A single property index cannot optimize every kind of predicate:

| Query need | Suitable index |
|---|---|
| Equality, `IN`, greater/less-than conditions, value ranges, prefixes | Range |
| String searches containing a substring or ending with a suffix | Text |
| Filtering geographic points by distance or bounding box | Point |
| Finding nodes by label or relationships by type | Token lookup |

An index does not store complete query results. It provides a fast access path to nodes or relationships satisfying a condition. After locating starting points, Neo4j still must read properties and traverse the required relationships to finish the query.

For example, if you look up a movie by ID and then traverse its participating actors, an index on the ID helps locate the `Movie` node; the index does not replace traversing `ACTED_IN` to retrieve `Actor` nodes.

## 2. Range Index: The Default Choice for Most Property Predicates

A range index is a general-purpose performance index and is the default when running `CREATE INDEX` without specifying a type. It fits many property types and common comparisons:

- Equality: `m.status = $status`.
- Membership: `m.status IN $statuses`.
- Range: `m.releaseYear >= $fromYear`.
- Existence: `m.title IS NOT NULL`.
- Prefix: `m.title STARTS WITH $prefix`.

Create a range index for the `Movie` label and `status` property:

```cypher
CREATE RANGE INDEX movie_status_range IF NOT EXISTS
FOR (m:Movie) ON (m.status);
```

Corresponding query:

```cypher
MATCH (m:Movie)
WHERE m.status = $status
RETURN m
ORDER BY m.title;
```

Range indexes also fit numeric range filters:

```cypher
MATCH (m:Movie)
WHERE m.releaseYear >= $fromYear
  AND m.releaseYear < $toYear
RETURN m.title, m.releaseYear
ORDER BY m.releaseYear;
```

With the interval `[fromYear, toYear)`, the lower bound is inclusive and the upper bound is exclusive. This representation is convenient when partitioning data by consecutive years or time intervals.

### Range Indexes Across Multiple Properties

If the application frequently filters by both status and release year together, consider a composite range index:

```cypher
CREATE RANGE INDEX movie_status_year_range IF NOT EXISTS
FOR (m:Movie) ON (m.status, m.releaseYear);
```

Query matching both conditions:

```cypher
MATCH (m:Movie)
WHERE m.status = $status
  AND m.releaseYear >= $fromYear
RETURN m;
```

A composite index has an explicit property order. Declaration order affects how the planner uses the index, so order properties according to the predicate combinations that appear most frequently in queries. Do not create a composite index simply because an entity has many fields.

Composite index usability depends on predicates and property order; do not assume an index on `(status, releaseYear)` will optimize a query filtering only on `releaseYear`. Use `EXPLAIN` or `PROFILE` to inspect the execution plan for each real query pattern.

### Indexes on Relationship Properties

Neo4j also supports range indexes on relationship properties. For example, if queries frequently filter acting appearances by year:

```cypher
CREATE RANGE INDEX acted_in_since_range IF NOT EXISTS
FOR ()-[r:ACTED_IN]-() ON (r.since);
```

```cypher
MATCH (a:Actor)-[r:ACTED_IN]->(m:Movie)
WHERE r.since >= $year
RETURN a.name, m.title, r.since;
```

A relationship property index helps when a predicate on the relationship narrows down the candidate set substantially. If queries always look up a selective `Movie` node by ID first and only traverse a handful of adjacent relationships, a relationship index may not be the primary optimization point. Measure the execution plan and real data volumes.

## 3. Text Index: Searching Substrings and Suffixes in String Properties

Text indexes are designed for predicates on `STRING` values, specifically:

- `CONTAINS`: string contains a substring.
- `ENDS WITH`: string ends with a suffix.
- `STARTS WITH`: string starts with a prefix.

Create a text index for movie titles:

```cypher
CREATE TEXT INDEX movie_title_text IF NOT EXISTS
FOR (m:Movie) ON (m.title);
```

Substring search query:

```cypher
MATCH (m:Movie)
WHERE m.title CONTAINS $fragment
RETURN m.title;
```

Suffix search query:

```cypher
MATCH (m:Movie)
WHERE m.title ENDS WITH $suffix
RETURN m.title;
```

Text indexes can also satisfy certain equality, `IN`, and prefix predicates when the planner knows the compared property is a string. However, when both a range index and a text index exist on the same property, the range index is usually preferred for equality or `STARTS WITH`; the text index is preferred for `CONTAINS` and `ENDS WITH`.

A text index is not a ranked full-text search engine. If the requirement is keyword search over long content with tokenization, relevance scoring, or fuzzy word matching, look into **full-text indexes**. A full-text index belongs to search indexes and is invoked explicitly; it differs from a performance text index chosen automatically by the Cypher planner.

Do not create text indexes on every `String` property. If the application mainly performs exact or prefix lookups, a range index usually suffices. Only add a text index when real queries use `CONTAINS` or `ENDS WITH` and measurements show it is needed.

## 4. Point Index: Querying Spatial Data

Point indexes are built for properties with `POINT` values. They optimize spatial queries such as:

- Finding places within a radius around coordinates.
- Finding points inside a bounding box.
- Filtering by distance between a stored point and a query point.

Create an index for the coordinates of `Place` nodes:

```cypher
CREATE POINT INDEX place_location_point IF NOT EXISTS
FOR (p:Place) ON (p.location);
```

Assume the `location` property stores WGS-84 points. With this CRS, `longitude` is longitude, `latitude` is latitude, and distance is measured in meters:

```cypher
MATCH (p:Place)
WHERE point.distance(
    p.location,
    point({
        longitude: $longitude,
        latitude: $latitude
    })
) <= $radiusMeters
RETURN p.name, p.location;
```

Query within a bounding box:

```cypher
MATCH (p:Place)
WHERE point.withinBBox(
    p.location,
    point({longitude: $west, latitude: $south}),
    point({longitude: $east, latitude: $north})
)
RETURN p.name, p.location;
```

`point.withinBBox()` takes the lower-left corner and upper-right corner. If the query region crosses the 180th meridian, split the region into two boxes rather than assuming a single standard longitude box will cover that area accurately.

### Distinguishing Point Indexes and Range Indexes

A range index can support equality on some point values, but it does not replace a point index for distance and bounding-box queries. Do not use `<` or `>` comparisons to filter point coordinates. Use `point.distance()` or `point.withinBBox()` with proper spatial semantics.

A point index is a single-property index, not a composite index for arbitrarily combining multiple attributes. If a query filters by both place status and distance, the planner may combine access paths or apply one condition after locating points; inspect the execution plan.

## 5. Token Lookup Index: Finding by Label and Relationship Type

A token lookup index differs from the three property index types. It builds lookup paths from:

- A label to nodes carrying that label.
- A relationship type to relationships of that type.

For example, a query requesting all `Movie` nodes:

```cypher
MATCH (m:Movie)
RETURN m
LIMIT 20;
```

Or querying relationships by type:

```cypher
MATCH ()-[r:ACTED_IN]->()
RETURN r
LIMIT 20;
```

Token lookup indexes help Neo4j find nodes by the `Movie` label or relationships by the `ACTED_IN` type. They do **not** index properties such as `title`, `status`, `since`, or `location`.

Two token lookup indexes — one for node labels and one for relationship types — are created by default when a Neo4j database is created. Applications normally do not need to recreate them. If an index was dropped and needs restoration, the syntax is:

```cypher
CREATE LOOKUP INDEX node_label_lookup IF NOT EXISTS
FOR (n) ON EACH labels(n);

CREATE LOOKUP INDEX relationship_type_lookup IF NOT EXISTS
FOR ()-[r]-() ON EACH type(r);
```

Do not drop token lookup indexes to save space without understanding the impact. They support label/type queries as well as the population process of other indexes.

If a query has a selective property predicate like `m.id = $id`, a range index on `id` is usually far more useful than starting from token lookup and filtering properties afterward. The planner can choose the best access path.

## 6. Comparing the Four Performance Index Types

| Index type | Indexed data | Typical predicates | Example use case |
|---|---|---|---|
| Range | Properties on nodes or relationships | `=`, `IN`, `>`, `<`, `STARTS WITH`, `IS NOT NULL` | Find movies by status/year |
| Text | String properties | `CONTAINS`, `ENDS WITH`; also supports some equality/prefix | Find titles containing a character sequence |
| Point | `POINT` properties | `point.distance`, `point.withinBBox` | Find places near coordinates |
| Token lookup | Node labels or relationship types | `MATCH (n:Label)`, `MATCH ()-[r:TYPE]-()` | Start from a node label or relationship type |

Do not confuse the following:

- **Text indexes** optimize certain predicate-based string matches; **full-text indexes** serve keyword search and relevance.
- **Point indexes** serve spatial data; range indexes cannot substitute for distance/bounding-box queries.
- **Token lookup indexes** only handle labels/types; they cannot replace property indexes.
- **Constraints** enforce data rules such as uniqueness; standalone indexes primarily provide access paths. Some constraints have their own backing indexes.

## 7. Indexes and Constraints: Two Different Goals

If `Movie.id` must be unique, model that requirement with a uniqueness constraint:

```cypher
CREATE CONSTRAINT movie_id_unique IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.id IS UNIQUE;
```

A unique constraint both prevents two `Movie` nodes from sharing the same ID and includes a backing range index to support lookups. Do not create another duplicate range index on the same label/property just to look up by ID.

Regular indexes do not prevent duplicate data. If the application needs to guarantee uniqueness or existence, use constraints supported by your Neo4j version and edition instead of expecting a plain index to enforce it.

Before adding an index, verify whether a constraint has already created a backing index on the same schema. Redundant indexes increase write overhead, storage consumption, and maintenance time.

## 8. How Does the Planner Choose Indexes Automatically?

Performance indexes are selected automatically by the Cypher planner. The application usually only needs to write appropriate predicates and ensure the matching index is online and usable.

For example, an SDN repository can use derived queries or `@Query`:

```java
public interface MovieRepository
        extends Neo4jRepository<Movie, String> {

    @Query("""
        MATCH (m:Movie)
        WHERE m.status = $status
          AND m.releaseYear >= $fromYear
        RETURN m
        ORDER BY m.releaseYear
        """)
    List<Movie> findReleasedSince(
            String status,
            int fromYear);
}
```

Indexes are not selected by Java method names or repository annotations. The planner inspects the generated Cypher, labels, properties, predicate types, value types, statistics, and existing indexes.

In most cases, index hints are unnecessary. `USING INDEX` can force the planner to consider a specific access path, but should only be used after measuring execution plans and understanding why the automatic choice fell short. Hints can become counterproductive as data or statistics evolve.

## 9. Checking That Indexes Are Created and Ready

After creating an index, check its status:

```cypher
SHOW INDEXES
YIELD name, type, entityType, labelsOrTypes, properties,
      state, populationPercent, lastRead, readCount
RETURN name, type, entityType, labelsOrTypes, properties,
       state, populationPercent, lastRead, readCount
ORDER BY name;
```

Columns to watch:

- `type`: `RANGE`, `TEXT`, `POINT`, `LOOKUP`, or other types.
- `labelsOrTypes` and `properties`: the schema served by the index.
- `state`: current state.
- `populationPercent`: creation progress if still populating.
- `lastRead` and `readCount`: signals to help evaluate whether queries are using the index.

An index in the `POPULATING` state is not yet ready to serve queries. Wait until it is `ONLINE` before evaluating performance. If it is `FAILED`, inspect the population error and resolve it before expecting the planner to use the index.

You can filter by index type:

```cypher
SHOW RANGE INDEXES;
SHOW TEXT INDEXES;
SHOW POINT INDEXES;
SHOW LOOKUP INDEXES;
```

Do not drop an index just because `readCount` is low over a brief window. Consider the application's usage cycles, rare yet critical queries, and observation duration before concluding an index is unnecessary.

## 10. Using EXPLAIN and PROFILE to Verify

You cannot conclude an index helps solely from its existence. Inspect the execution plan of the real query.

`EXPLAIN` plans the query without executing it:

```cypher
EXPLAIN
MATCH (m:Movie)
WHERE m.status = $status
RETURN m;
```

`PROFILE` executes the query and adds actual metrics:

```cypher
PROFILE
MATCH (m:Movie)
WHERE m.status = $status
RETURN m;
```

When reading the plan, observe:

- Does the planner start with an appropriate index seek/scan?
- Is it scanning the entire label and filtering properties afterward?
- Do actual row counts diverge significantly from estimates?
- Are DB hits and intermediate row volumes reasonable?
- After finding starting points, does the traversal produce excessive rows?

Exact operator names can differ by version and query shape. The goal is to confirm the actual access path, row counts, and cost, not just look for a fixed operator name.

`PROFILE` actually executes the query. For write queries or queries with side effects, understand their impact before running; use `EXPLAIN` when you only want to view the plan without executing.

## 11. From Queries to Indexes: An Application Design Example

Suppose an application has these use cases:

| Use case | Cypher predicate/pattern | Index to consider |
|---|---|---|
| Find movie by ID | `m.id = $id` | Range or uniqueness constraint on `Movie.id` |
| Filter movies by status and year | `m.status = $status AND m.releaseYear >= $year` | Composite range if this is a frequent pattern |
| Search titles containing substring | `m.title CONTAINS $fragment` | Text |
| Find places within radius | `point.distance(p.location, $center) <= $radius` | Point |
| Fetch nodes by label | `MATCH (m:Movie)` | Default token lookup |
| Fetch relationships by type | `MATCH ()-[r:ACTED_IN]-()` | Default token lookup |

You do not need to create every index when initially designing entities. Start from high-frequency or latency-sensitive queries, measure on production-like data, and add indexes based on evidence.

### Decision Workflow

1. Write representative queries with exact labels, relationship types, and predicates.
2. Determine whether each predicate is equality/range/prefix, substring/suffix, spatial, or label/type.
3. Check existing indexes or constraints with `SHOW INDEXES`.
4. Create the appropriate index type if missing.
5. Wait until the index reaches the `ONLINE` state.
6. Run `EXPLAIN` to see which access path the planner expects to use.
7. Run `PROFILE` on representative data to compare DB hits, rows, and duration.
8. Monitor effects on write throughput, storage size, and other queries.

## 12. Managing Indexes in Spring Data Neo4j Projects

In SDN 6 and later, legacy Neo4j-OGM index annotations such as `@Index`, `@CompositeIndex`, and `@Required` were removed without direct replacements in entity mapping. SDN separates domain modeling from schema creation and recommends managing indexes/constraints via controlled database migrations.

This matters when running multiple application versions side by side. If every application startup automatically created or dropped schema objects from entity metadata, different versions could fight over database state. Migrations make schema changes versioned, reviewable, and deployable per environment.

An example Cypher migration might contain:

```cypher
CREATE RANGE INDEX movie_status_range IF NOT EXISTS
FOR (m:Movie) ON (m.status);

CREATE TEXT INDEX movie_title_text IF NOT EXISTS
FOR (m:Movie) ON (m.title);

CREATE POINT INDEX place_location_point IF NOT EXISTS
FOR (p:Place) ON (p.location);
```

Statements can be placed in your project's chosen Neo4j migration tool. Ensure migrations run on the right database, use an account with index-creation privileges, and are monitored until indexes become `ONLINE`.

SDN repositories do not need to know which migration created an index. Repositories declare queries via methods or `@Query`; the Neo4j planner uses the deployed schema.

### Compatibility with SDN 5.x

SDN 5.x, based on Neo4j-OGM, had index management mechanisms and annotations such as `@Index`/`@CompositeIndex`. Do not copy those instructions into SDN 6+ because the annotations were removed. When upgrading, inventory existing database indexes and convert them into explicit Cypher migrations.

## 13. Common Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Using a range index for `CONTAINS` without measuring | Substring queries may not use an optimal access path | Consider a text index |
| Using a text index for equality/prefix when range suffices | Redundant index, extra write overhead | Prefer range for most standard predicates |
| Treating a text index like full-text search | Lacks expected tokenization/relevance behavior | Use a full-text index for keyword search |
| Using a range index for distance/bounding box | Does not optimize spatial queries | Use a point index and spatial predicates |
| Expecting token lookup indexes to filter properties | Only looks up labels/types, not property values | Create range/text/point indexes on the right properties |
| Creating indexes on every field | Increases storage, write cost, and population time | Index only for identified queries |
| Creating a range index duplicating a constraint backing index | Redundant schema or conflict | Check `SHOW INDEXES` first |
| Creating a composite index without matching query patterns | Planner may not use it as intended | Design around real predicates and verify plans |
| Evaluating an index while still `POPULATING` | Queries do not yet benefit from the new index | Wait for the `ONLINE` state |
| Assuming an index always speeds up queries | May pick the wrong index or raise write overhead | Compare with `PROFILE` on representative data |
| Using Neo4j-OGM annotations in SDN 6+ | Fails to compile or fails to manage schema as expected | Use Cypher migrations |

## 14. Index Selection Checklist

1. Does the query search by label/type or by property?
2. If by property, is the predicate equality, range, prefix, substring, or suffix?
3. Is the property of type `POINT` and does the query use distance/bounding box?
4. Does the query filter multiple properties together frequently enough to warrant a composite range index?
5. Does a corresponding uniqueness constraint or backing index already exist?
6. Does the index match the exact label/relationship type and properties?
7. Is the index in the `ONLINE` state?
8. Do `EXPLAIN`/`PROFILE` show the planner choosing an appropriate access path?
9. Does the index improve the query without excessively increasing write/storage cost?
10. Is the index managed via migrations appropriate for your SDN and Neo4j versions?

## 15. Self-Check

1. Which property predicates are range indexes suited for?
2. When should you add a text index to a string property?
3. How does a text index differ from a full-text index in purpose and usage?
4. What two common spatial query shapes does a point index optimize?
5. How do token lookup indexes index labels and relationship types?
6. Why doesn't a token lookup index replace a range index on an `id` property?
7. How should a composite range index be designed regarding property order and query patterns?
8. How does a uniqueness constraint differ from a plain index?
9. Why should you wait until an index is `ONLINE` before measuring performance?
10. How does `EXPLAIN` differ from `PROFILE`?
11. Why does SDN 6+ recommend managing indexes via migrations instead of Neo4j-OGM annotations?

By tying each index to specific predicates and query shapes, learners can design appropriate access paths for nodes, relationships, and spatial data; verify Cypher planner choices; and manage versioned schemas in Spring Data Neo4j applications.

## References

- [Neo4j Cypher Manual — Performance indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/)
- [Neo4j Cypher Manual — Create indexes](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/create-indexes/)
- [Neo4j Cypher Manual — The impact of indexes on query performance](https://neo4j.com/docs/cypher-manual/current/indexes/performance-indexes/using-indexes/)
- [Neo4j Cypher Manual — Spatial values and indexes](https://neo4j.com/docs/cypher-manual/current/values-and-types/spatial/)
- [Spring Data Neo4j 6.0 — Automatic creation of constraints and indexes](https://docs.spring.io/spring-data/neo4j/docs/6.0.x/reference/html/)
- [Spring Data Neo4j 6.1 — Schema migration recommendation](https://docs.spring.io/spring-data/neo4j/docs/6.1.2/reference/html/)
