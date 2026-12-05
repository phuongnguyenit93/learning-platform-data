# Configuring Maximum Size, Idle Count, and Wait Time

In **Spring Data LDAP**, calls to **LdapRepository.findByUid(...)** or **LdapTemplate.search(...)** require an LDAP context to connect, authenticate, and query entries according to **DN, objectClass, schema, and ACLs**. Repeatedly opening TCP connections, performing TLS handshakes, and executing LDAP binds increases latency, especially when many requests run concurrently. A **connection pool** retains a number of contexts for reuse, yet choosing the wrong maximum limit, idle level, or borrow wait time can cause bottlenecks or open too many connections to the directory server.

This lesson in the **Connection Pool** chapter guides you through configuring and reasoning about three groups of settings: **maximum size**, **idle count**, and **wait time**. Two mechanisms are analyzed separately: **Spring LDAP Pool2** and **native JNDI LDAP pooling**. Examples use Spring Boot, the JDK's JNDI LDAP provider, and an illustrative lab directory, while also covering validation, LDAPS/StartTLS connections, context closing responsibilities, multi-pod load, and testing.

> **Rule:** **Context borrow wait time**, **TCP connect time**, **LDAP response wait time**, and **Search time limit** are not the same thing. Do not collapse them into a single property.

## 1. Lifecycle of a context with a pool

~~~mermaid
sequenceDiagram
    participant C as Client / Service
    participant T as Repository / LdapTemplate
    participant P as ContextSource / Pool
    participant D as LDAP directory
    C->>T: findByUid("linh")
    T->>P: Borrow read-only context
    alt Valid idle context available
        P-->>T: Return existing context
    else Allowed to create new connection
        P->>D: TCP + TLS + bind
        D-->>P: Ready
        P-->>T: Return new context
    else Pool is full
        Note over P,T: Wait up to maxWait
        P-->>T: Context granted or wait-timeout error
    end
    T->>D: SearchRequest
    D-->>T: SearchResult
    T->>P: close() wrapper -> return to pool
    T-->>C: Java object / DTO
~~~

Key states to understand:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Active / borrowed** | Context borrowed and not yet returned to the pool | 7 requests currently querying |
| **Idle** | Context returned and available to be borrowed again | 3 connections waiting for use |
| **Total** | Active plus idle in the pool at the moment of observation | 7 + 3 = 10 |
| **Maximum total** | Ceiling on the number of contexts the pool can maintain | 12 |
| **Maximum idle** | Maximum number of idle contexts retained | 4 |
| **Minimum idle** | Number of idle contexts the pool tries to maintain per policy | 1 |
| **Borrow wait** | Waiting when the pool has no context left to lend | 1500 ms |
| **Eviction** | Reclaiming contexts that have been idle too long or are broken | Periodic checks |

When acquiring a context from a **Spring LDAP pool**, calling **close()** usually returns the context wrapper to the pool rather than necessarily closing the physical socket. **Failing to close** keeps the context in the active state, causing the pool to run out of capacity even while the LDAP server is still healthy.

## 2. Choosing the right mechanism: Spring LDAP Pool2 or native JNDI?

| Criterion | Spring LDAP Pool2 | Native JNDI LDAP pooling |
| --- | --- | --- |
| Primary API | **PooledContextSource** and **PoolConfig** | LDAP provider in the JDK |
| Limit scope | Per pool bean, with context keys | Per **connection identity** within the JVM |
| Maximum count | **maxTotal**, **maxTotalPerKey** | **com.sun.jndi.ldap.connect.pool.maxsize** |
| Idle handling | **maxIdlePerKey**, **minIdlePerKey**, eviction | **prefsize**, **pool.timeout**; no equivalent min/max idle pair |
| Borrow wait | **maxWaitMillis** and **blockWhenExhausted** | **com.sun.jndi.ldap.connect.timeout** |
| Connection validation | **testOnBorrow**, **testWhileIdle**, **DirContextValidator** | Fewer validation options |
| How to enable | Wrap ContextSource with Spring's pool | **setPooled(true)** or provider JNDI key |
| Size configuration | Java bean / PoolConfig | JVM **system properties** |

**Do not enable both mechanisms simultaneously just to chase performance.** When choosing Spring LDAP Pool2, set **LdapContextSource.setPooled(false)** so native JNDI pooling is not layered underneath. Nested pools make socket counts and wait times unpredictable.

Older documentation references **org.springframework.ldap.pool.factory.PoolingContextSource** based on the earlier Commons Pool generation. This lesson focuses on **org.springframework.ldap.pool2.factory.PooledContextSource** and **PoolConfig** using **Apache Commons Pool 2**. Setter names, limits, and defaults must not be assumed identical between the two API generations.

## 3. PoolConfig limits in Spring LDAP Pool2

| Setter | Unit | Effect |
| --- | --- | --- |
| **setMaxTotal(int)** | Contexts | Caps total contexts in the pool across all keys |
| **setMaxTotalPerKey(int)** | Contexts/key | Caps contexts per type such as READ or WRITE |
| **setMaxIdlePerKey(int)** | Contexts/key | Maximum idle contexts retained per key |
| **setMinIdlePerKey(int)** | Contexts/key | Target idle level maintained by the eviction/maintenance task |
| **setMaxWaitMillis(long)** | Milliseconds | Maximum wait time to borrow a context when exhausted |
| **setBlockWhenExhausted(boolean)** | True/false | Whether to wait when exhausted or fail immediately |
| **setTestOnBorrow(boolean)** | True/false | Validate context before lending |
| **setTestOnReturn(boolean)** | True/false | Validate context on return |
| **setTestWhileIdle(boolean)** | True/false | Periodically validate idle contexts |
| **setTimeBetweenEvictionRunsMillis(long)** | Milliseconds | Interval for idle context maintenance |
| **setMinEvictableIdleTimeMillis(long)** | Milliseconds | Minimum idle age before eligible for eviction |
| **setNumTestsPerEvictionRun(int)** | Context count | Number of contexts examined per eviction run |

Notable **defaults** per Spring LDAP Pool2 documentation: **maxTotal=-1** (unlimited total), **maxTotalPerKey=8**, **maxIdlePerKey=8**, **minIdlePerKey=0**, **maxWait=-1** (wait indefinitely when blocking), validation disabled by default, and periodic evictor disabled by default. Never copy defaults blindly to production assuming the LDAP server can absorb unbounded load.

### 3.1. maxTotal vs. maxTotalPerKey

Suppose the pool uses two keys, READ and WRITE:

~~~text
maxTotal = 12
maxTotalPerKey = 8

State A:
  READ  = 8 contexts (active + idle)
  WRITE = 4 contexts (active + idle)
  TOTAL = 12 -> hits overall pool limit

State B:
  READ  = 8 contexts
  WRITE = 0 contexts
  TOTAL = 8, yet READ has hit the per-key limit
~~~

In State B, the next READ request may have to wait even though the overall pool still has 4 slots left. **maxTotal** controls the budget for the entire bean; **maxTotalPerKey** controls the allowance per context type. Pool2 keys do not automatically correspond to individual LDAP users with different uids.

### 3.2. maxIdlePerKey does not cap concurrency

If **maxIdlePerKey=4** and **maxTotalPerKey=8**, up to 8 READ contexts can still be active concurrently when overall capacity allows. Once all requests finish and contexts are returned, the pool retains no more idle contexts than the configured idle limit.

**Too low a maxIdle** causes contexts to be created/closed repeatedly under fluctuating traffic; **too high a maxIdle** holds many unused TLS sockets and LDAP sessions open. Do not infer that maxIdle is the maximum total connection count.

### 3.3. minIdlePerKey is a target, not a startup guarantee

**minIdlePerKey=1** does not guarantee an idle socket is ready the moment the Spring context finishes starting. Replenishing idle contexts depends on Commons Pool2 maintenance, actual usage, the evictor schedule, and total limits. To maintain idle contexts periodically, set a positive **timeBetweenEvictionRunsMillis** and verify against your pool version.

With finite limits, maintain **minIdlePerKey ≤ maxIdlePerKey ≤ maxTotalPerKey**. Contradictory settings usually fail to produce the intended behavior.

## 4. Distinguishing four kinds of wait time

| Type | Configuration | Meaning |
| --- | --- | --- |
| **Pool borrow wait** | **PoolConfig.setMaxWaitMillis(1500)** | Time waiting to borrow a context when the pool is exhausted |
| **TCP connect timeout** | **com.sun.jndi.ldap.connect.timeout=3000** | Time waiting to open TCP when creating a new connection |
| **LDAP read timeout** | **com.sun.jndi.ldap.read.timeout=5000** | Time waiting for an LDAP operation's response |
| **Search time limit** | **SearchControls.setTimeLimit(4000)** | Limit specific to the search operation |

A single request may traverse multiple stages:

~~~text
Pool at ceiling                -> waits for borrow wait
Receives broken context        -> validator evicts it, may create another
Opens new socket               -> TCP connect timeout
LDAP Bind/Search               -> LDAP read timeout
Search too complex             -> client/server search time limit
~~~

You cannot simply sum these numbers and claim every request finishes within that sum. The application might try multiple LDAP URLs, follow referrals, issue multiple queries, or retry. **HTTP/job-level deadlines** must be calculated and monitored separately.

If **blockWhenExhausted=false**, the pool can fail immediately when full; when blocking is enabled, **maxWaitMillis** should be finite to avoid thread pile-ups.

## 5. Configuring Pool2 in a Spring Boot application

In Spring Boot using **spring-boot-starter-data-ldap**, you can configure **PooledContextSource** in Java. Do not assume Spring Boot auto-binds a built-in property named **spring.ldap.pool.max-total**; below we use a custom **directory.ldap.*** namespace defined by the project.

Example **application.yml**:

~~~yaml
directory:
  ldap:
    url: "ldaps://ldap.lab.example:636"
    base: "dc=lab,dc=example"
    bind-dn: "uid=reader,ou=services,dc=lab,dc=example"
    bind-password: "${LDAP_BIND_PASSWORD}"
    pool:
      max-total: 12
      max-total-per-key: 8
      max-idle-per-key: 4
      min-idle-per-key: 1
      max-wait-millis: 1500
      eviction-interval-millis: 30000
      min-evictable-idle-millis: 120000
~~~

Example Java Configuration:

~~~java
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
public class LdapPoolConfiguration {

    @Bean("targetLdapContextSource")
    LdapContextSource targetContextSource(
            @Value("${directory.ldap.url}") String url,
            @Value("${directory.ldap.base}") String base,
            @Value("${directory.ldap.bind-dn}") String bindDn,
            @Value("${directory.ldap.bind-password}") String password) {

        LdapContextSource target = new LdapContextSource();
        target.setUrl(url);
        target.setBase(base);
        target.setUserDn(bindDn);
        target.setPassword(password);
        // Do not enable native JNDI pooling underneath Pool2.
        target.setPooled(false);
        target.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "3000",
            "com.sun.jndi.ldap.read.timeout", "5000"
        ));
        return target;
    }

    @Bean("pooledContextSource")
    @Primary
    PooledContextSource pooledContextSource(
            @Qualifier("targetLdapContextSource")
                    LdapContextSource target,
            @Value("${directory.ldap.pool.max-total}") int maxTotal,
            @Value("${directory.ldap.pool.max-total-per-key}") int maxPerKey,
            @Value("${directory.ldap.pool.max-idle-per-key}") int maxIdle,
            @Value("${directory.ldap.pool.min-idle-per-key}") int minIdle,
            @Value("${directory.ldap.pool.max-wait-millis}") long maxWait,
            @Value("${directory.ldap.pool.eviction-interval-millis}")
                    long evictionInterval,
            @Value("${directory.ldap.pool.min-evictable-idle-millis}")
                    long minEvictableIdle) {

        PoolConfig settings = new PoolConfig();
        settings.setMaxTotal(maxTotal);
        settings.setMaxTotalPerKey(maxPerKey);
        settings.setMaxIdlePerKey(maxIdle);
        settings.setMinIdlePerKey(minIdle);
        settings.setMaxWaitMillis(maxWait);
        settings.setBlockWhenExhausted(true);
        settings.setTimeBetweenEvictionRunsMillis(evictionInterval);
        settings.setMinEvictableIdleTimeMillis(minEvictableIdle);
        settings.setNumTestsPerEvictionRun(3);
        settings.setTestOnBorrow(true);
        settings.setTestWhileIdle(true);

        PooledContextSource pool = new PooledContextSource(settings);
        pool.setContextSource(target);
        pool.setDirContextValidator(new DefaultDirContextValidator());
        return pool;
    }

    @Bean("ldapTemplate")
    LdapTemplate ldapTemplate(
            @Qualifier("pooledContextSource") ContextSource pooled) {
        return new LdapTemplate(pooled);
    }
}
~~~

The values **12/8/4/1** and **1500/30000/120000 ms** are **practice examples**, not settings suited for every workload. In practice, tune them to match your directory's latency and connection budget.

### 5.1. Wiring repositories through the right pool

In Spring Data LDAP, repositories normally look for a bean named **ldapTemplate**. If enabling repositories explicitly, you can use:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration(proxyBeanMethods = false)
@EnableLdapRepositories(
    basePackages = "org.example.directory",
    ldapTemplateRef = "ldapTemplate"
)
class LdapRepositoryConfiguration {
}
~~~

The package **org.example.directory** is illustrative; replace it with your actual repository package. If Boot already auto-detects repositories, avoid duplicating repository scanning unnecessarily. Both **targetLdapContextSource** and **pooledContextSource** implement ContextSource; **@Primary** and **@Qualifier** ensure the template uses the pool wrapper.

### 5.2. Commons Pool2 dependency

Besides the Data LDAP starter, verify the classpath contains **org.springframework.ldap.pool2.factory.PooledContextSource** and **org.apache.commons.pool2**. With a BOM managing compatible versions:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-pool2</artifactId>
    </dependency>
</dependencies>
~~~

Or Gradle Groovy:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'
    implementation 'org.apache.commons:commons-pool2'
}
~~~

Both examples assume the project uses appropriate **Spring Boot dependency management**. If configuring Spring LDAP manually without a starter/BOM, ensure compatible versions and avoid mixing multiple Commons Pool and Spring LDAP generations.

### 5.3. Validator is not optional when validation is enabled

Per the Spring LDAP API, enabling **testOnBorrow**, **testOnReturn**, or **testWhileIdle** requires a **DirContextValidator**. **DefaultDirContextValidator** executes a lightweight LDAP search defaulting to an empty base relative to the context, OBJECT scope, filter **(objectClass=*)**, a limit of one result, and a short time limit.

If the read-only account is blocked by ACLs from reading the base entry or the base is misconfigured, the validator may mark contexts invalid even while TCP is open. Check ACLs, base DN, and validation filter before disabling the validator or enlarging the pool.

## 6. Native JNDI pooling: maxsize, prefsize, initsize, timeout

The JDK's default LDAP provider has its own pool. When selecting this mechanism, **LdapContextSource.setPooled(true)** requests native pooling. Its key sizing parameters are **JVM system properties**, not entries in the **spring.ldap.base-environment** map.

| System property | Oracle default | Meaning |
| --- | --- | --- |
| **com.sun.jndi.ldap.connect.pool.initsize** | 1 | Initial connections created per connection identity |
| **com.sun.jndi.ldap.connect.pool.maxsize** | Unlimited | Connection ceiling **per identity** |
| **com.sun.jndi.ldap.connect.pool.prefsize** | No preferred size | Preferred number of connections maintained per identity |
| **com.sun.jndi.ldap.connect.pool.timeout** | No idle timeout | Milliseconds an idle connection may remain in the pool |
| **com.sun.jndi.ldap.connect.pool.protocol** | plain | Connection types eligible for pooling, such as plain or ssl |
| **com.sun.jndi.ldap.connect.pool.authentication** | none simple | Authentication types eligible for pooling |

Example launching the JVM with limits:

~~~bash
java \
  -Dcom.sun.jndi.ldap.connect.pool.initsize=2 \
  -Dcom.sun.jndi.ldap.connect.pool.maxsize=12 \
  -Dcom.sun.jndi.ldap.connect.pool.prefsize=4 \
  -Dcom.sun.jndi.ldap.connect.pool.timeout=120000 \
  -Dcom.sun.jndi.ldap.connect.pool.protocol=ssl \
  -jar application.jar
~~~

In a bean configured **exclusively for native JNDI pooling**:

~~~java
LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://ldap.lab.example:636");
source.setBase("dc=lab,dc=example");
source.setUserDn("uid=reader,ou=services,dc=lab,dc=example");
source.setPassword(bindPassword);
source.setPooled(true);
// 'bindPassword' comes from a protected secret source.
~~~

**setPooled(true)** does not guarantee every context is pooled: protocol, authentication method, custom socket factories, and provider constraints can prevent a connection from being eligible for reuse.

### 6.1. prefsize is NOT equivalent to minIdle

According to Oracle documentation, **prefsize** is the preferred number of connections maintained **counting both in-use and idle**, not "at least n idle". If total current connections are below prefsize, the provider may create a new connection even when idle ones exist. When total connections exceed prefsize and a connection is returned, the provider may close the excess.

Therefore **prefsize=4** does not mean there are always four idle connections and is not a direct translation of **maxIdlePerKey=4** or **minIdlePerKey=4** in Pool2.

### 6.2. maxsize is per connection identity

A JNDI connection identity consists of attributes such as endpoint, protocol, authentication mechanism, and (for simple bind) principal/credentials. If one JVM connects to multiple LDAP hosts or uses multiple bind accounts, **maxsize=12** can correspond to multiple separate pools, leading to **total sockets exceeding 12**.

The native JNDI pool operates **per JVM** and is not shared across other JVMs or pods. You must account for application replication as well.

### 6.3. Two properties containing the word timeout are different

**com.sun.jndi.ldap.connect.timeout** is a **JNDI environment property** limiting TCP establishment; when the native pool is full, it can also cap the wait time to borrow a connection.

**com.sun.jndi.ldap.connect.pool.timeout** is a **JVM system property** specifying how long a connection can stay idle before being reclaimed. Do not swap these two properties when investigating pool exhaustion or long-idle sockets.

## 7. Idle eviction and validation keep the pool healthy

An LDAP server, firewall, proxy, or load balancer may close a TCP socket after a period of inactivity. The pool may not notice immediately and keep a context in the idle state. A subsequent request borrowing that context will hit a communication error if validation is absent.

~~~mermaid
flowchart TD
    A["Context returned to pool"] --> B["Idle for a period of time"]
    B --> C{"Socket closed by server / network?"}
    C -->|No| D["Can be borrowed again"]
    C -->|Yes| E{"Validation enabled?"}
    E -->|Yes| F["Evict broken context, find/create valid context"]
    E -->|No| G["Business request may receive CommunicationException"]
~~~

Supporting settings:

- **testOnBorrow=true:** validates the context before lending, reducing dead-socket errors at the cost of a validation round trip.
- **testWhileIdle=true:** validates idle contexts during maintenance runs. Requires enabling the evictor with a positive **timeBetweenEvictionRunsMillis**.
- **minEvictableIdleTimeMillis:** idle age threshold for eviction eligibility; set according to load balancer/firewall timeouts.
- **numTestsPerEvictionRun:** limits how many contexts are checked per eviction cycle.
- **nonTransientExceptions:** on errors such as **javax.naming.CommunicationException**, the pool can proactively mark the faulty context as ineligible for reuse.

**Validation does not guarantee the socket stays alive throughout the business operation.** The network can drop right after validation. You still need read timeouts, error handling, and conditional retries.

Verify validation using the same service account:

~~~bash
ldapsearch -LLL -x -H 'ldaps://ldap.lab.example:636' \
  -D 'uid=reader,ou=services,dc=lab,dc=example' -W \
  -b 'dc=lab,dc=example' -s base \
  '(objectClass=*)' objectClass
~~~

This command only verifies the DN/filter/ACL of the check at the LDAP level; it **does not directly prove** Spring has enabled **testOnBorrow**. When the root entry is hidden by ACLs, review the validation query policy for your environment.

## 8. Sizing the pool in a multi-pod environment

A single **maxTotal** value caps **one pool bean in one application instance**, not the budget of the entire microservice fleet.

~~~text
Number of Spring Boot pods:            4
maxTotal per pod:                     12
Theoretical max limit:       4 x 12 = 48 contexts

Other services using LDAP:            20 contexts
Total budget needed:                 ~68 contexts
~~~

These numbers only reflect **per-application pool limits**; actual socket counts also depend on traffic, unpooled contexts, multiple endpoints, authentication flows, and other LDAP clients.

Sizing procedure:

1. Confirm **LDAP server capacity** and connection quotas with directory administrators.
2. Calculate using **maximum scaled-out pod count**, not just current pods.
3. Reserve budget for other services, sync jobs, and administrative tools.
4. Set **maxTotal** and **maxTotalPerKey** to protect the LDAP server when all pods spike simultaneously.
5. Choose **maxIdlePerKey/minIdlePerKey** based on baseline load and TLS/bind overhead.
6. Choose **maxWaitMillis** to fit API SLAs alongside connect/read timeouts.
7. Measure **p95/p99 LDAP latency**, active, idle, waiters, connection creation rate, and error rate, then tune based on evidence.

**Increasing pool size does not make poorly optimized queries faster.** If a broad search base, unindexed filter, or complex ACLs overload the server, opening more connections may simply push the LDAP server harder into overload.

## 9. Block or reject when the pool runs out of connections?

Suppose **maxTotalPerKey=8**, and eight READ requests hold their contexts too long with none returned. The ninth request cannot borrow from that key.

| Policy | Benefit | Risk |
| --- | --- | --- |
| **Block + short maxWait** | Absorbs brief spikes without creating unbounded sockets | Requests may be rejected under sustained high load |
| **Block + infinite maxWait** | Appears to have fewer immediate errors | Queues grow, threads block, and deadlines are easily breached |
| **Non-blocking** | Fails fast, easier to protect the system | Requires clear backpressure and busy handling |
| **Setting maxTotal too high** | More requests get contexts | Directory overloaded, latency rises, may hit server caps |
| **Service-level concurrency limiting** | Caps pressure before reaching the pool | Requires appropriate thresholds and rejection policies |

Spring LDAP Pool2 may wrap borrow failures in **DataAccessResourceFailureException**, with the Commons Pool cause indicating pool exhaustion or maxWait timeout. Never treat all such errors as **invalidCredentials**, and never turn them into an empty list as if LDAP found no user.

## 10. Pooling and Spring Data LDAP operations

Sample entity/repository:

~~~java
import java.util.Optional;
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;
import org.springframework.data.ldap.repository.LdapRepository;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
class DirectoryPerson {
    @Id
    Name dn;

    @Attribute(name = "uid")
    String uid;

    @Attribute(name = "cn")
    String cn;

    @Attribute(name = "sn")
    String sn;
}

interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    Optional<DirectoryPerson> findByUid(String uid);
}
~~~

Queries like **findByUid** and operations like **save/delete** use contexts per Spring LDAP APIs. The pool can separate read-only and read-write contexts into distinct keys; maxTotalPerKey should match real workload demand.

**Pooling does not alter LDAP schema or semantics:** DNs must reside in the right branch, objectClasses and attributes must be valid, filters must be escaped properly, and ACLs still govern read/write access. Pooling also **does not turn multiple LDAP operations into an ACID transaction**. Two writers reading the same stale snapshot and issuing full attribute REPLACEs can still cause a **lost update**.

After a **read timeout during a write**, the server may have executed the Modify/Delete before the response was lost. Never blindly retry a write using an old snapshot; verify actual state and idempotency before retrying.

## 11. Returning contexts to the pool properly

**LdapTemplate** normally manages acquiring and releasing the context for each operation. When using **ContextSource** directly, developers must close the context inside **finally** even if lookup/search fails.

~~~java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public final class ContextBorrowExample {
    private final ContextSource contextSource;

    public ContextBorrowExample(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public void validateAccessibleBase() throws NamingException {
        DirContext ctx = contextSource.getReadOnlyContext();
        try {
            // Example lookup of entry at the context's relative base.
            ctx.getAttributes("");
        } finally {
            // With PooledContextSource, close returns the wrapper to the pool.
            ctx.close();
        }
    }
}
~~~

**getAttributes("")** in the example merely illustrates an operation; it can fail if the base does not exist or ACLs deny read access. In real code, replace it with the actual business operation or use **LdapTemplate** to avoid manual context management.

Never store a **DirContext** in a singleton field shared across requests. A context carries connection and authentication state and is generally unsafe for arbitrary cross-thread sharing. The pool provides proper **borrow–use–return** lifecycle management.

If code forgets to call close on an exception branch, **active** creeps up even though requests have finished. Eventually every other thread waits for maxWait and fails. That is a **connection leak**, not necessarily an overloaded directory server.

### 11.1. Closing ApplicationContext to release the pool

**PooledContextSource** implements **DisposableBean**, allowing Spring to call **destroy()** during bean teardown to close the pool. In environments that repeatedly start/stop contexts such as integration tests, ensure every ApplicationContext is properly closed. An orphaned pool left behind after a redeploy or test teardown can retain sockets and maintenance threads.

Borrowed contexts that the application fails to return in time can delay shutdown; do not rely on garbage collection to free resources instead of proper cleanup code.

## 12. Security: never use a service pool for dynamic per-user binds

A severe risk is confusing a **fixed service account** with **individual user LDAP accounts**:

~~~text
Request A: user A binds under A's ACL
Request B: user B needs to bind under B's ACL

If the same pool returns the context bound as A to request B:
  B may operate with the wrong identity and permissions.
~~~

As Spring LDAP warns, **PoolingContextSource** with READ/WRITE keys assumes contexts from the same key share a stable environment. Wrapping an **LdapContextSource** that uses an **AuthenticationSource** varying credentials per request can cause the pool to reuse a context bound with the previous request's credentials. Therefore:

- Use the pool configured in Section 5 **for a fixed service bind identity** when reading/writing the directory under service permissions.
- For user authentication, use a properly designed **Spring Security LDAP authentication** flow; do not borrow a service context to verify individual users' passwords.
- If multiple service bind identities are required, design separate ContextSources/pools or a proven identity-isolation mechanism; do not treat the READ/WRITE pool key as a user ID.
- Use **LDAPS or StartTLS** with CA and hostname verification. Never send simple bind credentials over unencrypted **ldap://** on untrusted networks.
- Never hardcode **LDAP_BIND_PASSWORD** or print **Context.SECURITY_CREDENTIALS**, pooled context environments, or secret variables to logs.
- The read bind DN needs **least-privilege ACLs**; getReadOnlyContext does not replace server-enforced ACLs.

### 12.1. Native pooling and StartTLS

**StartTLS** upgrades an LDAP connection to TLS after a context has already been initialized. Oracle notes that native JNDI pooling **does not safely track all connection state transitions**, such as StartTLS or modifying security properties after context creation. Do not use native pooling on contexts performing operations that mutate security state beyond what the provider can manage.

For **LDAPS**, native pooling applies to the SSL protocol only when configured via the protocol setting, and proper TLS verification is still required. When using Pool2, test the TLS lifecycle, validator, and bind password rotation policy against each server rather than assuming both pool types have identical security behavior.

### 12.2. Rotating service passwords

If the bind DN's password changes, idle contexts may retain previously authenticated sessions. Do not assume updating the secret in application properties immediately causes existing connections to **rebind** with the new password.

Operational procedures may need to **replace/recreate the pool**, evict old contexts, update the secret, and verify logins/queries with the new credentials. When working with multi-replica directories, also account for password replication delay and server-side authentication policies.

## 13. Observing active, idle, and waiters

Spring LDAP **PooledContextSource** provides diagnostic getters:

| Getter | Metric |
| --- | --- |
| **getNumActive()** | Total contexts currently borrowed |
| **getNumIdle()** | Total idle contexts |
| **getNumWaiters()** | Threads waiting to borrow a context |
| **getNumActiveRead()** | Active READ contexts |
| **getNumActiveWrite()** | Active WRITE contexts |
| **getNumIdleRead()** | Idle READ contexts |
| **getNumIdleWrite()** | Idle WRITE contexts |

A small snapshot DTO:

~~~java
import org.springframework.ldap.pool2.factory.PooledContextSource;

public record LdapPoolSnapshot(
        int active,
        int idle,
        int waiting,
        int activeRead,
        int activeWrite,
        int idleRead,
        int idleWrite) {

    public static LdapPoolSnapshot capture(PooledContextSource pool) {
        return new LdapPoolSnapshot(
            pool.getNumActive(),
            pool.getNumIdle(),
            pool.getNumWaiters(),
            pool.getNumActiveRead(),
            pool.getNumActiveWrite(),
            pool.getNumIdleRead(),
            pool.getNumIdleWrite()
        );
    }
}
~~~

Because the getters are invoked sequentially, this is an **approximate snapshot**, not an atomic transaction across all counters. It remains useful for exporting to metrics systems, internal operational logs, or controlled JMX.

### 13.1. Reading metrics to diagnose root causes

| Observation | What to check |
| --- | --- |
| Active frequently hits maxTotal | Pool is small or LDAP operations hold contexts too long |
| Active READ hits maxTotalPerKey while total has headroom | Per-key limit is throttling the READ workload |
| Waiters climb continuously | Too many requests contending for contexts; apply backpressure and check query latency |
| Idle stays at 0, high TLS handshake count | maxIdle too low or contexts are frequently evicted |
| High idle for long periods | maxIdle/minIdle set too high relative to demand |
| Active does not drop after requests | Possible context leak, unfinished requests, or hung threads |
| Validation fails repeatedly | Dead idle sockets, wrong validator ACL/base, or unstable LDAP server |
| After increasing pool size, LDAP server slows down | May have increased contention/load beyond server capacity |

Collect **p50/p95/p99 LDAP latency**, bind/TLS handshake counts, timeouts by type, LDAP error codes, server-side connection counts, and active pod count together. Do not judge pool tuning solely by whether idle is high or low.

### 13.2. Metrics must not expose sensitive data

Label metrics by approved service, environment, and endpoint; avoid high-cardinality **user uid/email** labels. Never include passwords or full connection environments in metrics or traces. Restrict access to logs containing DNs and group names to comply with internal data policies.

## 14. Testing limits and timeouts

Configuration cannot be validated merely by reading YAML. Run **integration tests** against a lab directory or test double/proxy supporting latency and disconnect simulation.

| Scenario | How to test | Expected outcome |
| --- | --- | --- |
| Normal borrow–return | Run sequential searches | Active returns to 0, idle retained up to limits |
| Hit maxTotalPerKey | Hold enough READ contexts, borrow another READ | Waits or fails, never exceeds cap |
| Hit maxTotal | Hold enough READ/WRITE contexts to fill pool | No extra contexts created once overall capacity is full |
| **maxWaitMillis** | Hold all contexts past wait duration | Borrow fails instead of waiting forever |
| **blockWhenExhausted=false** | Borrow when pool is full | Fails fast |
| **maxIdlePerKey** | Borrow many contexts then return all | Retained idle count does not exceed cap |
| **minIdlePerKey** | Enable evictor and wait for maintenance interval | Pool attempts to maintain target idle when capacity permits |
| Idle socket dropped | Proxy closes socket after return to pool | Validator evicts broken connection when checked |
| Validator blocked by ACL | Use reader unable to query base entry | Identify validation error; do not mistake for small pool size |
| Multi-instance | Run load with max pod count | Total connections on LDAP server monitored and bounded |
| Shutdown | Close Spring context | Pool destroyed, leaving no orphan threads/sockets |

### 14.1. Deterministic pool exhaustion test

Configure a test pool:

~~~text
maxTotal = 1
maxTotalPerKey = 1
maxIdlePerKey = 1
minIdlePerKey = 0
maxWaitMillis = 200
blockWhenExhausted = true
~~~

Execute sequentially:

1. Thread A calls **pool.getReadOnlyContext()**, holds the context, and **does not close it yet**.
2. Once A has borrowed it, Thread B also calls **pool.getReadOnlyContext()**.
3. B must wait and then fail because no context with that key is returned within the borrow wait window.
4. Verify the cause indicates **pool exhaustion**, not a wrong password or search base error.
5. Thread A always closes in **finally**; afterward, contexts can be borrowed again.

To synchronize the two threads, use a **CountDownLatch** or barrier instead of arbitrary **Thread.sleep**. Real wall-clock timing can vary with scheduling; tests should use tolerances rather than asserting an exact 200 ms down to the millisecond.

### 14.2. Testing closed idle sockets

An LDAP test double or network proxy can simulate:

~~~text
T0: Client borrows context, search succeeds.
T1: Context returns to pool -> idle.
T2: Proxy/server closes TCP socket without the client knowing.
T3: Client borrows again.
T4: Validation detects failure, evicts context, and creates/borrows a valid one.
~~~

Compare tests with **testOnBorrow=false/true** and record error counts, recreated connections, and latency. Never drop connections or generate load against a production directory to run this test. In LDAPS environments, keep certificate verification enabled.

### 14.3. Testing with embedded servers vs. real servers

Embedded servers (such as UnboundID) help verify **DNs, objectClasses, filters, CRUD, and context interactions**. However, **OpenLDAP ACLs**, load-balancer timeouts, StartTLS, or replication behaviors do not necessarily match UnboundID. Run additional integration tests against your actual target directory server when those behaviors matter operationally.

## 15. Common errors and diagnostics

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| Pool constantly runs out of connections | Low limits, context leak, or slow LDAP requests | Measure active/waiters, inspect close calls and query latency |
| maxIdle=4 yet 8 active observed | Confused idle limit with active limit | Check maxTotal/maxTotalPerKey |
| minIdle=2 yet 0 observed at startup | Min idle is a maintenance target, not eager creation | Check evictor interval and borrow demand |
| Pool waits very long despite small connect.timeout | Pool2 uses its own maxWaitMillis | Check blockWhenExhausted and maxWaitMillis |
| JNDI maxsize=12 yet more than 12 sockets | Multiple connection identities exist | Count endpoints/credentials/instances |
| pool.timeout mistaken for borrow wait | That is native JNDI's idle timeout | Use connect.timeout for native borrow wait |
| Set JNDI maxsize in Spring base-environment with no effect | maxsize is a JVM system property | Pass -D before JVM initializes the pool |
| Enabling testOnBorrow causes constant errors | Missing validator or query blocked by ACL/base | Configure validator and verify bind DN permissions |
| Repository uses pool but LdapTemplate does not | Different ContextSource/template beans | Check @Primary, @Qualifier, and ldapTemplateRef |
| Multiple users see each other's permissions | Pool wrapping dynamic AuthenticationSource | Isolate identities; do not use a shared service pool |
| StartTLS fails unpredictably | Native pool incompatible with mutable connection security state | Follow provider guidance; test TLS lifecycle |
| Read timeout on Modify leaves unexpected data | Write may have succeeded on the server | Reconcile state before retrying |
| Sockets surge after scale-out | Each pod has its own pool | Budget across total instance count |
| Closing context does not close socket | Context returned to pool for reuse | Expected behavior; check idle eviction |

**Distinguishing LDAP errors from pool errors:** **invalidCredentials (49)**, **noSuchObject (32)**, **insufficientAccessRights (50)**, and **objectClassViolation (65)** involve bind, DN, ACL, or schema. Raising maxTotal will not fix any of them.

## 16. Hands-on exercise with LDAP data

Prepare a lab directory with this tree:

~~~text
dc=lab,dc=example
├── ou=people
│   └── uid=linh
└── ou=services
    └── uid=reader
~~~

Example user entry:

~~~ldif
dn: uid=linh,ou=people,dc=lab,dc=example
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@lab.example
~~~

The lab directory needs the root, OUs, and reader account validly created, required ACLs, LDAPS enabled, and trusted certificates. Never place real passwords in sample data.

Illustrative LdapTemplate code to generate query load:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PeopleLookup {
    private final LdapTemplate ldapTemplate;

    public PeopleLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        return ldapTemplate.search(
            query().base("ou=people")
                   .where("uid").is(uid),
            (AttributesMapper<String>) attrs ->
                (String) attrs.get("cn").get()
        );
    }
}
~~~

With ContextSource base **dc=lab,dc=example**, query base **ou=people** is a relative DN. Search execution still depends on LDAP filters, schema, and ACLs; the pool does not synthesize LDAP data.

**Practice procedure:**

1. Configure a small Pool2: maxTotal=2, maxTotalPerKey=2, maxIdlePerKey=1, minIdlePerKey=0, maxWaitMillis=500.
2. Run **findCommonNames("linh")** and confirm it returns the right **cn**.
3. Record **active/idle/waiters** snapshots before and after multiple searches.
4. Borrow two READ contexts and hold them while another thread attempts to borrow a third.
5. Verify the borrow-wait error, then close both contexts in **finally**.
6. Return multiple contexts and verify retained idle count stays within the configured limit.
7. Enable testOnBorrow with a validator; in the lab, have the proxy drop an idle socket.
8. Use multiple workers to apply controlled load; measure p95/p99, server connection count, errors, and waiters.
9. Run a **separate** experiment with native JNDI pooling for comparison; do not nest both pools.
10. Document the rationale for your chosen limits and any changes needed before production deployment.

## 17. Self-check questions, takeaways, and references

**Self-check questions:**

1. Why does **maxIdlePerKey=4** not mean a maximum of four concurrent LDAP requests?
2. How does **maxTotal** differ from **maxTotalPerKey** when both read and write contexts exist?
3. Does **minIdlePerKey=1** guarantee a socket is ready the instant the JVM starts?
4. How does **maxWaitMillis** differ from connect timeout, read timeout, and search time limit?
5. Is **JNDI prefsize** equivalent to Pool2's **minIdlePerKey**?
6. Why can **JNDI maxsize=12** still result in more than 12 LDAP sockets in a single JVM?
7. Why must a **DirContextValidator** be configured when enabling testOnBorrow/testWhileIdle?
8. If waiters are high and LDAP server CPU is also high, should you immediately raise maxTotal?
9. How does **close()** on a pooled context differ from closing the physical TCP socket?
10. Why shouldn't per-user bound contexts be pooled blindly?
11. Why does a timeout on Modify not prove the server failed to persist the change?
12. With four identically configured pods, how do you calculate the server-side connection budget?

**Takeaways:** Pick **one pooling mechanism** and configure it at the right scope. With **Spring LDAP Pool2**, use **PooledContextSource + PoolConfig** to set **maxTotal**, **maxTotalPerKey**, **maxIdlePerKey**, **minIdlePerKey**, and **maxWaitMillis**, alongside validator/idle eviction settings. With **native JNDI pooling**, **maxsize/prefsize/initsize** and idle timeout are **JVM system properties** scoped by connection identity, not direct equivalents of Pool2 properties. Pooling reuses connections but does not replace network timeouts, ACL/schema enforcement, TLS, concurrency limits, or application deadlines.

### References

- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): the two pool mechanisms, limits, validation, and authentication notes.
- [Spring LDAP — PoolConfig API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PoolConfig.html): setters for size limits, idle settings, maxWait, and eviction.
- [Spring LDAP — PooledContextSource API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/factory/PooledContextSource.html): pool wrapper, active/idle/waiter metrics, and lifecycle.
- [Spring LDAP — DefaultDirContextValidator API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/pool2/validation/DefaultDirContextValidator.html): validation query and constraints.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): how to enable native JNDI pooling and conditions for use.
- [Oracle — JNDI Connection Pooling Configuration](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/config.html): maxsize, initsize, prefsize, timeout, and connection identity.
- [Oracle — JNDI LDAP Connection Pooling](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/pool.html): borrow wait, TCP waiting, and StartTLS warnings.
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): repositories using LdapTemplate.
- [Apache Commons Pool 2 — GenericKeyedObjectPool](https://commons.apache.org/proper/commons-pool/apidocs/org/apache/commons/pool2/impl/GenericKeyedObjectPool.html): keyed pool mechanics.
