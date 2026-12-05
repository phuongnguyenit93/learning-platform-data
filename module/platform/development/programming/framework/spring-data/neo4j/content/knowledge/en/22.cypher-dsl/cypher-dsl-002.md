# Declaring Nodes, Relationships, Conditions, and Parameters in Java

Neo4j Cypher-DSL lets you build Cypher queries using a typed Java API instead of manual string concatenation. You declare nodes, relationships, properties, conditions, and parameters using builders; the result is a `Statement` representing the query's syntax tree (AST). You can then render the statement into a Cypher string or pass it directly to Spring Data Neo4j (SDN) APIs that support Cypher-DSL.

This approach is useful when a query has many conditional branches, relationships, or needs to be assembled dynamically at runtime. It helps reuse query components, reduces structural typos, and keeps input data as parameters. However, Cypher-DSL does not automatically inspect the Neo4j schema to generate Java classes for every label; mapping node entities remains SDN's responsibility.

## 1. How Does Cypher-DSL Work?

Instead of writing a string:

```java
String query = "MATCH (p:Person)-[:ACTED_IN]->(m:Movie) "
    + "WHERE p.name = 'An' RETURN p";
```

you build each part of the statement in Java:

```java
String personName = "An";
Node person = Cypher.node("Person").named("p");
Node movie = Cypher.node("Movie").named("m");
Relationship actedIn = person.relationshipTo(movie, "ACTED_IN");

Statement statement = Cypher.match(actedIn)
    .where(person.property("name").isEqualTo(Cypher.literalOf("An")))
    .returning(person)
    .build();
```

The main steps:

1. Declare the nodes and relationships participating in the query.
2. Obtain properties from nodes or relationships to build conditions.
3. Combine conditions using `and`, `or`, `not`.
4. Declare the `RETURN` clause, ordering, limits, or other required clauses.
5. Call `build()` to produce a complete `Statement`.
6. Render or pass the `Statement` to a compatible execution API.

Intermediate DSL steps are immutable: each builder call returns a new step. Continue using the returned value rather than assuming the previous step object was mutated in place.

## 2. Preparing Dependencies

Cypher-DSL has the Maven artifact `org.neo4j:neo4j-cypher-dsl`. If the project uses Spring Boot or Spring Data dependency management, prefer the BOM-managed version or choose a version compatible with the SDN and Neo4j versions in use.

Example Maven dependency when the project manages versions manually:

```xml
<dependency>
    <groupId>org.neo4j</groupId>
    <artifactId>neo4j-cypher-dsl</artifactId>
    <version>${cypher-dsl.version}</version>
</dependency>
```

The current Cypher-DSL documentation referenced in this article is 2025.3.3. Starting with the 2023.x line, Cypher-DSL requires Java 17 or higher. Some public APIs remain marked as experimental and may change between release lines. Check the Java baseline, dependency tree, and the matching manual version before upgrading; do not copy the latest version into an older project without verifying compatibility.

The examples below use the `org.neo4j.cypherdsl.core` package. Static imports can make the code more concise, but the main examples retain the `Cypher` prefix to make the component-creation API clear.

## 3. Declaring Nodes with `Cypher.node()` and `Cypher.anyNode()`

A node in Cypher-DSL is an expression representing a node pattern in a query, not a node already loaded from the database.

`Cypher.node("Person")` declares a node with the `Person` label. `named("p")` assigns a symbolic name to reuse the node across `MATCH`, `WHERE`, and `RETURN`:

```java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Statement;

Node person = Cypher.node("Person").named("p");

Statement statement = Cypher.match(person)
    .returning(person)
    .build();
```

This statement is rendered into the equivalent Cypher:

```cypher
MATCH (p:`Person`) RETURN p
```

When you do not need to specify a label, use `Cypher.anyNode()` or `Cypher.anyNode("alias")`:

```java
Node source = Cypher.anyNode("source");
Node target = Cypher.anyNode("target");
```

This produces generic patterns `(source)` and `(target)`. `anyNode()` is useful when a query needs to traverse nodes with unknown labels or when building a generic query structure.

Node names should be set explicitly via `named(...)` if you need to reference properties or reuse them across multiple clauses. If unnamed, the renderer may generate a symbolic name automatically; auto-generated names are hard to read and should not be treated as part of an application contract.

## 4. Declaring Relationships and Traversal Direction

Cypher-DSL provides methods on nodes to describe relationship direction:

- `relationshipTo(other, "TYPE")`: relationship from the current node to the target node, producing `()-[:TYPE]->()`.
- `relationshipFrom(other, "TYPE")`: relationship from another source node into the current node, producing `()<-[:TYPE]-()`.
- `relationshipBetween(other, "TYPE")`: undirected relationship, producing `()-[:TYPE]-()`.

Example of a person acting in a movie:

```java
String personName = "An";
Node person = Cypher.node("Person").named("p");
Node movie = Cypher.node("Movie").named("m");

Relationship actedIn = person
    .relationshipTo(movie, "ACTED_IN")
    .named("r");

Statement statement = Cypher.match(actedIn)
    .returning(person, movie, actedIn)
    .build();
```

The generated Cypher looks like:

```cypher
MATCH (p:`Person`)-[r:`ACTED_IN`]->(m:`Movie`)
RETURN p, m, r
```

If starting from a movie to find its director, the `DIRECTED` relationship in the graph points from `Person` to `Movie`. You can declare:

```java
Node movie = Cypher.node("Movie").named("m");
Node director = Cypher.node("Person").named("director");

Relationship directed = movie.relationshipFrom(director, "DIRECTED");

Statement statement = Cypher.match(directed)
    .returning(director.property("name"))
    .build();
```

The result has the form `(m:Movie)<-[:DIRECTED]-(director:Person)`. Choose `relationshipTo` or `relationshipFrom` according to the actual relationship direction in the graph, not based on Java field names.

You can name a relationship and read properties from it:

```java
Node person = Cypher.node("Person").named("p");
Node movie = Cypher.node("Movie").named("m");

Relationship rated = person.relationshipTo(movie, "RATED").named("r");

Statement statement = Cypher.match(rated)
    .returning(person.property("name"), rated.property("rating"))
    .build();
```

`rated.property("rating")` references a property on relationship `r`; `person.property("name")` references a property on node `p`.

## 5. Reading Properties and Creating Conditions

Call `property("name")` on a node or relationship to obtain a property expression. You can then use comparison operators such as `isEqualTo`, `gt`, `gte`, `lt`, `lte`, `isNotEqualTo` to create a condition.

Example finding movies released in the 1990s:

```java
Node movie = Cypher.node("Movie").named("m");
var released = movie.property("released");

Statement statement = Cypher.match(movie)
    .where(released.gte(Cypher.literalOf(1990))
        .and(released.lt(Cypher.literalOf(2000)))
    )
    .returning(movie.property("title"))
    .build();
```

Equivalent condition:

```cypher
WHERE m.released >= 1990 AND m.released < 2000
```

Conditions can be combined with `.and(...)`, `.or(...)`, or wrapped with `Cypher.not(...)`:

```java
Node person = Cypher.node("Person").named("p");

var name = person.property("name");
var age = person.property("age");

var condition = name.isEqualTo(Cypher.literalOf("An"))
    .or(age.gte(Cypher.literalOf(30)));

Statement statement = Cypher.match(person)
    .where(Cypher.not(condition))
    .returning(person)
    .build();
```

Extract sub-expressions into variables when conditions become long or are reused. This makes the Java code reflect the logical structure of the query and makes each branch easier to inspect.

## 6. Combining Multiple Nodes and Relationships in a Pattern

A graph query often requires chaining multiple relationships. You can build a pattern by chaining relationship builders:

```java
Node person = Cypher.node("Person").named("p");
Node movie = Cypher.anyNode("m");
Node coActor = Cypher.anyNode("coActor");

var path = person.relationshipTo(movie, "ACTED_IN")
    .relationshipFrom(coActor, "ACTED_IN");

Statement statement = Cypher.match(path)
    .where(person.property("name").isEqualTo(Cypher.literalOf("An")))
    .returning(coActor.property("name"))
    .build();
```

The generated pattern looks like:

```cypher
MATCH (p:`Person`)-[:`ACTED_IN`]->(m)<-[:`ACTED_IN`]-(coActor)
WHERE p.name = 'An'
RETURN coActor.name
```

When a query has multiple independent patterns, pass the patterns to `Cypher.match(...)` using the builder API. Assign symbolic names to nodes used in conditions or return projections to avoid confusion between variables in the graph pattern.

## 7. Using Parameters Instead of Dynamic Literals

For input data such as names, IDs, years, statuses, or search keywords, use Cypher parameters. Cypher-DSL offers common approaches:

- `Cypher.parameter("name")`: creates a named placeholder rendered as `$name`.
- `Cypher.parameter("name", value)` or `.withValue(value)`: creates a placeholder and binds a value for the DSL to collect in its parameter catalog.
- `Cypher.anonParameter(value)`: creates an anonymous parameter with a DSL-generated name.

Example with a named parameter:

```java
String personName = "An";
Node person = Cypher.node("Person").named("p");

Statement statement = Cypher.match(person)
    .where(person.property("name")
        .isEqualTo(Cypher.parameter("personName", personName)))
    .returning(person)
    .build();
```

The query renders with `$personName`; the value is not concatenated into the Cypher string:

```cypher
MATCH (p:`Person`) WHERE p.name = $personName RETURN p
```

After building, the statement provides parameter information:

```java
import java.util.Collection;
import java.util.Map;

import org.neo4j.cypherdsl.core.Statement;

String cypher = statement.getCypher();
Collection<String> parameterNames = statement.getCatalog().getParameterNames();
Map<String, Object> parameterValues = statement.getCatalog().getParameters();
```

`getParameterNames()` lists all placeholders in the statement, including those without an attached value. `getParameters()` contains only parameters that have a value. When executing the statement, ensure all required placeholders are supplied with values according to the execution API in use.

For values coming from a Java variable that do not need a fixed name, you can use an anonymous parameter:

```java
String personName = "An";
Node person = Cypher.node("Person").named("p");

var condition = person.property("name")
    .isEqualTo(Cypher.anonParameter(personName));
```

Cypher-DSL generates a parameter name and stores the corresponding value in the catalog. This is helpful when assembling many dynamic conditions without manually managing parameter names.

## 8. Distinguishing `parameter(...)` and `literalOf(...)`

These two APIs serve different purposes:

| API | How it renders | When to use |
| --- | --- | --- |
| `Cypher.parameter("name", value)` | Placeholder `$name` with value stored in parameter catalog | Input data or values that vary across calls |
| `Cypher.anonParameter(value)` | Auto-generated placeholder with value in catalog | Input data when manual naming is unnecessary |
| `Cypher.literalOf(value)` | Literal written directly inside the Cypher query | Fixed constants in query structure or illustrative examples |

Do not use `literalOf` to embed user-provided strings into a query. Parameters separate the command from the data, reduce injection risk, and allow Neo4j to reuse execution plans better.

Cypher parameters apply to values. Certain structural parts of a query such as property names cannot be replaced by regular parameters. If you need dynamic structure, use the appropriate DSL API or constrain input via an allow-list; never concatenate Cypher strings arbitrarily.

## 9. Complete Example: Finding Actors in Movies by Conditions

The following example combines nodes, relationships, properties, conditions, and parameters. The query finds people who acted in movies released from a given year onward, while filtering by the person's name:

```java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Relationship;
import org.neo4j.cypherdsl.core.Statement;

public class MovieStatements {

    public static Statement findActors(String personName, int minYear) {
        Node person = Cypher.node("Person").named("p");
        Node movie = Cypher.node("Movie").named("m");
        Relationship actedIn = person
            .relationshipTo(movie, "ACTED_IN")
            .named("r");

        return Cypher.match(actedIn)
            .where(person.property("name")
                    .isEqualTo(Cypher.parameter("personName", personName))
                .and(movie.property("released")
                    .gte(Cypher.parameter("minYear", minYear)))
            )
            .returningDistinct(person)
            .build();
    }
}
```

The resulting Cypher looks like:

```cypher
MATCH (p:`Person`)-[r:`ACTED_IN`]->(m:`Movie`)
WHERE (p.name = $personName AND m.released >= $minYear)
RETURN DISTINCT p
```

Parameters are retrieved from the statement:

```java
import java.util.Map;

Statement statement = MovieStatements.findActors("An", 2000);

String cypher = statement.getCypher();
Map<String, Object> parameters = statement.getCatalog().getParameters();
```

`cypher` contains placeholders, while `parameters` holds the pairs `personName = "An"` and `minYear = 2000`. There is no need to concatenate values into the query.

## 10. Rendering a Statement to a Cypher String

Cypher-DSL builds an AST; `Renderer` converts the AST into a string:

```java
import org.neo4j.cypherdsl.renderer.Renderer;
import org.neo4j.cypherdsl.core.Statement;

Statement statement = MovieStatements.findActors("An", 2000);
Renderer renderer = Renderer.getDefaultRenderer();
String cypher = renderer.render(statement);
```

The default renderer escapes labels and relationship types with backticks, e.g., `Person` becomes `` `Person` ``. This is intentional behavior so names are handled consistently. You can configure a different renderer, but you should only disable escaping when there is a reason and label/type names are controlled.

Rendering only produces a Cypher string; it does not connect to or execute queries. To execute, pass the statement to `Neo4jTemplate` or an SDN executor, or pass the string along with the parameter map to the Neo4j Java Driver/`Neo4jClient`.

### Choosing a Dialect for the Neo4j Version

Cypher-DSL provides dialects to adjust how certain functions and syntax are rendered according to the server version. The 2025.3.3 manual states that the default dialect targets Neo4j 4.4 and earlier, and `Dialect.NEO4J_5` targets Neo4j 5. For SDN applications, the getting-started guide recommends explicitly configuring the dialect instead of relying on the default:

```java
import org.neo4j.cypherdsl.core.renderer.Configuration;
import org.neo4j.cypherdsl.core.renderer.Dialect;
import org.springframework.context.annotation.Bean;

@Bean
Configuration cypherDslConfiguration() {
    return Configuration.newConfig()
        .withDialect(Dialect.NEO4J_5)
        .build();
}
```

Choose the dialect matching the actual Neo4j version. If the project still supports Neo4j 4, verify the generated syntax on both environments before changing the configuration.

## 11. Integrating `Statement` with Spring Data Neo4j

From SDN 6 onward, `Statement` can be used directly with `Neo4jTemplate` and `ReactiveNeo4jTemplate`. Imperative example:

```java
import java.util.Collection;

import org.neo4j.cypherdsl.core.Statement;
import org.springframework.data.neo4j.core.Neo4jTemplate;

public class PersonSearchService {

    private final Neo4jTemplate neo4jTemplate;

    public PersonSearchService(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    public Collection<Person> findActors(String name, int minYear) {
        Statement statement = MovieStatements.findActors(name, minYear);
        return neo4jTemplate.findAll(statement, Person.class);
    }
}
```

`Neo4jTemplate` uses SDN's mapping metadata to convert returned nodes into `Person` entities. Parameter values declared in the statement via Cypher-DSL travel with the statement upon execution.

When using repositories, you can add `CypherdslStatementExecutor<T>` to execute dynamic statements:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.support.CypherdslConditionExecutor;
import org.springframework.data.neo4j.repository.support.CypherdslStatementExecutor;

public interface PersonRepository extends
        Neo4jRepository<Person, String>,
        CypherdslConditionExecutor<Person>,
        CypherdslStatementExecutor<Person> {
}
```

The two executors are independent fragments; extend only the fragment that matches your needs. The example above extends both to illustrate both capabilities.

The executor provides methods such as `findOne` and `findAll` accepting a `Statement` or corresponding builder step; projection overloads also take a projection type. If you only need to add dynamic conditions to SDN-generated queries, you can use `CypherdslConditionExecutor<T>`. For reactive repositories, use `ReactiveCypherdslStatementExecutor<T>` or `ReactiveCypherdslConditionExecutor<T>` accordingly.

The two integration styles serve different purposes:

- `CypherdslConditionExecutor`: SDN still generates the query based on mapping/repository definitions; Cypher-DSL conditions are appended to that query.
- `CypherdslStatementExecutor`: the application supplies a complete statement, and the executor maps results to the requested domain type or projection.

## 12. Building Dynamic Conditions from Input

A major benefit of the DSL is adding conditions only when a parameter has a value. Example filter searching people by name and optional status:

```java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Condition;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Statement;

public class DynamicPersonQueries {

    public static Statement findPeople(String term, String status) {
        Node person = Cypher.node("Person").named("p");
        Condition condition = person.property("name")
            .contains(Cypher.parameter("term", term));

        if (status != null) {
            condition = condition.and(
                person.property("status")
                    .isEqualTo(Cypher.parameter("status", status))
            );
        }

        return Cypher.match(person)
            .where(condition)
            .returning(person)
            .build();
    }
}
```

When `status` is null, the query contains neither the status condition nor the `status` parameter. When a value is present, both the condition and the parameter are added to the statement. This is usually clearer than writing a condition like `status IS NULL OR ...` when the true intent is to omit the filter if no input is provided.

If multiple filters can be toggled on and off, extract condition creation into small helper functions and compose only permitted conditions. Never use property names or relationship types directly from a request without validation.

## 13. Static Metamodel and Annotation Processor

In basic examples, labels and properties are passed as strings like `"Person"`, `"name"`, or `"ACTED_IN"`. This is easy to start with, though typos can still occur as the domain model grows.

Cypher-DSL includes an annotation processor for SDN to generate a static metamodel from `@Node` and `@RelationshipProperties` classes. The metamodel lets you reference labels and properties via generated Java constants or expressions instead of repeating strings. This is an optional addition for larger projects; configure the processor with the matching version and note the processor's documented limitations. A metamodel is not required to use Cypher-DSL.

## 14. Common Mistakes

| Issue | Cause | How to fix |
| --- | --- | --- |
| Query does not reference the right node | Unnamed node or mismatched symbolic name | Use `named("p")` and reuse the same `Node` variable |
| Relationship points in the wrong direction | Confused `relationshipTo` with `relationshipFrom` | Check the actual relationship direction in the graph |
| Condition cannot be used in `where` | Mistook a property expression for a condition | Create a condition from comparisons such as `isEqualTo`, `gte` |
| Input value appears directly in the query | Used `literalOf` for runtime data | Use `parameter` or `anonParameter` |
| Query has `$name` but no value | Created a placeholder without binding a parameter | Attach a value via `parameter(name, value)` or `.withValue(...)` |
| Query renders but cannot execute | Mistook `Renderer` for an executor | Use `Neo4jTemplate`, a repository executor, `Neo4jClient`, or the driver |
| Cypher incompatible with server | Default dialect does not match server | Configure the Cypher-DSL dialect for your Neo4j version |
| DSL API missing in dependencies | Incompatible Cypher-DSL and SDN versions | Check the BOM, dependency tree, and version-matched manual |

## 15. Checklist When Building Queries with Cypher-DSL

1. Declare nodes using `Cypher.node(label)` or `Cypher.anyNode()`.
2. Assign symbolic names to nodes/relationships referenced in multiple places.
3. Use `relationshipTo`, `relationshipFrom`, or `relationshipBetween` in the proper direction.
4. Access properties from the right node or relationship.
5. Combine conditions with `and`, `or`, `not` according to business logic.
6. Use parameters for runtime data; use literals only for intentional constants.
7. Call `build()` to produce a complete `Statement`.
8. Obtain both the query and parameter catalog from the same statement to avoid placeholder/value mismatches.
9. Choose the proper execution path: render + driver/`Neo4jClient`, `Neo4jTemplate`, or repository executor.
10. Verify dialect and version compatibility with the Neo4j server.

## Conclusion

Cypher-DSL represents queries as Java objects: `Cypher.node()` creates node patterns, `relationshipTo`/`relationshipFrom`/`relationshipBetween` create relationships, `property()` accesses properties, comparisons build conditions, and `parameter()` keeps input data outside the query string. After `build()`, `Statement` holds both the AST and parameter catalog; it can be rendered with `Renderer` or passed directly to `Neo4jTemplate` and SDN's Cypher-DSL repository executors. Use parameters for runtime data, align relationship directions with the graph, and keep query building cleanly separated from execution.

## References

- [The Neo4j Cypher-DSL Manual 2025.3.3](https://neo4j.github.io/cypher-dsl/2025.3.3/)
- [Spring Data Neo4j 8.1.1 — Spring Data Neo4j Extensions](https://docs.spring.io/spring-data/neo4j/reference/repositories/sdn-extension.html)
- [Spring Data Neo4j — Getting Started and Cypher-DSL Configuration](https://docs.spring.io/spring-data/neo4j/reference/getting-started.html)
