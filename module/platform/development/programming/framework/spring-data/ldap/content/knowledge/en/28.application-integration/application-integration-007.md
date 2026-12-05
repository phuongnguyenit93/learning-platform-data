# Limiting Concurrency to Protect Connection Pools and the LDAP Server

An employee lookup API runs smoothly at around 20 requests per second. After integrating an admin portal, directory sync, and multiple shared services, traffic suddenly spikes to hundreds of requests. Spring WebFlux can still accept incoming HTTP requests, yet hundreds of `LdapTemplate.search(...)` or `LdapRepository.findById(...)` operations can simultaneously queue up waiting for a `DirContext`, opening connections, binding, searching, and awaiting results from the LDAP server. Latency climbs, timeouts appear, and the directory becomes overloaded.

The fix is not simply **increasing pool size or thread count**. In Spring Data LDAP, you must coordinate at least three limits: **how many operations the application allows concurrently**, **how many contexts/connections the pool can lend**, and **the capacity the LDAP server shares across all clients**. With WebFlux, there is also the worker/queue limit when offloading synchronous LDAP calls to `boundedElastic`.

This lesson belongs to the **Application Integration** chapter of the `SPRING_DATA_LDAP` module: accessing LDAP via repositories and `LdapTemplate`, mapping hierarchical entries to Java objects, understanding DNs/`objectClass`/schemas, CRUD, safe filters, connection security, and directory testing. This topic focuses on **limiting concurrency to protect pools and servers**, identifying where to shed load, and verifying that the application stays within its resource budget.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **concurrency**, **throughput**, **queue length**, **pool size**, **connection count**, and **timeout**.
- Explain why HTTP request concurrency, Reactor worker concurrency, and LDAP operation concurrency are **not automatically equal**.
- Choose **per-instance** LDAP limits based on the server budget and application replica count.
- Distinguish **native JNDI LDAP pooling**, Spring LDAP `PooledContextSource`/`PoolConfig`, and `Semaphore`-based admission control.
- Deliberately configure pool bounds `maxTotal`, `maxTotalPerKey`, `maxWaitMillis`, and validation.
- Write a limiter using `Semaphore.tryAcquire()` and `try/finally` to **fail fast** when capacity is exhausted.
- Use `Mono.fromCallable(...).subscribeOn(...)` in WebFlux without leaking permit lifecycles on cancellation.
- Recognize that `flatMap(..., concurrency)` bounds **a single pipeline**, not the entire application.
- Handle **503/429**, backpressure, bulkheads, bounded retries, and read/write workload isolation.
- Design metrics and load tests proving the app respects bounds and avoids deadlocks.
- Protect TLS, LDAP ACLs, principals, and sensitive data when using connection pools.

## 2. Scenario: Three Layers That Can Overload Independently

Consider a Spring Boot application exposing APIs:

```text
GET /api/people/{uid}
GET /api/groups/{cn}/members
PUT /api/groups/{cn}/members/{uid}
```

A single request may trigger one or multiple LDAP operations. Under rising load, bottlenecks emerge at different places:

```mermaid
flowchart TD
    H["HTTP clients / WebFlux"] --> Q["HTTP queue / rate limit"]
    Q --> W["Worker executing blocking LDAP call"]
    W --> A["Admission limiter: max N concurrent operations"]
    A --> P["Spring LDAP ContextSource / DirContext pool"]
    P --> C["LDAP TCP/TLS connections"]
    C --> D[("LDAP server: CPU / search / ACL / index")]
    D --> R["LDAP response"]
```

| Layer | Resource to Protect | Overload Symptom | Appropriate Mitigation |
|---|---|---|---|
| HTTP ingress | Pending requests and web server resources | Growing pending requests, 5xx or high latency | Rate limiting, request timeouts, bounded queues |
| Worker/scheduler | Threads performing blocking I/O | Growing worker queue, rejected tasks | Dedicated bounded scheduler |
| Admission limiter | LDAP operations from **one instance** | Permits exhausted, rejecting excess load | `Semaphore`/bulkhead |
| `ContextSource` pool | Borrowed and waiting `DirContext` instances | Active pool hits ceiling, waiters climb | Total/per-key limits, max wait, validation |
| LDAP transport | Sockets/TLS/bind | Connection refusals, TLS timeouts | Proper connection reuse, connect timeout |
| LDAP server | Query workers, CPU, RAM, indexes, I/O | Rising search latency, busy/unavailable | Efficient queries, capacity budget, server tuning |
| Directory topology | Replicas and distinct nodes | Hot nodes, replication lag | Controlled load distribution, per-node metrics |

**No single limit solves every layer.** A pool size caps contexts created by that pool, but does not prevent thousands of requests from queuing ahead of it. Conversely, an in-JVM semaphore does not automatically cap other instances hitting the same server.

### 2.1. Two Measurements Not to Confuse

- **Concurrency:** the number of LDAP operations executing or waiting for responses at a given instant.
- **Throughput:** the number of operations completed per unit of time, e.g., operations/second.

A directory handling more concurrent operations does **not necessarily** finish more operations. Once the server saturates, raising concurrency usually drives up **wait times and errors** before throughput increases.

## 3. From HTTP Request to LDAP Operations: Not a One-to-One Ratio

For example, `GET /api/people/lan` might perform:

```text
HTTP request
  ├─ 1 LDAP search finding person by uid
  ├─ 1 LDAP lookup manager
  └─ 1 LDAP search groups with member=LanDN
```

Those three LDAP operations may run sequentially or concurrently. If one HTTP request triggers **three parallel searches**, 30 HTTP requests can generate nearly 90 LDAP operations if unbounded.

Conversely, a single LDAP `search` returning 500 entries is still **one main LDAP request**, yet consumes far more CPU, bandwidth, and context hold time than a small search.

Counting only **HTTP connections** is insufficient to measure LDAP load. Track:

- Operation type: `search`, `lookup`, `modifyAttributes`, `bind`, `unbind`.
- Search base/scope/filter *category* (never use personal data as metric labels).
- Active operations in flight.
- Duration each operation holds a permit/context.
- Result counts and server-enforced limits.
- Fan-out factor and extra attempts from retries.

## 4. Estimating the Concurrency Budget

Suppose the backend directory sustains around **80 concurrent operations** within the measured SLA threshold. After reserving capacity for operational jobs and other apps, the engineering team allocates **60 slots** to an application running **5 instances**.

```text
App budget:         60 concurrent operations
Instance count:      5
Theoretical limit:  60 / 5 = 12 operations / instance
```

For safety margin, start at **8 operations / instance**, then measure and tune. **12 is not a universal rule**; these numbers illustrate the reasoning and must be validated against your real directory.

Account for:

- Replica count at **maximum autoscaling**, not just current scale.
- Other applications and batch jobs sharing the same LDAP endpoint.
- Multiple LDAP replicas and how the load balancer actually distributes traffic.
- Different resource costs across complex searches, simple lookups, and modifies.
- LDAP transactions holding contexts longer than single operations.
- Connection validation overhead and health-check probes.

A sound budget is a **monitored limit**, not a "golden constant" copied across systems.

### 4.1. Little's Law: Arrival Rate and Processing Time

Approximate relationship in a steady-state system:

```text
L ≈ λ × W
```

Where:

- `L`: average number of concurrent operations in the system.
- `λ`: completed operations per second.
- `W`: average time an operation spends in the system (seconds).

Example: 100 operations/second with an average execution time of 0.12 seconds yields roughly **12 concurrent operations** under that approximation.

However, this is only an **average**. During traffic bursts, slow searches, or high p95/p99 tail latency, concurrent load can spike far higher. Use load tests and quantiles to size headroom rather than treating the formula as proof the server can handle the peak.

## 5. Pool and Limiter: Three Distinct Mechanisms

| Mechanism | Scope | Main Bound | What It Does Not Guarantee |
|---|---|---|---|
| **Native JNDI pooling** | JNDI provider/JVM, keyed by connection identity | Connections in the Java pool | No global bulkhead across callers/tenants; TLS/StartTLS limitations |
| **Spring LDAP `PooledContextSource`** | A wrapped `ContextSource` in Spring | Borrowable `DirContext` count, wait, validation | Does not bound queued HTTP tasks outside the pool |
| **Application `Semaphore`** | Calls passing through a limiter bean in one JVM | Concurrently admitted domain/LDAP operations | Does not protect the server from other instances |
| **Reactor scheduler** | Tasks scheduled on a Scheduler | Threads and queued tasks | Unaware of LDAP server or pool budgets |
| **API gateway rate limit** | Caller/route/tenant per policy | Requests/second or burst | Does not directly mirror downstream LDAP operation counts |

**The pool solves resource reuse; the limiter governs admission to begin using the resource.** You usually need both.

### 5.1. Why a Pool with max=12 Is Not Enough

If the pool allows at most 12 contexts and 200 concurrent tasks call `getReadOnlyContext()`:

- 12 tasks hold active contexts.
- 188 tasks block waiting on the pool or queue upstream.
- Blocked threads cannot serve other work.
- HTTP timeouts may already expire while workers are still stuck waiting.
- The outcome is **queue-induced resource exhaustion**, even though active pool contexts never exceeded 12.

A limiter can **reject immediately** once 8 slots are occupied, keeping thread pools and queues small and protecting latency for in-flight requests. Intentionally shedding a portion of excess traffic beats dragging the entire system into prolonged congestion.

## 6. Spring LDAP Pooling: Pick the Right API and Version

Spring LDAP supports framework-level pooling via `PoolingContextSource` or the **Commons Pool 2** variant `PooledContextSource`, depending on your module/version.

Key classes to know:

| Class | Package | Notes |
|---|---|---|
| `LdapContextSource` | `org.springframework.ldap.core.support` | Underlying factory creating real contexts |
| `PoolingContextSource` | `org.springframework.ldap.pool.factory` | Legacy pooling based on Commons Pool 1 |
| `PooledContextSource` | `org.springframework.ldap.pool2.factory` | Pooling based on Commons Pool 2 |
| `PoolConfig` | `org.springframework.ldap.pool2.factory` | Total, per-key, wait, and validation limits |
| `DefaultDirContextValidator` | `org.springframework.ldap.pool2.validation` | Validates pooled contexts before use, if enabled |
| `LdapTemplate` | `org.springframework.ldap.core` | Executes LDAP search/modify via `ContextSource` |

Examples in this lesson use **`PooledContextSource`/`PoolConfig` from Spring LDAP pool2**. Ensure the `pool2` module and Commons Pool 2 are present for your actual dependencies/version; never mix legacy `PoolingContextSource` classes with `pool2` `PoolConfig` in the same configuration.

### 6.1. Pool Keyed by Context Type

Spring LDAP pool2 separates read-only and read-write contexts by key/context type. Important parameters:

- `maxTotal`: **overall** ceiling of objects in the pool across all keys.
- `maxTotalPerKey`: ceiling for **each** context type.
- `maxIdlePerKey` and `minIdlePerKey`: idle context retention policy.
- `blockWhenExhausted`: whether borrowers wait when the pool is full.
- `maxWaitMillis`: maximum wait time to borrow an object when exhausted.
- `testOnBorrow`/`testWhileIdle`: whether to validate context health.

For example, `maxTotal=12` and `maxTotalPerKey=8` does **not** mean 20 combined read/write slots. The overall cap remains 12, with at most 8 per key. Set both an **overall limit** and **per-key limits** so heavy reads cannot starve writes.

### 6.2. Java Configuration with LDAPS

```yaml
app:
  directory:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: uid=svc-directory,ou=service-accounts,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
```

Illustrative Spring configuration:

```java
import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration
public class DirectoryPoolConfiguration {

    @Bean("rawLdapContextSource")
    LdapContextSource rawContextSource(
            @Value("${app.directory.url}") String url,
            @Value("${app.directory.base}") String base,
            @Value("${app.directory.bind-dn}") String bindDn,
            @Value("${app.directory.bind-password}") String secret) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(secret);

        // Do not enable JNDI native pooling inside a Spring pool.
        source.setPooled(false);

        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "1500",
            "com.sun.jndi.ldap.read.timeout", "3000"
        ));

        return source;
    }

    @Bean("pooledLdapContextSource")
    PooledContextSource pooledContextSource(
            @Qualifier("rawLdapContextSource") ContextSource raw) {

        PoolConfig config = new PoolConfig();
        config.setMaxTotal(12);
        config.setMaxTotalPerKey(8);
        config.setMaxIdlePerKey(4);
        config.setBlockWhenExhausted(true);
        config.setMaxWaitMillis(250);
        config.setTestOnBorrow(true);

        PooledContextSource pool = new PooledContextSource(config);
        pool.setContextSource(raw);
        pool.setDirContextValidator(
            new DefaultDirContextValidator()
        );

        return pool;
    }

    @Bean("ldapTemplate")
    LdapTemplate ldapTemplate(
            @Qualifier("pooledLdapContextSource")
            ContextSource pooled) {
        return new LdapTemplate(pooled);
    }
}
```

**Reading the configuration accurately:**

1. The underlying `LdapContextSource` holds the LDAP URL, base, bind identity, and JNDI timeouts.
2. `PooledContextSource` wraps **that underlying source**, managing borrowed/returned `DirContext` objects.
3. `LdapTemplate` uses the **pooled source** rather than bypassing it with `new LdapTemplate(raw)`.
4. `maxTotal=12` caps total pooled objects; `maxTotalPerKey=8` caps each context type.
5. `maxWaitMillis=250` limits borrow wait time when exhausted (milliseconds), not search execution time.
6. `testOnBorrow=true` validates contexts before handing them out; validation has its own **LDAP operation cost**.
7. The pool bean must be closed/destroyed by the Spring lifecycle on shutdown.

Values `12/8/250/1500/3000` are **illustrative figures requiring load testing**, not defaults for blanket production use. Verify your `PoolConfig`/Spring LDAP version and how Spring Boot auto-configuration creates `ContextSource`/`LdapTemplate` so you do not end up running two pools side by side.

### 6.3. Validation Is Not "Free"

`DefaultDirContextValidator` checks context health with a small LDAP search. With `testOnBorrow=true` under high traffic, **every borrow** adds extra directory work. That catches broken connections early while increasing latency and load.

Evaluate with real data:

- Does the pool frequently encounter stale connections after idle periods?
- Do the LDAP server and ACLs permit the required validation search?
- What percentage of total context borrow time goes to validation latency?
- Should `testWhileIdle` and less frequent eviction checks replace testing every borrow?
- When validation fails, does the pool evict the bad context and recreate a healthy one cleanly?

Do not turn on every validation flag blindly at once.

## 7. Native JNDI Pooling Does Not Replace Admission Control

`AbstractContextSource.setPooled(true)` activates **built-in JNDI LDAP pooling**. Oracle's JNDI provider exposes JVM system properties such as:

```text
-Dcom.sun.jndi.ldap.connect.pool.maxsize=12
-Dcom.sun.jndi.ldap.connect.pool.prefsize=4
-Dcom.sun.jndi.ldap.connect.pool.timeout=60000
```

Read these carefully:

- These are **JVM system properties** for JNDI pooling, not `application.yml` properties for every pool type.
- `maxsize` applies per **connection identity**, not as a hard global cap across every connection/credential in the JVM.
- `com.sun.jndi.ldap.connect.timeout` can bound how long callers wait for a pooled connection when the native pool is full; without it, callers can wait indefinitely.
- Native JNDI pooling has limitations around validation, customization, and connection state.

**Important security note:** per Spring LDAP documentation, enabling `setPooled(true)` is **unsuitable for TLS connections in the documented scenarios**, and Oracle warns against pooling contexts whose connection state changes after creation, such as **StartTLS** or changing principals. Never combine native JNDI pooling with StartTLS or dynamic rebinds without verifying exact behavior and security guarantees.

In this lesson's example, we choose `PooledContextSource` for explicit context lifecycle management, keep `setPooled(false)` on the raw source, and use LDAPS with a configured truststore. Do not enable Spring pool2 and native JNDI pooling together by default.

## 8. Semaphore: Shedding Excess Load Before Touching the Pool

`Semaphore` is a simple way to cap **how many operations enter** a section of code. Placing the limiter in a Spring singleton bean and routing all LDAP services through it establishes a shared ceiling within the JVM.

### 8.1. Fail-Fast Limiter Without Waiting

```java
import java.util.Objects;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class LdapOperationLimiter {

    private final Semaphore permits;

    public LdapOperationLimiter(
            @Qualifier("ldapPermits") Semaphore permits) {
        this.permits = permits;
    }

    public <T> T execute(Supplier<T> operation) {
        Objects.requireNonNull(operation);

        if (!permits.tryAcquire()) {
            throw new DirectoryBusyException(
                "LDAP capacity temporarily exhausted"
            );
        }

        try {
            return operation.get();
        } finally {
            permits.release();
        }
    }

    public void executeVoid(Runnable operation) {
        execute(() -> {
            operation.run();
            return null;
        });
    }
}

class DirectoryBusyException extends RuntimeException {
    DirectoryBusyException(String message) {
        super(message);
    }
}
```

Creating the permit bean:

```java
import java.util.concurrent.Semaphore;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class DirectoryCapacityConfig {

    @Bean("ldapPermits")
    Semaphore ldapPermits() {
        return new Semaphore(8);
    }
}
```

**Effects:**

- At most **8 calls hold permits** from this limiter inside one application instance.
- Once permits are exhausted, new calls **are rejected immediately** without queuing on the semaphore.
- `finally` releases the permit whether the operation returns normally or throws an exception.
- Avoids holding threads in `tryAcquire(timeout)` or deep waiting queues.
- This is a **per-JVM** cap; with multiple pods, each pod has its own semaphore.
- If another service bypasses the limiter and calls `LdapTemplate` directly, this ceiling **cannot protect those calls**.

Never instantiate `new Semaphore(8)` **per request**: each request would get its own eight permits, rendering the limiter useless. The bean must have singleton scope.

### 8.2. Why Release Inside finally?

Wrong:

```java
permits.acquire();
ldapTemplate.search(query, mapper);
permits.release(); // If search throws an exception: permit leak!
```

Right:

```java
if (!permits.tryAcquire()) {
    throw new DirectoryBusyException("Busy");
}
try {
    return ldapTemplate.search(query, mapper);
} finally {
    permits.release();
}
```

Never release if **acquire did not succeed**; never release twice. If permits leak across a burst of errors, the application runs out of slots even after the directory recovers.

### 8.3. Is Fairness Necessary?

`new Semaphore(8, true)` enables fairer ordering for threads **waiting** on a permit. However, zero-timeout `tryAcquire()` can still barge and acquire immediately regardless of fairness per the JDK API. In a **fail-fast** design, never claim `fair=true` guarantees FIFO request ordering.

When FIFO queuing or bounded waiting is required, use an explicit bounded queue with clear policy rather than relying on semaphore fairness when callers only call `tryAcquire()` once.

## 9. Attaching the Limiter to Spring Data LDAP Access Paths

Synchronous service using `LdapTemplate`:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class LimitedPersonDirectory {

    private final LdapTemplate ldap;
    private final LdapOperationLimiter limiter;

    public LimitedPersonDirectory(
            LdapTemplate ldap, LdapOperationLimiter limiter) {
        this.ldap = ldap;
        this.limiter = limiter;
    }

    public Optional<String> displayNameOf(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }

        return limiter.execute(() -> {
            LdapQuery q = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

            List<String> names = ldap.search(
                q,
                (AttributesMapper<String>) attrs ->
                    attrs.get("cn").get().toString()
            );

            if (names.size() > 1) {
                throw new IllegalStateException(
                    "Non-unique uid in configured search scope"
                );
            }

            return names.isEmpty()
                ? Optional.empty()
                : Optional.of(names.get(0));
        });
    }
}
```

In this example:

- Base DN `ou=people` is **relative** to `ContextSource.base`, e.g., `dc=example,dc=org`.
- `LdapQueryBuilder` constructs a safe filter without concatenating `uid` into a raw LDAP filter.
- The limiter acquires before the LDAP call and releases only after `search` completes.
- `Optional.empty()` means the search **succeeded with no matches**, not overload.
- `DirectoryBusyException` signals **admission rejected**; LDAP `CommunicationException`/`NameNotFoundException` are handled separately.

**The same applies to repositories:** `limiter.execute(() -> repository.findById(dn))` or repository query methods. What matters is that **every protected LDAP access path** routes through a unified limiter.

### 9.1. When One Business Operation Performs Multiple LDAP Calls

A group-transfer service removes a member from group A and adds them to group B. Two ways to bound it:

1. **Limit the whole workflow:** acquire one permit before the synchronous LDAP calls and release when the workflow completes. Fits when you want to cap concurrent LDAP workflows and avoid holding permits across external I/O.
2. **Limit each operation:** each search/modify acquires separately, suitable for independent operations, though you must guard against fan-out and contention.

Never nest **two limiters backed by the same semaphore**:

```java
limiter.execute(() ->
    innerService.alsoCallsLimiter()
);
```

Limiters are **not reentrant**. With one remaining permit, the inner call gets rejected (or deadlocks if blocking). Place admission at **one agreed boundary**, never nesting the same semaphore arbitrarily.

When using Spring LDAP compensating transactions, the permit should cover the **entire scope while the service holds the context** if you need to bound active pool-holding transactions. The `@Transactional` boundary must run through a Spring proxy with properly configured `ContextSourceTransactionManager`/`TransactionAwareContextSourceProxy`; this remains client-side compensation, not multi-entry ACID.

## 10. Defining Overload Policy: Reject, Wait, or Queue?

Not every API should share the same policy.

| Policy | When Full | Pros | Risks |
|---|---|---|---|
| **Fail fast** – `tryAcquire()` | Reject immediately | Prevents long queues; lowers tail latency | Rejects a portion of requests during bursts |
| **Bounded wait** – `tryAcquire(timeout)` | Wait up to short deadline | Absorbs tiny bursts | Holds thread while waiting; consumes SLA budget |
| **Bounded queue** | Wait in capped queue | Can smooth brief spikes | If queue grows, requests time out before running |
| **Unbounded queue** | Wait indefinitely | Almost never rejects upfront | **Dangerous:** builds up RAM, latency, timeouts |
| **Drop/bulkhead** | Reject or degrade features | Keeps core features stable | Requires clear policy and telemetry |

Example using timed acquisition:

```java
boolean admitted;
try {
    admitted = permits.tryAcquire(
        100, java.util.concurrent.TimeUnit.MILLISECONDS
    );
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new DirectoryBusyException(
        "Interrupted while waiting for LDAP capacity"
    );
}

if (!admitted) {
    throw new DirectoryBusyException("LDAP busy");
}

try {
    return blockingOperation.get();
} finally {
    permits.release();
}
```

In WebFlux, **never wait for a permit on the event loop**. If using a timed wait, the entire operation must run on a suitable blocking worker and the wait duration must fit inside the overall timeout budget.

**Practical recommendation:** start with fail-fast and introduce a short bounded wait only when metrics prove it improves outcomes without building an uncontrolled backlog.

## 11. HTTP Responses: 503 Differs from 429 and 404

When the LDAP limiter rejects a request, never return `404` as if the employee does not exist.

| Case | Meaning | Typical HTTP Status |
|---|---|---|
| UID absent in successful search | Resource does not exist per search | `404 Not Found` |
| Malformed input | Invalid request | `400 Bad Request` |
| Caller/tenant exceeded **their own quota** | Rate-limited per caller policy | `429 Too Many Requests` |
| **App-wide** LDAP limiter exhausted | Backend capacity overloaded | `503 Service Unavailable` |
| LDAP server disconnected / unavailable | Dependency failure | `503` or `502` per API gateway |
| Schema/ACL error on write | Invalid operation / insufficient rights | Per domain and security policy; do not confuse with busy |
| Configured search base missing | Configuration/namespace error | `500`/`503` per operations policy |

Spring Web controller advice example:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class DirectoryOverloadAdvice {

    @ExceptionHandler(DirectoryBusyException.class)
    ResponseEntity<ProblemDetail> overloaded() {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Directory capacity is temporarily exhausted"
        );

        return ResponseEntity.status(
            HttpStatus.SERVICE_UNAVAILABLE
        ).body(body);
    }
}
```

You may add `Retry-After` **if** the system provides a sensible backoff window rather than a fixed number that synchronizes retries into a thundering herd. Never expose LDAP server IPs, bind DNs, pool sizes, or directory topology to unauthorized clients.

### 11.1. Avoid Synchronized Immediate Retries

If 100 clients receive `503` and retry immediately, traffic **compounds** into a *retry storm*. For read requests:

- Use exponential backoff with jitter.
- Cap retry attempts and total deadline.
- Retry only errors classified as transient.
- Do not retry if the caller canceled or the deadline expired.

For writes like `modifyAttributes`, a client cannot tell whether the previous request already applied if the connection dropped. **Never blindly retry** write operations; rely on idempotency and LDAP state reconciliation.

## 12. WebFlux: Bridging Blocking LDAP to boundedElastic

Spring Data LDAP repositories and `LdapTemplate` are **synchronous APIs**. Calling them directly on the Netty event loop blocks the thread.

Wrong:

```java
// LdapTemplate already ran before Mono was created.
Optional<String> name = directory.displayNameOf(uid);
return Mono.justOrEmpty(name);
```

Right:

```java
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Component
public class ReactivePersonGateway {

    private final LimitedPersonDirectory blocking;

    public ReactivePersonGateway(LimitedPersonDirectory blocking) {
        this.blocking = blocking;
    }

    public Mono<String> displayNameOf(String uid) {
        return Mono.fromCallable(
                () -> blocking.displayNameOf(uid).orElse(null)
            )
            .subscribeOn(Schedulers.boundedElastic());
    }
}
```

Both `directory.displayNameOf` and **`tryAcquire` inside the limiter** run upon subscription on the worker, not on the event loop when creating the publisher.

If the pool/scheduler is overloaded, operations are rejected per policy; if the filter matches nothing, `Mono.fromCallable` completes empty due to `null`; if LDAP throws an exception, the pipeline emits an error.

### 12.1. Why Must the Permit Be Released Inside the Callable?

A notable lifecycle bug:

```java
// ERROR-PRONE: holding permit outside Callable and
// letting doFinally(...) release when subscription cancels.
Mono.fromCallable(() -> ldapTemplate.search(...))
    .subscribeOn(Schedulers.boundedElastic())
    .doFinally(signal -> permits.release());
```

If the subscription times out or cancels while JNDI is **still waiting on a response**, `doFinally` can run before the blocking operation actually finishes. The limiter thinks a slot opened up and **admits another operation**, exceeding real concurrency limits.

Better approach:

```java
return Mono.fromCallable(() ->
        limiter.execute(() ->
            ldapTemplate.search(query, mapper)
        )
    )
    .subscribeOn(Schedulers.boundedElastic());
```

Here `execute(...)` acquires and releases **along the same synchronous Java call path** as the JNDI call, and `finally` releases only after the call returns or throws. Canceling the Reactor subscription **never causes the permit to be released prematurely**.

**Caveat:** if blocking I/O hangs forever, the permit is never released either. That is why JNDI connect/read timeouts and pool borrow wait limits are mandatory. A limiter does not replace timeouts.

### 12.2. boundedElastic Is Not an Application-Wide LDAP Ceiling

`Schedulers.boundedElastic()` caps backing threads and queues, yet it is shared across many blocking tasks in the application. Reactor also lets you create a dedicated scheduler:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Configuration
class LdapSchedulerConfiguration {

    @Bean(name = "ldapBlockingScheduler", destroyMethod = "dispose")
    Scheduler ldapBlockingScheduler() {
        return Schedulers.newBoundedElastic(
            10,   // illustrative threadCap
            100,  // queuedTaskCap per Reactor version semantics
            "ldap-blocking"
        );
    }
}
```

`queuedTaskCap` caps **queued tasks per backing thread** according to the referenced Reactor version's Javadoc — **not a global system-wide queue limit of 100 tasks**. Do not treat this scheduler as an exact global admission policy.

A thread cap of 10 slightly above 8 LDAP permits gives breathing room for overhead tasks; however, no universal `threadCap = permits` formula always holds. Choose values from profiling and LDAP latency. Always dispose custom schedulers on shutdown; never dispose the shared `Schedulers.boundedElastic()`.

### 12.3. FlatMap Concurrency Is Only Local

`Flux.flatMap(mapper, concurrency)` limits how many inner publishers are subscribed concurrently within **one pipeline**:

```java
import java.util.List;
import reactor.core.publisher.Flux;

public Flux<String> findNames(
        List<String> uids,
        ReactivePersonGateway gateway) {

    return Flux.fromIterable(uids)
        .flatMap(gateway::displayNameOf, 4);
}
```

`4` limits **active inner subscriptions in this pipeline**; it does not restrict the entire application to 4 LDAP searches. If 50 HTTP requests each run this pipeline concurrently, potential concurrency is far higher.

You still need an **instance-wide singleton limiter** at the LDAP service to guard against concurrent requests. `flatMap(..., 4)` remains valuable to stop one request from fanning out and monopolizing the shared budget.

## 13. Special Attention: When the Event Loop or HTTP Client Cancels

Suppose:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant W as WebFlux
    participant B as boundedElastic
    participant L as LDAP server
    C->>W: GET /api/people/lan
    W->>B: Schedule LDAP Callable
    B->>B: Acquire semaphore permit
    B->>L: LDAP Search (blocking)
    C--xW: Client cancel / HTTP timeout
    W->>B: Cancel subscription
    Note over B,L: JNDI call may still be running
    L-->>B: Search result or provider timeout
    B->>B: finally: release permit
```

**Reactor cancellation does not guarantee the LDAP server stopped working** or that the blocked thread was interrupted cleanly. Releasing the permit immediately upon HTTP cancellation risks exceeding your concurrency budget.

Similarly, `.timeout(Duration.ofSeconds(2))` on a publisher only sets a **Reactor observation deadline**. It does not replace `com.sun.jndi.ldap.read.timeout`, pool borrow timeouts, or server-side timeouts.

## 14. Timeouts Across Different Layers

| Deadline | Parameter / Tool | What It Bounds |
|---|---|---|
| Waiting to borrow from Spring LDAP pool | `PoolConfig.setMaxWaitMillis(...)` | Wait time for a pooled `DirContext` |
| Establishing LDAP/JNDI connection | `com.sun.jndi.ldap.connect.timeout` | TCP connect, plus native pool wait depending on provider |
| Waiting for LDAP response | `com.sun.jndi.ldap.read.timeout` | Wait time for an LDAP response inside the JNDI provider |
| Waiting for admission | `Semaphore.tryAcquire(...)` | Max wait for a permit (if not fail-fast) |
| Scheduling on `boundedElastic` | Thread/queue limits | Scheduler queuing delay; not a read timeout |
| Reactor pipeline | `Mono.timeout(Duration)` | Deadline for publisher to emit expected signals |
| HTTP gateway | Proxy/application timeout | Total HTTP request budget |

One timeout can fire before another. For provider-specific JNDI properties, verify JDK/LDAP provider version and real TLS/referral/pool behavior. Layers do not add up to a hard promise that the entire request halts at the exact sum of milliseconds.

### 14.1. Timeout Budgets Must Align

Example target HTTP latency under 2 seconds:

```text
admission:            0 ms (fail fast)
scheduler queue:      must stay low and bounded
pool borrow:          max 150 ms
JNDI connect:         max 500 ms
JNDI read:            max 1200 ms
Reactor HTTP budget:  2000 ms
```

These numbers are an **illustrative budget breakdown**, not a hard runtime guarantee, since DNS/TLS, multiple LDAP calls, network jitter, validation, retries, and queuing add overhead. Measure both **wait time** and **context hold time**.

If HTTP times out at 2 seconds while JNDI waits 30 seconds, users see failed requests while workers and permits stay pinned, creating secondary overload.

## 15. Relationship Between Pools and Transactions

An LDAP transaction can span multiple operations and **hold a context** longer than a single search. With Spring LDAP compensating transaction support:

```text
Service @Transactional
  -> LDAP search checking group
  -> LDAP Modify group A
  -> LDAP Modify group B
  -> commit / attempt compensation on error
```

When `ContextSourceTransactionManager` and `TransactionAwareContextSourceProxy` are configured, the manager and template must target the **same ContextSource**. With pooling, the topology to verify is:

```mermaid
flowchart TD
    S["@Transactional service"] --> TM["ContextSourceTransactionManager"]
    S --> LT["LdapTemplate"]
    LT --> PX["TransactionAwareContextSourceProxy"]
    TM --> POOL["PooledContextSource"]
    PX --> POOL
    POOL --> RAW["LdapContextSource"]
    RAW --> LDAP[("LDAP server")]
```

This architectural diagram must be verified against your actual Spring LDAP version; it is not already wired into the earlier pool configuration example.

**Important distinctions:**

- Pool caps protect borrowed context counts, yet long transactions hold permits/contexts longer.
- If a semaphore is acquired **inside** a transactional method and released right before the method returns while commit/rollback happens in the proxy **after** return, the permit may release before cleanup/compensation finishes.
- To bound the **entire transaction lifecycle**, have an **outer admission service** invoke an **inner transactional bean** through its Spring proxy so `finally` releases after the transaction interceptor finishes.
- Never call `@Transactional` methods via `this.method()` expecting transaction AOP to run.
- Never hold transactions open across external HTTP calls, user prompts, or long jobs.

### 15.1. Outer Limiter and Inner Transaction

Java boundary structure:

```java
@Service
class LimitedMembershipFacade {

    private final LdapOperationLimiter limiter;
    private final MembershipTransactionalService transactionService;

    LimitedMembershipFacade(
            LdapOperationLimiter limiter,
            MembershipTransactionalService transactionService) {
        this.limiter = limiter;
        this.transactionService = transactionService;
    }

    public void transfer(
            Name fromGroup,
            Name toGroup,
            Name memberDn) {

        limiter.executeVoid(() ->
            transactionService.transfer(
                fromGroup, toGroup, memberDn
            )
        );
    }
}
```

`MembershipTransactionalService` is a **separate bean** with a public `transfer(...)` method annotated with `@Transactional(transactionManager="ldapTxManager")` and proper Spring LDAP transaction-aware wiring. The outer limiter spans the entire call through the transaction proxy, including commit/rollback compensation.

**Never enforce the same instance's semaphore at both layers** if the inner transactional service also acquires the same permit; that invites spurious rejections or deadlocks. Pick one clear owner of the limit.

## 16. Optimize LDAP Searches Too, Not Just Request Counts

An overly broad filter still creates heavy load even with only a few concurrent operations.

Better direction:

```java
LdapQuery q = query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn")
    .countLimit(100)
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid);
```

This example narrows the base, requests only two attributes, and sets an entry cap via `LdapQueryBuilder.countLimit(int)`. Do not infer from `countLimit(100)` that the query always returns 100 items or that the directory sorts/paginates results.

Key practices:

- Pick the smallest **base DN and search scope** meeting business needs.
- Use selective filters; avoid `(objectClass=*)` across the whole tree for routine requests.
- Fetch only needed attributes; skip photos/binary blobs or full attribute sets if unused.
- Verify LDAP server indexes for common query attributes like `uid`, `member`, and `mail`.
- Configure size/time limits and handle `sizeLimitExceeded`/`timeLimitExceeded` without treating partial results as complete.
- For group membership, prefer querying `member=UserDN` rather than loading all groups and filtering client-side.
- When pagination is needed, use directory-compatible LDAP paged results controls; `Flux.fromIterable(list)` does not provide server-side backpressure.
- Avoid N+1 fan-out lookups for managers/members per entry when queries can be redesigned or consolidated.

**Query efficiency and concurrency limits reinforce each other.** Slow queries hold permits longer, cutting throughput and increasing rejections.

## 17. Separating Read and Write Workloads to Prevent Starvation

A directory sync reading tens of thousands of people can starve a provisioning API trying to modify group memberships for contexts.

Two kinds of bounds:

1. **One global ceiling** protecting the backend, e.g., 10 concurrent operations.
2. **Per-class budgets** stopping bulk reads from monopolizing slots, e.g., max 4 for read-heavy jobs while reserving capacity for interactive writes.

However, do not create separate limiters each holding 10 slots, because combined concurrency can hit 20 and blow the budget.

A structured approach:

```text
Global LDAP permits = 10
  ├── Batch read sublimit = 4
  ├── Interactive read sublimit = 8
  └── Write sublimit = 3
```

Each operation must acquire a **global permit** and its class sublimit in a strict acquisition/release order, or use a centralized admission coordinator. Sublimits **do not sum to the global limit**. With multiple semaphores, handle failure to acquire the second permit by immediately releasing the first.

If that becomes too complex, use separate queues/workers with pre-allocated total budgets or a bulkhead library with unified configuration and metrics.

### 17.1. Do Not Confuse Read-Only Contexts with Read-Only ACLs

`ContextSource.getReadOnlyContext()` and `getReadWriteContext()` select an appropriate context for the operation, without enforcing authorization policies themselves. The LDAP ACL of the **bind identity** still governs which entries and attributes may be read or modified.

Different reader/writer principals may require separate pools; avoid sharing one pooled context across dynamically changing principals without clear identity partitioning.

## 18. Multi-Instance: Per-Pod Limits Alone Are Not Enough

Example:

```text
Pool maxTotal:        12 / pod
Semaphore permits:     8 / pod
Pod count:             5
Potential operations: 5 × 8 = 40
```

When Kubernetes autoscales to 12 pods:

```text
12 × 8 = 96 potential operations
```

If the LDAP server only allocates 60 concurrent operations to this app, a **per-pod setting that worked at 5 pods now breaches capacity**.

Mitigations:

- Size limits using **maximum pod count** or adjust permits dynamically with autoscaling.
- Use distributed admission/rate limiting when cluster-wide caps are required, accounting for coordinator latency and failure modes.
- Configure connection/operation limits on the LDAP server or proxy as a **secondary defense layer**, not the sole flow-control mechanism.
- Isolate batch and interactive HTTP workloads with dedicated quotas.
- Measure concurrency **per LDAP server node**; load balancing may be uneven.
- Leave headroom for system jobs, LDAP authentication, and other services.

Avoid turning a distributed coordinator into a single point of failure. Per-JVM limits remain valuable to **fail safe** even if the distributed control plane degrades.

## 19. Security and Pooling: Never Reuse the Wrong LDAP Identity

Pooling introduces risk when contexts are created with per-request changing identities or authentication methods. Spring LDAP documentation notes that `PoolingContextSource` assumes contexts of the same type share a consistent authentication environment. Wrapping a source whose `AuthenticationSource` switches principals per thread can cause pooled contexts to be reused with the **previous user's credentials**.

**Never use one service-account pool for dynamic per-user binds** unless the pool genuinely partitions by identity and is explicitly supported and verified by the framework.

Common safe pattern:

- Run application searches through **one least-privilege service account** in a stable pool.
- Run user authentication through a **dedicated, controlled bind flow** that never reuses connections across principals unsafely.
- Use LDAPS/StartTLS properly with certificate verification; avoid native JNDI pooling with StartTLS or stateful rebinds.
- Authenticate and authorize HTTP callers **separately** from the LDAP bind account identity.
- Enforce ACLs/schemas on all `member`, `manager`, and `owner` updates.
- Never log bind secrets, raw user credentials, or sensitive group memberships.
- Apply timeouts and rate limits on login flows so attackers cannot exhaust search pools for legitimate users.

When handling multiple tenants/principals is unavoidable, prefer **explicitly separated pools** or verified dedicated connection strategies rather than sharing one pool purely for reuse convenience.

## 20. Observability Metrics: Measure to Prove Limits Work

Useful counters and gauges:

| Recommended Metric | Meaning | Usage |
|---|---|---|
| `ldap.admission.active` | Operations currently holding permits | Compare against configured ceiling |
| `ldap.admission.rejected` | Failed `tryAcquire` calls | Track overload and QoS |
| `ldap.operation.duration` | LDAP operation execution time | p50/p95/p99 by search/write type |
| `ldap.pool.active` | `PooledContextSource.getNumActive()` | Detect pool saturation |
| `ldap.pool.idle` | `getNumIdle()` | Monitor connection reuse |
| `ldap.pool.waiters` | `getNumWaiters()` | Detect callers waiting on pool |
| `ldap.pool.borrow.duration` | Context borrow time when instrumented | Separate pool contention from LDAP latency |
| `ldap.scheduler.pending` | LDAP tasks waiting for workers | Detect queuing ahead of admission |
| `ldap.timeout.count` | Timeout errors by layer | Keep LDAP timeouts separate from Reactor HTTP timeouts |
| `ldap.result.count` | Success/empty/ACL/schema/connection failures | Pinpoint failure causes |
| `ldap.server.busy` | Server-side busy/unavailable responses | Correlate with server limits |

With `PooledContextSource` pool2, `getNumActive()`, `getNumIdle()`, and `getNumWaiters()` aid instrumentation. Values are **instantaneous snapshots**, not permanent connection counts or guarantees about physical sockets.

### 20.1. Keep Metric Label Cardinality Low

Never use raw DNs, UIDs, or LDAP filters as metric tags. They expose sensitive data and explode metric cardinality.

Instead:

```text
operation=search_person
base_alias=people
outcome=success_empty
tenant_tier=standard
```

To correlate errors with specific requests, use **trace/correlation IDs** in controlled logs, not metric labels.

### 20.2. Early Warning Signals

- `pool.active` stays near `maxTotal` for prolonged periods.
- `pool.waiters` rises steadily.
- `admission.rejected` spikes right after a deployment.
- p99 LDAP latency climbs while throughput flattens.
- Reactor timeouts spike while worker tasks remain backed up.
- Active connections skew heavily across LDAP nodes.
- LDAP server `busy/unavailable` errors increase.
- Retries amplify operations/HTTP traffic abnormally.

A healthy system may **intentionally return some 503s** during major bursts to preserve stability; monitor rejection rates, duration, and recovery quality rather than treating every rejection as a bug.

## 21. Unit Testing: Concurrency Bounds and Zero Permit Leaks

Verify limiter logic **without spinning up an LDAP server**:

1. While permits remain, operations run.
2. When permits are exhausted, extra calls are rejected.
3. When an action throws an exception, the permit is still released.
4. No permit is released if acquisition failed.
5. Concurrent calls never exceed the permit count.

Example using JUnit 5, AssertJ, and Java concurrency primitives:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class LdapOperationLimiterTest {

    @Test
    void releasesPermitAfterException() {
        Semaphore slots = new Semaphore(1);
        LdapOperationLimiter limiter =
            new LdapOperationLimiter(slots);

        assertThatThrownBy(() ->
            limiter.execute(() -> {
                throw new IllegalStateException("Simulated LDAP error");
            })
        ).isInstanceOf(IllegalStateException.class);

        assertThat(slots.availablePermits()).isEqualTo(1);
    }

    @Test
    void rejectsThirdOperationWhileTwoAreRunning()
            throws Exception {

        Semaphore slots = new Semaphore(2);
        LdapOperationLimiter limiter =
            new LdapOperationLimiter(slots);

        CountDownLatch entered = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);
        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            java.util.concurrent.Callable<String> job = () ->
                limiter.execute(() -> {
                    entered.countDown();
                    try {
                        if (!release.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                "Test barrier timed out"
                            );
                        }
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(ex);
                    }
                    return "done";
                });

            Future<String> first = workers.submit(job);
            Future<String> second = workers.submit(job);

            assertThat(entered.await(3, TimeUnit.SECONDS)).isTrue();
            assertThat(slots.availablePermits()).isZero();

            assertThatThrownBy(() ->
                limiter.execute(() -> "third")
            ).isInstanceOf(DirectoryBusyException.class);

            release.countDown();

            assertThat(first.get(3, TimeUnit.SECONDS)).isEqualTo("done");
            assertThat(second.get(3, TimeUnit.SECONDS)).isEqualTo("done");
            assertThat(slots.availablePermits()).isEqualTo(2);
        } finally {
            release.countDown();
            workers.shutdownNow();
        }
    }
}
```

This test uses latches instead of `Thread.sleep` to prove two operations are **simultaneously inside the protected region**. It verifies semaphore behavior, **not that the pool or LDAP server is properly configured**.

On slow CI runners, adjust latch timeouts; those are test wait bounds, not production timeouts.

### 21.1. Testing Against Cancellation Leaks

For WebFlux, create a fake blocking operation backed by a latch and verify:

- Subscriber cancels or times out.
- Fake operation has not yet exited `limiter.execute`.
- The permit is **not** released before the operation actually finishes.
- Once the fake operation exits, the permit is returned.
- No new operation breaches the limit while the earlier one is still running.

Avoid writing tests that assume cancellation always interrupts the JNDI thread; scheduler and provider interruption behavior depends on implementation. The goal is an accurate permit lifecycle even when tasks finish late.

## 22. Integration Testing with a Real Pool and LDAP Server

Unit tests do not prove the directory handles load or that LDAP pooling works. Use a dedicated **test LDAP environment** (embedded or containerized), LDIF fixtures with OUs and entries, and test accounts with appropriate permissions.

### 22.1. Minimal Fixture

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Tran
sn: Tran
```

If the test directory already contains base `dc=example,dc=org`, do not recreate it. Never use a production directory for load tests or connection exhaustion tests.

### 22.2. Required Integration Test Cases

| Scenario | How to Run | What to Verify |
|---|---|---|
| Low-load search | Single request reading Lan | Expected result from LDAP server |
| Burst search | Concurrent requests > permits | No operation exceeds limiter; rejections follow policy |
| Pool smaller than admission | Pool max intentionally below limiter | Borrow wait/failures detected cleanly, no infinite hang |
| Accurate pool sizing | Observe `getNumActive()` and server connections | Never exceeds pool configuration at measurement points |
| Slow LDAP | Inject server delay on test server/proxy | Admission rejects excess; event loop remains responsive |
| TCP connect timeout | Block test endpoint connections | Workers are not held indefinitely |
| LDAP read timeout | Server accepts without replying | Task fails cleanly; permit releases after call ends |
| Client cancellation | Cancel WebFlux request mid-flight | Permit not released early while LDAP call still runs |
| Pool validation | Drop idle sockets or restart test server | Pool evicts broken contexts and recreates per config |
| Write/read contention | Batch search + modify | Measure starvation and allocation policy |
| Multi-pod simulation | Multiple client instances hitting one server | Total concurrency equals sum across all instances |
| Referrals/replicas | Test matching topology | No unexpected fan-out or per-node budget breach |
| Multi-identity login binds | Distinct test accounts | No wrong principal/security state reuse |

### 22.3. Reading Live Pool State in Tests

With Spring-managed `PooledContextSource`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("ldap-test")
class LdapPoolMetricsIT {

    @Autowired
    private PooledContextSource pool;

    @Autowired
    private LimitedPersonDirectory directory;

    @Test
    void poolDoesNotExceedItsConfiguredTotal() {
        directory.displayNameOf("lan");

        // Snapshot after operation: not guaranteed to be 0
        // due to other contexts/validation/tests running.
        assertThat(pool.getNumActive())
            .isLessThanOrEqualTo(
                pool.getPoolConfig().getMaxTotal()
            );
    }
}
```

This is a **smoke-test assertion** on the test profile pool, not proof across every concurrency peak. Add instrumented load tests tracking max concurrency, time-series metrics, and server-side observations to verify burst limits.

Do not claim a single `getNumActive()` reading equals the exact TCP socket count; JNDI/providers and TLS have their own lifecycles, whereas the pool tracks `DirContext` objects.

## 23. Data-Driven Load Testing and Tuning Process

Never raise threads or pool sizes blindly and declare optimization complete. Follow this process:

1. **Establish capacity/SLA** for LDAP nodes, test environment, client counts, and baseline traffic.
2. **Build a realistic workload:** UID lookups, group membership reads, manager lookups, attribute updates, using realistic anonymized filters and data.
3. **Capture baseline:** throughput, p50/p95/p99 LDAP latency, server CPU, active contexts, error codes.
4. **Start with conservative pool and admission limits;** measure rejections, queue waits, and request completions.
5. **Increase step by step in a controlled way,** keeping queries and fixtures constant for fair comparisons.
6. **Observe the saturation knee:** throughput plateaus, p99 shoots up, and timeouts/`busy` errors begin.
7. **Pick an operating point with headroom** below the knee, not the absolute highest load that still returns responses.
8. **Simulate failures:** slow LDAP node, restart, TCP timeouts, referrals, replica lag.
9. **Test cancellation/retry storms** and HTTP 503/429 policies.
10. **Repeat at maximum pod count** the autoscaler can launch.
11. **Protect settings** with load-regression tests/alerts and document why each limit was chosen.

### 23.1. Illustrative Load-Test Outcome Matrix

| Permits/Pod | Achieved Throughput | p99 LDAP | Rejections | Hypothetical Assessment |
|---:|---:|---:|---:|---|
| 4 | Low but steady | Low | High on bursts | Possibly too conservative |
| 8 | Good | Within SLA | Acceptable | Tuning candidate |
| 12 | Slightly higher | Jumps significantly | Lower | Watch tail latency and server load |
| 20 | Flat | Very high | Few rejections, many timeouts | Pool/server likely saturated |

This is a **qualitative illustration**, not a real benchmark. Only measurements on your target server determine the optimal setting.

### 23.2. Should You Grow the Pool or Reduce Concurrency?

- If `pool.active` stays near its ceiling while the LDAP server still has plenty of headroom, a modest pool increase can help **after measuring**.
- If LDAP server CPU/index/search latency is already saturated, growing the pool usually only increases contention.
- If the scheduler queue grows while the server sits idle, examine thread caps, blocking durations, and where the limiter sits.
- If rejections spike on brief bursts, a **small bounded wait** may help while respecting p99/SLA.
- If large searches are slow, optimize filters, indexes, and paging before adding connections.
- If batch workloads starve writes, separate budgets and queues per workload class.

**Always tune the entire chain HTTP → scheduler → limiter → pool → server**, never individual numbers in isolation.

## 24. Troubleshooting When Limits Do Not Behave as Expected

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| LDAP server still overloads despite semaphore = 8 | Multiple pods or code bypassing limiter | Measure across all instances/clients; centralize LDAP access |
| `pool.active` > 8 despite permits = 8 | Transactions/validation/other paths use pool, or limiter misses paths | Trace all context borrowers and lifecycles |
| Requests wait a long time despite low pool max | `blockWhenExhausted` or native pool waiting too long | Set max wait / connect timeout and fail fast |
| `503` rises under low load | Permit leak or hung LDAP calls | Check `finally`, read timeouts, active permits |
| WebFlux event loop blocks | LDAP call runs before `Mono` or inside handler | Move all blocking calls inside `Callable` + `subscribeOn` |
| Active count stays high after cancellation | JNDI has not stopped | Expect permits to stay held until call finishes; check provider timeout |
| Server still overloads despite `flatMap(..., 4)` | Many parallel HTTP requests/pipelines | Add JVM-wide / cluster-wide limiter |
| Many idle connections yet borrow timeouts | Pool split by read/write key, ACL/validation, or wait policy | Inspect per-key metrics and pool logs |
| Validation spikes p99 | `testOnBorrow` searches on every borrow | Measure validation cost; adjust policy |
| Cross-user auth errors under pooling | Reusing connections across changing principals/`AuthenticationSource` | Ban dynamic credential pooling; isolate auth |
| Duplicate LDAP Modify on timeout | Retrying writes without checking outcome | Use idempotency/reconciliation; never blindly retry |
| Pod autoscaling slows LDAP | Total permits exceed server capacity | Calculate Nmax × permits plus other clients' budgets |
| Pool seems unused | Spring Boot auto-config created another bean | Verify bean injection and effective `ContextSource` |
| HTTP times out before LDAP times out | Misaligned deadlines | Align read/connect/pool wait budgets |
| Server CPU climbs with low concurrency | Overly broad search or missing indexes | Optimize filters, scope, and requested attributes |

## 25. Practice Exercises

### Exercise 1 – Calculating a Concurrency Budget

A directory has a budget of 100 concurrent operations. Other apps consume 35, reserve 15 as headroom, and your service scales up to 10 pods max. Calculate the theoretical slots per pod, choose a safe configuration with headroom, and explain why it is lower than the equal split.

### Exercise 2 – Distinguishing Limiter and Pool

An application sets `PooledContextSource.maxTotal=10` and `Semaphore=6`. Describe what happens when 20 concurrent lookup requests arrive using `tryAcquire()`, compared to removing the limiter and letting all 20 requests wait on the pool.

### Exercise 3 – Finding a Permit Leak

Given:

```java
permits.acquire();
ldapTemplate.modifyAttributes(dn, items);
permits.release();
```

Rewrite using `tryAcquire()` + `try/finally`. Explain why schema, ACL, TLS, or timeout errors exhaust permits if `finally` is missing.

### Exercise 4 – WebFlux Cancellation

A publisher uses `Mono.fromCallable(...).subscribeOn(boundedElastic())` with `doFinally(signal -> permits.release())` while the `Callable` awaits the LDAP server. Why can HTTP cancellation cause over-admission? Move acquire/release **inside the Callable** and prove it with a latch test.

### Exercise 5 – FlatMap Concurrency

An endpoint receives 100 UIDs and uses `flatMap(gateway::lookup, 5)`. If 30 HTTP requests hit the endpoint concurrently, can total LDAP operations exceed 5? Combine per-request concurrency bounds with an instance-wide limiter.

### Exercise 6 – Read/Write Starvation

A batch job scans 100,000 entries while an authorization API needs to modify groups. Design a global ceiling and read/write sublimits without letting two independent limiters sum past the budget.

### Exercise 7 – Configuring PoolConfig

Write a Commons Pool 2 configuration with `maxTotal=12`, `maxTotalPerKey=8`, `maxWaitMillis=200`, `testOnBorrow=true`, and a validator. Explain why `maxTotalPerKey` does not replace `maxTotal`.

### Exercise 8 – Multi-Pod Failure Analysis

An app allows 8 permits/pod, starting at 4 pods and autoscaling to 12 pods. How does total concurrency change? Propose protections if the directory budget allocated to this app is only 50 concurrent operations.

### Exercise 9 – Authentication and Pooling

A `ContextSource` switches principals per request via `AuthenticationSource` and is wrapped in a shared pooled source. Identify the identity-reuse risk and design a separation between service-account searches and user binds.

### Exercise 10 – Data-Backed Load Testing

Design a load test across 4, 8, 12, and 16 permits, recording p50/p95/p99, completed ops/s, pool wait, HTTP 503s, and LDAP server CPU. Define stopping criteria for increasing concurrency and a retry/backoff policy.

## 26. Production Readiness Checklist

| Check | Criterion |
|---|---|
| Has the LDAP budget been measured? | Capacity-tested with headroom reserved for other clients |
| Calculated using max pod count? | Not just current replica count |
| Is the JVM-wide LDAP limit real? | One shared singleton limiter |
| Do all LDAP paths go through the limiter? | No repository or template bypasses it |
| Is the limiter at the right boundary? | No nested same-semaphore calls risking deadlock |
| Are permits released safely? | Released only in `finally` after operation finishes |
| Are pool `maxTotal` and per-key limits sensible? | Clear overall and read/write ceilings |
| Is pool wait bounded? | Finite `maxWaitMillis` and clear exhaustion policy |
| Is native JNDI pooling double-enabled? | Avoid accidental dual pooling or unsafe TLS pooling |
| Is validation tuned sensibly? | Handles stale connections with measured overhead |
| Are connect/read timeouts set? | Prevents infinite worker and permit pinning |
| Are WebFlux blocking calls offloaded? | `Mono.fromCallable + subscribeOn` |
| Does cancellation avoid premature permit release? | Release tied to blocking call completion |
| Are schedulers and queues bounded? | Bounded and monitored |
| Is HTTP 429 separated from 503? | Caller quota distinct from backend saturation |
| Are retries/idempotency sound? | Prevents retry storms and duplicate writes |
| Are LDAP queries efficient? | Sensible base/scope/filters/indexes and attributes |
| Are TLS and bind identities safe? | No wrong credential reuse; certificates verified |
| Are pool/limiter metrics in place? | Active, waiters, rejected, latency |
| Load-tested multi-pod and failure modes? | Covers bursts, timeouts, node restarts |
| Does ops documentation have a runbook? | Explains how to adjust limits and reconcile |

## 27. Summary and References

**Limiting concurrency in Spring Data LDAP is a multi-layered problem.** `PooledContextSource` reuses `DirContext` objects and caps pool size; a `Semaphore` or bulkhead governs **how many LDAP operations may run concurrently**; schedulers and queues cap accepted blocking tasks; and the LDAP server's capacity is the final budget that must be respected.

With WebFlux, wrap synchronous `LdapTemplate`/`LdapRepository` calls in `Mono.fromCallable(...)` on `boundedElastic`. **Never release permits on subscription cancellation while JNDI is still running**: keep acquire/release inside the blocking block with `finally`. Across multiple pods, compute total concurrency, prioritize efficient queries, fail fast intentionally, enforce layered timeouts, observe metrics, and load-test rather than raising threads/pools blindly.

Official references:

- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html)
- [Spring LDAP — PooledContextSource (Commons Pool 2) API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PooledContextSource.html)
- [Spring LDAP — PoolConfig API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PoolConfig.html)
- [Spring LDAP — DirContextValidator API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/validation/DirContextValidator.html)
- [Spring LDAP — AbstractContextSource.setPooled API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html)
- [Oracle JNDI — LDAP Pooling and Caveats](https://docs.oracle.com/javase/tutorial/jndi/ldap/pool.html)
- [Oracle JNDI — LDAP Pool Configuration](https://docs.oracle.com/javase/tutorial/jndi/ldap/config.html)
- [Project Reactor — Schedulers API](https://projectreactor.io/docs/core/release/api/reactor/core/scheduler/Schedulers.html)
- [Project Reactor — FAQ: Wrapping a Blocking Call](https://projectreactor.io/docs/core/release/reference/faq.html)
- [Spring Framework — WebFlux Concurrency Model](https://docs.spring.io/spring-framework/reference/web/webflux/new-framework.html)
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511)
