# @CreatedBy, @LastModifiedBy, @CreatedDate and @LastModifiedDate

## 1. Auditing records creation and modification metadata

In the **Auditing** chapter of **SPRING_DATA_COMMONS**, these four annotations describe two groups of metadata: who performed an operation and when the operation was processed by the auditing infrastructure.

A note is created by user A, then updated by user B. An application typically needs to preserve the original creator and creation timestamp, while updating the most recent modifier and modification timestamp.

```text
Create:    user A, timestamp t0
Update:    user B, timestamp t1

Metadata after update:
  createdBy        = A
  createdDate      = t0
  lastModifiedBy   = B
  lastModifiedDate = t1
```

This is the contract achieved when auditing is enabled, data sources are properly configured, and the operation goes through a pipeline supported by the module. Simply adding annotations to fields does not give every write path this behavior automatically.

This lesson explains the meaning of each annotation, how to configure auditor and time sources, creation/update behavior, and common misconceptions around new entities, input data, transactions, and change history.

## 2. What roles do the four annotations play?

The annotations reside in the shared package:

```java
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
```

| Annotation | Question answered | Typical value |
| --- | --- | --- |
| `@CreatedBy` | Who is recorded as the entity's creator? | User ID, service ID, or application-specific auditor type |
| `@LastModifiedBy` | Who is recorded on the most recent modification? | Current auditor at the auditing point |
| `@CreatedDate` | When was creation recorded by auditing? | A supported temporal value, such as `Instant` |
| `@LastModifiedDate` | When was the most recent modification recorded by auditing? | Timestamp value of the corresponding auditing pass |

Field names do not have to match the annotation names. For example, `createdAt` can still be annotated with `@CreatedDate`. What matters is the annotation metadata, the property type, and how the module maps it to the store.

The examples in this lesson use `createdDate` and `lastModifiedDate` so they align directly with the annotation names.

### 2.1. Two independent data sources

The `...By` fields pull data from the auditor provider mechanism. The `...Date` fields pull data from the time provider mechanism.

```text
AuditorAware<T> or ReactiveAuditorAware<T>
    -> createdBy / lastModifiedBy

DateTimeProvider
    -> createdDate / lastModifiedDate
```

Having no auditor does not imply having no timestamps. Conversely, having a user in the security context does not automatically cause auditing to fill timestamps if auditing is not enabled or the time configuration supplies no value.

If an entity only needs creation/modification timestamps, you do not have to add the two user fields or an unnecessary auditor provider.

### 2.2. `By` is an actor identifier defined by application design

An auditor can be an interactive user, an integration service, or a system job. For example:

```text
user:1042
service:catalog-import
system:nightly-reconciliation
```

This is an example convention, not required Spring Data syntax. Choose a stable, lookup-friendly representation that fits the account lifecycle.

A display name can change, while an object containing the entire login session usually carries more data than metadata needs. Define the auditor type you want to store clearly before writing the provider.

## 3. Entity example with all four fields

The following example uses **Spring Data MongoDB** mapping for concrete context. The four auditing annotations still come from Commons.

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("notes")
public class Note {

    @Id
    private String id;

    private String title;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String lastModifiedBy;

    @CreatedDate
    private Instant createdDate;

    @LastModifiedDate
    private Instant lastModifiedDate;

    public Note() {
    }

    public Note(String title) {
        this.title = title;
    }

    public String getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public String getCreatedBy() {
        return createdBy;
    }

    public String getLastModifiedBy() {
        return lastModifiedBy;
    }

    public Instant getCreatedDate() {
        return createdDate;
    }

    public Instant getLastModifiedDate() {
        return lastModifiedDate;
    }
}
```

The example uses field access and exposes no public setters for audit fields. Compatible mapping/auditing infrastructure can still write those fields according to the module's access mechanism.

Omitting setters is a Java API choice, not a data-protection constraint across every layer. Request mappers, custom code, or direct store operations must still be designed within proper boundaries.

For immutable entities, you must verify the module's ability to construct replacement instances and access properties. Do not assume a mutable example can be copied as-is to every record or constructor-based model without adjustments.

## 4. Configuring a synchronous auditing example with clear intent

### 4.1. Application actor source

Extract actor resolution into a small contract:

```java
import java.util.Optional;

public interface CurrentActorProvider {

    Optional<String> currentActorId();
}
```

Implementations can obtain the actor from the authentication mechanism or a job context established by the application. It must return an identifier trusted by the application, not simply forward a `createdBy` field sent by the client.

### 4.2. Enabling auditing in MongoDB

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.mongodb.config.EnableMongoAuditing;

@Configuration
@EnableMongoAuditing(
        auditorAwareRef = "currentAuditor",
        dateTimeProviderRef = "auditingDateTimeProvider",
        modifyOnCreate = true
)
class AuditingConfiguration {

    @Bean
    AuditorAware<String> currentAuditor(CurrentActorProvider actors) {
        return () -> actors.currentActorId()
                .filter(actorId -> !actorId.isBlank());
    }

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

The application must supply an implementation of `CurrentActorProvider`, a MongoDB connection, and matching repository/template configuration. These snippets are not a standalone application with complete dependencies and bootstrap setup.

`auditorAwareRef` and `dateTimeProviderRef` explicitly select the beans used by auditing. This helps when the container has multiple providers of the same type or when swapping sources in tests.

### 4.3. Three configuration layers must align

| Layer | What must match |
| --- | --- |
| Entity metadata | Correct annotations and compatible property types |
| Data sources | Auditor provider matches field type; time provider produces convertible values |
| Store integration | Auditing is enabled and the operation path actually runs the corresponding callback/listener |

A valid provider does not compensate for auditing not being enabled. Likewise, valid annotations do not compensate for an operation that uses the driver directly and bypasses auditing infrastructure.

## 5. Behavior on creation and updates

Assume the configuration in this lesson is active, both actor and timestamp have values, and the entity is correctly recognized according to its lifecycle stage.

| Operation | `createdBy` | `createdDate` | `lastModifiedBy` | `lastModifiedDate` |
| --- | --- | --- | --- | --- |
| Created at `t0`, actor A, `modifyOnCreate=true` | A | t0 | A | t0 |
| Modified at `t1`, actor B | Keeps A | Keeps t0 | B | t1 |
| Created with `modifyOnCreate=false` | Creation actor | Creation timestamp | Not populated by auditing via modification branch on create | Same |

The last row describes auditing's assignment behavior; it does not assert the field is guaranteed to be `null` if the application or database already supplied another value.

### 5.1. Why can last-modified be populated immediately on creation?

A new entity already has a current state at the moment of creation. Setting `modifyOnCreate=true` lets auditing also record the most recent modification metadata right during that creation.

If the product needs to distinguish "never modified after creation," consider `modifyOnCreate=false` where the module supports it. In that case, clearly define what `null` means and how the API exposes it.

Do not treat a non-null `lastModifiedDate` as definitive proof that an entity was edited after creation if your configuration populates modification metadata on creation.

### 5.2. Example of a save cycle

Illustrative repository:

```java
import org.springframework.data.repository.CrudRepository;

interface NoteRepository extends CrudRepository<Note, String> {
}
```

Application-layer calls:

```java
Note created = repository.save(new Note("Initial note"));

created.setTitle("Updated note");
Note updated = repository.save(created);
```

Assume the actor context is set to A on the first call and B on the second call. With timestamps `t0` and `t1` respectively, the expected results match the table above.

Use the entity returned by `save` when you need the ID or post-persistence metadata. A module may create or return a different instance, especially with immutable models.

### 5.3. Last-modified does not measure business significance

Auditing populates metadata when the relevant lifecycle point executes. It does not automatically compare every field to decide whether content changed in a "meaningful" business sense.

Some modules/providers only issue an update under certain conditions; another save path may trigger auditing even when business values did not change. Do not infer every store's behavior solely from the method name `save`.

If you need the timestamp of a specific state transition, such as `approvedAt`, model that event or state explicitly instead of substituting `lastModifiedDate`.

## 6. `AuditorAware<T>` and the data type of the two `By` fields

`AuditorAware<T>` provides the current auditor via:

```java
Optional<T> getCurrentAuditor();
```

In the example, `T` is `String`, matching `createdBy` and `lastModifiedBy`.

If the application chooses a different type such as a strongly typed ID or a user object, the field and module mapping must support that representation. Do not assume a security framework principal object can be stored directly in every store.

### 6.1. When the provider returns `Optional.empty()`

An empty auditor means the source supplies no actor for auditing to assign on that pass. This does not automatically mean:

- The operation is rejected.
- The actor defaults to `anonymous` or `system`.
- Existing `By` fields are cleared.
- The two timestamp fields are skipped as well.

In the auditing infrastructure, having no auditor typically skips assigning the corresponding auditor fields. If an actor is mandatory for every write operation, the application must define and enforce that check explicitly.

### 6.2. System tasks need an explicit actor policy

You can choose a stable system actor for an identified job, or reject the operation when the job has not established an actor. That decision belongs to the application's contract.

Do not fall back to a system actor for every missing user if doing so masks context-propagation bugs. A legitimate background job and a request that lost authentication are two different situations that require deliberate handling.

### 6.3. Auditing does not replace authorization checks

Recording `lastModifiedBy = user:1042` describes the actor supplied by the infrastructure. It does not automatically check whether that user is authorized to edit the note.

Authorization must be enforced at the appropriate layer. At the same time, the actor fed into the provider must come from a trusted source for metadata to be meaningful.

## 7. Time source and timestamp type selection

`DateTimeProvider` supplies the current time under the contract:

```java
Optional<TemporalAccessor> getNow();
```

The example in this lesson returns an `Instant` obtained from `Clock`. This makes the time source explicit and easy to fix in tests.

### 7.1. Why choose `Instant` in the example?

`Instant` represents a point on the timeline. It fits well when comparing operations occurring across multiple machines or later formatting times in the reader's time zone.

`LocalDateTime` does not carry an offset or time zone on its own. If you use that type, the application needs an explicit convention for interpretation and conversion, especially when data is shared across deployment regions.

Spring Data auditing supports multiple temporal types via its conversion infrastructure, but the exact set of storable types and final precision depend on the module, driver, and schema. Do not assume every `TemporalAccessor` can be put on a field and saved directly in every store.

### 7.2. Precision may change when stored

For example, MongoDB uses BSON dates with millisecond precision. An `Instant` with nanosecond fractions may not round-trip at that full precision through standard temporal mapping.

Therefore, when verifying values, account for the precision of the store's representation. Do not conclude auditing is broken just because the read-back timestamp differs in sub-precision digits below what the store retains.

For relational databases, column types and precision must also be checked accordingly.

### 7.3. Auditing time is not automatically the commit time

The timestamp is captured when auditing runs in the pipeline. The transaction may commit afterward or roll back.

Nor is it automatically the database server's clock. If the application wants the database to assign timestamps via defaults or triggers, clarify which side owns the value and how the result is read back.

Do not configure two sources to write the same field and rely on incidental ordering between application auditing and a database trigger.

### 7.4. When the time provider returns no value

If `DateTimeProvider` supplies no time, do not assume date fields will be filled by another fallback. Check the configuration and the provider's contract.

A configuration can also disable date assignment through module-supported options. When troubleshooting, inspect both auditing enablement, the time provider configuration, and related flags.

## 8. How is a new entity detected?

The two groups of creation/modification metadata require an accurate lifecycle decision. How the infrastructure decides depends on the module: some modules use new-entity detection metadata, while others rely on provider listeners or persistence phases.

Relevant factors may include ID, version, `Persistable.isNew()` where supported, and the specific persistence mechanism.

### 8.1. Application-assigned IDs can change detection

Suppose the application instantiates a new object and assigns its ID right in the constructor. Do not assume every module still treats it as new simply because the object was just created with `new` in Java.

If metadata identifies it as an existing entity, auditing may take the modification branch. Created metadata will then not be populated as you expected.

Check the module's new-entity detection strategy and design ID/version/`Persistable` according to the contract. Do not work around it by manually reassigning `createdDate` on every save, as doing so can corrupt the true creation timestamp of existing entities.

### 8.2. `@CreatedDate` is not a mechanism to query whether a record exists in the database

The annotation marks metadata; it does not automatically issue an existence query for each entity. Do not treat it as a general solution for upserts, data imports, or merging detached objects.

For data-import flows containing both inserts and updates, explicitly define how they are distinguished and how original creation metadata is preserved.

### 8.3. Version for concurrency is a separate contract

A version field may participate in new-entity detection or optimistic locking depending on the module. However, `lastModifiedDate` does not replace `version`.

Two operations can share a timestamp within storage precision, or application clocks may lack strict ordering. If you need to detect concurrent overwrites, use a concurrency mechanism supported by the store/module.

## 9. Preserving creation metadata when updating from requests

Auditing does not automatically make fields immutable across every style of data write.

A common mistake:

```text
Existing record has createdBy and createdDate
    -> client sends request with only title
    -> application creates a replacement object with the old ID
    -> created metadata on the replacement object is null
    -> modification branch does not automatically restore created metadata
    -> write operation may lose the original creation data
```

The exact outcome depends on how the module writes or merges data. What to avoid is assuming `@CreatedBy` or `@CreatedDate` will automatically query and protect old values in every scenario.

### A clear way to structure updates

1. The request DTO accepts only business fields permitted for editing.
2. Load the existing entity when the update flow must preserve its state.
3. Mutate the business fields according to the contract.
4. Save the entity through the configured auditing path.
5. Verify that creation metadata remains intact and modification metadata is updated.

If you use direct updates or query-based patches, design how audit metadata is preserved or assigned separately, because that path may not run the same entity pipeline.

Auditing fields are also not automatically read-only at the HTTP/JSON layer. DTOs, mappers, and API contracts must enforce appropriate metadata ownership.

## 10. Differences across store modules

The annotations belong to Commons, while auditing enablement and execution timing are module integrations.

| Context | What to check |
| --- | --- |
| Synchronous MongoDB | `@EnableMongoAuditing`, auditor provider, and corresponding mapping callbacks |
| Reactive MongoDB | Reactive auditing mechanism and appropriate `ReactiveAuditorAware` |
| JPA | `@EnableJpaAuditing`, auditing entity listener, and JPA provider configuration/dependencies |
| JDBC/R2DBC | Module-specific auditing enablement and callbacks; distinguish synchronous vs. reactive |
| Other stores | Documentation and auditing API specific to the module/version |

Specifically for JPA, entity listeners such as `AuditingEntityListener` participate in the entity lifecycle. Do not take a MongoDB configuration and expect its auditing enablement annotation to control JPA entities.

### 10.1. Write paths affect whether auditing runs

| Operation path | Question to confirm |
| --- | --- |
| Repository/template entity save | Does it pass through auditing callbacks/listeners? |
| JPA dirty checking and flush | Does the provider trigger the appropriate listener phase? |
| Query-based or bulk update | Does it bypass the normal entity lifecycle? |
| Direct driver | Does it use Spring Data's auditing infrastructure? |
| Import/migration | Under what policy is metadata preserved or newly generated? |

Do not assume every update populates audit fields automatically just because the entity has annotations. Query updates and bulk operations usually require separate evaluation per module.

### 10.2. A shared rule does not mean the same hook

From a business perspective, modules may share the goal of keeping creator and updating modifier. Technically, they may use different listeners, callbacks, and metadata.

When switching stores or changing from synchronous to reactive APIs, re-verify the configuration, actor source, time source, and actual execution paths instead of merely keeping the four fields.

## 11. Reactive auditing and actor sources

In a reactive stack, the actor source may need to be resolved upon subscription and from the pipeline's context. The shared abstraction is:

```java
import org.springframework.data.domain.ReactiveAuditorAware;
```

Example of a bean providing an auditor from the Reactor Context:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.data.domain.ReactiveAuditorAware;

import reactor.core.publisher.Mono;

@Bean
ReactiveAuditorAware<String> reactiveAuditorAware() {
    return () -> Mono.deferContextual(contextView ->
            Mono.justOrEmpty(contextView.<String>getOrEmpty("actorId"))
                    .filter(actorId -> !actorId.isBlank()));
}
```

This is a bean method placed in an appropriate configuration class. The `actorId` key is a convention of the example; the application must populate the authenticated value into the context. Spring Data does not create this key automatically.

In reactive MongoDB, use the matching reactive auditing enablement configuration, such as `@EnableReactiveMongoAuditing`, and select the corresponding auditor bean. This is the approach for reactive pipelines, not a reason to apply both configurations without clarifying which path is used.

An empty auditor publisher does not automatically create a system actor. If an actor is mandatory, establish an explicit error policy.

Do not call `block()` just to extract a reactive actor and feed it into a synchronous `AuditorAware`. Doing so can block threads and defeat context scoping. Likewise, do not assume a request `ThreadLocal` still holds the right actor across thread switches.

## 12. Current auditing vs. change history

The four fields normally live on the current record. Each edit can overwrite the previous last-modified values.

```text
A creates
B modifies
C modifies

Current record typically retains only:
  createdBy = A
  lastModifiedBy = C
```

Information on "which fields B modified" is no longer fully retained in these four fields.

| Requirement | Do the four annotations provide this completely on their own? |
| --- | --- |
| Creator and creation timestamp | Can be provided via configured auditing |
| Most recent modifier and modification timestamp | Can be provided via configured auditing |
| Every historical version of the entity | No |
| Before/after values of individual fields | No |
| Business reason for the change | No |
| Deleter and deletion timestamp | Not expressed by these four annotations alone |
| Tamper protection for metadata outside the application | No |

If you need history, consider a revision mechanism, audit events, or a change log tailored to requirements and store capabilities. If you need soft delete, `deletedBy`/`deletedDate` and their handling path must be designed separately.

Auditing metadata also does not prove a transaction committed. During a rollback, an in-memory object may already have metadata populated while the final database state contains none of those changes.

## 13. Verifying with controllable actor and clock sources

The following scenarios serve as implementation guidance; this lesson does not report results executed against a specific database.

### 13.1. Fixing time for deterministic expectations

In tests, you can use:

```java
Clock fixedClock = Clock.fixed(
        Instant.parse("2026-01-10T03:00:00Z"),
        java.time.ZoneOffset.UTC
);
```

Wire this clock into the `DateTimeProvider` that auditing actually uses. Simply creating a clock in a test while the provider calls another time source will not control timestamps.

When testing a modification, use a different instant rather than waiting with `sleep`. Also verify within the precision the store can persist.

### 13.2. Core behavior matrix

| Scenario | What to verify |
| --- | --- |
| Create with actor A at t0, modify-on-create enabled | All four fields populated correctly |
| Modify with actor B at t1 | Created metadata preserved; modified metadata updated |
| Create with modify-on-create disabled | Modification metadata branch is not auto-assigned on create |
| Timestamp annotations only | Timestamps work without requiring auditor fields |
| Provider has no auditor | Behavior matches policy; no unexpected fallback actor generated |
| Entity with pre-assigned ID | New/existing detection aligns with design |
| Update from DTO | Created metadata is not lost or overwritten by the client |
| Read back after save | Metadata is actually persisted, not only present on the object |
| Direct/bulk updates used by the app | Known whether auditing applies or requires explicit assignment |
| Reactive context switching actors | Actors do not leak across subscriptions |

### 13.3. Integration tests matter more than testing the provider alone

A test showing `AuditorAware` returns the expected string does not confirm:

- Auditing is enabled.
- That provider is selected in the container.
- The entity is recognized accurately across its lifecycle.
- Callbacks/listeners execute.
- Fields are mapped and persisted to the store.

You need at least one scenario going through the exact repository/template/provider used by the application, followed by reading data back to verify.

For JPA, account for flush timing and persistence context lifecycle. For reactive, you must subscribe and await completion signals to verify real operations. These details must follow the module being implemented.

## 14. Common issues and how to isolate them

| Symptom | Root cause to check | How to address |
| --- | --- | --- |
| All four fields remain unpopulated | Auditing not enabled or write path bypasses infrastructure | Verify configuration and persistence pipeline |
| Dates have values but `By` fields are empty | Auditor has no value, wrong bean, or wrong type | Check provider and generic field type |
| `By` fields are right but dates are not populated | Time configuration or date-assignment option mismatch | Check time provider and temporal type |
| Last-modified is set immediately on creation | `modifyOnCreate` is enabled | Reconcile with desired product semantics |
| Created metadata is empty with self-assigned ID | New-entity detection differs from expectations | Check the module's ID/version/isNew strategy |
| Created metadata lost after update | Replacement object did not retain creation data | Adjust DTO/mapping and update approach |
| Wrong actor under reactive execution | Inappropriate context source or mis-scoped reuse | Check subscription and context propagation |
| Bulk update does not change timestamps | Does not run entity lifecycle like `save` | Handle metadata explicitly for that bulk path |
| Timestamp differs in nanoseconds | Store/driver truncates precision | Check storage representation and test assertions |
| Auditing conflicts with custom callback | Two mechanisms mutate the field with unclear ordering | Clarify ownership and valid execution order |
| Need history but only see last modifier | The four fields hold only current metadata state | Design a separate revision/change log |

When troubleshooting, isolate the steps: locating annotation metadata, deciding create vs. update branch, resolving actor/time, executing lifecycle hooks, and persisting data. Do not assume every empty field stems from a wrong annotation.

## 15. Self-check questions

**Must `@CreatedBy` store a user object?**

No. The auditor type is chosen by the application; the example uses `String`. The provider, field, and mapping must be compatible.

**If I only need `@CreatedDate` and `@LastModifiedDate`, is `AuditorAware` required?**

No. The auditor source serves creator/modifier fields; timestamp fields use their own time source.

**Does `Optional.empty()` from the auditor provider automatically reject a save?**

Not as an assumed default behavior. If an actor is mandatory, the application must define rejection explicitly.

**Is having last-modified populated immediately on creation a bug?**

No. That matches configuring modification metadata to be populated on creation. Check `modifyOnCreate` and the intended contract.

**Why doesn't `@CreatedDate` protect old data when the application builds a replacement object missing fields?**

Because the annotation marks a field for auditing; it does not automatically restore every field from the database or enforce immutability across all update patterns.

**Can `lastModifiedDate` be used instead of optimistic locking?**

You should not conflate the two mechanisms. Timestamps have their own precision and clock source; concurrency requires an appropriate version or conditional update contract.

**Can the four annotations store the full history of who changed what?**

No. They normally store creation and most recent modification metadata on the current record; full history requires a separate mechanism.

## 16. Guiding principles

Start with the meaning of the four fields and the data sources your application trusts. Pick a stable auditor type, an explicit time source, and the auditing enablement configuration for the right module.

Then verify the create/update branches, modify-on-create behavior, preservation of created metadata, and any update paths that might bypass the entity lifecycle. For reactive flows or transactions, also verify context scope and when data is actually committed.

A sound integration aligns **annotations, auditor/time sources, lifecycle hooks, and store data representation**. Only when those pieces are verified together does auditing metadata faithfully reflect the application contract you chose.
