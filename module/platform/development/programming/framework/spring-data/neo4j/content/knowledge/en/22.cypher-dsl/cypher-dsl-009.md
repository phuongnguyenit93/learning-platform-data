# Distinguishing Cypher-DSL from Querydsl or JPA Criteria

This lesson belongs to the **Cypher-DSL** chapter of the **SPRING_DATA_NEO4J** module. When building dynamic queries in Java, several fluent or builder-style APIs look quite similar: Neo4j Cypher-DSL, Querydsl, and JPA Criteria. However, they are designed for different query models and persistence ecosystems. Choosing the right API helps leverage Neo4j's strengths and avoids carrying relational database assumptions into a graph database.

**Cypher-DSL is a specialized DSL for building Cypher statements.** Querydsl is a more general query framework that integrates with Spring Data Neo4j but is limited to dynamic conditions. JPA Criteria is the standard Jakarta Persistence API for building queries for JPA providers; it is not a Spring Data Neo4j query API.

## 1. What Is Cypher-DSL?

Neo4j Cypher-DSL provides a Java API for constructing Cypher statements using objects such as `Node`, `Relationship`, `Property`, `Condition`, `Statement`, and builder steps. Instead of assembling Cypher via string concatenation, the application constructs a syntax structure (Abstract Syntax Tree - AST) that can then be rendered into a Cypher statement.

Example query finding people living in Hanoi:

```java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Statement;
import org.neo4j.cypherdsl.core.renderer.Renderer;

Node person = Cypher.node("Person").named("person");

Statement statement = Cypher.match(person)
    .where(person.property("city")
        .isEqualTo(Cypher.parameter("city", "Hanoi")))
    .returning(person)
    .build();

String cypher = Renderer.getDefaultRenderer().render(statement);
```

The generated statement corresponds to a Cypher query of the form:

```cypher
MATCH (person:`Person`)
WHERE person.city = $city
RETURN person
```

The parameter name `city` is declared explicitly in the example. The value `Hanoi` is kept separate as a statement parameter rather than concatenated directly into the query string. If `Cypher.anonParameter(value)` is used, the renderer generates a parameter name automatically; do not depend on that internal name.

### AST and Renderer

Cypher-DSL constructs an AST before generating Cypher. This brings several benefits:

- Builder steps constrain how syntax can be composed, catching many structural mistakes at compile time.
- AST components and intermediate steps are immutable; each builder operation returns a new step.
- A statement can be rendered into a string or passed directly to Spring Data Neo4j APIs that accept `Statement`.
- Parameters are managed separately from query syntax, reducing the need to concatenate input data into commands.
- It can express nodes, relationships, directions, paths, `WHERE`, `WITH`, `RETURN`, aggregations, and other Cypher constructs.

Cypher-DSL helps build syntactically well-formed statements, though it does not prove that labels, relationship types, property names, or business logic exist in the database. If labels or properties are passed as strings, typos may still only surface at query execution time. An annotation processor generating a static metamodel can mitigate this risk.

## 2. Where Is Cypher-DSL Used in Spring Data Neo4j?

SDN uses Cypher-DSL in its query generation infrastructure. An application can pass a built statement directly to `Neo4jTemplate`, or add repository mixins to supply dynamic conditions or entire queries.

There are three notable integration paths:

| API | Role | Customization Scope |
|---|---|---|
| `Neo4jTemplate` with `Statement` | Executes an application-built statement | Full query; results can be mapped to entities |
| `CypherdslConditionExecutor` | Appends Cypher-DSL conditions to SDN-generated queries | Conditions, sorting, pagination, counting, and existence |
| `CypherdslStatementExecutor` | Executes a complete Cypher-DSL statement through a repository | Full query structure, including traversals and projections |

The two executors are independent repository mixins. You can add one or both to a repository as needed. For reactive repositories, use the corresponding `ReactiveCypherdslConditionExecutor` and `ReactiveCypherdslStatementExecutor` variants.

## 3. Cypher-DSL Condition Executor: Appending Conditions to Generated Queries

`CypherdslConditionExecutor` fits when Spring Data Neo4j still generates the base query structure, while filtering conditions vary based on input.

Repository declaration:

```java
import com.example.graph.domain.Person;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.support.CypherdslConditionExecutor;

public interface PersonRepository
        extends Neo4jRepository<Person, String>,
                CypherdslConditionExecutor<Person> {
}
```

Creating a condition and reusing it across operations:

```java
import java.util.Collection;

import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;

import org.neo4j.cypherdsl.core.Condition;
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;

Node person = Cypher.node("Person").named("person");
Condition cityIsHanoi = person.property("city")
    .isEqualTo(Cypher.anonParameter("Hanoi"));

Collection<Person> people = personRepository.findAll(cityIsHanoi);
long total = personRepository.count(cityIsHanoi);
boolean exists = personRepository.exists(cityIsHanoi);
```

The executor appends the `Condition` to the query SDN generates for the root entity. Operations like `findAll`, `findOne`, `count`, `exists`, sorting, and pagination can all use this condition.

Crucially, `CypherdslConditionExecutor` only accepts a `Condition`; it does not replace the entire query. When you need multiple `MATCH` clauses, relationship traversals, `WITH`, `UNWIND`, aggregations, or custom result shaping, use `CypherdslStatementExecutor` or `Neo4jTemplate` with a complete `Statement`.

## 4. Cypher-DSL Statement Executor: Building the Entire Query

When you need control over graph traversals, the application can declare `CypherdslStatementExecutor`:

```java
import com.example.graph.domain.Person;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.support.CypherdslStatementExecutor;

public interface PersonGraphRepository
        extends Neo4jRepository<Person, String>,
                CypherdslStatementExecutor<Person> {
}
```

Example finding people living in a city. The query returns the root node, the `LIVES_AT` relationship, and the `Address` node at the other end:

```java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Relationship;
import org.neo4j.cypherdsl.core.Statement;

static Statement peopleLivingIn(String city) {
    Node person = Cypher.node("Person").named("person");
    Node address = Cypher.node("Address").named("address");
    Relationship livesAt = person.relationshipTo(address, "LIVES_AT");

    return Cypher.match(livesAt)
        .where(address.property("city")
            .isEqualTo(Cypher.parameter("city", city)))
        .returning(
            person.getRequiredSymbolicName(),
            Cypher.collect(livesAt),
            Cypher.collect(address)
        )
        .build();
}
```

Calling the repository:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonGraphRepository;

Collection<Person> people = personGraphRepository.findAll(
    peopleLivingIn("Hanoi")
);
```

Here, the complete query is built by the application. `collect(livesAt)` and `collect(address)` aggregate related relationships and nodes so there is one record per root `Person`. This matters when mapping relationship collections onto an entity. If a query returns one record per edge with the same root node, SDN does not automatically merge those records into a single complete graph.

`CypherdslStatementExecutor` provides `findOne`, `findAll`, and projection overloads. The statement must return enough data to map the domain type: root node, relationships, and required related nodes. For `findOne`, the statement must return at most one mappable record.

## 5. Using Statement Directly with Neo4jTemplate

Adding a repository mixin is not strictly required if the use case suits the template:

```java
import java.util.Collection;

import com.example.graph.domain.Person;

import org.neo4j.cypherdsl.core.Statement;
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonGraphService {

    private final Neo4jTemplate neo4jTemplate;

    public PersonGraphService(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    public Collection<Person> findPeopleLivingIn(String city) {
        Statement statement = peopleLivingIn(city);
        return neo4jTemplate.findAll(statement, Person.class);
    }
}
```

A `Statement` can be passed directly to template APIs that support Cypher-DSL. There is no need to render it to a string before calling. If you need to use the Neo4j Java Driver or an API that only accepts Cypher strings, you can render it with `Renderer` and pass the parameters supplied by the statement.

## 6. How Does Cypher-DSL Differ from Querydsl?

Querydsl is a framework for building queries with a fluent Java API, typically using generated metamodel types such as `QPerson`. It supports multiple backends and can be integrated into Spring Data via `QuerydslPredicateExecutor`.

Spring Data Neo4j supports both `QuerydslPredicateExecutor` and `CypherdslConditionExecutor`. Both executors share a similar goal: SDN generates the base query, and the application provides predicates or conditions to append filtering.

Example repository using Querydsl:

```java
import com.example.graph.domain.Person;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface PersonQuerydslRepository
        extends Neo4jRepository<Person, String>,
                QuerydslPredicateExecutor<Person> {
}
```

Assuming Querydsl generated `QPerson` for the entity:

```java
import com.querydsl.core.types.Predicate;
import com.example.graph.domain.Person;
import com.example.graph.domain.QPerson;
import com.example.graph.repository.PersonQuerydslRepository;

QPerson person = QPerson.person;
Predicate predicate = person.city.eq("Hanoi")
    .and(person.active.isTrue());

Iterable<Person> people = personQuerydslRepository.findAll(predicate);
```

Querydsl can make sense when a team is already familiar with its API or uses the same predicate style across multiple Spring Data stores. However, the Spring Data Neo4j documentation highlights several limitations in this integration:

- It requires adding Querydsl libraries to the classpath; it is not the DSL SDN uses as its query foundation.
- Querydsl predicates in this integration do not support traversing graph relationships.
- The predicate API provides no way to pass parameters into the generated query, even though Querydsl itself has a parameter concept.
- Querydsl is better suited for conditions on root entity properties; complex graph queries require Cypher-DSL or direct Cypher.

Cypher-DSL is recommended by SDN for dynamic conditions because it is the tool SDN uses natively. It supports Cypher parameters and relationship/path modeling, and can scale from a single `Condition` to a full `Statement`.

Both ecosystems can also interoperate: Cypher-DSL provides `Cypher.adapt(...)` to convert certain Querydsl `Predicate` or `Expression` objects into Cypher-DSL `Condition`/`Expression` objects. This is an optional adapter requiring `querydsl-core`; it lets you reuse Q-types while constructing a `Statement`. This differs from merely adding `QuerydslPredicateExecutor` to a repository, and the final query is still represented in Cypher-DSL.

## 7. How Does Cypher-DSL Differ from JPA Criteria?

JPA Criteria is the standard Jakarta Persistence API. It constructs queries via `CriteriaBuilder`, `CriteriaQuery`, `Root`, `Join`, and `Predicate`, which are then executed by a JPA provider through `EntityManager`.

Example querying a relational entity with JPA Criteria:

Assume `entityManager` is injected and `PersonEntity` is a class annotated with `@Entity` in a JPA application:

```java
import java.util.List;

import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;

CriteriaBuilder builder = entityManager.getCriteriaBuilder();
CriteriaQuery<PersonEntity> query =
    builder.createQuery(PersonEntity.class);

Root<PersonEntity> person = query.from(PersonEntity.class);
query.select(person)
    .where(builder.equal(person.get("city"), "Hanoi"));

List<PersonEntity> result = entityManager.createQuery(query)
    .getResultList();
```

This snippet belongs to the JPA ecosystem: it requires an `EntityManager`, JPA-managed entities, and a JPA provider. Spring Data Neo4j does not provide an `EntityManager` or implement `CriteriaQuery` for Neo4j repositories. You cannot pass a `CriteriaQuery` to a `Neo4jRepository` to execute Cypher.

Both APIs resemble each other in constructing predicates and queries with objects instead of string concatenation, but their target languages and data models differ:

- JPA Criteria describes queries over entities and associations of the JPA persistence model.
- Cypher-DSL describes node patterns, relationships, paths, and clauses of the Cypher language.
- JPA Criteria is executed through `EntityManager` and a JPA provider.
- Cypher-DSL is rendered or passed as a `Statement` to the Neo4j Java Driver, `Neo4jClient`, `Neo4jTemplate`, or SDN repository executors.

If an application uses both PostgreSQL via Spring Data JPA and Neo4j via Spring Data Neo4j, it can use JPA Criteria for relational data and Cypher-DSL for graph data. The two APIs coexist at separate persistence boundaries; they do not replace each other.

## 8. Summary Comparison Table

| Criterion | Cypher-DSL | Querydsl in SDN | JPA Criteria |
|---|---|---|---|
| Target language | Cypher | Predicates converted by SDN into Cypher conditions | Criteria queries converted by JPA provider into SQL |
| Core model | Nodes, relationships, paths, clauses | Predicates on entity metamodel | Roots, paths, joins, predicates on JPA entities |
| Type safety | Builder API checks Cypher structure; static metamodel is optional | Generated Q-types/metamodel | Generic API and JPA metamodel |
| Graph traversal | Yes | Limited in SDN integration; no relationship traversal support | Joins JPA model associations, not Cypher graph traversals |
| Parameters | Supports Cypher parameters in statements/conditions | No parameter binding API in predicate integration | Supports parameter expressions via Criteria API |
| SDN integration | Native; condition executor, statement executor, template | `QuerydslPredicateExecutor`, requires extra dependencies | Not supported by SDN |
| Best suited for | Dynamic conditions, traversals, and custom graph queries | Simple conditions on root entities when already using Querydsl | JPA applications with dynamic queries over relational models |

## 9. Cypher-DSL Static Metamodel

Cypher-DSL can be used directly with string-based label and property names:

```java
Node person = Cypher.node("Person").named("person");
person.property("firstName");
```

To reduce field-name typos, the project provides an annotation processor for Spring Data Neo4j. The processor reads entities annotated with `@Node` and `@RelationshipProperties`, along with `@Relationship` and `@Property` metadata, and generates a static metamodel during the source build.

For example, a `Person` entity can generate a `Person_` metamodel class. Cypher-DSL APIs can use this metadata to reference labels and properties without repeating every name as a string literal.

A Gradle configuration looks like:

```groovy
dependencies {
    annotationProcessor "org.neo4j:neo4j-cypher-dsl-codegen-sdn6:${cypherDslVersion}"
}
```

`cypherDslVersion` should match the Cypher-DSL version compatible with your Spring Data Neo4j version. Place the processor on the dedicated annotation processor path rather than packaging it into runtime artifacts if the application does not need the processor at runtime.

The static metamodel is generated from domain classes in source code, not by connecting to and introspecting a database schema. It keeps property names synchronized between Java and queries, but does not replace migrations, indexes, constraints, or real data validation.

## 10. Selecting a Dialect Matching the Neo4j Version

Cypher-DSL includes dialect configuration to adjust rendered syntax for the target Neo4j version. Spring Data Neo4j 8.1.x documentation notes that the default dialect targets Neo4j 5 LTS and is compatible with Neo4j 5.23+ and Neo4j 2025.x. When running older versions, configure the appropriate dialect.

Example using the Neo4j 4 dialect:

```java
import org.neo4j.cypherdsl.core.renderer.Dialect;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CypherDslConfiguration {

    @Bean
    org.neo4j.cypherdsl.core.renderer.Configuration cypherDslConfiguration() {
        return org.neo4j.cypherdsl.core.renderer.Configuration.newConfig()
            .withDialect(Dialect.NEO4J_4)
            .build();
    }
}
```

When running Neo4j 5 or newer versions supported by the default dialect, keep configuration aligned with the server version. Dialect affects rendered syntax; it does not upgrade the server or make unsupported server features available.

## 11. Choosing an API Based on Needs

| Need | Suitable Choice |
|---|---|
| Simple CRUD and finders based on entity mappings | `Neo4jRepository` and derived queries |
| Fixed query declared as a Cypher string | `@Query` |
| Dynamic conditions on SDN-generated queries | `CypherdslConditionExecutor` |
| Simple dynamic conditions when the team already uses Querydsl and accepts its limits | `QuerydslPredicateExecutor` |
| Custom `MATCH`, relationship traversals, aggregations, or projections | `CypherdslStatementExecutor` |
| Building statements and executing them in a service or separate component | `Neo4jTemplate` with `Statement` |
| JPA queries on a relational database | JPA Criteria via `EntityManager` |

You do not need Cypher-DSL for every query. Derived queries and `@Query` remain clear for simple or static queries. Cypher-DSL shines when query structure or conditions are built dynamically, when referencing multiple nodes/relationships, or when safely reusing query fragments.

## 12. Common Mistakes

| Mistake | Cause | How to Fix |
|---|---|---|
| Thinking Cypher-DSL is a graph version of JPA Criteria | Only looking at similar builder syntax | Identify the target language: Cypher vs. JPA Criteria/JPQL |
| Using Querydsl to traverse multiple relationships in SDN | Querydsl integration only adds predicates to generated queries | Use `CypherdslStatementExecutor` or `Neo4jTemplate` |
| Concatenating input values into Cypher strings | Not using Cypher-DSL parameters | Use `Cypher.parameter` or `Cypher.anonParameter` |
| Assuming property names are checked against database schema at compile time | Default DSL accepts string-based label/property names | Use the static metamodel and integration tests |
| Using Condition Executor for a complete graph query | Confusing condition with statement | Use Statement Executor when you need to build the whole query |
| Statement returns insufficient data to hydrate entities | Returning only the root node or partial relationships | Return needed nodes/edges; collect relationships with `collect()` for one record per root |
| Rendering syntax incompatible with the server | Choosing the wrong version dialect | Configure a dialect matching the running Neo4j version |
| Reusing an old builder step | AST steps are immutable | Assign and continue from the value returned by each builder call |

## 13. Testing and Validating Queries

Because Cypher-DSL constructs an AST before rendering, you can test query output without connecting to a database:

```java
Statement statement = peopleLivingIn("Hanoi");
String cypher = Renderer.getDefaultRenderer().render(statement);

assertThat(cypher).contains("MATCH");
assertThat(cypher).contains("LIVES_AT");
assertThat(statement.getCatalog().getParameters()).containsEntry("city", "Hanoi");
```

Testing rendered output helps catch structural, alias, or parameter errors. However, it does not verify that labels/properties exist or that the query plan is efficient. Complement it with Neo4j integration tests to verify:

1. The query executes on the target server version and dialect.
2. Parameters bind properly, including data with quotes or special characters.
3. Relationship traversals use the right type and direction.
4. Results include sufficient nodes, relationships, and properties for SDN to hydrate entities/projections.
5. Each root appears in only one record when hydrating relationship collections.
6. Indexes/constraints and `EXPLAIN`/`PROFILE` meet performance requirements.

## 14. Key Principles to Remember

- Cypher-DSL is a specialized DSL for Cypher that builds an AST and produces a `Statement` that can be rendered or passed directly to supporting SDN APIs.
- `CypherdslConditionExecutor` appends conditions to SDN-generated queries; `CypherdslStatementExecutor` accepts an entire application-built statement.
- Querydsl is supported by SDN as a predicate option, but lacks relationship traversal and parameter binding APIs in this integration.
- JPA Criteria belongs to Jakarta Persistence and is not a query API for `Neo4jRepository`.
- Cypher-DSL's static metamodel is optional and generated from SDN entities rather than from the database schema.
- Choose the dialect according to the target Neo4j version and test queries against a real server.
- Use parameters instead of string concatenation, and test both query structure and mapped results.

When working with Spring Data Neo4j, prefer Cypher-DSL for dynamic queries that must understand graph structure. Querydsl can be useful for simple conditions if the team already uses it, while JPA Criteria is meant for parts of an application using JPA. Distinguishing target language, customization level, and execution mechanism helps pick the right tool for each persistence boundary.

## References

- [Spring Data Neo4j 8.1.1 – Spring Data Neo4j Extensions](https://docs.spring.io/spring-data/neo4j/reference/repositories/sdn-extension.html)
- [Spring Data Neo4j 8.1.2 – Getting started and Cypher-DSL dialect](https://docs.spring.io/spring-data/neo4j/reference/getting-started.html)
- [Neo4j Cypher-DSL 2025.3.3 – Manual](https://neo4j.github.io/cypher-dsl/2025.3.3/)
- [Spring Data Neo4j 8.1.1 – CypherdslConditionExecutor API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/support/CypherdslConditionExecutor.html)
- [Jakarta Persistence – CriteriaBuilder API](https://jakarta.ee/specifications/platform/10/apidocs/jakarta/persistence/criteria/CriteriaBuilder.html)
