# Contexts That Cannot Be Reused After Abnormal Operations

When using **Spring LDAP**, a context borrowed from a pool is normally returned after a `search`, `lookup`, or `modifyAttributes` operation so the next request can reuse it. However, if the connection drops mid-operation, the LDAP server restarts, or the context's authentication state changes, continuing to reuse the old context can cause repeated failures, increase latency, or worse, execute commands under an unintended identity.

The topic **"Contexts That Cannot Be Reused After Abnormal Operations"** belongs to the **Pooling** chapter of **SPRING_LDAP**. Its goal is to distinguish business errors from errors that invalidate a context, understand how pools evict broken connections, and apply safe exception handling and retries when working with LDAP through `ContextSource`, `LdapTemplate`, `LdapClient`, or ODM. This knowledge connects directly to DNs, schemas, filters, authentication, TLS, resource management, and directory access testing.

## 1. What Does "Cannot Be Reused" Actually Mean?

An LDAP context (usually a `DirContext` or `LdapContext`) represents the working environment for directory operations under specific connection settings and authentication identity. Depending on the JNDI provider, the physical connection may be created when initializing the context or at the time of the first operation. In a pooled system, a used context can return to the **idle** state to be borrowed again.

A context is only suitable for reuse when key conditions still hold:

1. The connection and session with the LDAP server remain functional or recoverable under the provider's contract.
2. The context state remains consistent: bind identity, TLS security, JNDI environment, and access permissions have not been altered unintentionally.
3. All streaming/enumeration search results and related resources have been consumed, closed, or cleaned up properly.
4. No severe error has occurred that makes the client **unable to trust** that the context is still usable.
5. The context has been returned to the pool according to its lifecycle; it is not being used concurrently by another request.

"Not reusable" **does not mean** "every failed LDAP command must destroy the context." A malformed filter or nonexistent DN can produce a valid error response from the server while the connection remains healthy. Conversely, losing a connection before receiving the full response can leave the context untrustworthy even without an explicit socket-status notification.

| Operation outcome | Possible context state | Appropriate action |
|---|---|---|
| Command succeeds; session state unchanged | Usually still valid | Close wrapper to return to pool |
| Server returns a clear business error | Connection **may** still be valid | Handle business error; pool/validator decides retention |
| Communication error, connection reset, or server closed session | Likely invalid | Do not try reusing the same context; let pool evict/replace it |
| Bind principal, authentication environment, or TLS state changed | No longer matches pool assumptions | Do not return to the shared pool as the original context |
| Context or enumeration not closed after error | Resources are still held | Clean up in `finally` to avoid exhausting the pool |

## 2. Classifying LDAP Exceptions Before Deciding

JNDI provides exceptions in the `javax.naming.NamingException` hierarchy; `LdapTemplate` typically translates them into corresponding Spring LDAP/DataAccess exceptions. Classification should be based on **root cause and resource state**, rather than merely matching error message strings.

| Scenario and example JNDI exception | Common meaning | Impact on context and retry |
|---|---|---|
| `NameNotFoundException` | Target DN does not exist | Does not prove the connection is broken; report not found, do not retry blindly |
| `InvalidSearchFilterException`, `InvalidNameException` | Invalid filter/DN | Fix input or code; opening a new connection will not help |
| `NoPermissionException` | Bind DN lacks permission for the operation | Usually an authorization issue; do not change principal on a pooled context |
| `AuthenticationException` during bind | Wrong, expired, or rejected credentials | Do not treat a failed session as authenticated; fix credentials, handle account lockouts and identity boundaries |
| `CommunicationException` | Network error, reset, or dropped connection | Treat connection as potentially broken; destroy/replace context per pool policy |
| `ServiceUnavailableException` | Service or server unavailable | Context may no longer be usable; check connectivity and recovery mechanisms |
| `TimeLimitExceededException`, `SizeLimitExceededException` | LDAP time/result limit exceeded | Do not assume the socket is broken; close enumeration and assess session state |
| Socket read timeout while a command is running | Full response not received | Server may or may not have executed the command; avoid blind reuse and write retries |

An exception may be wrapped across multiple layers. For example, a JNDI `CommunicationException` can become a Spring exception at the business layer; examine the root cause, LDAP result code, and server logs to conclude. The list above is a **diagnostic guide**, not a guarantee that every JNDI provider marks failed contexts identically.

### A Business Error Does Not Automatically Break the Connection

Suppose an application searches for `uid=missing` under `ou=people,dc=example,dc=org`, and no entry matches. The LDAP server may return an empty result set. When the application performs a direct `lookup` on a nonexistent DN, it may receive `NameNotFoundException`. In either case, the absence of data is not evidence that the socket was closed.

Similarly, if a read-only service account attempts to modify `userPassword` and is denied, that is an authorization failure. Opening a new connection with the same DN and permissions generally will not solve the underlying cause.

### Communication Errors Put the Next Borrow at Risk

For example, a firewall drops a TCP socket after an idle period while the pool still holds the context wrapper. If the pool hands out the context unchecked, `search` may fail with an I/O error as soon as it sends the request. If the connection is reset while a search is in progress, the response state and resources being read may also no longer be trustworthy. The safe path is to discard the broken context and allocate a new resource according to pool policy, rather than trying to keep using the **same instance** after a severe exception.

## 3. How Do the Pool and Wrapper Know a Context Is Broken?

With a context pool such as `PoolingContextSource`, business code should not hold onto the real `DirContext` long-term. The pool may issue a wrapper like `DelegatingDirContext` or `DelegatingLdapContext`; when the wrapper is closed, it returns the real context to the pool or causes the pool to destroy it depending on state.

Several mechanisms help detect broken contexts:

- **Exception inspection in the wrapper:** severe exception types can cause the wrapper to mark the context unsuitable for reuse. Versions of the `PoolingContextSource` API allow configuring a list of non-recoverable exceptions, commonly referred to as `nonTransientExceptions`; verify the exact configuration details against the library version in use.
- **Validation on borrow:** `testOnBorrow` uses `DirContextValidator` to test idle contexts before issuing them to requests.
- **Validation on return:** `testOnReturn` can check a context before retaining it in the pool.
- **Validation while idle:** `testWhileIdle`, paired with an eviction schedule, tests idle contexts off the request hot path.
- **Eviction by pool policy:** contexts that stay idle too long, exceed idle limits, or are cleaned up during pool shutdown may also be destroyed even without a business error.

```mermaid
flowchart TD
    A["Borrow context from pool"] --> B["Execute LDAP operation"]
    B --> C{"Outcome"}
    C -->|Success| D["Clean up results and close wrapper"]
    C -->|Business error| E["Record error; assess context state"]
    C -->|Severe error or lost connection| F["Mark invalid if recognized by pool mechanism"]
    E --> D
    F --> D
    D --> G{"Pool accepts context?"}
    G -->|Valid| H["Return to idle for next borrow"]
    G -->|Invalid| I["Destroy real context"]
    I --> J["Next borrow creates or takes another context"]
```

**No validator provides a 100% guarantee:** the server can drop the connection immediately after a successful check. Moreover, a validator that only runs a simple read command cannot prove that the context has permission to modify a specific DN or has completely recovered from any state changes.

## 4. Proper Lifecycle Management When Exceptions Occur

### When Using `LdapTemplate`

In most Spring LDAP applications, let `LdapTemplate` manage acquiring and releasing contexts. The template executes the operation and cleans up resources afterward; since pooling is configured on `ContextSource`, business code rarely touches contexts directly.

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryLookupService {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .where("uid").is(uid);

        return ldapTemplate.search(ldapQuery,
                (AttributesMapper<String>) attrs -> {
                    if (attrs.get("cn") == null) {
                        return null;
                    }
                    return (String) attrs.get("cn").get();
                });
    }
}
```

If the server throws a severe exception, the code above does not need to manually try reusing the context. Depending on Spring LDAP and the provider, the exception is translated; the pool reclaims or discards the resource per the configured contract. The example uses `LdapQueryBuilder` to build the filter from `uid` instead of raw string concatenation. Pooling does not replace escaping, pagination, result limits, or access control checks.

### When Using JNDI Directly

If not using a template, the responsibility for closing the context lies with the borrowing code:

```java
import javax.naming.NamingException;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;

public class DirectAttributesReader {
    private final ContextSource contextSource;

    public DirectAttributesReader(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public Attributes read(String relativeDn) throws NamingException {
        DirContext ctx = contextSource.getReadOnlyContext();
        try {
            return ctx.getAttributes(relativeDn, new String[]{"cn", "mail"});
        } finally {
            ctx.close(); // Close the wrapper so the pool reclaims/evicts the context.
        }
    }
}
```

`finally` still runs when `getAttributes` throws an exception; however, if both the operation and `close()` fail, the close exception can mask the original exception unless handled carefully. In production applications, use Spring's resource cleanup utilities or log close errors separately so the root cause is not lost. `DirContext` is not `AutoCloseable` out of the box for direct use in `try-with-resources`.

With `DirContext.search(...)`, the `NamingEnumeration<SearchResult>` object has its own lifecycle. You must close the enumeration per the JNDI contract (typically in `finally`), even if reading results is interrupted midway. Never close the context and then keep iterating the enumeration, and never keep an enumeration past the point where the wrapper has been returned to the pool.

## 5. Configuring Detection of Stale Contexts No Longer Usable

The following example illustrates validation policies in the `org.springframework.ldap.pool.factory.PoolingContextSource` API. This is the Commons Pool 1 family; `org.springframework.ldap.pool2.factory.PooledContextSource` belongs to the Commons Pool 2 family, with a different API and configuration style. Verify against your actual Spring LDAP version before using.

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool.factory.PoolingContextSource;
import org.springframework.ldap.pool.validation.DefaultDirContextValidator;

@Configuration
public class DirectoryPoolConfiguration {

    @Bean
    PoolingContextSource pooledContextSource(
            @Qualifier("ldapRawContextSource") LdapContextSource raw) {
        // raw must be configured with URL, base DN, service DN/password,
        // and valid TLS in another bean; disable JNDI native pooling on raw.
        PoolingContextSource pool = new PoolingContextSource(raw);
        pool.setMaxActive(8);
        pool.setMaxIdle(4);
        pool.setMaxWait(2_000L);

        pool.setDirContextValidator(new DefaultDirContextValidator());
        pool.setTestOnBorrow(true);
        pool.setTestOnReturn(false);
        pool.setTestWhileIdle(true);
        pool.setTimeBetweenEvictionRunsMillis(60_000L);
        pool.setMinEvictableIdleTimeMillis(300_000L);
        return pool;
    }

    @Bean
    LdapTemplate ldapTemplate(PoolingContextSource pooledContextSource) {
        return new LdapTemplate(pooledContextSource);
    }
}
```

The values above are illustrative only. For instance, `testOnBorrow=true` helps catch contexts closed by a firewall while idle, though it can add an LDAP round-trip before each borrow. `testWhileIdle=true` only takes effect when the idle eviction mechanism is configured and running. If the default validator searches at a DN the bind account cannot read, it can falsely conclude that a healthy context is broken.

Do not place every exception into the "non-recoverable" category by default. `NameNotFoundException` from a missing DN and `CommunicationException` from a broken socket mean very different things. Depending on the mechanism, you can declare non-recoverable exceptions and use a validator to verify state before reuse. What matters is **examining the root error and actual validation query**, rather than simply flipping on lots of flags.

## 6. State Changes That Make a Context Unfit to Return to the Pool

Risk does not require an explicit exception. Even a still-connected context should not return to a shared pool if its state has been altered:

| Change occurring during borrow | Risk upon reuse | Resolution |
|---|---|---|
| Re-binding with a different principal or credentials | Next request may execute under the wrong identity | Do not share a service pool for per-user authentication |
| Modifying authentication properties in the JNDI environment | Session state no longer matches the pool's creation config | Keep connection environment stable; use a separate context source when needed |
| Negotiating StartTLS without proper TLS lifecycle handling | Connection stays in an unexpected security state | Use a TLS strategy with an explicit lifecycle; never reuse arbitrarily |
| Error midway through reading `NamingEnumeration` | Search resources remain open or response is incomplete | Close enumeration and context; assess validity before reuse |
| Using the wrapper after calling `close()` | Real context may already be borrowed by another thread | Do not retain the wrapper beyond the operation's scope |
| Rotating service account password or endpoint | Old sessions and new config may coexist | Recreate the pool as part of config/secret rotation |

**Identity isolation is a security requirement.** `PoolingContextSource` typically categorizes contexts by read/write type rather than separating them by per-request principal. A pool using fixed service credentials is unsuitable for holding contexts that were bound with user A, B, or C accounts. When `authenticate` with individual credentials is needed, use an appropriate authentication flow so an authenticated context never becomes a shared resource across boundaries.

With LDAPS or StartTLS, always verify server certificates and configure the trust store properly. If a connection must be discarded due to a TLS error, never fall back to an unencrypted connection just to "keep the pool running."

## 7. Abnormal Operations and the Risk of Double Retry

The most dangerous issue often lies not in the pool itself, but in **ambiguous business outcomes**. Consider a case where the application sends an entry modification, but the socket drops before the response is received:

```text
Application                   LDAP server
   |                               |
   | --- modifyAttributes -------> |
   |                               | update may have completed
   | <--- response lost ----- X    |
   |                               |
   | sees timeout/CommunicationException
   | unsure whether the change was applied
```

There are two possibilities: the server never executed the command, or it executed it and the response was lost. **Creating a new context does not resolve that uncertainty.**

| Operation group | Retry after connection error | Required conditions |
|---|---|---|
| `search`, `getAttributes` | Usually safe to retry with limits | Cap attempts, timeout, backoff; results may change between reads |
| `modifyAttributes` replacing a single value | Can be designed for safer retry | Re-read state with a fresh context, compare desired value, consider concurrency |
| Adding group members or editing multi-valued attributes | Risk of duplicate writes or conflicts | Inspect existing entry, schema, handle corresponding results and race conditions |
| `bind` / add entry / delete entry | Do not retry blindly | Check current state and business idempotency |
| `authenticate` with user password | Do not auto-retry repeatedly | Avoid triggering account lockouts; respect rate limits and security policy |

For critical systems, design write operations around current state, using pre-change checks or concurrency control mechanisms supported by the LDAP server. If it is impossible to determine whether the task completed, report an **unknown/indeterminate** status to the business layer rather than automatically declaring absolute failure.

### Decision Pattern When an Error Is Detected

1. **Identify the operation type:** read or write, and whether it has side effects.
2. **Assess the cause:** valid LDAP error response, bad input data, permission error, timeout, or dropped connection.
3. **Clean up resources:** close enumerations, close/return wrappers; let the pool mechanism discard invalid contexts.
4. **Decide whether to retry:** favor idempotent reads; cap attempts and wait times; for writes with uncertain outcomes, verify state first.
5. **Monitor:** record error type, timestamp, endpoint, and correlation ID; never log passwords or sensitive directory data.

## 8. Distinguishing Three Layers of Timeouts

When errors occur, a "timeout" can originate from different layers:

| Layer | Example | Consequence |
|---|---|---|
| Waiting to borrow a context from the pool | Pool `maxWait` | No LDAP operation may have been sent yet; check for pool exhaustion or leaks |
| TCP connect, TLS handshake, LDAP bind | Connect timeout or certificate error | A valid context may never have been established |
| Waiting for server search/modify response | Read timeout, LDAP time/size limit | Command may have been sent; for writes, it may be unclear if the server applied it |

To handle this properly, know **whether the command was actually sent to the server**. For instance, timing out while waiting for an idle context is completely different from timing out after `modifyAttributes` was sent. Also distinguish a server-side LDAP timeout from a client-side socket read timeout; they do not necessarily invalidate the context in the same way.

Never use a single blanket retry policy for all exceptions: retrying a bad filter is pointless, retrying authentication failures can lock out accounts, and uncontrolled write retries can cause unintended side effects.

## 9. How to Measure Broken Contexts and Verify Recovery

In a test environment, simulate network failures, LDAP server restarts, permission errors, and large result sets to observe how the pool behaves. Key signals:

| Metric or symptom | Possible interpretation | Investigation direction |
|---|---|---|
| Destroyed context count spikes after restart | Pool is evicting stale resources | Check whether new contexts are created afterward and errors subside |
| `CommunicationException` repeats across many requests | Stale contexts or server connection remains broken | Check validator, idle timeout, network, and DNS/failover |
| `numActive` keeps growing, `numIdle` drops | Contexts not closed or operations hanging | Audit `finally` blocks, enumerations, timeouts, thread dumps |
| `testOnBorrow` increases p95 latency | Validator adds an LDAP round-trip | Weigh reduced error rate against validation cost to choose policy |
| Validation fails even while server is running | Validator uses an unreadable DN/filter | Check bind DN, base DN, schema, and permissions |
| Inconsistent errors appear after password rotation | Pool retains old bind sessions alongside updated credentials | Review pool replacement procedure and new connection setup |

**Recommended hands-on practice:**

1. Use a test LDAP server with a read-only bind account and `LdapTemplate` running `search` by `uid` in `ou=people`. Observe active/idle context counts and query duration.
2. Pass a nonexistent DN and an invalid filter. Record the exception types; confirm subsequent valid requests still succeed without forcing new connections.
3. Drop the connection after a context goes idle or restart the test LDAP server. Compare behavior with `testOnBorrow` off/on, evicted context counts, error counts, and recovery time.
4. Use a test entry to perform a verifiable modification. Simulate a lost response and re-read the entry using a **new valid context**; avoid retrying while state is unknown.
5. Manually borrow a `DirContext` and trigger an intentional exception branch; verify `finally` closes the wrapper and `numActive` does not climb continuously.

Perform fault injection and write tests only in a lab environment. Never sever connections or run mass invalid-password attempts against production LDAP.

## 10. Self-Check Questions

1. Why should `NameNotFoundException` and `CommunicationException` not lead to the same context-destruction decision in every case?
2. What happens if an active context is not closed with `close()` after an exception?
3. Why does `testOnBorrow` reduce risk without guaranteeing zero connection errors?
4. Why should a context re-bound under another user's identity not be returned to the shared service-account pool?
5. When a `modifyAttributes` command times out after being sent, why is simply creating a new connection and resending it not enough?
6. Which metrics should be examined to distinguish an exhausted pool from an unavailable LDAP server?

**Conclusion:** a context cannot be reused when connection validity, authentication environment, or resource state can no longer be guaranteed. The proper workflow is **classify the error → clean up resources → let the pool validate/evict broken contexts → recover with an appropriate context**, while deciding retries based on operation type and the possibility that the server already applied the change. Pooling is only safe when lifecycle management aligns properly with LDAP security, TLS, and business error handling.

### References

- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/)
- [Spring LDAP API Documentation](https://docs.spring.io/spring-ldap/docs/current/api/)
- [Java Naming and Directory Interface (JNDI) — NamingException](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/NamingException.html)
