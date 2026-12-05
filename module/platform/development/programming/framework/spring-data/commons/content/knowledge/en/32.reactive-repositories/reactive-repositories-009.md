# Composing Reactive Callbacks and Auditing

A reactive save operation often requires multiple steps: normalizing data, identifying the actor, populating creation or modification timestamps, converting the entity to the data store's format, and writing it. When these steps are written as disconnected calls, the application can easily save before obtaining the auditor, skip callback errors, or lose newly constructed instances when handling immutable entities.

In the **Reactive Repositories** section of **Spring Data Commons**, callbacks and auditing should be understood as composable steps inside the persistence operation's publisher. Commons provides metadata, callback contracts, and shared auditing infrastructure; the specific module decides which callbacks exist, at which stage they run, and how they connect to the driver.

This lesson uses **Spring Data R2DBC** as its running example. The principles of composition and auditors apply more broadly, though callback names, parameters, enablement configuration, and integration ordering must follow the actual module in use.

## 1. What Do Callbacks and Auditing Solve?

| Component | Responsibility | Example |
|---|---|---|
| Entity callback | Intervenes at a persistence lifecycle stage | Normalizes a title before converting to stored data |
| Auditing | Populates creator/modifier and timestamp metadata | `createdBy`, `createdAt`, `lastModifiedBy`, `lastModifiedAt` |
| Reactive repository | Represents the operation and result as a publisher | `Mono<Note> save(Note note)` |
| Persistence module | Chooses callback invocation points and handles mapping/I/O | R2DBC converts entities into row data |
| Transaction | Coordinates atomicity over supported resources | Rolls back writes when the execution stream fails |

Auditing may be implemented by a module using an entity callback. Thus, custom callbacks and auditing are not two separate worlds: they can coexist in the same processing chain prior to writing.

Also distinguish entity callbacks from application events or aggregate events. A listener receiving an application event does not inherently have a contract to "return the transformed entity for persistence to continue using". `@DomainEvents` on an aggregate is also not an annotation that enables auditing.

## 2. Reactive Streams Must Preserve Both Data and Error Signals

A simplified model for a save operation:

```mermaid
flowchart TD
    A[Subscriber requests save] --> B[Normalization callback]
    B --> C[Auditing callback]
    C --> D[Post-auditing validation callback if any]
    D --> E[Module mapping and write]
    E --> F[Post-write callback if supported by module]
    F --> G[Emit resulting entity to caller]
```

This is a conceptual diagram. In actual implementations, modules also have conversion stages, pre-write callbacks, or post-read callbacks. Those stages cannot be arbitrarily reordered solely via a sequence number.

Three important requirements:

1. Each callback must return the entity to be used by the next step.
2. If a step requires an asynchronous result, that publisher must participate in the persistence chain.
3. If a step fails, the error must propagate to the save operation's publisher per the desired policy.

For immutable entities, a callback can create a new instance. If the infrastructure or application code continues using the input instance, fields populated on the new instance will be lost.

## 3. Shared Annotations Do Not Replace Module Configuration

Commonly used auditing annotations belong to Spring Data Commons:

```java
@CreatedDate
@CreatedBy
@LastModifiedDate
@LastModifiedBy
```

They identify which properties should be populated. To get actual behavior, you also need:

- Auditing integration in the module for the persistence path being called.
- Auditing configuration enabled appropriately for the reactive API.
- An auditor source if recording the actor is required.
- Data types and mappings compatible with the data store.
- A new/existing entity detection strategy suited to the model.

`AuditorAware<T>` and `ReactiveAuditorAware<T>` are two different contracts. Do not take an imperative provider, call `block()` to adapt a reactive provider, or convert back and forth arbitrarily. Choose the contract supported by the auditing integration in use.

Likewise, callbacks of an imperative API do not automatically run in a reactive API. With R2DBC, callbacks already belong to the reactive model even though interface names may not carry a `Reactive` prefix; do not infer solely from class names.

## 4. Example Model: A Note with Audit Metadata

The following example uses a record to highlight that an entity can be replaced with a new instance. It assumes a Spring Data R2DBC version supporting record mapping and an existing matching schema.

```java
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.relational.core.mapping.Table;

@Table("notes")
public record Note(
        @Id Long id,
        @Version Long version,
        String title,
        @CreatedDate Instant createdAt,
        @CreatedBy String createdBy,
        @LastModifiedDate Instant lastModifiedAt,
        @LastModifiedBy String lastModifiedBy) {

    public static Note draft(String title) {
        return new Note(null, null, title, null, null, null, null);
    }

    public Note withTitle(String newTitle) {
        return new Note(
                id,
                version,
                newTitle,
                createdAt,
                createdBy,
                lastModifiedAt,
                lastModifiedBy);
    }
}
```

The repository uses the reactive CRUD contract:

```java
import org.springframework.data.repository.reactive.ReactiveCrudRepository;

public interface NoteRepository
        extends ReactiveCrudRepository<Note, Long> {
}
```

Columns, temporal types, and ID generation strategies must match the actual schema. The example shows only the domain, repository, and integration components relevant to this lesson, not a complete R2DBC application.

To change the title, `withTitle(...)` preserves the ID, version, and creation information. It does not construct an entity missing metadata from a request containing only the ID and new title.

## 5. Retrieving the Auditor from Reactor Context at Execution Time

### 5.1. Why Not Rely Solely on ThreadLocal?

A reactive pipeline can resume on another thread. A current-user source backed solely by `ThreadLocal` may no longer hold the right value by the time auditing runs.

Moreover, reading the user when constructing the publisher may be too early. The same publisher might be constructed before the appropriate context is attached to the subscription.

`ReactiveAuditorAware<T>` allows returning `Mono<T>`. When the auditor resides in Reactor Context, read it using `deferContextual` so retrieval happens against the subscription's context.

### 5.2. Illustrative Configuration Requiring a Mandatory Auditor

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.data.r2dbc.config.EnableR2dbcAuditing;

import reactor.core.publisher.Mono;

@Configuration
@EnableR2dbcAuditing(auditorAwareRef = "reactiveAuditorAware")
public class AuditConfiguration {

    public static final String AUDITOR_KEY = "application.audit.actor";

    @Bean
    ReactiveAuditorAware<String> reactiveAuditorAware() {
        return () -> Mono.deferContextual(context ->
                Mono.justOrEmpty(context.<String>getOrEmpty(AUDITOR_KEY))
                        .filter(actor -> !actor.isBlank())
                        .switchIfEmpty(Mono.error(
                                new IllegalStateException("Missing valid auditor"))));
    }
}
```

Here, erroring when the auditor is missing is an **application policy in this example**, not a default requirement of Commons. The `ReactiveAuditorAware` contract permits having no auditor via an empty publisher; in that case, do not expect creator/modifier fields to always be populated automatically.

If business rules allow system jobs, attach an explicitly defined system auditor. Do not automatically turn every missing-identity case into `SYSTEM`, as doing so can mask a context-propagation or authentication bug.

In applications using reactive Spring Security, the auditor source can also be built from the reactive security context. Identity must come from a trusted source; an arbitrary header or a `createdBy` field in a request does not automatically become a valid auditor.

### 5.3. Attaching Context to the Chain Containing the Save Operation

Suppose `verifiedActor` has already been authenticated at the application boundary:

```java
import reactor.core.publisher.Mono;

Mono<Note> createNote(String title, String verifiedActor) {
    return repository.save(Note.draft(title))
            .contextWrite(context ->
                    context.put(AuditConfiguration.AUDITOR_KEY, verifiedActor));
}
```

`contextWrite` makes the context available to the upstream portion of the chain in that subscription. Auditing callbacks inside `save` can read that value when executed through this chain.

Verify that the actor is non-null and valid before placing it in context. Reactor Context is not an application-wide shared Map, nor does it automatically pull values from any static variable or `ThreadLocal`.

Boundaries such as manual `subscribe()`, handing off to an out-of-band task, or another library's self-managed callbacks can break the intended context propagation path. Never cache the retrieved auditor on a publisher shared across multiple users: identity data must stay bound to the right subscription and unit of work.

## 6. Writing a Normalization Callback in R2DBC's Reactive Style

With R2DBC, a pre-conversion callback can implement `BeforeConvertCallback<T>` and return `Publisher<T>`. In the example, the method uses the more specific type `Mono<Note>`.

```java
import org.springframework.core.Ordered;
import org.springframework.data.r2dbc.mapping.event.BeforeConvertCallback;
import org.springframework.data.relational.core.sql.SqlIdentifier;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;

@Component
public class NormalizeNoteCallback
        implements BeforeConvertCallback<Note>, Ordered {

    @Override
    public int getOrder() {
        return 50;
    }

    @Override
    public Mono<Note> onBeforeConvert(Note note, SqlIdentifier table) {
        return Mono.defer(() -> {
            if (note.title() == null || note.title().isBlank()) {
                return Mono.error(new IllegalArgumentException(
                        "Title must not be blank"));
            }

            return Mono.just(note.withTitle(note.title().strip()));
        });
    }
}
```

This callback:

- Performs only lightweight in-memory work.
- Returns an instance containing the normalized title.
- Preserves existing ID, version, and auditing metadata.
- Propagates errors through the publisher instead of manually subscribing to a validation task.

`Mono.defer` ensures the logic inside the lambda runs when the callback's publisher is subscribed to. It is not required for every pure transformation, but clarifies execution timing in the example.

Callbacks must be beans discovered by the module's infrastructure or registered in a module-supported way. Merely writing a class that implements the interface without registering it does not guarantee it will be invoked.

## 7. Ordering Callbacks and Auditing

Ordering has two distinct dimensions:

1. **Stage order:** before convert, before save, after save, or after convert.
2. **Order within the same callback type:** which callback runs before which other callback at that stage.

`Ordered` or `@Order` controls relative order within a callback chain; lower values have higher precedence. Ordering numbers cannot make an after-save callback run before a before-convert callback.

In standard R2DBC integration, auditing is attached via `ReactiveAuditingEntityCallback` at the before-convert stage with order `100`. The normalization callback above uses `50` to run before it. This is a detail of R2DBC integration, not a universal number applicable to every Spring Data module.

An intentional sequence might look like:

| Stage | Illustrative Order | Work |
|---|---|---|
| Before convert | 50 | Normalize title without changing new/existing state |
| Before convert | 100 | R2DBC auditing fetches auditor and populates metadata |
| Before convert | 200 | Validate invariants requiring auditing metadata, if registered by the application |
| Mapping and write | Per module lifecycle | Convert data and perform persistence |

If you need to validate that `createdBy` is populated after auditing, the validation callback must come after auditing in the appropriate stage. If it runs beforehand, new data that has not yet received an auditor could be wrongly rejected.

When two callbacks have the same order, do not rely on bean discovery order as a business rule. Set explicit orders whenever the output of one callback is a required input for another.

In particular, a callback running after auditing must not accidentally reconstruct the entity from a few business fields and drop the audit fields. With immutable entities, that drops metadata even though auditing ran properly.

## 8. Auditing Requires Consistent isNew Results

Reactive auditing infrastructure that distinguishes new vs. existing state must pick the creation or modification branch according to the metadata/strategy used by the module. Fetching the auditor asynchronously does not alter the meaning of ID, version, or `Persistable.isNew()`.

In the `Note` example:

```text
Draft:
    id      = null
    version = null

Entity read for editing:
    id      = existing ID
    version = current version
```

Depending on the strategy and module, a nullable version may take precedence in determining newness. Thus, a pre-auditing callback that drops the version or a mapper that reconstructs the entity incorrectly can cause an update to be treated as a creation.

Principles to maintain:

- Do not use `createdAt == null` as the default definition of `isNew`.
- Do not mutate ID/version merely to force the auditing callback into a desired branch.
- If using `Persistable`, manage state properly on creation, on read, and after persistence.
- When updating, preserve creation metadata and version from the existing entity or from a clearly designed update flow.

On the creation branch, auditing can populate both creation and modification information per configuration. On the modification branch, creation information is preserved; auditing does not query old data itself to restore `createdBy` or `createdAt` dropped by a mapper.

Accordingly, update requests should be handled by reading the entity and modifying permitted fields:

```java
Mono<Note> renameNote(Long id, String newTitle, String verifiedActor) {
    return repository.findById(id)
            .switchIfEmpty(Mono.error(
                    new IllegalArgumentException("Note not found")))
            .map(note -> note.withTitle(newTitle))
            .flatMap(repository::save)
            .contextWrite(context ->
                    context.put(AuditConfiguration.AUDITOR_KEY, verifiedActor));
}
```

This is the persistence-handling portion of the example; transaction boundaries and client-supplied version policies must still meet the application's concurrency requirements. `@Version` is not only a new/existing marker, but also supports optimistic locking when supported by the module.

## 9. Reactive Auditor Retrieval Does Not Mean Everything Inside a Callback Is Non-Blocking

A callback can return a `Mono` while still calling a blocking API beforehand:

```java
// Pattern to avoid if loadPolicy is a blocking call.
Policy policy = legacyClient.loadPolicy(note.id());
return Mono.just(applyPolicy(note, policy));
```

The call already ran before `Mono.just` was created. Another mistake is calling `block()` inside a callback to wait for a reactive auditor or another reactive service.

If an asynchronous step is needed, compose its publisher into the callback's publisher:

```java
return policyClient.loadPolicy(note.id())
        .map(policy -> applyPolicy(note, policy));
```

This snippet assumes `policyClient.loadPolicy` genuinely returns an appropriate publisher and `applyPolicy` only transforms data in memory. If the policy does not exist, specify explicitly whether the callback should fail or use a valid default; do not inadvertently let the entire processing step complete empty.

If only a synchronous client exists, a bounded bridge can be used:

```java
return Mono.fromCallable(() -> legacyClient.loadPolicy(note.id()))
        .subscribeOn(reactor.core.scheduler.Schedulers.boundedElastic())
        .map(policy -> applyPolicy(note, policy));
```

A worker thread can still wait on I/O; this isolates the blocking point rather than making the driver or SDK non-blocking. Persistence callbacks are also not ideal places for arbitrary network calls: they can prolong transaction/connection hold times and re-execute when operations are retried.

Prefer preparing needed data in the application service where appropriate, keeping callbacks small, clear, and focused on persistence responsibilities.

## 10. Composition Mistakes to Avoid

### 10.1. Manually Subscribing and Immediately Returning the Entity

The following pseudocode fails to include auditor retrieval in the persistence chain:

```java
// Structurally incorrect: the inner operation has a detached lifecycle.
auditorProvider.getCurrentAuditor()
        .subscribe(actor -> assignAuditorSomewhere(actor));

return Mono.just(note);
```

Saving can proceed before the actor is resolved. Errors in the separate subscription do not automatically become `save` errors, and context/transactions may no longer behave as the author intended.

### 10.2. Discarding the Transformation Step's Publisher

```java
// Pseudocode: calling a method returning a publisher and discarding the result.
normalizeAsynchronously(note);
return Mono.just(note);
```

The publisher may never be subscribed to and thus performs no work. Return it or compose it using `map`/`flatMap` depending on the result type.

### 10.3. Using thenReturn with the Old Instance

```java
// Can lose the new instance returned by normalize.
return normalize(note).thenReturn(note);
```

If `normalize(note)` emits a new `Note`, `thenReturn(note)` discards that result and returns the input instance. The callback must preserve the resulting entity, usually by returning `normalize(note)` or transforming the instance it emits further.

`thenReturn` remains appropriate when the preceding step only performs work that does not alter the result object. The issue is using it when the preceding step is responsible for creating a new entity that must be kept.

### 10.4. Swallowing Auditing Errors

```java
// Can break the policy requiring an auditor.
return resolveAuditorAndApply(note)
        .onErrorReturn(note);
```

If an auditor is required, this fallback turns an identity error into a save missing metadata. Only fall back when business rules have explicit provisions and the fallback result remains valid.

### 10.5. Returning Mono.empty as a "Done Processing" Signal

An entity-transforming callback must supply an entity to the next step. Do not use an empty publisher as a completion marker in place of a valid entity, nor use it as a silent rejection without knowing the module's behavior.

If data is rejected, `Mono.error(...)` usually expresses intent more clearly. If processing succeeds, return the exact instance to be written.

## 11. Auditing Timestamps and Auditor Sources Are Two Separate Parts

`ReactiveAuditorAware<T>` supplies the actor, not creation or modification timestamps. The auditing infrastructure has its own time source, such as Commons' `DateTimeProvider`.

Even when auditing is reactive, the standard `DateTimeProvider` contract still provides time values per its API rather than changing into a `Mono<Instant>`. Reading a local clock is brief work that does not need a network call just to fill in a timestamp.

When controllable time is needed in a design, a `Clock` can be injected into the provider per module configuration. Distinguish between:

- The moment the callback assigns metadata.
- The moment the statement executes.
- The moment the transaction commits.

A `createdAt` value assigned by a callback is not a guarantee that the transaction committed at that exact instant. If database-server time or an immutable audit log is required, design an appropriate mechanism and avoid having two sources overwrite the same field without clear rules.

## 12. Transactions, Errors, and Rollback

When a save operation runs inside an appropriate reactive transaction, an error propagated from a pre-write callback can cause the operation to fail and the transaction to roll back per policy. The erroring publisher must belong to the chain managed by the transaction.

Structural example with `TransactionalOperator`:

```java
import org.springframework.transaction.reactive.TransactionalOperator;

Mono<Note> createInTransaction(
        String title,
        String verifiedActor,
        TransactionalOperator transaction) {

    Mono<Note> save = repository.save(Note.draft(title));

    return transaction.transactional(save)
            .contextWrite(context ->
                    context.put(AuditConfiguration.AUDITOR_KEY, verifiedActor));
}
```

The operator must use a transaction manager and resources compatible with the repository. It does not automatically cover an HTTP client or another imperative repository invoked inside a callback.

Important limitations:

- A post-write callback does not automatically mean post-commit.
- A database rollback does not undo an already-sent email or a succeeded API call.
- With mutable entities, audit fields assigned in memory do not automatically revert to old values after a rollback.
- With immutable entities, an instance holding a timestamp must not be treated as proof of durable persistence.
- Retries can re-run callbacks, re-fetch the auditor, and re-assign timestamps.

Do not place unrepeatable external side effects in a callback merely because it is named "after save". If post-commit work must be reliably recoverable, a durable mechanism such as a store-appropriate outbox is needed; auditing metadata does not replace that work-delivery mechanism.

## 13. Using the Save Result and Identifying Which Write Paths Trigger Callbacks

With the `Note` record, the actual result may contain an ID, version, and metadata different from the draft:

```java
Mono<Note> result = repository.save(Note.draft("  New note  "))
        .contextWrite(context ->
                context.put(AuditConfiguration.AUDITOR_KEY, "user-42"));
```

After the stream is subscribed to and saved successfully, the caller must use the entity emitted by `result`. Do not hold onto the draft and infer callbacks did not run because the draft still has `null` fields.

Besides repositories, some module template APIs also integrate callbacks. However, do not generalize across all write paths:

| Write Path | Question to Determine |
|---|---|
| `repository.save(entity)` | Are module auditing/callbacks properly configured? |
| Custom repository fragment | Does it go through a template or callback-integrated API? |
| Direct update query | Is there an entity instance for auditing to process, or only a statement? |
| Bulk operation | Does the module invoke callbacks per entity on that API? |
| Direct driver or raw SQL | Who is responsible for setting metadata and checking versions? |

For derived queries, projections, pagination, or sorting, shared abstractions help query and present data but do not automatically add auditing to a write path that bypasses the entity lifecycle.

Do not assume a read projection can be saved like a full aggregate. If a projection lacks version or creation information, converting it into an update entity requires explicit rules to avoid losing metadata.

## 14. Diagnosing by Exact Chain Position

| Symptom | Cause to Examine | How to Handle |
|---|---|---|
| Timestamps present but creator empty | Provider returned no auditor or was not selected | Check `ReactiveAuditorAware` configuration and empty policy |
| Provider always reports missing actor | Context is not on the actual subscribed chain | Attach context around the publisher containing persistence; avoid detached subscribes |
| Audit fields sometimes belong to another user | Incorrectly scoped cache or shared state | Keep auditor bound per subscription/unit of work |
| Normalization callback runs but auditing does not | Auditing not enabled or write path bypasses supported mechanism | Check module configuration and API used |
| Validation says `createdBy` missing on new entity | Validation ran before auditing | Adjust ordering within the appropriate stage |
| Audit fields assigned then lost | Later callback created a new instance missing fields | Preserve metadata when copying immutable entities |
| Draft lacks ID or timestamps after save | Observing the input instance | Use the instance emitted by the `save` publisher |
| Event loop slows when callback runs | `block()`, synchronous API, or heavy CPU work | Isolate work and choose an appropriate execution boundary |
| Update treated as creation | Mapper/callback dropped version or broke `isNew` | Preserve state metadata and fix newness strategy |
| Post-save callback sent notification despite rollback | Confusing after-save with after-commit | Separate side effects according to transaction and reliability needs |

When logging for diagnostics, you can observe ID, version, callback name, and whether an auditor is present. You do not need to log auth tokens or full payloads to determine callback order. Observation must also leave the publisher intact; never add a subscribe call just to print a value.

## 15. Self-Check Exercises

### Scenario 1: New Note with Auditor in Context

A draft has null ID/version, a title with leading/trailing spaces, and a valid actor attached to the save chain.

**Analysis:** the normalization callback returns an instance with the stripped title; auditing processes that instance and populates metadata via the creation branch; persistence uses the chain's output. The caller takes the entity from the returned publisher to see the post-save ID/version/auditing fields.

### Scenario 2: No Actor in a Background Job

A background job calls the repository without attaching an actor. It uses the configuration above requiring a mandatory auditor.

**Analysis:** the publisher emits a missing-auditor error instead of silently saving empty metadata. If this is a valid system job, attach a system identity according to designed rules; do not bypass the policy by swallowing all errors.

### Scenario 3: Callback Returns Stale Instance After Auditing

A post-auditing callback copies only ID and title to create a new entity.

**Analysis:** the new instance drops the fields populated by auditing. Copy all fields that must be preserved, or modify only the property belonging to that callback's responsibility.

### Scenario 4: Provider Subscribed Separately

A callback calls `getCurrentAuditor().subscribe(...)` and immediately returns `Mono.just(entity)`.

**Analysis:** there are two execution lifecycles. Persistence does not wait to resolve the actor and does not receive errors along the expected chain. Compose the publisher instead of subscribing manually inside the callback.

### Scenario 5: SQL Update Bypassing the Entity

A custom fragment executes a SQL statement updating the title directly and the application expects `@LastModifiedBy` to change automatically.

**Analysis:** domain annotations are not enough to prove callbacks are invoked. Determine whether that API supports auditing; if it bypasses the entity lifecycle, the update path must enforce metadata/version policies itself or switch to an appropriately integrated API.

When composing reactive callbacks and auditing, preserve **the right entity, the right auditor, the right order, and a single execution chain**. Reactivity enables composing the steps, while metadata accuracy depends on mapping, new/existing detection, context, and the integration points the storage module actually provides.