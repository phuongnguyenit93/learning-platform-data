# Enabling Auditing with Each Store's Own Mechanism

## Goal and scope

In Spring Data Commons, auditing is the mechanism that automatically assigns metadata such as creation time, modification time, and the actor performing changes. Commons supplies the annotations, actor-resolution contracts, and metadata-processing infrastructure. Wiring that infrastructure into the write lifecycle is the responsibility of each storage module, such as Spring Data JPA, MongoDB, JDBC, or R2DBC.

Therefore, adding `@CreatedDate` to a property is not enough for that property to receive a value automatically. The application must enable auditing for the exact store and traverse a write path that runs the corresponding listener or callback. There is no single generic `@EnableAuditing` annotation in Commons that enables auditing across all data store types at once.

This lesson focuses on three practical questions:

- Which store performs the write operation, and which auditing configuration does it require?
- Which listener or callback turns Commons metadata into values on the object?
- How do you verify that the application's actual write path goes through that mechanism?

The examples use Java configuration. JPA examples use the `jakarta.persistence` namespace; projects on generations using `javax.persistence` must use imports matching their dependency generation.

## 1. Distinguishing shared contracts from store integration points

The four common auditing annotations live in the `org.springframework.data.annotation` package:

| Annotation | Meaning |
|---|---|
| `@CreatedDate` | Timestamp when the object is recognized as new and created |
| `@LastModifiedDate` | Timestamp when the object is processed as a modifying write |
| `@CreatedBy` | Identity of the actor that created the data |
| `@LastModifiedBy` | Identity of the actor that performed the modification |

Related components carry distinct responsibilities:

| Component | Responsibility |
|---|---|
| `AuditorAware<T>` | Supplies the current actor for synchronous flows |
| `ReactiveAuditorAware<T>` | Supplies the current actor as a publisher for reactive flows |
| `DateTimeProvider` | Supplies timestamps for auditing when customization is needed |
| Commons auditing infrastructure | Recognizes metadata and decides which creation/modification fields to populate |
| Store's Spring Data module | Registers listeners/callbacks and connects them to mapping and the write lifecycle |

The processing flow can be pictured as follows:

```text
Application requests a write through an auditing-supported API
    -> store invokes listener or callback
    -> infrastructure determines whether object is new or existing
    -> retrieves timestamp and, if configured, current actor
    -> assigns appropriate auditing fields
    -> store continues converting, persisting, or updating data
```

Exact invocation timing differs across stores. Do not interpret this diagram as a fixed JPA event order that applies unchanged to MongoDB or R2DBC.

Auditing metadata also differs from a history log. A row with `updatedAt` and `updatedBy` stores only information from the most recent write. It does not automatically preserve old values, edit reasons, or all prior versions.

## 2. Choosing configuration by store and execution model

| Module/write path | Enablement annotation | Integration point to understand |
|---|---|---|
| Spring Data JPA | `@EnableJpaAuditing` | `AuditingEntityListener` attached to JPA entity lifecycle |
| Synchronous Spring Data MongoDB | `@EnableMongoAuditing` | Auditing callback in MongoDB mapping infrastructure |
| Reactive Spring Data MongoDB | `@EnableReactiveMongoAuditing` | Reactive callback and `ReactiveAuditorAware` |
| Spring Data JDBC | `@EnableJdbcAuditing` | Callback during JDBC aggregate saving |
| Spring Data R2DBC | `@EnableR2dbcAuditing` | Reactive callback during R2DBC mapping/writing |

These annotations belong to their respective store modules. Adding Spring Data Commons as a standalone dependency does not provide all of those configurations.

Distinguish the store abstraction from the database engine. Working against the same relational database, a JPA application and an R2DBC application have different integration points. Do not use `@EnableJpaAuditing` for an R2DBC repository simply because both access PostgreSQL.

For stores beyond the examples in this lesson, verify auditing capabilities and enablement mechanisms in that specific module. Just because a module provides `Repository` or recognizes some Commons annotations does not prove it supports every auditing feature identically.

## 3. Preparing an actor source for synchronous flows

If you only need dates and times, an application can declare only `@CreatedDate` and `@LastModifiedDate` without supplying `AuditorAware`. When creator/modifier fields are present, the value type returned by the auditor provider must match the property type.

The example below reads the username from Spring Security. The snippet assumes the project already has Spring Security and an appropriate authentication setup.

```java
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

@Configuration
public class ImperativeAuditorConfiguration {

    @Bean
    AuditorAware<String> currentAuditor() {
        return () -> Optional
                .ofNullable(SecurityContextHolder.getContext().getAuthentication())
                .filter(Authentication::isAuthenticated)
                .filter(authentication ->
                        !(authentication instanceof AnonymousAuthenticationToken))
                .map(Authentication::getName);
    }
}
```

The bean name in this example is `currentAuditor`. Subsequent synchronous configurations reference this bean explicitly to prevent misselection when multiple auditor sources exist.

Several business-level decisions must be made:

- If you need an immutable user ID, extract that ID from the principal rather than defaulting to a mutable login name.
- If background jobs run without a logged-in user, explicitly define the system actor and how it is propagated into the job context.
- If `Optional.empty()` is a valid outcome, actor fields may remain unpopulated on that pass. Account for `NOT NULL` constraints if present.
- Never use client-supplied `createdBy` or `updatedBy` values as an authoritative identity source.

`isAuthenticated()` alone does not exclude every Spring Security anonymous case. The example explicitly filters out `AnonymousAuthenticationToken` to express this policy.

The auditor source does not perform authorization. The application must still check permissions before accepting a write operation.

## 4. Spring Data JPA: enabling infrastructure and attaching the entity listener

### 4.1. Enablement configuration

The project must include the Spring Data JPA module, a JPA provider, and supporting dependencies for its version stack. For JPA auditing configuration, ensure `spring-aspects` is on the classpath as required by Spring Data JPA integration.

Auditing configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaAuditing;

@Configuration
@EnableJpaAuditing(auditorAwareRef = "currentAuditor")
public class JpaAuditingConfiguration {
}
```

This configuration must be loaded by Spring—for instance, placed inside the application's component-scan base packages or imported explicitly into the application context.

The presence of Spring Boot or a `JpaRepository` bean does not substitute for deliberately enabling auditing.

### 4.2. Attaching the listener to the entity

```java
import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

@Entity
@Table(name = "purchase_order")
@EntityListeners(AuditingEntityListener.class)
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    private String customerName;

    @CreatedDate
    @Column(updatable = false)
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    @CreatedBy
    @Column(updatable = false)
    private String createdBy;

    @LastModifiedBy
    private String updatedBy;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(String customerName) {
        this.customerName = customerName;
    }

    public void renameCustomer(String customerName) {
        this.customerName = customerName;
    }
}
```

In this example:

- `@EnableJpaAuditing` registers the auditing handler infrastructure.
- `@EntityListeners(AuditingEntityListener.class)` connects the entity to that infrastructure.
- Commons annotations describe which fields to populate.
- `@Column(updatable = false)` restricts inclusion of creation fields in JPA-generated SQL updates; it is not a database-level access permission.

You can place metadata and the listener on a `@MappedSuperclass` to share across entities, or register the listener via appropriate JPA configuration. Pick one consistent organization style and avoid unnecessary duplicate registrations.

### 4.3. Recognizing when it runs

In JPA, auditing hooks into lifecycle callbacks such as persist and update. When callbacks execute depends on the persistence context lifecycle and flushing.

Consequently:

- Mutating a managed entity may be written on flush via dirty checking, even without calling `save()` again.
- When saving a detached entity, the return value of `save()` may be a different managed instance than the argument passed in. Always use the returned instance.
- A plain read is not a data-modification event.
- An operation that generates no actual update should not automatically be assumed to change `updatedAt`.
- `@LastModifiedDate` does not represent the transaction commit timestamp.

JPQL bulk updates, native SQL, or modifications from another application bypass per-entity listeners. For example, direct updates via `@Modifying @Query` are not guaranteed to populate auditing fields automatically as updates through the JPA entity lifecycle do.

If business rules require metadata on bulk-update paths, handle metadata assignment inside that write path or apply a separate database mechanism, while clarifying which side owns each field.

## 5. Spring Data MongoDB: auditing via mapping callbacks

### 5.1. Synchronous configuration

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.config.EnableMongoAuditing;

@Configuration
@EnableMongoAuditing(auditorAwareRef = "currentAuditor")
public class MongoAuditingConfiguration {
}
```

Do not attach JPA's `AuditingEntityListener` to a MongoDB document. MongoDB uses the callback mechanism of Spring Data MongoDB infrastructure.

Illustrative document:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("purchase_orders")
public class PurchaseOrderDocument {

    @Id
    private String id;

    private String customerName;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String updatedBy;

    public PurchaseOrderDocument(String customerName) {
        this.customerName = customerName;
    }
}
```

Auditing fields still use Commons annotations. `@Document` and ID mapping belong to the MongoDB module.

When writing documents through mapping APIs with auditing callbacks, metadata is assigned while processing the object before data is written to the store.

Do not infer that every MongoDB update traverses the exact same path. A conditional update sending `$set` for a few fields may not materialize the document and will not invoke auditing callbacks on the object the way `save(document)` does.

### 5.2. Reactive configuration

If the write path uses `ReactiveMongoRepository` or matching reactive infrastructure, use the reactive configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.mongodb.config.EnableReactiveMongoAuditing;

@Configuration
@EnableReactiveMongoAuditing(
        auditorAwareRef = "reactiveCurrentAuditor"
)
public class ReactiveMongoAuditingConfiguration {
}
```

This configures the reactive write path. It does not replace the synchronous configuration if the application also has a separate synchronous MongoDB write path.

A reactive auditor bean can resolve identity from Spring Security's Reactor Context:

```java
import reactor.core.publisher.Mono;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

@Configuration
public class ReactiveAuditorConfiguration {

    @Bean
    ReactiveAuditorAware<String> reactiveCurrentAuditor() {
        return () -> ReactiveSecurityContextHolder.getContext()
                .flatMap(context ->
                        Mono.justOrEmpty(context.getAuthentication()))
                .filter(Authentication::isAuthenticated)
                .filter(authentication ->
                        !(authentication instanceof AnonymousAuthenticationToken))
                .map(Authentication::getName);
    }
}
```

A reactive sequence can switch threads during execution. An identity source tied to the current thread does not automatically serve as the right identity source for the Reactor Context.

Do not call `block()` to convert a reactive auditor into a synchronous one. Use the contract suited to the execution path and propagate authentication context properly.

## 6. Spring Data JDBC: auditing when saving aggregates

Enable via JDBC's annotation:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jdbc.repository.config.EnableJdbcAuditing;

@Configuration
@EnableJdbcAuditing(auditorAwareRef = "currentAuditor")
public class JdbcAuditingConfiguration {
}
```

Illustrative aggregate root:

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.relational.core.mapping.Table;

@Table("purchase_order")
public class PurchaseOrderRow {

    @Id
    private Long id;

    @Version
    private Long version;

    private String customerName;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant updatedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String updatedBy;

    public PurchaseOrderRow(String customerName) {
        this.customerName = customerName;
    }
}
```

The schema must contain columns matching the mapping, such as `created_at`, `updated_at`, `created_by`, and `updated_by` when using the corresponding default naming convention. Enabling auditing does not automatically add missing columns to the database.

Unlike JPA, JDBC has no persistence context tracking changes via dirty checking. Mutating an object in memory must be paired with an appropriate save operation to trigger the write path and callbacks.

Place aggregate metadata on the aggregate root. If child entities require separate auditing, verify mapping and callbacks for that model; do not assume every nested object receives the exact same lifecycle callbacks.

`@Version` in the example serves optimistic locking and also affects new-entity detection under Spring Data rules. It is not a mandatory annotation for enabling auditing.

Using `JdbcTemplate` to execute SQL directly or running a custom SQL update statement does not automatically traverse aggregate-save auditing callbacks.

## 7. Spring Data R2DBC: reactive callbacks for relational data

R2DBC configuration uses the reactive annotation and reactive auditor source:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.r2dbc.config.EnableR2dbcAuditing;

@Configuration
@EnableR2dbcAuditing(
        auditorAwareRef = "reactiveCurrentAuditor"
)
public class R2dbcAuditingConfiguration {
}
```

You can use a property model similar to `PurchaseOrderRow` with compatible relational mapping annotations. The JDBC and R2DBC examples here are independent implementation choices; they do not require both to be enabled in the same application.

With a reactive repository, the call:

```java
Mono<PurchaseOrderRow> result =
        repository.save(new PurchaseOrderRow("Nguyen An"));
```

only constructs a publisher for the save operation. Execution of the write path and associated callbacks occurs when the publisher is subscribed to. In a WebFlux application, services typically return the publisher to the controller so the framework manages subscription rather than calling `subscribe()` inside the service.

If the publisher is discarded, there is no reason to expect metadata was written to the database. If the sequence re-executes due to retries or another subscription, re-evaluate how that write path affects timestamps and update counts.

Commands using `DatabaseClient` to execute SQL directly do not automatically receive entity auditing callbacks. With template APIs, distinguish entity-processing insert/save operations from conditional updates; do not treat every template method as carrying the same auditing guarantee.

## 8. New vs. existing objects determine which metadata is assigned

Auditing needs to know whether an object is considered new. Detection involves store metadata, ID, version, and, where applied, the `Persistable.isNew()` contract.

Keep in mind that "has an ID" does not always mean "already persisted." For instance, the application may assign a UUID before insertion. If ID-only detection misclassifies newness, the application may find modification fields populated while creation fields remain missing.

Situations to review:

| Situation | What to verify |
|---|---|
| Store generates ID on creation | Does the new object have compatible ID/version state prior to writing? |
| Application pre-assigns ID | Does the store rely on ID, version, or another mechanism to detect newness? |
| Entity implements `Persistable` | Does `isNew()` reflect accurate state at each save point? |
| Importing pre-existing data | Is the import inserting new records or updating; should original metadata be kept or newly created? |
| Using JPA `merge` | Which object is managed and which callbacks actually execute? |

Do not implement `isNew()` to always return `true` just to force `createdAt` to be populated. That can distort insert/update selection and break data persistence behavior.

For JPA, also distinguish the repository's `persist`/`merge` decision from the lifecycle callbacks actually emitted by the provider. Do not carry one store's rules verbatim to another.

## 9. Customizing timestamps and creation behavior

### 9.1. Supplying time via `DateTimeProvider`

Using `Instant` represents a point in time without coupling directly to a display timezone. Formatting in the user's timezone can be handled at the presentation layer.

When you need explicit control over the time source, you can declare:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;

@Configuration
public class AuditingTimeConfiguration {

    @Bean
    Clock auditingClock() {
        return Clock.systemUTC();
    }

    @Bean
    DateTimeProvider auditingDateTimeProvider(Clock auditingClock) {
        return () -> Optional.of(Instant.now(auditingClock));
    }
}
```

Then reference the bean on the store's enablement annotation, for example with JPA:

```java
@EnableJpaAuditing(
        auditorAwareRef = "currentAuditor",
        dateTimeProviderRef = "auditingDateTimeProvider"
)
```

This adjusts the existing JPA configuration; it is not an instruction to create a second `@EnableJpaAuditing` configuration.

In tests, you can supply `Clock.fixed(...)` to control time instead of waiting for real wall-clock intervals. If you want to verify `updatedAt` changes between two saves, the time source must supply two distinct instants for the scenario.

Even in reactive configurations, `DateTimeProvider` remains a synchronous time-providing contract. Reading a local clock does not require calling a remote service or blocking a reactive thread.

### 9.2. Options related to creation and modification

Enablement annotations in the illustrated stores provide options such as `setDates` and `modifyOnCreate`. Understand their semantics before changing defaults:

- `setDates`: allows auditing infrastructure to assign timestamps automatically.
- `modifyOnCreate`: determines whether modification metadata is also assigned right on creation.

Under typical defaults, a newly created object may have both `createdAt` and `updatedAt`. That does not prove it underwent a business edit after creation.

If business requirements dictate that modification fields appear only from the next update onward, configure accordingly, for instance:

```java
@EnableMongoAuditing(
        auditorAwareRef = "currentAuditor",
        modifyOnCreate = false
)
```

This choice also affects how modifier fields are interpreted, not only timestamp fields. Schemas, DTOs, and tests must align with the chosen policy.

Application-sourced auditing time may differ from database time. If a database trigger or default also writes the same column, decide which mechanism is authoritative and how the final value is read back.

## 10. Applications with multiple stores or multiple auditor types

An application might use JPA for transactions and MongoDB for documents. Each module needs its own auditing configuration, along with clearly organized repository and mapping boundaries.

Two synchronous paths can share a single `AuditorAware<String>` bean if the identity policy is identical. That does not remove the requirement to enable auditing separately for JPA and MongoDB.

If the application has both synchronous and reactive flows, represent both contracts explicitly:

```text
currentAuditor
    -> AuditorAware<String>
    -> synchronous path auditing configuration

reactiveCurrentAuditor
    -> ReactiveAuditorAware<String>
    -> reactive path auditing configuration
```

When multiple beans of the same type exist, use `auditorAwareRef` to pick the intended bean by name. Do not rely on bean registration order to decide the identity source.

Moreover, an entity from one store does not automatically become an entity of another store merely by sharing the same auditing fields. Mappings, ID types, ID generation, and lifecycles remain store-specific.

## 11. Verifying through the application's real write path

Inspecting via reflection alone to see `@CreatedDate` does not prove auditing works. You must go through the repository or write API the application actually uses and read the result back.

A useful verification scenario:

1. Create a new object under actor A with time source T1.
2. Write using the expected repository or template.
3. Complete the write; with JPA, flush as needed to ensure lifecycle callbacks ran.
4. Read the data back from the store, avoiding reliance solely on objects held in memory or the persistence context.
5. Modify a business property under actor B with time source T2.
6. Save and read back; verify creation metadata is preserved and modification metadata reflects the new write.

Scenarios to cover according to actual configuration:

| Scenario | What to observe |
|---|---|
| New creation | Creation fields populated; modification fields obey `modifyOnCreate` |
| Business data update | Creation fields preserved; modification fields reflect right actor/time |
| Timestamps only | No auditor required yet timestamps are still assigned |
| No logged-in user | Behavior matches empty policy or system actor |
| Entity with pre-assigned ID | New object is not misclassified |
| Unsubscribed reactive publisher | No write occurred in the store to read back |
| Updates via SQL, JPQL bulk, or conditional updates | Behavior matches the dedicated mechanism designed for that path |

Where optimistic locking or transaction rollbacks occur, verify the durably committed state. Metadata on an object after a callback does not prove the transaction committed.

## 12. Diagnosing when annotations are present yet metadata stays empty

| Symptom | First check | How to address |
|---|---|---|
| All auditing fields stay empty | Is the right store's configuration loaded? | Enable the right annotation and include the configuration in the context |
| Only JPA lacks metadata | Does the entity have the listener and supporting infrastructure? | Check `AuditingEntityListener`, classpath, and write lifecycle |
| Dates populated, but actor missing | Does the auditor return a value with the right type and context? | Check principal, selected bean, and anonymous policy |
| Reactive lacks actor | Are reactive contract and Reactor Context in use? | Use `ReactiveAuditorAware` and inspect context at execution time |
| `createdAt` missing when creating with self-assigned ID | Is new state misdetected? | Check ID/version/`Persistable` per store |
| `updatedAt` unchanged after bulk command | Does the write path bypass entity callbacks? | Assign metadata in the specialized write path per policy |
| Values present on object, missing in database | Are column/field mappings and transactions right? | Check schema, conversions, flush, and commit outcome |
| New entity already has `updatedAt` | What is `modifyOnCreate` set to? | Reconcile expectations with active configuration |
| Wrong auditor bean selected | Are there multiple beans or a mismatched reference name? | Specify `auditorAwareRef` explicitly |
| Calling reactive repository stores no data | Was the publisher subscribed to and completed? | Inspect returned sequence and where the framework executes it |

Do not solve every bug by manually assigning timestamps in the service layer. First identify whether the fault lies in configuration, lifecycle, mapping, actor source, or a write path that bypassed auditing. If you intentionally manage metadata manually on a special write path, document and test that policy explicitly.

## 13. Practical application exercise

Pick one store used in your project and complete the following:

1. Create an order object with two timestamp fields and two actor fields.
2. Enable auditing using that store's own annotation; if using JPA, attach the entity listener.
3. Configure an actor source matching the execution model using a stable user identifier.
4. Create an order as user A, then edit a business property as user B.
5. Read the data back and explain all four metadata fields.
6. Try a direct update path that bypasses the entity lifecycle, then define the metadata policy needed for that path.
7. If running background tasks or reactive flows, repeat the scenario within that exact execution context.

The goal is to trace the chain clearly: **Commons annotations describe metadata → store configuration registers infrastructure → listener/callback participates in the write path → metadata is persisted and read back.** Choosing the right store-specific mechanism is what makes Spring Data's shared abstractions work reliably in a concrete application.
