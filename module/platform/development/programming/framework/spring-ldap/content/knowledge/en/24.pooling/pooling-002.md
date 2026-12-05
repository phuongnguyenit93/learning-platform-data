# PoolingContextSource and Context Lifecycle

In **Spring LDAP**, `ContextSource` is the allocation point for contexts used in DN lookups, filter searches, attribute reads, and entry updates in the directory service. `PoolingContextSource` is a specialized `ContextSource`: it wraps an underlying context source and manages a **pool of `DirContext` instances**, enabling reuse of already-initialized contexts across multiple LDAP operations instead of always creating new ones.

This lesson belongs to the **Pooling** chapter of **SPRING_LDAP**. The focus is on how `PoolingContextSource` allocates, lends, receives back, validates, and destroys contexts; how it integrates with `LdapTemplate`, `LdapClient`, or ODM; how to manage TLS connections and authentication safely; and finally how to handle errors, measure effectiveness, and avoid context leaks.

## 1. Distinguishing Context Source, Context, and Pool

| Concept | Purpose | Lifecycle |
|---|---|---|
| `LdapContextSource` | Holds the URL, base DN, bind account, and how contexts are created to access LDAP | Spring manages the bean; each created context has its own lifecycle |
| `DirContext` / `LdapContext` | Environment for performing `search`, `getAttributes`, `modifyAttributes`, and directory operations | Must be closed by the borrower or have closing managed by the template |
| `PoolingContextSource` | Wraps the underlying `ContextSource`, manages the pool, and returns context wrappers to callers | Decides context creation, lending, validation, returning, and destruction |
| `LdapTemplate` | Business API that acquires and releases contexts automatically for LDAP operations | Each operation manages context acquisition/release under the Spring contract |

A regular context represents a working session holding authentication state, configuration, and underlying resources. When acquiring a context through a pool, external code receives a **wrapper** such as `DelegatingDirContext` or `DelegatingLdapContext`. The wrapper forwards LDAP commands to the real context and retains information to return the context to the pool when `close()` is called.

`PoolingContextSource` in the `org.springframework.ldap.pool.factory` package uses separate context groups for the read path (`getReadOnlyContext()`) and the write path (`getReadWriteContext()`). Splitting into groups does not mean the two groups automatically use different identities; actual permissions still depend on the underlying `ContextSource` and authentication configuration. A pool is not a `search` result cache and does not grant new LDAP permissions.

## 2. Lifecycle: Borrow, Use, Return, and Destroy

An access cycle goes through the following steps:

1. **Request:** `LdapTemplate` or JNDI code calls `getReadOnlyContext()` / `getReadWriteContext()`.
2. **Borrow:** the pool looks for an idle context in the matching group. If none is available and limits allow, the pool asks the underlying `ContextSource` to create a real context. If allocation capacity is exhausted, the request waits or fails according to policy.
3. **Pre-borrow validation (if enabled):** `DirContextValidator` attempts a lightweight operation to detect contexts that have lost their connection.
4. **Use:** the caller operates on the wrapper; the context is **active** and must be treated as owned by exactly one borrow.
5. **Return:** the caller executes `close()` on the wrapper, typically in a `finally` block. A valid context returns to **idle** and can be borrowed next time.
6. **Eviction and destruction:** contexts that are broken, excess, past idle limits, or cleaned up on pool shutdown are destroyed according to pool policy; underlying connections are released.

```mermaid
flowchart TD
    A["Request read or write context"] --> B{"Matching idle context available?"}
    B -->|Yes| C["Take idle context"]
    B -->|No, capacity available| D["Create context from underlying source"]
    B -->|No, limit reached| E["Wait or report exhausted resources"]
    C --> F{"Validation enabled?"}
    D --> F
    F -->|Yes| G{"Context valid?"}
    F -->|No| H["Issue wrapper to caller"]
    G -->|Yes| H
    G -->|No| I["Destroy broken context"]
    I --> B
    H --> J["Execute LDAP command"]
    J --> K["close wrapper"]
    K --> L{"Context still usable?"}
    L -->|Yes| M["Return context to idle state"]
    L -->|No| I
```

### The Meaning of `close()`

This is the most easily misunderstood point when learning `PoolingContextSource`:

- On a non-pooled context, `close()` requests closing the context; the physical connection is released according to the JNDI provider's behavior.
- On a **wrapper issued by `PoolingContextSource`**, `close()` is the operation that **returns usage ownership of the context to the pool**. The pool decides whether to keep the real context for subsequent calls or close it.

Therefore, **`close()` must be called even when an LDAP operation fails**. If you forget to close it, the context remains counted as active; when unreturned borrows reach the limit, new requests may hang waiting or fail. You must also never continue using a wrapper after `close()` because the real context may already have been lent to another request. Never share an active wrapper across multiple threads.

## 3. `LdapTemplate` Manages Most of the Lifecycle Automatically

In typical Spring LDAP code, pass `PoolingContextSource` into `LdapTemplate`. The template requests the appropriate context, executes the task, and releases the context upon completion, including error branches it manages.

```text
Service.findByUid(uid)
    -> LdapTemplate.search(query, mapper)
        -> PoolingContextSource.getReadOnlyContext()
            -> borrow or create context, issue wrapper
        -> LDAP search and entry mapping
        -> release search resources and context
            -> wrapper.close()
            -> return to pool
```

Example querying the `cn` attribute by `uid`:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryService {
    private final LdapTemplate ldapTemplate;

    public DirectoryService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        LdapQuery q = query()
                .base("ou=people")
                .where("uid").is(uid);

        return ldapTemplate.search(q,
                (AttributesMapper<String>) attrs -> {
                    if (attrs.get("cn") == null) {
                        return null;
                    }
                    return (String) attrs.get("cn").get();
                });
    }
}
```

`LdapQueryBuilder` helps construct filters with properly escaped values. The pool does not automatically handle LDAP injection, DN verification, entry count limits, or authorization. Similarly, APIs in `LdapClient` and ODM configured with the same context source can benefit from pooling; check the actual framework/version execution path rather than assuming every operation uses the pool.

## 4. Manually Borrowing a Context with JNDI: `finally` Is Mandatory

When you must use `DirContext` directly, call `close()` to return the resource inside `finally`:

```java
import javax.naming.NamingException;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public class DirectLookup {
    private final ContextSource pooledSource;

    public DirectLookup(ContextSource pooledSource) {
        this.pooledSource = pooledSource;
    }

    public String readName() throws NamingException {
        DirContext ctx = pooledSource.getReadOnlyContext();
        try {
            Attributes a = ctx.getAttributes(
                    "uid=alice,ou=people", new String[]{"cn"});
            return (String) a.get("cn").get();
        } finally {
            ctx.close(); // With a pool: returns the borrowed context.
        }
    }
}
```

In the example, the DN is interpreted relative to the base DN configured on the underlying source. Missing `cn` attributes and business errors should be handled according to the actual schema. If an operation returns a `NamingEnumeration`, close that enumeration per the JNDI contract to avoid holding search resources. `DirContext` does not inherently implement `AutoCloseable`, so `try (DirContext ctx = ...)` cannot be treated as a direct replacement for `try/finally`.

It is best never to store a borrowed context in a singleton or shared field. Hold it strictly within the scope of the operation and return it immediately, rather than waiting until the HTTP request or application finishes.

## 5. Configuring `PoolingContextSource` with Java Config

This example applies to the `org.springframework.ldap.pool.factory.PoolingContextSource` API, based on **Apache Commons Pool 1.x**; the constructor accepting `ContextSource` is available in Spring LDAP 4.1 and later. If a project uses an older version, consult the corresponding constructors/setters. Spring LDAP also has the `org.springframework.ldap.pool2.factory.PooledContextSource` family using Commons Pool 2; class names, validators, and properties may differ, so do not mix the two API families.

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
public class LdapPoolingConfig {

    @Bean("rawLdapContextSource")
    LdapContextSource rawLdapContextSource(Environment env) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(env.getRequiredProperty("app.ldap.url"));
        source.setBase(env.getRequiredProperty("app.ldap.base"));
        source.setUserDn(env.getRequiredProperty("app.ldap.bind-dn"));
        source.setPassword(env.getRequiredProperty("app.ldap.bind-password"));
        source.setPooled(false); // Disable JNDI native pooling at the underlying source.
        return source;
    }

    @Bean
    PoolingContextSource poolingContextSource(
            @Qualifier("rawLdapContextSource") LdapContextSource raw) {
        PoolingContextSource pool = new PoolingContextSource(raw);
        pool.setMaxActive(8);
        pool.setMaxTotal(16);
        pool.setMaxIdle(4);
        pool.setMaxWait(2_000L);

        pool.setDirContextValidator(new DefaultDirContextValidator());
        pool.setTestOnBorrow(true);
        pool.setTestWhileIdle(true);
        pool.setTimeBetweenEvictionRunsMillis(60_000L);
        pool.setMinEvictableIdleTimeMillis(300_000L);
        return pool;
    }

    @Bean
    LdapTemplate ldapTemplate(PoolingContextSource pooledSource) {
        return new LdapTemplate(pooledSource);
    }
}
```

Illustrative configuration values:

```properties
app.ldap.url=ldaps://directory.example.org:636
app.ldap.base=dc=example,dc=org
app.ldap.bind-dn=cn=app-reader,ou=services,dc=example,dc=org
# Provide app.ldap.bind-password from a secret manager or environment variable.
```

The illustrative code uses a **fixed service DN**, which fits how the pool partitions context groups. Never place real passwords in source code or repositories. With `ldaps://`, server certificates must be verified and the trust store configured properly; a pool does not replace TLS. Do not layer JNDI native pooling on top without a clear reason, as observability and lifecycle management then become more complicated.

### Limits and Policies When the Pool Is Exhausted

| Property | Role | Important note |
|---|---|---|
| `maxActive` | Maximum active contexts **per read/write group** | `8` is not necessarily the maximum socket count for the whole application |
| `maxTotal` | Total active context limit across groups | Helps control overall allocation |
| `maxIdle` / `minIdle` | Retention level for idle contexts in each group | Retaining more idle contexts increases held resources |
| `maxWait` | Wait time when exhausted and the policy is `BLOCK` | Waiting too long increases latency and queuing |
| `whenExhaustedAction` | Choose `BLOCK`, `FAIL`, or `GROW` | `GROW` can exceed group limits; understand the risk |
| `testOnBorrow` | Validation before issuing a context | Increases safety but adds a validation check |
| `testOnReturn` | Validation when a context is returned | Adds overhead at return time |
| `testWhileIdle` | Validates idle contexts | Requires an appropriate idle eviction schedule enabled |
| `timeBetweenEvictionRunsMillis` | Idle scan interval | Without an active eviction runner, idle checks do not run |
| `minEvictableIdleTimeMillis` | Idle time threshold for eviction eligibility | Useful when infrastructure drops connections after idle periods |

The numbers in the example are for illustration only; measure load and LDAP server limits before using them in production. Configuration options in the Commons Pool 2 family do not completely match defaults or method names.

## 6. Validation: Detecting Contexts That No Longer Work

A firewall, load balancer, or LDAP server may close connections that have been idle for a long time. An idle context can still remain in the pool even though its socket is no longer usable. When `testOnBorrow` is enabled, the pool gets a chance to discard broken contexts before handing them to a request.

`DefaultDirContextValidator` typically performs a tiny LDAP search on an empty name with filter `(objectClass=*)`, limiting to one result and requesting the `objectClass` attribute. If the search fails or yields no result, validation fails. Validation checks the **responsiveness of the context**, not whether the account has permission to modify every business entry.

| Policy | Timing | Trade-off |
|---|---|---|
| `testOnBorrow=true` | Before each borrow | Reduces stale contexts, adds an LDAP search on the hot path |
| `testOnReturn=true` | On return to the pool | Can filter broken contexts early, increases return time |
| `testWhileIdle=true` | During idle context scans | Checks off the hot path, adds background load |
| No validation | No proactive checks | Business calls may be the first to encounter dead sockets |

When the base DN, schema, or bind permissions are incompatible with the default search, configure the validator's base/filter/search controls against a stable entry the service account can read. Do not choose an expensive validation check. Do not assume every `NamingException` means a dead connection: it may simply be a nonexistent DN, insufficient permissions, or an invalid filter. The pool has a mechanism to mark contexts broken on severe exceptions, such as communication errors; non-recoverable exception classes can be configured via `setNonTransientExceptions(...)`.

## 7. Pooling and Authentication Identity: What Must Be Protected

`PoolingContextSource` assumes each context group returned from `getReadOnlyContext()` or `getReadWriteContext()` has a **stable** connection environment. If the underlying `LdapContextSource` uses a dynamic `AuthenticationSource` to pull principal/credentials per request, the pool could reuse a context bound as user A when user B requests the same context type.

To prevent privilege leakage:

- Only use this pool for a **fixed service account**, with least privilege for the intended read/write purpose.
- Separate the **user password authentication** flow from the service pool. The `PoolingContextSource#getContext(principal, credentials)` API in the `pool.factory` package family is not meant to be used as an arbitrary context borrowing path.
- Never alter permissions, bind DN, or credentials on a context and then return it to the pool as if its state were unchanged.
- When rotating bind passwords or TLS certificates, plan to destroy/recreate the pool to avoid unexpectedly continuing to use old sessions.
- When using StartTLS, verify the actual TLS strategy and context lifecycle before deciding on pooling; never weaken transport security to force pooling to work.

The underlying context source can serve a separate authentication flow via an appropriate mechanism without sharing the service pool. With Spring LDAP or Spring Security authentication APIs, ensure they do not accidentally pull a pool bean designed for service-account queries.

## 8. How Are Contexts Handled When the Application Errors or Stops?

Some common scenarios:

**Borrow failure:** the pool cannot create a context or waits past the limit; callers may receive a resource exception such as `DataAccessResourceFailureException`. Distinguish pool exhaustion from an unreachable LDAP server, invalid TLS certificate, or wrong bind password.

**Error during search:** `LdapTemplate` still needs to clean up the context and associated resources. With manual JNDI code, `finally` must execute; contexts that are no longer valid are discarded according to pool policy.

**LDAP server restarts:** idle contexts may have gone stale. Validation helps clear them out; recovery requests may incur the cost of establishing new connections and binding.

**`ApplicationContext` closes:** `PoolingContextSource` implements `DisposableBean` and Spring calls `destroy()` to release the pool. Do not call `destroy()` manually while the application is still handling requests; ensure in-flight work finishes according to the application's shutdown procedure.

**LDAP write times out:** do not blindly retry `modifyAttributes`, `bind`, or `unbind`; the server may have completed the change before the client received the error. You need a retry strategy with state checking and safe idempotency.

## 9. Measuring Effectiveness and Detecting Context Leaks

When testing, compare the same LDAP endpoint, same filters, same data, and same load level between an `LdapTemplate` using a direct context source and a template using a pool. Track query latency, active/idle context counts, borrow wait time, and new connections/binds on the server.

| Symptom | Possible cause | Resolution |
|---|---|---|
| `numActive` rises, `numIdle` drops to 0 | Borrowed contexts not closed; tasks holding contexts too long | Inspect all `finally` paths, enumerations, and hanging operations |
| Requests wait nearly the entire `maxWait` | Pool exhausted due to load, leaks, or slow LDAP responses | Measure context hold times, concurrent requests, LDAP server limits |
| Validation repeatedly fails | Stale contexts or unsuitable check filter/base | Check network, idle timeout, read permissions, and validator |
| Higher p95 with `testOnBorrow` enabled | Validation search incurred on every borrow | Compare borrow validation against idle eviction based on measurements |
| Many LDAP sessions stay open with low traffic | Idle config too high or eviction policy not running | Tune `maxIdle`/eviction to match server limits |
| Authentication issues after password change | Contexts retain old bind state | Recreate the pool as part of the secret rotation process |

**Lab exercises:**

1. Create a pooled `LdapTemplate` and query an entry using a simple filter on a test DN. Repeat queries, measuring `numActive`/`numIdle` and latency.
2. Manually borrow a `DirContext` without closing it to observe the active count increase; then call `close()` and verify it returns to idle or is destroyed per policy.
3. Restart the test LDAP server or drop idle connections; rerun with `testOnBorrow` disabled/enabled and compare exceptions and recovery times.
4. Attempt a write command on a lab entry, intentionally trigger an error, and verify the context is returned. Do not use administrative accounts or real data in exercises.

## 10. Self-Check Questions

1. What is the most important difference between `close()` on a regular context and on a wrapper from `PoolingContextSource`?
2. Why can a missing `close()` cause the entire application to block waiting on the pool even when the LDAP server is alive?
3. How does per-group `maxActive` differ from `maxTotal` when read and write operations occur concurrently?
4. When is `testOnBorrow` more useful than `testWhileIdle`, and what cost should be measured?
5. Why should a per-context-type pool not be used for credentials that vary per request?
6. Why does a timeout on a write operation not guarantee the server did not execute the operation?

**Conclusion:** `PoolingContextSource` reduces context re-initialization overhead by managing the **borrow → use → `close()` → return/destroy** lifecycle. To use it effectively in Spring LDAP, close contexts at the right time, configure an appropriate validator, set pool limits based on real load, keep authentication credentials isolated, and combine it with safe LDAP testing.

### References

- [Spring LDAP Reference — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html)
- [Spring LDAP API — PoolingContextSource](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool/factory/PoolingContextSource.html)
- [Spring LDAP API — ContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextSource.html)
