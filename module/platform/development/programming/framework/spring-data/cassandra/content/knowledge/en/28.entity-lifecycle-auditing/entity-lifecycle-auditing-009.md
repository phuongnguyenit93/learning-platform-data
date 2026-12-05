# @EnableReactiveCassandraAuditing and ReactiveAuditorAware

## Learning Objectives

In a Spring Data Cassandra application, many entities need to record **who created them**, **who modified them last**, **when they were created**, and **when they were last updated**. Repeating assignments like `entity.setModifiedBy(userId)` across every service is both easy to forget and hard to maintain as write paths multiply.

Spring Data provides an **auditing** mechanism built on annotations and entity callbacks. For *reactive* access flows, `@EnableReactiveCassandraAuditing` activates the appropriate auditing support, while `ReactiveAuditorAware<T>` supplies the actor's identity as a `Mono<T>`. That identity can come from the request's security context inside the **Reactor Context**, without relying on servlet `ThreadLocal`s.

This lesson belongs to the **Entity Lifecycle and Auditing** chapter of the `SPRING_DATA_CASSANDRA` module—covering Apache Cassandra access with entity mapping, repositories, `CassandraTemplate`, and CQL, alongside query-driven table design, partition keys, consistency, paging, and distributed performance tuning.

After this lesson, you will be able to:

- Explain auditing metadata and its limits compared to an **audit log / event history**.
- Configure `@EnableReactiveCassandraAuditing` and declare `ReactiveAuditorAware<String>`.
- Use `@CreatedBy`, `@CreatedDate`, `@LastModifiedBy`, and `@LastModifiedDate` on Cassandra entities.
- Extract identity from Spring Security's reactive context and deliberately handle anonymous requests and system jobs.
- Understand how Spring Data distinguishes **new vs. existing entities** and how that impacts created/modified fields.
- Identify which write paths run auditing callbacks and which require populating metadata manually.
- Distinguish application-layer audit dates from Cassandra `WRITETIME(column)` and business event timestamps.
- Design properly for multi-tenancy, retries, LWTs, partial updates, TTLs, and key-based queries.
- Test with Reactor `StepVerifier` and Cassandra integration tests, including missing-actor and multi-writer scenarios.

## 1. What Does Auditing Solve in Spring Data Cassandra?

Suppose a system manages documents. A record has these attributes:

```text
document_id   = 11111111-1111-4111-8111-111111111111
title         = "Onboarding procedure"
status        = "DRAFT"

created_by    = "user-100"
created_at    = 2026-11-25T09:00:00Z
modified_by   = "user-205"
modified_at   = 2026-11-25T10:15:00Z
```

The first group holds **business data**; the second stores entity lifecycle metadata.

| Attribute | Question Supported |
| --- | --- |
| `created_by` | Who did the system record as creating the entity? |
| `created_at` | When was the entity recorded as new per the application's date provider? |
| `modified_by` | Who was recorded on the most recent update through the auditing path? |
| `modified_at` | What is the audit timestamp of the most recent update through auditing? |

Spring Data annotations:

```java
@CreatedBy
@CreatedDate
@LastModifiedBy
@LastModifiedDate
```

populate the corresponding fields during the entity save lifecycle **when operations pass through configured, supported mapping/auditing mechanisms**.

### Auditing Is Not an Immutable History

If an entity is updated three times:

```text
11:00 user-A updates title
11:05 user-B updates status
11:10 user-C updates title
```

then the `modified_by` column on the current row may hold `user-C`. The two earlier events **do not automatically appear** as historical records.

Therefore, distinguish clearly:

- **Auditing metadata:** creation/modification info currently stored on the entity.
- **Audit trail / event log:** multiple event records containing operation ID, actor, timestamp, changes, and outcome, designed for historical queries.
- **Cassandra write timestamp:** per-cell storage metadata used for conflict reconciliation; provides neither actors nor full history.

**Never use `@LastModifiedBy` as a substitute for legal compliance auditing, financial reconciliation, or incident investigation requiring full history.**

## 2. The Reactive Auditing Path

A common entity persistence flow:

```mermaid
flowchart TD
    A["Authenticated HTTP request"] --> B["Spring Security reactive context"]
    B --> C["Service: Reactive Repository / Template"]
    C --> D["Spring Data entity callbacks"]
    D --> E["ReactiveAuditorAware retrieves actor"]
    D --> F["Populate created / modified metadata"]
    E --> F
    F --> G["Map entity to CQL values"]
    G --> H["Java Driver / CqlSession"]
    H --> I["Apache Cassandra"]
```

This diagram illustrates the **logical path**. Exact callback ordering, new-entity detection, and supported APIs vary across Spring Data generations. Remember:

1. Auditing runs inside **Spring Data's lifecycle**, not as a trigger inside Cassandra.
2. `ReactiveAuditorAware` returns a **Publisher emitting the actor**, rather than querying Cassandra for "who sent this CQL."
3. The entity must have appropriately annotated properties to receive values.
4. Executing raw CQL directly through the driver **does not automatically run entity callbacks**.
5. An unsubscribed reactive repository call cannot be assumed to have completed any write.

### How Does Reactive Differ from Imperative?

| Imperative Access | Reactive Access |
| --- | --- |
| Typically uses `CassandraRepository` and `CassandraTemplate`. | Typically uses `ReactiveCassandraRepository` and `ReactiveCassandraTemplate`. |
| Actor can be supplied via `AuditorAware<T>`. | Appropriate auditor is `ReactiveAuditorAware<T>`. |
| Some contexts may bind to a thread. | Context flows with subscription/pipeline; never assume a fixed thread. |
| Operations typically execute immediately when the sync method is called. | Publishers execute upon subscription and are affected by retries and cancellation. |

**Do not enable reactive auditing and assume synchronous operations via JDBC/CQL/driver are also audited automatically.** Verify every write path your project actually uses.

## 3. Preparing Infrastructure and Versions

At minimum, the application needs a **reactive-capable** Spring Data Cassandra setup and compatible Reactor dependencies.

If actors come from the security context, the project also needs **reactive/WebFlux Spring Security** or an application-specific mechanism supplying identity via Reactor Context.

Before writing code, verify:

1. **Spring Boot** and Spring Data Cassandra dependencies are managed compatibly.
2. `@EnableReactiveCassandraAuditing` exists in your Spring Data version with the right package import.
3. `ReactiveAuditorAware<T>` is present in the matching Spring Data Commons dependency.
4. Entities are saved via **reactive repositories/templates** and required callback mechanisms are active.
5. `Instant` mapping, column names, and new-entity detection strategies align.
6. Authentication provides `Authentication` in the Reactor Context at the moment `save` is subscribed.

**Do not assume merely adding Spring WebFlux enables Cassandra reactive auditing.** Configure it explicitly and test end-to-end.

### Choosing a Single Configuration Owner

Generally, maintain **one consistent auditing configuration** per application context, avoiding duplicate auditor beans or conflicting auditing setups scattered across modules.

If the app also performs blocking writes, specify which paths use reactive auditing vs. imperative auditing, and never allow conflicting actor/timestamp rules on the same data.

## 4. Enabling @EnableReactiveCassandraAuditing

Example **Spring Data Cassandra reactive** configuration paired with Spring Security:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableReactiveCassandraAuditing;
import org.springframework.data.domain.ReactiveAuditorAware;

@Configuration(proxyBeanMethods = false)
@EnableReactiveCassandraAuditing(
        auditorAwareRef = "reactiveDocumentAuditor")
public class CassandraAuditConfiguration {

    @Bean("reactiveDocumentAuditor")
    ReactiveAuditorAware<String> reactiveDocumentAuditor() {
        return new SecurityContextDocumentAuditor();
    }
}
```

`SecurityContextDocumentAuditor` will be defined in the next section.

Meaning:

- `@EnableReactiveCassandraAuditing` activates reactive auditing support in Spring Data Cassandra.
- `auditorAwareRef` points to the `ReactiveAuditorAware<String>` bean to use.
- The auditor bean resolves the actor for the **currently executing subscription**, rather than capturing a hardcoded user ID when Spring initializes the singleton.
- `@CreatedBy` and `@LastModifiedBy` on entities use an actor type compatible with `String` in this example.

**Version note:** this example targets a Spring Data Cassandra generation exposing the annotation/configuration above. If your project uses a different line, verify annotation APIs, attribute names, and component scanning directly rather than guessing from similar names.

### Why Not Hardcode "admin"?

```java
// Dangerous if every request gets assigned the same actor:
@Bean
ReactiveAuditorAware<String> auditor() {
    return () -> Mono.just("admin");
}
```

With this configuration, every change is attributed to `admin`, even requests submitted by other users. That **corrupts audit integrity**, rather than being a harmless convenience.

Use a fixed system actor only for **background write paths verified to be system jobs**, following dedicated naming rules.

## 5. ReactiveAuditorAware Reading the Actor from Reactor Security Context

Core contract:

```java
public interface ReactiveAuditorAware<T> {
    Mono<T> getCurrentAuditor();
}
```

This is the conceptual signature of the Spring Data Commons interface. Concretely with reactive Spring Security:

```java
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

import reactor.core.publisher.Mono;

public final class SecurityContextDocumentAuditor
        implements ReactiveAuditorAware<String> {

    @Override
    public Mono<String> getCurrentAuditor() {
        return ReactiveSecurityContextHolder.getContext()
                .flatMap(context ->
                        Mono.justOrEmpty(context.getAuthentication()))
                .filter(Authentication::isAuthenticated)
                .filter(authentication ->
                        !(authentication
                                instanceof AnonymousAuthenticationToken))
                .flatMap(authentication ->
                        Mono.justOrEmpty(authentication.getName()))
                .filter(name -> !name.isBlank());
    }
}
```

### Explaining the Flow Above

1. `ReactiveSecurityContextHolder.getContext()` looks up the security context in the **Reactor Context**.
2. Extracts the current `Authentication`.
3. Filters out unauthenticated requests and `AnonymousAuthenticationToken`.
4. Uses the principal name as the actor.
5. If no valid actor exists, the `Publisher` completes **empty**.

Using `Authentication.getName()` is an **example policy**. In systems with mutable usernames, prefer a stable ID (subject/UUID) from the principal or verified claim instead of storing display names.

### Why Not Use ThreadLocal-Based SecurityContextHolder?

The following easily breaks in reactive flows:

```java
// Do not infer reactive principal from the current thread:
// Authentication auth =
//     SecurityContextHolder.getContext().getAuthentication();
```

In WebFlux, callbacks can execute across different threads while security context propagates through the Reactor Context. Relying on a servlet `ThreadLocal` can return `null` or the wrong request's principal.

### Understand Authentication vs. Authorization

`isAuthenticated()` and non-anonymous status **do not prove a user is allowed to edit a specific document**. Authorization must verify resource/tenant permissions **before writing**, independent of resolving the audit actor.

**`AuditorAware` identifies the actor for metadata; it is not an access-control layer for Cassandra.**

## 6. Designing Actors for Requests, Background Jobs, and Anonymous Access

An application can have several write sources:

| Write Source | Actor to Record | What to Check |
| --- | --- | --- |
| Logged-in user request | Stable user ID from principal. | Is the user authorized for this tenant/document? |
| Authenticated service-to-service | Explicitly identified service principal. | Never confuse a service account with an end user. |
| Scheduled job | Deliberate system actor, e.g., `system:retention-job`. | Are job context and operation ID captured for tracing? |
| Message consumer | Event source actor or consumer per policy. | Is the identity inside the message trustworthy? |
| Anonymous request | No auditor, or reject write per business rules. | Never silently fall back to recording `"admin"`. |

### What Does Mono.empty() Mean?

A `ReactiveAuditorAware<String>` implementation can return `Mono.empty()` when no valid principal is found. That **does not automatically reject the save**. Depending on configuration, `created_by`/`modified_by` may be left unpopulated while other fields still save.

If business rules mandate an actor, **validate preconditions before the write path** or fail explicitly instead of expecting auditing to enforce authorization.

### Separating System Actors

A background service can use a policy interface:

```java
public interface AuditActorPolicy {
    Mono<String> requireActorForUserWrite();
    Mono<String> actorForTrustedSystemJob(String jobName);
}
```

This is an **illustrative application interface**, not a Spring Data API. Its purpose is separating "user request unexpectedly missing a principal" from "trusted system job authorized to use a system actor."

Never trust HTTP requests supplying `X-Audit-User: admin`: headers can be spoofed unless controlled by a trusted gateway/authentication layer.

## 7. Annotating the Entity: The Four Auditing Fields

Suppose an application manages documents by ID:

```sql
CREATE TABLE documents_by_id (
    document_id uuid PRIMARY KEY,
    title text,
    status text,
    created_by text,
    created_at timestamp,
    modified_by text,
    modified_at timestamp
);
```

Entity:

```java
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("documents_by_id")
public class Document {

    @PrimaryKey("document_id")
    private UUID id;

    @Column("title")
    private String title;

    @Column("status")
    private String status;

    @CreatedBy
    @Column("created_by")
    private String createdBy;

    @CreatedDate
    @Column("created_at")
    private Instant createdAt;

    @LastModifiedBy
    @Column("modified_by")
    private String modifiedBy;

    @LastModifiedDate
    @Column("modified_at")
    private Instant modifiedAt;

    // Constructors, getters/setters, or appropriate mapping style.
}
```

### Meaning of Each Annotation

| Annotation | Expected When Detected as New | Expected When Detected as Existing |
| --- | --- | --- |
| `@CreatedBy` | Populated with creating actor if auditor exists. | Normally stays unchanged across subsequent updates. |
| `@CreatedDate` | Populated with creation time per date provider. | Normally preserves original creation timestamp. |
| `@LastModifiedBy` | May be populated on creation depending on auditing config. | Populated with current update's actor. |
| `@LastModifiedDate` | May be populated on creation depending on auditing config. | Populated with current update's timestamp. |

*Modified on create* rules and date providers may expose version-specific configuration options. Do not assume every app leaves modified fields empty on insert; define a consistent policy and write integration tests for initial inserts.

### Use Instant Instead of String-Formatted Dates

`Instant` lets the application persist an unambiguous UTC point in time and avoid mixing user timezones with CQL timestamps. Auditing date/time depends on the application's clock/date provider; it does not necessarily pull time from the Cassandra coordinator.

If you need to display in Vietnam local time (or any user timezone), convert at the presentation layer; **never shift the UTC meaning of an audit `Instant` based on server timezone**.

## 8. New vs. Existing Entity: What Determines Created vs. Modified

Auditing must know whether an entity is being **created** or **updated**. In Spring Data, state detection can rely on:

- The ID value and the entity information's is-new strategy.
- A version column when using compatible versioning/optimistic locking.
- Implementing `Persistable<ID>` with `isNew()`.
- Additional rules of your Spring Data Cassandra version and mapping metadata.

### Pitfall with Application-Generated UUIDs

Many applications generate IDs before saving:

```java
Document document = new Document();
document.setId(UUID.randomUUID());
document.setTitle("Inventory guide");
repository.save(document);
```

**Never assume** Spring Data always classifies this object as "new" simply because no row exists in Cassandra yet. When an ID is pre-assigned without another is-new signal, some detection strategies treat a non-null ID as an existing entity.

Consequences can include:

- `@CreatedDate`/`@CreatedBy` failing to populate as expected on initial insert.
- Inconsistent audit fields on subsequent updates.
- Versioning or insert/upsert logic misaligned with the entity lifecycle.

### Using Persistable When Genuinely Needed

Illustrative skeleton:

```java
import java.util.UUID;
import org.springframework.data.domain.Persistable;
import org.springframework.data.annotation.Transient;

public class NewDocumentMarker implements Persistable<UUID> {
    private UUID id;

    @Transient
    private boolean newEntity = true;

    @Override
    public UUID getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public void markNotNew() {
        newEntity = false;
    }
}
```

This is an **is-new strategy skeleton**, not a complete Cassandra entity. In real code, ensure the flag is not persisted as a CQL column, flips properly after saving/reloading, and works with callbacks/constructors supported by your Spring Data version. Do not just copy the skeleton expecting the rest of the lifecycle to handle itself.

### @Version Is Another Option, Yet Changes Write Semantics

When using optimistic locking with `@Version` as supported by Spring Data Cassandra, new/existing entities can be identified via version. However, `@Version` does more than "fix `createdDate`": it can introduce **LWT/CAS**, conflict exceptions, and different coordination costs compared to regular writes.

**Pick your new-entity detection strategy through lifecycle design rather than casually adding `@Version` just to make auditing look right.**

## 9. Reactive Repository: Saving Through the Auditing-Supported Lifecycle

Repository:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface DocumentRepository
        extends ReactiveCassandraRepository<Document, UUID> {
}
```

A service can persist the entity:

```java
import reactor.core.publisher.Mono;

public Mono<Document> createDocument(String title) {
    return Mono.defer(() -> {
        Document doc = new Document();
        doc.setId(UUID.randomUUID());
        doc.setTitle(title);
        doc.setStatus("DRAFT");
        return repository.save(doc);
    });
}
```

This snippet illustrates a service method with an injected `repository` and an entity with setters. To run in production, define your **ID-generation policy** and **new-entity detection strategy**. Never treat the mere presence of a `Mono<Document>` as proof created fields were assigned without testing the real lifecycle.

### Why Mono.defer?

`Mono.defer(...)` postpones entity creation and repository invocation until subscription time. When code subscribes multiple times, each subscription can construct a new entity and trigger a new write.

Hence:

```java
Mono<Document> creation = createDocument("New procedure");

creation.subscribe(); // May create one document.
creation.subscribe(); // May create another document.
```

**Never manually subscribe in business services like this.** This counterexample shows how multiple subscriptions cause duplicate side effects. In WebFlux, return the `Publisher` to the framework so it manages subscription lifecycles.

If an API must guarantee one request creates at most one document, you need an **operation ID / idempotency policy** beyond choosing `Mono.defer` or `repository.save`.

### Read Back to Verify Auditing

In integration tests, after save succeeds, read the entity back from the database and assert `createdBy`/`createdAt`. Never check only the pre-subscription Java object or mock `repository.save`, because callbacks run inside the actual persistence pipeline.

## 10. Updating Entities and Preserving Created Metadata

An entity loaded in full and then updated:

```java
import java.util.UUID;
import reactor.core.publisher.Mono;

public Mono<Document> renameDocument(UUID documentId, String newTitle) {
    return repository.findById(documentId)
            .switchIfEmpty(Mono.error(
                    new DocumentNotFoundException(documentId)))
            .flatMap(existing -> {
                existing.setTitle(newTitle);
                return repository.save(existing);
            });
}
```

Here `DocumentNotFoundException` is an application exception. When the entity is detected as **updating** and auditing runs properly, Spring Data populates modified metadata appropriately. Still, **never assume `save` emits a single-column `UPDATE`**. Cassandra uses upsert semantics; which columns are written and how `null`s map depend on APIs, converters, and statement strategies.

If you construct a new entity with only ID and title and call `save`:

```java
// Error-prone if wanting to update only title:
Document partial = new Document();
partial.setId(documentId);
partial.setTitle("New title");
return repository.save(partial);
```

then `createdBy`, `createdAt`, `status`, and other fields may be omitted, overwritten with null, or impacted depending on the mapping path. Never treat a partial entity as a safe full copy for `save`.

### Guidelines for Updates

1. If you want automatic lifecycle auditing, use a **full-entity save path** supported and tested in Spring Data.
2. If you want to change only a few columns, choose a **targeted CQL update**—and explicitly maintain modified fields yourself.
3. With multiple writers, use versioning or business conditions to prevent lost updates.
4. Never alter `createdAt`/`createdBy` after entity creation on ordinary update requests.
5. Never equate a callback running with replica confirmation; inspect the write outcome.

## 11. Which Write Paths Auto-Run Auditing and Which Can Bypass It?

This is a key operational boundary. Not every API touching Cassandra flows through **entity lifecycle callbacks**.

| Operation Path | Likely Passes Through Reactive Auditing? | What to Do |
| --- | --- | --- |
| `ReactiveCassandraRepository.save(entity)` | **Yes**, when configuration and mapping/callbacks are active. | Test created/modified on insert and update. |
| `ReactiveCassandraTemplate.insert(entity)` | Typically participates in matching entity mapping/callbacks. | Verify version and new-entity state. |
| `ReactiveCassandraTemplate.update(entity)` | Depends on API and entity handling in your version. | Verify auditing and written fields via integration tests. |
| `ReactiveCassandraTemplate.update(Query, Update, ...)` | Can bypass full-entity callbacks by performing targeted updates. | Set modified fields per policy if callbacks do not run. |
| `@Query` with handwritten CQL UPDATE/DELETE | Do not assume callbacks process individual cells automatically. | Manage audit metadata explicitly if needed. |
| `CqlSession.executeAsync(...)` | **Does not** auto-run Spring Data entity auditing. | Bind `modified_by`/`modified_at` explicitly. |
| `cqlsh`, migration scripts, external ETL/bulk imports | **Do not** run application Spring callbacks. | Apply dedicated backfill/auditing policies. |
| TTL expiration, compaction, repair | Not an entity save in Spring. | Do not expect actors/`modifiedAt` to update on TTL expiry. |

This table flags **verification points**, not a promise that every overload/template across all versions behaves identically. The distinction between **entity operations** and **CQL statement operations** matters far more than whether a class name contains "Reactive."

### Conditional CQL Updates and Audit Fields

An API updating status directly:

```sql
UPDATE documents_by_id
SET status = 'APPROVED'
WHERE document_id = 11111111-1111-4111-8111-111111111111;
```

When executed through the driver, Spring Data auditing callbacks **do not inject** `modified_by` or `modified_at`. An explicit write looks like:

```sql
UPDATE documents_by_id
SET status = 'APPROVED',
    modified_by = 'user-205',
    modified_at = '2026-11-25T10:15:00Z'
WHERE document_id = 11111111-1111-4111-8111-111111111111;
```

In production, actors must come from authenticated identities, timestamps from policy, and values must be **bound parameters** rather than concatenated client strings. The query illustrates CQL shape, not hardcoding actors.

To enforce "approve only if current status is PENDING," you also need `UPDATE ... IF status = 'PENDING'` / LWT or an equivalent state protocol. **Auditing metadata does not enforce conditional checks.**

## 12. ReactiveAuditorAware Runs in Subscription Context

In WebFlux, reactive security info typically flows through **subscriber context**, not a singleton global field. Example save path:

```java
public Mono<Document> updateTitle(
        UUID id, String newTitle) {
    return repository.findById(id)
            .switchIfEmpty(Mono.error(
                    new DocumentNotFoundException(id)))
            .flatMap(doc -> {
                doc.setTitle(newTitle);
                return repository.save(doc);
            });
}
```

When this publisher is subscribed **inside a Spring Security WebFlux request chain**, `ReactiveAuditorAware` reads the principal from the active context.

### Why Might the Principal Be Missing?

- A scheduled job does not pass through HTTP security filters.
- A test subscribes manually without attaching a Security Context.
- A chain is "detached" via manual `subscribe()`, losing the expected request context.
- Data arrives through an integration/messaging system without user identity.
- An anonymous principal or authentication type excluded by auditor policy.

**Never fix this by storing the actor in a static variable or shared `ThreadLocal`.** That can leak identities across requests, especially when pipelines run on thread-reusing schedulers.

### ContextWrite in an Illustrative Test

```java
Authentication authentication =
        new UsernamePasswordAuthenticationToken(
                "user-205",
                "unused",
                List.of(new SimpleGrantedAuthority("ROLE_EDITOR")));

Mono<String> auditor = reactiveAuditorAware.getCurrentAuditor()
        .contextWrite(
                ReactiveSecurityContextHolder
                        .withAuthentication(authentication));
```

This snippet assumes imports:

```java
import java.util.List;
import org.springframework.security.core.Authentication;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;
```

This is how to **supply a Security Context to a subscription in tests**, never an instruction to let arbitrary client requests self-assert authenticated users.

## 13. Avoiding Losing the Actor When Detaching Reactive Chains

A common mistake:

```java
// Wrong in many reactive services:
public Mono<Void> handleRequest(Document doc) {
    repository.save(doc).subscribe();
    return Mono.empty();
}
```

Consequences:

1. The application launches a detached subscription outside WebFlux's response lifecycle.
2. The expected Reactor Security Context may be lost.
3. Save errors never enter the `Publisher` returned to the controller.
4. HTTP may return success while the write fails.
5. Timeout, cancellation, and retry management are lost.

Instead, **return and compose the `Publisher`**:

```java
public Mono<Void> handleRequest(Document doc) {
    return repository.save(doc).then();
}
```

When the controller returns this `Publisher`, WebFlux ties subscription lifecycle to the request. Security context presence still depends on filter/chain setup, which tests must verify.

### Schedulers Are Not Automatically the Cause of Context Loss

Reactor Context is designed to travel with subscriptions across operators; `publishOn(...)` or `subscribeOn(...)` does not automatically wipe out Reactor Context. Risk usually comes from **detaching subscriptions manually**, crossing into APIs unaware of Reactor Context, or poorly built `ThreadLocal` bridges.

Therefore, do not invent a blanket rule "never switch schedulers if auditing is needed"; verify **actual context propagation**.

## 14. Background Jobs and Message Consumers Need Dedicated Actor Policies

A background job expiring documents has no HTTP principal. If default auditing finds no actor and returns `Mono.empty()`, `modifiedBy` may fail to reflect the operation source depending on save/callback paths.

Three commonly evaluated approaches:

1. **Explicit service/job identity** attached in the job's execution context and read by a controlled provider.
2. **Explicitly setting modified fields** on CQL/job paths that bypass entity auditing callbacks.
3. **Writing a dedicated audit event** when workflows need job ID, job version, reason, and affected targets.

Example actor policy:

```text
HTTP user edit:
  actor = "user:205"

Nightly retention job:
  actor = "system:retention-job"

Imported data from external ETL:
  actor = "system:legacy-import"
  source_operation_id = ...
```

These formats are illustrative. Standardize naming conventions, trust sources, and token/identity lifecycles. Never reuse a vague `"system"` string for every task if incident investigations later need to distinguish actors.

### When Processing Messages "On Behalf Of" a User

A message might carry an original user ID, yet message payloads are not trustworthy by default. Consumers must verify origin and signatures/permissions when required, distinguishing the **technical principal executing the task** from the **represented user**.

When both matter, a single `modified_by` column lacks enough context; an audit log should store originator, executor, and operation ID per contract.

## 15. Auditing and Authorization in Multi-Tenancy

A document may belong to a tenant, and the application must ensure users of tenant A **cannot modify or read metadata** of tenant B.

Schema designed around query and tenant scope:

```sql
CREATE TABLE documents_by_tenant (
    tenant_id uuid,
    document_id uuid,
    title text,
    status text,
    created_by text,
    created_at timestamp,
    modified_by text,
    modified_at timestamp,
    PRIMARY KEY ((tenant_id), document_id)
);
```

This schema is only a pattern: if a single tenant owns huge numbers of documents, partitioning solely by `tenant_id` can create oversized hot partitions. In that case, add buckets/shards or redesign keys around queries. The point here is showing **tenant as part of data-location keys**, not prescribing one optimal schema for every workload.

### Critical Principles

- Actor `"user-205"` **does not prove** the user has permission to edit the document.
- Authorization must verify the relationship between principal, tenant, document, and action.
- Repository queries and updates must supply **full key/scope restrictions**.
- Never take tenant from a JSON body field without verifying tokens/authorization.
- Never use a fallback `"admin"` auditor to paper over missing principals.
- Never leak another tenant's actor metadata merely because CQL located a row.

### Actor Types May Need Namespacing

When user IDs are unique only within a tenant, a value like:

```text
created_by = "205"
```

is ambiguous. Store a namespaced identifier like `tenantId:userId` or a globally unique stable user ID. If using a composite object instead of `String`, ensure matching Cassandra converters/mappings and declare `ReactiveAuditorAware<T>` with the exact same type.

**Never use auditing callbacks as tenant-isolation boundaries in place of key design and authorization.**

## 16. Audit Dates vs. WRITETIME and Business Timestamps

Cassandra stores write timestamps on regular cells for conflict resolution; CQL can inspect them via `WRITETIME(column)` on supported column types.

Example:

```sql
SELECT
    title,
    created_at,
    modified_at,
    WRITETIME(title) AS title_write_time_us
FROM documents_by_id
WHERE document_id = 11111111-1111-4111-8111-111111111111;
```

Distinct time groups:

| Data | Source / Meaning |
| --- | --- |
| `created_at` | Timestamp populated by entity auditing when detected as new. |
| `modified_at` | Timestamp populated by entity auditing on updates via supported paths. |
| `WRITETIME(title)` | CQL write timestamp of the observed `title` cell version, in **microseconds**. |
| `event_at` (if present) | Business event timestamp, which may differ from system ingest/write time. |

**Never treat `modified_at == WRITETIME(title)` as an invariant.** Audit fields usually come from Java-layer clocks/date providers; write timestamps come from drivers/coordinators or explicit CQL policies. Values can differ in time, units, and per-column updates.

### Timestamps Do Not Guarantee Business Ordering

In Cassandra, concurrent writes to regular cells are typically resolved by **write timestamp**, not necessarily real-time request completion order. With client clock skew or custom `USING TIMESTAMP`, a write acknowledged at quorum yet carrying an older timestamp can lose to another cell version.

Therefore:

- `@LastModifiedDate` is not an optimistic locking token.
- `@LastModifiedBy` does not create a linearized history of actors.
- Updating both `modifiedBy` and `modifiedAt` does not prevent lost updates.
- When state transitions require conditions, use `@Version`/LWT or an equivalent protection protocol.

### Clock Synchronization

If date providers read each service instance's local clock, instances can drift. Synchronize clocks, monitor NTP/clock skew, and define audit timestamp semantics in SLAs.

Never use created/modified timestamps to prove "operation A definitely finished before B" without an underlying ordering protocol.

## 17. TTL, Deletions, and Audit Field Updates

A regular row in Cassandra can hold cells with different TTLs. When an entity has:

```java
@LastModifiedDate
@Column("modified_at")
private Instant modifiedAt;
```

the critical question is **the TTL scope on actual writes**:

- If a table has `default_time_to_live`, regular cells inherit TTL per policy.
- Saving a full entity can rewrite multiple columns, altering their TTLs per write options.
- An `UPDATE` modifying only `status` will not rewrite `modified_at` unless included in the CQL.
- If audit fields outlive business data—or vice versa—logically inconsistent rows can appear from a governance standpoint.

### Expiration or Deletion Does Not Record a New Actor

When TTL expires:

```text
Live cell → TTL expires → no longer appears as a live value
              |
              +-- Cassandra manages tombstones/compaction
```

This is **not** a `repository.save(entity)` call, so never expect `modifiedBy="system:ttl"` to appear automatically. Likewise, direct CQL `DELETE` statements do not create audit events.

If you need history of "who requested deletion" or "when retention ran," write dedicated event/audit records; never expect metadata on a deleted row to remain readable as before.

### Logical Deletion vs. Physical Erasure

TTL expiration/tombstones and compaction are distinct stages. `gc_grace_seconds`, repairs, and replica states govern when data is safely purged. `modifiedAt` says nothing about whether copies in snapshots or backups have been removed.

For sensitive-data deletion requirements, account for caches, backups, audit logs, and derived systems; entity auditing is not proof of permanent erasure.

## 18. Retries, Resubscription, and Idempotency: Impact on Audit Fields

In Reactor, `retryWhen(...)` can **resubscribe** to the source `Publisher` upon error. If the source writes to Cassandra on subscription, resubscribing can **resend CQL**.

Risky example:

```java
// Do not blindly attach a read retry policy to every write:
return repository.save(document)
        .retryWhen(Retry.backoff(3, Duration.ofMillis(100)));
```

If the initial write succeeded in Cassandra yet the response was lost:

- The retry can re-run auditing callbacks.
- `modifiedAt` can be regenerated with a newer timestamp.
- Fields can be rewritten with newer CQL write timestamps.
- If domain logic generates new IDs or events inside the source, one business intent can trigger duplicate side effects.
- Even with LWT/versioning, timeout outcomes are still not automatically classified as conflicts.

**Never treat a repository save as safe to retry merely because it returns a `Mono`.**

### Deterministic Errors vs. Uncertain Outcomes

| Result | Meaning | Action |
| --- | --- | --- |
| `save()` returns entity cleanly per contract | Operation recorded in service layer per policy. | Continue workflow; do not repeat. |
| LWT conditional write returns `applied=false` | Condition unmet; likely version changed. | Reload, recompute, bounded retry if valid. |
| Write timeout / connection drop mid-write | Client **cannot know** whether data was written. | Verify outcome/idempotency; never blind-retry. |
| Mapping/schema error | Invalid code or data. | Fix bug; never mask with backoff. |
| Entity not found on read | No matching row in completed query. | Handle `NOT_FOUND`; not an auditing bug. |

### ReactiveAuditorAware May Run Multiple Times

Within a single request, auditing callbacks can trigger across multiple saves or subscriptions. Therefore:

- Auditors must emit the **context-accurate identity on every call**.
- Never let `getCurrentAuditor()` trigger billing, emails, or side effects.
- Avoid storing actors in mutable singleton fields.
- Never use auditor invocations as an operation-ID generator.
- If one operation ID must span retries, create and hold it under an explicit contract.

### One Rule to Keep

**Automatic auditing populates metadata, yet write idempotency remains the responsibility of business design and persistence protocols.**

## 19. Concurrent Updates: Auditing Is Not Optimistic Locking

Two users edit the same document simultaneously:

```text
T0: title="A", status="DRAFT"

User U1 reads entity at T1
User U2 reads entity at T1

U1 edits title="B", calls save(...)
U2 edits status="APPROVED", calls save(...)
```

Auditing callbacks may populate:

```text
U1: modified_by="U1", modified_at=t2
U2: modified_by="U2", modified_at=t3
```

Yet the two operations **have no automatic transaction isolation**. Saving an old entity snapshot can clobber the other user's update depending on which columns are written and LWW timestamps. Audit fields may even fail to reflect "author of the final state" if cells update independently or one writer bypasses callbacks.

### When You Must Prevent Lost Updates

Use a protocol such as:

1. Read entity with version.
2. Check permissions and valid business state transition.
3. Compute updated fields.
4. Issue conditional write/LWT `IF version = expectedVersion` where appropriate.
5. If `applied=false`, **reload, recompute, and retry** within bounds.
6. On timeout, handle **unknown outcome** rather than assuming conflict.

Example regular schema with version added:

```sql
CREATE TABLE documents_with_version_by_id (
    document_id uuid PRIMARY KEY,
    title text,
    status text,
    version bigint,
    created_by text,
    created_at timestamp,
    modified_by text,
    modified_at timestamp
);
```

Illustrative conditional CQL:

```sql
UPDATE documents_with_version_by_id
SET title = 'B',
    modified_by = 'user-100',
    modified_at = '2026-11-25T10:20:00Z',
    version = 8
WHERE document_id = 11111111-1111-4111-8111-111111111111
IF version = 7;
```

**Meaning:** audit fields are written **atomically inside the conditional update** when the condition holds; if unmet, none of the statement's mutations apply. This example uses literals for clarity; production must bind validated values and set explicit consistency levels.

### Spring Data @Version

Spring Data Cassandra can support optimistic locking via `@Version` on matching entity write paths and versions. However:

- Never assume every `repository.save()` becomes an LWT merely because a field is named `version`.
- Verify generated CQL and conflict exceptions on your running module version.
- When retrying a conflict, reload the entity and **recompute** business changes.
- Every related writer must follow the same protocol, including scripts and direct CQL.
- Auditing still never makes multiple partitions or multiple services commit/roll back together.

## 20. When Real History Is Needed: Design Dedicated Audit Events

If the business must trace:

> "Who changed document status from DRAFT to APPROVED, from where, in which request, did it succeed, and who edited it previously?"

then four auditing columns on the entity are insufficient. Design a **query-driven audit event table**.

Example listing a document's history:

```sql
CREATE TABLE document_audit_by_id (
    tenant_id uuid,
    document_id uuid,
    event_at timestamp,
    operation_id uuid,
    actor_id text,
    action text,
    old_status text,
    new_status text,
    source_service text,
    PRIMARY KEY (
        (tenant_id, document_id),
        event_at,
        operation_id
    )
) WITH CLUSTERING ORDER BY (
    event_at DESC,
    operation_id ASC
);
```

In this example:

- Partition key `(tenant_id, document_id)` serves reading history of **one document within one tenant**.
- Clustering by timestamp lists newest events first.
- `operation_id` breaks timestamp ties and aids correlation; it **does not prevent duplicate writes** unless enforced by protocol.
- `old_status` and `new_status` are event business data, never inferred backward from a single `modified_by` cell.

### Watch Partition Size Limits

A document accumulating millions of events over years will create huge partitions if keyed only by `(tenant_id, document_id)`. For high-volume or long-retention workloads, add month/day buckets to the partition key and walk buckets sequentially when querying.

### The Dual-Write Problem

Suppose a service does:

```text
1. UPDATE documents_by_id
2. INSERT document_audit_by_id
```

If step 1 succeeds and step 2 fails, the document changed without an audit event. Reversing the order can leave an audit event for an update that failed.

**Never treat two commands across two partitions/tables as an ACID transaction just because they share a `CqlSession` or consistency level.** For high-integrity auditing, design idempotency, state tracking, reconciliation/outbox, or appropriate transactional infrastructure.

### Audit Events May Contain Sensitive Data

Audit logs often retain identities and before/after values longer than entities. Define clear policies for:

- Read permissions on audit logs.
- Redacting or omitting unnecessary sensitive data.
- Retention, TTLs, and tombstone risks.
- Encryption and key management.
- Operator edit/delete controls, integrity verification, and investigation access.

Entity auditing does not automatically yield a **tamper-proof immutable event ledger**.

## 21. Testing ReactiveAuditorAware with StepVerifier

`StepVerifier` from `reactor-test` verifies that the **Publisher emits the right actor**. Example using reactive Spring Security:

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

import reactor.test.StepVerifier;

class SecurityContextDocumentAuditorTest {

    private final SecurityContextDocumentAuditor auditor =
            new SecurityContextDocumentAuditor();

    @Test
    void emitsAuthenticatedUser() {
        Authentication auth = new UsernamePasswordAuthenticationToken(
                "user-205",
                "ignored",
                List.of(new SimpleGrantedAuthority("ROLE_EDITOR")));

        StepVerifier.create(
                auditor.getCurrentAuditor()
                        .contextWrite(
                                ReactiveSecurityContextHolder
                                        .withAuthentication(auth)))
                .expectNext("user-205")
                .verifyComplete();
    }

    @Test
    void emitsNoAuditorWithoutSecurityContext() {
        StepVerifier.create(auditor.getCurrentAuditor())
                .verifyComplete();
    }
}
```

This test verifies the **auditor provider**, not that Spring Data callbacks populate Cassandra metadata. To prove integration, save real entities via the reactive repository in an appropriate test environment.

### Testing the Anonymous Case

When the security context holds an `AnonymousAuthenticationToken`, the implementation in section 5 filters it out. Tests should verify the `Publisher` completes empty.

**Why?** Because `isAuthenticated()` alone does not establish a real authenticated user: Spring Security's anonymous token can still report authenticated depending on framework rules. Always inspect token types/user policies.

### Testing Actor Namespaces

If the application stores `tenant:userId`, tests must verify:

- Tenant comes from an authenticated/authorized source.
- Callers cannot inject another tenant via arbitrary headers.
- Actor ID stays stable when display names change.
- Service principal namespaces cannot collide with user IDs.

## 22. Integration Testing: Verifying Callbacks Against Real Cassandra

Unit tests in the previous section are insufficient. Use a **Cassandra test environment or matching Testcontainers setup** with your project's versions and real reactive Spring Data configuration.

### Minimum Test Matrix

| Test Case | Expectation |
| --- | --- |
| Save new entity with principal in Reactor Context | Created fields populated properly; modified fields follow create policy. |
| Read entity back via repository | Audit values are actually persisted in Cassandra, not only in-memory. |
| Update existing entity with a different principal | Created fields stay unchanged; modified fields reflect updating actor. |
| Entity with pre-assigned UUID | Is-new strategy works as designed; created fields are not skipped. |
| Missing Security Context | Empty auditor / rejected write matches chosen policy. |
| Anonymous authentication | Anonymous user is never recorded as a real user unless allowed. |
| Background job | Explicit system actor; never accidentally inherits another request's admin context. |
| Direct `@Query` CQL UPDATE | Verify whether auditing callbacks run; if not, modified fields are explicitly written per policy. |
| `CqlSession.executeAsync(...)` | Does not rely on Spring callbacks; CQL carries valid actor/timestamp when needed. |
| Two concurrent writers | Never expect auditing to replace optimistic locking; verify business invariants. |
| Timeout after write | No blind retry creating duplicates; handles uncertain outcome. |
| Update with TTL or null fields | Audit columns maintain intended lifecycle without accidental deletion/expiration. |
| Multi-tenant authorization | Actors and data never cross tenant boundaries. |

### Save-with-Security-Context Test Skeleton

```java
// Intentional pseudocode: assumes Document already has an ID,
// isNew strategy is designed, and repository is injected.
Authentication user = authenticated("user-100");

Mono<Document> write = repository.save(newDocument())
        .contextWrite(
                ReactiveSecurityContextHolder
                        .withAuthentication(user));

StepVerifier.create(write)
        .assertNext(saved -> {
            assertEquals("user-100", saved.getCreatedBy());
            assertNotNull(saved.getCreatedAt());
        })
        .verifyComplete();

// Then read back the same key via repository to confirm
// metadata was genuinely saved by Cassandra.
```

Here `authenticated(...)` and `newDocument()` are **hypothetical test helpers**, not built-in methods. Real tests must wire genuine ID-generation, is-new strategies, and auditing beans/callbacks.

### Multi-Update Test

A typical scenario:

```text
Create document:
  actor=user-100
  created_by=user-100
  created_at=t1

Edit title:
  actor=user-205
  created_by still user-100
  created_at still t1
  modified_by=user-205
  modified_at=t2

Read back from DB:
  values remain as expected
```

Never assert exact `modifiedAt == Instant.now()` equality: clock ticks and execution time differ. Use reasonable bounds, controllable date providers, and Cassandra-supported timestamp precision.

## 23. Production Observability and Error Handling

Automatic auditing can lull teams into believing every mutation is tracked, while certain write paths skip callbacks or lose principals.

| Symptom | Where to Check | Remediation |
| --- | --- | --- |
| `created_by` always null | Missing auditor bean/context, empty principal, callback skipped, or wrong is-new. | Check bean refs, Security Context, callbacks, and test initial insert. |
| `created_at` missing on insert | Entity detected as existing; auditing/date config missing. | Check pre-assigned UUID, `Persistable.isNew()`, `@Version`, and mapping. |
| `modified_by` always `anonymousUser` | Using `Authentication.getName()` without filtering anonymous tokens. | Exclude anonymous per policy; check token types. |
| Scheduled job writes null `modified_by` | No HTTP principal; job lacks actor policy. | Supply explicit system actor along the job path. |
| CQL update leaves `modified_at` stale | Bypassed entity callbacks. | Bind and update audit metadata explicitly or use entity operations. |
| Created fields change on update | Broken entity lifecycle/is-new or saving partial entity. | Check mapping, ID/version mutations, and generated CQL. |
| `modified_at` mismatches `WRITETIME(title)` | Different sources and time units. | Do not treat as a bug by default; check timestamps/clocks. |
| Concurrent requests leave confusing audit fields | Lost updates, per-cell LWW, competing writers. | Use state/version protocols or dedicated audit events. |
| After timeout, `modified_at` changed twice | Retry repeated write and callbacks. | Review idempotency, retry policy, and request outcome handling. |
| Missing audit event after successful update | Dual-write between entity and audit table. | Design reconciliation/outbox and idempotent workflows. |
| Wrong tenant's actor appears | Broken context/authz, untrusted identity source, or shared mutable state. | Halt broken write path; investigate authz and context propagation. |
| Audit fields expire via TTL before primary data | Mis-scoped TTL / default TTL. | Align TTL policies with cell lifecycles. |

### Useful Metrics and Logs

- Rate of entity saves **missing an auditor**, by operation and service.
- Ratio of direct CQL writes bypassing repository/template callbacks.
- Count of requests rejected for missing actor or missing authorization.
- Optimistic-lock conflict rates and exhausted retries.
- Write timeouts with uncertain outcomes.
- Clock skew across service instances.
- Count of audit events awaiting reconciliation or backfill.
- Audit partition sizes and query/paging costs.

Never log sensitive credentials or raw tokens to "debug the actor"; use correlation IDs, permitted principal IDs, and properly access-controlled logs.

## 24. Implementation Checklist

1. **Reactive auditing properly enabled:** are configuration annotations and beans actually component-scanned?
2. **Right `AuditorAware`:** does `ReactiveAuditorAware<T>` match the entity's actor type?
3. **Context:** is Security Context present when the `Publisher` is subscribed?
4. **Authorization:** is the actor authorized for the target data/tenant?
5. **`isNew`:** are entities with app-assigned UUIDs accurately recognized as new?
6. **Annotation mapping:** do the four annotated fields have valid Cassandra/Java types?
7. **Created semantics:** do created fields remain preserved across updates?
8. **Modified semantics:** do modified fields update per policy even when saving existing entities?
9. **Bypass paths:** do all `@Query` UPDATEs, raw CQL, migrations, and jobs have explicit audit policies?
10. **Retries:** are there risks of write resubscription, unknown outcomes, or duplicate events?
11. **Concurrency:** is auditing ever confused with versioning/CAS?
12. **TTLs:** do audit timestamps have aligned lifetimes rather than expiring differently from source data?
13. **Audit trail:** is an immutable history with accurate actors needed across tables/systems?
14. **Integration tests:** have you verified Reactor Context principals and real Cassandra readbacks?
15. **Monitoring:** do metrics track missing actors, callback errors, and data divergence?

## 25. Practice Exercises

**Q1 — ReactiveAuditorAware.** Why should you avoid reading reactive users from `ThreadLocal`-based `SecurityContextHolder.getContext()`?

**Hint:** Reactor executes per subscription/context and can switch threads. Use reactive context sources such as `ReactiveSecurityContextHolder`.

**Q2 — Two Annotations.** How do `@CreatedBy` and `@LastModifiedBy` differ when an entity is updated multiple times?

**Hint:** Created holds the creating actor; modified holds the current update's actor via callbacks. They do not keep all historical actors.

**Q3 — Anonymous.** Is `isAuthenticated()` sufficient to exclude all anonymous principals in Spring Security?

**Hint:** Do not assume so. An anonymous token can be marked authenticated under framework rules; apply an explicit filtering policy.

**Q4 — UUIDs.** A new entity gets a UUID assigned before `save()`. Why might `createdAt` behave unexpectedly?

**Hint:** Some is-new strategies rely on non-null IDs. Inspect `Persistable`/version/is-new and entity lifecycle.

**Q5 — Raw CQL.** A service calls `CqlSession.executeAsync("UPDATE ...")`. Will auditing callbacks auto-populate `modifiedBy`?

**Hint:** No. Direct driver paths bypass Spring Data entity auditing. Enforce explicit audit policies in CQL/workflows.

**Q6 — Retries.** `repository.save(entity).retryWhen(...)` times out and retries. Can you conclude `modifiedAt` reflects strictly one write?

**Hint:** No. Resubscription can re-run callbacks and CQL; a timeout never proves the prior write did not apply.

**Q7 — Correctness.** If `modifiedBy` is populated cleanly, can you conclude two concurrent writers cannot cause lost updates?

**Hint:** No. Auditing is neither optimistic locking nor transaction isolation; use version/CAS for invariants.

**Q8 — TTL.** A row's TTL expires and the row disappears. Does Spring Data automatically write `modifiedBy="system:ttl"`?

**Hint:** No. TTL expiration is managed by Cassandra, not entity save callbacks.

**Q9 — Audit Log.** Can the current `modifiedBy` column answer "who made the three previous edits and what were the old values?"

**Hint:** No. You need a dedicated query-driven audit event/history table with dual-write handling.

**Q10 — Tenants.** When the actor is `user-205`, can you skip checking whether that user has permission to edit the current tenant's document?

**Hint:** No. Auditing identifies the actor; authorization protects access—they are independent responsibilities.

**Q11 — Metadata.** Must `@LastModifiedDate` and `WRITETIME(title)` always be equal?

**Hint:** No. One is populated by application auditing/date providers; the other is Cassandra's cell write timestamp, with different units and origins.

**Q12 — Background Jobs.** An ETL job has no WebFlux principal. How should you supply a proper actor?

**Hint:** Define a verified/controlled system actor and persist through an appropriate data path; never impersonate an HTTP user.

## Summary

**`@EnableReactiveCassandraAuditing`** enables auditing for supported reactive Spring Data Cassandra paths, while **`ReactiveAuditorAware<T>`** supplies the actor as a `Publisher`, typically from the **Reactor Security Context**. When entities carry `@CreatedBy`, `@CreatedDate`, `@LastModifiedBy`, and `@LastModifiedDate`, Spring Data populates creation/modification metadata during the entity save lifecycle—**provided configuration, callbacks, `isNew` state, and write paths all align**.

Remember three boundaries:

1. **Auditing is not authorization:** knowing who edited something does not prove they had permission for the document or tenant.
2. **Auditing is not an audit history or optimistic locking:** four fields on the current row neither record every change nor prevent lost updates; use event logs, LWT/CAS, or appropriate workflows when required.
3. **Auditing does not auto-run on all CQL:** raw driver queries, partial updates, migrations, TTL expirations, and operations outside Spring callbacks require explicit policies.

In distributed applications, govern **`isNew` rules, actor types, context propagation, retries/idempotency, partition keys, consistency, and TTLs**. Verify with `StepVerifier` and integration tests reading back from Cassandra, while monitoring missing-actor paths and concurrency issues. That turns auditing from a few convenient annotations into a trustworthy, long-lived data contract.
