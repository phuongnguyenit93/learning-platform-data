# MATCH, WHERE, RETURN, and Named Parameters

Cypher is Neo4j's graph query language. In a basic read query, `MATCH` describes the node and relationship pattern to find, `WHERE` filters the results by condition, and `RETURN` specifies the data to return. When an application passes dynamic values, **named parameters** like `$personName` separate input data from the Cypher statement.

This group of clauses is used regularly when writing queries for Neo4j, including queries in `@Query` in Spring Data Neo4j. This lesson uses a person-and-movie example to explain how to combine clauses, read results, and pass parameters safely.

## 1. Graph Model Used in the Examples

Suppose the database has two node types: `Person` and `Movie`. A person can act in multiple movies, represented by the directed relationship `ACTED_IN`:

```text
(Person)-[:ACTED_IN]->(Movie)
```

You can create a sample pair of records with Cypher:

```cypher
CREATE (:Person {name: 'An', age: 28})
       -[:ACTED_IN]->
       (:Movie {title: 'Summer', released: 2024})
```

In the expression above:

- `Person` and `Movie` are node labels.
- `name`, `age`, `title`, and `released` are properties.
- `ACTED_IN` is the relationship type; the arrow indicates the direction from person to movie.

Subsequent queries assume the graph has nodes and relationships following this model. Running `CREATE` multiple times will create additional duplicate data in Neo4j; in real environments, you should use controlled test data.

## 2. MATCH: Finding Patterns in the Graph

`MATCH` describes a pattern that Neo4j needs to find in the graph. A pattern can consist of a single node, a single relationship, or a path spanning multiple nodes.

### Matching a Single Node Type

```cypher
MATCH (p:Person)
RETURN p
```

`(p:Person)` asks Neo4j to find nodes carrying the `Person` label. `p` is the variable bound to each matched node. Each matching node produces a result row for the next part of the query.

You can omit the label if you want to match any node:

```cypher
MATCH (n)
RETURN n
```

In applications, you should specify labels whenever possible so patterns remain readable and help the database narrow the search scope.

### Matching Nodes by Relationship

```cypher
MATCH (p:Person)-[r:ACTED_IN]->(m:Movie)
RETURN p, r, m
```

The pattern above finds paths consisting of a `Person` node, an `ACTED_IN` relationship, and a `Movie` node. The three variables `p`, `r`, and `m` represent the person, the relationship, and the movie, respectively.

Some common ways to write relationship direction:

```cypher
// Relationship going from Person to Movie
MATCH (p:Person)-[r:ACTED_IN]->(m:Movie)
RETURN p, r, m

// Relationship going from Movie to Person
MATCH (m:Movie)<-[r:ACTED_IN]-(p:Person)
RETURN p, r, m

// Without specifying direction
MATCH (a)-[r:ACTED_IN]-(b)
RETURN a, r, b
```

When a relationship has an explicit type and direction, the pattern expresses the exact structure to look for. The relationship variable can be omitted if you do not need to read the relationship or its properties, for example `MATCH (p:Person)-[:ACTED_IN]->(m:Movie)`.

### Using Properties in a Pattern

Simple property conditions can be placed directly inside the pattern:

```cypher
MATCH (p:Person {name: 'An'})
RETURN p
```

The expression `{name: 'An'}` requires the node to have a `name` property equal to the string `An`. When the value comes from the application, use a parameter instead of a literal:

```cypher
MATCH (p:Person {name: $personName})
RETURN p
```

`$personName` is a named parameter. A later section explains how to pass this value from Java.

## 3. WHERE: Filtering Matched Results

`WHERE` applies logical conditions to the pattern matched by `MATCH`. It is usually placed immediately after `MATCH` and before `RETURN`:

```cypher
MATCH (p:Person)
WHERE p.age >= 18
RETURN p
```

The query returns people whose `age` is greater than or equal to 18. `p.age` is the `age` property of the node bound to the variable `p`.

### Comparison and Logical Operators

Basic operators you can use in conditions:

| Category | Operator | Meaning |
|---|---|---|
| Comparison | `=`, `<>` | Equal, not equal |
| Comparison | `<`, `<=`, `>`, `>=` | Less than, less than or equal, greater than, greater than or equal |
| Logical | `AND` | All conditions are true |
| Logical | `OR` | At least one condition is true |
| Logical | `NOT` | Negates a condition |
| Collection | `IN` | Value belongs to a list |

Example combining multiple conditions:

```cypher
MATCH (p:Person)
WHERE p.age >= 18 AND p.age < 30
RETURN p.name AS name, p.age AS age
```

Example using `OR` and `IN`:

```cypher
MATCH (m:Movie)
WHERE m.released = 2023 OR m.released = 2024
RETURN m.title AS title, m.released AS year

MATCH (m:Movie)
WHERE m.released IN [2022, 2023, 2024]
RETURN m.title AS title
```

When combining `AND` and `OR`, use parentheses to make the intended precedence explicit and prevent misunderstandings.

### Checking for Missing or Null Properties

Cypher uses `IS NULL` and `IS NOT NULL` to check whether a property has no value or has a value:

```cypher
MATCH (p:Person)
WHERE p.email IS NOT NULL
RETURN p.name AS name, p.email AS email
```

If a property does not exist on a node, the expression reading that property evaluates to `null`. Therefore, comparing directly with `null` using `= null` is not the right check; use `IS NULL` or `IS NOT NULL`.

### Conditions on Nodes and Relationships

`WHERE` can filter properties of both nodes and relationships:

```cypher
MATCH (p:Person)-[r:ACTED_IN]->(m:Movie)
WHERE p.age >= 18 AND r.role = 'Mai'
RETURN p.name AS actor, m.title AS movie
```

In this pattern, `r` is the relationship variable, so `r.role` can be read. The `WHERE` condition is applied to each matched pattern before building the returned output.

## 4. RETURN: Selecting Output Data

`RETURN` specifies which expressions are sent back to the application. You can return nodes, relationships, individual properties, or aliased expressions.

### Returning Nodes or Multiple Components

```cypher
MATCH (p:Person)
RETURN p
```

The query returns the `Person` node along with its properties. If you only need a few fields, you can select specific properties:

```cypher
MATCH (p:Person)
RETURN p.name, p.age
```

To return the person, the relationship, and the movie:

```cypher
MATCH (p:Person)-[r:ACTED_IN]->(m:Movie)
RETURN p, r, m
```

### Defining Aliases with AS

`AS` assigns a readable name to a result column:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN p.name AS actorName, m.title AS movieTitle
```

The result consists of two columns, `actorName` and `movieTitle`. Aliases are useful when returning data as projections, maps, or DTOs to the service layer.

### Removing Duplicate Rows with DISTINCT

A node can appear in multiple matching patterns. If you only want each value to appear once, use `DISTINCT`:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN DISTINCT p.name AS actorName
```

`DISTINCT` applies to the combination of returned expressions. If multiple columns are returned, two rows are only considered duplicates when all corresponding column values match.

### Sorting and Limiting Results

In read queries, `ORDER BY` and `LIMIT` are commonly used after `RETURN` to sort and cap the number of rows:

```cypher
MATCH (m:Movie)
RETURN m.title AS title, m.released AS year
ORDER BY year DESC
LIMIT 10
```

The query returns at most 10 movies with the most recent release years. You can use `ASC` for ascending order or `DESC` for descending order. Without `ORDER BY`, you should not assume any ordering of result rows.

## 5. Named Parameters in Cypher

A named parameter is a placeholder written with a leading `$` before the name, such as `$personName`, `$minAge`, or `$fromYear`. At execution time, the application passes a separate value for each parameter.

```cypher
MATCH (p:Person)
WHERE p.name = $personName AND p.age >= $minAge
RETURN p.name AS name, p.age AS age
```

The query does not hardcode specific name or age values. The application can rerun the same query with different parameter sets.

### Passing Parameters from the Neo4j Java Driver

When using the Neo4j Java Driver directly, pass parameters as a map alongside the Cypher query:

```java
try (Session session = driver.session()) {
    var result = session.run(
        "MATCH (p:Person) " +
        "WHERE p.name = $personName AND p.age >= $minAge " +
        "RETURN p.name AS name, p.age AS age",
        Map.of("personName", personName, "minAge", minAge)
    );

    var people = result.list(record -> Map.of(
        "name", record.get("name").asString(),
        "age", record.get("age").asInt()
    ));
}
```

`driver` is a configured `org.neo4j.driver.Driver` instance. The map keys must match the parameter names in Cypher without the `$` sign. The driver binds the values from the map to the corresponding placeholders. `try-with-resources` ensures the session is closed after reading the results.

### Passing Parameters from Spring Data Neo4j

With Spring Data Neo4j, repository method parameters can be referenced in `@Query` by their `$`-prefixed names. Use `@Param` to explicitly declare the binding between the Java parameter and the Cypher parameter name:

```java
public interface PersonRepository extends Neo4jRepository<Person, Long> {

    @Query("MATCH (p:Person) " +
           "WHERE p.name = $personName AND p.age >= $minAge " +
           "RETURN p")
    List<Person> findAdultsByName(
        @Param("personName") String personName,
        @Param("minAge") int minAge
    );
}
```

When calling `findAdultsByName("An", 18)`, Spring Data Neo4j binds `personName` to `$personName` and `minAge` to `$minAge`, then executes the query and maps the returned nodes into `Person` objects.

If the query only returns certain properties instead of full nodes, the return type must also reflect that data structure, such as an appropriate projection or DTO. Do not declare a full entity return type when the statement only returns columns that are insufficient for entity mapping.

### Why Use Parameters?

- **Safety:** Input data is passed separately without concatenating it directly into the query string. This prevents syntax errors and Cypher injection risks from user input.
- **Reusability:** The same query can run with many different sets of values.
- **Maintainability:** Query structure and input data stay separated, making it easier to read, test, and modify statements.

Correct usage:

```cypher
MATCH (p:Person)
WHERE p.name = $personName
RETURN p
```

Do not put a placeholder inside quotes as a string literal:

```cypher
// Wrong intent: this is the literal string "$personName"
MATCH (p:Person)
WHERE p.name = '$personName'
RETURN p
```

In the wrong example, Neo4j compares the property against the literal string `$personName` instead of substituting the value passed by the application.

Regular parameters represent **values** inside expressions. You cannot arbitrarily substitute `$label` for a label name, `$type` for a relationship type, or `$property` for a property name in all syntactic positions. If the pattern structure itself must vary, design explicit queries and strictly control the generated structure.

## 6. Combining MATCH, WHERE, RETURN, and Parameters into a Complete Query

Suppose you need to find movies in which a person named `An` acted, released from a given year onward, and return the movie title and release year. The Cypher query can be written as:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE p.name = $personName
  AND m.released >= $fromYear
RETURN DISTINCT m.title AS title, m.released AS releasedYear
ORDER BY releasedYear DESC
LIMIT $maxResults
```

Read the query in order:

1. `MATCH` finds patterns connecting `Person` to `Movie` via the `ACTED_IN` relationship.
2. `WHERE` keeps only patterns where the person has the passed name and the movie's release year is `fromYear` or later.
3. `RETURN DISTINCT` selects only the title and release year while eliminating duplicate rows.
4. `ORDER BY` sorts the movies by release year descending.
5. `LIMIT` caps the maximum number of rows using the `maxResults` parameter.

In Spring Data Neo4j, the query can be placed in a repository:

```java
public interface MovieRepository extends Neo4jRepository<Movie, Long> {

    @Query("MATCH (p:Person)-[:ACTED_IN]->(m:Movie) " +
           "WHERE p.name = $personName AND m.released >= $fromYear " +
           "RETURN DISTINCT m")
    List<Movie> findMovies(
        @Param("personName") String personName,
        @Param("fromYear") int fromYear
    );
}
```

This repository example returns `Movie` entities. If you need sorting, limiting, or projections, add the corresponding clauses and return types required by the service. When using a parameter in `LIMIT`, ensure the passed value is a valid non-negative integer according to your business rules.

## 7. Reading Results and Handling Empty Data

A `MATCH` query that finds no matching patterns produces zero result rows. Consequently, the application typically receives an empty list when the query maps to a collection. This differs from finding a node whose property is `null`: in that case, a result row is still returned, but the property value is `null`.

Key points to remember:

- Each matching pattern combination can produce a result row. A person acting in multiple movies can appear across multiple rows.
- `RETURN p` returns the node; `RETURN p.name` returns the property; `RETURN p.name AS name` returns the property with the column name `name`.
- If only a few fields are needed, return only those properties to reduce the amount of data transferred and mapped.
- Use `DISTINCT` when business logic requires removing duplicate rows; do not add it mechanically, as deduplication has a cost.
- If you need to keep the left-hand node even when no matching relationship exists, look into `OPTIONAL MATCH`. Standard `MATCH` only keeps patterns that actually exist.

## 8. Common Issues and How to Fix Them

| Symptom | Common cause | How to check or fix |
|---|---|---|
| Query returns no rows | Label, relationship type, relationship direction, or conditions do not match the data | Run a simple `MATCH` pattern first, then add `WHERE` conditions one by one. |
| Parameter is not substituted | Placeholder name does not match the map key or `@Param` name | Verify exact alignment between `$personName`, the map key, and `@Param("personName")`. |
| Result has many duplicate rows | A node appears in multiple matching paths | Clarify the meaning of each row; use `DISTINCT` if unique results are needed. |
| Result is missing a property | Node lacks that property or projection returns only partial data | Check the data and expressions in `RETURN`; handle `null` if the property is optional. |
| Spring fails to map the result | Return type does not match the expressions in `RETURN` | Return a node matching the entity, or define an appropriate projection/DTO. |
| Query slows down as data grows | Pattern is too broad, filtering is inefficient, or too many nodes are traversed | Narrow labels and relationships, filter on suitable properties, and inspect indexes and the query plan. |

When a query produces unexpected results, test starting from the simplest pattern and add `WHERE`, `RETURN`, and other clauses step by step. This helps pinpoint which condition or pattern segment causes the discrepancy.

## 9. Hands-On Practice

Given a graph with `Person` nodes having `name` and `age` properties, and `Movie` nodes having `title` and `released` properties. The `ACTED_IN` relationship goes from `Person` to `Movie`.

**Exercise 1:** Find all people aged 18 or older and return only their names.

```cypher
MATCH (p:Person)
WHERE p.age >= 18
RETURN p.name AS name
```

**Exercise 2:** Find the movies of the person whose name is passed via the `$personName` parameter.

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
WHERE p.name = $personName
RETURN m.title AS title
```

**Exercise 3:** Find movies released from `$fromYear` onward, return the movie title and year, sorted by release year descending.

```cypher
MATCH (m:Movie)
WHERE m.released >= $fromYear
RETURN m.title AS title, m.released AS year
ORDER BY year DESC
```

**Exercise 4:** Write a Spring Data Neo4j repository method that accepts `personName` and `fromYear` and returns a list of matching `Movie` entities. Use `@Query` with `$personName`, `$fromYear`, and declare the corresponding `@Param` annotations.

```java
public interface MovieRepository extends Neo4jRepository<Movie, Long> {
    @Query("MATCH (p:Person)-[:ACTED_IN]->(m:Movie) " +
           "WHERE p.name = $personName AND m.released >= $fromYear " +
           "RETURN DISTINCT m")
    List<Movie> findByActorAndYear(
        @Param("personName") String personName,
        @Param("fromYear") int fromYear
    );
}
```

## 10. Takeaways

`MATCH` describes the graph structure to find and binds matching elements to variables. `WHERE` filters patterns based on conditions on nodes, relationships, or properties. `RETURN` determines which data is sent back, whether nodes, relationships, properties, or aliased expressions. Named parameters like `$personName` allow the application to pass values separately when running queries.

In Spring Data Neo4j, these building blocks combine directly inside `@Query`: write clear Cypher patterns, filter with parameters, return the appropriate entities or projections, and bind Java arguments using `@Param`. Mastering how they fit together is the foundation for reading, writing, and optimizing more complex graph queries.
