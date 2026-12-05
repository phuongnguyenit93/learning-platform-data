# Constructor DTOs and Java Records

When a use case only needs a few data fields from Neo4j, loading the entire entity graph is often unnecessary. Spring Data Neo4j (SDN) allows queries to return DTOs to represent the exact data a service or API needs. A DTO class can be instantiated via a constructor; Java records provide a concise way to write immutable DTOs with a canonical constructor derived from the record components.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer through node entities, relationships, repositories, and Cypher queries. The examples use `Person`, `Movie`, and `ACTED_IN` to build movie statistics results, then map the results to DTO classes and Java records using repository `@Query` methods or `Neo4jClient`.

## 1. How does a DTO differ from an entity?

An SDN entity describes a node in the graph and may contain relationships to other nodes. A DTO describes the data shape for a specific task, such as a statistics row or data displayed on a screen.

| Criterion | SDN Entity | DTO |
|---|---|---|
| Purpose | Represents a node and relationships in the persistence model | Holds data needed for a use case |
| Common annotations | `@Node`, `@Relationship` | Usually needs no persistence annotations |
| Data | Node properties and mapped relationships | Fields returned by the query |
| Saving via repository | Can use `save()` if the entity is configured properly | Not directly persistable by default |
| Design | Driven by the graph/domain model | Driven by read or response requirements |

For example, `Movie` is a node entity with `title`, `released`, and relationships. A statistics screen might only need the movie title, release year, and actor count. `MovieSummary` is a better-fitting DTO because there is no need to load the full list of `Person` entities.

## 2. Cypher results must match the DTO

Start from the business question: which fields does each result row need to provide? For example, counting the distinct actors for each movie:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN m.title AS title,
       m.released AS released,
       count(DISTINCT p) AS actorCount
ORDER BY released DESC, title ASC;
```

Each row has three fields:

| Alias in Cypher | Meaning | Expected Java type |
|---|---|---|
| `title` | Movie title | `String` |
| `released` | Release year | `Integer` |
| `actorCount` | Distinct actor count | `Long` |

Alias names act as the contract between the query and the DTO. With constructor mapping, name parameters or record components to match the aliases returned by the query. Whenever you rename an alias, update the DTO or manual mapping at the same time.

## 3. DTO class with constructor

A DTO class can use `final` fields and a constructor accepting all required data:

```java
public class MovieSummary {

    private final String title;
    private final Integer released;
    private final Long actorCount;

    public MovieSummary(
            String title,
            Integer released,
            Long actorCount) {
        this.title = title;
        this.released = released;
        this.actorCount = actorCount;
    }

    public String getTitle() {
        return title;
    }

    public Integer getReleased() {
        return released;
    }

    public Long getActorCount() {
        return actorCount;
    }
}
```

Constructor parameters are mapped from query results by property name. Therefore, `title`, `released`, and `actorCount` must match the Cypher aliases. Parameter types must also be compatible with the returned values. Use wrapper types like `Integer` and `Long` if values may be absent or `null`.

The repository can declare a method returning the DTO:

```java
public interface MovieRepository extends Neo4jRepository<Movie, Long> {

    @Query("""
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        RETURN m.title AS title,
               m.released AS released,
               count(DISTINCT p) AS actorCount
        ORDER BY released DESC, title ASC
        """)
    List<MovieSummary> findMovieSummaries();
}
```

Here SDN maps each result row into a `MovieSummary` via its constructor. `MovieSummary` does not need `@Node`, because it does not represent a `Movie` node for persistence; it is simply the result shape returned by the repository method.

### 3.1. Constructor parameter names

Spring Data needs to read parameter names to match them with result properties. For regular DTO classes, enable the compiler option that preserves Java parameter names (`-parameters`). Otherwise, reflection may only see names like `arg0`, `arg1`, preventing constructor mapping from identifying the corresponding fields.

With Maven, configure the compiler plugin:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
```

With Gradle:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['-parameters']
}
```

Another option is to supply property names using Java Beans' `@ConstructorProperties`:

```java
import java.beans.ConstructorProperties;

@ConstructorProperties({"title", "released", "actorCount"})
public MovieSummary(String title, Integer released, Long actorCount) {
    this.title = title;
    this.released = released;
    this.actorCount = actorCount;
}
```

The order of names in the annotation must match the order of constructor parameters. Do not use this annotation to select a constructor when a class has multiple constructors; its purpose is to provide property names for parameters.

### 3.2. Multiple constructors and @PersistenceCreator

If a DTO has multiple constructors, explicitly specify which constructor Spring Data should use to instantiate the object with `@PersistenceCreator` from Spring Data Commons:

```java
import org.springframework.data.annotation.PersistenceCreator;

public class MovieSummary {

    private final String title;
    private final Integer released;
    private final Long actorCount;

    @PersistenceCreator
    public MovieSummary(
            String title,
            Integer released,
            Long actorCount) {
        this.title = title;
        this.released = released;
        this.actorCount = actorCount;
    }

    public MovieSummary(String title, Integer released) {
        this(title, released, 0L);
    }
}
```

The three-argument constructor is the persistence creator because it receives all data from the query. The two-argument constructor is a convenience for application code. Explicit marking avoids forcing Spring Data to infer among multiple ways to create the object.

Do not add convenience constructors unless they provide clear value. A single all-arguments constructor is usually the simplest choice for an immutable DTO.

## 4. Java records as concise immutable DTOs

Java records fit DTOs well because the record components define the data, accessors, and canonical constructor. For example:

```java
public record MovieSummary(
        String title,
        Integer released,
        Long actorCount) {
}
```

This record is equivalent in data semantics to a DTO class with three fields, a constructor, and accessors. The component names `title`, `released`, and `actorCount` are stored in the record's metadata, so they do not depend on the `-parameters` compiler flag the way a regular DTO class does.

The repository uses the same Cypher query:

```java
public interface MovieRepository extends Neo4jRepository<Movie, Long> {

    @Query("""
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        RETURN m.title AS title,
               m.released AS released,
               count(DISTINCT p) AS actorCount
        ORDER BY released DESC, title ASC
        """)
    List<MovieSummary> findMovieSummaries();
}
```

SDN can use the canonical constructor to instantiate the record from query values. Each alias must match the component name and data types must be compatible. Records do not need setters or a no-arg constructor.

Java records have been supported since Java 16. Ensure the JDK and the project's source/target configuration allow records; projects running on older Java baselines need to use regular DTO classes.

## 5. Compact constructors for validating record data

Records allow declaring a compact constructor to validate or normalize data before creating an instance:

```java
public record MovieSummary(
        String title,
        Integer released,
        Long actorCount) {

    public MovieSummary {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title is required");
        }
        if (actorCount != null && actorCount < 0) {
            throw new IllegalArgumentException("actorCount must not be negative");
        }
    }
}
```

A compact constructor does not redeclare the parameter list; Java provides the components automatically. After validation completes, the compiler assigns the parameters to the corresponding components.

Only place invariants that apply across all record creation sources inside a compact constructor. If database data can be valid even when a field is `null`, do not enforce a required check that causes mapping to fail. When default values are needed, clearly define the business rule and avoid masking unexpectedly missing data.

## 6. Comparing DTO classes and Java records

| Criterion | DTO class | Java record |
|---|---|---|
| Syntax | More boilerplate code | Concise |
| Constructor | Explicitly declared | Auto-generated canonical constructor |
| Accessor | Typically getter `getTitle()` | Accessor `title()` |
| Immutability | Requires `final` fields, no setters | Shallowly immutable by component by default |
| Multiple constructors | Can annotate with `@PersistenceCreator` | Can add secondary constructors; canonical constructor remains primary |
| Parameter names | Requires parameter name metadata or `@ConstructorProperties` | Component names are built into record metadata |
| Input validation | Regular constructor | Can use a compact constructor |
| Java version | Works on Java versions supporting regular classes | Requires Java 16 or later |

Choose a record when the DTO is a concise, immutable data structure and the project uses Java 16+. Choose a class when compatibility with an older Java baseline is required, when inheritance is needed, or when object creation has a more complex lifecycle. Both can serve as query results; neither automatically becomes a Neo4j entity.

## 7. Mapping relationship data into a flat DTO

DTOs are especially useful when query results combine data from multiple nodes or relationships. For example, a list of actors along with the number of movies they appeared in:

```cypher
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN p.personId AS personId,
       p.name AS personName,
       count(DISTINCT m) AS movieCount
ORDER BY movieCount DESC, personName ASC;
```

DTO record:

```java
public record PersonActivity(
        String personId,
        String personName,
        Long movieCount) {
}
```

Repository:

```java
@Query("""
    MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
    RETURN p.personId AS personId,
           p.name AS personName,
           count(DISTINCT m) AS movieCount
    ORDER BY movieCount DESC, personName ASC
    """)
List<PersonActivity> findPersonActivity();
```

This result does not require loading the list of `Movie` entities or each person's `ActingCredit` objects. Neo4j performs the count; SDN only maps the three returned fields into the DTO. This reduces the amount of data transferred to the application and clarifies the result contract.

If you need a list of movies inside the DTO, you can use `collect(m.title) AS movieTitles` and a `List<String> movieTitles` component, though you should verify which collection types are supported by mapping in your version.

## 8. When to use @Query and when to use Neo4jClient?

A repository with `@Query` fits well when the Cypher query has a fixed structure and the returned DTO type is known:

```java
@Query("""
    MATCH (m:Movie)
    WHERE m.released >= $fromYear
    OPTIONAL MATCH (p:Person)-[:ACTED_IN]->(m)
    RETURN m.title AS title,
           m.released AS released,
           count(DISTINCT p) AS actorCount
    ORDER BY released DESC
    """)
List<MovieSummary> findRecentMovies(Integer fromYear);
```

The query still returns movies without actors thanks to `OPTIONAL MATCH`; `count(DISTINCT p)` yields `0` in that case. The three aliases continue to match `MovieSummary`'s constructor.

`Neo4jClient` is suitable when you need fine-grained mapping control, dynamic queries, or complex data transformations:

```java
List<MovieSummary> summaries = neo4jClient.query("""
        MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
        RETURN m.title AS title,
               m.released AS released,
               count(DISTINCT p) AS actorCount
        ORDER BY released DESC, title ASC
        """)
    .fetchAs(MovieSummary.class)
    .mappedBy((typeSystem, record) -> new MovieSummary(
        record.get("title").asString(),
        record.get("released").asInt(),
        record.get("actorCount").asLong()
    ))
    .all();
```

With `mappedBy`, the application constructs the DTO itself from `Record`; matching aliases to the constructor is therefore written explicitly in the callback. This is useful when you need to rename fields, handle null values, convert types, or combine multiple columns according to custom rules.

When a value may be `null`, check `record.get("...").isNull()` before calling `asString()`, `asInt()`, or `asLong()`. Do not use primitive types in a DTO if the query can return `null` for that component.

## 9. Common errors when mapping constructor DTOs

| Error | Cause | Resolution |
|---|---|---|
| Constructor parameter does not match alias | Parameter name differs from result column name | Align alias and parameter/component name |
| Parameter names become `arg0`, `arg1` | Compiler does not retain parameter names | Enable `-parameters` or use `@ConstructorProperties` |
| DTO has multiple constructors and the wrong one is chosen | No persistence creator specified | Mark the appropriate constructor with `@PersistenceCreator` |
| Incompatible Java type | For example, query returns an integer but DTO expects an incompatible type | Choose a compatible type and verify mapping conversion |
| Using a primitive for a nullable field | Primitives cannot represent `null` | Use wrapper types such as `Integer`, `Long`, `Double` |
| Record component does not match alias | SDN cannot find a value to pass to the canonical constructor | Rename the alias or component name for consistency |
| Treating a DTO like an entity | DTO lacks required node/ID metadata | Use DTOs for results; switch to an entity when persisting |
| DTO has many fields but query returns only a subset | Constructor does not receive enough data | Add aliases or design a smaller DTO |
| Using records on an unsupported JDK | Incompatible Java source/target version | Upgrade the baseline or use a DTO class |

## 10. Workflow for designing result DTOs

1. Identify which data fields the use case requires.
2. Write Cypher that returns exactly those fields with clear aliases.
3. Choose a DTO class or Java record based on your Java baseline and design requirements.
4. Align aliases with constructor parameter names or record component names.
5. Check data types, null values, and collections.
6. If the DTO class has multiple constructors, mark the persistence creator.
7. Use repository `@Query` when convention-based mapping suffices; use `Neo4jClient` when manual mapping is needed.
8. Test empty results, null values, multiple rows, and incomplete relationship data.

## 11. Practice exercises

1. Create a `MovieSummary` DTO class with `title`, `released`, `actorCount`, and a corresponding constructor.
2. Write a Cypher query counting the number of actors per movie; name aliases to match the constructor.
3. Create a repository method `findMovieSummaries()` returning `List<MovieSummary>`.
4. Disable `-parameters`, observe its impact on constructor mapping, and fix it using the compiler option or `@ConstructorProperties`.
5. Add a convenience constructor to `MovieSummary` and mark the persistence constructor with `@PersistenceCreator`.
6. Convert the DTO class into `record MovieSummary(...)` and compare the amount of code required.
7. Add a compact constructor to validate `title` and `actorCount`; determine when `null` should be accepted.
8. Use `Neo4jClient.fetchAs(...).mappedBy(...)` to map the same query into the record.
9. Write a `PersonActivity` DTO from an aggregate query and explain why loading the full entity graph is unnecessary.

Upon completion, you should know how to design constructor DTOs to match Cypher aliases, when `@PersistenceCreator` is needed, how Java records use the canonical constructor, and when to choose automatic repository mapping versus explicit mapping with `Neo4jClient`. These skills help the read layer of Spring Data Neo4j return concise, clear data tailored to each use case.
