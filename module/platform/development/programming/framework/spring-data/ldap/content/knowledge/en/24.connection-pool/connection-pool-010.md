# Detecting Pool Exhaustion, Context Leaks, and Long-Held Connection Requests

## 1. When should you suspect the LDAP connection pool?

A **Spring Data LDAP** application frequently executes multiple directory operations within the same time window: repositories look up users, `LdapTemplate` reads groups, services check permissions, and sync jobs scan thousands of entries. Each operation needs a `DirContext` to communicate with the LDAP server. If the application created a new connection for every operation, bind, TLS handshake, and socket setup costs would be high. A pool reuses already-created contexts.

However, a pool has a finite number of contexts. When every context is currently borrowed, subsequent requests must wait for one to be returned or be rejected after a wait timeout. This condition is called **pool exhaustion**.

For example, suppose a pool allows at most 8 read contexts:

~~~text
Time T0:
  active = 8
  idle   = 0
  waiters = 0

Time T1:
  8 requests are holding contexts
  5 new requests need a context
  waiters = 5

Time T2:
  new requests must wait for contexts to be returned
  latency rises, application threads are blocked
~~~

Pool exhaustion alone does not prove a memory leak or connection leak. It can result from increased concurrency, slow LDAP server responses, queries holding contexts too long, callbacks performing downstream work, or the application forgetting to close `DirContext`.

This lesson shows how to distinguish these causes, read pool metrics, audit context lifecycles, and configure a pool with sensible wait limits.

After this lesson, you will be able to:

1. Explain the roles of `ContextSource`, `DirContext`, and pooling in Spring LDAP.
2. Recognize signs of pool exhaustion via active, idle, waiter, and wait-time metrics.
3. Distinguish a connection leak from contexts held long due to slow queries or processing.
4. Close `DirContext` and `NamingEnumeration` properly when using JNDI directly.
5. Understand how `LdapTemplate` manages the context lifecycle automatically.
6. Configure a pool with active limits, max wait, and validation.
7. Monitor read/write pools and size them based on measurements.
8. Handle paging, callbacks, authentication, and shutdown safely.

> **Principle:** A borrowed context must be returned as soon as possible after the LDAP operation finishes. Increasing pool size only helps when concurrency truly demands more connections and the LDAP server still has capacity to serve them.

## 2. Components in the connection lifecycle

### 2.1. `ContextSource` and `DirContext`

In Spring LDAP, `ContextSource` is the abstraction that provides contexts for accessing the directory:

- `getReadOnlyContext()` supplies a context for read operations.
- `getReadWriteContext()` supplies a context for write operations.
- `getContext(principal, credentials)` creates a context with explicit credentials, typically used in bind/authentication flows.

`DirContext` is the JNDI object that performs operations such as Search, Lookup, Add, Modify, and Delete.

Without pooling, `ContextSource` typically creates a fresh context on demand and closes it after the operation. With pooling, the context is wrapped by a pool-managed proxy. Calling `close()` on a borrowed context returns it to the pool for reuse if it is still valid.

~~~mermaid
flowchart TD
    A["Application calls LdapTemplate"] --> B["ContextSource"]
    B --> C{"Idle context available?"}
    C -->|Yes| D["Borrow context from pool"]
    C -->|No| E{"Capacity remaining?"}
    E -->|Yes| F["Create new context"]
    E -->|No| G["Wait or throw pool exhausted"]
    D --> H["Execute LDAP operation"]
    F --> H
    H --> I["Close context wrapper"]
    I --> J["Return context to pool or discard if broken"]
    J --> K["Ready for next borrow"]
~~~

An active context is one currently lent to a caller and not yet returned. An idle context sits in the pool, ready to be borrowed.

### 2.2. The pool holds contexts, not business requests

A context should not be held for the entire duration of an HTTP request if the request only executes a brief LDAP operation. Normally, a single `LdapTemplate` call borrows a context, performs the operation, closes the context, and returns the Java result to the service.

If a service makes three sequential LDAP calls, each call can borrow and return a context separately. Certain mechanisms such as holding one context across multiple operations or paging requiring the same connection have longer lifecycles; in those cases, strictly bound the hold scope.

Never store a `DirContext` in:

- A singleton service field.
- A static variable.
- An application cache.
- An HTTP session.
- A message or job processed asynchronously.
- A `ThreadLocal` without guaranteed cleanup.

A borrowed context belongs to a single unit of work. Never share the same `DirContext` concurrently across multiple threads.

### 2.3. What does `close()` mean when using a pool?

For a context obtained from a pooled `ContextSource`, calling `close()` usually returns the wrapper to the pool. It does not necessarily close the physical socket immediately. The pool decides whether to keep the context idle for reuse or evict an invalid context.

If `close()` is omitted, the pool has no way of knowing the caller finished using the context. The slot stays counted as active even after the thread ends or stops performing LDAP operations.

This is a common cause of connection leaks.

## 3. Distinguishing three easily confused situations

### 3.1. Pool exhaustion from genuine concurrent load

Common symptoms:

- `active` hits the limit during peak hours.
- `idle` is frequently 0.
- Waiter count rises as load increases.
- When load drops, active drops and waiters clear.
- No single context is held indefinitely.
- LDAP operation duration grows with load or query complexity.

Example: 20 concurrent requests each run a Search taking 200 ms, while the pool allows only 8 contexts. The remaining requests must wait.

Remediation:

1. Measure request rates and context hold times.
2. Check whether the LDAP server can handle higher concurrency.
3. Optimize filters, base DNs, scopes, and indexes.
4. Consider raising pool limits cautiously if the server still has capacity.
5. Limit concurrency at the application layer so queues do not grow unbounded.

### 3.2. Context leak (failing to return contexts)

Common symptoms:

- `active` climbs steadily over time and fails to drop after traffic subsides.
- `idle` hits 0 and waiters grow even while active request volume is low.
- Some threads have finished, yet contexts are still considered borrowed by the pool.
- Restarting the application makes the problem vanish temporarily.
- The pool exhausts again once the application runs long enough.

Remediation:

1. Search for direct calls to `ContextSource.getReadOnlyContext()` or `getReadWriteContext()`.
2. Verify every `return`, `break`, and exception path goes through cleanup.
3. Verify `NamingEnumeration` instances are closed.
4. Look for contexts stored in fields, `ThreadLocal`s, or handed to async workers.
5. Use thread dumps, logs, and instrumentation to pinpoint where contexts are borrowed.

### 3.3. Long-held contexts (long hold)

Contexts may be closed properly yet still occupy pool slots for far too long.

Example:

~~~text
LDAP Search:               100 ms
Map one entry:              10 ms
Batch database write:      900 ms
Call HTTP service:       1,500 ms
Wait for queue capacity: 2,000 ms
Total context hold time: 4,510 ms
~~~

If a callback executes all of that work while `LdapTemplate.search` is iterating over results, the LDAP context stays held for the entire duration of the callback.

Remediation:

- Minimize non-LDAP work inside callbacks.
- Map only needed fields into independent DTOs.
- Push data to a bounded queue or bounded staging store.
- Avoid long waits on HTTP, message brokers, or databases while holding a context whenever steps can be separated.
- If the same connection is needed for paging, hold the context strictly for the paging loop and return it immediately afterward.

### 3.4. Quick differentiation table

| Observation | High concurrent load | Context leak | Long-held context |
| --- | --- | --- | --- |
| Active | Rises with load, then drops | Climbs steadily and rarely drops | High while long operations run |
| Idle | Low during peaks | Usually 0 | Low while processing runs |
| Waiters | Rises during bursts | Grows over time | Rises while operations hold contexts |
| Context hold time | Matches LDAP operation duration | Abnormal or never finishes | Longer than LDAP itself requires |
| After load subsides | Pool recovers | May stay exhausted | Recovers once long operations finish |
| First place to investigate | Capacity and concurrency | Cleanup/lifecycle | Callbacks, paging, downstream work, transaction scope |

Do not diagnose a leak from a single `active=max` snapshot. Observe trends across multiple load cycles and correlate against actually running operations.

## 4. Configuring pooling in Spring LDAP

Spring LDAP offers pooling backed by Apache Commons Pool. Two API branches must be distinguished:

- `PoolingContextSource` in `org.springframework.ldap.pool.factory` uses Commons Pool 1.x.
- `PooledContextSource` in `org.springframework.ldap.pool2.factory` uses Commons Pool 2.x.

Do not mix classes, validators, or configurations between the two packages. The example below uses the Pool 2 branch.

### 4.1. Configuring `PooledContextSource`

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration
public class LdapPoolConfiguration {

    @Bean
    ContextSource contextSource() throws Exception {
        LdapContextSource target = new LdapContextSource();
        target.setUrl("ldaps://ldap.example.org:636");
        target.setBase("dc=example,dc=org");
        target.setUserDn(
            "uid=app-reader,ou=service-accounts,dc=example,dc=org"
        );
        target.setPassword(System.getenv("LDAP_BIND_PASSWORD"));
        target.afterPropertiesSet();

        PoolConfig config = new PoolConfig();

        // Cap total contexts and per-type contexts.
        config.setMaxTotalPerKey(12);
        config.setMaxTotal(24);

        // Wait at most 1.5 seconds when the pool is out of contexts.
        config.setBlockWhenExhausted(true);
        config.setMaxWaitMillis(1_500);

        // Validate contexts before lending and while idle.
        config.setTestOnBorrow(true);
        config.setTestWhileIdle(true);
        config.setTimeBetweenEvictionRunsMillis(30_000);

        PooledContextSource pool = new PooledContextSource(config);
        pool.setContextSource(target);
        pool.setDirContextValidator(
            new DefaultDirContextValidator()
        );

        return pool;
    }

    @Bean
    LdapTemplate ldapTemplate(ContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
~~~

This is an illustrative configuration for Spring LDAP with the `pool2` package. Use the exact dependency and version managed by your application. In real environments, URL, base DN, and bind credentials should be injected from secure configuration; LDAPS certificates and hostnames must be verified.

`PooledContextSource` is a Spring bean that manages the pool lifecycle and implements `DisposableBean`. Let Spring manage this bean until shutdown; never call `destroy()` after each request.

### 4.2. Meaning of limits

| Property | Meaning |
| --- | --- |
| `maxTotalPerKey` | Maximum contexts per key/context type in the pool |
| `maxTotal` | Maximum total contexts across all keys |
| `maxWaitMillis` | Maximum time waiting to borrow a context |
| `blockWhenExhausted` | Whether to wait when the pool is full or reject immediately |
| `maxIdlePerKey` | Maximum idle contexts retained per key |
| `minIdlePerKey` | Minimum idle contexts the pool tries to maintain |
| `testOnBorrow` | Validate context before handing to caller |
| `testOnReturn` | Validate context when caller returns it |
| `testWhileIdle` | Validate contexts sitting idle |
| `timeBetweenEvictionRunsMillis` | Interval between idle inspection/eviction runs |

With pool2, common defaults are `maxTotalPerKey=8`, `maxTotal=-1`, and `maxWaitMillis=-1`. `-1` for max wait means wait indefinitely. Never leave infinite waiting as the default for a service API with explicit SLAs.

The legacy `PoolingContextSource` has similar properties under different API names, such as `maxActive`, `maxTotal`, and `maxWait`. Consult documentation for the exact package instead of copying pool2 config onto pool1.

### 4.3. Do not confuse `maxIdle` with `maxActive`

- `maxActive` or `maxTotalPerKey` caps how many contexts can be borrowed concurrently for that key.
- `maxIdle` or `maxIdlePerKey` caps how many contexts are kept after being returned to the pool.
- `minIdle` or `minIdlePerKey` sets the desired idle floor, not a concurrency limit.
- `maxTotal` caps the entire pool across multiple keys.

Raising `maxIdle` does not fix `active` hitting its ceiling. Raising `maxActive` also does not mean keeping all connections idle after peak hours.

### 4.4. Exhaustion policy

With Pool2, `blockWhenExhausted` determines whether the pool waits or fails immediately:

| Policy | Behavior | When appropriate |
| --- | --- | --- |
| Bounded block | Waits for a returned context up to `maxWaitMillis` | APIs that can tolerate a brief wait |
| Non-blocking | Fails fast when no capacity remains | Need fail-fast with caller-side retry/backpressure |
| Infinite wait | Threads can block indefinitely | Usually unsuitable for synchronous request handling |
| Grow (some legacy Pool 1 configs) | Creates contexts beyond active limits | Risks exceeding LDAP server connection limits; Pool2 does not use this option |

For synchronous services, prefer bounded blocking or fail-fast. If the pool waits indefinitely, HTTP threads can pile up waiting for contexts, exhausting the web server's thread pool as well.

Never use a grow policy to mask leaks or slow queries. Without clear caps, a traffic spike can open too many LDAP connections and overload the server.

When the pool is exhausted and wait time expires, Commons Pool can throw `NoSuchElementException`. Spring LDAP may wrap borrow failures in `DataAccessResourceFailureException`; inspect the cause chain to separate pool errors from LDAP bind or Search errors.

## 5. Validation and evicting broken contexts

### 5.1. Why is validation needed?

An idle context can become unusable because:

- The LDAP server closed the connection after an idle period.
- A firewall or load balancer dropped the TCP connection.
- The server failed over or restarted.
- The TLS session or network path hit an error.
- The password/bind identity changed.
- The connection broke during its previous use.

If the pool lends a broken context to a caller, the request immediately fails during the LDAP operation.

Spring LDAP provides `DirContextValidator` to check contexts on borrow, on return, or while idle.

### 5.2. `DefaultDirContextValidator`

The default validator runs a lightweight Search:

- Empty base.
- Filter `objectclass=*`.
- Limit of one result.
- Returns only the `objectclass` attribute.
- Time limit of 500 ms.
- Default search scope `OBJECT_SCOPE`.

If the Search returns a result, the context is deemed valid. If no result is returned or an exception occurs, validation fails and the pool discards that context.

The validator can be configured with custom base/filter/search controls if the directory forbids checking the default base. Pick an entry/base the bind identity has read access to and ensure the validation query is inexpensive.

### 5.3. `testOnBorrow` and `testWhileIdle`

These two options target different moments:

- `testOnBorrow=true`: validates before lending a context. Increases reliability when connections sit idle for long periods, while adding validation overhead to borrow time.
- `testWhileIdle=true`: validates idle contexts on eviction cycles. Can remove dead connections before a request needs them.
- `testOnReturn=true`: validates when returning a context. Useful in some setups, though it adds cost to every return.

Do not enable every validation option blindly. Start from observed stale-connection errors, turn on appropriate validation, and measure borrow time and latency afterward.

### 5.4. Contexts encountering `CommunicationException`

Spring LDAP treats `javax.naming.CommunicationException` by default as a non-transient error for pool-managed contexts. Faulty contexts are marked for eviction rather than reused as healthy connections.

This prevents putting a disconnected socket back into the pool. However, validation does not replace timeouts, retry policies, or business error handling. The in-flight request can still fail and must be handled at the service layer.

## 6. Context lifecycle with `LdapTemplate`

### 6.1. `LdapTemplate` closes contexts automatically

A major benefit of `LdapTemplate` is handling JNDI plumbing:

- Acquires a context from `ContextSource`.
- Executes the LDAP operation.
- Translates `NamingException` into Spring LDAP's exception hierarchy.
- Closes the context inside `finally`.

Example:

~~~java
PersonEntry person = ldapTemplate.findByDn(
    dn,
    PersonEntry.class
);
~~~

The caller simply receives a Java object. There is no need to manually call `close()` on the internal context borrowed by `LdapTemplate`.

`LdapTemplate` Search overloads also manage `NamingEnumeration` iteration and closing the context. If a mapper or callback throws an exception, cleanup still runs as part of the call lifecycle.

### 6.2. `executeReadOnly` and `executeReadWrite`

When you need to execute one or a few JNDI operations on the same context, you can use:

~~~java
String commonName = ldapTemplate.executeReadOnly(context -> {
    var attributes = context.getAttributes(
        dn,
        new String[] {"cn"}
    );

    var cn = attributes.get("cn");
    return cn == null ? null : String.valueOf(cn.get());
});
~~~

`executeReadOnly` handles borrowing the context, translating exceptions, and closing the context after the callback completes. `executeReadWrite` does the same for a read-write context.

Do not use `executeReadOnly` as a replacement for the Search API. For Searches, use `LdapTemplate.search(...)` overloads so the framework manages `NamingEnumeration` and callbacks properly.

### 6.3. Callback-based searches hold the context until the callback finishes

Example:

~~~java
ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    controls,
    pair -> {
        // Read and map SearchResult.
        // Callback runs synchronously during the Search.
        processEntry(pair);
    }
);
~~~

The context stays held throughout the Search and callback. If `processEntry` performs slow database writes, HTTP calls, or queue waits, context hold time grows accordingly.

For callbacks processing thousands of entries:

1. Fetch only required attributes.
2. Map into independent DTOs.
3. Write small batches or push DTOs into a bounded queue.
4. Never pass `DirContext`, `SearchResult`, or `NamingEnumeration` to another thread.
5. Measure Search duration and callback duration separately.

If the queue fills up and the callback blocks waiting for workers, the context remains held. Backpressure protects memory yet can lengthen connection hold times; measure and size capacities accordingly.

## 7. Closing contexts properly when using JNDI directly

### 7.1. Leak-prone pattern

~~~java
DirContext context = contextSource.getReadOnlyContext();

Attributes attributes = context.getAttributes(dn);

// If code throws an exception or returns early,
// the context may never be returned to the pool.
return attributes;
~~~

Without cleanup, the context stays active. Repeated across calls, this steadily drains the pool.

### 7.2. Using `try/finally`

~~~java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.ContextSource;

public Attributes readAttributes(
        ContextSource contextSource,
        String dn) throws NamingException {

    DirContext context = contextSource.getReadOnlyContext();

    try {
        return context.getAttributes(
            dn,
            new String[] {"cn", "mail"}
        );
    } finally {
        context.close();
    }
}
~~~

In a pooled environment, `context.close()` returns the wrapper to the pool. If the context came directly from the provider, `close()` closes it per provider semantics.

Spring LDAP also provides `LdapUtils.closeContext(context)` for convenient cleanup, especially when consistent exception handling is needed.

### 7.3. Always close `NamingEnumeration` as well

A direct JNDI Search returns a `NamingEnumeration`. Closing the context is required, and the enumeration should be closed first:

~~~java
import javax.naming.NamingEnumeration;
import javax.naming.directory.SearchResult;
import javax.naming.directory.SearchControls;
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public void rawSearch(ContextSource contextSource)
        throws Exception {

    DirContext context = contextSource.getReadOnlyContext();
    NamingEnumeration<SearchResult> results = null;

    try {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
            new String[] {"uid", "cn"}
        );

        results = context.search(
            "ou=people",
            "(objectClass=inetOrgPerson)",
            controls
        );

        while (results.hasMore()) {
            SearchResult result = results.next();
            processResult(result);
        }
    } finally {
        try {
            if (results != null) {
                results.close();
            }
        } finally {
            LdapUtils.closeContext(context);
        }
    }
}
~~~

The nested `finally` block ensures the context still closes even if closing the enumeration throws an error.

Never retain a `NamingEnumeration` for processing after the method exits. It is tied to the operation and context that created it.

### 7.4. Never double-close across ownership layers

If `LdapTemplate` borrowed and manages the context, the caller must not close it. If the caller invoked `ContextSource.getReadOnlyContext()` directly, the caller is responsible for closing it.

Clarify **who owns the context** before adding cleanup. Closing a context already returned to the pool or managed by another layer can break another caller's operation.

## 8. Common long-hold patterns

### 8.1. Calling external services while holding a context

Pattern to avoid:

~~~java
ldapTemplate.executeReadOnly(context -> {
    Attributes attrs = context.getAttributes(dn);

    // HTTP request can take several seconds.
    externalApi.send(attrs);

    return null;
});
~~~

The context stays active while waiting for HTTP. Under concurrent requests, the pool exhausts even if the LDAP server responds very fast.

Split into two steps:

~~~java
PersonSnapshot snapshot = ldapTemplate.lookup(
    dn,
    new String[] {"uid", "cn", "mail"},
    attributes -> mapSnapshot(attributes)
);

// LDAP context is already closed before making the HTTP call.
externalApi.send(snapshot);
~~~

The DTO/snapshot must contain standalone data without holding JNDI objects.

### 8.2. Writing to the database inside a Search callback

If a callback writes each entry individually to a database, every commit stretches context hold time. Batch into small chunks or push DTOs into a bounded queue.

Never use an unbounded queue. When downstream slows down, an unbounded queue accumulates items and risks OOM; when a bounded queue fills up, the callback blocks and holds the context. Balance throughput, memory, and context hold duration.

### 8.3. Holding contexts across long transactions or workflows

Some flows require multiple LDAP operations on the same context, such as paging or a sequence needing connection affinity. Helpers like `SingleContextSource.doWithSingleContext(...)` can hold a context for the scope of a closure.

Place only necessary LDAP operations inside the closure. Never perform any of the following while holding a context:

- Waiting for user input or approval.
- Calling slow HTTP services.
- Sleeping/backing off for seconds.
- Waiting on queues or futures without deadlines.
- Running heavy CPU processing.
- Passing the context to another thread.

Holding one context across multiple pages may be intentional to keep a paging cookie on the same connection. Still, exit the paging loop as soon as required data is retrieved and return the context to the pool; never hold a context across scheduled runs.

### 8.4. Never hold contexts across `CompletableFuture`

Risky pattern:

~~~java
DirContext context = contextSource.getReadOnlyContext();

return CompletableFuture.supplyAsync(() -> {
    // Context held by async task.
    return context.getAttributes(dn);
});
~~~

If the task stalls or is cancelled without cleanup, the context may never be returned. Furthermore, JNDI contexts must not be shared across threads.

Complete the LDAP read synchronously within a properly cleaned-up scope, copy data into a DTO, and only then pass the DTO to the executor:

~~~java
PersonSnapshot snapshot = loadSnapshotWithLdapTemplate(dn);

return CompletableFuture.supplyAsync(
    () -> enrichSnapshot(snapshot)
);
~~~

## 9. Sizing the pool on a sound basis

### 9.1. Do not pick pool size solely from thread count

The pool must cover real LDAP concurrency without exceeding the directory's serving capacity. HTTP thread counts or CPU cores do not directly indicate how many LDAP connections are required.

An initial estimate uses Little's Law:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of active contexts.
- \(\lambda\): LDAP operation rate per second.
- \(W\): average context hold time in seconds.

For example, if an application executes 30 LDAP operations/second and each holds a context for 150 ms on average:

\[
L = 30 \times 0.15 = 4.5
\]

That is roughly 4.5 active contexts on average. This is only an average, excluding burst traffic, p95 latency, retries, paging, and read/write skew. Measure peaks and load-test to pick limits with headroom.

### 9.2. Account for application instance count

If one instance allows up to 12 read contexts and runs 5 replicas:

~~~text
Total read context capacity = 12 x 5 = 60
~~~

With write pools, per-principal pools, or multiple directory endpoints, actual total connections can be higher. Compare this sum against connection limits on the LDAP server, load balancers, and other clients sharing the directory.

`maxTotal` on one pool instance does not limit connections across the entire cluster. Account for replica counts and all independent pools.

### 9.3. Enlarging the pool can slow the LDAP server down

More connections can increase:

- Bind and TLS session counts.
- Concurrent Searches.
- Server CPU and backend database load.
- Lock contention or index pressure.
- Pressure on networks and load balancers.

If Searches are already slow due to unindexed filters or overly broad scopes, enlarging the pool lets more heavy Searches run concurrently and degrades the system further.

Optimize queries and profile the server before raising concurrency.

### 9.4. Read and write allocation

Depending on configuration, the pool can manage read and write contexts under separate keys. Monitor separately:

- Active read.
- Idle read.
- Active write.
- Idle write.
- Total waiters.

If the read pool exhausts while the write pool still has idle slots, the cause may be a read traffic burst or long Searches. If the write pool exhausts, inspect Add/Modify/Delete operations, retries, and transaction scopes.

Do not sum read and write metrics blindly if the pool API already reports totals; understand the exact keys and limits of your implementation.

## 10. Timeouts: four distinct durations

A resilient system separates pool timeouts from network and LDAP operation timeouts.

| Timeout | Controls | On expiration |
| --- | --- | --- |
| Pool borrow timeout (`maxWaitMillis`) | Waiting for a context to return to the pool | No context granted in time |
| LDAP connect timeout | Time to establish TCP/LDAP connection | New connection fails |
| LDAP read/socket timeout | Waiting for data from server | Operation may fail due to slow server/network |
| LDAP Search time limit | Server Search processing limit per `SearchControls` | Search hits time limit |

`maxWaitMillis=1500` does not mean an LDAP Search runs for at most 1.5 seconds. It only caps waiting to **borrow a context** when the pool is full.

The JNDI LDAP provider supports environment properties such as:

~~~text
com.sun.jndi.ldap.connect.timeout
com.sun.jndi.ldap.read.timeout
~~~

These are typically configured in milliseconds in the LDAP context environment. Configure them for your provider/JDK and verify with integration tests. Search time limits can be set via `SearchControls.setTimeLimit(...)`.

Align timeouts with HTTP request SLAs, retry policies, and downstream processing times. Never let HTTP threads wait forever on the pool and then wait forever on the LDAP socket.

## 11. Monitoring the pool with metrics

### 11.1. Essential metrics

With Commons Pool 2-backed `PooledContextSource`, the API exposes metrics such as:

| Method | Meaning |
| --- | --- |
| `getNumActive()` | Total contexts currently borrowed |
| `getNumActiveRead()` | Active read contexts |
| `getNumActiveWrite()` | Active write contexts |
| `getNumIdle()` | Total idle contexts |
| `getNumIdleRead()` | Idle read contexts |
| `getNumIdleWrite()` | Idle write contexts |
| `getNumWaiters()` | Threads waiting to borrow a context |

With Commons Pool 1-backed `PoolingContextSource`, common methods include `getNumActive()` and `getNumIdle()`. Do not assume every pool2 method exists in pool1.

### 11.2. Metrics to export to monitoring

Consider exporting:

- `ldap_pool_active_read`
- `ldap_pool_active_write`
- `ldap_pool_idle_read`
- `ldap_pool_idle_write`
- `ldap_pool_waiters`
- `ldap_pool_borrow_wait_seconds`
- `ldap_context_hold_seconds`
- `ldap_search_duration_seconds`
- `ldap_pool_exhausted_total`
- `ldap_context_validation_failure_total`

Some metrics must be instrumented in your own wrapper/service; not all are built into `PooledContextSource`.

Measure both **borrow wait** and **context hold duration**. Rising borrow wait reveals requests queuing for the pool; rising hold duration pinpoints operations holding contexts too long.

### 11.3. Interpreting sample metric patterns

| Active | Idle | Waiters | Initial interpretation |
| ---: | ---: | ---: | --- |
| 2 | 6 | 0 | Pool still has plenty of idle contexts |
| 8 | 0 | 0 | Pool is fully utilized with no queue yet |
| 8 | 0 | 12 | Pool is exhausted and 12 threads are waiting |
| 8 | 0 | 12 sustained | Investigate leaks, slow queries, or downstream blocking |
| 3 | 5 | 0 yet Search latency high | Bottleneck likely in server, network, or query—not the pool |
| 8 | 0 | 0 after traffic drops | Check whether active drops back down over time |

Capture metrics over time and correlate with request rates, LDAP operation counts, thread counts, and server latency. A single snapshot is insufficient to establish root cause.

## 12. Procedure for investigating pool exhaustion

### 12.1. Step 1: Confirm the exact pool and key

Check:

- Whether the application uses `PoolingContextSource` or `PooledContextSource`.
- Whether the pool separates read and write.
- Whether multiple `ContextSource`s or directory endpoints exist.
- Whether separate pools exist per principal/credential.
- Current values of `maxTotal`, `maxTotalPerKey`, `maxActive`, and `maxWait`.
- Application replica count and cluster-wide connection limits.

Do not inspect one pool's metrics and assume another pool is exhausted too.

### 12.2. Step 2: Measure active, idle, and waiters

Record at least:

~~~text
timestamp
activeRead
activeWrite
idleRead
idleWrite
waiters
borrowWaitMs
ldapOperationDurationMs
requestRate
~~~

If active constantly hits max, check context hold time. If active is low yet requests are slow, investigate DNS, TLS, network, LDAP server, or backend databases.

### 12.3. Step 3: Inspect thread dumps

While the system is slow, take thread dumps and look for threads:

- Waiting for an object from Commons Pool.
- Inside JNDI `DirContext.search`, `lookup`, or `modifyAttributes`.
- Executing Search callbacks.
- Blocked on database writes or HTTP calls.
- Waiting on queues, semaphores, or futures.
- Contending on locks inside services.

Thread dumps distinguish threads waiting to **borrow a context** from threads already holding a context inside a slow operation.

### 12.4. Step 4: Audit manual context borrowing code

Search for calls to:

~~~text
getReadOnlyContext()
getReadWriteContext()
getContext(principal, credentials)
~~~

At each call site, verify:

- Is there a `try/finally` closing the context?
- Is `NamingEnumeration` closed?
- Are there early `return` paths?
- Is the context stored in a field or `ThreadLocal`?
- Is the context passed across an async boundary?
- Are external services called while holding the context?

Standard `LdapTemplate` calls manage contexts automatically. Prefer that API whenever low-level JNDI access is unnecessary.

### 12.5. Step 5: Separate LDAP time from downstream time

Instrument each segment:

~~~text
pool borrow:        25 ms
LDAP Search:        80 ms
map result:         15 ms
database write:    700 ms
HTTP callback:    1,200 ms
total hold:       2,020 ms
~~~

In this example, LDAP takes only 80 ms, yet the context is held for over 2 seconds due to downstream work. Tuning pool size does not fix the root cause; you must shorten context hold time.

### 12.6. Step 6: Inspect server and network

If LDAP operations themselves are slow:

- Check CPU, memory, threads, and connection counts on the LDAP server.
- Verify Search filters use proper indexes.
- Narrow the base DN and search scope.
- Inspect DNS, TLS handshakes, and packet retransmissions.
- Check for idle connections dropped by firewalls/load balancers.
- Check replication/failover and referrals.
- Correlate server-side operation logs with client latency.

Never enlarge the pool while the server is already overloaded.

## 13. Authentication and limits of connection pooling

### 13.1. Pooling fits stable credentials

A standard pool assumes contexts of the same type are created with the same authentication environment. This fits a fixed service account:

~~~text
app-directory-reader
  ├── read context 1
  ├── read context 2
  └── read context 3
~~~

The pool can reuse contexts bound under the same identity.

### 13.2. Caution with per-user `AuthenticationSource`

If `ContextSource` fetches principal/credentials for the current user on each request, wrapping it in a standard pool will likely not behave as intended.

The pool may retain a context created with the first request's credentials and hand it to another request of the same type. That context no longer represents the current user.

Never share a service-account pool for personal authentication contexts. When business logic requires per-user binds, use a proper authentication flow and manage/close dedicated contexts explicitly; or design an identity-partitioned pool with strict security controls.

`ContextSource.getContext(principal, credentials)` authenticates with explicitly passed credentials; Spring LDAP documentation notes this flow skips native Java LDAP pooling so password changes take effect immediately. Never assume every context type is managed identically by one pool.

### 13.3. Credential rotation

Already-created contexts may retain old bind sessions. When rotating a service account password:

1. Update secrets/configuration.
2. Create or switch to a new `ContextSource`/pool per rollout plan.
3. Stop lending new contexts from the old pool.
4. Wait for active contexts to return or enforce a drain deadline.
5. Destroy the old pool once zero borrowers remain.
6. Verify the new pool binds successfully.

Never log credentials or dump context environments while investigating.

## 14. Native Java pooling vs. Spring LDAP pooling

The JDK LDAP provider has native pooling via environment properties and system configuration. Spring LDAP has its own pool based on Commons Pool.

Spring LDAP recommends its own pool when fine-grained configuration, validation, and idle-context management are needed. Native pooling offers fewer options and is configured mostly via system properties.

Never enable native pooling and Spring pooling together without clearly understanding which layer manages which connections. Double pooling makes observability, timeouts, validation, and connection caps unpredictable.

When using Spring pooling, let the underlying `ContextSource` create contexts and let Spring's pool manage reuse lifecycles.

## 15. Testing and reproducing failures

### 15.1. Testing bounded pools

Write an integration test with a small pool, such as two contexts. One thread borrows and holds contexts briefly; a third thread attempting to borrow must wait or time out per configuration.

Expectations:

- Active never exceeds the limit.
- Waiters increase when the pool is full.
- Once a context closes, a waiter proceeds.
- If `maxWaitMillis` expires, borrowing fails.
- After all contexts return, idle count rises and active drops.

Never run tests that intentionally hold contexts forever against production LDAP.

### 15.2. Testing context return on exceptions

Simulate an error after borrowing a context:

~~~java
DirContext context = contextSource.getReadOnlyContext();

try {
    throw new IllegalStateException("simulated failure");
} finally {
    context.close();
}
~~~

Once the exception propagates, verify active count returns to its initial value. In real tests, test production code's `try/finally` blocks and assert pool metrics rather than only checking the exception.

### 15.3. Testing `LdapTemplate` cleanup

Execute one successful `LdapTemplate` operation and one where a mapper throws an exception. After each call, verify the context returns to the pool. This catches custom callbacks or wrappers that disrupt cleanup.

### 15.4. Testing stale contexts

You can:

1. Borrow a context.
2. Break the connection via a test proxy or by restarting the test LDAP server.
3. Return the context to the pool.
4. Borrow again with validation enabled.
5. Verify the broken context is evicted and a fresh context is created.

Keep the scenario isolated in a test environment. Never cut networks or restart a shared directory.

### 15.5. Testing callbacks that hold contexts long

Create a callback with an artificial delay simulating slow downstream calls. Measure:

- Active count while the callback runs.
- Waiter count under concurrent Searches.
- Context hold duration.
- Time to release after the callback completes.

Compare against a callback that only maps DTOs and batches writes quickly. The goal is quantifying context-hold cost.

## 16. Incident troubleshooting runbook

When the application reports failures borrowing LDAP contexts:

1. **Verify the pool:** pool type, keys, active limits, and max wait.
2. **Read metrics:** active, idle, waiters, borrow wait, and context hold duration.
3. **Inspect traffic:** request rate, concurrency, retries, and replica count.
4. **Take thread dumps:** separate threads waiting for the pool from threads holding contexts.
5. **Audit lifecycles:** check whether `getReadOnlyContext`/`getReadWriteContext` calls have cleanup.
6. **Check long operations:** Search callbacks, paging, database, HTTP, and queues.
7. **Inspect the LDAP server:** latency, connection limits, CPU, and Search indexes.
8. **Relieve load:** throttle concurrency or pause non-urgent jobs if the server is overloaded.
9. **Tune methodically:** fix leaks/hold times first, then raise capacity only if needed.
10. **Verify after changes:** confirm active/idle/waiters, latency, and server connection counts stabilize.

Never treat application restarts as a routine fix. Restarts only clear contexts held in that process; if code still leaks, the pool will exhaust again.

## 17. Common mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Enlarging the pool immediately upon seeing timeouts | Can overload the LDAP server further | Measure active, waiters, and hold time first |
| Failing to close contexts fetched directly from `ContextSource` | Contexts stay active and the pool drains | Always use `try/finally` |
| Failing to close `NamingEnumeration` | Holds Search resources unnecessarily | Close enumeration before the context |
| Storing `DirContext` in singletons/`ThreadLocal` | Long-lived contexts hard to reclaim | Scope strictly to the operation |
| Sharing contexts across threads | Unsafe JNDI behavior and hard cleanup | Each borrower owns its own context |
| Calling HTTP/database inside Search callbacks | Contexts held too long | Map DTOs and decouple downstream work |
| Using unbounded queues | Memory grows when downstream slows down | Use bounded queues and backpressure |
| Using `maxWait=-1` for synchronous APIs | Threads can block forever | Set a finite max wait |
| Mistaking `maxIdle` for `maxActive` | Concurrency is not capped as intended | Understand each property |
| Using `GROW` to avoid pool exhaustion | Exceeds server connection budget | Cap the pool and throttle load |
| Enabling validation everywhere without measuring | Adds borrow/return overhead | Pick validation per failure mode and measure latency |
| Skipping validation even though servers drop idle connections | Borrows may receive stale contexts | Use appropriate `testWhileIdle`/`testOnBorrow` |
| Using a service-account pool for user-specific binds | Contexts may carry the wrong identity | Separate authentication flows |
| Confusing `maxWait` with LDAP read timeout | Operations can still hang at the socket layer | Configure each timeout layer separately |
| Treating restarts as a leak fix | Failure returns after running long enough | Find and fix missing context returns |
| Enabling native pooling and Spring pooling together unintentionally | Hard to control lifecycle and limits | Pick one clear pooling strategy |

## 18. Pre-production checklist

**Pool configuration**

- [ ] Choose the right implementation: `PoolingContextSource` or `PooledContextSource`.
- [ ] Define `maxActive`/`maxTotalPerKey` and `maxTotal`.
- [ ] Set finite `maxWait` aligned with SLAs.
- [ ] Choose `maxIdle`/`minIdle` based on real traffic.
- [ ] Configure validation if the directory or network can drop idle connections.
- [ ] Configure the validator with a base/filter readable by the bind identity.
- [ ] Calculate total connections across all application replicas.

**Context lifecycle**

- [ ] Prefer `LdapTemplate` for routine LDAP operations.
- [ ] Contexts borrowed directly from `ContextSource` are always closed in `finally`.
- [ ] `NamingEnumeration` instances are closed.
- [ ] Never store contexts in fields, caches, sessions, or `ThreadLocal`s.
- [ ] Never share contexts across threads.
- [ ] Bound paging/single-context scopes tightly.

**Timeouts and observability**

- [ ] Distinguish pool borrow timeout from connect/read/Search timeouts.
- [ ] Export metrics for active, idle, waiters, and borrow wait.
- [ ] Export metrics for context hold duration and LDAP operation duration.
- [ ] Maintain dashboards split by read/write and directory endpoint.
- [ ] Prepare thread-dump/runbook procedures for pool exhaustion.
- [ ] Alert on sustained `active` at max and rising `waiters`.

**Security and operations**

- [ ] Pool uses appropriate credentials without mixing user identities.
- [ ] TLS verifies certificates and hostnames.
- [ ] Credential rotation includes a pool-drain plan.
- [ ] Spring manages pool shutdown/`destroy()`.
- [ ] Never enable native pooling and Spring pooling together without an explicit design.

## 19. Self-check questions

1. What are the roles of `ContextSource` and `DirContext`?
2. When using a pool, what does `DirContext.close()` mean?
3. Distinguish active contexts from idle contexts.
4. How does pool exhaustion differ from a context leak?
5. Why is `active=max` at a single instant not enough to conclude there is a leak?
6. What signs indicate a Search callback is holding a context too long?
7. Which parts of the context lifecycle does `LdapTemplate` manage automatically?
8. When should `executeReadOnly` be used, and why shouldn't it replace the Search API?
9. If calling `getReadOnlyContext()` manually, which objects need cleanup?
10. Why should `NamingEnumeration` be closed before the context?
11. How does `maxTotalPerKey` differ from `maxTotal`?
12. Is `maxWaitMillis` an LDAP socket timeout?
13. Why can waiting indefinitely on an exhausted pool tie up HTTP threads?
14. When do `testOnBorrow` and `testWhileIdle` perform checks?
15. What type of Search does `DefaultDirContextValidator` execute?
16. Why must the validation query match the bind identity's ACLs?
17. How does Little's Law help estimate active contexts?
18. Why must pool limits be multiplied by the application replica count?
19. When can enlarging the pool slow down the LDAP server?
20. Why is a service-account pool unsuitable for a per-user `AuthenticationSource`?
21. How does `CommunicationException` affect a pool-managed context?
22. How do you distinguish threads waiting to borrow from threads holding contexts?
23. When might `SingleContextSource` hold a connection longer than expected?
24. Why shouldn't HTTP calls or slow database writes run inside a Search callback?
25. Design an integration test proving a context always returns to the pool when a callback throws an exception.

## 20. Summary

LDAP pooling reuses `DirContext` instances and reduces connection setup costs. When a pool runs out, requests wait or fail according to the exhaustion policy. Causes can include high concurrency, slow Searches, callbacks holding contexts too long, stale connections, or context leaks.

To diagnose accurately, inspect active, idle, waiters, borrow wait, and context hold duration together. `LdapTemplate` manages contexts automatically for standard operations; when using JNDI directly, callers must close `NamingEnumeration` and `DirContext` along every path. Callbacks, paging, and single-connection workflows must keep short scopes without performing slow downstream work while holding a context.

Pool configuration must cap context counts, set finite max waits, choose appropriate validation, and account for total connections across all replicas. Enlarging the pool only makes sense after verifying the LDAP server has capacity. With clean lifecycles, comprehensive metrics, and integration tests, applications can catch pool exhaustion early, locate leaks, and prevent requests from blocking indefinitely on connections.

### References

- [Spring LDAP Reference — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html).
- [Spring LDAP API — `PooledContextSource` (Commons Pool 2)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PooledContextSource.html).
- [Spring LDAP API — `PoolConfig`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PoolConfig.html).
- [Spring LDAP API — `DefaultDirContextValidator`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/validation/DefaultDirContextValidator.html).
- [Spring LDAP API — `PoolingContextSource` (Commons Pool 1)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool/factory/PoolingContextSource.html).
- [Spring LDAP API — `LdapTemplate`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).
- [Spring LDAP API — `ContextSource`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextSource.html).
- [Spring LDAP Reference — Configuration and Native Java LDAP Pooling](https://docs.spring.io/spring-ldap/reference/configuration.html).
- [Apache Commons Pool 2 — GenericObjectPool Configuration](https://commons.apache.org/proper/commons-pool/apidocs/org/apache/commons/pool2/impl/GenericObjectPoolConfig.html).
- [Java Naming and Directory Interface — Context](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/Context.html).
