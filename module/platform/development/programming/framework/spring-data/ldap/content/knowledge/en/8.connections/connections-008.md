# Managing DirContext and NamingEnumeration Lifecycle in Spring Data LDAP

When working with **Spring Data LDAP**, applications typically use `LdapRepository` or `LdapTemplate` to search, read, and update entries in a directory. At a lower layer, Java Naming and Directory Interface (**JNDI**) provides two important objects: `DirContext` represents a directory connection/lookup context, while `NamingEnumeration` represents the stream of results returned by an operation such as `search`.

Both objects have **their own resource lifecycles**. An unclosed `NamingEnumeration` can hold onto search resources or an underlying connection; an unreleased `DirContext` can hold an LDAP connection, socket, or an object borrowed from a connection pool. Forgetting to close them can gradually slow down the application, exhaust the connection pool, or trigger errors that surface only under higher load.

This lesson explains who owns each object, when to close it, how Spring LDAP manages resources inside `LdapTemplate`, and how to handle direct JNDI calls. The focus is on **closing the enumeration before the context**, ensuring cleanup even when reading results or mapping throws an exception, and never unsafely sharing a context across multiple threads.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish the roles and lifecycles of `DirContext`, `LdapContext`, `NamingEnumeration<T>`, and `ContextSource`.
- Explain why `NamingEnumeration` must be closed after reading results, even when the loop fails.
- Know when `LdapTemplate` manages contexts/enumerations automatically and when the application must close them itself.
- Use `ContextSource.getReadOnlyContext()` and `getReadWriteContext()` for their intended purposes.
- Use `LdapTemplate.executeReadOnly(...)`/`executeReadWrite(...)` for custom JNDI operations while keeping context lifecycle managed by the template.
- Write `try/finally` cleanup that preserves the primary exception and records errors during resource closing.
- Understand how connection pooling changes the meaning of `close()` without eliminating the responsibility to close.
- Avoid sharing `DirContext`/`NamingEnumeration` across threads, requests, or asynchronous tasks.
- Test cleanup, exceptions, pool exhaustion, and query concurrency against a test directory.

## 2. Four Objects to Distinguish

| Object | Role | Who Manages the Lifecycle? |
| --- | --- | --- |
| `ContextSource` | Factory providing LDAP contexts to the application. | Usually a Spring-managed singleton bean. |
| `DirContext` | JNDI context used for directory operations such as lookup, search, bind, and modify. | Whoever obtained the context from `ContextSource` must close it, unless an abstraction like `LdapTemplate` manages it. |
| `NamingEnumeration<T>` | Iterates over search/list results or naming operations. | The caller receiving the enumeration must call `close()` when finished. |
| `LdapTemplate` | Abstraction executing LDAP operations and managing context acquisition/release in standard APIs. | Spring bean; callers do not close the template after each request. |

Resource relationship example:

```mermaid
flowchart TD
    CS["ContextSource bean"] -->|"provides context"| DC["DirContext"]
    DC -->|"search(...)"| NE["NamingEnumeration<SearchResult>"]
    NE -->|"read all or stop early"| CNE["close enumeration"]
    CNE -->|"then"| CDC["close DirContext"]
    LT["LdapTemplate"] -. "manages context for template APIs" .-> DC
```

**Ordering rule:** if an enumeration was created from a context, close the **enumeration first**, then close the **context**. Closing the context while the enumeration is still in use can cause subsequent reads to fail or leave the provider in an undefined state.

## 3. What Do `DirContext` and `NamingEnumeration<T>` Do?

### 3.1. `DirContext`

`DirContext` extends JNDI `Context` to work with directory attributes. Common operations include:

| API | Purpose |
| --- | --- |
| `lookup(name)` | Retrieves the object/context at the specified name. |
| `getAttributes(name)` | Reads an entry's attributes. |
| `search(name, filter, controls)` | Searches entries and returns `NamingEnumeration<SearchResult>`. |
| `bind(name, obj, attrs)` | Creates a binding/entry per JNDI provider semantics. |
| `rebind(name, obj, attrs)` | Replaces an existing binding or creates a new one per provider semantics. |
| `modifyAttributes(name, mods)` | Modifies one or more attributes of an entry. |
| `unbind(name)` | Removes an entry/binding at the given name. |
| `close()` | Releases the context and associated resources. |

A context is normally tied to an LDAP connection and authentication state. It is **not** an immutable DTO to pass across layers or hold long-term in a service field. Once work is complete, it must be closed so the provider releases resources or returns the object to a pool.

### 3.2. `NamingEnumeration<T>`

A search operation typically returns an enumeration:

```java
NamingEnumeration<SearchResult> results =
        context.search("ou=people", "(objectClass=inetOrgPerson)", controls);
```

This enumeration is read using:

- `hasMore()`: checks if more results remain; may throw `NamingException`.
- `next()`: retrieves the next result; may throw `NamingException`.
- `close()`: notifies the provider that the caller is finished reading and the enumeration will no longer be used.

`NamingEnumeration` provides its own `close()` method but does not implement `AutoCloseable`; therefore, it cannot be placed directly in a standard `try-with-resources` header. Use `try/finally` or a cleanup helper with the same guarantee.

**Do not close only when fully iterated.** Even if the application stops early after the first result, filter validation fails, the mapper throws an exception, or the request is canceled, the enumeration must still be closed.

`NamingEnumeration` should not be stored in fields, caches, HTTP responses, or returned from a service for another layer to keep reading after the context closes. Convert results into a **DTO/collection** while resources are still open.

## 4. Who Is Responsible for Closing Resources?

Responsibility depends on how the context was acquired:

| How Operation Is Invoked | Context | Enumeration |
| --- | --- | --- |
| `LdapTemplate.search(...)`, `lookup(...)`, `find(...)` | Template acquires and releases the context. | Template manages internal enumeration handling. |
| `LdapTemplate.executeReadOnly(ctx -> ...)` | Template manages context for the callback. | Callback code creating an enumeration must close the enumeration. |
| `ContextSource.getReadOnlyContext()` | Caller must close context. | Caller must close any enumeration returned by the context. |
| `ContextSource.getReadWriteContext()` | Caller must close context. | Caller must close enumeration if an operation returns one. |
| Directly instantiated `InitialDirContext`/`InitialLdapContext` | Caller must close context. | Caller must close enumeration. |

**Never close a context owned by `LdapTemplate`.** Inside `executeReadOnly`/`executeReadWrite` callbacks, the template is responsible for releasing the context after the callback completes. The caller closes only child resources created by the callback itself, such as `NamingEnumeration`.

Conversely, when calling `ContextSource.getReadOnlyContext()` directly, you receive the context and are responsible for closing it across all execution paths.

## 5. Using `LdapTemplate`: Let the Template Manage Contexts

For common operations, prefer `LdapTemplate` or repositories. User lookup example:

```java
package com.example.directory;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Service
public class DirectoryUserReader {
    private final LdapTemplate ldapTemplate;

    public DirectoryUserReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUserIds() {
        LdapQuery q = query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid")
                .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
                q,
                (AttributesMapper<String>) attrs ->
                        String.valueOf(attrs.get("uid").get()));
    }
}
```

Here:

- `LdapTemplate` acquires the appropriate context from `ContextSource` automatically.
- The template runs the search, maps results, and closes enumeration/context resources per operation lifecycle.
- The service receives a materialized `List<String>`; there is no need—and it must not attempt—to close a context inside the service.
- The caller can process the list after the method returns without depending on an open LDAP connection.

### 5.1. Do Not Manage the Template's Internal Resources Yourself

Do not write code like:

```java
// Avoid: the service does not own LdapTemplate's internal context.
ldapTemplate.search(query, mapper);
// There is no context for the caller to close here.
```

`LdapTemplate` is a bean designed to be shared across multiple requests. Do not construct a new template per query just to dispose of it afterward; template/`ContextSource` lifecycle is managed at the application level.

### 5.2. When Custom JNDI Operations Are Needed

If you need a JNDI API without a direct abstraction in `LdapTemplate`, use `executeReadOnly` or `executeReadWrite`:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class CustomDirectorySearch {
    private final LdapTemplate ldapTemplate;

    public CustomDirectorySearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> readUids() {
        return ldapTemplate.executeReadOnly(ctx -> {
            SearchControls controls = new SearchControls();
            controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
            controls.setReturningAttributes(new String[]{"uid"});

            NamingEnumeration<SearchResult> results = ctx.search(
                    "ou=people",
                    "(objectClass=inetOrgPerson)",
                    controls);
            try {
                List<String> ids = new ArrayList<>();
                while (results.hasMore()) {
                    SearchResult row = results.next();
                    var uid = row.getAttributes().get("uid");
                    if (uid != null) {
                        ids.add(String.valueOf(uid.get()));
                    }
                }
                return List.copyOf(ids);
            } finally {
                results.close();
            }
        });
    }
}
```

**Ownership split:**

- `executeReadOnly` acquires the context and closes it when the callback completes, even if the callback throws an exception.
- The callback must close `NamingEnumeration` in `finally` because the callback itself created the enumeration.
- The callback returns a standalone `List<String>`; never return the enumeration or context.
- Because a read-only context is used, do not perform write operations inside this callback.

If you need to modify entries, use `executeReadWrite` or `LdapTemplate`'s write APIs. Never use a read-only context for data-mutating operations.

## 6. Calling `ContextSource` Directly: Caller Must Close the Context

When low-level operations outside template callbacks are needed, `ContextSource` can provide a `DirContext`:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import org.springframework.ldap.core.ContextSource;

public List<String> searchDirectly(ContextSource contextSource)
        throws NamingException {
    DirContext context = null;
    NamingEnumeration<SearchResult> results = null;
    try {
        context = contextSource.getReadOnlyContext();

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[]{"uid"});

        results = context.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                controls);

        List<String> ids = new ArrayList<>();
        while (results.hasMore()) {
            SearchResult row = results.next();
            var uid = row.getAttributes().get("uid");
            if (uid != null) {
                ids.add(String.valueOf(uid.get()));
            }
        }
        return List.copyOf(ids);
    } finally {
        try {
            if (results != null) {
                results.close();
            }
        } finally {
            if (context != null) {
                context.close();
            }
        }
    }
}
```

This is an **illustrative pattern** showing ordered closing responsibility. In a production class, declare explicit imports/return types and handle exceptions per service contract; for example, using `NamingException` to represent specific JNDI failures.

### 6.1. Why Are Two Nested `finally` Blocks Required?

If `results.close()` throws `NamingException`, a single flat `finally` block could prevent `context.close()` from running. Two nested `finally` blocks ensure closing the context is still attempted after closing the enumeration.

However, this structure has a limitation: an exception thrown during closing can mask the primary exception thrown from the loop. In production code, **preserve the primary exception and attach cleanup errors as suppressed exceptions**, or use a cleanup helper matching try-with-resources semantics.

A helper can retain cleanup failures without masking the primary failure:

```java
private static void closeResources(
        NamingEnumeration<?> enumeration,
        DirContext context,
        Throwable primaryFailure) throws NamingException {

    NamingException closeFailure = null;

    if (enumeration != null) {
        try {
            enumeration.close();
        } catch (NamingException ex) {
            closeFailure = ex;
        }
    }

    if (context != null) {
        try {
            context.close();
        } catch (NamingException ex) {
            if (closeFailure == null) {
                closeFailure = ex;
            } else {
                closeFailure.addSuppressed(ex);
            }
        }
    }

    if (closeFailure != null) {
        if (primaryFailure != null) {
            primaryFailure.addSuppressed(closeFailure);
        } else {
            throw closeFailure;
        }
    }
}
```

How to invoke it:

```java
Throwable primaryFailure = null;
try {
    // Open context, create enumeration, read results.
} catch (NamingException | RuntimeException | Error ex) {
    primaryFailure = ex;
    throw ex;
} finally {
    closeResources(results, context, primaryFailure);
}
```

This snippet is a **structural pattern** requiring `results`/`context` declared in the outer scope and matching the method's exception types. The goal is never to mask the original exception with a close error, while also never silently swallowing cleanup failures when resource release fails.

## 7. Why Must `NamingEnumeration` Be Closed Separately?

A search can yield more results than the application needs. The provider may use cursors, buffers, paging, or underlying transport resources. `NamingEnumeration.close()` informs the provider that the caller has finished reading.

Situations where closing is required:

| Situation | How to Handle |
| --- | --- |
| Finished iterating all results | Close the enumeration right after the loop. |
| Found first result and returned early | `finally` must still close the enumeration. |
| Mapper/Java logic throws an exception | `finally` must still close the enumeration. |
| `hasMore()` or `next()` throws `NamingException` | `finally` must still close the enumeration. |
| Request canceled or timed out | Ensure cleanup path runs; do not retain enumerations in long-lived tasks. |
| Read only the first few results | Close the enumeration upon stopping; do not wait for it to exhaust. |

Never assume that "having read some results" means the server already freed resources. If the caller stops early, the caller itself must terminate the enumeration.

### 7.1. Why Cannot `NamingEnumeration` Be Returned from a Service?

Bad design example:

```java
public NamingEnumeration<SearchResult> searchUsers() throws NamingException {
    DirContext context = contextSource.getReadOnlyContext();
    return context.search("ou=people", "(objectClass=inetOrgPerson)");
}
```

This method returns an enumeration **without clear ownership** of the context. The calling layer may not know which context to close, and if the context is closed right away, the enumeration becomes invalid.

A better design returns a collection/DTO:

```java
public List<UserSummary> searchUsers() {
    return ldapTemplate.search(
            query().base("ou=people")
                    .where("objectClass").is("inetOrgPerson"),
            (ContextMapper<UserSummary>) ctx ->
                    new UserSummary(
                            ctx.getNameInNamespace()));
}
```

`LdapTemplate` manages internal resources; the service returns only materialized data. If streaming is required for very large datasets, design a callback/streaming API with an **explicit lifecycle contract** instead of returning a raw JNDI enumeration across layers.

## 8. `getReadOnlyContext()` and `getReadWriteContext()`

`ContextSource` distinguishes read-only and read-write contexts:

| API | When to Use | Notes |
| --- | --- | --- |
| `getReadOnlyContext()` | Search, lookup, reading attributes. | Do not use to perform entry modifications. |
| `getReadWriteContext()` | Add, modify, rename, or delete entries. | Requires appropriate write permissions under LDAP ACLs. |

The method name reflects **intent and context configuration**; it must not be treated as the sole authorization mechanism. Actual permissions are still governed by the LDAP server and ACLs. A read-only account does not gain write permissions merely because a caller invokes `getReadWriteContext()`.

### 8.1. Do Not Store a Context in a Singleton Service Field

Never write:

```java
@Service
class BadDirectoryService {
    private final DirContext context; // Do not retain a shared context.

    BadDirectoryService(ContextSource source) throws NamingException {
        this.context = source.getReadOnlyContext();
    }
}
```

Spring services are normally singletons; multiple requests can invoke the same instance concurrently. `DirContext` is not designed to be shared as a stateless bean across threads. It also carries connection lifecycle and authentication state, so holding it in a field risks connection leaks, data races, or using the wrong identity.

Instead:

- Inject singleton `ContextSource`/`LdapTemplate` beans.
- Acquire a context **scoped to a single operation** when direct usage is needed.
- Close the context before the method exits.
- Never pass a context across executors, asynchronous callbacks, or other requests.

## 9. Connection Pooling: `close()` Remains Mandatory

A high-throughput application may configure connection pooling to avoid opening new TCP/TLS connections for every operation. An implementation such as `PoolingContextSource` borrows a context from a pool and returns it to the pool when the context is closed.

This **does not** mean callers can hold onto contexts forever or skip calling `close()`:

```text
ContextSource.getReadOnlyContext()
        |
        v
Borrow context from pool
        |
        v
Execute search / lookup
        |
        v
Close NamingEnumeration
        |
        v
DirContext.close()
        |
        v
Return context to pool (if pooling is configured)
```

If you fail to close the context, the pool treats it as still borrowed. Once borrowed contexts reach the limit, new requests must wait or fail due to pool exhaustion.

### 9.1. Pooling Does Not Make Contexts Thread-Safe

Pooling only manages **reuse** of objects/connections per implementation; it does not allow two threads to operate concurrently on the same borrowed `DirContext`. A single context should be used by only one unit of work at a time, then closed/returned to the pool.

Never store a borrowed context in a cache or hand it to another thread while the first thread is still using it.

### 9.2. Pool Validation and Credential Rotation

When using pooling, pay attention to:

- **Test on borrow/return/idle:** validate that contexts remain usable per pool/provider settings.
- **Idle eviction:** clean up invalid or idle-expired contexts.
- **Max active/idle:** set sensible caps so the LDAP server is not overloaded.
- **Wait/timeout:** bound wait time when the pool is exhausted.
- **Credential rotation:** previously bound connections may retain old state; the pool must be refreshed/cleared or the application must perform a planned rolling restart.
- **TLS certificate rotation:** already-open SSL contexts/connections may not pick up a new truststore automatically; verify lifecycle and reconnection behavior.

Never enable pooling without testing bind errors, server restarts, stale connections, password rotation, and application shutdown.

## 10. Reading Multiple Results, Limits, and Exception Handling

### 10.1. Always Close on the Error Path

A loop can throw exceptions from both `hasMore()` and `next()`:

```java
NamingEnumeration<SearchResult> results = context.search(
        "ou=people", "(objectClass=inetOrgPerson)", controls);
try {
    while (results.hasMore()) {
        SearchResult row = results.next();
        process(row);
    }
} finally {
    results.close();
}
```

If `process(row)` throws an exception, `finally` still executes. If `results.close()` also throws an exception, the cleanup failure can affect the primary exception; production code should preserve the original exception and attach cleanup errors as suppressed exceptions as shown in section 6.1.

### 10.2. Limiting Search Results

`SearchControls` can be configured as follows:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(500);
controls.setTimeLimit(3_000);
controls.setReturningAttributes(new String[]{"uid", "cn"});
controls.setReturningObjFlag(false);
```

Illustrative settings:

- `setCountLimit(500)` caps the result count at the JNDI API level; server limits and provider semantics must still be checked.
- `setTimeLimit(3_000)` sets the search time limit (milliseconds) in search controls; combine with network/socket timeouts and application deadlines.
- `setReturningAttributes(...)` requests only needed attributes, reducing payload size and risk of exposing sensitive attributes.
- `setReturningObjFlag(false)` avoids asking the provider to reconstruct serialized objects from the directory when the application only needs attributes.

Search limits **do not replace** cleanup. Even when a search returns few results, the enumeration must still be closed.

### 10.3. Distinguishing LDAP Errors from Resource-Closing Errors

| Error | Interpretation | Troubleshooting Direction |
| --- | --- | --- |
| `CommunicationException` | Connection/server/network problem. | Check TLS, endpoint, timeouts, server health. |
| `AuthenticationException`/`AuthenticationNotSupportedException` | Authentication or bind mechanism failure. | Check credentials and auth mechanism; never log passwords. |
| `NameNotFoundException` | DN/base does not exist. | Check naming context and relative vs. full DN. |
| `SizeLimitExceededException` | Result count limit exceeded. | Narrow scope/filter or use appropriate paging. |
| `TimeLimitExceededException` | Search exceeded time limit. | Check indexes, filter, server load, and timeouts. |
| Error during `NamingEnumeration.close()` | Provider failed to release enumeration cleanly. | Record cleanup failure, still close context, and monitor pool. |
| Error during `DirContext.close()` | Problem closing context / returning to pool. | Never ignore silently; inspect pool/provider and connection state. |

`LdapTemplate` normally translates `NamingException` into Spring LDAP/Spring DAO exceptions. When calling JNDI directly, callers must handle `NamingException` per API. Either way, never catch exceptions and return an empty list as if the search succeeded.

## 11. `executeReadOnly` and `executeReadWrite` for Advanced Operations

These are two useful abstractions when you need direct context access inside a callback:

```java
List<String> ids = ldapTemplate.executeReadOnly(ctx -> {
    // ctx is provided by LdapTemplate and will be closed by the template.
    // If calling ctx.search(...), the caller still closes the enumeration.
    return ...;
});
```

For write operations:

```java
String updatedDn = ldapTemplate.executeReadWrite(ctx -> {
    // Use ctx for write operations within the callback scope.
    // Do not manually close ctx owned by the template.
    return ...;
});
```

Never retain a reference to `ctx` in an instance field or return it from the callback. Return results converted into DTOs or Java values. A template-supplied context has a lifecycle bound to the callback, and once the callback exits, callers must not continue using it.

### 11.1. Avoid Unnecessary Nesting of Callbacks/Contexts

Do not call `executeReadOnly` and inside that callback acquire another new context via `ContextSource.getReadOnlyContext()` if the operation can directly use the supplied context. Each extra context can consume another connection, increasing pool exhaustion risk and making transaction/identity tracking harder.

If multiple operations need the same context, perform them inside **a single callback** when semantics permit; if independent operations are needed, use separate template API calls.

## 12. Asynchrony and Task Cancellation

Never pass `DirContext` or `NamingEnumeration` into:

- `CompletableFuture`/`ExecutorService` for processing after the method returns.
- Reactor pipelines or callbacks that execute after `executeReadOnly` finishes.
- Caches or queues for another request to continue iterating.
- Another thread while the current thread is still operating on the context.

A safer pattern:

1. Open the context/enumeration inside the callback scope.
2. Read the required results and convert them into immutable DTOs.
3. Close the enumeration and context.
4. Only afterward dispatch the DTOs to an executor/queue.

If streaming large datasets is necessary, design an API with an explicit lifecycle, cancellation, and backpressure; ensure downstream cancellation triggers cleanup. Never create a stream whose enumeration/context closes before the consumer reads, nor let a stream leak resources when a consumer stops early.

## 13. Testing Resource Lifecycle

Mocking an `LdapTemplate.search` call can verify a mapper, but cannot prove the pool does not leak or that JNDI enumerations are closed on errors. Combine unit tests and integration tests.

### 13.1. Scenarios to Test

| Case | What to Verify |
| --- | --- |
| Successful search with multiple results | Correct list returned, context/enumeration released. |
| Search with no results | Properly returns empty collection; resources still closed. |
| Mapper throws exception mid-loop | Enumeration and context are still closed. |
| Caller stops after first result | Enumeration is still closed in `finally`. |
| `hasMore()`/`next()` fails | Cleanup runs and original exception is preserved. |
| Closing enumeration fails | Context is still closed; cleanup error is recorded. |
| Direct `ContextSource` | Caller closes context across every path. |
| `LdapTemplate.executeReadOnly` | Template closes context; callback closes enumeration. |
| Small pool max active | Across many requests, connections are returned; borrowed count does not grow unboundedly. |
| Directory restart or network drop | Requests fail cleanly; broken contexts are not kept in pool indefinitely. |
| Concurrent requests | Contexts/enumerations are not shared; no cross-request state corruption. |
| Application shutdown | Pool/`ContextSource` is cleaned up per container lifecycle configuration. |

### 13.2. Integration Test with Spring Boot

Example test using `LdapTemplate` to verify materialized results:

```java
package com.example.directory;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class DirectoryContextLifecycleIT {
    @Autowired DirectoryUserReader reader;

    @Test
    void returnsMaterializedResults() {
        List<String> ids = reader.findUserIds();
        assertTrue(ids.contains("alice"));
    }
}
```

This test assumes the test directory has `alice` seeded and Spring LDAP is properly configured. It verifies read behavior, though testing deeper resource lifecycle requires directly testing callbacks/contexts or pool metrics.

### 13.3. Testing Callback Failures

You can create a test service using `executeReadOnly` and intentionally throw an exception inside the callback after creating an enumeration. Then invoke another query and verify the system still functions. With a small pool limit, this test helps detect unreturned contexts.

Do not assert only that the exception is thrown. Verify:

- Subsequent calls can still acquire a context.
- Pool borrowed/active counts return to expected levels (if the implementation exposes metrics).
- No enumeration/context remains stored in objects/services.
- Cleanup exceptions do not swallow the original business exception.

### 13.4. Concurrency Testing

Run multiple concurrent threads through a singleton `LdapTemplate`. Each task must receive independent results; never share the same `DirContext` across threads. When using a pool, choose pool limits and timeouts so tests can surface over-borrowing without placing uncontrolled load on the directory.

## 14. Operational Checklist

- [ ] `ContextSource` and `LdapTemplate` are managed as shared beans; do not recreate per request without good reason.
- [ ] Every `DirContext` acquired directly from `ContextSource` is closed along all execution paths.
- [ ] Every `NamingEnumeration` is closed, including on early exit or exception.
- [ ] Close the enumeration **before** the context.
- [ ] `LdapTemplate.executeReadOnly/executeReadWrite` callbacks do not manually close the context owned by the template.
- [ ] Never return `DirContext`/`NamingEnumeration` out of a service or store them in fields/caches.
- [ ] Never share a context across threads/requests.
- [ ] When pooling is enabled, verify borrow/return, max active, timeouts, stale connections, and credential rotation.
- [ ] Searches have appropriate scope, projection, and count/time limits; avoid loading unneeded attributes.
- [ ] Cleanup failures are observed, never silently swallowed or allowed to mask the primary exception.
- [ ] Tests cover success, empty results, early exit, mapper exceptions, network failures, and concurrent access.

## 15. Hands-on Exercises

**Exercise 1.** `LdapTemplate.search(...)` returns `List<User>`. Does the service need to acquire and close `DirContext` itself?

**Answer:** No. `LdapTemplate` manages the internal context and enumeration for the search operation. The service receives materialized data and does not own an internal context.

**Exercise 2.** Inside `executeReadOnly(ctx -> ...)`, the callback calls `ctx.search(...)` and receives a `NamingEnumeration`. Who closes what?

**Answer:** `LdapTemplate` manages context `ctx`; the callback must close the `NamingEnumeration` it created before returning.

**Exercise 3.** A search loop finds the first match and immediately `return`s. Does `results.close()` still need to be called?

**Answer:** Yes. Use `finally` to close the enumeration even on early return.

**Exercise 4.** If `results.close()` throws an exception, should `context.close()` still be attempted?

**Answer:** Yes. Use nested cleanup or a helper so closing the context is still attempted, while preserving the primary exception and attaching cleanup errors as suppressed when appropriate.

**Exercise 5.** The application enables a connection pool. Why is calling `context.close()` still required?

**Answer:** `close()` typically returns the borrowed context to the pool. Failing to call close leaves the context marked as borrowed, leading to pool exhaustion.

**Exercise 6.** Can a `DirContext` be stored in a field of a Spring singleton service to save connections?

**Answer:** No. Contexts are not safe to share across multiple threads and carry connection lifecycle; use `ContextSource`/`LdapTemplate` and acquire contexts within an operation's scope.

**Exercise 7.** Can `NamingEnumeration` be returned from a service so a controller can read it lazily?

**Answer:** No. The controller lacks clear ownership of the context and the enumeration can become invalid once the context closes. Materialize into a DTO/collection or design a streaming API with explicit lifecycle/cancellation.

**Exercise 8.** A mapper throws an exception after reading 10 results. How must resources be handled?

**Answer:** The enumeration must be closed in `finally`; if the caller acquired the context itself, the context must also be closed after the enumeration. Never swallow the mapper exception.

## 16. Key Takeaways

- **`DirContext` is a lifecycle-bound resource**, not a stateless object to store in a singleton service or share across threads.
- **`NamingEnumeration` must be closed**, whether fully iterated, stopped early, failing in a mapper, or canceled mid-request.
- When using **standard `LdapTemplate` APIs**, the template manages both context and enumeration internally. When using `executeReadOnly/executeReadWrite`, the template manages the context while the callback must close any enumeration it creates.
- When calling `ContextSource.getReadOnlyContext()/getReadWriteContext()` directly, the caller is responsible for closing the context.
- **Close the enumeration before the context**; structure cleanup so close errors never mask the primary exception.
- Connection pools make `close()` return the context to the pool; they do **not** remove the duty to close and do not make contexts thread-safe.
- Return DTOs/collections instead of `DirContext`/`NamingEnumeration`. For streaming, design explicit cancellation and cleanup.
- Bound scope/results/time, monitor pools, and test exceptions/concurrency to catch resource leaks early.

## References

- [Spring LDAP — Reference](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, context callbacks, and pooling.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): search, lookup, and callback execution methods.
- [Java API — DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html): directory operations and context lifecycle.
- [Java API — NamingEnumeration](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/NamingEnumeration.html): result iteration and `close` method.
- [Java API — Context](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/Context.html): JNDI context and resource release.
