# PagedResultsDirContextProcessor and Paging Cookies in Spring LDAP

## 1. The Problem: Retrieving Many Entries Without Loading Everything at Once

Suppose a Spring LDAP application needs to read tens of thousands of accounts under `ou=people,dc=example,dc=org`. A standard `LdapTemplate.search(...)` call can produce a huge result set, consume excessive memory, and hit the entry count or search time limits enforced by the LDAP server. **Simple Paged Results** (RFC 2696) lets the client ask the server to send results in batches (pages) and explicitly decide when to fetch the next batch.

In Spring LDAP, `PagedResultsDirContextProcessor` is a `DirContextProcessor` built for this mechanism: before the query, it attaches the paging *request control*; after the query, it reads the *response control* to update the **cookie** and state for the next call.

> **Scope:** This lesson focuses on `PagedResultsDirContextProcessor`, the page-reading loop, and the cookie. Paging does not produce a sort order on its own; sorting via an LDAP server-side control is a separate feature.

### Expected Outcomes

After this lesson, you will be able to:

- Explain the meaning of page size, cookie, and `hasMore()` in RFC 2696.
- Write a paging loop with `LdapOperations.search(...)` and keep the same connection using `SingleContextSource`.
- Distinguish an LDAP cookie from a page number/offset and handle the last page, query changes, and server errors.
- Choose page size limits and design a data-reading approach suited to your application's resources.

## 2. How Does a Paging Cookie Work?

A paged query does not send a page number `page=2` or an offset `skip=100`. The client sends the **page size** along with the cookie received from the previous call:

1. First call: send the search parameters with a positive page size (for example, `5`) and **no continuation cookie**.
2. The server returns one batch of entries and a server-generated cookie. If more data remains, the cookie indicates where to resume in the server's own format.
3. The client re-sends **the exact same query** with the **latest** cookie. The server returns the next batch.
4. When no data remains, the server returns an ending cookie (empty/no remaining cookie); `processor.hasMore()` returns `false`.

Illustrative example (assuming 12 entries and the server returns at most 5 entries per batch):

| Call | Request | Response | Call Again? |
| --- | --- | --- | --- |
| 1 | `pageSize=5`, initial empty cookie | 5 entries + cookie `A` | Yes |
| 2 | `pageSize=5`, cookie `A` | 5 entries + cookie `B` | Yes |
| 3 | `pageSize=5`, cookie `B` | 2 entries + ending cookie | No |

`A` and `B` here are just symbolic names; **never decode or construct cookies yourself**. A cookie is an *opaque* byte array managed by the server, which may depend on the LDAP session, search state, and expiration policy. The actual number of entries returned in a batch also depends on the server and is not guaranteed to always equal the page size.

```mermaid
sequenceDiagram
    participant App as Spring LDAP client
    participant LDAP as LDAP server
    Note over App,LDAP: One LDAP connection for the entire query sequence
    App->>LDAP: Search + paged control (size=5, empty cookie)
    LDAP-->>App: 5 entries + cookie A
    App->>LDAP: Same search + (size=5, cookie A)
    LDAP-->>App: 5 entries + cookie B
    App->>LDAP: Same search + (size=5, cookie B)
    LDAP-->>App: 2 entries + ending cookie
    Note over App: hasMore() == false → stop
```

An important requirement of RFC 2696 is that parameters such as **base DN, scope, filter, and search controls** must remain consistent across the paging sequence; the main exceptions are the cookie and page size. Using an old cookie, another user's cookie, or a cookie from a different query can cause the server to reject the request or return undefined results.

## 3. Essential APIs

| API | Role |
| --- | --- |
| `new PagedResultsDirContextProcessor(pageSize)` | Creates a processor for the **first call** of a paging sequence. |
| `new PagedResultsDirContextProcessor(pageSize, cookie)` | Creates a continuation processor using the `PagedResultsCookie` object received from the previous call. Only use when preserving the same connection context and query. |
| `processor.hasMore()` | Indicates whether a next page can be fetched after `search(...)` completes. |
| `processor.getCookie()` | Returns the `PagedResultsCookie` wrapper; useful when you need to pass state to the next processor. |
| `processor.getResultSize()` | Reads the **estimated** total number of entries if returned by the server; `0` or an inaccurate value may occur. |
| `processor.getPageSize()` | Returns the requested page size. |
| `SingleContextSource.doWithSingleContext(...)` | Keeps **the same `DirContext`/connection** while executing multiple search operations inside the callback. |

`PagedResultsDirContextProcessor` implements the `DirContextProcessor` interface: Spring LDAP invokes `preProcess(...)` before the search and `postProcess(...)` after processing the results. Therefore, when calling `LdapOperations.search(...)`, you must use an **overload that accepts a `DirContextProcessor` parameter**; calling an overload without this parameter will not send the paging request.

Do not rely on `getResultSize()` as an exact page count to display in the UI. Per RFC 2696, the server may not know the total result count and may return `0`; whether more pages remain should be determined via `hasMore()`.

## 4. Java Example: Reading Page by Page Over the Same Connection

Suppose Spring Boot has already created a `ContextSource`/`LdapTemplate` from the LDAP configuration. The base DN of `ContextSource` is `dc=example,dc=org`, so the relative search base is `ou=people`. The snippet below uses Spring LDAP 3.x (e.g., 3.3), JDK 17, and an `AttributesMapper` to map each entry into a Java object.

```java
import java.util.ArrayList;
import java.util.List;

import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;
import org.springframework.stereotype.Service;

@Service
public class EmployeeDirectoryService {
    private static final int PAGE_SIZE = 200;
    private final ContextSource contextSource;

    public EmployeeDirectoryService(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public List<Employee> findAllEmployees() {
        return SingleContextSource.doWithSingleContext(
            contextSource,
            operations -> {
                SearchControls controls = new SearchControls();
                controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
                controls.setReturningAttributes(new String[]{"uid", "cn", "mail"});

                AttributesMapper<Employee> mapper = attrs -> new Employee(
                    read(attrs, "uid"),
                    read(attrs, "cn"),
                    read(attrs, "mail")
                );

                PagedResultsDirContextProcessor processor =
                    new PagedResultsDirContextProcessor(PAGE_SIZE);

                List<Employee> employees = new ArrayList<>();
                do {
                    List<Employee> page = operations.search(
                        "ou=people",
                        "(&(objectClass=inetOrgPerson)(uid=*))",
                        controls,
                        mapper,
                        processor
                    );
                    employees.addAll(page);
                } while (processor.hasMore());

                return employees;
            },
            true,  // use read-only context
            false, // do not ignore PartialResultException by default
            false  // do not ignore NameNotFoundException by default
        );
    }

    private static String read(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null ? null : String.valueOf(attribute.get());
    }

    public record Employee(String uid, String cn, String mail) {}
}
```

**Key points to observe:**

1. `SearchControls.SUBTREE_SCOPE` traverses entries under `ou=people`; `setReturningAttributes(...)` requests only the three needed attributes. The filter stays identical across all calls.
2. `PagedResultsDirContextProcessor` is instantiated **once** before the `do...while` loop and passed into **every** `search(...)` call. After each call, the processor reads the response control and automatically updates the cookie for the next iteration.
3. `do...while` executes at least once to fetch the first page, even when there are no entries. The termination condition is checked via `processor.hasMore()` after the search call completes.
4. `SingleContextSource` holds a single connection throughout the callback and releases it at the end. This is a critical requirement: standard `LdapTemplate` acquires and closes/returns a context per call, so the cookie can easily become invalid if the loop uses different connections.
5. In the example, pages are accumulated into a `List`. For very large datasets, you should **process and persist each `page`** inside the callback (in batches) to avoid holding everything in RAM.

> **Configuration:** If `ContextSource` does not configure a base DN, use the full base (`ou=people,dc=example,dc=org`). The LDAP server must support the RFC 2696 paging control, and the bind account must have permission to search the target entries.

### When to Use `getCookie()` and the Two-Argument Constructor

Reusing the same `processor` as shown above is the most concise approach. If each search call needs its own processor instance **within the same callback/connection**, you can pass the previous call's cookie wrapper directly:

```java
PagedResultsDirContextProcessor first =
    new PagedResultsDirContextProcessor(100);

List<Employee> firstPage = operations.search(
    base, filter, controls, mapper, first);

if (first.hasMore()) {
    // Must use the same connection and the same search parameters.
    PagedResultsDirContextProcessor second =
        new PagedResultsDirContextProcessor(100, first.getCookie());

    List<Employee> secondPage = operations.search(
        base, filter, controls, mapper, second);
    // Check second.hasMore() before deciding to fetch the next page.
}
```

This snippet illustrates **state passing**, where `base`, `filter`, `controls`, `mapper`, and `operations` are already set up inside the callback. Never reuse a cookie from an arbitrary page: when continuing, always use the **latest** cookie returned by the search that just completed. `PagedResultsCookie.getCookie()` returns raw bytes; application code does not need to decode or modify those bytes.

## 5. Common Misconceptions and Limitations

### A Cookie Is Not a Page Number

A cookie only supports **sequential forward traversal** through a result stream. You cannot compute the cookie for page 10 from the number `10`, nor can you perform random-access jumps by offset like `LIMIT/OFFSET` in SQL. If an HTTP API asks for `GET /employees?page=10`, you cannot simply convert `page=10` into a valid cookie.

### Maintaining a Connection Across Multiple HTTP Requests Is a Separate Problem

An LDAP cookie does not make the search session stateless on its own. A `SingleContextSource` callback only holds the connection for **a single execution**. Returning the cookie to a browser and receiving it back in a later HTTP request does not guarantee that the subsequent query can use the old connection. If the application requires UI pagination across multiple HTTP requests, you must explicitly design the LDAP session lifecycle and connection affinity (including timeouts, resource limits, and session cancellation handling), or choose a query pattern better suited to the API requirements. Do not cache cookies long-term assuming they will always remain reusable.

### Paging Is Different from Sorting and Snapshots

Simple Paged Results **does not guarantee ordering by `cn`, `uid`, or creation time**. If a specific order is required, check whether the server supports the *server-side sort control* (RFC 2891) and configure it separately. LDAP data can change while multiple pages are being read; you should not assume pages form an immutable snapshot or are guaranteed to have no duplicates or missing entries.

## 6. Error Handling and Practical Optimization

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Server reports unsupported request control (e.g., `unavailableCriticalExtension`) | LDAP server does not support control OID `1.2.840.113556.1.4.319`, or restricts it via configuration | Check `supportedControl` in the Root DSE and server documentation; retest in an integration environment. |
| First page has data, subsequent page fails or returns wrong results | Expired cookie, changed connection, or modified base/filter/scope/control | Ensure the same connection via `SingleContextSource`, keep the query unchanged, and use the latest cookie. |
| Still hitting size/time limits | Paged results do not override all server limit policies | Narrow base/filter, optimize indexes and returned attributes, and check server-specific limits. |
| `getResultSize()` is `0` despite having data | Server does not provide total entry count or only provides an estimate | Terminate using `hasMore()`; do not infer "no results" from `0`. |
| High application RAM usage | Every page is accumulated into a single large list | Process in batches, persist/write each page, and release references after processing. |
| Duplicate or missing entries across pages | Dataset was modified concurrently or lacks an appropriate sort constraint | Choose a consistency policy aligned with business needs; test under concurrent add/delete/modify operations. |

Set `pageSize` to a reasonable positive value: tens to hundreds of entries is usually a good starting point for benchmarking, depending on entry size and server limits. A larger page size reduces round-trips but increases payload per call; a very small page size increases the number of queries/round-trips on the same connection. Choose based on performance measurements against the actual LDAP server rather than assuming one universal optimum.

Additionally, narrow the scope using `base`, `scope`, and `filter`; fetch only the attributes you actually need; use secure connections (LDAPS/StartTLS per environment configuration), least privilege, and appropriate timeouts. Do not log raw cookies or sensitive account data. For searches involving user input, build filters using Spring LDAP's escaping/builder APIs instead of direct string concatenation.

## 7. Self-Check Exercise

**Scenario:** A test LDAP directory has 12 `inetOrgPerson` entries under `ou=people`. Try a page size of `5` and record the entry count per batch along with `hasMore()` (without printing the cookie to logs). If the server honors the requested size, you should observe the sequence `5 → 5 → 2` and stop on the third call.

Then perform three verifications:

1. Change the page size to `3` and verify that the number of calls changes while the total number of retrieved entries remains accurate if data is stable and the server imposes no additional limits.
2. Try splitting the calls across independent `LdapTemplate`/connections to observe why cookie continuation can fail; restore `SingleContextSource` to ensure a valid session.
3. Inspect `getResultSize()` and compare it with the actual entry count retrieved. Conclude whether your server returns a useful estimate.

**Completion Criteria:** The loop terminates using `hasMore()`, uses the same connection and the same search parameters, never decodes cookies, and does not rely on `getResultSize()` to decide whether more pages exist.

## References

- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://datatracker.ietf.org/doc/html/rfc2696).
- [Spring LDAP 3.3 API — PagedResultsDirContextProcessor](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/control/PagedResultsDirContextProcessor.html).
- [Spring LDAP — Processing the DirContext / Paged Search Results](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html).
- [Spring LDAP API — SingleContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/SingleContextSource.html).

**Version Note:** In some newer Spring LDAP API versions, `PagedResultsDirContextProcessor` is marked deprecated in favor of `PagedResultsControlExchangeDirContextProcessor`; the syntax in the examples targets version 3.x. When upgrading, check the documentation for your exact dependency version before changing the processor class.
