# EnableReactiveCouchbaseAuditing and ReactiveAuditorAware in Spring Data Couchbase

In a **Spring WebFlux** application or a worker using `ReactiveCouchbaseRepository`, auditing metadata cannot rely on reading users from synchronous `SecurityContextHolder` like a traditional servlet request. A Reactor stream can be *subscribed* later, switch schedulers, and process many concurrent requests. If the actor is stored in a global variable or a `ThreadLocal` without proper context propagation, Alice's document may be stamped `lastModifiedBy=bob`, or auditor fields may remain blank even for authenticated requests.

**Spring Data Couchbase** provides two dedicated components to solve this:

- `@EnableReactiveCouchbaseAuditing`: enables **reactive auditing infrastructure**.
- `ReactiveAuditorAware<T>`: supplies the **current actor as a `Mono<T>`**, typically backed by the Reactor/Spring Security context.

This lesson belongs to the **Lifecycle and Auditing** chapter in the `SPRING_DATA_COUCHBASE` module. Beyond configuring those two components, we will examine `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, `@LastModifiedBy`, `@Version`/CAS, `ReactiveCouchbaseTemplate`, SQL++, bucket/scope/collection, clocks, retries, and writing integration tests verified against real data with the Couchbase Java SDK.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish `@EnableCouchbaseAuditing` from `@EnableReactiveCouchbaseAuditing` and use only the right one for your pipeline.
2. Implement the exact signature `ReactiveAuditorAware<T>.getCurrentAuditor(): Mono<T>`.
3. Obtain a trusted user ID from `ReactiveSecurityContextHolder` without relying on mutable singletons or `ThreadLocal`.
4. Select the right bean using `auditorAwareRef` when the application has multiple auditors.
5. Configure `DateTimeProvider`, `modifyOnCreate`, and `setDates`, and understand the relationship between creation auditing and `@Version`.
6. Test actors during create/update, missing actor, two concurrent requests, resubscription, and CAS conflicts.
7. Explain boundaries when writing directly via SDK, SQL++ DML, import/ETL, or server-side expiry.
8. Verify results in the exact `bucket.scope.collection` rather than inspecting entities before the publisher completes.

## 2. How reactive auditing differs from imperative auditing

| Criterion | Imperative | Reactive |
| --- | --- | --- |
| Enable auditing | `@EnableCouchbaseAuditing` | `@EnableReactiveCouchbaseAuditing` |
| Actor source | `AuditorAware<T>` | `ReactiveAuditorAware<T>` |
| Actor retrieval method | `Optional<T> getCurrentAuditor()` | `Mono<T> getCurrentAuditor()` |
| Typical security context | `SecurityContextHolder` | `ReactiveSecurityContextHolder` |
| Write path | `CouchbaseRepository`, `CouchbaseTemplate` | `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate` |
| Operation completion | Result/exception when method returns | Publisher requires subscription and emits signals |
| Callbacks | `BeforeConvertCallback`/`AfterConvertCallback` | `ReactiveBeforeConvertCallback`/`ReactiveAfterConvertCallback` |
| Common pitfall | Thread-local context lost when switching executors | Reactor context not propagated to subscription |

The difference lies in the **execution model**. Reactive auditing is not just “renaming `AuditorAware` and calling `Mono.just(...)`” if the value inside the `Mono` was fetched from an unreliable `ThreadLocal`.

### Which type should you use?

If you save entities with `ReactiveCouchbaseRepository.save(...)`, configure reactive auditing and `ReactiveAuditorAware`. If your service uses imperative repositories, use the imperative variants. An application using both may configure each path appropriately, but should never enable overlapping configurations without control or assume an auditor from one style serves the other.

**Check API by version:** `@EnableReactiveCouchbaseAuditing` Javadoc notes availability since the 4.2 line. Do not copy this configuration into an app still running Spring Data Couchbase 4.1 assuming the interface exists; always check your resolved dependency.

## 3. Flow model: principal is resolved upon subscription

```mermaid
flowchart TD
    A["HTTP WebFlux / message / job"] --> B["Authentication, authorization, tenant"]
    B --> C["Service creates Mono from repository.save(entity)"]
    C --> D["Application subscription"]
    E["Reactor SecurityContext"] --> F["ReactiveAuditorAware.getCurrentAuditor()"]
    D --> G["Reactive auditing callback"]
    F --> G
    H["DateTimeProvider"] --> G
    G --> I["Populate created*/lastModified*"]
    I --> J["MappingCouchbaseConverter"]
    J --> K["Couchbase KV write"]
    K --> L{"Completed?"}
    L -->|Yes| M["onNext/onComplete + new CAS"]
    L -->|No| N["onError: CAS, RBAC, timeout ..."]
```

This is a **conceptual** diagram identifying components to test, not a promise that all callbacks run at an exact universal point across every version. Couchbase 6.1 Javadoc describes `ReactiveAuditingEntityCallback` implementing `ReactiveBeforeConvertCallback<Object>` and `ReactiveAfterConvertCallback<Object>`. Ordering between custom callbacks and auditing should be verified via `Ordered` and integration tests on your version.

**Without a subscription, there is no proof the save executed.** An entity having `@CreatedBy` does not guarantee metadata was persisted if `save(...)` merely constructed an unconsumed `Mono`.

## 4. Dependency configuration and version verification

With Spring Boot and reactive Couchbase, use the corresponding starter; Gradle example:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-couchbase-reactive")
    implementation("org.springframework.boot:spring-boot-starter-webflux")

    // Needed only when using Spring Security APIs in the examples.
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("io.projectreactor:reactor-test")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Starter names, versions, and dependency scopes should be checked against your project's Spring Boot BOM; this lesson does not assume a specific version is installed in the workspace. In an environment where build commands can run, check:

```bash
./gradlew dependencyInsight \
  --dependency spring-data-couchbase \
  --configuration runtimeClasspath
```

These commands are **guidance for the learner only**; authoring this lesson does not run Gradle, Testcontainers, or a live server.

When using Maven, run `mvn dependency:tree` to identify the resolved `spring-data-couchbase` version. Do not rely solely on a “current” Javadoc page if the app runs on 4.x/5.x.

### Two packages to distinguish

```java
// Activation specific to reactive Couchbase:
import org.springframework.data.couchbase.repository.auditing.EnableReactiveCouchbaseAuditing;

// Shared auditor SPI from Spring Data Commons:
import org.springframework.data.domain.ReactiveAuditorAware;
```

Neither belongs to `org.springframework.security`. Spring Security only supplies the authentication context for the auditor to read.

## 5. Sample entity with @CreatedDate, @LastModifiedDate, and both By fields

Suppose bucket `shop`, scope `commerce`, and collection `orders` exist.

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
    public void setStatus(String value) { this.status = value; }

    public long getVersion() { return version; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }
    public String getCreatedBy() { return createdBy; }
    public String getLastModifiedBy() { return lastModifiedBy; }
}
```

A reactive repository:

```java
package example.shop.order;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveOrderRepository
        extends ReactiveCouchbaseRepository<OrderDocument, String> {
}
```

**Import note:** `@Scope` and `@Collection` for selecting Couchbase keyspaces reside in `org.springframework.data.couchbase.repository`; do not confuse them with Spring bean's `org.springframework.context.annotation.Scope`.

### Why is @Version needed?

Spring Data Couchbase emphasizes **an entity needs `@Version` so creation auditing detects initial creation reliably**; a brand-new object may already have an application-assigned ID. With `@Version long`, `0L` denotes a new entity under standard detection; upon save/read, this field carries Couchbase's **CAS**, not an auto-incrementing business counter.

If you accept a DTO and construct a new object containing only ID/status while losing CAS, saving an update may be treated as creation, leading to the wrong auditing branch or write errors. Use load → check permissions/state → mutate → save to preserve CAS from the existing document.

## 6. Enabling @EnableReactiveCouchbaseAuditing

Minimal configuration:

```java
package example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableReactiveCouchbaseAuditing;

@Configuration
@EnableReactiveCouchbaseAuditing
public class ReactiveAuditConfiguration {
}
```

This annotation registers reactive auditing infrastructure when processed by Spring in the `ApplicationContext`. It does **not automatically create a trusted principal source** or configure Couchbase credentials, buckets, scopes/collections, or `SecurityWebFilterChain`.

To populate the two “By” fields, add a `ReactiveAuditorAware<String>` bean. To make bean selection explicit, prefer the configuration in the next section.

### Annotation attributes

Couchbase 6.1 Javadoc describes four attributes:

| Attribute | Default | Meaning |
| --- | --- | --- |
| `auditorAwareRef` | `""` | Bean name of `ReactiveAuditorAware<?>` supplying the actor. |
| `dateTimeProviderRef` | `""` | Bean name of `DateTimeProvider` supplying timestamps. |
| `setDates` | `true` | Whether to auto-populate created/modified dates. |
| `modifyOnCreate` | `true` | Whether to populate modified fields when creating a new entity. |

Complete example:

```java
package example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.couchbase.repository.auditing.EnableReactiveCouchbaseAuditing;

@Configuration
@EnableReactiveCouchbaseAuditing(
    auditorAwareRef = "securityReactiveAuditor",
    dateTimeProviderRef = "auditTimeProvider",
    modifyOnCreate = true,
    setDates = true
)
public class ProductionReactiveAuditConfiguration {
}
```

This is an **alternative** to the minimal configuration above; never enable both simultaneously in the same context if they register duplicate infrastructure. Both beans `securityReactiveAuditor` and `auditTimeProvider` must exist with compatible types.

## 7. What does ReactiveAuditorAware<T> actually return?

Spring Data Commons signature:

```java
package org.springframework.data.domain;

public interface ReactiveAuditorAware<T> {

    reactor.core.publisher.Mono<T> getCurrentAuditor();
}
```

`T` is the actor type stored in fields annotated with `@CreatedBy` and `@LastModifiedBy`. If both fields are `String`, use `ReactiveAuditorAware<String>`. If using a value object like `ActorRef`, match the type and configure a suitable converter.

When no actor can be resolved, the auditor can return `Mono.empty()`. **Never return `null` instead of a `Mono`**. Reactor forbids `Mono.just(null)`; if the identity source can be null, use `Mono.justOrEmpty(...)`.

### ReactiveAuditorAware is not equivalent to AuditorAware

```java
// Imperative:
Optional<String> getCurrentAuditor();

// Reactive:
Mono<String> getCurrentAuditor();
```

These two interfaces are separate SPIs; using `AuditorAware<String>` in a reactive app backed by thread-local `SecurityContextHolder` does not guarantee the right current principal when pipelines run.

### Minimal demo bean

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import reactor.core.publisher.Mono;

@Configuration
public class DemoReactiveAuditorBeans {

    @Bean("demoReactiveAuditor")
    ReactiveAuditorAware<String> demoReactiveAuditor() {
        return () -> Mono.just("demo-user");
    }
}
```

This is a **learning example**; never hardcode an actor for all production traffic. When using the demo configuration, set `auditorAwareRef="demoReactiveAuditor"`; do not declare both demo and production configs and leave auditing selection ambiguous.

## 8. Actor source from ReactiveSecurityContextHolder

In Spring Security WebFlux, a request's `SecurityContext` propagates via the **Reactor Context**, rather than assuming every operator runs on a single HTTP thread.

Production bean example:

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
public class ReactiveSecurityAuditorConfiguration {

    @Bean("securityReactiveAuditor")
    ReactiveAuditorAware<String> securityReactiveAuditor() {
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

Step-by-step breakdown:

1. `ReactiveSecurityContextHolder.getContext()` retrieves `SecurityContext` from the Reactor subscriber context.
2. `flatMap(...Mono.justOrEmpty(...))` avoids emitting `null` when `Authentication` is absent.
3. `isAuthenticated()` checks authentication status.
4. Reject `AnonymousAuthenticationToken`: this token can be marked authenticated yet does not represent a logged-in user.
5. `getName()` extracts a principal name per the authentication provider.
6. `filter(!isBlank)` filters out blank actor names.

**Never use raw `auth.getCredentials()`, raw JWTs, or session tokens directly as the actor.** That data is sensitive and can expire. For long-term auditing, prefer an **immutable user ID** from a verified principal/JWT claim.

### Does @CreatedBy automatically authenticate users?

No. Auditing only **records the actor** returned by the provider. Authentication, authorization, and tenant routing must be enforced at the security/service layer. A user knowing a scope name or document ID **does not automatically have permission to modify that document**.

## 9. Principal name or stable ID?

`Authentication.getName()` can be:

- Username (mutable).
- Email (mutable).
- Subject ID from JWT (depending on configuration).
- An identifier from a custom principal.

For long-term traceability, store a stable ID such as `user:7841` rather than an active email address.

Example application principal:

```java
package example.shop.security;

public record ShopPrincipal(
    String userId,
    String displayName
) {}
```

Example auditor accepting only that principal type:

```java
@Bean("stableReactiveAuditor")
ReactiveAuditorAware<String> stableReactiveAuditor() {
    return () -> ReactiveSecurityContextHolder.getContext()
        .flatMap(context ->
            Mono.justOrEmpty(context.getAuthentication())
        )
        .filter(Authentication::isAuthenticated)
        .filter(auth ->
            !(auth instanceof AnonymousAuthenticationToken)
        )
        .map(Authentication::getPrincipal)
        .filter(ShopPrincipal.class::isInstance)
        .map(ShopPrincipal.class::cast)
        .map(ShopPrincipal::userId)
        .filter(id -> !id.isBlank());
}
```

This is an **application-specific option** requiring importing `ShopPrincipal` and authenticating the right principal type. Spring Security does not automatically instantiate `ShopPrincipal` just because you defined the record. If using this auditor, set `auditorAwareRef="stableReactiveAuditor"` on the annotation.

With JWTs/opaque tokens, use only identity claims verified by the authentication layer; never read a raw `X-User` header or request body and trust it as a user ID.

## 10. When security context is missing: what does empty mean?

Several reasons can cause `ReactiveAuditorAware.getCurrentAuditor()` to return `Mono.empty()`:

1. The request is unauthenticated or allowed through an anonymous endpoint.
2. A job runs without an HTTP `SecurityContext`.
3. The pipeline is subscribed in a place lacking the corresponding Reactor context.
4. A publisher was created and manually subscribed, losing the expected context.
5. The principal lacks the type or claim required by the auditor.
6. The security filter chain is misconfigured or tests did not attach authentication.
7. `auditorAwareRef` points to the wrong bean name.

When the actor is empty, `@CreatedBy/@LastModifiedBy` fields remain unpopulated. **Never silently map all such cases to `"admin"` or `"system"`.** That makes unauthenticated requests look like legitimate system actions.

### Where to enforce a “mandatory actor” policy?

When a business flow requires an actor, the service should authenticate/authorize before calling the repository. Do not place authorization responsibilities inside auditing callbacks. You can define a reactive guard in the service:

```java
public Mono<OrderDocument> saveForAuthenticatedUser(
        OrderDocument order) {

    return ReactiveSecurityContextHolder.getContext()
        .flatMap(context ->
            Mono.justOrEmpty(context.getAuthentication())
        )
        .filter(Authentication::isAuthenticated)
        .filter(auth ->
            !(auth instanceof AnonymousAuthenticationToken)
        )
        .switchIfEmpty(Mono.error(
            new org.springframework.security.access.AccessDeniedException(
                "Authentication required"
            )
        ))
        .flatMap(ignored ->
            reactiveOrderRepository.save(order)
        );
}
```

This is an **illustrative service method** with an injected repository. It checks only that *valid authentication exists*, which is not enough to check order ownership or tenant access; real services must perform resource-level authorization.

## 11. DateTimeProvider for reactive auditing

Even though the **actor** uses `ReactiveAuditorAware<T>`, `@EnableReactiveCouchbaseAuditing`'s `dateTimeProviderRef` attribute selects a **`DateTimeProvider`** bean (Spring Data Commons' temporal SPI).

Signature:

```java
package org.springframework.data.auditing;

public interface DateTimeProvider {
    Optional<java.time.temporal.TemporalAccessor> getNow();
}
```

Example using `Instant` and `Clock`:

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
    Clock auditingClock() {
        return Clock.systemUTC();
    }

    @Bean("auditTimeProvider")
    DateTimeProvider auditTimeProvider(Clock auditingClock) {
        return () -> Optional.of(Instant.now(auditingClock));
    }
}
```

Set `dateTimeProviderRef="auditTimeProvider"` in the annotation so auditing picks the right bean.

**Never perform network/HTTP calls or blocking Couchbase queries inside `DateTimeProvider`.** The time source should be fast, consistent, and testable. `Clock.systemUTC()` yields `Instant` on the UTC timeline, but **does not** guarantee clocks across all nodes are perfectly synchronized. Monitor clock skew at the infrastructure level when timestamps are used for incident investigation.

### Is ReactiveAuditorAware required when only tracking timestamps?

No. Spring Data Commons allows auditing solely for `@CreatedDate/@LastModifiedDate` without an actor source. When the entity includes the two “By” fields, an auditor is needed for them to carry meaningful values.

## 12. modifyOnCreate and setDates in reactive flows

These two attributes are not merely cosmetic settings.

| Setting | On new entity | On update |
| --- | --- | --- |
| `modifyOnCreate=true` | Populates created fields; also populates lastModified. | Populates lastModified. |
| `modifyOnCreate=false` | Prioritizes created; modified typically left empty. | Populates modified. |
| `setDates=true` | Auditing populates dates if provider supplies time. | Auditing populates modification time. |
| `setDates=false` | Does not auto-populate audit dates. | Does not auto-populate audit dates. |

If production entities require `lastModifiedAt != null` from creation, keep `modifyOnCreate` aligned with those semantics. If modified fields should appear only after updates, allow them to be nullable at creation.

Never assign `@CreatedDate` from a client-supplied timestamp in JSON requests to “work around” `setDates=false`, unless it is a controlled migration with documented data provenance.

## 13. Distinguishing newness and commit time

A create command:

```java
OrderDocument candidate =
    new OrderDocument("order::" + java.util.UUID.randomUUID(), "NEW");

Mono<OrderDocument> create = reactiveOrderRepository.save(candidate);
```

Before subscription, `candidate.getVersion()` is still `0L`. Once the publisher is consumed and the write succeeds, auditing populates created fields and mapping updates CAS/version.

However, if the save **fails** due to duplicate key, CAS conflict, insufficient write permissions, or timeout, the in-memory entity may already have been mutated by callbacks. That **does not mean the server committed**.

Rules:

- **Newness in Spring Data** depends on entity metadata like `@Version`.
- **Key existence in Couchbase** depends on the actual document in the collection.
- **Business creation** depends on commands, permissions, and idempotency.
- **Commit success** depends on the write outcome, not on whether the auditor ran.

Never manually increment `@Version` as `version++`. CAS is an opaque token issued by Couchbase.

## 14. Reactive service example: read → validate business rules → save

Example using an injected `ReactiveOrderRepository`:

```java
package example.shop.application;

import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ConfirmOrderService {

    private final ReactiveOrderRepository orders;

    public ConfirmOrderService(ReactiveOrderRepository orders) {
        this.orders = orders;
    }

    public Mono<OrderDocument> confirm(String id) {
        return orders.findById(id)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Order not found")
            ))
            .flatMap(order -> {
                if (!"NEW".equals(order.getStatus())) {
                    return Mono.error(
                        new IllegalStateException(
                            "Only NEW orders can be confirmed"
                        )
                    );
                }

                order.setStatus("CONFIRMED");
                return orders.save(order);
            });
    }
}
```

This is a **minimal business skeleton** without authorization/tenant membership checks. Production must authenticate the principal and verify permissions on the specific resource **before DB operations**.

When a request already carries a Reactor `SecurityContext`, the auditor resolves the current actor during the save pipeline. If you manually call `confirm(id).subscribe()` outside the request lifecycle without propagating context, the actor may be empty or errors detached from the caller's handling. **Do not subscribe inside services**; return the `Mono` to the layer owning the request/worker.

### When switching schedulers

Operators like `publishOn(...)` can switch threads. In a properly managed Reactor pipeline, **Reactor Context** holds per-subscriber data; never rely on user `ThreadLocal`s since one thread can serve many subscribers.

## 15. Multiple actors in one app: requests, jobs, and consumers

A system may receive operations from:

```text
HTTP request  -> user:7841
Scheduled job -> job:order-reconcile
Queue worker  -> service:fulfillment-consumer
Admin repair  -> service:manual-data-repair
```

Three common strategies apply:

**Strategy A — Actor from authenticated principal:** for HTTP/WebFlux or authenticated service-to-service calls. `ReactiveSecurityContextHolder` reads identity from the security layer.

**Strategy B — Dedicated job/service actor:** the worker is configured with an identity and sets it strictly within a **trusted execution boundary**. Never fall back to a shared service account for unauthenticated requests.

**Strategy C — Two dedicated domain fields:** store `initiatedBy` (initiating user) and `executedBy` (executing service) when a single `@LastModifiedBy` cannot capture the delegation chain.

### Example actor from Reactor Context for a **controlled job**

A test/worker can define an internal context key:

```java
public final class JobAuditContext {

    public static final String ACTOR_KEY =
        "trusted.audit.actor";

    private JobAuditContext() {}
}
```

Provider dedicated to a **trusted job pipeline**:

```java
@Bean("jobReactiveAuditor")
ReactiveAuditorAware<String> jobReactiveAuditor() {
    return () -> Mono.deferContextual(context ->
        Mono.justOrEmpty(
            context.<String>getOrEmpty(JobAuditContext.ACTOR_KEY)
        )
    );
}
```

Inside an authenticated and authorized worker:

```java
return orderRepository.save(order)
    .contextWrite(ctx ->
        ctx.put(
            JobAuditContext.ACTOR_KEY,
            "job:order-reconciliation"
        )
    );
```

**Important:** this is a **dedicated approach for trusted jobs**, not a general security mechanism. Who can construct the publisher/context must be restricted; if the actor string originates from an unauthenticated public payload, senders can spoof identities. Do not enable both this auditor and the security auditor at once and let infrastructure guess between them. Use separate application contexts/entrypoints with distinct configurations or one unified, controlled actor policy.

## 16. Never use ThreadLocal or mutable singletons as a reactive auditor

Anti-pattern:

```java
@Component
public class UnsafeReactiveAuditor implements ReactiveAuditorAware<String> {

    // UNSAFE: shared across all requests.
    private String currentUser;

    public void setCurrentUser(String value) {
        currentUser = value;
    }

    @Override
    public Mono<String> getCurrentAuditor() {
        return Mono.justOrEmpty(currentUser);
    }
}
```

With two concurrent requests, Request B can overwrite `currentUser` after Request A builds its `Mono` but before A's auditing executes. Result: wrong audit actor, hard to catch in single-threaded unit tests.

Use `ReactiveSecurityContextHolder` or a Reactor Context key attached strictly at a trusted boundary. Never use static mutable fields to pass actor, tenant, request ID, or principal.

### Never use block() inside an auditor

Avoid code like:

```java
// Anti-pattern: turning a reactive lookup into a blocking call.
String user = remoteReactiveUserService.findUser().block();
return Mono.justOrEmpty(user);
```

This can block the event loop, inflate latency, and trigger deadlocks under certain schedulers. If authenticating or loading user details from another service is needed, perform it in the security/service layer with timeouts, error handling, and authorization, then pass a stable identity via context. Auditors should be lightweight, deterministic, and free of business side effects.

## 17. A publisher can be subscribed multiple times

Example:

```java
Mono<OrderDocument> saving = reactiveOrderRepository.save(order);

Mono<OrderDocument> first = saving;
Mono<OrderDocument> second = saving;
```

If both are subscribed separately, **two executions of the save path** may happen (depending on publisher construction, retries, and API semantics). Never assume reusing the `saving` variable turns the write into an “exactly-once transaction.”

Similarly:

```java
reactiveOrderRepository.save(order)
    .retry(2);
```

`retry(2)` can **resubscribe** on upstream errors. A timeout can occur after the server already persisted the write while the client missed the response; callbacks/auditors may run again on the next attempt.

**Implications for auditing:**

- `lastModifiedAt` may be recomputed on another retry attempt.
- The actor may be re-read from the Reactor context.
- `@Version`/CAS on the entity may now be stale, or the server mutation already succeeded with unknown outcome.
- Never treat the auditor having run as proof the save committed.
- Never send emails, payments, or broker messages from auditors/callbacks.

### Retrying CAS properly

On optimistic locking conflicts, the right flow is **reload → check domain and permissions → apply command → save**, never repeating the exact same stale entity/version.

Sketch:

```java
Mono<OrderDocument> attempt =
    Mono.defer(() ->
        orders.findById(id)
            .switchIfEmpty(Mono.error(
                new IllegalArgumentException("Order not found")
            ))
            .flatMap(current -> {
                requireCanConfirm(current); // custom domain guard
                current.setStatus("CONFIRMED");
                return orders.save(current);
            })
    );

return attempt.retryWhen(
    reactor.util.retry.Retry.backoff(
        2, java.time.Duration.ofMillis(50)
    ).filter(error ->
        error instanceof
            org.springframework.dao.OptimisticLockingFailureException
    )
);
```

This is a **service-layer pattern**, requiring `requireCanConfirm`, authorization checks, exception translation, and a retry policy. Do not retry infrastructure/permission/validation errors indiscriminately; avoid non-DB side effects in code blocks that can re-execute.

## 18. How to inspect auditing data after create and update

Expected output with `modifyOnCreate=true` and actor Alice:

```json
{
  "_class": "example.shop.order.OrderDocument",
  "status": "NEW",
  "createdBy": "user:alice",
  "lastModifiedBy": "user:alice",
  "createdAt": "2026-11-25T02:00:00Z",
  "lastModifiedAt": "2026-11-25T02:00:00Z"
}
```

After Bob updates `status=CONFIRMED`:

```json
{
  "_class": "example.shop.order.OrderDocument",
  "status": "CONFIRMED",
  "createdBy": "user:alice",
  "lastModifiedBy": "user:bob",
  "createdAt": "2026-11-25T02:00:00Z",
  "lastModifiedAt": "2026-11-25T03:00:00Z"
}
```

This JSON is a **semantic illustration**, not a contract forcing temporal converters to emit ISO strings. Custom conversions or different releases may serialize dates as numbers or other formats. In tests, inspect the actual stored representation rather than always assuming `getString("createdAt")`.

**Created fields must stay intact across updates.** If a mapper overwrites `createdBy` or drops `@Version` when building an entity from a DTO, auditing can misdetect creation vs. update.

## 19. Unit testing ReactiveAuditorAware: with and without a principal

Assume the auditor bean from section 8 is declared in `ReactiveSecurityAuditorConfiguration`.

Test with `Authentication` placed in the Reactor context:

```java
package example.shop.config;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.test.StepVerifier;

class ReactiveSecurityAuditorTest {

    @Test
    void authenticatedPrincipalIsReturned() {
        var auth = new UsernamePasswordAuthenticationToken(
            "user:alice",
            "unused",
            List.of()
        );

        var auditor =
            new ReactiveSecurityAuditorConfiguration()
                .securityReactiveAuditor();

        StepVerifier.create(
            auditor.getCurrentAuditor()
                .contextWrite(
                    ReactiveSecurityContextHolder
                        .withAuthentication(auth)
                )
        )
        .expectNext("user:alice")
        .verifyComplete();
    }

    @Test
    void missingSecurityContextReturnsEmpty() {
        var auditor =
            new ReactiveSecurityAuditorConfiguration()
                .securityReactiveAuditor();

        StepVerifier.create(auditor.getCurrentAuditor())
            .verifyComplete();
    }
}
```

In the same package, tests can call package-private bean methods. For other package layouts, extract an accessible provider class or test via a Spring test context.

Use the `UsernamePasswordAuthenticationToken` constructor **with authorities** in the example so the token starts authenticated; do not use the two-argument constructor if `isAuthenticated=true` is required.

### Testing anonymous users

Create a valid `AnonymousAuthenticationToken` and attach it via `contextWrite(...)`; assert the publisher completes empty. This catches filters that only check `isAuthenticated()` and accidentally accept anonymous principals.

**Isolation note:** if a test harness attaches a `SecurityContext` on the Reactor context, the “missing” test must run in an isolated publisher/context. Never treat a unit test verifying the auditor alone as proof that an endpoint authorizes users.

## 20. Testing auditing configuration with a controllable DateTimeProvider

To avoid tests depending on `Instant.now()`, create a test clock.

Test source example:

```java
package example.shop.test;

import java.time.Instant;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.data.auditing.DateTimeProvider;

public final class MutableAuditClock {

    private final AtomicReference<Instant> now =
        new AtomicReference<>(
            Instant.parse("2026-11-25T02:00:00Z")
        );

    public void set(Instant timestamp) {
        now.set(timestamp);
    }

    public DateTimeProvider provider() {
        return () -> Optional.of(now.get());
    }
}
```

Dedicated test configuration for reactive auditing:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.data.auditing.DateTimeProvider;
import org.springframework.data.couchbase.repository.auditing.EnableReactiveCouchbaseAuditing;

@TestConfiguration
@EnableReactiveCouchbaseAuditing(
    auditorAwareRef = "securityReactiveAuditor",
    dateTimeProviderRef = "testAuditTime",
    modifyOnCreate = true
)
public class ReactiveAuditingTestConfiguration {

    @Bean
    MutableAuditClock mutableAuditClock() {
        return new MutableAuditClock();
    }

    @Bean("testAuditTime")
    DateTimeProvider testAuditTime(MutableAuditClock clock) {
        return clock.provider();
    }
}
```

In the test context, **never activate both production auditing configuration and test configuration simultaneously** if both register auditing unintentionally. Design an isolated context or override cleanly. The test config above references `securityReactiveAuditor` defined in section 8, so ensure that bean is imported/scanned.

A shared `MutableAuditClock` across parallel tests can mix timestamps; isolate tests or disable parallelism for that test group.

## 21. Integration test: Alice creates, Bob updates

Suppose the integration test has:

- Couchbase test bucket `shop`, scope `commerce`, collection `orders`.
- `ReactiveOrderRepository` from the Spring context.
- `MutableAuditClock`/`ReactiveAuditorAware<String>` properly registered.
- Couchbase Java SDK `Cluster` for independent verification reads.
- JUnit/`StepVerifier` and required static assertions.

Test skeleton example:

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class ReactiveOrderAuditingIT {

    @Autowired ReactiveOrderRepository orders;
    @Autowired MutableAuditClock clock;

    private static UsernamePasswordAuthenticationToken auth(
            String userId) {

        return new UsernamePasswordAuthenticationToken(
            userId, "unused", List.of()
        );
    }

    @Test
    void createAndUpdateUseEachSubscribersPrincipal() {
        String id = "it::audit::" + UUID.randomUUID();
        Instant t1 = Instant.parse("2026-11-25T02:00:00Z");
        Instant t2 = Instant.parse("2026-11-25T03:00:00Z");

        clock.set(t1);

        Mono<OrderDocument> insert =
            orders.save(new OrderDocument(id, "NEW"))
                .contextWrite(
                    ReactiveSecurityContextHolder.withAuthentication(
                        auth("user:alice")
                    )
                );

        StepVerifier.create(insert)
            .assertNext(created -> {
                assertNotNull(created.getCreatedAt());
                assertEquals("user:alice", created.getCreatedBy());
                assertEquals("user:alice", created.getLastModifiedBy());
                assertEquals(t1, created.getCreatedAt());
            })
            .verifyComplete();

        clock.set(t2);

        Mono<OrderDocument> update =
            orders.findById(id)
                .flatMap(current -> {
                    current.setStatus("CONFIRMED");
                    return orders.save(current);
                })
                .contextWrite(
                    ReactiveSecurityContextHolder.withAuthentication(
                        auth("user:bob")
                    )
                );

        StepVerifier.create(update)
            .assertNext(updated -> {
                assertEquals("user:alice", updated.getCreatedBy());
                assertEquals(t1, updated.getCreatedAt());
                assertEquals("user:bob", updated.getLastModifiedBy());
                assertEquals(t2, updated.getLastModifiedAt());
            })
            .verifyComplete();
    }
}
```

This is an **integration test skeleton**, not a standalone runnable test with just this snippet; it needs a Spring Boot test context, Couchbase test server, repository configuration, security auditor bean, fixtures, cleanup, and entity/clock imports.

### Conditions for a strong test

- Seed isolated data per test using random IDs.
- Test both `findById` and queries/Templates if the app actually uses them.
- When testing concurrent actors, **never use a single mutable clock changing values between two publishers**; use a fixed clock or isolated contexts.
- Do not assert only the entity emitted by the publisher; verify KV state on the server via the SDK.

## 22. Independent oracle: inspecting JSON in the right collection

After the create/update test, use the Java SDK outside the reactive pipeline:

```java
var result = sdkCluster.bucket("shop")
    .scope("commerce")
    .collection("orders")
    .get(id);

var json = result.contentAsObject();

assertEquals("user:alice", json.getString("createdBy"));
assertEquals("user:bob", json.getString("lastModifiedBy"));
```

Because this is a blocking SDK call inside **a test method** after `StepVerifier` finishes, it is acceptable for verification. Never make similar blocking SDK calls inside reactive `map/flatMap` operators on the production event loop.

The `@Version` field maps **CAS**; CAS metadata is not a regular JSON field. You can compare `result.cas()` against the version materialized by Spring Data according to your version specification.

**Why use an independent oracle?** If both `repository.save` and `repository.findById` are misconfigured to point at `shop.archive.orders`, save/find tests may still pass. Direct SDK reads from `shop.commerce.orders` immediately catch namespace mismatches.

## 23. Concurrency test: two requests must never mix actors

A test showcasing the core value of `ReactiveAuditorAware`:

```text
Publisher A:
  id=order::A
  Reactor authentication=user:alice

Publisher B:
  id=order::B
  Reactor authentication=user:bob

Both run concurrently:
  saved(order::A).createdBy == user:alice
  saved(order::B).createdBy == user:bob
```

Sketch:

```java
Mono<OrderDocument> a =
    orders.save(new OrderDocument(idA, "NEW"))
        .contextWrite(
            ReactiveSecurityContextHolder
                .withAuthentication(auth("user:alice"))
        );

Mono<OrderDocument> b =
    orders.save(new OrderDocument(idB, "NEW"))
        .contextWrite(
            ReactiveSecurityContextHolder
                .withAuthentication(auth("user:bob"))
        );

StepVerifier.create(Mono.zip(a, b))
    .assertNext(tuple -> {
        assertEquals("user:alice",
            tuple.getT1().getCreatedBy());
        assertEquals("user:bob",
            tuple.getT2().getCreatedBy());
    })
    .verifyComplete();
```

Place this in a test where `orders` and `auth` are defined. `Mono.zip` subscribes to both branches and can execute them concurrently. For reliable concurrency tests, inspect raw JSON too and consider stress iterations within CI limits.

Never use a global `currentActor` variable and claim concurrency safety; assert actors per subscriber context.

## 24. Error testing: empty auditor, CAS conflicts, and callback re-execution

Three distinct test cases:

**Case 1: missing principal.** When business policy requires a user, the service must return an authorization error before saving. If empty actors are allowed, “By” audit fields remain null; assert matching contract behavior.

**Case 2: CAS conflict.** Two publishers read the same document/CAS. Writer A saves first; Writer B saves stale data and must be rejected under optimistic locking semantics. Never infer from callbacks setting `lastModifiedBy=bob` that Bob updated successfully.

**Case 3: retry/resubscription.** When a command retries, `ReactiveAuditorAware` may be invoked again. Verify the actor still comes from the exact Reactor context, normalizers/callbacks emit no external notifications, and retries do not duplicate business commands unchecked.

### CAS conflict test sketch

```java
Mono<OrderDocument> staleAttempt =
    Mono.zip(
        orders.findById(id),
        orders.findById(id)
    )
    .flatMap(pair -> {
        OrderDocument first = pair.getT1();
        OrderDocument second = pair.getT2();

        first.setStatus("CONFIRMED");
        second.setStatus("CANCELLED");

        return orders.save(first)
            .then(orders.save(second));
    });
```

Real tests need fixtures, actors/contexts, version-appropriate error assertions, and verification of the final server status. **Never use the same publisher or object reference for both reads** when simulating two writers; verify both initial reads carry identical CAS and one becomes stale after the other's mutation.

## 25. Does ReactiveCouchbaseTemplate receive auditing?

Reactive Template API example:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;

Mono<OrderDocument> persisted =
    reactiveCouchbaseTemplate
        .upsertById(OrderDocument.class)
        .inScope("commerce")
        .inCollection("orders")
        .one(order);
```

This is a Spring Data mapping path and can participate in lifecycle callbacks/auditing when the Template is configured properly. **Do not assume from the class name `ReactiveCouchbaseTemplate` that every custom Template automatically shares the same callbacks**. If a project configures multiple buckets or manually builds converters/Templates, write dedicated integration tests on those paths.

Test both paths:

| Path | Assertion |
| --- | --- |
| `ReactiveOrderRepository.save(entity)` | Created/modified actor and timestamps are correct. |
| `ReactiveCouchbaseTemplate.upsertById(...).one(entity)` | Callbacks/auditing actually execute on that specific Template. |

Differences among `insert`, `replace`, and `upsert` also affect newness/CAS semantics. Never use unconditional upsert to replace authorization or optimistic locking.

## 26. Actors do not determine tenants or collections

A user may belong to multiple tenants:

```text
user:alice -> tenant_acme:WRITE
user:alice -> tenant_globex:READ
```

If both scopes contain a collection named `orders`:

```text
shop.tenant_acme.orders
shop.tenant_globex.orders
```

`ReactiveAuditorAware<String>` only supplies actor `user:alice`. It **does not grant blanket permission** across both scopes.

Safe workflow:

1. Authenticate principal from token/session/service identity.
2. Verify membership and permissions on the requested tenant/document.
3. Resolve keyspace from a trusted registry.
4. Select the matching repository/Template.
5. Perform business validation.
6. Save through Spring Data, letting auditing populate metadata from subscriber context.
7. If business events are required, use a reliable outbox/workflow rather than sending inside an auditor.

Never infer tenant from the callback's `collection="orders"` parameter; that is not the full `bucket.scope.collection`, and multiple tenants can share the same collection name.

## 27. Access paths that bypass reactive auditing

| Access path | Does ReactiveAuditorAware run automatically? |
| --- | --- |
| `ReactiveCouchbaseRepository.save(entity)` | Yes, if reactive auditing is enabled and the publisher is consumed. |
| `ReactiveCouchbaseTemplate` mapping operations | Yes, depending on Template/callback wiring. |
| Couchbase Java SDK `collection.upsert(...)` | **Does not** invoke Spring Data auditing callbacks. |
| Direct Couchbase Reactive SDK `reactiveCollection.upsert(...)` | **Does not** invoke Spring Data auditing callbacks. |
| Direct SQL++ `UPDATE/INSERT/MERGE` | **Does not** run per-document Java callbacks. |
| Import/ETL/XDCR | Does not automatically run Spring Data callbacks in the app JVM. |
| Server-side TTL expiry | Not a save through Spring Data. |

If a worker executes SQL++:

```sql
UPDATE `shop`.`commerce`.`orders` AS o
USE KEYS $documentId
SET o.status = $newStatus,
    o.lastModifiedBy = $actorId,
    o.lastModifiedAt = $timestamp;
```

supply `$actorId` from a verified identity and `$timestamp` in converter-compatible schema so data stays consistent. Query Service knows nothing about your application's `ReactiveAuditorAware`. A SQL++ update also does not enforce `@Version`/CAS from Java entities without explicit concurrency conditions.

## 28. Common pitfalls and fixes

| Symptom | Cause | Remediation |
| --- | --- | --- |
| `@CreatedBy` null in reactive save | Reactive auditing disabled, missing auditor bean, or empty context actor. | Check `@EnableReactiveCouchbaseAuditing`, `auditorAwareRef`, and subscriber context. |
| Imperative auditing works, reactive does not | Used only `@EnableCouchbaseAuditing`/`AuditorAware`. | Enable reactive annotation and register `ReactiveAuditorAware`. |
| Auditor picks another user under concurrent requests | Mutable singleton or broken ThreadLocal propagation. | Use Reactor Context/`ReactiveSecurityContextHolder`. |
| `Mono.just(user)` throws when user is null | Reactor forbids null elements. | Use `Mono.justOrEmpty(...)`. |
| Anonymous user recorded as creator | Filtered only `isAuthenticated`. | Filter `AnonymousAuthenticationToken` and check security policy. |
| Jobs always stamp `"admin"` | Fallback conflates trusted jobs with anonymous requests. | Provision controlled service/job identities. |
| `createdAt` populated while `createdBy` is empty | Time provider works, auditor lacks identity. | Test actor source and principal propagation. |
| Created fields missing when ID is pre-assigned | Entity lacks `@Version`, misclassified as update. | Add/test `@Version` and creation path. |
| Last-modified missing on create | `modifyOnCreate=false` or missing actor/time. | Choose semantics and test against config. |
| All documents share identical timestamps | Test fixed clock leaked to production. | Inspect beans/profiles. |
| Test creates Mono but writes nothing | Never subscribed. | Use `StepVerifier`/WebFlux requests to consume. |
| `block()` inside auditor causes stalls | Blocking I/O on event loop. | Read existing principal from context; keep network I/O outside. |
| `retry(2)` fails to resolve CAS conflict | Retries the same stale entity/version. | Reload, re-check domain rules, and save with fresh CAS. |
| Callback set `lastModifiedBy` yet save failed | Mutation after callback failed. | Trust commit outcome, not in-memory JVM state. |
| Reactive Template lacks auditing | Custom Template missing callback wiring. | Test every Template and repository. |
| SQL++ update leaves audit fields stale | DML bypasses JVM callbacks. | Set metadata explicitly in DML/transactions. |
| Audit actor right yet data lands in wrong tenant | Auditor does not replace authorization/routing. | Verify tenant membership + keyspace before write. |
| SQL++ query misses new document | Index/scan consistency lag. | Verify via KV; evaluate `REQUEST_PLUS` if needed. |
| Actor metadata contains email/token | Identity not minimized. | Store stable ID; avoid unnecessary secrets/PII. |

## 29. Pre-deployment test matrix

| Code | Scenario | What to prove |
| --- | --- | --- |
| R01 | Reactive auditor with authenticated principal | Emits expected `Mono<String>` user ID. |
| R02 | Missing `SecurityContext` | Empty publisher or service rejection per policy. |
| R03 | Anonymous token | Anonymous actor never recorded as real user. |
| R04 | Create entity with `@Version long=0` | Created fields populated. |
| R05 | `modifyOnCreate=true` | Last-modified fields also populated on creation. |
| R06 | `modifyOnCreate=false` | Create/update semantics hold. |
| R07 | Update by Bob | Created remains Alice, modified becomes Bob. |
| R08 | Two concurrent subscribers | No actor mixing across documents. |
| R09 | `publishOn`/different scheduler | Reactor context preserved properly. |
| R10 | Resubscribe/retry | No external side effects and no wrong actor recorded. |
| R11 | Stale CAS | Failed mutation does not update server audit metadata. |
| R12 | Custom/multi-bucket Template | Audit callback runs on the actual Template used. |
| R13 | Direct SQL++ / reactive SDK | No assumption Spring auditing runs automatically. |
| R14 | Tenant A/B sharing collection name | Routing/authorization right, metadata in right keyspace. |
| R15 | Job service principal | Trusted job actor used, never falling back to admin for requests. |
| R16 | Fixed `DateTimeProvider` clock | Stable timestamps of expected type. |
| R17 | Legacy documents missing audit fields | Migration/compatibility strategy in place. |
| R18 | SDK oracle | JSON, CAS, and actor verified in real collection. |

Use a Couchbase test instance/Testcontainers in test environments with unique IDs and proper cleanup. Never run lifecycle validation against a production bucket.

## 30. Applied questions

**Question 1.** Why does `ReactiveAuditorAware<T>` return `Mono<T>` instead of `Optional<T>`?

**Answer:** Reactive APIs must resolve the actor from the subscriber context without blocking; `Mono<T>` fetches identity when the pipeline is subscribed. `Optional<T>` is the imperative auditor contract.

**Question 2.** Is `@EnableCouchbaseAuditing` alone enough for auditing via `ReactiveCouchbaseRepository`?

**Answer:** Do not assume so. Reactive has its own `@EnableReactiveCouchbaseAuditing` annotation and `ReactiveAuditorAware` SPI; configure and test the reactive path explicitly.

**Question 3.** Should `SecurityContextHolder.getContext()` be used inside a reactive auditor?

**Answer:** Do not rely on `ThreadLocal`; use `ReactiveSecurityContextHolder.getContext()` and Reactor Context for reactive pipelines.

**Question 4.** Why is `isAuthenticated()` insufficient to confirm a real user?

**Answer:** An `AnonymousAuthenticationToken` can be marked authenticated. Filter out anonymous tokens and check principals per policy.

**Question 5.** When no valid actor exists, should `getCurrentAuditor()` return `null` or `Mono.empty()`?

**Answer:** `Mono.empty()` or an error per contract. Never return a `null` publisher.

**Question 6.** Reactive auditing is configured and code creates `Mono<OrderDocument> saved = repository.save(order)`. Does that prove DB persistence?

**Answer:** Not yet. A subscriber/`StepVerifier` or WebFlux runtime must consume the publisher and verify the outcome.

**Question 7.** Two users save concurrently across different schedulers—how do you prevent actor mix-ups?

**Answer:** Resolve identity from the Reactor subscriber context (`ReactiveSecurityContextHolder`), never from mutable singletons or `ThreadLocal`s.

**Question 8.** Which SPI does `dateTimeProviderRef` on the reactive annotation reference?

**Answer:** Spring Data Commons' `DateTimeProvider`; `auditorAwareRef` selects the `ReactiveAuditorAware` bean.

**Question 9.** What role does `@Version` play in Couchbase reactive auditing?

**Answer:** It distinguishes new vs. existing entities and carries CAS for optimistic locking, especially critical with pre-assigned IDs. Never increment version like a counter.

**Question 10.** Does a direct reactive SDK JSON write automatically trigger `ReactiveAuditorAware`?

**Answer:** No. It bypasses the Spring Data lifecycle; actor/timestamps must be supplied on that SDK path.

**Question 11.** `lastModifiedBy` was populated on the entity, yet the save failed with a CAS error. Can the actor be considered to have updated successfully?

**Answer:** No. Auditing callbacks can run prior to the mutation; only committed server state confirms success.

**Question 12.** Why shouldn't `createdBy` decide which tenant can be accessed?

**Answer:** It only records the current actor; it does not replace membership/authorization checks and does not carry full `bucket.scope.collection` context.

## 31. Code review checklist

- [ ] Verified resolved Spring Data Couchbase and Commons versions.
- [ ] Enabled `@EnableReactiveCouchbaseAuditing` for reactive paths in the right context.
- [ ] No unintended overlapping auditing configurations.
- [ ] `ReactiveAuditorAware<T>` bean generic type matches `@CreatedBy/@LastModifiedBy`.
- [ ] `getCurrentAuditor()` returns `Mono<T>`, never null and never blocking.
- [ ] `auditorAwareRef` selects the exact bean when multiple auditors exist.
- [ ] `DateTimeProvider` configured cleanly with no blocking I/O.
- [ ] `modifyOnCreate` and `setDates` match auditing contracts.
- [ ] Entities have `@Version` for creation detection with pre-assigned IDs.
- [ ] User ID derived from authenticated principal, preferring stable IDs.
- [ ] Anonymous authentication rejected and empty actors handled per policy.
- [ ] No raw JWTs, secrets, or passwords stored in audit metadata.
- [ ] Jobs/consumers use explicit service identities or `initiatedBy`/`executedBy`.
- [ ] No static singletons or mutable `ThreadLocal`s used as reactive actor sources.
- [ ] Reactor `SecurityContext` propagated to the right subscriber.
- [ ] Services enforce authorization and tenant scoping before DB operations.
- [ ] No self-subscription or blocking inside services or reactive auditors.
- [ ] Retry/CAS conflict logic reloads/revalidates within bounds; no non-DB side effects in auditors.
- [ ] Repositories and custom `ReactiveCouchbaseTemplate` instances tested for callbacks/auditing.
- [ ] SQL++, direct SDK, and ETL paths have dedicated audit policies.
- [ ] Timestamps treated strictly as save audit metadata, not event history or TTL.
- [ ] Create/update tested with two actors and a controllable clock.
- [ ] Tests cover anonymous users, missing context, and concurrent principals.
- [ ] JSON/CAS verified directly via SDK in the exact `bucket.scope.collection`.
- [ ] Committed state never inferred merely from JVM objects having audit fields populated.

## Conclusion

**`@EnableReactiveCouchbaseAuditing` enables auditing infrastructure for reactive pipelines; `ReactiveAuditorAware<T>` supplies the actor as a `Mono<T>` within the subscriber context.** This is the right pattern for keeping identities consistent when Reactor switches schedulers or executes many concurrent requests.

A solid configuration combines an entity with `@Version` and the four audit annotations, a trusted auditor bean selected via `auditorAwareRef`, a clean `DateTimeProvider`, and a Spring Security Reactor context or trusted job context. Auditing does not replace authorization, CAS, TTL, transactions, or an immutable audit trail. Prove correctness with **`StepVerifier` + integration tests + an SDK oracle in the exact `bucket.scope.collection`**, while accounting for access paths that bypass Spring Data callbacks.

## References

1. [Spring Data Couchbase 6.1 — EnableReactiveCouchbaseAuditing Javadoc](https://docs.spring.io/spring-data/couchbase/docs/6.1.x/api/org/springframework/data/couchbase/repository/auditing/EnableReactiveCouchbaseAuditing.html): `auditorAwareRef`, `dateTimeProviderRef`, `setDates`, `modifyOnCreate`, and reactive configuration.
2. [Spring Data Commons — ReactiveAuditorAware Javadoc](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/ReactiveAuditorAware.html): `Mono<T> getCurrentAuditor()` signature.
3. [Spring Data Commons — Auditing Reference](https://docs.spring.io/spring-data/commons/reference/auditing.html): the four auditing annotations, `ReactiveAuditorAware`, and Spring Security examples.
4. [Spring Data Couchbase 6.1 — ReactiveAuditingEntityCallback Javadoc](https://docs.spring.io/spring-data/couchbase/docs/6.1.x/api/org/springframework/data/couchbase/core/mapping/event/ReactiveAuditingEntityCallback.html): reactive auditing callback, `ReactiveBeforeConvertCallback`, and `ReactiveAfterConvertCallback`.
5. [Spring Data Couchbase — Modeling Entities](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Version`, CAS, and requirements for creation auditing detection.
6. [Spring Data Commons — Entity Callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html): checkpoint callbacks, ordering, and differences between imperative and reactive.
7. [Spring Security — ReactiveSecurityContextHolder Javadoc](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/core/context/ReactiveSecurityContextHolder.html): security context in Reactor.
8. [Spring Data Couchbase — ReactiveCouchbaseTemplate Javadoc](https://docs.spring.io/spring-data/couchbase/docs/current/api/org/springframework/data/couchbase/core/ReactiveCouchbaseTemplate.html): reactive fluent operations and mapping/templates.
9. [Project Reactor — Context Reference](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): per-subscriber context, `contextWrite`, `deferContextual`.
10. [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): CAS, KV mutations, direct SDK, and reading actual documents.
