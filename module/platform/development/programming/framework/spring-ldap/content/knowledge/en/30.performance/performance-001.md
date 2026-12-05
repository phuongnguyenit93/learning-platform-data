# Bind, Search, and Context Creation Costs in Spring LDAP

In an application using **Spring LDAP**, the latency of a directory lookup call does not come solely from the server finding an entry. The application may also need to open a network connection, negotiate TLS, perform an LDAP `bind`, receive `search` results, and map Java data. If these steps are ignored, it is easy to optimize filters while the real bottleneck is creating a new connection per request, or enabling pooling while still waiting in the pool queue.

This lesson belongs to the **Performance** chapter and focuses on how to identify, measure, and optimize **context creation – bind – search** costs when using `ContextSource`, `LdapTemplate`, `LdapClient`, or LDAP Object-Directory Mapping (ODM). Examples use a hypothetical directory tree `dc=example,dc=org` with users located under `ou=people,dc=example,dc=org`.

## 1. Where do the three types of costs lie?

Distinguish between the following concepts:

| Concept | Nature | Where time can be spent |
| --- | --- | --- |
| **Context** | JNDI `DirContext`/`LdapContext` object provided by `ContextSource` to perform operations | Acquiring a context from a pool or creating a new one; may involve DNS, TCP, TLS, and opening an LDAP session |
| **Bind** | LDAP operation establishing identity/authentication on a connection, typically with a DN and password or SASL mechanism | Network request–response round trip and credential verification on the server |
| **Search** | Query on a base DN, search scope, and LDAP filter to retrieve entries/attributes | Waiting for pool/connection; permission checks; index/filter processing; entry traversal; transferring results; decoding/mapping |
| **Closing/returning context** | Finishing the use of the JNDI object after an operation | Returning the connection to the pool if pooling is valid, or closing the connection; may add lifecycle overhead |

`LdapTemplate` manages acquiring and releasing the context for most of its operations. `LdapClient` provides a higher-level fluent API but still relies on LDAP connections/contexts underneath; ODM adds the cost of mapping entries to objects. Therefore, switching API names does not automatically eliminate network costs.

### Flow of a query

```mermaid
flowchart TD
    A["Request enters application"] --> B["LdapTemplate / LdapClient"]
    B --> C["ContextSource acquires DirContext"]
    C --> D{"Suitable connection in pool?"}
    D -->|No| E["DNS / TCP / TLS if needed"]
    E --> F["Bind with appropriate identity"]
    D -->|Yes| G["Borrow context / connection"]
    F --> H["LDAP SearchRequest"]
    G --> H
    H --> I["Server evaluates ACL, index, filter, scope"]
    I --> J["Receive SearchResult / attributes"]
    J --> K["Map results to Java"]
    K --> L["Close context or return to pool"]
```

The diagram shows a *typical scenario*, not a guarantee that every call triggers a `BindRequest`. A new context may use configured credentials, whereas a context acquired from a pool may reuse an already-bound connection. Exact behavior depends on the JNDI provider, authentication type, TLS, and pooling configuration. JNDI may also defer opening the connection until an actual network operation occurs; do not infer cost from the number of constructor calls.

## 2. Separating connection, bind, and search costs

An approximate model can be used for measurement planning:

```text
First time / no reuse:
T ≈ T_DNS + T_TCP + T_TLS + T_bind + T_search + T_transfer + T_mapping

Reusing a connection bound with a service account:
T ≈ T_borrow_pool + T_search + T_transfer + T_mapping

Authenticating a user password via LDAP bind:
T ≈ T_find_DN_if_needed + T_user_connection + T_user_bind (+ T_read_attributes)
```

These are **components to measure**, not strictly independent additive terms across every JNDI provider. For example, DNS may be cached, TLS may resume a session, or a "get context" call may already include TCP and bind. When collecting measurements, define the boundary of each metric to avoid double-counting.

Hypothetical example for a user lookup operation, on the same network and server:

| Hypothetical component | New connection per request | Reusing service account connection |
| --- | ---: | ---: |
| TCP/TLS establishment | 18 ms | 0 ms |
| Service bind | 6 ms | 0 ms |
| Borrow context from pool | 0 ms | 1 ms |
| Server search processing and data return | 9 ms | 9 ms |
| Result mapping | 2 ms | 2 ms |
| **Illustrative total** | **35 ms** | **12 ms** |

The numbers above only serve to point out saveable components; they are **not a Spring LDAP benchmark**. For a heavy 500 ms search, improving connection setup by 20 ms will have a smaller impact. For a very fast lookup query, that same 20 ms may account for most of the latency.

## 3. Context creation cost and `ContextSource` configuration

In Spring LDAP, `LdapContextSource` is where the server address, base DN, access identity, and JNDI properties are configured. Typically, creating an `LdapTemplate` bean does not immediately mean creating an LDAP connection per request; LDAP operations ask `ContextSource` to provide an appropriate context.

Example Java bean configuration (Java 17+, compatible Spring Framework/Spring LDAP):

```java
import java.util.HashMap;
import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
class LdapConfiguration {

    @Bean
    LdapContextSource ldapContextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://directory.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn("cn=svc-reader,ou=system,dc=example,dc=org");
        source.setPassword(System.getenv("LDAP_BIND_PASSWORD"));

        Map<String, Object> environment = new HashMap<>();
        environment.put("com.sun.jndi.ldap.connect.timeout", "3000");
        environment.put("com.sun.jndi.ldap.read.timeout", "3000");
        source.setBaseEnvironmentProperties(environment);
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
```

Here:

- `setBase("dc=example,dc=org")` causes relative bases such as `ou=people` to resolve within that tree. Do not append `dc=example,dc=org` again in queries if the API uses a relative base, otherwise the DN may become invalid.
- `connect.timeout` limits connection establishment time and, in some JNDI pooling configurations, the wait time to borrow a connection; `read.timeout` limits response wait time at the JNDI layer. They are **different** from the LDAP search `timeLimit`.
- `ldaps://` protects transport when certificates and hostnames are properly verified. Configure an appropriate truststore; never disable certificate verification for extra performance.
- Reading the service account password from an environment variable is only a minimal example. In production, use a managed secret provisioning mechanism and do not log credentials.

### Factors that increase connection creation cost

1. **Network path:** latency to the domain controller/LDAP server, DNS, or load balancer; cross-region connections are usually slower.
2. **TLS:** full handshake, certificate validation, and TLS session reuse capability; opening connections repeatedly duplicates this work.
3. **Server limits:** connection limits, bind rate limits, concurrent operation limits, and CPU resources.
4. **Referrals and multiple URLs:** queries redirected to another server may require additional connections or binds.
5. **Insufficient pool or expired connections:** requests wait to borrow, or borrow a connection closed by the server and then recreate it.

**Practical symptom:** if lookup p95 spikes at the exact same time TCP opens, TLS handshakes, or binds/second increase, inspect the context lifecycle before modifying LDAP filters.

## 4. Bind cost: service account vs. user login

**Service bind** uses a technical identity (e.g., `cn=svc-reader,...`) for lookups and can be reused across operations with the same permissions. **User bind** uses the logging-in user's own identity and password for server authentication. The two purposes are not interchangeable.

In Spring LDAP, a common authentication pattern is finding the user DN and then attempting to bind with the supplied DN and password. For the `LdapTemplate.authenticate(base, filter, password)` variant, the API documentation describes a flow consisting of searching for a single matching entry and using the resulting DN to bind; therefore a single login may involve **at least one search and one user bind**.

Example:

```java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;

class DirectoryAuthentication {
    private final LdapTemplate ldapTemplate;

    DirectoryAuthentication(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    boolean checkPassword(String uid, String password) {
        // Must validate uid/password before calling.
        EqualsFilter filter = new EqualsFilter("uid", uid);
        return ldapTemplate.authenticate(
            "ou=people",
            filter.encode(),
            password
        );
    }
}
```

`EqualsFilter` builds a filter expression with escaping for the supplied value. The three-argument method returns a boolean for standard authentication cases; you still need to separately handle connection errors, server errors, and exceptions appropriate for the library version in use. Do not log passwords, do not concatenate `uid` directly into the filter, and do not perform unintended anonymous binds (especially when the password is empty).

Key points to remember when optimizing:

- **Lookups with a service account:** proper connection reuse usually avoids repeated connection establishments and service binds.
- **User password login:** credentials must still be verified with the server according to policy; never treat a connection bound with a service account as proof that a user password is valid.
- **Knowing the user DN from a reliable rule:** some systems can bind directly, skipping the DN search step; only do this if the DN structure and identity rules are genuinely stable and secure.
- **Failed binds also consume resources:** brute force or repeated invalid attempts can generate load; protect inputs with rate limiting, account lockout policies, and proper monitoring.

Special note: `ContextSource.getContext(principal, credentials)` in Spring LDAP intentionally does not use **native JNDI connection pooling** when specific credentials are provided, so that password changes take effect promptly. Therefore, do not expect enabling `setPooled(true)` to make every user bind "free".

## 5. Search cost: choosing the right base, scope, filter, and attributes

Search latency depends on both how the client phrases the question and the capabilities of the directory server. The four fundamental parameters are:

| Parameter | Impact on performance | How to choose |
| --- | --- | --- |
| **Base DN** | Determines the directory subtree to examine | Narrow down to `ou=people`, `ou=groups`, or the required branch |
| **Search scope** | `OBJECT` / `ONELEVEL` / `SUBTREE` correspond to traversal depth | Use the narrowest scope that still yields sufficient results; `ONELEVEL` does not search nested child OUs |
| **Filter** | Determines candidate entry count and index usability | Prefer equality on indexed attributes (such as `uid` if the server has an index configured) |
| **Returning attributes** | Determines data transfer volume and mapping work | Only fetch `cn`, `mail`, etc., when photos, blobs, or all attributes are not needed |

Example of a clearly bounded search:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record UserView(String commonName, String email) {}

class DirectoryUsers {
    private final LdapTemplate ldapTemplate;

    DirectoryUsers(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<UserView> findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.ONELEVEL)
            .attributes("cn", "mail")
            .countLimit(50)
            .timeLimit(2000)
            .where("uid").is(uid);

        return ldapTemplate.search(
            query,
            (AttributesMapper<UserView>) attrs -> {
                String cn = attrs.get("cn") == null
                    ? null : String.valueOf(attrs.get("cn").get());
                String mail = attrs.get("mail") == null
                    ? null : String.valueOf(attrs.get("mail").get());
                return new UserView(cn, mail);
            }
        );
    }
}
```

`LdapQueryBuilder` supports `base`, `searchScope`, `attributes`, `countLimit`, and `timeLimit`. In the example, both the result limit and time limit are deliberate; values must be chosen based on business requirements, server capacity, and actual SLOs. `timeLimit(2000)` is the search time limit parameter in milliseconds, not a replacement for connect/read timeouts. If users are organized across nested OUs, `ONELEVEL` will miss them; switch to `SUBTREE` or redesign the base.

### Why can a filter be very expensive?

- `(uid=alice)` is usually efficient if `uid` has a corresponding index, though each server's schema/index configuration determines the outcome.
- `(cn=*an*)` with leading or mid-string wildcards may have difficulty utilizing indexes and has to scan many candidates.
- `(objectClass=*)` combined with `SUBTREE` at a broad root easily retrieves too many entries.
- Filters with many `OR` branches or complex combinations increase planning and matching overhead; indexing and optimization vary by LDAP product.
- Even if the server returns only a few entries, requesting all attributes—especially binary or multi-valued attributes—can still cause slowdowns from network transfer and mapping.

**Security is directly tied to performance:** use `LdapQueryBuilder.where(...).is(value)` or `Filter` classes to escape input data. Concatenating input directly into `(uid=...)` both opens the door to LDAP injection and can produce unintended resource-heavy queries. Limiting result counts on the client does not replace server-enforced size limits, time limits, and access control.

### Bulk search and pagination

A UI displaying 500 members can cause **N+1 searches** if it fetches the list and then looks up each person individually. Depending on the data model, consider fetching the exact attributes in one search, using size-bounded group filters, or batching appropriately. For queries returning many entries, consider **LDAP Simple Paged Results** (RFC 2696) if the directory server supports it; pagination reduces the payload per response but does not automatically make a bad filter cheap. When paginating, you must handle cookies, server limits, and data changes between pages.

With ODM, map only what is needed for the use case; with `LdapClient`, still set equivalent base, filter, scope, and attributes. Measure mapping time as well, since large object-creation/attribute-reading overhead can overshadow server search time.

## 6. Pooling: reduces context creation but does not eliminate all costs

**Connection/context pooling** reuses established LDAP connections so sequential operations do not repeatedly create connections and perform service binds. Spring LDAP has two common approaches:

| Approach | Key characteristics | Caveats |
| --- | --- | --- |
| **Native JNDI pooling** (`LdapContextSource.setPooled(true)`) | Pool managed by the Java LDAP provider; few inspection and maintenance options | Defaults to `false` in Spring LDAP; many properties configured at JVM level; has limitations with TLS and connection state changes |
| **Spring LDAP `PoolingContextSource`** | Wraps `ContextSource` and manages the pool, allowing validation of whether a context is still usable | Has borrow/return and validation overhead; requires tuning size, timeout, and idle checks |

Evaluate `PoolingContextSource` for your specific library version if detailed pool configuration and monitoring are needed. In particular, `PoolingContextSource` assumes read-only contexts (and read-write contexts respectively) share the same authentication environment. **Do not wrap a `ContextSource` that derives dynamic user principals from `AuthenticationSource` in a shared pool**, because a context authenticated by a previous user could be reused with the wrong identity for a subsequent user. This is a data security issue, not merely a performance issue.

Do not enable native JNDI pooling by default when using **StartTLS** or when changing principals/security state on a connection. JNDI does not fully track those state changes. With **LDAPS**, pooling behavior and SSL support depend on JNDI/JVM configuration; verify empirically on the target deployment. Prefer secure TLS configuration and pooling explicitly supported by the library.

A pool is not infinite either. Suppose the server handles up to 20 concurrent fast queries, but the pool only allows 4 contexts: the remaining 16 requests may sit in a queue even though the server is not overloaded. Conversely, sizing the pool too large can push the server past its connection/bind limits, worsening tail latency.

Parameters to balance together:

1. **Max active/total:** number of connections usable concurrently, correlated with concurrent load and server capacity.
2. **Max/min idle and lifetime:** avoids recreation under fluctuating load without holding too many unused connections.
3. **Validation on borrow/idle:** reduces errors from dead connections; each probe can add an LDAP search and latency.
4. **Pool wait timeout:** caps excessive queuing time; coordinate with `connect.timeout`, `read.timeout`, and request deadlines.
5. **Identity separation:** pool service accounts with fixed permissions; handle user binds under a separate authentication lifecycle.

A `DirContext` borrowed from a pool must be returned through Spring-managed mechanisms. Do not hold a context in a singleton variable, cache it arbitrarily, or share a single `DirContext` instance across multiple threads. Use `LdapTemplate` to prevent leaks caused by forgetting to release resources.

## 7. Measuring and identifying bottlenecks

At least two observation layers are required: **client (application)** and **directory server**.

| Observation | Example metrics | Diagnostic question |
| --- | --- | --- |
| Client end-to-end | throughput, p50/p95/p99 by operation type | Which search or login is slow? |
| Connection and TLS | new connections/sec, TLS handshakes, connect errors, DNS | Are connections being recreated continuously? |
| Pool | active/idle, pending/wait time, borrow timeouts, validation failures | Are requests waiting on the pool or the server? |
| Bind | binds/sec by service/user type, aggregated auth failures | How many binds does one request trigger? |
| Search | query count, **categorized** scope/filter, entry/byte count, server time | Is the search too broad or missing an index? |
| Server | CPU, I/O, search candidates/examined, index usage, size/time limits | Is the directory server itself bottlenecked? |

Time the **entire** LDAP call first, then break it down using pool/server metrics or tracing in permitted environments. You cannot reliably deduce individual components from a single stopwatch wrapped around `ldapTemplate.search`. When tagging metrics, use fixed labels like `operation=searchByUid`, `result=success/error`; do not include passwords, full DNs, filters with personal values, or user UIDs in tags/logs.

Example using Micrometer to measure overall latency:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

class MeasuredDirectoryLookup {
    private final LdapTemplate ldapTemplate;
    private final Timer searchTimer;

    MeasuredDirectoryLookup(LdapTemplate ldapTemplate,
                            MeterRegistry registry) {
        this.ldapTemplate = ldapTemplate;
        this.searchTimer = Timer.builder("directory.ldap.operation")
            .description("Client-side LDAP processing duration")
            .tag("operation", "searchByUid")
            .register(registry);
    }

    List<String> findNames(LdapQuery query) {
        return searchTimer.record(() ->
            ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs -> attrs.get("cn") == null
                    ? "" : String.valueOf(attrs.get("cn").get())
            )
        );
    }
}
```

`Timer` measures the duration until `search` returns and mapping finishes; it **includes pool wait time** if any. To find the root cause of a p99 spike, correlate timestamps with LDAP server metrics, pool metrics, connection errors, and TLS metrics rather than looking at a single aggregate chart.

### Reproducible benchmarking process

1. **Set a target:** for example, "uid lookup p95 under 80 ms at 150 requests/sec" and define the read/login/write ratio.
2. **Prepare realistic data:** entry counts, OU depth, indexes, ACLs, and attribute lengths; use test data, never real passwords.
3. **Warm up the application:** initialize the JVM, relevant caches, and pool/TLS per scenario; separate cold-start and steady-state results.
4. **Run three scenarios:** no pooling, moderate pooling, larger pooling; keep filters, data, and concurrent client count constant across scenarios.
5. **Measure separately:** service-bind lookups, user-bind logins, broad filters, indexed filters; capture p50/p95/p99, throughput, and error rate over a sufficiently long duration.
6. **Check limits:** timeouts, rate limits, LDAP server size limits, connection counts, server CPU; fast timings caused by queries returning incomplete entries are not a successful optimization.
7. **Compare under control:** change one key parameter at a time; record configuration, workload, sample count, and latency distribution so others can reproduce it.

Do not rely only on averages: a few reconnects or pool exhaustions can drive p99 very high while p50 still looks good.

## 8. Diagnosing common scenarios

| Symptom | Hypothesis to check | Experiment or remediation |
| --- | --- | --- |
| Simple lookup occasionally takes ~100–300 ms | Connection/TLS recreated, slow DNS, pool expiration | Compare cold/warm, count connects/binds, inspect pool and network |
| High LDAP server CPU, consistently slow searches | Unindexed filter, overly broad base, or too many entries | Narrow base/scope, inspect server explain/statistics/indexes |
| p95 increases under higher concurrent users | Pool wait, server connection/worker limits | Measure active/pending, scale up carefully, reduce concurrency |
| Slow login but fast profile reads | DN search + user bind; auth policy or routing to a different server | Measure each auth step, check DN base/filter, do not skip bind |
| First request fails after an idle period | Stale connection closed by server/load balancer | Configure validation/eviction, timeouts, and selective retries |
| Missing displayed data after optimization | Smaller scope/size limit or incomplete pagination | Verify expected total entry count and handle result codes/cookies |
| Using a pool does not seem faster | Search is the bottleneck, or validation/pool wait is too high | Compare per-layer metrics; check timeouts and pool size |

**Conditional retries:** a *read-only* operation can be retried after a transient connection error, using backoff and a deadline. Do not retry indefinitely, do not automatically repeat binds with wrong passwords, and be especially cautious with add/modify/delete entry operations since the server may have already applied the change even though the client received a timeout.

## 9. Hands-on exercise: finding bottlenecks in a login flow

Suppose a login API currently does the following:

1. Uses the service account to search `uid` in `ou=people` to get the user DN.
2. Binds with the user's DN and password to authenticate.
3. Uses the service account to search group information by `member=<user DN>`.
4. Converts the required attributes into a response.

Exercise requirements:

- Diagram the operation sequence and mark where **service search**, **user bind**, **group search**, and **context acquisition** occur.
- Instrument metrics for each step (without logging credentials or real UIDs); measure p50/p95/p99 at low load and concurrent load.
- Narrow the base/scope; select required returning attributes; verify indexes for `uid` and `member` according to the server type.
- Test pooling **only for the fixed service account context**, then re-measure new connections, pool wait, binds, and total latency.
- Verify that auth results remain accurate on password changes, account lockouts, duplicate/non-existent users, and when the pool holds stale connections.

**Sample analysis:** if service searches total 10 ms, user bind takes 40 ms, and group search takes 15 ms, eliminating 10 ms of service-account connection overhead reduces only part of the latency. The next step should be checking the network route and user bind policy; never cache password authentication in a way that compromises freshness or bypasses security policy.

## 10. Operations checklist

- [ ] Clearly distinguish **context acquisition**, **service bind**, **user bind**, **search**, and mapping in traces/metrics.
- [ ] Set base DN, scope, properly escaped filters, and returning attributes as required.
- [ ] Configure appropriate connect, read, and search timeouts and result limits.
- [ ] Pool reuses contexts only within the same identity/permission scope; configure validation, eviction, and limits.
- [ ] TLS and certificate validation are maintained; never use connection reuse to skip user bind.
- [ ] Monitor p95/p99, errors, connection counts, pool wait time, and server performance.
- [ ] Test sufficient entry counts, timeout cases, password changes, connection errors, and multi-OU data.
- [ ] Every optimization is evaluated via benchmarks with the same workload, before/after figures, and error rates.

## References

- [Spring LDAP – Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `LdapQueryBuilder` parameters including base, scope, attributes, count/time limit, and filter.
- [Spring LDAP – LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): search, authenticate, and operation lifecycle.
- [Spring LDAP – Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, default limits, and native JNDI pooling.
- [Spring LDAP – Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): `PoolingContextSource`, validation, configuration, and limitations with dynamic authentication.
- [Oracle JNDI – Connection Pooling](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/pool.html): pooled connections behavior and warnings regarding StartTLS/security state changes.
