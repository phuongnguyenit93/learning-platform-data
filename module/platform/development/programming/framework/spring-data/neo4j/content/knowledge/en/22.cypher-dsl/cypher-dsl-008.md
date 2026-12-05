# Rendering Cypher, Passing Parameters, and Checking Dialect Compatibility

Cypher-DSL lets you build Neo4j queries using a strongly typed Java API instead of manually concatenating Cypher strings. After building the expression tree and finalizing the `Statement`, the application uses `Renderer` to convert the statement into a Cypher query. Parameters are kept separate from the command and bound at execution time via the Neo4j Java Driver or `Neo4jClient`.

Successfully rendering a query does not guarantee that the target Neo4j server supports every syntax construct in that query. You must select a dialect matching the server version, inspect the generated Cypher string, and run integration tests against the exact Neo4j version your application deploys to.

## 1. Roles of Statement, Renderer, and Dialect

The basic workflow with Cypher-DSL consists of three parts:

1. **Building the Statement:** describe nodes, relationships, conditions, projections, and result ordering using the Java API.
2. **Rendering:** use `Renderer` to convert the statement into a Cypher string while preserving parameter placeholders.
3. **Execution:** bind values to placeholders and send the command to Neo4j.

`Statement` represents the query structure. `Renderer` determines how that structure is formatted as Cypher text. `Dialect` informs the renderer of the target Neo4j version or syntax family so it chooses compatible rendering rules.

The renderer only generates the query string. It does not connect to the server, verify permissions, check data, or guarantee that the query will execute successfully against the database.

## 2. Declaring Dependencies

If the application uses Cypher-DSL directly, declare the `org.neo4j:neo4j-cypher-dsl` library in your build. Maven example:

```xml
<dependency>
    <groupId>org.neo4j</groupId>
    <artifactId>neo4j-cypher-dsl</artifactId>
    <version>${neo4j-cypher-dsl.version}</version>
</dependency>
```

`neo4j-cypher-dsl.version` is a project-managed property; choose a version compatible with your Java, Spring Data Neo4j, and Neo4j Java Driver versions. If your project uses dependency management or a BOM, follow the centrally managed version configuration rather than bumping a single dependency independently.

Cypher-DSL and Spring Data Neo4j have independent release cycles. The fact that an SDN starter brings in a version of the library transitively does not mean your application can call arbitrary Cypher-DSL APIs directly without declaring an explicit compatible dependency.

## 3. Building a Statement with the Java API

Example query finding a person by name. We declare a `Person` node, give it the symbolic name `p`, create a comparison condition with a named parameter `name`, and return the node:

```java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Statement;

Node person = Cypher.node("Person").named("p");

Statement statement = Cypher.match(person)
        .where(person.property("name")
                .isEqualTo(Cypher.parameter("name")))
        .returning(person)
        .build();
```

The statement represents a query semantically equivalent to Cypher:

```cypher
MATCH (p:Person)
WHERE p.name = $name
RETURN p
```

The key point is that `Cypher.parameter("name")` creates the placeholder `$name`. The actual value is not embedded into the command during statement construction. As a result, the same statement can be reused with different names.

Cypher-DSL provides APIs for nodes, relationships, properties, conditions, and many Cypher expressions. When a query grows long, split statement creation into business-named methods so the Java code clearly conveys the query's purpose.

## 4. Rendering a Statement to Cypher

`Renderer` converts a `Statement` into text. You can use the default renderer or configure an explicit renderer:

```java
import org.neo4j.cypherdsl.core.renderer.Configuration;
import org.neo4j.cypherdsl.core.renderer.Dialect;
import org.neo4j.cypherdsl.core.renderer.Renderer;

Configuration configuration = Configuration.newConfig()
        .withDialect(Dialect.NEO4J_5)
        .build();

Renderer renderer = Renderer.getRenderer(configuration);
String cypher = renderer.render(statement).getCypher();
```

`cypher` is the text command containing the `$name` placeholder. Rendering does not substitute placeholders with input data. Values are bound at execution time.

Within an application, you can configure the renderer once for the deployment environment's dialect and reuse it. Avoid scattering different renderer configurations across multiple services, as queries in the same application might render with inconsistent syntax.

### Default Renderer vs. Explicit Renderer

`Renderer.getDefaultRenderer()` is suitable when the Cypher-DSL version's default dialect matches your target environment and the application needs no custom configuration. When you need to support a specific Neo4j version, create a `Configuration` with an explicit dialect.

Do not rely on the default renderer if your system spans multiple Neo4j environments with different versions. Explicit configuration makes the target syntax version immediately visible to reviewers.

## 5. Binding Named Parameters at Execution Time

After rendering, pass values to placeholders using `Neo4jClient`. The name in `.to("name")` must match the name in `Cypher.parameter("name")`; do not include the `$` prefix in the bind name string.

```java
import java.util.List;

import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Statement;
import org.neo4j.cypherdsl.core.renderer.Renderer;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonSearchRepository {

    private final Neo4jClient neo4jClient;
    private final Renderer renderer;

    public PersonSearchRepository(Neo4jClient neo4jClient, Renderer renderer) {
        this.neo4jClient = neo4jClient;
        this.renderer = renderer;
    }

    public List<String> findPersonIdsByName(String name) {
        Node person = Cypher.node("Person").named("p");
        Statement statement = Cypher.match(person)
                .where(person.property("name")
                        .isEqualTo(Cypher.parameter("name")))
                .returning(person)
                .build();

        String cypher = renderer.render(statement).getCypher();

        return neo4jClient.query(cypher)
                .bind(name).to("name")
                .fetchAs(String.class)
                .mappedBy((typeSystem, record) -> record.get("p")
                        .asNode()
                        .get("personId")
                        .asString())
                .all();
    }
}
```

This example illustrates the full flow: building a statement, rendering to Cypher, binding `name`, and mapping results. In a real project, expose the renderer as a shared bean rather than creating one per repository, and use an entity or projection appropriate to the use case. The mapping snippet above assumes every `Person` node has a string `personId` property.

If the statement also declares `$name` and `$minimumAge` placeholders, bind each parameter by its corresponding name:

```java
neo4jClient.query(cypher)
        .bind(name).to("name")
        .bind(minimumAge).to("minimumAge")
        .fetchAs(String.class)
        .mappedBy((typeSystem, record) -> record.get("p")
                .asNode().get("personId").asString())
        .all();
```

Keeping parameters separate from the Cypher query prevents user values from being interpreted as query syntax. Never concatenate names, emails, or request data into rendered Cypher text.

## 6. Named Parameters and Literal Values

For data coming from requests or external sources, prefer parameters:

```java
person.property("name").isEqualTo(Cypher.parameter("name"))
```

Parameters allow the same statement to be reused with varying values. They also give the query plan cache a chance to reuse plans when the query structure remains unchanged.

Literals are appropriate for application-controlled constants that are genuinely fixed parts of the query structure. Never use literals to embed user-supplied data into Cypher. If you need dynamic labels, relationship types, or property keys, select them from a code-level allow-listed set of identifiers; regular parameters are for values, not arbitrary structural Cypher substitution.

## 7. Selecting a Dialect Matching the Target Neo4j Version

The dialect specifies the syntax set the renderer targets. For example, when deploying on Neo4j 5, you can configure `Dialect.NEO4J_5`:

```java
Configuration neo4j5Configuration = Configuration.newConfig()
        .withDialect(Dialect.NEO4J_5)
        .build();

Renderer neo4j5Renderer = Renderer.getRenderer(neo4j5Configuration);
```

If the application must remain compatible with a Neo4j 4.x version and your Cypher-DSL version provides the corresponding dialect, you can configure the Neo4j 4 dialect:

```java
Configuration neo4j4Configuration = Configuration.newConfig()
        .withDialect(Dialect.NEO4J_4)
        .build();

Renderer neo4j4Renderer = Renderer.getRenderer(neo4j4Configuration);
```

Dialect names and renderer capabilities can change between Cypher-DSL versions. Inspect the enum and documentation for the exact dependency version locked in your project. Never copy a dialect name from another version's example without verifying it exists in your current dependency.

Choosing an older dialect does not automatically make all newer syntax compatible. If a statement uses a feature the target server does not support, the query can still fail. A dialect is a rendering guide, not an emulator of the entire Neo4j server's capabilities.

## 8. Inspecting Rendered Output

Inspect the statement after rendering to catch structural mistakes before sending it to the database. For the example query, you can assert the key components:

```java
String cypher = renderer.render(statement).getCypher();

assertThat(cypher).contains("MATCH");
assertThat(cypher).contains("Person");
assertThat(cypher).contains("$name");
assertThat(cypher).contains("RETURN");
assertThat(cypher).doesNotContain("Lan");
```

Assertions should focus on semantics and key placeholders, avoiding brittle dependence on whitespace or line breaks formatted by the renderer. If the project maintains Cypher snapshots, pin the Cypher-DSL version and proactively update snapshots when upgrading the library.

Checking the rendered string does not prove the Neo4j server will accept the query. It only confirms that the Java code produced the expected text.

## 9. Multi-Layered Dialect Compatibility Testing

To reduce the risk of differences between development and production environments, split verification into layers:

1. **Statement unit tests:** verify the statement structure is constructed properly from the Java API.
2. **Render tests:** render with the target dialect and verify placeholders, labels, relationship types, expressions, and key clause ordering.
3. **Integration tests:** run the rendered Cypher against the exact Neo4j version(s) the application supports.
4. **Upgrade compatibility tests:** re-run a representative query suite when changing Neo4j or Cypher-DSL versions.

Example unit test for the renderer:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Statement;
import org.neo4j.cypherdsl.core.renderer.Configuration;
import org.neo4j.cypherdsl.core.renderer.Dialect;
import org.neo4j.cypherdsl.core.renderer.Renderer;

class PersonStatementTest {

    @Test
    void rendersNamedParameterForNeo4j5() {
        Node person = Cypher.node("Person").named("p");
        Statement statement = Cypher.match(person)
                .where(person.property("name")
                        .isEqualTo(Cypher.parameter("name")))
                .returning(person)
                .build();

        Renderer renderer = Renderer.getRenderer(
                Configuration.newConfig()
                        .withDialect(Dialect.NEO4J_5)
                        .build());

        String cypher = renderer.render(statement).getCypher();

        assertThat(cypher).contains("MATCH", "Person", "$name", "RETURN");
    }
}
```

This unit test confirms the renderer generates a named parameter using the selected dialect. It does not start Neo4j and does not prove runtime query validity.

Integration tests need to send the exact Cypher query and parameters to a Neo4j server whose version is in the application's support matrix. You can use Neo4j Testcontainers or a dedicated test environment. Test data should cover nodes with and without optional properties, traversed relationships, and edge cases real queries encounter.

If the application supports multiple Neo4j versions, run the same integration test suite against each supported version. Never infer Neo4j 4 compatibility merely because a query ran successfully on Neo4j 5.

## 10. Managing the Renderer as Application Configuration

In a Spring application, you can declare the renderer as a bean so every repository or component uses the same dialect:

```java
import org.neo4j.cypherdsl.core.renderer.Configuration;
import org.neo4j.cypherdsl.core.renderer.Dialect;
import org.neo4j.cypherdsl.core.renderer.Renderer;
import org.springframework.context.annotation.Bean;

@org.springframework.context.annotation.Configuration
public class CypherDslConfiguration {

    @Bean
    Renderer cypherRenderer() {
        Configuration configuration = Configuration.newConfig()
                .withDialect(Dialect.NEO4J_5)
                .build();
        return Renderer.getRenderer(configuration);
    }
}
```

If a project must support multiple dialects, you can create separate renderers per environment configuration or inject a factory managing renderers. Avoid selecting a dialect from an arbitrary request value; the dialect is a deployment decision and must be controlled as part of system configuration.

## 11. Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Assuming render means execute | No query is ever sent to Neo4j | Call `Neo4jClient` or Driver after rendering |
| Forgetting to bind a named parameter | Neo4j receives a query missing a parameter and errors | Match `Cypher.parameter("name")` with `.to("name")` |
| Binding a name with a `$` prefix | Bind name mismatches the API convention | Use `.to("name")`, keeping `$name` in Cypher |
| Concatenating user data into Cypher | Risks injection and escaping bugs | Use named parameters |
| Using a dialect not matching server version | Cypher may use unsupported syntax | Choose the target dialect and run integration tests on the real server |
| Thinking a dialect guarantees full compatibility | Features unsupported by the server can still fail | Verify syntax with real tests on the target Neo4j version |
| Calling Cypher-DSL APIs missing in current dependency | Compile errors or behavioral differences | Pin versions and check API docs for the exact release |
| Overly strict rendered string comparisons | Tests break on formatting changes despite unchanged semantics | Assert key components or use controlled snapshots |
| Letting requests choose arbitrary labels or relationship types | Query structure can be manipulated | Use an allow-listed set of identifiers |

## 12. Practice Exercise

Build a query finding people by name with Cypher-DSL:

1. Create a `Node` with label `Person` and symbolic name `p`.
2. Build the condition `p.name = $name` using `Cypher.parameter("name")`.
3. Finalize the `Statement` and render it with `Renderer`.
4. Choose `Dialect.NEO4J_5` if your test environment runs Neo4j 5 and the DSL version supports that dialect.
5. Verify the rendered string contains `MATCH`, `WHERE`, `$name`, and `RETURN`.
6. Execute with `Neo4jClient`, binding the value via `.bind(value).to("name")`.
7. Write an integration test against the exact target Neo4j version.
8. If the application needs to support another Neo4j version, create a corresponding renderer and re-run the compatibility test suite.

After completing the exercise, you should be able to explain the roles of `Statement`, `Renderer`, and `Dialect`, why parameters are bound after rendering, and why unit render tests alone are not enough to conclude a query is server-compatible.

## Conclusion

Cypher-DSL constructs queries as `Statement` objects, `Renderer` turns statements into Cypher, and named parameters keep input data separate from command structure. Explicitly select a dialect for your target Neo4j version, bind placeholders via `Neo4jClient` or the Driver, and verify both rendered output and real execution. Unit tests validate rendering; integration tests on the target Neo4j version validate execution. Combining these test layers keeps queries maintainable and reduces errors when upgrading Cypher-DSL or Neo4j.
