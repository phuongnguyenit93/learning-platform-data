# Executing Cypher with query and Binding Parameters

`Neo4jClient` is the Spring Data Neo4j (SDN) API built on top of the Neo4j Java Driver. It lets you run Cypher directly, pass named parameters, read results as records or maps, and map results to Java types manually. The client is especially useful when standard repository methods or entity mapping cannot fully express a business query.

Compared to manually opening sessions with the Java Driver, `Neo4jClient` integrates with Spring's transaction management and provides a consistent fluent API for declaring queries, binding parameters, and reading results. A Spring Boot application typically already provides a configured client bean, so services can inject it directly rather than creating a new Driver or Client.

## 1. Where Does Neo4jClient Sit in the Architecture?

Repositories fit entity-centric operations and queries with stable contracts. `Neo4jClient` fits when you need to write custom Cypher or return aggregated data, maps, DTOs, or non-entity results. The client still uses the Neo4j Driver to communicate with the server.

~~~mermaid
flowchart TD
    A["Application service"] --> B["Neo4jClient"]
    B --> C["Spring transaction integration"]
    B --> D["Neo4j Java Driver"]
    D --> E["Neo4j Server"]
~~~

The two client variants share the same general usage style but have incompatible APIs:

| Client | Processing model | Common return types |
| --- | --- | --- |
| `Neo4jClient` | Imperative, executes when a terminal operation is called | `Optional`, `Collection`, `ResultSummary` |
| `ReactiveNeo4jClient` | Reactive, query executes when the publisher is subscribed | `Mono`, `Flux` |

Do not mix the two variants in the same call chain. Choose the client that matches your application's imperative or reactive stack.

## 2. Injecting the Client into a Service

With Spring Boot and the Neo4j starter configured, you can usually inject `Neo4jClient` directly:

~~~java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;

@Service
public class PersonQueryService {
    private final Neo4jClient neo4jClient;

    public PersonQueryService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }
}
~~~

If you create the client yourself, you must use the same `Driver` instance as `Neo4jTransactionManager` when you want client queries to participate in Spring transactions. Creating a client from a different Driver can cause operations to fall outside the managed transaction. In a typical Boot application, prefer the auto-configured bean.

## 3. Declaring the Query

Start with `query(String)` using a Cypher query with named parameters:

~~~java
var result = neo4jClient.query("""
    MATCH (person:Person {id: $personId})
    RETURN person.id AS id, person.name AS name
    """);
~~~

Parameter names are placed after the `$` symbol, for example `$personId`. The parameter name in Cypher must match the name bound in Java. Named parameters make queries easier to read and separate input values from Cypher structure.

The client also supports `query(Supplier<String>)`. The supplier is invoked lazily when building the query, which is useful when the statement is constructed by a query builder or Cypher-DSL. Whether using a string or a Supplier, input values should still be passed through the bind API.

If the application uses multiple databases, you can select the target database with `.in("databaseName")` after declaring the query:

~~~java
var rows = neo4jClient.query("MATCH (person:Person) RETURN person")
    .in("people")
    .fetch()
    .all();
~~~

If `.in(...)` is not called, the client uses the connection's default database. The database name must come from trusted application configuration; do not take it arbitrarily from a request without authorization checks.

## 4. Binding a Simple Parameter

The most common approach is calling `.bind(value).to("parameterName")` for each parameter:

~~~java
import java.util.Map;
import java.util.Optional;

public Optional<Map<String, Object>> findPerson(String personId) {
    return neo4jClient.query("""
            MATCH (person:Person {id: $personId})
            RETURN person.id AS id, person.name AS name
            """)
        .bind(personId).to("personId")
        .fetch()
        .one();
}
~~~

The name passed to `to("personId")` does not include the `$` symbol. The `personId` value is passed separately from the query string, so special characters in the value cannot alter the Cypher structure.

Simple types supported by the Neo4j Java Driver can be bound directly, such as strings, booleans, numbers, date/time types, lists, and maps with valid values. Final conversion behavior follows the data types supported by the Driver and Neo4j.

### Binding Multiple Parameters at Once

When you have multiple values, use `bindAll(Map<String, Object>)`: 

~~~java
import java.util.Map;

Map<String, Object> parameters = Map.of(
    "status", "ACTIVE",
    "minimumAge", 18L
);

var rows = neo4jClient.query("""
        MATCH (person:Person)
        WHERE person.status = $status
          AND person.age >= $minimumAge
        RETURN person.id AS id, person.name AS name
        ORDER BY person.name
        """)
    .bindAll(parameters)
    .fetch()
    .all();
~~~

Map keys must match the named parameters in Cypher without the `$` symbol. `bindAll` is helpful when parameters are prepared from a filter object or assembled in a service.

The client prevents binding the same parameter name twice, but it does not fully verify that every placeholder in the query has been bound or that the map has no extra keys. The Driver will report an error at query execution time if a required parameter is missing or a value is invalid. Verify the contract between the query and the map in code and test all conditional branches.

## 5. Binding Domain Objects with a Mapping Function

If the input is a complex Java object, do not assume the Driver can directly convert every object into parameters. Use `.bind(object).with(mappingFunction)` to transform the object into a `Map<String, Object>` containing the named parameters required by the query.

Example command object for creating a person and skills:

~~~java
import java.util.List;

public record CreatePersonCommand(
    String id,
    String name,
    List<String> skills
) {}
~~~

The query uses `$id`, `$name`, and `$skills`; the mapping function creates the corresponding map:

~~~java
import java.util.HashMap;
import java.util.Map;
import org.neo4j.driver.summary.ResultSummary;

public ResultSummary createPerson(CreatePersonCommand command) {
    return neo4jClient.query("""
            MERGE (person:Person {id: $id})
            SET person.name = $name
            WITH person
            UNWIND $skills AS skillName
            MERGE (skill:Skill {name: skillName})
            MERGE (person)-[:HAS_SKILL]->(skill)
            """)
        .bind(command).with(value -> {
            Map<String, Object> values = new HashMap<>();
            values.put("id", value.id());
            values.put("name", value.name());
            values.put("skills", value.skills());
            return values;
        })
        .run();
}
~~~

The mapping function must provide the named parameters used by the query. This example assumes non-null fields and that the skills list has already been validated at the business layer. If the list is empty, `UNWIND []` produces no subsequent rows; the `Person` node is still merged and updated before the `UNWIND` step.

Include only the necessary values in the parameter map. Do not serialize arbitrary entire object graphs and send them to the Driver; entities with relationships, nested objects, or custom domain types must be converted intentionally.

## 6. Reading Results with fetch()

After declaring the query and binding parameters, call `fetch()` and choose how to retrieve results:

| Terminal operation | Imperative result | Meaning |
| --- | --- | --- |
| `one()` | `Optional<T>` | Expects at most one record |
| `first()` | `Optional<T>` | Retrieves the first record if present |
| `all()` | `Collection<T>` | Retrieves all records |

Example of retrieving a single record as a map:

~~~java
Optional<Map<String, Object>> person = neo4jClient.query("""
        MATCH (p:Person {id: $id})
        RETURN p.id AS id, p.name AS name
        """)
    .bind(personId).to("id")
    .fetch()
    .one();
~~~

Each map corresponds to one record returned by Cypher; keys are the column names or aliases in the `RETURN` clause. For multi-row queries, use `all()`. Use `first()` only when the business logic accepts taking the first result and the query has a deterministic order if ordering matters.

`one()` is suitable when the query condition guarantees a unique result, such as looking up by an ID with a uniqueness constraint. If the query may return multiple records, use `all()` or refine the query condition; do not rely on `one()` to pick an arbitrary row.

## 7. Mapping Records to DTOs with fetchAs()

When the result has a fixed structure, you can use a DTO instead of `Map<String, Object>`. Declare the result type:

~~~java
public record PersonSummary(String id, String name) {}
~~~

Use `fetchAs()` to specify the type and `mappedBy()` to convert each record:

~~~java
import java.util.Optional;
import org.neo4j.driver.Record;
import org.neo4j.driver.types.TypeSystem;

public Optional<PersonSummary> findSummary(String personId) {
    return neo4jClient.query("""
            MATCH (person:Person {id: $personId})
            RETURN person.id AS id, person.name AS name
            """)
        .bind(personId).to("personId")
        .fetchAs(PersonSummary.class)
        .mappedBy((TypeSystem typeSystem, Record record) ->
            new PersonSummary(
                record.get("id").asString(),
                record.get("name").asString()
            )
        )
        .one();
}
~~~

`mappedBy` takes a function with `TypeSystem` and `Record`. `TypeSystem` provides Driver type information; `Record` lets you read columns by alias. The `id` and `name` aliases in Cypher must match the keys read by the mapper.

If a property can be null, check before converting types. For example, `record.get("email").isNull()` indicates an absent value; do not blindly call `asString()` on nullable fields. For nested lists or maps, use conversion methods such as `asList(...)` and map each element to the desired type.

`fetchAs()` does not automatically turn an arbitrary result map into an SDN entity. The `mappedBy` function is where the application explicitly defines how to construct the object. If the result contains nodes already modeled with `@Node`, you can use `Neo4jMappingContext` to obtain the corresponding mapping function and reuse SDN's mapping rules.

## 8. Executing Write Commands with run()

If a query does not need to return records and only needs to execute a write command, use `run()`. With the imperative client, the result is `ResultSummary`, which contains counters and execution metadata:

~~~java
import org.neo4j.driver.summary.ResultSummary;

public long renamePerson(String personId, String newName) {
    ResultSummary summary = neo4jClient.query("""
            MATCH (person:Person {id: $personId})
            SET person.name = $newName
            """)
        .bind(personId).to("personId")
        .bind(newName).to("newName")
        .run();

    return summary.counters().propertiesSet();
}
~~~

`propertiesSet()` reports the number of properties set according to the result counters. If you need to know whether the node existed or want to return data after updating, add `RETURN` and use `fetch()` instead of calling `run()`.

A `CREATE`, `MERGE`, `SET`, or `DELETE` statement that does not need returned records is typically the right fit for `run()`. Do not use `run()` if the caller needs to read columns returned by the query.

## 9. Running Queries Inside a Spring Transaction

A key benefit of `Neo4jClient` is its integration with Spring transaction management. You can place client operations inside a service annotated with `@Transactional` so multiple queries participate in the same unit of work:

~~~java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonCommandService {
    private final Neo4jClient neo4jClient;

    public PersonCommandService(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public void updatePersonAndAudit(String personId, String newName) {
        neo4jClient.query("""
                MATCH (person:Person {id: $id})
                SET person.name = $name
                """)
            .bind(personId).to("id")
            .bind(newName).to("name")
            .run();

        neo4jClient.query("""
                MATCH (person:Person {id: $id})
                CREATE (person)-[:HAS_AUDIT]->(:AuditEvent {
                    action: "RENAMED",
                    createdAt: datetime()
                })
                """)
            .bind(personId).to("id")
            .run();
    }
}
~~~

When both queries share the same transaction manager and Driver configuration, if the second operation fails, the transaction can roll back the earlier change according to Spring's rollback rules. Do not open an independent Driver/session inside the service if you intend to share the transaction.

For read-only operations, you can use `@Transactional(readOnly = true)` when appropriate. Transaction annotations do not replace access control checks and do not make an incorrect data query valid.

## 10. ReactiveNeo4jClient: Same Idea, Different Publishers

For reactive applications, inject `ReactiveNeo4jClient` and bind parameters using the same vocabulary:

~~~java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import reactor.core.publisher.Mono;

public class ReactivePersonQueryService {
    private final ReactiveNeo4jClient client;

    public ReactivePersonQueryService(ReactiveNeo4jClient client) {
        this.client = client;
    }

    public Mono<PersonSummary> findSummary(String personId) {
        return client.query("""
                MATCH (person:Person {id: $personId})
                RETURN person.id AS id, person.name AS name
                """)
            .bind(personId).to("personId")
            .fetchAs(PersonSummary.class)
            .mappedBy((typeSystem, record) -> new PersonSummary(
                record.get("id").asString(),
                record.get("name").asString()
            ))
            .one();
    }
}
~~~

The reactive client returns `Mono` or `Flux`; the query executes only when the publisher is subscribed to. Return the publisher to the caller and compose with `map`, `flatMap`, `zip`, or appropriate operators. Do not call `.block()` in a reactive service to force synchronous results.

## 11. Safety When Binding Parameters and Building Dynamic Queries

Always bind input values using named parameters. Safe example:

~~~java
neo4jClient.query("MATCH (p:Person {name: $name}) RETURN p")
    .bind(userSuppliedName).to("name")
    .fetch()
    .all();
~~~

Avoid concatenating user data into queries:

~~~java
// Do not do this
String cypher = "MATCH (p:Person {name: '" + userSuppliedName + "'}) RETURN p";
~~~

Bind parameters work for values; they cannot replace label names, relationship types, property keys, or sort keywords. If a query needs to choose among several labels or sort directions, whitelist the valid choices and select the corresponding query/template. Do not allow clients to pass arbitrary Cypher fragments into a statement.

Practical guidelines:

- Bind every input value with `$parameter` and `.bind(...).to(...)` or `.bindAll(...)`.
- Never concatenate user input into Cypher literals.
- Validate types and sizes of lists/maps before binding.
- Enforce business-level authorization in services and database-level privileges on the Neo4j account.
- Select the proper target database and never let users freely switch databases.
- Never log or embed passwords or tokens in query strings.

## 12. Common Mistakes

| Symptom | Common cause | Fix |
| --- | --- | --- |
| Driver reports missing parameter | Placeholder `$name` was not bound | Cross-check all placeholders against names in `.to(...)` and `bindAll` |
| Invalid parameter | Java value is unsupported by the Driver or map contains invalid nested types | Convert to scalar/list/map types supported by Neo4j |
| `one()` reports multiple results | Query does not guarantee a single record | Use `all()` or adjust conditions/constraints to ensure uniqueness |
| Mapper cannot read column | Alias in `RETURN` does not match the key accessed by the mapper | Use stable aliases and inspect the record |
| Null value causes conversion error | Calling `asString()`/`asLong()` on a null value | Check `isNull()` and handle null according to business rules |
| Query runs outside expected transaction | Using a different Driver from the transaction manager or opening sessions manually | Use the client bean sharing the same Driver and Spring transaction |
| Dynamic query vulnerable to injection | Directly concatenating input into the Cypher string | Use bound parameters for values and whitelists for structural parts |

## 13. Process for Choosing a Terminal Operation

1. Determine whether the query needs to return records or only execute a command.
2. If data is needed, choose `fetch().one()`, `fetch().first()`, or `fetch().all()` based on cardinality.
3. If a fixed result type is needed, use `fetchAs(Type.class).mappedBy(...)`.
4. If the query is write-only and needs summary/counters, use `run()`.
5. Bind all parameters completely and verify aliases for every returned column.
6. Place queries requiring atomicity inside an appropriate transactional service method.
7. Test cases for zero results, multiple results, nulls, and invalid parameters.

## 14. Self-Check Exercises

1. How does `Neo4jClient` differ from using the Neo4j Java Driver directly in a Spring application?
2. Write a query to find a `Person` by ID and bind the `personId` value using the fluent API.
3. When should you use `bindAll(Map<String, Object>)` instead of binding each parameter individually?
4. What problem does `.bind(object).with(...)` solve when a Java object is not directly supported by the Driver?
5. Distinguish between `fetch().one()`, `fetch().first()`, and `fetch().all()`.
6. When should you use `fetchAs(...).mappedBy(...)` instead of `Map<String, Object>`?
7. Why should write commands that do not need records end with `run()`?
8. What condition must be met for `Neo4jClient` to participate in a Spring transaction?
9. Why can't bind parameters replace dynamic labels or property keys?

Upon completing this lesson, you should be able to declare Cypher with `query`, bind values safely, choose the appropriate result retrieval method, and manually map DTOs when needed. You should also understand how `Neo4jClient` participates in Spring transactions so you can use custom queries in the graph data layer in a controlled manner.

## References

- [Spring Data Neo4j – Neo4jClient](https://docs.spring.io/spring-data/neo4j/reference/appendix/neo4j-client.html)
- [Neo4j Java Driver – Values and parameters](https://neo4j.com/docs/java-manual/current/query-simple/)