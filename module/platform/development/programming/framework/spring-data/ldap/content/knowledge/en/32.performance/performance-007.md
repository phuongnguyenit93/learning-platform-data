# Tuning Pool Size, Timeouts, and Concurrency

> **Chapter:** Performance  
> **Module:** Spring Data LDAP — accessing LDAP directory services via Spring Data LDAP repositories and Spring LDAP `LdapTemplate`, mapping hierarchical entries to Java; covering DN, `objectClass`, schema, repository/LdapTemplate queries, CRUD, safe filters, connection security, and directory testing.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why an LDAP context/connection is a managed resource, why a single `DirContext` must never be shared across threads, and what problems pooling solves.
2. Distinguish **Spring LDAP Pool 2** from **native JNDI LDAP pooling**, choose one suitable mechanism, and avoid stacked pooling layers.
3. Estimate pool size using throughput/latency metrics and Little's Law, then adjust for server limits, application replica count, and peak load.
4. Configure `PooledContextSource`, `PoolConfig`, validation/eviction, and `LdapTemplate` according to your Spring LDAP version.
5. Distinguish **pool borrow wait**, **connect timeout**, **LDAP read timeout**, **search time limit**, and **request/job deadline**.
6. Control concurrency with pools, bulkheads/semaphores, executors, and backpressure; avoid unbounded queues or overloading the directory.
7. Read pool and LDAP metrics, and diagnose pool exhaustion, stale contexts, slow searches, and retry storms.
8. Design load tests and verify TLS/ACLs, paging cookies, referrals, and failure scenarios before deploying to production.

## 1. Why Tune Pooling and Concurrency?

Every Spring LDAP operation needs an LDAP context to communicate with the directory. For example:

```java
List<DirectoryPerson> people =
    ldapTemplate.search(query, personMapper);
```

In typical usage, `LdapTemplate` requests a context from `ContextSource`, performs the JNDI operation, closes enumerations, and releases the context upon completion. Without pooling, creating a context can involve opening a TCP/TLS connection, binding the service identity, and initializing required state.

As traffic grows, repeatedly opening new connections adds overhead and pressures the LDAP server. A pool retains pre-created contexts for reuse. However, too small a pool forces requests to wait; too large a pool sends too many concurrent connections to the directory, consuming resources and potentially degrading overall system performance.

```mermaid
flowchart LR
    A["HTTP requests / jobs"] --> B["Spring service"]
    B --> C["LdapTemplate"]
    C --> D["PooledContextSource"]
    D --> E["Pool: active / idle / waiters"]
    E --> F["LDAP server"]
    F --> E
```

A pool is a **context manager**, not a mechanism that makes the LDAP server execute faster. If queries are slow due to unindexed filters, overly broad base DNs, resource-starved servers, or network issues, increasing connection count can make matters worse.

### Three Quantities to Distinguish

| Quantity | Meaning | Operational Question |
| --- | --- | --- |
| **Pool size** | Number of contexts/connections the pool can retain or issue | How many contexts may be active concurrently? |
| **Request concurrency** | Number of requests/jobs calling LDAP at once | How many threads may be waiting for or using LDAP? |
| **LDAP throughput** | Operations processed by the server per unit time | How many operations/second can the directory genuinely handle at acceptable latency? |

Never assume these three numbers are equal. An HTTP request might call LDAP zero times, run multiple operations sequentially, or execute multiple LDAP operations in parallel. A paged search may hold a single context for an extended period even while processing page by page.

## 2. Context Lifecycle and Thread-Safety Rules

Common components:

- **`ContextSource`:** provides `DirContext`/`LdapContext` according to configured URL, base DN, and bind identity.
- **`LdapContextSource`:** common Spring LDAP implementation; creates JNDI-based contexts.
- **`LdapTemplate`:** implementation of `LdapOperations`; manages contexts and resources within the scope of an operation.
- **`PooledContextSource`:** decorator issuing contexts from a Spring LDAP pool.
- **`DirContext`/`LdapContext`:** JNDI context representing an active LDAP session.

**Never share a single `DirContext` across multiple threads.** JNDI contexts are not designed as thread-safe objects shared across concurrent requests. Inject a singleton `LdapOperations`/`LdapTemplate` and let the template/context source manage contexts per operation.

`LdapTemplate` is typically used as a singleton Spring bean because it holds configuration and dependencies, while actual contexts are borrowed and released per operation. Never store a borrowed context in a singleton field, cache, or HTTP session.

### Flow with a Pool

```mermaid
sequenceDiagram
    participant S as Service
    participant T as LdapTemplate
    participant P as PooledContextSource
    participant L as LDAP server
    S->>T: search / lookup / modify
    T->>P: getReadOnlyContext / getReadWriteContext
    P->>P: Borrow idle context or create new
    P->>L: LDAP operation
    L-->>P: LDAP response
    P-->>T: Operation result
    T->>P: close / release context
    P->>P: Return context to pool or discard
    T-->>S: DTO / entity / result
```

Calling `close()` on a pool-managed context usually means **returning the context to the pool** through a wrapper; it does not necessarily close the underlying physical TCP socket. Whenever your code obtains a context directly from `ContextSource` without a managing wrapper, it must close it in a `finally`/try-finally block.

## 3. Two Pooling Approaches: Spring LDAP Pool 2 vs. Native JNDI

### 3.1. Spring LDAP Pool 2

Spring LDAP provides a pooling module built on **Apache Commons Pool 2**. Key classes:

```java
org.springframework.ldap.pool2.factory.PooledContextSource
org.springframework.ldap.pool2.factory.MutablePooledContextSource
org.springframework.ldap.pool2.factory.PoolConfig
org.springframework.ldap.pool2.validation.DefaultDirContextValidator
```

Advantages:

- Pool management through Spring LDAP abstractions.
- Configures total context limits, per-key limits, borrow wait timeouts, and validation.
- Exposes pool state via API/JMX/metrics depending on version and integration.
- Provides a mutable wrapper when request controls must be modified on pooled contexts.

For applications needing controlled pooling, this is usually clearer than enabling native JNDI pooling with opaque lifecycle behavior.

### 3.2. Native JNDI LDAP Pooling

`LdapContextSource.setPooled(true)` enables pooling managed by the **JNDI LDAP provider**. This differs from Spring LDAP Pool 2:

| Criterion | Spring LDAP Pool 2 | Native JNDI Pooling |
| --- | --- | --- |
| Management | Spring LDAP + Commons Pool 2 | JDK LDAP provider |
| Configuration | `PooledContextSource`/`PoolConfig` | Environment properties / JNDI context source |
| Validation | Configurable Spring pool validator | Provider/JDK-specific behavior |
| Metrics/control | Pool API and Commons Pool 2 | Depends on JDK provider |
| Use with StartTLS | Must test context wrapper and security state | Has known caveats with pooling and StartTLS |
| Application integration | Expressed cleanly via Spring beans | Tied to JNDI provider |

**Do not enable both pooling mechanisms on the same connection path without an explicit design.** Wrapping a source that also enables native JNDI pooling creates two connection-reuse layers, complicating validation, timeouts, metrics, and context closing.

For example, when using Spring LDAP Pool 2, disable native pooling on the target source:

```java
targetContextSource.setPooled(false);
```

Native pooling can fit plain JNDI applications or tightly controlled setups. For Spring applications, pick the mechanism your operations team can measure and verify.

References: [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html), [Oracle — JNDI LDAP Connection Pooling](https://docs.oracle.com/javase/tutorial/jndi/ldap/pool.html).

## 4. Adding the Pool 2 Module and Configuring by Version

If the application already uses the Spring Boot starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

To use Spring LDAP Pool 2, add the pool module compatible with the Spring LDAP version resolved by your project:

```xml
<dependency>
    <groupId>org.springframework.ldap</groupId>
    <artifactId>spring-ldap-pool2</artifactId>
</dependency>
```

Do not independently upgrade `spring-ldap-pool2` to a different version than `spring-ldap-core` just to obtain a newer constructor. Let Spring Boot BOM/dependency management select compatible versions and inspect the dependency tree if you encounter `NoSuchMethodError`/`NoClassDefFoundError`.

### Configuring Spring LDAP 4.1 and Later

Example Java configuration for a pool:

```java
package com.example.directory.config;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration(proxyBeanMethods = false)
public class DirectoryPoolConfiguration {

    @Bean("targetContextSource")
    LdapContextSource targetContextSource(
            @Value("${LDAP_URL}") String url,
            @Value("${LDAP_BASE_DN}") String base,
            @Value("${LDAP_BIND_DN}") String bindDn,
            @Value("${LDAP_BIND_PASSWORD}") String password) {

        LdapContextSource target = new LdapContextSource();
        target.setUrl(url);
        target.setBase(base);
        target.setUserDn(bindDn);
        target.setPassword(password);

        // Spring LDAP Pool will manage connections.
        target.setPooled(false);

        target.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "1000",
            "com.sun.jndi.ldap.read.timeout", "2000"
        ));
        return target;
    }

    @Bean("pooledContextSource")
    PooledContextSource pooledContextSource(
            @org.springframework.beans.factory.annotation.Qualifier(
                "targetContextSource")
            ContextSource target) {

        PoolConfig config = new PoolConfig();
        config.setMaxTotal(32);
        config.setMaxTotalPerKey(16);
        config.setMaxIdle(8);
        config.setMinIdle(2);
        config.setMaxWaitMillis(300L);
        config.setBlockWhenExhausted(true);
        config.setTestOnBorrow(true);
        config.setTestWhileIdle(true);
        config.setTimeBetweenEvictionRunsMillis(60_000L);

        // This constructor is available since Spring LDAP 4.1.
        PooledContextSource pool =
            new PooledContextSource(target, config);
        pool.setDirContextValidator(new DefaultDirContextValidator());
        return pool;
    }

    @Bean("ldapTemplate")
    LdapOperations ldapTemplate(
            @org.springframework.beans.factory.annotation.Qualifier(
                "pooledContextSource")
            ContextSource pooledSource) {
        return new LdapTemplate(pooledSource);
    }
}
```

The values in this example are **only an illustrative starting point**, not production sizing. The URL should be an LDAPS endpoint; bind credentials come from environment variables or a secret manager, never committed to source control. Truststore/CA and hostname verification must be properly configured on the JVM.

The Spring container manages bean lifecycles. Never create a new pool per request or hold onto contexts across requests.

### With Spring LDAP 3.3/4.0

In earlier versions, pool creation commonly used the single-argument constructor followed by setting the context source:

```java
PoolConfig config = new PoolConfig();

PooledContextSource pool = new PooledContextSource(config);
pool.setContextSource(targetContextSource);
pool.setDirContextValidator(new DefaultDirContextValidator());
```

The `PooledContextSource(ContextSource, PoolConfig)` constructor was introduced in Spring LDAP 4.1. If your project uses an older version, consult its matching Javadoc instead of copying newer examples. Commons Pool 2 setters may also change or be deprecated across library versions.

**Wiring note:** when declaring `ContextSource` or `LdapTemplate` beans manually, Spring Boot's LDAP auto-configuration may back off based on bean conditions. If you have multiple templates (read/write, multiple directories), use `@Qualifier` or `@Primary`; repositories must specify the right `ldapTemplateRef`. Ensure no auto-configured bean accidentally points to the unpooled target while services use the pooled source.

## 5. Choosing Pool Size: Measure, Do Not Guess

Pool size should be grounded in:

- Actual LDAP throughput (operations/second).
- Duration an operation holds a context.
- Peak load and bursts.
- Latency targets (P95/P99).
- Connection limits on the LDAP server and proxies.
- Application instance/pod count.
- Number of distinct pools (reader, writer, service account, job).
- Client and directory resources: file descriptors, threads, memory, TLS handshakes, bind load.

### 5.1. Using Little's Law for an Initial Estimate

Little's Law:

\[
L = \lambda \times W
\]

Where:

- `L`: average number of operations in the system (average concurrency);
- `λ`: throughput, operations per second;
- `W`: average duration of an operation, in seconds.

For example, for a workload with 250 LDAP operations/second where each operation holds a context for 40 ms on average:

\[
L = 250 \times 0.040 = 10
\]

On average there are about **10 concurrent operations**. If you want the pool running around 65% utilization at target load, a rough estimate is:

\[
Pool \approx \frac{10}{0.65} \approx 16
\]

Thus you can begin load testing with a pool of around **16 contexts** for this workload. This figure is not the final answer: measure latency under peak load, context hold times, request distributions, and server limits.

### 5.2. Why Not Make the Pool as Large as Possible?

When a pool nears saturation, adding contexts can raise throughput if the directory still has capacity. Beyond the server's threshold, however, it can:

- Increase threads/connections and memory consumption;
- Increase context switching, TLS state, binds, and server-side sessions;
- Run more concurrent searches against the same indexes;
- Overload directory CPU/I/O, slowing down **every** request;
- Amplify pressure during failovers/reconnects, causing connection storms;
- Mask inefficient queries instead of fixing the root cause.

Increase pool size incrementally during load tests while watching **P95/P99**, throughput, result codes, and server utilization. If raising pool size stops increasing throughput while latency climbs, you may have exceeded capacity or the bottleneck is not connection count.

### 5.3. Sum Connections Across the Entire Application

Pool sizes are normally configured **per JVM/process**, not cluster-wide.

Example:

| Component | Count | Pool Max per Instance | Nominal Max Total Connections |
| --- | ---: | ---: | ---: |
| API pods | 4 | 16 | 64 |
| Background workers | 2 | 8 | 16 |
| Admin/reporting service | 1 | 4 | 4 |
| **Total** | **7** | — | **84** |

If you also maintain separate reader/writer pools, sum each pool. Add monitoring, LDAP replication consumers, legacy applications, and admin tools before deciding quotas.

**Never configure 100 connections per pod and forget that 20 pods can open 2,000 connections.** Verify server limits, per-bind-identity limits, load balancer caps, and headroom reserved for operations/replication.

## 6. Choosing `maxTotal`, `maxTotalPerKey`, and Idle Sizes

Common pool settings (exact setter names depend on Commons Pool 2 version):

| Property | Meaning | How to Choose |
| --- | --- | --- |
| `maxTotal` | Total pooled contexts managed by the pool | Bounds total client and server resources |
| `maxTotalPerKey` | Per-key limit of the keyed pool | Prevents one context key from starving the pool; understand how the source keys contexts |
| `maxIdle` | Maximum idle contexts retained | Avoids keeping excessive unnecessary sockets |
| `minIdle` | Target minimum idle contexts maintained | Reduces context creation latency on bursts; avoid setting too high |
| `maxWaitMillis` | Max wait to borrow a context when exhausted | Must be finite and fit the request deadline |
| `blockWhenExhausted` | Whether callers wait when exhausted or fail immediately | If enabled, a sensible wait timeout is mandatory |
| `testOnBorrow` | Validate context before handing to borrower | Improves reliability at the cost of validation overhead |
| `testWhileIdle` | Validate idle contexts during eviction runs | Detects stale connections before a request borrows them |
| `timeBetweenEvictionRunsMillis` | Interval for idle inspection/eviction | Do not run too frequently and create check traffic |

`maxTotalPerKey` must be understood in terms of the **actual key** used by the pool (e.g., context type/bind credentials depending on setup); do not assume it simply means connections per URL. Check Javadoc for your version and measure metrics per pool.

### Role-Based Sizing Example

If an application has:

- 12 typical concurrent directory reads;
- 3 concurrent writes;
- 2 background jobs that may hold contexts longer;

you may consider separate **reader** and **writer/job** pools if topology and permissions call for isolation. Still, account for total connections and ensure pools do not compete against an unbudgeted shared limit.

A single pool is simpler to operate when all operations share the same endpoint, identity, and policy. Split pools only when justified by role, quota, workload isolation, latency class, or security boundaries.

## 7. Timeouts Are Layered — Not Just a Single Timeout

An LDAP request can wait at several points:

```mermaid
flowchart TD
    A["HTTP request / job"] --> B["Wait for pool borrow"]
    B --> C["Create TCP/TLS connection if pool must open new"]
    C --> D["Bind / establish context"]
    D --> E["LDAP operation / Search"]
    E --> F["Map result + business logic"]
    F --> G["Return HTTP response"]
```

Key timeouts:

| Timeout | Common Setting | Applies To |
| --- | --- | --- |
| **Pool borrow wait** | `PoolConfig.setMaxWaitMillis(...)` | Waiting for an idle/created context |
| **Connect timeout** | `com.sun.jndi.ldap.connect.timeout` | Establishing the LDAP connection |
| **Read timeout** | `com.sun.jndi.ldap.read.timeout` | Waiting for a response from the LDAP provider |
| **Search time limit** | `SearchControls.setTimeLimit(ms)` | Search time limit per JNDI request |
| **Application deadline** | Web server/service/job config | Total allowed runtime for a request/workflow |
| **Retry budget** | Application policy | Total time/attempts for transient-error retries |

`com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout` are properties of the **JDK LDAP provider**; not every LDAP client library honors them. Values are millisecond strings. With multiple fallback URLs, connection attempts can add up per endpoint.

### 7.1. Connect/Read Timeout Configuration Example

```java
source.setBaseEnvironmentProperties(Map.of(
    "com.sun.jndi.ldap.connect.timeout", "1000",
    "com.sun.jndi.ldap.read.timeout", "2000"
));
```

`connect.timeout` bounds connection establishment; `read.timeout` bounds how long the provider waits for response data. Neither is an end-to-end deadline, and neither replaces pool borrow timeout.

### 7.2. Search Time Limit Differs from Read Timeout

```java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setTimeLimit(1500);
controls.setCountLimit(100);
```

`setTimeLimit(1500)` sets a 1,500 ms search request time limit per JNDI semantics; the server/provider may return `timeLimitExceeded` if the search exceeds it. `setCountLimit(100)` limits result count, not paging cookies or wait time.

**Search time limit does not bound the whole Java method.** Pool borrowing, connect/bind, data mapping, and post-search logic still need their own budgets.

### 7.3. Timeout Budgets Must Fit the Deadline

Example API with a 4-second overall deadline:

| Step | Example Budget |
| --- | ---: |
| Pool wait | up to 300 ms |
| Connect/TLS/bind when opening new | up to 1,000 ms |
| LDAP response | up to 2,000 ms |
| Mapping/serialization/response overhead | around 500 ms |
| **Target total** | **3,800 ms** |

This is an example for **a single endpoint**, not a hard guarantee. Factor in multiple fallback URLs, retries, or sequential LDAP operations. Never configure 3 retries × 2 seconds when the HTTP gateway times out after 4 seconds.

**Rule:** lower-layer timeouts must leave enough time for the request to handle errors and respond; retries may only consume remaining deadline budget. Avoid keeping HTTP threads blocked long after the caller has timed out.

## 8. Pool Exhaustion and Backpressure

When all contexts are borrowed, the next request may:

- **Wait** until a context is returned;
- Be rejected immediately if the pool does not block when exhausted;
- Throw a borrow timeout error after waiting too long.

If every request waits on an unbounded queue while LDAP slows down, you create an **ever-growing request backlog**. Memory grows, threads saturate, and latency cascades to unrelated APIs.

### Signs of Pool Bottlenecks

- `active` remains near `maxTotal` for sustained periods;
- `idle` stays at 0;
- `waiters` rises;
- borrow latency and pool timeouts climb;
- throughput flattens while HTTP P95/P99 rises;
- directory operation latency may also rise (or stay low if the bottleneck is solely an undersized pool).

Distinguish an **undersized pool** from **slow LDAP operations**. If every context is held too long by heavy scans, raising `maxTotal` alone can overload the server further.

### Using a Bulkhead to Bound Concurrent Callers

A pool caps contexts, yet a service may also need to cap how many requests may wait on LDAP and shed load early when capacity is full. You can use a semaphore/bulkhead or bounded executor:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class LdapBulkhead {

    private final Semaphore permits = new Semaphore(20);

    public <T> T execute(Supplier<T> operation) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new LdapCapacityException(
                    "LDAP concurrency limit reached");
            }
            return operation.get();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new LdapCapacityException(
                "Interrupted while waiting for LDAP capacity", ex);
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }

    public static class LdapCapacityException extends RuntimeException {
        public LdapCapacityException(String message) {
            super(message);
        }
        public LdapCapacityException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

This is a minimal example; in a real application inject a singleton semaphore/bulkhead per **pool/endpoint role** rather than creating one per request. `Supplier` does not support checked exceptions; use a functional interface matching your service API. Route all relevant LDAP calls through the same bulkhead to enforce an aggregate cap.

Bulkhead limits **should not exceed pool capacity** arbitrarily. If the pool holds 16 contexts while the bulkhead allows 100 requests, 84 requests will still pile up waiting on the pool. Conversely, sizing the bulkhead slightly below the pool intentionally reserves contexts for background jobs or health checks.

### Bounded Queues, Never Unbounded Queues

For background jobs:

- Use executors with bounded worker counts and bounded queues.
- When the queue is full, apply rejection/backpressure instead of spawning unbounded threads.
- Keep batches small and limit concurrent directory scan jobs.
- Never let a job hold an LDAP context while waiting on a slow HTTP service or file upload.
- Enforce timeouts/cancellation and checkpoints for long-running work.

## 9. Validation, Eviction, and Stale Contexts

An idle context can lose its connection due to:

- LDAP server restarts;
- Firewalls/NAT dropping idle TCP connections;
- Load balancer session timeouts;
- Certificate/TLS state changes;
- Service account lockouts or password rotations;
- Directory server idle-session timeouts.

If the pool hands out a stale context, the first request using it can fail. Validation options:

### `testOnBorrow`

Validates a context before issuing it to a caller. This reduces the chance of receiving a broken context at the cost of **validation overhead** on every borrow.

### `testWhileIdle`

Periodically validates idle contexts during eviction runs. It catches stale contexts before requests borrow them, though a long interval allows broken contexts to linger briefly, while too short an interval increases check traffic.

### `DefaultDirContextValidator`

Spring LDAP Pool 2 supplies a default validator. Ensure the service bind account has permission for the validation operation and that the endpoint/context supports the check mechanism.

Configuration example:

```java
poolConfig.setTestOnBorrow(true);
poolConfig.setTestWhileIdle(true);
poolConfig.setTimeBetweenEvictionRunsMillis(60_000L);

pool.setDirContextValidator(new DefaultDirContextValidator());
```

This is a starting point for experimentation, not a rule to enable maximum validation everywhere. Measure validation overhead and evicted context counts; if the validator searches a base the account lacks permission to read, it can make the pool appear permanently unhealthy even when TLS and binds succeed.

### When the Pool Detects a Broken Context

The pool should discard rather than reuse invalid contexts. Still, an operation already in flight on a severed connection can fail. Validation **does not** automatically resolve writes whose responses were lost; write outcomes may remain UNKNOWN.

**Never blindly catch every error and retry on a fresh context.** For idempotent searches, bounded retries may be appropriate; for Add/Modify/Delete operations with lost responses, reconcile state before retrying.

## 10. Do Not Hold Contexts Longer Than Necessary

A request should borrow a context only for the brief span of its operation. Common anti-patterns:

- Acquiring a `DirContext` in a controller, passing it across layers, and holding it until the HTTP response finishes.
- Borrowing a context and then calling a slow HTTP service before closing it.
- Storing a context in a session for future requests.
- Sharing the same `LdapContext` across multiple threads.
- Holding a context in one long callback while processing thousands of entries and sleeping between batches.

### When Keeping the Same Connection Is Required: LDAP Paging

An intentional exception is the **RFC 2696 Simple Paged Results Control**. Paging sequences use cookies, and Spring LDAP requires keeping the same underlying connection for subsequent searches. Use `SingleContextSource.doWithSingleContext(...)` to wrap **the entire paging loop**.

That means the callback may hold one context longer than usual. Therefore:

- Run very few paging jobs concurrently;
- Process each page quickly without calling slow external services inside the callback;
- Enforce an overall job deadline and cancellation;
- If the connection drops, never assume the cookie can resume on a new context/server;
- When pools must support request controls, check `MutablePooledContextSource` for your exact version; mutable pooling does not eliminate the single-connection requirement.

Skeleton example:

```java
long count = SingleContextSource.doWithSingleContext(
    pooledContextSource,
    operations -> {
        PagedResultsControlExchangeDirContextProcessor processor =
            new PagedResultsControlExchangeDirContextProcessor(100);

        long processed = 0;
        do {
            List<PersonRow> page = operations.search(
                query,
                mapper,
                processor
            );
            processPageQuickly(page);
            processed += page.size();
        } while (processor.hasMore());

        return processed;
    }
);
```

This snippet illustrates **Spring LDAP 4.1+**; older branches use a different processor class. Keep query/base/scope/filter consistent and use one processor per sequence. Never open a new callback per page.

References: [RFC 2696 — Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696.html), [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html).

## 11. Efficient Queries Reduce Pool Pressure

A well-tuned pool cannot rescue a bad query. Optimize directory queries before increasing connection counts.

### Choose Narrow Base DNs and Scopes

Instead of searching from the root naming context:

```java
// Narrower if business logic only needs employees:
query().base("ou=people")
       .where("objectClass").is("inetOrgPerson");
```

Common search scopes:

- `OBJECT_SCOPE`: only the base entry itself;
- `ONELEVEL_SCOPE`: direct child entries;
- `SUBTREE_SCOPE`: the entire subtree.

Choose the smallest scope satisfying business needs. `SUBTREE_SCOPE` at the root can scan a massive number of entries.

### Request Only Needed Attributes

```java
query()
    .base("ou=people")
    .attributes("uid", "cn", "mail")
    .where("uid").is(uid);
```

Do not fetch every attribute when a screen only shows name and email. This cuts network payload, mapping overhead, and PII exposure risk.

### Use Filter Builders and Proper Indexes

`LdapQueryBuilder` builds properly escaped filters; never concatenate raw user input:

```java
query()
    .base("ou=people")
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid);
```

The server needs matching indexes for frequently filtered/sorted attributes according to its matching rules. Index config filenames and syntax depend on OpenLDAP, Active Directory, or your specific product. Measure real queries via server logs/monitoring and proper tools; never add production indexes without evaluating write-update costs.

### Avoid N+1 and Redundant Operations

If you need the entity, avoid calling `existsById` followed by `findById` for the same DN. If a list of 100 people needs `mail`, consider one properly scoped/filtered search instead of 100 separate lookups, while bounding result counts and access rights.

`countLimit` caps results for one search; it is not paging. When reading multiple pages, use RFC 2696 controls if supported by the server and retain the connection as required. Never return thousands of entries in a single HTTP response when batching is possible.

## 12. Separating Read/Write Pools and Workload Classes

In directory topologies with separate read replicas and writers, you can dedicate pools by role:

```text
readContextSource → readPool → readLdapTemplate
writeContextSource → writePool → writeLdapTemplate
```

Benefits:

- Heavy read searches cannot exhaust connections needed for critical updates.
- Each uses a distinct least-privilege service account.
- Concurrency limits and timeouts can be tuned separately for reads vs. writes.
- Separate metrics/alerts by endpoint role.

However, separate pools **increase total connection count** and add bean/configuration complexity. Sum connections across all app replicas and server quotas. A repository is bound to one specific `ldapTemplateRef`; it does not automatically route read methods to a reader pool and write methods to a writer pool based on method names.

### Background Jobs Need Their Own Quotas

A sync job might scan hundreds of thousands of entries. If it shares the interactive pool and runs multiple workers concurrently, interactive requests can starve for contexts. You can:

- Dedicate a separate pool or bulkhead for batch jobs;
- Cap page size, concurrency, and batch rate;
- Throttle concurrency when LDAP latency rises;
- Schedule during off-peak hours where appropriate;
- Pause/resume via checkpoints rather than opening many parallel search streams.

Do not create too many small pools pointing at the same endpoint without an overall budget. The directory server still handles the **sum** of all connections.

## 13. Performance Observability: Which Metrics Are Needed?

Monitor both the application and the directory server. A pool can look healthy inside the JVM while the LDAP server is already struggling with CPU, indexing, or I/O.

| Group | Metrics | How to Interpret |
| --- | --- | --- |
| **Pool** | Active, idle, waiters, borrow wait, borrow timeouts | Detect pool exhaustion and long-held contexts |
| **Connection** | Create/destroy rates, validation failures, connect/TLS latency | Detect stale contexts, server restarts, TLS issues |
| **LDAP operation** | Count, P50/P95/P99 latency by search/lookup/bind/modify/delete | Identify which operations are slow |
| **LDAP result** | Codes 32, 49, 50, 51, 52, 65, 68, 3, 4 | Distinguish missing data, auth, ACLs, overload, and limits |
| **Application** | Concurrent requests, queue depth, deadline exceeded, retries | Detect backpressure and retry storms |
| **Server** | Active connections, threads, CPU, memory, disk/DB I/O, index stats | Pinpoint directory-side bottlenecks |
| **Replication** | Lag/age, queue/backlog per product | Assess read-after-write and consistency |

Different pool/Commons Pool 2 versions expose different metric APIs. You can collect numbers from `PooledContextSource`/underlying pools or integrate JMX/Micrometer per version; **do not assume fixed metric names or Actuator endpoints exist automatically**. If needed, wrap borrow and operation timings in the service layer.

### Safe Logging

Never log:

- LDAP bind passwords;
- Access tokens or session tokens;
- Raw attributes containing PII;
- Full DNs if policy treats them as sensitive personal identifiers;
- Verbatim LDAP filters containing user data.

You may log correlation IDs, operation types, endpoint roles, durations, result codes, pool wait times, and masked/hashed DNs per policy. Never allow JNDI debug logging to expose bind credentials.

## 14. Designing Load Tests to Choose Configuration

Never keep a default pool size and assume it suffices for production. Build a realistic workload against a test directory of matching scale and indexes.

### Variables to Sweep

| Variable | Suggested Test Levels |
| --- | --- |
| Pool max | 4, 8, 16, 24, 32 |
| Concurrent callers | 5, 10, 20, 40, 80 |
| Read/write mix | 95/5, 80/20, 50/50 depending on app |
| Search latency/dataset | Small dataset, representative dataset, indexed vs. unindexed filters |
| Pool validation | `testOnBorrow` off/on; `testWhileIdle` off/on |
| Network | Normal, elevated latency, connection resets |
| Replica count | 1 node, multiple endpoints, mid-test failover |
| Batch jobs | None, one job, multiple quota-bounded jobs |

### What to Measure in Each Run

1. Warm up long enough to avoid measuring only TLS/connection cold starts.
2. Step up concurrency gradually, holding each step long enough for metrics to stabilize.
3. Record throughput, P50/P95/P99, pool active/idle/waiters, and LDAP server CPU/connection count.
4. Repeat with smaller and larger pools; test both pool exhaustion and slow-server behavior.
5. Stop increasing when throughput plateaus or P99, error rate, or server utilization breaches targets.
6. Test an LDAP node restart; measure how quickly stale contexts are evicted and service recovers.
7. Test read timeouts, bind failures, ACL errors, and search size/time limits to ensure proper classification.
8. Rerun after optimizing base/scope/filter/indexes; a smaller pool may perform even better.

**Do not look only at average latency.** A configuration with a low average can still suffer terrible P99 from pool waits, validation overhead, or retries, triggering cascading timeouts.

### Illustrative Hypothetical Results

```text
Pool max | Throughput | P95 | P99 | LDAP CPU | Waiters
-------- | ---------- | --- | --- | -------- | -------
8        | 120 op/s  | 90ms | 260ms | 35% | rises at peak
16       | 220 op/s  | 75ms | 180ms | 52% | low
24       | 230 op/s  | 95ms | 310ms | 78% | low
32       | 232 op/s  | 170ms | 650ms | 92% | low
```

This is purely **illustrative data**. Here, pool size 16 achieves near-peak throughput with better P95/P99 and CPU; size 32 barely adds throughput while degrading latency and server CPU. Picking 16 as a starting point and validating under real peak load is far more sensible.

## 15. Common Diagnostic Scenarios

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Pool active pinned at max, idle = 0 | High load, long-held contexts, or undersized pool | Measure borrow wait/op latency; check server capacity before raising |
| Waiters rise while LDAP latency is low | Pool limit too low or misconfigured bulkhead/executor | Raise pool cautiously; check queues and app replica count |
| Waiters rise alongside high LDAP P99 | Directory/index/network is slow | Optimize queries/indexes and server capacity; do not just enlarge pool |
| Borrow timeout | Context leaked/unreturned, pool exhausted, or maxWait too short | Inspect lifecycle, exception paths, pool metrics |
| Connection reset on first request after idle | Stale context closed by server/firewall | Enable borrow/idle validation and tune timeouts |
| Excessive new connections created | Pool not reusing, validator evicting constantly, or source created per request | Use singleton beans; check validator and source lifecycle |
| High TLS handshake time | Cold connections, CA/handshake/network issues | Pool properly, measure TLS, fix certs/endpoints; never disable TLS |
| Many `CommunicationException`s after failover | Pool still holds contexts to old node | Invalidate stale contexts, run health checks, bound reconnects |
| Server CPU spikes when pool grows | Too many concurrent searches or poor filters | Lower concurrency, add indexes, narrow base/scope |
| Search timeout | Broad search, missing index, slow server | Set `SearchControls` time limit, fix filters/indexes, minimize attributes |
| HTTP times out while LDAP keeps running | App deadline does not cancel in-flight ops | Set JNDI/server timeouts, cancellation policy, concurrency caps |
| Paging cookie fails on next page | Different context used across pages | Keep same connection via `SingleContextSource` |
| Validator fails continuously | Validator lacks read rights/base access, or contexts truly stale | Check ACLs, validator query, and endpoint health |
| Pool wait spikes during batch jobs | Batch steals contexts from APIs | Separate bulkhead/pool/job concurrency; process pages fast |
| Credentials rotated yet pooled contexts fail | Idle contexts remain bound with old credentials | Rotate pool/contexts per runbook; invalidate old connections |

### Never Mask Errors with Infinite Retries

Retrying every `CommunicationException` or `ServiceUnavailableException` immediately can trigger a retry storm. Use small retry counts, backoff/jitter, overall deadlines, and circuit breakers/bulkheads where appropriate. Errors such as `invalidCredentials`, `insufficientAccessRights`, `schemaViolation`, or `invalidAttributeSyntax` are never cured by opening more connections.

For writes whose response was lost, the pool only supplies a new connection; it **cannot know** whether the previous operation already succeeded on the server. Handle UNKNOWN outcomes and reconcile by identity/operation.

## 16. Security and Topology Considerations When Pooling

### Separate Bind Identities and Privileges

- Use a **read-only** service account pool for regular lookups whenever writes are not needed.
- Use a dedicated write pool whose bind identity has privileges restricted to required OUs/attributes.
- Never pool per-user bind credentials together without thoroughly understanding pool keying and security context isolation.
- When rotating service account passwords, plan pool invalidation so fresh contexts are created; old contexts may remain bound with prior sessions.
- Never write credentials into source code, logs, or metric labels.

### TLS and StartTLS

Use LDAPS or StartTLS per organizational policy. Native JNDI pooling has caveats around StartTLS/security state; do not treat `setPooled(true)` as equivalent to Spring LDAP Pool 2, and never downgrade to plaintext LDAP to work around pooling issues.

With Spring pooling, test context validation, pool return/close behavior, truststores, and stale TLS connection handling. Pooling never replaces hostname/certificate verification.

### Referrals and Multi-URL

A pool manages created contexts; it does not guarantee referral targets share the same schema/ACLs or that every URL in a multi-URL list is a writer. If referrals are followed, define trust and credential policies. With multiple URLs, JNDI tries URLs when creating a context; an in-flight operation does not automatically fail over mid-request.

### Connection Affinity for Paging

When a paged-results sequence requires the same physical connection, hold the context inside a controlled callback. Never borrow and return a context per page expecting the pool to hand back the exact same connection. This is an intentional exception to keeping context holds short; bound concurrent paging jobs and callback duration accordingly.

## 17. Production Deployment Checklist

- [ ] Measured throughput, P50/P95/P99 latency, and context hold duration under realistic workloads.
- [ ] Selected **one** appropriate pooling mechanism: Spring LDAP Pool 2 or native JNDI; no accidental double pooling.
- [ ] `LdapTemplate`/`LdapOperations` registered as shared beans; `DirContext` never shared across threads or requests.
- [ ] `spring-ldap-pool2` dependency matches resolved Spring LDAP/Boot versions.
- [ ] Pool size estimated from concurrency/latency and validated via load testing.
- [ ] Total connections summed across **all app replicas**, read/write pools, jobs, and ops tools.
- [ ] `maxTotal`, `maxTotalPerKey`, `maxIdle`, `minIdle`, and `maxWait` chosen intentionally.
- [ ] Validation/eviction measured; validator has proper permissions without causing excessive check traffic.
- [ ] Connect timeout, read timeout, pool wait, `SearchControls` time limit, and app deadlines are all finite.
- [ ] Retries are bounded within remaining deadline budget; no blind retries of lost-response LDAP writes.
- [ ] Bulkheads, bounded executors, and backpressure protect batch and request concurrency.
- [ ] Narrow search base/scope, safe filter builders, minimal attributes, and verified indexes.
- [ ] Paging follows RFC 2696 per server/version and keeps the same connection across the cookie sequence.
- [ ] TLS/CA/hostname verification and service-account permissions tested on every endpoint.
- [ ] Metrics cover active/idle/waiters, borrow latency, validation failures, operation latency, and result codes.
- [ ] Load tests include cold/warm connections, bursts, pool exhaustion, LDAP restarts, timeouts, and replica lag.
- [ ] Runbooks exist for stale/exhausted pools, credential rotation, directory outages, and retry storms.

## 18. Self-Assessment Exercises

**Question 1.** Does a pool of 20 contexts mean the application can serve at most 20 concurrent HTTP requests?  
**Answer:** No. HTTP requests may not call LDAP or may wait on the pool; a single request may also execute multiple sequential operations. The pool only caps concurrently issued contexts per its configuration.

**Question 2.** Why shouldn't you store a singleton `DirContext` and reuse it for all requests?  
**Answer:** A JNDI context is not a shared thread-safe object; state, request controls, and lifecycles will collide. Use `LdapTemplate`/`ContextSource` to manage contexts per operation.

**Question 3.** Does `com.sun.jndi.ldap.connect.timeout` bound how long a caller waits to borrow a connection from the pool?  
**Answer:** No. That is the JNDI connection creation timeout; pool borrow wait is configured separately on the pool.

**Question 4.** Does `SearchControls.setTimeLimit(1500)` cap an entire HTTP request to 1.5 seconds?  
**Answer:** No. It bounds the search operation under JNDI semantics; pool wait, connect/bind, mapping, and business logic still need separate deadlines.

**Question 5.** If pool active is pinned at max and LDAP server CPU is at 95%, should you double the pool size?  
**Answer:** Not immediately. The directory may already be overloaded; check filters/indexes, latency, throughput, and server capacity. Adding connections can worsen P99.

**Question 6.** Why can `testOnBorrow` improve reliability while increasing latency?  
**Answer:** It validates the context before lending it; every borrow incurs validation work and potentially extra LDAP traffic.

**Question 7.** A paging job holds a connection for 30 seconds. Is that automatically wrong?  
**Answer:** Not automatically wrong if RFC 2696 requires the same connection; however, enforce concurrency quotas, deadlines, fast page processing, and avoid holding the context while calling external services.

**Question 8.** Does a timeout after an LDAP Modify mean the server did not apply the update?  
**Answer:** No. The response could have been lost after the server committed the change. The outcome may be UNKNOWN; reconcile before retrying.

**Question 9.** Pool size is 16 per pod across 8 pods. What is the nominal maximum number of pooled contexts the server can receive from that group?  
**Answer:** About 128, excluding other pools, monitoring, and other applications; sum all connections across the cluster.

**Question 10.** Should you enable both native JNDI pooling and Spring LDAP Pool 2 together for better performance?  
**Answer:** Not by default. Two pooling layers complicate lifecycle, validation, and metrics. Pick one mechanism you can clearly measure and control.

## References

- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html)
- [Spring LDAP — PooledContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PooledContextSource.html)
- [Spring LDAP — PoolConfig API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PoolConfig.html)
- [Spring LDAP — MutablePooledContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/MutablePooledContextSource.html)
- [Spring LDAP — DefaultDirContextValidator API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/validation/DefaultDirContextValidator.html)
- [Spring LDAP — AbstractContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html)
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — Processing DirContext and paged search](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [Spring Boot — LDAP Auto-configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap)
- [Apache Commons Pool 2 — Configuration](https://commons.apache.org/proper/commons-pool/apidocs/org/apache/commons/pool2/impl/GenericObjectPoolConfig.html)
- [Oracle JNDI — LDAP Connection Pooling](https://docs.oracle.com/javase/tutorial/jndi/ldap/pool.html)
- [Oracle JNDI — Connection Creation and timeout](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/create.html)
- [RFC 4511 — LDAP Protocol and Search Limits](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 2696 — Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696.html)
- [Little, J. D. C. — A Proof for the Queuing Formula L = λW](https://doi.org/10.1287/opre.9.3.383)
