# Configuring Timeouts, Pools, and Concurrency Limits for Your Infrastructure

In the **Deployment** chapter of **SPRING_DATA_LDAP**, an LDAP connection requires more than just the right URL, DN, and Bind credentials. A Java application may work well when tested with a few accounts, yet slow down or stop responding when deployed across multiple replicas, handling hundreds of concurrent requests, facing an overloaded LDAP server, or experiencing dropped network links. Three groups of parameters must work together:

1. **Timeouts:** how long an operation is allowed to wait at each step—connection, Bind, Search, and at the API layer?
2. **Pools:** how many connections/contexts can the application reuse, and under what safe conditions?
3. **Concurrency limits:** at any point in time, how many operations at most can be sent to the directory without exceeding either the client's or server's capacity?

Spring Data LDAP provides the `LdapRepository` model and `@Entry`/`@Id`/`@Attribute` mappings; Spring LDAP provides `LdapTemplate` and `ContextSource`. These APIs work against directories with hierarchical DNs, `objectClass`, and schemas, but **they have no built-in knowledge** of your CPU budget, maximum connection limits, load balancer timeouts, or deployed replica count. You must therefore design configuration from real measurements and infrastructure capacity.

**Objectives:** properly distinguish timeout layers; recognize pooling options and when not to pool; calculate concurrency budgets across replicas; apply backpressure, Search limits, and controlled retries; and observe, test, and roll out safe configurations.

## 1. Trace an LDAP Request Flow Before Picking Numbers

An HTTP request looking up an employee might pass through the following steps:

```mermaid
flowchart LR
    U["HTTP request"] --> A["Application service"]
    A --> G["Concurrency guard / budget"]
    G --> P["Borrow context / connection"]
    P --> N["DNS, TCP, TLS, Bind when needed"]
    N --> Q["LdapRepository / LdapTemplate Search"]
    Q --> L[("LDAP server / proxy")]
    L --> R["Map entry to Java DTO"]
    R --> U
```

Not every request opens a new connection and Binds; when reusing a context, some steps may be skipped or already completed earlier. However, **acquiring a context**, **sending the LDAP request**, and **waiting for the response** still consume resources. A single HTTP-layer request can trigger **multiple** LDAP operations—for instance, looking up a user's DN, searching groups, and reading attributes.

Different limit layers solve different problems:

| Mechanism | Primarily Controls | Does Not Guarantee |
| --- | --- | --- |
| **Connect timeout** | Time spent waiting to establish a network connection to the endpoint | Bounding the total duration of an HTTP request or LDAP Search |
| **Read timeout** | Time spent waiting for socket data/responses per provider behavior | The server completing the entire Search before the business deadline |
| **Search time limit** | Requested time limit for a Search operation | DNS, TLS handshake, borrowing a context, and post-Search processing |
| **Pool size** | Number of connections/contexts maintained and reused within one pool scope | Total concurrent LDAP operations across the whole cluster |
| **Concurrency limit** | Number of LDAP tasks the application allows to run concurrently | That a borrowed connection will not be slow, or the directory will not reject queries |
| **Request deadline** | Time budget to finish one use case/application request | Immediately aborting every JNDI operation blocked on I/O |

**There is no single timeout number for the entire system.** One call can be subject to multiple deadlines, and an outer timeout does not automatically interrupt a socket hanging at an inner layer.

## 2. Distinguishing LDAP Client Timeout Types

### 2.1. TCP Connect Timeout and Response Read Timeout

For the **JDK JNDI LDAP provider**, common environment properties are:

| JNDI Property | Unit | Practical Meaning |
| --- | --- | --- |
| `com.sun.jndi.ldap.connect.timeout` | **Milliseconds** | Wait limit for establishing a new TCP connection to the LDAP endpoint, per provider support |
| `com.sun.jndi.ldap.read.timeout` | **Milliseconds** | Wait limit for reading an LDAP response on the connection, per provider behavior |

These two names are **properties of a specific JNDI LDAP provider**, not constants of the LDAP protocol or mandatory settings across every client. They take effect according to the provider/JDK in use; for other clients or providers, consult their documentation.

For example, set connect timeout to `2_000` ms and read timeout to `4_000` ms. If the endpoint's port is unreachable, the application should not hang indefinitely waiting on TCP. If the socket opens but the server stops replying, the read limit helps the application thread escape unbounded waiting.

**Key point:** a read timeout does not guarantee the **entire** Search finishes within that duration. Searches returning many entries can stream results in chunks; the wait per read and the overall timeout are two different concepts. DNS, TLS handshakes, referral chasing, and context borrowing also have their own characteristics. Enforce a use-case deadline when you need to bound the whole operation.

### 2.2. Search Time Limit Is Not a Socket Timeout

JNDI `SearchControls` lets you configure a search time limit:

```java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(100L);
controls.setTimeLimit(2_500); // 2500 ms for Search, not 2500 seconds
controls.setReturningAttributes(new String[]{"uid", "cn", "mail"});
```

Here:

- `setTimeLimit(2_500)` sets **2,500 milliseconds** on `SearchControls`; the provider translates the request into the corresponding LDAP operation.
- The LDAP protocol carries a `timeLimit` field in **seconds**; rounding/conversion depends on the provider. Never assume millisecond-exact enforcement on the server side.
- The server may return LDAP code **`3 timeLimitExceeded`** if the Search exceeds the server-enforced limit.
- A Java-side socket timeout can occur **without** any LDAP response, so never automatically assign code `3` to every timeout.
- `setCountLimit(100)` is not pagination and does not mean the whole directory has only 100 entries.

Similarly, `LdapQueryBuilder` can express limits directly in the query:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .countLimit(100)
    .timeLimit(2_500)
    .attributes("uid", "cn", "mail")
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(uid);
```

`uid` must be passed into the filter via the builder/safe escaping API instead of raw string concatenation. Base `ou=people` is a relative DN when `ContextSource.base=dc=example,dc=org`. Timeout settings **do not replace** choosing an efficient base, scope, and filter.

### 2.3. Pool Timeouts and Application-Layer Deadlines

If using a bounded pool, the application needs a **wait timeout for borrowing a connection/context**. When a pool is exhausted, waiting indefinitely builds up a backlog and consumes request threads. Pool-specific APIs often expose a `maxWait`/borrow wait concept, though **the exact name and unit depend on the implementation**; you cannot use `SearchControls.setTimeLimit` to configure pool borrow wait timeouts.

A single request can span multiple timeout layers:

| Layer | Example | When Exceeded |
| --- | --- | --- |
| API gateway / reverse proxy | 8 seconds for one request | Client may receive 504/timeout even while LDAP is still running |
| Application use case | 6-second lookup deadline | Service stops waiting or fails per policy; align lower-layer timeouts |
| Permit/backpressure wait | Up to 200 ms | Controlled rejection/retry deferral if LDAP budget is exhausted |
| Pool context borrow | Up to 300 ms, if pool supports it | Reports pool exhausted or borrow timeout |
| New connection | 2 seconds | Reports transport/connect failure |
| Response wait | 4 seconds | Reports provider read timeout |
| Server-side Search | ~2.5 seconds requested | May return `timeLimitExceeded` or partial results |

**The values in this table are design examples only, not recommended defaults for every system.** Limits can overlap rather than adding up neatly to an exact sum. With retries, failovers, or multiple LDAP operations per request, cumulative time can exceed the budget even if each individual operation stays within its timeout.

## 3. Configuring JNDI Timeouts in Spring LDAP

Suppose a Spring Boot application uses a directory with base DN `dc=example,dc=org` over LDAPS:

```yaml
# application.yml — endpoint/credential example, not pool configuration.
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

`spring.ldap.urls` determines the endpoint; `spring.ldap.base` is the root DN; `spring.ldap.username` is the service account's Bind identity. These are **distinct** from JNDI timeouts and from individual query/repository bases. Use LDAPS or StartTLS with verified CA/hostname checks; never downgrade to unencrypted simple Bind to bypass timeout/certificate errors.

Example of configuring an `LdapContextSource` directly with JNDI environment properties:

```java
import java.util.Map;
import org.springframework.ldap.core.support.LdapContextSource;

public final class DirectoryContextFactory {
    public static LdapContextSource create(
            String bindDn, String bindPassword) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://directory.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn(bindDn);
        source.setPassword(bindPassword);
        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "2000",
            "com.sun.jndi.ldap.read.timeout", "4000"
        ));
        source.setPooled(false); // JNDI pooling not enabled
        source.afterPropertiesSet();
        return source;
    }
}
```

This is an example of **creating a ContextSource to illustrate timeout policy**, not an instruction to create a new context per incoming request. In a Spring application, you typically declare a container-managed `ContextSource` bean or configure Boot properties when supported by your version, and **never** instantiate a new connection source on every request.

If Spring Boot already auto-configures `ContextSource`, adding a custom bean can alter auto-configuration. Verify which bean `LdapRepository`, `LdapTemplate`, and authentication components actually use. Lookup accounts and user-authentication accounts may require **different ContextSources and pooling policies**.

**Important note on JNDI:** the JDK provider is the underlying runtime layer; `com.sun.jndi.ldap.*` properties are not a universal LDAP standard across every Java library. When upgrading the JDK/provider, test real timeouts by blocking network traffic or slowing the server, not merely checking that config properties loaded.

## 4. What Resources Does a Pool Actually Reuse?

When connecting to LDAP, a client typically performs TCP, TLS, possibly a Bind, and creates a context. Under steady traffic, opening and closing a new connection per request incurs network cost, TLS handshakes, CPU, and socket/file descriptor pressure. A pool **reuses** valid connections or contexts instead of recreating them constantly.

### 4.1. A Connection/Context Pool Is Not an Infinite Queue

```text
Application threads       Pool / ContextSource       LDAP Directory
     request A  ────┐
     request B  ────┼─> borrow  [conn 1] ───────> Search/Modify
     request C  ────┘           [conn 2] ───────> Search
     request D  ────────> wait / reject when capacity exhausted
```

A pool can cap **connections managed inside that pool**, but by itself does not guarantee the entire cluster uses only that many connections:

- One JVM may have multiple `ContextSource` beans, multiple pools, unpooled connections, or multiple Bind identities.
- An application has multiple replicas; each replica has its own pool.
- Referrals or failovers can open connections to other endpoints.
- Health checks, batch jobs, per-user LDAP authentication, and admin tasks may use separate connections.

Therefore, **pool size and concurrency limits must be reasoned about together**. An oversized pool can exhaust LDAP server connections/threads; an undersized pool builds queues and adds latency even while the server has spare capacity.

### 4.2. Common Pooling Options

| Implementation | Characteristics | What to Verify |
| --- | --- | --- |
| **No pooling** | Each context has its own connection lifecycle; simple state model | TCP/TLS/Bind overhead, new connection rate, latency |
| **JNDI LDAP connection pooling** | Connection reuse provided by the JDK LDAP provider | Provider properties, grouping by connection identity, TLS/StartTLS, max size/idle timeout, and eligibility for pooling |
| **Spring LDAP pooling module** | Pools contexts at the Spring LDAP layer; may support borrow limits/validation by version and module | Dependency version, pool configuration, validation, idle eviction, borrow timeout, TLS |
| **Pool provided by another client library** | Distinct settings and connection model | Do not apply JNDI properties to a non-JNDI library |

Never stack **JNDI pooling** underneath **Spring LDAP pooling** without fully understanding their lifecycles and limit semantics. Two nested pool layers make connection counts, Bind state, and dead-connection detection unpredictable.

### 4.3. JNDI Pooling and Commonly Confused Properties

For the JDK JNDI LDAP provider, requesting JNDI pooling typically involves the environment property:

```java
// Illustrative environment property on an LDAP Context.
env.put("com.sun.jndi.ldap.connect.pool", "true");
```

Several JNDI pool parameters are configured via **JVM system properties**, for example:

```text
-Dcom.sun.jndi.ldap.connect.pool.maxsize=16
-Dcom.sun.jndi.ldap.connect.pool.prefsize=8
-Dcom.sun.jndi.ldap.connect.pool.timeout=60000
```

**Do not confuse `connect.pool.timeout` with connect timeout or read timeout.** It governs idle lifetime inside the provider's pool, not how long an LDAP Search can run. JNDI pool settings are JVM-scoped and group connections by **connection identity** (address, authentication, relevant protocol settings). Thus `maxsize=16` **must not be treated as a ceiling of 16 connections for the entire application**, especially with multiple identities or endpoints. Each TLS or authentication mode also has specific pooling eligibility rules; never assume setting the property means every connection gets pooled.

In particular, when using **LDAPS** and intending to use JNDI pooling, verify that the JDK provider supports pooling for that protocol/authentication combination and that the appropriate pool protocol option is set. Never infer that a TLS socket is being reused simply because the URL starts with `ldaps://`.

### 4.4. StartTLS and Connection State: Do Not Reuse Arbitrarily

**StartTLS** begins on a plain LDAP connection and upgrades **that exact connection** to TLS before sending credentials. An LDAP connection also carries Bind state, controls, referrals, and potentially extended operations. Improper pooling risks reusing a context in the wrong state or reusing a connection where TLS was not properly established.

With Spring LDAP when using a StartTLS strategy, **disable JNDI pooling** per your library version/strategy guidance and verify the TLS lifecycle on context borrow/return. For example, `source.setPooled(false)` is a necessary safeguard at the `ContextSource` level. Never enable pooling simply because local dev throughput looks higher.

If StartTLS connection reuse is required, only adopt it when **the pool implementation genuinely supports it and preserves TLS and Bind state**, backed by compatibility testing against your JDK and server. Otherwise, prioritize correctness and security over saving handshakes.

### 4.5. Service Bind vs. User Bind

Applications often use a `directory-reader` account for searches, while user logins perform **Binds using each user's own credentials**. Never use a connection bound as identity A to execute a query requiring identity B's permissions merely because both share the same URL.

For authentication flows, inspect how Spring Security LDAP creates and closes contexts, authentication state, TLS, and permissions. A directory-reading pool for a **service account** is not automatically appropriate for thousands of distinct user identities. Pooling separate connections per user identity can cause connection counts to grow far beyond expectations.

## 5. Sizing Concurrency Limits from Your Directory's Actual Budget

**Concurrency** is the number of operations executing simultaneously, not requests per second and not strictly the socket count. An LDAP server may hold many open sockets while only handling a bounded number of complex Searches concurrently.

An initial estimate uses **Little's Law**:

\[
L \approx \lambda \times W
\]

Where:

- `L`: **average number of in-flight** LDAP operations.
- `λ`: average arrival rate, in **operations/second**.
- `W`: average processing time per operation, in **seconds**.

For example, suppose a system expects **300 LDAP operations/second** spread evenly across **4 replicas**, and steady-state average operation time is **80 ms = 0.08 seconds**:

```text
Average per replica:      300 / 4 = 75 operations/second
Average concurrency:      75 × 0.08 = 6 operations/replica

Suppose an experimental cap of 16 concurrent operations/replica:
Total app-enforced cap:   4 × 16 = 64 in-flight operations
```

`6` is an **average**, not the optimal pool size or sufficient for every burst. A cap of `16` is only a **test hypothesis** for load testing, not a safety guarantee. If the directory only sustains 40 heavy concurrent Searches, `64` is still too high. If another 20 instances from a different service hit the same LDAP cluster, this application's real budget must be smaller.

### 5.1. Questions to Answer Before Sizing

1. **How many concurrent connections and Searches does the directory allow** per docs/load tests? Are there separate limits per Bind account, IP, frontend, backend, or OU?
2. **How many replicas** can run at peak during autoscaling, overlapping rollouts, or batch runs? Include temporary pods during rolling deployments.
3. **How many LDAP operations does one HTTP request generate?** For example, looking up a user and then 5 groups is not one operation.
4. **What is the Search/Bind/Modify/Delete mix?** A wide subtree Search differs completely from a DN lookup or single-attribute Modify.
5. **What are average and p95/p99 latencies** under realistic load? Little's formula uses **average time**; use p95/p99 to evaluate tail latency and pick headroom, rather than plugging p99 directly into the average formula as if it were exact.
6. **What other clients share the directory?** IAM, HR sync, Linux NSS/SSSD, monitoring, provisioning jobs, external teams' apps.
7. **When the directory slows down 5–10x** due to replication or load, how high will in-flight requests climb without a guard?

**Set caps from the cluster-wide budget, then divide across replicas.** Never derive caps solely from the application's CPU count; the bottleneck may be the LDAP server, network, TLS, or filter indexes.

### 5.2. There Is No Single Pool Size for Every Operation Type

| Operation | Load Characteristics | How to Set Limits |
| --- | --- | --- |
| `lookup` by DN | Usually short if server and indexes are healthy | Can share a general read lane with a moderate cap |
| `search` by attribute | Depends on indexes, base/scope, and returned entry count | Set dedicated size/time limits and concurrency caps for broad queries |
| `bind` for login | Has authentication cost; bursts during peak login hours | Manage login rate limits/policies independently of the service-account pool |
| `modify`/`add`/`delete` | Writes; impacts schema/ACL/replication | Smaller caps based on risk and infrastructure; handle retries safely |
| `modify_dn` rename/move | Can rename entries/subtrees and affect references | Separate admin lane, low cap, full audit logging |
| Bulk synchronization | Huge entry counts and potential backlogs | Batch, checkpoint, backoff, and isolate budget from interactive APIs |

Prevent sync jobs from exhausting the pool and starving logins and lookup APIs. When needed, use **bulkheads** per functional group alongside an overall cap across all LDAP clients inside each replica.

## 6. Example of In-Flight Limiting in a Spring Data LDAP Adapter

A straightforward Java-layer control is a **`Semaphore`** limiting concurrent executing LDAP calls. The example below uses a cap of **16** and waits at most **200 ms** for a permit; these are illustrative values that must be tuned to infrastructure capacity.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

@Component
public final class LdapConcurrencyGuard {
    // Use one shared bean per JVM; do not instantiate per request.
    private final Semaphore permits = new Semaphore(16, true);

    public <T> T execute(Supplier<T> ldapOperation) {
        boolean acquired;
        try {
            acquired = permits.tryAcquire(200, TimeUnit.MILLISECONDS);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new DirectoryCapacityException(
                "Interrupted while waiting for LDAP capacity", ex);
        }

        if (!acquired) {
            throw new DirectoryCapacityException(
                "LDAP concurrency budget exhausted");
        }

        try {
            return ldapOperation.get();
        } finally {
            permits.release();
        }
    }
}

class DirectoryCapacityException extends RuntimeException {
    DirectoryCapacityException(String message) {
        super(message);
    }
    DirectoryCapacityException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Example usage in an adapter calling a repository:

```java
import java.util.List;

// guard and repository are injected via the adapter's constructor.
List<PersonEntry> people = guard.execute(
    () -> personRepository.findByUid(uid)
);
```

Meaning and limitations:

- Each `execute` call **holds one permit** for the entire synchronous call, including waiting to borrow a context, network I/O, and result mapping.
- `finally` releases the permit even when LDAP throws an exception; never let an exception permanently leak capacity.
- `tryAcquire` bounds wait time, creating **backpressure** instead of an unbounded queue.
- This is a **per-JVM/replica limit**, not a cluster-wide distributed semaphore. Autoscaling from 4 to 10 replicas raises the theoretical cap from 64 to 160 if the per-replica setting stays 16.
- The guard only protects **call paths routed through it**. Other queries calling `LdapTemplate` directly, Spring Security LDAP, or unguarded batch jobs can still add load.
- `Semaphore` does not abort a hung socket and does not configure connect/read timeouts; combine both mechanisms.

For observability, when a permit cannot be acquired, increment a bounded-label metric like `directory.ldap.rejected{reason="capacity"}` and return a dependency-overloaded error per your API contract (e.g., HTTP 503 or 429 depending on policy). Never silently turn overload into “entry not found.”

### 6.1. The Risks of Long Queues

A pool capped at 16 with 500 requests waiting to borrow can tie up threads and memory, and then **all time out together**. Enforce **bounded wait queues**, wait timeouts, and early rejection. For high-rate APIs, bulkheads + gateway rate limiting protect better than simply enlarging the pool.

Load budgets must account for request handling time when LDAP is unavailable; if timeouts are too long, hung requests pile up rapidly. That is why connect/read timeouts, pool wait, and concurrency caps must be tested together in the **same failure scenario**.

## 7. Pools and Guards Must Match Deployment Topology

### 7.1. Multiple Replicas: Remember Autoscaling and Rolling Deployments

Consider a cluster with:

```text
Lookup API path:
  Current replicas: 4
  Max replicas on autoscale: 8
  Concurrency limit / replica: 12

Max budget at 8 replicas:
  8 × 12 = 96 concurrent LDAP operations managed by the guard

If rolling updates allow 2 extra surge pods:
  10 × 12 = 120 concurrent operations possible
```

If the directory only allocates a budget of **80 concurrent operations** to this application, `12/replica` can breach the ceiling when scaling. Lower the per-replica cap based on max replicas, use cluster-wide quota coordination if strict enforcement is required, or tune autoscaling and budget sharing with other clients.

**Pool size is not divided automatically across replicas.** If each replica allows 32 connections, 8 replicas can open far more connections than expected; adding connections for health checks and user Binds increases socket counts further. Always calculate both **deployment-wide** and **per-LDAP-endpoint/identity**.

### 7.2. Multiple Endpoints and Failover

When `spring.ldap.urls` lists multiple LDAP URLs, endpoint selection and failover behavior depend on `ContextSource`/the provider. Never assume:

- Every server has identical capacity.
- Every endpoint holds identical data and naming contexts.
- Referrals automatically traverse with the right TLS and credentials.
- A timed-out Modify request definitely did not write.
- The connection pool automatically detects every idle socket closed by a load balancer.

When failing over to a surviving node, **all traffic may concentrate onto fewer nodes**. A two-server cluster does not mean you can always sustain 2x one server's budget: when one node goes down, the surviving node must withstand the load remaining after backpressure.

For write operations, distinguish timeouts before sending, timeouts waiting for a response, and explicit server errors. If `modify`/`modify_dn` completed on the server before the response was lost, blind retries can double-write or create conflicts. Design idempotency, read-back verification, DN/attribute reconciliation, and operation-specific retry logic.

### 7.3. Kubernetes and Health Probes

A probe that only checks whether the web process is alive **does not prove LDAP can serve business operations**. Conversely, requiring **every** liveness probe to Bind/Search LDAP can trigger mass simultaneous pod restarts during a directory outage, worsening the incident.

Distinguish clearly:

- **Liveness:** the Java process is still healthy; generally should not depend directly on temporary LDAP slowness.
- **Readiness:** whether the app is ready to serve LDAP-dependent traffic per policy; may use a short-cached dependency signal with tight timeouts so probes do not generate load.
- **Startup:** gives the app sufficient time to start and initialize connections without turning an LDAP outage into an uncontrolled restart loop.

If you use an LDAP probe, keep it lightweight, rate-limited, tightly timed out, and free of exposed credentials. Also emit dedicated dependency health metrics instead of relying solely on probes for observability.

## 8. Optimize Queries Before Enlarging the Pool

A large pool cannot rescue an overly broad Search or an unindexed filter. In hierarchical LDAP models, many performance bottlenecks stem from query structure:

| Optimization Target | Example | Impact |
| --- | --- | --- |
| **Search base** | `ou=people` instead of all of `dc=example,dc=org` when searching employees | Reduces branches scanned and risk of matching unintended entries |
| **Search scope** | `ONELEVEL` when only direct children are needed; `SUBTREE` when sub-OUs are truly needed | Avoids traversing unnecessary levels |
| **Filter** | `(&(objectClass=inetOrgPerson)(uid=lan))` | Constrains entries by schema and indexed attribute |
| **Directory-side indexes** | `uid`, `mail`, or `memberUid` matched to workload | Reduces entries the server must inspect, per LDAP server |
| **Projection** | Request only `uid`, `cn`, `mail` | Shrinks payload and mapper overhead |
| **Count/time limits** | `countLimit(100)`, `timeLimit(2500)` | Bounds a single query, though **does not** prove completeness |
| **Paged results** | LDAP paging when supported by the server | Limits per-page payload; requires handling cookies and final completeness |
| **Targeted caching** | Cache rarely changing profiles with controlled TTL | Cuts operation volume, but requires freshness and invalidation policies |

**Never cache access-control data casually** (group memberships, account status), as permission changes may need to take effect quickly. For large-scale syncs, properly handle size/time limits, referrals, and `PartialResultException` before deciding to delete/revoke accounts based on an entry's absence.

### 8.1. Prevent Filter Injection and DN Injection in Performance-Critical Queries

Some optimizations build dynamic filters. Never concatenate `"(uid=" + userInput + ")"` or construct DNs with `"uid=" + userInput + ",ou=people"`. Use `LdapQueryBuilder`/filter builders for filter values, `LdapNameBuilder` for DNs, restrict searchable attribute names, and enforce authorization.

An exploited filter via malicious input can force the server to scan huge numbers of unintended entries. **Query security and capacity planning are directly linked.**

## 9. Retries, Circuit Breakers, and Bulkheads: Choose by Error Type

When LDAP slows down or goes down, uncontrolled retries can trigger a **retry storm**: more failing clients generate even more load on the directory.

| Scenario | Retry? | Notes |
| --- | --- | --- |
| TCP connect timeout/connection refused | Can retry with a tight cap, backoff, and jitter | Respect request deadlines; avoid amplifying load across replicas |
| LDAP code `51 busy` or `52 unavailable` | May consider per server policy and use case | Never retry indefinitely; pair with a circuit breaker |
| LDAP code `49 invalidCredentials` | **Do not** auto-retry repeatedly with the same credentials | Can lock accounts, add load, and mask secret issues |
| LDAP code `50 insufficientAccessRights` | Generally do not retry | Fix ACLs/permissions; not a transient error |
| LDAP code `32 noSuchObject` | Generally do not retry immediately | Check DN/base and data; do not treat as a network failure |
| LDAP code `65 objectClassViolation` | Do not retry blindly | Fix schema or payload |
| LDAP code `68 entryAlreadyExists` | Do not blindly retry identical creates | Handle identifier/conflict resolution |
| Read-only Search network failure | Bounded retry when safe | Still check limits and completeness |
| Modify/Add/Delete/Modify DN response lost | **Do not retry blindly** | Server may have already applied it; read back/reconcile or use idempotency |

**Circuit breakers** stop calling a failing endpoint repeatedly; **bulkheads** cap concurrent work; **retries** are only for likely transient errors with remaining time budget. None of the three solves capacity problems if replica counts and pools are unbudgeted.

## 10. Monitoring to Verify Whether Configuration Fits

Do not watch application CPU alone. Collect **metrics, logs, and traces** at the LDAP adapter/`ContextSource` boundary alongside directory metrics:

| Signal | Grouping | What It Tells You |
| --- | --- | --- |
| `ldap_operation_duration` | Operation, endpoint ID, outcome | p50/p95/p99 Search/Bind/Modify; latency rising with load |
| `ldap_operation_inflight` | Operation or pool/endpoint ID | Active LDAP calls; proximity to concurrency cap |
| `ldap_capacity_rejected_total` | Reason `capacity`/`wait_timeout` | Requests rejected early instead of hanging |
| `ldap_pool_active`, `idle`, `waiters` | Pool ID | Whether the pool is exhausting contexts or holding too many idle connections |
| `ldap_connect_errors_total` | Endpoint ID, error family | DNS/TCP/TLS/timeouts, without fabricating LDAP result codes |
| `ldap_result_total` | Operation, **actual result code** if received | LDAP returns `0`/`3`/`4`/`49`/`50`/`51`/`52` ... |
| `ldap_retry_total` | Operation, error family | Retry storms or excessive failover operations |
| Server open connections / CPU / query latency | Per node/cluster | Bottleneck at the LDAP backend rather than Java client |

If a pool implementation does not emit a given gauge natively, instrument it properly or **leave it unset**—never fabricate numbers from assumptions. Not every Spring LDAP exception exposes a numeric LDAP result code; when no LDAP response arrived, record `error_family=transport` or `tls` and `result_code=unavailable`.

**Keep cardinality bounded:** never use UIDs, DNs, emails, filter strings, passwords, raw exception messages, trace IDs, or referral URLs as metric labels. Logs should only record request IDs, endpoint IDs, operations, and normalized error groups. For sensitive writes, audit logs may retain DN info in a separately protected store per data policy.

### 10.1. Example Metrics and Alerting Criteria

The thresholds below are **not universal SLOs** and must be calibrated from load tests:

- **Pool wait climbs steadily** while LDAP latency stays flat: check for an undersized pool/guard or large backlog.
- **p95/p99 LDAP Search rises alongside server CPU:** inspect filters, indexes, Search scope, and excessive concurrency before enlarging the pool.
- **Sudden spike in connection refused/TLS errors:** inspect listeners, firewalls, DNS, certificate rotation, and truststores; never disable TLS validation.
- **Capacity-rejection rate rises:** check autoscaling, concurrent sync jobs, and server budgets.
- **`bind` code 49 rises:** check secret rotation or authentication flows; do not mistake it for a connection pool error.
- **`search` code 3/4 rises:** Search limits are being hit; never silently treat truncated lists as complete.

Create dedicated dashboards for **actual total replica count** and **traffic from other applications** where available; one healthy replica does not guarantee the entire cluster stays within the LDAP budget.

## 11. Configuration Scenarios by Infrastructure

### 11.1. Small App, Low Traffic, Nearby Directory

The app has only 1–2 instances and a few requests per second. Prioritize clear TLS, connect/read timeouts, and `SearchControls`; **no complex pool is needed yet** if measurements show connection setup cost is acceptable. Keep a small concurrency guard to prevent surprises when unexpected jobs run. Operational simplicity can outweigh shaving a few milliseconds.

### 11.2. High-Throughput Lookup API, Fixed Service Bind

The app runs multiple replicas, each request executing a short Search. Consider a **pool verified to be compatible with LDAPS**, sized for peak load with a short max borrow wait. Use a guard to bound in-flight calls, budget across max replicas, and monitor pool active/idle counts alongside LDAP p99. Never let a full-directory export share the same budget as interactive APIs.

### 11.3. User Authentication via LDAP Bind

In login flows, each user has distinct credentials and Bind state. Separate its policy from the service-account pool. Ensure contexts are never reused across wrong identities, rate-limit logins and concurrent auth requests, and configure proper TLS and timeouts. Watch account lockout policies: **repeated retries with wrong passwords can cause security and lockout impacts**.

### 11.4. StartTLS with an Internal LDAP Directory

With StartTLS, do not enable JNDI pooling by default just to save handshakes. Verify that the StartTLS strategy upgrades TLS before Binding and manages connection state properly, then measure unpooled cost. When optimization is needed, only use a pooling strategy that explicitly supports StartTLS and is thoroughly safety-tested, or consider switching endpoints to LDAPS if infrastructure policy allows.

### 11.5. Batch Sync of Hundreds of Thousands of Entries

Isolate the job's budget from APIs, use indexed Search bases/filters, paging where supported, checkpoints, rate limits, and backoff. **Never** ignore size/time limits, referrals, or `PartialResultException` and assume the directory was scanned completely. If data is incomplete, never perform account deletions or revocations based on incomplete comparisons.

## 12. Testing Configuration Before Production Rollout

Testing requires both a **test directory** and **infrastructure characteristics** resembling production. Mock repositories verify application logic, but cannot measure TLS handshakes, server connection limits, real LDAP latency, or JNDI pool behavior.

| Test Case | How to Reproduce | What to Verify |
| --- | --- | --- |
| TCP connection refused | Wrong endpoint/closed test port | Clear connect timeout/error; requests do not hang excessively |
| TLS certificate/hostname error | Untrusted test CA or mismatched hostname | Connection safely rejected, no fallback to plaintext |
| Server accepts TCP but never replies | Simulate slow/hung LDAP reads | Read timeout and application deadline trigger properly |
| Slow Search | Broad base, many entries, or server limits | Search time limit, code 3 (if returned), and proper partial handling |
| Exceeding count limit | More entries than `countLimit` | Results are not assumed complete |
| Pool context exhaustion | Concurrent requests exceeding pool limit | Wait timeout/early rejection without unbounded thread queuing |
| Idle connection closed by server/LB | Close socket after idle timeout | Pool validation/eviction cleans dead connections without prolonged error streaks |
| Scaling replicas | Scale from 2 to 4, 8 pods | Total concurrent LDAP operations/sockets stay within budget |
| Rolling deploy replica overlap | Old and new run concurrently briefly | Enough headroom for temporary surge pods |
| LDAP node outage | Stop one node, fail over to another | No failover/retry storm; controlled recovery |
| Concurrent Search and batch | Trigger export job under API load | Bulkhead protects API; pool/queue not starved by job |
| User Bind authentication | Many concurrent user logins | No identity mix-up; password protection, rate limits, proper pooling |
| StartTLS | Upgrade TLS then Bind | No credentials sent before TLS; no invalid-state pooling |
| Modify/Modify DN timeout after server receives command | Simulate dropped response | No blind retry; entry state reconciled afterward |
| Cross-server referral | Naming contexts split across two endpoints | No TLS/ACL bypass; timeouts and completeness controlled |
| Special filter inputs | UID containing special filter chars allowed by schema | Filter builder escapes safely; no full-directory Search triggered |

### 12.1. Stepwise Load Testing

1. **Establish a baseline** with one replica and representative queries: measure RPS, mean/p95/p99 latency, Search counts, and new connections/second.
2. **Increase concurrency in steps** (e.g., 2, 4, 8, 16, 32) on a known dataset without changing all variables at once.
3. **Observe breaking points:** sharp p95 spikes, codes 51/52, rising pool waiters, high server CPU, timeouts, or unusual empty responses.
4. **Test autoscale/failover and batch runs:** ensure total load stays within budget, even with only one LDAP node left.
5. **Choose headroom:** set guards and pools below the breaking point, accounting for other clients; update whenever replica counts or workloads change.
6. **Retest with production-like TLS, accounts, schema, and referrals:** 10 local test users do not represent searching 100,000 entries or multi-domain topologies.

A load test report is only meaningful when it states replica count, operation mix, dataset size, endpoints, cache hit rate, timeouts, pool policy, and observed errors. Never copy a number like `maxPool=50` from another project without verifying it.

### 12.2. Units and Scope

Common mistakes that surface during deployment:

| Misconception | Accurate Understanding |
| --- | --- |
| `read.timeout=4000` means max 4s for the whole HTTP request | It is the provider's LDAP read timeout, not covering queues, retries, TLS, or mapping |
| `SearchControls.timeLimit(2500)` is 2,500 seconds | The Java API uses **milliseconds**; 2,500 ms = 2.5 seconds |
| JNDI `connect.pool.timeout=60000` is a 60s connect timeout | It is the **pool** idle/eviction timeout, not `connect.timeout` |
| Max pool size 16 means 16 connections cluster-wide | Pool scope is per JVM/connection identity; multiply by replicas, endpoints, and identities |
| Enlarging the pool fixes `sizeLimitExceeded` errors | Size limits depend on the query/server, not adding more sockets |
| Semaphore 16 guarantees only 16 operations cluster-wide | The example semaphore only caps **one replica** and calls routed through it |
| Search returning 0 entries means the directory is down | A successful Search matching no filter returns 0 entries; inspect LDAP codes |
| Modify timeout means the write definitely did not happen | The server may have committed before the response dropped; reconcile state |
| Liveness must fail whenever LDAP is temporarily slow | This can cause mass restart loops, making outages worse |

## 13. Deployment Checklist

1. **Secure connections:** mandatory LDAPS or StartTLS, verified certificates/hostnames, no secrets in repositories or logs.
2. **Separate timeout layers:** set provider connect/read timeouts, `SearchControls` limits, pool borrow waits, and application deadlines; verify with real fault tests.
3. **Pick an intentional pooling model:** never stack pools blindly; verify LDAPS, StartTLS, Bind identity, idle eviction, and validation.
4. **Calculate peak replicas:** include autoscaling, rolling deployments, batch jobs, other clients, and single-node LDAP loss.
5. **Bound in-flight calls and queues:** use bulkheads/guards and wait timeouts; reject early instead of queuing unboundedly.
6. **Optimize queries first:** base, scope, escaped filters, schemas/indexes, projections, size/time limits, and contract-compliant paging.
7. **Retry by operation and error:** backoff/jitter/circuit breakers for transient errors; never blindly retry bad credentials or uncertain writes.
8. **Monitor real signals:** p95/p99 latency, pool active/idle/waiters, rejections, in-flight calls, TLS/connect/read errors, and LDAP codes when returned.
9. **Configure probes appropriately:** avoid restarting all replicas due to transient directory overload.
10. **Load/failure test before rollout:** verify configuration under peak load, TLS, failover, pool exhaustion, referrals, and write operations.

## 14. Self-Check Questions

1. **Are `com.sun.jndi.ldap.connect.timeout` and `read.timeout` the same?** No. One bounds waiting to establish a connection; the other bounds waiting to read a response per provider support.
2. **Does `SearchControls.setTimeLimit(2500)` cap an entire HTTP request at 2.5 seconds?** No. It applies to the Search operation; the request has other steps and possibly retries.
3. **Why is `com.sun.jndi.ldap.connect.pool.timeout` not a connect timeout?** Because it governs JNDI pool lifecycle/idle eviction, not TCP connection establishment.
4. **Why does a pool size of 16 not mean 16 connections cluster-wide?** Because multiple replicas, endpoints, identities, pools, and separate clients open their own connections.
5. **At 75 LDAP operations/second and 80 ms average duration, roughly how many operations are in-flight on average?** Around 6 by `L = λ × W`; headroom and peak testing are still required.
6. **Should JNDI pooling be enabled by default with StartTLS?** No. TLS/Bind state must be managed and pooling support verified; typically JNDI pooling is disabled with StartTLS strategies.
7. **What does the `Semaphore` limit?** Concurrent calls routed through the guard **within that replica**; it does not replace socket timeouts or distribute cluster budgets.
8. **When the pool is exhausted, should every request wait indefinitely?** No. Use borrow timeouts/bounded queues and backpressure to avoid crashing the app.
9. **Does enlarging the pool fix an overly broad Search base or an unindexed filter?** No. Optimize the query and directory structure first.
10. **Why not immediately retry `Modify DN` after a socket timeout?** Because the server may have already renamed the DN; look up and reconcile state before resending.
11. **Why include rolling deployments when sizing concurrency budgets?** Because old and new pods overlap briefly, temporarily raising total concurrent LDAP calls.
12. **In a system with 8 replicas capped at 12 each, what is the max guarded concurrency?** Up to 96, excluding unguarded calls and other clients.

**Takeaway:** Configuring **timeouts, pools, and concurrency limits** for SPRING_DATA_LDAP is an **infrastructure-wide** design problem, not a single config knob. Timeouts prevent hanging indefinitely; pooling reduces connection overhead when paired safely with TLS and Bind identity; concurrency guards and backpressure protect the LDAP server from bursts and large replica counts. Base safe limits on load measurements, cluster-wide budgets, fault tests, and operation semantics rather than enlarging pools or retrying endlessly when the directory slows down.
