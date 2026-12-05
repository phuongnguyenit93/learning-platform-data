# Auditable and Choosing Between Annotations or the Interface

## 1. Two ways to declare metadata for the same requirement

In the **Auditing** chapter of the **SPRING_DATA_COMMONS** module, an application needs to indicate where to store who created an entity, who modified it, and when those operations occurred. There are two main ways to declare this:

- Use annotations such as `@CreatedBy`, `@CreatedDate`, `@LastModifiedBy`, and `@LastModifiedDate` on the properties to track.
- Have the domain class implement `Auditable<U, ID, T>` to provide an explicit getter/setter contract for audit metadata.

Both approaches require auditing infrastructure to be enabled for the module. Adding annotations or an interface to a class does not by itself cause every persistence operation to be audited. [Spring Data Commons: Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html)

The choice should be based on domain design: how many properties need tracking, whether you want to expose audit setters publicly, whether depending on a Spring Data interface is acceptable, and how the entity is recognized as new.

In this lesson, storage examples use **Spring Data JDBC** for concrete context. The `Auditable` contract belongs to Commons, while the enablement annotation, mapping, and auditing call path belong to the respective module.

## 2. Distinguishing components with similar names

| Component | Role |
| --- | --- |
| `Auditable<U, ID, T>` | Entity contract for reading and writing audit metadata. |
| `AuditorAware<U>` | Source providing the actor currently performing the operation in a synchronous flow. |
| `DateTimeProvider` | Source providing timestamps for auditing. |
| `@CreatedBy`, `@LastModifiedBy` | Marks properties that store the creator or modifier actor. |
| `@CreatedDate`, `@LastModifiedDate` | Marks properties that store the creation or modification timestamp. |
| Module auditing configuration | Registers infrastructure so metadata is populated at supported persistence points. |

The entity implements **Auditable**, whereas an infrastructure component implements or provides **AuditorAware**. Do not make the entity act as the "current user" just because both interfaces share the `Audit` prefix.

Basic auditing keeps creation and most recent modification metadata on the entity. It does not automatically create a full history of every data version, replace authorization checks, or replace optimistic locking.

## 3. The annotation approach: marking only what needs tracking

### 3.1. Four commonly used annotations

| Annotation | Metadata meaning |
| --- | --- |
| `org.springframework.data.annotation.CreatedBy` | Actor that created the entity. |
| `org.springframework.data.annotation.CreatedDate` | Timestamp when the entity was created. |
| `org.springframework.data.annotation.LastModifiedBy` | Actor that most recently modified the entity. |
| `org.springframework.data.annotation.LastModifiedDate` | Timestamp when the entity was most recently modified. |

You can choose a subset of metadata. A model that only needs creation and modification dates does not require the two actor properties or an auditor source. The annotation approach fits selective tracking requirements. [Commons: Annotation-based Auditing Metadata](https://docs.spring.io/spring-data/commons/reference/auditing.html)

### 3.2. Annotation-based JDBC model

```java
package example.auditing;

import java.time.Instant;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.relational.core.mapping.Table;

@Table("annotation_note")
public class AnnotationNote {

    @Id
    private Long id;

    private String body;

    @CreatedBy
    private String createdBy;

    @CreatedDate
    private Instant createdDate;

    @LastModifiedBy
    private String lastModifiedBy;

    @LastModifiedDate
    private Instant lastModifiedDate;

    public AnnotationNote() {
    }

    public static AnnotationNote draft(String body) {
        AnnotationNote note = new AnnotationNote();
        note.body = body;
        return note;
    }

    public void reviseBody(String body) {
        this.body = body;
    }

    public Long getId() {
        return id;
    }

    public String getBody() {
        return body;
    }

    public String getCreatedBy() {
        return createdBy;
    }

    public Instant getCreatedDate() {
        return createdDate;
    }

    public String getLastModifiedBy() {
        return lastModifiedBy;
    }

    public Instant getLastModifiedDate() {
        return lastModifiedDate;
    }
}
```

In this example, field names are chosen by the application; the annotations express the audit roles. The entity does not need to expose public audit setters just to satisfy the `Auditable` contract. How the infrastructure writes to properties also depends on the module's mapper and access model.

Getters in this model may return `null` before auditing populates the data. If the application API wants to hide absent values, you can design an appropriate DTO or return type; annotations do not force every getter to return `Optional`.

### 3.3. Design characteristics

Annotations place metadata directly on properties with minimal imposition on the entity's public API. They still introduce a dependency on Spring Data annotations, but they do not force the entity to implement the entire auditing interface and `Persistable`.

This approach also lets you track only the two timestamps or organize metadata in an appropriate structure. If you extract it into an embedded metadata object, check the store's mapping and auditing capabilities; do not assume every module handles it identically.

## 4. The interface approach: understanding Auditable in full

Abbreviated signature of the interface:

```java
public interface Auditable<U, ID, T extends TemporalAccessor>
        extends Persistable<ID> {

    Optional<U> getCreatedBy();
    void setCreatedBy(U createdBy);

    Optional<T> getCreatedDate();
    void setCreatedDate(T createdDate);

    Optional<U> getLastModifiedBy();
    void setLastModifiedBy(U lastModifiedBy);

    Optional<T> getLastModifiedDate();
    void setLastModifiedDate(T lastModifiedDate);
}
```

This presents the core contract, omitting nullability annotations and API docs. Beyond these methods, the entity also inherits `getId()` and `isNew()` from `Persistable`. [Auditable API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Auditable.html)

### 4.1. Three generic parameters with distinct meanings

Given the declaration:

```java
class InterfaceNote implements Auditable<String, Long, Instant> {
    // ...
}
```

| Parameter | Choice in example | Meaning |
| --- | --- | --- |
| `U` | `String` | Audit actor type, used for both `createdBy` and `lastModifiedBy`. |
| `ID` | `Long` | Identifier type of the audited entity. |
| `T` | `Instant` | Audit temporal type, used for both creation date and modification date. |

Do not confuse `ID` with the user identifier type. A `Note` with a `Long` ID can still store the actor as a string such as `user:42`.

`T` is bounded by `TemporalAccessor`. Therefore you cannot substitute `Long` or `java.util.Date` for `T` simply because some annotation-based auditing properties may support those temporal types. When migrating from annotations to the interface, review the temporal type in use.

### 4.2. Optional belongs to the getter contract

`getCreatedBy()` returns `Optional<U>`, while `setCreatedBy()` accepts `U`. The date/time getters likewise return `Optional`, while setters accept `T`.

This does not require persistent fields to have type `Optional`. In a mutable model, you can store nullable `String` or `Instant` fields and wrap them with `Optional.ofNullable()` in the getters. Distinguish the Java contract from the representation written to storage by the mapper.

### 4.3. The interface requires behavior, not just a marker label

Implementing `Auditable` means providing methods that genuinely read and write metadata. Do not write no-op setters or throw `UnsupportedOperationException` just to make the compiler accept an immutable class.

If you want immutable entities, annotations may fit the domain API better, though you must still verify whether the module's mapper and auditing support updating metadata on them. Choosing annotations does not automatically guarantee every immutable form is supported.

## 5. JDBC model implementing Auditable

The example below is an alternative to the annotation-based model, without needing to add the four audit annotations on fields as well.

```java
package example.auditing;

import java.time.Instant;
import java.util.Optional;
import org.springframework.data.annotation.Id;
import org.springframework.data.domain.Auditable;
import org.springframework.data.relational.core.mapping.Table;

@Table("interface_note")
public class InterfaceNote implements Auditable<String, Long, Instant> {

    @Id
    private Long id;

    private String body;
    private String createdBy;
    private Instant createdDate;
    private String lastModifiedBy;
    private Instant lastModifiedDate;

    public InterfaceNote() {
    }

    public static InterfaceNote draft(String body) {
        InterfaceNote note = new InterfaceNote();
        note.body = body;
        return note;
    }

    public void reviseBody(String body) {
        this.body = body;
    }

    public String getBody() {
        return body;
    }

    @Override
    public Long getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return id == null;
    }

    @Override
    public Optional<String> getCreatedBy() {
        return Optional.ofNullable(createdBy);
    }

    @Override
    public void setCreatedBy(String createdBy) {
        this.createdBy = createdBy;
    }

    @Override
    public Optional<Instant> getCreatedDate() {
        return Optional.ofNullable(createdDate);
    }

    @Override
    public void setCreatedDate(Instant createdDate) {
        this.createdDate = createdDate;
    }

    @Override
    public Optional<String> getLastModifiedBy() {
        return Optional.ofNullable(lastModifiedBy);
    }

    @Override
    public void setLastModifiedBy(String lastModifiedBy) {
        this.lastModifiedBy = lastModifiedBy;
    }

    @Override
    public Optional<Instant> getLastModifiedDate() {
        return Optional.ofNullable(lastModifiedDate);
    }

    @Override
    public void setLastModifiedDate(Instant lastModifiedDate) {
        this.lastModifiedDate = lastModifiedDate;
    }
}
```

The model assumes a database-generated `Long` ID: a new object has a `null` ID, while a saved or loaded object has a non-null ID. `isNew()` here is chosen to match that exact assumption.

`@Id` and `@Table` are still required by the example's mapping rules. Choosing the interface for auditing does not eliminate identity or storage mapping metadata.

In JDBC, entity field mapping is separate from the `Optional` getters of the `Auditable` contract; the audit fields in the example remain `String` and `Instant`. Do not copy this field-access assumption blindly to every module that uses property access. [Spring Data JDBC: Mapping](https://docs.spring.io/spring-data/relational/reference/jdbc/mapping.html)

## 6. Easy-to-miss detail: Auditable brings along Persistable

### 6.1. isNew() affects more than audit metadata

`Persistable` asks the entity to report whether it is new or has already been managed by persistence. The contract does not simply mean "does it have an ID yet?" [Persistable API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Persistable.html)

When an entity implements `Persistable`, the new-entity detection strategy may delegate to `isNew()`. Because `Auditable` extends `Persistable`, changing how you declare auditing can simultaneously shift responsibility for entity state detection. [Commons: Entity State Detection Strategies](https://docs.spring.io/spring-data/commons/reference/is-new-state-detection.html)

Two common mistakes:

| Implementation | Possible consequence |
| --- | --- |
| `isNew()` always returns `true` | Every save may be treated as a new entity, triggering inserts or repopulating creation metadata along the corresponding path. |
| `isNew()` always returns `false` | An unsaved object may be treated as an existing entity, leading to an update path or missing creation metadata. |

Final behavior must be checked against the specific module and operation in use. Do not hardcode `isNew` to a constant value to work around insert/update errors.

### 6.2. Pre-assigned IDs need a different strategy

If the application generates a UUID as soon as the domain object is created, the ID is already non-null even though the entity has never been saved. In that case `id == null` cannot accurately represent newness.

You need a newness-detection mechanism suited to the module, along with defining how state transitions after saving and after loading. Do not use `createdDate == null` as a default workaround: legacy records might lack backfilled audit metadata, or imported data might already carry a creation timestamp.

### 6.3. Technical properties and property access

When using property access, `getId()` and `isNew()` are accessors that mapping must consider. `Persistable` notes marking technical properties transient via the appropriate mechanism to avoid accidentally persisting them.

The JDBC example above uses field mapping and does not declare a `new` field. If you move the model to another module or access style, re-verify accessor mapping rather than assuming everything stays the same.

## 7. Shared auditing configuration for both models

Both models can share the same auditor source and time source. JDBC example:

```java
package example.auditing;

import java.time.Clock;
import java.time.Instant;
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.jdbc.repository.config.EnableJdbcAuditing;

@Configuration
@EnableJdbcAuditing(
        auditorAwareRef = "currentAuditor",
        dateTimeProviderRef = "auditTimeProvider",
        modifyOnCreate = true
)
public class AuditingConfiguration {

    @Bean
    AuditorAware<String> currentAuditor() {
        return () -> Optional.of("system:lesson");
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

`system:lesson` is a fixed actor for illustration. In a real application, the auditor source must reflect the user or process executing the operation according to system policy.

Spring Data JDBC uses `@EnableJdbcAuditing` to enable auditing; `auditorAwareRef` explicitly selects the bean when multiple auditor sources exist. [Spring Data JDBC: Auditing](https://docs.spring.io/spring-data/relational/reference/jdbc/auditing.html)

The `dateTimeProviderRef`, `setDates`, and `modifyOnCreate` attributes control the time source and metadata population. The `EnableJdbcAuditing` API defaults `setDates` and `modifyOnCreate` to `true`; the example spells out `modifyOnCreate` so readers see the expectation. [EnableJdbcAuditing API](https://docs.spring.io/spring-data/jdbc/docs/current/api/org/springframework/data/jdbc/repository/config/EnableJdbcAuditing.html)

Both tables must be prepared using the project's schema management mechanism. Choose column types compatible with `String`, generated `Long` IDs, and `Instant` via the environment's driver/converters; pay attention to timestamp precision and column naming rules. Auditing does not generate the schema automatically.

### 7.1. Auditor types must be compatible

In both models, the actor is `String`, so the corresponding source is `AuditorAware<String>`. If you use a domain `User` type instead of `String`, synchronize the return type, mapping strategy, and storage relationship of the module.

`AuditorAware` provides `Optional<U> getCurrentAuditor()`. `Optional.empty` expresses that no auditor is available at call time; it does not mean auditing will automatically invent a system actor. Whether missing auditors are permitted must be decided separately. [AuditorAware API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/AuditorAware.html)

Do not pull `createdBy` or `lastModifiedBy` directly from the request just to fill the fields. This metadata should be derived from a trusted application context; an entity having public setters does not mean every caller should be allowed to dictate the auditor.

### 7.2. Time is a replaceable source

`DateTimeProvider` returns `Optional<TemporalAccessor>`. Extracting this source makes it easy to test with a fixed clock and clearly shows that time is supplied by the application. [DateTimeProvider API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/auditing/DateTimeProvider.html)

If the system decides to let the database generate timestamps, explicitly design coordination with auditing and data refreshing. Do not let two sources write the same column and assume the final value will always match intent.

## 8. Illustrative CRUD flow

Repository for the interface model:

```java
package example.auditing;

import org.springframework.data.repository.CrudRepository;

public interface InterfaceNoteRepository
        extends CrudRepository<InterfaceNote, Long> {
}
```

In an application method supplied with the repository:

```java
InterfaceNote saved = repository.save(
        InterfaceNote.draft("First draft")
);

Long id = saved.getId();

InterfaceNote loaded = repository.findById(id).orElseThrow();
loaded.reviseBody("Updated content");
InterfaceNote updated = repository.save(loaded);
```

With the illustrative configuration, the actor on both saves is `system:lesson`. To test two different users, replace the auditor source in the test environment with one you can control step-by-step.

Assuming the entity initially has no audit metadata, auditing is enabled, valid auditor and timestamp sources exist, and `modifyOnCreate=true`, the business expectation can be expressed as:

| Operation | `createdBy` | `createdDate` | `lastModifiedBy` | `lastModifiedDate` |
| --- | --- | --- | --- | --- |
| Created at T0 by A | A | T0 | A | T0 |
| Modified at T1 by B | Keeps A | Keeps T0 | B | T1 |

The table does not require T1 to always exceed T0 across all clock environments; what must be verified is that the chosen time source is applied properly. If you need to control concurrent updates, use versioning or conditional write criteria rather than relying on audit timestamps by default.

`@CreatedBy` and `@CreatedDate` also do not create immutable database constraints. If application code overwrites creation values and saves again, do not assume annotations will always protect or restore the true history. Control which fields are mapped from requests and how entities are updated.

## 9. Comparison to guide selection

| Criterion | Annotations | `Auditable` |
| --- | --- | --- |
| Partial metadata tracking | Convenient; mark only the properties needed. | Must satisfy the entire interface method contract. |
| Entity public API | Does not require exposing interface-mandated setters. | Exposes audit getters and setters per the defined signatures. |
| Temporal type | Chosen per annotation, mapper, and supported conversions. | Single `T` shared by both timestamps; must extend `TemporalAccessor`. |
| Actor type | Metadata marked on properties and must match the auditor source. | Single `U` shared by creator and modifier. |
| Spring Data dependency | Depends on the annotations used. | Depends on domain interface plus `Persistable`. |
| New-entity detection | Can use the module's normal strategy if not implementing `Persistable`. | Must provide an `isNew` implementation matching the lifecycle. |
| Immutable model | Fewer setter demands on the API; still verify module support for updating metadata. | Setter contract fits mutable models more naturally. |
| Shared code needing one audit type | Can build a custom abstraction if needed. | Built-in `Auditable` type available for generic code. |
| Field naming | Role comes from the annotation. | Role comes from getter/setter implementation; storage still needs proper mapping. |

### 9.1. When annotations are the convenient choice

Use annotations when the entity needs only a few audit fields, when you want to keep the domain API lean, or when you do not want adding auditing to bring along the responsibility of implementing `Persistable`.

For example, a lookup table that only needs `createdDate` and `lastModifiedDate` can declare those two date/time annotations. There is no need to implement empty actor setters just to satisfy an interface with more capabilities than currently required.

### 9.2. When the interface is useful

Use `Auditable` when the application intentionally chooses a complete mutable contract, wants entities to share the same audit API, and already has a clearly designed `isNew` strategy.

For example, an internal utility might accept `Auditable<?, ?, ?>` to read audit state without knowing each entity's field names. However, if you only need a read-only view for the application, you can also define your own domain interface instead of pulling the full set of setters and `Persistable` into every model.

### 9.3. No need to stack both approaches "just to be safe"

Two ways of describing the same metadata role do not need to be attached to the same model simultaneously as a condition for enabling auditing. Implementing the interface while also placing annotations on different fields can obscure the design and create the false assumption that all metadata sources will merge automatically.

Pick one primary expression per model, keep the implementation consistent, and verify behavior through real infrastructure.

## 10. AbstractAuditable is not a shared base class for all stores

Spring Data JPA includes the convenience class `org.springframework.data.jpa.domain.AbstractAuditable`, saving you from writing part of the implementation. It is a JPA-module class carrying JPA mapping metadata and superclass structure. [JPA API AbstractAuditable](https://docs.spring.io/spring-data/jpa/reference/api/java/org/springframework/data/jpa/domain/AbstractAuditable.html)

Do not mistake the existence of the Commons interface for a guarantee that every similarly named convenience base class suits JDBC, MongoDB, or other stores.

Extending a base class also consumes the class's single inheritance slot and pulls ID, temporal, or mapping decisions into the domain. If you do not need all of those decisions, annotations or a custom interface implementation may be easier to control.

The JPA documentation also notes that the auditing base class increases coupling to Spring Data and generally prefers the annotation approach as less intrusive. When using JPA, you still must configure the auditing listener and module configuration rather than copying this lesson's JDBC configuration verbatim. [Spring Data JPA: Auditing](https://docs.spring.io/spring-data/jpa/reference/auditing.html)

## 11. Switching from annotations to the interface is a design change

You can keep the same audit columns when changing how metadata is declared, but do not treat it as a mere syntax swap. Check:

1. Do the interface's `U` and `T` accurately represent the current data types?
2. Do audit getters changing from direct values to `Optional` affect callers?
3. Do the interface setters actually update the right persistent fields?
4. Does `isNew` preserve the right new/existing decision for current IDs?
5. Does the mapper still use the right fields or accessors after the contract change?
6. Are the auditor and time configurations still picked up?
7. Do legacy records with `null` audit fields load and update properly?

Switching back from the interface to annotations also requires re-evaluating the new-entity detection strategy because the entity may no longer implement `Persistable`. Do not simply delete the methods and let the repository silently change behavior without testing.

For external APIs, use proper request/response DTOs so changing `Optional` or audit setters in the domain does not accidentally break the HTTP contract.

## 12. Verify by behavior, not only by declaration style

Two models with identical audit requirements should meet equivalent expectations:

| Case | What to verify |
| --- | --- |
| Saving a new entity | Creation metadata is populated; modification metadata follows `modifyOnCreate`. |
| Reading the entity back | Actor and timestamp are restored accurately from storage. |
| Modifying an existing entity | Creation metadata stays intact; modification metadata reflects current sources. |
| Saving the same entity a second time | Not treated as an insert due to a faulty `isNew`. |
| No auditor available | Behavior aligns with nullable policy, system actor, or app rules. |
| Legacy data missing audit | Missing metadata is not confused with an entity that never existed. |
| Custom SQL or write operation | Confirmed whether it goes through auditing or needs explicit handling on that path. |
| Multiple auditor sources in context | The configured bean is selected properly. |

For deterministic time testing, you can supply a fixed `Clock` to `DateTimeProvider` in the test environment:

```java
Instant expectedTime = Instant.parse("2026-11-25T02:00:00Z");
Clock fixedClock = Clock.fixed(expectedTime, java.time.ZoneOffset.UTC);
DateTimeProvider fixedTimeProvider =
        () -> Optional.of(Instant.now(fixedClock));
```

This code illustrates a time source. Integration tests must also wire this provider into the auditing infrastructure, use a compatible schema, and compare at the actual timestamp precision of the database.

Calling `setCreatedDate()` directly and checking the getter only proves the setter stores the value. It does not prove the repository triggers auditing or that the mapper writes metadata to storage. Reading back through the persistence path is an important verification step.

## 13. Keeping within the scope of Commons abstractions

| Related abstraction | What to watch |
| --- | --- |
| CRUD repository | New/existing state and save path determine whether auditing is applied properly. |
| Derived query | Reading data or returning a projection does not imply updating modification metadata. |
| Pagination and sorting | Sorting by `lastModifiedDate` requires the field to be stored and the query to be supported by the module. |
| Projection | Expose only metadata appropriate for the response; do not turn projections into an auditor decision source. |
| Query by Example | Explicitly choose which audit fields participate in the probe if the store supports it; avoid accidentally filtering on unintended metadata. |
| Repository fragment | Direct write paths must separately verify conversion, lifecycle, and audit metadata. |
| Reactive repository | Choose reactive auditing infrastructure and matching module configuration; do not assume synchronous `ThreadLocal` always fits. |

Having a model implement `Auditable` does not expand a store's capabilities. It provides a metadata contract for supporting infrastructure; every concrete access path and configuration must still be verified.

## 14. Common mistakes and how to locate them

| Symptom | Where to look |
| --- | --- |
| Annotations present but all fields remain `null` | Is auditing enabled for the right module, and does the save path traverse infrastructure? |
| Implements `Auditable` but metadata is not retained | Do setters update the actual persistent fields? |
| Timestamps present but actor missing | Auditor type, `getCurrentAuditor` source, and `Optional.empty` policy. |
| Edits recorded as new creations | `isNew` implementation and ID strategy. |
| Entity with a new UUID treated as existing | Do not rely on `id == null` as the default rule for pre-assigned IDs. |
| Generic `T` fails to compile with `Date` or `Long` | `Auditable` requires `T extends TemporalAccessor`. |
| Persisting `Optional`-typed fields causes confusing mapping | Distinguish `Optional` getters from persistent field types. |
| Creation metadata overwritten from request | Control DTOs and which fields are updated from inputs. |
| Using `AbstractAuditable` in another module causes mapping mismatches | Check the package and JPA assumptions of the base class. |
| Switching declaration style changes caller or repository behavior | Review `Optional`, setters, `Persistable`, and `isNew` as a contract change. |

Choose annotations when you need flexible metadata declaration with minimal demands on the entity's API. Choose `Auditable` when you want a full mutable contract and actively manage the accompanying responsibilities, especially `Persistable`. Whichever you choose, the actor source, time source, and module-supported persistence flow are what make audit metadata meaningful in real data.
