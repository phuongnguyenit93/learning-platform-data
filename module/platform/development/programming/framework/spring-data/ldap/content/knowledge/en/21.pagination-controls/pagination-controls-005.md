# Keeping the Right Context When Traversing Multiple Pages

> **Chapter:** Pagination and Controls  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directories via Spring Data LDAP repositories and Spring LDAP `LdapTemplate`, mapping entries by DN, `objectClass`, and schema, safe searching, and testing against a directory.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why the **LDAP Simple Paged Results Control (RFC 2696)** returns a **cookie** and why subsequent search calls must use the **same physical LDAP connection** in the approach recommended by Spring LDAP.
2. Distinguish `ContextSource`, `DirContext`/`LdapContext`, `LdapTemplate`, `SingleContextSource`, connection pools, and `DirContextProcessor`.
3. Write a paged search loop using `SingleContextSource.doWithSingleContext(...)`, keeping base/scope/filter unchanged and using the processor matching your Spring LDAP version.
4. Recognize `PagedResultsDirContextProcessor` in older branches and `PagedResultsControlExchangeDirContextProcessor` in Spring LDAP 4.1 and later.
5. Use `MutablePooledContextSource` when pooling must support **request controls**, without confusing a pool with keeping a single connection across multiple requests.
6. Design resource limits, handle timeouts/expired cookies, and test multiple pages without assuming LDAP paging is SQL offset paging or a transactional snapshot.

## 1. Problem: First Page Succeeds, Subsequent Pages Fail

Suppose a directory has 12,000 employees under `ou=people,dc=example,dc=org`. An application wants to retrieve batches of 100 entries to process, instead of asking for everything at once.

LDAP supports the **Simple Paged Results Control** (OID `1.2.840.113556.1.4.319`, RFC 2696). Typical flow:

1. The client sends a `SearchRequest` with requested page size `100` and an **empty cookie**.
2. The server returns up to one page of results, plus a **response control** containing a cookie if more data remains.
3. The client continues sending `SearchRequest` with the **exact same search parameters**, carrying the **latest** cookie.
4. Repeat until the server returns an **empty cookie**, indicating the result sequence has ended.

```mermaid
sequenceDiagram
    participant S as Java service
    participant C as Same LdapContext / connection
    participant L as LDAP server
    S->>C: Start pagination sequence
    C->>L: Search #1: size=100, cookie=""
    L-->>C: Page 1 + cookie A
    C-->>S: Page 1
    C->>L: Search #2: size=100, cookie A
    L-->>C: Page 2 + cookie B
    C-->>S: Page 2
    C->>L: Search #3: size=100, cookie B
    L-->>C: Final page + empty cookie
    C-->>S: Final page
    S->>C: End callback; release context
```

**Key takeaway:** cookies are **opaque** data issued by the LDAP server; they are **not** page numbers, offsets, or values you can generate yourself. Spring LDAP explicitly notes that for cookies to remain valid, searches in the sequence must use **the same underlying connection**. If every page fetch opens a new connection, the server may reject the cookie or fail to resume from the previous position.

### Cookies Are Not Transactions or Data Locks

RFC 2696 does not promise a **consistent snapshot** if others add, modify, or delete entries during traversal. Results between pages can shift depending on the directory and implementation; duplicate or skipped entries can occur under concurrent modifications. If business logic requires exact counts or strongly guaranteed data synchronization, design an appropriate version/change-tracking or stateful sync mechanism instead of treating cookies as "snapshot locks".

Sources: [RFC 2696 — LDAP Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696.html), [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html).

## 2. Why Isn't Plain `LdapTemplate` Enough?

`LdapTemplate` manages the JNDI resource lifecycle to keep Java code simple. Each `search(...)` call typically:

1. Requests a `DirContext`/`LdapContext` from `ContextSource`.
2. Sends the search and converts `SearchResult` items into DTOs or entities via a mapper/ODM.
3. Closes `NamingEnumeration` and **closes or returns the context** when the call finishes.

This works well for independent searches. However, with paged searches, multiple `search(...)` calls form **one logical sequence**. If each call borrows its own context from `ContextSource`, you are **not guaranteed** the same physical connection.

```mermaid
flowchart TD
    A["Page #1 via LdapTemplate.search()"] --> B["ContextSource provides connection A"]
    B --> C["Receive cookie A then return connection A"]
    C --> D["Page #2 calls search() again"]
    D --> E{"Which physical connection?"}
    E -->|"A — by chance"| F["May work, but not guaranteed"]
    E -->|"B — different"| G["Cookie may be invalid"]
    H["Solution: SingleContextSource"] --> I["Pin connection A for entire sequence"]
```

### A Connection Pool Does Not Solve This Automatically

A pool may hold multiple idle LDAP contexts. After page #1 returns its context to the pool, the page #2 request may borrow **a different context**. Even if two requests run very quickly or on the same thread, connection affinity is **not guaranteed by a pool**.

Distinguish these components:

| Component | Role | Automatically guarantees the same connection across multiple `search` calls? |
| --- | --- | --- |
| `LdapContextSource` | Creates JNDI contexts with URL/base/bind | **No** |
| `LdapTemplate` | Manages LDAP operations, mappers, and per-call context closing | **No** |
| `PooledContextSource` | Holds/reuses contexts via a pool | **No**, the pool may issue a different connection |
| `MutablePooledContextSource` | Pool allowing modification of **request controls** | **No**, still requires pinning the context for a page sequence |
| `SingleContextSource` | Decorator keeping one underlying context within a **callback scope** | **Yes**, the most direct approach for paging |
| `ContextSourceTransactionManager` with `TransactionAwareContextSourceProxy` | Can retain a context for a transaction-bound workflow | **Possibly**, if configured properly; does not mean server-side ACID transactions |

**Conclusion:** if you use a pool to reduce connection creation overhead, you may still need **both** `MutablePooledContextSource` **and** `SingleContextSource`. They solve **two different problems**: mutating request controls on a pooled proxy and keeping the same connection across the entire sequence.

## 3. What Does Spring LDAP `SingleContextSource` Do?

`org.springframework.ldap.core.support.SingleContextSource` is a `ContextSource` decorator. It wraps an actual context and returns a proxy that does not truly close the context on each inner call. The helper method:

```java
SingleContextSource.doWithSingleContext(contextSource, operations -> {
    // operations.search(...) calls here use the same underlying context.
    return result;
});
```

During callback execution:

- The helper acquires **one context** from the target `contextSource`.
- `operations.search` calls inside the same callback use **this context**, rather than borrowing an arbitrary context each time.
- When the callback completes or throws an exception, the helper **disposes/closes** the held context so it returns to the pool or the connection is released.
- If a read-only context is desired, overloads let you specify `useReadOnly=true` along with exception-handling options.

**Do not confuse "not closing inside the callback" with "never needing to close".** The context must only be held **within the scope of a bounded pagination sequence**. Never store it in an HTTP session, singleton field, or static cache, or let a user request hold a connection indefinitely.

Per the Javadoc, the two-argument overload calls `getReadWriteContext()` by default. In search-only applications, you can use an overload supporting `useReadOnly` to acquire a read-only context as configured for your directory; this **does not automatically grant extra permissions**.

Documentation: [`SingleContextSource` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/SingleContextSource.html).

## 4. Choosing the Processor by Spring LDAP Version

Spring LDAP uses `DirContextProcessor` to attach request controls before search and retrieve response controls after search. For pagination, there are **two class names** you will commonly encounter:

| Spring LDAP | Processor used for pagination | Notes |
| --- | --- | --- |
| **3.3.x and 4.0.x** | `PagedResultsDirContextProcessor` | Common older API: `new PagedResultsDirContextProcessor(pageSize)`, `hasMore()`, `getCookie()` |
| **4.1.x and later** | `PagedResultsControlExchangeDirContextProcessor` | Newer API: `new PagedResultsControlExchangeDirContextProcessor(pageSize)`, `hasMore()`; introduced in **4.1** |
| **4.1.x+ maintaining legacy code** | `PagedResultsDirContextProcessor` | May still exist but is **deprecated**; prefer the newer API after upgrading and testing |

Both reside in `org.springframework.ldap.control`, **not** in Querydsl or Spring Data LDAP repositories. Do not copy the new class name into a project using Spring LDAP 3.x: that version lacks the class introduced in 4.1.

Important difference from older tutorials: `PagedResultsDirContextProcessor` **is not `PagedResultsControlExchangeDirContextProcessor`**; both implement RFC 2696 but have different internal APIs. To know which class to use, check the resolved runtime Spring LDAP version:

```bash
mvn dependency:tree -Dincludes=org.springframework.ldap:*
```

Or with Gradle:

```bash
./gradlew dependencyInsight --dependency spring-ldap-core --configuration runtimeClasspath
```

On Windows, replace `./gradlew` with `gradlew.bat`. In projects using Spring Boot starters and BOMs, let dependency management resolve the compatible Spring LDAP version rather than overriding it arbitrarily just to use the newer processor name.

Sources: [`PagedResultsDirContextProcessor` (deprecated in newer branch)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsDirContextProcessor.html), [`PagedResultsControlExchangeDirContextProcessor` (since 4.1)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html).

## 5. Complete Example: Spring LDAP 4.1+, Traversing Pages on the Same Connection

Suppose the directory has entries under `ou=people,dc=example,dc=org`:

```ldif
dn: uid=linh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: linh
cn: Linh Nguyen
sn: Nguyen
mail: linh@example.org
```

Entities in the Spring Data LDAP module can use `@Entry`/`@Id` to map DNs and attributes. For this pagination example, however, we only need `uid` and `cn`, so using `AttributesMapper` makes the scope of each LDAP search clearer than an ODM repository.

### 5.1. Connection Configuration

With Spring Boot managing LDAP dependencies:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

Sample configuration for a dedicated test environment:

```yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
```

These are illustrative endpoints/environment variables; substitute your actual test server and ensure the JVM trusts the CA certificate. The bind account should have read-only access to the target branch. `LdapContextSource` is required when working with LDAP request controls because JNDI `LdapContext` supports `setRequestControls(...)`.

### 5.2. Page-by-Page Traversal Code

The example below uses Spring LDAP **4.1 and later**. It processes each page inside the callback without holding all data in memory as long as `pageConsumer` does not accumulate it.

```java
package com.example.directory.ldap;

import java.util.List;
import java.util.Objects;
import java.util.function.Consumer;

import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapOperationsCallback;
import org.springframework.ldap.core.support.SingleContextSource;

public final class PagedPeopleReader {

    private final ContextSource contextSource;

    public PagedPeopleReader(ContextSource contextSource) {
        this.contextSource = Objects.requireNonNull(contextSource);
    }

    public record PersonRow(String uid, String commonName) {}

    public long readAllPages(int pageSize,
                             Consumer<List<PersonRow>> pageConsumer) {

        if (pageSize < 1 || pageSize > 200) {
            throw new IllegalArgumentException(
                "Page size must be in range 1..200");
        }
        Objects.requireNonNull(pageConsumer);

        return SingleContextSource.doWithSingleContext(
            contextSource,
            (LdapOperationsCallback<Long>) operations -> {

                SearchControls controls = new SearchControls();
                controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
                controls.setReturningAttributes(
                    new String[] {"uid", "cn"});
                controls.setTimeLimit(5_000);

                // ONE dedicated processor/cookie for ONE page sequence.
                PagedResultsControlExchangeDirContextProcessor processor =
                    new PagedResultsControlExchangeDirContextProcessor(
                        pageSize);

                long processed = 0;

                do {
                    List<PersonRow> page = operations.search(
                        "ou=people",
                        "(&(objectClass=inetOrgPerson)(uid=*))",
                        controls,
                        (AttributesMapper<PersonRow>) attrs ->
                            new PersonRow(
                                (String) attrs.get("uid").get(),
                                (String) attrs.get("cn").get()
                            ),
                        processor
                    );

                    // Process/export each page immediately; do not hold connection
                    // while calling HTTP or another slow system.
                    pageConsumer.accept(List.copyOf(page));
                    processed += page.size();

                } while (processor.hasMore());

                return processed;
            }
        );
    }
}
```

Usage example:

```java
PagedPeopleReader reader = new PagedPeopleReader(contextSource);

long total = reader.readAllPages(
    100,
    page -> {
        // Should process quickly: e.g., filter/transform and push to batch buffer.
        // Do not log PII or hold the borrowed context too long.
        System.out.println("Processed page of " + page.size());
    }
);

System.out.println("Processed entries: " + total);
```

**Important design choices in the code:**

1. `SingleContextSource.doWithSingleContext(...)` wraps the **entire loop**, rather than sitting **inside** the loop. Thus the physical connection is held from the first page to the last page.
2. `processor` is created **per `readAllPages` invocation**, not as a shared singleton. It holds the cookie state for the current search sequence.
3. Each `operations.search(...)` call uses the **same base** `ou=people`, **same filter**, **same scope**, same requested attributes, and same search parameters; the cookie is managed by the processor across calls.
4. `processor.hasMore()` is queried **after** the search completes and the processor handles the response control. An empty cookie on the final page terminates the loop.
5. `controls.setReturningAttributes(...)` avoids fetching all employee attributes, especially unnecessary sensitive ones.
6. `pageSize` is bounded at the application layer; this is the **requested page size**, not a guarantee that the server always returns that exact count.
7. `setTimeLimit(5_000)` sets a JNDI search timeout per individual request; it **does not create a global deadline** for the entire job.
8. The method returns a `long` count of entries **actually processed** in the current sequence, not the optional total estimate that may appear in the server's response control.

**Practical limitation:** if `pageConsumer` writes to a DB, makes HTTP calls, or runs heavy CPU work, it holds the LDAP connection open for that duration. For high volumes, favor brief batch processing and monitor context-borrow times; introduce bounded backpressure/queues when needed.

### 5.3. Why Doesn't the Example Set `countLimit`?

`SearchControls.setCountLimit(N)` caps the **total number of results for a single search**, not the RFC 2696 page size. RFC 2696 even specifies that if the requested page size is greater than or equal to the search size limit, the server may ignore the paging control because the limit can be satisfied in a single pass.

Therefore, the example uses `PagedResultsControlExchangeDirContextProcessor(pageSize)` to request pages, **not `countLimit(pageSize)`**. To limit the total number of entries the application is allowed to traverse, enforce a **separate job budget**, protocol-compliant stop/cancel handling, and cleanup policies; you cannot set a count limit and expect a next-page cookie.

## 6. With Spring LDAP 3.3/4.0: Using the Legacy Processor

If your project runs a version **prior to 4.1**, replace the control processor class with:

```java
import org.springframework.ldap.control.PagedResultsDirContextProcessor;

// Place inside the same doWithSingleContext callback:
PagedResultsDirContextProcessor processor =
    new PagedResultsDirContextProcessor(pageSize);

// operations.search(..., processor) and
// do { ... } while (processor.hasMore()) keep the same idea.
```

In the older API, `processor.getCookie()` also lets you inspect the `PagedResultsCookie` object. That cookie must be treated as **opaque**; do not modify its bytes, convert it into an offset, or reuse an expired cookie. In the newer branch, `PagedResultsControlExchangeDirContextProcessor` provides `hasMore()` and a different exchange interface; do not assume it exposes every getter from the older processor.

The `SingleContextSource` pattern still applies because sharing the same connection is an operational requirement of paged results. When porting code from 3.x to 4.1+, check the **exact Javadoc of your running version**, compile, and run integration tests before removing the deprecated legacy processor.

## 7. Pooling: Use `MutablePooledContextSource` When Request Controls Need Mutation

There are two independent concerns:

- **Pinning a connection within a sequence**: `SingleContextSource`.
- **A proxy permitting `setRequestControls(...)` on a pooled `LdapContext`**: `MutablePooledContextSource`.

Spring LDAP Pool 2 provides:

```java
org.springframework.ldap.pool2.factory.PooledContextSource
org.springframework.ldap.pool2.factory.MutablePooledContextSource
```

`MutablePooledContextSource` creates a `MutableDelegatingLdapContext`, suitable when request controls such as `PagedResultsControl` must be updated. The plain `PooledContextSource` is not equivalent in this scenario.

### 7.1. Additional Dependency

When using Commons Pool 2, add the dependency with the version managed by your project's BOM/dependencies:

```xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-pool2</artifactId>
</dependency>
```

`commons-pool2` is distinct from the legacy `commons-pool` library. Inspect your Spring LDAP version and dependency tree so you do not mix pool APIs across major versions.

### 7.2. Sample Spring LDAP 4.1+ Beans

When **explicitly configuring the LDAP source and pool**, you can declare both the underlying source and the wrapper:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.pool2.factory.MutablePooledContextSource;
import org.springframework.ldap.pool2.factory.PoolConfig;
import org.springframework.ldap.pool2.validation.DefaultDirContextValidator;

@Configuration(proxyBeanMethods = false)
public class PagedLdapConnectionConfig {

    @Bean("targetLdapContextSource")
    LdapContextSource targetLdapContextSource(
            @Value("${spring.ldap.urls}") String url,
            @Value("${spring.ldap.base}") String base,
            @Value("${spring.ldap.username}") String bindDn,
            @Value("${spring.ldap.password}") String password) {

        LdapContextSource target = new LdapContextSource();
        target.setUrl(url);
        target.setBase(base);
        target.setUserDn(bindDn);
        target.setPassword(password);
        target.setPooled(false); // Do not stack native JNDI pooling.
        return target;          // Spring invokes lifecycle init for @Bean.
    }

    @Bean("pagedContextSource")
    @Primary
    MutablePooledContextSource pagedContextSource(
            @Qualifier("targetLdapContextSource")
            LdapContextSource target) {

        PoolConfig config = new PoolConfig();
        config.setMaxTotal(12);
        config.setMaxTotalPerKey(6);
        config.setMaxWaitMillis(2_000L);
        config.setTestOnBorrow(true);

        // Constructor (ContextSource, PoolConfig) since 4.1.
        MutablePooledContextSource pool =
            new MutablePooledContextSource(target, config);
        pool.setDirContextValidator(new DefaultDirContextValidator());
        return pool;
    }
}
```

This is an **illustrative configuration**, not a production preset. In Spring Boot, declaring a custom `ContextSource` can alter auto-configuration conditions for the base source, so the example explicitly constructs the target `LdapContextSource` rather than assuming Boot will always create one alongside another pool bean.

Because **two `ContextSource` beans** exist (the target source and the pool), annotate the wrapper with `@Primary` or inject with `@Qualifier("pagedContextSource")` so `LdapTemplate` and repositories use the connection pool. With multiple directories, define dedicated template beans and `ldapTemplateRef` on repositories if needed.

**For Spring LDAP 3.3/4.0**, the constructor differs:

```java
// Spring LDAP 3.3/4.0: replace MutablePooledContextSource creation.
MutablePooledContextSource pool =
    new MutablePooledContextSource(config);
pool.setContextSource(target);
pool.setDirContextValidator(new DefaultDirContextValidator());
```

Do not copy the Spring LDAP 4.1+ `(target, config)` constructor into a 3.x/4.0 project. The [`MutablePooledContextSource`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/MutablePooledContextSource.html) Javadoc specifies the new constructor is **since 4.1**; the single-`PoolConfig` constructor is deprecated in the newer branch.

### 7.3. How Does Pool + SingleContextSource Work?

```text
App callback:
  SingleContextSource
      └── MutablePooledContextSource (manages pool)
              └── LdapContextSource
                      └── actual LDAP connection

Start callback    → borrow connection A once
Page #1           → use connection A; response cookie A
Page #2           → still connection A; response cookie B
Final page        → still connection A; empty cookie
End callback      → return connection A to pool
```

`SingleContextSource` **does not increase** the number of physical connections if it wraps a context borrowed from the pool. However, the borrow duration can be long; if multiple jobs scan the entire directory concurrently, they can exhaust the pool and starve normal search requests. Separating pools for batch jobs vs. interactive requests or capping concurrency are two options to consider.

### Do Not Use Native JNDI Pooling with StartTLS

`LdapContextSource.setPooled(true)` enables JNDI provider pooling, which is **different** from Spring LDAP Commons Pool 2. Native JNDI pooling has limitations with StartTLS and context security state mutations. Never downgrade from LDAPS/StartTLS to plaintext LDAP just to make pooling work; test your actual security configuration and context lifecycle against a test directory.

## 8. Parameters That Must Remain Consistent Across Pages

Per RFC 2696, when continuing a result sequence, the client sends search requests with **the same values as the initial search**, except for `messageID`, `cookie`, and optionally `pageSize`.

| Parameter | First page | Subsequent pages |
| --- | --- | --- |
| Base DN | `ou=people,dc=example,dc=org` | **Keep identical** |
| Search scope | `SUBTREE` | **Keep identical** |
| LDAP filter | `(&(objectClass=inetOrgPerson)(uid=*))` | **Keep identical** |
| Attribute list | `uid`, `cn` | **Keep identical** |
| Other search controls | Time limit, sort control if any | **Keep compatible/consistent** |
| `pageSize` | `100` | Allowed to change per RFC, though keeping fixed is simpler |
| Cookie | Empty | **Latest cookie** returned by the server |
| Physical connection | A | **Same connection A** per Spring LDAP guidance |

Do not change the filter from `(sn=Nguyen)` to `(sn=Tran)` and continue with the old cookie. Do not slice or re-encode the cookie unchecked: it is not a public offset and may be bound to server-side connection state.

**No permission to read an attribute ≠ attribute does not exist:** ACLs can restrict both search results and returned attributes. A technically valid paged sequence does not guarantee the app sees every piece of data in the directory.

## 9. Designing Context Lifecycle and Resource Limits

Holding a connection properly does not mean holding it indefinitely. You need **limits covering the entire traversal sequence**, not just each individual SearchRequest.

### Recommended Limits

- **Maximum page size** at the business layer, preventing clients from requesting oversized pages.
- **Overall job deadline**, independent of `SearchControls.timeLimit` which applies per single search.
- **Max concurrent paging jobs** so the LDAP pool is not exhausted.
- **Maximum total entries to process** per business goal, avoiding unnecessary full-directory scans.
- **Handler resource bounds**: process or persist batches quickly; avoid slow external calls while holding an LDAP connection.
- **Retry cap** and backoff when the server is temporarily busy or unavailable.

If stopping **before the final page**, RFC 2696 describes abandoning the sequence via a search control with `pageSize=0` and the **last cookie**. Depending on your Spring LDAP version and processor type, sending a cancellation control requires the appropriate API; simply `break`-ing out of the loop does not guarantee the server immediately frees all pagination state. Closing the connection cleans up the client side, while the server may hold state until its own timeout/policy triggers. Never catch exceptions and retry infinitely with an old cookie.

### How Should HTTP "Next Page" Be Handled?

An HTTP request returning page #1 and another HTTP request arriving seconds later for page #2 are **two separate request lifecycles**. If you return the context to the pool between them, there is no guarantee the second request will receive **the same connection**.

Therefore, **do not naively build** a REST API like:

```text
GET /people?page=1  → LDAP search + cookie, return connection to pool
GET /people?page=2  → borrow another connection + old cookie
```

This design is not guaranteed to work with directories requiring connection affinity. You also should not hold a dedicated physical `LdapContext` **per browser user** inside an HTTP session: it ties up connections, is hard to clean up when tabs close, exhausts pools easily, and poses security risks.

Alternatives:

1. **Read everything in one bounded job** using `SingleContextSource`, processing page by page and storing processed output in an appropriate data store.
2. For UIs needing pagination across HTTP requests, evaluate **other query patterns** that fit (e.g., querying by a stable identifier/supported sort, or a separately managed application snapshot) and understand their trade-offs.
3. If a long-lived server-side stateful paging session is required, explicitly design session/connection management with timeouts, quotas, affinity, cancellation, and test against your **specific directory**; never treat raw RFC 2696 cookies as portable tokens across arbitrary nodes.

## 10. Common Errors When Context Is Not Managed Properly

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| First page succeeds, second page fails on cookie | Searches hit different connections or cookie expired | Wrap the whole loop in `doWithSingleContext`; inspect server logs |
| `hasMore()` is always false after page 1 | Server lacks support/omits response control, size limit, or wrong processor logic | Check Root DSE `supportedControl` and version-specific Javadoc |
| `IllegalArgumentException` when applying control | Underlying context is not an `LdapContext` | Configure and use `LdapContextSource` properly |
| `UnsupportedOperationException`/cannot set control on pool proxy | Pool wrapper forbids mutating request controls | Choose `MutablePooledContextSource` |
| `NoClassDefFoundError: org/apache/commons/pool2/...` | Missing Commons Pool 2 dependency | Inspect `runtimeClasspath`/dependency tree |
| `NoSuchMethodError` on mutable pool constructor | Copied newer constructor into older Spring LDAP or jar conflict | Match constructor to the resolved library version |
| `CommunicationException` between pages | Connection closed by firewall/server, TLS or network error | Abort failing sequence, restart from scratch with dedup/reconciliation policy |
| Newly added entries missing in later pages | Results are not a fixed snapshot; server changed during traversal | Use a suitable sync/versioning mechanism if consistency is required |
| Result count differs from legacy processor `getResultSize()` | Response size is only an optional estimate | Count actually processed entries; do not treat estimate as exact total |
| Server overloaded during scan | Large page size/concurrency/broad filter or missing index | Reduce concurrency, optimize filter and search scope |
| Pool active connections near max for minutes | Each job holds a connection too long or leaks | Measure callback/handler duration and pool `active/idle/waiters` metrics |
| Pagination returns truncated results after `countLimit` | Used count limit instead of page size | Remove count limit when relying on RFC 2696; enforce separate business cap |

### A Note on Server Referrals and Partial Results

If an LDAP server returns referrals or partial results and the client is not configured to handle them, Spring LDAP may throw `PartialResultException`. Never swallow exceptions blindly, as you could silently lose data. `doWithSingleContext` overloads allow configuring `ignorePartialResultException` and `ignoreNameNotFoundException`, but use them only after verifying server behavior and the business impact of incomplete results.

## 11. Checking Whether the Server Supports RFC 2696

The paging LDAP control has OID:

```text
1.2.840.113556.1.4.319
```

Many directories advertise supported controls via the `supportedControl` attribute of the **Root DSE**. Example OpenLDAP client command on a test server:

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=reader,ou=services,dc=example,dc=org" -W \
  -s base -b "" supportedControl
```

Look for OID `1.2.840.113556.1.4.319` in the response. Server advertisement indicates support; however, ACLs, size limits, and custom policies still apply. The RFC states that if a **critical** control is unsupported, the server returns `unavailableCriticalExtension (12)`; if non-critical, the server may ignore it. When your application strictly requires pagination, never silently treat results lacking the control as complete.

You can test paging from the client:

```bash
ldapsearch -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  -E pr=100/noprompt \
  "(objectClass=inetOrgPerson)" dn uid cn
```

The `-E pr=100/noprompt` syntax is for OpenLDAP `ldapsearch` supporting the paged-results control. It is not an option on every LDAP client. Use only against an authorized test directory, and do not log passwords or sensitive data from results.

## 12. Testing Proper Context Handling Across Multiple Pages

### Test Data

Pre-create base `dc=example,dc=org` and OU `ou=people,dc=example,dc=org`, then add at least **7 `inetOrgPerson` entries** with distinct `uid` values:

```ldif
dn: uid=test-001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: test-001
cn: Test User 001
sn: User

dn: uid=test-002,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: test-002
cn: Test User 002
sn: User
```

Continue creating entries `test-003` through `test-007` in the **test directory**, or use an equivalent LDIF/fixture. With `pageSize=3`, multiple search round trips are needed to return all 7 entries. You can observe up to 3 entries on page #1, up to 3 on page #2, and the remainder on the final page; **do not assume entry ordering** without a supported sort control.

### Test Matrix

| Case | How to test | Expected outcome |
| --- | --- | --- |
| **T1 — Full sequence** | 7 entries, page size 3, `SingleContextSource` | Reads all matching entries; terminates when `hasMore()=false` |
| **T2 — Unpinned context** | Call `LdapTemplate.search` independently per page on a multi-connection pool | May fail depending on server; **do not use as primary implementation** |
| **T3 — Filter changed mid-way** | Reuse cookie from `(uid=test-*)` on another filter | Invalid per RFC usage; must start a new sequence |
| **T4 — Reused stale cookie** | Replay a cookie from an earlier page | Behavior is not guaranteed by the RFC |
| **T5 — Server restart mid-paging** | Restart the test LDAP server after page 1 | Old sequence is no longer trustworthy; fail explicitly and restart per policy |
| **T6 — Standard pool proxy** | Run control through a non-mutable wrapper | Verify error mutating request controls; use version-appropriate mutable pool |
| **T7 — Mutable pool + single context** | Run concurrent jobs with `MutablePooledContextSource` | No cookie/context leakage across jobs; context returned when callback ends |
| **T8 — Early abort** | Stop after a few pages in a test | Verify RFC 2696 cancel/cleanup mechanism and server resources |
| **T9 — Directory mutates** | Add/delete entries between pages | Document that results are not promised as a snapshot; reconcile when needed |
| **T10 — ACL/TLS** | Change bind permissions / test invalid CA | Fail at the appropriate layer; do not weaken security to pass |

Unit tests mocking `LdapOperations` can verify that the code invokes the processor multiple times and stops on `hasMore()`, but **cannot prove the same physical connection was used**. Integration tests against an RFC 2696-capable server are required, observing server-side connection identifiers/logs or conditions where cookies fail upon connection switching.

### Validating Read Results

- Count **actually processed entries**, rather than treating the size estimate as an absolute total.
- When "read once" semantics are required, use a stable identifier or DN to detect duplicates **during testing**.
- Verify contexts are closed/returned to the pool both on success **and on exception**.
- Measure per-search latency, total callback duration, and pool `active/idle/waiters` metrics if available.
- Separate LDAP search errors, page consumer errors, and network errors to make controlled restart-from-beginning retry decisions.

## 13. Pitfalls to Avoid

**"I have a cookie, so can I open a new connection to fetch the next page?"**  
Not guaranteed. The RFC treats cookies as opaque, and servers may bind them to the search context; Spring LDAP instructs keeping the same physical connection for the entire sequence.

**"Using a connection pool means I always get the same context back?"**  
No. A pool only manages a set of contexts; a borrower has no right to demand the exact connection it just returned. Use `SingleContextSource` to hold one connection within a callback.

**"Does `MutablePooledContextSource` already guarantee connection affinity?"**  
No. It enables mutating request controls on a pooled proxy. `SingleContextSource` is still what enforces using the same connection across multiple `search` calls.

**"I need 10 pages, so should I call `SingleContextSource.doWithSingleContext` 10 times?"**  
No. Doing so lets each callback borrow a different connection. You must put **the pagination loop inside a single callback**.

**"Does wrapping everything in `@Transactional` give me a directory snapshot?"**  
No. `ContextSourceTransactionManager`/`TransactionAwareContextSourceProxy` can retain a connection for an execution scope, but Spring LDAP compensating transactions do not create RDBMS-style LDAP isolation or snapshots.

**"Is `countLimit(100)` equivalent to page size 100?"**  
No. Count limit merely caps the entries returned by a search, whereas RFC 2696 involves request/response controls and cookies.

**"Should cookies go into API responses so the frontend keeps and reuses them?"**  
Do not do this by default. Cookies can depend on an active connection; passing raw cookies across multiple HTTP requests does not solve connection affinity and complicates security, quotas, and cleanup.

## 14. Self-Assessment Exercises

**Question 1.** Why is using `PagedResultsControlExchangeDirContextProcessor` with `LdapTemplate.search` in a loop usually still insufficient?  
**Answer:** Each search may acquire and release a context on its own. Round trips need the same physical LDAP connection for cookies to remain valid; wrap **the entire loop** in `SingleContextSource.doWithSingleContext`.

**Question 2.** What is the difference between `MutablePooledContextSource` and `SingleContextSource`?  
**Answer:** The mutable pool enables modifying request controls on pooled contexts; single context pins one connection for a sequence of operations. Both can appear together in the same configuration.

**Question 3.** For Spring LDAP 3.3, which processor class is commonly used? For 4.1 and later, which class should be used?  
**Answer:** 3.3 uses `PagedResultsDirContextProcessor`; 4.1+ prefers `PagedResultsControlExchangeDirContextProcessor`.

**Question 4.** If after page #2 the server returns cookie B, can you resend cookie A from page #1 to "go backward"?  
**Answer:** No. The RFC does not guarantee old cookies can be reused; you must use the **latest cookie** to continue forward and never treat cookies as offsets.

**Question 5.** Does `countLimit(50)` return a cookie to continue to page #2?  
**Answer:** No. It only caps the result count of a single search; cookies belong to the RFC 2696 paged results control.

**Question 6.** If 10 frontend users each need an open paging sequence for several minutes, should each user's `LdapContext` be stored in their HTTP session?  
**Answer:** No. Connections are held open too long, hard to cancel, exhaust the pool, and pose security/context-leak risks. Design an API/job with a clear lifetime or an alternative directory-friendly pagination pattern.

**Question 7.** Page #1 queries with filter `(sn=Nguyen)`, and page #2 switches to `(sn=Tran)` while keeping the cookie. Is this valid per RFC?  
**Answer:** No. When continuing a sequence, all search parameters must remain identical except `messageID`, `cookie`, and optionally `pageSize`.

## 15. Implementation Checklist

- [ ] Confirm the LDAP server **actually supports** OID `1.2.840.113556.1.4.319`.
- [ ] Use `LdapContextSource` so JNDI `LdapContext` supports request controls.
- [ ] Pick the version-appropriate processor: legacy `PagedResultsDirContextProcessor` or 4.1+ `PagedResultsControlExchangeDirContextProcessor`.
- [ ] Instantiate a **fresh** processor/cookie per sequence; never share across requests/threads.
- [ ] Place **the entire paging loop inside `SingleContextSource.doWithSingleContext`**.
- [ ] Keep the **same physical connection, base DN, filter, scope, and search parameters** per RFC 2696.
- [ ] Do not confuse `countLimit` with page size; never treat cookies as offsets/page numbers.
- [ ] When pooling, use `MutablePooledContextSource` if request controls must be modified, while still pinning the connection with `SingleContextSource`.
- [ ] Select the Commons Pool 2 dependency and mutable pool constructor matching your Spring LDAP version.
- [ ] Ensure `spring.ldap.base`/relative DNs are not concatenated twice; use filter builders/escaping for user input.
- [ ] Enforce caps on page size, concurrency, timeouts, and lifetime; handle canceled/timed-out jobs.
- [ ] Never hold contexts indefinitely across HTTP requests; ensure pooled contexts are released when the callback ends.
- [ ] Use LDAPS/StartTLS, verify certificates, use a least-privilege bind account, and never log secrets/cookies.
- [ ] Test multiple pages, empty cookies, server restarts, concurrency, pool exhaustion, and cleanup on a **test directory**.

## References

- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696.html)
- [RFC 4511 — Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4515 — LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html)
- [Spring LDAP — Processing the DirContext, Paged Search Results](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [Spring LDAP — SingleContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/SingleContextSource.html)
- [Spring LDAP — PagedResultsControlExchangeDirContextProcessor API, since 4.1](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html)
- [Spring LDAP — PagedResultsDirContextProcessor API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsDirContextProcessor.html)
- [Spring LDAP — MutablePooledContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/pool2/factory/MutablePooledContextSource.html)
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html)
- [Spring LDAP — Transaction Support](https://docs.spring.io/spring-ldap/reference/transaction-support.html)
- [Spring Data LDAP — Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
