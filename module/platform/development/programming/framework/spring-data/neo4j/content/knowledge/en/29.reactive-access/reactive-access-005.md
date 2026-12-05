# Working with Entities Using ReactiveNeo4jTemplate

When an application uses Spring WebFlux or another reactive processing flow, the Neo4j access layer must return publishers instead of blocking threads waiting for results. **`ReactiveNeo4jTemplate`** provides an API for working with Spring Data Neo4j mapped entities while keeping read and write operations in the Reactor model with `Mono` and `Flux`.

The template lets you read entities by ID, load multiple entities, run custom Cypher and map results back to domain types, save one or more entities, count, and delete data. By composing operations into a pipeline, the application maintains asynchronous processing from service to driver, integrates with reactive transactions, and controls how results are consumed.

## 1. What Is ReactiveNeo4jTemplate?

`ReactiveNeo4jTemplate` resides in the `org.springframework.data.neo4j.core` package. It is the reactive counterpart of `Neo4jTemplate`, with data operations returning Project Reactor reactive types.

The template uses Spring Data Neo4j's mapping metadata to convert nodes and relationships into Java entities. You do not need to manually read individual Neo4j Driver records when your goal is working with domain objects.

| API | Return Type | Meaning |
|---|---|---|
| `findById(id, Person.class)` | `Mono<Person>` | Reads one entity by ID; completes empty if not found |
| `findAll(Person.class)` | `Flux<Person>` | Reads multiple entities by domain type |
| `findAllById(ids, Person.class)` | `Flux<Person>` | Reads entities for a collection of IDs |
| `findOne(cypher, params, Person.class)` | `Mono<Person>` | Runs custom Cypher and maps one entity |
| `findAll(cypher, params, Person.class)` | `Flux<Person>` | Runs custom Cypher and maps multiple entities |
| `save(person)` | `Mono<Person>` | Saves one entity along with its mapped relationships |
| `saveAll(people)` | `Flux<Person>` | Saves multiple entities from an `Iterable` |
| `count(Person.class)` | `Mono<Long>` | Counts entities by domain type |
| `existsById(id, Person.class)` | `Mono<Boolean>` | Checks whether an entity exists |
| `deleteById(id, Person.class)` | `Mono<Void>` | Deletes an entity by ID and completes with an empty signal |

`Mono<T>` represents at most one value; `Flux<T>` represents zero to many values. Template methods return publishers, so services can compose them using Reactor operators such as `map`, `flatMap`, `switchIfEmpty`, `then`, and `concatMap`.

## 2. Declaring Entities and Configuring the Template

Suppose an application manages users and addresses. A `Person` can link to an `Address`:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.annotation.Version;

@Node("Person")
public class Person {

    @Id
    private String personId;

    @Version
    private Long version;

    private String name;

    @Relationship(type = "LIVES_AT", direction = Relationship.Direction.OUTGOING)
    private Address address;

    protected Person() {
    }

    public Person(String personId, String name, Address address) {
        this.personId = personId;
        this.name = name;
        this.address = address;
    }

    public String getPersonId() {
        return personId;
    }

    public String getName() {
        return name;
    }

    public Address getAddress() {
        return address;
    }

    public void setAddress(Address address) {
        this.address = address;
    }

    public void rename(String name) {
        this.name = name;
    }
}
```

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.annotation.Version;

@Node("Address")
public class Address {

    @Id
    private String addressId;

    @Version
    private Long version;

    private String city;
    private String street;

    protected Address() {
    }

    public Address(String addressId, String city, String street) {
        this.addressId = addressId;
        this.city = city;
        this.street = street;
    }

    public void setCity(String city) {
        this.city = city;
    }
}
```

Both entities above use application-assigned IDs. For entities with assigned IDs, `@Version` helps Spring Data Neo4j distinguish new entities from existing ones and detect concurrent updates; the `Long` version field stays `null` on new objects and is managed by SDN on save. In applications using generated IDs, choose the corresponding domain model ID strategy.

Spring Boot with the reactive Spring Data Neo4j starter typically configures `ReactiveNeo4jTemplate`, the reactive client, and the transaction manager as application beans. You can inject the template directly into services:

Reactive flows must use the reactive Neo4j client/driver configured by SDN. Calling imperative APIs such as `Neo4jTemplate` or opening a blocking Driver session inside the pipeline can block threads and fail to participate in the reactive transaction context.

The service examples below use the following Java and Reactor types:

```java
import java.util.Collection;
import java.util.List;
import java.util.Map;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
```

```java
import org.springframework.data.neo4j.core.ReactiveNeo4jTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonService {

    private final ReactiveNeo4jTemplate template;

    public PersonService(ReactiveNeo4jTemplate template) {
        this.template = template;
    }
}
```

If configuring infrastructure manually or using multiple databases, ensure the template and reactive transaction manager share the same `Driver` and database selection. When using `@EnableReactiveNeo4jRepositories`, you can specify the template and transaction manager beans for reactive repositories via the corresponding annotation attributes.

## 3. Reading an Entity by ID with findById

`findById` returns `Mono<T>`. If the entity exists, the publisher emits one entity; if not, the publisher completes without emitting a value.

```java
public Mono<Person> getPerson(String personId) {
    return template.findById(personId, Person.class);
}
```

When you need to turn a missing entity into a business error, use `switchIfEmpty`:

```java
public Mono<Person> getRequiredPerson(String personId) {
    return template.findById(personId, Person.class)
        .switchIfEmpty(Mono.error(
            new PersonNotFoundException(personId)
        ));
}
```

`switchIfEmpty` only runs when the upstream source emits no entity. `PersonNotFoundException` is an application-defined exception. There is no need to check for `null` after subscribing; in Reactor, the absence of a result is represented by an empty publisher.

To check existence without loading the entity, use `existsById`:

```java
public Mono<Boolean> personExists(String personId) {
    return template.existsById(personId, Person.class);
}
```

The result is `Mono<Boolean>`, so a WebFlux controller or downstream service can compose it directly with other publishers.

## 4. Reading Multiple Entities with findAll and findAllById

`findAll(Person.class)` returns `Flux<Person>`:

```java
public Flux<Person> findAllPeople() {
    return template.findAll(Person.class);
}
```

If you only need to read a known collection of IDs:

```java
public Flux<Person> findPeople(Collection<String> personIds) {
    return template.findAllById(personIds, Person.class);
}
```

`Flux` emits each entity as data arrives. You do not need to convert the entire result into a `List` if the caller can process it as a stream. For example, WebFlux can write each element to the response stream when an endpoint returns `Flux<Person>`.

`findAll` does not automatically paginate results. If the dataset is large, bound it in Cypher with `ORDER BY`, `SKIP`, and `LIMIT`, or use a reactive repository with an appropriate pagination API. Avoid loading all nodes just to display a small page.

If you need filtering conditions on a domain type, you can use the template's fluent find API:

The template's fluent find API can also start with `find(Person.class)`, accept a Cypher filter via `matching(String)` or `matching(Statement)`, and execute with `all()`. The filter must reference the exact symbolic name of the root node in the SDN-generated query. When sorting, limiting, or multi-relationship traversal is needed, express it explicitly in custom Cypher with `ORDER BY`, `SKIP`, `LIMIT`, and the required `RETURN` clause; see the `findAll(cypher, parameters, Person.class)` example in the next section.

## 5. Saving Entities with save

`save(entity)` returns a `Mono<T>` containing the saved entity. The write operation only executes when the publisher is subscribed to.

```java
public Mono<Person> createPerson(Person person) {
    return template.save(person);
}
```

If the entity has mapped relationships, the template saves the entity along with related entities according to the mapping. For example, `Person` references `Address`; when saving `Person`, SDN handles the `LIVES_AT` relationship and target node per the mapping configuration.

You can chain multiple steps with `flatMap`:

```java
public Mono<Person> renamePerson(String personId, String newName) {
    return template.findById(personId, Person.class)
        .switchIfEmpty(Mono.error(new PersonNotFoundException(personId)))
        .flatMap(person -> {
            person.rename(newName);
            return template.save(person);
        });
}
```

`flatMap` is used when the inner function returns another publisher. When simply transforming a Java object synchronously, use `map`; when calling another database operation returning `Mono` or `Flux`, use `flatMap` or `concatMap` depending on ordering requirements.

Do not call `subscribe()` inside a service just to trigger a save operation. Return the publisher to the caller so errors, results, and transactions stay within the same pipeline.

## 6. Saving Multiple Entities with saveAll

`saveAll` takes an `Iterable` of entities and returns `Flux<T>`:

```java
public Flux<Person> createPeople(List<Person> people) {
    return template.saveAll(people);
}
```

The publisher emits the saved entities. If the input data is already in a `List`, `saveAll` is a concise way to persist a batch of entities.

If the input is already a `Flux<Person>`, `saveAll(Iterable<T>)` does not accept a publisher directly. You can chain each element with `save`:

```java
public Flux<Person> importPeople(Flux<Person> people) {
    return people.concatMap(template::save);
}
```

`concatMap` processes sequentially and preserves the source emission order. If records are independent and business rules permit bounded parallel writes, you can use `flatMap(template::save, concurrency)` with a concurrency value chosen for database capacity. Avoid unbounded concurrency on a large import stream.

## 7. Running Custom Cypher While Still Mapping Entities

When you need custom Cypher patterns or conditions while still returning `Person` entities, use `findAll` or `findOne` with the query, parameter map, and domain type.

```java
public Flux<Person> findPeopleInCity(String city) {
    String cypher = """
        MATCH (p:Person)-[r:LIVES_AT]->(a:Address)
        WHERE a.city = $city
        RETURN p, collect(r), collect(a)
        ORDER BY p.name
        """;

    Map<String, Object> parameters = Map.of("city", city);

    return template.findAll(cypher, parameters, Person.class);
}
```

To find a single entity:

```java
public Mono<Person> findPersonByName(String name) {
    String cypher = """
        MATCH (p:Person {name: $name})
        OPTIONAL MATCH (p)-[r:LIVES_AT]->(a:Address)
        RETURN p, collect(r), collect(a)
        LIMIT 1
        """;

    return template.findOne(
        cypher,
        Map.of("name", name),
        Person.class
    );
}
```

`findOne` returns `Mono<Person>` and requires the query to be designed to return at most one entity. `LIMIT 1` makes the result cap explicit in the example; if you need to detect multiple matches instead of arbitrarily selecting one, use a dedicated query or uniqueness check.

Parameters `$city` and `$name` are passed in a separate map rather than concatenating user input into Cypher. When a query returns an entity with relationships to map, return all nodes and relationships needed for graph mapping. Returning only the root node may be insufficient if the use case expects hydrated relationship collections.

## 8. Counting and Deleting Entities

Counting entities by domain type:

```java
public Mono<Long> countPeople() {
    return template.count(Person.class);
}
```

Deleting an entity by ID:

```java
public Mono<Void> deletePerson(String personId) {
    return template.deleteById(personId, Person.class);
}
```

`deleteById` returns `Mono<Void>`, meaning the publisher only signals completion or error and emits no deleted entity. If you need to return a status for an API, chain `thenReturn`:

```java
public Mono<String> deletePersonAndRespond(String personId) {
    return template.deleteById(personId, Person.class)
        .thenReturn("Person deletion request submitted");
}
```

Note: deleting an entity through mapping can delete related entities according to SDN's deletion rules. Understand your ownership and relationship model before calling `deleteById`; do not use it in place of deleting only a relationship when target nodes must be preserved.

## 9. Combining Multiple Operations in a Reactive Pipeline

A service often needs to read an entity, check a condition, save changes, and return the result. This can be expressed sequentially with `flatMap`:

```java
public Mono<Person> changeCity(String personId, String newCity) {
    return template.findById(personId, Person.class)
        .switchIfEmpty(Mono.error(new PersonNotFoundException(personId)))
        .flatMap(person -> {
            Address address = person.getAddress();
            if (address == null) {
                return Mono.error(new IllegalStateException(
                    "Person does not have an address"
                ));
            }

            address.setCity(newCity);
            return template.save(person);
        });
}
```

The entire pipeline is described via publishers. There is no synchronous blocking wait between the read step and the write step. When wrapped in a reactive transaction, database operations in the same pipeline can participate in the same transaction.

The example assumes `Person.address` was hydrated when reading the entity. If a query or mapping depth only loads the `Person` node without the `LIVES_AT` relationship, `getAddress()` may return `null`. Ensure the query/depth fetches all associations needed for updates; saving an incompletely loaded entity graph can unintentionally drop relationships.

When there are multiple independent branches, you can combine them with `Mono.zip` or `Mono.when`. Only run in parallel when the branches do not depend on each other's results and the transaction/database can handle that concurrency. For order-dependent steps or updates to the same entity, keeping a sequential chain with `flatMap`/`concatMap` is clearer.

## 10. Managing Reactive Transactions

Spring Data Neo4j provides `ReactiveNeo4jTransactionManager`, which implements Spring's `ReactiveTransactionManager`. In a standard reactive Spring Boot setup, the appropriate transaction manager is typically configured as needed; when configuring manually, create the manager using the same Neo4j `Driver` and database selection used by the reactive client/template.

Example explicit configuration when needed:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;

@Configuration
public class ReactiveNeo4jTransactionConfiguration {

    @Bean
    ReactiveNeo4jTransactionManager reactiveTransactionManager(Driver driver) {
        return new ReactiveNeo4jTransactionManager(driver);
    }
}
```

Place `@Transactional` on service methods returning `Mono` or `Flux`:

```java
import org.springframework.data.neo4j.core.ReactiveNeo4jTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class PersonAddressService {

    private final ReactiveNeo4jTemplate template;

    public PersonAddressService(ReactiveNeo4jTemplate template) {
        this.template = template;
    }

    @Transactional
    public Mono<Person> movePerson(String personId, String addressId) {
        return template.findById(personId, Person.class)
            .switchIfEmpty(Mono.error(new PersonNotFoundException(personId)))
            .flatMap(person -> template.findById(addressId, Address.class)
                .switchIfEmpty(Mono.error(new AddressNotFoundException(addressId)))
                .flatMap(address -> {
                    person.setAddress(address);
                    return template.save(person);
                }));
    }
}
```

`PersonNotFoundException` and `AddressNotFoundException` are application-defined business exceptions. Both reads and the save reside inside the single publisher returned from the transactional method; when that publisher is subscribed to, the reactive transaction wraps the chain of operations.

Spring detects the reactive return type to apply reactive transaction management. Reactive transactions store state in the Reactor Context rather than relying on `ThreadLocal` like imperative transactions. Therefore, operations that must share a transaction must stay within the same reactive pipeline/context.

Do not call `.subscribe()` inside a transactional method to launch a detached branch. A new subscription may not carry the current pipeline's transaction context. Nor should you call `.block()` to wait for another operation; blocking defeats non-blocking execution and can cause deadlocks or exhaust event-loop threads.

If the application has multiple transaction managers, explicitly specify the reactive manager with `@Transactional(transactionManager = "...")` to prevent Spring from selecting an imperative manager by mistake.

## 11. Using TransactionalOperator for Explicit Transactions

When you prefer not to use annotations or need programmatic transaction wrapping around a pipeline, use `TransactionalOperator`:

Suppose an application needs to save a user and a separate audit node in the same business operation:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("PersonAudit")
public class PersonAudit {

    @Id
    @GeneratedValue
    private Long id;

    private String personId;
    private String action;

    protected PersonAudit() {
    }

    public PersonAudit(String personId, String action) {
        this.personId = personId;
        this.action = action;
    }

    public String getPersonId() {
        return personId;
    }

    public String getAction() {
        return action;
    }
}
```

```java
import org.springframework.data.neo4j.core.ReactiveNeo4jTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.ReactiveTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

@Service
public class PersonRegistrationWorkflow {

    private final ReactiveNeo4jTemplate template;
    private final TransactionalOperator transactionalOperator;

    public PersonRegistrationWorkflow(
            ReactiveNeo4jTemplate template,
            ReactiveTransactionManager transactionManager) {
        this.template = template;
        this.transactionalOperator = TransactionalOperator.create(transactionManager);
    }

    public Mono<Person> createPerson(Person person) {
        Mono<Person> work = template.save(person)
            .flatMap(saved -> template.save(
                new PersonAudit(saved.getPersonId(), "CREATED")
            ).thenReturn(saved));

        return work.as(transactionalOperator::transactional);
    }
}
```

`TransactionalOperator` wraps the entire `work` publisher. When the publisher completes successfully, the transaction commits; on error, the transaction rolls back according to reactive transaction rules. Writing `.as(transactionalOperator::transactional)` keeps the pipeline intact and clarifies the transaction boundary.

A reactive transaction begins upon subscription. If a consumer cancels the subscription before the transactional flow finishes, the transaction may roll back. With multi-element `Flux` streams, consider operators like `take`, `next`, or timeouts carefully because they can send cancel signals before all results are consumed.

## 12. Publishers Execute Only When Subscribed To

A common mistake when getting started with the reactive template is assuming that calling a method immediately executes the query:

```java
Mono<Person> saved = template.save(person);
// No write operation is triggered just by creating the publisher.
```

A publisher describes the work to be performed. Execution starts when a subscriber subscribes. In WebFlux applications, the framework subscribes to the publisher returned by the controller. In messaging or batch flows, the corresponding integration framework can also manage subscriptions.

Controller example:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/people")
public class PersonController {

    private final PersonService service;

    public PersonController(PersonService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public Mono<Person> get(@PathVariable String id) {
        return service.getRequiredPerson(id);
    }

    @GetMapping
    public Flux<Person> list() {
        return service.findAllPeople();
    }
}
```

The controller returns publishers for WebFlux to handle. There is no need to manually subscribe in the controller or service.

## 13. Backpressure and Consuming Flux

`Flux` follows Reactive Streams, allowing the subscriber to regulate how many elements it wants via demand. This is helpful when reading many entities, though it does not mean every pipeline automatically uses constant memory.

Example processing each person without collecting the whole result set:

```java
public Flux<String> listPersonNames() {
    return template.findAll(Person.class)
        .map(Person::getName);
}
```

If you call `collectList()`, all results are held in memory before emitting `Mono<List<Person>>`:

```java
public Mono<List<Person>> loadAllPeopleIntoMemory() {
    return template.findAll(Person.class).collectList();
}
```

Only use `collectList()` when the result size is bounded and holding the full list is necessary. For large datasets, prefer streaming, pagination, or limiting element counts. Backpressure coordinates producer/consumer rates, but it does not replace bounded query design.

## 14. Distinguishing ReactiveNeo4jTemplate and ReactiveNeo4jRepository

Both APIs use SDN's reactive mapping but serve different code organization patterns:

| Criterion | `ReactiveNeo4jRepository` | `ReactiveNeo4jTemplate` |
|---|---|---|
| Usage style | Domain-oriented repository interface | Template API injected into services or custom fragments |
| CRUD | Provided out of the box via reactive repository interfaces | Called directly via template methods |
| Querying | Derived queries, `@Query`, QBE, and repository extensions | Custom Cypher, Cypher-DSL statements, and fluent operations |
| Organization | Separate data-access contract | Flexible when coordinating multiple domain operations in a service |
| Result types | `Mono` and `Flux` | `Mono` and `Flux` |

If the application already has a repository for an entity, you do not need to replace all repositories with the template. You can keep repositories for standard CRUD and inject the template in a service when specialized domain operations are needed. Both share the same mapping infrastructure when properly configured.

## 15. Mistakes to Avoid

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Query does not run | Created `Mono`/`Flux` without a subscriber | Return the publisher to WebFlux or subscribe at the proper application boundary. |
| Reactive pipeline is blocked | Called imperative `Neo4jTemplate` or blocking Driver inside a reactive flow | Use `ReactiveNeo4jTemplate`/reactive repositories and reactive client end-to-end. |
| Write runs outside transaction | Called `.subscribe()` creating a detached subscription inside service | Compose operations with `flatMap`/`then` in the same pipeline. |
| Event loop blocked | Used `.block()` or called blocking imperative APIs | Use `ReactiveNeo4jTemplate` and return publishers throughout. |
| `Mono` has no value | Entity not found | Use `switchIfEmpty` to handle not-found cases. |
| Passing `Flux` to `saveAll` | API expects `Iterable`, not a Publisher | Use `concatMap(template::save)` or prepare an appropriate `Iterable`. |
| Transaction does not roll back as expected | Split subscription in pipeline or wrong transaction manager selected | Check Reactor Context, transaction manager, and where subscription occurs. |
| Reading lots of data spikes memory | Collected unbounded `Flux` with `collectList()` | Use streaming, pagination, or result limits. |
| Transaction rolls back when client disconnects | Subscription cancelled before publisher completes | Design endpoints/consumers and limit operators to align with transaction scope. |
| Returned entity missing relationships | Custom Cypher does not return all data required for hydration | Return the nodes and relationships needed for mapping. |

## 16. Testing Reactive Publishers

When testing `ReactiveNeo4jTemplate`, you must subscribe to the publisher for database operations to execute. `StepVerifier` in `reactor-test` lets you assert values, empty publishers, and errors without calling `block()` in tests.

Example testing an existing entity and a missing case:

```java
import reactor.test.StepVerifier;

StepVerifier.create(template.findById("P-100", Person.class))
    .expectNextMatches(person -> "An".equals(person.getName()))
    .verifyComplete();

StepVerifier.create(template.findById("missing", Person.class))
    .verifyComplete();
```

You can test write operations the same way:

```java
StepVerifier.create(template.save(person))
    .expectNextMatches(saved -> saved.getPersonId().equals(person.getPersonId()))
    .verifyComplete();
```

For transactions, build a scenario where a later step emits an error and verify that prior changes rolled back. Then query the database again with a new publisher to verify the actual committed state. Tests should run against an isolated Neo4j instance without sharing state across test cases.

## 17. Workflow for Adopting ReactiveNeo4jTemplate

1. Identify the entities and relationships to work with; apply Spring Data Neo4j mapping annotations.
2. Inject `ReactiveNeo4jTemplate` into services or custom repository fragments.
3. Choose `Mono` for at-most-one results and `Flux` for multiple results.
4. Use `findById`, `findAll`, `findAllById`, `findOne`, or `findAll` with Cypher as needed.
5. Use `save`, `saveAll`, `count`, `existsById`, and `deleteById` for corresponding operations.
6. Chain steps using Reactor operators; do not call `block()` or `subscribe()` inside services.
7. Annotate reactive-returning methods with `@Transactional` or use `TransactionalOperator`.
8. Ensure all operations in a transaction remain within the same Reactor Context.
9. Control backpressure, avoid buffering large datasets in memory, and test error/cancellation cases too.

## 18. Summary

`ReactiveNeo4jTemplate` provides a domain-aware API for working with Neo4j entities in the reactive model. `findById` and `findOne` return `Mono`; `findAll` and `findAllById` return `Flux`; `save` returns `Mono`; `saveAll` returns `Flux`; `count` returns `Mono<Long>`; and `deleteById` returns `Mono<Void>`. Custom Cypher can still map to entities as long as it returns the data needed for mapping.

Publishers only execute when subscribed to, so pass `Mono` or `Flux` through services and controllers instead of manually subscribing or blocking. Use `ReactiveNeo4jTransactionManager` with reactive `@Transactional` or `TransactionalOperator`; transaction state lives in the Reactor Context and operations requiring atomicity must share the same pipeline. When reading large datasets, leverage streaming and backpressure while avoiding `collectList()` on unbounded result sets.

## References

- [Spring Data Neo4j – ReactiveNeo4jTemplate API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jTemplate.html)
- [Spring Data Neo4j – ReactiveNeo4jOperations API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jOperations.html)
- [Spring Data Neo4j – ReactiveNeo4jTransactionManager API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/ReactiveNeo4jTransactionManager.html)
- [Spring Framework – Reactive Transactions](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
