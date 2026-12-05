# Closing Contexts Properly and Resource Lifecycle in JNDI and Spring LDAP

In a Java application accessing LDAP, a search call may return the expected user list yet still leak resources if `DirContext` or `NamingEnumeration` is not released. This bug often surfaces only after prolonged uptime: open connection counts climb steadily, pools run out of available contexts, requests stall, or the LDAP server rejects new connections. Conversely, **closing a context too early** prevents a result object still backed by network resources from reading further entries.

This lesson belongs to the **JNDI and Spring** chapter of **Spring LDAP**. You will learn who owns resources in each API, when to call `close()`, how to handle both search results and mid-iteration errors, and how `ContextSource`, `LdapTemplate`, `LdapClient`, pooling, and TLS affect connection lifecycles.

## 1. Distinguishing Contexts, Connections, and Search Results

**JNDI** (*Java Naming and Directory Interface*) provides Java interfaces for accessing naming/directory services. For LDAP, the key objects to track are:

| Object | Role | Who Must Manage the Lifecycle? |
|---|---|---|
| `Context` / `DirContext` | Entry point for `lookup`, `search`, `bind`, `modify`, `unbind`, etc. | Code that creates/borrows the context, unless a higher-level API takes over management |
| `LdapContext` | Extends `DirContext` to support LDAP controls and extended operations | Context owner |
| `NamingEnumeration<T>` | Lazily iterates over results of a JNDI operation such as `search()` | Code receiving the enumeration, if the framework does not manage it |
| `SearchResult` / `Attributes` | Data for a single search result | Usually data read from the enumeration; has no separate `close()` |
| LDAP network connection | Socket or session communicating with the LDAP server | JNDI provider or pool according to connection policy |
| `ContextSource` in Spring LDAP | Provider of contexts per operation | Typically an application-scoped bean; do not close the bean after each request |
| `LdapTemplate` / `LdapClient` | Spring LDAP APIs executing operations, acquiring and returning contexts per call | Framework manages operation context; application code manages returned data |

**`DirContext` is not strictly equivalent to a TCP socket.** A context is a JNDI object representing the working environment and LDAP access state. Depending on the JNDI provider and pooling, a context may use a shared/reused connection. Calling `close()` **returns/releases the resource you own**, though with pooling it may return the connection to the pool rather than closing the physical socket immediately.

Distinguish two ownership models clearly:

1. **Manually acquiring a context** from `ContextSource.getReadOnlyContext()`, `getReadWriteContext()`, or constructing `InitialDirContext`: application code must ensure closing.
2. **Calling `LdapTemplate` or `LdapClient`** to search or write data: the framework normally acquires and releases the context within the operation's scope; calling code does not manually close the framework's internal context.

## 2. Standard Lifecycle of a JNDI Operation

A direct JNDI search operation typically proceeds as follows:

~~~mermaid
flowchart TD
    A["Acquire DirContext"] --> B["Build SearchControls/filter"]
    B --> C["Call search()"]
    C --> D["Receive NamingEnumeration"]
    D --> E["Iterate and convert results into standalone data"]
    E --> F["Close NamingEnumeration"]
    F --> G["Close / return DirContext"]
    G --> H["Return DTO/List to caller"]
    C --> X["Exception thrown"]
    D --> X
    E --> X
    X --> F
~~~

**Rule:** once a context is acquired, every control path must reach the context cleanup block. Likewise, once `search()` returns an enumeration, every path must close the enumeration—even when only part of the results are read, a user cancels the request, or an exception occurs.

### Why Must `NamingEnumeration` Be Closed?

`DirContext.search(...)` typically returns a `NamingEnumeration<SearchResult>`. Depending on the provider, the enumeration may hold iteration state or server-side query resources. It may perform network I/O **during `hasMore()` or `next()` calls**, rather than buffering all data before `search()` returns.

Incorrect example:

~~~java
NamingEnumeration<SearchResult> results =
        ctx.search("ou=people", "(objectClass=person)", controls);

if (results.hasMore()) {
    return results.next().getName();
}

// Forgot to close results.
// If ctx was acquired from ContextSource and is also left unclosed:
// resources may be held far longer than intended.
~~~

Reading a single entry and returning does not mean the provider is finished. Even when iterating all results to completion, call `NamingEnumeration.close()` to release resources proactively.

> Standard JNDI `NamingEnumeration` and `Context` interfaces define a `close()` method but **do not extend `AutoCloseable`**. Therefore, you cannot directly use `try (DirContext ctx = ...)` or `try (NamingEnumeration<?> results = ...)` as with `InputStream`. Use `try/finally` or a custom managing adapter if try-with-resources is genuinely desired.

## 3. Proper Pattern: Close Enumeration First, Then Context

Suppose `ContextSource` is configured with base DN `dc=example,dc=org`, and we need to search users under `ou=people`. The Java code below illustrates the case where **direct JNDI is required**:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.logging.Level;
import java.util.logging.Logger;

import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public final class RawJndiPersonReader {
    private static final Logger LOG =
            Logger.getLogger(RawJndiPersonReader.class.getName());

    private final ContextSource contextSource;

    public RawJndiPersonReader(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public List<String> findCommonNames(String uid) throws NamingException {
        DirContext ctx = null;
        NamingEnumeration<SearchResult> results = null;

        try {
            ctx = contextSource.getReadOnlyContext();

            SearchControls controls = new SearchControls();
            controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
            controls.setCountLimit(100);
            controls.setReturningAttributes(new String[] {"cn"});

            // DN relative to the base configured on ContextSource.
            // JNDI provides filterArgs to safely handle filter values.
            results = ctx.search(
                    "ou=people",
                    "(&(objectClass=inetOrgPerson)(uid={0}))",
                    new Object[] {uid},
                    controls
            );

            List<String> names = new ArrayList<>();

            while (results.hasMore()) {
                SearchResult item = results.next();
                Attribute cn = item.getAttributes().get("cn");

                if (cn != null) {
                    names.add((String) cn.get());
                }
            }

            return names; // finally still executes
        } finally {
            if (results != null) {
                try {
                    results.close();
                } catch (NamingException closeFailure) {
                    LOG.log(Level.WARNING,
                            "Cannot close LDAP search results",
                            closeFailure);
                }
            }

            // Close the context borrowed from ContextSource.
            LdapUtils.closeContext(ctx);
        }
    }
}
~~~

Key points in this pattern:

- `ctx` and `results` are initialized to `null` so `finally` handles failures occurring either before or after `search()`.
- `results.close()` runs before `LdapUtils.closeContext(ctx)`. This releases the enumeration while the context is still valid.
- Errors while closing the enumeration are logged separately; they do not inadvertently mask the primary search error. Never leave `catch` empty or log sensitive data.
- `LdapUtils.closeContext(ctx)` is a Spring LDAP helper that closes a context safely, even if `ctx` is `null`. With plain JNDI alone, call `ctx.close()` inside `finally` and handle `NamingException`.
- The code materializes results into `List<String>` before closing the context. This list does not depend on the enumeration or connection.
- `SearchControls` limits the branch, result count, and attributes returned; this reduces data processed, but **does not replace** closing resources.

This code clarifies the lifecycle rather than prescribing a pattern for every Spring LDAP query. When no special JNDI feature is needed, `LdapTemplate.search(...)` is shorter and manages resources on the application's behalf.

### Closing Contexts Without Losing the Original Error

Be careful with a naive manual variant like this:

~~~java
finally {
    results.close();
    ctx.close();
}
~~~

If `results` was never assigned or `results.close()` throws an exception, `ctx.close()` may never run. If the primary operation already failed and the close block throws a new error, the original error can be masked.

When writing plain JNDI code, ensure cleanup steps are **independent** and log cleanup failures. Example:

~~~java
finally {
    try {
        if (results != null) {
            results.close();
        }
    } catch (NamingException closeFailure) {
        // Log enumeration close failure;
        // do not skip closing the context.
        logger.log(Level.WARNING, "Failed to close results", closeFailure);
    } finally {
        if (ctx != null) {
            try {
                ctx.close();
            } catch (NamingException closeFailure) {
                logger.log(Level.WARNING,
                        "Failed to close context", closeFailure);
            }
        }
    }
}
~~~

This is an **illustrative snippet inside a class defining `logger`, `ctx`, and `results`**, not a standalone Java method. In Spring LDAP applications, `LdapUtils.closeContext(ctx)` avoids repeating context-closing boilerplate.

## 4. All Exit Paths Must Clean Up Equally

In real business logic, it is not only the happy path that needs cleanup.

| Scenario | Risk If Cleanup Is Missed | How to Handle |
|---|---|---|
| `search()` returns empty results | Context stays alive until provider reclaims it | `finally` closes the context |
| Reads only the first result and calls `return` | Enumeration is not exhausted | `finally` closes enumeration and context |
| `hasMore()` or `next()` throws `NamingException` | Resources already allocated before error | Keep cleanup in `finally` |
| Attribute mapping throws an exception | Iteration aborts mid-way | Cleanup runs independently of mapping |
| Timeout, server limit, or dropped connection | Partial/incomplete results | Do not trust partial data; release context |
| Caller cancels execution | Context held for an indeterminate lifetime | Bind ownership to an explicit call scope |
| Pool returns a broken context | Pool resource may be unusable | Pool validation logic evicts or recreates it |

In Java, `finally` executes when exiting a `try` block normally or via `return`, `break`, or exception. It is not guaranteed to run under conditions outside JVM control, such as forceful process termination. That is why client-side cleanup should be paired with **timeouts**, connection limits, and server-side monitoring.

### What Should Not Be Returned from a Method

Avoid returning `NamingEnumeration<SearchResult>`, `DirContext`, or `SearchResult` directly if callers still need to read through a closed context. With Spring LDAP callback APIs, also avoid storing context references or lazy iterators in bean fields for later use.

A repository method should return **DTOs, records, or materialized collections**, for example:

~~~java
record PersonSummary(String uid, String cn, String mail) {}

List<PersonSummary> findPeople(...);
~~~

If large datasets must be loaded page by page, design an explicit paginated API and manage each query's lifecycle; never keep a context open across a long-lived web request or an unbounded processing flow.

## 5. `ContextSource` and `LdapTemplate`: Who Closes Resources?

In Spring LDAP, `ContextSource` is the component that provides contexts, typically configured once and reused. `LdapContextSource` is a common implementation accepting server URL, base DN, bind credentials, and JNDI environment settings.

~~~mermaid
flowchart LR
    A["Service / Repository"] --> B["LdapTemplate or LdapClient"]
    B --> C["ContextSource"]
    C --> D["DirContext"]
    D --> E["LDAP Server"]
    E --> D
    D --> B
    B --> F["DTO / List / materialized results"]
    F --> A
~~~

### 5.1. Using `LdapTemplate` for Standard Operations

Example using the query builder to fetch user names:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PersonRepository {
    private final LdapTemplate ldapTemplate;

    public PersonRepository(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNames(String uid) {
        LdapQuery criteria = query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                criteria,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("cn").get()
        );
    }
}
~~~

With this operation, **`LdapTemplate` handles acquiring the context, running the search, iterating/mapping results, and closing associated resources per the API contract**. The application simply receives `List<String>`. There is no `DirContext` for the repository layer to close manually.

Likewise, `lookup`, `bind`, `modify`, and `unbind` via `LdapTemplate` manage resources within the scope of each call. When using `LdapClient` (the fluent API in supported Spring LDAP versions), the same rule applies: execute and complete results within the provided API scope; do not retain internal JNDI objects.

### 5.2. Callbacks Borrow the Context: Do Not Close It Manually

When JNDI access is needed inside a callback, `LdapTemplate` provides context-execution APIs such as `executeReadOnly(...)`. The callback uses the context **only while the callback is executing**:

~~~java
String unit = ldapTemplate.executeReadOnly(ctx ->
        (String) ctx.getAttributes("ou=people")
                .get("ou")
                .get()
);
~~~

Distinguish clearly:

- The framework **owns** the `executeReadOnly(...)` context and is responsible for closing/returning it after the callback.
- The callback merely **borrows** the context and must not call `ctx.close()`.
- The callback must not return the context, an enumeration, or a lambda that uses the context later.
- If the callback creates a new `NamingEnumeration`, ensure the enumeration is processed and closed inside the callback per the API contract; never exit the callback while the enumeration still needs reading.

Think of the callback as a "resource usage boundary": all operations needing the context must finish before the callback returns.

### 5.3. Acquiring Contexts from `ContextSource` Outside the Template

Calls like the following transfer cleanup responsibility to the application:

~~~java
DirContext context = contextSource.getReadOnlyContext();
try {
    // Self-managed JNDI operations.
} finally {
    LdapUtils.closeContext(context);
}
~~~

Use `getReadWriteContext()` for write operations when the context source configuration permits. Never call these methods once and store the context in a singleton field to "save opening connections": connection management belongs to `ContextSource`/pooling.

## 6. Authentication: Contexts Bound with User Identities Must Also Be Closed

An LDAP authentication flow may need to bind with a user's DN and password. When acquiring a context via `ContextSource.getContext(principal, credentials)`, that resource typically only needs to live for a single authentication check.

~~~java
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public boolean bindCredentials(
        ContextSource source,
        String userDn,
        String password) {

    if (password == null || password.isEmpty()) {
        return false; // Prevent an empty password from becoming an anonymous bind.
    }

    DirContext userContext = null;
    try {
        // Open a context with the user's identity and credentials.
        userContext = source.getContext(userDn, password);
        return true;
    } finally {
        LdapUtils.closeContext(userContext);
    }
}
~~~

**The code above illustrates only the resource lifecycle**: authentication failures will be thrown by JNDI/Spring LDAP and must be handled appropriately by the caller. Never wrap this in a `catch (Exception)` returning `false` for all errors, as that conflates infrastructure failures (timeouts, TLS certificate errors, server down) with wrong passwords.

For standard applications, consider `LdapTemplate.authenticate(...)` so Spring LDAP handles the authentication flow and cleanup via its API, for example:

~~~java
boolean authenticated = ldapTemplate.authenticate(
        query().base("ou=people").where("uid").is(uid),
        password
);
~~~

Verify TLS connections before sending passwords, reject empty password inputs if your application's authentication method requires it, and never log passwords or sensitive data. Never pass a context bound with a user's account outside the authentication scope to reuse across other requests.

## 7. With Connection Pooling, `close()` Is Still Essential

Pooling reuses eligible connections or contexts to reduce the cost of repeatedly establishing connections. The lifecycle looks like:

~~~text
Without pool:
  create context -> search -> close context -> provider releases resources

With pool:
  borrow context -> search -> close context -> return to pool
                                       |
                                       v
                           context can be reused
~~~

Spring LDAP offers pooling options depending on version and configuration, such as the JNDI provider's built-in pooling or a pooling wrapper around `ContextSource`. Not all mechanisms behave identically, particularly with authentication, LDAP controls, and TLS.

**You must still call `close()` on contexts you borrow**, even when pooling is active; here `close()` typically means "return to pool". If forgotten, the count of borrowed (*active/borrowed*) contexts climbs to the limit and subsequent requests block or fail.

Key points to remember:

- **Never share a single `DirContext` across multiple threads**. Contexts and their LDAP state should not be treated as thread-safe shared objects.
- **Never store a context in a singleton** to reduce open overhead; keep a shared `ContextSource` or `LdapTemplate` per Spring design.
- **Never mix user-bound contexts with service contexts** carelessly; understand how the pool partitions connections by identity/authentication and context type.
- **Bound pool size, wait times, idle lifetime, and validation** to match real load; exact mechanisms and property names depend on the library in use.
- **Every borrow must have a matching return**, even when exceptions occur or only part of the results are read.
- When the application shuts down, let Spring manage the destroy lifecycle of pool beans per the library contract instead of closing the context source bean after each request.

### Pooling Does Not Replace Timeouts

If the LDAP server stops responding, a request can hold onto a borrowed context indefinitely. Depending on the JNDI provider, configure connect/read timeouts; for example, `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout` on the JDK LDAP provider. These are **provider-specific settings**, not LDAP standards or necessarily equivalent to `SearchControls.setTimeLimit(...)`.

For searches, also consider `SearchControls.setCountLimit(...)` and server-supported limits; these limits reduce work and protect resources, but do not replace closing enumerations and contexts.

### Operations Depending on a Single Session

Some workflows—such as multi-step operations, server controls, or paged queries—may require preserving the same LDAP/context state across calls. In those cases, choose an API supporting the proper context scope (such as Spring LDAP's same-context execution mechanisms when needed) and ensure **release at the end of the scope**, rather than calling standalone template methods and assuming the same connection is always reused.

Never build a homemade "pool" using a `static List<DirContext>`. Safe reuse involves bind state, network errors, idle eviction, TLS, and authentication—not merely caching objects.

## 8. LDAP over TLS and Additional Resources

LDAP transport can use **LDAPS** (typically port 636) or **StartTLS** over an LDAP connection depending on server configuration. Both require verifying certificates, hostnames, and trust chains properly to protect credentials and directory data.

With LDAPS, the `DirContext` lifecycle follows the rules already covered. With **StartTLS** via direct JNDI, the application may additionally receive a `StartTlsResponse` from an extended operation; this object has its own `close()` method to terminate the TLS layer per the API contract.

Lifecycle notes when using StartTLS:

1. Open the connection and negotiate TLS before sending sensitive bind credentials.
2. Manage `StartTlsResponse` and `LdapContext` within an explicit scope; close them in the order specified by the API/provider and ensure the context is closed last.
3. Never treat a connection whose TLS session was torn down as a safe channel to continue sending credentials.
4. Avoid combining StartTLS indiscriminately with pooling that does not support TLS state reset/validation. Consult documentation for your actual provider and pooling library.

This section states **principles** only; full StartTLS support also requires a trust manager, hostname verification, handshake handling, and connection reuse policies. Never skip certificate verification just to avoid connection errors during testing.

## 9. Common Lifecycle Mistakes

| Mistake | Why It Causes Problems | Fix |
|---|---|---|
| Acquiring `DirContext` and returning before closing | Skips release without `finally` | Put `close` in `finally` |
| Reading part of `NamingEnumeration` and exiting | May hold open search result resources | Close enumeration even if not fully iterated |
| Closing context before finishing enumeration | Iterator loses its underlying LDAP session | Materialize data, close enumeration, then context |
| Using try-with-resources directly on standard JNDI `DirContext` | Interface does not implement `AutoCloseable` | Use `try/finally` or a closeable wrapper |
| Closing context inside `LdapTemplate.executeReadOnly` callback | Framework still needs to finalize context management | Callback uses context only for its borrowed duration |
| Returning enumeration from callback | Resources are closed once callback exits | Return materialized DTOs/Lists |
| Storing context in a singleton field | Unsafe state sharing and pool exhaustion | Use `ContextSource`/`LdapTemplate` beans |
| Assuming `close()` always closes the TCP socket | With pooling, `close()` may return the resource to the pool | Monitor pool active/idle metrics and server connections |
| Using a single `catch (Exception)` hiding all errors | Fails to distinguish auth, schema, timeout, connection errors | Handle by error category and log safely |
| Leaking `StartTlsResponse` or misusing TLS sessions | Connection/encryption layer retains unintended state | Explicitly manage TLS lifecycle and pooling policy |

### Operational Warning Signs

- The pool reports all contexts are borrowed, with few or none available.
- After spikes of failed searches, open connections on the LDAP server do not return to baseline.
- LDAP operation requests hang for a long time even though logs show the search started.
- Issues reproduce only under concurrent requests, not in single-request tests.

However, a high steady connection count **does not prove a leak**: the pool may intentionally retain idle connections. Correlate active/idle context counts, request rate, wait times, timeouts, and pool settings.

## 10. Testing Resource Handling

To test LDAP-using code realistically, design scenarios covering:

1. **Success:** create/read multiple entries, map results completely, and confirm borrowed context count returns to baseline after each operation.
2. **Empty result:** filter matches nothing, yet the context is still returned.
3. **Early exit:** read only part of the enumeration and `return`; verify cleanup still runs.
4. **Mid-loop error:** simulate `NamingException` during `hasMore()`, `next()`, or mapping, verifying both enumeration and context are closed.
5. **Wrong credentials:** failed binds do not accumulate open contexts.
6. **Timeout/dropped connection:** requests terminate within timeout policy and the pool does not retain broken contexts indefinitely.
7. **Concurrency:** run sufficient concurrent load to observe active pool count rise and drop without errors from shared contexts.

When possible, use a test LDAP server or isolated integration environment with TLS and schemas representative of production. Unit tests mocking JNDI help verify `close()` ordering and branches; integration tests reveal real pooling, server control, and socket behavior.

Never claim leaks are gone solely because a test returned the right data. What you must verify is **correct business output along with proper resource release on both success and failure paths**.

## 11. Scenario Exercises

### Scenario A: Early Lookup for One Person

Where is the lifecycle bug in this snippet?

~~~java
DirContext ctx = contextSource.getReadOnlyContext();
NamingEnumeration<SearchResult> results =
        ctx.search("ou=people", "(uid=linh)", controls);

if (results.hasMore()) {
    return results.next().getName();
}
return null;
~~~

**Solution:** neither `results` nor `ctx` is closed, even when a result is found. Fix with `try/finally` cleaning up each object, or replace manual querying with `LdapTemplate.search(...)` returning standalone data. When user input is involved, use filter argument APIs or query builders instead of filter string concatenation.

### Scenario B: Callback Returning a Lazy Result

~~~java
NamingEnumeration<SearchResult> found =
        ldapTemplate.executeReadOnly(ctx ->
                ctx.search("ou=people", "(objectClass=person)", controls)
        );

// Other code reads found.hasMore() after the callback.
~~~

**Solution:** the callback returns an enumeration that still requires the context, whereas `executeReadOnly` has already ended the context scope. Fix by iterating all results inside the callback, closing the enumeration there, and returning only a DTO/List; even better, use `LdapTemplate`'s `search` API directly. Never call `ctx.close()` inside the callback.

### Scenario C: Pooling Enabled, Yet Connections Exhaust Under Load

Suppose a pool has a limit of 20 contexts; on each search, code borrows a context and has an early `return` branch that forgets to close. After several requests, the pool reports no available contexts.

**Solution:** enabling a pool does not fix a logic leak. Move cleanup into `finally` or use `LdapTemplate`; then retest early `return`, exception, and timeout paths while monitoring borrowed context counts. Increasing pool size only delays exhaustion without fixing the root cause.

## 12. Self-Check Questions

**1. After calling `NamingEnumeration.hasMore()` until it returns `false`, is `close()` still needed?**

*Yes, it should still be called.* Do not rely on assuming the provider released every resource immediately at the end of iteration; close the enumeration explicitly.

**2. When using `LdapTemplate.search(...)`, who closes `DirContext`?**

*Spring LDAP* manages the context within the operation's scope. The repository only processes the returned list/DTO and does not close internal contexts.

**3. Why shouldn't `DirContext` be stored in a Spring singleton field?**

Contexts are stateful and are not thread-safe shared objects. Holding one long-term also breaks the borrow/return model when pooling is used.

**4. Does pooling make `close()` redundant?**

*No.* With pooling, `close()` is typically the signal returning the context/connection, freeing a slot for other requests.

**5. What is the proper cleanup order when code calls `search()` directly?**

Close `NamingEnumeration` first, then close `DirContext` across all branches. Handle close errors so they do not skip subsequent cleanup steps.

**6. When a Spring callback receives a `DirContext`, can it pass the context out of the callback for later use?**

*No.* The callback only borrows the context for the duration granted; using it outside that scope risks hitting a closed or pool-returned context.

## References

- [Oracle JNDI `Context`](https://docs.oracle.com/javase/8/docs/api/javax/naming/Context.html): contract of `close()` on contexts.
- [Oracle JNDI `NamingEnumeration`](https://docs.oracle.com/javase/8/docs/api/javax/naming/NamingEnumeration.html): how to iterate and close enumerations.
- [Oracle JNDI `DirContext`](https://docs.oracle.com/javase/8/docs/api/javax/naming/directory/DirContext.html): searching and directory operations.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, context management, and LDAP access APIs.
- [RFC 4511 — LDAP Protocol](https://www.rfc-editor.org/rfc/rfc4511): protocol behavior for LDAP operations and search results.

## Key Takeaways

In **JNDI**, code that directly opens or borrows a `DirContext` is responsible for closing it; code that receives a `NamingEnumeration` directly must also close the enumeration, even on early `return` or exceptions. In **Spring LDAP**, prefer `LdapTemplate`/`LdapClient` for standard operations so the framework owns the resource scope; if receiving a context via a callback, use it strictly within the callback. Pooling, TLS, and timeouts change how connections are managed, yet **never eliminate the responsibility to return resources on time**. Mastering this lets applications access LDAP via DNs, filters, entry operations, and authentication reliably even under load and during failures.
