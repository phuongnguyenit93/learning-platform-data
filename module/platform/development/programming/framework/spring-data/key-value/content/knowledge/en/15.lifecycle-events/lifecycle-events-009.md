# Distinguishing Data Operation Events from Auditing That Requires Separate Configuration

Spring Data KeyValue can publish events when the template inserts or updates an entity. Events such as `KeyValueEvent.BeforeInsertEvent`, `KeyValueEvent.AfterInsertEvent`, `KeyValueEvent.BeforeUpdateEvent`, and `KeyValueEvent.AfterUpdateEvent` indicate which phase a data operation is in. They are useful for observing, logging, or attaching auxiliary processing to the operation flow.

Auditing answers a different question: **who created or modified an entity, and when did it happen?** Spring Data Commons provides metadata annotations such as `@CreatedBy`, `@LastModifiedBy`, `@CreatedDate`, and `@LastModifiedDate`, along with components such as `AuditorAware` and `DateTimeProvider`. For these fields to be populated automatically, the application must register auditing infrastructure appropriate for the store in use. Declaring annotations or listening to events alone does not automatically enable the full auditing mechanism.

## 1. Two Mechanisms with Different Purposes

| Mechanism | Question Answered | Typical Components | Result |
|---|---|---|---|
| Lifecycle event | Which insert/update operation is happening and when? | `KeyValueEvent.BeforeInsertEvent`, `AfterInsertEvent`, `BeforeUpdateEvent`, `AfterUpdateEvent` | Emits signals for listeners to observe or process. |
| Auditing | Who created/modified the entity and when did creation/modification occur? | `@CreatedBy`, `@LastModifiedBy`, `@CreatedDate`, `@LastModifiedDate`, `AuditorAware`, `DateTimeProvider` | Populates auditing metadata on the entity before saving. |

For example, `AfterUpdateEvent` indicates that the template just finished an update operation in the adapter flow. It does not automatically write `lastModifiedAt` or `lastModifiedBy` onto the entity. To store those values, the application needs auditing infrastructure or an intentionally configured pre-write handler.

Lifecycle events can also be used to build a simple custom auditing mechanism. In that case, the application's own listener reads the actor and timestamp and updates the fields before the adapter writes the data. That is an application-owned integration; do not confuse it with auditing annotations working automatically.

## 2. Spring Data Commons Auditing Metadata

Spring Data Commons defines the following common annotations:

| Annotation | Meaning |
|---|---|
| `@CreatedBy` | The user or actor who created the entity. |
| `@LastModifiedBy` | The user or actor who most recently modified the entity. |
| `@CreatedDate` | When the entity was created. |
| `@LastModifiedDate` | When the entity was most recently modified. |

Example of an entity with auditing metadata:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("documents")
public class Document {

    @Id
    private String id;

    private String title;

    @CreatedBy
    private String createdBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedBy
    private String lastModifiedBy;

    @LastModifiedDate
    private Instant lastModifiedAt;

    // Constructor, getters, and setters omitted.
}
```

These annotations describe property semantics to the auditing infrastructure. They are not automatic setters and do not retrieve the current user or system clock unless auditing infrastructure is registered.

Time types supported by Spring Data Commons include JDK date/time types, `long`, `Long`, `java.util.Date`, and `Calendar`. Check the supported types in the Spring Data version you use if the entity uses custom types.

## 3. AuditorAware and DateTimeProvider

Auditing requires two sources of information:

- **Current actor:** `AuditorAware<T>` supplies the user or process executing the operation. Type `T` must be compatible with properties annotated with `@CreatedBy` and `@LastModifiedBy`.
- **Current time:** `DateTimeProvider` supplies the timestamp written to date/time properties. By default, Spring Data Commons uses `CurrentDateTimeProvider`; the application can supply another provider when configuring auditing.

Example of a simple `AuditorAware` for an application whose actor is determined at the security layer:

```java
import java.util.Optional;

import org.springframework.data.domain.AuditorAware;
import org.springframework.stereotype.Component;

@Component
class CurrentActorProvider implements AuditorAware<String> {

    @Override
    public Optional<String> getCurrentAuditor() {
        // Retrieve actor from SecurityContext or authenticated request context.
        return Optional.of("service-user");
    }
}
```

`"service-user"` is only an illustrative value. In real applications, do not take `createdBy` or `lastModifiedBy` directly from a client-supplied request field. The actor must come from an authenticated identity source or an application-controlled system identifier.

If the application only needs creation/modification timestamps without storing the actor, providing `AuditorAware` is not mandatory. If you need to record the creator or modifier, a corresponding actor source is required.

## 4. Auditing Must Be Enabled Separately per Store

Spring Data Commons requires auditing infrastructure to be registered via annotation or XML configuration. The exact activation mechanism depends on the data module. For example, JPA has `@EnableJpaAuditing`; other modules have their own configuration annotations.

With Spring Data KeyValue, make a clear distinction:

- `@EnableMapRepositories` enables Map repositories and configures repository creation.
- `KeyValueTemplate` supports publishing application events via `ApplicationEventPublisher`.
- These capabilities do not mean auditing metadata is populated automatically.

Current Spring Data KeyValue documentation covers auditing in the shared Spring Data Commons section and instructs checking store-specific configuration. Do not assume an `@EnableKeyValueAuditing` annotation exists merely because `@CreatedDate` or `@CreatedBy` are available. Verify which annotations/callbacks actually exist in the project's version and adapter. Also do not use `@EnableJpaAuditing` or another module's annotation to configure the Map adapter.

When there is no dedicated auditing integration for the KeyValue adapter in use, there are two clear paths:

1. Update audit fields in the service before calling `insert` or `update`.
2. Wire auditing to `KeyValueTemplate`'s pre-write lifecycle events, as shown in the example below.

## 5. KeyValueTemplate Lifecycle Events

KeyValue events are nested classes inside `KeyValueEvent`, in the `org.springframework.data.keyvalue.core.event` package. Example:

```java
import org.springframework.data.keyvalue.core.event.KeyValueEvent;
```

Commonly used write events:

| Operation | Before Event | After Event |
|---|---|---|
| Insert | `KeyValueEvent.BeforeInsertEvent` | `KeyValueEvent.AfterInsertEvent` |
| Update | `KeyValueEvent.BeforeUpdateEvent` | `KeyValueEvent.AfterUpdateEvent` |

`BeforeInsertEvent` and `BeforeUpdateEvent` provide `getPayload()` to access the associated entity. Payloads may be null per the API contract, so listeners should check for null before using them. Events also carry key, keyspace, and entity type information so listeners can filter for the right objects.

`KeyValueTemplate` implements `ApplicationEventPublisherAware`. When the template is managed by Spring inside `ApplicationContext`, Spring can inject `ApplicationEventPublisher`. `setEventTypesToPublish(...)` lets you restrict which event types are published; passing `null` or an empty set disables event publishing per the template API.

If you instantiate the template manually outside the Spring context, you must wire an appropriate publisher if you want listeners to receive events. If the template already configures event filtering, make sure the pre-write events needed by your listener remain in the published list.

Example configuring a template to publish only the two pre-write events for an auditing listener:

```java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(keyValueTemplateRef = "keyValueTemplate")
class MapConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate(MapKeyValueAdapter adapter) {
        KeyValueTemplate template = new KeyValueTemplate(adapter);
        template.setEventTypesToPublish(Set.of(
                KeyValueEvent.BeforeInsertEvent.class,
                KeyValueEvent.BeforeUpdateEvent.class
        ));
        return template;
    }
}
```

Because `KeyValueTemplate` is a Spring-managed bean implementing `ApplicationEventPublisherAware`, the container injects the publisher into the bean. `keyValueTemplateRef` ensures Map repositories use this configured template. If using the default template created by the registrar, check the corresponding configuration approach in your version.

## 6. Populating Audit Fields Manually via Pre-Write Listeners

For a KeyValue adapter without built-in auditing integration, you can use `BeforeInsertEvent` and `BeforeUpdateEvent` to update metadata right before the adapter operation. The following example uses an interface to identify which entities require auditing:

```java
import java.time.Instant;

interface AuditedRecord {

    void setCreatedAt(Instant value);
    void setCreatedBy(String value);
    void setLastModifiedAt(Instant value);
    void setLastModifiedBy(String value);
}
```

An entity can implement this interface:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("documents")
public class Document implements AuditedRecord {

    @Id
    private String id;

    private String title;
    private Instant createdAt;
    private String createdBy;
    private Instant lastModifiedAt;
    private String lastModifiedBy;

    @Override
    public void setCreatedAt(Instant value) { this.createdAt = value; }

    @Override
    public void setCreatedBy(String value) { this.createdBy = value; }

    @Override
    public void setLastModifiedAt(Instant value) { this.lastModifiedAt = value; }

    @Override
    public void setLastModifiedBy(String value) { this.lastModifiedBy = value; }

    // Getters and constructors omitted.
}
```

The listener updates fields according to the operation type:

```java
import java.time.Clock;
import java.time.Instant;

import org.springframework.context.event.EventListener;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.keyvalue.core.event.KeyValueEvent;
import org.springframework.stereotype.Component;

@Component
class KeyValueAuditListener {

    private final AuditorAware<String> auditorAware;
    private final Clock clock;

    KeyValueAuditListener(AuditorAware<String> auditorAware, Clock clock) {
        this.auditorAware = auditorAware;
        this.clock = clock;
    }

    @EventListener
    public void beforeInsert(KeyValueEvent.BeforeInsertEvent<?> event) {
        if (event.getPayload() instanceof AuditedRecord record) {
            Instant now = clock.instant();
            String actor = currentActor();

            record.setCreatedAt(now);
            record.setCreatedBy(actor);
            record.setLastModifiedAt(now);
            record.setLastModifiedBy(actor);
        }
    }

    @EventListener
    public void beforeUpdate(KeyValueEvent.BeforeUpdateEvent<?> event) {
        if (event.getPayload() instanceof AuditedRecord record) {
            record.setLastModifiedAt(clock.instant());
            record.setLastModifiedBy(currentActor());
        }
    }

    private String currentActor() {
        return auditorAware.getCurrentAuditor().orElse("system");
    }
}
```

This is an application-built auditing mechanism. The `"system"` fallback value is a policy choice; the application may choose another behavior when the actor cannot be determined. The key is preserving `createdAt` and `createdBy` on update while changing only `lastModifiedAt` and `lastModifiedBy`.

This example uses a mutable entity because the listener mutates the object received from the event payload in place. If the entity is immutable, a listener cannot return a new instance replacing the payload through a standard `@EventListener` signature. In that case, construct the new entity with audit metadata in the service before calling the template, or implement a custom callback/hook capable of returning the transformed instance.

## 7. Why Process on Pre-Write Events?

If the goal is to store audit metadata together with the entity, the fields must be updated before the adapter writes the data:

```text
Service
  |
  v
KeyValueTemplate.insert/update
  |
  v
BeforeInsertEvent / BeforeUpdateEvent
  |
  v
Audit listener updates metadata
  |
  v
KeyValueAdapter writes entity
  |
  v
AfterInsertEvent / AfterUpdateEvent
```

Post-write listeners are suited for observing results, recording metrics, or emitting internal signals. If you only update `lastModifiedAt` in `AfterUpdateEvent`, that change occurs after the write operation and may not be persisted with the entity. To write it again, the listener would have to trigger another write operation, which easily causes an event loop and should not be done unconditionally.

## 8. Repository Save and Actual Events

Repository `save(entity)` is a domain-level abstraction. Whether it leads to insert or update depends on how the repository determines new vs. existing entities and the implementation of the version in use. When auditing relies on these two events, listeners must handle both paths:

- New entity saved via insert: set both created fields and modified fields.
- Existing entity saved via update: preserve created fields and update modified fields.

Do not look solely at the `save` method name and assume `BeforeInsertEvent` will always fire. Verify the `isNew`/ID rules and test actual events when saving both new and existing entities.

If the application calls the adapter directly instead of going through `KeyValueTemplate`, do not assume the template's application events will be published. Similarly, bulk operations or custom write paths should be inspected separately to ensure audit metadata is not missed.

## 9. Limitations and Risks to Manage

**Events are not transaction hooks.** `AfterInsertEvent` or `AfterUpdateEvent` only indicates that the template operation passed through the corresponding adapter step. It does not guarantee commit, durability, replication, or rollback.

**Listeners can affect write latency.** Synchronous listeners run in the event-publishing flow and can lengthen write operations. Keep audit logic short and avoid remote service calls in pre-write listeners.

**Failing listeners can disrupt the write flow.** If a pre-write listener throws an exception, the operation may not proceed to the adapter. If a post-write listener throws an exception, data may already have been modified by the adapter before the caller receives the error. Test and define your handling policy.

**Do not unconditionally re-write the same entity from a listener.** Calling `insert` or `update` inside a listener for that same event can publish additional events and create a loop.

**Auditing does not replace an audit trail.** The four created/modified fields only retain the most recent state. If a complete history of every change is needed, store separate audit records or use an event log with a clear schema and retention policy.

**The Map adapter has no durability after the process stops.** Audit fields may be populated accurately on objects and in the running Map, yet still be lost along with the data when the in-memory Map is released. For long-term audit storage, the backend must support proper persistence.

## 10. Testing Auditing and Lifecycle Events

Test the following scenarios using the same `ApplicationContext`, `KeyValueTemplate`, and adapter:

1. Insert new entity: `createdAt`, `createdBy`, `lastModifiedAt`, and `lastModifiedBy` are all populated.
2. Update entity: `createdAt` and `createdBy` remain unchanged; the two last-modified fields change.
3. Entity not implementing `AuditedRecord`: listener safely skips it.
4. Null payload: listener does not throw `NullPointerException`.
5. Missing actor: fallback or error policy is applied consistently.
6. Template configured with events disabled: tests confirm listeners are not called and configuration docs clearly state the consequence.
7. Repository save of new and existing entities: confirm corresponding insert/update events in the version being used.
8. Listener throws exception: verify whether the adapter operation occurred.

You can inject a fixed `Clock` in tests to assert exact timestamps:

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.Clock;

@Bean
Clock auditClock() {
    return Clock.fixed(
            Instant.parse("2026-01-15T10:00:00Z"),
            ZoneOffset.UTC
    );
}
```

For update tests, use a different instant or swap the clock in the test fixture to confirm `lastModifiedAt` changes while `createdAt` is preserved. Do not use `Thread.sleep` to test time; a fixed clock keeps tests fast and deterministic.

## 11. Exercises and Checklist

**Exercise 1 — Distinguish events and audit metadata:** create a listener logging `BeforeInsertEvent`/`AfterInsertEvent`, then explain why `createdAt` fields do not change automatically just because the listener received the event.

**Exercise 2 — Audit insert:** create `AuditedRecord`, `AuditorAware`, and a pre-insert listener. Verify that created and modified metadata have the same values at creation time.

**Exercise 3 — Audit update:** update a saved entity. Verify that created fields remain unchanged and modified fields are updated.

**Exercise 4 — Event publishing:** configure the template to publish only the two required pre-write events; verify post-write events are no longer published and explain why that does not affect updating audit fields.

**Exercise 5 — Immutable entity:** design an immutable entity and compare updating audit metadata in the service versus mutating a mutable object in a listener.

**Exercise 6 — Change history:** extend the example to write a separate audit record for each update; design the ID, timestamp, actor, and change details to store.

- [ ] I can distinguish lifecycle events from auditing metadata.
- [ ] I know `@CreatedBy`, `@LastModifiedBy`, `@CreatedDate`, and `@LastModifiedDate` take effect only when auditing infrastructure is enabled.
- [ ] I understand the roles of `AuditorAware` and `DateTimeProvider`.
- [ ] I do not confuse `@EnableMapRepositories` with auditing configuration.
- [ ] I know KeyValue events are nested classes of `KeyValueEvent`.
- [ ] I verify that `KeyValueTemplate` has an appropriate publisher and event types.
- [ ] I update audit fields before the write operation.
- [ ] I preserve created metadata on update.
- [ ] I test new entities, existing entities, missing actors, and failing listeners.
- [ ] I do not treat events as transaction commits or durability guarantees.

Lifecycle events indicate that a KeyValue operation is occurring; auditing records who created or modified data and when. When audit metadata is needed, configure store-compatible auditing infrastructure or integrate intentionally through pre-write events. Separating these two responsibilities ensures audit data is populated deliberately, remains easy to test, and does not rely on false assumptions that events automatically update entities.

## References

- [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/auditing.html)
- [Spring Data KeyValue — KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — BeforeInsertEvent API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/event/KeyValueEvent.BeforeInsertEvent.html)
