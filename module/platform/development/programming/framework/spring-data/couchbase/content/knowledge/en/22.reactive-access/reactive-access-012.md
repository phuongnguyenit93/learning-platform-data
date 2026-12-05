# WebFlux Integration and Isolating Blocking Libraries

When building Spring WebFlux APIs on **Spring Data Couchbase**, a common mistake is using `ReactiveCouchbaseRepository` while calling a **blocking** library inside `map` or `flatMap`: a synchronous HTTP client, JDBC, file I/O API, lock wait, or synchronous SDK call. Even though the controller returns `Mono`/`Flux`, the executing thread remains blocked until that call finishes. When that thread is a WebFlux event-loop thread, just a few slow calls can stall unrelated requests.

This lesson belongs to the **Reactive Access** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`/`ReactiveCouchbaseTemplate`, SQL++, buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs. The focus is **integrating WebFlux without blocking the event loop**, isolating dependencies lacking reactive APIs with proper bounds, protecting the Couchbase cluster, and preserving subscription lifecycles, timeouts, cancellation, authorization, and context.

> **Principle:** Prefer a genuinely **non-blocking API** whenever available. When a blocking library cannot be replaced, wrap only the blocking work in `Mono.fromCallable`/`Mono.fromRunnable`, execute it on a suitable scheduler like `Schedulers.boundedElastic()`, bound total load, and configure timeouts **inside that library itself**. Switching threads does not turn blocking I/O into non-blocking I/O, nor does it add capacity to Couchbase Server.

## 1. Learning Objectives

After this lesson, you can:

1. Describe the request lifecycle **WebFlux → Reactor → Spring Data Couchbase → SDK → Couchbase**.
2. Explain why blocking on the event loop increases latency across the whole application even when CPU is not saturated.
3. Distinguish `ReactiveCouchbaseRepository` and `ReactiveCouchbaseTemplate` paths from synchronous `CouchbaseRepository`, `CouchbaseTemplate`, and blocking KV SDK calls.
4. Spot hidden blocking calls behind `Mono.just`, `map`, `flatMap`, `block`, `Future.get`, `Thread.sleep`, and synchronous APIs.
5. Use `Mono.fromCallable` + `subscribeOn(Schedulers.boundedElastic())` to isolate a blocking library.
6. Understand the difference between `subscribeOn` and `publishOn`, avoiding moving entire reactive pipelines unnecessarily.
7. Design **dedicated bounded schedulers**, admission control, and concurrency budgets for expensive blocking dependencies.
8. Combine reactive Couchbase with legacy libraries without calling `subscribe()`, swallowing errors, or losing security context.
9. Distinguish Reactor timeouts from native blocking-call timeouts and real cancellation behavior.
10. Handle `Flux`, backpressure, batches, serialization, SQL++ queries, and pagination without arbitrarily buffering large results.
11. Measure queue wait, in-flight calls, event-loop latency, p95/p99, timeouts, retries, and SQL++/KV latency.
12. Test adapters with `StepVerifier`, verify scheduler threads, and run integration tests against a representative Couchbase environment.

## 2. WebFlux and the Event-Loop Model

WebFlux typically runs on a non-blocking HTTP runtime such as Reactor Netty. A small number of **event-loop threads** can serve many connections because they do not hold one thread per connection while awaiting socket I/O.

A typical request:

```mermaid
flowchart LR
    A[HTTP client] --> B[WebFlux / event loop]
    B --> C[Controller: Mono or Flux]
    C --> D[Service: Reactor composition]
    D --> E[ReactiveCouchbaseRepository / Template]
    E --> F[Couchbase Java SDK reactive I/O]
    F --> G[Couchbase KV / Query Service]
    D --> H[Blocking adapter]
    H --> I[Bounded scheduler / legacy library]
```

On the reactive Couchbase branch, threads do not sit idle waiting for each KV response as in synchronous socket calls. On the legacy branch, however, a blocking call still ties up **one thread** while waiting.

### 2.1. Why Is a Blocking Call Dangerous?

Suppose a synchronous HTTP client occasionally takes 800 ms to respond. If executed directly on the event loop:

- The thread cannot process other callbacks during that wait.
- Many unrelated requests suffer stalls.
- Application and network queues back up.
- p95/p99 latency spikes even though `Mono`/`Flux` appear in the signatures.
- Cascading timeouts trigger retry storms if both clients and services retry.

**A reactive return type does not prove execution is non-blocking.** Inspect **which thread actually runs each operation**.

### 2.2. Non-Blocking and Concurrency Do Not Mean Unbounded

Reactive Couchbase I/O optimizes thread efficiency. It **does not** cap total KV/SQL++ operations running on the Server. Running `flatMap` over 10,000 IDs still needs a concurrency budget, and unindexed SQL++ queries still burn heavy server resources even without blocking the event loop.

## 3. Checklist of Blocking Operations to Watch For

| API/scenario | Risk | Fix |
| --- | --- | --- |
| `repository.findById(id).block()` | Blocks thread waiting for Couchbase response | Compose `Mono` and return it to WebFlux. |
| Synchronous `CouchbaseTemplate.findById(...).one()` | Blocking Couchbase access in a reactive flow | Prefer `ReactiveCouchbaseTemplate` or reactive repositories. |
| Synchronous Couchbase SDK KV APIs | Thread blocks on network | Use the corresponding reactive/async SDK API. |
| `RestTemplate.getForObject(...)` | Blocking HTTP | Prefer `WebClient` or isolate behind an adapter. |
| JDBC `ResultSet.next()`, JDBC clients | Blocking I/O/driver | Consider R2DBC or a bounded dedicated scheduler. |
| Synchronous file read/write | Can block threads on disk I/O | Use async APIs if suitable; otherwise isolate on bounded scheduler. |
| `Thread.sleep`, `Future.get`, `join`, `CountDownLatch.await` | Synchronous waits | Use Reactor timers/async APIs where available; never block event loop. |
| `synchronized`/long lock waits | Threads block on locks | Reduce contention by design; schedulers do not fix lock contention. |
| Heavy JSON/PDF/crypto CPU work | Not I/O blocking, yet hogs CPU long | Bound CPU work; consider an appropriate specialized scheduler. |
| DNS/sync SDK init/credential refresh | Unexpected blocking inside callbacks | Check docs and profiles; initialize resources in proper lifecycle hooks. |

Not every "synchronous" Java function is dangerous: a getter, tiny arithmetic, or validating a few characters does not need its own scheduler. **The goal is isolating work with long or unpredictable waits**, not moving every trivial operation to another thread.

## 4. Spring Data Couchbase Context for Examples

Suppose the CRM stores customers in bucket `app`, scope `crm`, collection `customers`:

```json
{
  "tenant_id": "tenant-a",
  "customer_code": "C001",
  "display_name": "Lan Anh",
  "status": "ACTIVE",
  "legacy_ref": "RISK-C001"
}
```

Document ID is `customer::tenant-a::C001` in KV metadata. Entity:

```java
package example.crm;

import org.springframework.data.annotation.Id;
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

    @Field("legacy_ref")
    private String legacyRef;

    @Version
    private Long version;

    protected Customer() {}

    public String getId() { return id; }
    public String getTenantId() { return tenantId; }
    public String getDisplayName() { return displayName; }
    public String getStatus() { return status; }
    public String getLegacyRef() { return legacyRef; }

    // Business constructors and other accessors omitted.
}
```

`@Id` maps the KV key; `@Field` maps Java properties to JSON fields; `@Version` participates in optimistic locking/CAS when supported by your Spring Data Couchbase version and write path. Examples do not assume version/CAS is an ordinary JSON field.

Repository:

```java
package example.crm;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface CustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantIdAndStatus(
        String tenantId,
        String status
    );
}
```

`findById(id)` typically uses a KV lookup; `findByTenantIdAndStatus` typically translates into a SQL++ field query needing a secondary index and the Query Service. Both return reactive publishers and should not be blocked just to build an HTTP response.

## 5. WebFlux Controllers: Return the Publisher for the Framework to Manage

Customer read endpoint example:

```java
package example.crm;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/customers")
public class CustomerController {

    private final CustomerReadService service;

    public CustomerController(CustomerReadService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public Mono<ResponseEntity<CustomerView>> get(
            @PathVariable String id) {

        return service.getForCurrentTenant(id)
            .map(ResponseEntity::ok);
    }
}
```

`CustomerReadService`/`CustomerView` are application components defined later. Not-found/unauthorized errors must be **mapped at the service/controller advice** per API contract; the example does not magically turn every exception into HTTP 404.

### 5.1. Who Owns the Subscription?

When a controller returns a publisher, WebFlux manages the subscription to produce the response. Services generally **never** call `subscribe()` or `block()`.

```java
// Anti-pattern: subscribing once and returning the source anyway.
Mono<Customer> pending = repository.findById(id);
pending.subscribe();
return pending;
```

If the source is cold, two subscriptions can run two KV requests. Errors from the "hidden" subscription are hard to handle, and HTTP cancellation will not necessarily stop work subscribed outside the request lifecycle.

### 5.2. Returning `Mono` Does Not Prove Non-Blocking Execution

```java
// Anti-pattern: blocking call already ran before Mono was created.
@GetMapping("/legacy-score")
public Mono<RiskScore> badScore() {
    RiskScore score = legacyClient.lookupScore("RISK-C001");
    return Mono.just(score);
}
```

`legacyClient.lookupScore` is an illustrative blocking API. This blocks the HTTP thread **right when the controller method runs**. `Mono.just(score)` merely wraps an **already-computed** value.

## 6. Anti-Pattern: Blocking Directly Inside `map`/`flatMap`

Example mixing a reactive repository with a legacy library:

```java
// Wrong: map callback may execute on the event loop.
Mono<CustomerView> wrong = repository.findById(id)
    .map(customer -> {
        RiskScore score = legacyClient.lookupScore(
            customer.getLegacyRef()
        );
        return toView(customer, score);
    });
```

`RiskScore` and `toView` are application-implemented types/helpers. Simply because `findById` is reactive does not make the `map` callback asynchronous. It runs on whichever thread emits the signal per Reactor scheduling, and **a blocking call inside holds that thread**.

An **insufficient** fix:

```java
// Defers until subscribe, YET can still block the event loop.
Mono<RiskScore> stillBlocking = Mono.defer(() ->
    Mono.just(legacyClient.lookupScore(ref))
);
```

`Mono.defer` only defers publisher creation until subscription. If subscription occurs on the event loop, `lookupScore` still runs on the event loop.

## 7. Safe Pattern: `fromCallable` and `subscribeOn`

When no asynchronous equivalent exists, isolate **only the blocking call**:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<RiskScore> risk = Mono.fromCallable(
        () -> legacyClient.lookupScore(ref)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

How it works:

1. `fromCallable` defers executing the `Callable` until subscription.
2. `subscribeOn(boundedElastic())` schedules subscription and the synchronous upstream producer onto a scheduler built for blocking work.
3. WebFlux's event loop does not wait synchronously for `lookupScore`.
4. When the callable succeeds, the publisher emits one value; when it throws, the publisher signals `onError`.
5. If the callable returns `null`, `Mono.fromCallable` normally **completes empty**; handle empty if business rules require a result.
6. A boundedElastic thread is still **held** while the legacy call blocks; control concurrency/queues and client-side timeouts.

### 7.1. `fromRunnable` for Operations Returning No Value

```java
Mono<Void> auditBestEffort = Mono.fromRunnable(() ->
        legacyAuditSink.write(event)
    )
    .subscribeOn(Schedulers.boundedElastic())
    .then();
```

`legacyAuditSink` is an illustrative synchronous library. This composes the write into the pipeline, yet **creates no transaction** between Couchbase and the audit sink. For mandatory durable audits, use transactions, outboxes, or durable jobs rather than fire-and-forget.

### 7.2. Never Create a New Scheduler per Call

```java
// Anti-pattern: every HTTP request spawns another scheduler.
return Mono.fromCallable(() -> legacyClient.lookupScore(ref))
    .subscribeOn(
        Schedulers.newBoundedElastic(4, 100, "temporary")
    );
```

Custom schedulers must be disposed. Creating thousands per request exhausts threads and hurts observability. Use shared `Schedulers.boundedElastic()` or **a dedicated scheduler managed at application lifecycle scope**.

## 8. Proper Laziness: `just`, `defer`, `fromCallable`

| Pattern | When blocking library runs | Valid for WebFlux? |
| --- | --- | --- |
| `Mono.just(legacyClient.call())` | Immediately while evaluating argument. | **Wrong**; can block event loop at assembly. |
| `Mono.defer(() -> Mono.just(legacyClient.call()))` | On subscribe, on subscribing thread. | **Insufficient** without switching schedulers. |
| `Mono.fromCallable(legacyClient::call)` | On subscribe, on subscribing thread. | **Insufficient** if thread is event loop. |
| `Mono.fromCallable(legacyClient::call).subscribeOn(boundedElastic)` | On subscribe, Callable runs on scheduler. | **Appropriate pattern** for bounded blocking dependencies. |
| `Mono.fromFuture(...nonBlockingFuture...)` | Depends on future/async API. | Can fit; do not move to boundedElastic just to await a future. |

The crucial point is that **the blocking call must sit inside a scheduled callable/runnable**, never called eagerly and then wrapped in Reactor.

### 8.1. Synchronous Exceptions from Callable Become `onError`

```java
Mono<RiskScore> wrapped = Mono.fromCallable(() -> {
    if (ref == null || ref.isBlank()) {
        throw new IllegalArgumentException("ref required");
    }
    return legacyClient.lookupScore(ref);
}).subscribeOn(Schedulers.boundedElastic());
```

If the Java method throws, Reactor emits `onError` to the subscriber rather than blocking the controller thread or throwing before publisher construction. Still **classify errors**: validation bugs should not retry, and transient timeouts must not retry endlessly.

## 9. How Do `subscribeOn` and `publishOn` Differ?

`subscribeOn(scheduler)` governs where subscription/requests and **upstream** production execute per Reactor semantics. `publishOn(scheduler)` moves signal processing **downstream of that operator's position** onto the given scheduler.

Example:

```java
Mono<RiskScore> isolated = Mono.fromCallable(
        () -> legacyClient.lookupScore(ref)
    )
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::normalizeScore);
```

Blocking work in `fromCallable` is offloaded. Lightweight `normalizeScore` can run on whichever thread emits after the Callable; switching back to the event loop just for trivial transforms is not required.

### 9.1. `publishOn` Before a Blocking `map`

```java
Mono<CustomerView> isolatedMapper = repository.findById(id)
    .publishOn(Schedulers.boundedElastic())
    .map(customer ->
        toView(
            customer,
            legacyClient.lookupScore(
                customer.getLegacyRef()
            )
        )
    );
```

This avoids blocking the event loop in the `map` after `publishOn`, yet shifts **all subsequent downstream processing** onto that scheduler until another scheduling boundary. For a specific dependency, wrapping with `fromCallable` inside `flatMap` is usually **cleaner to isolate and test**.

### 9.2. Placing `publishOn` After a Blocking Call Is Too Late

```java
// Wrong: blocking map executes before publishOn.
Mono<CustomerView> wrong = repository.findById(id)
    .map(customer ->
        toView(customer, legacyClient.lookupScore(
            customer.getLegacyRef()
        ))
    )
    .publishOn(Schedulers.boundedElastic());
```

The scheduler applies **after blocking already happened**.

### 9.3. Never Wrap All Couchbase I/O in `boundedElastic`

```java
// Unnecessary if the repository is already genuinely reactive:
return repository.findById(id)
    .subscribeOn(Schedulers.boundedElastic());
```

This neither speeds up the reactive SDK nor expands Couchbase Server capacity; it merely alters subscription scheduling and adds context switches. Let non-blocking I/O run as designed, and offload only **legacy blocking segments**.

## 10. Dedicated Adapter for Legacy Libraries

Instead of scattering scheduler isolation throughout services, create an adapter with a clear contract:

```java
package example.crm;

public record RiskScore(String level, int points) {
}
```

```java
package example.crm;

// Illustrative library with blocking API; not a Couchbase API.
public interface LegacyRiskClient {
    RiskScore lookupScore(String externalReference);
}
```

```java
package example.crm;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Scheduler;

@Component
public final class LegacyRiskGateway {

    private final LegacyRiskClient client;
    private final Scheduler scheduler;

    public LegacyRiskGateway(
            LegacyRiskClient client,
            @Qualifier("legacyScheduler") Scheduler legacyScheduler) {
        this.client = client;
        this.scheduler = legacyScheduler;
    }

    public Mono<RiskScore> lookup(String reference) {
        if (reference == null || reference.isBlank()) {
            return Mono.error(new IllegalArgumentException(
                "Legacy reference is required"
            ));
        }

        return Mono.fromCallable(
                () -> client.lookupScore(reference)
            )
            .subscribeOn(scheduler)
            .switchIfEmpty(Mono.error(
                new IllegalStateException(
                    "Legacy risk service returned no score"
                )
            ));
    }
}
```

Benefits of an adapter:

- Single place aware the legacy API is blocking.
- Single place managing the scheduler, native timeouts/options, error codes, and metrics.
- Services stay decoupled from thread details.
- Easy to mock or swap for a non-blocking implementation later.
- `Mono` stays lazy; calling `gateway.lookup(ref)` does not invoke the client until subscribed.

### 10.1. Never Treat the Adapter as Infallible

If the dependency is a scoring/risk service, define policies for stale data, unavailability, timeouts, and `null` returns. If lookup incurs per-request writes or billing charges, never retry it as "read-only" solely because the method is named `lookup`.

## 11. Dedicated Scheduler Shared Across Application Lifecycle

You can allocate a separate budget for the blocking library:

```java
package example.crm;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Configuration
public class LegacySchedulingConfiguration {

    @Bean(destroyMethod = "dispose")
    Scheduler legacyScheduler() {
        return Schedulers.newBoundedElastic(
            8,               // Caps backing threads for this scheduler.
            100,             // Queue bound per Reactor release semantics.
            "legacy-risk"
        );
    }
}
```

`8` and `100` are **illustrative load-testing budget numbers only**, not universal JVM or Couchbase recommendations. Verify exact queued-task cap semantics against your Reactor version. Spring manages the scheduler once per application instance and disposes it on shutdown.

### 11.1. Where Do Dedicated Schedulers Help?

If the app also has another blocking source like PDF generation or JDBC, a dedicated scheduler for the risk client isolates slow risk calls from other blocking work. However, creating too many dedicated schedulers inflates total threads and RAM; maintain a **per-instance total budget**.

### 11.2. Shared `boundedElastic()` vs. Dedicated Schedulers

`Schedulers.boundedElastic()` is Reactor's shared scheduler and makes a good **starting point** for bounded blocking I/O. Dedicated schedulers fit when you need:

- Separate thread/queue limits for a dependency.
- Separate metrics and overload policies.
- Isolation so blocking source A cannot starve blocking source B.
- Tuning to a downstream service's SLA and headroom.

No single choice fits every system; measure real resources and dependencies.

## 12. Never Confuse a Bounded Scheduler with Admission Control

A bounded scheduler can still queue tasks. If clients submit faster than workers drain, the queue grows up to its cap. When full, scheduling fails with an appropriate rejection exception.

That **is not** deliberate business admission control. Define explicitly:

| Limit | Question it answers |
| --- | --- |
| `maxInFlight` | How many blocking calls may actually run/await results? |
| `maxQueued` | How many tasks may wait on the scheduler/worker? |
| `maxWait` | How long may a request wait for a permit? |
| `perTenantQuota` | How much capacity may one tenant consume? |
| `deadline` | How much time remains for the caller to finish? |
| `retryBudget` | How many extra attempts are permitted? |

Never rely on opaque scheduler queues to hold tens of thousands of HTTP requests, especially after callers time out. Under bursty traffic, use non-blocking shared bulkheads/admission control and deliberate overload responses.

### 12.1. Never Use Blocking Semaphores on the Event Loop

```java
// Anti-pattern inside a WebFlux callback.
permits.acquire(); // Can block the event loop.
try {
    return legacyClient.lookupScore(ref);
} finally {
    permits.release();
}
```

`permits` is an illustrative variable. For fail-fast, use non-blocking `tryAcquire()` and release in publisher cleanup. For bounded waiting, use asynchronous admission with bounded queues and cancellation support—never hold an event-loop thread waiting for a permit.

### 12.2. Per-Request Concurrency Does Not Cap the Instance

```java
Flux<RiskScore> scores = Flux.fromIterable(refs)
    .flatMap(gateway::lookup, 4);
```

`4` limits inner publishers inside **this Flux**. Across 100 concurrent HTTP requests, total scheduled blocking calls multiply. Shared schedulers, bulkheads, and instance/tenant quotas remain essential.

## 13. Service Combining Reactive Couchbase with the Blocking Adapter

Response DTO:

```java
package example.crm;

public record CustomerView(
    String id,
    String displayName,
    String status,
    String riskLevel
) {
}
```

Port resolving the authenticated tenant:

```java
import reactor.core.publisher.Mono;

// Application API, not a built-in Spring API.
public interface TrustedTenantProvider {
    Mono<String> requireCurrentTenant();
}
```

Service:

```java
package example.crm;

import java.util.NoSuchElementException;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class CustomerReadService {

    private final CustomerRepository repository;
    private final LegacyRiskGateway riskGateway;
    private final TrustedTenantProvider tenantProvider;

    public CustomerReadService(
            CustomerRepository repository,
            LegacyRiskGateway riskGateway,
            TrustedTenantProvider tenantProvider) {
        this.repository = repository;
        this.riskGateway = riskGateway;
        this.tenantProvider = tenantProvider;
    }

    public Mono<CustomerView> getForCurrentTenant(String id) {
        return tenantProvider.requireCurrentTenant()
            .flatMap(tenantId ->
                repository.findById(id)
                    .filter(customer ->
                        tenantId.equals(customer.getTenantId())
                    )
                    .switchIfEmpty(Mono.error(
                        new NoSuchElementException(
                            "Customer not found"
                        )
                    ))
                    .flatMap(customer ->
                        riskGateway.lookup(
                            customer.getLegacyRef()
                        )
                        .map(score -> new CustomerView(
                            customer.getId(),
                            customer.getDisplayName(),
                            customer.getStatus(),
                            score.level()
                        ))
                    )
            );
    }
}
```

**Execution flow:** actor/tenant comes from security context; repository performs reactive KV read; tenant check runs **before invoking** the blocking risk service; the adapter isolates the blocking call and returns `Mono`; results compose into a response for WebFlux.

### 13.1. Why Check Authorization Before Enriching?

If the service calls the scoring service for a client-supplied customer ID before verifying tenant ownership, it can leak existence or data via timing, cost, or logs even if the final HTTP response is 404. Always authenticate and authorize before fanning out to legacy services.

### 13.2. Not-Found, Forbidden, and Unavailable Must Stay Distinct

`NoSuchElementException` is an illustrative error. The API layer can map it to 404 (including hiding cross-tenant existence per policy). Timeouts/overload from the legacy client should map to 502/503/504 per architecture—**never** use `onErrorResume(error -> Mono.empty())` to mask outages as "customer not found."

### 13.3. Chaining Operations Does Not Create a Transaction

`findById(...).flatMap(riskGateway::lookup)` creates no distributed transaction between Couchbase and the risk service. For display-only responses, data can shift between steps. If business decisions require consistent state, design CAS, transactions, version checks, or compensation rather than assuming two publishers share a transaction.

## 14. Spring Security and Reactor Context Across Scheduler Switches

In WebFlux, `ReactiveSecurityContextHolder` propagates security context via reactive subscriptions. `Reactor Context` is not an HTTP-thread `ThreadLocal`.

Reading the principal:

```java
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> principalName =
    ReactiveSecurityContextHolder.getContext()
        .map(ctx -> ctx.getAuthentication().getName());
```

This illustrates reading the principal name; verify authentication is non-null, non-anonymous, and mapped to an immutable subject/tenant from a trusted identity provider. `Authentication.getName()` is not automatically the tenant.

### 14.1. Context Persists Across Properly Composed Publishers

```java
import reactor.util.context.Context;

Mono<String> actor = Mono.deferContextual(ctx ->
    Mono.just(ctx.<String>get("audit.actor"))
);

Mono<String> result = actor
    .publishOn(Schedulers.boundedElastic())
    .contextWrite(Context.of("audit.actor", "user-123"));
```

In a properly composed pipeline, Reactor Context rides with the subscription and survives scheduler switches. However, a blocking library reading **MDC/ThreadLocal** will not see that context on worker threads unless an explicit bridge is configured.

### 14.2. Never Spray Secret Tokens Across Threads for "Convenience"

When a legacy client needs credentials, use proper credential management with scoped, expiring tokens and pass only verified credentials. Never dump full Reactor Contexts, principal objects, or access tokens into scheduler tasks or MDC logs.

### 14.3. `subscribe()` Inside Adapters Breaks Context

```java
// Anti-pattern: background subscribe outside the HTTP request.
repository.findById(id)
    .doOnNext(c -> gateway.lookup(c.getLegacyRef()).subscribe())
    .subscribe();
```

Here subscriptions split apart. HTTP cancel, error handlers, and transaction owners lose control over cleanup and final results. **Return publishers** and compose with `flatMap`/`then`.

## 15. Timers, Timeouts, and Deadlines Across Layers

A request spans:

```text
WebFlux request
  -> tenant authentication
  -> Couchbase KV read
  -> scheduler/admission wait
  -> legacy blocking HTTP/JDBC call
  -> response mapping
```

You need at least three timeout layers:

1. **HTTP end-to-end deadline:** maximum total time the request may wait.
2. **Blocking library timeout:** native socket connect/read/operation timeouts inside the legacy client.
3. **Couchbase KV/SQL++ SDK timeouts:** per API and running version.

### 15.1. Reactor `timeout` Does Not Guarantee Stopping a Blocking Call

```java
Mono<RiskScore> timed = gateway.lookup(ref)
    .timeout(java.time.Duration.ofSeconds(2));
```

When signals miss the deadline, Reactor emits a timeout error and cancels the subscription. Yet if the blocking callable already started on a worker thread, **there is no guarantee** the library gets interrupted or halts immediately. That thread can stay tied up until the client's own socket/operation timeout fires or the call finishes.

**Proper design:** configure native timeouts **inside** the legacy client; use Reactor `timeout` as the caller's wait cap, not the sole mechanism to reclaim worker threads.

### 15.2. Time Spent Waiting for the Scheduler Counts Against the Deadline

When the scheduler queue fills, requests wait before the Callable even starts. Measuring only client execution time after start hides queue wait and skews latency metrics.

Measure:

- Subscription/admission start.
- Queue entry and task start.
- Blocking call duration.
- Total endpoint latency.
- Timeouts or rejections before the Callable starts.
- Tasks still running after downstream cancellation.

### 15.3. Never Give Every Step a 5-Second Timeout for a 5-Second SLA

If KV read, legacy call, and mapping each get 5-second timeouts, total latency easily exceeds 5 seconds. Allocate one end-to-end deadline with sub-budgets for I/O, backoff, queue wait, and serialization.

## 16. Cancellation: Who Keeps Running After the Caller Cancels?

Suppose the HTTP client disconnects after the blocking legacy call begins:

```text
T0: WebFlux subscribes to service publisher
T1: Couchbase findById completes
T2: fromCallable starts on legacyScheduler
T3: Client disconnects -> WebFlux cancels upstream
T4: Blocking legacyClient.lookupScore may still block on socket
T5: Legacy call eventually finishes or times out
```

`doFinally(SignalType.CANCEL)` on the pipeline reflects **subscription cancellation**, not proof the legacy call halted or the worker thread returned to the pool.

### 16.1. Interrupts Can Help, Never Guarantee

Some SDKs/clients honor cancellation or thread interrupts; others ignore interrupts or stop only after I/O finishes. Behavior depends on scheduler, client, and timing. Never put "`dispose()` always stops blocking calls instantly" into runbooks.

### 16.2. When Work Must Continue After an HTTP Disconnect

When users submit critical report exports or non-droppable state transitions:

- Accept the request and generate a durable job/command ID.
- Persist state/idempotency and authorization.
- Have a dedicated worker own the subscription with deadlines and concurrency caps.
- Return the job ID so clients can poll status.
- Never hide `subscribe()` inside a controller as a makeshift job queue.

### 16.3. Couchbase Mutations Also Have Unknown Outcomes

If the service calls `repository.save(customer)` after a legacy call and the client times out after the SDK sends the mutation, Couchbase **may already have committed**. Never auto-retry with a different document ID or treat `cancel` as rollback. Use deterministic IDs/command IDs, CAS/`@Version`, transactions/outboxes, or final-state reconciliation per business rules.

## 17. Retries When Combining Two Dependencies

A dangerous example:

```java
// Anti-pattern: retrying the whole pipeline repeats both KV and legacy calls.
Mono<CustomerView> badRetry = service
    .getForCurrentTenant(id)
    .retry(10);
```

Each retry creates a new subscription, re-reads Couchbase, and re-invokes the legacy client. On permission, validation, missing-index, or 400 client errors, retrying is pointless—and if the legacy call bills per request, costly.

### 17.1. Place Retries at the Right Scope

Scope retries tightly to operations safe to repeat:

```java
import java.time.Duration;
import reactor.util.retry.Retry;

Retry legacyReadRetry = Retry.backoff(
        2,
        Duration.ofMillis(150)
    )
    .maxBackoff(Duration.ofSeconds(1))
    .jitter(0.5)
    .filter(this::isTransientLegacyReadFailure);

Mono<RiskScore> risk = gateway.lookup(ref)
    .retryWhen(legacyReadRetry);
```

`isTransientLegacyReadFailure` is an application-implemented classifier based on real exceptions and the legacy API contract. For verified safe read-only calls, bounded retries can fit; for side effects, require idempotency.

### 17.2. Retry Budgets Must Include Queue Wait

If each attempt waits in the scheduler queue and runs 2 seconds, three attempts blow past SLAs. Bound each attempt with admission, native timeouts, and backoff within the **overall deadline** to avoid choking both the scheduler and Couchbase in a retry storm.

### 17.3. Never Mask Outages as `Mono.empty()`

```java
// Wrong when risk score is mandatory for decisions.
Mono<RiskScore> wrong = gateway.lookup(ref)
    .onErrorResume(error -> Mono.empty());
```

If missing scores default customers to "safe," the system makes wrong decisions. Define explicit fallback/stale/default policies and emit metrics whenever fallbacks trigger.

## 18. Backpressure and Batches When Each Item Calls a Blocking Dependency

`Flux<Customer>` can stream many documents from SQL++:

```java
Flux<Customer> active =
    repository.findByTenantIdAndStatus(
        authenticatedTenant, "ACTIVE"
    );
```

If each row calls the legacy client:

```java
Flux<CustomerView> enriched = active
    .flatMap(
        customer -> gateway.lookup(customer.getLegacyRef())
            .map(score -> new CustomerView(
                customer.getId(),
                customer.getDisplayName(),
                customer.getStatus(),
                score.level()
            )),
        4 // At most four inner publishers active in this pipeline.
    );
```

`flatMap(..., 4)` prevents **fanning out all** legacy requests at once within one batch. It does not limit the entire app to four concurrent legacy calls.

### 18.1. `flatMap` Does Not Preserve Order

When callers need SQL++ output order preserved, consider `flatMapSequential(mapper, concurrency)`: inners can run concurrently while emitting in input order, at the cost of buffering early completions. When side effects require serial execution, `concatMap` fits **one pipeline**, yet is not a system-wide transaction or lock.

### 18.2. Never Use `collectList` on Unbounded Queries

```java
// Dangerous if a tenant has hundreds of thousands of customers.
Mono<java.util.List<Customer>> all = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .collectList();
```

This gathers the whole result set in RAM. A reactive `Flux` does not bound memory automatically if downstream collects into lists or buffers excessively. For a 20-customer UI, put **`LIMIT 20` in SQL++**, with appropriate projections and indexes.

### 18.3. Never Treat `limitRate` as an App-Wide Rate Limiter

`Flux.limitRate(n)` shapes upstream demand within Reactor; it is neither a token bucket nor an instance-wide QPS cap. Use admission/quotas across concurrent WebFlux requests.

## 19. SQL++: Shrink Data at the Server Before Calling Legacy Services

A derived query like `findByTenantIdAndStatus` typically uses SQL++/secondary indexes, not KV gets by ID. An overly broad query returning thousands of rows triggers thousands of blocking legacy calls.

Illustrative SQL++ for one page:

```sql
SELECT c.customer_code, c.display_name, c.status, c.legacy_ref
FROM `app`.`crm`.`customers` AS c
WHERE c.tenant_id = $tenantId
  AND c.status = "ACTIVE"
ORDER BY c.customer_code ASC
LIMIT $pageSize;
```

This SQL++ **illustrates intent**, not literal generated Spring Data SQL++. Entity mapping may require ID/CAS/type metadata; DTO projections need matching config and mapping.

### 19.1. Sample Index

```sql
CREATE INDEX ix_customers_tenant_status_code
ON `app`.`crm`.`customers`(
    `tenant_id`,
    `status`,
    `customer_code`
);
```

Run `EXPLAIN` on the actual executed query to verify index scans/fetches/sorts. Existing indexes are not guaranteed chosen; Spring Data may add type discriminators or extra predicates.

### 19.2. `take(20)` Does Not Inject `LIMIT 20`

```java
Flux<Customer> preview = repository
    .findByTenantIdAndStatus(tenantId, "ACTIVE")
    .take(20);
```

`take` caps downstream items and may cancel upstream once satisfied, yet **does not guarantee** Couchbase Server only scanned/sorted 20 rows. When every row also triggers a blocking legacy call, both query-side `LIMIT` and app-level admission control are necessary.

### 19.3. KV Lookups by ID Differ from SQL++ Queries

`findById(id)` is normally a KV lookup requiring no secondary index. Still, an HTTP request sending 5,000 IDs to `flatMap(repo::findById)` needs concurrency bounds; and if every KV get triggers a legacy blocking call, cap **both resources**, not just Couchbase.

## 20. Prefer `WebClient` Over `RestTemplate` Whenever Possible

If the legacy dependency is actually an HTTP service over standard protocols, consider replacing the synchronous client with non-blocking Spring `WebClient`:

```java
package example.crm;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class RiskWebClientGateway {

    private final WebClient client;

    public RiskWebClientGateway(WebClient client) {
        this.client = client;
    }

    public Mono<RiskScore> lookup(String ref) {
        return client.get()
            .uri(uriBuilder ->
                uriBuilder.path("/risk/{ref}")
                    .build(ref)
            )
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(RiskScore.class);
    }
}
```

Configure `WebClient` with base URL, authentication, connection/read/response timeouts, and error mapping per deployment. This example does not imply `retrieve()` alone includes retries/circuit breakers or translates every error response into domain errors.

### 20.1. `WebClient` Does Not Need `boundedElastic`

When `WebClient` uses a proper non-blocking connector, its I/O should not be wrapped in `fromCallable`. Putting `WebClient` calls on `boundedElastic` makes the backend no faster and adds needless scheduling overhead.

### 20.2. Blocking Clients Are a Temporary or Controlled Bridge

When version or system constraints forbid replacing a blocking HTTP/JDBC/PDF SDK, a `boundedElastic` adapter provides compatibility. Document the owner, timeouts, concurrency caps, and migration plan for when a non-blocking alternative becomes available.

## 21. Integrating JDBC, File I/O, and CPU-Bound Work

Three categories require distinct handling:

### 21.1. Blocking JDBC

A synchronous JDBC library waits on connection pools and database I/O. If it cannot yet be replaced, isolate via `fromCallable(...).subscribeOn(dedicatedScheduler)` while configuring **pool sizes and timeouts inside JDBC itself**. A bounded scheduler does not replace a connection pool; excess threads just wait on the pool while both queues grow.

If your database/driver supports reactive APIs like R2DBC and requirements fit, consider a controlled migration. Never assume a JDBC transaction and a Couchbase transaction merge atomically simply by sharing a `Mono`.

### 21.2. Blocking File/PDF Exports

For `Files.readAllBytes`, PDF generation, or synchronous ZIP writers, offload heavy blocking/CPU work and cap total bytes/file sizes. `boundedElastic` alone does not bound RAM: a multi-gigabyte `byte[]` still crashes the heap.

For large exports, use batched pipelines, resource-managed streaming outputs, and durable checkpointed jobs. Stopping file writes on user disconnect depends on the file I/O library's contract; Reactor cancellation does not always interrupt in-flight writes.

### 21.3. CPU-Bound Tasks

Heavy encryption, image encoding, compression, or large computations burn CPU without blocking on I/O. Use `Schedulers.parallel()` with concurrency caps for pure CPU work, never for waiting on sockets or locks.

```java
Mono<ReportDigest> digest = Mono.fromCallable(
        () -> heavyCpuDigest(report)
    )
    .subscribeOn(Schedulers.parallel());
```

`ReportDigest` and `heavyCpuDigest` are illustrative APIs suitable only when compute work is bounded. Never dump 10,000 heavy CPU tasks concurrently expecting `parallel()` to cure overload.

## 22. When a Library Already Provides an Asynchronous API

Some SDKs return non-blocking `CompletableFuture<T>` or `CompletionStage<T>`. **Bridge the completion signal** instead of calling `get()` on the event loop.

Wrong:

```java
// Anti-pattern: blocking wait.
Mono<RiskScore> wrong = Mono.fromCallable(() ->
    legacyAsyncClient.lookup(ref).get()
);
```

This might avoid blocking the event loop if placed on `boundedElastic`, yet dedicating a thread just to await a Future wastes threads when an async adapter exists.

Conceptual pattern for a genuinely async API:

```java
// Check Future/Supplier overloads for your Reactor version.
Mono<RiskScore> async = Mono.fromFuture(
    () -> legacyAsyncClient.lookup(ref)
);
```

`legacyAsyncClient.lookup` is assumed to return a non-blocking `CompletableFuture<RiskScore>`. Verify when the Future starts executing, cancel/timeout support, and API semantics. Some SDKs labeled "async" still perform synchronous blocking setup before returning the Future; profile when in doubt.

### 22.1. Never Block a Future to "Convert It to Mono"

`Mono.fromFuture` or `Mono.fromCompletionStage` (per Reactor release) composes async results cleanly. Never call `future.join()` inside `map`/`flatMap` and call it reactive just because the method returns `Mono`.

### 22.2. Async ≠ Unbounded

Future-based APIs can fire thousands of requests instantaneously. You still need concurrency/admission caps, deadlines, and memory bounds. Similarly, reactive Couchbase Java SDK does not let SQL++ queries run unbounded without overloading the cluster.

## 23. Preserving Spring Data Couchbase Transaction Lifecycles

A service might need a multi-document transaction while also consulting a legacy library:

```text
Couchbase transaction attempt
   -> read and write Couchbase documents via transaction-aware API
   -> commit

External legacy service
   -> NOT part of the Couchbase transaction by default
```

**Do not** make slow blocking legacy HTTP calls inside an open transaction attempt unless unavoidable: it stretches transaction duration and raises expiry/conflict rates. When workflows span multiple systems, use saga/outbox/idempotency patterns with explicit failure semantics.

### 23.1. `@Transactional` Is Not Magic

Spring `@Transactional`/`TransactionalOperator` only works with a compatible transaction manager and resource integration. Putting `@Transactional` on a WebFlux method does not combine `repository.save`, Couchbase SDK calls, JDBC, and legacy HTTP calls into one atomic transaction.

### 23.2. Transaction Callbacks Can Retry

The transaction engine can retry attempts per SDK/version. Putting legacy calls with side effects inside the callback can run them multiple times; emails, payments, and external mutations do not roll back alongside Couchbase. Use stable idempotency keys and outboxes/compensation as required.

### 23.3. Reactor Context Differs from SDK Transaction Attempt Context

`Reactor Context` carries subscriber metadata; Couchbase SDK's transaction attempt context governs operations enlisted in a transaction. Never set `Context.of("tx", ...)` expecting regular repository calls to join an SDK transaction.

## 24. CAS, TTL, and Auditing When Mixing Blocking APIs

### 24.1. CAS Protects Concurrent Updates

`@Version` on an entity detects CAS conflicts when Spring Data Couchbase enforces optimistic locking on that save path. When a slow legacy call runs between `findById` and `save`, concurrent requests have a wider window to modify the document.

```java
Mono<Customer> updateAfterExternalCheck = repository.findById(id)
    .flatMap(customer ->
        gateway.lookup(customer.getLegacyRef())
            .flatMap(score -> {
                // Validate permissions/state and version before saving.
                // Customer mutation fields omitted in this example.
                return repository.save(customer);
            })
    );
```

This is only a **skeleton** highlighting the wait window, not a complete update workflow: it omits setters, rules, authorization, and idempotency. For sensitive flows, avoid reading a document and waiting long before writing; re-verify state/CAS or redesign transaction boundaries.

### 24.2. TTL Can Expire While Waiting

Documents with TTL can vanish after a KV read and before an update, or while waiting in a scheduler queue. Never turn errors/not-found into an upsert that "recreates" the document unless business rules permit. Check expiration and mutation TTL preservation/reset behavior for your API/version.

### 24.3. Auditing Reads the Actor from the Right Context

If the entity uses `@LastModifiedBy`/`@LastModifiedDate`, verify your Spring Data Couchbase version supports auditing callbacks on reactive paths. Isolating a blocking library onto a scheduler does not propagate `SecurityContextHolder` ThreadLocal automatically; extract the actor from reactive security context and pass verified data to services, or use `ReactiveAuditorAware` where genuinely supported.

### 24.4. Never Use Schedulers to Mask Security Bugs

If a blocking SDK needs tenant/credentials, never read tenant from an unpropagated `ThreadLocal` and fall back missing tenants to `SYSTEM`. That runs requests with overbroad privileges. Fail closed on missing actors/tenants and verify context provenance.

## 25. Observing the Event Loop, Worker Pools, and Couchbase

To tell whether offloading helped or merely moved a bottleneck, measure across layers:

| Layer | Metrics/signals | Meaning |
| --- | --- | --- |
| HTTP/WebFlux | Active requests, p50/p95/p99, 4xx/5xx, client disconnects | SLAs and ingress pressure. |
| Event loop | Event-loop pending tasks/latency, thread stacks, slow callbacks | Is code blocking the event loop? |
| Legacy scheduler | Active tasks, queued tasks, worker saturation, rejected tasks | Did bottlenecks shift to a new queue? |
| Legacy client | Connect/read timeouts, latency, retries, pool exhaustion | Why is the blocking dependency slow? |
| Couchbase SDK | KV/query latency, timeouts, retried ops, request diagnostics | Separate I/O errors or retry storms. |
| Query/Index Service | Query plans, scans, rows/bytes, CPU and index load | Missing SQL++ indexes or limits? |
| Security/context | Missing actor/tenant, unauthorized attempts | Context lost across scheduler hops? |
| Mutations | CAS conflicts, unknown outcomes, duplicate commands | Are retries/cancels corrupting data? |
| Memory | Heap/GC, payload sizes, buffers, queue depths | Are `collectList`/buffers/queues growing? |

Exact metric names depend on Reactor, Spring Boot/Micrometer, Netty, Couchbase SDK/Server, and enabled telemetry. This table lists **what evidence to gather**, not a claim every release exposes every metric identically.

### 25.1. Measure Total Latency Separately from Blocking-Call Latency

If `legacyClient.lookupScore` takes 40 ms while the HTTP endpoint takes 2 seconds, the delay may lie in scheduler queues, KV reads, auth, serialization, or contention. Never bump `boundedElastic` threads blindly before measuring each segment.

### 25.2. Never Log Sensitive Data

Log correlation IDs, operation types, queue wait, elapsed time, classified exception types, and bounded payload sizes; avoid logging customer JSON, tokens, full SQL++ bind params, or cross-tenant data.

## 26. Detecting Blocking: Profiling and BlockHound

Practical ways to detect blocking:

- Take thread dumps or run a profiler to spot event-loop threads waiting on network, files, or locks.
- Inspect per-operator and external-client timings/traces.
- Monitor event-loop latency, Netty metrics, and slow callbacks.
- Run **BlockHound** in test environments when compatible with your Reactor/JDK/dependencies and properly configured.

**BlockHound** detects certain blocking calls on threads marked non-blocking. It does not catch every scenario, may need allowlists for known-safe libraries, and has version compatibility constraints.

### 26.1. Never Treat Passing BlockHound as Proof Everything Is Safe

A blocking library running on `boundedElastic` passes BlockHound—which is expected when offloading deliberately—yet proves neither that the scheduler won't saturate nor that the legacy client has safe timeouts.

### 26.2. Never Use `Thread.sleep` as a "Load Test"

Sleeping in unit tests helps visualize a blocked thread yet makes suites slow and flaky. For real load validation, use load-testing tools, circuit breakers, connection timeouts, and a controlled stub server in a test environment rather than racing arbitrary `Thread.sleep` calls.

## 27. Unit Testing Adapters: Execution Only on Subscribe

Test using a dedicated scheduler and a fake client counting calls:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class LegacyRiskGatewayTest {

    @Test
    void blockingCallIsLazyAndRunsOnDedicatedScheduler() {
        Scheduler scheduler = Schedulers.newSingle("test-legacy");
        try {
            AtomicInteger calls = new AtomicInteger();
            java.util.concurrent.atomic.AtomicReference<String> thread =
                new java.util.concurrent.atomic.AtomicReference<>();

            LegacyRiskClient client = ref -> {
                calls.incrementAndGet();
                thread.set(Thread.currentThread().getName());
                return new RiskScore("LOW", 1);
            };

            LegacyRiskGateway gateway =
                new LegacyRiskGateway(client, scheduler);

            var publisher = gateway.lookup("RISK-C001");

            assertThat(calls.get()).isZero();

            StepVerifier.create(publisher)
                .assertNext(score ->
                    assertThat(score.level()).isEqualTo("LOW")
                )
                .verifyComplete();

            assertThat(calls.get()).isEqualTo(1);
            assertThat(thread.get()).contains("test-legacy");
        } finally {
            scheduler.dispose();
        }
    }
}
```

`LegacyRiskClient` is the illustrative interface from section 10. This test verifies the callable **does not run at assembly**, runs only upon subscription, and executes on the designated scheduler. This is a scheduler unit test, **not a benchmark** proving the legacy library scales to 8 threads or Couchbase responses meet SLAs.

### 27.1. Test Nulls and Library Exceptions

Also cover:

- Legacy client returns `null` → `fromCallable` completes empty; adapter turns it into an error per policy.
- Legacy client throws a validation exception → publisher emits error without retrying.
- Legacy client throws a transient failure → classifier retries if operation is safe.
- Scheduler disposed/rejecting → API returns clear overload error rather than not-found.
- Subscriber cancels before Callable starts → check queuing/cancellation per scheduler version.
- Caller times out while Callable blocks → confirm native client timeout frees the thread rather than relying only on `Mono.timeout`.

## 28. Unit Testing the Couchbase + Legacy Gateway Pipeline

Use a mock or fake reactive repository to confirm the service **calls the legacy gateway only after verifying tenant authorization**.

Illustrative skeleton:

```java
import static org.mockito.Mockito.*;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

// Inside a test class with mocked Customer, repository, and gateway.
when(tenantProvider.requireCurrentTenant())
    .thenReturn(Mono.just("tenant-a"));

when(repository.findById("customer::tenant-b::C002"))
    .thenReturn(Mono.just(customerBelongingToTenantB));

StepVerifier.create(
        service.getForCurrentTenant("customer::tenant-b::C002")
    )
    .expectError(java.util.NoSuchElementException.class)
    .verify();

verifyNoInteractions(riskGateway);
```

`customerBelongingToTenantB` is a seeded fixture; `service`/mocks follow section 13's constructor. The goal is never invoking blocking dependencies for unauthorized data. This is **not** a standalone Java file; configure Mockito/JUnit for real tests.

### 28.1. Test the Positive Path

With matching tenant, the repository emits a customer and the gateway emits `Mono.just(new RiskScore("LOW", 1))`; `StepVerifier` asserts `CustomerView` has the expected ID, display name, and risk level.

### 28.2. Test No Self-Subscription

Using `AtomicInteger` inside fake repository/gateway implementations, assert zero I/O occurs before `StepVerifier.create(...).verify()`. This guards against services calling `subscribe()` behind the scenes and returning a detached publisher.

## 29. WebFlux and Couchbase Integration Testing

An integration test needs Spring Boot WebFlux, a dedicated Couchbase test database, matching indexes/fixtures, and a stub for the legacy service. **Never run benchmarks or timeout experiments against production.**

### 29.1. Minimal Scenarios

| Test | What to verify |
| --- | --- |
| Read valid ID | `Mono<ResponseEntity<CustomerView>>` returns right tenant's data. |
| Missing/wrong tenant | Returns not-found or forbidden per policy without calling legacy. |
| Slow legacy client | Event loop stays unblocked; p95/p99 stays within SLA or fails fast cleanly. |
| Scheduler saturated | Clean admission rejection without unbounded queue/RAM growth. |
| Client disconnects | Never assume blocking calls or SDK halted instantaneously. |
| Native legacy timeout | Thread freed by library timeout, not just Reactor error. |
| KV error/timeout | No fabricated data; properly classified 5xx/timeout. |
| SQL++ status query | Server-side index/`LIMIT`, avoiding unbounded legacy calls. |
| Concurrent tenants | Quotas/authorization hold with zero cross-tenant leakage. |
| Request retries | No duplicate mutations on write paths. |
| TTL and CAS | Proper outcomes on expired documents or concurrent edits. |
| Transactions/audits if present | No illusion that two systems share one transaction. |

### 29.2. Repository Integration Test Skeleton

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import reactor.test.StepVerifier;

@SpringBootTest
class ReactiveCustomerRepositoryIT {

    @Autowired
    CustomerRepository repository;

    @Test
    void readsSeededDocumentByKey() {
        StepVerifier.create(
                repository.findById("customer::tenant-a::C001")
            )
            .assertNext(c -> {
                assertThat(c.getTenantId()).isEqualTo("tenant-a");
                assertThat(c.getDisplayName()).isEqualTo("Lan Anh");
            })
            .verifyComplete();
    }
}
```

This requires a test cluster, credentials, test collection, and fixtures. It does not automatically verify event-loop scheduling; pair with fakes/stubs and dedicated integration/load tests for the legacy adapter.

### 29.3. `WebTestClient` for HTTP Behavior

`WebTestClient` can test reactive controller statuses and bodies in test setups. Yet a single HTTP 200 never proves the event loop was never blocked. Use profiling/metrics or tests with a slow stub dependency confirming multiple concurrent requests retain acceptable latency.

## 30. Errors and Responses: Never Mask Timeouts as 404

An API needs explicit error mapping:

| Error | Typical HTTP response to consider |
| --- | --- |
| Invalid ID input | 400 Bad Request |
| Document missing per policy | 404 Not Found |
| Unauthorized | 403 or 404 per security policy |
| Legacy client returns domain 4xx | Map to suitable domain error; do not retry blindly |
| Legacy dependency unavailable | 502 Bad Gateway or 503 Service Unavailable |
| Deadline exceeded | 504 Gateway Timeout per architecture |
| Scheduler/bulkhead overloaded | 503 or 429 per quota/overload policy |
| CAS conflict on update | 409 Conflict |
| SQL++ syntax/index error | System error with correlation ID; never expose raw query |

`Mono` emitting `RejectedExecutionException` produces no automatic mapping. An exception handler (such as `@RestControllerAdvice`) must assign appropriate codes and messages.

### 30.1. Fallbacks Only When Business Rules Allow

When risk score is unavailable, a cache fallback may be stale. Informational UIs can label `source=cache`/`asOf`; credit approval, authorization, or payment decisions may forbid stale data. Never add `onErrorResume(error -> Mono.just(defaultRisk))` without an approved policy.

## 31. Common Mistakes

| Mistake | Why it is dangerous | Fix |
| --- | --- | --- |
| `Mono.just(blockingClient.call())` | Blocking runs before Mono is constructed. | `fromCallable` + `subscribeOn`. |
| `Mono.defer` without a scheduler | Lazy, yet still blocks the subscribing thread. | Offload the blocking source. |
| Blocking inside `map` on the event loop | Ties up event-loop threads. | Isolate in an adapter or place `publishOn` properly. |
| `publishOn` after a blocking `map` | Switches threads too late. | Place before, or wrap in `fromCallable`. |
| `block()` inside WebFlux controllers | Blocks event loop and breaks lifecycle. | Return the publisher. |
| `Future.get()` inside `map` | Synchronously waits on an async future. | `fromFuture`/`fromCompletionStage`. |
| `subscribe()` inside services | Detaches request owner/context/errors. | Compose via `flatMap`/`then`. |
| Creating a scheduler per request | Exhausts threads and leaks resources. | Shared scheduler bean. |
| Adding `boundedElastic` with no cap | Shifts saturation into queues. | Admission, concurrency caps, quotas, deadlines. |
| Using `Schedulers.parallel()` for blocking HTTP/JDBC | Starves CPU workers. | Use `boundedElastic` or real async APIs. |
| Running already-reactive repositories on `boundedElastic` | Needless context switches without raising Server capacity. | Offload only blocking work. |
| Treating `Mono.timeout` as a guaranteed interrupt | Threads/sockets can remain held. | Set native timeouts inside the library. |
| Retrying the entire service many times | Repeats KV queries and external calls. | Scope conditional retries tightly. |
| Treating `flatMap(..., 4)` as an app-wide cap | Each request gets its own operator. | Shared bulkheads and quotas. |
| `collectList` on unbounded queries | Spikes RAM. | Query-side `LIMIT`, paging/streaming. |
| Treating `take(10)` as SQL++ `LIMIT` | Server still scans/sorts many docs. | `WHERE`/`ORDER BY`/`LIMIT` and indexes. |
| Trusting tenant from request headers | Risks cross-tenant data leaks. | Security context and authorization. |
| Using ThreadLocal instead of Reactor Context | Context lost/swapped on scheduler switches. | `ReactiveSecurityContextHolder`. |
| Treating two `flatMap` steps as a transaction | No all-or-nothing guarantee. | Transactions/outboxes if needed. |
| Treating cancel as mutation rollback | Couchbase may already have committed. | CAS/idempotency and outcome verification. |
| Testing only HTTP 200 | Misses event-loop blocking. | Scheduler tests, profiling, load tests. |

## 32. Practice Exercises

### Exercise A — `Mono.just` or `fromCallable`?

A synchronous HTTP library takes ~500 ms per call. A controller writes `return Mono.just(client.fetch())`. What is wrong?

**Answer:** `client.fetch()` executes immediately on the caller thread, potentially blocking the event loop before `Mono` is even built. Change it to `Mono.fromCallable(client::fetch).subscribeOn(boundedScheduler)` and configure a real native timeout inside the client.

### Exercise B — Is `defer` Enough?

Does replacing `Mono.just(client.fetch())` with `Mono.defer(() -> Mono.just(client.fetch()))` protect the event loop?

**Answer:** No. It only delays execution until subscription; if subscribed on the event loop, it still blocks. Offload to a scheduler or switch to a non-blocking API.

### Exercise C — `publishOn` Placement

A pipeline uses `repository.findById(id).map(c -> blockingScore(c)).publishOn(boundedElastic)`. Is the blocking isolated?

**Answer:** No. `map` runs before `publishOn`. Place scheduling before the blocking callback, or better yet isolate it inside `fromCallable`/`flatMap`.

### Exercise D — Keep Adding Threads?

A legacy client is slow due to a 10-slot connection pool. Will bumping `boundedElastic` threads from 10 to 200 reliably improve throughput?

**Answer:** No. It may only pile up more threads waiting on the connection pool, growing queues, RAM, and timeouts. Measure pool/queue/latency, enforce admission limits, and fix the bottleneck.

### Exercise E — Shared Concurrency

An endpoint uses `flatMap(gateway::lookup, 4)` under 100 concurrent HTTP requests. Is the app capped at four legacy calls total?

**Answer:** No. Each Flux has its own limit; use shared schedulers/bulkheads and instance/tenant quotas.

### Exercise F — Cancellation

A client closes their browser tab after a synchronous legacy call begins. Will `Mono.timeout` or cancel close the socket immediately?

**Answer:** No. You need native client socket/connect/read timeouts or verified API cancellation. Reactor cancellation is only a signal, not a guarantee blocking calls stop instantly.

### Exercise G — WebClient

An external REST service exposes standard HTTP APIs and requires no proprietary synchronous SDK. Between `WebClient` and `RestTemplate` wrapped in `boundedElastic`, which should you evaluate first?

**Answer:** Non-blocking `WebClient` when suitable, because it avoids holding worker threads during I/O. Still configure timeouts, retry budgets, and admission control.

### Exercise H — Future

A library already returns `CompletableFuture<RiskScore>`. Should you call `.get()` inside `fromCallable`?

**Answer:** No. Use Reactor's Future/CompletionStage adapter for your version to avoid tying up a thread just waiting on a Future.

### Exercise I — CPU-Bound

An image-processing step uses heavy CPU without I/O waits. Should you put it on `boundedElastic` by default just to make it "asynchronous"?

**Answer:** Not by default. That is a CPU workload; consider an appropriate scheduler like `parallel`/dedicated bounded workers or job offloading after measuring CPU and memory. Never use `parallel` for socket blocking.

### Exercise J — SQL++ Server-Side LIMIT

A query matches millions of customers, and WebFlux applies `.take(20)` before calling the legacy service. Is Couchbase guaranteed to scan only 20 documents?

**Answer:** No. `take` caps downstream items; use query-side `LIMIT`/`ORDER BY`/indexes and `EXPLAIN` to reduce server cost.

### Exercise K — Security Context

After `subscribeOn`, a blocking client reads the tenant from a `ThreadLocal` set in an HTTP filter. Is it guaranteed to read the right request's tenant?

**Answer:** No. The thread can differ; resolve tenant from reactive security context, authorize in the service layer, and pass verified data into the adapter.

### Exercise L — Timeouts and Retries

A legacy client times out after 2 seconds while the underlying socket stays hung for 30 seconds. Can `Mono.timeout(2s).retry(3)` solve this?

**Answer:** No. Old blocking calls can stay wedged on threads while new retries pile on. Configure native timeouts, concurrency budgets, backoff/jitter, and overall deadlines.

### Exercise M — Transactions

A service reads Couchbase, calls a legacy HTTP API to compute fees, and saves—all via `flatMap`. Is this a transaction across both systems?

**Answer:** No. `flatMap` only composes publishers; Couchbase transactions do not span external APIs. Design sagas/outboxes/idempotency/compensation if distributed atomicity is required.

### Exercise N — Auditing

A reactive entity save uses `@LastModifiedBy`. When schedulers switch threads, is `SecurityContextHolder.getContext()` guaranteed to return the right actor?

**Answer:** No. Use `ReactiveSecurityContextHolder`/`ReactiveAuditorAware` when genuinely supported by your Couchbase integration/version, or stamp explicitly server-side with a trusted actor.

### Exercise O — Testing

`StepVerifier.verifyComplete()` passes on `Mono.fromCallable`. Does that prove WebFlux is unblocked and the Couchbase cluster will not overload?

**Answer:** No. You also need scheduler thread tests, latency/queue metrics, WebFlux/Couchbase integration tests, and representative load tests.

### Pre-Production Checklist for WebFlux + Blocking Dependencies

| Question | Required evidence |
| --- | --- |
| Is the blocking library truly unavoidable? | Evaluated WebClient, reactive SDKs, and async APIs. |
| Are blocking calls wrapped in `fromCallable`/`fromRunnable`? | Zero execution before subscription. |
| Is `subscribeOn` placed properly? | Unit tests verifying execution threads. |
| Are blocking `map`s absent before `publishOn`? | Operator order review. |
| Are `block()`/`Future.get()`/`Thread.sleep()` absent in WebFlux? | Static checks, profiler, or BlockHound. |
| Is the scheduler shared cleanly across lifecycle? | Single bean disposed on shutdown. |
| Does the scheduler have thread/queue bounds? | Configured per Reactor release semantics. |
| Are shared admission and quotas in place? | Concurrency, queue wait, and rejection metrics. |
| Are timeouts configured inside the legacy library? | Native client connect/read/operation timeouts. |
| Is there an end-to-end deadline? | Covers queue wait, I/O, retries, and mapping. |
| Can cancellations leave calls still running? | Fault tests and in-flight metrics. |
| Do retries have budgets, backoff, and idempotency? | Never retry all errors or non-idempotent side effects. |
| Does Couchbase still use reactive APIs properly? | `ReactiveCouchbaseRepository`/Template/SDK. |
| Do SQL++ queries have server-side `LIMIT`/indexes? | Executed statements and `EXPLAIN`. |
| Are `collectList`/buffers bounded? | Memory bounds and bytes/row checks. |
| Is `flatMap` concurrency tuned? | Load tests per request and per instance. |
| Is tenant authorized before external calls? | Cross-tenant tests. |
| Are actor/tenant free from ThreadLocal reliance? | Reactor/Security Context tests. |
| Are CAS/TTL handled on updates after long waits? | Conflict and expiration tests. |
| Are transactions/outboxes used for multi-system side effects? | API integration and reconciliation tests. |
| Are event-loop, worker-pool, and SDK metrics collected? | p95/p99, saturation, and timeouts. |
| Are laziness and scheduler threads unit-tested? | `StepVerifier` + fake client tests. |
| Are WebFlux and Couchbase integration-tested? | Slow dependency stubs and DB fixtures. |
| Are overload runbooks and rollback configs ready? | Limits, retries, alerts, and deployment versions. |

## 33. Summary

**Non-blocking WebFlux works only when code running on the event loop avoids long blocking operations.** With Spring Data Couchbase, use `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate`, or the reactive SDK properly, returning publishers to WebFlux rather than calling `block()` or `subscribe()`. When a blocking library is unavoidable, **isolate only the blocking call** via `Mono.fromCallable`/`Mono.fromRunnable` and `subscribeOn(Schedulers.boundedElastic())` or a dedicated scheduler bounded by threads, queues, and admission control. `publishOn` differs from `subscribeOn`; placing scheduling in the wrong spot still blocks the event loop.

A solid adapter does more than switch threads: it requires **native timeouts, overall deadlines, concurrency/quotas, conditional retries, observability, and clear cancellation semantics**. At the same time, enforce SQL++ `WHERE`/`ORDER BY`/`LIMIT` and indexes on Couchbase rather than expecting `take`/`limitRate` to shrink server scans; carry tenant/actor safely via reactive context; and handle CAS, TTL, transactions, and idempotency on mutations. Only by verifying **Reactor schedulers, WebFlux latency, legacy worker saturation, and Couchbase KV/Query Service** together on representative data can you confirm the solution is truly stable and protects the cluster.
