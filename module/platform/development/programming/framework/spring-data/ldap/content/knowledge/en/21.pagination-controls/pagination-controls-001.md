# Why Result Limits Differ from Pagination

> **Chapter:** Pagination and Controls  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directories with Spring Data LDAP (repositories, mapping entries to Java objects) and Spring LDAP (`LdapTemplate`, controls).

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **result count limits** (`sizeLimit` / `countLimit`) from **LDAP server-side pagination** (Simple Paged Results Control).
2. Explain why a query returning at most 50 entries **is not equivalent** to "the first page of 50 entries".
3. Describe how an LDAP **cookie** enables reading subsequent batches of results without restarting the query from the beginning.
4. Know when to use `LdapQueryBuilder.countLimit(...)` and when you must use `LdapTemplate` with controls; recognize the limitations of `LdapRepository`.
5. Avoid common pitfalls regarding connections, filters, server limits, result ordering, and handling large datasets.

## 1. Scenario: A Directory with 237 Accounts

Suppose a directory contains 237 user entries under the DN `ou=people,dc=example,dc=org`. An entry might look like this:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
cn: Lan Nguyen
sn: Nguyen
uid: lan
mail: lan@example.org
```

An administration application needs to display or synchronize the list of users matching the filter `(objectClass=inetOrgPerson)`.

- If you set **result limit = 50**, a single search returns **at most 50 entries**. Once that call completes, the application **has no continuation position** to request "the next 50 entries".
- If you set **page size = 50** using the LDAP paged results control, the server can return **50, 50, 50, 50, and 37 entries** across five round trips (assuming the data does not change, the server accepts the page size, and no other limits apply). Each round trip includes information allowing you to continue to the next batch.

Both approaches may return 50 entries on the first call, but their **semantics are completely different**. Splitting a `List` that has already loaded all 237 entries into chunks of 50 in Java is also not LDAP server-side pagination: all data has already been transferred to the application before splitting.

## 2. Comparing Four Commonly Confused Limit Types

| Mechanism | Question the mechanism answers | Can you read the next part? | Notes |
| --- | --- | --- | --- |
| **`countLimit(50)`** / `SearchControls.setCountLimit(50)` | "How many entries at most can a single search operation return?" | **No**, the limit itself has no cursor | May receive truncated results; depending on the LDAP server/client, a size limit exceeded error may also be reported |
| **`PagedResultsControl` with `pageSize=50`** | "How many entries should be fetched per batch, and where to continue?" | **Yes**, when the server returns a valid continuation cookie | Must keep the same query and typically the same connection for the entire sequence |
| **LDAP server configuration limits** | "How many entries/how much time/resources does the server allow reading?" | **Depends on server and policy** | A client cannot use pagination to silently bypass security policies |
| **`timeLimit`** | "How long is the query allowed to run at most?" | **No** | Limits execution time, does not split the result set into pages |

In Spring LDAP, `LdapQueryBuilder` provides `countLimit` and `timeLimit`. Both are **properties of the search query** and do not implement RFC 2696. See [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html).

### The Problem with "Limit 50"

Returning 50 entries does not prove the directory only has 50 entries: there could be 187 more. If you change the filter or limit and search again, the server may return duplicate entries; unless a server-supported sorting mechanism is applied, there is also no guarantee of a deterministic result order.

**Limits** are appropriate when the question is "I only need at most 20 suggestions for autocomplete" or "I want to prevent returning too much data in a single search". **Pagination** is appropriate when you need to traverse many or all entries in batches, such as syncing users, displaying a "Load more" button, or batch-processing data.

## 3. How Does LDAP Paginate? RFC 2696

LDAPv3 supports the **Simple Paged Results Control** extension, identified by OID `1.2.840.113556.1.4.319`. This is a *control* attached to an LDAP search request/response, not a new filter syntax.

```mermaid
sequenceDiagram
    participant C as Java / LdapTemplate
    participant S as LDAP server
    C->>S: Search + paged control(size=50, cookie="")
    S-->>C: 50 entries + cookie A
    C->>S: Same search + paged control(size=50, cookie=A)
    S-->>C: 50 entries + cookie B
    C->>S: Continue same search + cookie B
    S-->>C: Subsequent batches...
    C->>S: Search + final cookie
    S-->>C: Final page + empty cookie
```

**What is a cookie?** It is an octet string issued by the server to continue a paginated search sequence. The client must treat the cookie as **opaque**: do not decode it, increment it, modify it, treat it as an offset, or use it in place of a DN.

Key rules from [RFC 2696](https://www.rfc-editor.org/rfc/rfc2696.html):

- The first round trip sends an empty cookie and a positive `pageSize`. The server returns a batch of entries and a cookie in the response control.
- Subsequent round trips keep the exact same **base DN, filter, scope, requested attributes, and remaining search parameters**, except for the message ID, cookie, and (if needed) page size; use the **latest cookie** received.
- An **empty cookie in the response** means the end of the result set has been reached. Do not try to reuse a cookie from a completed sequence.
- The `size` field in the *response control* **may only be an estimate of the total number of entries**, or `0` when the server does not provide an estimate. Do not rely on it to calculate an exact `totalPages`.
- If the server does not support the control, it may return `unsupportedCriticalExtension` when the control is marked *critical*, or ignore the control when non-critical. You should verify directory support.
- If a query's `sizeLimit` is less than or equal to `pageSize`, the RFC allows the server to ignore the paging control because the limit can be satisfied in a single response. **Do not set `countLimit=50` hoping to fetch multiple pages of 50 entries**.

### Ordering, Consistency, and Jumping to "Page N"

RFC 2696 is designed for **sequential traversal**, rather than providing arbitrary offsets like SQL `OFFSET 200 LIMIT 50`. You cannot derive "page 5" by multiplying `pageSize × 4` and sending a fabricated cookie. Jumping to a specific page or ensuring stable sorting requires checking whether the LDAP server additionally supports server-side sort/VLV; those are separate controls with their own limitations and support matrix.

If entries are added, modified, or deleted during traversal, results across batches may contain duplicates or omissions. For data synchronization requiring high consistency, design checkpointing/idempotency based on DN or a stable identifier, handle concurrent modifications, and use an appropriate directory synchronization mechanism when supported by the server.

## 4. Example 1 — Limiting Results with `LdapQueryBuilder`

The following snippet illustrates **a bounded query**, not a page-fetching API:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import java.util.List;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

public final class PersonLookup {

    private final LdapTemplate ldapTemplate;

    public PersonLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findAtMost20Names(String surname) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .countLimit(20)
                .where("objectClass").is("inetOrgPerson")
                .and("sn").is(surname);

        return ldapTemplate.search(
                ldapQuery,
                attributes -> (String) attributes.get("cn").get()
        );
    }
}
```

**Explanation:**

- `base("ou=people")` is the search DN relative to `spring.ldap.base` if the application has configured a base DN. For example, `spring.ldap.base=dc=example,dc=org`.
- `where(...).is(surname)` uses the query builder to safely **escape filter values**. Never write `"(sn=" + surname + ")"` because user input can cause LDAP filter injection.
- `countLimit(20)` sets the limit for **this single search**. The method returns a single `List`; there is no response cookie or "next page" parameter.
- This is the right approach for an autocomplete screen suggesting at most 20 results. From a result of 20 entries, you cannot conclude that the directory has exactly 20 entries.

Depending on the server and size limit policy, a truncated search may be accompanied by a size limit error. Spring LDAP provides configuration to handle `SizeLimitExceededException`; keep in mind that ignoring the exception does not turn truncated results into a complete dataset.

## 5. Example 2 — True Pagination with `LdapTemplate` and Controls

Below is an example **for Spring LDAP 4.1 and later**, using `PagedResultsControlExchangeDirContextProcessor`. This API wraps the request/response controls and tracks the cookie via `hasMore()`.

```java
import java.util.List;
import java.util.function.Consumer;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;

public final class PeoplePagedReader {

    // Consumer must process/write data immediately to keep memory usage bounded by page size.
    public void forEachPage(
            ContextSource contextSource,
            int pageSize,
            Consumer<List<String>> consumePage
    ) {
        if (pageSize < 1 || pageSize > 200) {
            throw new IllegalArgumentException("pageSize must be between 1 and 200");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"cn"});
        // Do not set countLimit(pageSize):
        // count limit is a search limit, not a page limit.

        var paging =
                new PagedResultsControlExchangeDirContextProcessor(pageSize);

        SingleContextSource.doWithSingleContext(
                contextSource,
                operations -> {
                    do {
                        List<String> page = operations.search(
                                "ou=people",
                                "(objectClass=inetOrgPerson)",
                                controls,
                                (AttributesMapper<String>) attributes ->
                                        (String) attributes.get("cn").get(),
                                paging
                        );

                        consumePage.accept(page);
                    } while (paging.hasMore());
                    return null;
                }
        );
    }
}
```

Usage example, assuming `contextSource` is a bean configured by Spring Boot/Spring LDAP to connect to the LDAP server:

```java
PeoplePagedReader reader = new PeoplePagedReader();

reader.forEachPage(
        contextSource,
        50,
        names -> names.forEach(System.out::println)
);
```

**Why is this code pagination?**

1. `PagedResultsControlExchangeDirContextProcessor` attaches the paged results control to each LDAP search and receives the response control containing the cookie.
2. `operations.search(...)` fetches only one batch of entries per call (the actual number also depends on the server).
3. `paging.hasMore()` checks the response cookie to determine whether another round trip is needed.
4. `SingleContextSource.doWithSingleContext(...)` ensures all round trips use **the same physical LDAP connection** within the callback lifecycle. This is critical because cookies can become invalid if a different connection is used on each call.
5. `consumePage.accept(page)` processes each page and releases the reference to the processed page. The example does not accumulate all 237 entries in memory; if the consumer stores every page itself, the memory benefit is lost.

**Prerequisites:** The directory must support the Simple Paged Results Control; `ContextSource` must produce an `LdapContext` that supports LDAP controls (typically `LdapContextSource`). The example code processes all pages in **one synchronous sequence**. An HTTP request on a web page and an LDAP paging round trip are two different scopes; do not blindly return the LDAP cookie to the client for arbitrary reuse across HTTP requests.

### When Using Spring LDAP 3.3 or 4.0

The API names **differ by version**: older releases use `PagedResultsDirContextProcessor` (and `PagedResultsCookie` when controlling continuation); starting in Spring LDAP **4.1+**, the new API is `PagedResultsControlExchangeDirContextProcessor` and the older class is deprecated. Use the example matching the Spring Boot/Spring LDAP branch your project runs; do not copy 4.1+ imports directly into an application running 3.3.

Official documentation: [Processing the DirContext — Paged Search Results](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html), [`PagedResultsControlExchangeDirContextProcessor` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html).

## 6. Why Doesn't `LdapRepository` Have JPA-Style Pagination?

Spring Data LDAP provides `LdapRepository` to manage Java entities mapped from LDAP entries (e.g., `@Entry` entities with a DN as `@Id`), supporting CRUD and schema-compatible attribute queries.

However, the dedicated documentation for **Spring LDAP repositories** explicitly states that **paging and sorting are not supported through repositories** due to the nature of LDAP. Therefore, do not mechanically apply general Spring Data JPA examples such as:

```java
// Pattern from other data stores, DO NOT assume this works with an LDAP repository:
Page<Person> findBySn(String sn, Pageable pageable);
```

Having `Pageable`/`Page` in general Spring Data documentation does not mean every module can implement them. When you must traverse many entries page by page through the LDAP server, use a lower-level API such as `LdapTemplate` with a paging control and continue using repositories for appropriate CRUD operations.

Reference: [Spring LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html).

## 7. Limits That Still Apply When Using Paging

### 7.1. Server Policies

Page size is a **requested suggestion**, not an entitlement to unlimited data reading. The server can enforce quotas, size limits, time limits, entry access permissions, or limits on the number of concurrent open paged searches. Some directories do not support the control or have specific limiting behaviors.

Do not treat pagination as a way to bypass `MaxPageSize` or any directory administrator restriction. Always check control support, bind permissions, server policies, and actual responses.

### 7.2. Cookies Live Within a Specific Session

A cookie is not an indefinitely stable pagination token. The server may expire search state; cookies may also be connection-bound. If you want to build a "Load more" REST API, design a session retention mechanism or continuation strategy compatible with your directory; test timeouts, node failovers, access permissions, and never expose cookies in logs.

If the application aborts mid-way, manage canceling the search sequence/closing connections and related resources. RFC 2696 specifies terminating early by sending a request with `pageSize=0` and the last cookie; exact handling depends on the API and server.

### 7.3. Not a Replacement for Good Filters

For queries looking up users by `uid` or `mail`, choose an **appropriate search base**, a clear filter, the necessary scope (ONELEVEL or SUBTREE), and only the attributes you need to retrieve. Pagination only controls how data is returned; it does not automatically make a directory-wide scan filter lightweight.

Always use a query builder or safe filter encoder when accepting user input. Consider LDAPS/StartTLS, a read-only bind account for search functionality, and avoid logging sensitive information.

## 8. Common Errors

| Symptom | What to check first? | How to fix |
| --- | --- | --- |
| Set `countLimit(50)` but there is no "page 2" | No paging control and cookie | Switch to RFC 2696 control with `LdapTemplate` |
| Always see only one batch even though entries remain | Server ignores/does not support control; inappropriate `countLimit`; results actually exhausted | Check supported controls, search controls, and response cookie |
| Second round trip reports invalid cookie or server refuses continuation | Different connection, changed filter/base DN, stale or expired cookie | Keep the same connection and query, use the latest cookie |
| Code using `PagedResultsControlExchangeDirContextProcessor` fails to compile | Spring LDAP is on a branch below 4.1 | Check the dependency tree, use the API corresponding to your version |
| Application hangs when searching many entries | Overly broad filter, missing index, overloaded server, or slow consumer | Limit page size, optimize filter/search base, process pages sequentially and measure timing |
| Estimated total pages mismatch or duplicate entries across batches | Server only returns an estimate; directory changed during traversal | Do not depend on exact total; sync by stable identifier and handle duplicates |
| Query returns fewer entries than expected | ACL, base DN/scope/filter, `objectClass` schema, size/time limit | Inspect server and data instead of only adjusting page size |

## 9. Verification Exercise with a Test Directory

Using an embedded LDAP or test directory with sufficient permissions, create **12 `inetOrgPerson` entries** under `ou=people,dc=example,dc=org` (entries need `cn`, `sn`, and a schema-valid DN). Then:

1. Run a regular query with `countLimit(5)`. Observe the number of entries received and check whether there is a **continuation cookie**.
2. Run a paged search with `pageSize=5` and **do not set `countLimit`**. Expect three batches of **5, 5, 2** entries if the server supports the control and the dataset is unchanged.
3. After each batch, record the **entry count**, `hasMore()` status, and the list of DNs/`uid`s (do not log sensitive data). Verify there are 12 unique DNs in total.
4. Try repeating with a server that does not support paged control or switching connections between batches to observe errors. Only perform this in a test environment.
5. Add/delete an entry during traversal and observe whether the results remain consistent. This scenario demonstrates that paging **is not equivalent to a snapshot**.

**Self-assessment question:** A search with `countLimit(100)` returns 100 entries. Can you conclude the total number of accounts is 100? Can you fetch the 101st entry simply by calling the query again with the same parameters?  
**Answer:** You cannot conclude the total is 100. Calling the query again does not provide a starting position after the 100th entry; to traverse further, you need a paging control mechanism or a differently designed query strategy.

## 10. Checklist for Choosing the Right Mechanism

- [ ] Only need **at most N** entries (autocomplete, sample selection): use `countLimit(N)`, accepting there is no cursor.
- [ ] Need to traverse **the full result set in batches**: use RFC 2696 paged results control via `LdapTemplate` if the directory supports it.
- [ ] Kept filter, base DN, and search scope stable, used the **latest cookie**, and ensured **the same connection** when continuing.
- [ ] Did not mix a small `countLimit` with page size expecting to still traverse all entries.
- [ ] Accounted for server limits, access permissions, timeouts, changing data, and the possibility of no exact total count.
- [ ] Checked the Spring LDAP version before choosing the control API.
- [ ] Built safe filters for user input; for large datasets, the consumer does not retain all pages in RAM.

## References

- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696.html)
- [Spring LDAP — Advanced LDAP Queries (`countLimit` / `timeLimit`)](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP — Processing the `DirContext`, Paged Search Results](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [Spring LDAP — PagedResultsControlExchangeDirContextProcessor API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html)
- [Spring LDAP — Repositories (paging/sorting notes)](https://docs.spring.io/spring-ldap/reference/repositories.html)
