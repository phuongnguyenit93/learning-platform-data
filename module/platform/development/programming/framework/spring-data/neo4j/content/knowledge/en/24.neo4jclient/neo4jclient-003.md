# Binding Multiple Parameters with a Map or Object Conversion

## Lesson Objectives

After this lesson, you will be able to:

- Bind multiple Cypher parameters at once using `bindAll(Map<String, Object>)`.
- Distinguish between a Map containing multiple parameters and a Map bound as a single parameter.
- Bind a single value with `bind(value).to(name)`.
- Convert a domain object into multiple parameters using `bind(object).with(Function)`.
- Normalize collections and nested objects into data types that the Neo4j Java Driver can transmit.
- Combine multiple binding approaches in one query and recognize errors caused by invalid parameter names or values.

## 1. Why Bind Parameters?

`Neo4jClient` lets you execute Cypher directly in a Spring Data Neo4j (SDN) application. Instead of concatenating input values into the query string, use named parameters in Cypher and bind values via the client's fluent API.

For example, the query:

```cypher
MATCH (p:Person)
WHERE p.name = $name
  AND p.active = $active
RETURN p
```

has two parameters: `name` and `active`. The actual values are supplied when constructing the `Neo4jClient` call.

Binding parameters helps you:

- Separate query structure from input data.
- Avoid string concatenation in Cypher and reduce the risk of Cypher injection.
- Reuse the same query with different datasets.
- Pass multiple values as a group or convert domain objects into driver-compatible data.

SDN provides two clients with the same API style:

- `Neo4jClient`: imperative execution.
- `ReactiveNeo4jClient`: reactive execution.

The two clients have similar syntax but are separate APIs and cannot be substituted directly for one another.

## 2. Fluent API Structure for Binding

A basic call looks like this:

The examples below assume a `Neo4jClient` bean has been injected into the service or component executing the query.

```java
client.query("MATCH (p:Person) WHERE p.name = $name RETURN p")
    .bind("An").to("name")
    .fetch()
    .all();
```

Steps:

1. `query(...)` declares the Cypher statement.
2. `bind(value)` begins binding a value.
3. `to("name")` attaches the value to the Cypher parameter `$name`.
4. `fetch()` selects how to retrieve results.
5. `all()` fetches all records.

The name passed to `to()` is `name`, without the `$` prefix. That name must match the `$name` parameter in Cypher.

You can bind multiple individual values in the same fluent chain:

```java
var people = client
    .query("""
        MATCH (p:Person)
        WHERE p.name = $name
          AND p.active = $active
        RETURN p
        """)
    .bind("An").to("name")
    .bind(true).to("active")
    .fetch()
    .all();
```

This style is readable when there are only a few parameters. When the parameter count grows or you already have a Map of values, `bindAll()` is usually cleaner.

## 3. Binding Multiple Parameters with bindAll(Map)

`bindAll(Map<String, Object>)` accepts a Map where:

- The key is the parameter name in Cypher, without the `$` prefix.
- The value is the corresponding value that the Neo4j Java Driver can convert.

Example:

```java
import java.util.Map;

Map<String, Object> parameters = Map.of(
    "departmentCode", "ENG",
    "active", true,
    "limit", 20
);

var people = client
    .query("""
        MATCH (p:Person)-[:MEMBER_OF]->(d:Department)
        WHERE d.code = $departmentCode
          AND p.active = $active
        RETURN p
        ORDER BY p.name
        LIMIT $limit
        """)
    .bindAll(parameters)
    .fetch()
    .all();
```

The Map contains three entries, corresponding to the query's three parameters. The application does not need to call `bind().to()` separately for each entry.

You can build the Map in a service from input data:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> parameters = new HashMap<>();
parameters.put("departmentCode", request.departmentCode());
parameters.put("active", request.active());
parameters.put("limit", request.pageSize());

var result = client
    .query("""
        MATCH (p:Person)-[:MEMBER_OF]->(d:Department)
        WHERE d.code = $departmentCode
          AND p.active = $active
        RETURN p
        LIMIT $limit
        """)
    .bindAll(parameters)
    .fetch()
    .all();
```

This is useful when a request or service has already prepared a set of named parameters. Construct the Map in an easily inspectable place, with clear keys that match Cypher exactly.

### 3.1. Combining bindAll() and bind().to()

You do not have to pick only one binding style. You can bind an important parameter individually and use a Map for the remaining parameters:

```java
Map<String, Object> filters = Map.of(
    "active", true,
    "limit", 10
);

var result = client
    .query("""
        MATCH (p:Person)
        WHERE p.name CONTAINS $keyword
          AND p.active = $active
        RETURN p
        ORDER BY p.name
        LIMIT $limit
        """)
    .bind("An").to("keyword")
    .bindAll(filters)
    .fetch()
    .all();
```

Here, `keyword` is bound individually, while `active` and `limit` are bound via the Map. Do not declare the same parameter name multiple times across binding calls in the same query.

## 4. Distinguishing a Parameter Map from a Map Bound as a Single Parameter

The following two approaches have different meanings.

**Approach A: Map containing multiple separate parameters**

```java
Map<String, Object> parameters = Map.of(
    "name", "An",
    "active", true
);

client.query("""
    MATCH (p:Person)
    WHERE p.name = $name AND p.active = $active
    RETURN p
    """)
    .bindAll(parameters);
```

Here, the Map has two keys, so the client binds two parameters: `$name` and `$active`.

**Approach B: Binding the entire Map as a single parameter**

```java
Map<String, Object> filters = Map.of(
    "minAge", 18,
    "active", true
);

client.query("""
    MATCH (p:Person)
    WHERE p.age >= $filters.minAge
      AND p.active = $filters.active
    RETURN p
    """)
    .bind(filters).to("filters");
```

In this approach, the entire Map is the value of a single parameter named `filters`. Cypher accesses the inner keys via the expressions `$filters.minAge` and `$filters.active`.

| Call | Meaning |
| --- | --- |
| `bindAll(parameters)` | Each entry becomes a separate Cypher parameter |
| `bind(filters).to("filters")` | The entire Map is the value of a single `$filters` parameter |

This distinction is important when designing queries that take a group of filters or a named data structure.

## 5. When Do You Need to Convert a Domain Object into Parameters?

Simple data types supported by the Neo4j Java Driver can be bound directly. However, a custom domain object usually cannot be sent as-is as a Bolt value.

For example, suppose the application has a `Director` object containing a director's name and a list of `Movie` objects:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class Director {

    private final String name;
    private final List<Movie> movies;

    public Director(String name, List<Movie> movies) {
        this.name = name;
        this.movies = new ArrayList<>(movies);
    }

    public String getName() {
        return name;
    }

    public List<Movie> getMovies() {
        return Collections.unmodifiableList(movies);
    }
}

class Movie {

    private final String title;

    public Movie(String title) {
        this.title = title;
    }

    public String getTitle() {
        return title;
    }
}
```

The Cypher statement needs two parameters:

- `$name`: the director's name.
- `$movies`: a list of movie titles as strings.

The domain object has a different structure: `movies` is a `List<Movie>`, not a `List<String>`. The object must be converted before binding.

## 6. Using bind(object).with(Function) to Convert Objects

The `bind(value).with(binder)` API lets you supply a conversion function:

```java
.bind(director).with(value -> {
    Map<String, Object> parameters = new HashMap<>();
    // Convert the object into named parameters
    return parameters;
})
```

The binder function takes the domain object and returns a `Map<String, Object>`. Each key in the Map corresponds to a Cypher parameter; each value must be a type that the driver can convert.

Complete example:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public final class DirectorParameters {

    private DirectorParameters() {
    }

    public static Map<String, Object> toParameters(Director director) {
        Map<String, Object> parameters = new HashMap<>();

        List<String> movieTitles = director.getMovies().stream()
            .map(Movie::getTitle)
            .collect(Collectors.toList());

        parameters.put("name", director.getName());
        parameters.put("movies", movieTitles);

        return parameters;
    }
}
```

Usage in `Neo4jClient`:

```java
import java.util.List;
import org.neo4j.driver.summary.ResultSummary;

Director director = new Director(
    "Joseph Kosinski",
    List.of(
        new Movie("Tron Legacy"),
        new Movie("Top Gun: Maverick")
    )
);

ResultSummary summary = client
    .query("""
        MERGE (p:Person {name: $name})
        WITH p
        UNWIND $movies AS movieTitle
        MERGE (m:Movie {title: movieTitle})
        MERGE (p)-[:DIRECTED]->(m)
        """)
    .bind(director)
    .with(DirectorParameters::toParameters)
    .run();
```

The `toParameters()` function converts the object into a Map with two entries:

```text
name   -> "Joseph Kosinski"
movies -> ["Tron Legacy", "Top Gun: Maverick"]
```

After conversion, the values are simple data types that the driver understands. Cypher uses them to create or match nodes and relationships.

### 6.1. The Binder Must Supply All Required Parameters for the Query

If the Cypher query uses `$name` and `$movies`, the binder must return both keys. If a key is missing, the driver will throw an error at execution time because a required parameter was not provided.

Place the conversion in a separate function rather than writing a long lambda inline in the fluent chain. A dedicated function can be unit-tested independently and reused across multiple queries.

Binders can be used for many kinds of objects. For instance, an `OrderRequest` object can be converted into `orderId`, `customerCode`, `itemCodes`, and `requestedAt`. Simply ensure the returned keys match the named parameters in Cypher.

## 7. Combining Multiple Parameter Data Sources

A query can receive parameters from multiple sources: a single value, a filter Map, and a domain object.

Example:

```java
import java.util.Map;

public record DepartmentFilter(String departmentCode) {
}

public final class DepartmentParameters {

    private DepartmentParameters() {
    }

    public static Map<String, Object> toParameters(DepartmentFilter filter) {
        return Map.of("departmentCode", filter.departmentCode());
    }
}

Map<String, Object> options = Map.of(
    "active", true,
    "limit", 10
);

var result = client
    .query("""
        MATCH (p:Person)-[:MEMBER_OF]->(d:Department)
        WHERE p.name CONTAINS $keyword
          AND p.active = $active
          AND d.code = $departmentCode
        RETURN p
        ORDER BY p.name
        LIMIT $limit
        """)
    .bind("An").to("keyword")
    .bind(new DepartmentFilter("ENG"))
    .with(DepartmentParameters::toParameters)
    .bindAll(options)
    .fetch()
    .all();
```

In this example, the binder for `DepartmentFilter` returns the key `departmentCode`. The `options` Map provides `active` and `limit`; the single value provides `keyword`.

Do not let two sources return the same key. If a parameter is bound more than once, the client prevents using that name twice. Partition responsibilities across parameter sources from the start.

## 8. Which Values Can Be Passed to the Neo4j Java Driver?

The Neo4j Java Driver only accepts value types that it knows how to convert into Bolt data types. Simple types such as strings, numbers, booleans, supported temporal values, and compatible collections can be bound directly. Custom domain classes must be converted into driver-supported data structures.

Some guidelines:

- Use `String`, numeric types, `Boolean`, and driver-supported temporal types for scalar values.
- Use Lists or Maps whose value structures are compatible with the driver.
- Convert `List<Movie>` into `List<String>` if the query only needs movie titles.
- Do not assume the driver automatically reads getters or serializes custom POJOs.
- Do not directly pass object graphs containing entities, relationships, or unsupported objects.
- Check null handling before putting values into a Map; some factories such as `Map.of()` do not allow null values.

If you need to pass an existing node or relationship, pass its identifier or required properties and look up the node in Cypher. Do not treat a Java entity as a parameter value that can be bound directly as a Neo4j node.

## 9. Parameter Binding and Result Reading Are Two Separate Concerns

How input data is bound does not determine how the application reads results. After binding, the client still needs to select how to fetch records:

```java
import java.util.Collection;
import java.util.Map;

Collection<Map<String, Object>> records = client
    .query("""
        MATCH (p:Person)
        WHERE p.active = $active
        RETURN p.name AS name, p.age AS age
        """)
    .bindAll(Map.of("active", true))
    .fetch()
    .all();
```

Here:

- `bindAll()` passes the input data.
- `fetch().all()` retrieves the records.
- Each record is represented as a Map whose keys are the aliases in `RETURN`, such as `name` and `age`.

If you want to map records into a DTO, you can use `fetchAs()` and `mappedBy()`:

```java
import java.util.Collection;

public record PersonSummary(String name, long age) {
}
```

```java
import org.neo4j.driver.Record;
import org.neo4j.driver.types.TypeSystem;

Collection<PersonSummary> summaries = client
    .query("""
        MATCH (p:Person)
        WHERE p.active = $active
        RETURN p.name AS name, p.age AS age
        """)
    .bindAll(Map.of("active", true))
    .fetchAs(PersonSummary.class)
    .mappedBy((TypeSystem typeSystem, Record record) ->
        new PersonSummary(
            record.get("name").asString(),
            record.get("age").asLong()
        )
    )
    .all();
```

`mappedBy()` is a function that converts a returned record into a Java object. It differs from `bind(object).with(...)`, which converts a Java object into input parameters.

## 10. Notes on Parameter Name Validation and Binding Errors

Neo4jClient supports binding named parameters, but it does not completely replace the driver's parameter validation.

- The client prevents binding the same parameter name twice within one query.
- Missing or extra parameters are checked by the driver at execution time.
- Keys in the Map must match the Cypher parameter names.
- Values in the Map must be driver-supported types.
- Do not include the `$` character in Map keys or in the name passed to `to()`.
- Do not concatenate input data directly into the Cypher statement.

Example of a naming mismatch:

```java
Map<String, Object> parameters = Map.of(
    "department_code", "ENG"
);
```

While Cypher uses:

```cypher
WHERE d.code = $departmentCode
```

The two names do not match, so `$departmentCode` remains unbound. Standardize on camelCase or snake_case across all queries and binders.

Furthermore, label names, relationship types, and property keys are not regular parameter values. If you need to vary query structure based on user selection, use an allowlist and construct the structural Cypher parts from validated choices.

## 11. Imperative and Reactive Binding

Both clients have similar binding syntax:

```java
imperativeClient
    .query("MATCH (p:Person {name: $name}) RETURN p")
    .bind("An").to("name")
    .fetch()
    .all();
```

```java
reactiveClient
    .query("MATCH (p:Person {name: $name}) RETURN p")
    .bind("An").to("name")
    .fetch()
    .all();
```

However, their return types and execution timing differ:

| Client | `fetch().all()` return type | Query execution time |
| --- | --- | --- |
| `Neo4jClient` | Collection | Executes when the terminal operation is called |
| `ReactiveNeo4jClient` | `Flux` | Executes when the publisher is subscribed to |

With the reactive client, merely creating a publisher does not mean the query has run. The publisher must be wired into a reactive pipeline and subscribed to by the framework or a subscriber. Do not call `block()` casually in a reactive flow just to get synchronous results.

Binder functions should also avoid side effects. Treat them as pure conversion functions from input data to a parameter Map, not a place to perform writes or external service calls.

## 12. Workflow for Designing Maintainable Bindings

When building a custom query, you can follow these steps:

1. List all named parameters in the Cypher query.
2. Identify which parameters are scalar values and which fit well grouped in a Map.
3. Identify which domain objects need to be converted into multiple parameters.
4. Write a binder function to convert each object into a Map with keys matching the query.
5. Verify that all values have driver-supported types.
6. Avoid binding duplicate parameter names across sources.
7. Choose `fetch().one()`, `first()`, `all()`, or `run()` according to your goal.
8. If using the reactive client, ensure the publisher is subscribed to in the pipeline.

For queries with many parameters, create a constant or short comment documenting the parameter contract. This helps maintainers know which keys the query expects and which binder is responsible for providing them.

## 13. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Using `bindAll()` yet the query still lacks parameters | Keys in the Map do not match `$parameter` names | Compare each key against the names in Cypher |
| Thinking `bindAll(map)` binds a Map as one parameter | Confusing a parameter Map with a Map value | Use `bind(map).to("name")` if you want a single Map parameter |
| Binding a custom POJO directly | The driver does not know how to convert that object | Use `bind(object).with(...)` |
| Binder only returns a subset of required keys | Query references parameters that were not supplied | Ensure the binder returns all required named parameters |
| Using the same key in individual bind and `bindAll` | Parameter name bound multiple times | Partition parameter sources without overlap |
| Passing `List<Movie>` directly into the query | Elements are custom POJOs | Convert to `List<String>` or another driver-supported type |
| Concatenating input values into Cypher | Query is unsafe and hard to reuse | Use named parameters |
| Creating a reactive publisher without subscribing | The query is never executed | Connect the publisher to a subscribed pipeline |
| Using `Map.of()` with null values | The factory forbids nulls | Use a mutable Map and define a clear null policy |

## 14. Self-Check Questions

1. How does `bindAll(Map<String, Object>)` interpret keys and values in the Map?
2. What is the difference between `bindAll(map)` and `bind(map).to("filters")`?
3. When should you use `bind(value).to(name)`?
4. Why do custom POJOs usually require `bind(object).with(Function)`?
5. What data type must a binder function return?
6. If a query uses `$name` and `$movies`, which keys must the binder return?
7. Why should you convert `List<Movie>` to `List<String>` when Cypher only needs movie titles?
8. How does the client handle a parameter name bound twice?
9. Who validates missing or extra named parameters?
10. What is the difference between `bind(object).with(...)` and `fetchAs().mappedBy(...)`?
11. When is a reactive query actually executed?

## References

- [Spring Data Neo4j – Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Neo4jClient.BindSpec API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jClient.BindSpec.html)
- [Neo4jClient.OngoingBindSpec API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jClient.OngoingBindSpec.html)
- [Neo4j Java Driver – Values and types](https://neo4j.com/docs/java-manual/current/data-types/)

## Conclusion

`bindAll(Map<String, Object>)` lets you bind multiple named parameters from a Map, where each key corresponds to a parameter name in Cypher. If a Map needs to be passed as a single value, use `bind(map).to(name)`. For a custom-structured domain object, `bind(object).with(Function)` converts the object into a parameter Map compatible with the Neo4j Java Driver.

Design clear parameter contracts, use keys that match Cypher, convert objects and collections into driver-supported types, and avoid binding duplicate names. Separating input binding from result mapping makes custom `Neo4jClient` queries easier to read, test, and reuse.