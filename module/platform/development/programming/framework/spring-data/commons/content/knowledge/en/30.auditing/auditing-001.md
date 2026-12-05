# Tracking Who Created/Modified an Entity and When

## 1. What questions does auditing answer?

In a data-management application, beyond business content such as a note title or order status, you often need to know:

- Who created the entity?
- When was the entity created?
- Who performed the most recent modification?
- When did the most recent modification occur?

Spring Data provides auditing to populate this metadata along persistence paths that integrate with it. The domain declares the properties to track; the application configures the actor source, the time source, and enables the store's auditing infrastructure.

This lesson belongs to the **Auditing** chapter of the `SPRING_DATA_COMMONS` module. The shared annotations and SPIs describe the requirement, while activation and read/write checkpoints depend on modules such as MongoDB, JPA, or Relational. You cannot simply add annotations and assume every write path will automatically update the metadata.

According to the Commons documentation, you can declare metadata using annotations or interfaces, and you must enable auditing to register the required infrastructure. [Spring Data Commons Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html).

## 2. Four common properties

| Annotation | Example property | Meaning |
| --- | --- | --- |
| `@CreatedBy` | `createdBy` | User or actor recorded when the entity is created |
| `@CreatedDate` | `createdAt` | Timestamp recorded when the entity is created |
| `@LastModifiedBy` | `lastModifiedBy` | User or actor of the most recent modification handled by auditing |
| `@LastModifiedDate` | `lastModifiedAt` | Timestamp of the most recent modification handled by auditing |

The annotations reside in the package:

```java
org.springframework.data.annotation.CreatedBy
org.springframework.data.annotation.CreatedDate
org.springframework.data.annotation.LastModifiedBy
org.springframework.data.annotation.LastModifiedDate
```

Field names do not have to match the annotation names. For example, `createdAt` still represents the creation timestamp if it is annotated with `@CreatedDate`.

You can choose to track only a subset of this information. If the application only needs creation and modification dates, you are not required to provide an auditor source to resolve identity. Conversely, if you use the two actor annotations, you need an auditor provider that matches the declared data type.

### 2.1. How data evolves on creation and updates

Suppose the system treats creation as the first modification as well:

| Operation | `createdBy` | `createdAt` | `lastModifiedBy` | `lastModifiedAt` |
| --- | --- | --- | --- | --- |
| `user-101` creates note at `t0` | `user-101` | `t0` | `user-101` | `t0` |
| `user-202` edits note at `t1` | Keeps `user-101` | Keeps `t0` | `user-202` | `t1` |
| `user-303` edits again at `t2` | Keeps `user-101` | Keeps `t0` | `user-303` | `t2` |

The table illustrates what is expected when the auditor changes per operation and the entity is correctly recognized as new or existing. It does not mean Spring Data knows these user IDs automatically if the application has not provided them.

After the second edit, the four fields no longer separately retain `user-202` at `t1`. If you need every version, before/after values, or the reason for changes, you must add a dedicated history mechanism.

## 3. What parts make up the mechanism?

An auditing flow can be pictured as follows:

```text
Application creates or modifies an entity
  -> calls a supported persistence path
  -> infrastructure determines whether it is a create or an update
  -> retrieves the auditor from the identity source
  -> retrieves the timestamp from the time source
  -> populates the appropriate auditing properties
  -> mapper/provider performs persistence
```

This is a diagram of responsibilities, not a fixed callback order across every store.

| Component | Responsibility |
| --- | --- |
| Entity and auditing metadata | Specifies which properties need to be populated |
| `AuditorAware<T>` | Provides the current user or actor for synchronous infrastructure |
| `ReactiveAuditorAware<T>` | Provides the auditor in a reactive flow |
| `DateTimeProvider` | Provides the timestamp used for auditing |
| Store module infrastructure | Hooks auditing into the persistence lifecycle |
| New-entity detection mechanism | Helps choose whether to write creation or modification metadata on paths that use this strategy |

For example, MongoDB implements auditing via `AuditingEntityCallback`, a `BeforeConvertCallback`, to populate metadata on the entity before conversion. [AuditingEntityCallback](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/event/AuditingEntityCallback.html).

Therefore, instantiating an object with `new` does not mean the fields are already populated. Metadata is processed when the object passes through the corresponding checkpoint of the configured infrastructure.

## 4. Choosing data types for the actor and timestamp

### 4.1. The actor is an application-level concept

The example in this lesson stores the auditor as a `String` containing a stable identifier:

```java
@CreatedBy
private String createdBy;

@LastModifiedBy
private String lastModifiedBy;
```

The provider then needs to supply the matching type:

```java
AuditorAware<String>
```

`T` in `AuditorAware<T>` is the auditor's type, not the ID type of the entity being saved. An entity with a `Long` ID can still store `createdBy` as a `String` if that is the application's identity design.

You can use a UUID or another user type if the mapping module supports it. If you store the entire user object rather than a reference identifier, you must clarify the relationship, mapping strategy, and data-reading behavior in that store; do not assume every module behaves like a JPA relationship.

A stable identifier and a display name also have different meanings. If you store a mutable name, old records may no longer clearly identify which account performed the action. If you also need the name at the time of the operation, design a separate snapshot instead of confusing it with the auditor's identity.

### 4.2. Example of choosing Instant for timestamps

```java
@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant lastModifiedAt;
```

`Instant` represents a point on the timeline. When displaying it to a user, you can convert that instant to the required time zone instead of storing a UI-formatted string.

Example:

```text
Stored/exchanged timestamp: 2026-11-25T02:00:00Z
Displayed at UTC+07:00: 09:00 on 25/11/2026
```

Type selection must also match the converters, provider, and precision supported by the store. Do not assume Java's nanosecond precision guarantees the database will always preserve every sub-second digit.

## 5. Complete entity example with MongoDB

The following example uses a note whose title is business data. ID/version serve persistence, while the four audit fields are populated by the infrastructure.

```java
import java.time.Instant;
import java.util.Objects;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("notes")
public class Note {

    @Id
    private String id;

    @Version
    private Long version;

    private String title;

    @CreatedBy
    private String createdBy;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedBy
    private String lastModifiedBy;

    @LastModifiedDate
    private Instant lastModifiedAt;

    public Note() {
    }

    public Note(String title) {
        rename(title);
    }

    public void rename(String newTitle) {
        Objects.requireNonNull(newTitle, "Title is required");
        if (newTitle.isBlank()) {
            throw new IllegalArgumentException("Title must not be blank");
        }
        this.title = newTitle;
    }

    public String getId() { return id; }
    public Long getVersion() { return version; }
    public String getTitle() { return title; }
    public String getCreatedBy() { return createdBy; }
    public Instant getCreatedAt() { return createdAt; }
    public String getLastModifiedBy() { return lastModifiedBy; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }
}
```

The class does not expose business methods to manually change the creator or creation time. However, the absence of setters is not a safeguard across all data write paths. The API must accept appropriate DTOs and apply only permitted business changes.

The entity uses a nullable `Long` for `version`. The example does not initialize `version` manually; it lets the store infrastructure manage it. The auditing properties are likewise not pre-populated with arbitrary values in the constructor.

Repository:

```java
import org.springframework.data.mongodb.repository.MongoRepository;

public interface NoteRepository extends MongoRepository<Note, String> {
}
```

These snippets belong to a MongoDB application with a configured connection and repository setup. MongoDB mapping annotations must not be used in place of `@Entity` in a JPA application.

## 6. Enabling auditing and providing the two data sources

### 6.1. Test configuration with a fixed auditor

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.mongodb.config.EnableMongoAuditing;

@Configuration(proxyBeanMethods = false)
@EnableMongoAuditing(
        auditorAwareRef = "currentAuditor",
        dateTimeProviderRef = "auditTimeProvider",
        modifyOnCreate = true)
public class NoteAuditingConfiguration {

    @Bean
    AuditorAware<String> currentAuditor() {
        return () -> Optional.of("demo-user");
    }

    @Bean
    Clock auditClock() {
        return Clock.systemUTC();
    }

    @Bean
    DateTimeProvider auditTimeProvider(Clock auditClock) {
        return () -> Optional.of(Instant.now(auditClock));
    }
}
```

`demo-user` is only for observing the mechanism: every operation under this configuration receives the same auditor. That setup does not identify the logged-in user. When integrating a real identity source, replace the provider implementation with a source managed by the application.

Both bean references are declared explicitly so it is clear which provider is used. When multiple auditor beans exist, do not leave the selection ambiguous. MongoDB configuration supports `@EnableMongoAuditing` and selects the provider via `auditorAwareRef`. [MongoDB Auditing](https://docs.spring.io/spring-data/mongodb/reference/mongodb/auditing.html).

### 6.2. Role of AuditorAware

Core contract:

```java
Optional<T> getCurrentAuditor();
```

An auditor can be a user, a service account, or a job runner. Spring Data calls the provider to obtain the value; it does not infer the actor from a thread name, IP address, or a request field. [AuditorAware](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/AuditorAware.html).

One way to decouple the application's identity source:

```java
import java.util.Optional;

public interface ActorSource {
    Optional<String> currentActorId();
}
```

Then replace the example's `currentAuditor` bean with:

```java
@Bean
AuditorAware<String> currentAuditor(ActorSource actorSource) {
    return actorSource::currentActorId;
}
```

`ActorSource` here is defined by the application, not a Spring Data interface. The implementation can read the authenticated identity or the context established for a job. The application must register a corresponding implementation before using this configuration.

Do not return `null` instead of `Optional`. When the auditor is unknown, `Optional.empty()` expresses that no new auditor value is provided. It does not automatically assign `system`, reject the save operation, or act as a command to clear a previous modifier.

If the business rules require identifying the actor, validate that condition in the application's processing contract rather than treating a missing auditor as an access-control mechanism.

### 6.3. Role of DateTimeProvider

`DateTimeProvider` returns an `Optional<TemporalAccessor>` to supply the timestamp used for creation/modification dates. In the example, the source is `Instant.now(auditClock)`. [DateTimeProvider](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/auditing/DateTimeProvider.html).

Extracting `Clock` as a dependency lets you control time during practice or testing. Example of creating a fixed clock:

```java
Clock fixed = Clock.fixed(
        Instant.parse("2026-11-25T02:00:00Z"),
        java.time.ZoneOffset.UTC);
```

To use that clock in integration verification, you must wire it into the `DateTimeProvider` used by auditing. Creating a local `fixed` variable does not automatically change the application context's clock.

## 7. Observing creation and modification

### 7.1. Creation

```java
Note draft = new Note("Learn Spring Data auditing");
Note saved = repository.save(draft);
```

When the demo configuration in section 6 is used and the entity goes through a save path with auditing, the actor fields receive `demo-user`; the timestamp fields are populated from the provider.

`modifyOnCreate = true` expresses that creation is also marked as the first modification. In `@EnableMongoAuditing`, both `modifyOnCreate` and `setDates` default to `true`. [EnableMongoAuditing](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/config/EnableMongoAuditing.html).

If you choose `modifyOnCreate = false`, do not expect the modification fields to be populated right on creation simply because they have annotations. This policy should align with the UI: a newly created entity may not yet have separate "last modified" information.

### 7.2. Updating a loaded entity

```java
Note existing = repository.findById(saved.getId()).orElseThrow();
existing.rename("Auditing: creator, modifier, and timestamps");
Note updated = repository.save(existing);
```

In a normal update flow, creation metadata is preserved; modification metadata is updated according to the actor and time currently supplied by the providers. If you are still using the demo provider, the modifier remains `demo-user` even when the call occurs later.

When you want to observe two different actors, configure an actor source capable of returning `user-101` for creation and `user-202` for the update. Do not change the modifier by manually setting the field directly on the entity and concluding that the provider worked.

Always continue from the instance returned by persistence. With immutable models or certain mapping paths, the returned instance may differ from the input instance. When using immutable entities, copy methods must preserve the ID, version, and creation metadata that are not meant to change.

### 7.3. Timestamp metadata is not the commit time

Auditing records the timestamp at the configured checkpoint. This instant does not automatically equal the start of the HTTP request, the moment the user clicked a button, or the transaction commit time.

Nor does an audit field on an in-memory object prove that the data has been committed to the store. When you need to know the durable state, you must consider the operation result and the application's transaction contract.

## 8. Whether an entity is new or existing affects metadata

Creation and modification metadata depend on the infrastructure accurately detecting entity state. Spring Data has strategies based on ID, version, or `Persistable.isNew()`, depending on the model and module. When a supported version property is present, the version value can be used to detect state before falling back to the ID. [Entity State Detection Strategies](https://docs.spring.io/spring-data/commons/reference/is-new-state-detection.html).

At the infrastructure layer, `IsNewAwareAuditingHandler` uses the `isNew` strategy to choose between handling creation or modification. [IsNewAwareAuditingHandler](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/auditing/IsNewAwareAuditingHandler.html).

Situations to watch out for:

| Situation | Possible impact |
| --- | --- |
| Manually assigning an ID before the first save | You cannot look at the ID alone to conclude the infrastructure will treat the entity as new |
| Reconstructing an updated entity from a request, omitting old metadata | May lose creator/creation date or version |
| `Persistable.isNew()` always returns `true` | The entity may always take the creation branch per module contract |
| Copying an entity and setting version to `null` | May alter state detection and persistence behavior |
| Legacy data missing `created` fields | An update is not an automatic mechanism for backfilling creation history |

For editing the title, an easy-to-track approach is to load the existing entity, mutate the business data, and save it back, rather than creating a new object with only ID and title while dropping the remaining fields.

Do not use `createdAt == null` as an ad-hoc newness rule if your persistence design already relies on another strategy. Any strategy adjustments must fit the module and actual lifecycle.

## 9. Choosing the right mechanism for the store and execution model

| Environment | Configuration points to note |
| --- | --- |
| Synchronous MongoDB | `@EnableMongoAuditing`, `AuditorAware`, and module callbacks |
| Reactive MongoDB | `@EnableReactiveMongoAuditing`, `ReactiveAuditorAware`, and reactive infrastructure |
| JPA | `@EnableJpaAuditing`, registering `AuditingEntityListener`, and JPA integration requirements |
| JDBC/R2DBC or other modules | Use the auditing enablement mechanism and checkpoint supported by that specific module |

JPA uses an entity listener to trigger auditing. You can register the listener per entity via `@EntityListeners(AuditingEntityListener.class)` or via persistence configuration; you must also follow the integration requirements of the JPA version in use. MongoDB configuration does not substitute for this. [JPA Auditing](https://docs.spring.io/spring-data/jpa/reference/auditing.html).

### 9.1. Synchronous and reactive have different provider contracts

```java
AuditorAware<String>              // getCurrentAuditor() -> Optional<String>
ReactiveAuditorAware<String>      // getCurrentAuditor() -> Mono<String>
```

A reactive provider emits the auditor or an empty publisher when the auditor is unknown. [ReactiveAuditorAware](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/ReactiveAuditorAware.html).

Example demo bean for a separate reactive configuration:

```java
@Bean
ReactiveAuditorAware<String> currentReactiveAuditor() {
    return () -> reactor.core.publisher.Mono.just("demo-user");
}
```

In that case, use the annotation that enables reactive auditing and reference its corresponding bean. This bean snippet does not turn the earlier synchronous configuration into a reactive application.

In real applications, obtain the identity from the appropriate reactive context. Do not call `.block()` to force actor lookup into synchronous execution, and do not assume a `ThreadLocal` from pipeline assembly time still represents the right user when the pipeline executes.

### 9.2. A job's actor is not necessarily whoever has the UI open

Data import jobs, queue processors, or scheduled tasks may run without a user login session. The application must define which system actor applies, or whether the initiator's information is propagated via a dedicated contract.

Do not keep the most recently logged-in user in a singleton variable to populate auditing for background work. Metadata must accurately reflect the actor source of the current operation.

## 10. Auditing operates within supported persistence paths

The four annotations are not database triggers. A write command that bypasses callbacks/listeners can also bypass auditing population.

| Operation path | What to verify |
| --- | --- |
| Saving an entity via repository/template | Does it go through the module's auditing infrastructure? |
| Direct update query or bulk update | Does it invoke the entity lifecycle, or must audit fields be updated explicitly? |
| Native query or direct driver | Does it bypass mapping/callbacks? |
| Import/migration script | Are actor/timestamp values supplied under the same contract? |
| Database trigger auto-updating timestamps | Who is the final source of truth for the timestamp value? |
| Custom converter or copy callback | Does it preserve already-populated audit metadata? |

For example, the R2DBC documentation explicitly notes that modifying queries executed directly do not invoke events/callbacks; auditing fields are not updated automatically unless the query updates them. This is a limitation of that specific execution path, not an annotation bug. [R2DBC Query Methods](https://docs.spring.io/spring-data/relational/reference/r2dbc/query-methods.html).

If the application chooses to let the database manage timestamps, configure auditing's date assignment consistently instead of letting two sources overwrite each other. The auditing infrastructure has options controlling date population and marking modified on create. [AuditingHandlerSupport](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/auditing/AuditingHandlerSupport.html).

Do not mix application-supplied and database-supplied timestamps without knowing which value is read back to the caller. For databases whose precision differs from Java's, verification comparisons must also account for retained precision.

## 11. Four fields do not replace other mechanisms

### 11.1. Change history

`lastModifiedBy` and `lastModifiedAt` hold only the most recent modification. They do not store:

- A list of all modifications.
- Which fields changed and their before/after values.
- The reason for the change.
- Metadata of a deleted entity once the record no longer exists.

If the product needs these details, design a separate version history, event stream, or audit log according to requirements. Do not infer that the four annotations already provide that history store.

### 11.2. Authorization

Knowing `createdBy` does not mean the creator is implicitly allowed to edit or delete the entity. Permission to perform operations must be determined by the application's authorization rules.

Similarly, a `createdBy` field sent by the client is not an authenticated identity. Map only permitted business fields from the request; let the server-managed actor source supply the corresponding metadata.

### 11.3. Concurrency control

`lastModifiedAt` does not provide optimistic locking on its own. Two operations can share the same timestamp due to store precision, or clocks across nodes can experience skew.

In the example, `@Version` has its own dedicated role for optimistic locking according to the module's capabilities. Do not use a "greater timestamp" check as a substitute if you have not designed a concurrency control contract.

### 11.4. Queries and presentation data

Having auditing fields does not mean they automatically appear in every projection or declared query result. If a query selects a subset of columns/fields, the DTO and mapping must include the corresponding data when the UI needs to display it.

If you use `lastModifiedAt` for sorting or pagination, choose a stable ordering suitable for the store—such as adding a tie-breaker key when multiple entities share the same timestamp. Auditing supplies the data; it does not automatically configure sorting or indexes for every query.

## 12. Hands-on practice and observing results

### 12.1. A verifiable scenario

Set up a controllable actor and clock in a practice environment, then execute:

1. Actor `user-101` creates a note at `2026-11-25T02:00:00Z`.
2. Read the note back and record the creator and creation date as reference values.
3. Actor `user-202` renames the title at `2026-11-25T02:10:00Z`.
4. Read back from the store to compare the actually persisted metadata.

With `modifyOnCreate = true`, expected results:

| Property | After creation | After modification |
| --- | --- | --- |
| `createdBy` | `user-101` | `user-101` |
| `createdAt` | `02:00:00Z` | `02:00:00Z` |
| `lastModifiedBy` | `user-101` | `user-202` |
| `lastModifiedAt` | `02:00:00Z` | `02:10:00Z` |

The table abbreviates the date because both instants fall on the same UTC day. Do not use a `sleep` and compare timestamps as a substitute for controlling the time source when a test requires deterministic results.

### 12.2. Checking specific critical paths

| Scenario | Verification question |
| --- | --- |
| Tracking timestamps only | Are dates populated without requiring an auditor source? |
| Auditor has no value | Which metadata is kept or populated according to application policy? |
| Multiple auditor beans | Is the right provider selected by configuration? |
| Updating an existing entity | Are creator/creation date preserved? |
| Pre-assigned ID | Does the infrastructure accurately detect the new state? |
| Direct update | Are audit fields handled according to that path's own contract? |
| Immutable entity | Does the returned result contain populated metadata and do copy methods preserve it? |
| Reactive or background job | Does the actor belong to the current execution? |

These scenarios validate both configuration and data semantics. Calling a provider directly only proves the provider returns a value; it does not prove the repository has auditing enabled.

### 12.3. Troubleshooting common issues

| Symptom | Where to check |
| --- | --- |
| All four fields are `null` | Is auditing enabled for the right module, and does the entity go through the corresponding lifecycle? |
| Dates are populated, but actors are missing | Check the auditor type, provider, and current actor source |
| Actors are populated, but dates are missing | Check `setDates`, `DateTimeProvider`, and temporal type mapping |
| Every record has the same modifier | Is a demo provider still active, or is a single value held in shared state? |
| Creation metadata is lost after an update | Was the entity reconstructed with missing fields, misdetected as new, or overwritten from a request? |
| Bulk update does not change audit fields | Does that execution path bypass callbacks/listeners? |
| Timestamp differs by a few digits from expected | Compare display timezone and the precision retained by the store |

Auditing works meaningfully when all four elements align: entity metadata, actor source, time source, and a persistence path supported by the module. Keeping those elements clear lets the application accurately answer who created/modified what and when, while clarifying which questions require a separate history or data-control mechanism.
