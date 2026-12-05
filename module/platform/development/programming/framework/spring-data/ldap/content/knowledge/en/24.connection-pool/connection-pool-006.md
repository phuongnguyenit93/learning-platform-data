# Validating Connections on Borrow, on Return, or While Idle

In **SPRING_DATA_LDAP**, Java applications use Spring Data LDAP repositories or `LdapTemplate` to access an LDAP directory, mapping entries by DN (*Distinguished Name*), `objectClass`, and attributes into Java objects. Every search, lookup, or entry modification requires a `DirContext` issued by a `ContextSource`. If a new connection had to be opened and authenticated for every operation, TCP/TLS overhead, LDAP Bind, and resource allocation could become a bottleneck. Applications therefore often use a **pool** to reuse contexts.

However, a context sitting in a pool does not stay healthy forever. While it is idle, a firewall may close the socket, the LDAP server may restart, the TLS session may drop, or the bind account's state may change. Borrowing a dead context causes the first operation to fail; validating too aggressively costs **extra LDAP requests, latency, and server load**.

Spring LDAP provides three useful validation modes when using an Apache Commons Pool 2-backed pool: **`testOnBorrow`**, **`testOnReturn`**, and **`testWhileIdle`**. This lesson clarifies when each mode runs, how `DefaultDirContextValidator` works, how to configure `PooledContextSource`, validation limitations, monitoring overhead, and testing LDAP server disconnection scenarios.

## 1. Why can an already created context break?

Suppose a service needs to look up:

```text
uid=lan,ou=people,dc=example,dc=org
```

The application calls `LdapTemplate.lookup(...)`, receives a `DirContext` from the pool, executes the operation, and returns the context to the pool. During an idle period with no requests:

```text
12:00:00  LDAP Bind succeeds, context A becomes idle.
12:05:00  Firewall closes the idle TCP connection.
12:06:00  User request arrives; pool still holds context A.
12:06:01  Without validation, lookup using A may throw CommunicationException.
```

Common causes:

| Scenario | What happens | How can validation help? |
|---|---|---|
| LDAP server restart | Old session/socket becomes invalid | Evicts unresponsive contexts |
| Firewall/NAT idle timeout | Idle connection is dropped | Detects during check or operation |
| Server failover | New address accepts connections while old context still points to old node | Destroys old context and creates a new one against the configured endpoint |
| Flaky network connection | Search or Bind times out | Classifies error, invalidates broken context |
| TLS session closed | Next reuse may hit communication failure | Detects unusable context; creates a new TLS connection |
| LDAP server overloaded | Even probes are slow or time out | Surfaces error, though it cannot fix server overload |
| ACL/bind identity changed | Context may no longer hold prior permissions | Probe may succeed while business operations are still denied |

A `DirContext` is a JNDI object representing an LDAP session context. Idle context count is **not** proof that every underlying socket is still alive. Conversely, a passing validation only shows the context responded **at the moment of the check**; the connection can still break immediately afterward.

## 2. Lifecycle of a pooled DirContext

With `PooledContextSource`, a basic usage flow:

```text
                     POOL
                 +------------+
                 | IDLE       | <--- context returned
                 +------------+
                       |
             request borrows context
                       |
                testOnBorrow?
                  /         \
                 yes         no
                 |            |
          validate via        |
          LDAP search         |
           /       \          |
         PASS      FAIL       |
          |         |         |
          |   evict context   |
          |   try new context |
          +---------+---------+
                    |
                    v
           ACTIVE / borrowed
                    |
             LdapTemplate uses
                    |
                 close()
                    |
               testOnReturn?
                 /       \
               yes        no
               |          |
         validate         |
           /   \          |
         PASS  FAIL       |
           |     |        |
           |  destroy     |
           +-----+--------+
                 |
                 v
                IDLE
                 |
           idle evictor runs?
                 |
           testWhileIdle?
                 |
         validation/eviction
```

In practice, Commons Pool 2 also includes creation, invalidation, per-key limits, and borrow waiting states. The diagram above highlights **the three distinct validation checkpoints**, not every internal library state.

**Critically important:** for a context managed by `PooledContextSource`, calling `close()` on the wrapper usually means **returning the object to the pool**, not necessarily closing the TCP socket immediately. If using JNDI directly and omitting `close()`, the context remains marked active, exhausting the pool even when no requests are running.

## 3. Comparing testOnBorrow, testOnReturn, and testWhileIdle

| Mode | When does it check? | Purpose | Cost/trade-off |
|---|---|---|---|
| **`testOnBorrow`** | Before handing the context to the caller | Reduces chance of a request receiving a dead context | Can add a round-trip to borrow latency |
| **`testOnReturn`** | When the caller calls `close()`/returns the context | Avoids keeping broken contexts in the idle pool | Increases return time, adds a probe after operations |
| **`testWhileIdle`** | When the background idle evictor picks an idle context | Gradually cleans up broken contexts between requests | Periodic probes, adds background traffic; does not guarantee instant full sweep |
| `testOnCreate` | Right after the pool creates a new object | Checks whether the newly created context works | Adds validation to creation cost; does not replace the three modes above |

In Spring LDAP Commons Pool 2, these flags belong to **`org.springframework.ldap.pool2.factory.PoolConfig`**. Most validation flags default to **`false`**; do not assume creating a `PooledContextSource` enables all three automatically.

### 3.1. testOnBorrow

```text
Borrow context
   |
   +-- Idle available -> validate -> PASS -> hand to request
   |                    |
   |                    +-> FAIL -> evict; try another object/create new
   |
   +-- None idle -> may create new, subject to pool limits
```

The advantage is detecting broken contexts closest to actual use. The drawback is that a validation LDAP query runs directly on the request path; if the directory is slow, **acquire latency** increases and can lengthen wait times for other requests.

Do not label timings around `getReadOnlyContext()` as pure "queue wait time": they may include **pool waiting, validation, and new connection setup**. `testOnBorrow` also cannot guarantee the subsequent `search` will not fail if the connection drops right after the probe.

### 3.2. testOnReturn

```text
Request finished
    |
    v
context.close()
    |
    v
Validate?
   |                   |
  PASS                FAIL
   |                   |
Return idle      Evict context
```

Checking on return helps prevent the pool from storing unusable objects. However, it **does not protect the request that just finished**, and if the pool already invalidated the context due to a serious `CommunicationException`, an extra probe on return can be redundant.

When an LDAP operation succeeds and the caller invokes `close()`, validation on return can add latency to the request path if the request waits for the context to be returned before completing. Therefore, do not enable `testOnReturn=true` assuming "more checks are always better."

### 3.3. testWhileIdle

Idle validation requires **two conditions**:

1. `testWhileIdle=true`.
2. **The idle object evictor actually runs periodically** via `timeBetweenEvictionRunsMillis` or the corresponding Commons Pool 2 API.

If you only enable `testWhileIdle` while leaving the evictor interval disabled, **no periodic scans occur** just because the flag is true.

```text
Pool idle: [A] [B] [C] [D] [E]
                      |
       Evictor runs every 60 seconds
                      |
             Selects a subset of contexts
                      |
          Validate + check idle age
            /                   \
          valid             failed/expired
            |                       |
          retain              destroy context
```

The evictor checks **only idle contexts**. It never forcibly checks or destroys a context held long-term by an active request. How many elements are examined per cycle is determined by `numTestsPerEvictionRun` and related settings.

**Do not equate idle validation with TCP keepalive.** Periodic LDAP searches generate traffic on some idle connections, yet the evictor's goal is **verifying/cleaning the pool**, not guaranteeing the network will never drop sockets. Probing too frequently can raise directory load and mask underlying issues.

## 4. What does DefaultDirContextValidator check?

Spring LDAP provides `org.springframework.ldap.pool2.validation.DefaultDirContextValidator`, an implementation of `DirContextValidator`. This is critical: **enabling test flags is not enough**—you must supply a validator to `PooledContextSource`.

By default, the validator executes a lightweight LDAP search:

```text
Search base             = "" (empty name relative to context)
Search filter           = objectclass=*
Search scope            = OBJECT_SCOPE
Count limit             = 1
Returning attributes    = objectclass
Search time limit       = 500 ms
```

If the query receives a valid result, validation returns `true`; if there are no results or an exception occurs, it returns `false`. These parameters can be customized via `setBase(String)`, `setFilter(String)`, and `setSearchControls(SearchControls)`. See the official Javadoc in the references.

### 4.1. Example of customizing the validation query

If `ContextSource.base=dc=example,dc=org`, then search base `""` usually targets **the base entry itself** within that context. In directories where ACLs deny reading the `objectClass` attribute of the base entry, default validation can **fail falsely** even when business queries under `ou=people` are permitted.

Example of adjusting the validation target:

```java
import javax.naming.directory.SearchControls;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

DefaultDirContextValidator validator = new DefaultDirContextValidator();
validator.setBase("ou=health");  // Existing, readable entry under ContextSource.base.
validator.setFilter("(objectClass=*)");

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.OBJECT_SCOPE);
controls.setCountLimit(1);
controls.setReturningAttributes(new String[] {"objectClass"});
controls.setTimeLimit(500);
validator.setSearchControls(controls);
```

**Prerequisite:** `ou=health,dc=example,dc=org` must actually exist and be readable by **every pool context identity that needs validation**. Do not create a dedicated subtree solely for probes in production if directory policy forbids it; you can pick an existing metadata entry already granted read access.

If LDAP ACLs block the search on the validation path, this easily happens:

```text
Lookup uid=lan under ou=people -> may succeed
Validation at ou=health        -> no permission -> FAIL
Pool destroys valid context    -> recreates -> FAILS again
```

The result is **connection churn** caused by validator misconfiguration rather than an actual LDAP server outage. Always test the validation query using the exact read-only/read-write bind identities.

### 4.2. What validation does NOT prove

- A passing search **does not confirm** the caller can modify entries; the default validator **never attempts writes** to the directory.
- A passing search **does not guarantee** the connection stays alive after the probe.
- A passing search **does not prove** the right tenant, role, or full set of business ACLs.
- If the server uses referrals, aliases, or special schemas, the validation filter/base must be compatible; do not blindly treat `PartialResultException` as "server down."
- Validation does not replace **TLS certificate/hostname verification**, bind authentication, authorization, schema checks, or query timeouts.
- Validation cannot repair a connection already dropped by a firewall; it helps the pool **detect and replace** the context depending on check timing.

`DirContextValidator.validateDirContext(DirContextType, DirContext)` receives the context type (read-only/read-write) and the actual object. A custom validator can use that type to select an appropriate check, while avoiding queries with side effects or broad privilege requirements.

## 5. Native JNDI pooling vs. Spring LDAP Pool2

Not every application calling `ContextSource` uses Spring pooling:

| Type | Mechanism | Do the validation options in this lesson apply? |
|---|---|---|
| No pool | Creates contexts per request/provider lifecycle | No object pool exists for these three flags |
| **Native JNDI LDAP pooling** | `LdapContextSource.setPooled(true)` and JDK LDAP provider settings | **No** direct equivalent to Spring's `PoolConfig.testOnBorrow`/`testOnReturn`/`testWhileIdle` |
| **Spring LDAP Pool2** | `org.springframework.ldap.pool2.factory.PooledContextSource` + Commons Pool 2 | **Yes**, configure `PoolConfig` and `DirContextValidator` |
| Legacy Spring LDAP pool | `org.springframework.ldap.pool.factory.PoolingContextSource` | Uses **different** setter names/pool types; do not copy Pool2 API verbatim |

Pool2 lets you tune active/idle limits, validation, and the evictor. In this lesson, use only **`PooledContextSource` from `pool2`**; avoid confusing it with `PoolingContextSource` in the `pool.factory` package.

**Do not enable both native JNDI pooling and Spring Pool2 unknowingly.** Layering two pools lets a Spring context wrap provider-managed connections underneath, making active/idle metrics and lifecycle behavior hard to interpret. In the example below, `LdapContextSource.setPooled(false)`.

## 6. Configuring Spring Boot / Spring LDAP Pool2 with validation

Example Java 17+ application using Spring LDAP, Apache Commons Pool 2, and an LDAP service account with read permission on `dc=example,dc=org`.

**`LdapPoolConfiguration.java`**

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
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration
public class LdapPoolConfiguration {

    @Bean("rawLdapContextSource")
    LdapContextSource rawLdapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setPooled(false); // Do not also enable native JNDI pooling.

        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout", "2000",
                "com.sun.jndi.ldap.read.timeout", "4000"));
        return source;
    }

    @Bean("ldapPool")
    PooledContextSource ldapPool(
            @Qualifier("rawLdapContextSource")
            LdapContextSource rawSource) {

        PoolConfig settings = new PoolConfig();

        // Limits are illustrative values: tune for real load.
        settings.setMaxTotal(16);
        settings.setMaxTotalPerKey(8);
        settings.setMaxIdlePerKey(6);
        settings.setMinIdlePerKey(0);
        settings.setBlockWhenExhausted(true);
        settings.setMaxWaitMillis(700);

        settings.setTestOnBorrow(true);
        settings.setTestOnReturn(false);
        settings.setTestWhileIdle(true);
        settings.setTestOnCreate(false);

        // Enable idle evictor to run and check a subset of objects each cycle.
        settings.setTimeBetweenEvictionRunsMillis(60_000);
        settings.setNumTestsPerEvictionRun(3);
        settings.setMinEvictableIdleTimeMillis(10 * 60_000L);
        settings.setJmxEnabled(true);
        settings.setJmxNamePrefix("ldapDirectory");

        DefaultDirContextValidator validator =
                new DefaultDirContextValidator();
        // Default validator: OBJECT_SCOPE, filter objectclass=*,
        // returns objectClass, countLimit=1, timeLimit=500 ms.

        PooledContextSource pooled = new PooledContextSource(settings);
        pooled.setContextSource(rawSource);
        pooled.setDirContextValidator(validator); // REQUIRED when tests are enabled.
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
  ldap:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    bind-dn: cn=reader,ou=service,dc=example,dc=org
    bind-password: ${LDAP_BIND_PASSWORD}
```

The paths, hostname, and all limits above are **hypothetical for learning**, not general production recommendations. Protect the bind password via a secret manager or environment variables and verify LDAPS certificates and hostnames. JVM certificate trust configuration is independent of pool validation options.

Property explanations:

| Setting | Function |
|---|---|
| `maxTotal=16` | Caps total contexts in the pool |
| `maxTotalPerKey=8` | Caps contexts per key type, such as read-only/read-write |
| `maxIdlePerKey=6` | Prevents retaining too many idle objects per key |
| `maxWaitMillis=700` | Caps time waiting to borrow a context when the pool is exhausted |
| `testOnBorrow=true` | Validates the context before handing it to a request |
| `testOnReturn=false` | Avoids re-querying solely because a context was just returned |
| `testWhileIdle=true` | Allows the evictor to validate idle contexts |
| `timeBetweenEvictionRunsMillis=60_000` | Gives the evictor a chance to run every 60 seconds |
| `numTestsPerEvictionRun=3` | Limits how many objects are examined per run |
| `setDirContextValidator(...)` | Supplies the actual check implementation for the test flags |

**Bean wiring note:** both `rawLdapContextSource` and `ldapPool` implement `ContextSource`. If repositories or another `LdapTemplate` are auto-configured by Spring Boot, verify **they inject the pool bean** rather than bypassing it straight to the raw source. In multi-directory systems, use explicit qualifiers and repository configurations per target.

When Spring manages the `PooledContextSource` bean, bean teardown invokes `destroy()` at shutdown. If creating a pool manually outside the container, close/destroy it properly when the application stops so connections and idle-evictor threads do not linger.

## 7. Choosing validation modes by SLO and workload

There is no single "enable all three" configuration that is always right. You can start from the following strategies and test:

| Workload | Settings to consider | Reason |
|---|---|---|
| Stable LDAP server, frequent requests | `testOnBorrow=true`, `testOnReturn=false` | Reduces handing dead contexts to requests without probing on return |
| Firewall frequently drops idle connections | `testOnBorrow=true` + `testWhileIdle=true` | Proactively cleans up broken contexts while idle |
| Tight latency budget | Consider idle validation and monitor acquire p95 before enabling borrow checks on every request | Probing on the request path can increase latency |
| Very high workload, low server request quota | Limit probe frequency via eviction interval and correlate with real errors | Avoids generating extra LDAP QPS just for checks |
| Suspected faulty contexts not being invalidated | Review exception policy, test controlled `testOnReturn` | Return validation should not replace exception-based invalidation |
| Server restarts/failovers happen frequently | Borrow validation + `CommunicationException` detection + conditional retry | Detects stale connections and recreates, though not guaranteeing every request succeeds |

Illustrative **theoretical cost** estimate:

```text
Application: 150 LDAP read requests per second.
Each request borrows 1 context.
testOnBorrow=true -> can generate up to ~150 validation searches/sec
                     on top of 150 business searches/sec.
```

This is a simplified model, not a measurement from a specific Spring LDAP deployment: context reuse, new creations, validation flags, and pool behavior all influence actual probe counts. Under very high traffic, probing on every borrow can significantly affect the LDAP server. Periodic `testWhileIdle` has a different overhead profile: it depends on the number of idle objects checked per cycle rather than scaling linearly with QPS.

Avoid optimizing solely for speed by disabling validation without measuring stale-context failures. Decisions should weigh **latency, error rate, and server load together**.

## 8. Do not confuse different kinds of timeouts

Inside a single `repository.findByUid(...)` call, wait errors can happen at different layers:

```text
Service request
     |
     +-- Borrow context from pool
     |       maxWaitMillis
     |       testOnBorrow (LDAP search validation)
     |
     +-- If a new context is needed
     |       TCP connect timeout
     |       TLS handshake + Bind
     |
     +-- LDAP search/lookup
     |       JNDI read timeout
     |       LDAP SearchControls time limit
     |
     +-- Mapping + result processing
```

| Timeout | What does it control? | What does it NOT control? |
|---|---|---|
| `PoolConfig.setMaxWaitMillis(700)` | Waiting to borrow a context when the pool is full | Does not bound the entire LDAP search |
| `com.sun.jndi.ldap.connect.timeout` | Connecting to a new LDAP endpoint | Does not ensure idle contexts are still valid |
| `com.sun.jndi.ldap.read.timeout` | Waiting for an LDAP response per the JNDI provider | Does not replace server search size limits |
| `SearchControls.setTimeLimit(500)` in validator | Validation search time limit per SearchControls/provider | Not an absolute end-to-end deadline |
| HTTP/job deadline | Entire application request | Does not automatically cancel in-flight LDAP tasks without proper cancellation |

A validator `timeLimit=500ms` does not guarantee the *entire* `getReadOnlyContext()` call completes under 500 ms: pool waiting, new connection setup, TLS/Bind, and other steps may add time. If an exception is a network `CommunicationException`, inspect connection/read timeouts and server logs rather than just raising `maxWaitMillis`.

## 9. Which errors does the pool handle automatically?

Beyond the three test flags, Spring LDAP `PooledContextSource` supports **eager invalidation** for exceptions considered **non-transient**. The documentation cites `javax.naming.CommunicationException` as a prime example; when encountered on a context, the pool can automatically discard that object instead of needing an extra `testOnReturn`.

```text
Pooled context ACTIVE
     |
     +-- LDAP operation -> SUCCESS -> close() -> pool
     |
     +-- LDAP operation -> CommunicationException
                              |
                              v
                     Invalidate context
                              |
                              v
                     Create new context later
```

Distinguish clearly:

- **`CommunicationException`:** signals a connection/transport problem; typically requires evicting the context.
- **`AuthenticationException`:** invalid or expired credentials; recreating with the same credentials will likely keep failing. Check identity, secret rotation, and server auth policy.
- **`NoPermissionException`:** ACL denial; cannot be solved by evicting and retrying indefinitely.
- **`NameNotFoundException`:** DN does not exist; not evidence of a dead connection.
- **`SizeLimitExceededException`/`TimeLimitExceededException`:** query exceeded limits; examine filter/scope/indexes rather than blaming a "broken pool."

Never unconditionally add every `NamingException` to the non-transient list. Invalidating contexts on business errors causes **constant connection churn** without fixing the underlying issue.

With `PooledContextSource`, `setNonTransientExceptions(...)` lets you configure the exception set; only adjust it after verifying provider behavior and testing.

## 10. Observing validation without exposing sensitive data

Important gauges on `PooledContextSource`:

| API | Meaning |
|---|---|
| `getNumActive()` | Currently borrowed contexts |
| `getNumIdle()` | Idle contexts in the pool |
| `getNumWaiters()` | Threads waiting to borrow |
| `getNumActiveRead()` / `getNumActiveWrite()` | Borrowed contexts split by read/write |
| `getNumIdleRead()` / `getNumIdleWrite()` | Idle contexts split by read/write |

Micrometer can expose these via custom gauges:

**`LdapPoolMetrics.java`**

```java
package com.example.ldap;

import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.binder.MeterBinder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.pool2.factory.PooledContextSource;

@Configuration
public class LdapPoolMetrics {

    @Bean
    MeterBinder ldapPoolMeterBinder(
            @Qualifier("ldapPool") PooledContextSource pool) {
        return registry -> {
            Gauge.builder("ldap.pool.active", pool,
                    PooledContextSource::getNumActive)
                    .tag("pool", "main")
                    .register(registry);
            Gauge.builder("ldap.pool.idle", pool,
                    PooledContextSource::getNumIdle)
                    .tag("pool", "main")
                    .register(registry);
            Gauge.builder("ldap.pool.waiters", pool,
                    PooledContextSource::getNumWaiters)
                    .tag("pool", "main")
                    .register(registry);
        };
    }
}
```

The `ldap.pool.*` metrics in the example are **registered by the application**, not automatically provided out-of-the-box by every Spring Boot Actuator setup. To view them in Prometheus/Grafana, configure the appropriate registry/exporter and endpoints.

For validation specifically, combine these with instrumentation-layer metrics:

1. **Context acquire latency** p50/p95/p99 (including validation if `testOnBorrow` is enabled).
2. **Borrow/context creation failure rate**, counts of new context creations or invalidations.
3. **LDAP operation latency** and `CommunicationException` rate.
4. **Validation attempts/failures** and duration if you wrap/instrument the validator; `PooledContextSource` does not expose all of these directly via the getters above.
5. **LDAP server search QPS**, connection counts, and CPU to see probe overhead.
6. **TLS handshake/Bind latency**, especially when contexts are invalidated en masse after a server restart.

Never place passwords, full DNs, raw LDAP filters containing user data, or email addresses in metric tags. Use stable tags such as pool name, context type, environment, and success/failure outcome.

### 10.1. Reading metrics in pairs

| Observation | Initial hypothesis | What to check |
|---|---|---|
| High `active`, `idle=0`, `waiters>0` | Pool exhausted | Per-key limits, context hold duration |
| Acquire p95 rises, `waiters≈0` | Slow validation or slow new connections | Probe latency, TLS/Bind, JNDI read timeout |
| Validation failures spike after server restart | Stale contexts died | Recreation rate, whether server has recovered |
| High `idle`, yet lookups fail with ACL errors | Context is alive but lacks permission | Bind identity, ACLs, and schema |
| `testWhileIdle=true` yet no idle failures appear | Evictor not running or not reaching contexts | `timeBetweenEvictionRunsMillis`, tests per run |
| LDAP QPS surges after enabling `testOnBorrow` | Probe overhead | Weigh against reduction in stale-context errors |

Gauges are point-in-time snapshots; `waiters=0` on one scrape **does not prove** no queueing occurred between scrapes. Use timers and counters to track trends.

## 11. Integration testing the three validation modes

To prove the pool detects stale contexts, you need a real **LDAP test directory** or a test double whose `DirContext` state you can control. Unit tests that merely read back configuration flags do not prove the validator actually ran.

### 11.1. Smoke test verifying borrow/return lifecycle

**`LdapPoolIT.java`**

```java
package com.example.ldap;

import javax.naming.directory.DirContext;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.pool2.factory.PooledContextSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class LdapPoolIT {
    @Autowired
    @Qualifier("ldapPool")
    PooledContextSource pool;

    @Test
    void borrowAndCloseReturnsToPool() throws Exception {
        // Test must run on a pool with no other concurrent requests using it.
        int before = pool.getNumActiveRead();

        DirContext context = pool.getReadOnlyContext();
        try {
            assertEquals(before + 1, pool.getNumActiveRead());
            assertTrue(pool.getNumActive() > 0);
        } finally {
            context.close();
        }

        assertEquals(before, pool.getNumActiveRead());
    }
}
```

**Run conditions:** requires a valid LDAP test directory, the `ldapPool` bean configured as shown, a base entry readable by the validator, and no concurrent tests borrowing from the same pool. If the pool is shared with live traffic, exact count assertions can flake; isolate a test pool.

This test only verifies **borrow/return** and that the test itself does not leak active contexts; it **does not** prove dead connections are evicted. Test connection failures separately.

### 11.2. Testing testOnBorrow via server outage

Procedure against a test LDAP server:

1. Create a `PooledContextSource` with `maxTotalPerKey=1`, `testOnBorrow=true`, `testOnReturn=false`, `testWhileIdle=false`, and a validator pointing to a readable entry.
2. Borrow a context, run a successful lookup, then `close()` it so it becomes idle in the pool.
3. Stop the LDAP server or sever the test connection in a controlled manner.
4. Borrow a context again. Validation must run; the unusable object must be evicted. While the server remains down, borrowing/creating a replacement should fail with an error rather than returning a stale context pretending to work.
5. Restart the server. The next borrow must create or obtain a valid context; validation runs per pool policy.
6. Inspect logs/metrics: validation failure counts, context replacements, and acquire cost.

Do not assert that errors always appear after **exactly 500ms**: that is only the validator's **`SearchControls`** time limit, excluding network, connect/Bind, scheduling, or pool retry overhead.

### 11.3. Testing testOnReturn

1. Enable `testOnReturn=true` and disable borrow/idle checks to isolate behavior.
2. Borrow a valid context.
3. Use a test double to make the validator return `false` when `close()` is called, or inject a controlled LDAP failure.
4. Verify the pool **does not put the validation-failed context back into idle**.
5. Measure return time and check whether enabling this mode raises business latency.

If you trigger a `CommunicationException` on an LDAP operation to break the context, the pool may already **eagerly invalidate** it before `testOnReturn` executes. Thus, to isolate test-on-return behavior cleanly, a controllable validator test double is clearer.

### 11.4. Testing testWhileIdle

1. Enable `testWhileIdle=true` and set a small `timeBetweenEvictionRunsMillis` **only for the test**, e.g., 200–500ms; configure `numTestsPerEvictionRun` explicitly.
2. Borrow/return a context to populate an idle entry.
3. Make the test validator return `false` for that idle context.
4. Wait with a bounded timeout (rather than a fixed `Thread.sleep`) to observe `getNumIdleRead()` drop or the old context get replaced.
5. Confirm **active contexts** are never arbitrarily validated or destroyed by the evictor as idle objects.
6. Clean up the pool and threads after the test.

Do not rely on deterministic ordering of the evictor: it is a background task subject to scheduler jitter, object selection order, and eviction policies.

### 11.5. Recommended test matrix

| Scenario | Expectation |
|---|---|
| Valid context, `testOnBorrow` enabled | Can borrow, use, and return; probe is not blocked by ACLs |
| Broken context after idle, `testOnBorrow` enabled | Evicts old context before handing one to business logic |
| `testOnBorrow` disabled | Cannot claim stale connections are prevented; business code may hit errors |
| `testOnReturn` enabled, validator fails | Context does not return to the idle pool |
| `testWhileIdle` enabled but evictor disabled | Expect no background validation |
| Idle evictor runs, validator fails | Broken idle context is destroyed on an appropriate scan |
| Validation base unreadable due to ACLs | Validation fails even though business lookups might still work |
| LDAP server goes down then up | Does not reuse invalid old contexts; recovers after restart |
| `maxTotalPerKey` reached | Caller waits within `maxWaitMillis` or fails per configuration |
| Caller forgets `close()` | Active never drops; detects leak and borrow timeouts |
| Bind password rotated/expired | Distinguishes authentication error from dead connection |
| Read-only context vs. read-write context | Tracked and validated per actual context type |
| Slow network not yet dead | Evaluates probe false negatives and latency impact |
| Server TLS certificate rotated | Ensures trust/hostname validation still enforces correctly on new connections |

## 12. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| `testOnBorrow` enabled, startup throws configuration error | Missing `setDirContextValidator(...)` | Provide `DefaultDirContextValidator` or a suitable implementation |
| Probes always fail even though LDAP lookups work | Wrong validation base/filter or ACL denies reading that entry | Pick a readable check entry; verify `ContextSource.base` |
| `testWhileIdle=true` yet no background probes run | Evictor not enabled | Set a positive `timeBetweenEvictionRunsMillis` and check version |
| Every request is slower by one round-trip | `testOnBorrow` sends a validation search | Measure acquire p95 and directory QPS; tune strategy |
| Connection still breaks after passing probe | Failure happened right after the probe | Handle `CommunicationException` and invalidation; do not expect "immortal" sockets |
| `active` never drops | Caller fails to return context or holds naming enumerations too long | Use `LdapTemplate`; close resources in `finally` |
| Raising pool size does not fix timeouts | LDAP server is slow or validation is too expensive | Optimize queries, timeouts, validator, and concurrency |
| Many idle contexts held without being used | `minIdlePerKey`/`maxIdlePerKey` too high, eviction inactive | Tune idle limits and eviction to actual traffic |
| ACL errors logged as "connection dead" | Confused `NoPermissionException` with `CommunicationException` | Classify errors; do not invalidate on every exception |
| StartTLS/mTLS fails when reusing contexts | Incompatible combination of TLS state and pooling | Consult Spring LDAP docs; test specifically and avoid indiscriminate native JNDI pooling |
| Test-on-return enabled, still seeing borrow errors | Context broke **after** being returned | Consider borrow/idle validation |
| Running two pool layers makes metrics confusing | Both `setPooled(true)` and `PooledContextSource` enabled | Pick one clear pooling strategy |

**Never treat every error with unbounded retries.** If the LDAP server is down, aggressive retries across multiple replicas can cause a **retry storm** that makes server recovery harder. Use finite timeouts, backoff with jitter, concurrency caps, and clear error responses.

## 13. Security considerations specific to context pooling

Pooled contexts carry **authenticated state**. When reusing them, ensure identities and prior request states never leak into subsequent requests:

- **Service account pool:** suitable for technical read/write operations under a fixed identity with least-privilege ACLs.
- **Dynamic user binds:** never lump contexts holding different users' credentials into a shared service pool indiscriminately. Review Spring LDAP APIs and credential strategies to prevent cross-identity reuse.
- **StartTLS/LDAP controls:** some operations mutate `LdapContext` state or request controls (paging, sorting, authorization controls); use a compatible pooling mechanism so prior request state cannot affect later requests.
- **TLS:** a validation search never replaces verifying the LDAP server's certificate chain and hostname.
- **Rotation:** changing a bind password or certificate may require recreating fresh contexts and draining the idle pool; never assume live contexts automatically pick up rotated credentials.
- **Least privilege:** the validation account needs no LDAP write permissions; never run write probes on a production directory just to check pool health.

When using `PooledContextSource` in workflows involving LDAP controls or mutable `LdapContext` state, consult `MutablePooledContextSource` and test the return path. Never assume every pool proxy handles all JNDI mutations identically.

## 14. Practical workflow for choosing production settings

A pragmatic process:

1. **Choose the pool explicitly:** Spring LDAP Pool2 or native JNDI; if you need the three validation modes, choose Pool2.
2. **Configure the underlying source:** proper LDAPS/StartTLS endpoint, truststore, bind DN/secret, base DN, and timeouts; disable native pooling when using Pool2.
3. **Verify the default validator:** ensure base/filter are accessible under the exact bind identity and naming context.
4. **Enable the minimum needed:** usually start with `testOnBorrow`, consider `testWhileIdle` if idle connections are dropped frequently; enable `testOnReturn` only with clear justification and data.
5. **Configure the evictor properly:** set a positive run interval when using idle validation, along with appropriate tests-per-run and idle eviction thresholds.
6. **Cap the pool:** configure `maxTotal`, `maxTotalPerKey`, and `maxWaitMillis` according to concurrency and application replica count.
7. **Observe before/after:** measure acquire p95, validation failures, LDAP QPS, active/idle/waiters, TLS/Bind latency, and business errors.
8. **Run controlled failure tests:** restart test LDAP, drop network links, rotate secrets in staging; verify recovery without infinite loops.
9. **Verify permissions and state:** ACLs, referrals, tenants, LDAP controls, rotation, and read/write pool separation.
10. **Review periodically:** pool settings must evolve with real traffic and firewall/server settings; never set once and forget.

### When do you NOT need all three enabled?

If the workload has many short requests and a relatively stable server, `testOnBorrow=true` may suffice to cut stale-context errors; `testOnReturn` only adds cost with little benefit. If requests are infrequent yet connections sit idle for long periods, periodic `testWhileIdle` or a suitable eviction policy is more effective than keeping many connections open long-term. When the server is very QPS-sensitive, compare the overhead of both before enabling.

**The goal is not "a pool where 100% of contexts are always valid,"** because networks and servers can change between any two calls. The goal is reducing errors, quickly detecting broken contexts, curbing background load, and keeping latency within your system's SLO.

## 15. Self-check questions

1. Why can an idle `DirContext` in the pool become unusable even though its initial Bind succeeded?
2. How do `testOnBorrow`, `testOnReturn`, and `testWhileIdle` differ in timing and cost?
3. What happens if `testWhileIdle=true` is set while `timeBetweenEvictionRunsMillis` remains disabled?
4. What kind of LDAP operation does `DefaultDirContextValidator` perform? What are its default base, filter, scope, and limits?
5. Why does a successful validator search **not prove** the context has write permission or that the connection will not break right afterward?
6. Why is `setDirContextValidator(...)` required when enabling test modes on `PooledContextSource`?
7. How does `maxWaitMillis` differ from JNDI `connect.timeout`/`read.timeout`?
8. If borrowing a context is slow while `getNumWaiters()` is near 0, what causes would you investigate?
9. Why should `CommunicationException` and `NoPermissionException` be treated differently for context invalidation?
10. When an LDAP server restarts and old idle contexts become invalid, what integration test proves borrow validation actually works?
11. Why shouldn't a single service account pool be used for every end-user authentication context?
12. If enabling `testOnBorrow` sharply increases LDAP QPS, which metrics should you balance before changing strategy?

**Takeaways:** validating contexts **on borrow** (`testOnBorrow`), **on return** (`testOnReturn`), and **while idle** (`testWhileIdle`) targets three distinct points in the lifecycle. With Spring LDAP Pool2, configure **`PoolConfig` + `DirContextValidator`**, enable the idle evictor if background checks are desired, and monitor acquire latency alongside stale-context errors to balance reliability against overhead. Validation only checks connection responsiveness at that instant; it **does not replace** TLS verification, ACLs, credential management, or business-level LDAP error handling.

### References

- Spring LDAP — [Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): validation, check timing, `DefaultDirContextValidator`, and non-transient exception invalidation.
- Spring LDAP API — [`PooledContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PooledContextSource.html): context/validator configuration, active/idle/waiter counts.
- Spring LDAP API — [`PoolConfig`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PoolConfig.html): test-on-borrow/return/while-idle, eviction, limits, and JMX.
- Spring LDAP API — [`DefaultDirContextValidator`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/validation/DefaultDirContextValidator.html): default validation search, `setBase`, `setFilter`, `setSearchControls`.
- Spring LDAP API — [`DirContextValidator`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/validation/DirContextValidator.html): `validateDirContext(DirContextType, DirContext)` contract.
- Apache Commons Pool 2 — [GenericKeyedObjectPool](https://commons.apache.org/proper/commons-pool/apidocs/org/apache/commons/pool2/impl/GenericKeyedObjectPool.html): object lifecycle, validation, and eviction.
- Oracle Java — [`DirContext`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html), [`SearchControls`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html): JNDI LDAP queries and search limits.
