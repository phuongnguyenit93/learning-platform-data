# Mono, Flux, Subscription, and When Queries Execute

This lesson belongs to the **Reactive Access** chapter of the **SPRING_DATA_NEO4J** module. Spring Data Neo4j supports both imperative and reactive access styles. With reactive access, repositories, templates, and clients return Project Reactor publisher types such as `Mono<T>` and `Flux<T>`. These types describe a stream of results to be delivered to a subscriber; they are not values already fetched from the database.

The most important distinction is that **creating a publisher and executing a query happen at two different times**. When calling `repository.findById(id)`, the application receives a `Mono<Person>`. This call describes the work to be performed. The Neo4j query is only triggered when a subscription occurs. Therefore, reactive code must compose and return publishers so the framework or consuming component performs the subscription at the right boundary.

## 1. Reactive Access in Spring Data Neo4j

Spring Data Neo4j uses Project Reactor to represent asynchronous operations following Reactive Streams. The main abstractions include:

- `ReactiveNeo4jRepository`: reactive repository for entities.
- `ReactiveNeo4jTemplate`: performs CRUD and domain entity queries reactively.
- `ReactiveNeo4jClient`: runs custom Cypher and returns publishers.
- `ReactiveNeo4jTransactionManager`: manages reactive transactions using the Reactor Context.

The reactive API does not require the application to spawn a thread per query. Instead, operations are represented as publishers and coordinated via subscription, demand, and completion/error signals. The Neo4j Java Driver provides the underlying reactive API so SDN can execute queries without blocking a thread waiting for results.

Spring Data Neo4j supports imperative and reactive access within the same library. However, SDN documentation discourages mixing both access styles in the same application because they have different execution and transaction models. A reactive flow should use reactive repositories, templates, and clients end-to-end.

## 2. What Do Mono and Flux Represent?

`Mono<T>` represents a publisher that can emit at most one element of type `T`, then complete or emit an error. `Flux<T>` represents a sequence that can emit zero to many elements, then complete or emit an error.

| Type | Maximum Elements | Common Use Cases |
|---|---:|---|
| `Mono<Person>` | 1 | Finding one person by ID, saving one person |
| `Mono<Long>` | 1 | Counting nodes |
| `Mono<Boolean>` | 1 | Checking existence |
| `Mono<Void>` | 0 | Operations that only need a completion signal, such as deletion |
| `Flux<Person>` | No fixed limit | Finding multiple people or reading query results |
| `Flux<Person>` from `saveAll` | No fixed limit | Saving multiple entities and receiving the saved entities |

`Mono` does not guarantee there is always a value. It can complete empty (`Mono.empty()`), emit one value and complete, or emit an error. `Flux` can also complete without emitting any elements.

Example:

```java
Mono<Person> found = personRepository.findById("person-42");
Flux<Person> allPeople = personRepository.findAll();
Mono<Long> total = personRepository.count();
Mono<Boolean> exists = personRepository.existsById("person-42");
Mono<Void> deleted = personRepository.deleteById("person-42");
```

The variables above only hold publishers. At the time of declaration, the application has not received a `Person`, does not know the result count, and has not completed the deletion.

## 3. Declaring a Reactive Repository

Example `Person` entity:

```java
package com.example.graph.domain;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    private String city;

    public Person(String id, String name, String city) {
        this.id = id;
        this.name = name;
        this.city = city;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getCity() {
        return city;
    }
}
```

Repository extending `ReactiveNeo4jRepository`:

```java
package com.example.graph.repository;

import com.example.graph.domain.Person;
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface PersonRepository extends ReactiveNeo4jRepository<Person, String> {

    Mono<Person> findOneByName(String name);

    Flux<Person> findAllByCity(String city);
}
```

Derived query methods also return reactive types. For at most one entity, use `Mono<Person>`. For multiple entities, use `Flux<Person>`. The reactive repository inherits reactive CRUD operations such as `findById`, `findAll`, `save`, `saveAll`, `count`, `existsById`, and `deleteById`.

A method returning `Mono<T>` must have at-most-one semantics. If a condition like `findOneByName` actually matches multiple nodes, the repository throws a result-count error instead of arbitrarily picking one node. If the business logic allows multiple results, change the return type to `Flux<T>`; if a single unique result is required, enforce that condition with an appropriate unique constraint in Neo4j.

## 4. Repository Operations and Return Types

Common return types:

| Operation | Return Type | Meaning |
|---|---|---|
| `findById(id)` | `Mono<T>` | May find one entity or complete empty |
| `findAll()` | `Flux<T>` | Emits matching entities, possibly empty |
| `findAllById(ids)` | `Flux<T>` | Emits entities found for the set of IDs |
| `save(entity)` | `Mono<T>` | Emits the saved entity |
| `saveAll(entities)` | `Flux<T>` | Emits the saved entities |
| `count()` | `Mono<Long>` | Emits the count |
| `existsById(id)` | `Mono<Boolean>` | Emits the existence check result |
| `deleteById(id)` | `Mono<Void>` | Completes when the delete operation finishes |
| `deleteAll()` | `Mono<Void>` | Completes when the delete operation finishes |

With `Mono<Void>`, there is no `onNext` element to process. The subscriber only receives a completion or error signal. If you need to run a subsequent step after deletion, use `then(...)` instead of trying to extract a value from `Mono<Void>`.

## 5. Creating a Publisher Does Not Run the Query Yet

Reactive repositories and `ReactiveNeo4jClient` return publishers. In particular, the `ReactiveNeo4jClient` API specifies that operations are only executed once there is a subscription to the constructed reactive sequence.

Example:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

public Mono<Person> findPerson(String id) {
    Mono<Person> result = personRepository.findById(id);

    // At this point we only have a publisher; the query has not been subscribed to yet.
    return result;
}
```

When the method returns `Mono<Person>`, it does not wait for Neo4j to return a result. An upstream consumer will subscribe and start executing the pipeline.

### Example with ReactiveNeo4jClient

`ReactiveNeo4jClient` also builds a publisher first, then executes the query when that publisher is subscribed to:

```java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class PersonQueryService {

    private final ReactiveNeo4jClient neo4jClient;

    public PersonQueryService(ReactiveNeo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Flux<String> findNamesInCity(String city) {
        return neo4jClient.query("""
                MATCH (p:Person {city: $city})
                RETURN p.name AS name
                ORDER BY name
                """)
            .bind(city).to("city")
            .fetchAs(String.class)
            .mappedBy((typeSystem, record) -> record.get("name").asString())
            .all();
    }
}
```

`.all()` returns a `Flux<String>` containing the queried names. If you need to run Cypher that returns no records, use `run()`; this method returns `Mono<ResultSummary>`. Both publishers only execute the statement when subscribed to.

You can visualize the two phases as follows:

```text
Assembly time (building the pipeline)
  personRepository.findById("person-42")
       |
       +--> creates Mono<Person>
       +--> chains map / flatMap / filter / onErrorResume
       +--> returns publisher to caller

Subscription time (execution starts)
  Subscriber subscribes
       |
       +--> subscription is established
       +--> demand is propagated upstream
       +--> SDN/Driver executes the Neo4j query
       +--> emits onNext, onComplete, or onError
```

This allows the application to build pipelines across multiple services without blocking at each step to wait for values.

## 6. Subscription and Reactive Streams Signals

When a subscriber subscribes to a publisher, a subscription is created. The subscriber can request the number of elements to receive via demand. A publisher emits the following main signals:

- `onSubscribe`: notifies that the subscription has been established.
- `onNext`: the publisher emits a data element.
- `onComplete`: the publisher signals the sequence finished successfully, possibly with no elements.
- `onError`: the publisher signals the sequence terminated with an error.
- `cancel`: called by the subscriber on the `Subscription` to request cancellation; this is a control operation, not an `on...` signal emitted by the publisher.

With `Mono<Person>`, at most one `onNext` is emitted before `onComplete`. With `Flux<Person>`, there can be multiple `onNext` signals before `onComplete`. `onError` is an alternative terminal signal to successful completion; a sequence does not emit both `onComplete` and `onError` for the same subscription.

Simple publisher example:

```java
import reactor.core.publisher.Flux;

Flux<String> names = Flux.just("An", "Binh", "Chi");

names.subscribe(
    name -> System.out.println("Name: " + name),
    error -> System.err.println("Error: " + error.getMessage()),
    () -> System.out.println("Completed")
);
```

The `subscribe(...)` call here creates a subscription and activates the `Flux` source. In WebFlux applications, you normally do not call it manually like in this example; the controller returns the publisher so the WebFlux runtime acts as the subscriber.

## 7. WebFlux Is Where Publishers Are Consumed

A reactive controller can return `Mono` or `Flux` directly:

```java
package com.example.graph.web;

import com.example.graph.domain.Person;
import com.example.graph.service.PersonService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/people")
public class PersonController {

    private final PersonService personService;

    public PersonController(PersonService personService) {
        this.personService = personService;
    }

    @GetMapping("/{id}")
    public Mono<ResponseEntity<Person>> findById(@PathVariable String id) {
        return personService.findById(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }

    @GetMapping
    public Flux<Person> findAll() {
        return personService.findAll();
    }
}
```

WebFlux receives the publisher from the controller and subscribes when handling the request. `Mono` is used for a single potentially absent response; `Flux` is used for multiple results. You do not need to call `.subscribe()` inside the controller to return data.

If you manually subscribe inside the controller and return `Mono.empty()`, the HTTP request is no longer linked to the created subscription. The runtime cannot properly coordinate results, errors, cancellation, or backpressure for that work.

## 8. Combining Multiple Operations with Operators

Reactive code is built by chaining operators. Operators do not execute independently at call time; they create a new publisher describing the next processing step.

### map: synchronous value transformation

`map` takes an emitted value and transforms it into another value:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

Mono<String> personName = personRepository.findById("person-42")
    .map(Person::getName);
```

If the repository completes empty, `map` is not invoked and the result remains `Mono.empty()`.

### flatMap: chaining an operation that returns a Mono

When the next step also returns a publisher, use `flatMap` to flatten the pipeline instead of creating nested publishers:

Suppose `ProfileRepository.findOneByPersonId(...)` returns `Mono<Profile>` and `PersonProfile` is a DTO combining both objects:

```java
package com.example.graph.domain;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Profile")
public record Profile(@Id String id, String personId, String bio) {
}
```

```java
package com.example.graph.domain;

public record PersonProfile(Person person, Profile profile) {
}
```

```java
package com.example.graph.repository;

import com.example.graph.domain.Profile;
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;
import reactor.core.publisher.Mono;

public interface ProfileRepository extends ReactiveNeo4jRepository<Profile, String> {

    Mono<Profile> findOneByPersonId(String personId);
}
```

```java
import com.example.graph.domain.Person;
import com.example.graph.domain.PersonProfile;
import com.example.graph.repository.PersonRepository;
import com.example.graph.repository.ProfileRepository;
import reactor.core.publisher.Mono;

public Mono<PersonProfile> findProfile(String personId) {
    return personRepository.findById(personId)
        .flatMap(person -> profileRepository.findOneByPersonId(person.getId())
            .map(profile -> new PersonProfile(person, profile)));
}
```

`flatMap` subscribes to the publisher produced for each upstream value and merges the results into the outer pipeline. If you used `map` in this case, the return type would become `Mono<Mono<Profile>>` or `Mono<Mono<PersonProfile>>`, meaning nested publishers.

If a `Mono` needs to expand into multiple results, use `flatMapMany`:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Skill")
public record Skill(@Id String id, String name, String personId) {
}
```

```java
import com.example.graph.domain.Skill;
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;
import reactor.core.publisher.Flux;

public interface SkillRepository extends ReactiveNeo4jRepository<Skill, String> {

    Flux<Skill> findAllByPersonId(String personId);
}
```

```java
import com.example.graph.domain.Person;
import com.example.graph.domain.Skill;
import com.example.graph.repository.PersonRepository;
import com.example.graph.repository.SkillRepository;
import reactor.core.publisher.Flux;

public Flux<Skill> findSkills(String personId) {
    return personRepository.findById(personId)
        .flatMapMany(person -> skillRepository.findAllByPersonId(person.getId()));
}
```

In this example, `findById` emits at most one `Person`, whereas `findAllByPersonId` can emit multiple `Skill`s. `flatMapMany` transitions the pipeline from `Mono<Person>` to `Flux<Skill>`.

### then: waiting for completion and ignoring the previous value

`then` fits operations returning `Mono<Void>` or when only completion ordering matters:

Suppose `AuditRepository.save(...)` returns `Mono<AuditEntry>` and `AuditEntry` is a simple audit data type:

```java
package com.example.graph.domain;

import java.util.UUID;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("AuditEntry")
public record AuditEntry(@Id String id, String action, String reference) {

    public static AuditEntry created(String personId) {
        return new AuditEntry(UUID.randomUUID().toString(), "CREATE_PERSON", personId);
    }

    public static AuditEntry deleted(String personId) {
        return new AuditEntry(UUID.randomUUID().toString(), "DELETE_PERSON", personId);
    }
}
```

```java
package com.example.graph.repository;

import com.example.graph.domain.AuditEntry;
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface AuditRepository extends ReactiveNeo4jRepository<AuditEntry, String> {
}
```

```java
import com.example.graph.domain.AuditEntry;
import com.example.graph.repository.AuditRepository;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

// AuditEntry records the operation; the repository returns Mono<AuditEntry>.
public Mono<Void> deletePerson(String id) {
    return personRepository.deleteById(id)
        .then(auditRepository.save(AuditEntry.deleted(id)))
        .then();
}
```

The audit entry is saved only after the delete operation completes successfully. If deletion emits an error, the next step does not run and the error propagates downstream to the subscriber. The final result is `Mono<Void>`.

### zip: combining independent publishers

When two queries do not depend on each other's results, you can run and combine their results using `Mono.zip`:

`Dashboard` is a DTO holding two counts; the repositories are injected into the service:

```java
package com.example.graph.domain;

public record Dashboard(long peopleCount, long movieCount) {
}
```

```java
import com.example.graph.domain.Dashboard;
import com.example.graph.repository.MovieRepository;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

// Dashboard is a DTO; both repositories are already injected into the service.
public Mono<Dashboard> loadDashboard() {
    Mono<Long> peopleCount = personRepository.count();
    Mono<Long> movieCount = movieRepository.count();

    return Mono.zip(peopleCount, movieCount)
        .map(tuple -> new Dashboard(tuple.getT1(), tuple.getT2()));
}
```

`zip` waits for all sources to supply elements to form a tuple. If one source completes empty, a complete tuple cannot be constructed and the combined result can also complete empty. If you need a default value, handle each `Mono` with `defaultIfEmpty(...)` before zipping.

## 9. Distinguishing Mono.just, defer, and Publishers Returned by Repositories

`Mono.just(value)` holds a value already available at the time of the call. It is not a tool to wrap a blocking operation and turn it into a non-blocking one.

Example with the wrong data type:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

Mono<Mono<Person>> nested = Mono.just(personRepository.findById("person-42"));
```

This creates a `Mono` containing another publisher. It does not automatically flatten the inner publisher and is not the standard way to call a repository.

Return the publisher directly from the repository:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

Mono<Person> person = personRepository.findById("person-42");
```

If you need to defer even creating the publisher until subscription time, use `Mono.defer`:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

Mono<Person> person = Mono.defer(
    () -> personRepository.findById("person-42")
);
```

With reactive repositories, the database operation itself is already represented as a publisher and executed upon subscription. `defer` is useful when constructing the publisher depends on data or state that must be read at subscription time; do not mechanically wrap every repository call in `defer`.

## 10. Cold Publishers and Multiple Subscriptions

`Mono` and `Flux` describe element cardinality, not whether a source is cold or hot. Many publishers created by repositories and reactive clients behave as cold publishers: each subscription restarts the data source. This means the same publisher can run a Neo4j query multiple times if there are multiple independent subscribers.

Example:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import reactor.test.StepVerifier;

Mono<Person> person = personRepository.findById("person-42");

StepVerifier.create(person).expectNextCount(1).verifyComplete();
StepVerifier.create(person).expectNextCount(1).verifyComplete();
```

This is an intentional test example: each `StepVerifier` creates a new subscription, so a cold publisher can execute a separate query each time. In application code, do not create multiple subscriptions like this just to reuse the same result; share the result within a single pipeline using appropriate operators.

If you genuinely need to share or cache results across multiple subscribers, Reactor provides operators such as `cache()` or `share()`. However, they change the semantics of the source:

- `cache()` retains emitted signals so later subscribers receive them without re-running the source while the cache remains valid.
- `share()` multicasts a running subscription to multiple subscribers; late subscribers might miss elements emitted earlier.

Do not add `cache()` just to avoid rewriting a pipeline. For database data, caching requires explicit expiration, invalidation, and consistency policies. A cached query can return stale data after the graph has changed.

## 11. Do Not Manually Subscribe Inside Services

In a reactive application, services should return publishers so the caller continues coordinating execution. Calling `subscribe()` inside a service usually creates a subscription detached from the request pipeline.

Example to avoid:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

public Mono<Void> createPerson(Person person) {
    personRepository.save(person).subscribe();
    return Mono.empty();
}
```

The method immediately returns a separate `Mono.empty()`, while the save operation runs on its own detached subscription. The caller cannot wait for the save result, receive save errors, or cancel the save operation via the publisher returned by the method.

Return the publisher directly:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

public Mono<Person> createPerson(Person person) {
    return personRepository.save(person);
}
```

If an additional step is needed after saving:

```java
import com.example.graph.domain.AuditEntry;
import com.example.graph.domain.Person;
import com.example.graph.repository.AuditRepository;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

public Mono<Person> createPerson(Person person) {
    return personRepository.save(person)
        .flatMap(saved -> auditRepository.save(AuditEntry.created(saved.getId()))
            .thenReturn(saved));
}
```

Now saving and auditing belong to the same pipeline. Errors, cancellation, and transaction context can propagate across the entire chain of operations.

There are imperative boundaries such as listeners or callbacks outside WebFlux that force the application to subscribe itself. In those cases, you must handle errors and retain the `Disposable` if cancellation is needed. This is an intentional integration boundary, not the default pattern for controllers or services.

## 12. Avoid Blocking Inside Reactive Pipelines

Methods such as `block()`, `blockOptional()`, `blockFirst()`, and `blockLast()` subscribe to a publisher and block the current thread waiting for the result. They are useful at certain imperative boundaries or in simple test code, but should not be used in controllers, reactive services, or the WebFlux event loop.

Example to avoid:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

public Person findPerson(String id) {
    return personRepository.findById(id).block();
}
```

This method turns a reactive repository into a synchronous call and blocks the thread until Neo4j returns a result. If run on an event loop, it can degrade throughput for other requests or raise errors caused by blocking calls on non-blocking schedulers.

Keep the return type reactive:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

public Mono<Person> findPerson(String id) {
    return personRepository.findById(id);
}
```

Do not use `subscribeOn` to disguise an imperative repository or blocking call. Switching schedulers only changes where execution happens; it does not turn blocking APIs into reactive I/O. If you must call an external blocking library, isolate the boundary clearly and use an appropriate scheduler such as `Schedulers.boundedElastic()` per Reactor guidelines.

## 13. Error Handling in Pipelines

Reactive pipelines propagate errors via the `onError` signal. Errors can originate from Neo4j connections, Cypher queries, mapping, validation, or operator logic.

`doOnError` is used to observe or log errors, not to turn an error into a successful result:

```java
import com.example.graph.repository.PersonRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import reactor.core.publisher.Mono;

private static final Logger log = LoggerFactory.getLogger(PersonService.class);

return personRepository.findById(id)
    .doOnError(error -> log.error("Failed to load Person {}", id, error));
```

`onErrorResume` can replace a failing publisher with another publisher:

```java
import com.example.graph.repository.PersonRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import reactor.core.publisher.Mono;

private static final Logger log = LoggerFactory.getLogger(PersonService.class);

return personRepository.findById(id)
    .onErrorResume(DataAccessException.class, error -> {
        log.warn("Neo4j is temporarily unavailable", error);
        return Mono.empty();
    });
```

Only convert an error to `Mono.empty()` if the business contract allows treating that error as missing data. Do not swallow every exception, as that can cause database failures to be mistaken for empty search results.

For transient errors, you may consider `retryWhen`, but only retry when the operation is safe to re-run. A non-idempotent write operation can create duplicate data if the first attempt succeeded in the database but the response was lost. Use business keys, `MERGE`, constraints, and bounded retry policies to ensure safety.

## 14. Cancellation and Backpressure with Flux

`Flux<T>` can emit many elements. Reactive Streams allows the subscriber to control demand so the source does not emit unbounded data beyond what downstream can process. When a subscriber cancels, cancellation propagates upstream so the source stops and releases resources when possible.

This is useful when an HTTP client disconnects or when a processing flow only needs a subset of results. Example:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Flux;

public Flux<Person> firstTwentyPeople() {
    return personRepository.findAll()
        .take(20);
}
```

`take(20)` limits the number of elements received downstream. However, if you need to limit work at the database itself, design queries with `LIMIT` or proper pagination instead of always fetching the entire graph and slicing on the application side.

Do not call `collectList()` unconditionally on a large `Flux`:

```java
import java.util.List;

import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;
import reactor.core.publisher.Mono;

Mono<List<Person>> allPeople = personRepository.findAll().collectList();
```

`collectList()` waits for the entire sequence to finish and holds all elements in memory to build a `List`. It is appropriate when the result set is small and needs to be processed as a single unit; for large datasets, process elements individually, paginate, or stream the response.

## 15. Reactive Transactions and Reactor Context

Reactive transactions are not bound to a fixed thread. `ReactiveNeo4jTransactionManager` manages native Neo4j transactions inside the Reactor Context. Therefore, database operations that should participate in the same transaction must reside in the same reactive pipeline/context.

Service example:

```java
import com.example.graph.domain.AuditEntry;
import com.example.graph.domain.Person;
import com.example.graph.repository.AuditRepository;
import com.example.graph.repository.PersonRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class PersonService {

    private final PersonRepository personRepository;
    private final AuditRepository auditRepository;

    public PersonService(
            PersonRepository personRepository,
            AuditRepository auditRepository) {
        this.personRepository = personRepository;
        this.auditRepository = auditRepository;
    }

    @Transactional
    public Mono<Person> create(Person person) {
        return personRepository.save(person)
            .flatMap(saved -> auditRepository.save(AuditEntry.created(saved.getId()))
                .thenReturn(saved));
    }
}
```

Because the method returns `Mono<Person>` and the operations are chained in the same pipeline, the transaction interceptor can open a reactive transaction and preserve the transaction context across repository calls. If the audit step emits an error, the transaction can roll back saving the person according to Spring's rollback rules.

Do not call `.subscribe()` inside a `@Transactional` method. A detached subscription may not participate in the current transaction's Reactor Context. Do not extract a value out of a publisher and then call an imperative repository if you expect that operation to belong to the reactive transaction.

When Spring uses `ReactiveNeo4jTransactionManager`, a method annotated with `@Transactional` must return a reactive pipeline such as `Mono` or `Flux`. Methods returning `void` or ordinary Java types follow imperative transaction semantics (`PlatformTransactionManager`) and do not automatically become reactive transactions merely because they call a reactive repository internally.

### Difference from Thread-Bound Transactions

In imperative code, Spring typically binds transaction resources to the current thread. With reactive code, transaction state is attached to the subscription's Reactor Context. A pipeline can switch schedulers/threads while retaining context when Reactor operators propagate context properly. Therefore, do not use `ThreadLocal` to look up transactions manually in reactive code.

### Configuring the Transaction Manager

When using Spring Boot, reactive repositories and `ReactiveNeo4jTemplate` are auto-configured if Project Reactor is on the classpath. However, Boot does not auto-configure `ReactiveTransactionManager` for reactive access. If you need reactive `@Transactional`, declare `ReactiveNeo4jTransactionManager`:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;

@Configuration(proxyBeanMethods = false)
public class ReactiveNeo4jTransactionConfiguration {

    @Bean
    ReactiveNeo4jTransactionManager reactiveTransactionManager(
            Driver driver,
            ReactiveDatabaseSelectionProvider databaseSelectionProvider) {
        return new ReactiveNeo4jTransactionManager(driver, databaseSelectionProvider);
    }
}
```

This example assumes Boot already provides `Driver` and `ReactiveDatabaseSelectionProvider`. Without Boot, you can extend `AbstractReactiveNeo4jConfig` and enable `@EnableReactiveNeo4jRepositories` and `@EnableTransactionManagement` to register the reactive infrastructure.

## 16. Testing with StepVerifier

You do not need to call `block()` in reactive tests. `StepVerifier` creates a subscription, inspects emitted signals, and verifies that the sequence terminates as expected.

Example testing finding a person:

```java
import com.example.graph.repository.PersonRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.data.neo4j.test.Neo4jIntegrationTest;
import reactor.test.StepVerifier;

@Neo4jIntegrationTest
@DataNeo4jTest
class PersonRepositoryTest {

    @Autowired
    PersonRepository personRepository;

    @Test
    void shouldFindPerson() {
        StepVerifier.create(personRepository.findById("person-42"))
            .expectNextMatches(person -> "An".equals(person.getName()))
            .verifyComplete();
    }
}
```

`StepVerifier.create(...)` subscribes to the publisher. `expectNextMatches` verifies the element; `verifyComplete()` awaits and confirms the completion signal. If the repository emits an error or emits no element, the test fails against the expectation.

With a `Flux`, you can verify count and ordering:

```java
import com.example.graph.repository.PersonRepository;
import reactor.test.StepVerifier;

StepVerifier.create(personRepository.findAllByCity("Hanoi"))
    .expectNextCount(2)
    .verifyComplete();
```

You should also test empty publishers, errors, cancellation, multiple subscriptions, and transaction rollback. When testing write operations, verify persisted data after the publisher completes and the transaction commits.

## 17. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Query does not execute | Only created `Mono`/`Flux` without a subscriber | Return publisher to WebFlux or subscribe at a valid consumer boundary |
| Repository returns nested publishers | Used `map` when the next step returns `Mono`/`Flux` | Use `flatMap` or `flatMapMany` |
| Data saved but response does not wait for completion | Called `.subscribe()` separately inside service | Return the publisher and chain steps with operators |
| Event loop blocked | Called `block()` or imperative API inside pipeline | Use reactive APIs end-to-end |
| Same publisher runs query multiple times | Multiple subscriptions to a cold publisher | Build a single pipeline or share/cache with an explicit policy |
| Errors lost from request | Subscribed manually without propagating error signal to caller | Use `onErrorResume` intentionally or let errors propagate to WebFlux |
| Transaction does not cover all operations | Created separate subscription or missing reactive transaction manager | Chain operations in the same Reactor Context and configure the manager |
| Used `ThreadLocal` to obtain transaction | Applied imperative model to reactive code | Use Reactor Context and Spring's transaction abstractions |
| Memory grows when reading many nodes | Collected entire `Flux` using `collectList()` | Stream, paginate, or process in batches |

## 18. Key Takeaways

- `Mono<T>` represents at most one element; `Flux<T>` represents zero to many elements.
- Reactive repositories return publishers, not entities fetched immediately at method call time.
- Reactive queries execute only when subscribed to.
- WebFlux can subscribe to publishers returned by controllers; do not manually subscribe in controllers or services.
- Use `map` for synchronous transformations, `flatMap` to chain publisher-returning operations, `then` to chain by completion signal, and `zip` to combine independent sources.
- Cold publishers may re-execute the source for each subscription; only use `cache`/`share` when semantics and data freshness bounds are clear.
- Avoid `block()` in reactive pipelines and do not treat schedulers as a way to make blocking APIs non-blocking.
- Use cancellation, backpressure, query limits, and pagination to control large data streams.
- Reactive transactions use Reactor Context rather than thread-bound resources; operations sharing a transaction must stay in the same pipeline/context.
- Use `StepVerifier` to test subscriptions and reactive signals.

When working with reactive Spring Data Neo4j, treat `Mono` and `Flux` as contracts describing asynchronous work and results. Only when the publisher is subscribed to does the query execute and data, error, or completion signals flow through the pipeline. Composing publishers instead of manually subscribing or blocking preserves cancellation, error handling, backpressure, and transaction context across the entire operation.

## References

- [Spring Data Neo4j 8.1.2 – Getting started](https://docs.spring.io/spring-data/neo4j/reference/getting-started.html)
- [Spring Data Neo4j 8.1.2 – FAQ: Reactive configuration and ReactiveNeo4jTemplate](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j 8.1.2 – ReactiveNeo4jRepository API](https://docs.spring.io/spring-data/data-neo4j/reference/api/java/org/springframework/data/neo4j/repository/ReactiveNeo4jRepository.html)
- [Spring Data Neo4j 8.1.2 – ReactiveNeo4jClient API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jClient.html)
- [Spring Data Neo4j 8.1.2 – ReactiveNeo4jTransactionManager API](https://docs.spring.io/spring-data/data-neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/ReactiveNeo4jTransactionManager.html)
- [Project Reactor – Mono](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)
- [Project Reactor – Flux](https://projectreactor.io/docs/core/release/reference/coreFeatures/flux.html)
- [Project Reactor – Hot Versus Cold](https://projectreactor.io/docs/core/release/reference/advancedFeatures/reactor-hotCold.html)
- [Spring Framework – Reactive Transaction Context](https://docs.spring.io/spring/reference/7.0/data-access/transaction/declarative/tx-decl-explained.html)
