# Reactive Variants and Supported API Scope

Spring Data Neo4j (SDN) integrates Cypher-DSL to build Cypher queries with a strongly typed Java API. When an application uses the reactive stack, SDN provides the corresponding reactive repository mixins. Two main API groups address distinct needs: appending conditions to SDN-generated queries, or executing a complete Cypher-DSL `Statement` built by the application.

The key point is that reactive does not simply mean swapping `List` for `Flux`. The repository must use the reactive base interface, the mixins must be the reactive variants, and results are represented as Reactor `Mono` or `Flux`. Furthermore, each mixin has its own method set; do not assume every capability of the imperative API exists in the reactive API.

## 1. Cypher-DSL in Reactive SDN

Cypher-DSL describes queries using Java objects such as `Node`, `Relationship`, `Condition`, and `Statement`. SDN converts those expressions into Cypher, passes parameters, and maps results according to entity metadata or the requested projection.

In a reactive application, the execution flow typically looks like:

~~~mermaid
flowchart TD
    A["WebFlux controller"] --> B["Service returning Mono / Flux"]
    B --> C["Reactive repository + Cypher-DSL mixin"]
    C --> D["Reactive SDN operations"]
    D --> E["Reactive Neo4j Driver"]
    E --> F["Neo4j Server"]
~~~

`Mono<T>` represents zero or one element; `Flux<T>` represents a sequence of zero, one, or many elements. They are publishers: the query executes only when the publisher is subscribed to by the framework or a downstream subscriber. In reactive services, return publishers so callers can compose them further; avoid calling `.block()` or manual `.subscribe()` inside business flows as it breaks reactive scheduling.

## 2. Choosing a Reactive Repository and the Right Mixin

A reactive repository for the `Person` entity can be declared as follows:

~~~java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;
import org.springframework.data.neo4j.repository.support.ReactiveCypherdslConditionExecutor;
import org.springframework.data.neo4j.repository.support.ReactiveCypherdslStatementExecutor;

public interface PersonRepository extends
        ReactiveNeo4jRepository<Person, String>,
        ReactiveCypherdslConditionExecutor<Person>,
        ReactiveCypherdslStatementExecutor<Person> {
}
~~~

This example combines both mixins in one repository for illustration. In an application, extend only the mixin your use case actually needs. `ReactiveNeo4jRepository` provides basic reactive CRUD; `ReactiveCypherdslConditionExecutor` and `ReactiveCypherdslStatementExecutor` add the query methods described in the following sections.

The similarly named imperative mixins cannot substitute for the reactive variants. When a repository extends `ReactiveNeo4jRepository`, use `ReactiveCypherdslConditionExecutor` or `ReactiveCypherdslStatementExecutor` accordingly to get methods returning `Mono` and `Flux`.

`ReactiveCypherdslStatementExecutor` has been marked stable since SDN 6.1; `ReactiveCypherdslConditionExecutor` has been stable since SDN 6.3.3. Check your project's actual SDN version before using these APIs, especially if the project is on a branch older than those milestones.

## 3. First Variant: ReactiveCypherdslConditionExecutor

The condition executor fits when SDN already knows how to generate the query for an entity and the application only wants to add conditions, sorting, or count/exists checks. This mixin works with Cypher-DSL `Condition` objects instead of requiring the application to write the full `MATCH` and `RETURN`.

Example entity:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {
    @Id
    private String id;

    private String name;

    private String status;

    // Constructors, getters, and setters omitted.
}
~~~

You can build a condition on a node property:

~~~java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;

Node person = Cypher.node("Person").named("person");
var activeCondition = person.property("status")
    .isEqualTo(Cypher.anonParameter("ACTIVE"));
~~~

Then call the repository:

~~~java
Flux<Person> activePeople = personRepository.findAll(activeCondition);
~~~

The condition is combined into the query SDN generates for `Person`. Parameter values are created with Cypher-DSL; use parameters instead of concatenating input strings into Cypher expressions.

### Reactive Methods of the Condition Executor

| Method | Return type | Meaning |
| --- | --- | --- |
| `findOne(Condition)` | `Mono<T>` | Find zero or one entity matching the condition |
| `findAll(Condition)` | `Flux<T>` | Find entities matching the condition |
| `findAll(Condition, Sort)` | `Flux<T>` | Find and sort using Spring `Sort` |
| `findAll(Condition, SortItem...)` | `Flux<T>` | Find and sort using Cypher-DSL sort items |
| `findAll(SortItem...)` | `Flux<T>` | Fetch entities in the specified order |
| `count(Condition)` | `Mono<Long>` | Count entities matching the condition |
| `exists(Condition)` | `Mono<Boolean>` | Check whether any entity matches the condition |

Sorting example:

~~~java
var nameSort = person.property("name").ascending();
Flux<Person> activePeopleByName =
    personRepository.findAll(activeCondition, nameSort);
~~~

The condition executor primarily returns the domain type `T`; this API does not provide dynamic projection overloads like the statement executor. If you need results containing only a few fields, use another suitable query/projection or switch to the statement executor.

## 4. Second Variant: ReactiveCypherdslStatementExecutor

The statement executor fits when the application needs full control over query structure: `MATCH`, relationship patterns, conditions, aggregations, and `RETURN`. The repository simply accepts a `Statement` built with Cypher-DSL.

Example finding people by status and returning `Person` nodes: 

~~~java
import org.neo4j.cypherdsl.core.Cypher;
import org.neo4j.cypherdsl.core.Node;
import org.neo4j.cypherdsl.core.Statement;

static Statement findPeopleByStatus(String status) {
    Node person = Cypher.node("Person").named("person");

    return Cypher.match(person)
        .where(person.property("status")
            .isEqualTo(Cypher.anonParameter(status)))
        .returning(person.getRequiredSymbolicName())
        .build();
}
~~~

Calling the statement executor:

~~~java
Flux<Person> people =
    personRepository.findAll(findPeopleByStatus("ACTIVE"));
~~~

Here, the application is responsible for creating a complete statement. The `Statement` holds both the query structure and the parameters declared in Cypher-DSL. If the query needs parameters, create named or anonymous parameters in the DSL and supply values when building the statement; do not pass a separate parameter map to these executor methods.

Relationship traversal example:

~~~java
static Statement findPeopleAndTeams(String status) {
    Node person = Cypher.node("Person").named("person");
    Node team = Cypher.node("Team").named("team");
    var membership = person.relationshipTo(team, "MEMBER_OF");

    return Cypher.match(membership)
        .where(person.property("status")
            .isEqualTo(Cypher.anonParameter(status)))
        .returning(
            person.getRequiredSymbolicName(),
            Cypher.collect(membership),
            Cypher.collect(team)
        )
        .build();
}
~~~

When the result needs to map a graph with relationships, the `RETURN` clause must supply the nodes and relationships required by the mapper. Returning only the root node does not mean SDN will automatically load every relationship level in the graph.

### Reactive Methods of the Statement Executor

| Method | Return type | Meaning |
| --- | --- | --- |
| `findOne(Statement)` | `Mono<T>` | Map zero or exactly one record to the domain type |
| `findOne(Statement, Class<PT>)` | `Mono<PT>` | Map zero or exactly one record to a projection |
| `findAll(Statement)` | `Flux<T>` | Emit domain objects from query records |
| `findAll(Statement, Class<PT>)` | `Flux<PT>` | Emit projections from query records |

`findOne` requires the statement to return zero or exactly one mappable record. If a query may return multiple records, use `findAll` or refine the query condition to guarantee uniqueness per business rules. Never use `findOne` as an implicit way to pick an arbitrary result from multiple rows.

## 5. Dynamic Projections with the Statement Executor

The statement executor supports selecting a projection type at call time. Example interface projection:

~~~java
public interface PersonNameView {
    String getId();
    String getName();
}
~~~

The statement returns the node and the chosen projection:

~~~java
Flux<PersonNameView> names = personRepository.findAll(
    findPeopleByStatus("ACTIVE"),
    PersonNameView.class
);
~~~

For a single result, use `findOne(statement, projectionClass)` and receive `Mono<PT>`. The projection type must align with the data returned by the statement. When a projection needs entity properties, `RETURN` must include the corresponding data; when aggregated values or custom shapes are needed, verify the projection's mapping capabilities explicitly and consider `ReactiveNeo4jClient` if you need to map records into DTOs manually.

## 6. How Do the Condition Executor and Statement Executor Differ?

| Criterion | Reactive condition executor | Reactive statement executor |
| --- | --- | --- |
| Input | `Condition` and optional sort | A complete Cypher-DSL `Statement` |
| Who builds the query? | SDN generates entity query; application adds conditions/sorting | Application builds `MATCH`, `WHERE`, `RETURN`, and required parts |
| Result | Domain type `T` | Domain type `T` or projection `PT` |
| Single-result method | `findOne` returns `Mono<T>` | `findOne` returns `Mono<T>` or `Mono<PT>` |
| Multi-result method | `findAll` returns `Flux<T>` | `findAll` returns `Flux<T>` or `Flux<PT>` |
| Count and exists | Has `count` and `exists` | No equivalent methods in this mixin |
| Sorting | Has `Sort` and `SortItem` overloads | Expressed directly in the `Statement` |
| Pagination | No `Pageable`/`Page` among the listed condition methods | No paged result overloads in reactive statement executor |

Choose the condition executor when you only need to add predicates to queries for which SDN already knows how to map the entity. Choose the statement executor when query structure varies substantially or requires custom traversals, aggregations, and projections. Do not mix both APIs just to have more methods; pick based on the part of the query your use case needs to control.

## 7. Pagination Limits and Handling Large Streams

The reactive statement executor returns `Flux`, but `Flux` does not mean the query is paginated at the database. `findAll` methods emit multiple results; this mixin itself does not have overloads accepting `Pageable` or returning `Page` like some imperative APIs.

If you need to limit data, include `ORDER BY` and `LIMIT` in the Cypher-DSL statement. For example:

~~~java
static Statement firstPeople(int limit) {
    Node person = Cypher.node("Person").named("person");
    return Cypher.match(person)
        .returning(person.getRequiredSymbolicName())
        .orderBy(person.property("name").ascending())
        .limit(Cypher.parameter("limit", limit))
        .build();
}

Flux<Person> firstPage = personRepository.findAll(firstPeople(50));
~~~

The snippet illustrates limiting directly in the query. For deep pagination on large datasets, consider keyset pagination and cursors as part of the Cypher condition rather than large offsets. When consuming a `Flux`, you can use `take`, `buffer`, or `limitRate` to regulate downstream demand, though these operators do not replace database-level `LIMIT` if the goal is to reduce the number of records Neo4j must produce and transmit.

## 8. Reactive Transactions and Consuming Publishers

In reactive applications, transactions must be managed by Spring's reactive transaction infrastructure. You can place `@Transactional` on a service method returning `Mono` or `Flux` so reactive operations participate in the proper transaction:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class PersonService {
    private final PersonRepository repository;

    public PersonService(PersonRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Mono<Person> findOne(Statement statement) {
        return repository.findOne(statement);
    }
}
~~~

Never call `.block()` inside a reactive service to wait for results before continuing; compose publishers using `map`, `flatMap`, `zip`, `then`, or suitable operators. Also do not call `.subscribe()` manually inside repositories/services to "trigger" a query; the WebFlux framework or final consumer layer will subscribe.

If a business operation requires multiple write steps, compose them within the same reactive transaction and ensure the publisher is returned from the transactional method. Code that creates a publisher without chaining it into the returned pipeline can cause operations not to run in the expected transaction.

## 9. When to Use ReactiveNeo4jClient Instead of Repository Mixins?

Both mixins above focus on mapping results to domain types or projections. If a query needs a custom record shape, dynamic map, or DTO that does not fit entity projections, you can use `ReactiveNeo4jClient` to execute Cypher and map records manually.

Conceptual example:

~~~java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import reactor.core.publisher.Mono;

public record PersonNameDto(String id, String name) {}

public class PersonLookup {
    private final ReactiveNeo4jClient reactiveNeo4jClient;

    public PersonLookup(ReactiveNeo4jClient reactiveNeo4jClient) {
        this.reactiveNeo4jClient = reactiveNeo4jClient;
    }

    public Mono<PersonNameDto> findActivePerson(String personId) {
        return reactiveNeo4jClient.query("""
                MATCH (person:Person {status: $status})
                WHERE person.id = $personId
                RETURN person.id AS id, person.name AS name
                """)
            .bind("ACTIVE").to("status")
            .bind(personId).to("personId")
            .fetchAs(PersonNameDto.class)
            .mappedBy((typeSystem, record) -> new PersonNameDto(
                record.get("id").asString(),
                record.get("name").asString()
            ))
            .one();
    }
}
~~~

`ReactiveNeo4jClient` is a lower-level reactive query API than repository mixins. Use it when you need control over reading records/DTOs; use the statement executor when you want to keep Cypher-DSL and leverage built-in entity mapping/projections. For complex DTOs, `mappedBy` can transform records according to application-specific rules. The example above shows explicit mapping and assumes `id` and `name` always have values.

## 10. Common Mistakes

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| Reactive methods not found | Repository extends an imperative mixin | Use `ReactiveCypherdslConditionExecutor` or `ReactiveCypherdslStatementExecutor` |
| Method returns wrong type | Used `List`/`Optional` in a reactive flow | Use `Flux` for multiple results, `Mono` for zero or one result |
| `findOne` fails on multiple rows | Statement does not guarantee at most one record | Use `findAll` or constrain the query to at most one row |
| Projection missing properties | `RETURN` does not supply data needed by projection | Check the `RETURN` clause and projection type |
| Parameter not bound | Value not declared/populated in Cypher-DSL statement | Use `Cypher.parameter` or `Cypher.anonParameter` with a value |
| Query fetches too much data | Used `findAll` without constraining the query | Add `LIMIT`, filters, and projections in the statement |
| Reactive pipeline blocked | Called `.block()` or subscribed manually in service | Compose and return publishers throughout the reactive flow |
| Need `Page` but overload missing | Confused reactive statement API with imperative statement executor | Build `LIMIT`/cursor in Cypher manually or use an appropriate pagination pattern |

## 11. API Selection Workflow

1. For standard reactive CRUD queries, start with `ReactiveNeo4jRepository`.
2. If SDN already generates the entity query and you only need extra conditions or sorting, add `ReactiveCypherdslConditionExecutor`.
3. If you need to build a full statement with Cypher-DSL, add `ReactiveCypherdslStatementExecutor`.
4. If you need `count` or `exists` based on a condition, use the condition executor.
5. If you need dynamic projections from a statement, use the `findOne`/`findAll` overloads taking `Class<PT>`.
6. If you need completely custom record mapping, consider `ReactiveNeo4jClient`.
7. If you need pagination, define `LIMIT`/cursors explicitly in the query; do not assume `Flux` paginates automatically.

## 12. Self-Check Exercises

1. Why does a reactive repository need `ReactiveCypherdslStatementExecutor` instead of `CypherdslStatementExecutor`?
2. When is the condition executor more appropriate than the statement executor?
3. State the return types of `findOne`, `findAll`, `count`, and `exists` in the reactive condition executor.
4. Which projection overloads does the statement executor support?
5. Why does `findOne(Statement)` require at most one record?
6. Why does `Flux<T>` not imply database-level pagination?
7. When should you use `ReactiveNeo4jClient` instead of a repository mixin?
8. Why should you avoid calling `.block()` or `.subscribe()` in reactive services?

By completing this lesson, you should be able to select the appropriate reactive Cypher-DSL mixin based on your required level of query control, know the method set supported by each API, and build non-blocking `Mono`/`Flux` pipelines. This forms the foundation for using Cypher-DSL in reactive Spring Data Neo4j applications clearly and reliably.

## References

- [Spring Data Neo4j – Extensions](https://docs.spring.io/spring-data/neo4j/reference/repositories/sdn-extension.html)
- [ReactiveCypherdslStatementExecutor API](https://docs.spring.io/spring-data/data-neo4j/reference/api/java/org/springframework/data/neo4j/repository/support/ReactiveCypherdslStatementExecutor.html)
- [ReactiveCypherdslConditionExecutor API](https://docs.spring.io/spring-data/neo4j/docs/8.1.x/api/org/springframework/data/neo4j/repository/support/ReactiveCypherdslConditionExecutor.html)
