# Configuring Time and Actor Sources in Spring Data Couchbase

A Couchbase document can be created from an HTTP request, updated by a background job, modified by a consumer, or restored from imported data. In each case, the application typically wants to store four pieces of information: **creation time**, **modification time**, **creating user/agent**, and **modifying user/agent**. Populating those fields accurately requires more than adding annotations: you must decide **which clock is trusted**, **which identity is used**, **how that context reaches callbacks**, and **whether the write path actually passes through Spring Data auditing**.

This lesson belongs to the **Lifecycle and Auditing** chapter of the `SPRING_DATA_COUCHBASE` module. The focus is practical configuration of `DateTimeProvider` and `AuditorAware`, connecting with document mapping, repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection, CAS, TTL, transactions, and reactive APIs.

A solid design satisfies three principles:

1. **Audit timestamps are system-managed with clear semantics**; never trust client-supplied timestamps as “server-recorded time.”
2. **Audit actors originate from authenticated identities or trusted service/job identities**; never infer permissions from a username or collection name.
3. **Auditing is verified on the actual write path** using data persisted in Couchbase, rather than merely checking that beans or annotations exist.

## 1. Distinguishing which timestamp and actor are meant

An order can carry several kinds of timestamps:

| Field | Question it answers | Appropriate source |
| --- | --- | --- |
| `createdAt` | When did the application record entity creation? | Spring Data auditing via `DateTimeProvider`. |
| `lastModifiedAt` | When was the entity last saved/updated via the auditing pipeline? | `DateTimeProvider` on write. |
| `submittedAt` | When did the user submit the request? | Domain event/command; time source must be explicit. |
| `paidAt` | When was payment confirmed by an authoritative system? | Payment workflow, not every save timestamp. |
| `serverReceivedAt` | When did the edge/API receive the request? | API/observability layer. |
| `expiresAt` or expiry metadata | When does the document expire? | Couchbase TTL/expiry or domain policy. |

Similarly, “who acted” can carry multiple meanings:

| Field | Meaning |
| --- | --- |
| `createdBy` | Actor observed by auditing when the entity is created. |
| `lastModifiedBy` | Actor observed by auditing when the entity is updated. |
| `requestedBy` | User who initiated the business command (may differ from the executing service). |
| `executedBy` | Service/job executing on behalf of a user. |
| `approvedBy` | Business approver, not automatically identical to the document writer. |

**Do not collapse every milestone timestamp into `lastModifiedAt`**, and do not cram requester, executor, and approver into a single `@LastModifiedBy` field. Distinct business fields require distinct contracts.

## 2. Three layers forming auditing in Spring Data Couchbase

Typical imperative path:

```mermaid
flowchart TD
    A["API / Job / Message Consumer"] --> B["Authenticate actor + check permissions/tenant"]
    B --> C["Service creates or updates entity"]
    C --> D["Repository / CouchbaseTemplate"]
    E["AuditorAware<String>"] --> F["Spring Data auditing callback"]
    G["DateTimeProvider"] --> F
    D --> F
    F --> H["Populate created*/lastModified* based on newness"]
    H --> I["MappingCouchbaseConverter"]
    I --> J["KV mutation in bucket.scope.collection"]
    J --> K["Result or CAS/conflict/error"]
```

Components to distinguish:

- `@EnableCouchbaseAuditing`: registers auditing infrastructure for imperative Spring Data Couchbase.
- `AuditorAware<T>`: supplies current actor for `@CreatedBy`, `@LastModifiedBy`.
- `DateTimeProvider`: supplies timestamps for `@CreatedDate`, `@LastModifiedDate`.

In modern Spring Data Couchbase, auditing is integrated into entity callbacks. The diagram does not guarantee absolute ordering relative to all custom callbacks/events across all releases; if another callback depends on audit metadata, check ordering and write integration tests.

**Couchbase Server does not execute Java `AuditorAware`.** Assigning CAS or expiring documents on the server does not populate the four annotations in a running Spring app.

## 3. Sample entity: audit field types and @Version

Suppose bucket `shop`, scope `commerce`, and collection `orders` exist. Entity:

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
package example.shop.persistence;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {
}
```

The four auditing annotations reside in `org.springframework.data.annotation`. `@Document` resides in `org.springframework.data.couchbase.core.mapping`; Couchbase's `@Scope` and `@Collection` reside in `org.springframework.data.couchbase.repository`.

**Why include `@Version`?** Spring Data Couchbase docs emphasize entities need `@Version` so creation auditing distinguishes a **new entity that already has an ID** from an entity being updated. With `long`, `0L` is the newness sentinel; after read/save, version represents CAS. Never increment `version` manually as a business counter.

## 4. Enabling auditing and configuring both sources explicitly

Configuration with explicit bean names:

```java
package example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableCouchbaseAuditing;

@Configuration
@EnableCouchbaseAuditing(
    auditorAwareRef = "securityAuditActor",
    dateTimeProviderRef = "utcAuditTime",
    setDates = true,
    modifyOnCreate = true
)
public class AuditActivationConfiguration {
}
```

Four primary attributes:

| Attribute | Default | Meaning |
| --- | --- | --- |
| `auditorAwareRef` | `""` | Selects `AuditorAware<?>` bean by name. |
| `dateTimeProviderRef` | `""` | Selects `DateTimeProvider` bean by name. |
| `setDates` | `true` | Lets auditing auto-populate date fields. |
| `modifyOnCreate` | `true` | Populates last-modified fields when a new entity is created. |

Beans named `securityAuditActor` and `utcAuditTime` must be registered before the context uses them. When an application has multiple auditor/clock providers, selecting by name avoids relying on framework auto-discovery guessing which bean to wire.

**Do not unintentionally enable two `@EnableCouchbaseAuditing` configurations** in the same context. If auditing is already on an `AbstractCouchbaseConfiguration` class, integrate there or use a clean override mechanism rather than duplicating infrastructure just to test a bean.

### Semantics of modifyOnCreate

With `modifyOnCreate=true`, creation populates both `createdAt/by` and `lastModifiedAt/by`. With `false`, the two last-modified fields remain empty until an update.

Setting `modifyOnCreate=false` while applying a mandatory `@NotNull` on `lastModifiedAt` right before save can cause valid new entities to be rejected. Keep data contracts and validation compatible.

## 5. DateTimeProvider: what does the SPI actually return?

Spring Data Commons defines:

```java
package org.springframework.data.auditing;

public interface DateTimeProvider {

    Optional<java.time.temporal.TemporalAccessor> getNow();
}
```

The key point is **`getNow()` returns `Optional<TemporalAccessor>`**, not automatically an ISO string, `LocalDateTime`, or HTTP timestamp. `Instant` implements `TemporalAccessor`, so `Instant.now(clock)` works cleanly.

Without custom configuration, Spring Data uses `CurrentDateTimeProvider` as default. Depending on your project, you can replace it with a `DateTimeProvider` bean and select it via `dateTimeProviderRef`.

### Why prefer Instant?

`Instant` represents **a point on the UTC timeline** without carrying a display timezone. It is suited for comparisons and storing server metadata.

A `LocalDateTime` value like `2026-11-25T09:30:00` does not say whether that is Vietnam time, Singapore time, or UTC. If used inconsistently across deployments, incident analysis can easily drift by hours.

Pick audit field types supported by your Spring Data/Couchbase converter version. Even with `Instant`, verify the **actual JSON format** stored in the cluster because converters determine date serialization.

## 6. Implementing a testable Clock and DateTimeProvider

Use an injectable `Clock` instead of scattering `System.currentTimeMillis()` or `Instant.now()` across classes.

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

    @Bean("auditClock")
    Clock auditClock() {
        return Clock.systemUTC();
    }

    @Bean("utcAuditTime")
    DateTimeProvider utcAuditTime(
            @org.springframework.beans.factory.annotation.Qualifier(
                "auditClock"
            ) Clock clock) {

        return () -> Optional.of(Instant.now(clock));
    }
}
```

`@Qualifier` is written fully qualified here to highlight the exact bean name selected. It can be shortened with an import:

```java
import org.springframework.beans.factory.annotation.Qualifier;

// Inside @Bean method signature:
DateTimeProvider utcAuditTime(@Qualifier("auditClock") Clock clock)
```

The shortened line is an **illustrative signature fragment**, not a standalone compilable method.

### What does Clock.systemUTC() actually guarantee?

- `Instant` retrieval is expressed on the UTC timeline.
- Avoids depending on the JVM's default timezone when generating timestamps.
- Improves testability by allowing `Clock` substitution.

It does **not** guarantee physical clocks across application nodes are perfectly synchronized. Two JVMs both calling `Clock.systemUTC()` can still drift by hundreds of milliseconds or more if OS clocks diverge.

## 7. UTC, display timezones, and daylight saving time

Example of the same instant:

```text
Instant:
  2026-11-25T02:30:00Z

Timezone Asia/Ho_Chi_Minh (UTC+07):
  2026-11-25 09:30:00

Both representations refer to the exact same point in time.
```

Rules:

1. **Store audit timestamps as comparable instants**, such as `Instant`.
2. **Format into the viewer's timezone** at the API/UI layer, never making display timezones the system's time source.
3. If business calendars are needed (“closing day in Hanoi,” “start of day in New York”), use `ZoneId` and local dates explicitly in the domain layer.
4. Avoid taking `LocalDateTime.now()` on a server and slapping a `Z` suffix onto it; that mislabels the timezone.
5. In DST regions, the same local wall-clock hour can occur twice or be skipped. Audit timestamps must preserve absolute instants to stay unambiguous.

Display-only conversion example:

```java
Instant storedAt = Instant.parse("2026-11-25T02:30:00Z");

java.time.ZonedDateTime display =
    storedAt.atZone(java.time.ZoneId.of("Asia/Ho_Chi_Minh"));
```

Never convert `display.toLocalDateTime()` back and save it as a global timestamp without storing the timezone/offset if the contract requires distinguishing absolute instants.

## 8. Timestamp precision and how to test it

`Instant` can carry nanoseconds, yet **precision can change across layers**:

- Operating system clock.
- `DateTimeProvider` in Spring.
- Java-to-JSON converter.
- Custom converters.
- Import/ETL pipelines or SQL++ DML.
- Client/API presentation (truncating to seconds/milliseconds).

Therefore, there are two categories of tests:

| Test | Appropriate assertion |
| --- | --- |
| Verify callback/auditing invokes `DateTimeProvider` with a fixed clock | Compare exact `Instant` when mapping preserves configured precision. |
| Verify round-trip through JSON that may truncate precision | Compare at the documented precision, or truncate to milliseconds/seconds before asserting. |
| Verify API serialization format | Assert ISO-8601 UTC per serialization contract. |
| Verify ordering of two updates using real wall clock | Avoid relying on millisecond deltas; use a controlled clock. |

Never write `assertEquals(Instant.now(), entity.getCreatedAt())`: the two `now()` calls happen at different moments.

### Providers should return stable timestamps per test unit

A simple `Clock.fixed(...)` test:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2026-11-25T02:30:00Z"),
    java.time.ZoneOffset.UTC
);

DateTimeProvider provider = () ->
    Optional.of(Instant.now(fixed));
```

Results are exact and repeatable. Never use `Clock.fixed` in production, as every document would receive the exact same frozen timestamp.

## 9. Clock skew: timestamps are not CAS

Suppose two instances write to the same collection:

```text
Instance A: clock is 800 ms fast
Instance B: clock is 500 ms slow

10:00:00.800 (A) writes first
10:00:00.300 (B) writes second later
```

When each instance reads local time, the document after the second update can carry a `lastModifiedAt` **earlier** than the first write even though both mutations succeeded.

**This does not mean CAS went backward.** CAS is issued by Couchbase to detect document conflicts; auditing timestamps are values supplied by the application.

Operational safeguards:

- Synchronize node/container clocks using infrastructure time sync (NTP or equivalent).
- Monitor clock offset and time anomalies.
- Never use `lastModifiedAt` instead of CAS for optimistic locking.
- When global event ordering is required, use logs/sequences/streams or an appropriate ordering mechanism rather than comparing timestamps alone.
- Define precision and tolerance for multi-node read-after-write tests.

A different CAS does not prove “a newer write by timestamp” when two writers supply metadata from skewed clocks.

## 10. Auditing time differs from Couchbase server time and expiry

Separate three “clocks”:

1. **Application audit time:** `DateTimeProvider` value used for `@CreatedDate/@LastModifiedDate`.
2. **Couchbase server clock/metadata:** server request processing, CAS, and expiry managed by server mechanisms.
3. **Business event time:** when an event occurred per an authoritative source, such as a payment provider or event producer.

Example session created at 09:00 with a 30-minute TTL:

```text
createdAt (audit) = 09:00
expiry / TTL      = 30 minutes per document policy
lastModifiedAt    = timestamp of most recent save
```

Do not assume `createdAt + 30 minutes` always equals actual expiry if the business flow extends TTL, uses preserve-expiry, applies collection max TTL, or experiences clock skew across components. Likewise, Couchbase automatically deleting an expired document **does not trigger** the JVM's `DateTimeProvider` to update `lastModifiedAt`.

### Why not use audit timestamps as “last accessed”?

A `findById` or normal SQL++ query **is not a save**, so auditing does not update `lastModifiedAt` to “last accessed time.” If the business needs `lastAccessedAt`, design a dedicated field/mechanism weighing write cost and CAS impact.

## 11. AuditorAware<T>: actor resolution source

Spring Data Commons defines:

```java
package org.springframework.data.domain;

public interface AuditorAware<T> {
    Optional<T> getCurrentAuditor();
}
```

Generic `T` matches the type of `@CreatedBy` and `@LastModifiedBy` on the entity. For `String`, use `AuditorAware<String>`.

Bean configuration example (without security attached for clarity):

```java
@Configuration
public class ExampleAuditorBeans {

    @Bean("securityAuditActor")
    AuditorAware<String> securityAuditActor() {
        return () -> Optional.of("demo-actor");
    }
}
```

This is **strictly a test/learning example**; never hardcode an actor in production. `AuditorAware` is a metadata source: it does not verify Couchbase or tenant access permissions. Authorization policies must still run before commands.

### Can AuditorAware be omitted?

Yes, when entities only need `@CreatedDate` and `@LastModifiedDate`. Spring Data Commons docs state that date-only auditing does not require `AuditorAware`. If `@CreatedBy/@LastModifiedBy` exist without an auditor, those two fields will not be populated as expected; test your contract.

## 12. Obtaining the actor from Spring Security: never trust client-sent usernames

For imperative Spring MVC, a sample provider:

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
public class AuditActorConfiguration {

    @Bean("securityAuditActor")
    AuditorAware<String> securityAuditActor() {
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

Key details:

- `Authentication::isAuthenticated` **alone is not enough** to reject anonymous authentication; the example explicitly filters `AnonymousAuthenticationToken`.
- `getName()` is not always an immutable ID. It may be a username or email depending on the authentication provider.
- When no valid authentication exists, the provider returns `Optional.empty()` rather than inventing an actor.
- Spring Security must actually be configured to authenticate requests; this bean does not set up filter chains or prove permissions.
- Never store access tokens, raw JWTs, session cookies, or passwords in audited documents.

### Stable subject ID instead of username

If your app has a custom principal:

```java
public record ShopPrincipal(
    String userId,
    String displayName
) {}
```

you can store `userId`:

```java
@Bean("stableAuditActor")
AuditorAware<String> stableAuditActor() {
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

This bean only works when the principal **actually is** a `ShopPrincipal`; the application must construct and verify authentication properly. When selecting it, update `auditorAwareRef` to `"stableAuditActor"`. Do not declare both beans without specifying which one auditing should use.

## 13. What should the actor string represent?

A simple convention:

```text
user:7841
service:order-api
job:daily-reconciliation
integration:warehouse-sync
```

Advantages: short, stable ID, easy to classify in logs. However:

- User identifiers represent **identity**, not roles/permissions.
- An actor's account may be disabled after the save timestamp.
- If actor IDs are recycled, audit metadata loses meaning; the identity service should never reuse IDs.
- Never use actor fields to decide tenant queries or update permissions.

For actions executed on behalf of a user, you may need **two separate fields** outside auditing:

```java
private String initiatedBy;  // user who initiated the command
private String executedBy;   // service that executed it
```

`@LastModifiedBy` still records the actor according to the system's auditor policy. Never infer “who approved” from this metadata when in reality a service account sent the mutation.

## 14. Tenant and principal: security boundaries

In a multi-tenant system:

```text
shop.tenant_acme.orders
shop.tenant_globex.orders
```

A user may hold permissions in tenant A but not tenant B. Recording `createdBy="user:7841"` does not imply permission across every scope.

Correct flow:

```mermaid
flowchart LR
    A["Request + authenticated principal"] --> B["Check membership/permissions"]
    B --> C["Resolve tenant registry"]
    C --> D["Select bucket.scope.collection"]
    D --> E["Domain command + validation"]
    E --> F["Spring Data save + auditing"]
```

**Never accept scope/collection directly from unvalidated user input**, and never infer the tenant solely from the callback's `String collection` parameter because collection names like `orders` repeat across scopes.

One actor may legitimately access both tenants; maintain explicit tenant/domain ownership fields or verified routing.

## 15. Batch jobs, schedulers, and message consumers: where does the actor come from?

A job has no HTTP request:

```java
@Scheduled(cron = "0 0 2 * * *")
public void reconcile() {
    // Job triggered by scheduler, no HTTP user session.
}
```

If the auditor always reads `SecurityContextHolder`, the job will likely receive `Optional.empty()`. That should **never** be patched by doing:

```java
// Bad policy:
return Optional.of("admin");
```

because unauthenticated requests would also receive `"admin"` as their audit actor.

Designs to consider:

1. **Dedicated job identity:** the scheduler calls an entrypoint configured with a trusted `job:reconcile-orders` service principal.
2. **Explicit command layer:** the service receives commands and trusted actor metadata from an authenticated envelope, never trusting arbitrary actor strings from public payloads.
3. **Dedicated context propagation:** if the app truly shares one auditor across requests and jobs, explicitly set and clear context scoped to each job run.
4. **Direct ETL/SDK path:** when bypassing Spring Data mapping, the job must write schema-compliant audit metadata itself rather than expecting Java annotations to run on Couchbase Server.

### When a job runs “on behalf of a user”

A message may carry `initiatedBy=user:7841` and be processed by `service:fulfillment-worker`. Do not conflate the two identities. Options:

- Audit `lastModifiedBy=service:fulfillment-worker` to reflect the actual writer.
- Store `initiatedBy=user:7841` separately from the verified command.
- Or if business rules mandate `lastModifiedBy` be the initiator, define the policy explicitly and prove the user source is trusted.

Never accept an arbitrary user ID field from a message broker to impersonate a principal unless the message is authenticated and authorized.

## 16. Spring @Async and thread pools: avoiding actor leaks

In imperative apps, `SecurityContextHolder` typically binds to the execution thread/context. When invoking `@Async` or another executor, context does not automatically carry over from HTTP threads in every setup.

Risk:

```text
Request A: actor=user:alice
    -> enqueue task
Request B: actor=user:bob
    -> enqueue task

If tasks read a global mutable currentUser:
    audit may wrongly record bob for alice's task.
```

**Never use static/singleton mutable variables to store the current actor.**

When legitimately propagating security context to executors, use Spring Security's context propagation mechanisms (e.g., `DelegatingSecurityContextExecutor` wrappers for your version). If a job should not inherit user request permissions, use a dedicated service identity and authorization instead of copying the security context.

### Are custom ThreadLocals safe?

They can leak identity across requests when pool threads are reused if cleanup is forgotten. Avoid using them as the source of truth for auditing. When unavoidable:

- Set context only from an authenticated entrypoint.
- Always clear in `finally`.
- Never share mutable singletons.
- Test concurrency and failure paths.
- Define clear policy when context is absent.

In reactive flows, never rely on ThreadLocal assumptions; use Reactor security context.

## 17. Reactive: same audit policy, different actor resolution

Reactive Spring Data Couchbase configures:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableReactiveCouchbaseAuditing;

@Configuration
@EnableReactiveCouchbaseAuditing(
    auditorAwareRef = "reactiveAuditActor",
    dateTimeProviderRef = "utcAuditTime",
    modifyOnCreate = true,
    setDates = true
)
public class ReactiveAuditConfiguration {
}
```

The reactive path requires `ReactiveAuditorAware<T>`:

```java
import org.springframework.data.domain.ReactiveAuditorAware;
```

It returns `org.reactivestreams.Publisher<T>`, such as `Mono<T>`. Do not take a synchronous `AuditorAware<T>` bean and assume it serves the reactive path.

### ReactiveAuditorAware example from Spring Security

```java
package example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

import reactor.core.publisher.Mono;

@Configuration
public class ReactiveActorConfiguration {

    @Bean("reactiveAuditActor")
    ReactiveAuditorAware<String> reactiveAuditActor() {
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

`Mono.justOrEmpty(...)` handles security contexts lacking an `Authentication`. Without a valid principal, the publisher can emit empty; the application must decide whether to proceed or reject upfront before hitting the DB.

### Is DateTimeProvider reactive?

`DateTimeProvider` is a (synchronous) time-supplying SPI configured via the `dateTimeProviderRef` attribute of `@EnableReactiveCouchbaseAuditing`. The **actor** source uses `ReactiveAuditorAware` because it needs access to the Reactor context. Never turn `DateTimeProvider` into blocking network I/O on the event loop.

## 18. Subscription, retries, and reactive audit timing

Code like:

```java
Mono<OrderDocument> saved =
    reactiveOrderRepository.save(order);
```

only builds a publisher; never assume write/auditing completed without consumption.

Test:

```java
StepVerifier.create(
        reactiveOrderRepository.save(order)
    )
    .assertNext(savedOrder ->
        assertNotNull(savedOrder.getCreatedAt())
    )
    .verifyComplete();
```

This snippet is an **illustrative test body**; it requires the `reactor-test` dependency, JUnit `assertNotNull` static import, repository, and test bucket. To verify principals, supply Spring Security Reactor context via `contextWrite(...)` or matching test support.

### Retries may re-evaluate audit time/actor

```java
reactiveOrderRepository.save(order)
    .retry(2);
```

When upstream errors and the publisher resubscribes, the pipeline can re-run. There is no guarantee all three attempts obtain the **exact same `Instant`** or same context state if context changes between runs.

Do not use retry as an external transaction mechanism. With CAS conflicts, merely retrying the stale entity does not refresh CAS; rebuild the command from fresh state and verify idempotency. Never send messages/emails inside `DateTimeProvider` or `ReactiveAuditorAware`.

## 19. Auditing phase ordering and custom callbacks

Suppose a `BeforeConvertCallback<OrderDocument>` wants to compute a derived field from `createdAt`:

```java
@Override
public OrderDocument onBeforeConvert(
        OrderDocument entity, String collection) {

    if (entity.getCreatedAt() != null) {
        // Relying on createdAt requires knowing whether the auditing callback already ran.
    }

    return entity;
}
```

In modern Spring Data Couchbase, auditing infrastructure also participates in the entity callback lifecycle. Never assume a custom callback runs **before** or **after** auditing solely from method names. Check `@Order`/`Ordered` on the auditing callback in your resolved version and write explicit integration tests.

**Recommendation:** business normalization logic should remain independent of auditing timestamps whenever possible. If a field has business-event time semantics, set it explicitly in the service/domain rather than implicitly relying on lifecycle callbacks to supply “the right timestamp.”

## 20. Auditing timestamps and other temporal values in JSON

An example document might look like:

```json
{
  "_class": "example.shop.persistence.OrderDocument",
  "status": "CONFIRMED",
  "createdAt": "2026-11-25T02:30:00Z",
  "lastModifiedAt": "2026-11-25T04:10:00Z",
  "createdBy": "user:alice",
  "lastModifiedBy": "user:bob"
}
```

This JSON only illustrates the shape. **Actual formatting depends on the converter**. Depending on version or custom conversions, timestamps may be represented as strings, numbers, or other structures. Tests should inspect documents with the SDK to confirm schema rather than assuming `JsonObject.getString("createdAt")` always works in every environment.

Couchbase CAS and expiry metadata do not automatically appear as fields inside the JSON body above.

### Migrating legacy JSON when changing time formats

A collection might contain older documents:

```json
{
  "createdAt": 1732450000000,
  "lastModifiedAt": "2024-11-24T11:00:00"
}
```

If changing converter/timezone policies, plan the migration carefully. Do not blindly treat all timestamps as local time and slap `Z` onto them; that changes their meaning in time. Instead:

1. Inventory existing representations and write sources.
2. Identify original timezones of legacy values.
3. Build verified conversion scripts with rollback capability.
4. Keep a separate `migratedAt` field if tracking migration time.
5. Test reading both old and new data via repositories/Templates.
6. Reconcile DST boundary offsets if legacy data used local timezones.

If the original timezone is unknown, never fabricate exact precision; document the confidence level of the data.

## 21. Do SQL++ and Java SDK use these two providers?

**No**, whenever operations bypass Spring Data entity mapping. Table:

| Access path | Do Spring's DateTimeProvider/AuditorAware run automatically? |
| --- | --- |
| `CouchbaseRepository.save(entity)` | Yes, when auditing is enabled and flowing through supported lifecycle. |
| `CouchbaseTemplate.upsertById(Entity.class)...one(entity)` | Yes, if Template/callbacks are configured properly. |
| `ReactiveCouchbaseRepository.save(entity)` | Via reactive auditing when publisher is consumed. |
| Java SDK `collection.upsert(id, JsonObject)` | Does not automatically run Spring Data providers. |
| SQL++ `UPDATE/INSERT/MERGE` via Query Service | Does not automatically invoke callbacks per Java entity. |
| ETL/import/XDCR from other systems | Does not automatically run callbacks in the Spring JVM. |
| Document auto-expiring via TTL | Does not trigger save auditing. |

If a job uses direct Java SDK transactions, it must derive actor/timestamps from a trusted service identity and write metadata matching that path's schema. Never expect Java `@CreatedDate` to run inside Couchbase Server.

### Can SQL++ UPDATE update audit fields?

They can be set explicitly:

```sql
UPDATE `shop`.`commerce`.`orders` AS o
USE KEYS $documentId
SET o.status = $newStatus,
    o.lastModifiedAt = $auditTime,
    o.lastModifiedBy = $auditActor;
```

However, `$auditTime` must use **a format compatible with your chosen schema**, and `$auditActor` must be authenticated and supplied by an authorized service layer. Never pass unverified client-supplied user strings.

Do not infer from this SQL++ statement that Spring Data's CAS optimistic locking automatically applies; concurrent updates require explicit version/CAS conditions, transactions, or a dedicated concurrency strategy.

## 22. Multi-source data and unified actor policies

Suppose one collection receives writes from:

```text
HTTP API       -> principal = user:7841
Nightly job    -> principal = job:order-reconcile
Inventory sync -> principal = service:inventory-sync
Manual repair  -> principal = admin:operator-42
```

Standardize across all sources:

- Actor ID formatting.
- Who is authorized to assert each actor type.
- Whether `createdBy` may ever be modified during migrations.
- Whether job actors record the “service” or the initiating user.
- Whether separate action-source fields like `sourceSystem`/`commandId` exist.
- Which permissions govern writing to the collection.
- How `Optional.empty()` is resolved: reject, allow null, or use a documented system actor.

If audit compliance requirements are strict, consider immutable logs, event archives, and retention policies. `createdBy`/`lastModifiedBy` are **current document snapshot metadata**, not a complete historical audit chain.

## 23. Unit testing DateTimeProvider and AuditorAware

### 23.1. Fixed clock test

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.data.auditing.DateTimeProvider;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AuditClockTest {

    @Test
    void returnsControlledInstant() {
        Instant fixedAt =
            Instant.parse("2026-11-25T02:30:00Z");

        Clock clock = Clock.fixed(fixedAt, ZoneOffset.UTC);

        DateTimeProvider provider =
            () -> Optional.of(Instant.now(clock));

        assertEquals(
            Optional.of(fixedAt),
            provider.getNow()
        );
    }
}
```

This test proves the **provider** works, not that entity auditing callbacks use the chosen bean. Integration tests are required.

### 23.2. Security context auditor test

```java
import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SecurityAuditActorTest {

    @Test
    void authenticatedActorIsUsed() {
        try {
            var auth = new UsernamePasswordAuthenticationToken(
                "user:alice", "unused", List.of()
            );

            SecurityContextHolder.getContext()
                .setAuthentication(auth);

            var auditor = new AuditActorConfiguration()
                .securityAuditActor();

            assertEquals(
                Optional.of("user:alice"),
                auditor.getCurrentAuditor()
            );
        } finally {
            SecurityContextHolder.clearContext();
        }
    }
}
```

This snippet assumes the test shares a package with the package-private bean method, or the method was moved into an accessible provider class. **Clear `SecurityContext` in `finally`** so actors do not leak into subsequent tests.

Also test anonymous tokens, absent authentication, and blank principal names. Never validate “correct actor” solely via a unit test with a mocked `SecurityContext` while ignoring application authorization.

## 24. Integration testing with mutable test clock and actor

To prove metadata truly persists, use controllable audit sources inside a **test context**, never a global mutable provider in production.

Example test source:

```java
import java.time.Instant;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;

public final class MutableAuditSource {

    private final AtomicReference<String> actor =
        new AtomicReference<>("user:alice");

    private final AtomicReference<Instant> currentTime =
        new AtomicReference<>(
            Instant.parse("2026-11-25T02:30:00Z")
        );

    public void set(String nextActor, Instant nextTime) {
        actor.set(nextActor);
        currentTime.set(nextTime);
    }

    public AuditorAware<String> auditor() {
        return () -> Optional.ofNullable(actor.get());
    }

    public DateTimeProvider timeProvider() {
        return () -> Optional.ofNullable(currentTime.get());
    }
}
```

Integration test configuration:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.domain.AuditorAware;
import org.springframework.data.couchbase.repository.auditing.EnableCouchbaseAuditing;

@TestConfiguration
@EnableCouchbaseAuditing(
    auditorAwareRef = "testAuditActor",
    dateTimeProviderRef = "testAuditClock",
    modifyOnCreate = true
)
public class AuditingTestConfiguration {

    @Bean
    MutableAuditSource testAuditSource() {
        return new MutableAuditSource();
    }

    @Bean("testAuditActor")
    AuditorAware<String> testAuditActor(MutableAuditSource source) {
        return source.auditor();
    }

    @Bean("testAuditClock")
    DateTimeProvider testAuditClock(MutableAuditSource source) {
        return source.timeProvider();
    }
}
```

**Important:** in the test context, never enable production and test auditing configurations simultaneously in a conflicting way. Use a dedicated test context, appropriate `@Import`, or controlled overrides. If tests run in parallel sharing `MutableAuditSource`, actor/time values can bleed across tests; isolate contexts or disable parallel execution.

## 25. Create/update testing and SDK oracle verification

An integration test method might include:

```java
Instant t1 = Instant.parse("2026-11-25T02:30:00Z");
Instant t2 = Instant.parse("2026-11-25T03:10:00Z");

source.set("user:alice", t1);

String id = "it::audit::" + java.util.UUID.randomUUID();

OrderDocument created =
    orderRepository.save(new OrderDocument(id, "NEW"));

assertEquals(t1, created.getCreatedAt());
assertEquals("user:alice", created.getCreatedBy());
assertEquals("user:alice", created.getLastModifiedBy());

source.set("user:bob", t2);

OrderDocument loaded = orderRepository.findById(id)
    .orElseThrow();
loaded.setStatus("CONFIRMED");

OrderDocument updated = orderRepository.save(loaded);

assertEquals(t1, updated.getCreatedAt());
assertEquals("user:alice", updated.getCreatedBy());
assertEquals(t2, updated.getLastModifiedAt());
assertEquals("user:bob", updated.getLastModifiedBy());
```

This is a **test body** requiring a Spring context, Couchbase test instance, repository, SDK, `source`, JUnit static imports, and provisioned keyspace fixtures. If the converter truncates timestamps, choose `Instant` values and assertions matching supported precision.

### Inspecting the actually persisted document

```java
var content = sdkCluster.bucket("shop")
    .scope("commerce")
    .collection("orders")
    .get(id)
    .contentAsObject();

assertEquals("user:alice", content.getString("createdBy"));
assertEquals("user:bob", content.getString("lastModifiedBy"));
```

Do not assume `content.getString("createdAt")` always works: inspect the actual JSON format first. Reading directly via the SDK at the **exact `bucket.scope.collection`** catches bugs where repository save and find both silently target the wrong collection yet tests still pass.

### With CAS conflicts

Test two writers loading the same document; Writer A saves successfully, Writer B saves with stale CAS and hits a conflict. Auditor/clock may have updated B's JVM object, but the server document **must not receive** audit metadata from the failed write.

## 26. Reactive integration test with the right principal

In reactive tests, provide authentication using Reactor security context:

```java
import java.util.List;

import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

var authentication = new UsernamePasswordAuthenticationToken(
    "user:reactive-alice", "unused", List.of()
);

Mono<OrderDocument> saveCommand =
    reactiveOrderRepository.save(
        new OrderDocument("it::" + java.util.UUID.randomUUID(), "NEW")
    )
    .contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(authentication)
    );

StepVerifier.create(saveCommand)
    .assertNext(saved -> {
        assertEquals(
            "user:reactive-alice", saved.getCreatedBy()
        );
    })
    .verifyComplete();
```

This is a test fragment needing `@EnableReactiveCouchbaseAuditing`, a `ReactiveAuditorAware<String>` bean, callback wiring, test cluster, JUnit static imports, and subscription. Never use a `ThreadLocal` singleton as the auditor for concurrent reactive flows.

Also test two publishers with two distinct principals. When concurrency mixes up identities, fix context propagation rather than setting the auditor to `"system"` everywhere.

## 27. Diagnostic table for bad audit data

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `createdAt` null after create | Auditing disabled, bean unused, entity lacks `@Version`, or `setDates=false`. | Check config, newness, callbacks, and SDK JSON. |
| `createdBy` null while `createdAt` is present | Missing/empty auditor bean, missing context principal, or wrong ref. | Test `AuditorAware.getCurrentAuditor()` at entrypoint. |
| `createdBy="anonymousUser"` | Anonymous authentication not filtered out. | Filter token, add negative test. |
| Job stamped with another user's request identity | Mutable global identity or ThreadLocal leak. | Check context propagation and cleanup. |
| Reactive auditing missing actor | Used imperative `AuditorAware` instead of `ReactiveAuditorAware` or lost Reactor context. | Check beans, `contextWrite`, and subscription. |
| Timestamp off by 7 hours | Stored/displayed local time as UTC or client parsed offset wrong. | Check `Instant`, `ZoneId`, and JSON codec. |
| Timestamp after update earlier than before | Skewed node clocks, non-monotonic provider, or migration writing old times. | Check host clock offsets and log time sources. |
| Timestamp tests fail intermittently | Asserted `Instant.now()` twice, uncontrolled rounding/precision. | Use fixed clock, test precision. |
| Audit time always identical in production | Accidentally wired `Clock.fixed(...)` or leaked test bean into prod. | Inspect bean graph and profiles. |
| Two `AuditorAware` beans pick wrong actor | `auditorAwareRef` not specified explicitly. | Name beans explicitly, inspect context and integration tests. |
| SQL++ UPDATE leaves `lastModifiedAt` unchanged | Server DML bypasses Spring Data auditing. | Set metadata explicitly in DML. |
| SDK upsert has CAS but lacks `createdBy` | SDK does not invoke `AuditorAware`. | Route via Spring Data or enforce policy on SDK path. |
| `lastModifiedAt` changes on save without business status change | Auditing tracks persistence saves, not business transitions. | Separate `statusChangedAt`/business events. |
| Actor ID present yet user lacks edit permission | Auditor only records identity, not authorization. | Add authorization/tenant checks before DB. |
| Archived document has wrong created metadata | Copied object/version without defining archival audit semantics. | Design archive entity distinguishing original creation vs. archival. |
| Audit log says “saved” despite KV CAS conflict | Callback/log ran before mutation succeeded. | Rely on commit outcome, not JVM state alone. |

## 28. Pre-deployment test matrix

| Code | Scenario | Key assertion |
| --- | --- | --- |
| T01 | Create with fixed clock and actor Alice | `createdAt=t1`, `createdBy=alice`. |
| T02 | `modifyOnCreate=true` | Last-modified populated on create. |
| T03 | `modifyOnCreate=false` | Last-modified follows policy semantics. |
| T04 | Update by Bob at t2 | Created fields preserved, modified fields updated. |
| T05 | Timestamp tracking only | `AuditorAware` not required. |
| T06 | Anonymous request | Never disguised as a valid actor. |
| T07 | Job with service identity | Job actor recorded cleanly, never borrowing random user request. |
| T08 | Two concurrent async tasks | No actor mixing. |
| T09 | Reactive with two principals | Reactor contexts isolated. |
| T10 | Simulated clock skew between nodes | Never infer commit order from audit timestamps. |
| T11 | Converter rounds timestamps | Assertions match chosen precision. |
| T12 | Direct SDK/SQL++ DML | Spring callbacks do not run automatically. |
| T13 | CAS conflict | Audit metadata from failed mutation is not persisted. |
| T14 | Tenant A vs. Tenant B sharing collection name | No misrouted keyspace or actor. |
| T15 | Multi-bucket Template | Audit callbacks actually wired to the Template used. |
| T16 | Legacy timestamps lacking timezone | Migration policy and round-trip tests exist. |

Tests must never target shared production buckets; use a test Couchbase instance, unique keys, cleanup, and least-privilege credentials.

## 29. Code review and operations checklist

- [ ] Defined semantics for created/modified time and actor; never mixed with business event timestamps.
- [ ] `@EnableCouchbaseAuditing` enabled in the right imperative context.
- [ ] For reactive flows, enabled `@EnableReactiveCouchbaseAuditing` with a reactive auditor.
- [ ] `auditorAwareRef` and `dateTimeProviderRef` explicitly name the intended beans.
- [ ] No overlapping, unintended auditing infrastructures active simultaneously.
- [ ] Entities have `@Version` when creation auditing must handle pre-assigned IDs.
- [ ] Uses `Instant`/converter-supported temporal types standardized on UTC.
- [ ] Injectable `Clock` configured; production never uses fixed test clocks.
- [ ] Node clocks synchronized with clock skew monitoring enabled.
- [ ] Timestamp precision, display timezones, and JSON format conventions documented.
- [ ] Audit timestamps are never treated as CAS or proof of absolute cross-node ordering.
- [ ] `AuditorAware<T>` generic type matches audit fields.
- [ ] Actor derived from authenticated identity, never from untrusted request bodies/headers.
- [ ] Anonymous authentication handled intentionally.
- [ ] Audit user IDs are stable; raw tokens/JWTs/credentials are never stored.
- [ ] Jobs/service accounts have dedicated actors and clear traceability policies.
- [ ] Async thread pools enforce context propagation/cleanup.
- [ ] Reactive paths use Reactor context, never mutable singleton actors.
- [ ] Tenant authorization and keyspace routing checked before saving.
- [ ] `modifyOnCreate` and `setDates` aligned with schema validation.
- [ ] Direct SDK, SQL++ DML, and ETL have dedicated audit metadata policies.
- [ ] Auditing is not confused with TTL, transactions, or immutable audit history.
- [ ] Create/update tests use controllable clock and actor providers.
- [ ] CAS failure tests verify uncommitted audit metadata is not persisted.
- [ ] Real JSON/CAS verified via SDK in the exact `bucket.scope.collection`.
- [ ] Legacy timestamp migration plan exists if types/formats change.
- [ ] Personal data minimized in audit metadata, responses, and logs.
- [ ] Imports/APIs verified against the resolved Spring Data Couchbase version.

## 30. Applied questions

**Question 1.** Does `Clock.systemUTC()` guarantee all nodes produce timestamps strictly in commit order?

**Answer:** No. It provides UTC `Instant` retrieval, but does not synchronize physical clocks precisely across nodes or with Couchbase Server. CAS and transactions address concurrency and consistency requirements.

**Question 2.** What does `DateTimeProvider.getNow()` return?

**Answer:** `Optional<TemporalAccessor>`. It can return an `Instant` via `Optional.of(Instant.now(clock))`.

**Question 3.** When using only `@CreatedDate` and `@LastModifiedDate`, is `AuditorAware` required?

**Answer:** Not mandatory. The auditor source serves `@CreatedBy/@LastModifiedBy`; `DateTimeProvider` serves date fields.

**Question 4.** If `createdBy` is empty in a scheduled job, should it fall back to `"admin"`?

**Answer:** No. Assign a trusted service/job identity or define an explicit missing-actor policy. Unconditional fallbacks can attribute unauthenticated requests to an admin.

**Question 5.** Can actor `user:7841` write to another tenant simply because auditing records the right ID?

**Answer:** No. The actor is metadata; authorization and tenant routing are separate decisions enforced prior to DB operations.

**Question 6.** Why can an update at 10:00 have an earlier `lastModifiedAt` than a prior update?

**Answer:** Clock skew, migrated data, or different provider policies. Application timestamps are not commit sequence numbers. Inspect time infrastructure and data sources.

**Question 7.** Does `@LastModifiedDate` update automatically when calling Couchbase SDK `collection.upsert` directly?

**Answer:** No. The SDK bypasses Spring Data callbacks; audit values must be populated by the SDK path or wrapping service itself.

**Question 8.** Can a reactive auditor safely use imperative `SecurityContextHolder`?

**Answer:** Do not rely on it by default. Reactive uses `ReactiveSecurityContextHolder` and Reactor context; threads can switch between signals.

**Question 9.** A report needs “when the customer paid”—should `lastModifiedAt` be used?

**Answer:** No. The latest document save might be a migration or note edit rather than payment. Use a dedicated `paidAt` set by the authoritative payment workflow.

**Question 10.** Why should integration tests read JSON with the SDK instead of only `repository.findById`?

**Answer:** To obtain an independent oracle for actual persisted formatting and keyspace; misconfigured save and find paths can otherwise mask each other's routing errors.

## Conclusion

In Spring Data Couchbase, **time** and **actor source** configuration go hand in hand without replacing each other: `DateTimeProvider` supplies timestamps for created/modified dates, while `AuditorAware<T>` or `ReactiveAuditorAware<T>` supplies actors for created/modified by. `@EnableCouchbaseAuditing`/`@EnableReactiveCouchbaseAuditing` wires these components into managed entity lifecycles.

A sound production configuration uses a testable `Clock`, represents timestamps with timezone-unambiguous types like `Instant`, monitors clock skew, derives actors from authenticated principals or trusted service identities, separates requester from executor when needed, and avoids misusing audit metadata as authorization or a business event log. Finally, verify behavior on **the actual write path and exact `bucket.scope.collection`**, because direct SDK/SQL++ DML calls do not automatically invoke Spring Data providers.

## References

1. [Spring Data Commons — Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html): the four annotations, `AuditorAware`, `ReactiveAuditorAware`, date/time types, and default time sources.
2. [Spring Data Commons — DateTimeProvider Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/auditing/DateTimeProvider.html): `Optional<TemporalAccessor> getNow()` signature.
3. [Spring Data Couchbase — EnableCouchbaseAuditing Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/auditing/EnableCouchbaseAuditing.html): `auditorAwareRef`, `dateTimeProviderRef`, `setDates`, and `modifyOnCreate`.
4. [Spring Data Couchbase — EnableReactiveCouchbaseAuditing Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/repository/auditing/EnableReactiveCouchbaseAuditing.html): configuring reactive auditing and actor providers.
5. [Spring Data Couchbase — Entity Modeling & Auditing](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Version` for creation auditing, mapping, and CAS.
6. [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html): auditing in lifecycle callbacks, ordering, and reactive usage.
7. [Spring Security — ReactiveSecurityContextHolder Javadoc](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/core/context/ReactiveSecurityContextHolder.html): retrieving principals from Reactor security context.
8. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): CAS, expiry metadata, get/upsert, and differences from Spring Data mapping.
9. [Couchbase SQL++ — UPDATE](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/update.html): updating documents via Query Service and limits when bypassing entity callbacks.
