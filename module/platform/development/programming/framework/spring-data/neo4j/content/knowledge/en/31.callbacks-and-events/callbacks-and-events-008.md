# Callback Limitations When Writing Raw Cypher or Using the Driver

Spring Data Neo4j (SDN) provides entity callbacks to populate data before saving or adjust objects after reading. For instance, `BeforeBindCallback` can automatically populate `updatedAt` and `updatedBy` before SDN converts an entity into a parameter map for Cypher. This mechanism is very useful when the application saves entities through a repository or `Neo4jTemplate`.

However, a callback is a hook in SDN's entity mapping pipeline, not a database trigger firing for every graph change. When writing via custom Cypher through `@Query`, `Neo4jClient`, or the Neo4j Java Driver, the statement executes directly as declared. You should not rely on `BeforeBindCallback` to automatically populate audit fields, emit domain events, or execute business logic for those write commands. To guarantee consistent behavior, place the logic into a shared service/query or explicitly write the required data in Cypher.

## 1. Where do callbacks sit in the SDN lifecycle?

Entity callbacks are invoked at a specific point in the workflow with Java objects. Callbacks do not observe every Bolt statement or every transaction sent to Neo4j.

| Callback | Timing | Purpose |
|---|---|---|
| `BeforeBindCallback<T>` | Before the entity is converted into a map to bind to a write statement | Modify or populate data before saving |
| `ReactiveBeforeBindCallback<T>` | Same pre-bind point in a reactive flow | Perform asynchronous logic and return `Publisher<T>` |
| `AfterConvertCallback<T>` | After the record has been converted into an entity and associations have been processed | Adjust the newly hydrated object |

`BeforeBindCallback` and `ReactiveBeforeBindCallback` have been supported since SDN 6.0.2. `AfterConvertCallback` was added in SDN 6.3.0 and has no separate reactive variant; it can be used for both imperative and reactive flows.

A callback only runs when SDN's processing flow passes through the corresponding lifecycle checkpoint. For example, `BeforeBindCallback` runs before SDN converts a domain object into a map record. A pre-written Cypher statement in `@Query` does not require SDN to decompose an entity to build a write statement, so `@Query` cannot be treated as a `save(entity)` call with extra Cypher syntax.

## 2. Example callback before binding an entity

Suppose `Person` has audit fields:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.time.Instant;

import org.springframework.data.domain.AfterDomainEventPublication;
import org.springframework.data.domain.DomainEvents;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {
    @Id
    private String code;

    private String name;
    private Instant createdAt;
    private Instant updatedAt;
    private final List<Object> domainEvents = new ArrayList<>();

    protected Person() {
    }

    public String getCode() { return code; }
    public String getName() { return name; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }

    public void setUpdatedAt(Instant updatedAt) {
        this.updatedAt = updatedAt;
    }

    public void rename(String newName, String actor) {
        this.name = newName;
        domainEvents.add(new PersonRenamedEvent(code, newName, actor));
    }

    @DomainEvents
    Collection<Object> domainEvents() {
        return domainEvents;
    }

    @AfterDomainEventPublication
    void clearDomainEvents() {
        domainEvents.clear();
    }
}
```

Registering the callback as a Spring bean:

```java
import java.time.Clock;
import java.time.Instant;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;

@Configuration
public class PersonCallbackConfiguration {

    @Bean
    BeforeBindCallback<Person> updateTimestamp(Clock clock) {
        return person -> {
            person.setUpdatedAt(Instant.now(clock));
            return person;
        };
    }
}
```

With a configured `Clock` bean, every time SDN saves a `Person` through the entity persistence path, the callback can update `updatedAt` before the entity is converted into a map and bound into Cypher. The callback can return the same modified instance or a new instance, which also supports immutable entities.

If multiple callbacks of the same type exist, SDN invokes them in the order defined by `Ordered` or `@Order`. Keep callbacks predictable; avoid letting unclear ordering decide the final value of a field.

## 3. Reactive callbacks have their own contract

Reactive repositories require corresponding reactive callbacks. Do not implement an imperative callback and expect a reactive repository to invoke it automatically.

```java
import java.time.Clock;
import java.time.Instant;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.mapping.callback.ReactiveBeforeBindCallback;

import reactor.core.publisher.Mono;

@Configuration
public class ReactivePersonCallbackConfiguration {

    @Bean
    ReactiveBeforeBindCallback<Person> reactiveUpdateTimestamp(Clock clock) {
        return person -> Mono.fromSupplier(() -> {
            person.setUpdatedAt(Instant.now(clock));
            return person;
        });
    }
}
```

`ReactiveBeforeBindCallback` returns a `Publisher<T>`, allowing asynchronous data to be composed into the reactive stream. Do not call `.block()` inside the callback; blocking threads breaks the benefits of a reactive pipeline and risks stalling the event loop.

There is no separate `ReactiveAfterConvertCallback` in current SDN. `AfterConvertCallback` is shared across both workload types. Post-conversion callbacks only modify the object after reading; they do not write those changes back to Neo4j.

## 4. Auditing also relies on the entity persistence path

SDN supports Spring Data auditing annotations:

- `@CreatedBy` and `@CreatedDate` for creation info.
- `@LastModifiedBy` and `@LastModifiedDate` for update info.

Example:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;

public class AuditableFields {
    @CreatedBy
    private String createdBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedBy
    private String updatedBy;

    @LastModifiedDate
    private Instant updatedAt;
}
```

`AuditableFields` only illustrates the annotations; in real applications, place these fields on the entity annotated with `@Node`. Enable auditing with `@EnableNeo4jAuditing` and provide an `AuditorAware<T>` along with a `DateTimeProvider` when custom user or time sources are needed. For reactive flows, use `ReactiveAuditorAware<T>`.

Auditing is implemented via before-bind callbacks. Consequently, it applies to entity save operations managed by SDN. If a `@Query` statement manually executes `SET p.updatedAt = ...`, SDN does not automatically inject `@LastModifiedDate` into that Cypher. Likewise, the raw Driver does not automatically invoke auditing callbacks merely because a node was updated.

## 5. Direct-write @Query is not repository.save

`@Query` lets you declare custom Cypher directly on a repository. The repository proxy executes the declared statement and binds method arguments to named parameters. Example:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {code: $code})
        SET p.name = $name,
            p.updatedAt = datetime(),
            p.updatedBy = $actor
        RETURN p
        """)
    Person rename(
        @Param("code") String code,
        @Param("name") String name,
        @Param("actor") String actor
    );
}
```

Here Cypher writes `updatedAt` and `updatedBy` itself. `BeforeBindCallback<Person>` is not where you should expect SDN to populate these two fields for the `SET` statement. If audit logic is mandatory, put it directly into the query or call a shared service to produce the values to bind.

If the query returns `Person`, SDN can convert the returned record into an entity according to the declared mapping. That is the read-result mapping step. Do not confuse it with the before-bind callback of a save operation. Nor does a query returning an entity mean SDN called `save(entity)` before running Cypher.

In particular, when `@Query` returns only partial properties or relationships, the returned object may not be fully hydrated. Do not treat that object as a complete aggregate and pass it to a full `save` without reloading the required graph; missing fields or relationships may be overwritten or deleted during synchronization.

## 6. Neo4jClient keeps transaction integration, while mapping is your choice

`Neo4jClient` allows running custom Cypher, binding parameters, and mapping results with `mappedBy`. The client integrates with Spring's transaction management, yet it does not turn every query into an entity save passing through lifecycle callbacks.

Direct update example:

```java
import org.springframework.data.neo4j.core.Neo4jClient;

public class PersonGraphWriter {
    private final Neo4jClient neo4jClient;

    public PersonGraphWriter(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public void updateName(String code, String name, String actor) {
        neo4jClient.query("""
                MATCH (p:Person {code: $code})
                SET p.name = $name,
                    p.updatedAt = datetime(),
                    p.updatedBy = $actor
                """)
            .bind(code).to("code")
            .bind(name).to("name")
            .bind(actor).to("actor")
            .run();
    }
}
```

If a service method calls `updateName` inside `@Transactional`, the `Neo4jClient` query can participate in the active Spring transaction. However, `BeforeBindCallback<Person>` is not invoked just because the Cypher statement modified a `Person` node: no `Person` entity was passed through SDN's map-binding step.

When using `fetchAs(Person.class).mappedBy(...)`, you choose how records are converted into results. If you write a custom mapper, you are responsible for the mapping logic and any necessary post-processing steps. Do not assume entity lifecycle callbacks will automatically run for every object constructed by a custom mapping lambda.

## 7. Direct Neo4j Java Driver sits outside SDN's entity lifecycle

The Driver executes Cypher at a lower level. When code opens a `Session`, runs `tx.run(...)`, and commits, it does not invoke SDN's repository save or entity converter.

```java
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;

public class DriverPersonWriter {
    private final Driver driver;

    public DriverPersonWriter(Driver driver) {
        this.driver = driver;
    }

    public void updateName(String code, String name, String actor) {
        try (Session session = driver.session()) {
            session.executeWrite(tx -> {
                tx.run("""
                    MATCH (p:Person {code: $code})
                    SET p.name = $name,
                        p.updatedAt = datetime(),
                        p.updatedBy = $actor
                    """, Map.of(
                        "code", code,
                        "name", name,
                        "actor", actor
                    )).consume();
                return null;
            });
        }
    }
}
```

The Driver does not know `Person` is an SDN entity, does not know which callback beans are registered, and does not automatically execute auditing annotations. Rules such as updating `updatedAt`, recording history, creating domain events, or checking permissions must be expressed in the code/queries the application explicitly invokes.

Beyond callback limitations, raw `driver.session()` creates sessions and transactions following the Driver lifecycle. A manually opened session does not automatically participate in an active Spring transaction. If custom queries still need to participate in Spring transactions, prefer `Neo4jClient` or a client-managed query runner API rather than opening independent Driver transactions manually.

## 8. Comparing write paths and expected callbacks

| Execution path | `BeforeBindCallback` | Pre-bind auditing | Spring transaction | Notes |
|---|---|---|---|---|
| `repository.save(entity)` | Yes | Yes, if auditing is enabled and properly configured | Can participate in current transaction | SDN converts entity into write data |
| `repository.saveAll(entities)` | Yes, for entities saved via persistence path | Yes | Can participate in current transaction | Callback may run per entity |
| `Neo4jTemplate.save(entity)` | Yes | Yes, if configured | Can participate in current transaction | Still uses the entity persistence path |
| `repository` method with write Cypher `@Query` | Do not rely on it | Not automatic | Can participate in Spring transaction | Query decides which properties are written |
| `Neo4jClient.query(...).run()` | No | Not automatic | Can participate in current transaction; uses auto-commit if none exists | Cypher executes directly, no domain entity binding |
| Neo4j Java Driver `tx.run(...)` | No | Not automatic | Not automatic; manually opened session has an independent transaction | Code manages transactions and write data itself |

`AfterConvertCallback` is a read-side callback. It can apply when SDN genuinely hydrates an entity through the corresponding conversion path, but it does not turn a direct write command into an entity save. When using manual mappers on `Neo4jClient` or the Driver, explicitly define the post-processing handled by the application.

## 9. Domain events are also scoped by repository method

Spring Data supports `@DomainEvents` on aggregate roots. Repository infrastructure calls this method to collect events when certain repository methods accepting an aggregate instance are invoked, such as `save(...)`, `saveAll(...)`, `delete(...)`, and deletion variants accepting an entity/collection.

The `Person` entity in the opening example can hold domain events generated by state changes. When calling `person.rename(...)` followed by `personRepository.save(person)`, the repository infrastructure reads `@DomainEvents`, publishes the events as Spring application events, and calls `@AfterDomainEventPublication` to clear the event list.

Events can be immutable records:

```java
public record PersonRenamedEvent(String personCode, String name, String actor) {
}
```

`deleteById(...)` is a case to note carefully: the repository can delete directly by ID without loading the aggregate instance, so there are no aggregate events to publish. Similarly, write/delete Cypher `@Query`, `Neo4jClient`, and the Driver do not automatically invoke `@DomainEvents` methods just because the graph changed.

When using custom Cypher, the service must explicitly publish an event or write an outbox record within the same transaction. Do not treat `@DomainEvents` as a database change stream or global trigger.

Entity callbacks and application events serve different purposes. Use callbacks to modify an entity at a synchronous, ordered point in the persistence lifecycle. Use events to notify other components about something that happened. Application events are dispatched via `ApplicationEventMulticaster`; if an asynchronous executor is configured, listeners may run on another thread and leave the original transaction context. When post-commit action is required, use `@TransactionalEventListener` and do not assume an asynchronous listener can modify an entity before saving.

## 10. Using application events for post-commit notifications

With a custom query, the service can publish an application event after calling the repository method. Use `@TransactionalEventListener` so the listener processes only after the transaction commits:

```java
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {
    private final PersonRepository repository;
    private final ApplicationEventPublisher events;

    public PersonService(
            PersonRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void rename(String code, String name, String actor) {
        repository.rename(code, name, actor);
        events.publishEvent(new PersonRenamedEvent(code, name, actor));
    }
}
```

Listener:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class PersonNotificationListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onPersonRenamed(PersonRenamedEvent event) {
        // Send notifications or update secondary systems after Neo4j commits.
    }
}
```

The event is published manually from the service, so this logic applies even when the write operation is `@Query` or `Neo4jClient`. The listener only runs after commit when a corresponding transaction exists. This prevents sending notifications for changes that rolled back.

Application events are still in-process notifications. If the application stops abruptly after Neo4j commits but before the listener finishes, notifications can be lost. For durable delivery requirements, write an outbox node in the same transaction as the graph change and use a separate worker to relay events and mark them processed.

## 11. Keeping audit logic consistent between save and custom Cypher

If a domain uses both `repository.save(entity)` and custom Cypher writes, there are three common approaches:

### Pass audit values from a shared service

The service obtains the actor and timestamp once, then passes them to the repository or custom query. This clarifies business intent and avoids relying on callbacks in direct write paths.

```java
import java.time.Instant;

public record AuditContext(String actor, Instant occurredAt) {
}

public AuditContext currentAuditContext() {
    return new AuditContext(currentUser(), clock.instant());
}
```

### Write audit fields explicitly in Cypher

```cypher
MATCH (p:Person {code: $code})
SET p.name = $name,
    p.updatedAt = $occurredAt,
    p.updatedBy = $actor
RETURN p;
```

For custom queries, use named parameters and the same property naming conventions as entity mapping. If relationships also need auditing, update relationship properties right inside that query.

### Use a shared helper or repository fragment

If multiple custom query methods need the same rules, centralize resolving the audit context and building queries into a service or repository fragment. Avoid copy-pasting diverging rule sets across individual statements. `Neo4jClient` is suitable when you need to write Cypher while keeping Spring's transaction integration.

## 12. Do not use callbacks as a data integrity mechanism

Callbacks execute in the application and only along execution paths that invoke them. A script run in Neo4j Browser, another application, a Driver-based job, or a custom Cypher statement can alter the graph without passing through callbacks.

Therefore:

- Use unique constraints and appropriate Neo4j constraints to enforce database-supported rules.
- Verify permissions and business invariants in services/use cases, even when the write path is custom Cypher.
- Set audit fields in the write query itself if the query bypasses entity callbacks.
- Use transactions to group graph changes and outbox records when durable event emission is needed.
- Review every write path permitted in the application: repository save, `@Query`, `Neo4jClient`, Driver, and operational scripts.

No Java callback can guarantee a rule is enforced for every client connecting directly to Neo4j. If an invariant must hold regardless of which client writes data, use database-enforced constraints or access controls that restrict writes to managed paths.

## 13. Testing to verify callback boundaries

You should write integration tests checking each write path separately. You can use a callback that counts invocations or inspect audit fields directly in the graph.

| Test case | Action | Expectation |
|---|---|---|
| Entity save | Call `repository.save(person)` | `BeforeBindCallback` runs; fields added by callback are saved |
| Template save | Call `neo4jTemplate.save(person)` | Pre-bind callback runs via the entity persistence path |
| Custom Cypher | Call `@Query` repository method containing `SET` | Query writes only declared fields; do not rely on callback to add audit fields |
| Neo4jClient | Run `neo4jClient.query(...).run()` | Query executes per Cypher; service/query must write audit fields itself |
| Raw Driver | Run `tx.run(...)` | No SDN entity callbacks; inspect properties directly after commit |
| Domain event | Call repository `save(aggregate)` | Events from `@DomainEvents` are published |
| Custom query event | Call `@Query` updating the graph | Does not auto-trigger `@DomainEvents`; event exists only if service publishes explicitly |
| Rollback | Write graph and publish event inside transaction, then roll back transaction | `AFTER_COMMIT` listener does not run |

When testing `AfterConvertCallback`, perform a read operation that genuinely hydrates the entity via SDN's converter. When using an application-written result mapper, explicitly verify whether that mapper calls the required post-processing logic.

## 14. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `updatedAt` unchanged after custom `@Query` | Expecting `BeforeBindCallback` to run for a pre-written Cypher statement | Pass timestamp in query or service parameter |
| `@LastModifiedBy` not written when using Driver | Driver does not execute SDN auditing callbacks | Bind actor and write properties directly in Cypher |
| Domain event not emitted after `@Query` | `@DomainEvents` is tied to repository methods accepting aggregate instances | Publish application event from service or write outbox |
| Listener sends notification despite transaction rollback | Using a standard listener immediately on event publication | Use `@TransactionalEventListener(AFTER_COMMIT)` |
| Callback runs for save but not for delete by ID | Delete method has no aggregate instance or bypasses entity bind path | Handle delete audit/events in service or query |
| `@Query` result lacks expected post-processed values | Confusing read-side conversion with write-side callback | Determine whether the result is hydrated by SDN or a custom mapper |
| Raw Driver and repository have inconsistent audit behavior | Only one write path goes through callbacks | Standardize audit context and write explicitly in custom paths |
| Application event lost when application crashes | Event exists only in memory after commit | Use transactional outbox for durable delivery requirements |

## 15. Workflow for choosing the right mechanism

1. Determine whether the operation goes through `save(entity)`/`Neo4jTemplate.save(entity)` or executes Cypher directly.
2. If you need to modify the entity before SDN binds data, use `BeforeBindCallback` or `ReactiveBeforeBindCallback` accordingly.
3. If you need to process the object after SDN hydrates a record, use `AfterConvertCallback` and remember this is read-side logic.
4. If writing via `@Query`, `Neo4jClient`, or Driver, include audit fields and required logic directly in the service/query.
5. If publishing domain events from an aggregate, use `@DomainEvents` with supported repository methods; for custom Cypher, publish events manually or write an outbox.
6. Use `@TransactionalEventListener(AFTER_COMMIT)` for side effects that must run after commit.
7. If using the raw Driver, manage transactions/sessions properly and do not assume manually opened sessions join Spring transactions.
8. Test every write path supported by the application to ensure auditing and events do not depend on a bypassed callback.

## 16. Self-check

1. At which step of entity persistence is `BeforeBindCallback` invoked?
2. Why is a callback not a database trigger for every Cypher statement?
3. What is the difference between `BeforeBindCallback` and `AfterConvertCallback`?
4. Why does `@LastModifiedDate` not update automatically when the raw Driver executes `SET`?
5. Does `Neo4jClient` integrate with Spring transactions, and does that mean it invokes entity callbacks?
6. Why should a repository `@Query` method executing write Cypher not be treated like `repository.save(entity)`?
7. When is `@DomainEvents` invoked, and why is `deleteById` a special case?
8. How do you publish an application event after custom Cypher commits successfully?
9. When should a transactional outbox be used instead of only application events?
10. How do you write tests proving that each write path populates all audit fields?

## References

- [Spring Data Neo4j — FAQ: Auditing, BeforeBindCallback, and ReactiveBeforeBindCallback](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — BeforeBindCallback API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/BeforeBindCallback.html)
- [Spring Data Neo4j — ReactiveBeforeBindCallback API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/ReactiveBeforeBindCallback.html)
- [Spring Data Neo4j — AfterConvertCallback API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/AfterConvertCallback.html)
- [Spring Data Neo4j — Publishing Events from Aggregate Roots](https://docs.spring.io/spring-data/neo4j/reference/repositories/core-domain-events.html)
- [Spring Data Neo4j — FAQ: Custom queries, Neo4jClient, and transaction integration](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
