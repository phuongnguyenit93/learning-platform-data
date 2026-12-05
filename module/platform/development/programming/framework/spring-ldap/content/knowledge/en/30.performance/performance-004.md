# Result Limits and Large Dataset Pagination in Spring LDAP

An LDAP search returning a handful of entries is usually straightforward to handle. Problems arise when the application needs to display tens of thousands of accounts, traverse an entire directory to synchronize data, or read a group list with a very large membership. Calling one broad `search` and holding all results in memory can hit LDAP server limits, timeouts, network bandwidth constraints, and JVM heap pressure.

In the **Performance** chapter of **SPRING_LDAP**, this lesson covers two related techniques that serve different goals:

1. **Result limits:** bounding the entry count and execution time of a search when the business logic only needs a subset of results.
2. **Pagination:** fetching chunks of a large dataset sequentially when the business logic genuinely needs to iterate through all entries or multiple pages.

You will practice with `LdapQueryBuilder`, `LdapTemplate`, `SearchControls`, and `PagedResultsDirContextProcessor`; understand LDAP Simple Paged Results, cookies, connections/contexts, sorting, server limits, error handling, and how to measure performance. Spring LDAP's `LdapClient` or ODM APIs still rest on the same LDAP concepts: changing the API does not remove server limits or alter the pagination protocol.

## 1. Why shouldn't you fetch the entire list in one go?

Consider a system with a hypothetical directory tree:

```text
dc=example,dc=org
├── ou=people
│   ├── ou=engineering
│   ├── ou=sales
│   └── ou=operations
├── ou=groups
└── ou=system
```

The application uses `LdapContextSource` with base `dc=example,dc=org`. A query like the following can be very expensive:

```ldap
Base:   ou=people,dc=example,dc=org
Scope:  SUBTREE
Filter: (objectClass=inetOrgPerson)
Attrs:  *
```

With 120,000 users, this query risks creating load across multiple layers:

- **LDAP server:** identifying candidates, checking ACLs, reading attributes, maintaining query state, and building responses.
- **Network/TLS:** transferring a huge volume of entries and attributes, including fields the screen never uses.
- **JNDI/Spring LDAP:** decoding results, instantiating `Attributes`/Java objects, and mapping entries into DTOs or ODM entities.
- **Heap and GC:** retaining large lists and abundant binary/multi-valued data, causing memory pressure and GC pauses.
- **Operations:** multiple clients scanning the directory simultaneously can degrade login, lookup, or write latency for other applications.

**Even if a search matches 120,000 entries, the server will not necessarily allow downloading them all.** LDAP servers commonly enforce limits such as maximum entry count, search duration, and query resources. These limits can depend on the server, account, permissions, query type, and administrative configuration. For example, a server may return partial results alongside `sizeLimitExceeded`.

The optimization mindset is: determine the dataset actually needed, configure a selective base DN and filter, fetch only relevant attributes, and then choose **limiting** or **pagination** based on business requirements.

## 2. Distinguishing limits, paging, and streaming

| Technique | Purpose | Follow-up query | When to use |
| --- | --- | --- | --- |
| **Size/count limit** | Receive at most N entries for one search | No automatic next-page mechanism | Search suggestions, existence checks, first page when the rest is not needed |
| **Time limit** | Prevent a search from running too long on server/client per context config | No cookie or automatic resume | Resource control, protecting application deadlines |
| **LDAP Simple Paged Results** | Read multiple chunks of the same logical search | Uses a server-returned cookie | Large lists or sync batches, if supported by server |
| **Streaming/per-page processing** | Avoid accumulating all pages in heap | Iterates pages and processes immediately | Exports, batch processing, large syncs |
| **Incremental sync** | Fetch only entries changed since last run | Depends on server-supported mechanism | Large-scale periodic sync; avoid full scans every time |

**Result limits are not pagination.** `countLimit(100)` only caps how many results can be returned; it stores no state to fetch entry 101. Conversely, a valid pagination cookie represents continuation state on the LDAP server, not a SQL-style `OFFSET 100` page number.

### Illustrating a multi-page read flow

```mermaid
sequenceDiagram
    participant App as Spring LDAP client
    participant Dir as LDAP server
    App->>Dir: Search + PagedResultsControl(size=200, cookie=empty)
    Dir-->>App: Up to 200 entries + cookie A
    App->>Dir: Same search + PagedResultsControl(size=200, cookie A)
    Dir-->>App: Up to 200 entries + cookie B
    App->>Dir: Same search + PagedResultsControl(size=200, cookie B)
    Dir-->>App: Final page + empty cookie
    Note over App,Dir: Empty cookie signals the end of a paging sequence
```

The number of entries on a page may be fewer than the requested page size; a value of 200 is a target page size, not a guarantee that the server always returns exactly 200. The server may reject the request or enforce a different limit per its configuration.

## 3. Size limit: bounding entries in a single search

An LDAP `SearchRequest` has a `sizeLimit` field to cap returned entries. In Spring LDAP, this limit can be expressed via `LdapQueryBuilder.countLimit(...)`:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record PersonSummary(String uid, String name) {}

class PersonSearchService {
    private final LdapTemplate ldapTemplate;

    PersonSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<PersonSummary> findSuggestions(String prefix) {
        if (prefix == null || prefix.length() < 3) {
            throw new IllegalArgumentException("At least 3 characters are required");
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn")
            .countLimit(25)
            .timeLimit(1500)
            .where("uid").like(prefix + "*");

        return ldapTemplate.search(query,
            (AttributesMapper<PersonSummary>) attrs -> new PersonSummary(
                first(attrs, "uid"),
                first(attrs, "cn")
            )
        );
    }

    private static String first(Attributes attrs, String name)
            throws NamingException {
        Attribute value = attrs.get(name);
        return value == null || value.size() == 0
            ? null : String.valueOf(value.get());
    }
}
```

This example is for an autocomplete feature: the application **intentionally displays only a bounded number of results**. `countLimit(25)` does not turn the query into "page 1"; if users need to browse further, you need a paging mechanism or a different search contract. The `uid` prefix must still align with product requirements and directory server indexes. `.like(prefix + "*")` intentionally uses a substring expression; validate input data and verify the escaping behavior of your Spring LDAP version. For exact identifier lookups, prefer `.where("uid").is(uid)`.

If the directory server enforces a `max size limit` lower than the client's requested value, the application cannot raise that limit from Spring LDAP. Results may arrive with the LDAP result code `sizeLimitExceeded`, which JNDI typically translates into an exception. **Do not catch this exception and silently treat the list as complete.**

### 3.1. `SearchControls.setCountLimit`

With the lower-level JNDI API, you can specify the same limit:

```java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn"});
controls.setCountLimit(25);
controls.setTimeLimit(1500);
```

Use `controls` with the `LdapTemplate.search(base, filter, controls, mapper)` overload when the codebase already uses this API. `setCountLimit(0)` indicates no client-side limit in JNDI, **which does not mean the server will allow an unlimited count**.

### 3.2. When limits are appropriate

- Autocomplete showing only 10–25 suggestions with a notice that results are truncated.
- Verification queries checking whether an identifier matches; a limit of 2 entries can help detect violated uniqueness assumptions.
- Technical support tools fetching a few sample records to test a filter.

In these cases, the UI should explicitly state "Showing up to 25 results", "Refine your search", or an equivalent notice. Do not apply a limit and display "25 people total" if more matching entries exist.

**Result ordering is not guaranteed without an appropriate sorting mechanism.** Limiting to 25 entries does not mean "the first 25 people alphabetically", "the 25 newest users", or "the 25 most relevant results".

## 4. Time limits, deadlines, and server limits

Three kinds of timeouts/limits are frequently confused:

| Setting | Layer affected | Meaning |
| --- | --- | --- |
| `LdapQueryBuilder.timeLimit(ms)` or `SearchControls.setTimeLimit(ms)` | Search via Spring LDAP/JNDI | Requests a search processing time limit; server may enforce its own limit |
| `com.sun.jndi.ldap.connect.timeout` | JNDI provider | Connection establishment timeout; may also apply to connection borrow waits depending on provider/pooling |
| `com.sun.jndi.ldap.read.timeout` | JNDI provider | Network response read timeout |
| API/request deadline | Application | Time budget **for the entire flow**, including multiple pages, mapping, and other operations |
| Server-side max search time | Directory server | Administrative policy; can be lower than the client's requested limit |

For example, a single page taking at most 2 seconds does not mean 500 pages will finish within 2 seconds. Traversing the whole set can still take minutes, so batch jobs must have an **overall deadline**, cancellation mechanism, page count cap, and progress reporting.

When time expires, the directory server may return `timeLimitExceeded`; the client may hit a read timeout or a separate I/O error. Distinguish network errors, server limit errors, insufficient permissions, invalid cookies, and mapping errors. Never automatically treat a list truncated by a timeout as complete data.

## 5. LDAP Simple Paged Results (RFC 2696)

**Simple Paged Results** is an *LDAP control* that splits search results into pages. In RFC 2696, the client sends:

- `size`: desired page size (entry count).
- `cookie`: an opaque byte sequence returned by the server from the previous page; the first page uses an empty cookie.

The server returns:

- Entries belonging to the current page.
- A response control with `size` estimating total entries if provided by the server; this value is not necessarily exact and may be 0 when unknown.
- A cookie to fetch the next page. An **empty cookie** signals completion.

The cookie is an **opaque token**: the application only stores/forwards it verbatim—never decode, modify, sort, increment, or infer a "page number" from it. It may depend on server-side search state and connection lifecycle; do not assume it can be reused after a server restart, load balancer backend switch, or hours later when a user returns.

Subsequent requests must remain consistent across **base, scope, filter, attribute list, and related search controls**. Changing the filter or sort order between pages means results no longer belong to the same logical search.

### Does pagination bypass size limits?

Typically, LDAP servers support paged results so clients can read a large dataset across multiple smaller responses, even if the server enforces an entry limit on a single unpaged search. However, **it is not a mechanism to bypass all limits**:

- The server may not support the control, reject the request, cap the page size, or cap total work.
- Time, ACLs, unindexed filters, and server resources still govern the full traversal.
- Each page incurs another round trip and traversal state.
- Some servers impose specific limits on paging cookies, huge group attributes, or maximum result counts.
- When the server returns an error, the client must determine how many pages were processed and whether resuming is allowed.

Therefore, confirm RFC 2696 support in the documentation and configuration of your target directory server; do not hardcode one default page size across OpenLDAP, Active Directory, or other products.

## 6. Using `PagedResultsDirContextProcessor` in Spring LDAP

Spring LDAP provides `PagedResultsDirContextProcessor` to manage request/response controls and cookies. With `LdapTemplate.search`, pass the processor to an overload accepting `DirContextProcessor`.

Example of **reading one page** with a service account authorized to read the list:

```java
import java.util.List;
import org.springframework.ldap.control.PagedResultsCookie;
import org.springframework.ldap.control.PagedResultsDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

// Inside a service with injected ldapTemplate:
int pageSize = 200;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid", "cn", "mail")
    .where("objectClass").is("inetOrgPerson");

PagedResultsDirContextProcessor pageControl =
    new PagedResultsDirContextProcessor(pageSize);

List<String> firstPage = ldapTemplate.search(
    query,
    (AttributesMapper<String>) attrs ->
        attrs.get("uid") == null
            ? "" : String.valueOf(attrs.get("uid").get()),
    pageControl
);

PagedResultsCookie nextCookie = pageControl.getCookie();
boolean morePages = pageControl.hasMore();
```

This snippet illustrates fetching **one page** and its cookie. In production, check exception handling, required `uid` values, access permissions, timeouts, and sorting requirements; do not use an empty string in place of a missing identifier in critical business flows.

### 6.1. Iterating multiple pages on the same context

In some directory servers/deployments, the cookie and paged search state are tied to the **same LDAP connection**. Calling a fresh `LdapTemplate.search(...)` may cause Spring LDAP to borrow a different context from the pool; if the server binds cookies to the original connection, the next page can fail or produce unexpected results.

Spring LDAP offers `SingleContextSource` to execute multiple calls using a single context within a callback scope. The following pattern keeps the same context for a traversal, processes each batch immediately, and avoids retaining all results:

```java
import java.util.List;
import java.util.function.Consumer;
import org.springframework.ldap.control.PagedResultsDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.support.SingleContextSource;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

class PagedDirectoryReader {
    private static final int PAGE_SIZE = 200;
    private final ContextSource contextSource;

    PagedDirectoryReader(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    void forEachPeoplePage(Consumer<List<String>> onPage) {
        SingleContextSource.doWithSingleContext(
            contextSource,
            (LdapOperations operations) -> {
                LdapQuery query = LdapQueryBuilder.query()
                    .base("ou=people")
                    .searchScope(SearchScope.SUBTREE)
                    .attributes("uid")
                    .where("objectClass").is("inetOrgPerson");

                PagedResultsDirContextProcessor paging =
                    new PagedResultsDirContextProcessor(PAGE_SIZE);

                do {
                    List<String> batch = operations.search(
                        query,
                        (AttributesMapper<String>) attrs ->
                            attrs.get("uid") == null
                                ? "" : String.valueOf(attrs.get("uid").get()),
                        paging
                    );
                    onPage.accept(batch); // Process/write each page without accumulating everything in heap.

                    if (!paging.hasMore()) {
                        break;
                    }
                    paging = new PagedResultsDirContextProcessor(
                        PAGE_SIZE, paging.getCookie()
                    );
                } while (true);

                return null;
            }
        );
    }
}
```

**API note:** package names and overloads can vary across Spring LDAP release lines; during integration, check `LdapOperations.search`, `SingleContextSource`, and `PagedResultsDirContextProcessor` for your project's exact library version. This example illustrates **one context, multiple search calls, consecutive cookies**. The `onPage` callback must process batches synchronously within a time bound and must not spawn asynchronous tasks holding references to the context after the callback returns.

Operational implications:

- A very long scan holds a context/connection for a long time, putting pressure on the pool. Limit batch length, concurrency, and connection hold duration.
- For user authentication flows, never reuse a connection bound with a service account as proof of user password verification. List pagination should use a context matching the caller's identity/ACL.
- A cookie is meaningful only within **the same logical search**. When retrying after a mid-scan failure, follow server behavior: some allow resuming, while others require restarting and handling duplicates.
- Streaming batch by batch reduces heap usage, but does not eliminate total round trips, entries read, or server load.

### 6.2. Why not use `countLimit(pageSize)` to step page by page?

Some developers try calling `countLimit(200)` twice expecting the second call to return entries 201–400. LDAP keeps no cursor between normal searches. Two identical queries can return the exact same entries, or entries in a different order without sorting. **Paging requires the control and cookie**, not repeating queries with a size limit.

When using Simple Paged Results, choose search limits carefully so they do not accidentally truncate individual pages or terminate the search prematurely; test specifically against your provider and server since size/time limit enforcement varies.

## 7. Pagination in end-user APIs

A web API like `GET /directory/users?page=3` implies the application can jump straight to any page. However, Simple Paged Results **does not support direct OFFSET**: retrieving page 3 usually requires the cookie from after page 2. Cookies may be tied to server state and are unsuitable as long-lived tokens.

There are two common design patterns:

| Goal | Recommended design | Points to watch |
| --- | --- | --- |
| Sequential "Load more" pages | Backend-managed continuation token wrapping the cookie while valid | Limit lifetime; retain session/connection state if required by server |
| Batch sync/export | Traverse all pages in one job, processing each batch immediately | Cap concurrency and total timeout; checkpoint where a suitable sync mechanism exists |
| UI jumping to page 57 | Consider a dedicated backend index/cache or server-supported ordered browsing | LDAP paged results have no standard offset or random jump |
| Search with few results | Pagination not necessarily needed | Reasonable limit, specific filter, and truncated-results notice |

Do not hand raw LDAP cookies directly to untrusted clients without state-protection design: cookies can expose server internals, be tampered with or swapped across users, or be replayed after expiration. If a browser token is needed, the backend should issue an **opaque token bound to the user, query, permissions, and expiration**, verifying integrity and bounding access size/pages. This is an application design choice, not default Spring LDAP behavior.

### 7.1. Cookies and closing a paging session

Per RFC 2696, a cookie can be sent in a subsequent request with page size 0 to abandon a paged-results sequence when no longer continuing. Proper context closing/release is still necessary. Exact mechanics depend on API support and the server; do not assume dropping the cookie makes the server immediately free all state. Set deadlines to prevent users from opening page 1 and leaving sessions alive indefinitely.

## 8. Result ordering, changing entries, and consistency

Standard LDAP searches **do not guarantee global result ordering**. If the UI requires "sorted by name ascending" or a job expects reproducibility, use an appropriate server-side sorting mechanism such as **Server Side Sorting** (RFC 2891) when supported by the server. Sorting *each* page independently in Java does not produce global ordering across pages.

Even with sorting, data mutations during pagination can cause:

- New entries appearing or entries being deleted between pages.
- Entries being renamed/moved to another OU within the search scope.
- Attributes used for sorting changing, shifting relative positions.
- Entries being processed twice or skipped depending on how the server implements paging/sorting.

RFC 2696 **does not inherently provide snapshot isolation**. Do not treat "exhausted the cookie" as proof that the list reflects a point-in-time snapshot.

If the use case is **accurate identity synchronization**, identify consistency requirements and directory server mechanisms: change logs, incremental sync, sync cookies, DirSync, or equivalent tools where supported. For full scans, use stable entry identifiers and idempotent/dedup processing where appropriate; verify `entryUUID`, `objectGUID`, or vendor attributes in the real schema and check read permissions.

### Example of a long scan

Suppose there are 120,000 users and a page size of 200:

```text
Ideal page count ≈ 120,000 / 200 = 600 pages

Assuming each page takes 30 ms of network and processing:
600 × 30 ms = 18 seconds (excluding variance and downstream writes)
```

This is purely illustrative math. With a page size of 20, page count rises to roughly 6,000 and round-trip overhead can become huge. With a page size of 5,000, a single page can consume significant memory, run slowly, or hit server limits. There is no single optimal page size for every system.

## 9. Choosing page size by workload

| Page size | Benefits | Risks to measure |
| --- | --- | --- |
| Small (e.g., 50) | Lightweight batches, fast initial response, low memory | Many round trips, cookie/control overhead |
| Medium (e.g., 200–500) | Balances round trips and batch size | Depends on attribute sizes and server |
| Large (e.g., 1,000+) | Fewer pages if server permits | Higher bandwidth/memory, higher per-page p95, server limits |

These numbers are **starting points for testing**, not product-wide defaults. If each entry carries a `jpegPhoto` of several hundred KiB, 200 entries may already be too large. Prioritize returning attributes like `uid`, `cn`, `mail` and exclude photos/certificates when unused.

To choose, evaluate together:

1. **Entry size after projection:** average bytes, p95 payload size, binary and multi-valued fields.
2. **Network latency:** RTT, distance between application and LDAP server, TLS.
3. **Server limits:** allowed page size, concurrent paged searches, state retention time.
4. **Pool and threads:** how long a scan holds a connection and whether it starves login requests.
5. **Downstream:** whether databases/queues can keep up with each batch, with backpressure and checkpoints.
6. **Business objective:** whether fast first-page delivery or meeting a batch job deadline matters most.

For exporting 120,000 people, never collect every `List<Person>` in memory before writing to a file. Process/write page by page and release each batch; limit concurrent jobs. On failure, perform bounded retries with backoff, and understand consistency semantics before choosing between cookie resume and full restart.

## 10. Testing edge cases and failure modes of paged search

A pagination implementation must be tested beyond "two pages both succeed".

| Case | What to verify |
| --- | --- |
| Total entries equals 0 | Terminates cleanly, empty cookie / no next page |
| Total entries less than page size | Single page, no infinite loop |
| Total entries equals page size | Do not rely on `batch.size() < pageSize` to stop; rely on response cookie |
| Total entries equals page size + 1 | Last entry is returned completely, nothing missed |
| Server returns fewer entries than page size while cookie remains | Continue based on cookie, do not guess from batch length |
| Expired/invalid cookie | Clear error reporting, restart if appropriate, dedup strategy |
| Connection lost mid-scan | Verify server and protocol behavior; do not blindly reuse cookie on a new context |
| Filter, base, or sort changed | Start a new logical search, never reuse old cookie |
| Server lacks paging control support | Detect `unavailableCriticalExtension` or corresponding error; clear fallback handling |
| `sizeLimitExceeded`/`timeLimitExceeded` | Never treat data received before the error as complete |
| Entry modified between pages | Document consistency behavior, verify idempotency rules |
| Missing attribute read permission | DTO handles missing field or permission error; do not equate with empty value |

**Avoid infinite loops:** continue only while the server signals a remaining cookie; enforce a total deadline, a sensible maximum page/entry limit, and monitor cookie state. Never infer more pages solely because the previous page contained a full 200 entries.

## 11. Measuring performance and system load

### 11.1. Metrics to collect

| Metric | Meaning |
| --- | --- |
| `ldap.search.page.duration` (p50/p95/p99) | Duration of each page; distinguish from full scan duration |
| `ldap.search.scan.duration` | Duration from the first page until cookie exhaustion |
| Entries/page and total entries | Page size efficiency and result completeness check |
| Bytes/page | Effect of returning attributes, network, and TLS |
| Page count + search request count | Overhead from excessive pages |
| Pool wait, active/idle, connect/bind | Whether context contention or connection switches occur during scan |
| Timeout/size-limit/cookie errors | Stability and suitability of limits |
| Heap allocation/GC | Whether large batches or result accumulation pressure memory |
| Server CPU, search time, index/candidates | Whether server is scanning many entries or overloaded |

Looking solely at **per-page** p95 can be misleading: 1,000 pages × 30 ms can still make a job very long. Report both **total scan completion time** and success rate, while counting entries actually processed.

Never write raw cookies, full DNs, filters containing personal data, or credentials into logs/metric labels. Use stable labels like `operation=peopleExport`, `pageSize=200`, and `result=success/error`; never use individual user `uid` values as metric tags.

### 11.2. Repeatable benchmark scenario

1. **Select representative data:** e.g., 10,000 and 100,000 entries; multiple child OUs; small/multi-valued attributes; authorized test data.
2. **Keep logical search constant:** base, scope, filter, returning attributes, service account, and permissions.
3. **Test three page sizes:** e.g., 50, 200, 500 under low load and concurrent load; warm up JVM, connections/TLS, and server caches.
4. **Measure client and server:** total scan time, page count, bytes, p95/p99, CPU, pool wait, GC, and errors.
5. **Compare outputs:** required entry/result counts, no abnormal duplicates, proper missing-field handling, and required consistency.
6. **Test controlled failures:** disconnect mid-page, server size/time limits, deadline expiration, data mutations, and invalid cookies.
7. **Select configuration with evidence:** page size and concurrency meeting SLOs without starving logins or other searches.

The following table **only illustrates** how to evaluate trade-offs and is not a Spring LDAP benchmark:

| Page size | Pages for 100,000 entries (ideal) | Illustrative total time | Illustrative peak memory |
| ---: | ---: | ---: | ---: |
| 50 | 2,000 | 95 s | 25 MiB |
| 200 | 500 | 42 s | 40 MiB |
| 500 | 200 | 35 s | 95 MiB |

Do not pick 500 just because total time is lowest if the server enforces a smaller page size, memory exceeds limits, or login p99 degrades. In production, coordinate with directory administrators to decide limits, indexes, and concurrent load.

## 12. Hands-on exercise: large-scale user export

### Problem statement

A Spring LDAP application uses:

- URL `ldaps://directory.example.org:636` with verified TLS/certificates.
- `LdapContextSource` with base `dc=example,dc=org`, service account having only necessary read permissions.
- Users distributed across multiple child OUs under `ou=people`, approximately 80,000 entries.
- Needs to export `uid`, `cn`, `mail` to synchronize another system.
- LDAP server may support Simple Paged Results while capping entry counts for regular queries.

Design a page-by-page processing job:

```mermaid
flowchart TD
    A["Start export"] --> B["Prepare base, filter, attrs, page size"]
    B --> C["Open appropriate context and request first page"]
    C --> D["Receive batch + cookie"]
    D --> E["Validate and process batch idempotently"]
    E --> F{"Next cookie present?"}
    F -->|Yes| G{"Deadline/resources remaining?"}
    G -->|Yes| H["Send same search with cookie"]
    H --> D
    G -->|No| I["Stop with incomplete status"]
    F -->|No| J["Finish, verify entry count, and report"]
```

**Questions to answer:**

1. Why is `countLimit(500)` insufficient for exporting 80,000 entries?
2. With page size 200, roughly how many pages are expected? If the final page has fewer than 200 entries, which signal indicates completion?
3. Why should the job use one consistent context throughout the sequence if the server binds cookies to the connection?
4. How does the job avoid retaining all 80,000 entries on the heap?
5. What should be done when the server returns `sizeLimitExceeded`, `timeLimitExceeded`, or an invalid cookie?
6. Why cannot the export be claimed as a point-in-time snapshot solely because paging was used?
7. Which tests prove that projection and page size are both fast and lossless?

### Solution guide

- Question 1: a count limit stops one search without providing a continuation position; use RFC 2696 if supported by the directory and multiple-page traversal is required.
- Question 2: approximately `80,000 / 200 = 400` pages when the server returns a full 200 per page. Completion is determined by an **empty response cookie**, not batch length.
- Question 3: the server may hold state/cookies on the connection; a stable context preserves the sequence, though connection hold time must be bounded and pool usage monitored.
- Question 4: write downstream page by page, release each batch, and apply backpressure; do not accumulate a huge list inside the JVM.
- Question 5: distinguish server limits, timeouts, and network errors; abort with an incomplete status, retry boundedly, check cookie validity, and support restart/dedup.
- Question 6: entries can be modified, moved across OUs, or deleted/added between requests; paging does not guarantee a snapshot.
- Question 7: keep the search identical, compare valid identifier counts, inspect error/duplicate/missing rates, and measure total scan time, p95, pool wait, bytes, GC, and server load.

## 13. Implementation checklist

- [ ] Clearly separate **entry count limits** from **cookie-based pagination mechanisms**.
- [ ] Choose selective base DN, scope, filter/indexes, and fetch only needed attributes.
- [ ] Set size/time/read/connect limits and a deadline for the **entire** workflow.
- [ ] Verify server support for Simple Paged Results and practical limits.
- [ ] Use the response cookie to detect remaining pages; never rely on batch size.
- [ ] Keep the logical search identical; ensure context/connection aligns with server cookie policy.
- [ ] Avoid accumulating all entries; process batch by batch with backpressure control.
- [ ] Define retry/dedup policies for expired cookies, server failover, or concurrent data changes.
- [ ] Do not treat paging as snapshot isolation or proof of completeness when errors occur.
- [ ] Use standard sorting if order is required; never assume LDAP returns results in a fixed order.
- [ ] Maintain valid TLS, ACLs, separation of service bind and user bind, and cookie/token protection.
- [ ] Measure per-page p95/p99 **and** total scan duration; monitor server/pool impact.
- [ ] Test 0 entries, exact page size, page size + 1, empty cookie, timeouts, and mutating data.

## References

- [RFC 2696 – LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): request/response control structure, cookies, termination conditions, and sequence abandonment.
- [RFC 4511 – LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `SearchRequest`, `sizeLimit`, `timeLimit`, `SearchResultEntry`, and result codes.
- [RFC 2891 – LDAP Control Extension for Server Side Sorting of Search Results](https://www.rfc-editor.org/rfc/rfc2891): sorting performed by the LDAP server.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `LdapQueryBuilder`, context sources, and advanced LDAP controls.
- [Spring LDAP API Documentation](https://docs.spring.io/spring-ldap/docs/current/api/): `PagedResultsDirContextProcessor`, `PagedResultsCookie`, and `SingleContextSource`.
- [Oracle JNDI Tutorial – Search Controls](https://docs.oracle.com/javase/jndi/tutorial/ldap/search/search.html): `SearchControls`, scope, returning attributes, and limits.
