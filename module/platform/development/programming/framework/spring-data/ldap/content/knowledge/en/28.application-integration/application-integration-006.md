# Synchronous LDAP Clients and Integrating with WebFlux

Spring WebFlux is built to handle large numbers of HTTP connections using a **non-blocking** model, whereas Spring LDAP and Spring Data LDAP normally execute queries via a **synchronous JNDI/LDAP client**. Both can coexist in the same application, but you cannot merely change a return type from `PersonEntry` to `Mono<PersonEntry>` and assume the entire directory access path has become asynchronous and non-blocking.

Suppose `GET /api/people/lan` calls `LdapRepository` or `LdapTemplate.search(...)` to read Lan's profile. If those methods run directly on a **Reactor Netty event-loop thread**, that thread blocks waiting on DNS, TLS setup, LDAP bind, and the search response. During that time, the same event loop loses capacity to serve other requests.

The standard integration pattern keeps the **LDAP access core synchronous**, builds a **Reactive adapter** using `Mono.fromCallable(...)` or `Mono.fromRunnable(...)`, and applies `subscribeOn(Schedulers.boundedElastic())` to offload blocking work onto an appropriate worker. At the same time, you must bound load, configure JNDI timeouts, propagate security context explicitly, handle cancellation, and test both HTTP and directory layers.

This lesson belongs to the **Application Integration** chapter of the `SPRING_DATA_LDAP` module. The module covers accessing LDAP directory services via repositories, mapping hierarchical entries to Java objects, understanding DNs/`objectClass`/schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and testing with a directory. All of those fundamentals still apply when the external API uses WebFlux.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why `LdapTemplate` and Spring Data LDAP `LdapRepository` remain **blocking APIs** even when a controller returns `Mono` or `Flux`.
- Understand the WebFlux threading model, the risks of blocking the event loop, and the role of `Schedulers.boundedElastic()`.
- Wrap an LDAP search with `Mono.fromCallable(...)` and `subscribeOn(...)` in the **right place**, ensuring deferred execution per subscription.
- Return `404` when an entry is not found without masking LDAP connection failures; use `Mono.empty()` with proper semantics.
- Wrap LDAP write commands using `Mono.fromRunnable(...)`, while keeping imperative transactions inside synchronous services when compensating behavior is configured.
- Distinguish `Flux.fromIterable(...)` over an already-loaded list from a true streaming/backpressured LDAP protocol query.
- Choose appropriate connection timeouts, LDAP read timeouts, Reactor timeouts, and concurrency limits.
- Understand cancellation, retries, and consistency limits when requests are canceled or network drops occur after a write.
- Pass principal/trace context safely across thread hops rather than assuming `ThreadLocal` is preserved.
- Write Reactor `StepVerifier` unit tests and WebFlux integration tests with a dedicated test LDAP server.

## 2. Request Path: Where WebFlux Meets JNDI

Correct flow diagram:

```mermaid
flowchart LR
    A["HTTP client"] --> B["WebFlux controller"]
    B --> C["Reactive LDAP adapter"]
    C --> D["boundedElastic scheduler"]
    D --> E["Blocking directory service"]
    E --> F["LdapRepository / LdapTemplate"]
    F --> G["JNDI DirContext"]
    G --> H[("LDAP server")]
    C --> I["Mono / Flux returned to WebFlux"]
```

Spring Data LDAP provides repositories and object-directory mapping (ODM) for LDAP entries. `LdapTemplate` provides operations such as `search`, `lookup`, `bind`, `modifyAttributes`, and `unbind`. These APIs normally execute on the calling thread and **wait** for responses from the LDAP server.

| Layer | Example | Execution Style |
|---|---|---|
| WebFlux HTTP | `Mono<ResponseEntity<PersonView>>` | Reactive pipeline; avoid blocking event loop |
| Adapter | `Mono.fromCallable(() -> directory.findByUid(uid))` | Deferred reactive-to-blocking bridge |
| Scheduler | `Schedulers.boundedElastic()` | Pool designated for blocking tasks |
| LDAP Service | `PersonView findByUid(String uid)` | Imperative, synchronous |
| Spring Data LDAP | `repository.findById(dn)` | Synchronous |
| Spring LDAP | `ldapTemplate.search(query, mapper)` | Synchronous |
| JNDI | `DirContext.search(...)` | May block on network/server |
| LDAP server | Search, bind, modify, ACL | LDAP protocol processing |

**WebFlux does not turn `LdapTemplate` into a reactive client.** Returning a `Mono` at the HTTP layer only changes how application code **composes and schedules execution**, not the non-blocking capability of the underlying LDAP library.

### 2.1. Why Must the Event Loop Be Protected?

A WebFlux server typically runs with a small number of event-loop threads. A blocking LDAP operation may wait on:

1. DNS resolution, TCP connect, and LDAPS/StartTLS handshake.
2. LDAP bind for a service account or user.
3. Directory search, index/filter evaluation, ACL checks, and server response.
4. Referrals or connections to another node.
5. Result mapping once the server returns data.

If every request blocks an event loop directly for seconds, HTTP latency spikes across **many unrelated requests**, even when CPU utilization is still low.

`Schedulers.boundedElastic()` provides a bounded worker pool for blocking calls. It **keeps event loops from being blocked**, but does not eliminate thread overhead or LDAP wait latency.

## 3. Patterns That Look Reactive but Are Still Wrong

### 3.1. Wrong: Calling the Repository Before Creating the Mono

```java
// INCORRECT: LDAP already executed synchronously right here.
PersonEntry person = personRepository.findById(dn).orElse(null);
return Mono.justOrEmpty(person);
```

The `findById` call executes **before** `Mono.justOrEmpty`. When this code runs on an event loop, the event loop is already blocked even though the return type is `Mono`.

### 3.2. Wrong: Creating Mono.just with a Blocking Expression

```java
// INCORRECT: the argument expression is evaluated immediately.
return Mono.just(ldapTemplate.lookup(dn));
```

`Mono.just(...)` does not defer evaluating its argument. When the caller constructs the publisher, `lookup` has already run.

### 3.3. Wrong: Using fromCallable Without Switching Schedulers

```java
// Still may execute blocking code on the subscribing thread.
return Mono.fromCallable(() -> blockingDirectory.findByUid(uid));
```

`Mono.fromCallable` makes the call **lazy** — executed only upon subscription. However, **without an appropriate scheduler**, it executes on whichever thread subscribes, which is often the event-loop thread.

### 3.4. Wrong: Using publishOn After an Already-Blocked Call

```java
PersonView person = blockingDirectory.findByUid(uid); // Already blocked.
return Mono.justOrEmpty(person)
    .publishOn(Schedulers.boundedElastic());
```

Switching schedulers **after** the call finishes cannot undo the block. The standard pattern for a blocking source is `fromCallable` followed immediately by `subscribeOn`.

### 3.5. Wrong: Calling block() Inside a Handler

```java
// INCORRECT inside a WebFlux request handler.
PersonView person = gateway.findByUid(uid).block();
return Mono.justOrEmpty(person);
```

`block()` waits synchronously and Reactor may reject it on non-blocking threads. In reactive request handling, **return the publisher directly** and compose operators like `map`, `flatMap`, `switchIfEmpty`, and `onErrorResume` as needed.

## 4. Standard Pattern: Mono.fromCallable + subscribeOn

This is the fundamental bridge recommended in Project Reactor documentation for synchronous blocking operations:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Mono<PersonView> findByUid(String uid) {
    return Mono.fromCallable(
            () -> blockingDirectory.findByUid(uid)
        )
        .subscribeOn(Schedulers.boundedElastic());
}
```

**What does each part do?**

1. `Mono.fromCallable(...)` defers executing the `Callable` until a subscriber subscribes.
2. The `Callable` wraps **the exact blocking call** to move off the event loop.
3. `subscribeOn(...)` chooses the scheduler for subscription/source execution without triggering subscription itself.
4. `Schedulers.boundedElastic()` is built for blocking tasks and caps threads/queues.
5. If the `Callable` returns `null`, `Mono.fromCallable` completes **without emitting a value** (empty).
6. If the `Callable` throws an exception, Reactor emits an **onError signal** for the HTTP layer to handle.

```mermaid
sequenceDiagram
    participant HTTP as WebFlux HTTP
    participant EL as Event loop
    participant BE as boundedElastic worker
    participant LDAP as LDAP Directory
    HTTP->>EL: GET /api/people/lan
    EL->>EL: Assemble Mono.fromCallable(...)
    EL->>BE: subscribeOn: schedule Callable
    BE->>LDAP: JNDI LDAP search (blocking)
    LDAP-->>BE: SearchResult
    BE-->>EL: Mono onNext/onComplete
    EL-->>HTTP: HTTP response
```

The diagram illustrates the **blocking boundary**. `onNext`/`onComplete` signals may continue on the worker or switch schedulers depending on downstream operators/framework; do not assume signals automatically hop back onto the exact original event-loop thread after the source.

### 4.1. subscribeOn vs. publishOn

| Operator | Primary Purpose | Usage in This Scenario |
|---|---|---|
| `subscribeOn(scheduler)` | Controls the thread executing subscription/source | **Best fit** for `Mono.fromCallable` wrapping blocking LDAP |
| `publishOn(scheduler)` | Switches threads for downstream signal processing | Used for specific downstream work; cannot fix a blocking source before it |

Example:

```java
return Mono.fromCallable(
        () -> blockingDirectory.findByUid(uid)
    )
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::toResponse);
```

`map` transforms data after the call returns. If `toResponse` is lightweight CPU work, no extra scheduler is needed. If downstream performs another blocking task, **identify and offload that task separately**.

## 5. Sample LDAP Data and DTO Class

Illustrative directory tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
└── ou=groups
    └── cn=developers
```

LDIF data:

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

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: cn=developers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: developers
member: uid=lan,ou=people,dc=example,dc=org
```

A Java 17+ DTO:

```java
public record PersonView(
    String uid,
    String displayName,
    String email
) {}
```

**`@Entry` is not mandatory to return lightweight DTOs.** You can use `LdapTemplate.search(...)` and `AttributesMapper`. When you want full entity management via repositories, Spring Data LDAP supports `@Entry`, `@Id`, and `@Attribute` with schema-aligned DNs/`objectClass` values.

## 6. Keep the LDAP Service Layer Synchronous

The synchronous service knows nothing about `Mono` or `Flux`:

```java
import java.util.List;

import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class BlockingDirectoryService {

    private final LdapTemplate ldap;

    public BlockingDirectoryService(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public PersonView findByUid(String uid) {
        validateUid(uid);

        LdapQuery q = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        List<PersonView> matches = ldap.search(
            q,
            (AttributesMapper<PersonView>) attrs ->
                new PersonView(
                    required(attrs, "uid"),
                    required(attrs, "cn"),
                    optional(attrs, "mail")
                )
        );

        if (matches.size() > 1) {
            throw new IllegalStateException(
                "UID is not unique in search scope"
            );
        }

        return matches.isEmpty() ? null : matches.get(0);
    }

    private static String required(Attributes attrs, String name)
            throws NamingException {
        Attribute value = attrs.get(name);
        if (value == null || value.size() == 0) {
            throw new IllegalStateException(
                "Missing required result attribute: " + name
            );
        }
        return value.get().toString();
    }

    private static String optional(Attributes attrs, String name)
            throws NamingException {
        Attribute value = attrs.get(name);
        return value == null || value.size() == 0
            ? null
            : value.get().toString();
    }

    private static void validateUid(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }
    }
}
```

Key points:

- `LdapTemplate.search` executes a **synchronous JNDI LDAP call**.
- `LdapQueryBuilder` builds safe filters from fixed attributes and `uid` values; never concatenate raw LDAP filters.
- Search base `ou=people` is relative to `ContextSource.base` when configured with root `dc=example,dc=org`.
- `mail` may be absent or hidden by ACLs; the DTO handles `null`.
- If one `uid` appears under multiple DNs, never pick the first match blindly: enforce a business uniqueness policy.
- When no entry is found, the service **intentionally** returns `null` so the Reactive facade converts it to `Mono.empty()`. This is not how connection errors are handled.

If a repository maps `PersonEntry`, the same wrapper pattern works for `repository.findById(dn)` or repository queries. Do not assume every repository method supports returning `Flux<PersonEntry>`; Spring Data LDAP repositories are synchronous by default.

## 7. Reactive Adapter: Maintaining a Clear Boundary

The adapter is responsible for **changing the execution model**, not altering directory semantics:

```java
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Component
public class ReactiveDirectoryGateway {

    private final BlockingDirectoryService blocking;

    public ReactiveDirectoryGateway(
            BlockingDirectoryService blocking) {
        this.blocking = blocking;
    }

    public Mono<PersonView> findByUid(String uid) {
        return Mono.fromCallable(
                () -> blocking.findByUid(uid)
            )
            .subscribeOn(Schedulers.boundedElastic());
    }
}
```

This separation makes it possible to:

- Test LDAP behavior using a **synchronous service** against a real directory.
- Test how Reactor defers and schedules calls inside the **adapter**.
- Keep the controller focused on HTTP/authorization without knowing JNDI.
- Audit every boundary between reactive and blocking code, avoiding stray LDAP calls inside a `map`, `filter`, or other operator.

**Never call `subscribe()` inside the adapter.** Spring WebFlux subscribes to the publisher returned by the controller. Manual subscription detaches the HTTP lifecycle from the LDAP task, breaks error propagation, or triggers duplicate queries.

## 8. WebFlux Controller: 200, 404, and LDAP Errors Are Three Distinct Paths

Example WebFlux annotated controller:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/people")
public class PersonController {

    private final ReactiveDirectoryGateway gateway;

    public PersonController(ReactiveDirectoryGateway gateway) {
        this.gateway = gateway;
    }

    @GetMapping("/{uid}")
    public Mono<ResponseEntity<PersonView>> byUid(
            @PathVariable String uid) {

        return gateway.findByUid(uid)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
```

Given the fixture:

| Query | Gateway Signal | Expected HTTP Status |
|---|---|---|
| `GET /api/people/lan` | `Mono.just(PersonView(...))` | `200 OK` |
| `GET /api/people/unknown` | `Mono.empty()` | `404 Not Found` |
| Directory unreachable | `Mono.error(CommunicationException)` | Service error, typically `503` |
| Wrong service bind account | LDAP authentication failure | Operational dependency error; **do not treat user request as 401** |
| Invalid UID input | Domain validation exception | `400 Bad Request` with proper API mapping |

**Never convert all exceptions into `Mono.empty()`.** An LDAP connection loss does not prove the user does not exist.

### 8.1. Why defaultIfEmpty Must Sit in the Right Place

`Mono.fromCallable` emits empty when the service returns `null`, so:

```java
gateway.findByUid(uid)
    .map(ResponseEntity::ok)
    .defaultIfEmpty(ResponseEntity.notFound().build());
```

distinguishes **missing data** from an **error signal**. If the code instead does:

```java
// WRONG: hides LDAP failures as "not found".
gateway.findByUid(uid)
    .onErrorResume(ex -> Mono.empty());
```

then network outages, TLS issues, ACL denials, and schema errors are misreported as `404`, hurting monitoring and violating business semantics.

## 9. Handling Connection Errors, Timeouts, and HTTP Responses

Spring LDAP translates most JNDI exceptions into runtime exceptions under `org.springframework.ldap`. An HTTP-layer handler can map them **selectively** without exposing internal directory details.

Example connection error handling:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.bind.annotation.ResponseStatus;

@RestControllerAdvice
class DirectoryErrorAdvice {

    @ExceptionHandler(
        org.springframework.ldap.CommunicationException.class
    )
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    ProblemDetail ldapUnavailable(Exception exception) {
        return ProblemDetail.forStatusAndDetail(
            HttpStatus.SERVICE_UNAVAILABLE,
            "Directory service is temporarily unavailable"
        );
    }

    @ExceptionHandler(IllegalArgumentException.class)
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    ProblemDetail badRequest(IllegalArgumentException exception) {
        return ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "Invalid directory request"
        );
    }
}
```

Scope catching `IllegalArgumentException` to your application's domain exceptions to avoid accidentally turning programming bugs into `400`. This handler is a starting example, not a complete error policy.

| Error Category | Example | Mapping Direction |
|---|---|---|
| No matching entry | Empty search result | `404` for specific resource lookup |
| Invalid input | Empty or oversized UID | `400` |
| LDAP server unreachable | `CommunicationException`, socket error | `503` or `502` per architecture |
| Wrong service bind credentials | Service account `AuthenticationException` | Config/ops alert; avoid treating as caller login failure |
| Missing read permission | LDAP ACL / `NoPermissionException` | Never leak data; separate internal ACLs from caller permissions |
| Duplicate UID results | Data invariant violated | Data error; do not pick the first user arbitrarily |
| Reactor timeout | `java.util.concurrent.TimeoutException` in pipeline | Gateway timeout policy, typically `504` or `503` |

Never include raw LDAP bind passwords, full entries, or exceptions containing sensitive data in HTTP responses. Server logs should include a correlation ID and controlled root cause.

## 10. Place Timeouts at the Right Layer

There are at least three distinct timeout layers:

| Layer | Example | Purpose |
|---|---|---|
| **TCP connect timeout** | `com.sun.jndi.ldap.connect.timeout` | Caps connection establishment time in the JNDI LDAP provider |
| **LDAP read timeout** | `com.sun.jndi.ldap.read.timeout` | Caps waiting time for an LDAP response inside the provider |
| **Reactor timeout** | `.timeout(Duration.ofSeconds(5))` | Caps how long the HTTP pipeline waits for a publisher signal |
| **Proxy/server HTTP timeout** | API gateway/ingress | Caps requests at the outermost HTTP edge |

Java JNDI documentation specifies `connect.timeout` and `read.timeout` as **millisecond integer strings**, and they serve different purposes. In Spring Boot configuration, `spring.ldap.base-environment` passes JNDI properties to the auto-configured `LdapContextSource`.

Example:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=svc-reader,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
    base-environment:
      "[com.sun.jndi.ldap.connect.timeout]": "1500"
      "[com.sun.jndi.ldap.read.timeout]": "3000"
```

When configuring `LdapContextSource` manually:

```java
source.setBaseEnvironmentProperties(
    java.util.Map.of(
        "com.sun.jndi.ldap.connect.timeout", "1500",
        "com.sun.jndi.ldap.read.timeout", "3000"
    )
);
```

`com.sun.jndi.ldap.*` properties are **provider-specific** to JNDI LDAP, not universal standards across all LDAP libraries. If using Spring Boot SSL bundles or JVM truststore options, configure them per your version and verify certificates and hostnames.

### 10.1. Reactor Timeout Protects HTTP, Not Guaranteed to Abort JNDI

```java
return Mono.fromCallable(
        () -> blockingDirectory.findByUid(uid)
    )
    .subscribeOn(Schedulers.boundedElastic())
    .timeout(java.time.Duration.ofSeconds(5));
```

When `timeout(...)` expires, the subscriber receives `TimeoutException` and the pipeline cancels the subscription. **This does not guarantee the waiting JNDI call is interrupted or canceled immediately on the LDAP server.**

A blocking thread can stay occupied until the provider throws an error, the read timeout expires, or I/O finishes. Therefore:

- Set real **JNDI connect/read timeouts**, not just Reactor timeouts.
- Configure Reactor timeouts to protect HTTP SLAs and overall budgets.
- Account for `boundedElastic` queue wait, TLS handshakes, referrals, and mapping time.
- If a request already sent an LDAP Modify, canceling the pipeline does not mean the server rolls it back.
- When a callback finishes late after cancellation, do not assume a response can still be sent.

### 10.2. Never Retry Writes Blindly

For read-only searches, conditional retries may help on transient failures. For `bind`, `modifyAttributes`, and `unbind`, **the earlier request may already have been processed by the server** even if the client never received a response.

Never do:

```java
// UNSAFE: retries all errors without distinguishing reads vs. writes.
return updateMember()
    .retry(5);
```

Classify errors by operation type, enforce target-state idempotency, cap retries with backoff, and reconcile uncertain outcomes. Never auto-retry credential, schema, ACL, or invalid-filter errors.

## 11. Bounding Blocking Threads and Avoiding Scheduler Starvation

`Schedulers.boundedElastic()` is a shared scheduler with capped threads and queues — **not an infinite resource**. When many LDAP requests arrive simultaneously:

```text
WebFlux requests
    |
    v
[Reactive LDAP adapter]
    |
    +--> boundedElastic worker 1 --> waiting LDAP query
    +--> boundedElastic worker 2 --> waiting LDAP query
    +--> ...
    +--> Remaining tasks wait in queue
```

Offloading keeps the event loop unblocked, but if the directory can only handle a finite number of connections/queries, adding more workers **will not make LDAP faster**.

Useful metrics to watch:

- Scheduler/queue wait times and rejected task counts.
- Active LDAP operations and response latency (p50/p95/p99).
- Connection context counts, pool saturation, and LDAP server size/time limits.
- HTTP `5xx`/timeouts and canceled request counts.
- Returned LDAP list sizes, entry counts, and attribute sizes.

### 11.1. When to Use a Dedicated Scheduler?

In larger systems, you may want to isolate blocking LDAP calls from other blocking tasks. Reactor provides `Schedulers.newBoundedElastic(...)`.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import reactor.core.scheduler.Scheduler;
import reactor.core.scheduler.Schedulers;

@Configuration
public class LdapSchedulerConfig {

    @Bean(name = "ldapBlockingScheduler", destroyMethod = "dispose")
    Scheduler ldapBlockingScheduler() {
        return Schedulers.newBoundedElastic(
            12,    // Limit on backing threads.
            200,   // Queue limit per Reactor version semantics.
            "ldap-blocking"
        );
    }
}
```

In the adapter:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Scheduler;

@Component
public class DedicatedReactiveDirectoryGateway {

    private final BlockingDirectoryService blocking;
    private final Scheduler ldapScheduler;

    public DedicatedReactiveDirectoryGateway(
            BlockingDirectoryService blocking,
            @Qualifier("ldapBlockingScheduler") Scheduler ldapScheduler) {
        this.blocking = blocking;
        this.ldapScheduler = ldapScheduler;
    }

    public Mono<PersonView> findByUid(String uid) {
        return Mono.fromCallable(() -> blocking.findByUid(uid))
            .subscribeOn(ldapScheduler);
    }
}
```

Values `12` and `200` are illustrative only, **not defaults or immediate production recommendations**. Size them according to real traffic, allowed LDAP connections, and your Reactor version. A custom scheduler must be **disposed on application shutdown**; e.g., via `destroyMethod="dispose"` on `@Bean`.

When using the shared `Schedulers.boundedElastic()`, never dispose it from an individual service.

### 11.2. Limiting Concurrent LDAP Requests in a Pipeline

If one HTTP request needs to look up multiple UIDs:

```java
import java.util.List;

import reactor.core.publisher.Flux;

public Flux<PersonView> findMany(
        List<String> uids,
        ReactiveDirectoryGateway gateway) {

    int maxConcurrentLdapQueries = 8;

    return Flux.fromIterable(uids)
        .flatMap(
            uid -> gateway.findByUid(uid),
            maxConcurrentLdapQueries
        );
}
```

`flatMap` with a concurrency parameter caps how many inner publishers are subscribed concurrently inside this pipeline. It **does not cap total LDAP requests across the entire application**. Under heavy traffic, consider service/gateway bulkheads, rate limits, and queue limits.

Similarly, when the LDAP server responds slowly, fanning out hundreds of small queries can be much costlier than a single search with a well-designed base and filter.

## 12. LDAP Lists with Flux: Backpressure Limits

A typical LDAP query returns a `List<PersonView>` after JNDI finishes searching and mapping. The adapter can convert that list into a `Flux`:

```java
import java.util.List;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Flux<PersonView> findBySurname(String surname) {
    return Mono.fromCallable(
            () -> blockingDirectory.findBySurname(surname)
        )
        .subscribeOn(Schedulers.boundedElastic())
        .flatMapMany(Flux::fromIterable);
}
```

Here `blockingDirectory.findBySurname(...)` is a synchronous method returning `List<PersonView>`, built like `findByUid` in Section 6 with an `sn` filter and appropriate size limits.

**This merely turns an in-memory `List` into a `Flux`, not a reactive LDAP driver.** Before `Flux` emits its first element, the entire `List` may already be buffered in memory. Downstream backpressure only paces item consumption **after the list has been constructed**, rather than instructing the LDAP server to stream items on HTTP client demand.

### 12.1. Large Directories Need Real Pagination Policies

Never assume `Flux` automatically prevents LDAP queries from exhausting memory. You must:

1. Narrow the search base and scope.
2. Request only required attributes.
3. Enforce size and time limits.
4. Evaluate LDAP server-side paged results controls where appropriate.
5. Verify server limits, ACLs, and consistency semantics during pagination.
6. Cap page counts and total entries exposed by the API.
7. Load-test concurrent paginated requests.

Spring Data LDAP repositories **do not support pagination/sorting the same way relational database repositories do** due to LDAP protocol characteristics. If LDAP paging controls are required, use compatible Spring LDAP/JNDI APIs and test against your target server; never assume a repository method taking `Pageable` behaves like Spring Data JPA.

### 12.2. Never Hold a Raw NamingEnumeration and Emit on the Event Loop

An anti-pattern is obtaining a `NamingEnumeration<SearchResult>` and wrapping it in `Flux.generate(...)` to iterate on the event loop. JNDI enumerations can perform blocking I/O during `hasMore()` or `next()`. If building a low-level streaming adapter:

- Run the entire enumeration traversal on a blocking scheduler.
- Ensure enumeration and context cleanup on completion, error, and cancellation.
- Account for thread affinity, connection lifetimes, and load.
- Never promise server-side backpressure if the LDAP provider does not support it.

For most business APIs, a size-bounded query mapped completely on a worker before returning the response is **easier to control and safer**.

## 13. LDAP Write Operations in WebFlux Applications

Directory writes are also blocking. Example API replacing `mail` for a valid UID. Synchronous core:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Service;

@Service
public class BlockingPersonWriter {

    private final LdapTemplate ldap;

    public BlockingPersonWriter(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public void replaceEmail(String uid, String email) {
        if (uid == null || uid.isBlank() || uid.length() > 64) {
            throw new IllegalArgumentException("Invalid uid");
        }
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Invalid email");
        }

        Name personDn = LdapNameBuilder
            .newInstance("ou=people")
            .add("uid", uid)
            .build();

        ModificationItem change = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", email)
        );

        ldap.modifyAttributes(personDn, new ModificationItem[]{change});
    }
}
```

Reactive layer:

```java
import org.springframework.stereotype.Component;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Component
public class ReactivePersonWriter {

    private final BlockingPersonWriter blocking;

    public ReactivePersonWriter(BlockingPersonWriter blocking) {
        this.blocking = blocking;
    }

    public Mono<Void> replaceEmail(String uid, String email) {
        return Mono.fromRunnable(
                () -> blocking.replaceEmail(uid, email)
            )
            .subscribeOn(Schedulers.boundedElastic())
            .then();
    }
}
```

`Mono.fromRunnable` emits no items, only completion or error. Calling `then()` clearly communicates the `Mono<Void>` result type. DN construction goes through `LdapNameBuilder`, yet the application still must **authenticate the caller and verify permission to edit that account**. Never let clients choose arbitrary DNs, OU branches, or LDAP attributes.

### 13.1. Do Not Forget Error Handling on HTTP Updates

Example controller:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Mono;

record EmailUpdateRequest(String email) {}

@RestController
@RequestMapping("/api/people")
class PersonWriteController {

    private final ReactivePersonWriter writer;

    PersonWriteController(ReactivePersonWriter writer) {
        this.writer = writer;
    }

    @PutMapping("/{uid}/email")
    Mono<ResponseEntity<Void>> replaceEmail(
            @PathVariable String uid,
            @RequestBody Mono<EmailUpdateRequest> request) {

        return request.flatMap(body ->
            writer.replaceEmail(uid, body.email())
        ).thenReturn(ResponseEntity.noContent().build());
    }
}
```

`204 No Content` is produced **only after the Mono completes successfully**. If LDAP Modify throws an error, the publisher does not complete normally and the call must not return `204`. This is a technical example; add stricter validation, Spring Security authorization, and clear exception mapping.

**Crucial note:** an HTTP client disconnecting or a Reactor timeout expiring does not guarantee an already-sent Modify command is aborted on the server. Implement idempotency policies and state verification when outcomes are uncertain.

## 14. @Transactional with LDAP When the Caller Is Reactive

Spring supports multiple transaction managers. For Spring LDAP, `ContextSourceTransactionManager` provides an **imperative compensating transaction mechanism** using thread-bound resources/`DirContext`, not a `ReactiveTransactionManager` for LDAP.

An easy-to-misuse pattern:

```java
// MISLEADING: annotation wraps Mono creation,
// not necessarily the deferred LDAP call.
@Transactional(transactionManager = "ldapTxManager")
public Mono<Void> transferMember(...) {
    return Mono.fromRunnable(() -> ldapTemplate.modifyAttributes(...))
        .subscribeOn(Schedulers.boundedElastic());
}
```

With an imperative manager, standard transaction proxies intercept **publisher creation**, while operations inside `Mono` execute **later upon subscription and potentially on another thread**. Do not assume the LDAP steps here participate in the same compensating transaction.

### 14.1. Correct Pattern: Keep the Transaction Inside the Imperative Service

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class BlockingMembershipWorkflow {

    private final LdapTemplate ldap;

    public BlockingMembershipWorkflow(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    @Transactional(transactionManager = "ldapTxManager")
    public void moveMember(
            Name sourceGroup,
            Name targetGroup,
            Name memberFullDn) {

        modify(sourceGroup, DirContext.REMOVE_ATTRIBUTE, memberFullDn);
        modify(targetGroup, DirContext.ADD_ATTRIBUTE, memberFullDn);
    }

    private void modify(
            Name groupRelativeDn, int operation, Name memberFullDn) {
        ModificationItem item = new ModificationItem(
            operation,
            new BasicAttribute("member", memberFullDn.toString())
        );
        ldap.modifyAttributes(
            groupRelativeDn, new ModificationItem[]{item}
        );
    }
}
```

And in the reactive adapter (a separate bean):

```java
import javax.naming.Name;

import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Mono<Void> moveMemberReactive(
        BlockingMembershipWorkflow workflow,
        Name from,
        Name to,
        Name member) {

    return Mono.fromRunnable(
            () -> workflow.moveMember(from, to, member)
        )
        .subscribeOn(Schedulers.boundedElastic())
        .then();
}
```

Now the **entire public imperative call `moveMember(...)`** executes on a `boundedElastic` worker **after subscription**. When `workflow` is Spring-managed and invoked through its transaction proxy, the transaction boundary spans both synchronous operations on the same thread.

This only takes effect if `ldapTxManager` and `TransactionAwareContextSourceProxy` are properly configured for `LdapTemplate`/`ContextSource`. It remains **client-side compensation** and **does not guarantee multi-entry ACID transactions**, isolation, or rollback if the LDAP server drops the connection.

**Never split two Modify commands into parallel `Mono` calls inside `flatMap`** expecting a thread-bound transaction to propagate across both workers.

## 15. Security and Tracing Context Across Thread Hops

In WebFlux with Spring Security Reactive, authentication context travels via **Reactor Context**, not by assuming a fixed `ThreadLocal` is readable across every thread.

A common mistake:

```java
// DO NOT rely on assuming ThreadLocal holds the caller on the worker.
return Mono.fromCallable(() -> {
    var auth = SecurityContextHolder.getContext().getAuthentication();
    return blockingDirectory.findByUid(uid);
}).subscribeOn(Schedulers.boundedElastic());
```

Depending on version and context-propagation settings, `SecurityContextHolder` may not contain the expected identity. Safer practice is extracting/validating the caller in the **reactive security layer** and **passing required info explicitly** to the blocking service.

Illustrative example:

```java
import org.springframework.security.core.context.ReactiveSecurityContextHolder;

public Mono<PersonView> findAuthorized(String uid) {
    return ReactiveSecurityContextHolder.getContext()
        .switchIfEmpty(Mono.error(
            new IllegalStateException("No security context")
        ))
        .flatMap(context -> {
            String principalName =
                context.getAuthentication().getName();

            return Mono.fromCallable(
                    () -> authorizedBlockingLookup(uid, principalName)
                )
                .subscribeOn(Schedulers.boundedElastic());
        });
}
```

`authorizedBlockingLookup(uid, principalName)` is a **custom business method**: it checks the principal's permissions and performs the synchronous LDAP lookup. Merely passing a principal name does not grant permissions; application authorization and LDAP ACLs still must be enforced.

For tracing/logging, Reactor Context or proper OpenTelemetry/Micrometer integration is generally more reliable than assuming MDC `ThreadLocal` propagates intact across schedulers. Pass `requestId` down to the service and use tested context-propagation mechanisms.

### 15.1. Do Not Confuse Caller Identity with LDAP Bind Identity

An application can:

- Authenticate HTTP callers via OAuth2/JWT/session.
- Use an **LDAP service account** to look up entries.
- Authorize the caller before querying or modifying attributes.

An LDAP bind account **does not substitute** for HTTP caller authorization. Never pass user-supplied principals/credentials arbitrarily into `LdapContextSource`. If the application must authenticate users against LDAP, design a dedicated bind workflow with TLS, rate limiting, and credential handling rules rather than equating a successful search with authentication.

## 16. Cancellation: If the Client Disconnects, Does LDAP Stop?

Suppose WebFlux is waiting on a slow search:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant W as WebFlux event loop
    participant B as boundedElastic worker
    participant L as LDAP server
    C->>W: GET /api/people/lan
    W->>B: subscribeOn Callable
    B->>L: LDAP Search
    C--xW: Cancel request / connection lost
    W->>B: cancel subscription
    Note over B,L: I/O may still continue waiting for response
    L-->>B: Returns result or provider-side timeout
```

Reactive Streams cancellation is a **subscription cancellation signal**. It does not guarantee an LDAP Abandon request is sent or the socket closes immediately to halt server work. Providers and blocking calls handle interrupts differently.

For reads, the main consequence is wasted worker/connection capacity and server load after the HTTP client leaves. For writes, the risk is higher:

- The `modifyAttributes` request may already have been applied by the server.
- The HTTP client may retry after seeing no response.
- Without idempotency/reconciliation, the client may apply the change twice or hit duplicate-value errors.
- Never conclude "canceled request = LDAP data unchanged."

Design must combine **JNDI read timeouts**, scheduler/concurrency limits, API idempotency protocols, and post-error state verification. Relying on `Mono.timeout` alone is insufficient.

## 17. Backpressure Cannot Create Non-Blocking LDAP Network I/O

Reactive Streams supports requesting elements via `request(n)`. That helps when the source publisher itself streams data incrementally. However, when the source is:

```java
List<PersonView> results = ldapTemplate.search(...);
```

the server has already delivered data via LDAP/JNDI and the `List` is already built before:

```java
Flux.fromIterable(results)
```

emits elements downstream one by one.

This highlights three distinct control levels:

1. **Downstream backpressure:** paces processing of `PersonView` items already in Java memory.
2. **Concurrency control:** limits how many blocking LDAP operations run simultaneously.
3. **Server-side result limiting/paging:** limits how much data the LDAP server returns per operation.

To protect large directories, combine **sensible base/scope/filters** with LDAP limits, not merely wrapping a `List` in `Flux`. If clients need pagination, design explicit API page token/size contracts and verify LDAP server support.

## 18. Configuring Secure LDAP Connections in WebFlux Apps

Even though the HTTP layer is reactive, LDAP security still follows standard rules:

- **Use LDAPS or StartTLS**, verifying certificate chains and hostnames; avoid simple bind over unprotected connections.
- Store bind passwords in a secret manager or protected environment variables; never log them.
- Grant service accounts least-privilege read/write rights scoped by DN/attribute.
- Verify `objectClass` schemas and base DNs before querying.
- Use `LdapQueryBuilder` or parameter binding; avoid raw filter injection.
- Cap input sizes, result counts, search depth, and API request rates.
- Never cache or share a raw `DirContext` without thread-safety guarantees across HTTP requests.
- If using connection pooling, check compatibility with TLS/StartTLS and bind identities.

WebFlux code may return `Mono`/`Flux` from every controller, yet the **LDAP connection pool remains bounded**. Size the scheduler alongside available connections/contexts and directory capacity.

### 18.1. Multi-Tenant Concerns and Base DNs

If the application partitions employees by OU:

```text
ou=tenant-a,dc=example,dc=org
ou=tenant-b,dc=example,dc=org
```

never let clients freely supply an LDAP base or raw filter to search across tenants. Even if inputs are properly escaped, the application must enforce **tenant isolation** and ACLs. Resolve the OU/base from the authenticated identity and a server-side allowlist, never from arbitrary DN strings.

## 19. Unit Testing the Reactive Adapter with StepVerifier

Unit tests for the bridge should verify:

- The blocking service **has not run** before subscription.
- Upon subscription, the call executes **exactly once**.
- Service returns `null` → publisher completes empty.
- Service throws an exception → publisher emits an error; never returns a fake `Mono.empty()`.
- Execution does not occur on the event-loop thread in real configurations.
- Conditional retry/cancellation behaves as designed without unintended repeats.

Example using JUnit 5, Mockito, and `reactor-test`:

```java
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveDirectoryGatewayTest {

    @Test
    void ldapCallIsDeferredUntilSubscription() {
        BlockingDirectoryService blocking =
            mock(BlockingDirectoryService.class);

        when(blocking.findByUid("lan"))
            .thenReturn(new PersonView(
                "lan", "Lan Nguyen", "lan@example.org"
            ));

        ReactiveDirectoryGateway gateway =
            new ReactiveDirectoryGateway(blocking);

        Mono<PersonView> result = gateway.findByUid("lan");

        verifyNoInteractions(blocking);

        StepVerifier.create(result)
            .expectNext(new PersonView(
                "lan", "Lan Nguyen", "lan@example.org"
            ))
            .verifyComplete();

        verify(blocking, times(1)).findByUid("lan");
    }

    @Test
    void notFoundCompletesWithoutValue() {
        BlockingDirectoryService blocking =
            mock(BlockingDirectoryService.class);

        when(blocking.findByUid("unknown")).thenReturn(null);

        ReactiveDirectoryGateway gateway =
            new ReactiveDirectoryGateway(blocking);

        StepVerifier.create(gateway.findByUid("unknown"))
            .verifyComplete();
    }

    @Test
    void ldapFailureRemainsError() {
        BlockingDirectoryService blocking =
            mock(BlockingDirectoryService.class);

        when(blocking.findByUid("lan"))
            .thenThrow(new IllegalStateException("LDAP unavailable"));

        ReactiveDirectoryGateway gateway =
            new ReactiveDirectoryGateway(blocking);

        StepVerifier.create(gateway.findByUid("lan"))
            .expectError(IllegalStateException.class)
            .verify();
    }
}
```

If you want to prove the source runs on a dedicated scheduler, inject a named scheduler into the adapter and **observe the executing thread inside the fake blocking service**. Do not claim the `StepVerifier` test above alone proves thread offloading; it primarily verifies lazy execution, signals, and error propagation.

### 19.1. Testing Timeouts and Cancellation

Use a fake LDAP service capable of controlled blocking (`CountDownLatch`/test stub) and verify `Mono.timeout` emits the expected error. However, **never write a test assuming cancellation reliably terminates the blocking call**.

A thorough test distinguishes:

- Whether the HTTP publisher timed out.
- Whether the actual worker finished or remains blocked.
- How many tasks queue up when requests cancel continuously.
- Whether scheduler limits and JNDI read timeouts reclaim resources.

In real integration tests, simulate network drops or read timeouts only against a dedicated test LDAP server, never disrupting production.

## 20. Integration Testing from WebFlux to Real LDAP

### 20.1. Test Environment Components

An end-to-end test should launch:

1. The Spring Boot WebFlux application (Netty or chosen server).
2. Spring Data LDAP / `LdapTemplate` configured against a test directory.
3. An embedded LDAP server or Testcontainers instance seeded with the fixture from Section 5.
4. A test bind account with appropriate search permissions.
5. `WebTestClient` to issue HTTP requests and assert statuses/payloads.
6. Network, schema, DN, SSL/TLS, and cleanup controls, avoiding production directories.

Sample Maven dependencies:

```xml
<!-- Example for Spring Boot 4.x. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux-test</artifactId>
    <scope>test</scope>
</dependency>
```

On **Spring Boot 4.x**, `spring-boot-starter-webflux-test` supplies WebFlux testing support, `WebTestClient`, and related test dependencies. On **Spring Boot 3.x**, use `spring-boot-starter-test` and `reactor-test` alongside `spring-boot-starter-webflux`; do not copy the 4.x test starter into a 3.x project. Check Spring Boot BOM/managed versions instead of pinning incompatible versions. If a project includes both `spring-boot-starter-web` and `spring-boot-starter-webflux`, check the **web application type** because Spring Boot follows specific framework selection rules; never assume WebFlux is active merely because the dependency is present.

### 20.2. Integration Testing HTTP Status and Body

JUnit 5 example:

```java
import static org.springframework.boot.test.context.SpringBootTest.WebEnvironment.RANDOM_PORT;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webtestclient.autoconfigure.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = RANDOM_PORT)
@AutoConfigureWebTestClient
@ActiveProfiles("ldap-test")
class DirectoryWebFluxIT {

    @Autowired
    private WebTestClient client;

    @Test
    void findsLanThroughWebFluxAndLdap() {
        client.get()
            .uri("/api/people/lan")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.uid").isEqualTo("lan")
            .jsonPath("$.displayName")
                .isEqualTo("Lan Nguyen");
    }

    @Test
    void returns404WhenDirectoryHasNoMatchingUid() {
        client.get()
            .uri("/api/people/does-not-exist")
            .exchange()
            .expectStatus().isNotFound();
    }
}
```

The `AutoConfigureWebTestClient` import above is for **Spring Boot 4.x**. On **Spring Boot 3.x**, replace it with `org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient`. The `ldap-test` profile must point to the test directory fixture and never use production accounts. When testing authorization, send appropriate tokens/credentials; the example above assumes the endpoint is permitted in the test environment.

### 20.3. Test Matrix Protecting the Event Loop and Directory

| Test | Approach | What to Verify |
|---|---|---|
| Search succeeds | GET Lan | 200, expected data from LDAP |
| Not found | GET absent UID | 404, not treated as a socket error |
| LDAP server stopped | Stop test directory | 503/502 per error policy, never 404 |
| Wrong bind account | Change test credentials | No fake data returned, no secrets leaked |
| High LDAP latency | Make test server respond slowly | Event loop keeps serving non-LDAP endpoints |
| Provider timeout | Test JNDI read timeout | Worker is freed when provider times out |
| Reactor timeout | Timeout shorter than operation | HTTP ends per policy; do not claim LDAP call aborted |
| Burst of HTTP requests | Controlled load test | Scheduler/LDAP pool does not grow unbounded |
| Client cancels request | Cancel subscription | No fake response; reconcile for writes |
| Modify attribute | PUT email on test entry | 204 only after write succeeds; verify in LDAP afterward |
| LDAP schema/ACL error | Use under-privileged account | Error classified properly, never returns success |
| Filter with special chars | UID containing `*`, `(`, `)` | No filter expansion or LDAP injection |
| Transactional service | Failure after first Modify | Compensation works as configured and limits are noted |

`BlockHound` can help **detect blocking operations on disallowed threads** in suitable test setups. It does not replace integration tests because coverage depends on instrumentation, JDK, libraries, and Reactor versions.

## 21. Production Troubleshooting

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| Entire WebFlux app slows when LDAP is slow | Calling `LdapTemplate` directly on event loop | Profile threads/stacks; wrap blocking source in `fromCallable + subscribeOn` |
| Controller returns `Mono` but still blocks | LDAP call occurs before `Mono.just` | Check execution timing and source thread |
| `IllegalStateException: block() ... not supported` | Calling `block()` on an event-loop/non-blocking thread | Return publisher and compose operators |
| Many `boundedElastic` workers waiting | LDAP read timeout too long, slow directory, traffic spike | Measure queues/workers; tune JNDI timeouts and concurrency limits |
| Reactor times out yet LDAP server keeps working | Cancellation does not stop JNDI I/O | Combine provider timeouts and monitor late completions |
| GET returns 404 when directory is down | `onErrorResume -> Mono.empty()` | Never swallow exceptions; classify 503/502 |
| GET returns incomplete data | Wrong base DN/ACL/attribute projection/scope | Check bind identity, DN, filter, and attributes |
| PUT returns 204 despite LDAP write error | Manual `subscribe()` or swallowed `onError` | Return the write publisher and check result on completion |
| Duplicate LDAP group member on retry | Modify already applied before response dropped | Design idempotency and reconciliation |
| HTTP user info lost after thread switch | Relying on `ThreadLocal` instead of Reactor Context | Pass identity/authorization context explicitly |
| `@Transactional` does not compensate | Deferred operation outside imperative transaction | Put transaction on the blocking service method invoked inside Callable |
| `Flux` consumes too much RAM | Search already loaded entire List before emitting | Server-side limits/paging; avoid fake streaming |
| Read-after-write returns stale data | LDAP replica/cache lag | Check topology/endpoints and consistency requirements |

### 21.1. Valuable Logs and Metrics

Prioritize recording:

- Operation type: `ldap.search`, `ldap.lookup`, `ldap.modify`.
- Loggable search base/attributes, never raw credentials or excessive PII.
- LDAP call duration, scheduler wait duration, returned entry count.
- Exception class, LDAP result code, and sanitized cause.
- Correlation ID for the HTTP request spanning WebFlux → adapter → LDAP service.
- Timeouts, cancellations, and active worker counts.
- Distinguish `outcome=UNKNOWN` from `FAILED`/`SUCCESS` when a write loses its response.

Avoid logging bind passwords, user tokens, private certificates, or dumping full LDAP entries. A canceled operation may lack an HTTP response, yet should still emit telemetry needed for reconciliation.

## 22. When Should You Consider Spring MVC Instead of WebFlux?

WebFlux shines when most application I/O is genuinely non-blocking and you need to compose reactive data sources. However, if primary requests only do:

```text
HTTP request
  -> LdapRepository.findById(...)
  -> return JSON
```

then most of the request time is still blocked on LDAP. **Spring MVC** with appropriate worker threads, or servlet/virtual threads depending on runtime version, can be simpler for blocking-heavy applications.

| Scenario | Consideration |
|---|---|
| Application mostly makes synchronous LDAP calls | Spring MVC, or WebFlux with a clear bridge; compare operational complexity |
| Application orchestrates many reactive HTTP/event streams with occasional LDAP lookups | WebFlux + `boundedElastic` for the LDAP portion |
| Very large LDAP queries requiring true streaming | Evaluate server-side paging and driver capabilities; `Flux` alone is insufficient |
| Multi-system transactions and frequent group updates | Design explicit workflows, compensation, and dedicated scheduler if using WebFlux |
| Very high load against few LDAP connections | Bulkheads, policy-compliant caching, HTTP backpressure, and server limits |
| Option to adopt a reactive-native data source | Evaluate architectural trade-offs against consistency/identity requirements |

**The goal is not "everything must be reactive."** The goal is never blocking the event loop and never promising non-blocking/backpressure guarantees that the current LDAP client cannot provide.

## 23. Practice Exercises

### Exercise 1 — Analyzing Event-Loop-Blocking Code

Explain why:

```java
PersonEntry person = repository.findById(dn).orElse(null);
return Mono.justOrEmpty(person);
```

still blocks WebFlux. Rewrite it using `Mono.fromCallable` and `subscribeOn(Schedulers.boundedElastic())`. State when the LDAP call actually executes.

### Exercise 2 — 404 vs. 503

A service returns `null` when a UID does not exist and throws `CommunicationException` when the LDAP server disconnects. Design a controller returning `404` for the first case and `503` for the second. Why is `onErrorResume(ex -> Mono.empty())` wrong?

### Exercise 3 — Layered Timeout Design

An API has a `5s` timeout, JNDI read timeout is `30s`, and the LDAP server hangs. What happens after `5s`? Is the worker guaranteed to stop? Redesign connect, read, and Reactor timeouts under a controlled time budget.

### Exercise 4 — Choosing How to Return Lists

An LDAP search returns a `List<PersonView>` of 50,000 entries. You wrap it with `Flux.fromIterable`. Why does this fail to reduce the data JNDI already loaded? Propose mitigations using filters/base, server-side limits, and paging.

### Exercise 5 — Write Behavior When Requests Cancel

An HTTP client sends a command to add a `member` to an LDAP group and immediately disconnects. The app receives cancellation. Is it certain the Modify did not succeed? Design an idempotent/reconciliation mechanism ensuring target membership state.

### Exercise 6 — @Transactional Across the Reactive Boundary

A WebFlux handler calls `Mono.fromRunnable(() -> ldapTemplate.modifyAttributes(...))` and puts `@Transactional` on the method returning `Mono<Void>`. Why is the imperative transaction not guaranteed to wrap the LDAP call? Move the annotation to a public blocking service method invoked via proxy **inside the Runnable on the worker**.

### Exercise 7 — Security Context and DNs

In a pipeline with Reactor `SecurityContext`, an adapter uses `SecurityContextHolder` on `boundedElastic` to fetch the principal. Identify the risk and rewrite it to extract the principal beforehand, check authorization, and pass identity/tenant into the service. Use `LdapNameBuilder` for DNs and query builders for filters.

### Exercise 8 — Designing a Load Test

Run high-concurrency WebFlux requests against a slow directory. Monitor event-loop responsiveness, `boundedElastic` queue depth, LDAP read timeouts, connection count, and HTTP p95 latency. Tune concurrency limits rather than blindly increasing thread counts.

## 24. Implementation Checklist

| Question | Target |
|---|---|
| Is the current LDAP client blocking? | `LdapTemplate` / Spring Data LDAP repositories are treated as synchronous |
| Is the blocking call inside Callable/Runnable? | Never executed before publisher creation |
| Is `subscribeOn(boundedElastic)` or a dedicated scheduler applied? | Never blocks the event loop |
| Are `block()` / manual `subscribe()` avoided in handlers? | Preserves HTTP lifecycle |
| Is GET `null` distinguished from errors? | 404 separated from 503/502 |
| Are JNDI connect/read timeouts configured? | Prevents workers from hanging indefinitely |
| Does Reactor timeout have a clear policy? | Cancellation is not mistaken for guaranteed LDAP I/O abort |
| Are concurrency, schedulers, and LDAP pools bounded? | Prevents overloading the directory or JVM |
| Is `Flux` wrapping a full in-memory List? | Do not claim server-side backpressure |
| Are LDAP writes guarded by retry/idempotency rules? | Avoids duplicate writes when outcomes are uncertain |
| Are LDAP transactions placed at the blocking service boundary? | Avoids mixing up reactive and imperative `@Transactional` |
| Are principal/tenant passed explicitly? | Does not rely on ThreadLocal across threads |
| Are LDAPS/StartTLS and ACLs enforced? | Protects credentials, DNs, and data |
| Are there integration tests against a real directory? | Verifies mapping, schema, filters, timeouts, and errors |
| Are scheduler and LDAP latencies observed? | Detects saturation before application meltdown |

## 25. Conclusion and References

**Spring Data LDAP and `LdapTemplate` are synchronous LDAP access APIs.** When using them in WebFlux, **never run JNDI on the event loop** and never assume a `Mono` magically makes LDAP non-blocking. Wrap calls in `Mono.fromCallable(...)` or `Mono.fromRunnable(...)`, add `subscribeOn(Schedulers.boundedElastic())`, and keep the imperative LDAP access layer cleanly separated from reactive controllers.

This bridge protects the event loop, yet does not eliminate blocking I/O, create server-side backpressure, guarantee cancellation aborts LDAP Modify, or turn LDAP transactions into reactive/ACID transactions. Reliable production use requires **JNDI timeouts, concurrency bounds, proper schema/DN/filter/ACL controls, write retry/idempotency policies, explicit security-context passing, and integration tests** from HTTP down to the directory.

Official references:

- [Spring Framework — WebFlux Overview and Concurrency Model](https://docs.spring.io/spring-framework/reference/web/webflux/new-framework.html)
- [Spring Framework — WebFlux Annotated Controllers](https://docs.spring.io/spring-framework/reference/web/webflux/controller.html)
- [Project Reactor — FAQ: How Do I Wrap a Synchronous, Blocking Call?](https://projectreactor.io/docs/core/release/reference/faq.html)
- [Project Reactor — Threading and Schedulers](https://projectreactor.io/docs/core/release/reference/coreFeatures/schedulers.html)
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [RFC 4515 — LDAP Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515)
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [Spring Boot — LDAP Configuration and Base Environment](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Oracle JNDI — LDAP Read Timeout](https://docs.oracle.com/javase/tutorial/jndi/newstuff/readtimeout.html)
- [Oracle JNDI — LDAP Service Provider](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap.html)
- [Spring LDAP — Compensating Transaction Support](https://docs.spring.io/spring-ldap/reference/transaction-support.html)
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html)
