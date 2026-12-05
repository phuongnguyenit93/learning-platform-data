# Pool Size, Idle Contexts, and Validation

In **Spring LDAP**, pooling helps an application reuse LDAP contexts across multiple search, attribute read, or entry modification operations, reducing the number of times connections must be opened and re-bound. However, simply enabling a pool is not enough: **pool size**, the number of **idle contexts**, and the **validation** mechanism determine whether the application can handle real load, whether it holds too many connections on the LDAP server, and whether it mistakenly hands a disconnected context to a new request.

This lesson belongs to the **Pooling** chapter of **SPRING_LDAP**. These principles apply when an application accesses a directory via `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM; they do not replace knowledge of DNs, schemas, filters, authentication, TLS, error handling, and safe LDAP access testing. The examples below focus on Spring LDAP context pooling with a stable service bind account. If a project uses **JNDI native connection pooling** or `PooledContextSource` based on Commons Pool 2, the API and property semantics should be checked against the installed version.

## 1. Three Operational Challenges of a Pool

An LDAP request typically goes through: **borrow context → execute operation → `close()` to return context**. A returned context that is still valid can move into the idle state for subsequent requests to reuse.

```mermaid
flowchart LR
    A["LDAP Request"] --> B{"Idle context available?"}
    B -->|Yes| C["Borrow and validate if enabled"]
    B -->|No, room available| D["Create new context"]
    B -->|Limit reached| E["Wait or fail with error"]
    D --> C
    C --> F["Execute LDAP operation"]
    F --> G["Close wrapper / return to pool"]
    G --> H{"Context still usable?"}
    H -->|Yes, idle room available| I["Keep context idle"]
    H -->|No / needs eviction| J["Destroy real context"]
    I --> B
```

Three closely related questions:

| Question | Related parameters | If misconfigured |
|---|---|---|
| How many LDAP operations use contexts concurrently? | `maxActive`, `maxTotal`, pool exhaustion policy, wait time | Pool too small causes waiting; too large overloads the LDAP server |
| How many contexts are retained after requests finish? | `minIdle`, `maxIdle`, eviction policy | Too few increases reconnection rate; too many holds unnecessary sockets and sessions |
| Are reused contexts still functional? | `testOnBorrow`, `testOnReturn`, `testWhileIdle`, `DirContextValidator` | Skipping checks risks stale sockets; checking too frequently increases latency |

**Context pooling is not an LDAP data cache.** Filters, base DNs, bind permissions, server indexes, and returned entry counts still determine query cost.

## 2. Reading States and Limits Correctly

### Active, Idle, and Total Contexts

- **Active:** a context currently borrowed by an operation and not yet returned via `close()`. It may be executing an LDAP command or held by code waiting on other processing.
- **Idle:** a context returned to the pool and not yet borrowed again. An idle context may still hold a physical connection and bind state on the server.
- **Created / total:** the number of contexts currently managed by the pool, usually including active and idle. Do not equate Java object count with TCP socket count: how connections are created and how the JNDI provider behaves may differ.
- **Waiters:** the number of requests waiting to borrow a context when no idle context is free and the creation limit has been reached.

With `PoolingContextSource` using Commons Pool 1, the pool can partition into **groups (keys)** for `getReadOnlyContext()` and `getReadWriteContext()`. Some parameters apply per group, while others cap the total. When measuring context counts, clarify whether the number is for **one group, the entire pool, one application instance, or all replicas**.

| Parameter in the `PoolingContextSource` family | How to interpret when tuning | Common misconception |
|---|---|---|
| `maxActive` | Limit of borrowed contexts per group | Treating it as the absolute total connections for the entire cluster |
| `maxTotal` | Active limit across groups in the pool, if supported by the API/version | Ignoring that separate read/write groups exist |
| `maxIdle` | Limit of idle contexts retained per group | Thinking setting 10 means the pool always pre-creates 10 contexts |
| `minIdle` | Desired/minimum idle level per pool maintenance policy | Thinking startup guarantees enough connections are already open |
| `maxWait` | Maximum time to wait for a resource when the policy is to block | Confusing it with LDAP search timeout or TCP connect timeout |
| Exhaustion policy | Wait (`BLOCK`), fail (`FAIL`), or grow past a limit (`GROW`) depending on the API | Using unbounded growth to mask a context leak issue |

There is no rule that "more connections always means faster": once there are enough contexts for concurrent work, a larger pool may only increase open sockets, memory overhead, connection checks, and session pressure on the server.

### An Illustrative Timeline

```text
09:00:00  Pool initially has no contexts
09:00:01  Request A borrows: creates context #1 → active=1, idle=0
09:00:02  Request B borrows: creates context #2 → active=2, idle=0
09:00:03  A finishes, close() → active=1, idle=1
09:00:04  Request C borrows context #1 → active=2, idle=0
09:00:05  B and C close() → active=0, idle=2
09:05:05  Evictor may discard idle contexts according to policy
```

The numbers only illustrate state transitions. Whether two calls share a real connection or when a connection is established depends on the provider and context source configuration.

## 3. Sizing the Pool by Load and Context Hold Time

A sensible starting point is measuring the **LDAP operation rate** and **how long an operation holds a context**. You can estimate the average number of active contexts using Little's Law:

\[
L \approx \lambda \times W
\]

Where:

- \(L\): **average** number of active contexts;
- \(\lambda\): number of LDAP operations started/completed per second in steady state;
- \(W\): average context hold time in seconds, including the LDAP search/modify and processing time while the context remains borrowed.

**Hypothetical example:** an application receives 160 LDAP operations/second, each holding a context for an average of 50 ms:

\[
L \approx 160 \times 0.050 = 8
\]

Eight contexts is the **average busy level**, not a `maxActive` value guaranteed to meet p95/p99. When requests arrive in bursts or the server slows unexpectedly, the number of contexts needed concurrently can be noticeably higher.

Example measurement and tuning steps:

1. Measure p50/p95/p99 **context hold time** and concurrent operations under both normal and peak load.
2. Test a limit higher than the average active level, such as 12 or 16 for one group in the illustrative scenario; this is an **experimental hypothesis**, not a fixed recommendation.
3. Measure **pool wait time**, timeout rate, active/idle context counts, and LDAP latency; increase the limit only when the pool is truly the bottleneck.
4. Check the server side: open connection count, CPU, bind limits, search processing rate, and error rate. If the server is already overloaded, enlarging the pool can make things worse.
5. Repeat measurements when scaling out application replicas, during deployments, or under sudden traffic spikes.

### Accounting for Multiple Replicas and Multiple Context Groups

Suppose an application runs 6 replicas, each allowing up to 16 contexts. The theoretical maximum could be **96 contexts** for those pools alone, before counting other LDAP connections from the application, admin tools, or health checks. If the server limit is lower or multiple applications share the directory, allocate the connection budget across the **entire system**, not just a single instance.

If the pool separates read/write groups, understand the scope of `maxActive` and `maxTotal` in the version in use. A limit of 16 on the read group and 16 on the write group does not mean the combined total is always 16. Likewise, a single business request sometimes executes multiple sequential LDAP queries: only count the contexts **actually held simultaneously**, rather than blindly multiplying by the number of queries per request.

## 4. When the Pool Is Exhausted: Wait Time Matters as Much as Size

A pool is exhausted when no idle context remains and the creation limit has been reached. With a blocking policy, requests enter a queue until a context is returned or `maxWait` expires.

```text
Pool with max 3 active contexts:

Request A ── borrow #1 ─── use ─── return
Request B ── borrow #2 ─────── use ─── return
Request C ── borrow #3 ─── use ──── return
Request D ── [wait for context] ── borrow ─── return
Request E ── [wait past maxWait] ── error
```

Waiting becomes part of **application latency**, even if the LDAP query after borrowing takes only a few milliseconds. Choosing a reasonable `maxWait` prevents requests from hanging indefinitely when a context leak occurs or the LDAP server stalls. However, pool wait time does not replace timeouts for TCP connect, LDAP response reads, or outer HTTP request timeouts.

Some APIs allow a grow mode (`GROW`) when exhausted, but this can bypass per-group caps and increase connections unexpectedly. For applications that must protect the LDAP server, prefer deliberate limits, saturation monitoring, and explicit failures.

## 5. Idle Contexts: Benefits and Costs of Keeping Spare Connections

An idle context is a resource **ready to be borrowed again**, not an in-flight request. Keeping a reasonable number of idle contexts reduces repeated TCP/TLS handshakes and binds when traffic resumes after a brief lull.

Conversely, too many idle contexts cause:

- Consumption of sockets, memory, and bind sessions on both client and server.
- More connections to manage when scaling out across multiple replicas.
- More contexts exposed to being dropped by firewalls, proxies, load balancers, or the LDAP server while idle.
- Periodic validation overhead if idle validation is enabled.

Two groups of parameters usually work together:

| Group | Role | Note |
|---|---|---|
| `maxIdle` / `minIdle` | Caps or maintains the idle context count | `minIdle` is a pool policy target; it does not mean the pool always pre-creates that many immediately |
| `timeBetweenEvictionRunsMillis` | Interval for running the idle context eviction scan | If not running, `testWhileIdle` and time-based eviction policies may not execute |
| `minEvictableIdleTimeMillis` | Idle duration threshold before a context is eligible for eviction | Must account for network idle timeouts and real traffic patterns |
| `testWhileIdle` | Validates idle contexts when the eviction runner executes | Uses extra connections and small queries for validation |

**Operational example:** an application handles a few dozen queries per minute, with two high-traffic peaks per day. Keeping hundreds of idle contexts overnight may not pay off on the first morning request relative to long-lived resource usage and staleness risk. You can retain a small baseline of ready contexts and allow the pool to expand up to peak capacity when needed.

When tuning eviction times, avoid assuming "every 5 minutes on the dot the pool will close all idle contexts." Behavior depends on idle age eligibility, `minIdle`, the number of contexts inspected per eviction run, and the pooling library version. A context that has been idle for 5 minutes is also not guaranteed to still have a live server connection; network gear may have dropped it sooner.

### Infrastructure Idle Timeouts

For example, consider a path consisting of:

```text
Spring App → load balancer / firewall → LDAP server
          idle cutoff: 120 seconds
          pool policy: keep idle contexts for 10 minutes
```

In this illustrative scenario, a context can remain in the pool after 120 seconds even though the underlying socket was severed. If that context is borrowed without validation, the LDAP command may fail with an I/O error. Setting eviction time below an infrastructure threshold helps reduce this scenario, though it does not replace validation and error handling. Actual cutoffs must be verified through network configuration or testing.

## 6. Validation: Checking Contexts Before and During Reuse

**Validation** tests whether a context is still usable before returning it to serve a request. An appropriate `DirContextValidator` typically performs a lightweight LDAP command. For instance, `DefaultDirContextValidator` in Spring LDAP can run a narrow-scope search with filter `(objectClass=*)` and a result limit to verify connectivity and read access at an appropriate base.

A context that passes the check still **does not guarantee** every business query will succeed: a DN might not exist, a filter might be wrong, schema and write permissions may differ, or the server could drop the connection right after validation.

| Mode | Verification timing | Advantage | Cost / limitation |
|---|---|---|---|
| `testOnBorrow` | Before the pool hands a context to a request | Reduces the risk of handing out a dead context | Each borrow may add an LDAP round-trip |
| `testOnReturn` | When returning a context to the pool | Drops broken contexts early on the return path | Increases return duration and check load |
| `testWhileIdle` | When the eviction runner inspects idle contexts | Avoids validation cost on new requests, detects background failures | May inspect many idle connections; requires enabling the runner |
| No proactive checks | When the first business operation uses the context | Low borrow overhead | The first request may encounter a stale socket error |

**Do not enable all modes out of habit.** If validation takes 5 ms while the LDAP lookup itself takes 2 ms, `testOnBorrow` can noticeably increase hot-path latency, even though it reduces stale-context errors. Compare with measurements and choose a balance between latency, reliability, and LDAP server load.

### Choosing a Check Aligned with Access Permissions

A validator should use:

1. A stable DN that the service account actually has permission to read.
2. A small search base, filter, and scope—ideally checking a known single entry.
3. Public or readable attributes; avoid querying sensitive data, many entries, or unindexed filters.
4. Appropriate time and size limits so a single validation check does not hold a context too long when the server is slow.

If the default validator targets a location the bind DN is not permitted to read, the pool can destroy **healthy, working** contexts due to failed validation. Distinguish **authentication/authorization failure** of the check from genuine transport errors. Never configure a validator to perform a write operation just to evaluate a read context.

## 7. Example Spring LDAP Configuration with Limits, Idle Settings, and Validation

The example illustrates Spring LDAP's `org.springframework.ldap.pool.factory.PoolingContextSource` API based on **Commons Pool 1**. The `org.springframework.ldap.pool2.factory.PooledContextSource` API using **Commons Pool 2** has different names and configuration methods. Before applying code, verify the Spring LDAP version and pooling module present in your project's dependencies; some older releases use different constructors or setters.

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool.factory.PoolingContextSource;
import org.springframework.ldap.pool.validation.DefaultDirContextValidator;

@Configuration
public class DirectoryPoolConfig {
    @Bean("ldapRawContextSource")
    LdapContextSource ldapRawContextSource(Environment env) {
        LdapContextSource raw = new LdapContextSource();
        raw.setUrl(env.getRequiredProperty("app.ldap.url"));
        raw.setBase(env.getRequiredProperty("app.ldap.base"));
        raw.setUserDn(env.getRequiredProperty("app.ldap.bind-dn"));
        raw.setPassword(env.getRequiredProperty("app.ldap.bind-password"));
        raw.setPooled(false); // Do not layer JNDI native pooling on top.
        return raw;
    }

    @Bean
    PoolingContextSource poolingContextSource(
            @Qualifier("ldapRawContextSource") LdapContextSource raw) {
        PoolingContextSource pool = new PoolingContextSource(raw);

        // The values below are only initial assumptions for load testing.
        pool.setMaxActive(12);
        pool.setMaxTotal(20);
        pool.setMaxIdle(6);
        pool.setMinIdle(1);
        pool.setMaxWait(1500L);

        pool.setDirContextValidator(new DefaultDirContextValidator());
        pool.setTestOnBorrow(true);
        pool.setTestOnReturn(false);
        pool.setTestWhileIdle(true);
        pool.setTimeBetweenEvictionRunsMillis(60_000L);
        pool.setMinEvictableIdleTimeMillis(180_000L);
        return pool;
    }

    @Bean
    LdapTemplate ldapTemplate(PoolingContextSource pool) {
        return new LdapTemplate(pool);
    }
}
```

Example input configuration:

```properties
app.ldap.url=ldaps://ldap.example.org:636
app.ldap.base=dc=example,dc=org
app.ldap.bind-dn=cn=app-reader,ou=services,dc=example,dc=org
# Retrieve app.ldap.bind-password from a secret manager or environment variable.
```

In the example, `maxActive=12` applies per pool group; `maxTotal=20` caps total active contexts if supported by the API in use. `minIdle=1` is a target for maintaining idle contexts, not a guarantee that one connection is pre-established at startup. `maxWait=1500` is the borrow wait timeout, **not** the LDAP search timeout. All numbers must be measured and calibrated against load, replica count, and server limits.

Use only a **fixed service account** in this pool. When authenticating individual users by binding with dynamic principal/password credentials, do not group contexts of different identities into the same pool group; use a separate authentication flow. With `ldaps://`, configure the trust store and verify server certificates. With StartTLS, confirm whether the connection/TLS session lifecycle is compatible with the reuse mechanism in use. Never weaken security settings just to make pooling work.

If the application declares `PoolingContextSource` as a Spring bean, closing the `ApplicationContext` triggers bean/pool destruction where supported. When rotating the service password, plan to recreate the pool so old authenticated sessions are not retained too long.

## 8. Observability: Look at Signals Instead of Guessing Parameters

A useful monitoring dashboard must separate **actual LDAP latency** from **context borrow wait latency**. Otherwise, delays caused by pool exhaustion are easily misattributed to filters or the network.

| Metric | Why it is needed | Interpretation hint |
|---|---|---|
| `numActive` per group and whole pool | Shows concurrent usage | Constantly hitting the ceiling while requests wait: insufficient capacity or contexts held too long |
| `numIdle` | Shows ready connection count | Being 0 during peak hours is not necessarily bad if there is no queue |
| Context borrow wait time | Directly measures saturation | Rising p95/p99 indicates contention in the pool |
| Borrow failure count | Identifies operational limits | Investigate context leaks, timeouts, and connection creation errors |
| Contexts created/destroyed / failed validations | Detects churn and stale contexts | High rate suggests infrastructure timeouts or a misconfigured validator |
| p50/p95/p99 of LDAP operations | Measures application experience | Separate pool wait time from LDAP response time |
| LDAP connections and binds on the server | Shows cost on the directory service side | Too many sockets across replicas can strain the server |

The API exposing active/idle metrics depends on the pool family and version; do not assume specific metric names are exported out of the box via Actuator/Micrometer. If metrics are unavailable, instrument business execution time and borrow time through an appropriate wrapper, combined with server logs and socket statistics. Never log passwords or sensitive entry contents.

### Common Symptoms

**Active keeps climbing, idle near 0:** likely missing `close()` when manually borrowing contexts or leaving `NamingEnumeration` results unclosed. Fix lifecycle handling before increasing `maxActive`.

**Many contexts recreated after idle periods:** check firewall/load balancer/server idle limits, eviction interval, and validation. When connections need replacement, the pool is doing its job; an excessively high recreation rate is what needs tuning.

**Validation fails continuously, yet business searches sometimes succeed:** check the validator's DN/filter/scope, bind DN permissions, and exception classification.

**p95 increases after enabling `testOnBorrow`:** measure the cost of the validation check, and try tuning idle checks and idle thresholds. Do not disable validation based solely on p50; also measure error rates from stale contexts.

**Pool scales to its limit, LDAP server overloaded:** reduce concurrency, optimize queries (filters, indexes, size limits, pagination), and consider caller-side rate limiting and cluster-wide connection budgets.

## 9. Error Handling and Resource Safety

`LdapTemplate` handles context management for most common operations. If you need to use `DirContext` directly, return it in `finally` even when an exception occurs:

```java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public class DirectoryHealthProbe {
    private final ContextSource source;

    public DirectoryHealthProbe(ContextSource source) {
        this.source = source;
    }

    public boolean canReadBase() throws NamingException {
        DirContext context = source.getReadOnlyContext();
        try {
            context.getAttributes("", new String[]{"objectClass"});
            return true;
        } finally {
            context.close(); // Return the context to the pool.
        }
    }
}
```

This is an illustrative probe; a real directory might not allow reading `objectClass` at the base DN, and every health check also consumes resources. Do not use this snippet to replace a validator designed for the pool. `DirContext` does not inherently implement `AutoCloseable`, so using `try/finally` is the explicit approach.

When the server restarts, the pool may need to destroy stale contexts and create new ones. When a write operation times out, do not automatically resend `add`, `modify`, or `delete` without assessing whether the server already applied the operation; check state or design operations to be safely retryable. When service account credentials change, do not rely on the pool to refresh all bind sessions on its own; follow a proper pool replacement/bean reinitialization procedure.

## 10. Exercises for Measuring and Tuning the Pool

Set up a test LDAP server with an `ou=people,dc=example,dc=org` branch, a read-only service account, and test entries containing `uid` and `cn`. Run queries via `LdapTemplate` with a safely constructed filter, for example:

```java
LdapQuery q = LdapQueryBuilder.query()
        .base("ou=people")
        .where("uid").is(userId);
```

Run three comparison rounds under the same data, server, and TLS conditions:

1. **Sizing test:** run steady load then burst load with small, medium, and large `maxActive`; record success rate, p95 pool wait, p95 total duration, active/idle counts, and server connections.
2. **Idle test:** keep `maxIdle` low and high during low-query periods; record existing connection counts and the latency of the first request after idle time.
3. **Validation test:** simulate dropped idle connections or restart the test server; compare `testOnBorrow` off/on and `testWhileIdle` with/without the runner; record first-request error rate, recovery time, and validation overhead.

Calculate \(L=\lambda W\) yourself using your measured numbers and compare against peak active count. Increase the pool only when you know contexts are scarce and the server still has capacity. In connection-failure tests, avoid using production LDAP systems and never put real credentials in logs.

### Self-Check Questions

1. Why does `maxIdle=10` not mean the pool always has exactly 10 waiting contexts?
2. Why should you observe `maxActive` alongside borrow wait time instead of looking only at p95 LDAP search latency?
3. With 100 operations/second and each holding a context for 40 ms, approximately how many active contexts are needed on average? Why is extra headroom needed for bursts?
4. If a firewall closes sockets after an idle period, how do `testOnBorrow` and `testWhileIdle` reduce risk differently?
5. Why can a validator using an unreadable DN cause the pool to discard healthy, working contexts?
6. When an application scales from 2 to 8 replicas, what must be revisited in the LDAP server connection budget?

**Conclusion:** good pool configuration is a measured balance between **active context capacity**, **idle context overhead**, and **validation reliability**. Start from operation rate, context hold time, replica count, LDAP server limits, and network idle timeouts; then adjust each parameter based on p95/p99, wait queues, error rates, and actual connection counts.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring LDAP API Documentation](https://docs.spring.io/spring-ldap/docs/current/api/)
- [Apache Commons Pool — Concepts and configuration](https://commons.apache.org/proper/commons-pool/)
