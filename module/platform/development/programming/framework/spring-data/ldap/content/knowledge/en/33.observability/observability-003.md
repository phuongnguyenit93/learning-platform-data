# Observing Pool Utilization and Context Wait Time

In **SPRING_DATA_LDAP**, Java applications access LDAP directory services via Spring Data LDAP repositories or `LdapTemplate`. Lookups by DN (*Distinguished Name*), filtering by `objectClass`/attributes, CRUD, and authentication all need to contact the LDAP directory. A slow request does not necessarily mean the LDAP server is executing queries slowly: the application might be **waiting to borrow a `DirContext` from a pool**, opening a new TCP/TLS connection, or waiting for a server response.

This lesson focuses on connection-layer **observability**: knowing when a pool is exhausted, measuring context wait time, distinguishing timeout types, exporting metrics to Micrometer/Actuator, reading logs safely, and load testing to analyze bottlenecks. The Java examples use Spring LDAP with Commons Pool 2; check the APIs against your deployed library version.

## 1. Why Observe Contexts?

In Spring LDAP, `ContextSource` supplies JNDI `DirContext` instances. A typical `LdapTemplate.search(...)` needs to acquire a context, execute the LDAP search, iterate results, map `Attributes` or ODM entries, and release the context per the template lifecycle.

Simple diagram:

```text
HTTP request / scheduled sync
            |
            v
Service -> Repository or LdapTemplate
            |
            v
     ContextSource
            |
            +-- Pooled? ------- Yes ------> Borrow DirContext
            |                               |         |
            |                               |         +-- Pool idle -> return immediately
            |                               |         +-- Pool exhausted -> wait / timeout
            |                               |
            |                               v
            +-- Not pooled -----------> Create context / connection
                                            |
                                            v
                                  LDAP TCP/TLS + bind
                                            |
                                            v
                                    LDAP search/lookup
                                            |
                                            v
                                    Return or close context
```

For example: the application receives 100 concurrent requests, while the pool allows borrowing at most 8 read contexts. If queries hold contexts for a long time, the remaining 92 requests may have to **queue**, even if the LDAP query on the server itself is not correspondingly slow.

**Important:** a `DirContext` is a JNDI object representing an LDAP connection/access context; the number of borrowed contexts **does not always equal** the number of physical TCP sockets. The underlying provider, authentication, TLS, and pooling mechanism can affect this relationship. Do not label a chart "TCP connections" when you are actually reading `getNumActive()` from the context pool.

## 2. Separate Each Time Segment Instead of Looking Only at Total Latency

For a read operation, distinguish at least four quantities:

| Metric | Start / End | Causes of Increase |
|---|---|---|
| **Context acquire / borrow latency** | Before `ContextSource.getReadOnlyContext()` until receiving a context or error | Pool exhaustion, waiting for context return, creating/validating a new context |
| **TCP/TLS connect + bind latency** | When provider creates a new connection until a usable context is ready | DNS, network, TLS handshake, LDAP bind, server |
| **LDAP operation latency** | Sending search/lookup/modify request until processing required results | Unindexed filter, large result set, server/network, referrals |
| **End-to-end application latency** | From when the service receives the request until returning the result | Sum of the above, mapping, business logic, other queues |

Illustrative trace example, **not real system numbers**:

```text
Total request: 850 ms
  ├── Wait to borrow context:   600 ms
  ├── LDAP operation:           180 ms
  ├── Read/map results:          40 ms
  └── Other application logic:   30 ms
```

If you only have a timer around `PersonRepository.findAll()`, you see 850 ms without knowing that 600 ms was spent **before the query even ran**. Therefore, maintain a **context borrow timer** independent of the business timer, while checking pool gauges and LDAP query logs/schemas.

A measurement around `getReadOnlyContext()` measures **context acquisition** time, not strictly *time spent waiting in a queue*: if the pool has to create a new connection or run `testOnBorrow` validation, those steps also fall inside the interval. Call it **acquire duration** accurately rather than defaulting to "queue time".

## 3. Distinguishing JNDI Pool and Spring LDAP Pool

Spring LDAP has two common configuration approaches:

| Type | Mechanism | Observability | Notes |
|---|---|---|---|
| **Native JNDI LDAP pooling** | Configure `AbstractContextSource.setPooled(true)` to use Java LDAP provider pooling | Relies mainly on configuration/provider and logs; **no** `PooledContextSource.getNumActive()` API for this pool | Fewer validation/maintenance options; detailed config via Java system properties |
| **Spring LDAP context pooling** | Wrap a `ContextSource` with `PooledContextSource` (Commons Pool 2) or `PoolingContextSource` (legacy pool) | Exposes active/idle/waiters APIs, JMX, and metrics integration | Must configure bean, limits, validation, and proper context return |
| **No pooling** | Each operation uses a context per the provider's lifecycle | No pool gauges to view; measure context creation/operation duration | May incur higher connection overhead |

Spring LDAP documentation recommends Spring's flexible pooling mechanism when validation and fine-grained pool control are needed. As of this writing, the context-counting examples use **`org.springframework.ldap.pool2.factory.PooledContextSource`**, not the legacy **`org.springframework.ldap.pool.factory.PoolingContextSource`** class. The two class names are easy to confuse, and their configuration setters are **not identical**.

For native JNDI pooling, `setPooled` defaults to `false` in modern Spring LDAP. Do not assume that merely using `spring-boot-starter-data-ldap` enables a context pool, or that Actuator automatically emits LDAP pool metrics.

**Do not stack two pooling layers unintentionally without testing.** If using `PooledContextSource` to manage borrow/return lifecycles, keep native pooling disabled on the underlying context source so observability and limits remain predictable.

## 4. Pool Metrics to Monitor

With Spring LDAP Commons Pool 2, `PooledContextSource` exposes these getters:

| Getter | Meaning | How to Read |
|---|---|---|
| `getNumActive()` | Total contexts currently borrowed | Sustained high values near the limit signal pressure |
| `getNumIdle()` | Total available contexts in the pool | Low values paired with high waiters may indicate pool exhaustion |
| `getNumWaiters()` | Number of threads currently waiting to borrow a context | Sustained positive values mean queuing is happening |
| `getNumActiveRead()` / `getNumActiveWrite()` | Borrowed contexts split by read/write | Shows which workload type dominates the pool |
| `getNumIdleRead()` / `getNumIdleWrite()` | Idle contexts split by read/write | Useful because the pool manages context types by key |

Combine these with configuration settings:

- `PoolConfig.maxTotal`: cap on total pooled objects that can be allocated; must account for both read and write.
- `PoolConfig.maxTotalPerKey`: limit for each context type (read-only, read-write).
- `PoolConfig.maxIdlePerKey` and `minIdlePerKey`: control the number of idle contexts.
- `PoolConfig.maxWaitMillis`: maximum wait time when the pool is exhausted and `blockWhenExhausted` is enabled.
- `PoolConfig.blockWhenExhausted`: whether to wait or fail immediately when contexts are exhausted.
- `testOnBorrow` / `testWhileIdle`: checks whether a context is still alive; improves reliability but may add a network round-trip/cost.

**Do not look only at `active / maxTotal` to conclude a pool is healthy or strained.** For example, with `maxTotal=20` and `maxTotalPerKey=4`: if all 4 read contexts are borrowed, read queries may have to wait **even though total active is only 4/20**. Inspect per-key limits, read/write splits, and `getNumWaiters()`.

Additionally, gauges are **point-in-time snapshots**: `waiters=0` at one scrape does not prove short wait spikes never happened. Acquire timers and error counters help catch bottlenecks occurring between scrapes.

## 5. Configuring a Pool with Explicit Limits and Timeouts

Example Spring Framework/Spring Boot configuration creating beans manually. The code uses `PooledContextSource`, Commons Pool 2's `PoolConfig`, and an `LdapContextSource` as the context origin.

**`DirectoryPoolConfiguration.java`**

```java
package com.example.ldap;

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

@Configuration
public class DirectoryPoolConfiguration {

    @Bean("rawDirectoryContextSource")
    LdapContextSource rawDirectoryContextSource(
            @Value("${app.directory.url}") String url,
            @Value("${app.directory.base}") String base,
            @Value("${app.directory.bind-dn}") String bindDn,
            @Value("${app.directory.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setPooled(false); // Do not enable native JNDI pooling on top.
        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout", "2000",
                "com.sun.jndi.ldap.read.timeout", "4000"));
        return source;
    }

    @Bean("ldapPool")
    PooledContextSource ldapPool(
            @Qualifier("rawDirectoryContextSource")
            LdapContextSource source) {

        PoolConfig config = new PoolConfig();
        config.setMaxTotal(16);
        config.setMaxTotalPerKey(8);
        config.setMaxIdlePerKey(8);
        config.setBlockWhenExhausted(true);
        config.setMaxWaitMillis(500);
        config.setTestOnBorrow(false); // Enabling validation requires an appropriate validator.
        config.setJmxEnabled(true);
        config.setJmxNamePrefix("ldapDirectory");

        PooledContextSource pooled = new PooledContextSource(config);
        pooled.setContextSource(source);
        return pooled;
    }

    @Bean("ldapTemplate")
    LdapTemplate ldapTemplate(@Qualifier("ldapPool") ContextSource source) {
        return new LdapTemplate(source);
    }
}
```

Example `application.yml`:

```yaml
app:
  directory:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: cn=reader,ou=service,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
```

In a real project, ensure Spring LDAP, Apache Commons Pool 2, and Micrometer (if collecting metrics) dependencies are compatible with your Spring Boot version. Bind passwords must come from a secret manager or environment variable; never commit real passwords to the repository. LDAPS certificates and hostnames must be verified.

**Bean note:** because the example defines both `rawDirectoryContextSource` and `ldapPool` (both assignable to `ContextSource`), `ldapTemplate` is **explicitly** wired to `ldapPool` via `@Qualifier`. In applications with other auto-configuration, verify that repositories actually use this `ldapTemplate` bean rather than accidentally bypassing the pool via the raw context source. Do not register two competing `ldapTemplate` beans without explicit configuration.

The values `16`, `8`, `500 ms`, `2000 ms`, and `4000 ms` are **illustrative parameters only**, not universal recommendations. Tune them based on load, application replica count, LDAP server connection limits, and latency requirements.

### 5.1. Do Not Confuse the Three Timeout Types

| Configuration | Applicable Phase | On Expiration |
|---|---|---|
| `PoolConfig.setMaxWaitMillis(500)` | Waiting for a context from the pool when exhausted | May fail at the context-borrowing layer, wrapped by Spring LDAP as a resource access error |
| `com.sun.jndi.ldap.connect.timeout=2000` | Attempting TCP connection to a new LDAP endpoint | May report a connection/context-creation error |
| `com.sun.jndi.ldap.read.timeout=4000` | Waiting for an LDAP response per the JNDI provider | May report a read/communication error |
| `LdapQueryBuilder.timeLimit(...)` or search controls | Search time limit at the LDAP query layer | May produce partial results, limit error, or server/provider-dependent behavior |
| HTTP/request deadline | End-to-end application request budget | Protects user experience; does not automatically cancel all underlying LDAP work without proper cancellation support |

`maxWaitMillis` is **not** a connect timeout and **not** the time the LDAP server spends executing a search. If `maxWaitMillis` defaults to negative (the pool can wait indefinitely) without an appropriate deadline, requests can hang when the pool is exhausted; set a finite limit aligned with your system's budget.

Likewise, acquire time can include **creating or validating a new context**, not only waiting in a queue. When hunting down latency culprits, also inspect connection logs, server health, and context creation/invalidation counts.

## 6. Exporting Pool Metrics to Micrometer / Actuator

`PooledContextSource` exposes getters, yet **not every Spring Boot setup automatically exports LDAP pool gauges**. You can register custom metrics through Micrometer. The example below requires Micrometer on the classpath:

**`DirectoryPoolMetrics.java`**

```java
package com.example.ldap;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.pool2.factory.PooledContextSource;

@Configuration
public class DirectoryPoolMetrics {

    @Bean
    MeterBinder ldapPoolMetrics(
            @Qualifier("ldapPool") PooledContextSource pool) {
        return registry -> {
            Gauge.builder("ldap.pool.active", pool, PooledContextSource::getNumActive)
                    .description("Number of currently borrowed DirContext instances")
                    .tag("pool", "directory-main")
                    .register(registry);

            Gauge.builder("ldap.pool.idle", pool, PooledContextSource::getNumIdle)
                    .description("Number of idle DirContext instances")
                    .tag("pool", "directory-main")
                    .register(registry);

            Gauge.builder("ldap.pool.waiters", pool, PooledContextSource::getNumWaiters)
                    .description("Number of threads waiting to borrow a DirContext")
                    .tag("pool", "directory-main")
                    .register(registry);

            Gauge.builder("ldap.pool.active.read", pool,
                            PooledContextSource::getNumActiveRead)
                    .tag("pool", "directory-main")
                    .register(registry);

            Gauge.builder("ldap.pool.active.write", pool,
                            PooledContextSource::getNumActiveWrite)
                    .tag("pool", "directory-main")
                    .register(registry);
        };
    }
}
```

Names like `ldap.pool.active` are **application-chosen metric names**, not a built-in LDAP metric standard. With Spring Boot Actuator, configure an appropriate registry/exporter to view them in your monitoring system. For example, Prometheus may convert dots to underscores in metric names; check the actual exporter output.

**Never put** user DNs, logins, emails, filters containing personal data, or unsanitized referral endpoints into **metric tags**. High-cardinality tags inflate memory and storage costs while risking data leaks. Use stable tags such as pool name, environment, and controlled operation types.

### 6.1. Reading Dashboards by Paired Signals

| Signal | Initial Interpretation | Further Checks Needed |
|---|---|---|
| High `active`, `idle=0`, `waiters>0` | Pool may be exhausted | `maxTotalPerKey`, acquire p95/p99, long-running queries |
| Low `active`, rising acquire p95 | New contexts are slow to create/validate | Connect/TLS/bind latency, test-on-borrow, server |
| `active` climbs steadily without returning to baseline | Contexts held too long or leaked | Closing `DirContext`/enumerations, long-running queries |
| High `idle` yet slow queries | Bottleneck is likely outside the pool | Search filter/index, read timeout, LDAP server |
| `waiters` rises alongside borrow timeout errors | Waiting exceeded `maxWaitMillis` | Reduce context hold time, concurrent load, pool sizing |
| Only `active.read` is high | Read workload is the source of pressure | Optimize search, scope, `sizeLimit`, safe caching |

Watch **acquire latency p95/p99** alongside gauges; a low mean does not rule out brief but severe stalls.

## 7. Measuring Context Borrow Time Without Mixing It with Query Time

A Micrometer `Timer` can measure a `getReadOnlyContext()` call. The helper example below **instruments only calls routed through the helper**; it does not automatically measure every `LdapTemplate.search(...)`. To cover the whole application, attach instrumentation to the context-provisioning path actually used by templates/repositories, ensuring any decorator preserves the `ContextSource`/base DN contract.

**`ContextBorrowProbe.java`**

```java
package com.example.ldap;

import java.util.concurrent.TimeUnit;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ldap.core.ContextSource;

public class ContextBorrowProbe {
    private final ContextSource contextSource;
    private final Timer acquired;
    private final Timer failed;

    public ContextBorrowProbe(
            ContextSource contextSource, MeterRegistry registry) {
        this.contextSource = contextSource;
        this.acquired = Timer.builder("ldap.context.acquire")
                .tag("mode", "read")
                .tag("outcome", "success")
                .register(registry);
        this.failed = Timer.builder("ldap.context.acquire")
                .tag("mode", "read")
                .tag("outcome", "failure")
                .register(registry);
    }

    public DirContext borrowReadOnly() throws NamingException {
        long start = System.nanoTime();
        boolean success = false;
        try {
            DirContext context = contextSource.getReadOnlyContext();
            success = true;
            return context;
        } finally {
            long elapsed = System.nanoTime() - start;
            (success ? acquired : failed)
                    .record(elapsed, TimeUnit.NANOSECONDS);
        }
    }
}
```

Usage in explicit JNDI code:

```java
// probe is created with the pooled ContextSource actually in use and MeterRegistry.
DirContext context = probe.borrowReadOnly();
try {
    // Perform authorized JNDI operations.
    // If a search returns NamingEnumeration, iterate and close the enumeration.
} finally {
    context.close(); // With a pooled context, closing returns it to the pool.
}
```

The timer captures the **acquire duration distribution**, including when the pool must create or validate a context. This example does not retry and does not alter `LdapTemplate` behavior. When applying to real calls, ensure contexts are returned to the pool even if search/mapping throws an exception.

Do not measure short intervals with `System.currentTimeMillis()`; use `System.nanoTime()` for **monotonic elapsed time**, unaffected by system clock adjustments. Never attach URLs, DNs, passwords, or filter values as timer tags.

### 7.1. Placing an End-to-End Timer at the Service Layer

Add a separate timer for `PersonDirectoryService.searchPeople(...)` (or use Micrometer/Actuator observation on the business call) to capture **service latency**. When tracing is enabled:

```text
trace request_id=...
  service.searchPeople                     620 ms
    context.acquire                        420 ms
    ldap.search + read results             170 ms
    map DTO                                 30 ms
```

This is an illustrative trace structure example. Spring LDAP does **not automatically** provide a `context.acquire` span; you must configure corresponding instrumentation to see this segment. Service timers measure total time; do not simply subtract to infer context wait time if retries or concurrent steps occur.

## 8. Context Return Rules, Validation, and Common Bottlenecks

### 8.1. Returning Contexts Properly

If you acquire a context manually via `ContextSource`, always close it in a `finally` block (or equivalent resource-management construct):

```java
DirContext ctx = contextSource.getReadOnlyContext();
try {
    // Perform LDAP read operations.
} finally {
    ctx.close();
}
```

For a context returned by a pool, `close()` on the wrapper normally means **return to the pool**, not immediately closing the physical socket. Skipping `close()` causes `active` to climb and leads to indefinite waits or pool-exhausted errors.

When a search returns `NamingEnumeration<SearchResult>` at the JNDI layer, close the enumeration properly; unconsumed or unclosed results can hold network resources. `LdapTemplate` manages context/enumeration lifecycles for standard methods, but custom callbacks must still obey the API contract.

### 8.2. Validation Prevents Dead Contexts at a Cost

`testOnBorrow` can detect stale/dead contexts **before handing them to a request**, though checking may issue an extra LDAP request. When enabling validation modes, configure a `DirContextValidator` compatible with your `PooledContextSource` type/version:

```text
Pool has idle context
        |
        v
Request borrows context
        |
        +-- testOnBorrow? -- Yes --> LDAP validation
        |                             |
        |                       Fail -> evict context
        |                             |
        |                         Create/borrow another
        |
        v
Return context to request
```

If acquire p95 rises while `waiters` remains low, review validation and context lifetime. If many contexts die after an LDAP server restart, context invalidations and recreations can spike as well. Benchmark in a test environment before raising `minIdlePerKey` or turning on every validation mode simultaneously.

**Especially for user authentication:** a shared service-account context pool is not a place to arbitrarily store and reuse contexts authenticated with individual user credentials. Spring LDAP warns that pooling with credentials that vary per thread/user can cause wrong-identity reuse. Keep service-operation pools separate from user password-check/bind flows using an appropriate authentication mechanism.

### 8.3. Paged Results and Stateful Contexts

Some LDAP controls (for example, paged-results control) require setting request controls on `LdapContext`. With pooled contexts, consider `MutablePooledContextSource` (Commons Pool 2) per Spring LDAP documentation, as this class supports cases requiring modified request controls. Never assume any arbitrary pooled context suits all stateful operations, nor let controls from a previous request leak into the next.

## 9. Workflow for Diagnosing an Exhausted Pool

When the application reports timeouts or slowness:

1. **Identify the failing layer.** Did the failure happen during context borrow, connect, bind, LDAP search, or data mapping? Collect sanitized exception classes/stack traces and separate timestamped logs.
2. **Read metrics for the same time window.** Inspect `active`, `idle`, `waiters`, acquire p95/p99, and borrow errors; compare against `maxTotal`/`maxTotalPerKey`.
3. **Find long-held contexts.** Check operation latency, broad `SUBTREE` queries, unindexed filters, searches returning too many entries, callbacks/logic holding contexts, and unclosed enumerations.
4. **Check new connection creation.** If acquire is high while waiters are low, examine DNS, TLS, bind, connect timeout, read timeout, and validators; run a narrow-scope LDAP server health check/test.
5. **Inspect directory state.** Server connection limits, ACLs, referrals, network congestion, replica count, and time/size limits can stretch operations.
6. **Tune based on load.** Reduce context hold duration, optimize queries, and bound concurrency first; then adjust pool size only if the directory server still has capacity. Blindly enlarging the pool just shifts the bottleneck onto the directory.
7. **Retest and compare.** Run the same load scenario before and after changes; watch latency, errors, CPU, and connection count on the LDAP server.

Illustrative metric-reading examples:

| active | idle | waiters | Acquire p95 | Initial Observation |
|---:|---:|---:|---:|---|
| 2 | 6 | 0 | 3 ms | Pool has headroom; if requests are slow, inspect the LDAP operation |
| 8 | 0 | 12 | 480 ms | Read pool may be exhausted near `maxWaitMillis=500` |
| 1 | 0 | 0 | 900 ms | Likely creating new context/connection or slow validation |

These are **hypothetical numbers for analytical practice**, not thresholds to configure as alerts for every system.

## 10. Designing Useful Dashboards and Alerts

An operational dashboard should include at minimum:

| Panel | Metrics | Purpose |
|---|---|---|
| Pool utilization | `active` / relevant per-key limit, `idle` | See utilization and headroom |
| Contention | `waiters`, acquire p50/p95/p99 | Detect pool exhaustion or slow borrowing |
| Failures | Borrow failure count, connect/read/search timeouts | Separate pool failures from directory failures |
| Workload | Search/lookup/modify QPS, returned entry count | Understand how load affects contexts |
| LDAP latency | Operation p95/p99, connect/bind latency where measured | Spot bottlenecks outside the pool |
| JVM/service | Thread pool, HTTP latency, GC, replica count | Avoid misdiagnosing from a single metric |

Tie alerts to **real user impact**: for example, a sharp rise in acquire p95 *together with* sustained waiters and rising borrow errors. High `active` alone is not necessarily an incident if the pool returns contexts quickly and latency remains within SLO.

When logging, prefer structured formats like:

```text
event=ldap_context_borrow_failed
pool=directory-main
operation=search
elapsed_ms=503
reason=pool_exhausted
correlation_id=<sanitized-id>
```

Never log bind passwords, user attribute values, full sensitive DNs, raw filters containing personal input, or unvetted referral URLs. Also avoid leaving JNDI DEBUG logging containing authentication data enabled long-term in production.

## 11. Testing Pool Exhaustion and Timeout Scenarios

Timing tests need a real **LDAP test directory** or a test double supporting context hold/release behavior, not merely a mocked `AttributesMapper`. With a test-configured `PooledContextSource`:

```java
PoolConfig config = new PoolConfig();
config.setMaxTotal(1);
config.setMaxTotalPerKey(1);
config.setBlockWhenExhausted(true);
config.setMaxWaitMillis(200);

PooledContextSource pooled = new PooledContextSource(config);
pooled.setContextSource(testRawLdapContextSource);
```

Test scenarios:

1. Borrow a read context and **hold it temporarily** without calling `close()`. Verify `getNumActiveRead()` increases.
2. From a second thread, request a read context. With `maxTotalPerKey=1`, no context is idle; verify waiters increment and the second borrow fails after waiting roughly `maxWaitMillis` (allowing scheduler variance).
3. Close the first context in `finally`. Borrow again; verify `active`/`idle` return to normal with no leak.
4. Keep the same pool while simulating an unresponsive/unreachable LDAP server: distinguish `connect.timeout`, `read.timeout`, and `maxWaitMillis` by actual exception classes/logs.
5. Enable `testOnBorrow` with an appropriate validator and stop the server after returning an idle context; verify the dead context is detected/evicted rather than returning bad results.
6. Verify Micrometer timers record success/failure samples, pool gauges change, and logs contain no DNs/passwords/credentials.
7. Run concurrent load with a higher `maxTotalPerKey`, measuring throughput and p95/p99 rather than only asserting "no exceptions thrown."

**Do not** assert exact timing like `elapsed == 200 ms`, because scheduler jitter, JVM warm-up, and network variance make exact equality flaky. Assert acceptable ranges, error counts, and metric trends; in JUnit, set an appropriate overall timeout so tests cannot hang.

In Spring integration tests, ensure `ldapTemplate` and repositories route through the **actual `ldapPool` bean** under test; if they accidentally hit the raw context source, the test does not exercise pool behavior.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`ldapTemplate.search` took 1 second, so the LDAP server searched for 1 second." | Total time can include pool borrow wait, connect/bind, query, and mapping |
| "`getNumActive()` counts TCP sockets." | It counts borrowed pooled `DirContext` instances, not guaranteed 1:1 with sockets |
| "`active < maxTotal` guarantees no waiting." | The per-key limit `maxTotalPerKey` for read or write may already be reached |
| "`waiters=0` means there is no contention." | Instantaneous gauge sampling can miss brief contention spikes |
| "Raising `maxTotal` always makes the system faster." | It can overload the LDAP server; optimize queries and context hold time first |
| "`maxWaitMillis` is the LDAP search timeout." | It caps how long a caller waits to borrow an object when the pool is exhausted |
| "Enabling pooling automatically exposes Actuator metrics." | Verify beans/exporters; custom metrics usually must be registered explicitly |
| "Closing a context always closes the TCP socket immediately." | A pooled wrapper normally returns the context to the pool for reuse |
| "A service-bind pool can be reused for every user login." | Per-user credentials need a dedicated auth flow; avoid wrong-identity reuse |

## 13. Self-Check Questions

1. What pool states do `getNumActive()`, `getNumIdle()`, and `getNumWaiters()` represent?
2. Why can pool contention still occur with `active=4` out of `maxTotal=20` when `maxTotalPerKey=4`?
3. Does measuring around `getReadOnlyContext()` always measure only **queue wait time**? Why or why not?
4. Distinguish `maxWaitMillis`, `com.sun.jndi.ldap.connect.timeout`, and `com.sun.jndi.ldap.read.timeout`.
5. When acquire p95 increases while waiters do not increase, which causes should you investigate?
6. Why must `LdapTemplate` be wired to the right `PooledContextSource` before pool gauges are meaningful for diagnosing real calls?
7. Which metrics and tests are useful for detecting context leaks?
8. Why should DN, email, or raw filters not be used as Micrometer tags?
9. When enabling `testOnBorrow`, what extra component is required and what latency trade-off does it introduce?

**Remember:** observing an LDAP pool must combine **context borrow duration**, active/idle context counts, waiting thread counts, read/write limits, and connect/read timeouts. Do not mistake total repository time for server search time. Use metrics, sanitized traces/logs, and pool-exhaustion tests to distinguish application-side queuing from directory issues; tune based on real load and keep connections secure.

### References

- Spring LDAP Reference — [Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): pool mechanics, validation, `max-total-per-key`/`max-wait` configuration, authentication caveats.
- Spring LDAP API — [`PooledContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PooledContextSource.html): `getNumActive`, `getNumIdle`, `getNumWaiters`, read/write gauges.
- Spring LDAP API — [`PoolConfig`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PoolConfig.html): limits, `setMaxWaitMillis`, validation, and JMX.
- Spring LDAP Reference — [Configuration / Native Java LDAP Pooling](https://docs.spring.io/spring-ldap/reference/configuration.html): `setPooled` and limitations of JNDI pooling.
- Oracle Java SE — [JNDI LDAP provider properties](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/module-summary.html): `com.sun.jndi.ldap.connect.timeout`, `com.sun.jndi.ldap.read.timeout`.
- Micrometer — [Meters and Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): duration measurement, latency distributions, and metric tags.
