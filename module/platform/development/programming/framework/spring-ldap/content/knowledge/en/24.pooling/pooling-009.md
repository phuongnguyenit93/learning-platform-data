# Handling Leaks and Pool Exhaustion Under High Load in Spring LDAP

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **LDAP connection leaks**, **pool exhaustion under high load**, **slow LDAP queries**, **broken idle connections**, and **LDAP server-side connection limit errors**.
2. Explain the lifecycle `ContextSource` → borrow `DirContext` → process → `close()` to return resource, as well as the roles of `LdapTemplate` and `LdapClient`.
3. Configure context limits, wait times, and validation/eviction using `PooledContextSource`, while recognizing the differences from **JNDI native pooling**.
4. Use `active`, `idle`, `waiters`, borrow wait time, and LDAP operation latency metrics to pinpoint the cause of pool exhaustion.
5. Fix code that forgets to close `DirContext`/`NamingEnumeration`, avoid holding connections across long or asynchronous tasks, and design sensible load limits.
6. Test against a lab LDAP server, monitor recovery after load, handle network errors and bind failures, and protect connection identity security.

> **Rule of thumb:** Increasing `maxTotal` only helps when the application genuinely needs more connections and the LDAP server has sufficient capacity. If code is holding `DirContext` without returning it, enlarging the pool only delays the outage. If the LDAP server is already slow or resource-starved, enlarging the pool can make the system worse.

## 1. What Does the Pool Actually Hold?

LDAP uses a network connection to perform search, lookup, bind, modify, and other operations. In Java/JNDI, a `DirContext` (or `LdapContext`) object represents an LDAP operational context tied to a connection, authentication state, and environment properties.

Spring LDAP can pool these contexts to avoid performing TCP/TLS handshakes and service-account binds on **every** operation. With a pool, the basic lifecycle is:

```mermaid
flowchart LR
  A["Request arrives at service"] --> B["Borrow DirContext"]
  B --> C{"Pool has context?"}
  C -->|Yes| D["Take idle context"]
  C -->|No, quota remaining| E["Open new connection / bind"]
  C -->|Limit reached| F["Wait up to maxWait"]
  F -->|Context returned| D
  F -->|Timed out| G["Pool exhausted error"]
  D --> H["LDAP search / lookup / modify"]
  E --> H
  H --> I["Close result enumeration"]
  I --> J["close context"]
  J --> K["Return context to pool"]
```

Calling `close()` on a **context borrowed from a pool** is normally an action that **returns the context to the pool** for reuse; it does not necessarily close the TCP socket right away. Conversely, if a context is borrowed and code forgets `close()`, the pool still considers it **active** and cannot issue it to another request.

Example when a pool has `maxTotalPerKey=8` and all requests borrow read-only contexts:

| Moment | Active read | Idle read | Waiters | Interpretation |
| --- | ---: | ---: | ---: | --- |
| Before load | 0 | 4 | 0 | Four contexts ready |
| Brief load | 6 | 0 | 0 | Additional contexts were created |
| Load exceeding capacity | 8 | 0 | 12 | Pool out of slots, 12 requests waiting |
| After requests finish, without leak | 0 | Up to idle limit | 0 | Slots returned and queue drained |
| After load stops, with leak | e.g., 5 | 0–3 | 0 when quiet | Five contexts were never returned |

The numbers in the table represent a **simulated scenario**. Pools also have overall limits and separate keys, so actual active/idle counts do not always add up strictly to `maxTotalPerKey`.

### Pools Have Multiple Context Types

Spring LDAP distinguishes **read-only** and **read-write** contexts. If `anonymousReadOnly` is configured, read-only may use an anonymous identity while read-write uses a reader/writer account; therefore, the two groups must be tracked separately. In the Commons Pool2 implementation, the pool exposes metrics such as `getNumActiveRead()`, `getNumActiveWrite()`, `getNumIdleRead()`, and `getNumWaiters()`.

Do not assume the word "read-only" means the **LDAP server will enforce read-only permissions**: actual permissions come from the bind identity and ACLs. If code/`ContextSource` changes identity per user, never group those contexts into a shared pool; doing so can reuse the previous user's session.

## 2. Five Causes Commonly Mistaken for a "Connection Leak"

| Symptom | Characteristic signals | Common causes |
| --- | --- | --- |
| **True context leak** | `active` climbs steadily over waves and **does not return near baseline** after traffic stops; eventually `waiters` rises | Exception/early-return branches missing `close()`, context stored in a field or passed to async |
| **Pool exhaustion from legitimate concurrency** | `active` hits limit at peak load; `waiters` appears; when load drops, `active` also drops | More concurrent requests than the pool allows, insufficient queue capacity |
| **Slow or hanging LDAP operations** | `active` stays high for long stretches, operation latency/read timeouts rise; hard to find free connections | Broad subtree searches, unindexed filters, slow LDAP server, referrals/network |
| **Broken/stale idle contexts** | `idle` is non-zero, yet borrowing throws `CommunicationException` or bind/search fails; frequent reconnects | Load balancer dropped idle connections, LDAP server restarted, firewall timeout |
| **Server limits or connection-side queuing** | Client tries to open more, yet connect/bind fails or times out; server hits connection cap/high CPU | Too many app instances, oversized per-node pools, TLS handshake/bind flood |

**Never conclude a leak from a single metric.** For example, sustained `active=8` could be an 8-worker LDAP job running for 30 seconds with zero missing closes. Conversely, a low-traffic app can leak one context at a time and only surface days later.

## 3. Proper Lifecycle Management with `LdapTemplate`, `LdapClient`, and Repositories

### Use `LdapTemplate` So the Framework Manages Resources

`LdapTemplate` handles common operations, including acquiring contexts, iterating and closing `NamingEnumeration`, and closing contexts at the end of operations even when exceptions occur. Therefore, prefer:

```java
package example.directory;

import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class DirectorySearch {
    private final LdapTemplate ldap;

    public DirectorySearch(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<String> findUidsBySurname(String surname) {
        if (surname == null || surname.isBlank()) {
            throw new IllegalArgumentException("surname is required");
        }
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid")
            .countLimit(100)
            .timeLimit(2000)
            .where("objectClass").is("inetOrgPerson")
            .and("sn").is(surname);

        return ldap.search(query,
            attrs -> attrs.get("uid").get().toString());
    }
}
```

Assuming a `ContextSource` base of `dc=example,dc=org`, the query searches only under `ou=people,dc=example,dc=org`. `countLimit` caps entry count and `timeLimit` caps search duration at the LDAP/JNDI level; they **do not replace** connection timeouts, read timeouts, or pool borrow timeouts.

Even when calling `LdapTemplate` properly, code can still keep pool slots held too long if a mapper/callback performs slow work or blocks while holding the context. Never make HTTP calls, write large files, wait on locks, or run heavy data processing inside a callback that holds a context.

### Repositories and `LdapClient`

Spring Data LDAP Repositories normally invoke Spring LDAP/ODM underneath; standard synchronous operations like `findBy...` or `save` do not require the application to manage `DirContext` manually. `LdapClient` also provides a fluent abstraction for LDAP operations. However, if you open contexts manually inside a **custom repository**, `DirContextProcessor`, advanced callback, or extension code, know each API's resource-closing responsibilities.

Never let a `DirContext`/`NamingEnumeration` escape past an `LdapTemplate` callback. A custom stream/lazy result can leave callers never closing the enumerator, even though the outer method looks like a normal result-returning search.

## 4. Typical Leak Examples and Fixes

### 4.1. Code Forgetting to Close a Context on Exception

The following snippet **intentionally contains a bug**:

```java
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

String unsafeLookup(ContextSource source) throws Exception {
    DirContext ctx = source.getReadOnlyContext(); // borrow
    Object value = ctx.lookup("uid=lan,ou=people");
    ctx.close();                                  // only runs if there is no error
    return value.toString();
}
```

If `lookup` throws an exception, `ctx.close()` never executes. When `source` is a pooled source, the borrowed context may never return to the pool; after enough failed requests, `active` hits the limit.

**Fix using `finally`**:

```java
import javax.naming.NamingException;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

String safeLookup(ContextSource source) throws NamingException {
    DirContext ctx = source.getReadOnlyContext();
    try {
        Attributes attrs = ctx.getAttributes(
            "uid=lan,ou=people", new String[] {"cn"});
        return attrs.get("cn").get().toString();
    } finally {
        LdapUtils.closeContext(ctx);
    }
}
```

`LdapUtils.closeContext(ctx)` calls `close()` and handles exceptions thrown during closing; for a pooled context, this is the wrapper-return operation. Code still needs to handle missing attributes and classify LDAP errors appropriately, but **every exit path** after a successful borrow goes through `finally`.

**Even better:** if direct JNDI is unnecessary, use `ldapTemplate.lookup(...)` / `ldapTemplate.search(...)` or `ldapTemplate.executeReadOnly(...)` to reduce the places where the application manages contexts itself:

```java
String commonName = ldapTemplate.executeReadOnly(ctx ->
    ctx.getAttributes("uid=lan,ou=people", new String[] {"cn"})
       .get("cn").get().toString()
);
```

This example is an expression inside a service holding an `LdapTemplate ldapTemplate` field. `executeReadOnly` closes the context when the callback finishes; **do not retain `ctx`** outside the callback.

### 4.2. Leaking `NamingEnumeration` in Hand-Written Searches

`DirContext.search(...)` returns a `NamingEnumeration<SearchResult>`. Close the **enumeration first**, then the context. Even if closing only the context lets some providers release results, do not rely on implementation-dependent behavior.

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

List<String> searchUids(ContextSource source) throws NamingException {
    DirContext ctx = source.getReadOnlyContext();
    NamingEnumeration<SearchResult> results = null;
    try {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});
        controls.setCountLimit(100);
        controls.setTimeLimit(2000);

        results = ctx.search(
            "ou=people", "(objectClass=inetOrgPerson)", controls);

        List<String> uids = new ArrayList<>();
        while (results.hasMore()) {
            SearchResult row = results.next();
            if (row.getAttributes().get("uid") != null) {
                uids.add(
                    row.getAttributes().get("uid").get().toString());
            }
        }
        return uids;
    } finally {
        try {
            if (results != null) {
                results.close();
            }
        } finally {
            LdapUtils.closeContext(ctx);
        }
    }
}
```

`NamingEnumeration.close()` can throw `NamingException`; the nested `finally` ensures the context is still returned even if closing the enumeration fails. In systems that must preserve the original exception when cleanup fails, write an appropriate helper handling suppressed exceptions. Avoid reusing this verbose JNDI block directly when `LdapTemplate.search(...)` already meets the requirement.

### 4.3. Holding Contexts Across Async or Slow Tasks

Pattern to avoid:

```java
DirContext ctx = source.getReadOnlyContext();
executor.submit(() -> useLdapContextLater(ctx));
// Request has ended, who will close ctx, and when?
```

Passing a borrowed context to another thread creates issues with **ownership**, slot hold duration, and thread safety. If a background job needs LDAP, have the job borrow a context **inside** the task and close it in `finally`, or use `LdapTemplate` inside the job. Avoid holding connections while waiting on queues/HTTP APIs or sleeping.

## 5. Configuring Bounded Pools and Validation

Spring LDAP supports two pooling families:

- `org.springframework.ldap.pool.factory.PoolingContextSource`: class based on the **legacy** Apache Commons Pool generation.
- `org.springframework.ldap.pool2.factory.PooledContextSource`: class using **Apache Commons Pool2** with `PoolConfig`; the example below follows the current API.

Classes, packages, and parameter names differ; never copy Pool1's `setMaxActive` into Pool2 or assume Commons Pool2 configures like HikariCP. Declare the right Spring LDAP pool2 artifact and Apache Commons Pool2 matching your application version.

### 5.1. Java Config Example with Pool2

```java
package example.directory;

import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration
public class DirectoryPoolConfiguration {

    @Bean
    LdapContextSource targetLdapContextSource() {
        String readerDn = System.getenv("LDAP_READER_DN");
        String readerSecret = System.getenv("LDAP_READER_SECRET");
        if (readerDn == null || readerDn.isBlank()
                || readerSecret == null || readerSecret.isEmpty()) {
            throw new IllegalStateException("Missing LDAP reader credentials");
        }

        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn(readerDn);
        source.setPassword(readerSecret);
        source.setAnonymousReadOnly(false);
        source.setPooled(false); // Do not layer JNDI native pooling on top.
        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "2000",
            "com.sun.jndi.ldap.read.timeout", "3000"
        ));
        return source;
    }

    @Bean(destroyMethod = "destroy")
    PooledContextSource pooledContextSource(
            LdapContextSource targetLdapContextSource) {
        PoolConfig cfg = new PoolConfig();
        cfg.setMaxTotal(24);
        cfg.setMaxTotalPerKey(16);
        cfg.setMaxIdlePerKey(8);
        cfg.setMinIdlePerKey(0);
        cfg.setBlockWhenExhausted(true);
        cfg.setMaxWaitMillis(750);
        cfg.setTestOnBorrow(true);
        cfg.setTestWhileIdle(true);
        cfg.setTimeBetweenEvictionRunsMillis(30_000);

        PooledContextSource pool = new PooledContextSource(cfg);
        pool.setContextSource(targetLdapContextSource);
        pool.setDirContextValidator(new DefaultDirContextValidator());
        return pool;
    }

    @Bean
    LdapTemplate ldapTemplate(PooledContextSource pooledContextSource) {
        return new LdapTemplate(pooledContextSource);
    }
}
```

This example uses **LDAPS with a properly configured and verified JSSE truststore** and serves solely as a reference configuration for learning pooling. In Spring Boot, declaring these beans manually may **override auto-configuration**. Avoid unintentionally creating two `LdapTemplate` instances backed by two different pooled `ContextSource`s.

The values `24`, `16`, `8`, `750ms`, and `2–3s` are **illustrative values** only and must be determined from measured load, LDAP server quotas, and instance count. Do not treat them as universal recommendations for every application.

**Why this configuration reduces risk:**

- `maxTotal` caps total allocated contexts in the pool; `maxTotalPerKey` caps each group (such as read/write). Even if one group has no idle slots, overall `maxTotal` can still prevent creating additional contexts.
- `maxWaitMillis` limits the wait time to **borrow** a context when the pool is full. This duration **does not include** the LDAP search time once started.
- `blockWhenExhausted=true` enables bounded waiting; if the wait expires, the application receives a pool error and should return an appropriate response/metric. `false` gives fail-fast behavior when slots are full.
- `testOnBorrow` checks contexts before handing them to requests, reducing the chance of issuing a connection dropped by a firewall/server. It adds validation overhead.
- `testWhileIdle` is only useful when the eviction thread runs periodically (`timeBetweenEvictionRunsMillis` positive).
- `DefaultDirContextValidator` defaults to searching on an empty base with `(objectclass=*)`, `OBJECT_SCOPE`, and small limits. If the `ContextSource` root is unreadable by the reader account or ACLs block `objectClass`, the validator may discard healthy contexts; configure a validation query targeting a **readable sentinel entry** instead.
- `setPooled(false)` keeps **JNDI native pooling** off, avoiding stacked pooling mechanisms.

Remember to configure bean lifecycle: on instance shutdown or TLS certificate/secret rotation, give the pool a chance to run `destroy()` and close contexts. A context currently borrowed on another thread still needs to be returned via `finally`; shutting down the pool does not fix existing leak bugs in code.

### 5.2. With XML Configuration or Legacy Commons Pool

An older Spring LDAP application may use `<ldap:pooling>` or `org.springframework.ldap.pool.factory.PoolingContextSource` (a different class from Pool2). Parameters such as `max-active`, `max-total`, `max-wait`, and `when-exhausted` belong to Pool1. For Pool2, Spring LDAP provides `<ldap:pooling2>` with `max-total-per-key`, `block-when-exhausted`, and corresponding options.

Notably, **defaults can be unbounded**: Spring LDAP configuration documentation notes `max-total=-1` and `max-wait=-1` in both pool families. Relying on defaults in high-load applications can lead to opening excessive connections or waiting indefinitely. Audit all parameters against your **actual version**, rather than only reading bean configs or assuming Hikari-style property names.

### 5.3. Four Distinct Timeout Types

| Timeout/limit | When does it apply? | Example | Symptom when expired |
| --- | --- | --- | --- |
| **Pool borrow wait** `maxWaitMillis` | When a thread needs to borrow a context and no pool slots are free | 750 ms | Context borrow failure before any LDAP search is sent |
| **TCP connect timeout** `com.sun.jndi.ldap.connect.timeout` | When opening a connection to the LDAP server; JNDI native pool may also use it to wait for a connection | 2,000 ms | Unable to connect to LDAP endpoint |
| **LDAP socket read timeout** `com.sun.jndi.ldap.read.timeout` | While waiting for a response from the server | 3,000 ms | LDAP operation times out after connection is established |
| **LDAP search time limit** `LdapQueryBuilder.timeLimit` or `SearchControls.setTimeLimit` | Caps duration of a specific search | 2,000 ms | Server/provider may return a time-limit error |

**Do not use a single vague `timeout` number for everything.** Build a "time budget" covering pool wait, connect, bind, search, mapping, and HTTP response time. For example, an API request with a 5-second budget must not configure sequential steps whose cumulative waits total 10–15 seconds.

Additionally, `countLimit`, LDAP server `sizeLimit`, and directory `timeLimit` can all truncate results. A `SUBTREE` search with a broad wildcard can hold a context for a long time, exhausting the pool even when every method closes resources properly. Narrow base/scope/filters, index lookup attributes, and fetch only needed attributes before considering enlarging the pool.

## 6. Differences Between Spring LDAP Pool2 and JNDI Native Pooling

**JNDI native pooling** is a Java LDAP provider mechanism enabled on `LdapContextSource` via `setPooled(true)`. When enabled, connections are pooled at the **JVM level** by *connection identity*; multiple `ContextSource` beans in the same JVM may share the impact of system settings. Its validation and maintenance controls are more limited than Spring LDAP Pool2.

Some JNDI-specific system properties:

```properties
# Illustrative example; these are Java system properties, not application.yml.
com.sun.jndi.ldap.connect.pool.maxsize=20
com.sun.jndi.ldap.connect.pool.prefsize=10
com.sun.jndi.ldap.connect.pool.timeout=300000
com.sun.jndi.ldap.connect.pool.protocol=plain ssl
```

- `maxsize` caps connections **per connection identity**, unlike `maxTotal` on Pool2.
- `pool.timeout` is how long an idle connection is kept before closing, **not** a borrow timeout.
- `com.sun.jndi.ldap.connect.timeout` is an environment property bounding connect/pooled-connection wait time in JNDI.
- By default, JNDI pooling only covers the `plain` protocol; to natively pool LDAPS you must add `ssl`, which **does not mean you should enable** Spring LDAP Pool2 simultaneously.
- System properties are read at JVM startup; changing values in `application.yml` is not a reliable way to reconfigure the native pool.

**Never use JNDI native pooling for StartTLS.** Oracle documentation explicitly states not to pool contexts if an application sends StartTLS extended operations or modifies security-related properties on a connection, because the provider does not properly track TLS/bind-identity state changes. With StartTLS, use a Spring LDAP-supported pooling mechanism and verify the context creation/closing strategy alongside the SSL/TLS lifecycle.

### Per-User Context Pooling: A Security Risk

`PoolingContextSource`/`PooledContextSource` is designed for scenarios where read-only and read-write contexts use a **stable identity**. If a `ContextSource` uses an `AuthenticationSource` returning different DNs/passwords per request/thread and is wrapped in a shared pool, user A's context can be handed to user B's request. Spring LDAP documentation flags this as a **known issue**.

Never use this pool to arbitrarily reuse **user-bound authentication contexts**. Let Spring LDAP/Spring Security authentication mechanisms manage bind sessions along the proper path; if building a per-user pool, you must have an isolation design, security review, and tests proving zero cross-user reuse.

Distinguish a **reader service account** connection used to look up DNs from a **user DN + password** connection used to authenticate users. Keep `anonymousReadOnly=false` if searching requires the reader identity, and verify ACLs on the LDAP server; a pool does not grant permissions to accounts.

## 7. How to Size the Pool Under High Load

Pool sizing is a function of **concurrency and context hold time**, not just requests per second.

A rough estimate:

\[
N_{\text{average active}}\ \approx\ \lambda_{\text{LDAP operations/second}}\times W_{\text{seconds holding context}}
\]

This is an approximate application of *Little's Law* for a steady-state system. With 40 LDAP operations/second and each holding a context for 0.2 seconds on average:

\[
N\approx 40\times 0.2=8\ \text{contexts}
\]

The number **8** is only average demand, **not** a pool size guaranteed to avoid waiting. Add headroom for bursts, p95/p99 latency, retries, read/write operations, and server hiccups. A pool with 12 slots may run fine normally yet choke if latency spikes to 1 second at the same throughput.

### Size Across the Whole Cluster, Not Just One Pod

If each instance allows up to 24 contexts across 6 instances, theoretically up to **144 contexts** can come from this application alone—excluding non-pooled user binds, background jobs, other apps, and admin connections. The LDAP server's connection/CPU limits may be lower than that sum.

Evaluate:

1. **Actual demand:** ops/s per instance, concurrent operations, context hold time, read/write ratio, and p95/p99.
2. **Backend limits:** max connections, CPU, TLS handshakes/s, read/search capacity, indexes, size/time limits, and ACLs.
3. **App replica count:** HPA/autoscaling multiplies total connections by pod count.
4. **Queue policy:** positive `maxWaitMillis` small enough that callers do not hang indefinitely; when out of slots, return errors supporting context-appropriate retry/backoff.
5. **Caller-side limits:** bounded executors, rate limits, and concurrent search caps; avoid spawning thousands of threads just to wait on a 16-slot pool.

Never raise `maxTotal` to hundreds just because a "pool exhausted" error appeared once. If `active` is already saturated because the LDAP server responds slowly, adding concurrent connections can drive server CPU, network, and latency even higher.

### Illustrative Pool Size, Queue, and Throughput

| Scenario | Pool max | Average held contexts | Observable impact |
| --- | ---: | ---: | --- |
| 40 ops/s, 0.2 s/op | 12 | ~8 active avg | Some headroom for variance |
| 40 ops/s, 0.8 s/op | 12 | ~32 active if unbounded | Pool saturates, queue/wait grows |
| Leak of 1 context every 500 requests | 12 | Active climbs without returning to 0 | Eventually exhausts slots even at low traffic |
| Raising max from 12 to 120 when LDAP server is already slow | 120 | Potentially too many connections | Adds backend load without fixing root cause |

This is a **reasoning model**, not benchmark data. Only real load testing establishes the right configuration, especially with heavy-tailed latency or requests issuing multiple sequential LDAP operations.

## 8. Observing the Pool with Metrics and Safe Logging

### Essential Metrics

| Metric | When to pay attention | Explanation |
| --- | --- | --- |
| `ldap.pool.active` | Rises with load and fails to drop after load ends | Suspect leak or stuck operations |
| `ldap.pool.idle` | Stuck at 0 while requests queue | No free contexts left to borrow |
| `ldap.pool.waiters` | Rises and stays elevated | Requests queuing because slots are exhausted |
| Pool borrow wait p50/p95/p99 | p95 rises before timeout errors appear | Pool nearing saturation or backend holding contexts long |
| Pool borrow failures / exhaustion | Rises alongside request timeouts | Separate slot starvation from context creation errors |
| Context validation failures | Spikes after idle, LDAP restart, or network flap | Stale/invalid connections; inspect eviction/validation |
| LDAP search/bind latency p95/p99 | Rises even before active/waiters | Suspect slow backend, unindexed queries, or network |
| LDAP server active connections | Near quota or climbing steadily | Cluster-wide open connections may be too high |
| Thread pool queue / HTTP latency | Rises alongside waiters | Impact has propagated to endpoints |

Pool2 exposes state readers such as `getNumActive()`, `getNumIdle()`, `getNumWaiters()`, plus separate read/write counts. Example publishing metrics with **Micrometer** in Spring Boot where `MeterRegistry` is available:

```java
package example.directory;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.pool2.factory.PooledContextSource;

@Configuration
public class LdapPoolMetrics {
    public LdapPoolMetrics(
            MeterRegistry registry, PooledContextSource pool) {
        Gauge.builder(
            "ldap.pool.active", pool, PooledContextSource::getNumActive)
            .description("Borrowed LDAP contexts")
            .register(registry);

        Gauge.builder(
            "ldap.pool.idle", pool, PooledContextSource::getNumIdle)
            .description("Idle LDAP contexts")
            .register(registry);

        Gauge.builder(
            "ldap.pool.waiters", pool, PooledContextSource::getNumWaiters)
            .description("Threads waiting for LDAP contexts")
            .register(registry);
    }
}
```

These are **instantaneous gauge** metrics; they do not measure p95 borrow wait or total failures. To measure context borrow/hold durations, add instrumentation in a wrapper/service or via pool statistics/JMX where appropriate; avoid recording user DNs, passwords, LDAP filter contents, or high-cardinality per-user labels.

**Warning:** each app instance has **its own pool**. Dashboards should display both service totals and per-instance breakdowns; if you only look at an average across 10 pods, one pod leaking up to `active=max` can be masked.

### Reading Metrics in Causal Order

1. If `ldap.operation.duration` rises **before** `pool.active`, investigate LDAP server latency, search scope/filters/indexes, timeouts, and network issues first.
2. If `active` climbs steadily while throughput stays flat, and fails to drop after requests finish, suspect a **leak** or a job holding contexts; inspect `getReadOnlyContext()`/`getReadWriteContext()` paths.
3. If `active=max` only during peak hours and `waiters` rises then drops back to 0 afterward, the **pool likely lacks burst capacity**; evaluate throughput/latency/backend before increasing.
4. If `idle>0` yet requests fail on borrow, inspect **validation**, stale sockets, firewall/load balancer timeouts, rotated credentials/TLS, and backend errors.
5. If `active` drops while open connections on the LDAP server remain high, check pool **idle retention**, stacked JNDI native pooling, app instance count, and server connection-reap intervals; it may not be a leak.

### Thread Dumps Help, But Know Their Limits

When a pool is exhausted, a thread dump can reveal many threads waiting in `GenericKeyedObjectPool.borrowObject`, or waiting on an LDAP read. However, a thread dump **cannot prove** where a leak happened if the context was borrowed earlier and the borrowing thread already exited.

In instrumented tests, attach **borrow timestamp, operation name, server-generated request ID, and stack trace captured at borrow time**; alert when borrowed duration exceeds a threshold. Only enable stack-trace capture in controlled test/diagnostic scopes due to memory cost and the risk of exposing sensitive data in stacks/contexts; never log passwords, unnecessary full DNs, or raw LDAP requests.

## 9. Runbook When Production Reports "LDAP Pool Exhausted"

An incident occurs when HTTP logins/searches slow down simultaneously and threads fail to borrow `DirContext`. Instead of immediately bumping `maxTotal`, respond in order.

### Step 1 — Gather Evidence

Capture a snapshot on **each instance**: `active`, `idle`, `waiters`, pool limits, borrow failures, LDAP search/bind latency, read/connect timeouts, and server connection counts. Correlate with HTTP request rate, 5xx errors, background jobs, autoscaling, and recent deploys or certificate/reader-secret renewals.

Record aggregated stats/metrics; never dump the JNDI environment, credentials, user passwords, raw LDAP filters, or sensitive entry contents into logs.

### Step 2 — Protect the Service from Cascading Failures

- Keep `maxWaitMillis` **bounded**, returning handleable errors to callers rather than letting thousands of requests hang indefinitely.
- Cap concurrency to LDAP with a bounded executor or bulkhead; prioritize critical paths like authentication so a bulk sync job cannot starve all contexts.
- Constrain expensive searches: narrow base/scope, use indexed filters, enforce `countLimit`/`timeLimit`, and avoid unbounded retries.
- If an endpoint does not strictly have to hit LDAP on every request, apply well-designed short-TTL caching for **non-sensitive, ACL-compliant data**. Never cache passwords, arbitrary bind results, or uncontrolled authorization data.
- Use timeouts and retries with proper backoff and jitter at the right layer; avoid retry storms overloading the LDAP server.

**Note:** Restarting instances may free held contexts in the pool and temporarily reduce errors, but it **does not fix** a code leak. Until the root cause is fixed, `active` will climb back to the limit.

### Step 3 — Diagnose the Cause Branch

```mermaid
flowchart TD
  A["LDAP borrow failures / waiters rising"] --> B{"Does active drop when load drops?"}
  B -->|No| C["Suspect leak or long-held task"]
  B -->|Yes| D{"Did operation latency rise first?"}
  D -->|Yes| E["Check LDAP server, filter, index, network"]
  D -->|No| F["Measure burst concurrency and sizing"]
  C --> G["Audit getReadOnlyContext/getReadWriteContext"]
  G --> H["finally/close, enumeration, async, callback"]
  E --> I["Narrow queries, timeouts, server capacity"]
  F --> J["Bound wait, rate-limit, size with headroom"]
  H --> K["Canary fix and verify active returns to baseline"]
  I --> K
  J --> K
```

If `active` fails to drop, search the codebase for calls to `getReadOnlyContext()`, `getReadWriteContext()`, JNDI `search()`, `list()`, `lookup()`, custom `executeReadOnly`, and places returning `NamingEnumeration` or contexts to callers. Check every `return`, `throw`, timeout, interrupt, and error callback branch. Fix **missing-release paths** before increasing pool size.

If `active` does drop yet throughput suffers, measure **borrow wait** time and **LDAP operation** time separately: raising `maxTotal` can help when the backend has spare capacity; it does not help when the backend is rejecting connections or slow on broad searches.

### Step 4 — Apply Controlled Changes

Once the cause is identified:

| Confirmed cause | Long-term fix | Temporary mitigation if needed |
| --- | --- | --- |
| Missing `close()` on exception | `finally`/`LdapUtils.closeContext`, close enumeration, prefer Template | Rolling restart after shedding load, cap concurrency |
| Callback/async holds context too long | Shrink borrow scope, move slow work outside callback | Reduce parallel jobs, enforce timeouts |
| Pool size too small for concurrency with healthy backend | Benchmark, raise `maxTotal`/per-key sensibly, monitor queues | Step up pool gradually within remaining server connections |
| Slow LDAP searches | Indexes, base/scope/filter, count/time limits, fetch needed attributes only | Restrict broad searches and retries |
| Stale idle contexts | Validation on borrow, idle evictor, sensible idle lifetime | Drain/close pool and warm up with fresh connections |
| Server connection cap | Reduce cluster-wide pool total, align server resources | Rate limit, reduce replicas or workers if appropriate |
| Cert/reader secret recently rotated | Recreate SSL/`ContextSource`/pool, verify fresh TLS/bind | Rolling replace instances; roll back only if old material is still safe |

### Step 5 — Confirm the Incident Is Resolved

Run canary traffic and measure at the **same throughput** as before the fix. A solid fix shows `active` dropping when traffic ends, `waiters` returning to 0, borrow failures dropping, no new TLS/bind/search errors, and no abnormal connection growth on the LDAP server.

To prevent recurrence, add alerts when `active/maxTotal` stays high continuously, `waiters>0` persists, and p95 borrow wait breaches SLOs. Do not trigger alerts solely on a brief self-recovering spike.

## 10. Deliberate Testing for Leaks and Pool Exhaustion

### 10.1. Normal Path Tests and Exception Path Tests

For integration tests, use a dedicated LDAP server (such as UnboundID test server or an LDAP container) so you never load or disrupt production. Create fixtures under `ou=people,dc=example,dc=org`, a read-only reader account, and a small pool configuration for easy observation.

```ldif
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
```

This fixture assumes parent entries like `dc=example,dc=org` already exist and the server schema supports the objectClasses. Never store real secrets in test LDIFs.

JUnit 5 example using `LdapTemplate` and `PooledContextSource`:

```java
package example.directory;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

@SpringBootTest
class LdapPoolLifecycleIT {
    @Autowired LdapTemplate ldap;
    @Autowired PooledContextSource pool;

    @Test
    void searchReturnsBorrowedContextToPool() {
        LdapQuery q = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.ONELEVEL)
            .countLimit(10)
            .timeLimit(1000)
            .where("uid").is("lan");

        for (int i = 0; i < 20; i++) {
            List<String> result = ldap.search(q,
                attrs -> attrs.get("uid").get().toString());
            assertFalse(result.isEmpty());
            assertEquals(0, pool.getNumActive(),
                "Synchronous search must release borrowed contexts");
        }
    }
}
```

**Test caveat:** `getNumActive()==0` at the end of each iteration only holds when the test runs **single-threaded with no other LDAP tasks sharing the pool**. In concurrent tests, wait for all tasks to finish before comparing to baseline, or use an isolated environment/per-operation tracking. To test exceptions, intentionally induce fixture failures (invalid search, mapper throwing an exception) and verify `active` does not rise afterward; ensure the test does not lock out the LDAP server/bind account.

### 10.2. Reproducing Pool Exhaustion with Controlled Load

In a test, configure `maxTotalPerKey=2`, `maxTotal=2`, `maxWaitMillis=200`, and run three tasks competing for a **read-only context**. The first two tasks hold their contexts for a short controlled period; the third task must wait or time out. Once the first two tasks return their contexts, the pool must recover.

Write the test using `CountDownLatch` for synchronization rather than arbitrary sleeps to minimize flakiness. Always set timeouts on test tasks and **never hold contexts indefinitely** in shared environments. The purpose of the test is to prove:

1. `active` never exceeds the designed cap.
2. `waiters` appears while slots are exhausted.
3. Borrow timeouts occur when contexts are scarce too long, with errors translated through the version-appropriate Spring LDAP/pool layer.
4. After contexts are returned in `finally`, active and waiters return to baseline.

Do not tie the test to a single exception message string: Pool1/Pool2, Spring versions, and Commons Pool may wrap `NoSuchElementException` inside different data/resource exception types. Assert on cause type and behavior per the actual version.

### 10.3. Long-Running Load and Infrastructure Failure Tests

| Scenario | How to test | Expected observation |
| --- | --- | --- |
| Warm-up | Gradually ramp concurrent users while keeping throughput steady | Pool creates/retains idle contexts sensibly |
| Large burst | Multiply concurrency several times above baseline | Waiters/latency increase boundedly; no indefinite hangs |
| 30–60 min soak test | Steady load with simulated queries and errors | Active does not trend monotonically upward once workload stabilizes |
| Error-heavy workload | Invalid queries/missing bases, mappers throwing exceptions | Borrowed contexts do not accumulate after errors |
| Lost LDAP connectivity | Stop test server or close idle sockets then recover | Validation/eviction discards broken contexts; controlled recovery |
| Slow backend | Inject network latency or slow queries on test server | Separates read timeouts from pool wait timeouts |
| Server-capped connections | Configure a low cap on the test LDAP server | Client does not open unboundedly; exhibits backpressure and errors |
| TLS/secret rotation | Rotate test certificate/reader secret and recreate client | Fresh handshake/bind succeeds; old pool drains |
| Mixed read/write traffic | Parallel reads and authorized fixture modifies | Confirms proper understanding of per-key and total quotas |
| No LDAP instance | Unreachable endpoint | Connect timeout is bounded; no cleartext/anonymous fallback |

**Do not diagnose a leak from a single `active` spike.** Conclude a leak only when there is evidence of unreturned contexts in code paths or, long **after all in-flight operations have finished**, `active` continues growing proportionally with executed requests.

## 11. Common Operational and Configuration Pitfalls

| Symptom | Common mistake | Action |
| --- | --- | --- |
| `NoSuchElementException` or resource error on borrow | Pool hit `maxTotal`/per-key and `maxWait` expired | Check `active/idle/waiters`, LDAP op duration, traffic |
| Requests hang very long | `maxWait=-1` or unbounded connect/read timeouts | Set budgeted timeouts, check queues |
| Active fails to return to 0 after test | Missing `close()` or callback retaining context | Audit `finally`, enumerations, and async ownership |
| Using `LdapTemplate` yet still congested | Broad searches, slow mappers, slow LDAP server | Measure search latency; narrow filter/base/scope, check indexes |
| Plenty of idle contexts yet borrows fail | Stale idle contexts, expired bind identity, rotated TLS cert | Enable appropriate validation, establish fresh connections |
| `testWhileIdle` enabled yet ineffective | Idle evictor not running (`timeBetweenEvictionRunsMillis <= 0`) | Set positive eviction interval, monitor validation |
| Pool validation evicts every context | Default validation base/filter denied by read ACL | Use a permitted sentinel DN/attribute and verify results |
| SSL errors appear after rolling deploy | Some app/LDAP nodes hold old truststore | Sync JVM trust and drain pool, verify fresh handshakes |
| Only some users get wrong identities | Pool uses a per-thread `AuthenticationSource` | Stop sharing a pool for user-bound identities; verify isolation |
| LDAP server runs out of connections despite small per-app pools | Total `maxTotal` × replicas plus other apps is too high | Calculate cluster-wide capacity |
| Reader secret rotated yet old queries still run | Pool retains contexts bound before secret rotation | Recreate contexts after secret change, test fresh binds |
| JNDI native pool enabled alongside Spring Pool2 | Stacked pools with unpredictable socket/idle lifecycles | Disable native pooling on `LdapContextSource` when using Pool2 |

## 12. Hands-on Exercise

A system has **4 Spring Boot pods**, each using `PooledContextSource`. Current configuration per pod:

```text
maxTotal = 12
maxTotalPerKey = 10
maxIdlePerKey = 5
maxWaitMillis = -1
testOnBorrow = false
testWhileIdle = true
timeBetweenEvictionRunsMillis = -1
```

During high load, the dashboard records:

| Time | LDAP RPS/pod | Avg LDAP operation latency | Active | Idle | Waiters |
| --- | ---: | ---: | ---: | ---: | ---: |
| 09:00 | 30 | 100 ms | 3 | 4 | 0 |
| 09:10 | 50 | 200 ms | 10 | 0 | 15 |
| 09:20 | 20 | 200 ms | 10 | 0 | 8 |
| 09:40 | 0 | No operations | 6 | 4 | 0 |

An engineer inspects the code and finds an exception branch around `ContextSource.getReadOnlyContext()` + `search()` that skips calling `close()`.

**Tasks:**

1. Explain why the table shows both **insufficient pool capacity at 09:10** and strong evidence of a **context leak by 09:40**.
2. Locate and fix the missing `finally`, ensuring both `NamingEnumeration` and `DirContext` are closed when `search` fails.
3. Propose a bounded wait limit and re-evaluate `maxTotal`/per-key against real load; explain why you **should not** immediately change `maxTotal=120`.
4. Enable the validator properly with a positive eviction interval; explain the limits of validation in detecting leaks.
5. Calculate the estimated average contexts for 50 ops/s at 200 ms per operation; compare against the per-key max of 10.
6. Calculate the **theoretical cluster-wide connection ceiling** for 4 pods × `maxTotal=12`. What other connections must be checked beyond this number?
7. Design a single-threaded test, an exception-path test, and a soak test with enough metrics to prove the fix works.
8. For a login flow using user DN/password, explain why you must not use a shared pool backed by an `AuthenticationSource` that changes identity per request.

**Answer hints:**

- `09:10`: `active=10`, `waiters=15`, `idle=0`; separate burst/latency from pool sizing. `09:40`: zero LDAP operations yet `active=6`, consistent with a **leak or unfinished contexts**; verify in-flight tasks truly stopped.
- With `50 × 0.2 = 10`, average demand already equals `maxTotalPerKey`; bursts or rising p95 will cause queuing. This is not a safe optimal pool size; measure latency distributions and server limits.
- Theoretical pool ceiling is `4 × 12 = 48` contexts, excluding stacked JNDI pools, user binds, other apps, off-cluster workers, and LDAP admin connections.
- `maxWaitMillis=-1` allows unbounded waiting; set a time budget and bounded wait limit. `testWhileIdle=true` with a negative eviction interval means **no idle evictor** runs periodically.
- `testOnBorrow` and idle validation discard **broken connections**, rather than reclaiming contexts borrowed by the app and never returned; fixing `finally` solves the actual leak.
- Tests with `LdapTemplate`/manual contexts should assert `active` returns to baseline across success, exception, LDAP restart, and sustained-load scenarios; also compare `waiters`, latency, and error rate.

## 13. References

- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): Pool1/Pool2, max-total, per-key, max-wait, validation, idle eviction, and `AuthenticationSource` warnings.
- [Spring LDAP — PooledContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PooledContextSource.html): pool2 management and active/idle/waiters metrics.
- [Spring LDAP — PoolConfig API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PoolConfig.html): configuring max-total, max-wait, block-when-exhausted, testOnBorrow, eviction.
- [Spring LDAP — DefaultDirContextValidator API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/validation/DefaultDirContextValidator.html): default validation filter/base/controls.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): searching and automatic context/enumeration closing, `executeReadOnly`.
- [Spring LDAP — LdapUtils API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/support/LdapUtils.html): `closeContext(DirContext)`.
- [Spring LDAP — AbstractContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html): `setPooled`, `setBaseEnvironmentProperties`, `AuthenticationSource`.
- [Oracle — JNDI Connection Pooling Configuration](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/config.html): native pool size, idle timeout, and pool protocol.
- [Oracle — JNDI Connection Pooling](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/pool.html): pooled connection limits, connect timeout, and StartTLS warnings.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): base/scope/count/time limits to reduce context hold times.
