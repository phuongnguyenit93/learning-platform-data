# When to Use Cypher-DSL Instead of Query String Concatenation?

In a Spring Data Neo4j (SDN) application, Cypher queries can be written directly as strings, declared statically via `@Query`, or built using Neo4j Cypher-DSL. Each approach suits a different level of flexibility. A static query is usually easiest to read when written in parameterized Cypher. When the query structure changes based on multiple optional conditions, Cypher-DSL helps compose structured query parts, reduces syntax errors caused by string concatenation, and manages parameters systematically.

Cypher-DSL does not automatically make queries faster, nor does it replace understanding Cypher. It provides a Java builder API to construct an Abstract Syntax Tree (AST), which is then rendered into Cypher or passed directly as a `Statement` to `Neo4jTemplate`. Therefore, the decision to use the DSL should be based on how dynamic and complex the query structure is, testability, and how the development team prefers to maintain queries.

## 1. Three Common Ways to Write Queries

Suppose a movie management application needs to find `Movie` nodes by status and release year.

**Approach 1: Direct string concatenation**

```java
String cypher = "MATCH (m:Movie) WHERE m.status = '" + status
        + "' AND m.releaseYear >= " + minYear + " RETURN m";
```

This approach is quick for prototyping, but dangerous when inserting input data directly into the query string. Quotes, special characters, or user-controlled content can alter the statement structure. When there are many `if` branches, the string also becomes hard to read and difficult to verify for spaces, parentheses, and clause ordering.

**Approach 2: Parameterized Cypher string**

```java
@Query("""
    MATCH (m:Movie)
    WHERE m.status = $status
      AND m.releaseYear >= $minYear
    RETURN m
    """)
List<Movie> findMovies(
        @Param("status") String status,
        @Param("minYear") Integer minYear);
```

This is a clear choice for queries with a fixed structure. Varying values are passed via the `$status` and `$minYear` parameters, so there is no need to concatenate values into the string.

**Approach 3: Building queries with Cypher-DSL**

```java
var movie = Cypher.node("Movie").named("m");
var statement = Cypher.match(movie)
        .where(movie.property("status")
                .isEqualTo(Cypher.parameter("status")))
        .returning(movie)
        .build();
```

The DSL fits well when you need to construct the query structure incrementally. For example, a release year filter only appears when the request provides `minYear`; a genre condition only appears when the request selects a genre. Instead of manually concatenating `WHERE`, `AND`, and `MATCH` string fragments, you compose objects representing conditions.

## 2. What Is Cypher-DSL?

Neo4j Cypher-DSL is a Java library providing a builder API to describe Cypher constructs such as nodes, relationships, patterns, conditions, expressions, `MATCH`, `WITH`, `UNWIND`, `RETURN`, and other clauses.

Once building is complete, the DSL produces an `org.neo4j.cypherdsl.core.Statement`. This object represents the query's syntax tree. You can:

- Render the `Statement` into a Cypher string using a renderer or `statement.getCypher()`.
- Read parameter names and values attached to the statement.
- Pass the `Statement` directly to `Neo4jTemplate` or `ReactiveNeo4jTemplate` in supported SDN versions.
- Use the statement in a custom repository fragment or execute it via the appropriate API.

```mermaid
flowchart LR
    A["Search request"] --> B["Java builder<br/>Cypher-DSL"]
    B --> C["Statement / AST"]
    C --> D["Renderer"]
    C --> E["Neo4jTemplate"]
    D --> F["Cypher string"]
    F --> G["Neo4jClient / Driver"]
    E --> H["SDN mapping"]
    G --> I["Neo4j"]
    H --> I
```

The DSL generates Cypher; the database still executes Cypher. Using the DSL does not change the node, label, relationship, or property model in Neo4j.

## 3. When Should You Choose Cypher-DSL?

Cypher-DSL is most valuable when **the query structure changes according to input data or caller choices**.

| Scenario | Suitable choice | Reason |
|---|---|---|
| A fixed `MATCH` statement, a few parameters | `@Query` or parameterized string | Short, direct, and easy to review |
| Many optional filters | Cypher-DSL | Compose conditions only when needed, without managing multiple string fragments |
| Multiple reusable patterns or `MATCH` branches | Cypher-DSL | Query components can be built and combined |
| Path queries, `WITH`, `UNWIND`, subqueries, or complex expressions | Cypher-DSL or handwritten parameterized Cypher | The DSL helps organize structure via API; handwritten Cypher remains suitable if more readable |
| A simple query where only values change | Parameterized string | Changing values does not require dynamic query structure generation |
| Queries needing specialized syntax not yet supported by the DSL | Handwritten parameterized Cypher or controlled raw segments | Should not force every syntax into the builder |

For example, a movie search screen might allow filtering by status, minimum release year, and title. The user might provide only one of the three conditions, or all three. This is a naturally dynamic structural case.

## 4. Why Should You Avoid Concatenating Input Data into Cypher Strings?

Concatenating input values directly into Cypher can break the statement and create Cypher injection vulnerabilities:

```java
String cypher = "MATCH (m:Movie) WHERE m.title = '"
        + requestTitle + "' RETURN m";
```

If `requestTitle` contains quotes or a Cypher snippet, its content can escape the intended literal and alter the query. The proper fix for a fixed query is to use parameters:

```java
neo4jClient.query("""
        MATCH (m:Movie)
        WHERE m.title = $title
        RETURN m.title AS title
        """)
    .bind(requestTitle).to("title")
    .fetchAs(String.class)
    .mappedBy((typeSystem, record) -> record.get("title").asString())
    .all();
```

This example only retrieves the title to clarify parameter binding. With `@Query`, SDN automatically binds parameters declared in the method signature.

**Key point:** Cypher-DSL is not a prerequisite for avoiding injection. A fixed parameterized Cypher string is still safe and often simpler. When using the DSL, you should also represent varying values with `Cypher.parameter(...)` instead of embedding literals from requests into the query. Avoid passing user data into `Cypher.raw(...)`.

## 5. Example: Building Optional Filters with Cypher-DSL

Sample entity:

```java
@Node("Movie")
public class Movie {

    @Id
    private String id;

    private String title;

    private String status;

    private Integer releaseYear;
}
```

Suppose a service needs to search for movies by a required `status` and an optional `minYear`. You can create an initial condition, then append the year condition when the parameter is provided:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.neo4j.cypherdsl.core.Condition;
import org.neo4j.cypherdsl.core.Statement;
import org.springframework.data.neo4j.core.Neo4jTemplate;

import static org.neo4j.cypherdsl.core.Cypher.match;
import static org.neo4j.cypherdsl.core.Cypher.node;
import static org.neo4j.cypherdsl.core.Cypher.parameter;

public class MovieSearch {

    private final Neo4jTemplate neo4jTemplate;

    public MovieSearch(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    public List<Movie> search(String status, Integer minYear) {
        var movie = node("Movie").named("m");

        Condition condition = movie.property("status")
                .isEqualTo(parameter("status"));

        Map<String, Object> parameters = new HashMap<>();
        parameters.put("status", status);

        if (minYear != null) {
            condition = condition.and(
                    movie.property("releaseYear").gte(parameter("minYear")));
            parameters.put("minYear", minYear);
        }

        Statement statement = match(movie)
                .where(condition)
                .returning(movie)
                .build();

        return neo4jTemplate.findAll(statement, parameters, Movie.class);
    }
}
```

In this example:

- `node("Movie").named("m")` creates a node expression with label `Movie` and symbolic name `m`.
- `property("status")` references a property on the node.
- `parameter("status")` creates the placeholder `$status`.
- `Condition` represents a condition that can be combined using `and(...)`.
- The `if` branch only adds the year condition and the `minYear` parameter when a value is present.
- `Neo4jTemplate.findAll(statement, parameters, Movie.class)` executes the statement and maps the resulting nodes to `Movie`.

If `minYear` is `null`, the query filters only by status. If `minYear` is provided, the condition `releaseYear >= $minYear` is added. The query structure is built from typed components, while the actual data is bound separately.

This example is a custom repository fragment shown as a standalone Java class to clarify how to use the template. In a project, you should place this method in a repository fragment such as `MovieSearch` implemented by `MovieSearchImpl`, and have `MovieRepository` extend that fragment. That way, dynamic queries stay in the repository layer instead of leaking data access details into the service.

## 6. Using Statement Directly with Neo4jTemplate

`Neo4jTemplate` understands SDN entity metadata. When returning domain entities, the template can map results according to the `@Node` class mapping:

```java
var movie = Cypher.node("Movie").named("m");
var statement = Cypher.match(movie)
        .where(movie.property("status")
                .isEqualTo(Cypher.parameter("status")))
        .returning(movie)
        .build();

Map<String, Object> parameters = Map.of("status", "PUBLISHED");

List<Movie> movies = neo4jTemplate.findAll(
        statement,
        parameters,
        Movie.class);
```

There is no need to render to a string before passing a statement to the template. If you need to log or inspect the Cypher query, you can call `statement.getCypher()`; to render with a specific renderer configuration, use `Renderer`.

For reactive applications, you can use `ReactiveNeo4jTemplate` and the corresponding publisher-returning APIs. Keep operations within the reactive pipeline and avoid calling `.block()` just to retrieve results.

### Dependencies and Dialect

Spring Data Neo4j uses Cypher-DSL in its query-building infrastructure. With a Spring Boot starter, the dependency may already be pulled in transitively. If the project declares the library directly or manages dependencies separately, the artifact is `org.neo4j:neo4j-cypher-dsl`; use dependency management/BOM compatible with your SDN version rather than picking an isolated version yourself.

The dialect controls how the renderer generates certain syntax according to the Neo4j version. Example configuration for an environment using Neo4j 5:

```java
@Bean
Configuration cypherDslConfiguration() {
    return Configuration.newConfig()
            .withDialect(Dialect.NEO4J_5)
            .build();
}
```

If the system uses Neo4j 4, choose a Neo4j 4 dialect if supported by the included Cypher-DSL version. Enum names and available dialects vary by library version; consult the documentation corresponding to the actual dependency. Configuring the appropriate dialect helps avoid rendering incompatible syntax or missing optimal representations for the server.

## 7. Integrating Cypher-DSL into Repositories

SDN provides mixins for DSL queries such as `CypherdslStatementExecutor` and `ReactiveCypherdslStatementExecutor`. These are useful when you want to add the ability to execute dynamically built statements directly to a repository.

Another flexible option is a custom repository fragment:

```java
public interface MovieSearch {
    List<Movie> search(String status, Integer minYear);
}
```

```java
public interface MovieRepository
        extends Neo4jRepository<Movie, String>, MovieSearch {
}
```

The fragment implementation class is named by convention, e.g., `MovieSearchImpl`, and receives `Neo4jTemplate` via its constructor. The `Statement` construction logic is placed inside the `search` method as in the previous section's example.

Choose a fragment when a query requires significant statement-building logic, involves multiple related methods, or needs custom mapping. If a query is just a fixed Cypher statement, `@Query` is usually more concise. If you need custom non-entity results, `Neo4jClient` provides an appropriate parameter-binding and record-mapping API.

## 8. How Type-Safe Is Cypher-DSL?

The DSL provides a typed API for constructing valid Cypher structures. Builder steps constrain how clauses can be chained, and many ordering or structural errors can be caught at Java compile time.

However, it is important to understand its limits:

- `node("Movie")` and `property("title")` still take label and property names as strings.
- The DSL does not inspect the Neo4j schema to guarantee that labels, relationship types, or properties actually exist.
- A query can be syntactically valid yet wrong in business logic.
- Some Cypher syntax might not yet be supported in the DSL version being used.
- `Cypher.raw(...)` allows inserting arbitrary Cypher expressions and reduces the structural checking benefits of the DSL.

Therefore, the DSL does not replace testing against Neo4j. If labels, relationship types, or property names are chosen dynamically, take them from an application-controlled allowlist. Never pass structural names directly from external requests into the builder.

## 9. Parameter Management and Renderer

Cypher-DSL supports creating parameter placeholders:

```java
var movie = Cypher.node("Movie").named("m");
var statement = Cypher.match(movie)
        .where(movie.property("title")
                .isEqualTo(Cypher.parameter("title")))
        .returning(movie)
        .build();
```

Placeholders appear in Cypher as `$title`. You can provide a separate parameter map to `Neo4jTemplate`, or attach values to parameters while building the statement using the `withValue(...)` API if appropriate. Do not mix two value sources for the same parameter name with conflicting values.

`Renderer` converts the AST into a Cypher string. You can use the default renderer:

```java
String cypher = Renderer.getDefaultRenderer().render(statement);
```

Or use `statement.getCypher()` when you only need the default Cypher string. The renderer can be configured with a dialect and pretty printing. Choose a dialect compatible with the Neo4j version of the runtime environment; dialect configuration can affect how certain functions and syntax are rendered.

## 10. Cypher-DSL Does Not Automatically Make Queries Faster

Query performance mainly depends on the final Cypher, indexes, data cardinality, execution plan, number of nodes/relationships traversed, and amount of data returned. The DSL is a query-building tool, not an optimizer that replaces the Neo4j query planner.

Parameters help with query plan reuse because the query structure remains stable across calls. This holds true for both handwritten parameterized Cypher and Cypher-DSL. Therefore, do not choose the DSL expecting it to automatically run faster than string concatenation; choose it for organizing and checking dynamic structures.

When evaluating a query:

1. Render the statement to inspect the actual Cypher.
2. Verify that the parameter map has all required keys and proper types.
3. Run the query against representative data.
4. Use `EXPLAIN` to view the plan or `PROFILE` to observe query execution.
5. Check indexes, row counts across operators, and the volume of returned data.
6. Compare against an equivalent parameterized Cypher query if you suspect the builder generated a suboptimal structure.

## 11. When Should You Avoid Cypher-DSL?

You do not need the DSL for every query. A short fixed query such as:

```java
@Query("""
    MATCH (m:Movie {id: $id})
    RETURN m
    """)
Optional<Movie> findMovie(String id);
```

is already clear, readable, and easy to inspect. Converting it into many lines of builder calls can make the code longer without commensurate benefit.

Consider writing parameterized Cypher directly when:

- The query has a fixed structure and is readable as Cypher.
- Required syntax is not yet well supported by the DSL.
- Reviewers need to cross-check directly against Cypher in Neo4j Browser.
- A specialized query is used only once and has no reusable structural parts.

When using strings, use Java text blocks or `@Query` to format multi-line Cypher cleanly, bind parameters separately, and never concatenate user data into the command.

## 12. Quick Comparison

| Criterion | Direct string concatenation | Parameterized Cypher string | Cypher-DSL |
|---|---|---|---|
| Ease of writing fixed queries | Moderate | Good | Can be more verbose than necessary |
| Input value management | Risky if concatenating literals | Good when bound properly | Good when using parameters |
| Dynamic query structure | Hard to maintain with many branches | Possible but requires managing string fragments | Strong at composing conditions and patterns |
| Compile-time structural checks | No | No | Yes at the API/builder level |
| Database schema checks | No | No | Not automatic |
| Reading Cypher directly | Yes | Yes | Requires rendering to view |
| Reusing query components | Usually must be organized manually | Usually must be organized manually | Convenient via AST and expressions |
| Best suited for | Should not be used with input data | Static, simple queries | Dynamic, multi-component queries |

## 13. Checklist Before Choosing an Approach

1. Does the query structure actually change based on input conditions, or only the values?
2. Is a `@Query` or parameterized Cypher string already clear enough?
3. Are there multiple `MATCH`, `WHERE`, `WITH`, `UNWIND` branches or patterns to compose dynamically?
4. Are input values bound as parameters instead of concatenated into strings?
5. Are dynamic labels, relationship types, and property names constrained by an allowlist?
6. Does the statement return the right structure for SDN to map entities or projections?
7. Has the final Cypher been rendered and reviewed?
8. Does the DSL dialect match the Neo4j version?
9. Have you tested the logic and measured the execution plan on representative data?

## 14. Self-Check

1. What intermediate object does Cypher-DSL produce before execution?
2. Why is a fixed parameterized Cypher string usually a better choice than string concatenation or the DSL?
3. When does a dynamic query structure give Cypher-DSL a clear advantage?
4. How does using `Cypher.parameter("status")` differ from putting the `status` value directly into the string?
5. Does Cypher-DSL automatically check whether labels and properties exist in the database?
6. Why should you avoid passing user data into `Cypher.raw(...)` or arbitrary label/property names?
7. How does `Neo4jTemplate` help when receiving a `Statement`?
8. Why does using Cypher-DSL not automatically mean queries will run faster?

By knowing how to distinguish static queries from structurally dynamic queries, learners can choose `@Query`, parameterized Cypher strings, or Cypher-DSL for the right situation. The goal is to produce queries that are readable, safe, testable, and aligned with how SDN maps graph data.

## References

- [Spring Data Neo4j — Getting started and Cypher-DSL configuration](https://docs.spring.io/spring-data/neo4j/reference/getting-started.html)
- [Spring Data Neo4j — FAQ: CypherdslStatementExecutor and custom repository fragments](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Neo4j Cypher-DSL — Manual](https://neo4j.github.io/cypher-dsl/)
- [Neo4j Cypher Manual — Parameters](https://neo4j.com/docs/cypher-manual/current/syntax/parameters/)
