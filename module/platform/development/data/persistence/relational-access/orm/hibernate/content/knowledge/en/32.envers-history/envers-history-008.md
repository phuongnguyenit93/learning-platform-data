# Custom Revision Entity for Actor or Request Context

When Hibernate Envers is enabled via `@Audited`, the application can store history of entity additions, modifications, or deletions. By default, Envers creates revision data answering questions such as:

- What state did this entity have at revision 25?
- At which revisions did changes to an order occur?
- Around what time did a revision appear?
- Was it an add (`ADD`), modify (`MOD`), or delete (`DEL`) operation?

In real-world applications, those questions are often not enough. Operations teams also want to know:

- **Who** caused the change?
- Did the operation come from **HTTP API, admin console, job, or integration service**?
- Which **request/correlation ID** did the change happen under?
- Which **tenant** does it belong to in a multi-tenant system?
- Is there a **business reason** or task code to trace?

A **custom revision entity** lets you add the above metadata onto Envers's shared revision record. Instead of just revision number and timestamp, each revision can store the actor identifier along with trusted context at the time Envers records the change.

However, a revision is **not synonymous with an HTTP request** and **not synonymous with a single entity change**. One transaction can modify multiple audited entities that all share one revision; one HTTP request can create multiple transactions/revisions or none at all. Understanding this unit of data accurately is essential to designing a non-misleading audit log.

This lesson explains how to use `@RevisionEntity`, `DefaultRevisionEntity`, `RevisionListener`, how to capture user/request context in Spring Boot, how to query metadata with `AuditReader`, how to manage schema/migrations, and how to test audit trail accuracy.

---

## 1. What Does a Revision in Envers Consist Of?

Envers is Hibernate ORM's auditing module, providing history tracking for entities annotated with `@Audited`. It typically requires the `hibernate-envers` dependency at a **compatible version** matching `hibernate-core`.

Gradle example using dependency management:

```kotlin
dependencies {
    implementation("org.hibernate.orm:hibernate-envers")
}
```

If the build lacks a BOM or dependency management, select a version matching Hibernate ORM and the Jakarta Persistence stack. Do not arbitrarily combine Envers 7.x with Hibernate Core 6.x.

An entity:

```java
import jakarta.persistence.*;
import org.hibernate.envers.Audited;

@Entity
@Table(name = "purchase_orders")
@Audited
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false)
    private String orderCode;

    @Enumerated(EnumType.STRING)
    private OrderStatus status;

    @Column(nullable = false)
    private BigDecimal totalAmount;

    protected PurchaseOrder() {}

    public void confirm() {
        this.status = OrderStatus.CONFIRMED;
    }
}
```

Envers can maintain a history table such as `purchase_orders_AUD` with entity data by revision, alongside the business table `purchase_orders`.

A conceptual model:

```mermaid
erDiagram
    PURCHASE_ORDERS ||--o{ PURCHASE_ORDERS_AUD : history
    REVINFO ||--o{ PURCHASE_ORDERS_AUD : revision
    PURCHASE_ORDERS {
        bigint id PK
        varchar order_code
        varchar status
        decimal total_amount
    }
    PURCHASE_ORDERS_AUD {
        bigint id
        integer REV FK
        tinyint REVTYPE
        varchar order_code
        varchar status
        decimal total_amount
    }
    REVINFO {
        integer REV PK
        bigint REVTSTMP
    }
```

Actual audit table names, column names, and SQL types depend on naming configuration, Envers strategy, Hibernate version, and Dialect. `REVINFO`, `REV`, and `REVTSTMP` are common defaults with standard revision mapping.

### 1.1. Two Distinct Data Layers

| Data | Example | Question |
|---|---|---|
| Audited entity snapshot | `purchase_orders_AUD` | What values did the order have at revision N? |
| Revision metadata | `REVINFO` or custom table | When did revision N occur, by whom, in what context? |
| Revision type | `REVTYPE` in audit row | Was the entity added, modified, or deleted at N? |
| Current business table | `purchase_orders` | What is the current active state right now? |

**Actor metadata should live on the revision entity when it applies to the whole transaction**, avoiding duplicating user/request data across every audit row.

### 1.2. Revision Number Is Not Entity Version

An entity may have:

```java
@Version
private long version;
```

`@Version` serves optimistic locking and has entity-specific semantics. **Envers revision number** represents an audit milestone (usually scoped across audited changes in a persistence unit/schema) and can be shared across multiple entity snapshots.

Do not substitute revision numbers for `@Version` to prevent lost updates. Conversely, version increments do not necessarily equal Envers revision numbers.

## 2. One Transaction Can Create One Revision for Multiple Entities

Suppose inside one transaction:

```java
@Transactional
public void confirmOrder(Long orderId) {
    PurchaseOrder order = orderRepository.findById(orderId)
        .orElseThrow();

    order.confirm();

    Payment payment = new Payment(orderId);
    entityManager.persist(payment);

    AuditNote note = new AuditNote("Confirmed");
    entityManager.persist(note);
}
```

If `PurchaseOrder`, `Payment`, and `AuditNote` are all audited and actually changed, Envers typically uses **the same revision** for audit rows created in that transaction.

```text
Revision #150
  actor_id     = "user-782"
  request_id   = "req-5ab9"
  source       = "HTTP"
  timestamp    = ...
       |
       +-- purchase_orders_AUD (id=42, REV=150, MOD)
       +-- payments_AUD        (id=81, REV=150, ADD)
       +-- audit_notes_AUD     (id=11, REV=150, ADD)
```

The benefit is storing metadata once so all audited rows in the transaction can join via `REV` to identify the same actor/context.

### 2.1. Cases Where No Revision Is Created

Envers does not create a revision for every HTTP request. For example:

- Requests that only read entities.
- Transactions that do not modify audited state.
- Changes only to entities not marked `@Audited`.
- Operations modifying Java fields where dirty checking finds persistent state unchanged.
- Transactions rolling back before commit.
- Bulk SQL/HQL bypassing the event/listener mechanisms Envers relies on.

Do not state "one request = one REVINFO row". If you need a log of **every HTTP request or every business command**, use a dedicated request audit/application event log alongside Envers where state history is needed.

### 2.2. One Request Can Have Multiple Revisions

One HTTP request can invoke two separate service transactions, such as via `REQUIRES_NEW` or multiple business steps:

```text
Request req-5ab9
  Transaction A -> Revision 150
  Transaction B -> Revision 151
```

Both revisions can store the same `requestId` yet have different revision numbers. This lets you trace transactions originating from one request, while **`requestId` is not the primary key of the revision entity**.

### 2.3. Timestamps and Event Ordering

The default revision entity has a timestamp. It is a time marker for the revision, not proof of absolute event order across all database nodes and clocks. Given concurrency, transaction lifetimes, and timestamp precision, do not use timestamp alone in place of revision identity/order.

If business-meaningful ordering or external event ordering is needed, define a dedicated model and consider transaction commit sequences.

## 3. How Does Envers Store Revision Metadata by Default?

A basic revision entity contains:

- **Revision number**: revision identifier, annotated with `@RevisionNumber`.
- **Revision timestamp**: time Envers created the revision, annotated with `@RevisionTimestamp`.

When no custom revision entity is configured, Envers uses the default revision entity mapping. Typically this is table `REVINFO` with columns `REV` and `REVTSTMP`.

To add `actorId` or `requestId`, declare a **custom revision entity**, annotated with `@RevisionEntity`.

Two approaches:

1. **Extend `DefaultRevisionEntity`**: simple, reuses default revision number/timestamp mapping.
2. **Declare a full revision entity from scratch**: fully control ID strategy, column types, names, and additional metadata using `@RevisionNumber`/`@RevisionTimestamp`.

For most applications needing only actor/request fields, **extending `DefaultRevisionEntity`** is a reasonable starting point.

## 4. Creating a Custom Revision Entity via DefaultRevisionEntity

Example:

```java
package com.example.audit;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

import org.hibernate.envers.DefaultRevisionEntity;
import org.hibernate.envers.RevisionEntity;

@Entity
@Table(name = "REVINFO")
@RevisionEntity(ApplicationRevisionListener.class)
public class ApplicationRevisionEntity
        extends DefaultRevisionEntity {

    @Column(name = "actor_id", length = 96)
    private String actorId;

    @Column(name = "tenant_id", length = 96)
    private String tenantId;

    @Column(name = "request_id", length = 96)
    private String requestId;

    @Column(name = "action_source", length = 32)
    private String actionSource;

    @Column(name = "reason_code", length = 64)
    private String reasonCode;

    protected ApplicationRevisionEntity() {}

    public String getActorId() {
        return actorId;
    }

    public void setActorId(String actorId) {
        this.actorId = actorId;
    }

    public String getTenantId() {
        return tenantId;
    }

    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getRequestId() {
        return requestId;
    }

    public void setRequestId(String requestId) {
        this.requestId = requestId;
    }

    public String getActionSource() {
        return actionSource;
    }

    public void setActionSource(String actionSource) {
        this.actionSource = actionSource;
    }

    public String getReasonCode() {
        return reasonCode;
    }

    public void setReasonCode(String reasonCode) {
        this.reasonCode = reasonCode;
    }
}
```

`DefaultRevisionEntity` provides the mapping and getters for revision identifier and revision timestamp. In this example you do not redeclare `@Id`, `@RevisionNumber`, or `@RevisionTimestamp`.

### 4.1. Why Choose actorId Instead of Username?

A username can change. Email, full name, or phone number are also personal data and may be unsuitable to retain long-term in audits.

A **stable, secret-free, immutable `actorId`** is usually better:

```text
actor_id = "usr-01JF..."
actor_id = "svc-payment-sync"
actor_id = "system"
```

Authorization systems can look up current display info from the actor ID. If an account is deleted or anonymized under data policies, auditing needs a corresponding display strategy.

### 4.2. Which Context Fields Should Be Stored?

| Field | Purpose | Notes |
|---|---|---|
| `actorId` | Identifies person or service causing the change | Stable ID issued by trusted system |
| `tenantId` | Multi-tenant data isolation | Never take blindly from unauthenticated headers |
| `requestId` | Correlates with request/trace | May appear across multiple revisions |
| `actionSource` | HTTP, JOB, MESSAGE, SYSTEM, CLI | Use a controlled vocabulary |
| `reasonCode` | Standardized business reason code | Avoid uncontrolled free-text or sensitive info |

Avoid by default storing full URLs, headers, raw IPs, access tokens, user agents, request bodies, or exception stack traces in the revision entity. Those can carry sensitive info, large payloads, and different retention needs from audit state.

### 4.3. Nullable Fields and Migrations

The `@Column` annotations in the example omit `nullable=false` to make it easy to explain legacy history lacking the new metadata.

For a brand-new schema, you can require `actor_id NOT NULL` if every audited transaction is guaranteed an explicit fallback actor. For a schema with thousands of existing revisions, you cannot simply add a NOT NULL column without backfilling. Migrate in phases.

### 4.4. One Revision Entity per Audit Configuration

Envers expects a single consistent revision entity mapping for the persistence unit/audit setup. Do not create multiple distinct classes annotated `@RevisionEntity` expecting Envers to switch dynamically by controller, tenant, or entity type.

If metadata distinguishing specific operation types is needed, use fields like `actionSource`/`reasonCode` or a separate application audit table. An Envers revision entity is **revision-level** metadata, not per-request-handler metadata.

## 5. What Is RevisionListener Responsible For?

Envers's `RevisionListener` has one callback:

```java
void newRevision(Object revisionEntity);
```

Envers invokes this callback when creating a new revision entity. The listener gets a chance to set custom metadata **before the revision is persisted**.

Simple example:

```java
package com.example.audit;

import org.hibernate.envers.RevisionListener;

public class ApplicationRevisionListener
        implements RevisionListener {

    @Override
    public void newRevision(Object revisionEntity) {
        ApplicationRevisionEntity revision =
            (ApplicationRevisionEntity) revisionEntity;

        revision.setActorId("system");
        revision.setActionSource("SYSTEM");
    }
}
```

Every revision generated by the application will get default actor/source as shown. In practice, however, you need **the actor of the current transaction**.

### 5.1. The Listener Is Not a Per-Entity Callback

`RevisionListener.newRevision(...)` runs when Envers creates a revision, not each time an entity field changes.

Thus inside a standard callback **there is no `PurchaseOrder.id` or list of all changed entities** as a default parameter. To know which entities changed, use Envers query mechanisms or an appropriate entity tracking extension rather than trying to infer entity IDs from the request.

### 5.2. The Listener May Be Invoked Late

Envers typically operates during transaction/flush processing. The callback does not necessarily execute at the exact moment the service calls `entityManager.persist()` or a setter.

If the actor is stored in a context present only during a very brief code block and cleared before flush/commit, the listener may read stale or missing info.

**The lifetime of actor context must span the moment Envers creates the revision**, not merely when domain methods are called.

## 6. How to Capture Actor: Spring Security and Business Context

In a Spring Security web app, the principal is typically accessible from `SecurityContextHolder` on the request thread:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;

Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();
```

Then distinguish:

- Authenticated human user.
- Anonymous authentication.
- Service account.
- Batch job lacking web SecurityContext.
- System-generated internal command.
- Another thread without SecurityContext propagated.

Conceptual example:

```java
String actorId = "system";

if (authentication != null &&
        authentication.isAuthenticated() &&
        !(authentication instanceof AnonymousAuthenticationToken)) {
    actorId = authentication.getName();
}
```

This is a basic demo. `authentication.getName()` may be a username/email, **not automatically a stable internal ID**. In production, extract a stable identifier from an authenticated custom principal/claim and map the tenant accurately.

### 6.1. Do Not Put All Security Logic Directly Inside RevisionListener

If the listener itself calls multiple Spring beans, SecurityContext, request objects, and external services to deduce the actor, it becomes hard to test and tightly coupled to HTTP context.

A cleaner design:

1. At the application boundary, identify actor/tenant/request from trusted sources.
2. Normalize metadata into a small object.
3. Ensure metadata stays present throughout the transaction/flush.
4. RevisionListener simply reads the normalized metadata and assigns it to the revision entity.
5. If metadata is missing, apply the defined fallback/exception policy.

This approach handles HTTP, async, scheduled jobs, and message consumers via their respective context sources.

## 7. Defining a Small, Focused `RevisionContext`

You can use a Java record:

```java
package com.example.audit;

public record RevisionContext(
    String actorId,
    String tenantId,
    String requestId,
    String actionSource,
    String reasonCode
) {}
```

Example values:

```java
new RevisionContext(
    "usr-481",
    "tenant-22",
    "req-7f3c",
    "HTTP",
    "ORDER_CONFIRMATION"
);
```

This is **authenticated/normalized metadata**, not verbatim request headers.

### 7.1. Actors Can Be Human or System

A web user:

```text
actorId      = usr-481
actionSource = HTTP
```

A scheduled job:

```text
actorId      = svc-expiration-job
actionSource = JOB
```

A message consumer:

```text
actorId      = svc-payment-handler
actionSource = MESSAGE
requestId    = correlation ID from messaging
```

Do not label everything as a user named "admin" when an automated background process actually performed it. Audits must reflect **the true source of action**.

### 7.2. Why Should `reasonCode` Be a Code?

Codes like `ORDER_CONFIRMATION` or `ADMIN_CORRECTION` are stable and queryable. Free-text reasons can contain PII, secrets, or oversized payloads that are hard to govern.

If long explanations must be stored, design a separate business event/change request table with appropriate retention and authorization; revision metadata holds reference codes or correlation IDs.

## 8. Passing Context to the Listener via Controlled ThreadLocal

A simple option in synchronous Spring MVC is ThreadLocal. Envers's listener runs within the transaction/flush on the same thread, so it can read context without depending on listener dependency injection.

**Note:** ThreadLocal only works when logic is controlled on the same thread. It **does not automatically propagate across `@Async`, thread pools, reactive pipelines, or message handlers**.

Holder example supporting nested scopes:

```java
package com.example.audit;

public final class RevisionContextHolder {

    private static final ThreadLocal<RevisionContext> CURRENT =
        new ThreadLocal<>();

    private RevisionContextHolder() {}

    public static Scope open(RevisionContext context) {
        RevisionContext previous = CURRENT.get();
        CURRENT.set(context);

        return () -> {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        };
    }

    public static RevisionContext current() {
        return CURRENT.get();
    }

    @FunctionalInterface
    public interface Scope extends AutoCloseable {
        @Override
        void close();
    }
}
```

### 8.1. Why Must You Remove in `finally`/`close`?

Servlet containers reuse threads. If a request leaves a ThreadLocal behind:

```text
Request A: actor usr-1
Thread reused
Request B: actor usr-2 yet holder still holds usr-1
```

a revision from request B can be misattributed to the wrong actor. That is a severe audit bug.

`try-with-resources` cleans up automatically even if the service throws an exception:

```java
try (RevisionContextHolder.Scope ignored =
         RevisionContextHolder.open(context)) {

    commandService.confirmOrder(orderId);

} // Automatically restores/removes context.
```

Never store context in a single static mutable field shared across all threads. Also handle nested calls so inner scopes do not wipe out outer scopes.

### 8.2. No Spring Bean Injection Needed in the Listener

With the holder above, the listener only needs standard Java APIs and metadata assignment logic:

```java
package com.example.audit;

import org.hibernate.envers.RevisionListener;

public class ApplicationRevisionListener
        implements RevisionListener {

    @Override
    public void newRevision(Object revisionEntity) {
        ApplicationRevisionEntity revision =
            (ApplicationRevisionEntity) revisionEntity;

        RevisionContext context =
            RevisionContextHolder.current();

        if (context == null) {
            revision.setActorId("system");
            revision.setActionSource("SYSTEM");
            return;
        }

        revision.setActorId(context.actorId());
        revision.setTenantId(context.tenantId());
        revision.setRequestId(context.requestId());
        revision.setActionSource(context.actionSource());
        revision.setReasonCode(context.reasonCode());
    }
}
```

This does not depend on whether Hibernate instantiates `RevisionListener` via Spring constructor injection. It also avoids DB/network calls from the callback.

### 8.3. Fallbacks Should Not Mask Accountability Gaps

In the example, missing context defaults to `system`. That may fit applications with legacy jobs, yet **you should not automatically assign system to sensitive commands** when legal rules require identifying the exact human actor.

A stricter policy:

```java
if (context == null) {
    throw new IllegalStateException(
        "Missing trusted audit revision context"
    );
}
```

Throwing from the listener causes the write transaction to fail/roll back, so apply it intentionally and ensure every entry point (HTTP, job, message) provides context first.

## 9. Wrapping the Spring Service Transaction Scope at the Right Time

Suppose a controller calls a `@Transactional` Spring bean service:

```java
@RestController
@RequestMapping("/api/orders")
public class OrderCommandController {

    private final OrderCommandService commandService;
    private final AuthenticatedAuditContextFactory auditFactory;

    public OrderCommandController(
            OrderCommandService commandService,
            AuthenticatedAuditContextFactory auditFactory) {
        this.commandService = commandService;
        this.auditFactory = auditFactory;
    }

    @PostMapping("/{id}/confirm")
    public ResponseEntity<Void> confirm(@PathVariable Long id) {
        RevisionContext context =
            auditFactory.forOrderConfirmation();

        try (RevisionContextHolder.Scope ignored =
                 RevisionContextHolder.open(context)) {

            commandService.confirmOrder(id);
        }

        return ResponseEntity.noContent().build();
    }
}
```

`AuthenticatedAuditContextFactory` is a **hypothetical application component** responsible for obtaining actor ID/tenant ID from authenticated sources and supplying reliable request/correlation IDs and reasonCodes.

Service:

```java
@Service
public class OrderCommandService {

    private final PurchaseOrderRepository orders;

    public OrderCommandService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void confirmOrder(Long id) {
        PurchaseOrder order = orders.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));

        order.confirm();
    }
}
```

### 9.1. Why Wrap the Scope Outside the Service Call?

Spring `@Transactional` runs through a proxy: when `commandService.confirmOrder(id)` is called from the controller, transaction advice opens the transaction before the method runs and flushes/commits before the proxy returns control.

Because `RevisionContextHolder.open(context)` stays open while the service proxy completes the transaction, `RevisionListener` can read metadata even when the revision is only created during flush/commit.

Diagram:

```mermaid
sequenceDiagram
    participant C as Controller
    participant CTX as RevisionContextHolder
    participant TX as @Transactional Service Proxy
    participant E as Hibernate Envers
    participant DB as Database
    C->>CTX: open(actor, tenant, request)
    C->>TX: confirmOrder()
    TX->>TX: Begin transaction
    TX->>E: Modify audited entity
    TX->>E: flush/commit
    E->>CTX: current()
    CTX-->>E: Trusted context
    E->>DB: INSERT REVINFO + entity_AUD
    TX-->>C: Transaction completes
    C->>CTX: close()/remove()
```

### 9.2. When Is This Pattern Insufficient?

If the transaction commits **after** the scope has already closed, the listener will not see the context. For example:

- Code opens the scope inside the method while the `@Transactional` proxy commits after the method returns.
- Work is handed off to `@Async` and finishes on another thread.
- A transaction executes asynchronously after the response.
- Another resource/transaction boundary runs on a different thread.

Place the scope at a layer **wrapping the real transaction boundary**, or use context propagation/transaction synchronization suited to your architecture.

### 9.3. Do Not Use ThreadLocal in Place of a Transaction Manager

`RevisionContextHolder` only carries metadata. It does not start or commit transactions, does not configure tenant routing/DB connections, and does not protect data from concurrency. Those responsibilities remain with the Spring transaction manager, Hibernate Session, and application business logic.

## 10. Using a Servlet Filter to Establish Request Context

Across many controllers, a `OncePerRequestFilter` can standardize context for synchronous requests:

```java
public class AuditRevisionContextFilter
        extends OncePerRequestFilter {

    private final AuthenticatedAuditContextFactory contextFactory;

    public AuditRevisionContextFilter(
            AuthenticatedAuditContextFactory contextFactory) {
        this.contextFactory = contextFactory;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        RevisionContext context =
            contextFactory.fromTrustedRequest(request);

        try (RevisionContextHolder.Scope ignored =
                 RevisionContextHolder.open(context)) {
            chain.doFilter(request, response);
        }
    }
}
```

This needs Spring Web and `jakarta.servlet` imports matching Spring Boot 3+/Jakarta stacks. Register the filter at a position **after the security principal and tenant have been authenticated** if `contextFactory` relies on them.

### 10.1. Filter Ordering and SecurityContext

If the filter runs before Spring Security authentication, it may see only an anonymous principal. Then even if the request authenticates afterward, the actor in the revision will be wrong.

Do not just add `@Component` and assume the filter lands in the right position. Check the Spring Security filter chain, servlet filter order, and how SecurityContext is populated when creating context.

### 10.2. Where Does Request ID Come From?

Prefer gateway- or application-generated correlation/trace IDs with clear validation. If reading from an HTTP header:

- Restrict length and charset.
- Distinguish external correlation IDs from trusted server-generated trace IDs.
- Never allow arbitrary headers to override identity/tenant.
- Never treat request ID as proof of identity.

In a simple implementation, you can generate a server-side UUID:

```java
String requestId = UUID.randomUUID().toString();
```

In systems with distributed tracing, use the standardized trace context to link logs and audits.

### 10.3. Async Servlet Dispatch

`OncePerRequestFilter` and Spring MVC async have their own dispatch rules. A ThreadLocal set in the request thread's filter **does not automatically appear in worker threads**. If the audited transaction executes after switching threads, create/propagate fresh context where the transaction executes.

Do not rely on servlet request scope to cover batch/async workloads.

## 11. Does Spring Inject Dependencies into RevisionListener?

Some Hibernate versions/configurations support bean containers or CDI for extension components; Spring integration has various bean instantiation paths. However, **do not assume** a class declared in `@RevisionEntity(SomeListener.class)` will always be constructor-injected by Spring like an `@Service`.

Options:

- Use a context holder as in the example so the listener has no Spring injection dependency.
- Integrate Hibernate BeanContainer/Spring or CDI per your exact version's documentation.
- Configure an explicit provider/wrapper supplying audit context.
- With custom event infrastructure, pass metadata at an application-controlled transaction boundary.

Avoid fetching `ApplicationContext` via a static global service locator and calling many services from RevisionListener. That makes listeners hard to test, creates dependency cycles, and risks executing outside transactions.

**Listeners should be lightweight:** read normalized metadata, validate, set fields. Do not make HTTP calls or database queries just to look up a username.

## 12. Spring Security Actor ID: Authenticated, Not Just Displayable

In Spring Security, you might have:

- Principal whose `getName()` is username/email.
- JWT principal with subject (`sub`).
- Custom `UserDetails` carrying an internal account ID.
- Machine-to-machine credentials.
- Anonymous authentication.
- Impersonation/delegation flows.

A good actor model can separate:

```text
actorId       = "usr-782"      // Who actually performed the action
onBehalfOfId  = "usr-102"      // If delegated/impersonated
actionSource  = "ADMIN_PANEL"
requestId     = "req-91ab"
```

If the system supports impersonation, storing only the "impersonated user" erases the real operator. Define explicit audit semantics and authorization policies.

### 12.1. Do Not Blindly Trust `tenantId` from Request Headers

Suppose a request sends:

```text
X-Tenant-Id: competitor-tenant
```

Never adopt this value as trusted `tenantId` without verifying the caller has rights in that tenant. Wrong tenant metadata degrades audit integrity and can corrupt filtering when querying history.

### 12.2. Authenticated Identity and Business Owner Differ

An admin modifies an order belonging to customer A:

```text
actorId   = admin-7
tenantId  = tenant-A
entityId  = order-42
```

The actor is `admin-7`; the owner of the entity may be customer A. These two identifiers answer different questions; do not replace actor with `order.customer.id`.

## 13. Scheduled Jobs, Message Consumers, and Automated Systems

OSIV/HTTP request context does not exist in scheduled jobs. If only a servlet filter sets `RevisionContext`, job-driven changes may fall back to an ambiguous `system` actor.

Establish explicit context at job entry points:

```java
@Scheduled(cron = "0 0 2 * * *")
public void expireOldOrders() {
    RevisionContext context = new RevisionContext(
        "svc-order-expiration",
        null,
        "job-" + UUID.randomUUID(),
        "JOB",
        "ORDER_EXPIRATION"
    );

    try (RevisionContextHolder.Scope ignored =
             RevisionContextHolder.open(context)) {

        orderCommandService.expireOldOrders();
    }
}
```

If `orderCommandService.expireOldOrders()` is a method on another Spring bean with `@Transactional`, the transaction proxy commits when the method returns, while the context is still open.

### 13.1. Message Handlers

A message from a payment service may carry a correlation ID and business event ID. The consumer should:

1. Verify message origin and schema.
2. Derive the service actor from a trusted identity.
3. Create `RevisionContext` for the current transaction.
4. Invoke the transactional command service.
5. Close/restore context.
6. Handle retries/idempotency explicitly.

Do not take a username from an arbitrary message field and treat it as an authenticated human unless the producer has an established trust contract.

### 13.2. One Job Split Across Multiple Transactions

If a job runs 100 chunks, each chunk committing a transaction, it can produce 100 revisions (or fewer if there are no audited changes), sharing `actionSource=JOB` and a `jobRunId`/correlation ID.

This is reasonable. Do not force all chunks into one giant transaction just to get a single revision number, because that increases lock/resource/rollback costs.

## 14. `@Async` and ThreadLocal Propagation

**Unsafe** example if expecting ThreadLocal to propagate automatically:

```java
try (var ignored = RevisionContextHolder.open(context)) {
    asyncService.updateOrderAsync(orderId);
}
```

If `updateOrderAsync` runs in a thread pool, the request thread's ThreadLocal is typically absent on the worker thread. RevisionListener on the worker may see only `null`.

Approaches:

- Pass `RevisionContext` explicitly as a parameter to the async job and open the scope **inside the worker** before the transaction.
- Use a configured and tested `TaskDecorator`/context propagation.
- Persist actor/correlation metadata inside trusted event/message payloads.
- Do not pass managed JPA entities/proxies across async boundaries; pass IDs/DTOs.

Conceptual example:

```java
public void submitAsync(
        Long orderId,
        RevisionContext context) {

    taskExecutor.execute(() -> {
        try (var ignored =
                 RevisionContextHolder.open(context)) {
            orderCommandService.updateInTransaction(orderId);
        }
    });
}
```

Ensure `orderCommandService` is a proper Spring proxy bean and the transactional method is invoked through the proxy. Never start a transaction in the caller expecting it to span into a thread pool.

### 14.1. Reactor/WebFlux Does Not Use Simple ThreadLocal

In reactive execution, one logical request can switch threads many times. ThreadLocal is unreliable as a context carrier. If the app uses Hibernate Reactive or R2DBC, audit/transaction mechanics differ from standard JPA Envers; do not copy this ThreadLocal design directly into reactive pipelines.

### 14.2. Clean Up Context After Every Task

Thread pools reuse threads; forgetting `remove()` can make a new task inherit the previous task's actor/tenant. Use try-finally/`AutoCloseable` on **the worker thread itself**.

## 15. Should You Declare a Full Custom Revision Entity from Scratch?

If you need control over revision ID and timestamp mappings beyond `DefaultRevisionEntity`, declare it explicitly:

```java
@Entity
@Table(name = "audit_revisions")
@RevisionEntity(ApplicationRevisionListener.class)
public class ApplicationRevisionEntity {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "audit_revision_seq_gen"
    )
    @SequenceGenerator(
        name = "audit_revision_seq_gen",
        sequenceName = "audit_revision_seq",
        allocationSize = 1
    )
    @RevisionNumber
    @Column(name = "rev")
    private int id;

    @RevisionTimestamp
    @Column(name = "revtstmp")
    private long timestamp;

    @Column(name = "actor_id", length = 96)
    private String actorId;

    // Getters/setters and other metadata fields.
}
```

This example is an **alternative** to extending `DefaultRevisionEntity`, not for using both classes simultaneously in the same persistence unit. Annotations `@RevisionNumber`, `@RevisionTimestamp`, and `@RevisionEntity` are in `org.hibernate.envers`.

### 15.1. Core Requirements

A full custom revision entity must:

- Be a Hibernate-managed JPA entity.
- Have a revision number property marked `@RevisionNumber`, with an integer numeric type supported by Envers APIs.
- Have a timestamp property marked `@RevisionTimestamp` of a release-supported type.
- Have `@RevisionEntity` declaring the revision listener if used.
- Have ID generation/naming compatible with the database schema.
- Not conflict with another revision entity in the same audit setup.

Do not use an arbitrary UUID string as `@RevisionNumber` and assume all Envers APIs work as with integer revision numbers; revision identifiers must use Envers-supported types and semantics.

### 15.2. When to Extend Default?

If you only need `actorId`/`tenantId`/`requestId`, extending reduces boilerplate and avoids recreating standard mappings. Only use a full custom mapping when column names, generators, physical schema, or legacy migrations demand it.

### 15.3. Revision Timestamp Is Envers-Managed Metadata

Avoid setting the time to an application request timestamp and overwriting `@RevisionTimestamp`. When the request started and when the revision was created can differ. If you want to record **business event timestamp** or **request received timestamp**, add a separate clearly named field while keeping Envers's revision timestamp intact so history APIs work consistently.

## 16. Schema of the Revision Entity and Audit Tables

By default, audit rows reference the revision number via column `REV`. When a custom revision entity adds fields, the physical revision table needs matching columns.

Model:

```mermaid
erDiagram
    REVINFO ||--o{ PURCHASE_ORDERS_AUD : REV
    REVINFO ||--o{ PAYMENTS_AUD : REV
    REVINFO {
        integer REV PK
        bigint REVTSTMP
        varchar actor_id
        varchar tenant_id
        varchar request_id
        varchar action_source
        varchar reason_code
    }
    PURCHASE_ORDERS_AUD {
        bigint id
        integer REV
        tinyint REVTYPE
        varchar order_code
        varchar status
    }
    PAYMENTS_AUD {
        bigint id
        integer REV
        tinyint REVTYPE
        decimal amount
    }
```

### 16.1. No Need to Copy Actor into Every `_AUD` Table

When metadata is revision-scoped, `actor_id` lives in the revision table. To know who changed Order#42, query joining `purchase_orders_AUD.REV = REVINFO.REV`.

Putting actor into every audit row duplicates data and increases migration cost. However, if a single transaction truly needs different metadata for individual entity changes, a revision-level field **cannot express that distinction**; design a separate audit event table or detailed tracking extension.

### 16.2. Existing `REVINFO` Table: Preserve History and FKs

If the application has run Envers for years with `REVINFO` and millions of audit rows, changing `@Table(name="audit_revisions")` without migration can make Hibernate look up the wrong table.

The safe approach is usually:

1. Keep the name `REVINFO` on the new revision entity.
2. Add custom columns via migration.
3. Set appropriate backfill/nullability for older revisions.
4. Keep existing revision IDs and foreign keys intact.
5. Validate mappings and re-read history before/after deployment.

Renaming the revision table requires accounting for all audit tables having FKs/references to it, existing history, and related Envers configuration.

## 17. Migration Adding Metadata to `REVINFO`

Suppose `REVINFO` already exists with `REV` and `REVTSTMP`. An illustrative PostgreSQL-oriented migration:

```sql
ALTER TABLE REVINFO
    ADD COLUMN actor_id VARCHAR(96),
    ADD COLUMN tenant_id VARCHAR(96),
    ADD COLUMN request_id VARCHAR(96),
    ADD COLUMN action_source VARCHAR(32),
    ADD COLUMN reason_code VARCHAR(64);
```

If historical revisions already exist, new values can be `NULL` because the application did not record that metadata back then.

### 17.1. Should You Backfill `actor = legacy`?

Do not fabricate a specific username for revisions lacking data. You can set a sentinel code like `legacy-unknown` or leave `NULL` and document the meaning "no attribution data". Migration time cannot deduce who caused historical changes if the system never logged it.

### 17.2. Tightening `NOT NULL` in Phases

If every **new** revision must have an actor:

1. Add nullable columns.
2. Deploy the listener with fallback or strict policy.
3. Verify no new revisions lack an actor.
4. Decide how to handle legacy rows (keep null or set sentinel).
5. Only after data is valid, add a NOT NULL constraint if genuinely needed.

Different DBMSs/versions handle online constraint addition differently; on large tables, write low-lock migrations and test downtime.

### 17.3. Indexes for Metadata Queries

If frequently finding revisions by actor and time:

```sql
-- PostgreSQL-oriented, illustrative name
CREATE INDEX ix_revinfo_actor_rev
ON REVINFO (actor_id, REV);
```

Or by request:

```sql
CREATE INDEX ix_revinfo_request
ON REVINFO (request_id);
```

Do not add an index to every metadata column. Measure query patterns, index selectivity, and write overhead. If `tenantId` is a mandatory filter:

```sql
CREATE INDEX ix_revinfo_tenant_rev
ON REVINFO (tenant_id, REV);
```

An index on the revision table **does not replace indexes on each audit table**. A query filtering by actor and entity ID may need both `purchase_orders_AUD(id, REV)` and revision metadata indexes, depending on the execution plan.

### 17.4. Do Not Let Hibernate `ddl-auto=update` Infer Production Migrations

For live schemas, use Flyway/Liquibase or reviewed migrations. `hibernate.hbm2ddl.auto=update` is not a reliable engine for backfills, column renames, online index creation, or multi-version schema rollouts.

In production, use `validate`/`none` per policy, and test Envers against the target DBMS.

## 18. When Does Envers Actually Create Audit Rows?

When an `@Audited` entity is managed by Hibernate through the normal lifecycle:

```java
@Transactional
public void changeStatus(Long id) {
    PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);

    order.confirm(); // Dirty checking at flush.
}
```

Hibernate flush generates an entity UPDATE if state changed, and Envers writes the corresponding audit row.

### 18.1. INSERT

```java
entityManager.persist(new PurchaseOrder(...));
```

Envers can create an audit row of type `RevisionType.ADD`.

### 18.2. UPDATE

A managed entity modifying persistent state can create `RevisionType.MOD`. If a setter is called without changing the value, there may be no SQL UPDATE or audit revision, depending on dirty checking/mapping.

### 18.3. DELETE

```java
entityManager.remove(order);
```

Envers can create an audit row `RevisionType.DEL`. Whether full data is kept in the delete audit row depends on settings such as `store_data_at_delete` and audit strategy.

### 18.4. Bulk HQL/Criteria UPDATE or DELETE

```java
entityManager.createQuery(
    """
    update PurchaseOrder o
    set o.status = :status
    where o.createdAt < :cutoff
    """
)
.setParameter("status", OrderStatus.CANCELLED)
.setParameter("cutoff", cutoff)
.executeUpdate();
```

**Not automatically recorded per-entity by Envers**. Bulk DML normally skips lifecycle/dirty checking on managed entity instances and bypasses events Envers uses to create audit entries.

Likewise, native SQL, stored procedures, database triggers, ETL jobs, or external writers do not automatically pass through Envers.

If bulk operations still require history, design another audit path: entity-by-entity lifecycle (measuring performance), application events, database triggers, or a trustworthy audit pipeline.

### 18.5. Transaction Rollback

If a transaction rolls back, audit rows written in the same transaction normally roll back too; do not treat them as a log of **failed attempts**. If you need logs of failed logins, rejected commands, or rolled-back requests, use security/application event logs with appropriate transaction/retention strategies.

## 19. `@NotAudited` and Audit Scope

You can exclude properties from history:

```java
@Audited
@Entity
public class Customer {

    @Id
    private Long id;

    private String displayName;

    @NotAudited
    private String temporaryUiToken;
}
```

`@NotAudited` tells Envers not to audit a property per mapping. It does not stop the application from logging that field elsewhere and does not encrypt stored data.

Important with custom revision metadata:

- Only audited entities get audit rows.
- RevisionListener saves metadata for created revisions.
- Adding `actorId` to the revision entity **does not turn every database write into an audited event**.
- A transaction modifying only non-audited fields may not create an audit row/revision depending on semantics and configuration.

### 19.1. Audit Metadata Does Not Replace Business Events

Envers answers "which state changed in the transaction". A business event like `ORDER_APPROVED_BY_MANAGER` can carry deeper domain meaning. If reason, approval chain, and signatures are needed, do not rely solely on `RevisionType.MOD`; save a dedicated business event, optionally linked to revision/request IDs.

## 20. Querying History with a Custom Revision Entity

Envers provides `AuditReader`:

```java
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;

AuditReader reader =
    AuditReaderFactory.get(entityManager);
```

`entityManager` must be obtained in an appropriate context for database access, typically a read-only transactional query service.

### 20.1. Getting the List of Revision Numbers of an Entity

```java
List<Number> revisionNumbers =
    reader.getRevisions(PurchaseOrder.class, orderId);
```

The list indicates revisions having history for that order, without returning actor metadata directly.

### 20.2. Reading Custom Revision Metadata

```java
for (Number revisionNumber : revisionNumbers) {
    ApplicationRevisionEntity rev =
        reader.findRevision(
            ApplicationRevisionEntity.class,
            revisionNumber
        );

    System.out.println(
        "REV=" + rev.getId() +
        ", actor=" + rev.getActorId() +
        ", request=" + rev.getRequestId()
    );
}
```

`findRevision` fetches the revision entity by number. If displaying a large history page, looping over many lookups causes extra SQL. Consider an Envers audit query returning snapshots and revision metadata together.

### 20.3. Reading an Entity at a Specific Revision

```java
PurchaseOrder oldOrder =
    reader.find(
        PurchaseOrder.class,
        orderId,
        revisionNumber
    );
```

The result represents entity state at the appropriate revision per Envers semantics. It is not a current entity dirty-checked by Hibernate for updates. Do not take an audit snapshot and call `merge` as an uncontrolled "rollback"; restoration must be a new command/update.

### 20.4. Fetching Snapshot, Revision Metadata, and RevisionType

```java
List<Object[]> rows = reader.createQuery()
    .forRevisionsOfEntity(
        PurchaseOrder.class,
        false,
        true
    )
    .add(AuditEntity.id().eq(orderId))
    .getResultList();

for (Object[] row : rows) {
    PurchaseOrder snapshot = (PurchaseOrder) row[0];

    ApplicationRevisionEntity revision =
        (ApplicationRevisionEntity) row[1];

    RevisionType revisionType =
        (RevisionType) row[2];

    System.out.println(
        revisionType + " by " + revision.getActorId()
    );
}
```

Imports:

```java
import org.hibernate.envers.RevisionType;
import org.hibernate.envers.query.AuditEntity;
```

With `forRevisionsOfEntity(Entity.class, false, true)`, each result typically contains:

1. Audited entity snapshot.
2. Revision entity.
3. `RevisionType`.

The second parameter `selectEntitiesOnly=false` requests metadata in the tuple; the third parameter `selectDeletedEntities=true` includes delete revisions in results per API. Check exact result shapes and limitations for your Hibernate Envers release.

## 21. Querying Revisions by `actorId` or `requestId`

A common requirement: "Show all edits to Order#42 made by usr-481."

With Envers AuditQuery:

```java
List<Object[]> rows = reader.createQuery()
    .forRevisionsOfEntity(
        PurchaseOrder.class,
        false,
        true
    )
    .add(AuditEntity.id().eq(orderId))
    .add(
        AuditEntity.revisionProperty("actorId")
            .eq("usr-481")
    )
    .getResultList();
```

`AuditEntity.revisionProperty("actorId")` points to the property on the custom revision entity, not a property of PurchaseOrder.

### 21.1. Searching by Request ID

```java
List<Object[]> rows = reader.createQuery()
    .forRevisionsOfEntity(
        PurchaseOrder.class,
        false,
        true
    )
    .add(
        AuditEntity.revisionProperty("requestId")
            .eq(requestId)
    )
    .getResultList();
```

Yet one request can create multiple revisions and modify multiple entity types. The query above searches only **PurchaseOrder** history, not automatically returning rows belonging to Payment, Customer, or other entity types.

To get "all entities modified by a request", use a separate tracking/indexing strategy or multiple audit queries.

### 21.2. Paginating and Sorting History

`_AUD` tables can grow very large. When displaying history:

- Limit records/page.
- Sort explicitly by revision number/timestamp.
- Filter by entity ID, tenant, actor, or time range where appropriate.
- Enforce history read permissions.
- Avoid reading millions of snapshots and paginating in Java.
- Measure SQL plans and indexes on the real DBMS.

### 21.3. Authorization on Audit Data

Audit records can hold values deleted/hidden from the main table. A user allowed to view the current Product is not necessarily allowed to view **price history, tokens, emails, or internal notes**.

Never expose raw `AuditReader` results straight over REST like a normal entity. Use service authorization/tenant filters and explicit history DTOs.

## 22. Querying Actor at Revision Level vs. Entity Level

One revision can contain changes across multiple entity types. To report "what did usr-481 do this week?", filtering the revision table by actor yields revision numbers, without listing which entity rows across which `_AUD` tables changed.

Options:

1. Query each audited entity type by revision property.
2. Use Envers's **modified entity names tracking** if appropriate.
3. Maintain an application-level audit event index table with entity type/ID/action.
4. Use outbox/event sourcing when reporting and business history needs are more complex.

Do not build an unbounded "join REVINFO with every audit table" query just to render a user timeline; table counts and cardinalities can be huge.

### 22.1. Limitations of Tracking Entity Names

Envers has mechanisms such as `EntityTrackingRevisionListener`, `@ModifiedEntityNames`, or tracking-capable revision entities depending on release. They can record **entity types** modified in a revision.

However, entity type does not automatically mean every entity ID, old/new field-level delta, or business reason. If the UI needs "actor changed price from A to B", query snapshots, modified flags, or a domain-specific audit log.

### 22.2. `@ModifiedEntityNames` and Actor Metadata

When using entity-name tracking, you can combine actor/request info on the same revision entity, provided you choose the right base class and mapping for your Hibernate version. Do not add an arbitrary collection field with the same name to `DefaultRevisionEntity` expecting Envers to populate entity names automatically.

## 23. Modified Flags and the Question "Which Field Changed?"

Envers can record modified flags for audited properties:

```java
@Audited(withModifiedFlag = true)
@Entity
public class Product {
    @Id
    private Long id;

    private String name;
    private BigDecimal price;
}
```

Per Envers configuration, the audit table can contain columns indicating which property changed in a revision.

This answers a different question from custom revision entities:

- `actorId`: who caused the revision?
- `requestId`: which request did the change relate to?
- `RevisionType`: ADD/MOD/DEL?
- Modified flags: within the entity snapshot, which property changed?

All three can work together to build a timeline, provided schema/indexes/queries are properly designed.

### 23.1. Modified Flags Are Not JSON Patch

A flag only says a property was marked changed; it is not necessarily a complete old/new value payload. To show before/after, fetch snapshots at the preceding and current revisions, handling deleted rows and association states per Envers semantics.

### 23.2. Association Changes May Audit Differently from Scalar Changes

Collection membership, to-one associations, and embeddables have their own mapping/audit behaviors. Do not conclude all relationship changes produce flags or snapshots identically. Test on actual mappings.

## 24. Multi-Tenancy: What Does `tenantId` on a Revision Mean?

In shared-schema multi-tenancy, one business table may contain `tenant_id`; the revision table may also be shared. Storing `tenantId` on custom revisions aids audit querying and metadata partitioning.

However:

- `tenantId` must be verified from the service's tenant context.
- Never allow users to pick another tenant via HTTP headers.
- A transaction touching data of two different tenants makes **a single revision-level tenantId** unable to represent all changes accurately.
- With schema/database-per-tenant, revision tables live in separate schemas/databases with separate revision numbering scopes; check physical deployment.
- Tenant filters on current entities do not automatically guarantee every Envers audit query is properly isolated per security policy.

### 24.1. One Transaction, One Tenant

A useful invariant is **each business transaction operates on data of a single tenant**. Then revision-level `tenantId` has clear meaning and minimal ambiguity.

If an operation is designed to run cross-tenant, you can:

- Split transactions per tenant.
- Keep actor/source on the revision, and tenant per audited entity/history row.
- Create application audit events for each tenant-bound change.

Do not stuff one representative `tenantId` into a single revision and treat all audited rows as belonging to that tenant when the transaction modified multiple tenants' data.

## 25. Revision Timestamp, Request Time, and Event Time

Three timestamps can differ:

| Time | Example | Source |
|---|---|---|
| HTTP request received | T0 | Gateway/Web layer |
| Business event occurred | T1 | Application domain |
| Revision timestamp | T2 | Envers revision creation |
| Database commit | T3 | Transaction/DB |

Not every API can retrieve exact T3 solely from `@RevisionTimestamp`.

If the audit must store request start time or event time, add dedicated fields `requestStartedAt`/`eventOccurredAt` with clear data types and timezone policies. Do not mistake revision timestamp for when the client clicked or when the row committed.

### 25.1. Timestamp in DefaultRevisionEntity

`DefaultRevisionEntity` typically provides millisecond-precision timestamps. In distributed systems, clock skew and timestamp resolution can give two revisions identical timestamps; revision numbers remain the proper audit identifier for joining entity histories.

If legal/reconciliation requirements demand strict commit-order proof, design additional ordering mechanisms or store events in the DB under explicit contracts rather than merely comparing Java wall-clock timestamps.

## 26. Auditing Does Not Replace Authorization or Anti-Tampering

If a client sends:

```json
{
  "actorId": "admin",
  "reasonCode": "CORRECTION"
}
```

never place raw `actorId=admin` into the revision entity without authentication. A client could impersonate another user.

Audit metadata should come from:

- Authenticated principal or machine identity.
- Server-side tenant resolution.
- Trusted tracing/correlation infrastructure.
- Business operation determined by the service.
- Validated/allowlisted source and reason codes.

### 26.1. Limit Lengths and Contents

Revision metadata can be generated for millions of transactions. Be sure to:

- Bound `actorId`, `requestId`, `reasonCode` to column lengths.
- Avoid raw JWT/access tokens, passwords, and secrets.
- Avoid storing full HTTP bodies.
- Sanitize/truncate or reject invalid correlation IDs.
- Design indexes/retention per requirements.
- Consider encryption at rest and audit table read permissions.

### 26.2. Audit Trails Can Be Modified by DBAs

Envers creates history tables in the database, which **is not inherently an immutable system immune to alteration by privileged DB accounts**.

If high legal-evidence assurance is required, consider:

- Append-only database privileges at appropriate layers.
- Separating application and DB admin roles.
- Centralized immutable logging/WORM storage.
- Digital signatures/hashes/tamper evidence.
- Retention/legal hold and access monitoring.
- Independent CDC/outbox pipelines.

Do not describe Envers as tamper-proof merely because data sits in `_AUD` tables.

## 27. Privacy, Retention, and Deleted Data

Audit data can hold history of emails, names, addresses, amounts, statuses, and actor identities. When users request erasure/anonymization or under statutory policies, determine how history is retained.

Good practices:

- Store opaque actor IDs instead of emails/full names when only traceability is needed.
- Never store sensitive data in `reasonCode`.
- Define retention per data category/tenant.
- Restrict who can query audit histories.
- Design anonymization workflows compatible with retention obligations.
- Encrypt or isolate sensitive data when needed.
- Prevent logs from accidentally printing entire revision entities.

A shared revision entity can link to millions of audit rows. Arbitrarily deleting revision rows can break foreign keys/history. Retention processes must account for relationships between revision tables and audited tables.

## 28. Persistence Context, Flushing, and When Context Is Read

Envers integrates into Hibernate's entity lifecycle, triggered via change detection/events and flush. Operations like:

```java
entityManager.persist(order);
order.setStatus(OrderStatus.CONFIRMED);
entityManager.flush();
```

can schedule audit work and create the revision during flush or transaction completion per Envers mechanics.

### 28.1. Set Context Before Audited Changes Flush

If code does:

```java
entityManager.persist(order);

try (var ignored =
         RevisionContextHolder.open(context)) {
    // Do something that does not flush.
}

entityManager.flush(); // Scope already closed.
```

the listener may lack metadata when the revision is created.

The sound approach is wrapping **the entire transactional invocation**, or using a transaction-aware context mechanism ensuring presence whenever Envers needs it.

### 28.2. Flushing Multiple Times in One Transaction

Do not assume calling `flush()` three times always creates three revisions. Envers generally manages revisions per **transaction**, not per flush. Check details if using multiple Envers sessions, forced revisions, or custom transaction boundaries.

### 28.3. `readOnly` Transactions

A read-only transaction making no audited state changes does not normally create a revision. If the application still incurs side-effect writes due to misconfiguration/buggy logic, investigate; do not use Envers revisions to count read-only requests.

### 28.4. Exceptions in the Listener

If the listener throws an exception when context is missing during flush, the business transaction can fail. This may be desirable for mandatory auditing, provided proper error handling and rollback tests are in place. Never swallow exceptions with catch-and-ignore and create revisions missing an actor.

## 29. Integration Test: Verifying Actor Persistence

Tests should use a production-like database and at least **two transaction phases**: one committing writes, one reading history in a new transaction.

Spring skeleton example:

```java
@SpringBootTest
class OrderAuditIT {

    @Autowired
    OrderCommandService commandService;

    @Autowired
    EntityManager entityManager;

    @Test
    void revisionIncludesActor() {
        RevisionContext context = new RevisionContext(
            "usr-782",
            "tenant-22",
            "req-10",
            "HTTP",
            "ORDER_CONFIRMATION"
        );

        try (var ignored =
                 RevisionContextHolder.open(context)) {
            commandService.confirmOrder(42L);
        }

        // Read audit after commit in a separate transaction.
        AuditReader reader =
            AuditReaderFactory.get(entityManager);

        List<Number> revs =
            reader.getRevisions(PurchaseOrder.class, 42L);

        Number latest = revs.get(revs.size() - 1);

        ApplicationRevisionEntity revision =
            reader.findRevision(
                ApplicationRevisionEntity.class,
                latest
            );

        assertEquals("usr-782", revision.getActorId());
        assertEquals("req-10", revision.getRequestId());
    }
}
```

This is a skeleton: Order#42 data must be seeded, auditing enabled, `EntityManager` usable in the read phase, and test transaction boundaries properly structured. Never place an outer `@Transactional` on the test assuming business changes committed when the test actually rolls back at the end.

### 29.1. Verifying Shared Revision for Multiple Audited Entities

In one transaction, modify Order and Payment and commit. Use Envers to read each entity's revision numbers and verify they share the same revision when belonging to one audited transaction under default semantics.

Also test that two separate transactions create separate revisions, even with the same `requestId`.

### 29.2. Verifying No Revision on No-Op

Run a command that does not alter persistent state and compare revision counts before/after. If mappings/callbacks trigger subtle changes, explain results via dirty checking.

### 29.3. Verifying ThreadLocal Cleanup

Run two tasks sequentially on the same worker thread or simulated requests:

```java
try (var ignored =
         RevisionContextHolder.open(contextA)) {
    assertEquals(
        contextA,
        RevisionContextHolder.current()
    );
}

assertNull(RevisionContextHolder.current());
```

This test is critical because thread reuse can contaminate audit attribution across requests.

### 29.4. Verifying Missing Context

If policy is fail-closed, invoke an audited command without context and expect transaction rollback. If policy is system fallback, verify the new revision has `actorId=system` and `actionSource=SYSTEM`, without retaining the previous request's actor.

### 29.5. Verifying Multi-Tenant Isolation

Create history for two tenants. Querying audit under tenant A must never leak snapshots or actor/request metadata of tenant B, regardless of whether normal ORM queries have tenant filters. Test both the Envers query service and the HTTP endpoint.

## 30. Integration Test: Envers Limitations

### 30.1. Bulk UPDATE

Try a bulk update:

```java
entityManager.createQuery(
    """
    update PurchaseOrder o
    set o.status = :status
    where o.id in :ids
    """
)
.setParameter("status", OrderStatus.CANCELLED)
.setParameter("ids", ids)
.executeUpdate();
```

After commit, check which audit rows were actually created. Typically bulk updates bypass entity events and produce no per-entity history. This should serve as a warning test for code paths relying on bulk DML when auditing is mandatory.

### 30.2. Native SQL/External Writers

Modify data from another JDBC connection or migration script. Envers does not automatically know about the event. If full history across all writers is required, database audit triggers/CDC or another event log system are needed.

### 30.3. Rollback

Inside a transaction, modify an audited entity and throw an exception causing rollback. Confirm no committed revision/audit state exists for that change. If the business needs to log rolled-back attempts too, create a separate security/command audit with its own transaction scope.

### 30.4. Envers and Entity Deletion

Test `RevisionType.DEL`, how snapshots at deletion time are interpreted, and querying revision ranges after delete. Do not assume deleted rows always contain all field values; behavior depends on Envers audit strategy/settings.

## 31. Testing Real SQL and Indexes

A timeline endpoint by `orderId` may need:

```sql
SELECT *
FROM purchase_orders_AUD a
JOIN REVINFO r ON r.REV = a.REV
WHERE a.id = ?
ORDER BY a.REV DESC;
```

An index on `(id, REV)` in the audit table can be crucial, depending on PK/indexes already created by Envers/schema tools. The revision table typically has PK `REV` for joins.

If searching by actor:

```sql
SELECT a.*, r.actor_id
FROM purchase_orders_AUD a
JOIN REVINFO r ON r.REV = a.REV
WHERE r.actor_id = ?
ORDER BY a.REV DESC;
```

consider an index `REVINFO(actor_id, REV)`. Yet whether an index helps depends on selectivity, row counts, join order, and the DB optimizer.

### 31.1. Do Not Benchmark Queries with Tiny Fixtures

A test with 2 revisions says nothing about performance when the system holds 50 million audit rows. Use production-like data sizes/EXPLAIN if audit screens are queried often.

### 31.2. Metadata Fields Increase Audit Storage

Each revision record adds several columns. With many entity changes per transaction, storing metadata in one revision row is usually far more economical than copying it into every audit row. Still, a system executing many small transactions creates many revision rows; plan retention/indexes/partitioning.

### 31.3. Custom Audit Tables and Database Permissions

Revision tables and `_AUD` tables can contain sensitive data. Runtime applications need read/write permissions per function; reporting users should normally get restricted read-only access. Never allow a user API to write or edit `REVINFO.actor_id` in a separate transaction without authorization.

## 32. Envers Revision Entity vs. Separate Audit Event Table

Some needs go beyond revision-level metadata:

| Need | Envers Custom Revision Entity | Application Audit/Event Log |
|---|---|---|
| Who modified audited entities in a transaction? | Suitable | Also possible |
| Entity snapshot at revision N | Envers fits well | Must model manually |
| Request/correlation ID for revision | Suitable | Suitable |
| Shared reason for a transaction | Suitable | Suitable |
| One transaction with 5 entities, different actor per entity | Unsuitable at revision level | Suitable if modeled per event |
| Log rejected/rolled-back commands | Not by default | Suitable with separate transaction scope |
| Audit bulk SQL/external writers | Not automatic | Needs integration/DB-level capture |
| Tamper-evident immutable ledger | Not by default | Custom-designed |
| Fast cross-entity timeline queries | Needs extensions/indexes/queries | Can be purpose-built |
| Business events with custom payloads | Limited | Suitable |

Many systems combine both: Envers stores **state history**; outbox/audit events store **business action semantics**, correlation, and actions not executed through entity lifecycles.

### 32.1. Avoid Confusing Revisions with Request Logs

If a user clicks "Confirm" yet validation fails, there is no entity update and no Envers revision; an HTTP request log can still record the failed request. The two systems answer different questions.

### 32.2. Avoid Confusing Revisions with Legal Changelogs

Envers auditing can form part of a compliance pipeline, yet does not on its own meet all requirements for immutability, digital signatures, retention, legal hold, or cross-service causal ordering.

## 33. Common Mistakes When Customizing the Revision Entity

### 33.1. "Adding actorId to the `@Audited` Entity Is Enough"

If `actorId` only tells **who changed the transaction**, putting it on the business entity alters business schemas and forces updating it on every entity. A custom revision entity expresses revision-level attribution cleanly.

### 33.2. "`RevisionListener` Runs When Calling Setters"

Do not assume that. The callback runs when Envers creates the revision, usually tied to flush/transaction; ensure context stays alive until then.

### 33.3. "One HTTP Request Definitely Creates One Revision"

False. A request may be read-only, make no audited changes, or span multiple transactions/revisions.

### 33.4. "One Entity Update Always Creates a New Revision"

Not necessarily. Multiple changes in the same transaction usually share a revision; no-op changes may produce no audit row.

### 33.5. "Revision Entity Holds Per-Entity-Change Actors"

Actor on the revision entity applies to the entire revision. If a transaction involves two distinct operators/delegators, you need detailed business event metadata or redesigned transaction boundaries.

### 33.6. "ThreadLocal Propagates Automatically Across `@Async`"

False. Worker threads need explicit context propagation or setup, plus cleanup.

### 33.7. "If ThreadLocal Is Not Removed, the JVM Cleans It Up"

Thread pool threads live long and get reused; leftover context misattributes users/tenants. Always restore/remove.

### 33.8. "`Authentication.getName()` Is Always a Stable User ID"

No. It can be an email/username or another representation. Use an internal stable ID from the authenticated principal.

### 33.9. "Reading `tenantId` from Any Header Is Enough"

No. Verify tenant ownership/access rights before saving.

### 33.10. "Envers Automatically Audits Bulk HQL Updates"

Generally false. Bulk DML bypasses entity lifecycle and Envers hooks; verify and design another audit mechanism if needed.

### 33.11. "Renaming `REVINFO` Does Not Affect Old Audits"

False if existing audit tables reference revision IDs in the old table. Migrate keeping data/FKs and check all mappings.

### 33.12. "Adding `@Column(nullable=false)` Backfills Old Revisions"

No. Run data migration before adding constraints.

### 33.13. "Revision Metadata Is Immutable and Cannot Be Edited"

Not by default. DB accounts with UPDATE/DELETE privileges can edit it; Envers does not provide a tamper-evident ledger automatically.

### 33.14. "`RevisionTimestamp` Is the Exact Commit Time"

Not necessarily. It is the timestamp Envers recorded for the revision; transaction commit timing, clock precision, and DB isolation are separate concerns.

### 33.15. "Having `@RevisionEntity` Means Every Entity Is Audited"

No. Entities still need `@Audited`/appropriate audit mappings; non-audited changes do not create Envers history.

## 34. Guidelines for Deciding Metadata Schema

Before adding a field to the revision entity, ask:

1. Does this field **apply uniformly to all audited changes in the transaction**?
2. Does the value come from a trusted source?
3. Does it need long-term DB retention or only application logs?
4. Does it contain PII/secrets?
5. Do we want to query/filter revisions by this field?
6. What value will it hold for scheduled jobs/anonymous/system writes?
7. What are nullability/backfill rules for legacy revisions?
8. Do cross-tenant transactions ever happen?
9. Does it need linking to trace ID/business event ID?
10. Could formats change, users be renamed, or accounts deleted?

If metadata is per-action/per-entity and does not apply uniformly to the revision, it probably belongs to an **application audit event**, not the revision entity.

### 34.1. A Reasonable Schema for Many Applications

```text
REVINFO:
  REV             revision PK
  REVTSTMP        Envers revision timestamp
  actor_id        opaque stable ID, nullable for legacy
  tenant_id       trusted tenant identity when applicable
  request_id      correlation ID, optional
  action_source   HTTP / JOB / MESSAGE / SYSTEM
  reason_code     controlled business reason
```

Systems with strict compliance needs may add actor type, delegation ID, business command ID, or immutable trace references. Avoid turning a shared revision table into an unbounded dump for all HTTP headers and payloads.

## 35. Step-by-Step Implementation Process

```mermaid
flowchart TD
    A["Audited entity needs actor/context"] --> B["Identify transaction-level metadata"]
    B --> C["Design trusted RevisionContext"]
    C --> D["Create custom @RevisionEntity"]
    D --> E["RevisionListener reads context and sets fields"]
    E --> F["Wrap scope outside transaction proxy"]
    F --> G["Migrate REVINFO + indexes"]
    G --> H["Integration tests: audit, rollback, async, tenant"]
    H --> I{"Results accurate and no missing attribution?"}
    I -- "No" --> J["Fix context scope/transaction/mapping"]
    J --> H
    I -- "Yes" --> K["Deploy and monitor"]
```

Practical steps:

1. **Choose metadata model:** `actorId`, `tenantId`, `requestId`, `actionSource`, and `reasonCode`.
2. **Restrict data sources:** authenticated principal and trusted tenant resolver, never directly trusting client-supplied actor strings.
3. **Add revision entity:** extend `DefaultRevisionEntity` if only custom fields are needed.
4. **Write a lightweight listener:** assign fields from `RevisionContext`.
5. **Ensure context lives until flush/commit:** wrap scope outside the transactional service invocation.
6. **Cover all entry points:** HTTP filter/controller, jobs, message consumers, async workers.
7. **Create migration:** add columns to existing `REVINFO` instead of renaming the table casually.
8. **Test lifecycle:** ADD/MOD/DEL, multiple entities in one transaction, multiple transactions in one request, rollback/no-op.
9. **Test boundaries:** bulk DML, external SQL, and cross-tenant operations.
10. **Build audit query service:** `AuditReader` and `revisionProperty`, DTOs with authorization.
11. **Measure performance:** indexes, rows/page, query plans, and storage growth.
12. **Monitor attribution:** abnormal spikes in `actor=system/unknown` revisions may indicate an entry point forgot to attach context.

## 36. Combined Example: Tracking Order Confirmation

An HTTP command:

```text
POST /api/orders/42/confirm

Authenticated principal: usr-782
Trusted tenant: tenant-22
Request trace: req-7f3c
Business reason: ORDER_CONFIRMATION
```

Controller builds trusted context and calls service:

```java
RevisionContext ctx = new RevisionContext(
    "usr-782",
    "tenant-22",
    "req-7f3c",
    "HTTP",
    "ORDER_CONFIRMATION"
);

try (var ignored = RevisionContextHolder.open(ctx)) {
    orderCommandService.confirmOrder(42L);
}
```

Service transaction updates `PurchaseOrder` and may create `Payment`. Envers writes:

```text
REVINFO
  REV = 160
  REVTSTMP = 17...
  actor_id = "usr-782"
  tenant_id = "tenant-22"
  request_id = "req-7f3c"
  action_source = "HTTP"
  reason_code = "ORDER_CONFIRMATION"

purchase_orders_AUD
  id = 42
  REV = 160
  REVTYPE = MOD
  status = CONFIRMED

payments_AUD
  id = 91
  REV = 160
  REVTYPE = ADD
```

Revision/time/ID values are illustrative only, not fixed outputs. In another transaction, the same `requestId` can receive a different `REV`.

When an investigator inspects Order#42's history:

1. Service checks permission to view tenant-22 audits.
2. `AuditReader` retrieves revisions of Order#42.
3. Service extracts `ApplicationRevisionEntity` and `RevisionType`.
4. Returns a DTO with timestamp, `actorId`, `reasonCode`, `requestId`, and change summary.
5. UI can link to trace/logs by `requestId` if retention policy still allows.

The audit record answers **who/where/when** at the revision level; snapshots tell **what state changed**. That is the combination custom revision entities deliver.

## 37. Conclusion

**Hibernate Envers's custom revision entity** is a structured way to attach actor and request/business context onto entity change history. Core components include:

- `@Audited` on entities requiring history.
- `@RevisionEntity` on a custom revision entity.
- `DefaultRevisionEntity` or custom `@RevisionNumber`/`@RevisionTimestamp` mappings.
- `RevisionListener.newRevision(...)` to populate metadata when Envers creates a revision.
- `AuditReader`/`AuditEntity.revisionProperty(...)` to search and display history.

Most important principles:

1. **A revision is transaction/audited-revision metadata**, not an HTTP request and not an individual row change.
2. **Store stable actor IDs and trusted context**, never taking actor/tenant directly from untrusted request fields.
3. **Context must survive through flush/commit**; with Spring proxy transactions, wrap the scope outside the transactional service call and clean up via try-finally.
4. **ThreadLocal does not propagate across async/thread pools**; scheduled jobs and message handlers must establish their own context.
5. **Do not confuse Envers with an application/security event log**: bulk DML, native/external SQL, and failed attempts are not automatically fully audited.
6. **Maintain schema compatibility**: add fields via migrations with backfill/nullability policies; do not drop or rename revision tables holding existing history carelessly.
7. **Protect audit data**: enforce authorization/tenant scoping, retention, PII rules, and never claim Envers is tamper-proof by default.
8. **Test realistically**: one transaction with multiple entities, multiple transactions in one request, rollback, no-op, async context, external writes, and concurrency.

When properly implemented, custom revision entities link Envers snapshots with user/request traces for faster change investigation, while preserving clear boundaries between **ORM-recorded state history** and **business or security event logs**.

### References

- [Hibernate ORM Envers User Guide — Audit and Revision entities](https://docs.hibernate.org/orm/6.6/userguide/html_single/#envers) — `@Audited`, revision entities, listeners, audit strategies, and queries.
- [Hibernate Envers Reference Documentation](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#envers) — audit model, revision metadata, and configuration.
- [Hibernate ORM Javadocs — DefaultRevisionEntity](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/envers/DefaultRevisionEntity.html) — built-in revision number/timestamp mapping.
- [Hibernate ORM Javadocs — RevisionEntity](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/envers/RevisionEntity.html) — declaring custom revision entities and listeners.
- [Hibernate ORM Javadocs — RevisionListener](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/envers/RevisionListener.html) — `newRevision(Object)` callback.
- [Hibernate ORM Javadocs — AuditReader](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/envers/AuditReader.html) — finding revisions, snapshots, and custom revision metadata.
- [Hibernate ORM Javadocs — AuditEntity](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/envers/query/AuditEntity.html) — querying by revision number/property and entity identity.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — `@Transactional`, proxy interception, and transaction boundaries.
- [Spring Security — Authentication and SecurityContextHolder](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html) — principal, thread-local security context, and authentication semantics.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — entity lifecycle, persistence context, flush, and transactions.

When applying to a specific codebase, check the **exact matching Hibernate Envers/Core versions**, Spring transaction infrastructure, existing schema, DBMS, and how the application handles requests/async execution. Revision metadata is only valuable when context sources are trustworthy, scopes are right, and every change within audit scope is clearly accounted for.
