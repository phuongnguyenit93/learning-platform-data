# Distinguishing Driver Imperative, Asynchronous, and Reactive APIs

When an application accesses Neo4j, how it invokes the database directly affects how the processing thread waits for results, consumes records, and manages resources. The Neo4j Java Driver provides a synchronous (imperative) API, an asynchronous API, and a reactive API. Spring Data Neo4j (SDN) builds two access models at the Spring level: imperative and reactive.

These three concepts are related, not synonymous:

- **Imperative** invokes an operation and waits for the result immediately on the current thread. The API returns entities, lists, or regular values.
- **Asynchronous** starts a non-blocking operation and represents the future result with `CompletionStage` or `CompletableFuture`. Application code composes callbacks or stages to handle completion.
- **Reactive** describes a processing pipeline using a `Publisher`. The consumer requests data on demand; the driver regulates record fetching to support backpressure.

In SDN, the reactive model uses Project Reactor with `Mono` and `Flux`, alongside `ReactiveNeo4jRepository`, `ReactiveNeo4jTemplate`, and `ReactiveNeo4jClient`. The Driver's asynchronous API does not have an equivalent dedicated set of Spring Data repositories. Therefore, when talking about reactive access in SDN, the focus is on Reactive Streams and Reactor.

After this lesson, you can:

- Distinguish between synchronous, asynchronous, and reactive operations.
- Choose between `Session`, `AsyncSession`, or `ReactiveSession` of the Neo4j Java Driver.
- Recognize `CompletionStage`, `Mono`, `Flux`, and `Publisher`.
- Declare reactive repositories and process results using Reactor pipelines.
- Use `ReactiveNeo4jTemplate` and `ReactiveNeo4jClient` for custom queries.
- Configure `ReactiveNeo4jTransactionManager` and coordinate multiple operations in a reactive transaction.
- Avoid blocking, manual subscribing, and session leaks in reactive pipelines.

## 1. Three Result-Processing Models

Suppose an application needs to find all people in a city. All three models can send the same Cypher query, but how they receive the results differs:

~~~mermaid
flowchart TD
    Q["MATCH Person by city"] --> I["Imperative"]
    Q --> A["Asynchronous"]
    Q --> R["Reactive"]
    I --> I1["Wait for result on calling thread"]
    I1 --> I2["List<Person>"]
    A --> A1["Continue other work"]
    A1 --> A2["CompletionStage / CompletableFuture"]
    R --> R1["Publisher awaits subscriber"]
    R1 --> R2["Flux<Person>"]
    R2 --> R3["Consumer requests records on demand"]
~~~

| Criterion | Imperative | Asynchronous | Reactive |
|---|---|---|---|
| Driver API type | Session | AsyncSession | ReactiveSession |
| Common result types | Direct value, List, Record | CompletionStage, CompletableFuture | Publisher, Mono, Flux |
| Processing style | Call and wait | Compose stages/callbacks | Declare operator chains |
| Does the calling thread block on I/O? | Yes | Does not block at the call site | Does not block at the call site |
| Record delivery rate control | Driver manages fetching and buffering via sync API | Async cursor handling | Consumer controls demand; driver supports backpressure |
| SDN integration | Neo4jRepository, Neo4jTemplate, Neo4jClient | No separate async repository suite in SDN | ReactiveNeo4jRepository, ReactiveNeo4jTemplate, ReactiveNeo4jClient |
| Best suited when | Spring MVC apps or sequential processing flows | Coordinating non-blocking tasks via CompletionStage | End-to-end Reactive Streams applications |

The reactive API does not inherently make a single Cypher query execute faster. It changes how the application utilizes resources while waiting for I/O and consuming results. Actual throughput still depends on the Cypher execution plan, indexes, record count, network latency, and post-query processing work.

## 2. Imperative: Calling and Receiving Results Directly

The Java Driver's synchronous API uses `Session`. When executing a query and reading results, the current thread waits until the driver receives the required data.

~~~java
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;

public List<String> findPersonNames(Driver driver, String city) {
    try (Session session = driver.session()) {
        return session.executeRead(tx ->
            tx.run(
                """
                MATCH (p:Person {city: $city})
                RETURN p.name AS name
                ORDER BY name
                """,
                Map.of("city", city)
            )
            .list(record -> record.get("name").asString())
        );
    }
}
~~~

This example uses the Driver's managed read transaction. The session is closed with try-with-resources once the work finishes. The return value is `List<String>`; the method returns control to the caller only after the read operation completes.

At the SDN level, the imperative model typically uses:

- `Neo4jRepository` with methods returning entities, `Optional`, or collections.
- `Neo4jTemplate` with methods returning entities or `List`.
- `Neo4jClient` with results retrieved via the synchronous API.

Repository example:

~~~java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository
        extends Neo4jRepository<Person, Long> {

    Optional<Person> findByEmail(String email);

    List<Person> findByCity(String city);
}
~~~

The imperative model is straightforward to read and debug. The trade-off is that each I/O operation holds the calling thread while waiting for results. In applications with high concurrency, the number of threads waiting on the database becomes a resource factor to manage.

## 3. Asynchronous: Using CompletionStage with AsyncSession

The Neo4j Java Driver's asynchronous API uses `AsyncSession`. Operations such as running a query or executing a transaction return a `CompletionStage`. Calling code can proceed with other work and compose stages using `thenApply`, `thenCompose`, or `whenComplete`.

The example below runs a read query and processes records as the cursor becomes ready:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletionException;
import java.util.concurrent.CompletionStage;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.async.AsyncSession;

public CompletionStage<List<String>> findPeople(Driver driver, String city) {
    AsyncSession session = driver.session(AsyncSession.class);

    CompletionStage<List<String>> work = session.executeReadAsync(tx ->
        tx.runAsync(
            """
            MATCH (p:Person {city: $city})
            RETURN p.name AS name
            """,
            Map.of("city", city)
        ).thenCompose(cursor -> {
            List<String> names = new ArrayList<>();
            return cursor.forEachAsync(record ->
                names.add(record.get("name").asString())
            ).thenApply(summary -> names);
        })
    );

    return work.handle((names, error) ->
        session.closeAsync().thenApply(ignored -> {
            if (error != null) {
                throw new CompletionException(error);
            }
            names.forEach(System.out::println);
            return names;
        })
    ).thenCompose(stage -> stage);
}
~~~

Key points to note:

- `AsyncSession` is created from `Driver` with the `AsyncSession` session type.
- `executeReadAsync` runs a Driver-managed read transaction.
- `runAsync` returns a `CompletionStage` containing the result cursor.
- `forEachAsync` processes records as the cursor supplies data; the example collects names into a local list to return after the transaction.
- The session must be closed via `closeAsync` when the work chain finishes, even on error; the example awaits the session-closing stage before returning the result.

Do not call `get()` or `join()` on a `CompletableFuture` on the processing thread if your goal is to avoid synchronous waiting; those calls turn an asynchronous operation into a blocking wait. Compose stages using `thenApply`, `thenCompose`, `exceptionally`, or `whenComplete` instead.

Asynchronous does not mean reactive. `CompletionStage` represents a future result, but does not provide a Reactive Streams demand contract allowing consumers to request specific numbers of records. The Driver provides an asynchronous cursor API for per-record processing; however, the composition model remains `CompletionStage` and callbacks.

In Java 21 and later, Neo4j documentation also notes the async API as a fitting option alongside virtual threads. When choosing a model, consider both application architecture and operational characteristics rather than relying solely on the non-blocking label.

Managed transaction functions like **executeReadAsync** and **executeWriteAsync** may be retried by the Driver upon transient errors. Therefore, avoid performing side effects outside the database inside callbacks, such as sending emails or publishing messages without deduplication. Perform them after the transaction completes or design the operations to be idempotent.

## 4. Reactive: Describing Data Streams with Publisher

The Neo4j Java Driver's Reactive API uses `ReactiveSession` and returns a Reactive Streams `Publisher`. In the Spring ecosystem, Project Reactor provides two commonly used types:

The Driver has two reactive variants: the **org.neo4j.driver.reactivestreams** package implements Reactive Streams and integrates with Reactor; the **org.neo4j.driver.reactive** package uses the Java Flow API such as **Flow.Publisher**. SDN uses the Reactive Streams/Project Reactor model in its Spring reactive APIs.

| Type | Element Count | Meaning |
|---|---:|---|
| Mono<T> | 0 or 1 | A single result or no result |
| Flux<T> | 0 to many | A stream of results that may contain multiple elements |

For example, finding a person by email fits `Mono<Person>`; a list of people by city fits `Flux<Person>`.

A `Publisher` only describes the work to be done. A reactive query only begins executing when a subscriber subscribes. In WebFlux, the framework typically subscribes on the application's behalf when handling requests. In tests, `StepVerifier` can subscribe and assert signals.

Reactive Streams includes a backpressure mechanism. The consumer emits demand signals indicating how many elements it is ready to receive; the driver throttles record requests from the server to match the consumption rate. This is useful when result sets are large or per-record processing takes time, because the application does not have to receive and buffer the entire result set upfront.

## 5. Using ReactiveNeo4jRepository

SDN provides `ReactiveNeo4jRepository` for the reactive model. This interface extends Spring Data's reactive contracts, including `ReactiveCrudRepository`, `ReactiveSortingRepository`, and `ReactiveQueryByExampleExecutor`.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface ReactivePersonRepository
        extends ReactiveNeo4jRepository<Person, Long> {

    Mono<Person> findByEmail(String email);

    Flux<Person> findByCity(String city);
}
~~~

Inherited methods also return reactive types:

- `findById(id)` returns `Mono<Person>`.
- `findAll()` returns `Flux<Person>`.
- `save(person)` returns `Mono<Person>`.
- `saveAll(entities)` returns `Flux<Person>`.
- `deleteById(id)` returns `Mono<Void>`.
- `count()` returns `Mono<Long>`.

Service example searching by city:

~~~java
import reactor.core.publisher.Flux;

import org.springframework.stereotype.Service;

@Service
public class PersonQueryService {

    private final ReactivePersonRepository personRepository;

    public PersonQueryService(ReactivePersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    public Flux<PersonSummary> findByCity(String city) {
        return personRepository.findByCity(city)
            .map(person -> new PersonSummary(
                person.getPersonCode(),
                person.getName(),
                person.getCity()
            ));
    }
}
~~~

The method returns a `Flux` to the caller. There is no need to call `subscribe()` inside the service, and no need to collect the result into a `List` just to return it to a controller. When a WebFlux controller returns `Flux<PersonSummary>`, the framework can consume the stream reactively.

## 6. Combining Multiple Operations with Reactor

In the imperative model, code typically calls a repository, receives an entity, and then proceeds to the next call. In reactive code, chain `Publisher`s using operators such as `flatMap`, `map`, `then`, `zip`, or `switchIfEmpty`.

Example creating a profile and then recording an event using `ReactiveNeo4jClient`:

~~~java
import reactor.core.publisher.Mono;

import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonRegistrationService {

    private final ReactivePersonRepository personRepository;
    private final ReactiveNeo4jClient neo4jClient;

    public PersonRegistrationService(
            ReactivePersonRepository personRepository,
            ReactiveNeo4jClient neo4jClient) {
        this.personRepository = personRepository;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public Mono<Person> register(Person person) {
        return personRepository.save(person)
            .flatMap(saved ->
                neo4jClient.query("""
                    MATCH (p:Person {personCode: $personCode})
                    CREATE (p)-[:HAS_EVENT]->(
                        :PersonEvent {eventType: $eventType}
                    )
                    """)
                    .bind(saved.getPersonCode()).to("personCode")
                    .bind("REGISTERED").to("eventType")
                    .run()
                    .thenReturn(saved)
            );
    }
}
~~~

This flow has the following steps:

1. `save(person)` emits `Mono<Person>`.
2. `flatMap` receives the saved entity and constructs a `Publisher` for the event-writing query.
3. `run()` returns `Mono<ResultSummary>`; the write operation only runs when subscribed.
4. `thenReturn(saved)` waits for the event query to finish and then re-emits the entity.

Because the method is annotated with `@Transactional` and returns a `Mono`, Spring can manage a reactive transaction wrapping the entire chain. If the event-writing operation fails and the error propagates out of the chain, the transaction can roll back the saved `Person` node as well.

Do not call `subscribe()` inside `register()`. Manually subscribing detaches the event-writing chain from the `Publisher` managed by Spring; the transaction might complete before the detached work finishes, and errors would not propagate back to the caller.

## 7. Using ReactiveNeo4jTemplate for Entity Queries

`ReactiveNeo4jTemplate` is the reactive counterpart of SDN's template. It provides operations on mapped entities without requiring a separate repository declaration for every node type.

Example finding all people in a city using Cypher:

~~~java
import java.util.Map;

import reactor.core.publisher.Flux;

import org.springframework.data.neo4j.core.ReactiveNeo4jTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonTemplateService {

    private final ReactiveNeo4jTemplate template;

    public PersonTemplateService(ReactiveNeo4jTemplate template) {
        this.template = template;
    }

    public Flux<Person> findPeopleInCity(String city) {
        return template.findAll(
            """
            MATCH (p:Person)
            WHERE p.city = $city
            RETURN p
            ORDER BY p.name
            """,
            Map.of("city", city),
            Person.class
        );
    }
}
~~~

Common template return types:

| Method | Return Type |
|---|---|
| findById(id, Person.class) | Mono<Person> |
| findAll(Person.class) | Flux<Person> |
| findAll(cypher, params, Person.class) | Flux<Person> |
| findOne(cypher, params, Person.class) | Mono<Person> |
| save(person) | Mono<Person> |
| count(Person.class) | Mono<Long> |
| deleteById(id, Person.class) | Mono<Void> |

All operations return a `Publisher`. Do not assume that merely invoking the method sends the query to Neo4j.

## 8. Testing Publishers with StepVerifier

You do not need to call `block()` to verify results in unit tests. Reactor Test provides `StepVerifier` to subscribe, signal demand, and assert emitted elements as well as completion states:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;

import reactor.test.StepVerifier;

@DataNeo4jTest
class ReactivePersonRepositoryTests {

    @Autowired
    private ReactivePersonRepository personRepository;

    @Test
    void findsPeopleByCity() {
        StepVerifier.create(personRepository.findByCity("Da Nang"))
            .expectNextMatches(person ->
                person.getCity().equals("Da Nang")
            )
            .expectNextCount(1)
            .verifyComplete();
    }
}
~~~

This example assumes the test data contains exactly two people in Da Nang. In real tests, prepare deterministic fixture data before asserting element counts. `StepVerifier` also supports error verification via **expectError** or **expectErrorMatches**.

## 9. Using ReactiveNeo4jClient for Custom Results

`ReactiveNeo4jClient` is suitable when a query returns scalars, maps, or DTOs instead of entity graphs. For example, reading person names by city:

~~~java
import reactor.core.publisher.Flux;

import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import org.springframework.stereotype.Service;

@Service
public class PersonReadClient {

    private final ReactiveNeo4jClient client;

    public PersonReadClient(ReactiveNeo4jClient client) {
        this.client = client;
    }

    public Flux<String> findNames(String city) {
        return client.query("""
            MATCH (p:Person)
            WHERE p.city = $city
            RETURN p.name AS name
            ORDER BY name
            """)
            .bind(city).to("city")
            .fetchAs(String.class)
            .mappedBy((typeSystem, record) ->
                record.get("name").asString()
            )
            .all();
    }
}
~~~

`all()` returns a `Flux` of all records. `first()` returns a `Mono` containing the first record if present. `one()` requires exactly one record and emits an error if more than one is returned. For write statements that do not read records, use `run()` to obtain `Mono<ResultSummary>`.

`ReactiveNeo4jClient` only executes the query when the `Publisher` is subscribed to. Therefore, you can build a `Publisher` in a service, compose it with other operations, and return it to the caller without blocking the thread.

## 10. Configuring the Reactive Transaction Manager

Spring Boot auto-configures reactive Neo4j access when Project Reactor is on the classpath. However, current Spring Boot documentation notes that `ReactiveTransactionManager` is not auto-configured in reactive applications. If you need transaction annotations or a reactive transaction template, declare a `ReactiveNeo4jTransactionManager`.

~~~java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.transaction.annotation.EnableTransactionManagement;

import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;

@Configuration
@EnableTransactionManagement
public class ReactiveNeo4jTransactionConfiguration {

    @Bean
    ReactiveNeo4jTransactionManager reactiveTransactionManager(
            Driver driver,
            ReactiveDatabaseSelectionProvider databaseSelectionProvider) {

        return new ReactiveNeo4jTransactionManager(
            driver,
            databaseSelectionProvider
        );
    }
}
~~~

In this configuration, the transaction manager uses the Spring-managed `Driver` and database selection provider. Reactive repositories look for a transaction manager bean named `reactiveTransactionManager` by default; you can specify a different bean name using `transactionManagerRef` in `EnableReactiveNeo4jRepositories`.

If you are not using Spring Boot, SDN provides `AbstractReactiveNeo4jConfig` to set up the reactive infrastructure. You can extend this class, provide a `Driver`, and enable `EnableReactiveNeo4jRepositories` and `EnableTransactionManagement`. The abstract configuration creates the required reactive beans such as `ReactiveNeo4jClient`, `ReactiveNeo4jTemplate`, and `ReactiveNeo4jTransactionManager` based on the provided `Driver`.

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.AuthTokens;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.config.AbstractReactiveNeo4jConfig;
import org.springframework.data.neo4j.repository.config.EnableReactiveNeo4jRepositories;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableReactiveNeo4jRepositories(basePackages = "com.acme.graph.repository")
@EnableTransactionManagement
public class Neo4jReactiveConfiguration extends AbstractReactiveNeo4jConfig {

    @Override
    @Bean
    public Driver driver() {
        return GraphDatabase.driver(
            "bolt://localhost:7687",
            AuthTokens.basic("neo4j", "secret")
        );
    }
}
~~~

Do not create extra standalone `Driver` or `ReactiveNeo4jClient` instances unless you have distinct configuration needs. Repositories, templates, clients, and the transaction manager must share the appropriate `Driver` infrastructure to participate in the same transactions properly.

## 11. Reactive Transactions Propagate via Reactor Context

Spring's imperative transactions are typically bound to the executing thread. Reactive transactions are propagated through the Reactor `Context`. Consequently, a `Publisher` chain can switch across schedulers while preserving the transaction context as long as it remains within the same Reactor pipeline.

Example:

~~~java
@Transactional
public Mono<PurchaseOrder> createOrder(PurchaseOrder order) {
    return orderRepository.save(order)
        .flatMap(saved ->
            eventClient.createOrderEvent(saved.getOrderCode())
                .thenReturn(saved)
        );
}
~~~

The transaction boundary spans the subscription and completion of the `Publisher` chain. Database operations inside the chain participate in the same Spring-managed reactive transaction.

Rules to remember:

- Reactive transactional methods should return `Mono` or `Flux` so Spring can manage the transaction lifecycle.
- Return the `Publisher` instead of subscribing manually inside the service.
- Do not call `block()` inside a reactive application pipeline.
- Use the same reactive transaction manager and `Driver` configured for SDN.
- When using `ReactiveNeo4jClient` or `ReactiveNeo4jTemplate`, let them participate in transactions through Spring's infrastructure.
- Do not open a separate Driver transaction inside the pipeline if you want that operation to roll back together with the Spring transaction.

You can use `TransactionalOperator` when you want programmatic control over transaction boundaries:

~~~java
import org.springframework.transaction.reactive.TransactionalOperator;

public Mono<Person> registerWithOperator(Person person) {
    return personRepository.save(person)
        .flatMap(saved ->
            eventService.writeRegisteredEvent(saved)
                .thenReturn(saved)
        )
        .as(transactionalOperator::transactional);
}
~~~

`TransactionalOperator` takes the configured `ReactiveTransactionManager` and wraps the `Publisher` chain in a transaction. This approach is useful when a transaction should apply to a specific segment of a pipeline rather than the entire method.

## 12. Backpressure and Memory Management

Reactive Streams enables the consumer to control the rate at which records are received. When a consumer processes slowly, it does not request additional records until it is ready. The Driver can throttle fetching results from Neo4j according to this demand.

For example, streaming data via `Flux`:

~~~java
public Flux<PersonSummary> streamPeople(String city) {
    return personRepository.findByCity(city)
        .map(this::toSummary);
}
~~~

Do not collect the entire result into a `List` if the use case calls for streaming:

~~~java
// This loads all results into memory before emitting a List.
public Mono<List<Person>> loadAllPeople() {
    return personRepository.findAll().collectList();
}
~~~

`collectList()` is appropriate when the dataset is bounded and the caller genuinely needs a complete collection. For large datasets, keep the `Flux` and process element-by-element or paginate at the query layer.

Backpressure does not bound the size of data produced by a single element. If a single record contains a huge object graph or the application caches all elements itself, memory usage can still grow high. Limit data in Cypher, load only necessary relationships, and watch out for operators that buffer elements.

## 13. Session and Subscription Management

When using SDN's `ReactiveNeo4jRepository`, `ReactiveNeo4jTemplate`, or `ReactiveNeo4jClient`, prefer Spring-configured beans so SDN manages sessions, transactions, and mapping.

If you use the Driver's `ReactiveSession` directly, the session must be created and closed inside the pipeline. A `Publisher` only runs when subscribed to; creating a session ahead of time and leaving the `Publisher` unsubscribed can keep a session open before any query executes.

The Driver demonstrates reactive resource management using `usingWhen`:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import org.neo4j.driver.Record;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.reactivestreams.ReactiveResult;
import org.neo4j.driver.reactivestreams.ReactiveSession;

// driver is injected by Spring.
Flux<Record> records = Flux.usingWhen(
    Mono.fromSupplier(() -> driver.session(
        ReactiveSession.class,
        SessionConfig.builder().build()
    )),
    session -> Mono.fromDirect(
        session.run("MATCH (p:Person) RETURN p.name AS name")
    ).flatMapMany(ReactiveResult::records),
    ReactiveSession::close
);
~~~

`usingWhen` ties session creation, query execution, and session closing to the same `Publisher` lifecycle. On completion, error, or cancellation, cleanup runs via the corresponding resource callbacks. For typical SDN applications, you do not need to manage sessions manually like this because `ReactiveNeo4jClient` and `ReactiveNeo4jTemplate` handle it for you.

## 14. Choosing the Right Model

| Application Context | Recommendation |
|---|---|
| Spring MVC, sequential CRUD, team familiar with sync code | Imperative repositories and Neo4jTemplate |
| Application coordinating async tasks via CompletionStage | Neo4j Java Driver AsyncSession |
| Spring WebFlux and end-to-end Reactor pipeline from HTTP to database | ReactiveNeo4jRepository, ReactiveNeo4jTemplate, and ReactiveNeo4jClient |
| Large result sets consumed incrementally at the consumer's pace | Reactive API with Flux and backpressure |
| Imperative application on Java 21+ evaluating virtual threads | Benchmark sync/async APIs under realistic load |

Neo4j documentation recommends the reactive API for applications already built in a reactive style with reactive workflow requirements. For other cases, the sync or async API is usually appropriate; async is also highlighted as a good fit when using virtual threads on Java 21 or later.

Do not switch to reactive merely assuming every application will become faster. If the entire stack is imperative, adding a few `Mono` or `Flux` wrappers in the middle does not automatically turn blocking calls into non-blocking ones. Choose a consistent model across the web, service, and data access layers.

Spring Data Neo4j discourages mixing imperative and reactive database access within the same application. When migrating from a legacy system, keep boundaries clear and avoid calling imperative repositories from a reactive event loop.

## 15. Common Pitfalls

**Confusing asynchronous with reactive.** `CompletionStage` represents a future result; Reactive Streams adds `Publisher` and demand/backpressure. The two models have different composition patterns.

**Using imperative repositories in WebFlux.** Synchronous repositories block the request-handling thread. Use `ReactiveNeo4jRepository` in reactive pipelines.

**Calling block() in a request pipeline.** `block()` waits for the result and defeats the non-blocking benefits. Return `Mono` or `Flux` to the framework.

**Calling subscribe() in a service.** This creates a detached subscription outside the stream managed by the caller. Return the `Publisher` so the caller controls execution timing.

**Creating a reactive session before the Publisher is subscribed to.** The session may remain held open with no query running. Create and close the session inside the pipeline or use SDN's client/template.

**Collecting Flux into a List too early.** `collectList()` buffers the entire result in memory. Keep `Flux` when you need streaming and per-record processing.

**Missing ReactiveNeo4jTransactionManager.** Spring Boot can auto-configure reactive access when Reactor is on the classpath, but the reactive transaction manager must be declared explicitly per current configuration behavior.

**Calling Driver directly outside an SDN transaction.** A manually opened reactive or async session does not automatically join a Spring-managed transaction. Use `ReactiveNeo4jClient` or a query runner bound to the current transaction.

**Mixing both access models in the same execution path.** Calling a blocking repository from a reactive pipeline can occupy the event loop. Use the reactive API end-to-end or isolate the imperative part behind a controlled boundary.

## 16. Self-Check

1. How do imperative, asynchronous, and reactive differ in how they represent results?
2. What data type does `AsyncSession` return for asynchronous operations?
3. How do `Mono` and `Flux` differ in element cardinality?
4. How does backpressure help control the flow of records from Neo4j to the consumer?
5. Why does SDN have `ReactiveNeo4jRepository` but no equivalent `AsyncNeo4jRepository` suite?
6. When should you use `ReactiveNeo4jTemplate` or `ReactiveNeo4jClient` instead of a repository?
7. Why does `ReactiveNeo4jTransactionManager` need to be configured explicitly in Spring Boot?
8. Why should you avoid calling `block()` or `subscribe()` inside a reactive service?
9. Why must `ReactiveSession` be created and closed within the same `Publisher` lifecycle?
10. When might the async API with `CompletionStage` be more suitable than the reactive API?

**Hands-on Exercise:** Build a Person management application with three access variants. The first variant uses `Neo4jRepository` and returns `List<Person>`. The second variant uses `AsyncSession` and `CompletionStage` to process results after the query completes. The third variant uses `ReactiveNeo4jRepository` to return `Flux<Person>` by city and `Mono<Person>` by email. Extend the reactive variant with `ReactiveNeo4jClient` to record an event within the same `@Transactional` method. Use `StepVerifier` to assert results, not-found cases, query errors, and verify transaction rollback when the event-writing step fails. Finally, compare how record flow, sessions, and memory are managed across the three variants.

## References

- [Spring Data Neo4j — Getting Started: imperative and reactive models](https://docs.spring.io/spring-data/neo4j/reference/getting-started.html)
- [Spring Data Neo4j API — ReactiveNeo4jRepository](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/ReactiveNeo4jRepository.html)
- [Spring Data Neo4j API — ReactiveNeo4jTemplate](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jTemplate.html)
- [Spring Data Neo4j API — ReactiveNeo4jClient](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jClient.html)
- [Spring Data Neo4j API — EnableReactiveNeo4jRepositories](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/config/EnableReactiveNeo4jRepositories.html)
- [Spring Boot — Working with Neo4j and reactive transaction configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Neo4j Java Driver Manual — Control results flow with reactive streams](https://neo4j.com/docs/java-manual/current/reactive/)
- [Neo4j Java Driver Manual — Run non-blocking asynchronous queries](https://neo4j.com/docs/java-manual/current/async/)
