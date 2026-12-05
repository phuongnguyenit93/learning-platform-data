# Embedded Objects, Immutable Entities, and Metadata Mapping Limits

## 1. The problem: grouping audit fields while persisting data accurately

A note-taking application needs to store creator, creation time, modifier, and modification time. Instead of placing four properties directly on every entity, the development team wants to group them into `AuditMetadata`. At the same time, entities are written as Java records so business changes produce new values.

The desired design looks like this:

```text
Note
├── id
├── content
├── audit
│   ├── createdBy
│   ├── createdAt
│   ├── lastModifiedBy
│   └── lastModifiedAt
└── version
```

Three questions must be resolved before implementation:

1. Does the infrastructure recognize annotations inside `audit`?
2. When `audit` or `Note` is immutable, which instance receives the new values?
3. What document, columns, or relationships does the storage module map this Java structure to?

This lesson belongs to the **Auditing** chapter of the **SPRING_DATA_COMMONS** module. After this lesson, you should be able to trace the path of metadata from annotations to persisted data, design an embedded audit object, and recognize the limits when porting the design across different stores.

## 2. Distinguishing auditing metadata from persistence mapping

Spring Data Commons provides `@CreatedBy`, `@LastModifiedBy`, `@CreatedDate`, and `@LastModifiedDate`. Metadata can reside inside an embedded object, though support depends on the store. Enabling auditing is also per module. [Spring Data Commons: Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html).

In this lesson's design, different metadata concerns answer different questions:

| Group | Example | Question answered |
| --- | --- | --- |
| Auditing role | `@CreatedDate` on `createdAt` | Which property should receive the creation timestamp? |
| Storage mapping | Embedded document, embedded columns | Where is the property represented in the store? |
| New-entity detection | ID, version, module policy | Should this save be handled as create or update? |
| Value sources | Auditor provider, time source | Where do actor and timestamp come from? |

For example, `@CreatedDate` does not declare a SQL column on its own. Placing an object on a Java property likewise does not specify that it must be stored in the same row as the parent entity. Choose the right mapping first, then verify auditing on top of that mapping.

Keep two concepts distinct when diagnosing issues: **entity audit metadata** refers to values such as creator and creation timestamp; **framework mapping metadata** is the model describing persistent properties and how they are accessed.

## 3. Property paths matter more than database field names

With the model above, the Java property paths of interest are:

```text
audit.createdBy
audit.createdAt
audit.lastModifiedBy
audit.lastModifiedAt
```

In the reference implementation, `MappingAuditableBeanWrapperFactory` uses the mapping context to discover persistent property paths bearing auditing annotations. Paths traversing collections or maps are excluded; assignment uses an option that skips null intermediate segments. That is an implementation detail to check against your project version, not a promise across every module. [MappingAuditableBeanWrapperFactory source](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/auditing/MappingAuditableBeanWrapperFactory.java).

For the note application, you can inspect the model in three steps:

1. Locate annotations on the leaf properties, such as `createdAt`.
2. Verify whether the path from `Note` to that property belongs to the module's persistent model.
3. Verify that objects along the path exist and can be mutated or replaced.

Do not put `@CreatedDate` on the `AuditMetadata audit` property. That property's type is an entire object holding multiple values, whereas the target needing the timestamp sits at `audit.createdAt`.

BSON field names or SQL column names can be customized separately. When investigating bugs, write down both the Java path and the expected storage location to avoid confusing a document field name with the property name used by accessors.

## 4. Example: immutable embedded metadata in MongoDB

The examples use Java 17 and a synchronous Spring Data MongoDB application of compatible versions. Each public type lives in its own Java file under package `example.audit`; snippets omit package declarations. The application must have MongoDB connection settings and repository scanning configured appropriately.

MongoDB is chosen to illustrate one concrete case. Do not apply this exact configuration as-is to JPA or JDBC.

### 4.1. Record holding audit fields

```java
import java.time.Instant;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;

public record AuditMetadata(
        @CreatedBy String createdBy,
        @CreatedDate Instant createdAt,
        @LastModifiedBy String lastModifiedBy,
        @LastModifiedDate Instant lastModifiedAt) {

    public static AuditMetadata empty() {
        return new AuditMetadata(null, null, null, null);
    }
}
```

`empty()` creates a non-null object that does not yet carry audit values. This differs from having the `audit` property itself be `null`.

In this design, `AuditMetadata`'s constructor accepts `null` components. Entity creation factories run before auditing, so they cannot yet require all audit fields to be populated. If you want to assert complete metadata, place that check after infrastructure has populated the data and distinguish creation from update flows.

Do not share a mutable audit metadata instance as a default across multiple entities. With the record in the example, the components are `String` and `Instant`; `empty()` creates an explicit value for that initialization.

### 4.2. Root entity is also immutable

```java
import java.util.Objects;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("notes")
public record Note(
        @Id String id,
        String content,
        AuditMetadata audit,
        @Version Long version) {

    public Note {
        Objects.requireNonNull(content, "content is required");
        Objects.requireNonNull(audit, "audit container is required");
    }

    public static Note draft(String content) {
        return new Note(null, content, AuditMetadata.empty(), null);
    }

    public Note withContent(String nextContent) {
        return new Note(id, nextContent, audit, version);
    }
}
```

The `draft` factory builds enough object structure to traverse to the audit properties. The `withContent` method preserves the existing ID, version, and metadata when replacing content.

Both `id` and `version` are left `null` for this draft. Never copy another entity's version into a draft, and never clear `version` when producing a copy for an update.

The non-null `audit` rule is intentional in this example. It also means legacy records lacking an audit container may fail to deserialize into this `Note`. Before applying it to an existing collection, choose a data migration strategy or design a constructor that handles legacy records appropriately.

### 4.3. Repository and configuration for a job

```java
import org.springframework.data.repository.CrudRepository;

public interface NoteRepository extends CrudRepository<Note, String> {
}
```

The illustrative application is an identified import process, so it uses a fixed job actor:

```java
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.mongodb.config.EnableMongoAuditing;

@Configuration(proxyBeanMethods = false)
@EnableMongoAuditing(
        auditorAwareRef = "noteImportAuditor",
        modifyOnCreate = true)
public class NoteAuditConfiguration {

    @Bean
    AuditorAware<String> noteImportAuditor() {
        return () -> Optional.of("system:note-import");
    }
}
```

MongoDB has separate synchronous and reactive auditing configurations; when multiple auditor providers exist, select the bean via `auditorAwareRef`. [Spring Data MongoDB: Auditing](https://docs.spring.io/spring-data/mongodb/reference/mongodb/auditing.html).

The example provider suits this import job. For an application serving multiple users, replace it with an actor source reflecting the current execution; do not use a fixed job name to represent all user requests.

### 4.4. Saving and reloading the returned instance

```java
Note draft = Note.draft("Initial note");
Note saved = repository.save(draft);

Note changed = saved.withContent("Updated note");
Note updated = repository.save(changed);

Note reloaded = repository.findById(updated.id()).orElseThrow();
```

This usage snippet assumes `repository` is a `NoteRepository` bean provided by the application.

The `CrudRepository.save` contract requires using the returned instance for further operations, because saving may completely replace the entity instance. [CrudRepository.save API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html#save(S)).

In this example, inspect `saved.audit()` after creation and `reloaded.audit()` after updating. Do not point to `draft.audit()` still being empty as proof that auditing failed: `draft` is the input value in an immutable design.

Desired verification checks for the exercise:

| After operation | What to verify |
| --- | --- |
| Create | Has ID, has audit container, creation actor matches the job |
| Create with `modifyOnCreate=true` | Modification metadata populated right on creation |
| Update content | Creator and creation timestamp are preserved |
| Reload from store | Metadata persists after mapping back to Java |
| Subsequent edit | Uses ID and version from the latest save result |

## 5. Immutability does not remove the need to populate metadata

In modules using Spring Data object mapping, immutable properties can be updated via withers or by reconstructing the object with a persistence constructor. Records are constructed via their canonical constructor. This object-mapping mechanism does not apply unchanged to JPA, which delegates mapping to the JPA provider. [Spring Data Commons: Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html).

For the `Note` model, populating a field can be pictured like this:

```text
Input Note
  -> AuditMetadata receives new values
  -> Note holds new AuditMetadata
  -> final instance passes to the write step
```

This is a conceptual view of values, not a guarantee about allocation counts or individual field assignment order.

The reference path accessor handles assigning a newly built child object back onto the parent object's property. Therefore, examine the entire parent-child chain when designing immutable objects. [SimplePersistentPropertyPathAccessor source](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/mapping/model/SimplePersistentPropertyPathAccessor.java).

If switching from a record to a class with `final` fields, check specifically:

- Does the persistence constructor accept every value that must be preserved?
- Does a wither retain all other properties when returning a new instance?
- Can the parent object receive a new child object?
- Do constructor validation rules allow the pre-auditing state?

Example of a copy method that is wrong for business state:

```java
public Note withContent(String nextContent) {
    return new Note(id, nextContent, AuditMetadata.empty(), version);
}
```

This wipes out old metadata before saving. That is behavior written by the application, so fix it directly in the copy method instead of expecting auditing to restore lost values.

A design that retains only the original object after calling `save`, or a callback that constructs a new instance and returns the old one, also makes data flow hard to control. Track the return value at every step authorized to replace the entity.

## 6. Null containers, null leaf values, and legacy data

These two states have different meanings:

```java
// Container present, leaf values not yet set.
AuditMetadata metadata = AuditMetadata.empty();

// No container to traverse down to leaf properties.
AuditMetadata missing = null;
```

With the reference accessor, when encountering a null intermediate object with null-skipping enabled, path traversal stops without instantiating the intermediate object. Consequently, you cannot assume that placing annotations on a nested class will automatically instantiate that nested class. [SimplePersistentPropertyPathAccessor source](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/mapping/model/SimplePersistentPropertyPathAccessor.java).

In the `Note` record, the factory and constructor prevent a missing container. For a legacy model that allows `null`, make explicit decisions at read or update boundaries:

| Situation | Design choice |
| --- | --- |
| New entity | Factory creates an empty audit container |
| Legacy record lacking audit | Backfill or normalize on read according to chosen policy |
| Container required in domain | Enforce invariant and migrate legacy data before enabling the rule |
| Container optional | Accept missing metadata and document its meaning clearly |

Do not fill `createdAt` with the current timestamp just to make legacy data look complete. When the true creation time is unknown, express that absence or record the origin of backfilled values. A guessed timestamp differs from a timestamp recorded at creation.

Constructing an `AuditMetadata.empty()` while updating a legacy record also does not recover lost history. In the reference handler, creation fields are populated when an entity is handled as new; the modification branch does not backfill them by default. [AuditingHandlerSupport source](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/auditing/AuditingHandlerSupport.java).

## 7. Collections, maps, and references are separate boundaries

A single audit container is not equivalent to a collection whose elements all carry audit annotations:

```text
Note.audit.createdAt          # A single container
Notebook.items[*].createdAt   # Per-element metadata
Workspace.byKey[*].createdAt  # Path traversing a map
```

As noted in section 3 regarding implementation limits, do not design per-element auditing assuming saving the root object will automatically populate every collection or map element. [MappingAuditableBeanWrapperFactory source](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/auditing/MappingAuditableBeanWrapperFactory.java).

First define the business meaning:

- When adding an item, which metadata describes editing the notebook and which describes creating the item?
- When removing an item, what data preserves evidence of that action?
- If an item has an independent lifecycle, should it be a separate aggregate or separately persisted record?

A property holding a reference to another entity must also be evaluated separately. Assigning a reference ID does not prove the target entity was updated, so it cannot be treated as evidence that the target entity's audit metadata changed.

If you need a history of individual list changes, design an event log or history record accordingly. The four creation/modification fields on an aggregate root describe only the initial and latest metadata of the root along audited flows.

## 8. Same Java structure, different mappings per store

### 8.1. MongoDB: tracing the root entity callback

Spring Data MongoDB uses `EntityCallback` for auditing; `AuditingEntityCallback` runs before converting the entity to a `Document`, with order `100`. Documentation also distinguishes root lifecycle events from nested complex objects inside a document. [Spring Data MongoDB: Lifecycle Events](https://docs.spring.io/spring-data/mongodb/reference/mongodb/lifecycle-events.html).

For the `Note` example, trace starting from the root passed into the save operation. Do not assume `AuditMetadata` receives an independent save lifecycle simply because it contains annotations.

If you add custom callbacks to normalize data, check ordering relative to auditing and return the new instance properly. A callback that initializes the container after auditing already ran will not let that earlier pass see the container.

### 8.2. JDBC: embedded columns and policy for empty data

In Spring Data JDBC, `@Embedded` maps child properties onto columns of the same row. The `prefix` attribute distinguishes column names; `onEmpty` decides how the embedded object is constructed when all child values are `null`. `USE_EMPTY` requires a constructor capable of building the object from the corresponding values. [Spring Data JDBC: Embedded entities](https://docs.spring.io/spring-data/relational/reference/jdbc/mapping.html#jdbc.entity-persistence.embedded-entities).

Illustrative mapping specifically for JDBC:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Embedded;
import org.springframework.data.relational.core.mapping.Table;

@Table("notes")
public record JdbcNote(
        @Id Long id,
        String content,
        @Embedded(onEmpty = Embedded.OnEmpty.USE_EMPTY, prefix = "audit_")
        AuditMetadata audit) {
}
```

This example illustrates mapping only. Putting it into practice requires matching schema, column types, JDBC auditing configuration, and an actor source. `onEmpty` here governs reading data; a factory creating new entities should still pass `AuditMetadata.empty()` if the application requires the container to exist prior to saving.

Do not add `jakarta.persistence.Embedded` to this JDBC example: the two annotations share a naming concept but belong to two different mapping systems.

### 8.3. JPA: check the JPA provider's rules

Spring Data JPA has `AuditingEntityListener` and its own auditing enablement configuration. Embedded metadata must use matching JPA mappings; do not use `@EnableMongoAuditing` to enable it. [Spring Data JPA: Auditing](https://docs.spring.io/spring-data/jpa/reference/auditing.html).

When adapting this design to JPA, inspect entities, embeddables, constructors, access strategies, and capabilities of the JPA provider in use. Being able to use a Java record for a value object or projection does not automatically make that record valid as a JPA entity.

A shared pattern should claim only what has been verified on the target modules. Importing the same auditing annotations from Commons across classes is not enough to prove every mapping is compatible.

## 9. Limitations annotations do not solve on their own

### 9.1. Properties must participate in the persistence model

If an audit property is excluded from persistence mapping, or an entire container is collapsed by a converter into a single scalar value, verify which persistent paths the module actually recognizes. Do not assume every Java class inside an object automatically has separate metadata in the mapping context.

Similarly, a computed getter for presentation does not create storage for that data. Clarify which persistent property holds the audit value and how it is serialized.

### 9.2. Auditor and temporal types must match the contract

In the example, the actor is stored as `String` and timestamps as `Instant`. If you switch the actor to a domain `User`, design the storage representation and check the store's mapping capabilities. If you change the temporal type, check both auditing value provisioning and conversion to the database type.

Do not store a security token or entire principal just to avoid picking an actor ID. Pick an identifier built for long-term lookup and clearly document whether it represents a user, job, or service.

### 9.3. Update copies must preserve immutable fields

Suppose a DTO carries only `content`. Load the existing entity and create a copy replacing only the editable content. Building a brand-new entity from ID and DTO while dropping metadata and version can alter both save semantics and persisted data.

In this lesson's design, never accept arbitrary `createdBy` or `createdAt` overrides from client update payloads. These are application-managed values and require dedicated preservation rules.

### 9.4. Audit fields do not replace write-path controls

Auditing is meaningful only when the write path invokes the relevant infrastructure. For raw drivers, direct updates, or bulk operations, consult module APIs and documentation before expecting entity-save behavior.

Creation/modification fields also do not provide authorization, transactions, or full history on their own. If you must prove who changed each individual value, build a change-recording design suited to that requirement.

## 10. Verifying the design against read-back data

The examples in this lesson are practice guides, not executed project test reports. When implementing, use the exact module and version your application targets.

A scenario suite is worth more than checking annotations via reflection alone:

| Scenario | What to observe |
| --- | --- |
| Create `Note.draft(...)` | Container exists prior to save |
| Save new entity | Returned instance has ID and configured metadata |
| Read back after creation | Metadata was actually persisted, not only in memory |
| Change content from saved instance | `createdBy` and `createdAt` are preserved |
| Change actor on update | `lastModifiedBy` matches the update's actor |
| Use records for both parent and child | Final result holds values populated on the newly built objects |
| Read legacy record lacking audit | Explicit behavior: migrated, accepted, or rejected per design |
| Another model allowing null container | Identify which fields are skipped in the active version |
| Place audit inside collection/map | Verify boundaries and avoid expecting automatic propagation |
| Direct update path | Determine whether callbacks run and how metadata is updated |

For time testing, replace the time source with controllable values and advance it between operations. This verifies precisely that creation time is preserved and modification time reflects the subsequent write, instead of relying on two calls running far enough apart in wall-clock time.

If data is wrong, investigate in order:

1. Identify the root entity and exact write API.
2. Verify auditing is enabled for the right module.
3. Trace the Java property path to the leaf property.
4. Check whether the container exists when auditing runs.
5. Verify replacing child properties and returning a new parent instance works.
6. Inspect the `save` result, then read back from the store.
7. Cross-check mappings, converters, and legacy data if results still diverge.

## 11. Practice exercise

Implement the `Note` and `AuditMetadata` model in a sandbox MongoDB application. Create a note, save it, modify its content from the saved result, and read it back at the end.

Record the values of `id`, `version`, `createdBy`, `createdAt`, `lastModifiedBy`, and `lastModifiedAt` after each step. Then answer:

1. Why does the factory create `AuditMetadata.empty()` instead of leaving `audit` null?
2. Why must `saved` and `updated` be captured from the `save` return values?
3. If `withContent` created an empty audit container, which data would be lost before auditing runs?
4. If legacy records lack an audit container, how will the current constructor behave?
5. What parts must be redesigned when moving to JDBC or JPA?

A strong answer identifies the pre-write object state, the post-write instance retained by the caller, the persistent path to audit fields, and evidence read back from the store. That is the foundation for using embedded metadata and immutable entities while clearly respecting each Spring Data module's boundaries.
