# COUNT, COLLECT, DISTINCT, and Result Aggregation

When querying a Neo4j graph, the initial result often consists of many rows: each row corresponds to a node, a relationship, or a path matching the `MATCH` pattern. In many business scenarios, the application does not need all of those individual rows, but rather a count, a list, or grouped summary statistics. Cypher provides aggregate functions such as `count()`, `collect()`, `sum()`, `avg()`, `min()`, and `max()` to accomplish this.

This lesson is part of the **SPRING_DATA_NEO4J** module and focuses on aggregating graph data before returning results to the Java application. The examples use a movie–actor model: `Person` nodes, `Movie` nodes, and the directed relationship `(:Person)-[:ACTED_IN]->(:Movie)`. The `ACTED_IN` relationship can include a `roles` property describing the roles played. This is the foundation for understanding how to count actors, build movie lists, and generate per-group statistics.

## 1. From MATCH Rows to Aggregated Results

Consider a query finding people who acted in movies:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN p.name AS actor, m.title AS movie;
```

Each person–movie pair matching `MATCH` produces a result row. If an actor appears in three movies, that person's name appears on three rows. Aggregation lets you collapse these rows into a count or a list.

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN p.name AS actor,
       count(m) AS movieCount,
       collect(m.title) AS movies
ORDER BY actor;
```

The output has one row per `actor` value, along with the movie count and a list of titles. The key principle is that Cypher groups data by the expressions that are not wrapped in an aggregate function. In this example, `p.name` is the grouping expression; `count(m)` and `collect(m.title)` are evaluated separately for each group.

## 2. COUNT: Counting Rows and Counting Values

`count()` returns a count. Distinguish between its two common usages:

- `count(*)` counts the number of input rows, even if an expression in the row evaluates to `null`.
- `count(expression)` counts the number of rows where the expression evaluates to a non-`null` value.

For example, counting acting relationships in the graph:

```cypher
MATCH (p:Person)-[credit:ACTED_IN]->(m:Movie)
RETURN count(*) AS actingCredits,
       count(credit) AS relationshipCount,
       count(p) AS matchedPeople;
```

With this `MATCH` pattern, `p`, `credit`, and `m` must all exist, so the three counts are equal. Even so, `count(*)` and `count(expression)` have distinct meanings when a query uses `OPTIONAL MATCH` or when an expression can be `null`.

### 2.1. Counting Unique Nodes

A node can appear on multiple rows if it participates in multiple relationships or multiple paths. If the goal is to count distinct people, use `DISTINCT` inside `count()`:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(:Movie)
RETURN count(p) AS actingRows,
       count(DISTINCT p) AS uniqueActors;
```

`actingRows` counts the matching rows, whereas `uniqueActors` counts distinct `Person` nodes. Count nodes when the business question asks for the number of entities. `count(DISTINCT p.name)` counts distinct name values; that can differ from the node count if the data allows two people with the same name.

### 2.2. Counting per Group

To find how many actors each movie has, place the movie property outside the aggregate function and put the count inside:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN m.title AS movie,
       count(DISTINCT p) AS actorCount
ORDER BY actorCount DESC, movie;
```

Each `m.title` value forms a group. `count(DISTINCT p)` counts the unique actor nodes within that group. `ORDER BY` sorts movies by actor count descending; `movie` acts as a tie-breaker so the order stays stable when actor counts are equal.

You can group by multiple expressions. For example, if you need statistics by release year and title:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN m.released AS released,
       m.title AS movie,
       count(DISTINCT p) AS actorCount
ORDER BY released, movie;
```

Each combination of `released` and `movie` forms a group. Any expression appearing in `RETURN` outside an aggregate function participates in defining the grouping key. Therefore, adding `p.name` to `RETURN` creates finer-grained groups—typically one group per person per movie.

### 2.3. COUNT Combined with OPTIONAL MATCH

`OPTIONAL MATCH` preserves a matched node even when no matching relationship exists; unmatched variables are bound to `null`. This directly affects counting.

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:ACTED_IN]->(m:Movie)
RETURN p.name AS person,
       count(*) AS rowsAfterOptionalMatch,
       count(m) AS movieCount
ORDER BY person;
```

For a person with no movies, `OPTIONAL MATCH` still emits one row for that person, in which `m` is `null`. Thus `count(*)` is `1`, while `count(m)` is `0`. When counting related movies, `count(m)` usually reflects the business meaning accurately.

## 3. COLLECT: Gathering Values into a List

`collect(expression)` gathers non-`null` values within a group into a list. For example, listing each actor's movies:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN p.name AS actor,
       collect(m.title) AS movies
ORDER BY actor;
```

If the same title appears multiple times in a group, the list can contain duplicate values. Use `collect(DISTINCT expression)` when you need a list of unique values:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN p.name AS actor,
       collect(DISTINCT m.title) AS movies
ORDER BY actor;
```

`collect()` can also gather nodes, properties, or maps. Collecting maps is useful when the application needs to return a list of compact data structures:

```cypher
MATCH (p:Person)-[credit:ACTED_IN]->(m:Movie)
RETURN p.name AS actor,
       collect({
           title: m.title,
           released: m.released,
           roles: credit.roles
       }) AS filmography
ORDER BY actor;
```

Each element in `filmography` is a map with keys `title`, `released`, and `roles`. This keeps role details paired with the corresponding movie. If you only collect `m.title`, data from the `ACTED_IN` relationship is absent from the returned list.

### 3.1. COLLECT and null Values

`collect()` ignores `null` values. Combined with `OPTIONAL MATCH`, this allows returning an empty list for people who have not acted in any movie yet:

```cypher
MATCH (p:Person)
OPTIONAL MATCH (p)-[:ACTED_IN]->(m:Movie)
RETURN p.name AS person,
       count(m) AS movieCount,
       collect(m.title) AS movies
ORDER BY person;
```

When there are no matching movies, `count(m)` returns `0` and `collect(m.title)` returns an empty list `[]`, because `m.title` evaluates to `null` and is ignored. This is often a convenient output shape for the service or API layer since every person still appears in the result.

### 3.2. Controlling Order Inside a List

Do not assume that the element order produced by `collect()` matches your desired business order. If the list needs a specific order, sort the input rows immediately before the aggregation step:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH p, m
ORDER BY m.released, m.title
RETURN p.name AS actor,
       collect(m.title) AS moviesByRelease;
```

`WITH` passes the matched rows to the next step; `ORDER BY` sorts those rows before `collect()` gathers them into a list. If element order has no business meaning, avoid adding a sort step because it can increase query cost.

## 4. DISTINCT: Removing Duplicate Results

`DISTINCT` is not a standalone aggregate function. It is a keyword instructing Cypher to keep only unique values or unique combinations of values at the point where it is applied. There are three common usages.

### 4.1. DISTINCT in RETURN

```cypher
MATCH (p:Person)-[:ACTED_IN]->(:Movie)
RETURN DISTINCT p.name AS actor
ORDER BY actor;
```

The query returns unique actor names, even if a person acted in multiple movies. If you need a list of unique nodes instead of unique names, return `p`:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(:Movie)
RETURN DISTINCT p AS actor;
```

These two queries are not identical in meaning. `DISTINCT p.name` collapses nodes sharing the same name into one value; `DISTINCT p` distinguishes nodes by node identity.

### 4.2. DISTINCT Inside COUNT and COLLECT

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN count(DISTINCT p) AS actorCount,
       collect(DISTINCT m.title) AS movieTitles;
```

Here `count(DISTINCT p)` counts unique person nodes and `collect(DISTINCT m.title)` builds a list of unique titles. Each expression applies uniqueness to the inputs of its own aggregation.

### 4.3. DISTINCT in WITH

`WITH DISTINCT` eliminates duplicate rows before passing data to the next step:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(:Movie)
WITH DISTINCT p
RETURN count(p) AS actorCount;
```

For the simple goal of counting people, the result matches `count(DISTINCT p)`. Use `WITH DISTINCT` when you need to continue processing the deduplicated set of nodes in later steps, such as traversing another relationship pattern or computing multiple statistics over the same dataset.

## 5. Common Aggregate Functions

Besides `count()` and `collect()`, Cypher provides numeric and comparison aggregate functions. These functions generally ignore `null` values when evaluating expressions.

| Function | Purpose | Example |
|---|---|---|
| `count(expr)` | Counts non-`null` values | `count(m)` |
| `collect(expr)` | Gathers values into a list | `collect(m.title)` |
| `sum(expr)` | Sums numeric values | `sum(m.released)` |
| `avg(expr)` | Averages numeric values | `avg(m.released)` |
| `min(expr)` | Finds the minimum value | `min(m.released)` |
| `max(expr)` | Finds the maximum value | `max(m.released)` |

Example computing the release-year range and average year of movies with actors:

```cypher
MATCH (:Person)-[:ACTED_IN]->(m:Movie)
RETURN count(DISTINCT m) AS movieCount,
       min(m.released) AS firstRelease,
       max(m.released) AS latestRelease,
       avg(m.released) AS averageReleaseYear;
```

These aggregate functions compute over the rows produced by `MATCH`. Since a movie can appear on multiple rows if it has multiple actors, the example uses `count(DISTINCT m)` to count unique movie nodes. `min` and `max` on `m.released` are unaffected by a year appearing multiple times, whereas `avg` can be skewed if a movie appears repeatedly. If you want the average per unique movie, deduplicate movies before computing:

```cypher
MATCH (:Person)-[:ACTED_IN]->(m:Movie)
WITH DISTINCT m
RETURN count(m) AS movieCount,
       avg(m.released) AS averageReleaseYear;
```

## 6. Using WITH to Split Aggregation Steps

`WITH` passes selected variables and expressions to the next part of the query. It is particularly helpful when filtering on aggregated results, changing grouping granularity, or computing multiple sequential steps.

For example, finding movies with at least two actors:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH m, count(DISTINCT p) AS actorCount
WHERE actorCount >= 2
RETURN m.title AS movie, actorCount
ORDER BY actorCount DESC, movie;
```

Processing sequence:

1. `MATCH` produces person–movie rows.
2. `WITH` groups by `m` and computes the unique actor count per movie.
3. `WHERE` after `WITH` filters groups based on `actorCount`.
4. `RETURN` formats the final output.

A `WHERE` clause after `MATCH` filters input rows before aggregation; a `WHERE` clause after `WITH` can filter groups based on the computed aggregate values. Keep this distinction in mind when writing statistical queries.

You can change grouping levels across multiple steps. For example, first collect movies per actor, then return the count of movies in the list:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WITH p, collect(DISTINCT m.title) AS movies
RETURN p.name AS actor,
       movies,
       size(movies) AS movieCount
ORDER BY movieCount DESC, actor;
```

At the `WITH` step, each person has a list of movie titles. `size(movies)` computes the number of elements in the collected list. In this example, `movieCount` equals the number of unique movie titles because `collect(DISTINCT m.title)` already removed duplicate titles.

## 7. Common Mistakes When Aggregating

**Counting rows instead of counting entities.** A person appears on multiple rows when acting in multiple movies. If the requirement asks for the number of people, use `count(DISTINCT p)` instead of `count(*)`.

**Confusing unique names with unique nodes.** `count(DISTINCT p.name)` counts name values; `count(DISTINCT p)` counts nodes. Choose the expression matching how entities are defined in your domain.

**Forgetting the effect of OPTIONAL MATCH.** A node without relationships still produces a row where the relationship or target node variable is `null`. `count(*)` counts that row, whereas `count(m)` ignores `null`.

**Leaving duplicate elements in lists.** `collect(m.title)` gathers every non-`null` value; add `DISTINCT` if the list requires unique values. Also decide whether deduplication should be by node or by property.

**Putting too many expressions in RETURN.** Every non-aggregated expression participates in grouping. Adding an extra property can split one group into multiple smaller groups, changing the counts.

**Assuming lists are always ordered.** Sort the input before `collect()` if ordering is a business requirement.

**Multiplying row counts when matching multiple relationship branches.** If you match multiple independent relationships from one node at the same time, combined rows can multiply. Counts and lists can end up with duplicates. Review the query pattern, apply `DISTINCT` in the right place, or separate steps with `WITH` so each aggregation receives the exact row set it needs.

## 8. Practice Exercises

Use the `Person`, `Movie`, and `ACTED_IN` graph to complete the following tasks:

1. Count the total number of `ACTED_IN` relationships in the graph.
2. Count the number of unique actors and compare it with the number of rows matched by the `MATCH` pattern.
3. For each movie, return the title and the number of unique actors; sort by actor count descending.
4. For each actor, build a deduplicated list of movie titles using `collect(DISTINCT ...)`.
5. Use `OPTIONAL MATCH` to include people who have not acted in any movie; check the difference between `count(*)` and `count(m)`.
6. Build a list of maps containing movie title, release year, and `roles` for each actor.
7. Use `WITH` to find actors who have appeared in two or more movies.
8. Compute the average release year of unique movies and explain why movie nodes must be deduplicated before computing.

Once finished, you should be able to explain which group a query aggregates by, which expression governs uniqueness, and how `null` affects the output. This is an essential skill when building repositories or `@Query` queries in Spring Data Neo4j: returned results must accurately reflect the entity counts and data structures required by the business logic.
