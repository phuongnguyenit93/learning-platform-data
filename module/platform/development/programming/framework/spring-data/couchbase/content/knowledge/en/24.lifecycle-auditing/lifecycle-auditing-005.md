# @CreatedDate, @LastModifiedDate, @CreatedBy, and @LastModifiedBy in Spring Data Couchbase

In many business applications, a document must answer four questions: **when was it created**, **when was it last modified**, **who created it**, and **who last modified it**. If every controller or job sets these fields manually, data easily becomes inconsistent: HTTP users have an actor, background jobs leave the actor blank, an update forgets to update the timestamp, or a write command bypasses the service.

**Spring Data Couchbase auditing** lets you annotate metadata with `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy`. When enabled and routed through an appropriate Spring Data pipeline, the framework populates these fields while saving the entity. This represents the **metadata of the current document**; it does not automatically build an immutable history of every edit and does not authenticate or authorize users.

This lesson belongs to the **Lifecycle and Auditing** chapter of the `SPRING_DATA_COUCHBASE` module—building the Couchbase access layer with document mapping, repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection design, and imperative/reactive choices. We will cover everything from minimal configuration to actor security, CAS consistency, callback mechanics, testing, and operational boundaries.

## 1. What do the four annotations represent?

| Annotation | Question answered | Typical timing |
| --- | --- | --- |
| `@CreatedDate` | When was the entity created? | When the entity is detected as **new**. |
| `@LastModifiedDate` | When did the most recent save/update happen? | When the entity is detected as **being updated**; can also be set on creation. |
| `@CreatedBy` | Which actor created the entity? | When the entity is detected as new, if an auditor source is available. |
| `@LastModifiedBy` | Which actor performed the most recent modification/save? | On update; can also be set on creation depending on configuration. |

**The two date fields** are populated with timestamps by the auditing mechanism, defaulting to the application's current time. **The two By fields** require an *auditor* source returning the current actor, such as an authenticated user ID or a job's system principal.

Example event sequence:

```text
2026-11-25 09:00  User alice creates order::1001
  createdAt      = 09:00
  createdBy      = alice
  lastModifiedAt = 09:00    (if modifyOnCreate=true)
  lastModifiedBy = alice    (if modifyOnCreate=true)

2026-11-25 10:15  User bob confirms the order
  createdAt      = 09:00
  createdBy      = alice
  lastModifiedAt = 10:15
  lastModifiedBy = bob
```

The timestamps in this example are illustrative and independent of display timezone. Prefer storing timestamps as `Instant` and formatting them at the application edge for the user's timezone.

### Distinguishing from an audit trail

If Alice → Bob → Carol each modify a document, the final metadata only retains **the creator** and **the last modifier**. It does not automatically retain every intermediate edit:

```text
createdBy = alice
lastModifiedBy = carol

Cannot be inferred:
  which field did bob change?
  what was the value before the edit?
  who approved the operation?
  how many updates occurred?
```

If you need a full audit history, design **audit events**, an outbox, change-data capture, or an appropriate governance mechanism independent of these four annotations.

## 2. Auditing flow in the document save lifecycle

When a repository executes `save(entity)`, the pipeline can be summarized as:

```mermaid
flowchart TD
    A["Command/service with trusted principal"] --> B["Select bucket.scope.collection"]
    B --> C["Entity with @Id and @Version"]
    C --> D["Determine new vs. existing entity"]
    D --> E["Auditing callbacks / pre-conversion"]
    E --> F["Populate created*/lastModified* based on state"]
    F --> G["MappingCouchbaseConverter"]
    G --> H["Appropriate KV insert / replace / upsert"]
    H --> I{"Write succeeded?"}
    I -->|No| J["Report CAS / RBAC / timeout error"]
    I -->|Yes| K["Return entity and new CAS/metadata"]
```

The diagram illustrates the **business semantics**; it is not an absolute ordering guarantee among all application events, custom `EntityCallback`s, and auditing callbacks across every version. Modern Spring Data Couchbase includes `AuditingEntityCallback` integrating pre-convert and post-convert phases. If another callback depends on timestamps/actors being populated, check `Ordered` and run integration tests.

**Important:** auditing occurs inside the appropriate **Spring Data** mapping path, not as a trigger on Couchbase Server. A direct Java SDK client or SQL++ `UPDATE` knows nothing about your application's `AuditorAware`.

## 3. Sample entity with all four annotations

Suppose data resides at:

```text
bucket: shop
scope: commerce
collection: orders
```

Java entity:

```java
package example.shop.persistence;

import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.repository.Collection;
import org.springframework.data.couchbase.repository.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class AuditedOrder {

    @Id
    private String id;

    private String status;

    @Version
    private long version;

    @CreatedDate
    private Instant createdAt;

    @LastModifiedDate
    private Instant lastModifiedAt;

    @CreatedBy
    private String createdBy;

    @LastModifiedBy
    private String lastModifiedBy;

    public AuditedOrder() {}

    public AuditedOrder(String id, String status) {
        this.id = id;
        this.status = status;
    }

    public String getId() { return id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public long getVersion() { return version; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }
    public String getCreatedBy() { return createdBy; }
    public String getLastModifiedBy() { return lastModifiedBy; }
}
```

**Note on imports:**

- `@CreatedBy`, `@CreatedDate`, `@LastModifiedBy`, `@LastModifiedDate`, `@Version`, and `@Id` live in `org.springframework.data.annotation`.
- `@Document` lives in `org.springframework.data.couchbase.core.mapping`.
- Couchbase's `@Scope` and `@Collection` live in `org.springframework.data.couchbase.repository`. Do not confuse with `@Scope` defining Spring bean lifecycle.

A repository:

```java
package example.shop.persistence;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface AuditedOrderRepository
        extends CouchbaseRepository<AuditedOrder, String> {
}
```

Bucket `shop` comes from `CouchbaseClientFactory`/Spring Data configuration; the annotations select the scope/collection **inside the bucket**. This lesson assumes the scope and collection are provisioned, the account has read/write permissions, and the Spring context scans the repository.

### Stored JSON is only one representation

After creation, the document may have content similar to:

```json
{
  "_class": "example.shop.persistence.AuditedOrder",
  "status": "NEW",
  "createdAt": "2026-11-25T02:00:00Z",
  "lastModifiedAt": "2026-11-25T02:00:00Z",
  "createdBy": "user-123",
  "lastModifiedBy": "user-123"
}
```

This is a **conceptual example**, not a promise of a fixed JSON timestamp format. The converter, custom conversions, type mapper, and Spring Data version determine the exact storage format. Document key `order::1001` and CAS/expiry are separate metadata; `@Version` should not be treated as a business JSON counter.

## 4. Why is @Version especially important in Couchbase?

Official Spring Data Couchbase documentation explicitly notes **an entity needs a `@Version` field for auditing to reliably detect new entity creation**. Without a version field, an entity that already has an ID before saving may be treated by the framework as an update, preventing `@CreatedDate`/`@CreatedBy` from being populated as expected.

This is an easily overlooked detail because many systems pre-assign IDs:

```java
AuditedOrder order =
    new AuditedOrder("order::1001", "NEW");

repository.save(order);
```

Having an ID **does not mean** the document already exists in Couchbase. Version/CAS metadata lets Spring Data distinguish entity state beyond a simple `id != null` check.

### Couchbase @Version is CAS, not a counter

Couchbase uses **CAS (Compare-And-Swap)** to detect concurrent writes to a document. The `@Version long version` field maps to the corresponding CAS metadata. Never do:

```java
// Do not do this:
order.setVersion(order.getVersion() + 1);
```

Besides the sample entity having no setter, manually incrementing it violates semantics. CAS is an opaque document value, **not** guaranteed to increment sequentially from 0 to 1, 2, 3.

### Rules for new vs. existing entities

| Scenario | What to check |
| --- | --- |
| New entity with pre-assigned ID | Has `@Version`; framework detects initial creation properly. |
| Entity read from Couchbase and modified | Preserves read CAS/version; save can use optimistic locking. |
| Entity reconstructed by client from JSON without version | May be treated as new or exhibit unintended write behavior. |
| Copying entity between different collections | Source collection CAS must not be treated as target document CAS. |
| Direct SDK JSON write | Does not populate Spring Data audit metadata, even though server has CAS. |

**Do not use `@Version` as proof of authorization.** A user knowing an ID/CAS is not automatically permitted to update the document; permissions and tenant access must be verified in the service.

## 5. Enabling imperative auditing with @EnableCouchbaseAuditing

Spring configuration example:

```java
package example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableCouchbaseAuditing;

@Configuration
@EnableCouchbaseAuditing
public class CouchbaseAuditConfig {
}
```

The `@EnableCouchbaseAuditing` annotation activates auditing components for the corresponding Spring Data Couchbase path. However, **enabling the annotation does not automatically identify the actor**; if `@CreatedBy` and `@LastModifiedBy` are needed, you must provide an `AuditorAware<T>`.

Key attributes table:

| Attribute | Purpose | Default in modern Javadoc |
| --- | --- | --- |
| `auditorAwareRef` | Bean name of `AuditorAware<?>` providing the actor | Empty string, letting configuration auto-discover a matching bean. |
| `dateTimeProviderRef` | Bean name of `DateTimeProvider` used for timestamps | Empty string, using the default/matching time source. |
| `modifyOnCreate` | Whether to populate last-modified metadata on creation? | `true`. |
| `setDates` | Whether to automatically set auditing date fields? | `true`. |

These values are confirmed in `@EnableCouchbaseAuditing` 5.x/6.x Javadoc; check your actual dependency version if using an older release.

### Customizing explicitly

```java
@Configuration
@EnableCouchbaseAuditing(
    auditorAwareRef = "securityAuditor",
    dateTimeProviderRef = "auditTimeProvider",
    modifyOnCreate = false,
    setDates = true
)
public class StrictAuditConfig {
}
```

This example is an **alternative setup**, not something to declare alongside the default configuration above without reason. When `modifyOnCreate=false`, initial creation typically populates only created fields, leaving last-modified fields for subsequent updates. If the application expects all four fields populated from creation, keep `modifyOnCreate=true` (the default).

Do not set `modifyOnCreate=false` just because the name sounds “more accurate.” Define your API and reporting semantics clearly: whether “last modified” includes the initial creation operation or not.

## 6. AuditorAware<String>: obtaining the actor from a trusted source

`AuditorAware<T>` is an SPI in Spring Data Commons:

```java
public interface AuditorAware<T> {
    Optional<T> getCurrentAuditor();
}
```

The generic type `T` must be compatible with the type of `@CreatedBy` and `@LastModifiedBy` fields. In the sample entity, both fields are `String`, so use `AuditorAware<String>`.

### 6.1. Example with Spring Security

```java
package example.shop.config;

import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

@Configuration
public class ActorConfiguration {

    @Bean("securityAuditor")
    AuditorAware<String> securityAuditor() {
        return () -> Optional.ofNullable(
                SecurityContextHolder.getContext().getAuthentication()
            )
            .filter(Authentication::isAuthenticated)
            .filter(auth ->
                !(auth instanceof AnonymousAuthenticationToken)
            )
            .map(Authentication::getName)
            .filter(name -> !name.isBlank());
    }
}
```

This code illustrates an imperative Spring MVC application with **Spring Security** properly configured. It does not configure filter chains or authenticate requests on its own. In real systems, `Authentication.getName()` may be a mutable username; consider a **stable internal user ID** if long-term traceability is required.

### 6.2. Why not take the actor from the request body?

Unsafe approach:

```java
// Do not do this:
order.setCreatedBy(request.getCreatedBy());
order.setLastModifiedBy(request.getLastModifiedBy());
repository.save(order);
```

A client could claim to be `"admin"` or another user. When fields are populated by auditing from an authenticated principal, never allow clients to overwrite them via DTOs.

**`AuditorAware` is a metadata source, not a policy engine.** It answers who is interacting with the application; the service must still verify what this actor **is permitted to do** on the tenant/document.

### 6.3. When no user is logged in

`getCurrentAuditor()` is allowed to return `Optional.empty()`. That is reasonable when no actor exists or is known; never silently default to `"admin"` for unauthenticated requests.

For background jobs, use distinct actor identifiers:

```text
user:7841          // user action
service:billing    // service operation
job:order-repair   // controlled migration/repair
```

Select the actor **from a trusted job/service context** or verified service identity, rather than hardcoding a fake default actor for every request. If auditing fields are mandatory for all documents, define how missing auditors are handled and test job paths and service accounts.

## 7. Is AuditorAware required if only tracking dates?

**No.** Spring Data Commons states that entities needing only `@CreatedDate` and `@LastModifiedDate` do not require implementing `AuditorAware`. The framework can use the time source to populate dates when auditing is enabled and the proper pipeline runs.

Example:

```java
@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant modifiedAt;
```

Applications not yet managing user identities but needing consistent timestamps can start with these two fields.

However, **having no auditor** does not mean the framework infers a user from Couchbase credentials or IP addresses. The `@CreatedBy`/`@LastModifiedBy` fields require an actor source of the matching type.

## 8. Customizing timestamps with DateTimeProvider

Spring Data's default time source can be replaced with a `DateTimeProvider` bean:

```java
package example.shop.config;

import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;

@Configuration
public class AuditClockConfiguration {

    @Bean
    Clock auditClock() {
        return Clock.systemUTC();
    }

    @Bean("auditTimeProvider")
    DateTimeProvider auditTimeProvider(Clock auditClock) {
        return () -> Optional.of(Instant.now(auditClock));
    }
}
```

Register with:

```java
@EnableCouchbaseAuditing(
    auditorAwareRef = "securityAuditor",
    dateTimeProviderRef = "auditTimeProvider"
)
```

This annotation belongs on a `@Configuration` class; it is not a standalone Java statement.

### Benefits of Clock and DateTimeProvider

- Standardizes timestamps in UTC at the application layer.
- Easy to swap the clock for `Clock.fixed(...)` in tests.
- Avoids depending on the host machine's default timezone when creating `Instant`.
- Avoids flaky assertions like `createdAt == Instant.now()`, which race even within one JVM.

### Choosing the property type

Spring Data auditing supports standard Java temporal types such as `Instant`, several other `java.time` types, `Date`, and depending on configuration, numeric epoch types. With Couchbase, **verify your version's converter** to know the exact JSON representation persisted.

A consistent choice:

```java
@CreatedDate
private Instant createdAt;

@LastModifiedDate
private Instant lastModifiedAt;
```

For API responses, typically normalize to ISO-8601/UTC and convert timezones only at the presentation boundary. Do not mix timezone-less local date strings with `Instant` and compare them as equivalent units.

## 9. Creation: expectations for the four fields

Suppose configuration is:

```java
@EnableCouchbaseAuditing(
    auditorAwareRef = "securityAuditor",
    modifyOnCreate = true
)
```

And `securityAuditor` returns `user-alice`. A create command:

```java
AuditedOrder order =
    new AuditedOrder("order::" + java.util.UUID.randomUUID(), "NEW");

AuditedOrder stored = auditedOrderRepository.save(order);
```

With an entity having `@Version`, active auditing lifecycle, and a valid time provider, expect:

| Property | After creation |
| --- | --- |
| `id` | Chosen ID or generator-supplied ID. |
| `createdAt` | Populated with creation timestamp. |
| `lastModifiedAt` | Populated with initial save timestamp, because `modifyOnCreate=true`. |
| `createdBy` | `user-alice`. |
| `lastModifiedBy` | `user-alice`. |
| `version` | CAS/version value from the persisted document. |

Do not strictly assert `createdAt.equals(lastModifiedAt)` across every system if the provider may be invoked at two different instants or version mapping assigns differently. In tests with a fixed time provider, you can expect the exact same `Instant` when the configuration is controlled.

### Case of modifyOnCreate=false

If configured as:

```java
@EnableCouchbaseAuditing(modifyOnCreate = false)
```

then `lastModifiedAt` and `lastModifiedBy` may remain unset on creation, depending on the model/property types and auditing path. Use nullable types if semantics allow having no “last modified” prior to an update.

Do not place `@NotNull` on both last-modified fields in pre-save validation while enabling `modifyOnCreate=false` without adjusting the contract: valid creations will be blocked.

## 10. Updates: preserve creation fields, update modification fields

Suppose Bob updates an order created by Alice:

```java
AuditedOrder order = auditedOrderRepository
    .findById(orderId)
    .orElseThrow();

order.setStatus("CONFIRMED");

AuditedOrder updated = auditedOrderRepository.save(order);
```

Expected business invariants are typically:

```text
updated.createdAt      == original.createdAt
updated.createdBy      == original.createdBy
updated.lastModifiedAt >= original.lastModifiedAt
updated.lastModifiedBy == "user-bob"
```

`>=` is a temporal expectation **when clocks and time policies are consistent**; do not treat it as a database guarantee if application nodes experience clock skew or tests use fixed providers. Test using two controlled timestamps to avoid flaky assertions.

### Why not manually set createdBy on every save?

A common mistake:

```java
// Wrong auditing semantics:
order.setCreatedBy(currentUser);
order.setCreatedAt(Instant.now());
repository.save(order);
```

If every update overwrites `createdBy` or `createdAt`, the original creation history is lost. Use annotations/callbacks to distinguish new vs. existing; for high-security immutability requirements, add guards preventing DTOs or migrations from altering creation metadata.

### Save does not always imply a business change

A `save()` can happen even when `status` did not change, such as a batch job re-saving documents to normalize schema. Depending on the auditing pipeline, `lastModifiedAt` and CAS **can still change** even with no new business state transition.

If the business needs “when status changed,” use a dedicated field/event like `statusChangedAt` updated by the domain command rather than overloading `@LastModifiedDate` for every business meaning.

## 11. Auditing with Spring Data repositories and CouchbaseTemplate

Two basic imperative paths:

```java
// Repository
AuditedOrder result = auditedOrderRepository.save(order);

// Template
AuditedOrder resultFromTemplate = couchbaseTemplate
    .upsertById(AuditedOrder.class)
    .inScope("commerce")
    .inCollection("orders")
    .one(otherOrder);
```

Variables in the example are injected dependencies; `otherOrder` is a valid entity. On both paths when entity mapping and callbacks are properly registered, auditing participates in the corresponding lifecycle.

**Do not test only one path and assume all paths have auditing.** If a project constructs custom Templates, uses multiple buckets, or customizes converters, verify callback/auditing wiring for each actual Template.

### Bucket/scope/collection do not automatically switch actors

Scope/collection annotations only select the keyspace. Example:

```text
shop.commerce.orders
shop.archive.orders_history
```

If both locations store entities of the same type using the same `AuditorAware` source, metadata reflects the same current actor. **Correct keyspace routing and authorization must happen first**, because `AuditorAware` only populates the actor name and does not determine whether the user may access archive or another tenant.

## 12. Case where one actor belongs to multiple tenants

A user may manage two organizations:

```text
user:7841
  membership tenant-acme: READ, WRITE
  membership tenant-globex: READ
```

Storing only `createdBy="user:7841"` tells you who acted, but **lacks full tenant context**. You can add dedicated domain fields:

```java
private String tenantId;
private String createdVia;
```

These fields must be populated from a trusted context in the service after authorization; **never** assume `@CreatedBy` encodes tenant or permissions.

A safe log pattern:

```text
actorId    = user:7841
tenantId   = tenant-acme
operation  = CONFIRM_ORDER
documentId = order::1001
result     = SUCCESS
```

Audit logs can record actor/tenant appropriately while avoiding logging tokens or unnecessary sensitive payload data. With tenant-per-scope, the collection name `orders` alone is insufficient to infer the tenant; auditing callbacks are not responsible for verifying membership.

## 13. Reactive auditing: dedicated activation mechanism

For reactive Spring Data Couchbase, Javadoc provides:

```java
org.springframework.data.couchbase.repository.auditing.EnableReactiveCouchbaseAuditing
```

Configuration:

```java
package example.shop.reactive;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableReactiveCouchbaseAuditing;

@Configuration
@EnableReactiveCouchbaseAuditing(
    auditorAwareRef = "reactiveSecurityAuditor",
    modifyOnCreate = true
)
public class ReactiveAuditConfiguration {
}
```

This is a **choice for reactive infrastructure**, not an interchangeable import name. `@EnableReactiveCouchbaseAuditing` uses a `ReactiveAuditorAware<T>` bean instead of synchronous `AuditorAware<T>`.

When configuring both reactive and imperative repositories/Templates in one application, avoid unintentionally registering overlapping auditing beans and write integration tests for **each exact access path**.

### 13.1. ReactiveAuditorAware<String> with Spring Security

```java
package example.shop.reactive;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

import reactor.core.publisher.Mono;

@Configuration
public class ReactiveActorConfiguration {

    @Bean("reactiveSecurityAuditor")
    ReactiveAuditorAware<String> reactiveSecurityAuditor() {
        return () -> ReactiveSecurityContextHolder.getContext()
            .flatMap(context ->
                Mono.justOrEmpty(context.getAuthentication())
            )
            .filter(authentication ->
                authentication.isAuthenticated()
                && !(authentication instanceof AnonymousAuthenticationToken)
            )
            .map(Authentication::getName)
            .filter(name -> !name.isBlank());
    }
}
```

`ReactiveSecurityContextHolder` uses the Reactor context properly. Never read synchronous `SecurityContextHolder` inside a reactive pipeline and assume the principal stays intact across thread switches.

If no security context is present, the publisher may emit no actor. When business logic requires a mandatory actor, explicitly define how empty contexts and service identities are handled instead of falling back to a fake username for every request.

### 13.2. Subscription and callbacks

```java
reactor.core.publisher.Mono<AuditedOrder> saved =
    reactiveAuditedOrderRepository.save(order);
```

This snippet only constructs a publisher. To verify auditing, subscribe/consume:

```java
reactor.test.StepVerifier
    .create(reactiveAuditedOrderRepository.save(order))
    .assertNext(savedOrder -> {
        org.junit.jupiter.api.Assertions.assertNotNull(
            savedOrder.getCreatedAt()
        );
    })
    .verifyComplete();
```

This test snippet assumes the repository, entity, actor/date providers, and collection are ready. Because auditing runs via reactive callbacks, never treat an unsubscribed `Mono` as proof the write completed.

### 13.3. Avoid blocking and mutable ThreadLocal

If resolving the actor requires looking up permissions/IDs from another system, never make blocking HTTP calls inside `ReactiveAuditorAware`. Authenticate the principal in the reactive security layer and extract a stable ID from trusted claims; business authorization still belongs in the service.

With `retry()` or resubscription, the auditor may be queried again. Never generate random user IDs or side effects like emails/messages inside the auditor provider; simply return the actor matching the context.

## 14. Can CreatedBy and LastModifiedBy use a type other than String?

Yes. Spring Data auditing provides `AuditorAware<T>`, where `T` matches the annotated property type. Example:

```java
public record ActorRef(String id, String kind) {}
```

If using:

```java
@CreatedBy
private ActorRef createdBy;

@LastModifiedBy
private ActorRef lastModifiedBy;
```

then the auditor must return `AuditorAware<ActorRef>`, and Couchbase's converter must support mapping `ActorRef` in the desired format.

Key notes:

- Never store a full `Authentication` or an object containing passwords/tokens.
- For large user objects, store an **ID or minimal snapshot**, because user profile attributes can change.
- Created and last-modified fields should share consistent types with the auditor.
- For multi-tenancy, consider `actorId` plus separate tenant context rather than embedding mutable current permissions into potentially stale metadata.

**Practical recommendation:** use `String` or a clear audit value object for immutable IDs, avoiding unnecessary complex relationships in auditing fields.

## 15. Lost security context: when actor becomes null or empty

Symptoms:

```text
createdAt      = populated
lastModifiedAt = populated
createdBy      = null
lastModifiedBy = null
```

Common causes:

1. No `AuditorAware` bean exists or `auditorAwareRef` points to the wrong name.
2. No authentication exists in a background job.
3. Security context was lost across `@Async`/thread pools without configured context propagation.
4. Reactive path uses `AuditorAware` instead of `ReactiveAuditorAware` or lacks Reactor security context.
5. The bean returns `Optional.empty()`/`Mono.empty()` because no valid actor is present.
6. The auditor's data type does not match the annotated fields.

Distinguish **missing actor errors** from **unauthorized actor**. Having an actor does not prove write permission; a missing actor does not automatically fail a Couchbase write unless the application enforces such a rule.

### Handling background jobs

You can define a job context with a dedicated service principal, e.g., `job:nightly-reconciliation`, and record that audit metadata safely. An application-wide `AuditorAware<String>` bean must know when it is handling a user request versus a verified job; never blindly fall back to `"system"` for unauthenticated requests.

If an audit actor is mandatory for an operation, the service can explicitly reject commands when no actor is available before writing; test the exception path and avoid leaking tokens/principal details in logs.

## 16. Auditing cannot fix data written via direct SDK

Write paths to distinguish:

| Access path | Do auditing annotations run automatically? |
| --- | --- |
| `CouchbaseRepository.save(entity)` | Yes, when auditing is enabled and the repository uses the corresponding pipeline. |
| `CouchbaseTemplate.insertById/upsertById(entity)` | Yes, when Template/callbacks are properly configured. |
| `ReactiveCouchbaseRepository.save(entity)` | Uses reactive auditing callbacks when configured and the publisher is consumed. |
| `collection.upsert(id, JsonObject)` from Java SDK | **Does not automatically run** Spring Data auditing. |
| Direct SQL++ `UPDATE ... SET ...` | **Does not** run per-entity callbacks on the server. |
| Couchbase import/ETL/XDCR | **Does not** run a Spring application's JVM callbacks. |
| Server-side TTL expiry | Not a Spring Data save/delete; does not automatically update `lastModifiedAt`. |
| SQL++ finder or `findById` | Read operations; do not automatically “touch last modified.” |

If multiple clients/applications write to the same collection, auditing metadata produced solely by one Spring app cannot be treated as a global guarantee.

### Direct Java SDK bypass example

```java
var collection = cluster.bucket("shop")
    .scope("commerce")
    .collection("orders");

collection.upsert(
    "order::external",
    com.couchbase.client.java.json.JsonObject.create()
        .put("status", "NEW")
);
```

Couchbase Server writes the document and assigns CAS, but it has no awareness of which user logged into Spring Security on another JVM and does not populate `createdAt`/`createdBy`. If an import job requires those fields, the job must apply its own rules or route through a service using Spring Data auditing with proper actor/context.

## 17. Hand-written SQL++ statements can bypass auditing

A DML statement:

```sql
UPDATE `shop`.`commerce`.`orders` AS o
SET o.status = "CONFIRMED"
WHERE META(o).id = "order::1001";
```

executes in the Query Service on the server. It **does not automatically invoke** a Spring application's `BeforeConvertCallback` or `AuditingEntityCallback`.

If `lastModifiedAt`/`lastModifiedBy` must be updated, the layer issuing the DML must manage metadata within the same statement/transaction, e.g., **timestamp and actor values supplied by an authenticated server-side application**:

```sql
UPDATE `shop`.`commerce`.`orders` AS o
SET o.status = $newStatus,
    o.lastModifiedBy = $actorId,
    o.lastModifiedAt = $modifiedAt
WHERE META(o).id = $documentId;
```

This statement only illustrates the **responsibility** of the SQL++ path; `lastModifiedAt` formatting must match the application's converter/schema so Spring Data can read it back. Setting timestamps and actors in SQL++ does not automatically guarantee CAS, authorization, or full business rules; guard update conditions and concurrent requests.

### Post-write SQL++ queries and index consistency

A KV `findById` may see a new document immediately while a SQL++ finder by `status` does not yet see it due to index lag under default scan consistency. That does not prove auditing skipped timestamps. When debugging:

1. Read directly via KV in the right collection and inspect the JSON.
2. Verify keyspace and converter/type metadata.
3. Check indexes and the Query Service.
4. Only use `REQUEST_PLUS`/stronger consistency when tests/business rules require it, aware of the latency trade-off.

## 18. Auditing is not TTL or transactions

Easily confused concepts:

| Concept | Function | Does not replace |
| --- | --- | --- |
| `@CreatedDate` | Records creation time observed by framework | TTL/expiry. |
| `@LastModifiedDate` | Records last save/edit time through pipeline | Full audit trail. |
| `@CreatedBy` | Initial creating actor | Authentication and authorization. |
| `@LastModifiedBy` | Most recent modifying actor | Event log of all changes. |
| `@Version` | CAS/optimistic locking and new/existing detection | Business revision counter or transaction. |
| TTL/expiry | When the server deletes an expired document | `lastModifiedAt`. |
| Transaction | Atomicity guarantee for supported group of operations | Exactly-once email/broker delivery. |

For example, a session created at 09:00 expires at 09:30. `createdAt=09:00` does not expire the session; document expiry or a TTL policy is needed. When Couchbase deletes the session due to TTL, `lastModifiedAt` does not automatically update to 09:30.

### Regarding transactions

Auditing can participate when saving entities through supported Spring Data APIs, but having auditing **does not** mean multiple saves across collections form a transaction. With direct Java SDK transactions, Spring Data callbacks do not run automatically; if audit fields are needed, the handler must populate them or route through an appropriate layer.

Transaction logic can be retried; avoid external non-DB side effects inside `AuditorAware`, `DateTimeProvider`, or lifecycle callbacks. Providers should return recomputable/testable values without calling payments, emails, or emitting business events.

## 19. When should @LastModifiedDate reflect business changes?

There are two common interpretations:

1. **Persistence modification time:** “the most recent time the document was saved by the active pipeline.”
2. **Business transition time:** “the most recent time a business state transition occurred.”

Spring Data auditing tends to reflect **entity save/update time**. If a batch job re-saves documents to update schema metadata, `lastModifiedAt` may change even though no new business action occurred on the order.

If the business additionally needs “when was it confirmed,” use a dedicated field:

```java
private Instant confirmedAt;
```

Set it in the domain command when transitioning from `NEW` to `CONFIRMED`, rather than relying on `lastModifiedAt`. Similarly, `cancelledAt`, `paidAt`, and `shippedAt` represent explicit business milestones.

**Do not automatically send an “order updated” email simply because auditing updated `lastModifiedAt`**: migrations, retries, or saves without business state changes would trigger duplicate notifications.

## 20. Stable actor IDs and personal data

`createdBy`/`lastModifiedBy` data can outlive login sessions. Therefore consider:

- **Stable identifiers:** if usernames/emails can change, consider an internal user ID.
- **Minimization:** never store access tokens, JWTs, session cookies, password hashes, or sensitive credentials in documents.
- **Retention policies:** actor metadata may count as personal data; apply appropriate retention/anonymization rules.
- **Access control:** do not expose all audit metadata in every API if clients do not need it.
- **Tenancy:** storing an actor ID does not prove the actor held valid membership at write time if authorization was skipped.
- **Service accounts:** when a job acts on behalf of a user, consider distinguishing `initiatedBy` (user) from `executedBy` (service) when precise auditing is needed.

A single `@CreatedBy String` cannot represent an entire delegation chain or multi-step approval workflow.

## 21. Testing auditing: separating create and update

Unit testing `AuditorAware` only proves it returns the expected actor; proving the framework populates metadata on save requires **integration tests with a real repository/Template**.

A thorough test suite covers:

1. Provision a Couchbase test bucket, scope, and collection.
2. Enable `@EnableCouchbaseAuditing`.
3. Provide a test auditor provider returning scenario-controlled actors.
4. Provide a `DateTimeProvider` with controllable time.
5. Create a new entity **with a pre-assigned ID and `@Version`**.
6. Save and assert created/lastModified fields per `modifyOnCreate`.
7. Read JSON directly with the Couchbase SDK to cross-check persisted data.
8. Switch the test actor and timestamp, reload the entity, and update it.
9. Assert `createdAt/createdBy` remain unchanged while `lastModifiedAt/lastModifiedBy` change.
10. Trigger a concurrent update to confirm a CAS failure does not commit new modified metadata.

### 21.1. Controllable test providers

```java
import java.time.Instant;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;

public final class AuditTestContext {

    private final AtomicReference<String> actor =
        new AtomicReference<>("alice");

    private final AtomicReference<Instant> now =
        new AtomicReference<>(
            Instant.parse("2026-11-25T02:00:00Z")
        );

    public void use(String actorId, Instant timestamp) {
        actor.set(actorId);
        now.set(timestamp);
    }

    public AuditorAware<String> auditor() {
        return () -> Optional.ofNullable(actor.get());
    }

    public DateTimeProvider dates() {
        return () -> Optional.of(now.get());
    }
}
```

This is a **test utility**; never use a global mutable auditor in production. If multiple tests run in parallel, give each test its own context or isolate state; do not share one `AtomicReference` across concurrent test suites.

Example test configuration:

```java
@TestConfiguration
@EnableCouchbaseAuditing(
    auditorAwareRef = "testAuditor",
    dateTimeProviderRef = "testDates",
    modifyOnCreate = true
)
class AuditingTestConfiguration {

    @Bean
    AuditTestContext auditTestContext() {
        return new AuditTestContext();
    }

    @Bean("testAuditor")
    AuditorAware<String> testAuditor(AuditTestContext context) {
        return context.auditor();
    }

    @Bean("testDates")
    DateTimeProvider testDates(AuditTestContext context) {
        return context.dates();
    }
}
```

Import `org.springframework.boot.test.context.TestConfiguration`, `org.springframework.context.annotation.Bean`, `@EnableCouchbaseAuditing`, and the corresponding interfaces. If production config already enables auditing, **do not register two parallel auditing configurations in one `ApplicationContext`**; override or customize the existing configuration appropriately in tests.

### 21.2. Create and update assertions

```java
Instant t1 = Instant.parse("2026-11-25T02:00:00Z");
Instant t2 = Instant.parse("2026-11-25T03:00:00Z");

context.use("alice", t1);

String id = "it::order::" + java.util.UUID.randomUUID();
AuditedOrder created =
    repository.save(new AuditedOrder(id, "NEW"));

assertEquals(t1, created.getCreatedAt());
assertEquals("alice", created.getCreatedBy());

context.use("bob", t2);

AuditedOrder loaded = repository.findById(id).orElseThrow();
loaded.setStatus("CONFIRMED");
AuditedOrder updated = repository.save(loaded);

assertEquals(t1, updated.getCreatedAt());
assertEquals("alice", updated.getCreatedBy());
assertEquals(t2, updated.getLastModifiedAt());
assertEquals("bob", updated.getLastModifiedBy());
```

This snippet is an **illustrative test body**, assuming `context` and `repository` are injected, with JUnit's `assertEquals` statically imported. In a full test, add Testcontainers or a provisioned test server, bean configuration, cleanup, and an SDK oracle. Do not declare success solely because the returned entity matches if misconfiguration could be saving into the wrong scope/collection.

### 21.3. Independent oracle from Couchbase SDK

After saving via Spring Data:

```java
var stored = sdk.bucket("shop")
    .scope("commerce")
    .collection("orders")
    .get(id)
    .contentAsObject();

assertEquals("alice", stored.getString("createdBy"));
assertEquals("bob", stored.getString("lastModifiedBy"));
```

Verify timestamps by reading in the **actual format configured by the converter**, rather than hardcoding that the SDK always returns an ISO string. While direct SDK writes bypass auditing, using the SDK for *direct reads* provides a valuable oracle.

## 22. Testing edge cases

| Code | Scenario | Primary assertion |
| --- | --- | --- |
| A01 | Create entity with pre-assigned ID and `@Version` | `createdAt` and `createdBy` are populated. |
| A02 | Create with `modifyOnCreate=true` | `lastModifiedAt/By` are populated per configuration semantics. |
| A03 | Create with `modifyOnCreate=false` | Created fields have values, modified fields remain unset if not pre-set. |
| A04 | Update by a different actor | Created fields remain unchanged, modified fields update. |
| A05 | No `AuditorAware`, Date fields only | Dates populated by provider, no fake user generated. |
| A06 | Auditor returns empty | No fake actor persisted; test contract if fields are mandatory. |
| A07 | Missing `@Version` | Exposes new/update misdetection on create; test must not pass by accident. |
| A08 | Save stale entity, CAS conflict | Failed command does not commit new modified metadata. |
| A09 | Background job with service identity | Correct job actor recorded, never reuses old request user. |
| A10 | Reactive auditing | `StepVerifier` subscribes, actor resolved accurately from Reactor context. |
| A11 | Direct SDK write | Does not auto-populate the four fields. |
| A12 | SQL++ DML | Does not auto-trigger Spring Data auditing callbacks. |
| A13 | Legacy document migration | Preserved creation metadata or explicit backfill plan. |
| A14 | Two scopes/collections | Auditing operates on right keyspace without cross-tenant access. |
| A15 | Custom/multi-bucket Template | Callbacks and auditor actually wired to the Template in use. |

For tests mutating clock or actor state, avoid running concurrently against a shared mutable test context.

## 23. Challenges when updating legacy documents

A long-running collection may contain:

```json
{
  "status": "NEW"
}
```

Documents lack `createdAt`/`createdBy` because they were written before auditing was enabled. When adding annotations and reading them back:

- `createdAt` may be `null`; the framework cannot infer past creation times from the entity alone.
- `createdBy` may be unknown; never fabricate a specific user.
- The next save can populate modified fields, but that **does not** accurately backfill creation metadata.
- If version/CAS or schema mapping changed, pay attention to `isNew` detection during updates.

### Safe migration plan

1. Inventory documents missing audit fields.
2. Identify trusted sources for backfill (historical logs, event archives, import metadata).
3. Where no evidence exists, assign `unknown`/`imported` per explicit policy rather than claiming a real actor.
4. Choose snapshot/migration scripts with proper permissions; remember direct SDK/SQL++ bypasses callbacks.
5. Control version/CAS, TTL, and timestamp formats.
6. Test reading old/new entities with both repositories and the SDK.
7. Measure the count of remaining incomplete/invalid documents after migration.

**Do not use a new `@CreatedDate` to claim “when the document was originally created” when you only know the migration time.** If needed, separate `importedAt` from `createdAt` to preserve data meaning.

## 24. Consistency when saving multiple documents

Example: confirming an order and saving an audit event:

```java
repository.save(order);
auditRepository.save(event);
```

These two operations are **not automatically atomic**. The four annotations only populate metadata on their respective entities; they do not guarantee the event and order commit together, nor do they guarantee broker message delivery.

If audit events must never be lost, consider Couchbase transactions via supported APIs, an outbox, or a recoverable workflow. Avoid calling email/HTTP/brokers directly inside `AuditorAware` or callbacks, because transactions can retry and duplicate side effects.

### CAS and auditing on retry

If a save fails due to CAS:

- Do not emit an “updated” notification just because `LastModifiedDate` was populated on the in-memory entity.
- Do not retry by manually doing `version++`.
- Reload the document, re-check domain rules and permissions, reapply the business command, and save again with the fresh version.
- If a command ID exists, use idempotency to govern retries and outbox events.

Seeing `updated.getLastModifiedAt()` in the JVM does not prove the mutation committed if the save flow has not completed or threw an exception.

## 25. Production deployment checklist

- [ ] Entity has `@Version` for creation detection and optimistic locking support.
- [ ] Enabled `@EnableCouchbaseAuditing` or `@EnableReactiveCouchbaseAuditing` matching the API type.
- [ ] `@CreatedDate/@LastModifiedDate` fields use temporal types supported by the converter.
- [ ] `@CreatedBy/@LastModifiedBy` fields match generic `AuditorAware<T>`.
- [ ] `auditorAwareRef` explicitly configured when multiple auditor beans exist.
- [ ] Actor derived from trusted principal/service identity, never from request body.
- [ ] `AnonymousAuthenticationToken` and missing contexts handled intentionally.
- [ ] Background jobs use clear system/service identities, never falling back to fake users.
- [ ] Reactive paths use `ReactiveAuditorAware<T>` and Reactor security context.
- [ ] `modifyOnCreate` semantics aligned with reporting/audit model.
- [ ] `setDates` and `dateTimeProviderRef` controlled; tested with a fixed clock.
- [ ] Clients prevented from modifying created/modified metadata via DTOs.
- [ ] Auditing metadata is not confused with immutable history or audit events.
- [ ] Scope/collection/tenant authorization enforced before write commands.
- [ ] `CouchbaseTemplate`, repository, and multi-bucket paths covered by integration tests.
- [ ] Direct SDK/SQL++ DML/ETL have dedicated audit plans if used.
- [ ] `createdAt` not confused with TTL, and `lastModifiedAt` not confused with business transition time.
- [ ] CAS/conflict retries do not trigger uncommitted side effects.
- [ ] Legacy documents missing audit fields have a backfill and validation policy.
- [ ] Create/update tests use controllable actors and clocks, verified with an independent SDK oracle.
- [ ] No tokens/passwords/sensitive data logged or written into audit metadata.
- [ ] Verified Javadoc against the exact Spring Data Couchbase version in use.

## 26. Applied questions

**Question 1.** If using `@CreatedDate` and `@LastModifiedDate` without an `AuditorAware`, will it necessarily fail?

**Answer:** No. The two date annotations can use the auditing time source without a user auditor. Only `@CreatedBy/@LastModifiedBy` require an appropriate actor source.

**Question 2.** Why is `@Version` important for entities with pre-generated IDs?

**Answer:** Spring Data Couchbase uses version/CAS to reliably detect new vs. existing entities for auditing; having an ID alone is not enough to determine whether the document already exists.

**Question 3.** On initial creation, should `lastModifiedAt` be null?

**Answer:** Depends on the contract. `modifyOnCreate=true` (default) populates last-modified on creation; `false` reserves modified fields for subsequent updates.

**Question 4.** A user changed their username, yet `createdBy` still holds the old username. Did Spring Data update it wrong?

**Answer:** Not necessarily. Metadata is a snapshot/identifier at the time of writing. Store a stable user ID for long-term traceability, and resolve current display names through a dedicated identity service.

**Question 5.** A job calls SDK `collection.upsert(id, json)`. Why didn't `createdBy` appear?

**Answer:** Direct SDK calls do not run Spring Data auditing callbacks. The job must manage metadata itself or use a write path with auditing enabled.

**Question 6.** Does a SQL++ `UPDATE` modifying status automatically update `@LastModifiedDate`?

**Answer:** No. DML statements execute on the Query Service; if modified metadata is needed, the DML statement must update the fields explicitly in a compatible format.

**Question 7.** Can `@CreatedBy` replace tenant membership checks?

**Answer:** No. It records the actor provided by the auditor source; it does not grant permissions or prove that user may modify documents in that tenant.

**Question 8.** Why shouldn't `lastModifiedAt` be used as `paidAt`?

**Answer:** Saves for unrelated reasons can also update the modified timestamp; “paid” is a distinct business milestone.

**Question 9.** `ReactiveCouchbaseRepository.save(order)` returns a `Mono`, and the test has not subscribed yet. Can you conclude auditing was persisted?

**Answer:** No. You must subscribe/`StepVerifier` to execute the pipeline and inspect the resulting entity/JSON.

**Question 10.** A save populated `lastModifiedBy=bob` on the entity and then failed with a CAS error. Did Bob successfully modify it?

**Answer:** No. The in-memory entity holds metadata differing from committed state. Confirm the mutation succeeded and handle conflicts before recording business success.

## 27. Summary

Spring Data Couchbase's four auditing annotations answer **who created/modified** and **when created/modified** during the entity save lifecycle. They work when auditing configuration is enabled, an appropriately typed `AuditorAware` is provided for `By` fields, and writes flow through a supported Spring Data pipeline.

Key specifics to remember: **`@Version`/CAS plays a critical role in detecting new entities**, `modifyOnCreate` controls whether last-modified fields are populated on creation, `DateTimeProvider` enables controllable timestamps, and reactive flows require `@EnableReactiveCouchbaseAuditing` with `ReactiveAuditorAware`. Auditing **is not** authorization, TTL, transactions, or a full modification history; nor does it run automatically for direct Java SDK or SQL++ operations. Test create and update flows with controllable actors and clocks, and verify persistence in the target collection.

## References

1. [Spring Data Couchbase — Entity Modeling: Auditing](https://docs.spring.io/spring-data/couchbase/reference/6.0/couchbase/entity.html): the four annotations, `@Version`, `AuditorAware`, and entity examples.
2. [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html): the four annotations, timestamps, `AuditorAware`, and `ReactiveAuditorAware`.
3. [Spring Data Couchbase 6.1 — EnableCouchbaseAuditing](https://docs.spring.io/spring-data/couchbase/docs/6.1.x/api/org/springframework/data/couchbase/repository/auditing/EnableCouchbaseAuditing.html): `auditorAwareRef`, `dateTimeProviderRef`, `setDates`, and `modifyOnCreate`.
4. [Spring Data Couchbase 6.1 — EnableReactiveCouchbaseAuditing](https://docs.spring.io/spring-data/couchbase/docs/6.1.x/api/org/springframework/data/couchbase/repository/auditing/EnableReactiveCouchbaseAuditing.html): reactive auditing configuration and reactive actor source.
5. [Spring Data Couchbase 6.1 — AuditingEntityCallback](https://docs.spring.io/spring-data/couchbase/docs/6.1.x/api/org/springframework/data/couchbase/core/mapping/event/AuditingEntityCallback.html): callback integrating auditing across mapping phases.
6. [Spring Data Couchbase 6.1 — ReactiveAuditingEntityCallback](https://docs.spring.io/spring-data/couchbase/docs/6.1.x/api/org/springframework/data/couchbase/core/mapping/event/ReactiveAuditingEntityCallback.html): auditing in reactive lifecycles.
7. [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html): ordering, callback registration, and differences from application events.
8. [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): scope/collection routing and keyspace selection boundaries.
9. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): document keys, CAS, mutations, and differences when using the SDK directly.
