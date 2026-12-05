# Callbacks with Immutable Entities and Returned Objects

Spring Data Neo4j (SDN) supports immutable entities: objects without setters whose state does not change after creation. This design makes the domain model more predictable, but requires the application to clearly understand how Spring Data constructs objects and how callbacks pass new objects to subsequent steps.

The key point is that **an entity callback returns an instance**. For pre-save callbacks, SDN uses the returned instance to build the data written to Neo4j. For post-read callbacks, the returned instance is the object passed onward to the repository, template, or caller. If a callback creates a new object without returning it, the changes are lost.

In SDN, the two important callbacks for this lesson are:

- **BeforeBindCallback<T>**: runs before the entity is converted into data for writing. The callback can return the input entity itself or a new instance.
- **AfterConvertCallback<T>**: runs after SDN has converted the record into an entity and processed its associations. The callback returns the entity to be used onward after hydration.

After this lesson, you will be able to:

- Explain why a callback must return an object instead of only modifying a local variable.
- Create immutable entities using constructors, factory methods, and withers.
- Use **BeforeBindCallback** to normalize data before saving.
- Use **AfterConvertCallback** to transform an object after reading.
- Distinguish imperative callbacks, reactive callbacks, and application events.
- Register callbacks as beans, order them, and verify the object actually returned.

## 1. Callback lifecycle when saving and reading entities

Callbacks participate at specific points in the mapping process. They do not replace repositories or templates; they add an entity-processing step at the right moment.

~~~mermaid
flowchart TD
    A["repository.save(entity)"] --> B["BeforeBindCallback"]
    B --> C["Receive entity returned by callback"]
    C --> D["Convert entity to map/properties"]
    D --> E["Write nodes and relationships to Neo4j"]
    E --> F["save() returns saved entity"]
    G["Read record from Neo4j"] --> H["SDN hydrates node and associations"]
    H --> I["AfterConvertCallback"]
    I --> J["Receive entity returned by callback"]
    J --> K["Return object to repository/template"]
~~~

| Callback | Timing | Where is the return value used? |
|---|---|---|
| **BeforeBindCallback<T>** | Before the entity is bound into a record | Used as input for the conversion and data write step |
| **AfterConvertCallback<T>** | After the record has been fully hydrated, including associations | Used as the object returned to the caller |
| **ReactiveBeforeBindCallback<T>** | In a reactive flow, before the entity is bound | Publisher emits the entity used for writing |

`BeforeBindCallback` is invoked before SDN converts the entity into a `Map` containing record data. Therefore, changes made on the returned instance affect the persisted data. `AfterConvertCallback` runs after the entity and its associations have been processed; it is suitable for enriching or adjusting the read object.

## 2. Creating an immutable entity

Example of a `Person` node with a Neo4j-generated ID, name, email, and creation timestamp:

~~~java
package com.acme.graph.domain;

import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public final class Person {

    @Id
    @GeneratedValue
    private final Long id;

    private final String name;
    private final String email;
    private final Instant createdAt;

    public Person(
            Long id,
            String name,
            String email,
            Instant createdAt) {
        this.id = id;
        this.name = name;
        this.email = email;
        this.createdAt = createdAt;
    }

    public static Person create(String name, String email) {
        return new Person(null, name, email, null);
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Person withId(Long id) {
        return new Person(id, name, email, createdAt);
    }

    public Person withEmail(String email) {
        return new Person(id, name, email, createdAt);
    }

    public Person withCreatedAt(Instant createdAt) {
        return new Person(id, name, email, createdAt);
    }

    public Person withName(String name) {
        return new Person(id, name, email, createdAt);
    }
}
~~~

All fields are `final`; the class has no setters. To change a property, a `with...` method creates a new instance while keeping the remaining properties intact.

### Constructors and object mapping

Spring Data needs to know which constructor to use to instantiate the entity:

- If there is a no-argument constructor, Spring Data prefers it and ignores other constructors.
- If there is only a single parameterized constructor, Spring Data uses that constructor.
- If there are multiple parameterized constructors, mark the one to use with `@PersistenceCreator`.
- Constructor parameter names must match property names. Parameter names must be present in bytecode or declared with `@ConstructorProperties`.

For immutable entities, prefer one full constructor for persistent properties and static factory methods for business-specific ways of creating objects. This avoids having multiple constructors that must be disambiguated with `@PersistenceCreator`.

### Why is withId needed?

When `@GeneratedValue` generates an ID, the initial object may not have an ID yet. Because the `id` field is `final`, Spring Data cannot assign the new value directly. If the entity provides `withId(Long id)`, Spring Data calls the wither to create a new instance containing the newly generated ID.

The wither must preserve the other properties:

~~~java
public Person withId(Long id) {
    return new Person(id, name, email, createdAt);
}
~~~

If the wither accidentally sets `email` or `createdAt` to `null`, the new object will lose data from the old object. Therefore, every wither must copy all unchanged state completely.

## 3. Using BeforeBindCallback to modify an object before saving

Suppose `email` needs whitespace trimmed from both ends and lowercased before writing. With an immutable entity, the callback cannot call a setter. It must call `withEmail()` and return the new object.

~~~java
package com.acme.graph.config;

import java.util.Locale;
import java.time.Clock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;

import com.acme.graph.domain.Person;

@Configuration
public class PersonCallbackConfiguration {

    @Bean
    Clock systemClock() {
        return Clock.systemUTC();
    }

    @Bean
    BeforeBindCallback<Person> preparePersonForBinding(Clock clock) {
        return person -> {
            String email = person.getEmail();
            Person updated = person;

            if (email != null) {
                String normalizedEmail =
                    email.strip().toLowerCase(Locale.ROOT);
                updated = updated.withEmail(normalizedEmail);
            }

            if (updated.getCreatedAt() == null) {
                updated = updated.withCreatedAt(clock.instant());
            }

            return updated;
        };
    }
}
~~~

No separate registrar configuration is needed. SDN detects callback beans in the `ApplicationContext` and invokes them at the corresponding lifecycle point.

When invoked:

~~~java
Person person = Person.create(
    "An Nguyen",
    "  AN.NGUYEN@EXAMPLE.COM  "
);

Person saved = personRepository.save(person);
~~~

The callback creates an instance with email `an.nguyen@example.com` and `createdAt` obtained from `Clock`; that instance is converted into write data sent to Neo4j. The original `person` variable still retains the original email and null `createdAt` because the entity is immutable. The `saved` variable is the result of the save operation and is the object to use onward.

### Always use the returned object

With immutable callbacks, never assume the original object mutates in place:

~~~java
// Wrong: the result of withEmail is discarded.
person.withEmail("an@example.com");
return person;
~~~

~~~java
// Correct: return the new instance.
return person.withEmail("an@example.com");
~~~

The same rule applies to repository saves:

~~~java
Person saved = personRepository.save(person);

// Use saved because the ID generated by Neo4j may be attached to the new instance.
Long generatedId = saved.getId();
~~~

Do not continue using the input object to read the ID or values populated by callbacks and mapping. With immutable entities, those changes live on the newly returned instance.

## 4. AfterConvertCallback returns an object after reading

`AfterConvertCallback<T>` is invoked after SDN has hydrated the entity from Neo4j. Parameters include:

- `instance`: the object just created from the record.
- `Neo4jPersistentEntity<T>`: metadata describing the entity.
- `MapAccessor`: the source record used to hydrate the object.

The callback must return the object to be used onward. For example, trimming whitespace from `name` on the returned object:

~~~java
package com.acme.graph.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.mapping.callback.AfterConvertCallback;

import com.acme.graph.domain.Person;

@Configuration
public class PersonReadCallbackConfiguration {

    @Bean
    AfterConvertCallback<Person> normalizeNameAfterRead() {
        return (person, entity, source) -> {
            String name = person.getName();
            if (name == null) {
                return person;
            }

            return person.withName(name.strip());
        };
    }
}
~~~

The new instance returned from the callback becomes the object that the repository or template provides to the caller. This callback only modifies the object hydrated in memory; it does not automatically write changes back to Neo4j. To persist changes, the application must invoke a separate write operation.

### When to use AfterConvertCallback?

The post-conversion callback is suitable for processing that needs the entire object graph already constructed, such as:

- Normalizing display values after reading.
- Computing derived attributes from hydrated properties and associations.
- Populating transient values on the returned object.
- Applying a consistent presentation rule for entities read across multiple repositories.

Do not use this callback assuming that data has been updated in the database. It only adjusts the object returned from the current read.

## 5. Reactive and imperative callbacks

SDN provides a separate callback for reactive write operations:

| API | Pre-bind callback | Return type |
|---|---|---|
| Imperative repository/template | `BeforeBindCallback<T>` | `T` |
| Reactive repository/template | `ReactiveBeforeBindCallback<T>` | `Publisher<T>` |
| Reading entity after hydration | `AfterConvertCallback<T>` | `T` |

Reactive callback example:

~~~java
import java.util.Locale;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.mapping.callback.ReactiveBeforeBindCallback;

import reactor.core.publisher.Mono;

import com.acme.graph.domain.Person;

@Configuration
public class ReactivePersonCallbackConfiguration {

    @Bean
    ReactiveBeforeBindCallback<Person> normalizePersonEmailReactive() {
        return person -> Mono.fromSupplier(() -> {
            String email = person.getEmail();
            if (email == null) {
                return person;
            }

            return person.withEmail(
                email.strip().toLowerCase(Locale.ROOT)
            );
        });
    }
}
~~~

`ReactiveBeforeBindCallback` returns a `Publisher` emitting the entity to write. Do not call `block()` or `subscribe()` inside the callback. Let SDN manage the `Publisher` in the reactive flow and use the instance emitted by the `Publisher`.

Spring Data separates callbacks by API type: imperative operations invoke imperative callbacks; reactive operations invoke reactive callbacks. If an application supports both models, provide the appropriate callback for each access path. You can extract normalization logic into a pure function that both callbacks invoke to avoid rule drift.

`AfterConvertCallback` is a notable exception: SDN does not have a separate reactive variant for this callback. The current API uses the same `AfterConvertCallback<T>` for both imperative and reactive workloads.

## 6. Ordering when multiple callbacks exist

An entity can pass through multiple callbacks of the same type. Spring Data invokes callbacks in configured order:

- Use `@Order` on the bean or implement `Ordered` to define the order.
- Lower order values execute first.
- The instance returned by one callback becomes the input to the next callback.

Example:

~~~java
import java.util.Locale;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;

import com.acme.graph.domain.Person;

@Configuration
class OrderedPersonCallbacks {

    @Bean
    @Order(10)
    BeforeBindCallback<Person> normalizeEmail() {
        return person -> {
            String email = person.getEmail();
            return email == null
                ? person
                : person.withEmail(email.strip().toLowerCase(Locale.ROOT));
        };
    }

    @Bean
    @Order(20)
    BeforeBindCallback<Person> addDefaultName() {
        return person -> {
            if (person.getName() != null && !person.getName().isBlank()) {
                return person;
            }
            return person.withName("Unknown");
        };
    }
}
~~~

In the example, the email-normalizing callback runs first, and then the default-name callback receives the instance returned by the first callback. Each callback must return a valid object so the mapping chain can continue.

Avoid creating multiple callbacks with implicit ordering dependencies. If ordering affects persisted data, declare `@Order` explicitly and test the final result.

## 7. How do callbacks differ from application events?

Entity callbacks and application events are both lifecycle extension points, but their contracts differ:

| Criterion | Entity callback | Application event |
|---|---|---|
| Contract | Receives an entity and returns an entity or `Publisher` | Publishes an event to listeners |
| Suitable purpose | Transforming objects during the mapping pipeline | Notifying other components about an event |
| Immutable entities | Can return a new instance for SDN to use onward | Listeners do not return a replacement instance to the save flow |
| Ordering | Coordinated by `EntityCallbacks` and order | Follows `ApplicationEventMulticaster` mechanism |
| Asynchronous execution | Callback runs within its corresponding processing chain | Event multicaster may be configured asynchronously |

If you need to normalize or create a new instance before saving, use `BeforeBindCallback`. A listener receiving an application event has no contract to return a replacement object; reassigning a reference variable inside a listener cannot replace the entity SDN is currently processing.

Application events are better suited when you want to notify or trigger another reaction. Be careful if an event listener executes asynchronously: the listener may run on a different thread and no longer be in the same order or transaction as the write operation. For business events that need guaranteed consistency alongside aggregate changes, consider domain events or an outbox according to your application's transaction design.

## 8. Limitations when using immutable entities in graphs

Immutable entities work well with full constructors and withers, but graph models have several cases to consider:

**Bidirectional relationships with cyclic references.** If `Person`'s constructor requires `Company`, while `Company`'s constructor also requires the exact `Person` instance, SDN cannot construct both objects completely at the same time. When a record contains such a cyclic reference structure, mapping may throw a `MappingException`. You can use mutable relationship properties or adjust aggregate boundaries to avoid cyclic references in constructors.

**Missing wither for properties assigned after construction.** An immutable property that is neither in the constructor nor backed by a wither cannot be populated through standard means. For database-generated IDs, a wither such as `withId` is especially necessary.

**Withers dropping other properties.** Every wither must create a new instance and copy all remaining properties, including relationship properties that must be preserved.

**Constructor mismatch with properties.** If constructor parameter names do not match property names or parameter name metadata is missing, Spring Data may fail to instantiate the entity properly. Check constructor mapping and `@PersistenceCreator` when multiple constructors exist.

**Callback returning null.** A callback must return a valid entity or a `Publisher` emitting an entity. Never return `null` to signify "no change"; return the original input instance instead.

## 9. Callback design principles

- Keep callbacks short, deterministic, and focused on the mapping lifecycle.
- For immutable entities, prefer constructors and withers over reflection or setters.
- Always return the new instance after transformation; do not discard the result of a wither.
- Preserve unchanged ID, version, properties, and associations when creating a new instance.
- Use `BeforeBindCallback` for data to be written; use `AfterConvertCallback` for hydrated objects.
- For reactive writes, return a `Publisher<T>` from `ReactiveBeforeBindCallback`; do not block or subscribe manually.
- Do not send emails, make HTTP calls, or perform external side effects inside mapping callbacks. Those belong in application services or an appropriate event/outbox mechanism.
- Use `@Order` if multiple callbacks have ordering dependencies.
- Use the object returned by `repository.save()` instead of continuing to use the input object.

## 10. Self-check

1. At what point in the write process is `BeforeBindCallback<T>` invoked?
2. Why does a callback need to return `T` instead of declaring a `void` method?
3. What happens when a callback calls `withEmail()` but returns the input entity?
4. Why should an entity with a `final` ID and `@GeneratedValue` provide `withId()`?
5. Is `AfterConvertCallback<T>` invoked before or after associations are hydrated?
6. Are changes made by `AfterConvertCallback` automatically written back to Neo4j?
7. How does `ReactiveBeforeBindCallback<T>` differ from `BeforeBindCallback<T>` in its return type?
8. Why can an application event listener not replace an entity callback when a new object must be returned?
9. When multiple callbacks exist, how do you control execution order?
10. Why can bidirectional relationships with cyclic references cause errors with immutable constructors?

**Practice exercise:** Create an immutable `Person` entity with `id`, `name`, `email`, and `createdAt`. Provide a full constructor, a `create()` factory method, and the withers `withId()`, `withEmail()`, and `withCreatedAt()`. Register a `BeforeBindCallback<Person>` to normalize the email and populate `createdAt` if missing. Save a `Person`, verify that the input object remains unchanged and the object returned by `save()` has the generated ID and normalized email. Next, create an `AfterConvertCallback<Person>` to normalize the name of the read object, then demonstrate that this change does not automatically update the node in Neo4j. Finally, implement a `ReactiveBeforeBindCallback<Person>` returning `Mono<Person>` and verify it with a reactive repository.

## References

- [Spring Data Neo4j FAQ — Modifying entities before save](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j API — BeforeBindCallback](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/BeforeBindCallback.html)
- [Spring Data Neo4j API — AfterConvertCallback](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/AfterConvertCallback.html)
- [Spring Data Neo4j API — ReactiveBeforeBindCallback](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/ReactiveBeforeBindCallback.html)
- [Spring Data Neo4j — Spring Data Object Mapping Fundamentals](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/sdc-object-mapping.html)
- [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html)
