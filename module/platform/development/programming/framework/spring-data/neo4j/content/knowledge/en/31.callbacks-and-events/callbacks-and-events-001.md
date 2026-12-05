# The Role of EntityCallback in the SDN Mapping Pipeline

`EntityCallback` is a hook provided by Spring Data Neo4j (SDN) so an application can intervene in an entity at specific points in the graph save and read lifecycle. A callback can inspect or return an adjusted version of the entity before saving, or enrich data after a Neo4j record has been mapped into a Java entity.

In `SPRING_DATA_NEO4J`, callbacks connect domain objects with the node and relationship mapping process. `BeforeBindCallback` runs before SDN converts an entity into data to bind to a write statement; `AfterConvertCallback` runs after the record and its associations have been hydrated. These hooks are useful for data normalization, setting default values, and generating derived data that does not need to be stored in the graph.

## 1. Where does EntityCallback sit in the mapping pipeline?

SDN does not simply send a Java object straight to Neo4j. The framework reads metadata from `@Node`, `@Id`, `@Relationship`, and other mapping annotations to convert an entity into data suitable for Cypher. When reading, the framework converts Neo4j records into entities and builds associations according to the mapping metadata.

Two key callback points in this process:

```mermaid
flowchart TD
    A[Repository or Neo4jTemplate] --> B[Java Entity]
    B --> C[BeforeBindCallback]
    C --> D[SDN converts entity to Map / record]
    D --> E[Bind and execute Cypher]
    E --> F[(Neo4j graph)]
    F --> G[Neo4j record]
    G --> H[Neo4jEntityConverter]
    H --> I[Hydrate entity and associations]
    I --> J[AfterConvertCallback]
    J --> K[Entity returned to application]
```

| Callback | Timing | Primary input | Purpose |
|---|---|---|---|
| `BeforeBindCallback<T>` | Before the entity is converted into a record for writing | Domain object about to be saved | Normalize or populate values before persistence |
| `ReactiveBeforeBindCallback<T>` | Same pre-bind point in the reactive pipeline | Domain object about to be saved | Adjust the entity using a `Publisher<T>` |
| `AfterConvertCallback<T>` | After the record and associations have been mapped to an entity | Hydrated entity, entity metadata, and source record | Enrich or adjust data after mapping |

The callback names accurately reflect their position: `BeforeBind` is before the bind step, and `AfterConvert` is after converting the record into an entity. Do not assume that SDN provides all callbacks such as `BeforeConvert`, `BeforeSave`, or `AfterSave` like some other Spring Data modules; use the callback APIs that SDN actually provides.

## 2. BeforeBindCallback: modifying an entity before writing

`BeforeBindCallback<T>` belongs to the `org.springframework.data.neo4j.core.mapping.callback` package. It is an imperative callback, invoked before a domain object is saved and before SDN converts the object into a `Map<String, Object>` to create a record. The callback can return the input entity itself or a modified instance; the returned instance continues through the mapping process and is used for writing.

The generic type `T` binds the callback to the domain type it handles, for example `BeforeBindCallback<Person>`. This API has been stable since Spring Data Neo4j 6.0.2.

Example `Person` entity:

```java
import org.springframework.data.annotation.Transient;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;
    private String email;

    @Transient
    private String displayLabel;

    protected Person() {
    }

    public Person(String name, String email) {
        this.name = name;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayLabel() {
        return displayLabel;
    }

    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }
}
```

A callback that normalizes the email before SDN creates the write data:

```java
import java.util.Locale;

import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;
import org.springframework.stereotype.Component;

@Component
public class NormalizePersonBeforeBind
        implements BeforeBindCallback<Person> {

    @Override
    public Person onBeforeBind(Person person) {
        if (person.getEmail() != null) {
            person.setEmail(
                person.getEmail().trim().toLowerCase(Locale.ROOT)
            );
        }
        return person;
    }
}
```

When the application calls `personRepository.save(person)`, SDN invokes the callback before binding the entity. If the input email is `" An@Example.com "`, the callback changes it to `"an@example.com"`; the normalized value is placed into the record written to Neo4j.

This callback is well suited for consistent normalization rules at the persistence boundary. If the email needs to be normalized across all business flows, including before saving or during validation, put the core rule in the domain/service layer and treat the callback as an additional safeguard. Do not use callbacks to replace business validation at the API layer.

## 3. A callback can return a new instance

Mutating the input object is not mandatory. A callback can create and return a new instance containing the adjusted data; this approach is especially useful for immutable entities:

```java
import java.util.Locale;

import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;
import org.springframework.stereotype.Component;

@Component
public class NormalizePersonBeforeBind
        implements BeforeBindCallback<Person> {

    @Override
    public Person onBeforeBind(Person person) {
        String normalizedEmail = person.getEmail() == null
            ? null
            : person.getEmail().trim().toLowerCase(Locale.ROOT);

        return new Person(person.getName(), normalizedEmail);
    }
}
```

Examples that create a new object must preserve every persistence-relevant property, including the ID and associations if the entity has them. The illustration above is only suitable for a simple new entity without an ID or associations. In real applications with multi-field immutable entities, use a full constructor or factory so you do not accidentally lose data.

The callback can return an entity of the same type or a transformed instance. Keep the return type consistent with the generic type `T` declared by the callback.

## 4. AfterConvertCallback: adjusting an entity after reading

`AfterConvertCallback<T>` is invoked after SDN has processed the Neo4j record and hydrated the entity along with its associations. The callback receives three arguments:

- `instance`: the Java entity already mapped by `Neo4jEntityConverter`.
- `entity`: the `Neo4jPersistentEntity<T>` metadata describing the domain type.
- `source`: the source Neo4j record as a `MapAccessor`.

Example creating `displayLabel` for UI use without storing this property in the graph:

```java
import org.neo4j.driver.types.MapAccessor;
import org.springframework.data.neo4j.core.mapping.Neo4jPersistentEntity;
import org.springframework.data.neo4j.core.mapping.callback.AfterConvertCallback;
import org.springframework.stereotype.Component;

@Component
public class PersonDisplayLabelAfterConvert
        implements AfterConvertCallback<Person> {

    @Override
    public Person onAfterConvert(
        Person instance,
        Neo4jPersistentEntity<Person> entity,
        MapAccessor source
    ) {
        String label = instance.getName();
        if (instance.getEmail() != null) {
            label = label + " <" + instance.getEmail() + ">";
        }
        instance.setDisplayLabel(label);
        return instance;
    }
}
```

`displayLabel` is marked with `@Transient`, so it does not become a persistent property on the `Person` node. The callback only populates the value on the object after reading. When creating DTOs or API responses, the application can also perform transformations in a dedicated service or mapper; `AfterConvertCallback` is appropriate when this derived value is needed consistently every time the entity is hydrated.

`AfterConvertCallback` has been stable since Spring Data Neo4j 6.3.0. This API does not have a separate reactive variant and can be used for both imperative and reactive workloads.

## 5. ReactiveBeforeBindCallback in reactive applications

SDN separates the before-bind callback for imperative and reactive APIs. When saving with `ReactiveNeo4jRepository` or `ReactiveNeo4jTemplate`, implement `ReactiveBeforeBindCallback<T>` instead of `BeforeBindCallback<T>`.

A reactive callback returns a `Publisher<T>` so entity modifications remain inside the reactive pipeline:

```java
import java.util.Locale;

import org.reactivestreams.Publisher;
import org.springframework.data.neo4j.core.mapping.callback.ReactiveBeforeBindCallback;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;

@Component
public class NormalizePersonReactiveBeforeBind
        implements ReactiveBeforeBindCallback<Person> {

    @Override
    public Publisher<Person> onBeforeBind(Person person) {
        if (person.getEmail() != null) {
            person.setEmail(
                person.getEmail().trim().toLowerCase(Locale.ROOT)
            );
        }
        return Mono.just(person);
    }
}
```

The reactive callback executes when the reactive pipeline is subscribed to. It can return `Mono.just(entity)` after adjustments or compose additional asynchronous operations as needed. Do not call `subscribe()` or `block()` inside the callback; return the publisher so SDN coordinates ordering and the transaction context.

Callback selection rules:

| Access path | Before-bind callback |
|---|---|
| Imperative `Neo4jRepository` / `Neo4jTemplate` | `BeforeBindCallback<T>` |
| `ReactiveNeo4jRepository` / `ReactiveNeo4jTemplate` | `ReactiveBeforeBindCallback<T>` |
| Reading and hydrating entities | `AfterConvertCallback<T>` works for both |

Spring Data separates callbacks by API type: the imperative path checks imperative callbacks, and the reactive path checks reactive callbacks. Do not register only a synchronous callback and expect it to run automatically during a reactive save.

## 6. Registering callbacks in ApplicationContext

SDN automatically discovers `EntityCallback` beans registered in the Spring `ApplicationContext`. The simplest approach is using `@Component` as in the examples above:

```java
@Component
public class NormalizePersonBeforeBind
        implements BeforeBindCallback<Person> {

    @Override
    public Person onBeforeBind(Person person) {
        // Normalize entity
        return person;
    }
}
```

Or register via `@Bean`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;

@Configuration
public class PersonCallbackConfiguration {

    @Bean
    BeforeBindCallback<Person> personBeforeBindCallback() {
        return person -> {
            if (person.getName() != null) {
                person.setName(person.getName().trim());
            }
            return person;
        };
    }
}
```

There is no need to invoke callbacks manually from a service or create `EntityCallbacks` manually in standard Spring configurations. When a callback is a bean in the context, the SDN infrastructure invokes the appropriate callback at the corresponding mapping checkpoint.

## 7. Ordering when multiple callbacks exist

A domain type can have multiple callbacks of the same kind. For example, an application might have a whitespace-trimming callback and a lowercase-normalization callback. When processing order matters, declare the order explicitly using `@Order` or by implementing `Ordered`:

```java
import org.springframework.core.annotation.Order;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;
import org.springframework.stereotype.Component;

@Component
@Order(10)
public class TrimPersonEmail implements BeforeBindCallback<Person> {

    @Override
    public Person onBeforeBind(Person person) {
        if (person.getEmail() != null) {
            person.setEmail(person.getEmail().trim());
        }
        return person;
    }
}
```

```java
import java.util.Locale;

import org.springframework.core.annotation.Order;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;
import org.springframework.stereotype.Component;

@Component
@Order(20)
public class LowercasePersonEmail implements BeforeBindCallback<Person> {

    @Override
    public Person onBeforeBind(Person person) {
        if (person.getEmail() != null) {
            person.setEmail(person.getEmail().toLowerCase(Locale.ROOT));
        }
        return person;
    }
}
```

Lower order values take precedence according to Spring's ordering rules. In the example, trim runs before lowercase. If callbacks depend on ordering, declare the order explicitly and test the combined result; do not rely on undeclared bean initialization order.

Callbacks defined as lambdas via `@Bean` still work, but class implementations make the generic domain type clearer to the callback filtering mechanism. For callbacks shared across multiple entity types, consider the filtering cost and keep the logic simple enough to stay predictable.

## 8. How do EntityCallback and ApplicationEvent differ?

Both `EntityCallback` and Spring `ApplicationEvent` allow reacting to a point in the persistence lifecycle, but their goals and execution guarantees are different.

| Criterion | `EntityCallback` | Spring `ApplicationEvent` |
|---|---|---|
| Suitable goal | Inspect or modify an entity at a mapping checkpoint | Notify other components that an event has occurred |
| Ordering | Invoked in the processing chain; orderable via `@Order` / `Ordered` | Depends on the event multicaster and listener configuration |
| Reactive | Has a corresponding reactive callback at the before-bind point; runs inside the pipeline | Event listeners do not automatically become reactive just because a publisher triggers them |
| Modifying entity before saving | Suitable, because the callback returns the entity that continues to persistence | Should not rely on event listeners to modify an entity in the write flow |
| Side effects after changes | Not the default choice for external side effects | Suitable for sending notifications or triggering decoupled processing |

Spring `ApplicationEvent` instances can be dispatched asynchronously via `ApplicationEventMulticaster`. This makes event listeners unsuitable for performing entity modifications that must complete synchronously within the persistence transaction. SDN practice rule: use `EntityCallback` to modify entities before saving; use `ApplicationEvent` for notifications and other reactions. If you need domain reactions tied to an aggregate root and transaction, consider Spring Data `@DomainEvents`.

## 9. Auditing as a practical application of callbacks

Auditing is a built-in use case of callbacks. SDN supports Spring Data annotations such as:

- `@CreatedBy`: the creator of the entity.
- `@CreatedDate`: the creation timestamp.
- `@LastModifiedBy`: the most recent modifier.
- `@LastModifiedDate`: the most recent modification timestamp.

Entity fields can be declared as follows:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;

@CreatedBy
private String createdBy;

@CreatedDate
private Instant createdAt;

@LastModifiedBy
private String lastModifiedBy;

@LastModifiedDate
private Instant lastModifiedAt;
```

When auditing is enabled with `@EnableNeo4jAuditing`, SDN registers `AuditingBeforeBindCallback` to populate the corresponding fields before the entity is bound. For reactive workloads, enable `@EnableReactiveNeo4jAuditing`; SDN provides `ReactiveAuditingBeforeBindCallback`, and the application provides a `ReactiveAuditorAware<T>` so fetching the auditor stays within the reactive flow. These auditing APIs use the same before-bind extension point described above.

Imperative configuration example:

```java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.neo4j.config.EnableNeo4jAuditing;

@Configuration
@EnableNeo4jAuditing(auditorAwareRef = "auditorProvider")
public class Neo4jAuditingConfiguration {

    @Bean
    AuditorAware<String> auditorProvider() {
        return () -> Optional.of("system");
    }
}
```

The value `"system"` is for illustration only. In real applications, the auditor is usually retrieved from the security context or an appropriate user context. Do not hard-code the actor in production environments.

Auditing helps track who created/modified an entity and when. It does not replace business audit logs that must record detailed change history, before/after values, or system immutability requirements.

## 10. What should not be placed inside an EntityCallback

A callback sits directly inside the persistence processing chain, so logic inside a callback should be short, deterministic, and focused on the entity. Avoid turning callbacks into hidden orchestration services.

Do not:

- Call external APIs or send emails synchronously inside a callback.
- Call a repository to repeatedly save the same entity from within its own callback, which can easily cause a persistence loop.
- Open transactions or manage Neo4j sessions manually inside a callback.
- Call `subscribe()` or `block()` inside a reactive callback.
- Put critical business rules only in a callback without expressing them in the domain/service layer.
- Rely on `AfterConvertCallback` to write the entity back to Neo4j; this callback belongs to the read path and its result is passed onward to the application.

If a callback throws an exception, the current persistence or mapping operation fails. Within a transaction, exceptions are handled according to the active transaction rules. Validate input early in the service layer so business errors are returned clearly and unexpected failures deep inside the mapping pipeline are avoided.

## 11. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Callback does not run on save | Bean is not in `ApplicationContext` or wrong callback type is used | Register with `@Component` / `@Bean` and verify imperative vs. reactive API |
| Reactive save does not invoke synchronous callback | SDN separates callbacks by API type | Implement `ReactiveBeforeBindCallback<T>` |
| Modified values from callback are not saved | Callback returns the old instance or mutates a different instance | Return the adjusted entity and preserve all persistent fields |
| Immutable entity loses data after callback | New instance does not copy all properties/IDs/associations | Use a full constructor/factory when creating a new instance |
| `AfterConvertCallback` does not see expected associations | Query does not return enough of the graph for SDN to hydrate | Check the Cypher `RETURN` clause and relationship mapping before the callback |
| `displayLabel` appears as a property in Neo4j | Derived field is not marked transient | Use `@Transient` or a separate DTO |
| Multiple callbacks run in unexpected order | No explicit order declared | Use `@Order` or `Ordered` and test the execution order |
| Event listener modifies entity but values are not saved | Event is published afterward or handled asynchronously | Use `BeforeBindCallback` for pre-persistence modifications |
| Callback slows down requests | Performing I/O or heavy processing in the processing chain | Move side effects to events/outbox or process outside the callback |

## 12. Self-check

1. Is `BeforeBindCallback` invoked before or after SDN converts the entity into a `Map`?
2. Why does a callback need to return the entity instead of only mutating a local variable?
3. What three parameters does `AfterConvertCallback` receive, and when is it invoked?
4. Why does a reactive save require `ReactiveBeforeBindCallback` instead of `BeforeBindCallback`?
5. Does `AfterConvertCallback` have a separate reactive variant?
6. Where does SDN discover callback beans, and how do you specify order when multiple callbacks exist?
7. When should you use `EntityCallback` instead of `ApplicationEvent`?
8. Why should you not call repositories or external APIs from a callback?
9. What role does a callback play in SDN auditing?

`EntityCallback` provides ordered checkpoints in Spring Data Neo4j's mapping pipeline. Use `BeforeBindCallback` to adjust entities before writing, `ReactiveBeforeBindCallback` for the reactive path, and `AfterConvertCallback` to enrich data after the record and its associations have been hydrated. Register callbacks as Spring beans, define ordering when needed, and keep logic focused on the entity; use `ApplicationEvent` or domain events for reactions decoupled from modifying entities during mapping.

## References

- [Spring Data Neo4j — FAQ: auditing and entity callbacks](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j — `BeforeBindCallback` API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/BeforeBindCallback.html)
- [Spring Data Neo4j — `ReactiveBeforeBindCallback` API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/ReactiveBeforeBindCallback.html)
- [Spring Data Neo4j — `AfterConvertCallback` API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/AfterConvertCallback.html)
- [Spring Data Neo4j — Callback package summary](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/package-summary.html)
- [Spring Data Commons — Entity callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html)
