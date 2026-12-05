# WITH, Variable Scope, and Multi-Stage Queries

In Cypher, a graph query often does more than match nodes and return them immediately. You may need to filter data, compute counts, sort, keep a subset of results, and then continue traversing relationships to fetch additional information. `WITH` lets you split a query into such stages.

`WITH` takes the result rows from the preceding part, selects which variables or expressions to carry forward, and can rename, compute, group, and filter them. At the same time, it creates a variable scope boundary: only variables passed through `WITH` remain available in the subsequent part. Mastering these two roles makes multi-step Cypher easier to read and prevents variable reference errors.

## 1. `WITH` Acts as a Pipeline Step

Picture Cypher processing results as a stream of rows. Each row contains the currently bound variables, such as node `p`, node `m`, or a numeric value. `WITH` builds a new intermediate set of rows from that stream.

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH p, m
WHERE m.released >= 2020
RETURN p.name AS actor, m.title AS movie
ORDER BY actor, movie
```

The query executes in order:

1. `MATCH` finds person-and-movie pairs connected by an `ACTED_IN` relationship.
2. `WITH p, m` passes both nodes to the next stage.
3. `WHERE` attached to `WITH` filters the rows by release year.
4. `RETURN` selects the values to return; `ORDER BY` sorts the final result.

`WITH` does not save temporary data to the database, nor does it start a new transaction. It organizes the logical processing flow within a single Cypher statement. When executed through Spring Data Neo4j, transaction boundaries are still managed by your application and Spring transaction configuration.

A `WITH` clause can forward nodes, relationships, scalars, lists, maps, or computed expressions. You can also assign aliases with `AS`:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH p.name AS actorName, m.released AS releaseYear
WHERE releaseYear >= 2020
RETURN actorName, releaseYear
```

After `WITH`, the rest of the query works with `actorName` and `releaseYear`. The variables `p` and `m` are no longer in scope because they were not passed forward.

## 2. Variable Scope: Which Variables Survive After `WITH`?

The most important rule is: a variable remains available after `WITH` only if it appears in the `WITH` expression list, including under a new alias.

Valid example:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH p AS actor, m.title AS movieTitle
MATCH (actor)-[:ACTED_IN]->(nextMovie:Movie)
RETURN actor.name AS actorName, movieTitle, nextMovie.title AS nextTitle
```

`p` is forwarded under the name `actor`, and the movie title is forwarded under `movieTitle`. Therefore, the next stage can use `actor` and `movieTitle`; it cannot use the old names `p` or `m`.

Variable scope error example:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH p.name AS actorName
MATCH (p)-[:ACTED_IN]->(otherMovie:Movie)
RETURN actorName, otherMovie.title
```

The snippet above is invalid because `p` was dropped from scope at `WITH`. If the next stage needs the person node, forward that node as well:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH p AS actor, p.name AS actorName
MATCH (actor)-[:ACTED_IN]->(otherMovie:Movie)
RETURN actorName, otherMovie.title
```

`WITH *` forwards all variables currently in scope:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH *
WHERE m.released >= 2020
RETURN p.name, m.title
```

This is convenient when you just want to add a filtering step without rewriting the variable list. However, it can retain more variables than necessary and make query scope harder to follow. In multi-stage queries, explicitly list only the variables actually needed in the next step.

When renaming with `AS`, use the new alias in subsequent parts. For example, `WITH p AS actor` means the next stage references `actor`, not `p`.

## 3. Filtering, Sorting, and Limiting Results Between Stages

`WITH` can be combined with `WHERE`, `ORDER BY`, `SKIP`, and `LIMIT`. This lets you control how many rows flow into the next part of the query.

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH p, count(DISTINCT m) AS movieCount
WHERE movieCount >= $minMovies
ORDER BY movieCount DESC, p.name
LIMIT 10
MATCH (p)-[:ACTED_IN]->(m:Movie)
RETURN p.name AS actor, movieCount, collect(DISTINCT m.title) AS movies
ORDER BY movieCount DESC, actor
```

In the first stage, the query counts the distinct movies for each person. `WHERE` keeps people whose movie count meets the threshold; `ORDER BY` sorts by movie count and name; `LIMIT 10` passes at most ten people to the next stage. Then the query matches the movies of those selected people again and collects their titles into a list.

The order of steps changes the query's meaning. `LIMIT 10` above limits to ten people after grouping, before fetching their movie lists. Placing `LIMIT` after the second `MATCH` could limit to ten movie rows instead of ten people. When reading or editing a query, identify what kind of rows each `LIMIT` applies to.

You can use `SKIP` and `LIMIT` to paginate a stage:

```cypher
MATCH (m:Movie)
WITH m
ORDER BY m.released DESC, m.title
SKIP $offset
LIMIT $pageSize
RETURN m.title AS title, m.released AS released
```

Always use `ORDER BY` with stable criteria before paginating. Without deterministic ordering, the rows on each page can shift between executions. In an application, pass `offset` and `pageSize` as parameters, and validate page size limits in the service layer.

## 4. Grouping and Aggregating with `WITH`

An important use of `WITH` is grouping rows and computing aggregate values. When an aggregate function such as `count()`, `collect()`, `sum()`, `avg()`, `min()`, or `max()` is present, the non-aggregate expressions in the same `WITH` become the grouping keys.

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH p, count(DISTINCT m) AS movieCount
RETURN p.name AS actor, movieCount
ORDER BY movieCount DESC
```

Here `p` is the grouping key, so each person produces one row with their distinct movie count. `count(DISTINCT m)` counts unique movie nodes; use `count(m)` if you want to count rows containing `m`, even when a node may appear across multiple rows.

Common aggregate functions:

| Function | Meaning |
| --- | --- |
| `count(x)` | Counts non-`null` values; `count(*)` counts rows |
| `collect(x)` | Gathers values into a list; `null` values are ignored |
| `sum(x)` | Computes the sum |
| `avg(x)` | Computes the average |
| `min(x)`, `max(x)` | Returns the minimum or maximum value |

For example, to get each person's list of movies:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH p, collect(DISTINCT m.title) AS movieTitles
RETURN p.name AS actor, movieTitles
```

If the order of elements inside the list matters, sort the rows before collecting:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH p, m
ORDER BY m.released DESC, m.title
WITH p, collect(m.title) AS newestFirst
RETURN p.name AS actor, newestFirst
```

Do not rely on arbitrary input row ordering to assume the list order. Place `ORDER BY` in the stage immediately preceding `collect()` to make the intended order explicit.

## 5. Building Multi-Stage Queries

A multi-stage query typically follows this structure:

```cypher
MATCH ...
WITH ...
WHERE ...
MATCH ...
WITH ...
RETURN ...
```

Each `WITH` should have a specific purpose: reducing row count, computing metrics, renaming variables, deduplicating, or preparing data for the next step. The following example finds actors who have appeared in at least a given number of movies, then returns the movie count and list of titles:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH p, count(DISTINCT m) AS movieCount
WHERE movieCount >= $minMovies
MATCH (p)-[:ACTED_IN]->(m:Movie)
WITH p, movieCount, collect(DISTINCT m.title) AS movieTitles
RETURN p.name AS actorName, movieCount, movieTitles
ORDER BY movieCount DESC, actorName
```

This query has three clear stages:

1. Find people and movies, then group by person to compute `movieCount`.
2. Filter by `$minMovies`, then use the forwarded node `p` to find that person's movies.
3. Collect movie titles and return one row per person.

Notice that both `p` and `movieCount` must be carried through the second stage. In the next `WITH`, both are kept again because the final output still needs the person node and the movie count. If `p` is omitted from the `WITH` list, the subsequent `MATCH` cannot use it.

## 6. Using Multi-Stage Queries in Spring Data Neo4j

Multi-stage Cypher can be placed in a repository `@Query` when the query is stable and tied to a specific business operation. When the output consists of statistics or DTOs rather than entities, `Neo4jClient` provides explicit mapping for the returned columns.

Example using `Neo4jClient` with a DTO:

```java
public record ActorSummary(
    String actorName,
    long movieCount,
    List<String> movieTitles
) {}
```

```java
public Collection<ActorSummary> findActors(long minMovies) {
    return neo4jClient.query("""
            MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
            WITH p, count(DISTINCT m) AS movieCount
            WHERE movieCount >= $minMovies
            MATCH (p)-[:ACTED_IN]->(m:Movie)
            WITH p, movieCount, collect(DISTINCT m.title) AS movieTitles
            RETURN p.name AS actorName, movieCount, movieTitles
            ORDER BY movieCount DESC, actorName
            """)
        .bind(minMovies).to("minMovies")
        .fetchAs(ActorSummary.class)
        .mappedBy((typeSystem, record) -> new ActorSummary(
            record.get("actorName").asString(),
            record.get("movieCount").asLong(),
            record.get("movieTitles").asList(Value::asString)
        ))
        .all();
}
```

The aliases in `RETURN` (`actorName`, `movieCount`, `movieTitles`) are the column names the mapper reads. The `$minMovies` parameter is bound separately rather than concatenated into the Cypher string. This example assumes `Neo4jClient` is injected and uses the Neo4j Java Driver with its `Value` type. Depending on your Spring Data Neo4j version, check the actual mapping API of the dependency in your project.

If a query returns node entities, consider using `@Query` on a repository so SDN maps the results using entity metadata. If returning a projection or DTO, ensure the returned aliases and data types match the projection structure or mapper. Avoid returning entire nodes and relationships when the API only needs a few aggregated fields.

`WITH` does not split a Cypher statement into multiple transactions. The entire query still runs inside the statement's transaction. When calling from a service annotated with `@Transactional`, configure and use the Spring Data Neo4j transaction manager consistently across repositories, templates, and clients.

## 7. Common Errors and How to Fix Them

| Symptom | Common cause | How to fix |
| --- | --- | --- |
| `Variable ... not defined` after `WITH` | The needed variable was not forwarded | Add the variable to the `WITH` list, or use the new alias |
| Fewer rows than expected | `WHERE`, `DISTINCT`, or `LIMIT` was placed before expanding data | Inspect row counts after each stage and verify the processing order |
| Inflated counts | A node appears across multiple paths or relationships | Use `count(DISTINCT node)` when business logic counts unique nodes |
| List contains duplicate elements | Multiple rows carrying the same value were passed into `collect()` | Use `collect(DISTINCT expression)` when deduplication is needed |
| Paginated results skip or repeat rows | Pagination lacks deterministic ordering | Add `ORDER BY` with deterministic criteria before `SKIP` and `LIMIT` |
| Query carries too much intermediate data | Using `WITH *` or carrying unused variables | Forward only the variables and values needed for the next stage |

For complex queries, temporarily end each stage with a `RETURN` to inspect intermediate results in Neo4j Browser or your query tool. Once the logic is verified, switch it back to `WITH` to continue the pipeline. You can use `EXPLAIN` to view the execution plan or `PROFILE` to measure the actual row counts and work performed by each operator. `WITH` expresses processing flow; by itself, it does not guarantee a faster query.

## 8. Principles for Writing Maintainable `WITH` Clauses

- Forward only the variables needed in the next step; avoid carrying the entire scope with `WITH *` in long queries.
- Use clear aliases for computed expressions, such as `movieCount`, `totalRevenue`, or `averageScore`.
- Place `WHERE` right after the stage that produces the filtered values to clarify which condition applies.
- Place `ORDER BY` before `SKIP` and `LIMIT` when paginating or selecting top-N rows.
- Use `DISTINCT` according to the actual data semantics; distinguish row counts from unique node counts.
- Reduce row counts early when possible, but do not push conditions across a stage if doing so alters grouping semantics or results.
- Use Cypher parameters for input data and keep result aliases consistent with mappings in the Spring Data Neo4j layer.

By controlling variable scope and row flow through `WITH`, you can chain multiple `MATCH`, filtering, and aggregation steps into one readable Cypher query. This is especially useful in Spring Data Neo4j when returning entities, projections, or DTOs from a graph with many nodes and relationships.
