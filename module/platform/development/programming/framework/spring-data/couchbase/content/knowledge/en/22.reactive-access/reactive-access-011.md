# Reactive Auditing and Resolving the Actor from Context

In **SPRING_DATA_COUCHBASE**, business requirements often ask when a document was created, who created it, who modified it last, and when the latest modification occurred. When an application uses Spring WebFlux and `ReactiveCouchbaseRepository`, reading the actor solely from a `ThreadLocal` bound to an HTTP thread is no longer safe: a Reactor pipeline can run across multiple threads, and a background job may have no HTTP request at all.

**Reactive auditing** binds audit metadata to **the subscription lifecycle and save operation**, while obtaining identity from a **trusted context** such as the Spring Security reactive context or a verified job message. Within the **SPRING_DATA_COUCHBASE** module, this lesson belongs to the **Reactive Access** chapter and situates auditing alongside document mapping, repositories, `ReactiveCouchbaseTemplate`, SQL++, buckets/scopes/collections, indexes, TTL, CAS, transactions, and Couchbase operational requirements.

> **Core principle:** The actor must come from an authenticated identity or verified business source; audit metadata must be applied **on the right write path**; and `@CreatedBy`/`@LastModifiedBy` do not turn a document into an **immutable history log**. To guarantee atomic document updates together with audit events, use a properly scoped transaction/outbox supported by your API version.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **entity auditing metadata** from an **audit trail/event log**.
2. Describe the roles of `@CreatedBy`, `@LastModifiedBy`, `@CreatedDate`, and `@LastModifiedDate`.
3. Use Spring Data Commons' `ReactiveAuditorAware<T>` to resolve the actor as a publisher.
4. Read identity from `ReactiveSecurityContextHolder` without trusting client-supplied usernames or tenants.
5. Understand `Reactor Context`, `contextWrite`, `deferContextual`, and why ordinary `ThreadLocal`/MDC is not the default choice.
6. Design policies for user requests, service accounts, scheduled jobs, and delegated ("on-behalf-of") work.
7. Verify **reactive auditing support in your actual Spring Data Couchbase version**, rather than copying JPA/MongoDB/R2DBC configs assuming they work identically.
8. Choose between entity callback auditing and **explicit audit metadata stamping in services**.
9. Protect `createdBy`/`createdAt` from client JSON overwrites, and handle concurrent updates with CAS.
10. Identify write paths that **bypass entity auditing**: direct SDK calls, SQL++ DML, sub-document ops, and bulk imports.
11. Design audit events with deterministic IDs, idempotency, retention, and transactions/outboxes where needed.
12. Verify behavior using `StepVerifier`, integration tests, and metrics under retries, timeouts, cancellations, and background jobs.

## 2. Two Concepts That Must Stay Separate: Metadata and History

A customer document may contain:

```json
{
  "tenant_id": "tenant-a",
  "customer_code": "C001",
  "display_name": "Lan Anh",
  "status": "ACTIVE",
  "created_by": "user-123",
  "created_at": "2026-11-20T09:00:00Z",
  "last_modified_by": "user-456",
  "last_modified_at": "2026-11-25T03:00:00Z"
}
```

This is **current-state metadata**. It answers:

- Who initially created the document?
- When was the document created?
- Who performed the last write recorded by the application?
- When did the latest application-recorded update happen?

It does **not** automatically answer:

- Who modified it on every prior edit?
- What changed from which old value to which new value?
- Which commands were rejected and why?
- Whether a change was actually permitted by policy?
- Can you prove the audit history was never edited or deleted?

To answer those questions, you need a separate **audit trail**, such as events carrying `eventId`, `commandId`, `actorId`, `tenantId`, `action`, `entityId`, `occurredAt`, and permitted change details.

| Mechanism | Purpose | Limitations |
| --- | --- | --- |
| `@CreatedBy` / `@LastModifiedBy` | Creator/modifier metadata on the entity | Overwritten on updates; holds no full history. |
| `@CreatedDate` / `@LastModifiedDate` | Timestamp metadata on the entity | Does not prove synchronized clocks; keeps no prior timestamps. |
| App audit event | Records each business event | Needs durable storage, deduplication, and access control. |
| Outbox | Syncs data mutations and emitted events | Requires implemented transactions, consumers, and idempotency. |
| Database/server access logs | Tracks infrastructure requests/operations | Does not replace business identity or change rationale. |

**Never claim in security documentation that adding four annotations provides a complete or tamper-proof audit trail.**

## 3. Actor Flow in a Reactive Application

A request can flow through:

```mermaid
flowchart TD
    A[HTTP request] --> B[Spring Security authentication]
    B --> C[Reactive SecurityContext]
    C --> D[Service extracts trusted actor/tenant]
    D --> E[Repository / ReactiveCouchbaseTemplate]
    E --> F[Entity mapping / auditing callback if supported]
    F --> G[Couchbase SDK and KV/Query Service]
    G --> H[Saved document]
    D --> I[Audit event / outbox when needed]
```

Key design questions:

1. What is the **identity**: username, immutable user ID, service principal, or delegated actor?
2. Is the **source** trustworthy: server-authenticated principal or client-set header?
3. **Lifecycle**: is the publisher returned to WebFlux/workers within one shared subscription?
4. **Write path**: does it go through entity lifecycle auditing callbacks, or directly via SDK/SQL++?
5. **Durability**: must data and audit event commit atomically, or is eventual consistency acceptable?
6. **Errors/cancellation**: was metadata sent to Couchbase already; might the request retry or commit despite caller timeout?

### 3.1. Auditing Does Not Replace Authorization

A document carrying `last_modified_by = user-123` does not prove `user-123` is authorized to update it. Enforce tenant, role, and business-rule checks **before mutating**, and guard against TOCTOU races using CAS/transactions when conditions can change.

## 4. Document Mapping and Auditing Annotations

Suppose the CRM uses bucket `app`, scope `crm`, collection `customers`. Illustrative entity:

```java
package example.crm;

import java.time.Instant;
import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_code")
    private String customerCode;

    @Field("display_name")
    private String displayName;

    @Field
    private String status;

    @CreatedBy
    @Field("created_by")
    private String createdBy;

    @CreatedDate
    @Field("created_at")
    private Instant createdAt;

    @LastModifiedBy
    @Field("last_modified_by")
    private String lastModifiedBy;

    @LastModifiedDate
    @Field("last_modified_at")
    private Instant lastModifiedAt;

    @Version
    private Long version;

    protected Customer() { }

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getCustomerCode() { return customerCode; }
    public String getDisplayName() { return displayName; }
    public String getStatus() { return status; }
    public String getCreatedBy() { return createdBy; }
    public Instant getCreatedAt() { return createdAt; }
    public String getLastModifiedBy() { return lastModifiedBy; }
    public Instant getLastModifiedAt() { return lastModifiedAt; }

    public void setDisplayName(String name) {
        this.displayName = name;
    }

    public void setStatus(String value) {
        this.status = value;
    }

    // Constructors/factories and other accessors omitted.
}
```

Here:

- `@CreatedBy` marks the property receiving the creator from supported auditing infrastructure.
- `@LastModifiedBy` marks the property receiving the latest modifier.
- `@CreatedDate` and `@LastModifiedDate` mark auditing timestamps.
- `@Field` maps Java names to JSON fields.
- `@Id` maps the Couchbase document ID; `@Version` supports optimistic locking/CAS when the write path supports it.
- `Instant` requires version-compatible converters/JSON serialization; verify via readback rather than assuming every config stores ISO strings like the JSON example.

**Important:** These annotations are metadata only. Adding annotations **does not prove** fields will be populated in every reactive operation. Enable auditing using configuration **genuinely supported by your Spring Data Couchbase release**, and test reactive saves, updates, callbacks, mappings, and auditor resolution.

Illustrative repository for CRUD and auditor queries:

```java
package example.crm;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface CustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByLastModifiedBy(String actorId);
}
```

Querying by Java field `lastModifiedBy` needs a secondary index and keyword/return-type verification in your Spring Data Couchbase version. `findById`/`save` are inherited from the repository.

## 5. Lifecycle of Created/Modified Fields

A sensible business model:

| Phase | `createdBy` | `createdAt` | `lastModifiedBy` | `lastModifiedAt` |
| --- | --- | --- | --- | --- |
| Initial creation | Creating actor | Creation time | Per policy: creator or unset | Per policy: creation time or unset |
| Valid update | **Preserved** | **Preserved** | Updating actor | Update time |
| Save with no content change | Preserved | Preserved | May change if callback treats save as modification | May change per auditing policy |
| Upsert/replace | Depends on create/update detection and API path | Must verify | May be overwritten | May be overwritten |
| Hard delete | Document gone, no fields remain | Document gone | Unreadable after deletion | Unreadable after deletion |

Never promise `createdAt` is immutable if clients can send raw entities containing that field straight into replace/save. Enforce immutability in services, field permissions, transactions/CAS, and tests.

### 5.1. Auditing Differs Between Insert and Update

On create, the actor must be resolved **before writing**. On update, created fields must stay intact while modified fields come from **this operation's** context. A job updating thousands of documents as one actor may share one stable actor ID while assigning timestamps per document/save depending on policy.

### 5.2. A Successful `save` Does Not Prove the Modifier Was Stamped

If auditing callbacks are disabled, `ReactiveAuditorAware` is missing, context is absent, or the save path skips callbacks, `lastModifiedBy` can remain null or stale. **Verify with readbacks** from real Couchbase.

## 6. What Is `ReactiveAuditorAware<T>`?

Spring Data Commons provides `ReactiveAuditorAware<T>` to resolve the auditor via `Mono<T>` instead of a synchronous value.

Concept:

```java
import org.springframework.data.domain.ReactiveAuditorAware;
import reactor.core.publisher.Mono;

public class ExampleAuditorAware
        implements ReactiveAuditorAware<String> {

    @Override
    public Mono<String> getCurrentAuditor() {
        // Must read from a trusted identity source.
        return Mono.empty();
    }
}
```

`Mono.empty()` only illustrates the signature; **it is not a production implementation** because it returns no actor. An auditor is populated automatically only if your Couchbase integration/version actually invokes this abstraction during auditing lifecycles.

### 6.1. Why Must the Auditor Be Reactive?

In WebFlux, the security context attaches to the **Reactor subscription**, not necessarily the current thread. A `ReactiveAuditorAware` can read the principal on subscription and return `Mono<String>` for the auditing subsystem to compose with writes when supported.

A synchronous `AuditorAware<String>` calling imperative `SecurityContextHolder.getContext()` is not an equivalent substitute in WebFlux flows unless context is bridged properly.

### 6.2. Never Assume Every Couchbase Release Enables Auditing Identically

Check specifically:

- Versions of Spring Data Couchbase, Spring Data Commons, Spring Boot, and Java SDK.
- Which annotation/extension enables Couchbase auditing in that release.
- Whether that mechanism selects `AuditorAware` or `ReactiveAuditorAware` for **reactive** operations.
- Which repositories/templates trigger registered callbacks.
- Date/time converters and JSON types.
- Which operations **bypass** entity callbacks.
- Callback ordering relative to CAS/version, insert/update, and custom conversions.

**Never copy `@EnableJpaAuditing`, `@EnableR2dbcAuditing`, or `@EnableMongoAuditing` into a Couchbase project.** Even the Couchbase-specific annotation must be verified to support reactive auditors in your exact dependencies/version.

## 7. Resolving the Auditor from Spring Security Reactive Context

Spring Security in WebFlux provides `ReactiveSecurityContextHolder`. Illustrative actor-ID implementation:

```java
package example.crm;

import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class SecurityReactiveAuditorAware
        implements ReactiveAuditorAware<String> {

    @Override
    public Mono<String> getCurrentAuditor() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .filter(authentication ->
                authentication != null
                    && authentication.isAuthenticated()
                    && !(authentication
                        instanceof AnonymousAuthenticationToken)
            )
            .map(Authentication::getName)
            .filter(name ->
                name != null && !name.isBlank()
            );
    }
}
```

This illustrates **reading the principal name from reactive context**, not a guarantee that `Authentication.getName()` is an immutable user ID. In production, prefer mapping authenticated claims/principals to a **stable subject ID**; usernames, emails, and display names can change or collide across tenants.

### 7.1. Anonymous Tokens Can Have `isAuthenticated() == true`

In Spring Security, `AnonymousAuthenticationToken` can report authenticated=true. Checking only `authentication.isAuthenticated()` is insufficient to tell a real logged-in user from anonymous traffic. The example explicitly filters out anonymous tokens.

Additionally, systems supporting multiple token types (JWT, OAuth2, API keys, internal services) must validate principal types and issuer/claims per security config, not just a name string.

### 7.2. `Mono.empty()` Should Not Default to Actor `"SYSTEM"`

When no `SecurityContext` exists, the provider can return `Mono.empty()`. That signals "auditor unknown" to the abstraction; **never** silently convert every context-less request into `"SYSTEM"`.

For sensitive actions, services must **fail closed** when the actor is missing; for true scheduled jobs running under service accounts, use a verified, clearly labeled job actor.

### 7.3. An Actor Is More Than Just a Username

A business actor model can include:

```java
public record AuditActor(
    String subjectId,
    String tenantId,
    String actorType,
    String initiatedBy,
    String executionId
) {
}
```

For example:

- `subjectId`: immutable ID of the user or service.
- `tenantId`: tenant from verified permissions.
- `actorType`: `HUMAN`, `SERVICE`, or `SCHEDULED_JOB`.
- `initiatedBy`: originating actor when a service acts on a user's behalf.
- `executionId`: safe job/request correlation ID.

All fields must be **verified at their source**, never mapped directly from an HTTP request body as authorization.

## 8. Reactor Context and Subscriber Lifecycles

`Reactor Context` carries data along a **subscription** across a pipeline. It is not tied to a single thread.

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> currentActor = Mono.deferContextual(ctx ->
    Mono.just(ctx.<String>get("audit.actor"))
);

Mono<String> result = currentActor.contextWrite(
    Context.of("audit.actor", "user-123")
);
```

On subscription, `result` emits `user-123`. Here `"audit.actor"` is purely application metadata; it is **not** a Spring Security principal and creates neither permissions nor a Couchbase transaction.

### 8.1. Context Propagation Direction Easily Trips People Up

`contextWrite` placed downstream makes context visible to operators **upstream** in the subscription:

```java
Mono<String> id = Mono.deferContextual(ctx ->
    Mono.just(ctx.<String>get("requestId"))
);

Mono<String> withId = id
    .map(value -> "id=" + value)
    .contextWrite(Context.of("requestId", "req-001"));
```

If you detach a publisher into an independent subscription via `subscribe()`, the HTTP pipeline's context is not guaranteed to carry into the new subscription.

### 8.2. `publishOn`/`subscribeOn` Do Not Turn Context into ThreadLocal

```java
Mono<String> actor = Mono.just(1)
    .publishOn(
        reactor.core.scheduler.Schedulers.parallel()
    )
    .flatMap(ignored ->
        Mono.deferContextual(ctx ->
            Mono.just(ctx.<String>get("audit.actor"))
        )
    )
    .contextWrite(Context.of("audit.actor", "user-123"));
```

Reactor Context follows the subscriber context; code reading via `deferContextual` works across scheduler switches in a properly composed chain. By contrast, code reading a custom `ThreadLocal` set on the HTTP thread loses values when switching schedulers.

### 8.3. MDC/Tracing Is a Separate Concern

Traditional SLF4J MDC uses thread-locals and may need a context-propagation bridge to log properly in reactive code. Even with tracing/MDC bridging configured, that **does not prove** a synchronous `AuditorAware` reads the right user in all operations. Read identity from reactive APIs and test it separately.

## 9. Client-Supplied Context Is Not Proof of Authorization

Wrong:

```java
// Anti-pattern: client self-declares the modifier.
public Mono<Customer> change(
        String id,
        String userIdFromHeader,
        String newName) {

    return repository.findById(id)
        .flatMap(c -> {
            c.setDisplayName(newName);
            c.markUpdated(
                userIdFromHeader,
                java.time.Instant.now()
            );
            return repository.save(c);
        });
}
```

This illustrates the anti-pattern; section 4's entity intentionally avoids exposing a public setter for `lastModifiedBy`. Copying an `X-User-Id` header directly into audit fields lets clients impersonate anyone.

Sound principles:

1. Security filters authenticate the request/token.
2. The identity layer maps the principal to a stable actor ID and tenant from verified claims/permissions.
3. Services check document authorization before writing.
4. Auditing callbacks or service stamping use that verified actor.
5. Client DTOs never accept `createdBy`, `createdAt`, `lastModifiedBy`, or `lastModifiedAt`.
6. For impersonation/on-behalf-of, store **both executing actor and delegated actor** per policy rather than overwriting the original identity.

### 9.1. Tenant May Need Re-Verification After Reading

A client-supplied document ID can belong to another tenant. Key-value `repository.findById(id)` typically **does not add a tenant filter**. Services must check the document's tenant against the principal after reading, using CAS/transactions if concurrent modifications matter.

## 10. Auditing Configuration: Verify the Framework Before Relying on Annotations

A Spring Data app can use auditing entity callbacks to populate `@CreatedBy`/`@LastModifiedBy` and timestamps. However, **reactive support per module/version must be verified**, never inferred from annotation names.

A standalone provider bean can be declared:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;

@Configuration
public class AuditPrincipalConfiguration {

    @Bean
    ReactiveAuditorAware<String> reactiveAuditorAware() {
        return new SecurityReactiveAuditorAware();
    }
}
```

**This only declares the provider, not complete Couchbase auditing configuration.** In practice, if `SecurityReactiveAuditorAware` is already annotated with `@Component`, avoid declaring a duplicate `@Bean`. Pick **one** registration style, and enable auditing using the **exact API and Couchbase release** after verifying it actually consumes `ReactiveAuditorAware`.

### 10.1. Auditing Activation Checklist

- Is the corresponding Couchbase auditing module enabled?
- Are repositories reactive or imperative?
- Which provider bean wins if multiple exist?
- Are callbacks invoked on both create and update?
- Is the auditor read at **subscription/write time**, not service construction time?
- Are created fields preserved during updates?
- Do `Instant` and `@Field` map properly to JSON?
- Does `@Version`/CAS work alongside auditing updates without being lost?
- Do template/SDK write paths bypass callbacks?
- When context lacks an actor, which layer enforces fail-closed behavior?

Never run a unit test returning `Mono.just("user-123")` and claim Couchbase auditing works end to end. Write integration tests that save and read back documents.

## 11. When the Framework Does Not Support Reactive Auditing as Required

A clear, controllable alternative is **stamping audit metadata explicitly in the service** using an authorized reactive `ActorProvider`. This avoids relying on callbacks unsupported by a version, at the cost of discipline: **every write path must follow the same rule**.

Example interface:

```java
import reactor.core.publisher.Mono;

// Application port, NOT a Spring Data API.
public interface ActorProvider {
    Mono<AuditActor> requireCurrentActor();
}
```

The HTTP implementation reads the trusted authentication context and uses `switchIfEmpty(Mono.error(...))` when the actor is missing.

### 11.1. Entity with Internal-Scope Auditing Methods

When choosing explicit stamping, expose dedicated methods rather than public setters for clients:

```java
public void markUpdated(String actorId, Instant at) {
    this.lastModifiedBy = actorId;
    this.lastModifiedAt = at;
}
```

This method lives **inside the `Customer` class from section 4**, not as a top-level Java method. To protect created fields, never overwrite metadata from request DTOs; on creation use a factory or:

```java
public void markCreated(String actorId, Instant at) {
    this.createdBy = actorId;
    this.createdAt = at;
    this.lastModifiedBy = actorId;
    this.lastModifiedAt = at;
}
```

These methods are a **deliberate alternative** when automatic auditing callbacks fall short. **Never let both callbacks and services stamp the same fields without an explicit precedence rule**, or timestamps and actors may be written inconsistently twice.

## 12. Example: Updating a Customer with Context-Resolved Actor

Assume `ActorProvider` returns a trusted `AuditActor(subjectId, tenantId, ...)` and the service injects a `Clock` for deterministic tests.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.NoSuchElementException;
import reactor.core.publisher.Mono;

public final class CustomerEditService {

    private final CustomerRepository repository;
    private final ActorProvider actorProvider;
    private final Clock clock;

    public CustomerEditService(
            CustomerRepository repository,
            ActorProvider actorProvider,
            Clock clock) {
        this.repository = repository;
        this.actorProvider = actorProvider;
        this.clock = clock;
    }

    public Mono<Customer> rename(String customerId, String newName) {
        if (newName == null || newName.isBlank()) {
            return Mono.error(new IllegalArgumentException(
                "Display name is required"
            ));
        }

        return actorProvider.requireCurrentActor()
            .flatMap(actor ->
                repository.findById(customerId)
                    .filter(customer ->
                        actor.tenantId().equals(
                            customer.getTenantId()
                        )
                    )
                    .switchIfEmpty(Mono.error(
                        new NoSuchElementException(
                            "Customer not found"
                        )
                    ))
                    .flatMap(customer -> {
                        customer.setDisplayName(newName);
                        customer.markUpdated(
                            actor.subjectId(),
                            Instant.now(clock)
                        );
                        return repository.save(customer);
                    })
            );
    }
}
```

`CustomerRepository` is the matching `ReactiveCouchbaseRepository<Customer,String>`. `markUpdated`/`markCreated` from section 11 must live on the entity; `AuditActor` is the record from section 7.

This pipeline:

1. Resolves the actor from reactive context upon subscription.
2. Reads the document by ID.
3. Hides cross-tenant document existence via a unified not-found contract.
4. Validates input and permissions.
5. Stamps actor and timestamp server-side.
6. Calls `save` as a composed publisher.
7. Errors on missing actor, missing document, CAS conflict, or Couchbase failures.

### 12.1. Using `flatMap` Does Not Create a Transaction

Read → modify → save still has a concurrency window. `@Version`/CAS detects lost updates on compatible API/version paths. To update multiple documents and an audit event atomically, use a real transaction-aware API rather than adding another `flatMap`.

### 12.2. Stamp Timestamps Must Have Clear Semantics

`Instant.now(clock)` in the callback after reading reflects when the app prepared the update, **not necessarily when Couchbase Server committed it**. Operations can queue, time out, or retry. If business rules demand exact server commit times, use an appropriate mechanism verified on your API rather than calling an app-generated timestamp "DB commit time."

## 13. Why Not Call `subscribe()` Inside an Audit Callback?

Wrong:

```java
Mono<Customer> saved = repository.save(customer)
    .doOnNext(c ->
        auditRepository.save(
            AuditEvent.forCustomerUpdate(c)
        ).subscribe()
    );
```

This is an **anti-pattern**:

- Creates an unlinked audit subscription, losing the main publisher's lifecycle, cancellation, and context.
- Audit errors never reach the caller.
- Upstream retries can emit duplicate audits.
- Customer save and audit save do not share a transaction.
- When WebFlux cancels the response, the audit subscription may keep running without a clear owner.

Even if auditing is **best effort**, give it a proper owner, bounded queue/job, and metrics—never hide `subscribe()` inside a service as a durability strategy.

### 13.1. Composition Does Not Equal Atomicity

```java
Mono<Customer> savedWithAudit = repository.save(customer)
    .flatMap(saved ->
        auditRepository.save(
            AuditEvent.forCustomerUpdate(saved)
        ).thenReturn(saved)
    );
```

This is better **composition** because the audit publisher is returned and errors propagate, yet it still **does not guarantee all-or-nothing**. If the customer saves and the audit fails, the customer change remains persisted.

`AuditEvent.forCustomerUpdate`/`auditRepository` are illustrative application helpers; for multi-document atomicity, use a real Couchbase transaction with both mutations participating.

## 14. Transaction-Aware Auditing for Atomic Events

Requirement:

> When changing a customer's status to `ARCHIVED`, record both the new status and an audit event; if the event cannot be saved, the transaction must not succeed.

Design flow:

```text
HTTP request / trusted background command
    -> authenticated actor + tenant
    -> Couchbase transaction runner
        -> read customer in attempt
        -> authorize and validate transition
        -> replace customer in attempt
        -> insert audit event in same attempt
    -> commit confirmation
    -> return success
```

**Pseudocode** example, not specific SDK version Java code:

```text
transactionRunner.execute(attempt -> {
    return attempt.get(customerKey)
        .flatMap(customer -> {
            validateTenantAndTransition(customer, actor);
            customer.status = "ARCHIVED";

            auditEvent = makeAuditEvent(
                fixedCommandId, actor, customer
            );

            return attempt.replace(customerKey, customer)
                .then(attempt.insert(auditKey, auditEvent));
        });
});
```

Never replace `attempt.replace` with ordinary `repository.save` inside an SDK transaction callback assuming the repository auto-enlists. **SDK transaction context** and **Reactor Context/Spring Security context** are distinct. To read the actor inside an attempt, resolve the actor before the callback or compose the actor publisher into the flow while preserving boundaries.

### 14.1. Transaction Callbacks Can Be Retried

If the transaction engine retries an attempt on conflict, the callback can run multiple times. Therefore:

- Keep `commandId` and `eventId` deterministic across retries.
- Never send emails or external payment HTTP calls directly inside the callback.
- If using an outbox, insert the outbox record with a deterministic ID inside the transaction.
- Never use an in-memory counter alone to generate audit IDs.
- Never mark an event `COMMITTED` in an external system before commit confirmation.

### 14.2. `@Transactional` Does Not Automatically Wrap Couchbase SDK Attempts

Spring's `@Transactional`/`TransactionalOperator` only manages resources with a **compatible transaction manager and integration**. Placing the annotation on a service does not prove repository calls, SQL++ DML, and SDK sub-document ops share one transaction. Verify versions, managers, contexts, and real backend state after failures.

## 15. Service Accounts, Scheduled Jobs, and "On Behalf Of"

Not every mutation originates from an interactive user request. Examples:

- A job marking expired customers.
- A worker consuming queue messages.
- An admin acting on behalf of a customer.
- Service A calling service B to update records.
- Data migrations running under an operational account.

When a job has no Spring Security HTTP context, `ReactiveSecurityContextHolder.getContext()` returns empty. **Never** default every empty context to `user-unknown` or `SYSTEM`, as that masks context loss on HTTP routes.

### 15.1. Clear Actor Provenance Model

| Task type | Suggested `subjectId` | Additional metadata |
| --- | --- | --- |
| Direct interactive user | Stable user subject | Tenant, request ID, auth method if needed. |
| Service-to-service | Verified service identity | Caller service, signed request context. |
| Scheduled job | Job/service account identifier | Job ID, execution ID, reason. |
| Worker on user's behalf | Worker identity **and** original initiator | `initiatedBy`, command ID, verified tenant. |
| Valid admin impersonation | Executing admin and represented user | Approved delegation reason, policy reference. |

**Never replace the executing actor with the represented user.** Audits must answer both "who executed it directly" and "on whose behalf" whenever those roles differ.

### 15.2. Background Job Context Must Come from Verified Metadata

Reactor Context pattern for a trusted actor:

```java
public final class AuditContextKeys {
    private AuditContextKeys() {}

    public static final String ACTOR = "audit.actor";
}
```

```java
Mono<AuditActor> trustedActor = Mono.deferContextual(ctx ->
    ctx.hasKey(AuditContextKeys.ACTOR)
        ? Mono.just(
            ctx.<AuditActor>get(AuditContextKeys.ACTOR)
          )
        : Mono.error(new IllegalStateException(
            "Missing trusted job actor"
        ))
);

// verifiedJobActor is constructed from an authenticated job envelope.
Mono<Customer> work = trustedActor
    .flatMap(actor ->
        jobService.updateCustomerAs(actor, command)
    )
    .contextWrite(ctx ->
        ctx.put(AuditContextKeys.ACTOR, verifiedJobActor)
    );
```

`jobService`, `command`, and `verifiedJobActor` are illustrative components. **Never read `verifiedJobActor` straight from untrusted client/producer payloads**; verify source, signatures/ACLs, tenant, and execution permissions. Context propagates the actor; it does not authenticate the actor.

### 15.3. Never Pass a Transaction Attempt Context into a Long-Lived Job

A transaction attempt lives only for its callback/runner duration. If a job runs after an HTTP disconnect, it must **start a fresh transaction under the job actor**, never reusing an old attempt context from a finished request.

## 16. Created Fields Must Never Come from Request DTOs

An endpoint like:

```java
@PostMapping("/customers")
public Mono<Customer> create(@RequestBody Customer customer) {
    return repository.save(customer);
}
```

is an **auditing security anti-pattern** if client JSON can bind into `createdBy`, `createdAt`, `lastModifiedBy`, or `tenantId` unfiltered. Clients can spoof identities or backdate timestamps.

Better design:

- Request DTO includes only allowed fields, such as `customerCode` and `displayName`.
- Tenant comes from authenticated context.
- Actor comes from verified reactive principal/job metadata.
- Service factory constructs the entity with server-side ID and protected metadata.
- Validate uniqueness/status and authorization policies.
- Persist through a path with real auditing callbacks or explicit stamping.
- Map responses to DTOs without exposing internal CAS/version or unnecessary metadata.

### 16.1. Updates Must Also Prevent Mass Assignment

An HTTP PUT sending full JSON from the client must never alter `createdBy` or `createdAt`. Never bind a raw DTO onto an entity and overwrite all fields before `save`. Use a whitelist or update only permitted fields inside the service.

## 17. CAS, Concurrent Updates, and the "Last Modifier" Actor

Two requests can read the same customer at version/CAS V1:

```text
Request A: actor=user-111, reads V1, changes displayName
Request B: actor=user-222, reads V1, changes status
A saves successfully -> CAS V2, lastModifiedBy=user-111
B saves with V1 -> CAS conflict (when optimistic locking is enforced)
```

With `@Version`/CAS properly applied, B must not silently overwrite A's metadata. If B retries, the service must **re-read the newer entity**, re-check tenant/rules, stamp actor B, and save with the current CAS if business rules allow.

### 17.1. Never Infinitely Retry a Stale Object

```java
// Anti-pattern: keeps retrying with the same stale CAS.
repository.save(staleCustomer).retry(20);
```

Repeating an object holding an old version cannot resolve a CAS conflict. Also, retrying an ambiguous mutation timeout differs from retrying a confirmed CAS conflict.

### 17.2. In-Memory Auditing Metadata Does Not Prove a Save Succeeded

Calling `customer.markUpdated(actor, now)` only mutates RAM. If `save` errors or hits a CAS conflict, those values **were never confirmed saved**. A business audit event saying "updated successfully" must depend on confirmed mutation/transaction completion, not on callback entry.

## 18. How Do Retries, Timeouts, and Cancellation Affect Auditing?

A stream:

```java
Mono<Customer> updated = service.rename(id, newName)
    .timeout(java.time.Duration.ofSeconds(3));
```

If a timeout occurs after the SDK sent the mutation, Couchbase may have written it. The caller lacking a success response **does not prove** audit metadata stayed unchanged.

| Scenario | Risk |
| --- | --- |
| Retrying a create with a new ID | Duplicate customer and duplicate audit event. |
| Retrying an update after ambiguous timeout | Re-stamps metadata/side effects even though first write committed. |
| Transaction attempt auto-retries | Callback audit event could duplicate if IDs are unstable. |
| Client disconnects | Request owner cancels subscription; mutation/audit may still commit. |
| Fallback when principal is missing | Stamps false `SYSTEM`, hiding context propagation bugs. |
| Worker replays an event | Re-stamps `lastModifiedBy`/timestamp even though command already ran. |

### 18.1. Tie Idempotency to the Business Command

Use a stable `commandId`/`eventId` per operation. When a request replays:

1. Verify ID and payload fingerprint/tenant.
2. If the command already committed, return the equivalent outcome instead of re-writing.
3. If the outcome is unknown, reconcile against ledger/document state.
4. On true conflict, report conflict or follow protocol.
5. Never emit a second audit event for the same single confirmed mutation.

**Value idempotency of updated metadata** does not guarantee exactly-once side effects: a second save still alters CAS, modified timestamps, or downstream events.

## 19. Auditing with SQL++ UPDATE/DELETE and Sub-Document Operations

The write path determines whether auditing callbacks execute.

Direct SQL++ DML example:

```sql
UPDATE `app`.`crm`.`customers` AS c
SET c.`status` = "ARCHIVED"
WHERE c.`tenant_id` = $tenantId
  AND c.`customer_code` = $customerCode;
```

This SQL++ updates documents **without passing through Java `Customer` objects or entity auditing callbacks**. Never assume `@LastModifiedBy` updates automatically during SDK DML queries.

If you use DML, ensure:

- Tenant/authorization predicates bind from trusted context.
- Audit fields are updated explicitly if required by policy.
- Actor/command IDs bind safely without string concatenation into SQL++.
- CAS/concurrency preconditions are enforced per mutation/API type.
- Indexes and Query Service plans fit the statement.
- Tracing and mutation outcomes are verified.
- Immutable logs use properly scoped transactions/outboxes when required.

### 19.1. Sub-Document Mutations Also Require Verification

SDK `mutateIn`/sub-document ops modify specific JSON paths directly. Because they do not automatically pass through the Spring Data entity lifecycle, auditing annotation metadata may **not apply**. When updating sub-document paths, include audit fields in the same mutation where supported and manage CAS/TTL consistently—never extrapolate repository `save` behavior to every API.

### 19.2. Bulk Imports and Migrations

Importing millions of documents may skip callbacks or intentionally preserve historical `createdAt` values from source systems. Document this migration policy explicitly:

- Are original `createdBy` values preserved or replaced by the migration service?
- Does `lastModifiedBy` record the migration actor or historical actor?
- Is provenance/source system recorded?
- Do indexes/TTL/expiration differ from ordinary CRUD?
- Is auditing recorded once per batch or per document?
- Can replays run without duplicating events or corrupting timestamps?

Never blindly apply interactive web-request auditing rules to data backfills.

## 20. Deleting Documents: Auditing Metadata Alone Is Not Enough

A `deleteById(id)` or `remove` deletes the whole document, including `createdBy` and `lastModifiedBy`. When you must know who deleted it, when, and why, two patterns exist:

**Pattern A — Soft delete/tombstone:** set `deleted`, `deletedBy`, `deletedAt`, and `reason` with CAS/transactions.

**Pattern B — Hard delete plus audit event:** write a durable audit event with an immutable ID and delete inside a transaction if same-commit is required; otherwise use a workflow/outbox/compensation under an accepted consistency model.

### 20.1. Soft Delete Is Not Just Adding One Field

List queries must filter `deleted = false` or equivalent; indexes must match predicates; and TTL/retention holds must be evaluated. Calling `findAll()` without filtering tombstones can resurface soft-deleted records to clients.

### 20.2. Hard Delete Requires Retention Rules

Audit events can contain sensitive details requiring retention, access control, and legal deletion policies. Never assume "audits stay forever," nor set TTLs so short that evidence vanishes before retry/reconciliation windows close.

## 21. Distinguish Application Time, Server Time, and Event Time

There are at least three timestamps:

| Timestamp | Meaning |
| --- | --- |
| **Received/command time** | When the application received the command. |
| **Audit stamp time** | When the callback/service set `lastModifiedAt`. |
| **Commit-confirmed time** | When the application received commit confirmation from the transaction/mutation API. |

Under heavy load, these diverge. Timestamps from `Instant.now(clock)` come from the JVM clock, not Couchbase commit time. Client events carrying `occurredAt` must also be treated as untrusted input rather than replacing tamper-resistant server stamps.

### 21.1. Node Clocks Can Drift

Across multiple app instances, synchronize clocks to minimize drift, yet never rely solely on `lastModifiedAt` to resolve lost updates. Use CAS/`@Version` to detect concurrent document edits per API.

### 21.2. Time-Based Queries Still Need Indexes

To list recently modified customers:

```sql
SELECT c.customer_code, c.last_modified_by, c.last_modified_at
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
ORDER BY c.last_modified_at DESC,
         c.customer_code ASC
LIMIT 50;
```

Sample index:

```sql
CREATE INDEX ix_customers_tenant_modified_code
ON `app`.`crm`.`customers`(
    `tenant_id`,
    `last_modified_at` DESC,
    `customer_code` ASC
);
```

This is an **illustrative** index; factor in Spring Data type discriminators and field mappings, actual stored timestamp formats, missing/null values, and `EXPLAIN` plans. `LIMIT 50` only caps returned rows, not scanned documents if indexes/sorts mismatch.

## 22. Read-After-Write and Audit Queries via Secondary Indexes

After saving an entity with `lastModifiedBy=user-123`, a KV read by ID takes a different path than a SQL++ query finding all customers modified by that user.

```java
Mono<Customer> byId = repository.save(customer)
    .flatMap(saved -> repository.findById(saved.getId()));
```

Versus:

```java
Flux<Customer> byActor = repository.save(customer)
    .flatMapMany(saved ->
        repository.findByLastModifiedBy("user-123")
    );
```

`findByLastModifiedBy` is the illustrative repository method from section 4; verify version support and indexes. The Query Service may not see the fresh write yet because secondary indexes update asynchronously at default scan consistency.

Never conclude auditing callbacks failed solely because SQL++ did not immediately return the document. Check step by step:

1. Does a direct KV read by ID show the right audit fields?
2. Do JSON fields and `@Field` mappings match?
3. Are type discriminator, collection, and scope right?
4. Do the SQL++ query's indexes and predicates match?
5. Is scan consistency like `REQUEST_PLUS` needed per SDK/framework version?

Stronger consistency makes queries wait for index updates, raising latency. Do not enable it globally for all audit reporting queries unless immediate read-after-write visibility is required.

## 23. Durable Audit Trails and Outboxes

When an un-overwritable event history is required, define a dedicated schema:

```json
{
  "event_id": "audit::cmd-772::customer-status",
  "command_id": "cmd-772",
  "tenant_id": "tenant-a",
  "entity_id": "customer::tenant-a::C001",
  "action": "CUSTOMER_STATUS_ARCHIVED",
  "actor_id": "user-123",
  "actor_type": "HUMAN",
  "initiated_by": "user-123",
  "occurred_at": "2026-11-25T03:00:00Z",
  "correlation_id": "req-001",
  "schema_version": 1
}
```

**This is an example schema**, not a built-in Couchbase format. Store only what auditing needs; avoid snapshotting entire documents containing PII/secrets unnecessarily.

### 23.1. Events Need Deterministic IDs

If a transaction callback retries, `event_id` must not change on each attempt. When replaying the same `command_id`, the system must recognize the same business action to avoid creating duplicate events or re-applying mutations.

### 23.2. Outbox as Part of a Durable Workflow

Example:

```text
Couchbase transaction:
  update customer
  insert audit/outbox document (fixed event ID)
  commit

Worker:
  poll/consume outbox
  publish message with event ID
  mark delivered/checkpoint
  retry safely when transport fails
```

The transaction covers the mutation and event within **the supported Couchbase scope**. External publishing workers can still duplicate messages if they crash after publishing and before checkpointing; consumers must enforce idempotency/deduplication. Never claim an outbox provides end-to-end exactly-once delivery without those safeguards.

### 23.3. Restrict Write Access to Audit Events

If application users can edit or delete `audit_events` directly, the log lacks trustworthiness even with `eventId`. Enforce RBAC, credential separation, retention, tamper monitoring, and immutability controls matching your assurance requirements.

## 24. Sensitive Data in Auditing

Audits can become toxic sensitive-data stores if they capture too much:

- Never use mutable emails/usernames as the sole actor ID when an immutable subject ID exists.
- Avoid storing passwords, access tokens, session cookies, secrets, or raw full-customer JSON.
- Validate/sanitize client-supplied `reason` fields; never treat them as verified facts.
- `before`/`after` diffs should include only permitted fields, masked or hashed per policy.
- When users exercise data-deletion rights, reconcile legal/retention rules with audit needs rather than assuming infinite retention.
- Never dump full Reactor Contexts into logs/traces, as they can contain principals, tokens, or internal objects.
- Audit-read permissions usually need stricter access controls than ordinary entity reads.

**The goal of auditing is controlled traceability, not copying all sensitive data into another store.**

## 25. Testing `ReactiveAuditorAware` with `StepVerifier`

Unit tests can verify the provider reads `ReactiveSecurityContextHolder` from the subscription.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.test.StepVerifier;

class SecurityReactiveAuditorAwareTest {

    private final SecurityReactiveAuditorAware aware =
        new SecurityReactiveAuditorAware();

    @Test
    void readsAuthenticatedPrincipalInReactiveContext() {
        var authentication =
            new UsernamePasswordAuthenticationToken(
                "user-123",
                "not-used",
                List.of(new SimpleGrantedAuthority("ROLE_EDITOR"))
            );

        StepVerifier.create(
                aware.getCurrentAuditor()
                    .contextWrite(
                        ReactiveSecurityContextHolder
                            .withAuthentication(authentication)
                    )
            )
            .expectNext("user-123")
            .verifyComplete();
    }

    @Test
    void noSecurityContextMeansNoAuditor() {
        StepVerifier.create(
                aware.getCurrentAuditor()
            )
            .verifyComplete();
    }
}
```

**What this tests:** the provider emits the actor from reactive security context and fabricates no actor when context is absent.

**What this does not test:** whether Couchbase auditing callbacks fire during `repository.save`, whether created/modified fields persist properly, or whether SQL++/SDK mutations bypass callbacks.

### 25.1. Explicitly Test Anonymous Tokens

If the app permits anonymous access on some routes, add a test with `AnonymousAuthenticationToken` matching your Spring Security version to confirm it never populates `createdBy` on authenticated mutations.

### 25.2. Never Inject Fake Actors Everywhere and Consider Authorization Done

`contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` simulates a principal in unit tests, not integration tests for authentication filters, tenant mapping, and document ACLs.

## 26. Testing Reactor Context Across Scheduler Switches

A test showing subscription-scoped metadata without custom ThreadLocals:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;
import reactor.util.context.Context;

class AuditReactorContextTest {

    @Test
    void contextIsVisibleAfterPublishOn() {
        Mono<String> publisher = Mono.just(1)
            .publishOn(Schedulers.parallel())
            .flatMap(i -> Mono.deferContextual(ctx ->
                Mono.just(ctx.<String>get("audit.actor"))
            ))
            .contextWrite(
                Context.of("audit.actor", "job-actor-1")
            );

        StepVerifier.create(publisher)
            .expectNext("job-actor-1")
            .verifyComplete();
    }

    @Test
    void missingActorFailsClosed() {
        Mono<String> required = Mono.deferContextual(ctx ->
            ctx.hasKey("audit.actor")
                ? Mono.just(ctx.<String>get("audit.actor"))
                : Mono.error(new IllegalStateException(
                    "Missing trusted actor"
                ))
        );

        StepVerifier.create(required)
            .expectError(IllegalStateException.class)
            .verify();
    }
}
```

This is a pure Reactor test. It verifies `contextWrite`/`deferContextual` inside a composed publisher, not that Spring Data Couchbase auditing was invoked.

## 27. Integration Tests: Create and Update with Audit Metadata

A test against real Couchbase needs:

- A **test-dedicated** cluster/bucket/scope/collection.
- Version-appropriate reactive auditing config or explicit service stamping.
- Deterministic fixture IDs and appropriate test permissions.
- Date/time converters verified via readback.
- Never testing inserts/deletes on production collections.

Skeleton:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

// Illustrative skeleton: service, fixtures, test security context,
// constructors, and repository provided by the application.
@Test
void stampsCreatedFieldsFromAuthenticatedActor() {
    StepVerifier.create(
            service.createCustomer(new CreateCustomerCommand(
                "C001", "Lan Anh"
            ))
            .flatMap(created ->
                repository.findById(created.getId())
            )
            .contextWrite(
                trustedTestSecurityContext("user-123", "tenant-a")
            )
        )
        .assertNext(saved -> {
            assertThat(saved.getCreatedBy()).isEqualTo("user-123");
            assertThat(saved.getCreatedAt()).isNotNull();
            assertThat(saved.getLastModifiedBy())
                .isNotBlank();
        })
        .verifyComplete();
}
```

`CreateCustomerCommand`, `trustedTestSecurityContext`, and `service` are test/app components **you must implement**; this is not a standalone Java test file.

### 27.1. Testing Updates Preserve Created Fields

1. Seed a customer created by user A.
2. Read back and record `createdBy`/`createdAt` and CAS/version.
3. Run an update as user B.
4. Read back from Couchbase by ID.
5. Assert `createdBy`/`createdAt` stayed unchanged while `lastModifiedBy` is B with the updated timestamp.
6. Assert business fields are accurate and version/CAS updated per API.

### 27.2. Testing Missing Actor

Invoke a mutation through an authenticated route/service with no security context. Verify it **does not** write `SYSTEM` or a fake user. Under fail-closed policy, assert no mutation occurred after the error. If framework auditing leaves fields null, the service layer must still enforce actor presence on sensitive operations.

### 27.3. Testing Untrusted Client Fields

Send a DTO intentionally containing `createdBy`/`lastModifiedBy` or a spoofed tenant (if the API accepts such payloads). Assert forged fields are rejected/ignored and security context actor/tenant wins. Never assert only HTTP 200 without reading back the final document.

### 27.4. Testing SQL++/SDK Bypass Paths

If the system uses SQL++ `UPDATE` or SDK `mutateIn`, add dedicated tests checking audit fields afterward. Never assume callbacks always run; define which write paths stamp manually or use transactions/outboxes.

## 28. Integration Tests: Concurrency, Transactions, and Idempotency

### 28.1. CAS Conflicts Must Never Misreport the Last Modifier

1. Read two independent entity instances at the same version.
2. Request A stamps actor A and saves.
3. Request B stamps actor B with stale CAS and tries to save.
4. Verify conflict behavior for your Spring Data Couchbase version.
5. Read back: `lastModifiedBy` reflects the committed mutation, never actor B's failed write.
6. If business rules allow B to retry, re-read, re-authorize, and stamp B on the new attempt.

### 28.2. Transactional Mutations + Audit Events

When guaranteeing atomicity:

- Test commit: both business entity and event exist.
- Test pre-commit error: neither is confirmed written.
- Test duplicate `commandId`: no duplicate events or duplicate business mutations.
- Test timeout/unknown outcome: reconcile by command ID before retrying.
- Test retried transaction callbacks: event ID stays constant with zero duplicate email/HTTP side effects.
- Test cross-tenant access: actor A cannot edit tenant B's document.

### 28.3. TTL/Expiration

Expired documents may vanish before a job runs; retries must never recreate expired documents unintentionally. Audit events/idempotency records often have different TTL/retention than customer records; verify retention aligns with business rules.

## 29. Observability: How to Spot Context Loss?

Useful metrics and signals:

| Signal | Diagnostic value |
| --- | --- |
| Mutation attempts | Tracks attempts and retries. |
| Missing authenticated actor | Detects lost context or unprotected routes. |
| Auditing callback invoked | Verifies callbacks run on repository/template paths. |
| Actor kind | Separates human users, services, and jobs. |
| CAS conflicts | Writes rejected due to stale versions. |
| Confirmed mutations | Confirmed writes/transactions. |
| Unknown write outcomes | Signals need for reconciliation/idempotency. |
| Audit event insert failures | Ensures event failures are never masked if required. |
| Outbox pending/delivered/retried | Tracks external event delivery progress. |
| SQL++ index/query latency | Separates slow audit queries from metadata bugs. |
| Created/modified field missing | Flags callback/config/context failures. |

Avoid putting high-cardinality actor IDs into every metric tag; group by actor type, endpoint, and error code. Keep exact actor IDs in access-controlled, privacy-safe logs and traces.

### 29.1. `doOnNext` Does Not Mean "Audit Committed"

```java
Mono<Customer> observed = repository.save(customer)
    .doOnNext(saved ->
        metrics.incrementSaveResultEmitted()
    );
```

Emitting the entity shows the API returned a result per contract, not that a separate **audit event** committed. When an audit event must share a transaction, measure transaction runner outcomes rather than hooking onto a plain `save`.

### 29.2. Cancellation Can Mask Final Mutation State

When clients disconnect or `timeout` cancels a publisher, mutations may still dispatch/commit in Couchbase. Never mark `lastModifiedBy` or audit ledgers as "unwritten" solely because the HTTP client lost the response. Use outcome states, command IDs, and readbacks.

## 30. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Taking actor from client `X-User-Id` header | Modifier spoofing. | Authenticated identity, stable subject ID. |
| Using `SecurityContextHolder` ThreadLocal in WebFlux | Context lost/swapped on thread hops. | `ReactiveSecurityContextHolder`/lifecycle-scoped Reactor Context. |
| Adding `@CreatedBy` without enabling auditing | Fields stay unpopulated. | Version-accurate config and integration tests. |
| Assuming `ReactiveAuditorAware` is auto-invoked everywhere | False security. | Test actual callback/annotation support. |
| Falling back missing auditors to `SYSTEM` | Masks auth/context bugs. | Fail closed; service actors only on verified jobs. |
| Using mutable usernames/emails as sole actor ID | Breaks history when names change. | Immutable actor keys and explicit tenants. |
| Letting clients bind entity audit fields | Overwrites created/modified metadata. | Whitelisted request DTOs and server-side stamping. |
| Calling `subscribe()` for audit side effects | Lost lifecycle/errors/context, duplicate writes. | Compose or use outbox/job owner. |
| Treating `then(saveAudit)` as a transaction | Data commits even if event fails. | Transaction-aware ops when atomicity is needed. |
| Calling plain repositories inside SDK txn callbacks | Audit can execute outside attempt. | Transaction-aware API/context. |
| Retrying with random new event IDs | Duplicate audit events. | Deterministic IDs from `commandId`. |
| Re-stamping `createdAt` on updates | Loses creation provenance. | Preserve created fields and test. |
| Assuming SQL++ UPDATE fires entity callbacks | Bypasses callbacks completely. | Explicit DML audit stamps or transactions/outboxes. |
| Assuming SDK sub-document ops stamp `lastModifiedBy` | Stale metadata despite data edits. | Update audit fields in the mutation per API support. |
| Treating entity `lastModifiedBy` as an audit trail | Prior edit history lost. | Durable event log/ledger. |
| Equating `Instant.now()` with DB commit time | Wrong timestamp semantics. | Separate stamp time from commit time. |
| Counting callback entry as write success | Mutation may error/CAS-conflict. | Check write results/transaction confirmation. |
| No dedicated read permissions on audits | Sensitive data leakage. | RBAC, redaction, and retention. |
| Setting overly short audit TTLs | Loses evidence/idempotency on replays. | Business/legal-aligned retention. |
| Mixing job and user audits without distinction | Unclear provenance. | `actorType`, `executedBy`, and `initiatedBy`. |

## 31. Practice Exercises

### Exercise A — Are Annotations Enough?

An entity carries `@CreatedBy` and `@LastModifiedBy`. On reactive `repository.save`, are they guaranteed to be populated?

**Answer:** No. You need the Spring Data Couchbase auditing config supported by your release, an auditor provider, lifecycle callbacks, and context. Verify via readback after create and update.

### Exercise B — Where Should Principal Come From?

A client sends `X-User-Id: admin`, while Spring Security authenticated subject `user-123`. Which value should the audit field use?

**Answer:** Use the immutable subject from the authenticated identity/security context, never the self-declared client header.

### Exercise C — ThreadLocal

A reactive callback switches schedulers and reads `SecurityContextHolder.getContext()`. Why can that fail?

**Answer:** ThreadLocal does not automatically follow subscriptions across threads. Use `ReactiveSecurityContextHolder` or verified context propagation, never assuming the same thread.

### Exercise D — Anonymous

Why is checking `Authentication.isAuthenticated()` alone insufficient?

**Answer:** `AnonymousAuthenticationToken` can return authenticated=true; filter out anonymous tokens and validate trusted token/identity types.

### Exercise E — Missing Principal

A real job needs to update customers without an HTTP security context. Should every missing-context case default to actor `SYSTEM`?

**Answer:** No. Jobs need verified service/job identities and execution metadata; missing HTTP request context must be detected and fail closed per policy.

### Exercise F — Altered Created Fields

A client sends a DTO with `createdBy=user-999` during an update. What should you do?

**Answer:** Never let clients set created metadata. Accept only whitelisted fields in request DTOs, keep created fields from the stored entity, and update modified fields server-side.

### Exercise G — Transactional Audit Events

Customer save succeeds while event save fails. Do `then`/`flatMap` roll back the customer save?

**Answer:** No. When all-or-nothing is required, use a supported transaction API ensuring both mutations join the same attempt.

### Exercise H — SDK Mutations

An SDK `mutateIn` changes status without going through entity callbacks. Will `@LastModifiedBy` update automatically?

**Answer:** No. Include audit metadata deliberately in the mutation path or transaction/outbox and verify via readback.

### Exercise I — Retries

A transaction callback retries twice and generates a new `eventId` each time. What happens?

**Answer:** Risks duplicate events and painful reconciliation. Keep `commandId`/`eventId` deterministic and enforce business idempotency.

### Exercise J — CAS Conflicts

Request B stamps `lastModifiedBy=user-B` on the object, then `save` fails with a CAS conflict. Did Couchbase store actor B?

**Answer:** No. In-memory stamping is not a commit; read back the document to inspect persisted metadata.

### Exercise K — Soft Delete

Are `deletedBy` and `deletedAt` enough to keep soft-deleted customers out of lists?

**Answer:** No. Queries and derived repositories must filter tombstones, indexes must match, and read/restore permissions need explicit rules.

### Exercise L — Audit Retention

An idempotency/audit record expires via TTL before the client retry window ends. What is the risk?

**Answer:** Evidence that the earlier request ran disappears, causing duplicate audit events or duplicate mutations. Retention must cover replay and reconciliation windows.

### Exercise M — Actor On Behalf Of

An admin performs an action on behalf of a customer. Should only the customer's ID be recorded as the actor?

**Answer:** No. Separate the executing actor (admin/service) from the represented party, along with delegation authority if policy requires.

### Exercise N — Read-After-Write SQL++

KV read shows new audit fields, while a SQL++ query on `lastModifiedBy` does not see the document yet. Is auditing broken?

**Answer:** Not yet. Check indexes, field mappings, query predicates, type discriminators, and scan consistency; secondary indexes can lag behind fresh mutations.

### Exercise O — Timestamps

Does `lastModifiedAt = Instant.now(clock)` equal the exact instant Couchbase committed?

**Answer:** Not by default. That is application stamp time; commit-confirmed time is a distinct milestone requiring dedicated support/measurement if business rules demand it.

### Pre-Production Checklist for Reactive Auditing

| Question | Required evidence |
| --- | --- |
| Need latest metadata or immutable history? | Separation of entity fields vs. audit trail. |
| Is actor ID immutable and from a trusted identity? | Verified auth principal/claims mapping. |
| Where does tenant come from? | Security context and authorization, never client bodies/headers. |
| Does `ReactiveAuditorAware` match your version and get called? | Unit + Couchbase integration tests. |
| Is Couchbase auditing properly enabled? | Bean/callback registrations and create/update readbacks. |
| Are anonymous/unauthenticated callers handled properly? | Missing-context and anonymous tests. |
| Do jobs/service accounts have distinct actors? | Verified job envelopes and execution IDs. |
| Are executing and delegated actors both recorded? | Clear schema/audit policy. |
| Is `ThreadLocal` avoided in reactive flows? | Code review and Reactor Context/SecurityContext tests. |
| Are nested `subscribe()`/fire-and-forget absent? | Publishers stay attached to owners. |
| Can clients overwrite protected audit fields? | DTO whitelists and mass-assignment tests. |
| Are `createdBy`/`createdAt` immutable on updates? | Two-actor update tests and DB checks. |
| Are `Instant` converters/timestamps verified? | JSON readback, timezones, and clock policy. |
| Do SDK/SQL++/sub-document paths bypass callbacks? | Stamping rules for every write path. |
| Does CAS/version protect concurrent updates? | Conflict tests and final-document actor checks. |
| Do audit events keep deterministic IDs across retries? | Command replay/idempotency tests. |
| If atomic auditing is needed, is there a transaction-aware path? | Commit/abort tests on real API version. |
| Are external effects handled via outbox/workers? | Checkpoints, deduplication, and safe retries. |
| Are cancel/timeout never treated as rollback? | Outcome reconciliation. |
| Do soft/hard deletes follow audit policies? | Tombstone/query filters or ledgers. |
| Do TTL/retention satisfy auditing and idempotency? | Retention/replay policy evidence. |
| Do audits minimize PII/secrets? | Data minimization, RBAC, and redaction. |
| Do SQL++ audit queries have proper indexes/consistency? | `EXPLAIN`, query tests, and latency checks. |
| Are missing-actor and callback metrics tracked? | Detects lost context or misconfiguration. |
| Are integration tests run on real Spring Data/SDK/Server versions? | Create/update/delete/retry fixtures and readbacks. |

## 32. Summary

**Reactive auditing** requires **accurate identity**, **proper subscription context**, **the right write path**, and **appropriate data guarantees** all at once. `@CreatedBy`, `@CreatedDate`, `@LastModifiedBy`, and `@LastModifiedDate` describe entity metadata; `ReactiveAuditorAware` can supply the actor via `Mono` from `ReactiveSecurityContextHolder`, provided you verify that your **Spring Data Couchbase version** actually supports and invokes those callbacks. Otherwise, explicit service-level stamping with an authenticated actor is a solid option when applied consistently across write paths.

Never trust actors from client headers, rely blindly on `ThreadLocal`, default missing contexts to `SYSTEM`, allow mass assignment into created fields, or call `subscribe()` inside audit side effects. Never mistake `lastModifiedBy` for an immutable audit trail, `then(saveAudit)` for a transaction, or timeouts for proof of non-execution. For durable traceability, design **audit events/outboxes, deterministic command IDs, version-accurate CAS/transactions, retention, and reconciliation**, verified with **`StepVerifier` and readbacks on real Couchbase**. Only when identity, lifecycle, and mutation outcomes are all verified is audit metadata truly trustworthy in a reactive application.
