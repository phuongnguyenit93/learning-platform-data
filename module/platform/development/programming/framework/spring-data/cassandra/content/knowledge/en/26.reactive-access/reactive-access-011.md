# Preserving Auditing Context and Request Tracking IDs

When building APIs with **Spring WebFlux + Spring Data Cassandra**, developers often need to know: **who** created or modified an entity, **when** the change happened, and **which HTTP request** led to the corresponding Cassandra queries. In the synchronous servlet model, many projects relied on `ThreadLocal` or `MDC` to carry user identity and request IDs. In the **reactive** model, a single execution flow can hop across multiple threads and share an event loop. Storing context solely in thread-bound variables easily loses data or, worse, mixes context between two concurrent requests.

**Project Reactor** provides a **`Context`** attached to the *subscriber* of a reactive chain. **Spring Security** places the security context inside the Reactor context so APIs like `ReactiveSecurityContextHolder` can access it. **Spring Data Cassandra** supports auditing on reactive mapping operations via `ReactiveAuditorAware` and annotations like `@CreatedBy` and `@LastModifiedBy`. Meanwhile, **request ID / correlation ID** supports log correlation, tracing, and cross-service calls; it is not automatically an auditing field and does not automatically populate SLF4J MDC.

This lesson belongs to the **Reactive Access** chapter of the **SPRING_DATA_CASSANDRA** module. We connect these concepts into a testable path from WebFlux to `ReactiveCassandraRepository`, `ReactiveCassandraTemplate`, and the Cassandra Java Driver; identify places where context is lost via careless `subscribe()`, `CompletableFuture`, `@Async`, or raw CQL; and design leak-free logging and tracing.

> **Core principle:** In Reactive Spring, request context must flow via **Reactor Context** or be passed as explicit parameters; never assume a fixed thread. **Auditor** reads identity from an authenticated source; **request ID** is for tracing; **operation/idempotency ID** identifies a business operation across retries. These three values serve distinct roles.

## 1. Learning objectives and scope

After this lesson, you will be able to:

1. Distinguish `Reactor Context` from Java `ThreadLocal`, SLF4J MDC, and Spring Security context.
2. Generate/inject a request ID into the WebFlux pipeline via `WebFilter` and read it in services via `Mono.deferContextual`.
3. Configure **reactive auditing** with `ReactiveAuditorAware`, `@CreatedBy`, `@CreatedDate`, `@LastModifiedBy`, and `@LastModifiedDate`.
4. Identify where Spring Data Cassandra auditing runs and where raw CQL or bulk updates bypass entity callbacks.
5. Integrate `ReactiveCassandraRepository`, `ReactiveCassandraTemplate`, and the Java Driver without dropping context.
6. Log with correlation IDs without leaving stale MDC values on reused threads.
7. Propagate context across reactive operators, outbound HTTP calls, retries, and background jobs.
8. Distinguish tracing IDs from idempotency keys while preventing spoofed identity headers.
9. Write tests proving two concurrent requests never mix auditors or request IDs.
10. Handle subscription cancellations, timeouts, and writes with indeterminate outcomes.

Examples assume **Spring Framework 6 / Spring Boot 3, Spring Data Cassandra reactive, Project Reactor, and Java 17+** in a compatible setup. **Exact APIs and configuration depend on your project version**; verify against your actual dependencies before deploying to production. This lesson covers reactive Cassandra access only and does not imply Cassandra provides multi-partition SQL transactions.

## 2. Which layers does a request traverse?

Suppose an authenticated user calls:

```http
PATCH /api/orders/22222222-2222-2222-2222-222222222222
Authorization: Bearer <access-token>
Content-Type: application/json

{"status":"PAID"}
```

The application needs to:

- Determine **tenant** and actor from a verified authentication/authorization context.
- Write the order's `status` to Cassandra.
- Populate `updated_by` and `updated_at` via auditing when going through an eligible entity-mapping operation.
- Record `last_request_id` if business logic tracks the triggering HTTP request.
- Include `request_id` in logs across layers to trace the entire execution.
- Return the same request ID in a response header or observability metadata without leaking secrets.

```mermaid
flowchart TD
    A["HTTP request / WebFlux"]
    B["Spring Security authenticates"]
    C["WebFilter adds request ID to Reactor Context"]
    D["Controller returns Mono/Flux"]
    E["Service reads Context on subscribe"]
    F["ReactiveAuditorAware reads trusted actor"]
    G["ReactiveCassandraRepository / Template"]
    H["Mapping + auditing callbacks where applicable"]
    I["Java Driver / Cassandra replicas"]
    J["Logs / traces correlated by request ID"]
    A --> B --> C --> D --> E --> G --> H --> I
    E --> F --> H
    E -.-> J
    G -.-> J
```

This diagram shows **logical flow**. Actual execution order of `WebFilter` and the security filter chain must be verified against application configuration; never rely solely on class order to assume every request always has a principal.

## 3. Why is ThreadLocal no longer the default answer?

A thread in a WebFlux app can interleave work from many requests. A single pipeline can also hop threads across `publishOn`, `subscribeOn`, non-blocking I/O, or async bridges.

```text
Thread reactor-http-nio-2:
    T0 handles a signal for request A
    T1 handles a signal for request B
    T2 handles the next signal for request A

One request can execute on:
    reactor-http-nio-2
    parallel-3
    reactor-http-nio-1
```

If code does:

```java
// Pattern to avoid in reactive request context:
static final ThreadLocal<String> REQUEST_ID =
    new ThreadLocal<>();

REQUEST_ID.set(requestId);

// Across async boundaries:
String id = REQUEST_ID.get(); // May be null or belong to another request.
```

there is no guarantee that `get()` runs on the same thread as `set()`.

**Even worse than missing logs:** an un-cleared `ThreadLocal` or MDC on a pooled thread can cause request B to see request A's ID or actor. In multi-tenant systems, that becomes a security issue.

### How is Reactor Context different?

`Reactor Context` is bound to the **subscriber**, not to a thread. Context holds immutable structured metadata shared along the pipeline, which operators read at subscription/signal time.

Two common APIs:

- `contextWrite(...)`: enriches/transforms context for **upstream** in the chain from that operator's position.
- `Mono.deferContextual(contextView -> ...)` or `Flux.deferContextual(...)`: defers reading context until **subscribe time**, instead of reading a thread-local at assembly time.

In practice, `Context` flows "from downstream to upstream" during subscription. Placing `contextWrite` in the wrong spot means downstream operators expecting it will miss the value.

## 4. Reactor Context, Security Context, MDC, and traces are not identical

| Concept | Bound to | Purpose | What not to assume |
| --- | --- | --- | --- |
| **Reactor Context** | Subscriber / reactive chain | Propagates implicit metadata across reactive operators | Automatically populates every `ThreadLocal` or `CompletableFuture` callback |
| **Reactive Security Context** | Typically integrated with Reactor Context | Accesses framework-populated `Authentication` | Same as thread-local `SecurityContextHolder` |
| **SLF4J MDC** | Typically `ThreadLocal` | Attaches key/value pairs to synchronous logs on current thread | Automatically survives `publishOn` / I/O |
| **Trace ID / span ID** | Tracing instrumentation / span context | Traces distributed multi-service flows | Serves as a business identity or access grant |
| **Request / correlation ID** | An HTTP request or defined business flow | Correlates logs, support, and debugging | Prevents duplicate retries automatically |
| **Idempotency / operation ID** | A retryable business operation | Marks an operation for dedup/reconciliation | Always equals request ID or trace ID |

Example payment operation:

```text
auditor     = "account:9f2c..."       (authenticated actor)
requestId   = "req-9b3d..."           (per HTTP request)
traceId     = "d5cc..."               (cross-service trace ID)
operationId = "payment-op-8421"       (kept fixed across retries)
```

If a client resends the operation in a **new request**, the request ID and sometimes trace ID change, yet **`operationId` must stay identical** to recognize the same payment. Never use request ID as a key to prevent double charging.

## 5. Designing a Cassandra table with audit columns

An order lookup table scoped by ID and tenant:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.orders_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    total_amount decimal,
    created_by text,
    created_at timestamp,
    updated_by text,
    updated_at timestamp,
    last_request_id text,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Here:

- `(tenant_id, order_id)` is the **composite partition key**. ID lookups must supply both components.
- `created_by` and `updated_by` capture the **change actor** per auditing policy.
- `created_at` and `updated_at` are **application/auditing timestamps**, not a global commit timestamp across all replicas.
- `last_request_id` records the request behind the most recent write, **not a full history**. Each new write overwrites the previous value.
- Audit columns are **regular columns**. Their names do not create secondary indexes, uniqueness constraints, or transactions.
- **Never store access tokens** or raw request headers in tables "for easier tracing."

### Last request ID is not an immutable audit log

An order can change many times. Storing only `last_request_id` shows the latest surviving request ID, not every historical change. For a complete audit trail, design a dedicated audit event ledger table with proper keys, retention, and sensitive-data handling.

Example history read model:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.order_audit_events_by_order (
    tenant_id uuid,
    order_id uuid,
    event_time timestamp,
    event_id uuid,
    actor_id text,
    request_id text,
    operation_id text,
    action text,
    PRIMARY KEY ((tenant_id, order_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

This table is a **separate read model** and is not automatically kept in sync when `orders_by_id` changes. Writing multiple tables requires workflows, idempotency, and reconciliation; never treat reactive auditing annotations as a "history transaction" they do not provide.

## 6. Spring Data Cassandra entity with auditing fields

With entity mapping, you can use Spring Data Commons annotations:

```java
import java.math.BigDecimal;
import java.time.Instant;

import org.springframework.data.annotation.CreatedBy;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedBy;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderDocument {

    @PrimaryKey
    private OrderKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    @CreatedBy
    @Column("created_by")
    private String createdBy;

    @CreatedDate
    @Column("created_at")
    private Instant createdAt;

    @LastModifiedBy
    @Column("updated_by")
    private String updatedBy;

    @LastModifiedDate
    @Column("updated_at")
    private Instant updatedAt;

    @Column("last_request_id")
    private String lastRequestId;

    // Constructors, getters, and controlled update methods.
}
```

`OrderKey` is a `@PrimaryKeyClass` holding `tenantId` and `orderId` annotated with `@PrimaryKeyColumn(type = PARTITIONED)` matching the schema. The example focuses on **audit fields** and omits repeating the full key class.

### What do these annotations do?

| Annotation | Meaning | Notes |
| --- | --- | --- |
| `@CreatedBy` | Actor of entity creation via auditing callback | Requires `ReactiveAuditorAware` returning an appropriate actor |
| `@CreatedDate` | Timestamp when entity was audited as new | Not Cassandra's internal commit time |
| `@LastModifiedBy` | Actor of modification via auditing | Depends on mapping operation and newness |
| `@LastModifiedDate` | Modification timestamp | Can change even when an operation retries |
| `@Column` | Maps Java field name to CQL column | Does not auto-create columns/indexes or run migrations |

### Entity "newness" is a critical decision

Spring Data decides whether an entity is new or existing based on the version's new-entity detection strategy—such as `@Id`/`@PrimaryKey`, `@Version` where supported, or `Persistable`. With **application-assigned primary keys**, never assume `@CreatedBy`/`@CreatedDate` automatically trigger on the first `save(...)` across every version and configuration.

Therefore, **integration tests** must verify that initial creation populates `created_by/created_at` and subsequent updates modify only `updated_by/updated_at` per policy. If implementing `Persistable`, manage `isNew()` and its lifecycle flag carefully so a loaded entity is never mistakenly treated as "new" after reading it back.

**Never accept `createdBy` or `updatedBy` from a JSON request body straight into an entity.** Those values must come from a trusted security/auditing context.

## 7. Enabling reactive auditing

In Spring Data Cassandra versions supporting reactive auditing, typical configuration uses `@EnableReactiveCassandraAuditing` and a `ReactiveAuditorAware<T>` bean.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.config.EnableReactiveCassandraAuditing;

@Configuration
@EnableReactiveCassandraAuditing(
    auditorAwareRef = "reactiveAuditorAware"
)
public class ReactiveCassandraAuditConfiguration {
}
```

Declare the annotation in the application context configuring the corresponding reactive Cassandra repositories/operations. **Merely adding `@CreatedBy` to a class without enabling auditing is not enough**.

### Distinguishing sync and reactive auditing

| Case | Corresponding API path |
| --- | --- |
| Synchronous Cassandra | `@EnableCassandraAuditing` and `AuditorAware<T>` where supported |
| Reactive Cassandra | `@EnableReactiveCassandraAuditing` and `ReactiveAuditorAware<T>` where supported |
| Raw `CqlSession.execute(...)` | Bypasses entity auditing callbacks |
| Repository `@Query` direct CQL update | Verify callbacks; do not assume entity auditing runs |
| Custom event/ledger service | Must supply actor/request ID explicitly per contract |

Configuration details can vary across Spring Data Cassandra versions. Never register duplicate auditor beans leaving it ambiguous which callback runs.

## 8. Obtaining the actor with ReactiveAuditorAware

Usually the trusted actor lives in **Spring Security**'s authentication context. In reactive WebFlux, use `ReactiveSecurityContextHolder` instead of attempting to read `SecurityContextHolder.getContext()` from arbitrary threads.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.domain.ReactiveAuditorAware;
import org.springframework.security.authentication.AnonymousAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

@Configuration
public class AuditActorConfiguration {

    @Bean("reactiveAuditorAware")
    ReactiveAuditorAware<String> reactiveAuditorAware() {
        return () -> ReactiveSecurityContextHolder
            .getContext()
            .map(securityContext ->
                securityContext.getAuthentication()
            )
            .filter(auth -> auth != null
                && auth.isAuthenticated()
                && !(auth instanceof AnonymousAuthenticationToken))
            .map(Authentication::getName);
    }
}
```

In this code:

1. `ReactiveAuditorAware<String>` returns a publisher supplying the actor whenever Spring Data runs auditing.
2. `ReactiveSecurityContextHolder.getContext()` reads the security context from the **subscription chain**, not a thread-local.
3. `Authentication.getName()` returns the actor identifier per Spring Security configuration. In production, prefer a **stable internal user ID** from claims/identity services rather than mutable display names.
4. Anonymous/unauthenticated callers must not be accepted as valid actors for authenticated operations.
5. If no authentication context exists, the publisher completes **empty**. Policy must decide whether to reject the operation or apply a system actor—never silently spoof a user.

### Never treat auditor as an authorization mechanism

`ReactiveAuditorAware` populates metadata. It **does not check** whether the caller is permitted to modify `tenant_id/order_id`. Services and Spring Security must enforce authorization beforehand, and never let clients override the actor via an untrusted `X-User` header.

### Principals can contain sensitive data

Avoid writing emails, tokens, session IDs, or full names into `created_by` by default. Use a stable internal identifier with appropriate access controls and retention. If a principal holds sensitive claims, never serialize the whole `Authentication` object into audit tables.

## 9. Audit actors for scheduled jobs and message consumers

Scheduled jobs, retry workers, and message consumers **lack an HTTP authentication context** like a WebFlux request. If `ReactiveAuditorAware` only inspects `ReactiveSecurityContextHolder`, those jobs will have no actor.

A controlled extension uses a **dedicated Reactor Context key for system actors**, set exclusively by trusted internal code.

```java
public final class AuditContextKeys {

    public static final String REQUEST_ID = "app.requestId";
    public static final String SYSTEM_ACTOR = "app.systemActor";

    private AuditContextKeys() {}
}
```

Auditor bean combining system actors and user authentication:

```java
@Bean("reactiveAuditorAware")
ReactiveAuditorAware<String> reactiveAuditorAware() {
    return () -> Mono.deferContextual(context -> {
        if (context.hasKey(AuditContextKeys.SYSTEM_ACTOR)) {
            return Mono.just(
                context.<String>get(AuditContextKeys.SYSTEM_ACTOR)
            );
        }

        return ReactiveSecurityContextHolder.getContext()
            .map(sc -> sc.getAuthentication())
            .filter(a -> a != null
                && a.isAuthenticated()
                && !(a instanceof AnonymousAuthenticationToken))
            .map(Authentication::getName);
    });
}
```

This snippet is an **alternative** to the bean in Section 8, **not a second bean with the same name in the same application**. Pick one implementation aligned with your security policy.

An internal job can set:

```java
Mono<Void> job = updateDailyAggregate()
    .contextWrite(ctx -> ctx
        .put(AuditContextKeys.SYSTEM_ACTOR, "system:nightly-aggregator")
        .put(AuditContextKeys.REQUEST_ID, "job:nightly-2026-11-25")
    );
```

Here `updateDailyAggregate()` is an illustrative business method returning `Mono<Void>`. **Never populate `SYSTEM_ACTOR` from request headers, JSON bodies, or client-controlled queue messages.** If a system actor can override principals, restrict it strictly to internal execution paths.

### When a job lacks an auditing actor

Define a clear policy:

- **Reject** operations requiring an actor if neither an authenticated user nor a trusted system actor is present.
- Or assign a pre-configured **service account** strictly on trusted paths.
- Never default to `unknown` and bypass checks.
- If an async event originated from an earlier user action, define how the verified original actor is persisted in the event and propagated by projectors.

## 10. Generating correlation IDs in a WebFlux WebFilter

A filter can generate an internal ID per HTTP request and attach it to Reactor Context. Here we use `UUID` to illustrate an application-scoped unique ID:

```java
import java.util.UUID;

import org.springframework.http.HttpHeaders;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

@Component
public final class RequestIdFilter implements WebFilter {

    public static final String REACTOR_KEY = "app.requestId";
    public static final String RESPONSE_HEADER = "X-Request-Id";

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange,
            WebFilterChain chain) {

        String requestId = "req-" + UUID.randomUUID();

        exchange.getResponse()
            .getHeaders()
            .set(RESPONSE_HEADER, requestId);

        return chain.filter(exchange)
            .contextWrite(context ->
                context.put(REACTOR_KEY, requestId)
            );
    }
}
```

This is a **simple way to generate internal correlation IDs**. It intentionally **does not trust client-supplied `X-Request-Id` headers**; an app can record a sanitized external request ID separately, but never treat arbitrary client headers as authoritative log context or identity proof.

### Why use contextWrite here?

`chain.filter(exchange)` returns a `Mono<Void>` representing downstream processing. `contextWrite` attaches the value so publishers in the chain can read it from Reactor Context upon subscription.

Verify **filter ordering and scope** if security contexts or tracing instrumentation are added at other layers. A filter running does not mean the user has been authenticated yet; that is a separate step.

### Need request IDs even when early filters fail?

If an error happens before this filter runs or response headers were already committed elsewhere, the header might not be set as expected. In production, design filter ordering, global exception handling, and logging strategies to cover early failures as well. Never treat a single filter as a replacement for gateway/tracing observability.

## 11. Reading the request ID at the right time in services

Use `Mono.deferContextual`; never read from `ThreadLocal` or capture the ID once during bean wiring.

```java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public final class OrderTraceService {

    private final ReactiveOrderRepository repository;

    public OrderTraceService(ReactiveOrderRepository repository) {
        this.repository = repository;
    }

    public Mono<OrderDocument> saveWithRequestId(
            OrderDocument draft) {

        return Mono.deferContextual(context -> {
            String requestId = context.getOrDefault(
                AuditContextKeys.REQUEST_ID, "untracked"
            );

            OrderDocument prepared =
                draft.withLastRequestId(requestId);

            return repository.save(prepared);
        });
    }
}
```

`ReactiveOrderRepository`, `OrderDocument.withLastRequestId(...)`, and entity constructors must be implemented per project; the snippet focuses on **Context mechanics**. For immutable entities, `withLastRequestId` returns a new instance; for mutable entities, never share the same instance across concurrent requests.

**Auditing metadata and request IDs are handled differently**:

- `ReactiveAuditorAware` populates `created_by/updated_by` from a trusted actor when auditing callbacks run.
- The service populates `last_request_id` explicitly because **`@CreatedBy` is not meant to hold correlation IDs**.
- Never let a request body supply or overwrite `last_request_id` if policy mandates an internal request ID.

### Read context at subscription time

`Mono.deferContextual` defers reading the context. If you construct a `Mono` from a `requestId` variable pulled earlier from a thread-local and only attach `contextWrite` at the controller, the pipeline will still carry the wrong ID. Context must be read **inside** the subscribed publisher.

## 12. Reactive Repository and CassandraTemplate

A reactive repository:

```java
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface ReactiveOrderRepository
        extends ReactiveCassandraRepository<OrderDocument, OrderKey> {
}
```

Controllers/services return the publisher rather than calling `subscribe()` manually:

```java
public Mono<OrderDocument> updateOrder(
        OrderKey key, String newStatus) {

    return repository.findById(key)
        .switchIfEmpty(
            Mono.error(new IllegalArgumentException(
                "Order not found"
            ))
        )
        .flatMap(current ->
            saveWithRequestId(current.withStatus(newStatus))
        );
}
```

This snippet illustrates composition only. **Standard read-modify-save is not compare-and-set**; if two writers compete, Cassandra conflict resolution still applies. If business rules require "transition PENDING to PAID only while still PENDING," use **LWT/conditional updates** and an appropriate workflow; auditing does not create transactions.

With reactive template:

```java
import org.springframework.data.cassandra.core.ReactiveCassandraOperations;
import reactor.core.publisher.Mono;

public final class OrderTemplateService {

    private final ReactiveCassandraOperations operations;

    public OrderTemplateService(
            ReactiveCassandraOperations operations) {
        this.operations = operations;
    }

    public Mono<OrderDocument> read(OrderKey key) {
        return operations.selectOneById(key, OrderDocument.class);
    }
}
```

`ReactiveCassandraOperations`/`ReactiveCassandraTemplate` supports entity mapping and reactive operations. However, **not every method across every version fires identical auditing callbacks**. Distinguish object-mapped `save/insert/update` from raw CQL/statements, and verify exact behavior in integration tests.

### Reactor Context is not automatically persisted as a CQL column

Cassandra **does not automatically save** `requestId` or principals merely because Reactor Context contains them. An auditing callback, mapper, or service must explicitly bind the columns. Likewise, Spring Security does not automatically inject `tenant_id` into `WHERE` clauses: that belongs to application authorization and query design.

## 13. When do auditing callbacks run?

**Auditing annotations** are handled by Spring Data along **entity-mapped persistence paths where callbacks fire**. Other paths go straight to Cassandra and **skip entity auditing lifecycles**.

| Write path | Assume auditing runs automatically? | How to ensure coverage |
| --- | --- | --- |
| `ReactiveCassandraRepository.save(entity)` | Possible when reactive auditing is enabled and callbacks apply | Integration-test created/modified fields |
| `ReactiveCassandraTemplate.insert/update(entity)` | Depends on operation and version; usually mapped | Verify callbacks and generated CQL |
| Repository `@Query` direct `UPDATE` | **Not by default** | Bind audit columns explicitly or use custom write path |
| Raw `CqlSession.execute(stmt)` | **No** | Extract actor/context and bind CQL explicitly |
| Driver `executeAsync(stmt)` | **No** | Same as raw CQL, while managing async boundaries |
| Multi-statement CQL `BATCH` | **Does not auto-run per-entity auditing callbacks** | Set audit fields per statement |
| Writes from another service/CLI | Independent of Spring callbacks | Standardize audit contracts across all writers |

### Example: raw CQL bypassing @LastModifiedBy

```sql
UPDATE commerce_ks.orders_by_id
SET status = 'PAID'
WHERE tenant_id = ?
  AND order_id = ?;
```

Cassandra sees only the columns in the statement. It **has no awareness** of Java's `@LastModifiedBy` annotation and never auto-fills `updated_by` or `updated_at`.

If a service switches to raw CQL to optimize a hot path, it must **maintain audit columns deliberately** or accept a documented limitation. Example:

```sql
UPDATE commerce_ks.orders_by_id
SET status = ?,
    updated_by = ?,
    updated_at = ?,
    last_request_id = ?
WHERE tenant_id = ? AND order_id = ?;
```

Actor and request ID must come from a **trusted application context**, never bound from arbitrary HTTP body fields. The timestamp comes from the application under a consistent clock policy and is not equivalent to Cassandra's cell write timestamp.

## 14. Differences between audit timestamps and Cassandra timestamps

`@CreatedDate` and `@LastModifiedDate` typically record **application/auditing time** when the operation was processed. Cassandra also maintains **cell write timestamps** (microseconds via CQL `WRITETIME(column)` where supported) to resolve competing mutations.

These two values are not necessarily equal:

- Audit dates may come from the service's clock.
- CQL write timestamps may be assigned by the driver/coordinator or provided explicitly.
- Timeouts can lead to retries, producing a newer audit timestamp on retry.
- Clock skew can cause `updated_at` order to diverge from the order Cassandra picked during LWW conflict resolution.
- One entity can contain cells updated at different timestamps.

**Never use `updated_at` as an automatic optimistic lock.** To guard state transitions conditionally, use LWT/CAS and Cassandra's update rules.

### CreatedBy is not "whoever first called the endpoint"

Accuracy of `created_by` depends on entity newness detection, auditing callbacks, the initial write, and writes from other services. If a row already existed yet the app mistakes the entity as new and saves it, audit fields can be overwritten unintentionally. For **immutable history**, build a dedicated audit event/ledger table with explicit rules and tests.

## 15. Request ID is not user identity, tenant key, or a secret

A useful request ID must:

- Be sufficiently unique within the observability window.
- Contain no email, phone number, customer name, access token, or PII.
- Never be treated as proof an actor is authenticated.
- Optionally appear in response headers per policy, without acting as a secret.
- Be bounded in format and length if accepted from external callers.
- Never serve as the sole **partition key** for primary domain data just to speed up log lookups.
- Never serve as an **idempotency key** for operations spanning retries across requests.

A system may use an OpenTelemetry/Micrometer Tracing **trace ID** across services, alongside an internal request ID if needed. Avoid creating two redundant IDs with identical roles; standardize naming and propagation policies to keep logs clean.


## 16. Including request ID in logs without leaking MDC

**SLF4J MDC** normally relies on `ThreadLocal`. With WebFlux, never set MDC once at request start expecting it to survive every `publishOn` or I/O hop automatically.

A simple, controlled pattern for a log statement reads the ID from Reactor Context and **scopes MDC strictly around the log call**:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import reactor.core.publisher.Mono;

public final class OrderLoggingService {

    private static final Logger log =
        LoggerFactory.getLogger(OrderLoggingService.class);

    private final ReactiveOrderRepository repository;

    public OrderLoggingService(
            ReactiveOrderRepository repository) {
        this.repository = repository;
    }

    public Mono<OrderDocument> load(OrderKey key) {
        return Mono.deferContextual(ctx -> {
            String requestId = ctx.getOrDefault(
                AuditContextKeys.REQUEST_ID, "untracked"
            );

            return repository.findById(key)
                .doOnNext(order -> {
                    try (MDC.MDCCloseable ignored =
                        MDC.putCloseable("request_id", requestId)) {

                        log.info("Order loaded");
                    }
                });
        });
    }
}
```

**Why is this safer than `MDC.put(...)` at the top of a controller?**

- Reactor Context is read at subscription time.
- `requestId` is placed into a tight scope solely for that log statement.
- `MDCCloseable` clears the entry upon exit, even if logging throws.
- No stale MDC leaks onto a thread serving the next request.

However, this example only covers **log calls inside that callback**. It does not automatically sync MDC across all framework or driver logs.

### Logging inside doOnEach

Another approach uses `doOnEach(signal -> ...)` and `signal.getContextView()` to read context on each signal:

```java
return repository.findById(key)
    .doOnEach(signal -> {
        if (!signal.isOnNext() && !signal.isOnError()) {
            return;
        }

        String requestId = signal.getContextView()
            .getOrDefault(
                AuditContextKeys.REQUEST_ID, "untracked"
            );

        try (MDC.MDCCloseable ignored =
            MDC.putCloseable("request_id", requestId)) {

            if (signal.isOnError()) {
                log.warn("Order read failed", signal.getThrowable());
            } else {
                log.info("Order read completed");
            }
        }
    });
```

This is a **code fragment inside a class with logger and repository**, not a standalone Java file.

In Reactor/Micrometer versions featuring **context-propagation integration**, you can configure a bridge between Reactor Context and MDC/ThreadLocal per the official documentation. That requires explicit setup, testing, and cleanup verification—never assume auto-propagation is enabled out of the box in every Spring Boot version.

### Common MDC mistakes

- Calling `MDC.put("request_id", id)` in a `WebFilter` without `remove` in `finally`.
- Storing actor/tenant in MDC and trusting it as an **authorization** source.
- Reading `MDC.get(...)` to populate `created_by` inside a reactive callback.
- Setting MDC on one thread and expecting a `CompletableFuture` callback to see it.
- Stuffing access tokens, full principal claims, IPs, or PII into MDC unchecked.

**MDC is for logging, never an authoritative data source for auditing or access control.**

## 17. Correlation ID vs. distributed tracing

In microservices, an HTTP request can flow through a gateway, order service, payment service, and Cassandra. **Distributed tracing** uses a **trace ID** to group spans and **span IDs** to distinguish steps.

Example:

```text
traceId = 8c79...     (entire journey)
  spanId = 001...     (gateway)
  spanId = 002...     (order service)
  spanId = 003...     (outbound HTTP)
  spanId = 004...     (database operation, if instrumented)

requestId = req-ab3...
operationId = payment-384...
```

When using **Micrometer Tracing / OpenTelemetry** with propagation configured, you may not need a separate custom correlation ID if the trace ID covers your needs. If an application-level ID is still required, keep their relationship clear and never let clients arbitrarily overwrite `traceparent`.

### Trace context is not automatically Reactor Context

Instrumentation can store/propagate trace context through Reactor integration hooks. Still, never assume:

```java
MDC.get("traceId")
```

always returns the right value in every reactive operator without verifying bridge configuration. Test on your exact Micrometer/OTel/Reactor versions.

### Cassandra CQL tracing is a different tool

The Java Driver and Cassandra support database-level CQL tracing, yet **CQL tracing is not application distributed tracing** and carries notable overhead. Never turn on detailed CQL tracing for every production request just to track a request ID.

Solid observability combines:

- Trace/span instrumentation on HTTP and database operations.
- Logs carrying request/trace IDs per policy.
- Aggregated metrics by operation, table, latency, and error type.
- Explicit application-recorded audit metadata.
- Operation IDs for business retry reconciliation.

**Never attach request IDs or trace IDs as unbounded-cardinality metric tags** like `request_id=req-...` per request. Histograms and counters should use low-cardinality dimensions such as operation, status, error category, and normalized route.

## 18. Propagating correlation IDs to WebClient

When the order service calls a downstream HTTP service, Reactor Context **does not automatically become an HTTP header** just because `WebClient` runs in the same pipeline. You must configure propagation.

Example `ExchangeFilterFunction` reading the ID from Reactor Context and setting an outbound header:

```java
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class CorrelatedWebClient {

    public static WebClient create(String baseUrl) {
        ExchangeFilterFunction propagateRequestId =
            (request, next) -> Mono.deferContextual(ctx -> {

                if (!ctx.hasKey(AuditContextKeys.REQUEST_ID)) {
                    return next.exchange(request);
                }

                String requestId = ctx.get(
                    AuditContextKeys.REQUEST_ID
                );

                ClientRequest correlated =
                    ClientRequest.from(request)
                        .headers(headers ->
                            headers.set("X-Request-Id", requestId)
                        )
                        .build();

                return next.exchange(correlated);
            });

        return WebClient.builder()
            .baseUrl(baseUrl)
            .filter(propagateRequestId)
            .build();
    }
}
```

Here:

- Outbound calls attach the **internally generated/validated ID**, not blindly forwarding untrusted headers.
- `Mono.deferContextual` reads the ID when the request is subscribed.
- If no request ID exists, the filter never invents an actor or spoofs identity.
- Outbound authentication/authorization uses dedicated mechanisms (service credentials, token exchange, mTLS, etc.), never `X-Request-Id`.

If OpenTelemetry propagation is enabled, let instrumentation manage standard tracing headers (e.g., `traceparent`) rather than manually forging trace contexts out of sync with active spans.

### Should downstream trust X-Request-Id?

Never treat it as a security credential. An upstream caller may send malformed or colliding IDs. Downstream services should define whether to retain sanitized external correlation IDs or generate internal ones, enforcing length/character limits against log injection.

## 19. Carrying request IDs across messages and background consumers

When an HTTP request publishes a message to a queue, the consumer's subscriber **is no longer the HTTP request's Reactor subscriber**. Original context does not cross queue boundaries automatically.

To preserve traceability, include **validated metadata** in the message envelope:

```json
{
  "eventId": "order-event-2849",
  "operationId": "pay-op-8102",
  "correlationId": "req-7ef4...",
  "tenantId": "11111111-1111-1111-1111-111111111111",
  "eventType": "ORDER_PAID"
}
```

This is an envelope example, **not a mandatory Kafka/RabbitMQ format**.

Consumers must:

1. Verify message source, schema, and access permissions.
2. Distinguish the **authenticated originating actor** from the system actor executing projections.
3. Populate a fresh Reactor Context for the consumer pipeline, or pass metadata as explicit parameters.
4. Keep `operationId` stable across retries.
5. Include correlation ID in logs/traces per policy.
6. Never treat an unsigned/unverified username inside a payload as a trusted auditor.

Example setting context for a trusted job:

```java
public Mono<Void> handle(OrderPaidMessage message) {
    return applyProjection(message)
        .contextWrite(ctx -> ctx
            .put(AuditContextKeys.REQUEST_ID,
                 message.correlationId())
            .put(AuditContextKeys.SYSTEM_ACTOR,
                 "system:order-projection")
        );
}
```

`OrderPaidMessage` and `applyProjection` are illustrative application types. **Use the message's correlation ID only after validation/sanitization from a trusted message source**. The system actor is a constant chosen by the consumer, never read from client payloads.

### A request differs from an operation

Retrying a message can create multiple attempts, each with its own trace/span. Operation ID identifies the shared business action; correlation ID only links logs. Exactly-once event processing requires durable deduplication/checkpoints, not just preserving the same request ID.

## 20. Context propagation across flatMap, publishOn, and subscribeOn

A major strength of Reactor Context is propagating values across async operators **within the same subscription chain**.

Example:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> chain = Mono.just("start")
    .publishOn(Schedulers.parallel())
    .flatMap(value -> Mono.deferContextual(ctx ->
        Mono.just(
            ctx.getOrDefault(
                AuditContextKeys.REQUEST_ID, "missing"
            )
        )
    ))
    .contextWrite(ctx ->
        ctx.put(AuditContextKeys.REQUEST_ID, "req-123")
    );
```

When subscribed properly, `deferContextual` reads `req-123` even after `publishOn`. That contrasts sharply with `ThreadLocal`.

### Watch contextWrite placement

`contextWrite` makes the updated context visible **upstream** to operators at subscription time.

```java
Mono<String> correct = Mono.deferContextual(ctx ->
        Mono.just(ctx.<String>get("key"))
    )
    .contextWrite(ctx -> ctx.put("key", "value"));
```

Whereas this reads missing unless supplied by another outer context:

```java
Mono<String> incorrect = Mono.deferContextual(ctx ->
        Mono.just(ctx.<String>get("key"))
    )
    .contextWrite(ctx -> ctx.delete("key"));
```

When placing `contextWrite` outside the scope of an operator that needs it—such as when splitting publishers into independent subscriptions—never assume simply having `contextWrite` somewhere in the graph makes the key visible everywhere.

### Context is not a mutable global map

Each `ctx.put(...)` produces a new immutable context instance per the API model rather than mutating a shared static variable. Avoid:

```java
static String currentRequestId;
```

because concurrent requests overwrite each other.

Likewise, never stuff whole HTTP request objects, large payloads, or mutable entities into Reactor Context. Context is for **small metadata needed across layers**.

## 21. Places where context is lost or misunderstood

### Calling subscribe() inside a service

```java
// Wrong subscription ownership:
public Mono<Void> update(OrderDocument draft) {
    repository.save(draft).subscribe();
    return Mono.empty();
}
```

This creates a **second subscription** owned by the service. WebFlux can no longer await or handle errors from `save`, request correlation/security contexts may not propagate as intended, and retries/cancellation break down.

**Better:** return the publisher so the framework or outer pipeline subscribes:

```java
public Mono<OrderDocument> update(OrderDocument draft) {
    return repository.save(draft);
}
```

### Creating CompletableFuture without carrying Reactor Context

```java
Mono<String> work = Mono.deferContextual(ctx -> {
    String requestId = ctx.getOrDefault(
        AuditContextKeys.REQUEST_ID, "missing"
    );

    return Mono.fromFuture(
        CompletableFuture.supplyAsync(() -> {
            // Do not read requestId via MDC/ThreadLocal here.
            return externalCall(requestId);
        })
    );
});
```

`externalCall` is an illustrative method. This snippet **passes `requestId` explicitly** into the callback rather than relying on thread-locals on the executor. For callbacks needing security identity, extract the **authenticated identifier before the boundary** and pass it explicitly under a clear contract instead of trying to rebuild `SecurityContextHolder` on worker threads.

### @Async and thread pools

An `@Async` method running on a separate executor does not automatically inherit Reactor Context as part of Java's contract. When integrating legacy blocking work, use controlled adapters, pass metadata explicitly, or configure and test a context-propagation bridge. Never stash actor/tenant in a thread-local expecting reactive Spring Data to read it.

### subscribeOn differs from publishOn in scope

Both shift execution onto schedulers differently, and neither is a reason to abandon Reactor Context. Still, callbacks outside publishers (future listeners, raw executors, third-party thread pools) lose context without an explicit bridge.

## 22. Avoiding block() in WebFlux request pipelines

An anti-pattern:

```java
// Avoid inside handlers and reactive services:
OrderDocument order = repository.findById(key).block();
return Mono.just(order);
```

`block()` waits synchronously and creates its own subscription, defeating non-blocking execution and causing context issues if misused. On event-loop threads, it can throw or stall throughput.

Replace with composition:

```java
return repository.findById(key)
    .flatMap(order -> repository.save(order.withStatus("PAID")));
```

This keeps one Publisher chain whose cancellation, error propagation, and Reactor Context are managed by WebFlux.

**Note:** preserving context in a reactive pipeline does not mean the write ran when the `Mono` was created. **Publishers are usually cold**; execution happens on subscribe. Multiple subscriptions can replay writes if the publisher re-executes side effects.

## 23. What do retry, repeat, and multiple subscriptions do to auditing?

Suppose:

```java
Mono<OrderDocument> write =
    repository.save(entity);

Mono<OrderDocument> retried =
    write.retry(2);
```

On failure, `retry` **re-subscribes** upstream. What happens to auditing, timestamps, request IDs, and Cassandra mutations depends on callback/persistence lifecycles:

- `@LastModifiedDate` may recompute per attempt or stay bound to entity state depending on implementation.
- The same request ID still travels with the chain if `contextWrite` wraps the subscriptions.
- A Cassandra write timeout **does not prove the mutation did not apply**.
- Retries can re-write the same entity with a newer timestamp.
- If counter increments or external side effects are involved, retries can duplicate them.
- Generating a fresh audit event on every attempt can insert duplicate audit rows unless `event_id` is stable.

### Request ID != operation ID

An internal retry within one WebFlux request retains the same request ID yet can still issue multiple Cassandra mutations. An external HTTP retry gets a new request ID yet represents the same operation ID.

To prevent duplicate mutations or audit events:

1. Define a business-level **operation/idempotency ID**.
2. Key locks, ledgers, or dedup records on that operation ID.
3. Understand LWT/CAS constraints on conditional updates.
4. Treat timeouts as `UNKNOWN` and reconcile state.
5. Never equate logs sharing one request ID with "only one DB write occurred."

### Timeouts and cancellation

If a client cancels or a gateway times out, the publisher receives a cancel signal. Yet the Cassandra mutation **may already have been sent and applied** before cancellation was observed. Therefore:

- Cancellation is not rollback.
- Never delete audit metadata assuming the DB did not write.
- Never auto-retry counters or payments after cancellation.
- For multi-step workflows, use operation IDs and reconciliation to verify outcomes.

## 24. When reactive auditing has no actor: how to handle it?

Common scenarios:

| Scenario | Why actor is missing | How to handle |
| --- | --- | --- |
| Unit test without security context | No principal on subscriber | Use `ReactiveSecurityContextHolder.withAuthentication(...)` in tests |
| Scheduled job | Bypasses WebFlux security filter | Trusted system actor context |
| Kafka consumer | Subscription separate from HTTP request | Actor/service identity from trusted source |
| App calls detached `subscribe()` | Loses outer pipeline context | Return publisher; avoid fire-and-forget |
| Raw Java Driver statement | Bypasses entity callbacks | Bind `updated_by` explicitly |
| Anonymous endpoint | No authenticated user | Explicit `public/anonymous/system` policy |
| Expired/invalid token | Spring Security produces no valid principal | Reject writes per authorization policy |
| Driver/SDK callback on external executor | No Reactor Context bridge | Pass metadata explicitly |
| Writer running a different framework version | Inconsistent callback/auditing setup | Integration tests + cross-service audit contract |

### Never pull auditor from MDC

This anti-pattern invites authorization bugs:

```java
// Do not do this:
String actor = MDC.get("user_id");
```

The value may be missing or belong to a different request if thread-locals leak; MDC also carries no proof of authentication. Actors must come from a **trusted security context** or an explicitly governed internal system identity.

### If the actor is absent, should you write "unknown"?

It depends on business rules. For critical audit tables, **fail closed** when no valid actor can be resolved. For userless maintenance jobs, use a fixed system identity. Never silently turn unauthenticated requests into "system" just to stop auditing callbacks from returning an empty `Mono`.

## 25. Security and tenant isolation when carrying context

A `Context` carrying `tenantId` from a token or authentication only helps if **the data source is verified** and services enforce authorization.

Mistake:

```java
// Never trust a header as proof of tenant:
String tenantId = request.getHeaders()
    .getFirst("X-Tenant-Id");
```

If a client alters that header, they could read another tenant's partition. Derive the tenant from verified claims/identity and validate against the target resource.

### Auditing and authorization need separate controls

1. **Authentication:** Who is calling?
2. **Authorization:** Which tenant/order can this actor touch?
3. **Auditing:** Who made the change, and when?
4. **Correlation:** Which request/trace triggered it?
5. **Idempotency:** Which operation can retry without repeating side effects?

`@CreatedBy` belongs solely to #3. `X-Request-Id` belongs solely to #4. Never substitute one for another.

### Context key collisions and spoofing

Use namespaced key names or typed key objects instead of generic `"user"` or `"id"`. Allow **only trusted code** to set `SYSTEM_ACTOR`; never map raw JSON fields straight into Reactor Context.

Especially when writing helpers accepting external `Context` or `ContextView` instances, never let callers arbitrarily override security contexts. Prefer business APIs with explicit parameters and authorization checks to shrink the error surface.

## 26. Performance, memory, and log volume

`Reactor Context` fits small, largely static metadata. It is not a place to store large object graphs or carry request bodies across long streams.

Points to optimize:

- Store only **short IDs and normalized actors** in Context—never full DTOs or payloads.
- Never log **every row** of a large Cassandra `Flux`. Sample or log per operation/page when needed.
- Never call `MDC.put` excessively on hot paths just for micro-profiling.
- Never attach `requestId` or `traceId` as metric histogram labels; high cardinality overloads telemetry backends.
- Never materialize unbounded `Flux.collectList()` just to log metadata.
- Use proper paging and partition keys; reactive does not fix expensive `ALLOW FILTERING` queries.
- Bound `flatMap` concurrency and in-flight Cassandra requests; never assume downstream backpressure halts all running I/O immediately.
- Cap structured log payload sizes, sanitize user inputs, and avoid logging unnecessary PII.

### Context propagation does not solve every operational issue

Even when request IDs propagate flawlessly, queries can still time out from oversized partitions, tombstones, compaction, failed replicas, or mismatched consistency levels. Correlation IDs aid **investigation**, not throughput or distributed consistency.

## 27. Testing Reactor Context without Cassandra

Start with a simple publisher:

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactorContextTest {

    @Test
    void readsRequestIdFromSubscriberContext() {
        Mono<String> publisher =
            Mono.deferContextual(ctx ->
                Mono.just(
                    ctx.<String>get(AuditContextKeys.REQUEST_ID)
                )
            );

        StepVerifier.create(
            publisher.contextWrite(ctx ->
                ctx.put(AuditContextKeys.REQUEST_ID, "req-test-1")
            )
        )
        .expectNext("req-test-1")
        .verifyComplete();
    }
}
```

This proves `contextWrite` and `deferContextual` work in a subscription chain; it **does not prove** Spring Data Cassandra auditing is enabled or the database stores the metadata.

### Testing auditor from ReactiveSecurityContextHolder

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.test.StepVerifier;

class ReactiveAuditorTest {

    private final ReactiveAuditorAware<String> auditor =
        new AuditActorConfiguration()
            .reactiveAuditorAware();

    @Test
    void auditorUsesAuthenticatedPrincipal() {
        var auth = new UsernamePasswordAuthenticationToken(
            "user-42",
            "ignored",
            List.of()
        );

        StepVerifier.create(
            auditor.getCurrentAuditor()
                .contextWrite(
                    ReactiveSecurityContextHolder
                        .withAuthentication(auth)
                )
        )
        .expectNext("user-42")
        .verifyComplete();
    }
}
```

This requires importing `ReactiveAuditorAware` and having the config class in an accessible package. Authentication in the test uses the authenticated constructor accepting authorities; never use it in place of real production authentication flows.

**Add further tests** for missing principals, anonymous authentication, and trusted system actors to verify fail-closed/fallback behavior.

## 28. Integration tests with reactive Spring Data Cassandra

Because audited fields are populated via mapping callbacks, test against **real Cassandra** or a compatible test cluster. Mocked repositories do not prove the database receives the right metadata.

A scenario:

1. Create the test keyspace with `orders_by_id` matching the schema.
2. Enable reactive auditing and register `ReactiveAuditorAware`.
3. Create a new order via entity mapping with valid tenant/order keys.
4. Call `repository.save(order)` inside a publisher with:
   - Security context for user A.
   - `requestId = req-A`.
5. Read back via `repository.findById(key)`.
6. Verify `created_by`, `created_at` per "new entity" rules, and `last_request_id` if set by the service.
7. Call update on the same key as user B with request ID B.
8. Verify `updated_by` and `updated_at` change per policy without accidentally overwriting `created_by`.
9. Compare against a raw CQL update writing only `status`, confirming audit columns **do not auto-update** when callbacks are bypassed.
10. Run concurrent requests on two distinct keys and verify **actors and request IDs never mix**.

### Testing context isolation under parallel execution

```java
Mono<OrderDocument> writeA =
    service.saveWithRequestId(draftA)
        .contextWrite(ctx ->
            ctx.put(AuditContextKeys.REQUEST_ID, "req-A")
        )
        .contextWrite(
            ReactiveSecurityContextHolder
                .withAuthentication(authA)
        );

Mono<OrderDocument> writeB =
    service.saveWithRequestId(draftB)
        .contextWrite(ctx ->
            ctx.put(AuditContextKeys.REQUEST_ID, "req-B")
        )
        .contextWrite(
            ReactiveSecurityContextHolder
                .withAuthentication(authB)
        );

StepVerifier.create(Mono.zip(writeA, writeB))
    .expectNextMatches(tuple ->
        tuple.getT1().getLastRequestId().equals("req-A")
        && tuple.getT2().getLastRequestId().equals("req-B")
    )
    .verifyComplete();
```

This is a **test fragment**; initialize distinct `draftA/draftB` keys, `authA/authB`, and a real test fixture. Beyond asserting returned objects, **re-read from Cassandra** to confirm audit columns persisted properly.

### Testing entity newness

With Cassandra, primary keys are usually assigned before calling `save`. Write a dedicated test for entities with pre-assigned keys; if Spring Data misclassifies them as "already existing" and skips created audit fields, fix the newness strategy (`Persistable` or matching mapping policy) rather than changing the auditor.

### Testing timeouts and cancellation

- Simulate a timeout after CQL may already have been sent.
- Verify the service does not treat the error as "rolled back."
- Use operation IDs and reconciliation when writes carry important side effects.
- Cancel subscribers and verify cleanup of reactive resources and log context.
- Never mark a Cassandra entity as unwritten merely because the HTTP client disconnected.

## 29. Practice exercises

### Exercise 1 — Why was MDC lost?

A `WebFilter` calls `MDC.put("user", "alice")`. A service calls `publishOn(Schedulers.parallel())` and reads MDC back, getting `null` or a stale value. Why?

<details>
<summary>Suggested answer</summary>

MDC is normally ThreadLocal-backed, whereas a reactive request can execute across multiple threads. Use Reactor Context or a tested context-propagation bridge; scope MDC tightly around logging with guaranteed cleanup. Never use MDC as an auditor or authorization source.

</details>

### Exercise 2 — Correlation ID vs. auditor

An HTTP request carries `X-Request-Id=req-123` and authenticated principal `user-42`. What should go into `@CreatedBy`?

<details>
<summary>Suggested answer</summary>

The verified actor from authentication, such as `user-42` or a stable internal user ID. Request ID is only for tracing; never store it in `created_by`. If an external header is accepted, validate/sanitize it or generate an internal ID.

</details>

### Exercise 3 — Does raw CQL audit automatically?

A service calls `CqlSession.execute(...)` with `UPDATE orders_by_id SET status = ? WHERE ...`. The Java entity has `@LastModifiedBy`. Does the database automatically update `updated_by`?

<details>
<summary>Suggested answer</summary>

No. Raw CQL skips entity auditing callbacks. Explicitly bind `updated_by` and `updated_at`, or use an entity-mapped persistence path with auditing enabled and verified by integration tests.

</details>

### Exercise 4 — Where does contextWrite go?

A service returns `Mono.deferContextual(ctx -> Mono.just(ctx.get("requestId")))`. The controller subscribes/returns the chain but forgets `contextWrite`. What happens?

<details>
<summary>Suggested answer</summary>

If the subscriber context lacks the key, `ctx.get(...)` throws an error. Add `contextWrite` at an appropriate outer point in the chain (e.g., a `WebFilter`), or use `getOrDefault` with an explicit policy. Never assume every path has a request ID if jobs/consumers can also invoke the service.

</details>

### Exercise 5 — Concurrent user A and user B

Two requests run concurrently on the event loop; one puts user A into a `ThreadLocal` and the other puts user B. What serious bugs can happen?

<details>
<summary>Suggested answer</summary>

Context can be lost or swapped, corrupting audit actors, mixing request logs, and risking multi-tenant data exposure. Use `ReactiveSecurityContextHolder` / Reactor Context along with resource-level authorization checks.

</details>

### Exercise 6 — Who is the auditor for a scheduled job?

A nightly job saves entities via a reactive repository with no HTTP authentication. Should you set `created_by = "alice"` from a static field?

<details>
<summary>Suggested answer</summary>

No. Use a trusted system actor like `system:nightly-aggregator` per policy, placed in Context by internal code or passed explicitly. Never use a random user's identity or untrusted header.

</details>

### Exercise 7 — Can request ID prevent duplicates?

An HTTP client retries a payment after a timeout. The new request ID differs from the first, yet both represent the same operation. Is using request ID as an idempotency key safe?

<details>
<summary>Suggested answer</summary>

No. Request IDs change across HTTP retries. You need a business-stable operation/idempotency ID with recording, deduplication, and reconciliation. Correlation IDs only help locate related logs.

</details>

### Exercise 8 — subscribe() in a service

A service calls `repository.save(entity).subscribe()` and returns `Mono.empty()` to the controller. Why is this wrong?

<details>
<summary>Suggested answer</summary>

The service creates a detached subscription outside the request pipeline, losing WebFlux's control over context, errors, and cancellation, and potentially reporting success before persistence completes. Return `repository.save(entity)` or compose the publisher so the outer chain subscribes.

</details>

### Exercise 9 — Auditing retries and Cassandra

`repository.save(entity).retry(2)` is called and the first attempt hits a write timeout. Can you be sure Cassandra did not write on the first attempt?

<details>
<summary>Suggested answer</summary>

No. A write timeout is an indeterminate outcome; the mutation may have applied. Retrying can generate duplicate timestamps/audit events or extra side effects. Enforce idempotency and reconciliation; especially avoid blind retries on counters and payments.

</details>

### Exercise 10 — MDC and logging performance

A service attaches `request_id` to every metric label so each request is easy to inspect. What damage can this cause?

<details>
<summary>Suggested answer</summary>

Every request ID is typically a brand-new value, exploding metric cardinality and overloading memory, storage, and telemetry backends. Put request IDs in structured logs and traces, while keeping metric labels low-cardinality (such as route and operation).

</details>

## 30. Pre-deployment checklist

- [ ] Clearly identify `menuLevel2` as **preserving auditing context and request tracking IDs** in reactive access.
- [ ] Distinguish Reactor Context, Reactive Security Context, MDC, trace ID, and operation ID.
- [ ] Never use `ThreadLocal` or MDC as a trusted auditor source in WebFlux.
- [ ] Enable reactive Cassandra auditing appropriately for your version when using entity mapping.
- [ ] Implement `ReactiveAuditorAware` reading actors from authenticated `ReactiveSecurityContextHolder`.
- [ ] Define clear policies for anonymous requests, scheduled jobs, and service accounts.
- [ ] Never allow clients to set `SYSTEM_ACTOR` or `updated_by`.
- [ ] Verify entity newness detection with assigned composite primary keys.
- [ ] Verify created/modified audit fields on both inserts and updates.
- [ ] Remember raw CQL, direct updates, and driver statements do not trigger entity auditing automatically.
- [ ] Generate/validate request IDs at ingress without trusting arbitrary headers.
- [ ] Use `Mono.deferContextual`/`Flux.deferContextual` to read context upon subscription.
- [ ] Place `contextWrite` where it covers upstream operators that read it.
- [ ] Never call detached `subscribe()` in controllers/services just to run side effects.
- [ ] Avoid `block()` on the WebFlux event loop.
- [ ] When bridging to `CompletableFuture`/`@Async`, pass metadata explicitly or use a reliable bridge.
- [ ] Scope MDC strictly around log statements with cleanup so old request data never lingers on threads.
- [ ] Configure standard tracing propagation when using Micrometer/OTel.
- [ ] Never confuse Cassandra CQL tracing with application distributed tracing.
- [ ] Propagate correlation IDs to `WebClient` and messages per contract after validating sources.
- [ ] Never use request ID or trace ID as a payment/workflow idempotency key.
- [ ] Keep operation IDs stable across retries with reconciliation for `UNKNOWN` write outcomes.
- [ ] Enforce independent authorization on tenant and partition keys.
- [ ] Never log or store arbitrary PII, tokens, or raw claims in audit columns, Context, or logs.
- [ ] Never put high-cardinality IDs into metric labels.
- [ ] Test two concurrent subscribers to verify request IDs and actors never mix.
- [ ] Test background jobs, anonymous requests, HTTP retries, and subscription cancellation.
- [ ] Re-read Cassandra directly to verify real audit columns rather than relying solely on mocks.
- [ ] Control partition keys, CL, paging, and backpressure on reactive queries.
- [ ] Never treat reactive auditing as a multi-table transaction or an immutable audit event ledger.

**Conclusion:** In **reactive Spring Data Cassandra**, **Reactor Context** is essential for carrying metadata reliably across a subscription as pipelines switch threads. **`ReactiveAuditorAware`** should pull actors from **`ReactiveSecurityContextHolder`** or a trusted system context, while request/correlation IDs are generated or validated at ingress and propagated to logs, outbound HTTP, or entity fields per policy. **MDC** should only be used via verified bridges or tight logging scopes; **raw CQL** does not fire auditing callbacks; and **retries or cancellation** never imply Cassandra rolled back. Keeping crisp boundaries between auditing, tracing, authorization, and idempotency keeps logs traceable, audit data trustworthy, and reactive Cassandra apps safe in distributed environments.
