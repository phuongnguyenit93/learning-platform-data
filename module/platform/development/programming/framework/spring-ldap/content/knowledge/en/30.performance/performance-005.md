# Connection Pooling and Context Reuse in Spring LDAP

Every time an application queries LDAP, it needs a context (`DirContext` or `LdapContext`) to talk to the directory server. Creating a new connection and re-binding with a service account on every request can cost more in DNS, TCP, TLS, and authentication than finding an indexed entry. **Connection pooling** reuses connection resources; **context reuse** allows multiple related operations to share one context within a controlled scope. The two techniques are related but not synonymous.

This lesson belongs to the **Performance** chapter of **SPRING_LDAP**. You will distinguish the lifecycles of `ContextSource`, `LdapTemplate`, `LdapClient`, and ODM; compare native JNDI pooling with Spring LDAP's managed pooling; configure and monitor pools; preserve proper identity on binds and ensure TLS; and test latency, dead connections, password changes, and concurrent load. The goal is not just cutting connection time, but doing so **without breaking access permissions or authentication results**.

## 1. Where does the cost of an LDAP operation come from?

In a typical deployment, an application request passes through these steps:

```mermaid
flowchart TD
    A["HTTP request / background job"] --> B["LdapTemplate, LdapClient, or ODM"]
    B --> C["ContextSource provides context"]
    C --> D{"Pool has matching context/connection?"}
    D -->|Yes| E["Borrow existing context/connection"]
    D -->|No| F["DNS, TCP, and TLS if needed"]
    F --> G["LDAP bind / establish identity"]
    E --> H["Search / lookup / modify"]
    G --> H
    H --> I["Receive results, map to Java"]
    I --> J["Close context or return to pool"]
    J --> K["Complete request"]
```

This is a **conceptual flow**, not a guarantee that every API call performs TCP or a `BindRequest`. A JNDI provider may open connections lazily; an already-bound context acquired from a pool may skip re-binding; the server may also close connections after idle periods.

An approximate model helps identify what to measure:

```text
No reuse:
 T ≈ T_acquire_context + T_DNS/TCP + T_TLS + T_bind
   + T_search + T_transfer_results + T_mapping

With pool:
 T ≈ T_pool_wait + T_validate_connection(if any)
   + T_search + T_transfer_results + T_mapping
```

These components are not always completely separate. For example, `getReadOnlyContext()` may include connection setup and binding; checking a context on borrow may send an LDAP search. When measuring, clearly define boundaries to avoid double-counting.

**Hypothetical illustrative numbers, not a benchmark:** looking up `uid` takes 8 ms on the server, while TCP/TLS handshake and bind take 30 ms. Creating a new connection per request totals roughly 38 ms plus mapping; with proper reuse, it can approach 8 ms plus pool borrow and mapping time. However, if the search takes 600 ms because of an unindexed filter, pooling will not fix that bottleneck.

## 2. How do context, connection, and identity differ?

In Spring LDAP, object names are easily confused:

| Component | Role | Reuse considerations |
| --- | --- | --- |
| `ContextSource` | Factory providing contexts for LDAP operations | Usually a shared bean configured with URL, base DN, and service account |
| `DirContext` / `LdapContext` | JNDI object representing a directory context | Carries security state and has a lifecycle; never share arbitrarily across threads |
| LDAP connection | Network connection to the server; usually carries identity after bind | Can be reused or closed by the server when idle |
| `LdapTemplate` | Orchestrates calls and handles acquiring/closing contexts | Usually a singleton bean; safe to reuse across requests |
| `LdapClient` | Fluent API built atop Spring LDAP infrastructure underneath | Does not eliminate connection/bind cost if contexts are not reused |
| ODM mapper | Converts entries into entities | Mapping cost is independent of pooling; not a connection pool |
| Pool | Retains created resources to lend on demand | Has limits, queues, validation, timeouts, and identity concerns |

There are two senses of "reuse":

1. **Physical connection reuse:** each operation may create/receive a wrapper context while reusing the underlying TCP/TLS session and prior bind identity, if supported by the provider/pool.
2. **Reusing a single context across a sequence of operations:** e.g., multiple pages of the same LDAP paged search sharing a context and cookie; the goal is preserving sequential state, not merely saving handshakes.

Reusing a single `LdapTemplate` bean across threads is normal; reusing **the same mutable `DirContext`** in a singleton or sharing it concurrently across threads is unsafe. A context borrowed from a pool must be returned after the operation; do not hold it across requests or stash it in arbitrary caches.

### Three bind types that must not be conflated

- **Service bind:** a technical identity like `cn=svc-reader,ou=system,dc=example,dc=org`, typically used for profile searches/reads with fixed permissions. This is the primary candidate for pooling.
- **User bind:** uses the logging-in user's DN and password to authenticate; must verify current credentials per server policy. Never replace this step with a service-account connection.
- **Anonymous bind:** unauthenticated identity when permitted by the server. Permissions and visible data can differ drastically from service/user binds; do not mix identity types in a pool.

**Core rule:** a connection bound under identity A must never be lent to an operation requiring identity B's permissions simply because it is idle. Pools must stay separated by context type and credentials.

## 3. Two common pooling mechanisms

Spring LDAP can work with **native JNDI LDAP connection pooling** from the Java provider or a **Spring LDAP-managed context pool**. Depending on the version, the managed pool's package/module may vary (for instance `spring-ldap-pool2`); always consult the API docs for the exact version in use before applying configuration.

| Criterion | Native JNDI connection pooling | Spring LDAP `PoolingContextSource` |
| --- | --- | --- |
| Management layer | JNDI LDAP service provider | Spring LDAP pooling component (and underlying pool library) |
| Reused object | Eligible physical LDAP connections | Contexts borrowed/returned via `ContextSource` |
| Initial setup | `LdapContextSource.setPooled(true)` | Wrap a `ContextSource` with `PoolingContextSource` |
| Pool controls | Selected JVM/provider properties | Richer borrow/return policies, validation, idle/eviction, and limits depending on version |
| Dead connection checks | Limited; mechanism decided by JNDI | Configurable validator / test-on-borrow / idle checks |
| Dynamic identity | Must avoid reusing wrong credentials | Pools fixed contexts; never mix user principals |
| TLS | Requires understanding provider limits, especially StartTLS | Must ensure consistent security state and safe TLS config |

**Do not enable both pooling layers arbitrarily.** When using a Spring LDAP-managed pool, usually keep native JNDI pooling on the underlying context source **disabled** to avoid two opaque pool layers with hard-to-control lifecycles. Test actual behavior for your deployed library version.

### 3.1. Native JNDI pooling

`LdapContextSource.setPooled(true)` asks the JNDI provider to pool eligible connections. With the JDK's default LDAP provider, many parameters are configured via system properties, and some take effect only when the pool initializes:

- `com.sun.jndi.ldap.connect.pool.maxsize`: maximum connections in the pool per provider rules.
- `com.sun.jndi.ldap.connect.pool.prefsize` and `com.sun.jndi.ldap.connect.pool.initsize`: preferred/initial pool size parameters.
- `com.sun.jndi.ldap.connect.pool.timeout`: maximum idle lifetime for a pooled connection.
- `com.sun.jndi.ldap.connect.pool.protocol`: eligible protocol set; defaults to `plain`, must explicitly configure if pooling `ssl` when supported by the provider.
- `com.sun.jndi.ldap.connect.pool.authentication`: eligible authentication types, typically `none` and `simple` by default.

The exact semantics and scope of these values depend on the JDK/provider. Do not treat `maxsize` or `timeout` as a guarantee that the entire application always holds exactly N connections, as connection identities, pool identities, idle cleanup, and provider internals also apply.

Native pooling occurs only when connections are **eligible**: the provider may refuse to pool connections using features that alter state, especially **StartTLS**. Never try to force pooling by disabling TLS or certificate verification.

### 3.2. Spring LDAP managed pooling

`PoolingContextSource` wraps a `ContextSource`, maintains a set of contexts, and serves them to Spring LDAP calls according to pool policies. Depending on the API version, the pool can manage read-only and read-write contexts separately; configuration includes active/idle limits, wait timeouts, borrow-time validation, and idle checks.

The advantage is visibility into **context wait time**, active/idle counts, and validator impact, helping avoid handing out connections already closed by a server or load balancer. The trade-off is that each validation may trigger an LDAP operation, and an undersized pool causes requests to queue.

A pool must never be shared across dynamic principals if those principals imply different permissions. Specifically, do not wrap a `ContextSource` configured with a per-request `AuthenticationSource` in a shared pool without strict identity isolation: the context from a previous request could be handed to another request.

## 4. Configuring `LdapContextSource` and `LdapTemplate`

First, establish a clean baseline configuration with a fixed service account and TLS:

```java
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class DirectoryConfiguration {

    @Bean
    LdapContextSource directoryContextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://directory.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn("cn=svc-reader,ou=system,dc=example,dc=org");
        source.setPassword(System.getenv("LDAP_SERVICE_PASSWORD"));
        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "3000",
            "com.sun.jndi.ldap.read.timeout", "5000"
        ));

        // Native JNDI pooling is disabled by default.
        // Choose and configure one pooling mechanism after testing.
        source.setPooled(false);
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource directoryContextSource) {
        return new LdapTemplate(directoryContextSource);
    }
}
```

The timeouts above are **illustrative values** that must be derived from request deadlines, actual RTT, and server capacity. JNDI `connect.timeout` and `read.timeout` differ from LDAP search `timeLimit`. `setUrl("ldaps://...")` requires proper truststore deployment and certificate/hostname verification; never switch to unencrypted connections for speed.

If using **native JNDI pooling** alone with a verified provider, the minimal related change is:

```java
// Intentional change on the service account context source:
source.setPooled(true);

// If using LDAPS, configuration enabling SSL connection pooling in the
// JNDI provider must be applied before the pool initializes,
// for example via JVM property:
// -Dcom.sun.jndi.ldap.connect.pool.protocol=plain ssl
//
// Use only when the JDK/provider version and TLS model are suitable;
// this is not a configuration for StartTLS.
```

JVM properties containing spaces must be **properly quoted** according to your launcher/shell. Also note that native pooling lacks the monitoring and validation capabilities of a dedicated pool; test carefully when firewalls or load balancers close idle connections.

### 4.1. Controlled use of `PoolingContextSource`

For projects using a compatible pooling module (such as `spring-ldap-pool2` in Spring LDAP 3.x), the following setup shows how beans are wired. **Verify package names and pool management properties against your exact dependency version**:

```java
// Example for the spring-ldap-pool2 API variant; check the library version in use.
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.PoolingContextSource;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration
class DirectoryPoolConfiguration {

    @Bean
    PoolingContextSource pooledDirectoryContextSource(
            LdapContextSource directoryContextSource) {

        // directoryContextSource is the source configured with service DN, TLS,
        // and setPooled(false) as in the previous section.
        PoolingContextSource pooled = new PoolingContextSource();
        pooled.setContextSource(directoryContextSource);
        pooled.setDirContextValidator(new DefaultDirContextValidator());
        pooled.setTestOnBorrow(true);
        return pooled;
    }

    @Bean
    LdapTemplate pooledLdapTemplate(PoolingContextSource pooledDirectoryContextSource) {
        return new LdapTemplate(pooledDirectoryContextSource);
    }
}
```

This bean pattern shows how components connect; avoid declaring an unpooled `LdapTemplate` alongside it and causing ambiguous injection into the same service. With Spring Boot, check existing auto-configuration before defining new beans. Knobs like `maxTotal`, `maxIdle`, `minIdle`, `maxWait`, idle validation, and eviction must match the actual API of **your pool version**; never copy setter names from Apache Commons Pool or Jedis into Spring LDAP without verifying.

**Validation has a cost:** `DefaultDirContextValidator` or a custom validator can issue an LDAP request on every check. Enabling `testOnBorrow` prevents handing out dead connections but adds latency to every borrow; compare it against `testWhileIdle`, idle eviction policies, and actual stale error rates. Validation queries must be lightweight, properly authorized, and time-bounded; never use a filter that scans the whole directory.

## 5. Context acquisition and return lifecycle

For most searches and updates, let `LdapTemplate` or `LdapClient` manage contexts:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

class EmployeeLookup {
    private final LdapTemplate ldapTemplate;

    EmployeeLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<String> findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn")
            .countLimit(2)
            .where("uid").is(uid);

        return ldapTemplate.search(query,
            (AttributesMapper<String>) attrs ->
                attrs.get("cn") == null
                    ? null : String.valueOf(attrs.get("cn").get())
        );
    }
}
```

Each call acquires and returns a context through `ContextSource`. If the context source is pooled, borrowing and returning are handled by the infrastructure. A singleton `LdapTemplate` does not mean only one LDAP connection exists; concurrent requests can still borrow multiple connections when pool capacity and permissions allow.

When you genuinely need direct JNDI API access, always close the context properly:

```java
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

class DirectContextRead {
    private final ContextSource contextSource;

    DirectContextRead(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    void readOne() throws NamingException {
        DirContext context = contextSource.getReadOnlyContext();
        try {
            var attrs = context.getAttributes(
                "uid=alice,ou=people", new String[] {"uid", "cn"});
            // Read attrs here; avoid retaining the context or lazy references.
        } finally {
            context.close(); // With a pooled source: returns the context to the pool.
        }
    }
}
```

`DirContext.close()` does not necessarily close the TCP connection immediately: the pool may keep it for reuse. Conversely, forgetting `close()` causes context leaks, pool exhaustion, and blocked subsequent requests.

In real applications, prefer template/client APIs unless a specific feature requires direct JNDI, reducing manual lifecycle and exception-handling bugs.

### Common lifecycle mistakes

- Storing a `DirContext` in a singleton field and calling it concurrently from multiple requests.
- Acquiring a context at request start without closing it on exception paths.
- Borrowing a context in one thread and using it in an asynchronous callback after the request finishes.
- Recreating `LdapContextSource`/pools on every HTTP request: pools never warm up and connection counts spike.
- Creating unbounded pools per tenant or per uid, making pools/connections grow linearly with users.
- Calling `getContext(principal, credentials)` for logins and assuming it shares the same pooling policy as a fixed service context.

## 6. Reusing a context for stateful operation sequences

Certain scenarios require keeping the same context across multiple operations within a bounded scope. For example, **LDAP Simple Paged Results** (RFC 2696) uses a cookie from the previous page; some directory servers tie the cookie to the connection that started the sequence.

Spring LDAP provides `SingleContextSource` to run multiple `LdapOperations` calls on the same context within a callback:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.support.SingleContextSource;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

class RelatedReads {
    private final ContextSource contextSource;

    RelatedReads(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    void work() {
        SingleContextSource.doWithSingleContext(
            contextSource,
            (LdapOperations operations) -> {
                LdapQuery q = LdapQueryBuilder.query()
                    .base("ou=people")
                    .attributes("uid")
                    .where("uid").is("alice");

                List<String> first = operations.search(
                    q,
                    (AttributesMapper<String>) attrs ->
                        String.valueOf(attrs.get("uid").get())
                );

                // Perform subsequent operations within the same callback
                // when holding a single context is genuinely required.
                // Use 'first' or process results; do not return the context outward.
                return null;
            }
        );
    }
}
```

In this example there is no mandatory reason to hold one context just for a single search; this is a **scoped callback pattern** for sequences requiring connection affinity. In real designs, enforce deadlines and ensure a connection is never held indefinitely. Verify the `SingleContextSource.doWithSingleContext` signature for your Spring LDAP version; callback APIs and packages may vary across library lines.

**Do not confuse context reuse with database transactions.** Two LDAP searches on the same context do not automatically provide a consistent snapshot. A sequence of modifications does not automatically form an atomic multi-entry transaction; an LDAP server guarantees transactional properties only when a specific transaction mechanism is supported.

## 7. Pooling and user authentication: the security boundary

The most critical aspect of pooling is identity.

Suppose the login flow works as follows:

1. Service account searches `uid=alice` to find the account's actual DN.
2. User binds with that DN and the password submitted by Alice to prove credentials.
3. After successful authentication, the service account may read attributes the application is permitted to use.

The two bind types serve distinct purposes. **Never return "valid password" simply because a service-account connection is available.**

In Spring LDAP, `LdapContextSource.getContext(principal, credentials)` is designed not to use native JNDI pooling for connections with runtime-supplied credentials. An important reason is ensuring password changes or account lockouts are not masked by stale connections during re-authentication. Do not wrap user-specific contexts in a shared service-account pool to "optimize" logins.

A typical authentication flow uses `LdapTemplate.authenticate`, involving a DN search (when needed) followed by a user bind attempt:

```java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;

class AccountAuthentication {
    private final LdapTemplate ldapTemplate;

    AccountAuthentication(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    boolean authenticate(String uid, String password) {
        if (uid == null || uid.isBlank()
                || password == null || password.isEmpty()) {
            return false;
        }

        EqualsFilter userFilter = new EqualsFilter("uid", uid);
        return ldapTemplate.authenticate(
            "ou=people",
            userFilter.encode(),
            password
        );
    }
}
```

`EqualsFilter` escapes filter values per LDAP syntax. Production implementations must handle connection errors, server errors, and authentication failures separately; never log passwords, and never pass an empty password to trigger an unintended anonymous bind. If an account must be locked out immediately upon a password change, test that exact policy with your server and provider; connection reuse must never break that requirement.

### Can pooling leak data across permissions?

Yes, if identities are misused or state leaks:

- User A has permission to view admin groups; a context bound as A enters a shared pool.
- User B only has permission to view public groups, yet accidentally borrows A's context.
- The LDAP server runs the search under A's identity, causing unauthorized data reads.

Beyond the principal, a context carries state such as request controls, JNDI environment properties, and StartTLS; if altered during a borrow without proper restoration before return, subsequent requests can be affected. Therefore, choose an appropriate pooling mechanism, never hand-roll a naive "list of contexts", and explicitly test identity/ACL isolation.

**Pools bound to a fixed principal** fit best with a least-privilege service account. For multi-tenant systems, separate namespaces/credentials/ACLs according to a clear auth design; never merge connections from two tenants simply because they share a server URL.

## 8. TLS, StartTLS, and connection reuse validity

Spring LDAP can connect to LDAP via:

- `ldaps://...:636`: TLS immediately upon opening the connection.
- `ldap://...:389` with **StartTLS**: upgrading an existing connection to TLS via an LDAP extended operation.
- `ldap://...:389` without TLS: suitable only in environments allowed by the security model; never send sensitive credentials over untrusted networks.

**StartTLS is especially sensitive to pooling:** it alters the security state of an active connection. Native JNDI connection pooling is not designed to fully track StartTLS state transitions; returning a connection to the pool after upgrading/downgrading TLS can be unsafe. Avoid native JNDI pooling with StartTLS, per JNDI documentation warnings; when StartTLS is required, use managed lifecycle integration and test permissions/TLS behavior for your exact Spring LDAP version.

With LDAPS, pooling must still ensure:

1. The truststore has the appropriate CA and a valid certificate chain.
2. Hostname verification matches the endpoint; never bypass SSL validation.
3. Pools do not reuse connections across unintended trust/credential configurations.
4. When server certificates rotate, test connection recreation and certificate validation; existing TLS connections may not immediately undergo a fresh handshake.
5. If considering native JNDI SSL pooling, confirm the provider is configured so `ssl` is included in pooled protocols.

Opening additional parallel connections can increase TLS handshakes and CPU pressure; conversely, holding idle connections too long risks firewall/server idle timeouts. Pooling is a balance among performance, reliability, and security.

## 9. Sizing the pool and handling queues

An **undersized** pool makes requests wait to borrow a context; an **oversized** pool forces the server to maintain too many sessions, handle excessive concurrent binds or queries, and hit resource limits.

### Initial estimation using throughput and connection hold time

Little's Law for a stable system suggests:

```text
Average concurrent operations ≈
  requests per second × connection hold time per request (seconds)
```

**Hypothetical** example: an endpoint hits LDAP 200 times/sec, holding a connection for an average of 40 ms each:

```text
200 requests/s × 0.040 s ≈ 8 average concurrent LDAP operations
```

The number **8** is an average estimate, not a mandatory `maxTotal=8` setting. Real traffic has bursts, p95 exceeds the mean, complex queries exist, alongside batch syncs, validation, and background jobs. Load-test with realistic concurrency and monitor pool queues to choose appropriate headroom.

| Parameter to monitor | If too low | If too high |
| --- | --- | --- |
| Max active/total | Many queued requests, timeouts, high tail latency | Wastes server sockets/memory; concurrent search pressure |
| Min idle | Cold starts after idle periods, TLS/bind spikes on bursts | Holds wasted resources, connections grow stale |
| Max idle | Frequent close/reopen churn during fluctuating load | Retains many unused connections |
| Max wait | Requests fail fast during bursts | Requests hang long, masking pool saturation |
| Validation frequency | Lends dead contexts and fails requests | Increases round trips, server CPU, and borrow time |
| Idle eviction | Too many expired connections sitting in pool | Aggressive eviction causes connection/TLS churn |

Specific setter/bean property names vary by `PoolingContextSource` and your pool library version. The table describes **concepts to configure and measure**, not a guaranteed API list across all versions.

### Per-instance pool vs. total connection count

If an application runs 12 replicas and each replica allows up to 30 connections, the directory server may see **up to roughly 360 connections** from this application alone when all pools expand fully. Export jobs, retries, and other services add even more. When setting limits, calculate across the entire cluster and directory server/load balancer quotas, not just a single JVM.

### Pooling is not a substitute for load limiting

Even with 100 connections, firing 100 heavy searches simultaneously can overload the directory server. For batch/export jobs, limit worker counts, enforce backpressure, and schedule wisely; for logins, prioritize latency and success rate. Raising pool size is a **hypothesis to test**, not a default fix for every high p99.

## 10. Stale connections, validation, eviction, and retries

Directory servers, firewalls, or load balancers can close TCP connections after an idle window. The client-side pool may still think the connection is alive; the first request after a quiet spell hits a connection reset or communication exception.

A diagnostic flow:

```mermaid
flowchart TD
    A["Request borrows context"] --> B{"Context still valid?"}
    B -->|Yes| C["Execute LDAP operation"]
    B -->|No| D["Discard broken context"]
    D --> E["Create new connection within pool limit"]
    E --> F["TLS and appropriate bind"]
    F --> C
    C --> G{"Operation succeeded?"}
    G -->|Yes| H["Close/return context cleanly"]
    G -->|No| I["Classify and handle error"]
```

Common countermeasures:

- **Test on borrow:** verify the connection before handing it to a request; adds borrow latency.
- **Test while idle:** periodically check and evict dead connections in the pool; requires an appropriate eviction scheduler.
- **Idle timeout/eviction:** drop long-idle connections before the server/firewall kills them.
- **Read/connect timeouts:** cap waits so requests do not hang indefinitely after network failures.
- **Failover/load balancing:** when the endpoint switches servers, paging cookies or session state may no longer work.
- **Selective retries:** retry only safe operations with bounds; distinguish reads, writes, and authentication.

**For read-only searches**, transient connection errors can be retried with backoff under an overall deadline. **For add/modify/delete/rename**, a timeout does not prove the server did not apply the change. Blind retries can duplicate side effects or fail with duplicate-entry errors; design for idempotency, state verification, and operation semantics. **For user binds with wrong passwords**, never retry unconditionally, as this can trigger account lockouts or aid brute-force attacks.

Validation on borrow itself hits the server; if the validator uses a broad filter or lacks permissions, the pool becomes a source of load and errors. Choose a lightweight validator suited to the service account's DN/base and ACLs, and measure validation overhead.

## 11. Recording metrics to verify whether pooling helps

Measure the impact of contexts and pools separately rather than looking only at `ldapTemplate.search` latency.

| Metric | Question to answer |
| --- | --- |
| End-to-end p50/p95/p99 by operation | How much faster do users receive results? |
| Context borrow time / pool wait | Are requests waiting on the pool or on the server? |
| Pool active/idle/pending counts | Is the pool hitting limits, saturating, or skewed? |
| New connections and TLS handshakes/sec | Did connection churn decrease? |
| Service binds and user binds/sec | Did optimization target the right bind without altering auth? |
| Context validation count/time/failures | Is validation expensive or misconfigured? |
| Server search time, entries, and bytes | Is the bottleneck actually search/filter or network/mapping? |
| Connection errors, borrow timeouts, read timeouts | Resilience of both pool and server |
| Server CPU, socket/session limits | Did increasing the pool overload the server? |
| JVM heap allocation/GC, blocked threads | Did pooling reduce object churn and blocking? |

**Never log passwords, raw credentials, private DNs, or user info in metric tags.** Use fixed operation names like `operation=searchByUid` or `operation=authenticate` with categorized outcomes. Note that LDAP error `invalidCredentials` can be a normal business outcome of a user bind; do not confuse it with pool/network errors.

### Example measuring application-layer search latency

```java
import java.util.List;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

class TimedLookup {
    private final LdapTemplate ldapTemplate;
    private final Timer searchTimer;

    TimedLookup(LdapTemplate ldapTemplate, MeterRegistry registry) {
        this.ldapTemplate = ldapTemplate;
        this.searchTimer = Timer.builder("ldap.operation.duration")
            .description("LDAP search end-to-end duration at client")
            .tag("operation", "personLookup")
            .register(registry);
    }

    List<String> search(LdapQuery query) {
        return searchTimer.record(() ->
            ldapTemplate.search(query,
                (AttributesMapper<String>) attrs ->
                    attrs.get("uid") == null
                        ? "" : String.valueOf(attrs.get("uid").get())
            )
        );
    }
}
```

`Timer` measures from call entry until mapping completes, **including borrow/validation time if applicable**. It does not isolate networking, bind, or server search time. To identify which component dropped after pooling, correlate with pool metrics, LDAP server metrics, socket/TLS metrics, or controlled-environment traces.

### Proper A/B benchmarking

1. **Keep the workload identical:** same base DN, scope, filter, returning attributes, result sizes, test user set, and permissions.
2. **Test unpooled mode:** measure latency, new connections/sec, TLS handshakes, binds, errors, and server CPU under steady load.
3. **Test controlled pooling:** same request rate and concurrency; warm up the pool properly before measuring steady state; measure cold start separately.
4. **Test multiple pool limits:** e.g., small/medium/large; observe active, idle, pending, timeouts, server CPU, and p99.
5. **Test validators:** compare test-on-borrow against idle validation policies on workloads with long quiet periods.
6. **Test connection failures:** server restarts, load balancer idle timeouts, brief network drops, and graceful shutdowns; check for improper retries or leaks.
7. **Verify permissions:** service lookups stay accurate, user binds immediately reflect password changes and lockouts, and principals never mix.
8. **Evaluate holistically:** p95/p99, throughput, error rates, and resources across **both application and server**; pick a configuration only when results are both correct and stable.

The table below **only illustrates how to read results** and is not a Spring LDAP benchmark:

| Option | Client search p95 | New connections/sec | Pool wait p95 | Notes |
| --- | ---: | ---: | ---: | --- |
| No pooling | 85 ms | 180 | None | Heavy repeated TCP/TLS and binds |
| Pool of 4 contexts | 70 ms | 5 | 32 ms | Small pool, many queued requests |
| Pool of 16 contexts | 29 ms | 1 | 3 ms | Well balanced under test load |
| Pool of 128 contexts | 41 ms | 1 | 1 ms | Server/concurrency may be overloaded |

These figures show why a larger pool is not necessarily faster. Always verify actual numbers, especially with multiple replicas or mixed search, bind, and modify workloads.

## 12. Typical incidents and how to isolate them

| Symptom | Hypothesis to check | Verification approach |
| --- | --- | --- |
| Fast p50 but high p99 | Pool exhaustion during bursts, validation, stale connections | Active/pending charts and borrow wait times |
| First request fails after 30 minutes idle | Firewall/load balancer dropped TCP | Test-on-borrow/idle eviction and appropriate keepalives |
| Login stays slow after enabling pool | User bind must genuinely authenticate; DN search still expensive | Separate service-search time from user-bind time |
| Login still succeeds after password change | Incorrect context/principal reuse or invalid auth cache | Inspect `authenticate` code path, identity/ACL, and pooling policy |
| User A's data appears in User B's request | Mixed principals in pool or broken caching/authorization | Stop reusing dynamic identities; test per-user permissions |
| Pool active count stays high without dropping | Context leaks, long-lived callbacks, export jobs | Check `close()`, lifecycle, and hold durations |
| High server CPU after raising pool size | Too many concurrent searches / unindexed filters | Lower concurrency, inspect search statistics/indexes |
| Random StartTLS errors after pooling | Reusing connections with incompatible TLS state | Disable native pooling for StartTLS, inspect lifecycle |
| Permission errors affect only certain tenants | Broken pool/credential/config separation across tenants | Verify pool identity and ACLs per tenant |
| Throughput unchanged after pooling | Server search/filter is the bottleneck | Measure server-side search time and candidates/indexes |

## 13. Hands-on exercise: optimizing a directory service with login and lookup

### Scenario

A Spring LDAP application runs across four replicas, connecting to `ldaps://directory.example.org:636`. The directory holds around 100,000 users under `ou=people,dc=example,dc=org`. The service handles two flows:

- **Profile lookup:** service account `cn=svc-reader,ou=system,dc=example,dc=org` searches `uid` via an equality filter, returning `cn` and `mail`.
- **Login:** the service account finds the user's DN, then a user bind validates the submitted password.

Currently, lookup p95 is 120 ms at 100 requests/sec; login p95 is 160 ms. The goal is to reduce latency while preserving authentication, TLS, and safe read permissions.

### Tasks

1. Diagram the lifecycle for each flow and distinguish service bind, user bind, `search`, and mapping contexts.
2. Configure a pool for the **fixed service account**; explain why a shared pool cannot skip user binds.
3. Choose 3 reasonable max pool sizes to test **per replica**, and calculate total maximum connections across all four replicas.
4. Instrument p50/p95/p99, active/idle/pending, borrow latency, connect/TLS/bind, server search time, and error rate.
5. Design tests for post-idle behavior, server restarts, user password changes, locked accounts, and two users with different ACLs.
6. Compare borrow-time and idle-time validation; measure added latency and extra LDAP operations generated by the validator.
7. Propose handling when the pool runs out of connections, when connections go stale, and when a timeout occurs during a modify operation.

### Solution hints

- Use a shared `LdapContextSource` with the service DN and valid TLS; wrap it in a pool with bounds and validation policies. Reuse `LdapTemplate` across requests while borrowing/returning contexts per operation.
- Password authentication still requires an individual user bind under current policies; never reuse a connection authenticated by someone else to infer a valid password.
- Testing max pool sizes of 8, 16, and 32 contexts per replica gives potential application-wide capacity up to roughly 32, 64, and 128 respectively; account for any other pools/identities and do not assume all connections are created upfront.
- Increasing pool size succeeds only if lookup p95/p99 drops, error rates do not rise, the server is not overloaded, and ACL/user-password tests remain accurate.
- On stale connections, discard broken connections, rebuild within time budgets, and retry only idempotent operations; never blindly retry entry writes without knowing whether the server already applied them.

### Self-check questions

**1. Is a singleton `LdapTemplate` a singleton LDAP connection?** No. The template is a shared execution API; connection count depends on `ContextSource` and pooling.

**2. Why can test-on-borrow slow down lookups?** Every borrow may trigger network validation; this is a trade-off to lower the risk of lending dead contexts.

**3. Why can `maxTotal=100` per replica be dangerous?** Multiple replicas multiply total connection capacity, raising concurrency and server load; calculate cluster-wide quotas.

**4. Can a service-account-bound context be used to verify a user's password?** No. A service account bind proves nothing about user credentials; authenticate against the user identity and active policy.

**5. Can one context be kept across multiple pages of LDAP paged results?** Yes, within a deadline-bounded scope using an appropriate mechanism like `SingleContextSource`; this supports paged search state and does not provide snapshot isolation.

## 14. Production readiness checklist

- [ ] Clearly identified context types, bind identities, permissions, and matching connection/TLS modes.
- [ ] Selected only **one** primary pooling layer for the service account per the Spring LDAP/JNDI version in use.
- [ ] Configured `ContextSource` as a shared bean; never create pools per request.
- [ ] Let `LdapTemplate`/`LdapClient` manage acquiring/returning contexts; manually obtained `DirContext` instances are always closed with `close()`.
- [ ] Never share a mutable `DirContext` across threads or hold it beyond its required scope.
- [ ] Separated service bind and user bind; password changes and account lockouts take effect properly.
- [ ] Never reuse contexts across different principals or tenants; ACLs and authorization are tested.
- [ ] Maintained TLS and certificate validation; never use native pooling arbitrarily with StartTLS.
- [ ] Configured sensible pool limits, borrow wait timeouts, validation, and idle eviction.
- [ ] Calculated max connections across **all replicas** and background jobs.
- [ ] Defined strategies for stale connections, server restarts, failovers, and timeouts.
- [ ] Separated read/write/auth retries; never blindly replay modify operations.
- [ ] Monitored p50/p95/p99, borrow wait, active/idle/pending, connects/binds, validation, and server load.
- [ ] Ran A/B benchmarks on identical workloads verifying **correct data, permissions, and auth**, not just higher throughput.

## References

- [Spring LDAP Reference – Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): context pooling, validation, and caveats with authentication sources.
- [Spring LDAP Reference – Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, native JNDI pooling, timeouts, and configuration.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): using `LdapTemplate`, `LdapClient`, ODM, and related APIs.
- [Spring LDAP API Documentation](https://docs.spring.io/spring-ldap/docs/current/api/): `LdapContextSource`, `PoolingContextSource`, and `SingleContextSource` by version.
- [Oracle JNDI Tutorial – LDAP Connection Pooling](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/pool.html): JNDI pooling eligibility, configuration, identity handling, and StartTLS.
- [Oracle JNDI Tutorial – How Connections Work](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/create.html): creating, using, and closing LDAP connections via JNDI.
- [RFC 4511 – Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511): bind, search, request/response, and result codes.
- [RFC 2696 – LDAP Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696): cookies and paged search lifecycle.
