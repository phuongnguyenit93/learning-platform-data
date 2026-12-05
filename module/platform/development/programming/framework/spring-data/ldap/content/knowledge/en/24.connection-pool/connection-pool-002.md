# Distinguishing Native JNDI Pooling from Spring LDAP Pooling

In **Spring Data LDAP**, a Java application uses repositories or `LdapTemplate` to access entries in the LDAP directory tree. Each operation requires an appropriate connection context to send requests such as searching for a user by `uid`, reading groups, or modifying attributes. Under continuous access load, repeated TCP, TLS, and LDAP bind setups can increase latency. **Connection pooling** allows reusing initialized resources, but there are **two easily confused mechanisms**:

1. **Native JNDI pooling** managed by the Java/JNDI LDAP provider.
2. **Spring LDAP pooling** managed by a wrapping `ContextSource`, typically using Apache Commons Pool 2.

The two mechanisms differ in **what is pooled**, **configuration scope**, **connection validation**, **operational observability**, and **authentication identity handling**. This lesson explains the differences, how to configure each, when to choose which, and how to verify them against a test directory.

After this lesson, you will be able to:

- Accurately describe the roles of `DirContext`, `LdapContextSource`, `PooledContextSource`, and the LDAP socket.
- Enable native JNDI pooling with `setPooled(true)` and distinguish JVM-level configuration from Spring bean configuration.
- Build a Spring LDAP pool using `PoolConfig`, `DefaultDirContextValidator`, and `PooledContextSource`.
- Understand native JNDI's per-identity limits, Spring's per-key/per-pool limits, and timeout/validation options.
- Avoid pitfalls related to LDAPS/StartTLS, changing credentials, per-user authentication, and stacking two pools together.

## 1. The connection layer in a Spring Data LDAP application

Suppose an application looks up an entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
```

A repository might expose a `findByUid("lan")` method; `LdapTemplate` might search with the filter `(&(objectClass=inetOrgPerson)(uid=lan))`. Both rely on the directory access infrastructure:

```text
Java Application
   ├── Spring Data LDAP: PersonRepository
   └── Spring LDAP: LdapTemplate
                  │
                  ▼
              ContextSource
                  │ allocates
                  ▼
          javax.naming.directory.DirContext
                  │ sends LDAP operation
                  ▼
        JNDI LDAP provider / network connection
                  │ TCP + LDAPS / StartTLS
                  ▼
              LDAP server
         DN, objectClass, schema, ACL
```

**`DirContext` is the JNDI object used to execute directory operations; the TCP connection is the underlying communication resource.** Depending on the provider and configuration, instantiating a context does not necessarily equate to opening a single new socket. JNDI pooling and Spring pooling intervene at **different layers** of this diagram.

A search typically involves the following elements:

| Element | Example | Does the pool change it? |
| --- | --- | --- |
| Search base | `ou=people,dc=example,dc=org` | No |
| Search scope | `ONELEVEL` or `SUBTREE` | No |
| Search filter | `(uid=lan)` | No |
| Principal/bind DN | `uid=ldap-reader,ou=services,...` | Must be preserved in the right authentication context |
| `DirContext` and connection | Context used to send the search | Can be reused |

Pooling **does not cache search results** and does not replace optimizing filters, indexes, schemas, or read/write permissions. Its primary purpose is reducing connection/bind setup costs and managing concurrent resource counts.

## 2. Where do the two pooling mechanisms live?

### 2.1. Native JNDI pooling

```text
Repository / LdapTemplate
            │
       LdapContextSource
       setPooled(true)
            │ getReadOnlyContext() / getReadWriteContext()
            ▼
          DirContext
            │
     Java LDAP provider
     ┌──────────────────────────┐
     │ Connection pool by       │
     │ connection identity      │
     │ (within the same JVM)    │
     └──────────────────────────┘
            │
         LDAP server
```

In this mechanism, the **JNDI LDAP provider** retains eligible physical connections and lets new contexts reuse them. Provider-managed pools are **JVM-scoped**, partitioned by *connection identity* (server address, connection mode, authentication mechanism, and relevant credentials). They are **not shared across separate processes/JVMs**.

Spring LDAP provides the `LdapContextSource#setPooled(true)` flag to request this mechanism when creating standard contexts; the default is `false`. Enabling this flag **does not guarantee that every connection is pooled**: the LDAP provider also checks connection type, authentication mechanism, and environment properties that may make a connection ineligible.

### 2.2. Spring LDAP pooling

```text
Repository / LdapTemplate
            │
            ▼
    PooledContextSource
    ┌─────────────────────────────┐
    │ DirContext pool             │
    │  READ:  [ctx-A] [ctx-B]     │
    │  WRITE: [ctx-C]             │
    │  borrow / validate / return │
    └──────────────┬──────────────┘
                   │ new context when needed
                   ▼
           LdapContextSource
           setPooled(false)
                   │
           JNDI LDAP provider
                   │
               LDAP server
```

Spring LDAP creates a **`ContextSource` wrapper** to pool `DirContext` objects; each wrapper has its own configuration and metrics. When the application borrows a context, finishes using it, and calls `close()` on the wrapper, a valid context is **returned to the pool** instead of always closing the underlying connection immediately.

The modern implementation uses `org.springframework.ldap.pool2.factory.PooledContextSource` based on **Apache Commons Pool 2**. Spring LDAP also has the `org.springframework.ldap.pool.factory.PoolingContextSource` API based on legacy Commons Pool; do not mix APIs or configurations between the two. This document prioritizes **Pool2** examples.

## 3. Quick comparison table

| Criterion | Native JNDI pooling | Spring LDAP pooling (Pool2) |
| --- | --- | --- |
| Who manages it? | Java's JNDI LDAP provider | Spring LDAP's `PooledContextSource` + Commons Pool 2 |
| Managed object | Underlying LDAP connections beneath `DirContext` instances | `DirContext` instances borrowed from `ContextSource` |
| How to enable | `LdapContextSource#setPooled(true)` or appropriate JNDI environment | Wrap `LdapContextSource` in `PooledContextSource` |
| Scope | Provider pool within **one JVM**, partitioned by connection identity | **Per `PooledContextSource` bean**, keyed by read/write type |
| How to configure | JVM system properties `com.sun.jndi.ldap.connect.pool.*` | `PoolConfig`, validator, Spring bean properties |
| Primary limits | `maxsize` **per connection identity** | `maxTotal` across the pool and `maxTotalPerKey` per type |
| Context validation on borrow | No equivalent validation mechanism configurable from Spring | Supports `testOnBorrow`, `testOnReturn`, `testWhileIdle` |
| Handling broken contexts | Provider manages broken connections, limited observability/proactive checks | Validation, eviction of faulty contexts, and exception-triggered invalidation |
| Operational observability | Provider debug logs and network/server monitoring, few bean-level metrics | `getNumActive()`, `getNumIdle()`, `getNumWaiters()`, etc. |
| TLS/StartTLS | Requires extra caution with TLS state; do not use native pool for StartTLS | More flexible context management; still requires proper TLS and validator setup |
| User identity | Provider partitions by connection identity, but does not replace checking new passwords | Read/write pools by default **assume the same authentication environment** within each type |
| Level of control | Simple, few tuning knobs | Rich options for limits, timeouts, eviction, and validation |

**Common selection rule:** if you need pooling for Spring LDAP and want faulty-context validation, application-level resource capping, or TLS support, **prefer Spring LDAP pooling**. Native JNDI pooling can still be useful in simple scenarios, provided you understand its limitations and verify it in a realistic environment.

## 4. Configuring native JNDI pooling

### 4.1. Enabling in `LdapContextSource`

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class NativeJndiPoolConfig {

    @Bean
    public LdapContextSource contextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.service-dn}") String bindDn,
            @Value("${app.ldap.service-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase("dc=example,dc=org");
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setPooled(true); // Request the JNDI provider to use native pooling
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource contextSource) {
        return new LdapTemplate(contextSource);
    }
}
```

The `app.ldap.*` properties are **application-defined examples**, not default Spring Boot property names. The bind password should be retrieved from a secret manager or protected environment. With this configuration, any Spring Data LDAP repository sharing the same `LdapTemplate`/`ContextSource` uses that access infrastructure.

To test **native pooling** in isolation against a development directory, you can use an isolated `ldap://localhost:1389` server. **Do not use simple bind over unencrypted LDAP in production environments**; for TLS connections, see the notes in Section 7.

### 4.2. JVM system properties vs. JNDI environment properties

Native JNDI pooling has two configuration layers:

- **Per-context request flag:** the JNDI environment property `com.sun.jndi.ldap.connect.pool=true`, which `setPooled(true)` places into the context initialization environment.
- **JVM-wide policy:** the **`com.sun.jndi.ldap.connect.pool.*` system properties**, configured when launching the Java process.

Example JVM flags for a test environment:

```shell
java \
  -Dcom.sun.jndi.ldap.connect.pool.maxsize=12 \
  -Dcom.sun.jndi.ldap.connect.pool.prefsize=4 \
  -Dcom.sun.jndi.ldap.connect.pool.timeout=300000 \
  -jar ldap-learning-app.jar
```

*Note:* the example above shows Unix-style command line syntax. In PowerShell or other launchers, use the corresponding syntax for passing JVM options. These options are added **before** `-jar`, not placed in an application YAML file expecting the provider to read them automatically.

| System property | Meaning | Default according to Oracle JNDI documentation |
| --- | --- | --- |
| `...pool.initsize` | Initial number of connections **per identity** | `1` |
| `...pool.maxsize` | Maximum number of connections **per identity** | No maximum limit |
| `...pool.prefsize` | Preferred number of connections to retain **per identity** | No preferred limit |
| `...pool.timeout` | Time a connection is allowed to remain idle (milliseconds) | No timeout |
| `...pool.authentication` | Authentication types eligible for pooling | `none simple` |
| `...pool.protocol` | Connection protocols eligible for pooling | `plain` |
| `...pool.debug` | Logs connection creation/destruction info for diagnostics | Disabled |

All full property names in the table start with `com.sun.jndi.ldap.connect.pool.`. For example, `...pool.maxsize` is `com.sun.jndi.ldap.connect.pool.maxsize`.

**Common misconception:** `maxsize=12` does **not** mean the entire JVM has at most 12 LDAP connections. JNDI maintains separate groups per identity; each group can reach 12. If the application connects to multiple servers or multiple principals, the total connection count can be significantly higher.

### 4.3. The provider decides which connections are eligible for pooling

The JNDI provider identifies a connection by host/port, security info, principal, credentials, and related transport options. Therefore, two requests binding with different identities **do not share** a connection in the native pool by default.

According to Oracle's documentation, the native pool applies by default to **plain** connections with `none` or `simple` authentication. You can adjust eligible connection types via `...pool.protocol` (e.g., allowing `ssl`) and `...pool.authentication`, but that does not make StartTLS or post-creation security state changes safe. Certain options such as a custom socket factory or protocol tracing can also cause JNDI not to pool a connection.

In particular, Spring LDAP intentionally **does not use native JNDI pooling** for `ContextSource#getContext(String principal, String credentials)` calls so that password changes/resets take effect promptly. Do not assume that enabling `setPooled(true)` will accelerate every per-user authentication operation.

## 5. Configuring Spring LDAP pooling with Pool2

### 5.1. Bean model

We create a **base** `LdapContextSource` using fixed service account credentials, disable native pooling, and then wrap it in `PooledContextSource`:

```text
rawLdapContextSource
   - LDAP URL, base DN, service bind DN
   - native pooling = false
          │
          ▼
contextSource = PooledContextSource
   - maxTotal, maxTotalPerKey, maxWaitMillis
   - testOnBorrow, validator
          │
          ▼
LdapTemplate / Spring Data LDAP repository
```

Java Config example (using the Spring LDAP API supporting Commons Pool 2):

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration
public class SpringLdapPoolConfig {

    @Bean("rawLdapContextSource")
    public LdapContextSource rawLdapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.service-dn}") String bindDn,
            @Value("${app.ldap.service-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);   // Example: ldaps://directory.example.org:636
        source.setBase("dc=example,dc=org");
        source.setUserDn(bindDn);
        source.setPassword(password);
        source.setPooled(false); // Disable native JNDI pooling
        return source;
    }

    @Bean("contextSource")
    @Primary
    public PooledContextSource contextSource(
            @Qualifier("rawLdapContextSource") LdapContextSource raw) {

        PoolConfig config = new PoolConfig();
        config.setMaxTotal(12);          // Maximum across the entire pool
        config.setMaxTotalPerKey(8);    // Maximum per context type
        config.setMaxIdlePerKey(4);     // Maximum idle contexts per type
        config.setMinIdlePerKey(0);
        config.setBlockWhenExhausted(true);
        config.setMaxWaitMillis(1500);  // Wait at most 1.5 seconds to acquire a context
        config.setTestOnBorrow(true);

        PooledContextSource pool = new PooledContextSource(config);
        pool.setContextSource(raw);
        pool.setDirContextValidator(new DefaultDirContextValidator());
        return pool;
    }

    @Bean
    public LdapTemplate ldapTemplate(
            @Qualifier("contextSource") PooledContextSource pooled) {
        return new LdapTemplate(pooled);
    }
}
```

The example assumes the project declares **the Spring LDAP modules containing Pool2 classes** and a compatible Apache Commons Pool 2 dependency; artifact names and versions should be verified against your project's dependency management. This is an explicit Java configuration for illustration; in Spring Boot, if auto-configuration for `LdapTemplate` or `ContextSource` is already active, verify bean names, `@Primary`, qualifiers, and what repositories actually inject to avoid creating two separate connection paths.

**The numbers 12, 8, 4, and 1500 ms are strictly trial values.** They must not be treated as production defaults. When creating multiple independent `PooledContextSource` beans, per-bean limits **do not automatically apply** across all beans or across multiple pods.

### 5.2. Using from `LdapTemplate`

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public class PersonLookupService {
    private final LdapTemplate ldapTemplate;

    public PersonLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> namesByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get());
    }
}
```

Assuming `ContextSource` has base `dc=example,dc=org`, the query above searches under `ou=people` relative to the base. `LdapTemplate` handles acquiring and closing the context around each operation; for a context coming from the Spring pool, closing the wrapper usually **returns the context to the pool**. Using the query builder for filters instead of concatenating user-supplied `uid` values helps prevent LDAP filter injection.

Spring Data LDAP repositories sharing the same configured `LdapTemplate`/`ContextSource` automatically benefit from the pool without needing changes to entity `@Entry`, `@Id`, or `@Attribute` annotations.

### 5.3. When borrowing `DirContext` manually, always return it

```java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public void inspect(ContextSource source) throws NamingException {
    DirContext context = source.getReadOnlyContext();
    try {
        // Read entries or perform search.
    } finally {
        context.close();
    }
}
```

If you forget `close()`, the pool considers the context still borrowed. Once all contexts are exhausted, subsequent requests may wait up to `maxWaitMillis` and eventually fail. Do not share a single borrowed context across multiple independent requests or threads.

## 6. Limits and connection validation in Spring pooling

### 6.1. Read-only and read-write pools

`PooledContextSource` manages `DirContext` groups by **read-only type** and **read-write type**, rather than automatically creating a group per logged-in user. Thus there are two tiers of limits:

- `maxTotal`: limits the number of contexts managed by **the entire pool**.
- `maxTotalPerKey`: limits the number of contexts **per context type**.

Suppose `maxTotal=12` and `maxTotalPerKey=8`; if 8 read contexts are borrowed simultaneously, the read group has reached its per-key limit even though the total pool still has capacity for the write group. A subsequent read request may have to wait or fail according to configuration, rather than borrowing unused capacity from the write group.

This differs from native JNDI with `maxsize=12`: native limits apply **per connection identity**, not per read/write key or per bean.

### 6.2. Timeout options

Do not conflate different types of timeouts:

| Timeout | What does it govern? | Example |
| --- | --- | --- |
| **Pool wait timeout** | Waiting to borrow a context when the pool is exhausted | `PoolConfig#setMaxWaitMillis(1500)` |
| **Connect timeout** | Time to establish the LDAP TCP connection | `com.sun.jndi.ldap.connect.timeout` |
| **Read timeout** | Time waiting for an LDAP response on the socket | `com.sun.jndi.ldap.read.timeout` |
| **Search time limit** | Operation/server-side search execution limit | `SearchControls#setTimeLimit(...)` |
| **Idle eviction** | When to inspect/evict contexts sitting in the pool too long | Evictor configuration on `PoolConfig` |

Pool wait timeout **does not** handle hung sockets or slow server responses. You must configure network timeouts and controlled retries separately for the LDAP client.

### 6.3. Validation and broken contexts

An idle connection may be closed by a firewall, load balancer, or the server. Spring pooling provides these modes:

| Option | When is it checked? | Trade-off |
| --- | --- | --- |
| `testOnBorrow` | Before handing the context to the application | Reduces use of broken contexts, but adds cost to every borrow |
| `testOnReturn` | When the context is returned | Increases return/validation overhead |
| `testWhileIdle` | Periodically by the evictor while idle | Detects dead connections early; requires enabling the eviction interval |
| `testOnCreate` | Right after creating a new context | Verifies the context before entering the pool |

By default, `DefaultDirContextValidator` executes a minimal LDAP search with a filter like `(objectClass=*)`, a limit of one result, and a short timeout. **The validator is only effective if the bind account is permitted to execute the validation query** against the directory. If the validation search base conflicts with ACLs or the directory structure, healthy contexts may still be flagged as invalid; in that case, adjust the validator configuration.

Spring pooling can also **invalidate contexts early** upon encountering non-transient exceptions such as `javax.naming.CommunicationException`, avoiding returning a broken context to the pool. However, validation cannot guarantee the network will not drop **after** the context has been checked.

### 6.4. Monitoring the pool

With Pool2, `PooledContextSource` provides observability APIs:

```java
int active  = pooledContextSource.getNumActive();
int idle    = pooledContextSource.getNumIdle();
int waiters = pooledContextSource.getNumWaiters();

int activeRead  = pooledContextSource.getNumActiveRead();
int activeWrite = pooledContextSource.getNumActiveWrite();
```

Also monitor **pool wait time**, timeout rates, bind failures, network timeouts, open connection counts on the LDAP server, and application latency percentiles. A rising active context count is not necessarily a bug; however, **active staying at the ceiling, idle at 0, and waiters climbing continuously** usually indicates insufficient pool capacity, slow LDAP operations, or contexts not being returned properly.

## 7. Security and scenarios where pooling should not be used indiscriminately

### 7.1. LDAPS and StartTLS

**LDAPS** establishes a TLS-encrypted LDAP connection from the start (typically `ldaps://...:636`). **StartTLS** starts as plain LDAP and upgrades the connection to TLS via an extended operation. The two paths have different state-management behavior.

Oracle allows the JNDI native pool to be configured to consider `ssl` connections instead of only `plain`, but **StartTLS mutates connection state after the context has been created**. The JNDI documentation advises against pooling StartTLS contexts or changing security properties while in use; Spring LDAP also warns to disable native pooling when working with TLS. Therefore:

- For TLS-enabled applications, **disable `setPooled(true)`** and prefer the pooling mechanism supported by Spring LDAP after verifying the actual TLS strategy.
- Do not use the native pool to share StartTLS connections whose state has changed.
- Do not bypass certificate, hostname, or truststore verification just to make pooling work.
- Enabling SSL in `com.sun.jndi.ldap.connect.pool.protocol` **does not** resolve the risks of stateful StartTLS.

### 7.2. Fixed service account vs. per-user identity

For example, a read-only profile API typically uses a single service account `uid=ldap-reader,...` with least privilege. Spring LDAP pooling is a better fit when each context group is created with **a stable authentication environment**.

Conversely, if the application obtains the principal/password of the currently logged-in user via an `AuthenticationSource`, **do not** place a standard `PooledContextSource` directly on top of that `LdapContextSource`. Spring LDAP only separates read-only and read-write contexts and **does not** automatically isolate per-principal contexts provided by `AuthenticationSource`; a new request could borrow a context already authenticated with the previous user's permissions.

Individual password verification operations should follow the appropriate Spring LDAP/Spring Security authentication flow. `getContext(principal, credentials)` is designed to bypass native pooling so that old passwords do not remain unexpectedly valid on previously authenticated connections. Never assume a `PooledContextSource` will safely pool arbitrary dynamic authentication calls.

When a service account's credentials are rotated or revoked, already-bound contexts sitting in the pool may need to be recreated according to operational policy. Changing a password on the server **does not automatically guarantee** that all previously authenticated connections are invalidated immediately in the manner you expect.

### 7.3. Do not enable two pooling layers reflexively

If you both set `rawLdapContextSource.setPooled(true)` and wrap it with `PooledContextSource`, the application may end up with **two independent reuse layers**. This makes it difficult to reason about actual physical connections, limit enforcement, timeouts, and validation. When choosing Spring pooling, configure `setPooled(false)` on the inner `ContextSource` so each layer has a clear responsibility.

## 8. Which mechanism to choose per scenario?

| Scenario | Recommendation | Reason |
| --- | --- | --- |
| Spring Data LDAP app with frequent reads via a service account | **Spring LDAP Pool2** | Per-bean limits, validation, and observable metrics |
| LDAP server/firewall frequently drops idle connections | **Spring LDAP Pool2** | Offers `testOnBorrow` and `testWhileIdle` to reduce reuse errors |
| Need to cap contexts per application instance | **Spring LDAP Pool2** | `maxTotal` and `maxTotalPerKey` per bean |
| Very simple Java JNDI app without Spring | Consider **native JNDI** | Fewer extra dependencies, though JVM-wide config and limited control |
| Environment requiring LDAPS/StartTLS with full certificate checks | **Spring LDAP Pool2**, verify TLS strategy | Avoids hazardous constraints of mutating connection state in native pool |
| Per-user bind for password authentication | **Dedicated auth flow** | Never reuse one user's context for another user |
| Very rare LDAP access or short batch jobs | Measure before enabling pooling | Cost of keeping idle connections may exceed benefits |
| Slow searches due to broad filters, missing indexes, ACLs | Optimize query/server first | Pooling does not speed up filter evaluation or alter schema |

These are architectural selection guidelines, not absolute rules. Final decisions must be based on your JDK/JNDI provider, Spring LDAP version, directory server, TLS setup, and real load measurements.

## 9. Example analysis when a pool hits its limit

Suppose a REST API has two main flows: **reading** `inetOrgPerson` by `uid` and **writing** the `mail` attribute for authorized users. The application uses Spring pooling:

```text
maxTotal = 10
maxTotalPerKey = 6
maxWaitMillis = 1500

At time T:
  6 READ contexts currently borrowed
  2 WRITE contexts currently borrowed
  Total active = 8
```

When another READ request arrives:

- The READ group is already at `6`, so no additional READ context can be created under the per-key limit, even though total active has not reached 10.
- If no suitable idle READ context is available, the request must wait for a READ context to be returned (with `blockWhenExhausted=true`); waiting longer than 1500 ms results in a pool borrow failure.
- A WRITE request can still be allocated another WRITE context if both the overall quota and WRITE per-key quota have remaining capacity.

If you switched to native JNDI with `maxsize=6`, the conclusion would differ: the limit of `6` applies **per connection identity** created by the provider, **not** Spring's read/write key. You cannot compare the two configurations merely by looking at the number `6`.

## 10. Testing, measuring, and verifying configuration

Perform verification on a **test directory** or staging environment with synthetic data, network topology, and schema close to production:

1. **Baseline:** measure the same set of queries via `LdapTemplate`/repositories with pooling disabled. Record p50, p95, p99, throughput, and server connection counts.
2. **Native JNDI:** enable `setPooled(true)` under pooling-eligible conditions; set JVM properties before startup. Compare connection counts after repeated context acquisitions/closures rather than inferring from request count.
3. **Spring pool:** disable native pooling, wrap with `PooledContextSource`, configure limits and validator; monitor `getNumActive()`, `getNumIdle()`, and `getNumWaiters()`.
4. **Concurrent load:** generate more concurrent requests than `maxTotalPerKey`. Verify wait durations, exceptions, and appropriate HTTP responses when the pool is exhausted.
5. **Idle dead connections:** in the test environment, terminate connections from the directory side or simulate a firewall idle timeout; verify faulty contexts are evicted and subsequent requests recover according to policy.
6. **TLS:** use valid test certificates and a proper truststore; never validate a test by disabling certificate verification.
7. **Password rotation:** rotate/revoke the service account's credentials and verify the pool refresh procedure. For user authentication, ensure old passwords are not accepted over previously bound connections.
8. **Functional results:** compare returned DNs, `objectClass`, attributes, and entry contents across modes. Pooling must not alter filter results or access permissions.

**Measure the true cost:** pooling can reduce TCP/TLS/bind overhead, yet a validator running on every borrow also issues an extra LDAP request. If directory searches inherently take several seconds, pool optimization may yield only a small improvement. Conversely, if the server drops idle connections frequently, validation can reduce errors, though its impact must be measured under realistic load.

## 11. Common errors and troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `setPooled(true)` set, yet socket count does not drop | Connection is ineligible for JNDI pool; each request has a different identity | Check `protocol`/`authentication`, principal, TLS, and provider settings |
| `maxsize=10` set, yet the JVM has more than 10 sockets | Native JNDI limits **per identity**, not across the entire JVM | Analyze identities and observe the server; use Spring pooling for per-bean caps |
| Spring pool still opens many connections | Accidentally created multiple pools or left native pooling enabled on the raw source | Verify which bean repositories inject; disable native pooling on the raw source |
| Requests hang under high load | Pool exhausted and borrow timeout is too high or unbounded | Set an appropriate `maxWaitMillis`; measure latency and active/waiters |
| Borrowing a context triggers validator errors | Validator base/filter conflicts with ACLs or the context is broken | Check search permissions and validator configuration |
| LDAP reads fail after idle periods | Socket closed by server or network | Enable validation/eviction and check server-side idle timeouts |
| Access permissions leak between users | Spring pool wraps a dynamic `AuthenticationSource` | Separate user authentication flows; use pooling only with stable identities |
| Password changed, yet operations still use the old session | Context retains prior authenticated state | Refresh or destroy the pool/connections as part of credential rotation |
| Timeouts configured, yet requests still wait a long time | Confused pool wait timeout with connect/read/search timeouts | Configure each timeout layer separately |
| Fast on localhost tests, still slow in production | Differences in network latency, TLS, LDAP server load, or schema/indexes | Measure on representative infrastructure and optimize queries |

## 12. Self-practice exercises

**Exercise 1.** A service calls `source.setPooled(true)` and launches the JVM with `-Dcom.sun.jndi.ldap.connect.pool.maxsize=8`. Can you guarantee the application's total LDAP socket count never exceeds 8?

*Hint:* No. `maxsize` limits each connection identity in native JNDI; there may be multiple identities, plus connections ineligible for pooling.

**Exercise 2.** When `PooledContextSource` has `maxTotal=10` and `maxTotalPerKey=6`, 6 READ contexts are active and 2 WRITE contexts are active. Why might a seventh READ request wait even though the total is only 8?

*Hint:* The READ group limit has reached `maxTotalPerKey`. WRITE contexts do not substitute for READ contexts.

**Exercise 3.** An `AuthenticationSource` returns credentials per logged-in user. Should a single default `PooledContextSource` be shared across all users?

*Hint:* No. The read/write pool is not designed to automatically isolate credentials per user; there is a risk of reusing a context with the wrong permissions.

**Exercise 4.** Why can setting `testOnBorrow=true` slightly increase latency while still reducing errors caused by connections dropped by a firewall while idle?

*Hint:* Validation introduces a check before the operation, in exchange for detecting and evicting faulty contexts.

**Exercise 5.** An application uses LDAPS and `LdapTemplate`, and needs to track requests waiting on the pool as well as distinguish READ/WRITE counts. Which mechanism should you choose?

*Hint:* Spring LDAP Pool2 exposes `getNumWaiters()`, `getNumActiveRead()`, and `getNumActiveWrite()`, along with `ContextSource`-level validation.

## 13. Takeaways

- **Native JNDI pooling** manages connections inside the JVM by **connection identity**, enabled via `setPooled(true)` and configured primarily through **JVM system properties**.
- **Spring LDAP pooling** manages `DirContext` instances via `PooledContextSource`, enforces **pool-wide and READ/WRITE-type limits**, and supports **validation, eviction, and observable metrics**.
- Native JNDI lacks flexible proactive validation like Spring pooling; Spring LDAP recommends its own pooling mechanism when pooling is needed in a Spring application.
- **TLS/StartTLS, credentials, and user identities** are critical security constraints; do not share a default pool for contexts whose principal changes per request.
- When choosing Spring pooling, **disable native pooling on the inner `ContextSource`**, configure proper timeouts, always return contexts, and verify against a test directory.

**Official references:**

- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): validation, per-context-source configuration, Pool2, and authentication considerations.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `native-pooling`, `ContextSource`, TLS, and authentication.
- [Spring LDAP API — PooledContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PooledContextSource.html): Pool2 methods and lifecycle.
- [Spring LDAP API — PoolConfig](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PoolConfig.html): limits, wait settings, validation, and eviction.
- [Oracle JNDI — Connection Pooling](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/pool.html): pooling scope and cases where it should not be used.
- [Oracle JNDI — Connection Pooling Configuration](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/config.html): system properties, identity, and per-connection limits.
