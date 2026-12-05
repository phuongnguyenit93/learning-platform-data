# Choosing a Pool Implementation Compatible with Library Versions

> **Chapter:** Connection Pool  
> **Module:** SPRING_DATA_LDAP — accessing an LDAP directory using Spring Data LDAP repositories and `LdapTemplate`, mapping entries by DN, `objectClass`, and schema; connections must be managed efficiently and safely.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish between **JNDI-provided LDAP connection pooling**, **Spring LDAP pooling based on Commons Pool 1**, and **Spring LDAP pooling based on Commons Pool 2**.
2. Choose `PooledContextSource`/`PoolingContextSource` with the right **package, constructor, and dependencies** for the Spring LDAP version actually present in your application.
3. Configure a pool used by `LdapTemplate` and Spring Data LDAP repositories without breaking Spring Boot's `ContextSource` configuration.
4. Select connection limits, timeouts, connection validation, and idle eviction mechanisms suited to the directory server.
5. Recognize scenarios where **pooling should not be used**, especially connections with per-user changing identities, StartTLS, controls, and LDAP paging.
6. Verify benefits using `getNumActive()`/`getNumIdle()` metrics, timeout testing, server restarts, TLS, and CRUD operations.

## 1. Why is pooling needed for LDAP?

When a Java application looks up the account `uid=linh` via a Spring Data LDAP repository or `LdapTemplate`, the system needs an LDAP context to communicate with the directory server. Opening a TCP connection, negotiating TLS (if using LDAPS), and binding all carry overhead. If every request opens and closes a physical connection, a high-traffic application can generate significant load.

A **pool** retains a set of already created `DirContext`/connections to lend out and then reclaim for reuse. This is an optimization of the **connection lifecycle** and does not alter search logic, DNs, `objectClass`, schema, or the permissions of the bind account.

```mermaid
flowchart LR
    A["REST/service"] --> B["LdapRepository / LdapTemplate"]
    B --> C["Pooled ContextSource"]
    C --> D["Context 1: in use"]
    C --> E["Context 2: idle"]
    C --> F["Context N: in use"]
    D --> G["LDAP directory server"]
    E -. "reuse" .-> G
    F --> G
```

Suppose there are 100 requests/s, with each LDAP operation lasting only a few milliseconds. A pool can reduce repeated connection creation and binding. However, **100 requests/s does not mean you need 100 concurrent connections**: pool size should be based on concurrent operations, how long an operation holds a context, directory limits, and actual measurements.

Pooling also **does not automatically make search filters more efficient**. An LDAP search involves a base DN, scope, filter, indexes, returned attributes, and ACL permissions. An overly broad search filter or `findAll()` against a large directory can still be slow even with pooling enabled.

## 2. Three easily confused implementations

| Solution | Primary API name | Pool engine | Strengths | Limitations |
| --- | --- | --- | --- | --- |
| **Built-in JDK JNDI LDAP pooling** | `LdapContextSource.setPooled(true)` | Java LDAP provider | No Commons Pool needed; quick to enable | Managed via JVM system properties, minimal customization/validation; **do not use with StartTLS** |
| **Legacy Spring LDAP pool** | `org.springframework.ldap.pool.factory.PoolingContextSource` | **Apache Commons Pool 1** (`org.apache.commons.pool` package) | Legacy API supported in some branches | Legacy configuration and dependency style; easy to confuse with Pool2 |
| **Spring LDAP Pool 2** | `org.springframework.ldap.pool2.factory.PooledContextSource` | **Apache Commons Pool 2** (`org.apache.commons.pool2` package) | `PoolConfig`, per-key limits, timeouts, validation, metrics | Requires `commons-pool2` on the runtime classpath and proper Spring bean configuration |

**Very easily confused names:**

- `PoolingContextSource` — with **Pooling** — belongs to the `...ldap.pool.factory` package, using Commons Pool **1**.
- `PooledContextSource` — with **Pooled** — belongs to the `...ldap.pool2.factory` package, using Commons Pool **2**.
- `MutablePooledContextSource` — belongs to `...ldap.pool2.factory`, intended for scenarios that need to modify **LDAP request controls** such as paged results.

**Default rule of thumb for modern Spring Data LDAP projects:** start with Spring LDAP **Pool 2** when you need validation, limits, and pool observability; only choose the legacy pool if required to maintain existing code. Never layer two pools on top of a single `ContextSource`.

Sources: [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html), [Javadoc `PooledContextSource`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PooledContextSource.html), [Javadoc `PoolingContextSource`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool/factory/PoolingContextSource.html).

## 3. Version differences to check before copying code

Spring Boot manages a curated set of Spring Data LDAP/Spring LDAP versions through its dependency management (BOM). **Do not assume the Spring LDAP version equals the Spring Boot version.** Choose Boot first, let the BOM resolve the transitive libraries, and then consult the Javadoc for the **exact resolved Spring LDAP branch**.

| Spring LDAP in use | Pool 2 class | Bean instantiation pattern | Notes |
| --- | --- | --- | --- |
| **3.3.x**, common in Boot 3.5 | `PooledContextSource` | `new PooledContextSource(poolConfig)`, then `setContextSource(target)` | API present since Spring LDAP 2.0 |
| **4.0.x** | `PooledContextSource` | Same `(PoolConfig)` constructor and setter as 3.x | Verify Boot 4's Spring Framework and Java compatibility |
| **4.1.x and later** | `PooledContextSource` | **Prefer** `new PooledContextSource(target, poolConfig)` | Two-argument constructor introduced in 4.1; one-argument constructor deprecated |
| **Branches with Commons Pool 1** | `PoolingContextSource` | Do not use Pool 2 constructors/APIs | May still exist in some branches; for legacy code migration |

The two Pool 2 instantiation approaches **differ across versions**. Do not copy Spring LDAP 4.1's `new PooledContextSource(target, config)` syntax and expect it to compile on Spring LDAP 3.3. Conversely, even though `new PooledContextSource(config)` may still exist in newer branches, it is marked deprecated in the newer API.

**Verify the actual dependency tree:**

```bash
mvn dependency:tree -Dincludes=org.springframework.ldap:*,org.apache.commons:commons-pool2,commons-pool:commons-pool
```

With Gradle:

```bash
./gradlew dependencyInsight --dependency spring-ldap-core --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-pool2 --configuration runtimeClasspath
```

In PowerShell/Windows, you can replace `./gradlew` with `gradlew.bat`. Inspect the exact artifacts, versions, dependency conflicts, and whether `commons-pool2` is missing. Having `PooledContextSource` inside Spring LDAP **does not guarantee** the Commons Pool 2 engine is also on the application's classpath.

When upgrading from Boot 3.x to 4.x, besides checking the two pool classes, review Java, Spring Framework, Spring Data LDAP, related Jakarta/Javax APIs, and public library changes. Do not override Spring LDAP alone to a new major version and assume related packages remain compatible.

Branch references: [Spring LDAP 3.3 Pooling](https://docs.spring.io/spring-ldap/reference/3.3/pooling.html), [Spring LDAP 3.3 Pool 2 API](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/pool2/factory/PooledContextSource.html), [Spring LDAP 4.1+ Pool 2 API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PooledContextSource.html).

## 4. Correct dependencies for the Commons Pool 2 pool

Spring Boot applications needing repositories, ODM mapping, and `LdapTemplate` typically use `spring-boot-starter-data-ldap`. With Maven inheriting the parent or importing the Spring Boot BOM:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>

    <!-- Additional engine for PooledContextSource (Commons Pool 2). -->
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-pool2</artifactId>
    </dependency>
</dependencies>
```

Gradle (when the Spring Boot plugin/BOM manages both dependency versions):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'
    implementation 'org.apache.commons:commons-pool2'
}
```

**Note:** `commons-pool2` is the **additional artifact** required to run the pool engine; there is no `spring-ldap-pool2` artifact. The `org.springframework.ldap.pool2.*` classes live inside Spring LDAP, while the pool execution engine lives in Commons Pool 2. `commons-pool` (without the 2) is a different library used by the legacy `PoolingContextSource` class. Never mix imports and APIs between the two engines.

In a Boot project, prefer the BOM-managed version when coordinates are managed. Otherwise, choose a Commons Pool 2 version **supported by the Spring LDAP version in use** and tested; do not pick an arbitrary version number. Verify with `mvn dependency:tree`/`dependencyInsight` before running.

## 5. Spring Boot + Spring LDAP 4.1+ example

Spring Boot typically auto-configures an `LdapContextSource` from `spring.ldap.*`. You can **wrap** the Boot-created bean inside a `PooledContextSource`, then mark the wrapper bean as `@Primary` so templates and repositories use the pool.

Example connection configuration for a test directory:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

The hostname and password in the example are placeholders. You must set up an appropriate CA/truststore to verify the server's LDAPS certificate. Never commit secrets to source control or write secrets to logs.

### JavaConfig for Spring LDAP 4.1+ (Commons Pool 2)

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration(proxyBeanMethods = false)
public class LdapPoolConfiguration {

    @Bean
    @Primary
    PooledContextSource pooledContextSource(LdapContextSource target) {
        // Illustrative limits; adjust after load testing and checking LDAP server limits.
        PoolConfig config = new PoolConfig();
        config.setMaxTotal(16);
        config.setMaxTotalPerKey(8);
        config.setMaxIdlePerKey(8);
        config.setMaxWaitMillis(2_000L);
        config.setBlockWhenExhausted(true);

        // Detect broken contexts before handing them to the application.
        config.setTestOnBorrow(true);

        // Only effective when a periodic idle check task is running.
        config.setTestWhileIdle(true);
        config.setTimeBetweenEvictionRunsMillis(60_000L);

        // Constructor taking ContextSource introduced in Spring LDAP 4.1.
        PooledContextSource pool = new PooledContextSource(target, config);
        pool.setDirContextValidator(new DefaultDirContextValidator());
        return pool;
    }
}
```

The snippet above assumes Spring Boot has already **created an `LdapContextSource` bean** from `spring.ldap.urls` and related properties. Do not add a second `LdapContextSource` for the same directory unnecessarily. According to the Spring Boot documentation, the wrapped `ContextSource` bean needs `@Primary` so the auto-configured `LdapTemplate` selects the pooled source.

**Configuration explanation:**

- `maxTotal=16`: at most 16 contexts active or idle in the pool; tune according to the directory's connection budget.
- `maxTotalPerKey=8`: at most 8 contexts per key (read/write). Read-only and read-write operations can create separate sub-pools.
- `maxIdlePerKey=8`: retain no more than 8 idle contexts per key.
- `maxWaitMillis=2000`, `blockWhenExhausted=true`: when the pool is full, clients wait up to roughly 2 seconds and receive a borrow failure if no context becomes available.
- `testOnBorrow=true`: the validator checks the context before lending; improves reliability at the cost of an extra LDAP request.
- `testWhileIdle=true` **only takes effect** when an eviction/validation task is enabled via `setTimeBetweenEvictionRunsMillis(...)`.
- `DefaultDirContextValidator` runs a lightweight LDAP search by default to verify the context. If the validation base is inaccessible, adjust the base/filter to match directory permissions before concluding connections are broken.

**Setting `maxTotal=16` does not "immediately create 16 connections".** It is an upper bound, not an `initialSize`. The pool allocates contexts on demand and retains or evicts them per configuration.

### Do beans using the pool need to be rewritten?

No. `LdapTemplate` and `LdapRepository` consume a `ContextSource`; once the pooled bean is properly wired in the Spring context, repositories and templates continue using the exact same API. Example:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public final class LdapPeopleLookup {
    private final LdapTemplate template;

    public LdapPeopleLookup(LdapTemplate template) {
        this.template = template;
    }

    public List<String> findNames(String uid) {
        return template.search(
            query().base("ou=people").where("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get()
        );
    }
}
```

`query().base("ou=people")` uses a DN relative to `spring.ldap.base=dc=example,dc=org`. The query builder safely escapes the `uid` **value**. Pooling does not replace your responsibility for validating DNs, `objectClass`, schema, filter injection, or bind permissions.

## 6. Spring LDAP 3.3 / 4.0 example: different constructor

In Spring LDAP 3.3 and 4.0, use `PooledContextSource(PoolConfig)`, then attach the target `ContextSource` via setter.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration(proxyBeanMethods = false)
public class LdapPoolConfiguration {

    @Bean
    @Primary
    PooledContextSource pooledContextSource(LdapContextSource target) {
        PoolConfig config = new PoolConfig();
        config.setMaxTotal(12);
        config.setMaxTotalPerKey(6);
        config.setMaxWaitMillis(2_000L);
        config.setTestOnBorrow(true);

        // API available in Spring LDAP 3.3 and 4.0:
        PooledContextSource pool = new PooledContextSource(config);
        pool.setContextSource(target);
        pool.setDirContextValidator(new DefaultDirContextValidator());
        return pool;
    }
}
```

These two examples are **version-specific alternatives**; do not place two `@Configuration` classes with the same name in the same application. For 4.1 and later, use the two-argument constructor. Check the Javadoc of the exact downloaded artifact when applying an example.

Do not confuse this with a different legacy configuration using:

```java
// Legacy: different package and different Apache Commons Pool version.
// Do not mix with PoolConfig from the pool2 package.
import org.springframework.ldap.pool.factory.PoolingContextSource;
```

`PoolingContextSource` uses setters such as `setMaxActive`, `setMaxWait`, and `setTestOnBorrow`, and depends on Commons Pool 1. `PoolConfig.setMaxTotalPerKey` belongs to **Commons Pool 2** and does not apply directly to the legacy class.

## 7. Pooling with paging controls: use the mutable class when appropriate

If the application only uses repository CRUD and standard `LdapTemplate.search`, `PooledContextSource` may suffice. However, LDAP Simple Paged Results (RFC 2696) and certain special operations use **request controls** on `LdapContext`; the standard `PooledContextSource` wrapper is generally unsuitable for mutating control state.

Spring LDAP provides `MutablePooledContextSource`, which creates a `MutableDelegatingLdapContext` to support scenarios requiring request controls:

```java
import org.springframework.ldap.pool2.factory.MutablePooledContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;
import org.springframework.ldap.core.support.LdapContextSource;

// Spring LDAP 4.1 or later:
PoolConfig config = new PoolConfig();
config.setMaxTotal(12);
config.setMaxTotalPerKey(6);
config.setTestOnBorrow(true);

MutablePooledContextSource pool =
    new MutablePooledContextSource(targetLdapContextSource, config);
pool.setDirContextValidator(new DefaultDirContextValidator());
```

In **Spring LDAP 3.3 or 4.0**, the equivalent syntax is `new MutablePooledContextSource(config)` followed by `pool.setContextSource(targetLdapContextSource)`. The snippet above is an **illustrative method body** that must be placed inside a config/bean method using a passed or initialized `targetLdapContextSource`.

When iterating across pages with RFC 2696:

- Keep the **same search parameters** and pass the **latest cookie** from the server.
- Many directories require the **same physical connection** across the entire sequence, so use `SingleContextSource.doWithSingleContext(...)` or an equivalent mechanism to hold the context for the duration of the paged read.
- Do not confuse `countLimit(N)` with paging. `countLimit` merely caps the results of a single query and does not produce a cookie.
- Request controls carry per-borrower state; **do not let controls or cookies from one request leak into another** when returning the context to the pool.

The [`MutablePooledContextSource`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/MutablePooledContextSource.html) documentation explicitly describes its purpose of supporting paged results and request controls.

## 8. When should you NOT enable pooling?

### 8.1. Authenticating multiple users with different bind credentials

In an application using Spring Security LDAP, there are two very different needs:

- **A fixed service account** for searching or reading groups: pooling can be considered.
- **Per-user login** binding with an individual DN/password: do not share contexts bound as another user in a standard pool.

Spring LDAP explicitly notes that when `PoolingContextSource` wraps a source using an `AuthenticationSource` that varies credentials per thread, the pool may retain a connection created with the first user's identity and reuse it later. This is a **potential security vulnerability**, not just a performance bug.

For `ContextSource.getContext(String principal, String credentials)`, Spring LDAP documents that native JNDI pooling is not used for credential-based authentication calls, preventing changed passwords from continuing to be accepted over an old connection. With Spring Security LDAP, inspect the authentication path carefully and never apply a shared service-account pool to dynamic user binds.

**Rule:** pools are for connections using a **stable service identity**; user authentication flows require dedicated policies aligned with Spring Security and the directory.

### 8.2. StartTLS or mutating connection security state

The Oracle JNDI documentation warns **against using native LDAP pooling** when invoking StartTLS or altering principal/security properties after opening a context: the provider does not track those state transitions to safely isolate connections.

`LdapContextSource.setPooled(true)` enables **native Java LDAP pooling**; Spring LDAP's Javadoc also warns this does not work with connections using a TLS authentication strategy. Never enable it just to work around timeouts while ignoring TLS policy.

With **LDAPS**, the connection is encrypted from the outset. If using Commons Pool 2, verify the truststore/certificates, pool lifecycle, re-initialization after TLS failures, and server settings in integration tests. With **StartTLS**, start **without pooling** initially, and only consider pooling under a specialized configuration proven safe for establishing and resetting TLS state.

**Pooling must never downgrade connection security.** Never switch from `ldaps://` to unencrypted `ldap://` just to make a pool configuration work.

## 9. Enabling native JNDI pooling: know its exact limits

If you decide to use native pooling in a legacy application, you can enable it on an `LdapContextSource` you control:

```java
LdapContextSource source = new LdapContextSource();
source.setUrl("ldap://localhost:389");
source.setBase("dc=example,dc=org");
source.setUserDn("cn=reader,dc=example,dc=org");
source.setPassword(bindPassword);
source.setPooled(true); // JNDI pool; NOT Commons Pool 2.
source.afterPropertiesSet();
```

The snippet above only illustrates **instantiating the source outside the Spring container**; if the source is a Spring bean, Spring invokes lifecycle callbacks and you do not call `afterPropertiesSet()` manually. In Spring Boot, if customizing the auto-configured source or declaring your own bean, check auto-configuration conditions to avoid duplicate beans.

When using JNDI pooling, connection parameters are configured via **JVM system properties** (e.g., `com.sun.jndi.ldap.connect.pool.maxsize`, `com.sun.jndi.ldap.connect.pool.timeout`). They belong to the Java provider's pool mechanism, **not** Spring `PoolConfig`. Because the native pool has limited validation and security state risks, do not choose it for StartTLS or per-user binds.

References: [Oracle — JNDI LDAP Connection Pooling](https://docs.oracle.com/javase/tutorial/jndi/ldap/pool.html), [Spring LDAP — Native Java LDAP Pooling](https://docs.spring.io/spring-ldap/reference/configuration.html).

## 10. Configuring the pool by goals and observability

| Pool 2 property | Purpose | Starting guidance |
| --- | --- | --- |
| `maxTotal` | Total contexts held/borrowed across the pool | Cap according to the server's connection budget; avoid unbounded defaults |
| `maxTotalPerKey` | Maximum contexts per read-only/read-write type | Size according to the total limit and real workload needs |
| `maxIdlePerKey` | How many idle contexts to keep per type | Less than or equal to the total budget |
| `maxWaitMillis` | Wait time for a context when the pool is exhausted | Pick a positive value to prevent requests from hanging indefinitely |
| `blockWhenExhausted` | Wait or fail immediately when the pool is full | Usually enabled alongside a finite `maxWaitMillis` |
| `testOnBorrow` | Validate context before handing to a request | Consider enabling when the server frequently drops idle connections |
| `testWhileIdle` | Validate idle contexts on a schedule | Only works with an eviction task |
| `timeBetweenEvictionRunsMillis` | Interval for running idle checks/eviction | Depends on server timeout and validation overhead |
| `minEvictableIdleTimeMillis` | Idle duration qualifying a context for eviction | Align with LDAP server idle policy |

The values `12`, `16`, and `2_000L` in the examples are strictly to **illustrate mechanics**, not universal performance presets. If the LDAP directory caps each client at 20 connections and your application runs 4 instances, a per-instance pool with `maxTotal=16` can potentially open up to 64 connections — exceeding the limit. Budget across **all replicas**, service accounts, and other consumers.

### Collecting pool metrics

`PooledContextSource` exposes:

```java
System.out.println("active=" + pool.getNumActive());
System.out.println("idle=" + pool.getNumIdle());
System.out.println("waiting=" + pool.getNumWaiters());
System.out.println("activeRead=" + pool.getNumActiveRead());
System.out.println("activeWrite=" + pool.getNumActiveWrite());
```

You can export aggregated metrics through an appropriate observability tool, restricting access and never logging user DNs or passwords. An `active` count climbing near `maxTotal` alongside high `waiting` indicates pool saturation; you must still identify the root cause: slow LDAP queries, server throttling, connection leaks, or `maxTotal` set too low.

`LdapTemplate` normally closes/returns the context after each operation. When using `ContextSource.getReadOnlyContext()` directly, you must close the context inside `finally`; forgetting to close causes a **pool leak**.

```java
import javax.naming.directory.DirContext;
import javax.naming.NamingException;
import org.springframework.ldap.core.ContextSource;

public final class DirectContextExample {

    public void inspect(ContextSource source) throws NamingException {
        DirContext context = source.getReadOnlyContext();
        try {
            // Perform LDAP operation here.
        } finally {
            context.close(); // With a pool wrapper, returns the context to the pool.
        }
    }
}
```

Never store a borrowed context in a singleton field, HTTP session, or cache for use across threads. `DirContext` is generally not designed for concurrent multi-threaded sharing. When running a job that syncs many entries, borrow and return per appropriate unit of work; if you must hold the same connection for paging, enforce an explicit lifetime boundary.

## 11. Test plan for verifying version choice and pool setup

Test against a **dedicated test LDAP server** with valid schema, DNs, `objectClass`, and ACLs. Only enable pooling after non-pooled queries already work properly.

### Required test cases

1. **Build/resolve:** run `mvn dependency:tree` or `dependencyInsight`, verify Spring LDAP, Commons Pool 2, and the matching constructor API. Verify compilation.
2. **Bean wiring:** confirm Spring Boot creates `LdapContextSource` and `LdapTemplate` actually uses the `@Primary PooledContextSource` bean; repositories use the corresponding template.
3. **CRUD:** create/read/update/delete a test entry with valid `@Entry`, `@Id`, `cn`, `sn`, and `inetOrgPerson` schema; schema errors are unrelated to pooling.
4. **Reuse:** run sequential searches and observe `getNumIdle()` grow and get reused; verify active returns to 0 after requests complete.
5. **Concurrency:** execute more concurrent requests than `maxTotal`; observe waiting threads and timeouts; ensure requests never block indefinitely.
6. **LDAP server restart:** while idle contexts exist, restart the test server and query again. Validation and invalidation must discard broken connections instead of failing permanently.
7. **TLS:** verify LDAPS connections, trust chain, hostname, and certificate policy; never disable certificate validation "just to pass tests."
8. **Per-user authentication:** if the system performs user binds, verify it never reuses a context authenticated as another user.
9. **Paged results:** if using RFC 2696 controls, test `MutablePooledContextSource` and `SingleContextSource`; verify request controls/cookies do not leak after returning a context.
10. **Shutdown:** stop the application and verify the pool is destroyed, leaving no context holding connections open indefinitely.

Network and crash scenarios cannot be proven with mocked unit tests alone. An integration test connecting to OpenLDAP, 389 Directory Server, or an equivalent LDAP server will catch timeout, TLS, ACL, and idle-connection bugs far more reliably.

### Distinguishing pool errors from directory errors

| Symptom | Where to check |
| --- | --- |
| `NoClassDefFoundError: org/apache/commons/pool2/...` | Missing `org.apache.commons:commons-pool2` at runtime |
| `NoSuchMethodError` on `PooledContextSource` constructor | Copied Spring LDAP 4.1+ syntax into 3.x/4.0, or a dependency was overridden |
| `NoUniqueBeanDefinitionException: ContextSource` | Both raw source and pool present; need explicit `@Primary`/`@Qualifier` |
| `Failed to borrow DirContext from pool` or timeout | Pool exhausted, context held too long, slow/dead LDAP server, or validation failure |
| Validator flags every context as invalid | Validation base/filter unreadable, missing ACL, or TLS/network error |
| `CommunicationException` after idle periods | Server/firewall/NAT dropping idle sockets; tune validation and idle eviction |
| `AuthenticationException` | Bind account/password/ACL issue; do not resize the pool to fix this |
| `SSLHandshakeException` | CA, hostname, TLS/truststore issue; do not downgrade the protocol |
| Paging with request controls fails | Check `MutablePooledContextSource`, keeping the same connection, and valid cookies |
| `objectClassViolation` or `NameNotFoundException` | Schema, `MUST` attributes, parent/base DN; not a pool error |

## 12. Exercises on choosing an implementation

**Scenario A.** A Spring Boot 3.5 project whose dependency tree shows Spring LDAP 3.3, and the application only performs service-account searches. You want to add pooling with `testOnBorrow` and per-context-type limits.

**Hint:** choose `org.springframework.ldap.pool2.factory.PooledContextSource` and `PoolConfig`; for 3.3 use `new PooledContextSource(config)` followed by `setContextSource(target)`. Add `commons-pool2` if missing from the classpath, and use `@Primary` so the template injects the pool.

**Scenario B.** The project upgrades to Spring LDAP 4.1, having previously used `new PooledContextSource(config)`.

**Hint:** switch to the `new PooledContextSource(target, config)` constructor per the 4.1+ API and remove the legacy setter. After upgrading, verify the dependency tree and integration tests; do not upgrade solely to silence a warning if other libraries are incompatible.

**Scenario C.** The application uses Spring Security to bind under each employee's identity, while a separate service account queries groups.

**Hint:** consider pooling **only for the service-account searches**. Authenticate individual users through the appropriate mechanism without pooling contexts whose identity varies per thread.

**Scenario D.** The application runs paged LDAP searches over 5,000 entries using request controls, but a regular pool wrapper breaks control handling.

**Hint:** inspect the `MutablePooledContextSource` API for your version, ensuring the physical connection is held across the entire page sequence with the latest cookie. Never reuse another user's cookie and never confuse page size with `countLimit`.

## 13. Pre-deployment checklist

- [ ] Identify the **Spring Boot → Spring Data LDAP → Spring LDAP** versions from the BOM and dependency tree.
- [ ] Choose **`PooledContextSource` (Pool 2)** or `PoolingContextSource` (Pool 1) matching the API and dependencies.
- [ ] On Spring LDAP 3.3/4.0 use the `(PoolConfig)` constructor + setter; on 4.1+ use the constructor taking `ContextSource`.
- [ ] Add Commons Pool 2 to the runtime classpath when using `PooledContextSource`.
- [ ] Configure the underlying `LdapContextSource` with valid URL, base DN, credentials, and TLS; mark the pool bean `@Primary` when needed.
- [ ] Ensure the pool reuses connections only for the **intended identity**, preventing authentication leaks across users.
- [ ] Never enable native JNDI pooling for StartTLS; test LDAPS and truststores thoroughly.
- [ ] Cap `maxTotal`, `maxTotalPerKey`, wait time, idle eviction, and pick an ACL-compatible validator.
- [ ] Expose `active`, `idle`, and `waiting` metrics and verify contexts are returned to the pool.
- [ ] If RFC 2696 paging/request controls are needed, evaluate `MutablePooledContextSource` and connection/cookie continuity.
- [ ] Test pool saturation, test LDAP server restarts, TLS, CRUD, and concurrent requests before deploying.

## Official documentation

- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html)
- [Spring LDAP 3.3 — Pooling Support](https://docs.spring.io/spring-ldap/reference/3.3/pooling.html)
- [Spring LDAP — Configuration & native Java LDAP pooling](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — API `PooledContextSource` (Commons Pool 2)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PooledContextSource.html)
- [Spring LDAP — API `MutablePooledContextSource`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/MutablePooledContextSource.html)
- [Spring LDAP — API `PoolConfig`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/PoolConfig.html)
- [Spring LDAP — API `DefaultDirContextValidator`](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/pool2/validation/DefaultDirContextValidator.html)
- [Spring LDAP — API `PoolingContextSource` (Commons Pool 1)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool/factory/PoolingContextSource.html)
- [Spring Boot — LDAP: auto-configured context source, pooling and @Primary](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap)
- [Oracle — LDAP Connection Pooling: limits and StartTLS warning](https://docs.oracle.com/javase/tutorial/jndi/ldap/pool.html)
