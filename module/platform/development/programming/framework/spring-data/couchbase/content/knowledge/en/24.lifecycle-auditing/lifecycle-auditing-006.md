# Enabling @EnableCouchbaseAuditing and Providing AuditorAware in Spring Data Couchbase

**Spring Data Couchbase auditing** automatically assigns “who created, who modified, when created, and when modified” metadata to an entity when save operations pass through Spring Data's mapping layer. For this feature to work, putting `@CreatedBy` or `@CreatedDate` on fields is **not enough**: you must enable auditing with `@EnableCouchbaseAuditing`, ensure an `AuditorAware<T>` bean supplies the right actor when tracking users, and verify the repository/`CouchbaseTemplate` pipeline is actually configured properly.

This is a configuration practice lesson in the **Lifecycle and Auditing** chapter of the `SPRING_DATA_COUCHBASE` module. The examples use an order-management application with Spring Security, Couchbase bucket/scope/collection, repositories, KV, SQL++, CAS, and reactive APIs. The focus is on **wiring, trusted principal sources, testing, and deployment pitfalls**, not merely defining the four annotations.

## 1. Conditions for auditing to work

A properly designed audited write path typically satisfies these conditions:

1. **Entity has metadata:** at least one field annotated with `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, or `@LastModifiedBy`.
2. **Activation configuration exists:** `@EnableCouchbaseAuditing` is processed in the Spring `ApplicationContext` for imperative paths; reactive has its own annotation.
3. **Matching auditor exists** when the two “By” fields are needed: an `AuditorAware<T>` bean returns an actor compatible with the field type.
4. **Mechanism to determine new vs. existing entities:** in Couchbase, `@Version` is essential for auditing to detect creation, especially when document keys are pre-assigned.
5. **Operation passes through the Spring Data mapping lifecycle:** `repository.save(entity)` or the corresponding Template path, not direct SDK JSON upserts.
6. **Correct keyspace and permissions:** repository/Template targets the right `bucket.scope.collection`, the Couchbase user has write permissions, and the business caller is authorized at the application layer.
7. **Real tests exist:** create/update operations set the right actor and timestamps and store the metadata in the document.

If any of these conditions is missing, you may see null `createdAt`, empty `createdBy`, overwritten metadata, or auditing running only on certain methods.

### Functional diagram

```mermaid
flowchart TD
    A["Request / Job / Command"] --> B["Authentication + Authorization"]
    B --> C["Trusted principal / service identity"]
    C --> D["AuditorAware or ReactiveAuditorAware"]
    A --> E["Service -> Repository / CouchbaseTemplate"]
    E --> F["New/existing entity based on mapping and @Version"]
    F --> G["Spring Data auditing callback"]
    D --> G
    H["DateTimeProvider / Clock"] --> G
    G --> I["Populate created*/lastModified* per configuration"]
    I --> J["MappingCouchbaseConverter"]
    J --> K["Couchbase KV mutation in target collection"]
    K --> L["CAS / result or exception"]
```

This diagram illustrates dependencies, **not** an exact timeline for all callbacks/events across all versions. Auditing may use pre-/post-convert callbacks; do not infer from the diagram alone that an asynchronous custom listener executes before commit.

## 2. Preparing an entity to observe results

Suppose the application configures bucket `shop` and needs to store orders in:

```text
shop.commerce.orders
```

Entity:

```java
package example.shop.order;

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
public class OrderDocument {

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

    public OrderDocument() {}

    public OrderDocument(String id, String status) {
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

Repository:

```java
package example.shop.order;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

**Easily confused imports:**

- `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy`, `@Version`: `org.springframework.data.annotation`.
- `@Document`: `org.springframework.data.couchbase.core.mapping`.
- Entity/repository `@Scope` and `@Collection`: `org.springframework.data.couchbase.repository`.
- `AuditorAware`: `org.springframework.data.domain.AuditorAware`.
- `@EnableCouchbaseAuditing`: `org.springframework.data.couchbase.repository.auditing.EnableCouchbaseAuditing`.

Do not confuse `@Scope` for selecting a Couchbase scope with `org.springframework.context.annotation.Scope` for Spring beans.

### Why include @Version?

Couchbase documentation explicitly states: **entities need `@Version` so creation is reliably detected by auditing**. A brand-new entity can very well already have a service-generated ID:

```java
new OrderDocument("order::1001", "NEW");
```

An ID being present on the object **does not prove** the key already exists in Couchbase. `@Version` in Couchbase carries CAS (Compare-And-Swap) semantics, not an application-incremented business revision number.

## 3. Simplest auditing activation with @EnableCouchbaseAuditing

Declare a Spring configuration class:

```java
package example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableCouchbaseAuditing;

@Configuration
@EnableCouchbaseAuditing
public class CouchbaseAuditingConfiguration {
}
```

This annotation tells Spring to register Couchbase's auditing infrastructure. The configuration class must be picked up by component scanning or imported into the application context. It does **not** replace Couchbase connection, bucket, repository scan, or permission configuration.

When an entity **only uses dates** such as `@CreatedDate` and `@LastModifiedDate`, Spring Data Commons allows auditing to work **without an `AuditorAware` bean**. When an entity uses `@CreatedBy` or `@LastModifiedBy`, an actor source must be configured for those two fields to hold meaningful values.

### Where should the configuration live?

In a Spring Boot application with `spring-boot-starter-data-couchbase`, you can place `@EnableCouchbaseAuditing` on a standalone `@Configuration` class as shown above. If your project already extends `AbstractCouchbaseConfiguration`, you can place the annotation on that configuration class. **Do not create a second `AbstractCouchbaseConfiguration` class** just to enable auditing, as that can duplicate Couchbase infrastructure.

If the application uses multiple buckets/custom Templates, verify which Template/repository actually receives auditing callbacks; having the annotation on one class does not prove manually constructed Template instances pass through the same pipeline.

## 4. What SPI is AuditorAware<T>?

Interface from Spring Data Commons:

```java
package org.springframework.data.domain;

public interface AuditorAware<T> {

    Optional<T> getCurrentAuditor();
}
```

`T` is the type of the **actor value stored in the entity**, not necessarily Spring Security's `Authentication` type. For `String createdBy` and `String lastModifiedBy` fields, use `AuditorAware<String>`.

Minimal implementation example for learning or testing:

```java
package example.shop.config;

import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.AuditorAware;

@Configuration
public class ExampleAuditorConfiguration {

    @Bean("exampleAuditor")
    AuditorAware<String> exampleAuditor() {
        return () -> Optional.of("demo-actor");
    }
}
```

To select the newly created bean:

```java
@Configuration
@EnableCouchbaseAuditing(auditorAwareRef = "exampleAuditor")
public class ExampleAuditingActivation {
}
```

**Only use “demo-actor” for demos/tests.** In production, hardcoding the same actor for every user destroys audit value. Do not deploy demo and production configurations simultaneously if both accidentally activate auditing.

### Why return Optional<T>?

`Optional.empty()` indicates no auditor is present. This can occur in background jobs, unauthenticated requests, or pipelines lacking a security context. Do not treat empty as equivalent to an authenticated user named `"anonymous"` permitted to write; those are two different semantics.

Decide according to business category:

- Public paths requiring a mandatory actor: reject unauthenticated commands **before saving**.
- Internal jobs with a service identity: use a trusted service identity.
- Imports where the original actor is unknown: store `unknown/imported` under an explicit policy if acceptable; never fabricate a real username.

## 5. Supplying AuditorAware from Spring Security

For imperative/Spring MVC applications, the authenticated principal is typically placed by Spring Security in the request thread's `SecurityContextHolder`. Configuration:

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
public class SecurityAuditorConfiguration {

    @Bean("securityAuditor")
    AuditorAware<String> securityAuditor() {
        return () -> Optional.ofNullable(
                SecurityContextHolder.getContext()
                    .getAuthentication()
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

Activation:

```java
package example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableCouchbaseAuditing;

@Configuration
@EnableCouchbaseAuditing(
    auditorAwareRef = "securityAuditor"
)
public class OrderAuditActivation {
}
```

These are **two cooperating configuration classes**: the first declares the auditor bean, and the second points auditing to that bean. You can also place both the bean and the annotation on the same class, as long as auditing infrastructure is not registered multiple times.

### Reading Authentication semantics carefully

- `isAuthenticated()` is a necessary check, yet an `AnonymousAuthenticationToken` can also report `isAuthenticated() == true`; hence you must filter out anonymous tokens or authenticate per your security policy.
- `getName()` may return a username, email, or principal name depending on the authentication provider. It is **not guaranteed to be an immutable user ID**.
- If your domain requires long-term traceability, extract an authenticated internal ID from an application-controlled principal type, and never store full tokens/JWTs in Couchbase.
- `AuditorAware` **records who**, and does not authorize **who may edit which document**.

### Example using a custom principal

Suppose the Spring Security principal is:

```java
public record ShopPrincipal(
    String userId,
    String displayName
) {}
```

If authentication actually contains `ShopPrincipal`, extract the ID with a type check:

```java
@Bean("stableUserAuditor")
AuditorAware<String> stableUserAuditor() {
    return () -> Optional.ofNullable(
            SecurityContextHolder.getContext()
                .getAuthentication()
        )
        .filter(Authentication::isAuthenticated)
        .filter(auth ->
            !(auth instanceof AnonymousAuthenticationToken)
        )
        .map(Authentication::getPrincipal)
        .filter(ShopPrincipal.class::isInstance)
        .map(ShopPrincipal.class::cast)
        .map(ShopPrincipal::userId);
}
```

This example **depends on your application's principal structure**, not a built-in Spring Security type. Ensure the `stableUserAuditor` bean is selected instead of `securityAuditor` if you want to store the stable ID.

## 6. Never take createdBy/lastModifiedBy from the request body

A dangerous DTO:

```java
public record CreateOrderRequest(
    String status,
    String createdBy,
    String lastModifiedBy
) {}
```

If the service copies `createdBy` straight from the client, a user can claim to be `"administrator"`. A safer approach:

```java
public record CreateOrderRequest(String status) {}
```

The service is responsible for:

1. Authenticating and authorizing the request.
2. Checking membership and allowed scope/tenant.
3. Constructing the business entity.
4. Saving via repository/Template.
5. Letting auditing read the actor from a trusted context.

**Never use auditing as a security barrier.** Even when `createdBy` has a valid username, the service must still ensure the user has permission to write to `shop.commerce.orders` and the target tenant.

## 7. Full @EnableCouchbaseAuditing configuration

Javadoc exposes four primary attributes:

| Attribute | Type | Default | Role |
| --- | --- | --- | --- |
| `auditorAwareRef` | `String` | `""` | Bean name of `AuditorAware<?>` providing the actor. |
| `dateTimeProviderRef` | `String` | `""` | Bean name of `DateTimeProvider` providing timestamps. |
| `setDates` | `boolean` | `true` | Whether to auto-populate creation/modification dates. |
| `modifyOnCreate` | `boolean` | `true` | Whether to mark last-modified on initial creation. |

Explicit configuration:

```java
package example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableCouchbaseAuditing;

@Configuration
@EnableCouchbaseAuditing(
    auditorAwareRef = "securityAuditor",
    dateTimeProviderRef = "auditTimeProvider",
    setDates = true,
    modifyOnCreate = true
)
public class ProductionAuditingConfiguration {
}
```

Two beans named `securityAuditor` and `auditTimeProvider` must exist. If a bean with the right name/type is missing, context startup may fail or auditing will not behave as expected; do not ignore startup errors.

### Meaning of modifyOnCreate

With `modifyOnCreate=true`, new entities typically get both created and last-modified metadata. With `false`, modified fields remain empty until the first update.

| Command | `modifyOnCreate=true` | `modifyOnCreate=false` |
| --- | --- | --- |
| Create | Populates `created*`; also populates `lastModified*` if actor/date are available. | Populates `created*`; `lastModified*` typically left blank. |
| Update | Populates new `lastModified*`, preserves old `created*`. | Same. |

If you put `@NotNull` on `lastModifiedAt` while setting `modifyOnCreate=false`, review your validation contract: a valid new entity will lack the modified field.

### When to use setDates=false?

`setDates=false` disables auditing's automatic date population. It does not mean Couchbase automatically substitutes server time; if dates are needed, the application must provide another mechanism. This option is for systems wanting to **control timestamps at another boundary**, provided semantics stay consistent across all write paths.

Do not set `setDates=false` just to “optimize performance” and leave `@CreatedDate` permanently null.

## 8. DateTimeProvider and Clock for testable timestamps

Spring Data Commons uses `DateTimeProvider` to supply temporal values; by default it uses `CurrentDateTimeProvider`. You can replace it with a bean:

```java
package example.shop.config;

import java.time.Clock;
import java.time.Instant;
import java.util.Optional;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.auditing.DateTimeProvider;

@Configuration
public class AuditTimeConfiguration {

    @Bean("auditClock")
    Clock auditClock() {
        return Clock.systemUTC();
    }

    @Bean("auditTimeProvider")
    DateTimeProvider auditTimeProvider(
            @org.springframework.beans.factory.annotation.Qualifier(
                "auditClock"
            ) Clock clock) {

        return () -> Optional.of(Instant.now(clock));
    }
}
```

For cleaner code, import `@Qualifier` at the top of the file and write `@Qualifier("auditClock") Clock clock`. In the snippet above, the fully-qualified annotation highlights selecting a specific Clock bean when the context contains multiple Clocks.

Benefits of `Clock`:

- Enforces UTC time across the application.
- Tests can swap in `Clock.fixed(...)` or a controllable `DateTimeProvider`.
- Avoids asserting exact `Instant.now()` equality at assertion time.
- Distinguishes the timestamp recorded by the application from Couchbase Server commit time.

Do not switch to `LocalDateTime.now()` and treat it as UTC if the JVM timezone is not pinned. `Instant` is suited for storing absolute instants; timezone formatting belongs in the API/UI layer.

### Why not take dates from the HTTP request?

Clients can send forged timestamps. For creation/modification auditing, timestamps should come from a system-controlled source. If the business has a user-selected timestamp (such as `requestedDeliveryDate`), that is a **different** business field rather than a replacement for `createdAt`.

## 9. Multiple AuditorAware beans: disambiguate explicitly with auditorAwareRef

A large application may have two identity sources:

```text
securityAuditor   -> user ID from Spring Security
systemJobAuditor  -> job/service identifier
```

If two beans of type `AuditorAware<String>` exist in the context and you do not specify the auditor, wiring can become ambiguous or fail/pick the wrong bean depending on configuration. Specify explicitly:

```java
@EnableCouchbaseAuditing(
    auditorAwareRef = "securityAuditor"
)
```

**Do not solve this with a global mutable `currentActor` bean.** Under concurrent requests, a singleton field can be overwritten by another thread, causing user A's audit trail to record user B.

### Should you use one bean or multiple beans?

For an application handling both HTTP requests and background jobs:

- Prefer one policy that resolves the actor from a **trusted context per entrypoint type**.
- For HTTP, obtain the principal from the security context.
- For jobs, use a known service/job identity passed via explicit context propagation or inside the domain command where appropriate.
- If audit data must distinguish “who initiated” from “which service executed,” use dedicated domain fields `initiatedBy` and `executedBy` instead of overloading `@LastModifiedBy` with both.

In separate modules/connections, two different auditor configurations may be warranted, but verify each repository/Template uses the right auditing infrastructure. Do not enable multiple overlapping `@EnableCouchbaseAuditing` configurations assuming they automatically match auditors by entity package.

## 10. Hands-on example: creating and updating an order

Assume `securityAuditor` returns `user-alice` and `modifyOnCreate=true`.

### Creation

```java
String id = "order::" + java.util.UUID.randomUUID();
OrderDocument order = new OrderDocument(id, "NEW");

OrderDocument saved = orderRepository.save(order);
```

Expected values after successful save:

| Field | Value |
| --- | --- |
| `createdBy` | `user-alice`. |
| `lastModifiedBy` | `user-alice` (since `modifyOnCreate=true`). |
| `createdAt` | Timestamp returned by the provider on creation. |
| `lastModifiedAt` | Modified timestamp on creation if enabled. |
| `version` | Document CAS/metadata after save. |

### Update by a different user

Later, `securityAuditor` returns `user-bob`:

```java
OrderDocument loaded = orderRepository
    .findById(id)
    .orElseThrow();

loaded.setStatus("CONFIRMED");

OrderDocument updated = orderRepository.save(loaded);
```

Invariants to test:

```text
createdBy(created)         == "user-alice"
createdBy(updated)         == "user-alice"
lastModifiedBy(updated)    == "user-bob"
createdAt(updated)         == createdAt(created)
lastModifiedAt(updated)    returned by auditTimeProvider on update
```

Avoid asserting `lastModifiedAt(updated) > lastModifiedAt(created)` using wall-clock time or relying on absolute ordering across hosts; for deterministic tests, use a controllable provider with two distinct `Instant` values.

### Save succeeding vs. callback having run

If the auditing callback populated `lastModifiedBy` on the in-memory JVM object, yet the mutation failed due to CAS, **do not record that Bob successfully updated the document**. Only once the save operation completes per the API is the state considered committed.

## 11. Configuring the actor in background jobs

A batch job syncing order statuses may run without an HTTP security context:

```java
@Scheduled(cron = "0 0 2 * * *")
public void syncOrders() {
    // ...
}
```

If `AuditorAware` only reads `SecurityContextHolder`, it will likely return `Optional.empty()` inside the job. Several strategies exist:

1. Route the job through a service command with a verified **service principal** supplying explicit context.
2. Have a job execution layer attach an identifier like `job:nightly-order-sync` and propagate it along a controlled call path.
3. Use a separate `executedByService` metadata field if you do not want to mix human user actors with technical agents.
4. For migrations where the original creator is unknown, separate `importedBy/importedAt` from true `createdBy/createdAt`.

Avoid unsafe shortcuts:

```java
// Do not do this: falling back to admin for every identity-less request.
return Optional.of("admin");
```

That makes unauthenticated requests and legitimate jobs both look like they were executed by an admin.

### Async and task executors

In imperative Spring Security, `SecurityContextHolder` typically relies on `ThreadLocal`. When crossing `@Async`, executors, schedulers, or callbacks on other threads, context is not automatically preserved under every setup.

You can use Spring Security-supported context-propagation adapters, such as `DelegatingSecurityContextExecutor`, with proper permission governance for your app. Never store an `Authentication` in a static/singleton variable and reuse it across tasks.

**Mandatory test:** two concurrent tasks with different actors must never overwrite each other's `createdBy/lastModifiedBy`.

## 12. Separating “document modified” time from “business event” time

`@LastModifiedDate` generally reflects **the last entity save/update via Spring Data**, not necessarily a specific business event.

Examples:

- Changing `status=CONFIRMED` is a business transition.
- Running a migration to reformat a field while keeping `status` unchanged may still update `lastModifiedAt`.
- Re-saving an unchanged document via some save paths can change CAS/auditing metadata.
- Retries or failed updates must not count as committed business transitions.

If you need the confirmation timestamp:

```java
private Instant confirmedAt;
```

manage it in the domain command. If you need full history, use audit events/outbox or an event stream rather than just these four current-state fields.

### Auditing does not replace authorization

`createdBy` is actor info returned by a provider, not proof the user has permission to act. The service must check membership, ownership, and tenant permissions before choosing a scope/collection or calling a repository.

## 13. Reactive: must enable a dedicated annotation

Spring Data Couchbase provides the reactive path with:

```java
org.springframework.data.couchbase.repository.auditing.EnableReactiveCouchbaseAuditing
```

Example:

```java
package example.shop.reactive;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableReactiveCouchbaseAuditing;

@Configuration
@EnableReactiveCouchbaseAuditing(
    auditorAwareRef = "reactiveSecurityAuditor",
    modifyOnCreate = true
)
public class ReactiveCouchbaseAuditConfiguration {
}
```

Instead of `AuditorAware<T>`, reactive uses:

```java
org.springframework.data.domain.ReactiveAuditorAware<T>
```

It returns `Publisher<T>`; `Mono<T>` is a compatible implementation.

**Do not just swap the repository type to `ReactiveCouchbaseRepository` and assume a synchronous `AuditorAware` bean will automatically work with reactive pipelines.** Enable reactive auditing properly and provide a reactive auditor.

### ReactiveAuditorAware example with Spring Security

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
public class ReactiveSecurityAuditorConfiguration {

    @Bean("reactiveSecurityAuditor")
    ReactiveAuditorAware<String> reactiveSecurityAuditor() {
        return () -> ReactiveSecurityContextHolder.getContext()
            .flatMap(context ->
                Mono.justOrEmpty(context.getAuthentication())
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

`Mono.justOrEmpty(...)` guards against a context lacking an `Authentication`. `ReactiveSecurityContextHolder` relies on the proper Reactor context rather than guessing a principal from `ThreadLocal` across shifting threads.

When no actor is present, the publisher emits no element; business logic must decide whether to allow the operation or reject the command upfront.

### Testing with a subscriber

```java
import reactor.test.StepVerifier;

StepVerifier.create(
        reactiveOrderRepository.save(
            new OrderDocument("order::" + java.util.UUID.randomUUID(), "NEW")
        )
    )
    .assertNext(saved -> {
        org.junit.jupiter.api.Assertions.assertNotNull(
            saved.getCreatedAt()
        );
    })
    .verifyComplete();
```

This example belongs **inside a test with reactive repository, collection, and auditing configuration prepared**. `StepVerifier` requires the `reactor-test` dependency. Creating a `Mono` without subscribing does not prove the DB write finished.

## 14. Reactive context and losing the principal

A pipeline can switch schedulers, run in parallel, or process concurrent requests. Never put the actor in a mutable singleton:

```java
// Unsafe for concurrent requests:
currentUser = request.userId();
repository.save(order).subscribe();
```

If `currentUser` is a shared field, request B can overwrite request A before the auditing callback executes.

Right design:

- Reactive Spring Security populates `SecurityContext` in the Reactor context.
- `ReactiveAuditorAware` reads identity via `ReactiveSecurityContextHolder`.
- The service checks authorization before DB operations.
- When assembling pipelines manually, do not drop context across unmanaged subscription boundaries.
- If the actor is a service/job identity, propagate it intentionally via context or system command rather than falling back to a global mutable variable.

In tests, run two pipelines with distinct principals and assert each document's `createdBy`. Do not test only a single sequential flow and assume concurrency safety.

## 15. Do SQL++ and direct SDK go through auditing?

**Not every Couchbase operation passes through the Spring Data lifecycle.**

| Write path | Default Spring Data auditing |
| --- | --- |
| `CouchbaseRepository.save(entity)` | Applied if auditing is enabled and entity mapping/callbacks are configured. |
| `CouchbaseTemplate.upsertById(Entity.class)...one(entity)` | Applied through entity lifecycle; verify custom Templates. |
| `ReactiveCouchbaseRepository.save` | Uses reactive auditing when configured and the publisher is consumed. |
| Java SDK `collection.upsert(id, JsonObject)` | **Does not automatically run** Spring Data `AuditorAware`/entity callbacks. |
| Direct SQL++ `UPDATE`/`INSERT` | **Does not automatically run** auditing callbacks per document on the server. |
| Import, ETL, XDCR | Does not run a Spring JVM's auditing unless routed through that app. |
| Server-side TTL/expiry deletion | Not a Spring Data `save`, does not update `lastModifiedAt`. |

SDK example:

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

Couchbase Server generates CAS metadata for the document, yet **has no knowledge of the principal logged into the Spring app**. If import jobs or SDK transactions need audit fields, implement explicit logic on that write path rather than expecting entity annotations to affect the server.

### SQL++ UPDATE with explicit metadata

```sql
UPDATE `shop`.`commerce`.`orders` AS o
SET o.status = $status,
    o.lastModifiedBy = $actorId,
    o.lastModifiedAt = $modifiedAt
WHERE META(o).id = $documentId;
```

This SQL++ path must obtain `$actorId` and `$modifiedAt` from trusted sources. Ensure the JSON format matches your converter, and add permission/CAS/tenant conditions where business rules demand. A SQL++ statement does not automatically enforce optimistic locking merely because the Java entity has `@Version`.

## 16. Auditing across multiple buckets, scopes, and collections

If a system has:

```text
shop-live.commerce.orders
shop-audit.operations.audit_events
shop-archive.history.orders
```

separate two concerns:

- **Selecting keyspace:** via repository/Template/ClientFactory, `@Scope/@Collection`, `withScope/withCollection`, or fluent API.
- **Selecting actor:** via `AuditorAware<T>`/`ReactiveAuditorAware<T>` in the Spring context.

The same auditor can be shared across multiple repositories. However, that does not verify the user has read/write permission on every collection. With multi-tenant routing, the service must authorize the tenant and choose the right keyspace **before saving**.

### Custom Templates may need wiring checks

If a project builds extra `CouchbaseTemplate` beans for archive/audit buckets, do not rely on a single integration test on the default bucket's repository to claim auditing works on every Template. Write independent tests per Template/repository and inspect raw JSON in the exact `bucket.scope.collection`.

When copying an entity from live to archive while preserving `createdAt/createdBy`, clarify semantics: should the archive record the **original creator** or the **actor performing the archival**? Those are two different meanings and may warrant separate `archivedBy/archivedAt` fields instead of overwriting creation info.

## 17. Auditing, CAS, and conflict handling

When two users update an order concurrently:

```text
Alice reads CAS=A
Bob reads CAS=A

Alice saves -> succeeds, CAS=B
Bob saves with CAS=A -> OptimisticLockingFailure
```

During Bob's failed save, the auditing callback **may already have populated `lastModifiedBy=bob` on the in-memory object**. Never conclude from this that Bob successfully updated the document.

Safe rules:

1. Catch and classify optimistic locking errors.
2. Reload the entity with its new CAS.
3. Re-check business invariants and authorization.
4. Reapply the command, then save with bounded retries.
5. Never manually increment `version` like a counter.
6. Never send emails/broker messages merely because the auditor/callback ran; external side effects can duplicate or fire before commit.

Auditing does not create multi-document transactions and does not guarantee once-only message delivery. When audit events are mandatory, use transactions/outbox or an appropriate recoverable workflow.

## 18. Testing: from bean wiring to real data in Couchbase

A test suite that only calls `securityAuditor().getCurrentAuditor()` and asserts `"alice"` is insufficient. Verify:

- Spring registered the auditing infrastructure properly.
- `auditorAwareRef` points to the right bean without ambiguity when multiple `AuditorAware` beans exist.
- The entity has `@Version` and new/existing detection works accurately.
- Repositories/Templates execute Spring Data callbacks.
- Persisted JSON in the **target collection** contains expected metadata.
- Created values stay intact across updates; modified values change with actor/time.
- No fake actor appears in jobs or unauthenticated requests.

### 18.1. AuditorAware unit test

Example with Spring Security Test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;

class SecurityAuditorUnitTest {

    @Test
    void usesAuthenticatedPrincipalName() {
        try {
            var auth = new UsernamePasswordAuthenticationToken(
                "user-alice",
                "unused",
                java.util.List.of()
            );
            SecurityContextHolder.getContext()
                .setAuthentication(auth);

            var auditor = new SecurityAuditorConfiguration()
                .securityAuditor();

            assertEquals(
                Optional.of("user-alice"),
                auditor.getCurrentAuditor()
            );
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

This tests the provider's Java logic on a single thread with a known authentication. It does **not** prove Spring Data repositories invoke the callback.

**Note:** this example assumes a unit test in the same package or with access to package-private bean methods. For cross-package setups, extract a public provider class for testing or use a Spring test context instead of calling configuration methods directly.

### 18.2. Testing missing auditor

```java
@Test
void anonymousDoesNotBecomeAuditUser() {
    SecurityContextHolder.clearContext();

    var auditor = new SecurityAuditorConfiguration()
        .securityAuditor();

    org.junit.jupiter.api.Assertions.assertTrue(
        auditor.getCurrentAuditor().isEmpty()
    );
}
```

Ensure tests do not leak security context state from earlier tests. Add another test setting `AnonymousAuthenticationToken` and assert it likewise does not become a valid actor.

### 18.3. Integration testing with controllable actor and clock

One way to build test time/actor providers:

```java
import java.time.Instant;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;

public final class MutableAuditTestSource {

    private final AtomicReference<String> actor =
        new AtomicReference<>("alice");

    private final AtomicReference<Instant> time =
        new AtomicReference<>(
            Instant.parse("2026-11-25T02:00:00Z")
        );

    public void set(String newActor, Instant newTime) {
        actor.set(newActor);
        time.set(newTime);
    }

    public AuditorAware<String> actorProvider() {
        return () -> Optional.ofNullable(actor.get());
    }

    public DateTimeProvider timeProvider() {
        return () -> Optional.ofNullable(time.get());
    }
}
```

Test configuration can register:

```java
@TestConfiguration
@EnableCouchbaseAuditing(
    auditorAwareRef = "testAuditor",
    dateTimeProviderRef = "testClock",
    modifyOnCreate = true
)
class AuditTestBeans {

    @Bean
    MutableAuditTestSource source() {
        return new MutableAuditTestSource();
    }

    @Bean("testAuditor")
    AuditorAware<String> testAuditor(MutableAuditTestSource source) {
        return source.actorProvider();
    }

    @Bean("testClock")
    DateTimeProvider testClock(MutableAuditTestSource source) {
        return source.timeProvider();
    }
}
```

This snippet runs in a test environment with the corresponding imports for `@TestConfiguration`, `@Bean`, and `@EnableCouchbaseAuditing`. **Do not enable both production and test auditing configurations simultaneously** in the same context if they conflict. Replace or design the test context with one clear auditing configuration.

If tests run in parallel, a shared `AtomicReference` source can mix actors/timestamps across tests. Create isolated contexts or disable parallelism for tests sharing mutable state.

### 18.4. Assertions after create/update

Assuming `source` and `repository` are in the test context:

```java
Instant t1 = Instant.parse("2026-11-25T02:00:00Z");
Instant t2 = Instant.parse("2026-11-25T03:00:00Z");

source.set("alice", t1);

String id = "it::audit::" + java.util.UUID.randomUUID();
OrderDocument created =
    repository.save(new OrderDocument(id, "NEW"));

assertEquals(t1, created.getCreatedAt());
assertEquals("alice", created.getCreatedBy());
assertEquals("alice", created.getLastModifiedBy());

source.set("bob", t2);

OrderDocument loaded = repository.findById(id).orElseThrow();
loaded.setStatus("CONFIRMED");

OrderDocument updated = repository.save(loaded);

assertEquals(t1, updated.getCreatedAt());
assertEquals("alice", updated.getCreatedBy());
assertEquals(t2, updated.getLastModifiedAt());
assertEquals("bob", updated.getLastModifiedBy());
```

This is an **illustrative test body**, assuming `assertEquals` is imported from JUnit, the entity uses matching fields, the test bucket/scope/collection are provisioned, and Spring Data auditing is active. Use unique IDs and cleanup so stale documents do not distort `isNew` detection.

### 18.5. Independent oracle using the Java SDK

After calling the repository, read JSON directly:

```java
var raw = cluster.bucket("shop")
    .scope("commerce")
    .collection("orders")
    .get(id)
    .contentAsObject();

assertEquals(
    "alice",
    raw.getString("createdBy")
);
assertEquals(
    "bob",
    raw.getString("lastModifiedBy")
);
```

The SDK serves as an **independent read oracle**, catching cases where a repository writes to the wrong collection and reads from the same wrong collection so tests mistakenly pass. For timestamps, check the actual format stored by your converter; never assume the SDK always yields ISO-8601 strings across every Spring Data version.

## 19. Testing reactive auditors with the right context

Reactive tests must attach the principal to the Reactor context or use appropriate Spring Security test support.

Conceptual example:

```java
Mono<OrderDocument> result =
    reactiveOrderRepository.save(order)
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(
                new UsernamePasswordAuthenticationToken(
                    "reactive-alice",
                    "unused",
                    java.util.List.of()
                )
            )
        );

StepVerifier.create(result)
    .assertNext(saved ->
        assertEquals("reactive-alice", saved.getCreatedBy())
    )
    .verifyComplete();
```

Matching imports:

```java
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
```

This is a **test snippet inside a class already providing `reactiveOrderRepository`, `order`, and reactive auditing/collection configuration**, not a standalone class. Use `contextWrite` on the pipeline and assert data upon subscription.

Do not rely solely on a single non-concurrent test. A high-value regression test spawns two concurrent pipelines with distinct principals and verifies each document holds the right actor—especially confirming no static singleton holds `currentUser` for both.

## 20. Common pitfalls when configuring @EnableCouchbaseAuditing

| Symptom | Possible cause | Check / remediation |
| --- | --- | --- |
| `createdAt` is always null | Auditing not enabled, config not scanned, `setDates=false`, or Template bypassed. | Check context, annotations, bean wiring, and save path. |
| `createdBy` is null while `createdAt` is populated | No auditor, auditor returns empty, wrong ref, or missing context. | Test `AuditorAware.getCurrentAuditor()` in real requests/jobs. |
| `createdBy` is “anonymousUser” | Anonymous principal not filtered out. | Reject `AnonymousAuthenticationToken`/enforce clear auth policy. |
| Two `AuditorAware` beans cause ambiguous wiring | `auditorAwareRef` not specified. | Name beans explicitly and align configuration. |
| Every create is treated as an update | Entity has pre-assigned ID but lacks `@Version`. | Add/test `@Version` for proper version/CAS behavior. |
| `lastModified*` missing on create | `modifyOnCreate=false` or empty auditor/date. | Review contract and configuration. |
| Update overwrites `createdBy` | DTO binds audit fields, manual assignment, or broken newness detection. | Prevent clients from editing these fields; test create/update. |
| `@Async` records blank `createdBy` | Security context not propagated across executor. | Use context propagation or explicit job identity. |
| Reactive has dates but no actor | Synchronous auditor used or wrong Reactor security context. | Enable reactive auditing and `ReactiveAuditorAware`. |
| Reactive test shows no mutation | Publisher never subscribed. | Use `StepVerifier`. |
| Imported data lacks audit fields | Import/SDK bypasses Spring Data lifecycle. | Populate/audit in import pipeline or controlled migration. |
| SQL++ UPDATE does not update `lastModifiedAt` | SQL++ DML bypasses Java callbacks. | Set fields explicitly in DML when required by business rules. |
| One Template has auditing, another does not | Multi-bucket/Template wiring differs. | Write integration tests per Template and keyspace. |
| CAS save fails yet entity holds new `lastModifiedBy` | Callback ran before mutation, commit failed. | Record updates only after save succeeds; handle conflicts. |
| Date fields shifted by timezone | Stored local time or inconsistent formats. | Use `Instant`/`Clock` and format at API/UI edges. |
| Legacy data lacks `createdBy` | Written before auditing enabled or via SDK. | Design a backfill strategy; never fabricate real creators. |

### Which order to debug in?

1. Confirm the resolved Spring Data Couchbase dependency and verify annotation/bean packages.
2. Check that the `@EnableCouchbaseAuditing` class is inside the context and intentionally activated once.
3. Confirm `auditorAwareRef` points to the exact bean with matching generic type.
4. Inspect whether a real principal exists in the thread/Reactor context where save executes.
5. Check the entity has `@Version`, audit annotations, and needed setters/property mapping.
6. Confirm the invoked method is actually a repository/Template mapping API, not direct SDK/SQL++.
7. Check `bucket.scope.collection`, RBAC, and CAS exceptions.
8. Read raw JSON using the Java SDK; do not inspect only the pre-save object.
9. Test actor/time on create and update in two separate scenarios.
10. If still broken, compare Javadoc/lifecycle hooks against your **application's actual version**, rather than guessing from blog posts for another version.

## 21. Migrating legacy data and backfill rules

A legacy document may exist without metadata:

```json
{
  "status": "NEW"
}
```

When adding the new annotations, the framework **cannot know** who created a document months ago or the exact historical timestamp.

Reasonable workflow:

1. Inventory documents missing `createdAt/createdBy`.
2. If trusted history exists (event logs/import metadata), backfill from that source.
3. Where no evidence exists, use `unknown` or `importedBy` with documented semantics; never spoof real users.
4. If migration runs via SDK/SQL++, remember Spring Data auditing callbacks do not fire.
5. Account for CAS, TTL, and mutation side effects during backfill.
6. Test reading both legacy and new documents, paying attention to converters and type metadata.
7. Monitor the remaining count of documents missing metadata post-migration.

**Do not record “migration time” as “original document creation time” if business semantics require the original creation timestamp.** Store a separate `migratedAt` if needed.

## 22. Frequently asked questions

**Question 1.** `@CreatedBy` is already on the entity—is `@EnableCouchbaseAuditing` still required?

**Answer:** Yes, auditing must be enabled and configured so Spring Data processes the annotations in the lifecycle. Metadata annotations alone do not act as triggers on Couchbase Server.

**Question 2.** If only `@CreatedDate` and `@LastModifiedDate` are desired, is `AuditorAware` mandatory?

**Answer:** No. `AuditorAware` supplies the actor for “By” fields; timestamps can come from `DateTimeProvider`.

**Question 3.** `AuditorAware<String>` returns the username from `Authentication.getName()`. Is that always a stable user ID?

**Answer:** No. It depends on your authentication provider. For long-term traceability, use an authenticated, stable principal claim/user ID.

**Question 4.** Why is `@Version` needed if ID is non-null?

**Answer:** In Couchbase, a new document can be assigned an ID beforehand. `@Version`/CAS helps Spring Data distinguish new vs. existing entities for auditing and optimistic locking.

**Question 5.** Does `modifyOnCreate=false` mean `createdBy` is skipped on initial creation?

**Answer:** No. It controls whether last-modified fields are populated on creation; created fields are still populated when actor/date are available.

**Question 6.** Can the actor be taken from `request.getHeader("X-User")`?

**Answer:** Not if the header is unauthenticated. Only use identities produced by a trusted security/gateway layer and verified by the service.

**Question 7.** A scheduled job lacks a security context; should `"admin"` be the default?

**Answer:** No. Use an intentionally managed service/job identity or an explicit missing-actor policy, avoiding impersonating admin for unauthenticated flows.

**Question 8.** Why must reactive flows use `ReactiveAuditorAware`?

**Answer:** Reactive auditing resolves the actor via a publisher and Reactor context. Imperative `AuditorAware` relying on thread-local context does not share the same semantics.

**Question 9.** Does a direct SQL++ `UPDATE` automatically update `@LastModifiedDate`?

**Answer:** No. DML runs in the Query Service; metadata must be updated explicitly when writes bypass Spring Data auditing.

**Question 10.** Does `lastModifiedBy=bob` on the in-memory entity mean Bob updated it successfully?

**Answer:** Not necessarily. The mutation can fail after the auditing callback, e.g., due to a CAS conflict. Rely only on the save result and committed data.

**Question 11.** Should `@EnableCouchbaseAuditing` be placed on every Couchbase-related config class?

**Answer:** No. Maintain clear auditing configuration per infrastructure type, avoiding overlapping registrations or picking the wrong auditor.

**Question 12.** Do two Templates in the same app targeting different buckets automatically share the same actor?

**Answer:** They may share an auditor bean in the same context, but verify each Template has proper callback wiring and keyspace. A valid actor does not mean routing/authorization is right.

## 23. Production readiness checklist

- [ ] `@EnableCouchbaseAuditing` enabled in the right place in the Spring context.
- [ ] No unintended duplicate auditing configurations registered.
- [ ] Entity carries the needed auditing annotations.
- [ ] Entity has `@Version`, and CAS is never incremented manually as a counter.
- [ ] `@CreatedBy/@LastModifiedBy` fields match `AuditorAware<T>`'s type.
- [ ] Right bean selected via `auditorAwareRef` when multiple auditors exist.
- [ ] Auditor obtains identity from a trusted source, never from unauthenticated body/headers.
- [ ] Anonymous users handled per policy, never disguised as admin.
- [ ] Background jobs have dedicated service identities or missing-actor policies.
- [ ] Async executors preserve security context where request principals are needed.
- [ ] `DateTimeProvider` and `Clock` are consistent; timestamps are testable.
- [ ] `modifyOnCreate` and `setDates` align with business contracts.
- [ ] Clients cannot directly alter audit metadata via API DTOs.
- [ ] Authorization and tenant routing occur before repository/Template calls.
- [ ] Repositories and every multi-bucket Template have auditing integration tests.
- [ ] Reactive paths use `@EnableReactiveCouchbaseAuditing` and `ReactiveAuditorAware<T>`.
- [ ] Reactive tests subscribe and verify Reactor security context propagation.
- [ ] SQL++ DML, SDK, ETL, and migrations have dedicated audit policies.
- [ ] CAS conflicts/retries do not trigger pre-commit side effects.
- [ ] `lastModifiedAt` is not confused with business transition time or TTL.
- [ ] The four fields are not treated as a complete immutable audit trail.
- [ ] Logs never leak tokens, passwords, or sensitive principal attributes.
- [ ] Integration tests cover create/update with two actors and two timestamps, verified via an independent SDK oracle.

## Conclusion

**`@EnableCouchbaseAuditing` enables the infrastructure, while `AuditorAware<T>` answers “who is performing the operation.”** Ensure the auditor bean is selected unambiguously, identity originates from an authenticated source, `@Version` distinguishes creates from updates, and `DateTimeProvider` keeps timestamps controllable. For reactive apps, use the corresponding reactive annotation and auditor.

Auditing takes effect when operations flow through Spring Data mapping at the **exact `bucket.scope.collection`**. It does not run automatically for direct Java SDK or SQL++ DML operations, does not replace authorization/tenant policies, cannot fix CAS conflicts, and does not build a full change history. For reliable operations, **test both wiring and actual persisted data** rather than merely checking that annotations exist on the entity.

## References

1. [Spring Data Couchbase — Entity Modeling, Auditing](https://docs.spring.io/spring-data/couchbase/reference/6.0/couchbase/entity.html): `@Version` requirement, the four annotations, and auditing configuration.
2. [Spring Data Couchbase — EnableCouchbaseAuditing Javadoc 6.1](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/auditing/EnableCouchbaseAuditing.html): `auditorAwareRef`, `dateTimeProviderRef`, `setDates`, and `modifyOnCreate`.
3. [Spring Data Couchbase — EnableReactiveCouchbaseAuditing Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/auditing/EnableReactiveCouchbaseAuditing.html): reactive auditing and `ReactiveAuditorAware`.
4. [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html): `AuditorAware`, `ReactiveAuditorAware`, timestamps, principal sources, and metadata.
5. [Spring Data Couchbase — AuditingEntityCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/AuditingEntityCallback.html): auditing callback in the lifecycle.
6. [Spring Data Couchbase — ReactiveAuditingEntityCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/mapping/event/ReactiveAuditingEntityCallback.html): reactive auditing across conversion phases.
7. [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html): registration, ordering, and callback behavior.
8. [Spring Data Couchbase — Collections](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html): scope/collection selection via entity, repository, and Template.
9. [Spring Security — ReactiveSecurityContextHolder](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/core/context/ReactiveSecurityContextHolder.html): accessing authentication context in reactive pipelines.
10. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): CAS, document keys, and differences between direct SDK and Spring Data mapping.
