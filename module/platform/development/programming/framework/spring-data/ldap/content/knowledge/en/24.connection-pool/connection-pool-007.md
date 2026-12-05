# Evicting Broken Connections and Reacting to `CommunicationException` in an LDAP Pool

## 1. Why does a pool still have connections yet the application reports errors?

In **Spring Data LDAP**, `LdapRepository` and `LdapTemplate` execute lookups, CRUD operations, and entry mapping from a directory. An entry is identified by its **DN** (*Distinguished Name*), has an `objectClass`, and holds schema-valid attributes. The connection layer sits underneath the repository: Spring LDAP uses `ContextSource` to acquire a JNDI `DirContext`/`LdapContext` and communicate with the LDAP server.

To reduce repeated connection setup and bind costs, an application can use an **LDAP connection pool**. However, a `DirContext` that worked earlier is not guaranteed to remain usable after several minutes of sitting idle. In practice, any of the following can happen:

- A firewall, load balancer, or NAT closes idle TCP connections.
- The LDAP server restarts, fails over, or actively closes sessions.
- The network path drops while a Search/Modify is in flight.
- DNS or server addresses change between deployments.
- Credentials, account policies, or TLS configurations change.
- A process holds a context longer than the lifecycle the pool expects.

At that point, the pool may hold **idle contexts**, yet the next operation discovers the socket is dead and throws `CommunicationException`.

This lesson focuses on two distinct responsibilities:

1. **Connection management:** detecting and **evicting unreliable `DirContext` instances**, preventing broken contexts from returning to the idle queue to serve future requests.
2. **Business-level handling:** properly handling the outcome of the failed operation, including timeouts, bounded retries, idempotency, and scenarios where **it is unknown whether the LDAP server persisted the write**.

> **Core principle:** Evicting a broken connection gives the next borrow a chance to obtain a healthy connection. It does **not** prove the previous operation failed on the server, and it does **not** mean every write operation is safe to replay automatically.

### Learning objectives

After this lesson, you will be able to:

- Explain the `ContextSource` → pool → `LdapTemplate`/repository → JNDI → LDAP server lifecycle.
- Distinguish `javax.naming.CommunicationException` from `org.springframework.ldap.CommunicationException`.
- Configure a Commons Pool 2-based `PooledContextSource` with automatic faulty-context eviction and connection validation.
- Understand the differences between `testOnBorrow`, `testOnReturn`, `testWhileIdle`, and timeouts.
- Decide when to retry a **Search/Lookup**, and when you must **reconcile state** before retrying CRUD writes.
- Design tests with connection drops, server restarts, and active/idle context observation without leaking sensitive data.

## 2. Where the pool sits in the Spring Data LDAP architecture

A Spring Boot application may have the following call chain:

~~~mermaid
flowchart TD
    A["REST API / Batch / Service"] --> B["LdapRepository proxy"]
    A --> C["LdapTemplate"]
    B --> C
    C --> D["Pooled ContextSource"]
    D --> E{"Borrow DirContext"}
    E --> F["Pool: idle / active / validation"]
    F --> G["Underlying LdapContextSource"]
    G --> H["JNDI LDAP provider"]
    H --> I["LDAP server: Search / Modify / Add / Delete"]
    I --> H
    H --> F
    F --> J["Return if healthy, invalidate if broken"]
~~~

Each layer has a distinct responsibility:

| Component | Responsibility | Does not guarantee on its own |
| --- | --- | --- |
| `LdapRepository` | Repository CRUD, query methods, ODM mapping | Does not provide immortal connections or multi-entry transactions |
| `LdapTemplate` | Invokes LDAP operations, manages context/callbacks, translates exceptions | Does not automatically replay unsafe writes |
| `ContextSource` | Issues contexts configured with URL/base DN/bind identity | Does not guarantee the server is always up |
| `PooledContextSource` | Lends, reclaims, validates, and evicts broken contexts | Does not know whether business state committed |
| JNDI `DirContext` | Executes LDAP operations via connection and provider | Not a Java object immune to network failures |
| LDAP server | Enforces schema, ACLs, limits, and entry state | Does not guarantee universal idempotency for Add/Modify/Delete |

If the base DN is configured as `dc=example,dc=org`, the repository can read `uid=alice,ou=people`. Yet the pool **does not change DNs**, LDAP filters, or access permissions: it only changes how an operation acquires and returns connections.

### 2.1. Connection state vs. LDAP entry state

Suppose a service is updating Alice's `mail`:

~~~text
DN: uid=alice,ou=people,dc=example,dc=org

Before operation:
  mail: old@example.org

Modify request:
  REPLACE mail -> new@example.org
~~~

If the socket drops while waiting for the response, two scenarios look identical to the client:

- **Scenario A:** The request never reached the server; `mail` is unchanged.
- **Scenario B:** The server updated `mail` successfully, but the response was lost.

Both produce a communication error. Thus, even after the pool evicts the broken context, the application **still does not know the business state**. You must re-read or use a reconciliation mechanism before deciding to replay a write.

## 3. At which layer does `CommunicationException` appear?

### 3.1. JNDI exception vs. Spring LDAP exception

JNDI uses:

~~~java
javax.naming.CommunicationException
~~~

Spring LDAP has a mirrored runtime exception:

~~~java
org.springframework.ldap.CommunicationException
~~~

In a typical call path, `LdapTemplate` translates JNDI exceptions into Spring LDAP's exception hierarchy. Therefore, services using `LdapTemplate` or repositories usually catch **`org.springframework.ldap.CommunicationException`**, while the pooling layer inspecting errors on the **underlying `DirContext`** sees **`javax.naming.CommunicationException`**.

~~~text
Socket read/write error
  -> JNDI DirContext throws javax.naming.CommunicationException
  -> Pool wrapper observes context error and marks it broken
  -> LdapTemplate translates error to Spring LDAP exception
  -> Repository/Service receives org.springframework.ldap.CommunicationException
~~~

This is the typical flow, not a promise that every network error travels the exact same path. When an error occurs **while borrowing or creating a context**, the application may also see `DataAccessResourceFailureException`, timeout exceptions, or other wrapped exceptions. When diagnosing, record **both the outermost exception type and the root cause**, avoiding assumptions from a single class name.

Example of catching the error in a service:

~~~java
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.core.LdapTemplate;

public final class DirectoryReader {

    private final LdapTemplate ldapTemplate;

    public DirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String readCommonName() {
        try {
            return ldapTemplate.lookup(
                "uid=alice,ou=people",
                new String[] {"cn"},
                attributes -> {
                    var cn = attributes.get("cn");
                    return cn == null ? null : (String) cn.get();
                }
            );
        } catch (CommunicationException ex) {
            // Log controlled operational metadata and propagate error to caller.
            // Never treat this as "entry does not exist".
            throw ex;
        }
    }
}
~~~

The example above **does not retry automatically**. It highlights the distinction between a communication failure and a valid empty Search result.

### 3.2. Not every LDAP exception means a broken connection

| Symptom | Typical nature | Should it be treated as a broken context? |
| --- | --- | --- |
| JNDI `CommunicationException` | Network/connection communication failure | **Yes**, evicting the context is the standard pool action |
| LDAP `invalidCredentials` (49) | Bind DN/password or account state | Not by default; fix credentials/policy |
| LDAP `insufficientAccessRights` (50) | ACL denied Search/Modify | No; never retry with an admin account |
| LDAP `noSuchObject` (32) | DN or search base missing/invisible | No; verify DN/schema/scope |
| LDAP `objectClassViolation` (65) | Entry violates schema | No; fix data/`objectClass` |
| LDAP `unavailable` (52) | Server refused or not ready | Classify and inspect; not necessarily all contexts broken |
| LDAP `busy` (51) | Server overloaded | Backoff and throttle load; not necessarily a dead socket |
| SSL handshake/PKIX error | Truststore, CA, hostname, TLS protocol | Do not loop endlessly; fix security config |
| Pool borrow timeout | Active contexts exhausted or leaked | Check pool saturation/leaks; do not assume LDAP server disconnected |
| ODM parse/mapping error | `@Entry`, `@Attribute`, conversion | No; fix mapping, do not reset the pool |

The pool should classify **transport-layer connection errors** rather than wiping out every connection whenever the application fails to find an entry. Conversely, business logic must never treat a `CommunicationException` as an empty list, as doing so can mask an LDAP outage affecting authorization.

## 4. How does the pool evict broken connections?

### 4.1. Borrow → use → return or invalidate

~~~mermaid
stateDiagram-v2
    [*] --> New: Pool creates context
    New --> Idle: Initialization succeeds
    Idle --> Validation: Borrow + testOnBorrow
    Validation --> Active: Valid
    Validation --> Invalid: Validation fails
    Active --> Idle: close() and context is healthy
    Active --> Invalid: Communication error classified as non-transient
    Idle --> Invalid: Eviction / validation while idle
    Invalid --> Closed: Pool evicts and closes connection
    Closed --> New: Next borrow creates new
~~~

With a pool, the application receives a **`DirContext` wrapper**. When `LdapTemplate` finishes the operation and releases the context, the wrapper **returns the context to the pool** if it is still valid. For a context marked as broken, the pool **will not place it back into the valid idle queue**.

Two common pitfalls:

1. `close()` on a **pooled wrapper** normally means **return the object to the pool**, not always close the physical socket.
2. `close()` after an error recognized by the pool can trigger **discard/physical close** instead of reuse.

Do not forcibly close the underlying physical connection via an out-of-band API without understanding pool mechanics, and never omit `close()` thinking "the pool handles it": forgetting to return contexts **leaks active contexts**.

### 4.2. `nonTransientExceptions`: evict immediately without waiting for validation

Spring LDAP provides `PoolingContextSource` (legacy Commons Pool) and `PooledContextSource` (Commons Pool 2). These classes let you configure **`nonTransientExceptions`**: if an operation on a pooled `DirContext` throws an exception in this set, the wrapper considers the context non-reusable.

Per Spring LDAP documentation, **`javax.naming.CommunicationException`** is included by default. This is *eager invalidation*:

~~~text
context.search(...) -> javax.naming.CommunicationException
        |
        v
Pool wrapper marks context FAILED
        |
        v
LdapTemplate releases context
        |
        v
Broken context is evicted, not returned to idle queue
~~~

This means you **do not need manual `catch` blocks on every repository method to "delete dead sockets"** when the pool and call path are wired properly. However:

- Detection applies only to exceptions that **the pooled wrapper actually observes**.
- A connection can die **while idle** without throwing an exception yet; combine this with validation.
- If the application holds contexts outside `LdapTemplate`, it must execute proper lifecycle/`close()` handling.
- Depending on the JDK/provider version, some failures may surface under different exception classes; expand `nonTransientExceptions` only with **evidence and tests**.
- Never blindly configure every `NamingException` as non-transient, since schema/ACL errors do not mean the connection is unusable.

### 4.3. Why not rely solely on an `isRunning()`/TCP probe?

An open TCP port does not prove that:

- The LDAP session is bound with the right identity.
- The pooled context still holds sufficient permissions.
- The server can execute a Search within the expected timeout.
- The data/schema or base branch is available.
- The TLS certificate is trusted and the session has not expired.

Checking the health of **a small LDAP operation** generally provides a stronger signal than checking only a network port.

## 5. Choosing the pool type: JDK native or Spring LDAP?

The Java JNDI LDAP provider has internal pooling, while Spring LDAP provides pooling at the `ContextSource` layer.

| Criterion | JNDI native pooling | Spring LDAP pooling |
| --- | --- | --- |
| Enabled via | JNDI properties and `AbstractContextSource.setPooled(true)` | Wrapping a `ContextSource` in a pooled context source |
| Configuration scope | Largely JVM system properties | Configurable per `ContextSource` |
| Validation on borrow | Limited customization | `testOnBorrow` via `DirContextValidator` |
| Idle checks | Limited control | `testWhileIdle`, eviction interval |
| Eviction on error | Depends on JNDI/provider | Supports `nonTransientExceptions` policy |
| Pool observability | Limited by provider | Active/idle/waiters with Pool 2 |
| TLS/StartTLS | Significant compatibility limitations | Still requires verifying TLS config and lifecycle |

Spring LDAP's documentation notes that `AbstractContextSource.setPooled(true)` enables **native Java LDAP pooling**, which defaults to `false` and is unsuitable for the TLS configurations documented there. When validation and maintenance are required, **Spring LDAP `PooledContextSource`** is generally preferred and should be tested against your actual version.

**Do not enable both pooling mechanisms unknowingly.** Nesting one pool inside another makes lifetime, context validation, credential rotation, and open connection counts hard to predict. When using Spring LDAP pooling, keep `setPooled(false)` on the underlying `LdapContextSource` unless you have a specifically verified design.

### 5.1. Commons Pool 1 and Commons Pool 2 have different APIs

Two packages look very similar:

~~~java
// Legacy Spring LDAP pooling, based on Commons Pool 1:
org.springframework.ldap.pool.factory.PoolingContextSource

// Spring LDAP pooling based on Commons Pool 2:
org.springframework.ldap.pool2.factory.PooledContextSource
org.springframework.ldap.pool2.factory.PoolConfig
~~~

Configuration setters **are not identical**. For example:

- Legacy `PoolingContextSource` has setters like `setMaxActive(...)` and `setTestOnBorrow(...)`.
- `PooledContextSource` uses **`PoolConfig`** with `setMaxTotalPerKey(...)`, `setMaxWaitMillis(...)`, `setTestOnBorrow(...)`, etc.

Do not copy configuration code verbatim from one package to the other. This lesson uses **Commons Pool 2** in the Java configuration section.

## 6. Configuring Spring Boot + `PooledContextSource` + validation

Suppose the test/production LDAP directory has naming context `dc=example,dc=org`, users under `ou=people`, and a bind identity with appropriate permissions.

### 6.1. Dependencies and connection properties

In Gradle Kotlin DSL, with compatible Spring LDAP/Boot versions:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")

    // Spring LDAP pool2 based on Apache Commons Pool 2.
    implementation("org.apache.commons:commons-pool2")
}
~~~

Verify that the `org.springframework.ldap.pool2` package exists in your Spring LDAP version and that the Commons Pool 2 version aligns with your dependency management. Do not hardcode an arbitrary version when the project already uses the Spring Boot BOM.

Example `application.yml`:

~~~yaml
spring:
  ldap:
    urls: "${LDAP_URL:ldaps://ldap.example.org:636}"
    base: "${LDAP_BASE_DN:dc=example,dc=org}"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
~~~

Never put real passwords in source code or committed files. Credential delivery must match the runtime environment's secret store.

### 6.2. Illustrative Java bean configuration

This configuration **explicitly creates** the raw `LdapContextSource`, the pool, and `LdapTemplate` to avoid any ambiguity about which bean uses the pool:

~~~java
import java.util.HashMap;
import java.util.Map;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.factory.PooledContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration(proxyBeanMethods = false)
public class LdapPoolingConfiguration {

    @Bean("rawLdapContextSource")
    LdapContextSource rawLdapContextSource(
            @Value("${spring.ldap.urls}") String ldapUrl,
            @Value("${spring.ldap.base}") String baseDn,
            @Value("${spring.ldap.username}") String bindDn,
            @Value("${spring.ldap.password}") String bindPassword) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(ldapUrl);
        source.setBase(baseDn);
        source.setUserDn(bindDn);
        source.setPassword(bindPassword);

        // Avoid accidentally using native JNDI pooling inside Spring pool.
        source.setPooled(false);

        Map<String, Object> environment = new HashMap<>();
        environment.put(
            "com.sun.jndi.ldap.connect.timeout", "3000"
        );
        environment.put(
            "com.sun.jndi.ldap.read.timeout", "5000"
        );
        source.setBaseEnvironmentProperties(environment);

        return source;
    }

    @Bean("pooledContextSource")
    @Primary
    PooledContextSource pooledContextSource(
            @Qualifier("rawLdapContextSource")
            LdapContextSource rawContextSource) {

        PoolConfig config = new PoolConfig();

        // Illustrative parameters; must load-test before finalizing.
        config.setMaxTotal(16);
        config.setMaxTotalPerKey(8);
        config.setMaxIdlePerKey(4);
        config.setMinIdlePerKey(0);
        config.setMaxWaitMillis(2000);
        config.setBlockWhenExhausted(true);

        // Detect dead connections before handing to application.
        config.setTestOnBorrow(true);
        config.setTestWhileIdle(true);
        config.setTimeBetweenEvictionRunsMillis(30_000);
        config.setMinEvictableIdleTimeMillis(120_000);

        PooledContextSource pooled = new PooledContextSource(config);
        pooled.setContextSource(rawContextSource);
        pooled.setDirContextValidator(
            new DefaultDirContextValidator()
        );

        // Already treats JNDI CommunicationException as non-transient by default.
        // No need to override nonTransientExceptions without a specific reason.
        return pooled;
    }

    @Bean("ldapTemplate")
    LdapTemplate ldapTemplate(
            @Qualifier("pooledContextSource")
            ContextSource contextSource) {

        return new LdapTemplate(contextSource);
    }
}
~~~

**Explanation of configuration choices:**

1. `LdapContextSource` is the **underlying** connection source with native JNDI pooling disabled.
2. `PooledContextSource` wraps it and manages borrowed/idle contexts via Commons Pool 2.
3. `@Primary` supports by-type injection when multiple `ContextSource` beans exist; `@Qualifier` selects a specific bean explicitly.
4. The `ldapTemplate` bean is built **on the pooled context source**, so repositories using that same template bean (when Spring Data LDAP is wired accordingly) also use the pool.
5. `DefaultDirContextValidator` runs a small LDAP check whenever validation is enabled.
6. `setMaxWaitMillis(2000)` caps **waiting for an available context in the pool**, not the duration of an LDAP Search.
7. `connect.timeout` and `read.timeout` are **JNDI LDAP provider environment properties** applying to connection establishment and response waiting respectively; verify them on your target JDK/provider.
8. Values for `maxTotal`, `maxTotalPerKey`, `maxIdlePerKey`, intervals, and timeouts are illustrative only, not universal recommendations for every workload.

**What to check with Spring Boot:** manually declaring `ContextSource`/`LdapTemplate` can cause parts of auto-configuration to **back off**. If repositories do not pick up this `"ldapTemplate"` bean, check bean names, `@EnableLdapRepositories(ldapTemplateRef="ldapTemplate")` when needed, package scanning, and other custom configs. Never leave two `LdapTemplate` beans targeting different directories without `@Qualifier`.

The Java snippet assumes the project already has matching versions of Spring Data LDAP and pool2 classes; otherwise adjust dependencies/versions via the BOM rather than tweaking imports arbitrarily just to "make it compile."

## 7. `testOnBorrow`, `testOnReturn`, and `testWhileIdle`

A pool can validate connections at three points:

| Mechanism | When does it check? | Benefit | Cost/limitation |
| --- | --- | --- | --- |
| `testOnBorrow` | Before lending the context for an operation | Evicts dead idle contexts before Search | Adds an LDAP round-trip on each validated borrow |
| `testOnReturn` | When the context is returned to the pool | Detects errors before storing in idle | Adds return overhead; does not replace eager invalidation |
| `testWhileIdle` | During scheduled idle check runs | Gradually cleans up contexts killed by server/network timeouts | Does not guarantee immediate detection right before borrow |
| `testOnCreate` (Pool 2) | Right after a context is created | Ensures newly created contexts pass validation | Increases context creation time |

**Commonly sensible combination:** `testOnBorrow=true` to minimize stale connections hitting the first request after idle, and `testWhileIdle=true` to prune idle contexts before traffic returns. You can evaluate `testOnReturn` based on load measurements, though enabling every flag is not automatically better.

### 7.1. What does `DefaultDirContextValidator` actually do?

According to Spring LDAP documentation, the default validator runs a **lightweight LDAP Search** with:

- An empty base relative to the context.
- A filter similar to `(objectClass=*)`.
- Result limit of one entry, minimal attributes.
- A short timeout via the validator's `SearchControls`.

Receiving an entry or valid response is treated as valid; an exception or empty result can cause validation to fail.

**A validation check is not a CRUD permission test.** It only verifies the context can still interact with the directory under the validation criteria. Pay close attention to:

- The base DN must exist and the service account must be **allowed to search/read** where the validator checks.
- If ACLs forbid reading the base entry, validation can report **false negatives** even when business queries on another OU succeed.
- A passing short Search **does not guarantee** the next operation will succeed; the connection could drop immediately after validation.
- Servers with referrals or specialized schemas may require a custom validator.

Never "fix" false negatives by granting the application account full directory admin privileges. Instead, adjust the validation base/filter to read **an authorized health entry**, or grant minimal approved read access.

### 7.2. Tuning the eviction interval to your infrastructure

Suppose the load balancer drops idle connections after 5 minutes while the pool retains them up to 30 minutes. Without validation, dead connections can linger in the idle queue for a long time.

Options:

- `testWhileIdle` paired with an eviction interval shorter than the known idle timeout.
- `testOnBorrow` to validate right before a request.
- A reasonable `minEvictableIdleTimeMillis` so contexts do not stay idle too long.
- Lowering the idle context count when traffic is bursty or irregular.

Never set the evictor to run continuously at tiny intervals: that generates excessive validation LDAP Searches, increases directory load, and can worsen issues. Tune parameters using **latency, concurrency, network idle timeouts, server limits, and pod count**.

## 8. Three timeout layers that must be distinguished

A single `LdapRepository.findById(Name)` call can wait across multiple layers.

~~~mermaid
flowchart LR
    A["Call repository"] --> B["Wait to borrow context from pool"]
    B --> C["Create TCP/TLS/bind if needed"]
    C --> D["LDAP Search/Lookup/Modify"]
    D --> E["Process entry and return context"]
~~~

| Timeout | Where is it typically configured? | Meaning |
| --- | --- | --- |
| **Pool borrow wait** | `PoolConfig.setMaxWaitMillis(...)` | Waiting for a free context when the pool hits its limit |
| **Connect timeout** | `com.sun.jndi.ldap.connect.timeout` | JNDI LDAP connection setup duration; verify overall TLS/bind behavior in your environment |
| **Read timeout** | `com.sun.jndi.ldap.read.timeout` | Waiting for an LDAP response per the JNDI provider |
| **SearchControls time limit** | `SearchControls.setTimeLimit(...)` or query builder | Limits search duration at the Search layer; does not replace network timeouts |
| **Business deadline** | Controller/service/batch runner | Overall time budget for a request or batch |

Example:

~~~text
Pool borrow wait:        2 s
Connect timeout:         3 s
LDAP read timeout:       5 s
Business deadline:       8 s
~~~

Do not mechanically add numbers into an SLA; a request may reuse an existing context or create a new one, and may incur validation and retries. A retry chain can blow past the deadline without an **end-to-end** budget.

When the pool is exhausted, the exception **is not necessarily `CommunicationException`**; it may be an acquire failure/`DataAccessResourceFailureException` or a Commons Pool exception. Never handle "pool exhausted" with an infinite retry loop, which piles up waiting requests and overwhelms downstream services.

### 8.1. Why raising pool size cannot fix a network outage

When the LDAP server is unreachable, raising `maxTotal` from 16 to 160 only causes **more new connections to fail simultaneously**, increasing timeouts, file descriptors, CPU, and blocked threads. Distinguish:

- **Saturation from legitimate traffic:** active stays high, waiting climbs, LDAP latency steady.
- **Context leak:** active grows and does not fall when requests finish.
- **Network/server outage:** communication errors spike, validators fail, new connection failure rate is high.

Each of the three cases requires a different remediation; none can be universally solved by turning up pool size.

## 9. Retrying at the right layer: reads may retry, writes need reconciliation

### 9.1. Classifying operations

| Operation | Automatic retry allowed? | Notes |
| --- | --- | --- |
| `lookup`/`findById` | **Conditionally**, bounded retries | Read operation; may still read newer state on another replica |
| Search with safe filter | **Conditionally** | Bound time, size, and attempts; never treat errors as empty results |
| LDAP Compare | **Conditionally** | Does not mutate state, though dependent on state and ACLs |
| `Add` | **Never blindly retry** | Server may have created the entry; second try returns `entryAlreadyExists` |
| `Modify` | **Never blindly retry** | Server may have applied it; `ADD_ATTRIBUTE` may fail on repeat |
| `Delete` | **Never blindly retry** | Server may have deleted it; second try returns `noSuchObject` |
| `ModifyDN`/rename | **Never blindly retry** | Old/new DN may have changed; references need reconciliation |
| Multi-entry or group updates | **Needs idempotent/compensation workflow** | No built-in multi-entry transactions |
| Paged Results with cookie | **Do not resume blindly on a new connection** | Cookie may be invalid if the connection/server changes |

**A read retry** does not "recover lost packets." It issues a fresh Search over a new or newly validated context. Results can differ if the directory changed or replication lags.

### 9.2. Example of a bounded read retry on exception

This Java example intentionally retries **only a read-only lookup** at most twice upon receiving **Spring LDAP `CommunicationException`**:

~~~java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.core.LdapTemplate;

public final class RetryingDirectoryLookup {

    private final LdapTemplate ldapTemplate;

    public RetryingDirectoryLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String readCn(String uid) throws Exception {
        Name dn = org.springframework.ldap.support.LdapNameBuilder
            .newInstance("ou=people")
            .add("uid", uid)
            .build();

        for (int attempt = 1; attempt <= 2; attempt++) {
            try {
                return ldapTemplate.lookup(
                    dn,
                    new String[] {"cn"},
                    attrs -> {
                        var cn = attrs.get("cn");
                        return cn == null ? null : (String) cn.get();
                    }
                );
            } catch (CommunicationException ex) {
                if (attempt == 2) {
                    throw ex;
                }

                // Tiny backoff for illustration; in real systems
                // use Retry/Circuit Breaker with jitter + deadline.
                try {
                    Thread.sleep(150L);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(
                        "Lookup interrupted while waiting to retry", interrupted
                    );
                }
            }
        }

        throw new AssertionError("Unreachable retry loop");
    }
}
~~~

**Scope of this example:**

- The code performs a **read** via `LdapTemplate` and never retries Add/Modify/Delete.
- `LdapNameBuilder` constructs the DN safely; `uid` is DN data, not a raw LDAP filter.
- A `CommunicationException` on the first read is allowed to **propagate through `LdapTemplate`'s context release path**; the pool evicts the broken connection per policy.
- The subsequent read **borrows a new/healthy context** from the pool, though it can still fail during an LDAP server outage.
- `Thread.sleep` is only for illustrating backoff; avoid blocking too many request threads in high-concurrency apps.
- Production systems must bound retries by **deadline**, add jitter, circuit breakers, rate limiting, and proper interruption handling (`InterruptedException`).

**Never catch generic `Exception` and retry everything.** Schema, ACL, credential, or parsing errors will not resolve by replaying the same request.

### 9.3. Write timeout: distinguishing the "unknown" state

Suppose we execute:

~~~java
ldapTemplate.modifyAttributes(
    "uid=alice,ou=people",
    new ModificationItem[] {
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", "new@example.org")
        )
    }
);
~~~

If a `CommunicationException` occurs, the client does not know whether the server applied the Modify. A safer approach:

1. **Mark the outcome as unknown**, claiming neither success nor failure.
2. Let the pool evict the faulty context and acquire a healthy context on the next access.
3. **Re-read the exact entry** with an authorized bind identity; note that read-after-write may lag on replicas.
4. Compare the observed state against the **target state** and sync policy.
5. If the target state is already reached, the business request can be considered complete without resending.
6. If not reached or unreadable with certainty, apply controlled retry, assertion/conditional update mechanisms, or route to a reconciliation queue.
7. Record audit/trace logs keyed by request ID, **never logging passwords or sensitive data**.

A `REPLACE_ATTRIBUTE` with the same value may yield a similar end state if executed twice; however, never generalize that all **side effects** and LDAP commands are idempotent. `ADD_ATTRIBUTE`, group membership edits, renames, multi-entry workflows, and downstream events carry different risks.

**Pool recovery** and **business reconciliation** are two separate steps, even when both occur inside one request.

## 10. Repository CRUD, failures, and consistency

In Spring Data LDAP, an ODM entity may be declared as:

~~~java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public void setDn(Name value) { dn = value; }

    public String getUid() { return uid; }
    public void setUid(String value) { uid = value; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String value) { commonName = value; }

    public String getSurname() { return surname; }
    public void setSurname(String value) { surname = value; }
}
~~~

Repository:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
}
~~~

When calling:

~~~java
var person = repository.findById(
    new javax.naming.ldap.LdapName("uid=alice,ou=people")
);
~~~

the repository uses Spring LDAP infrastructure, so the **broken-context handling and read-retry principles** in this lesson still apply.

However, distinguish carefully:

- `findById` is a **DN lookup**, not a directory-wide search by `uid`.
- `save(entity)` creates or updates an entry based on DN state and mapping; it is not a generic SQL upsert.
- `deleteById` does not automatically clean up group references (`member`, `uniqueMember`).
- `saveAll` does not automatically provide multi-entry transactions.
- If a `save` fails due to communication, you cannot be sure whether the entry was added/modified.
- When the directory has replicas, searching another node right after a write may return stale data due to replication lag.

**Never turn a communication failure into `Optional.empty()` or `false` for `existsById`.** In an LDAP group authorization check, a network failure must never be interpreted as "valid user, proceed", and an authorization check failure must obey a fail-safe policy.

## 11. Special pooling edge cases to watch out for

### 11.1. Service-account pools vs. per-user authentication

`PooledContextSource` assumes read-only contexts share the same environment/bind identity, and likewise for read-write contexts. If an `AuthenticationSource` changes DN/password per user request, a shared pool can **accidentally reuse the first user's context for someone else**.

Unsafe design example:

~~~text
Alice's HTTP request -> bind Alice's credentials -> borrow context
Bob's HTTP request   -> bind Bob's credentials   -> reuse Alice's context?
~~~

Never wrap an `LdapContextSource` using a **per-user dynamic `AuthenticationSource`** in a shared pool without a proper credential-isolation mechanism supported by the library. Spring LDAP explicitly documents this limitation in its pooling guide.

For a fixed service account performing directory searches/reads, pooling is appropriate. For **end-user authentication**, use a proper LDAP authentication / Spring Security mechanism ensuring every credential is verified independently without reusing another user's session.

### 11.2. Read-only and read-write contexts

`ContextSource` provides:

~~~java
getReadOnlyContext()
getReadWriteContext()
getContext(principal, credentials)
~~~

The pool can maintain separate context counts per **read-only/read-write key**, but remember:

- `getReadOnlyContext()` does not create a new ACL on the server; actual permissions depend on the **bind account**.
- If the same service account holds write rights, a read-only context API does not guarantee writes are rejected.
- Pool read/write separation **does not isolate credentials** when both rely on the same configuration.
- Validation checks must align with context type and ACL policies.

Spring LDAP's `ContextSource.getContext(principal, credentials)` is intended for explicit-identity authentication and bypasses native JNDI pooling per API docs. Never infer end-user credential validity from a service bind result.

### 11.3. LDAP controls and Paged Results cookies

When reading multiple pages with **Simple Paged Results Control** (RFC 2696), the server-issued cookie may require the **same underlying LDAP connection** across the page sequence.

Faulty mental model:

~~~text
Search page 1 via connection A -> cookie X
Connection A fails, pool evicts A
Search page 2 via connection B -> sends cookie X
=> Cannot assume cookie X is still valid
~~~

If the connection drops mid-sequence, the safer approach is to **abort the current paging sequence** and restart from the beginning, applying idempotency/reconciliation when processing batches.

Spring LDAP offers `SingleContextSource.doWithSingleContext(...)` to hold the same connection across the paging sequence inside a callback. When combining pooling with LDAP controls, verify the API/implementation for your exact version. Spring LDAP provides **`MutablePooledContextSource`** (Commons Pool 2) for scenarios needing mutable request controls such as paging; never assume every `PooledContextSource` wrapper supports setting controls like a raw `LdapContext`.

**Note:** Holding the same connection does not turn paging into a snapshot transaction. If the directory mutates between pages, results can still contain duplicates or miss entries depending on the server.

### 11.4. LDAPS and StartTLS

- **LDAPS** typically uses `ldaps://host:636`, establishing TLS immediately when opening the socket.
- **StartTLS** upgrades an LDAP connection prior to binding; an `ldap://` URL **does not enable** StartTLS on its own.
- Native JNDI pooling has TLS limitations; do not set `setPooled(true)` as a blanket "optimization" for TLS connections.
- With Spring LDAP pooling, you must still verify certificates, truststores, hostnames, ciphers/policies, and the TLS lifecycle work properly.
- If a request alters TLS/bind state or request controls on a context, verify that state is **properly reset** before returning the context to the pool, or use an unpooled connection for that case.

**Never disable certificate verification** or use a trust-all `TrustManager` to reduce connection errors. A `CommunicationException` caused by trust/handshake errors must be fixed in TLS configuration, not by endless retries.

### 11.5. Service account password rotation

A pool already bound with old credentials can keep connections active even after a secret rotates. Updating an environment variable or config value does not automatically cause existing contexts to **rebind**.

When rotating credentials:

1. Prepare the new secret/change and an approved cutover window.
2. Ensure `LdapContextSource` picks up the new configuration via **bean recreation/rollout** or a designed rotation mechanism.
3. Evict or drain old contexts per pool lifecycle management.
4. Verify bind/search with the new credentials before serving production traffic.
5. Revoke old credentials per policy and monitor authentication error metrics.

Never try to treat `invalidCredentials` as `CommunicationException` or keep sessions alive indefinitely on old credentials to bypass rotation.

## 12. Observing the pool: measure more than successful Search counts

With Commons Pool 2's `PooledContextSource`, you can collect:

~~~java
int active = pooledContextSource.getNumActive();
int idle = pooledContextSource.getNumIdle();
int waiters = pooledContextSource.getNumWaiters();

int activeRead = pooledContextSource.getNumActiveRead();
int activeWrite = pooledContextSource.getNumActiveWrite();
~~~

This example belongs **inside a bean/monitor with a reference to the injected `PooledContextSource`**; never expose a public controller endpoint broadcasting connection counts to arbitrary users.

Useful metrics:

| Metric | How to read it | Alert when |
| --- | --- | --- |
| `active` | Currently borrowed contexts | Approaches limit and stays unusually high |
| `idle` | Ready contexts in the pool | High for long periods despite low traffic, or drops abnormally |
| `waiters` | Threads waiting to borrow a context | Rises alongside API latency |
| Validation failure count | Invalid idle/borrow connections | Spikes after network changes or restarts |
| `CommunicationException` rate | Failed LDAP communications | Rises across multiple pods/servers |
| Connect/read timeout rate | Unable to connect/read within limits | Spikes per endpoint, AZ, or network segment |
| Pool borrow latency | How long acquiring a context takes | Rises during saturation or slow validators |
| LDAP operation latency | Actual Search/Modify duration | Rises due to server/load/queries |
| JVM threads/FDs | Process resources | Grows without dropping, indicating a context leak |

**Note:** Spring LDAP's pool exposes counters for active/idle/waiters, but validation failures, latencies, and per-exception rates may require additional instrumentation via Micrometer/JMX/logs. Do not claim all metrics are exported to Actuator automatically.

### 12.1. Distinguishing three incident patterns on dashboards

**Pool exhaustion from load:**

~~~text
active = maxTotal
idle   = 0
waiters increasing
communication errors low
LDAP latency increasing or steady high
~~~

**Stale connections after idle:**

~~~text
high idle before peak hours
first request after idle hits CommunicationException
invalidated contexts increase
next request via new context may succeed
~~~

**Actual directory outage:**

~~~text
communication/timeouts surge together
new connections fail
validation fails
retries also fail
circuit breaker must protect server and request threads
~~~

These patterns are **diagnostic signals**, not automated fault-detection algorithms. Combine them with server logs, network telemetry, DNS/LB health, and retry policies.

## 13. Testing recovery after broken connections

Mocked repository unit tests **cannot prove** the pool actually evicts dead sockets. To verify it, you need a real LDAP server in the test environment: an embedded LDAP server or container with fault-injectable networking.

### 13.1. Basic integration test with a configured pool

Suppose the test directory has `dc=example,dc=org` and `ou=people`. You can verify:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.pool2.factory.PooledContextSource;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class LdapPoolSmokeIT {

    @Autowired
    LdapTemplate ldapTemplate;

    @Autowired
    PooledContextSource pool;

    @Test
    void readWorksAndContextReturnsToPool() {
        String dc = ldapTemplate.lookup(
            "",
            new String[] {"dc"},
            attrs -> String.valueOf(attrs.get("dc").get())
        );

        assertThat(dc).isEqualTo("example");

        // With single-threaded test and no other LDAP requests:
        assertThat(pool.getNumActive()).isZero();
        assertThat(pool.getNumIdle()).isGreaterThanOrEqualTo(0);
    }
}
~~~

This test only proves **Spring LDAP uses the pooled context source and releases the context after lookup**; it does not prove faulty-context eviction. The test environment must configure `LdapPoolingConfiguration` and provide the root entry; if an embedded server creates the root automatically, do not load it twice in an LDIF fixture.

### 13.2. Fault injection: dropping a connection while idle contexts exist

Implement the test scenario using an **LDAP container + network fault proxy** (e.g., Testcontainers/Toxiproxy or an approved TCP test control tool):

1. Start the LDAP container with test schema and fixtures.
2. Start the application with `PooledContextSource` and `testOnBorrow=true`.
3. Run a successful Lookup and return the context to the pool; verify `idle > 0`.
4. Invalidate the existing connection: restart the container or cut TCP via the proxy.
5. Restore the endpoint and network without changing the hostname/port used by `ContextSource`.
6. Execute a new Lookup; validation should **detect and evict the stale connection**, and the pool creates/borrows a healthy context.
7. Verify the final result, exception rate, `active/idle`, and that dead contexts are not retained forever.
8. Ensure tests run against an **isolated LDAP environment**, never disconnecting a shared directory.

In practice, some failures are only detected **once an operation starts**, so **one failure may still occur** even with validation enabled. Never assert "zero `CommunicationException`s ever" because a validator cannot prevent races between validation and execution.

### 13.3. Fault injection: cutting the connection mid-write

A harder and more important test:

~~~text
Time A: Client sends Modify mail=updated@example.org
Time B: Network proxy drops response
Time C: Client receives CommunicationException
Time D: Client obtains new connection and re-reads entry
~~~

Expectations:

- The failed context is **marked/evicted** from the pool.
- The service receives an **unknown** outcome if it cannot tell whether the server processed the write.
- Business logic re-reads the state or queues it for reconciliation.
- It **never** automatically replays all `ADD_ATTRIBUTE`, `DELETE`, or `ModifyDN` calls without checking state.
- At test end, test entries are cleaned up properly and the pool has no leaked active contexts.

You can simulate failures before vs. after server execution and prove the application makes different decisions based on **observed state**. If exact packet-drop timing is hard to control, combine integration tests with a **state-machine unit test** covering the "unknown server commit" branch.

### 13.4. Testing failover, replicas, and TLS

| Scenario | What to verify |
| --- | --- |
| Server restarts while idle | Old connections are evicted on borrow/operation, never reused endlessly |
| Prolonged network outage | Bounded retries, no pool or thread saturation |
| Pool `maxTotal` exhausted | Borrow timeout and clear error, no infinite hang |
| Lookup during network error | Not translated into "not found" |
| Modify loses response | Target state reconciled before retrying |
| Replica returns stale data | Do not conclude Modify failed from a single lagging replica read |
| Group membership update | Do not auto-retry adding a member when outcome is unknown |
| Service password rotation | Old contexts drained/recreated, new credential verified |
| Invalid TLS truststore | Operation rejected; no trust-all configuration |
| Paged Search loses connection | Cookie/page chain aborted and restarted under control |
| Context leak in custom JNDI code | `active` returns to normal after `close()` |
| Validator base lacks read permission | False negative detected without granting admin permissions as a workaround |

## 14. Production runbook for diagnosing `CommunicationException`

When error rates climb, **isolate layer by layer** before changing configuration.

### Step 1 — Capture the failure pattern

Collect:

- Timestamp, LDAP endpoint, pod/instance, and request type.
- Outer Spring exception, **root cause**, and sanitized error message.
- Affected operations: Search only, or Modify/Bind as well?
- Latency, timeouts, pool active/idle/waiters.
- Any recent LDAP restarts, failovers, firewall/CA changes, credential rotations, or deployments?

Never log bind passwords, raw controls/cookies, sensitive full DNs, or complete entries.

### Step 2 — Verify endpoint and TLS

Check DNS, host, port, and certificates with appropriate operational tools. Example command for LDAPS:

~~~bash
openssl s_client \
  -connect ldap.example.org:636 \
  -servername ldap.example.org \
  -CAfile approved-ca.pem \
  -verify_hostname ldap.example.org \
  -verify_return_error
~~~

The command requires a verified CA file. A successful TLS handshake **does not yet** prove bind/ACL and Search succeed.

### Step 3 — Test real bind and LDAP Search

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=app-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s base \
  "(objectClass=*)" dn dc objectClass
~~~

Use the same identity and endpoint the application actually uses. If the search succeeds from an admin host but fails from a pod, inspect the network path, proxy/load balancer, DNS, JVM truststore, and pod credentials.

### Step 4 — Separate pool issues from server issues

- **Fails only after idle:** suspect stale connections and validation.
- **Every new connection fails:** suspect server/network/TLS/credentials; increasing pool size will not help.
- **High active, rising waiters:** suspect pool saturation or a context leak.
- **Fails in only one code path:** inspect how contexts are borrowed/closed, controls, and transaction handling.
- **Fails only after failover:** inspect DNS/LB, ports, paging cookies, and replica consistency.

### Step 5 — Apply remediation at the right layer

- Tune `testOnBorrow`, idle eviction, and timeouts **after** confirming stale connections are the root cause.
- Apply bounded retries to reads; never blindly retry writes.
- Re-initialize pools/pods if credentials, truststores, or endpoints changed and old contexts cannot update.
- Fix ACLs/schemas separately if the LDAP server returns logical errors; do not flush the entire pool on `noSuchObject`.
- During prolonged outages, use circuit breakers/load shedding and alerting; never trigger connection storms.
- After recovery, inspect partially written downstream data and run reconciliation.

## 15. Common mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Enabling a pool and assuming connections stay healthy | Dead idle contexts get borrowed again | Use validation and eager invalidation |
| Catching Spring exceptions and manually calling `close()` on other raw contexts | Corrupts lifecycle or closes the wrong context | Let `LdapTemplate`/pool manage wrappers properly |
| Treating LDAP 49/50 errors as communication failures | Pointless retries masking credential/ACL bugs | Classify by error type/result code |
| Retrying every `save()`/`delete()` immediately after timeout | Duplicate ops, wrong deletes, or unknown state | Reconcile target state and idempotency |
| `catch(Exception)` returning an empty list | Masks an outage as missing data | Propagate failure per business policy |
| Enabling `setPooled(true)` alongside Spring pool unverified | Two pool layers, hard to control TLS and lifecycle | Pick one clear pooling strategy |
| Using Pool 1 `PoolingContextSource` setters with Pool 2 | API/config errors | Use `PooledContextSource` + `PoolConfig` |
| Enabling validation without setting a validator | Validation inactive or misconfigured | `setDirContextValidator(...)` |
| Validation Search targeting an ACL-blocked DN | False negatives evicting healthy contexts | Adjust validation base or least-privilege read access |
| Raising `maxTotal` during a server outage | More hung requests and wasted resources | Timeouts, backoff, circuit breakers |
| Using a shared pool for per-user credentials | Risk of cross-user identity reuse | Separate user authentication flows |
| Reusing a paging cookie after a connection swap | Missing data or Search failures | Restart paging cleanly under control |
| Rotating secrets while keeping the old pool forever | Bound sessions out of sync with new credentials | Drain/recreate pool per rotation procedure |
| Ignoring active/idle/waiters metrics | Blind to leaks or saturation | Monitor pool metrics and request latency |

## 16. Practice exercises and self-check questions

1. Why can an idle `DirContext` become broken even when `PooledContextSource` still reports `idle > 0`?
2. At which layer does `javax.naming.CommunicationException` differ from `org.springframework.ldap.CommunicationException`?
3. In Spring LDAP pooling, why is `CommunicationException` in the default `nonTransientExceptions` set?
4. When the wrapper encounters an exception classified as non-transient, is the broken context returned to the idle queue?
5. Why does `close()` on a pooled wrapper not necessarily close the TCP socket?
6. When should you use `testOnBorrow` vs. `testWhileIdle`? What are the added costs?
7. A validator fails because an ACL blocks the base entry: why won't increasing retry counts fix it?
8. Is `setMaxWaitMillis(2000)` a read timeout, a connect timeout, or a context-borrow wait time?
9. Why can increasing `maxTotal` make an LDAP outage worse?
10. What is the difference between native JNDI pooling and Spring LDAP Pool 2?
11. Why shouldn't native `setPooled(true)` be left enabled inside a Spring LDAP pool configuration without testing its effects?
12. A Search hits `CommunicationException`: under what conditions is a retry allowed, and when must it stop?
13. A `Modify` loses its response: does the application know whether the entry was updated?
14. Why can retrying an `ADD_ATTRIBUTE` on `uniqueMember` fail even if the first attempt succeeded?
15. Why cannot a Simple Paged Results token automatically be reused on another connection after failover?
16. Why can wrapping a per-user `AuthenticationSource` in `PooledContextSource` be unsafe?
17. Propose how to measure pool saturation separately from stale connections.
18. What test can prove a broken connection is evicted without disrupting production LDAP?
19. During service account password rotation, why must pooled contexts be drained/recreated?
20. Why must a "not found" result from `findById()` never be substituted for a `CommunicationException`?
21. If `testOnBorrow` passes yet the immediately following Search fails, what valid reasons could explain it?
22. Propose a retry/backoff policy for a read-only directory API with a 1-second latency budget.
23. When a request updating a user and updating a group fails halfway, why are compensation and reconciliation needed?
24. An LDAP server supports LDAPS, yet Java hits a PKIX error: what fix is correct, and what change compromises security?

## 17. Summary

**Evicting broken connections** in Spring Data LDAP happens not inside `LdapRepository`, but in the **Spring LDAP/JNDI pooling infrastructure**. When a pooled `DirContext` encounters `javax.naming.CommunicationException`, Spring LDAP marks the context non-reusable and removes it from the pool. `testOnBorrow` and `testWhileIdle` help detect connections that broke while idle; `DefaultDirContextValidator` provides a lightweight LDAP Search to verify contexts.

However, evicting dead sockets **does not determine the outcome of the failed operation**. Search/Lookup may perform bounded retries on a fresh connection, whereas Add/Modify/Delete/rename must treat the result as **unknown**, reconcile state, and only retry under an idempotency contract. When using LDAP controls, StartTLS, multiple bind identities, or reading via replicas, verify context lifecycles, cookies, and consistency separately.

A reliable configuration requires: **layered timeouts, bounded pool sizes, connection validation, eager invalidation, controlled retries, TLS/credential security, and active/idle/waiter metrics**. Together, these keep repositories and `LdapTemplate` accessing the directory reliably without masking schema, ACL, or business errors.

### References

- [Spring LDAP Reference — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html).
- [Spring LDAP Reference — Connection Configuration and Native JNDI Pooling](https://docs.spring.io/spring-ldap/reference/configuration.html).
- [Spring LDAP API — `PooledContextSource` (Commons Pool 2)](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PooledContextSource.html).
- [Spring LDAP API — `PoolConfig`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PoolConfig.html).
- [Spring LDAP API — `DefaultDirContextValidator`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/validation/DefaultDirContextValidator.html).
- [Spring LDAP API — `MutablePooledContextSource` (request controls)](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/MutablePooledContextSource.html).
- [Spring LDAP API — `CommunicationException` hierarchy](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/CommunicationException.html).
- [Spring LDAP API — `ContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextSource.html).
- [RFC 4511 — LDAPv3 Protocol, operations and result codes](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 2696 — Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696).
