# Page Size and Practical Server Limits

## Lesson Objectives

In **SPRING_LDAP**, a query searching for employees can match tens of thousands of entries. Calling `LdapTemplate.search()` and slicing a `List` in Java is not guaranteed to be efficient: the LDAP server may still have to transfer a huge amount of data over the network, the application consumes memory, and server **size/time limits** can still cause the query to fail. **Simple Paged Results** (RFC 2696) allows the client to request results page by page, yet **`pageSize` is only a requested batch size per response**, not a guarantee that the server will return that exact count or permit unbounded traversal.

This lesson belongs to the **Pagination and Sorting** chapter and focuses on the relationship between **page size**, **LDAP search controls**, **server administrative limits**, **paging cookies**, **connections**, **system load**, and **result ordering**. You will apply `ContextSource`, `LdapTemplate`/`LdapClient`, mappers, LDAP filters, TLS, pooling, and safe testing to design correct, production-ready directory-reading APIs.

By the end of this lesson, you will be able to:

1. Distinguish `pageSize`, `sizeLimit`, `timeLimit`, server resource/administrative limits, and API-level budgets.
2. Explain RFC 2696: request controls, response cookies, total entry estimates, and end-of-results signals.
3. Implement paged searches in Spring LDAP using `PagedResultsDirContextProcessor` (3.x/4.0) or `PagedResultsControlExchangeDirContextProcessor` (4.1+).
4. Explain why **the same LDAP connection** must be maintained across a page sequence per Spring LDAP guidance.
5. Choose and benchmark an appropriate `pageSize` instead of assuming "bigger is always faster".
6. Detect server limits, incomplete pages, expired cookies, unsupported queries, and masked errors.
7. Distinguish **paged results** from **sorting**, avoiding misconceptions about ordering and consistency when data mutates during traversal.

## 1. Scenario: A Large Directory

Suppose a directory has base `dc=example,dc=org` with roughly **12,000** employee entries under `ou=People`. One screen needs only `uid`, `cn`, and `mail`; the system also runs a daily job that synchronizes the entire directory.

Three non-equivalent approaches:

| Approach | How much data does the server send? | Assessment |
| --- | --- | --- |
| `search()` returns everything, then `subList(0, 100)` | May transfer far more than 100 entries before slicing | Not server-side pagination |
| Filter returns only 100 employees matching a narrow business condition | Only entries matching the filter and execution limits | Good when the requirement truly targets only that subset |
| **RFC 2696**: request pages of 100 entries using a cookie | Server splits result delivery into controlled search steps | Appropriate when many entries must be traversed |

**Arithmetic example:** if the server actually returns 100 entries per page and the result set remains unchanged, 12,000 entries take about **120 page fetches**. This is only an illustration; LDAP does not promise every page has 100 entries, does not guarantee immutable ordering, and may enforce limits or reject the sequence before the job finishes.

### 1.1. What Else Is in a SearchRequest Besides the Filter?

An LDAP search is more than `(objectClass=inetOrgPerson)`. It also includes:

| Component | Example | Impact |
| --- | --- | --- |
| Base DN | `ou=People` relative to `ContextSource.base` | Scopes the DIT |
| Scope | `SUBTREE` or `ONELEVEL` | Depth of search |
| Filter | `(&(objectClass=inetOrgPerson)(departmentNumber=42))` | Which entries are evaluated |
| Returned attributes | `uid`, `cn`, `mail` | Data returned per entry |
| `sizeLimit` | Total entry cap in the search request | May end with a size-limit error |
| `timeLimit` | Processing time limit for the search | May end with a time-limit error |
| Paged results control | Request page of 100 and cookie | Exchanges pages for one search |

Setting `pageSize=100` does **not** automatically cap the total entries of the entire job, force the server to permit full-tree searches, or replace filters/ACLs. To cap **total application work**, add `maxRows`, `maxPages`, deadlines, and access controls at the service layer.

## 2. Five Limits You Must Distinguish

| Limit | Who Controls It? | Where Is It Applied? | Example |
| --- | --- | --- | --- |
| **Requested page size** | Client in the RFC 2696 control | Desired entries in **one page** | `pageSize=100` |
| **Search size limit** | Client sends in SearchRequest; server may cap further | Maximum entries for the search operation under LDAP rules | `SearchControls.setCountLimit(200)` |
| **Server/admin size limit** | Directory administrator and server | Caps entry count / search volume | AD has LDAP policy `MaxPageSize` |
| **Search time limit** | SearchRequest and server policy | Allowed execution time for a search | `SearchControls.setTimeLimit(3000)` |
| **Application budget** | Service/API | Total pages, total entries, duration, and job resources | `maxPages=40`, `maxRows=4000` |

These are **distinct mechanisms** and cannot be substituted arbitrarily for one another. There are also **connection timeouts**, **read timeouts**, concurrency caps, connection limits, response size limits, memory budgets, and ACL policies. For instance, a 3-second search time limit does not mean the TCP connect timeout is also 3 seconds.

### 2.1. Page Size Is Not the Ceiling for the Entire Sequence

```text
pageSize=100
Page 1 -> may be 100 entries + continuation cookie
Page 2 -> may be 100 entries + continuation cookie
...
Page N -> may be fewer than 100 entries + empty cookie
```

**Do not infer "a page returned fewer than 100 entries, so we are done".** The termination signal under RFC 2696 is an **empty/absent continuation cookie** in the corresponding response control. In Spring LDAP, use `processor.hasMore()` rather than checking `page.size() < requestedPageSize`.

Conversely, **a page returning all 100 entries does not prove another page exists**. The cookie is the authoritative signal to inspect.

### 2.2. Client sizeLimit Can Make Paged Search Pointless

RFC 2696 specifies the case where `requested page size >= sizeLimit` of the SearchRequest: the server **should ignore the paging control** because the query can be satisfied in one page. Therefore, if you use:

```java
SearchControls controls = new SearchControls();
controls.setCountLimit(100);

// Simultaneously sending a paging request size=100 may cause the control
// to be ignored per the RFC; not a way to page through all data.
```

you should not expect to receive the first 100 entries plus a continuation cookie. For multi-page traversal jobs, typically keep `SearchControls.setCountLimit(0)` (meaning **no client-requested count limit** in JNDI), enforce a **separate application budget**, and let the server enforce its own administrative limits. **`0` does not mean unlimited on the LDAP server**.

Never raise `sizeLimit` arbitrarily to "bypass limits" set by administrators. If full dataset export is needed, design an authorized workflow and coordinate configuration with directory administrators.

### 2.3. Server Page Size Has No Universal Number

Microsoft Active Directory has an LDAP policy named **`MaxPageSize`** (often documented by Microsoft as defaulting to **1,000 entries**). That is an **AD policy**, not a rule in RFC 2696 saying "LDAP allows at most 1,000". Administrators can change the actual value, and servers like OpenLDAP, ApacheDS, or other directory services have their own policies.

Sending `pageSize=5000` to a server with a 1,000 policy does not guarantee receiving 5,000 entries: the server may cap it, reject it, or apply product-specific semantics. **Do not guess behavior from a setting name alone**; check the response, server documentation, and observed behavior.

### 2.4. Per-Page Time Is Different from Job Deadline

If a job loads 120 pages at an average of 400 ms per page, search time alone is around 48 seconds—excluding network overhead, mapping, processing, and retries; total runtime can be much higher. `setTimeLimit(3000)` on each SearchRequest does not guarantee the job finishes within 3 seconds.

To stop runaway jobs, enforce an **overall deadline** at the service layer (with compatible cancellation/timeouts), alongside per-request time limits and connection timeouts. Never mask a failure on page 119 by returning the first 118 pages as a complete result.

## 3. RFC 2696: Cookies and Result Count Information

Simple Paged Results uses the LDAP control with OID:

```text
1.2.840.113556.1.4.319
```

The request control contains `size` (desired entries in the page) and `cookie`. On the first call, the cookie is empty; each response processed for paging by the server includes a response control carrying a **new cookie** to continue or an **empty cookie** when results are exhausted.

```mermaid
sequenceDiagram
    participant C as Spring LDAP client
    participant S as LDAP server
    C->>S: Search + paged control(size=100, cookie=empty)
    S-->>C: Page 1 + response(cookie=C1)
    C->>S: Same search + cookie=C1
    S-->>C: Page 2 + response(cookie=C2)
    C->>S: Same search + cookie=C2
    S-->>C: Last page + response(cookie=empty)
```

### 3.1. A Cookie Is Not an Arithmetic Offset

A cookie is an **opaque value** issued by the server. Never increment a `pageNumber` variable and turn it into a cookie, never decode its contents to infer position, and never pass one query's cookie to a different filter/base/scope. A cookie may be tied to server/connection state and lifetime, not a permanent key for jumping to an arbitrary "page 42".

If an HTTP API needs a `nextToken`, use an **application-managed token** bound to a query fingerprint, user/tenant, expiry, and session policy. Never expose raw LDAP cookies indefinitely or promise continuation across arbitrary servers/connections. In Spring LDAP, the requirement for **the same underlying connection** also makes spanning one paging sequence across multiple HTTP requests substantially harder.

### 3.2. Total Result Size Is Only an Optional Estimate

The response control may include a **size estimate** field. RFC 2696 permits servers to return `0` when no estimate is available. In legacy Spring LDAP APIs, `PagedResultsDirContextProcessor.getResultSize()` returns only an **estimate**, not an exact count.

Do not build a UI claiming "Page 1/120 exact" when no reliable total count exists. For directories, showing **whether a next page exists** is usually sufficient. If a report requires an exact total, use a dedicated counting/analytics mechanism and account for its cost and consistency constraints.

### 3.3. Server Does Not Support or Ignores the Control

If the server does not support paged results, behavior also depends on the **criticality** flag. Per RFC 2696: if an unsupported control is marked critical, the server returns `unsupportedCriticalExtension`; if non-critical, the server may ignore the control. If application code mistakes an unpaged response for "page one", it may load too many entries or falsely mark completion.

In production, **verify support and inspect responses** with the real library/driver. When paging is unsupported, do not silently fall back to "fetch every entry and slice in Java". Return a meaningful error, apply a narrower filter, or use an administrator-approved strategy.

## 4. Spring LDAP and API Changes Across Versions

In Spring LDAP, request/response controls are handled through `DirContextProcessor`. **The processor class name changed in newer versions**:

| Spring LDAP Line | Typical API | Notes |
| --- | --- | --- |
| 3.x and 4.0 | `org.springframework.ldap.control.PagedResultsDirContextProcessor` | Provides `hasMore()`, `getCookie()`, `getResultSize()` |
| 4.1+ | `PagedResultsControlExchangeDirContextProcessor` | Newer API with `hasMore()`, built on `ControlExchange` |
| 4.1+ using legacy API | `PagedResultsDirContextProcessor` | Marked **deprecated** in current Javadoc |

Do not copy an import from an online snippet while ignoring your dependency version. **The primary example below targets Spring LDAP 4.1+**; section 4.3 shows how to adapt it to 3.x/4.0.

### 4.1. Why Is SingleContextSource Needed?

Spring LDAP's `LdapTemplate` normally acquires and closes/returns a context per call. However, a page sequence according to Spring LDAP documentation requires consecutive requests to share **the same LDAP connection** so the continuation cookie remains valid.

`SingleContextSource.doWithSingleContext(...)` establishes a scope in which `LdapOperations` reuses the same context/connection:

```text
SingleContextSource / single shared-connection scope
  ├── search page 1 -> cookie A
  ├── search page 2 -> cookie B
  ├── search page 3 -> cookie C
  └── search last page -> empty cookie
End of scope -> Spring closes/returns the context
```

This requirement is **especially critical when pooling or load balancing is present**. A cookie from connection/server A cannot be assumed valid on connection B. A shared pool does not guarantee successive calls acquire the exact same physical connection. Never hold a live `LdapContext` inside a singleton just to serve "next page" across arbitrary HTTP requests.

### 4.2. Complete Example: Bounded Paged Read, Spring LDAP 4.1+

The illustrative code below returns at most a **bounded volume of results** within one operation. It reuses the same connection, requests only required attributes, enforces page/row budgets, and **never returns partial data as if complete**.

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.support.SingleContextSource;
import org.springframework.ldap.core.ContextSource;

record PersonRow(String uid, String name, String email) {}

final class PagedPersonReader {
    private static final int PAGE_SIZE = 100;
    private static final int MAX_PAGES = 40;
    private static final int MAX_ROWS = 4_000;

    private final ContextSource contextSource;

    PagedPersonReader(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    List<PersonRow> readDepartment42() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
                new String[] {"uid", "cn", "mail"});
        controls.setCountLimit(0);   // No client-side size limit.
        controls.setTimeLimit(3_000); // Per-search limit, does not
                                      // replace an overall job deadline.

        var processor =
                new PagedResultsControlExchangeDirContextProcessor(
                        PAGE_SIZE);

        AttributesMapper<PersonRow> mapper = attrs ->
                new PersonRow(
                        required(attrs, "uid"),
                        required(attrs, "cn"),
                        optional(attrs, "mail"));

        return SingleContextSource.doWithSingleContext(
                contextSource,
                operations -> {
                    List<PersonRow> collected = new ArrayList<>();
                    int pages = 0;

                    do {
                        if (pages >= MAX_PAGES) {
                            throw new IllegalStateException(
                                    "Page budget exceeded");
                        }

                        List<PersonRow> page = operations.search(
                                "ou=People",
                                "(&(objectClass=inetOrgPerson)"
                                + "(departmentNumber=42))",
                                controls,
                                mapper,
                                processor);
                        pages++;

                        if (collected.size() + page.size() > MAX_ROWS) {
                            throw new IllegalStateException(
                                    "Row budget exceeded");
                        }
                        collected.addAll(page);
                    } while (processor.hasMore());

                    return List.copyOf(collected);
                });
    }

    private static String required(Attributes attrs, String name)
            throws NamingException {
        String value = optional(attrs, name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing required field: " + name);
        }
        return value;
    }

    private static String optional(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        if (attr == null || attr.size() == 0) {
            return null;
        }
        Object value = attr.get();
        return value instanceof String ? (String) value : null;
    }
}
```

Explanation:

1. `PAGE_SIZE=100` is the **requested batch size per fetch**, not a guaranteed 100 entries.
2. `setCountLimit(0)` prevents the client from applying a size limit that truncates the paging sequence; **the server still retains the authority to enforce limits**.
3. `setTimeLimit(3000)` is a per-search time limit; the application must add an overall job deadline if an end-to-end SLA is needed.
4. `operations.search(..., processor)` attaches the paging control to each request and reads the response control before `hasMore()` is called.
5. `do ... while (processor.hasMore())` stops **based on the cookie**, not based on page element count.
6. `MAX_PAGES` and `MAX_ROWS` are **application policy budgets**, not LDAP server settings; when exceeded, the example throws explicitly instead of silently returning truncated data.
7. Filter, scope, base, and returning attributes remain **identical** on every page. For dynamic input, build filters with `LdapQueryBuilder` or `EqualsFilter`; the example fixes department `42` to stay focused on paging.
8. `List.copyOf()` makes the returned collection independent and unmodifiable; it does not reduce the data transferred over the network.

**Regarding memory:** This example is only suited to **bounded result ranges**. For jobs exporting millions of entries, do not collect everything into a `List`. Process/persist each page in batches with business-level checkpoints/idempotency, and never treat a failed page as a completed export. Long-running jobs also need an overall deadline, backpressure control, and a state-recovery plan.

### 4.3. If You Are Using Spring LDAP 3.x or 4.0

Replace the processor in the example with:

```java
import org.springframework.ldap.control.PagedResultsDirContextProcessor;

// Use inside the same SingleContextSource structure:
PagedResultsDirContextProcessor processor =
        new PagedResultsDirContextProcessor(100);

// operations.search(base, filter, controls, mapper, processor)
// ... after each search:
boolean hasNext = processor.hasMore();
```

In this API, `getCookie()` returns `PagedResultsCookie` and `getResultSize()` is an optional estimate. If you create a new processor per page, you must pass **the exact cookie returned from the previous page**; the simplest approach is reusing the same processor within one `SingleContextSource` sequence as shown in the main example.

In Spring LDAP 4.1+, the older API is deprecated and should be migrated to `PagedResultsControlExchangeDirContextProcessor` when upgrading. Exact class names, control structures, and overloads should always be verified against the **Javadoc of the library version you are running**.

### 4.4. What If You Only Want 100 Entries for One Screen?

Do not blindly reuse code that "reads up to 4,000 and slices 100". Design the endpoint and query specifically for the screen:

- If you only need **100 matching results** with no "next page", a sufficiently narrow query with an appropriate limit may suffice.
- If you need **Next page**, maintain continuation according to server capabilities, respect cookie/connection constraints, and present an appropriate result order.
- If you want **random-access jumping by page number** (selecting page 34 directly), Simple Paged Results **does not provide a page 34 offset**; you would have to walk prior cookies or use another server-supported mechanism.
- If you need **many concurrent users paginating minutes apart**, do not assume you can keep a dedicated LDAP connection open per browser session indefinitely. Consider an application-tier search index, snapshot jobs, or a tightly managed cursor lifecycle.

### 4.5. Time-Bounding the Entire Sequence

One way to express the policy is an application-service deadline:

```java
long deadlineNanos =
        System.nanoTime() + java.util.concurrent.TimeUnit.SECONDS
                .toNanos(20);

// Check in the loop before issuing the next page search:
if (System.nanoTime() >= deadlineNanos) {
    throw new IllegalStateException("LDAP paging deadline exceeded");
}
```

This is a **pre-request check**—it does not cancel an LDAP call that is already hanging. To bound the actual in-flight operation time, configure **LDAP read/network timeouts**, cancellation hooks, and server policies. After a timeout, never return the pages already received as if **all** data had been fetched.

## 5. Choosing Page Size by Measurement, Not Guesswork

There is no single optimal `pageSize` for every LDAP server. Two sets of 100 entries—one holding only `uid, cn, mail`, and another carrying `jpegPhoto` images or `member` groups with thousands of values—differ dramatically in byte size and mapping time.

Start with a **controlled trial value**, such as 50 or 100, and measure the exact same filter/base/scope/attributes under representative load. These numbers are **starting points for testing**, not mandatory LDAP defaults.

### 5.1. Trade-Offs Between Small and Large Pages

| Page Size | Potential Benefits | Costs / Risks |
| --- | --- | --- |
| **Very small** (e.g., 10) | Low latency/bytes per page, easy batch control | Many round-trips, control and connection overhead |
| **Moderate** (e.g., 50–200) | Often a balanced starting point for lightweight directories | Must be measured on the real network/server |
| **Large** (e.g., 500–1000) | Fewer round-trips if entries are small and server allows it | Higher peak memory/bytes/time per page; closer to server limits |
| **Very large** (e.g., 5000) | May reduce round-trips in some environments | May violate policy/overload server, causing errors or timeouts |

Do not assume that **because a server has `MaxPageSize=1000`, the application should set `pageSize=1000`**. Upper limits are **ceilings/policies**, not performance recommendations.

### 5.2. A Capacity Estimation Example

Illustratively assuming **an average of 2 KiB of mapped application data per entry**, excluding BER/LDAP overhead, object allocations, or TLS:

| Requested Page Size | Estimated Application Data per Page |
| --- | --- |
| 25 | ~50 KiB |
| 100 | ~200 KiB |
| 250 | ~500 KiB |
| 500 | ~1,000 KiB |

**These are not real measurements.** In directories with multi-valued attributes, long DNs, binary fields, or skewed entry sizes, a 100-entry page can be vastly larger than estimated. Both client and server also allocate memory for `SearchResult`, `Attributes`, byte buffers, and DTOs.

### 5.3. Define Clear Optimization Goals

At least four goals can conflict with one another:

- **Single-page latency:** users want the first page quickly.
- **Job throughput:** synchronizing many entries per second.
- **Server stability:** avoiding spikes in CPU, memory, disk IO, or concurrent queries.
- **Network cost:** round-trip count and total bytes transferred.

For interactive directory lookup UIs, **first-page p95/p99 latency and concurrency load** matter more than export entries/second. For batch sync, throughput and resumability often outweigh individual page latency.

### 5.4. Suggested Benchmark Matrix

Hold **filter, base, scope, projection, identity, server, and test load window** constant, varying only page size. For example:

| `pageSize` | Pages | Entries | p95 page latency | Peak heap | Error/timeout rate |
| --- | ---: | ---: | ---: | ---: | --- |
| 25 | Measure | Measure | Measure | Measure | Measure |
| 50 | Measure | Measure | Measure | Measure | Measure |
| 100 | Measure | Measure | Measure | Measure | Measure |
| 250 | Measure | Measure | Measure | Measure | Measure |
| 500 | Measure | Measure | Measure | Measure | Measure |

Never invent benchmark numbers. Run multiple iterations under both normal load and expected concurrency; isolate warm-up, caches, server replication, and network paths. Use a test server or an administrator-approved measurement window to avoid uncontrolled production impact.

**Metrics to collect** (without turning UIDs/DNs into metric labels):

- `page_size_requested`, `rows_returned_by_page`, `pages_total`.
- Page fetch duration, p50/p95/p99, total job duration, entries/second rate.
- Response bytes (if measurable appropriately), client peak heap, GC, and pool saturation.
- Errors: `sizeLimitExceeded`, `timeLimitExceeded`, `adminLimitExceeded`, `unsupportedCriticalExtension`, network timeouts.
- Rejected/expired cookie counts, job completion rate, reconciliation or retry counts.
- Active searches/connections and directory server resource impact.

### 5.5. Enforcing Page Size by Policy

Rather than letting HTTP callers pass `pageSize=100000`, enforce a **server-side cap** in the API:

```java
final class PagePolicy {
    private static final int DEFAULT_SIZE = 100;
    private static final int MAX_SIZE = 250; // Illustrative application policy.

    static int validate(Integer requestedSize) {
        if (requestedSize == null) {
            return DEFAULT_SIZE;
        }
        if (requestedSize < 1 || requestedSize > MAX_SIZE) {
            throw new IllegalArgumentException("Invalid page size");
        }
        return requestedSize;
    }
}
```

`MAX_SIZE=250` is a **product choice**, not a universal standard. After benchmarking, you can adjust the policy while considering its impact on API clients and the server. Do not raise the ceiling just because one user needs a large export: reporting/export should use a dedicated workflow with overall limits.

## 6. Sorting and Consistency During Paging

**Paged Results does not mean Sorted Results.** RFC 2696 defines how to continue a search with a cookie; it **does not guarantee** results ordered by `cn` or `uid`.

| Scenario | Problem |
| --- | --- |
| Page 1 returns Lan, Mai; page 2 returns Nam, Huy | No guarantee pages are globally alphabetized |
| Java `Collections.sort(page)` per page | Sorts only **within each page**, not the whole dataset |
| User renamed between page 1 and page 2 | May cause duplicates/skips/inconsistency depending on server |
| Entry added/deleted during traversal | Result set may shift between page requests |
| Sorting on an unindexed or disallowed attribute | Server may consume heavy resources or reject the search |

### 6.1. Server-Side Sorting Uses a Separate Control

LDAP **Server Side Sorting** can use the control described in **RFC 2891** if the directory server supports it. In Spring LDAP, older versions provide `SortControlDirContextProcessor`; newer APIs should be checked for `SortControlExchange` and its corresponding control processor.

**Never assume** every directory supports combining paging and sorting on arbitrary attributes, or permits sorting without indexes or special privileges. Verify server support, inspect sort response controls, and measure real latency.

### 6.2. Sorting Does Not Create an Immutable Snapshot

Sorting by `cn` may make a UI easier to read, but it **does not provide snapshot isolation** across the paging sequence. When entries are modified, added, or deleted between pages, results can shift. Some servers apply special behavior to cookies and sorting, yet you must never infer transaction-style consistency from a response carrying a cookie.

For applications requiring **no omissions and no duplicates** (such as accounting sync):

1. Consider LDAP sync/change log/DirSync or server-supported incremental mechanisms instead of treating long paged searches as immutable snapshots.
2. Use a **stable ID** for deduplication and business checkpointing, not just a DN that might be renamed.
3. If a point-in-time snapshot is required, build a dedicated versioned/timestamped snapshot or index per your architecture.
4. Reconcile changes that occurred during the export window if business rules require it.

Do not try to fix missing/duplicate issues solely by calling `distinct()` on DTOs by UID, because two distinct entries could share a UID in different OUs depending on directory constraints.

### 6.3. Combining Paging and Sorting Requires Cost Analysis

If the server must sort 50,000 entries before returning page one, `pageSize=25` **does not guarantee a fast first page**. Sorting, filtering, and indexing costs can still be substantial. When benchmarking, measure queries separately:

```text
search + filter
search + filter + paged results
search + filter + server-side sort
search + filter + paged results + server-side sort
```

Compare both results and error controls, not only latency. A server may support each control individually yet restrict combining them.

## 7. Common Real-World LDAP Server Limits

### 7.1. Active Directory: MaxPageSize Does Not Mean "1,000 People Total"

In Active Directory, `MaxPageSize` is an LDAP policy governing the result size for a single request; Microsoft documentation lists the default as **1,000**. An LDAP client using simple paged results can traverse many pages of a larger set **when permitted by server and policy**.

Example:

```text
AD policy MaxPageSize (illustrative): 1000
Application requests pageSize:        200
Users matching filter:               4600

You cannot conclude there are only 1000 users.
When paging is supported under valid conditions:
  200 + 200 + ... + final page
using the continuation cookie between searches.
```

However, AD may also enforce policies for **time, result count, concurrency, resources, and connections**. Paging cannot be used to bypass an account's security/permission limits. Enterprise environments often alter defaults, so verify actual settings rather than treating documented defaults as guaranteed facts.

### 7.2. OpenLDAP and Other Directories

OpenLDAP can enforce **size/time limits** and policies per identity, scope, backend, or administrator configuration. Applications must not assume `pageSize=100` guarantees bypassing total entry caps. Other LDAP servers have their own control support, resource caps, connection rules, and cookie semantics.

Questions to verify with administrators / server documentation:

1. Does the server support OID `1.2.840.113556.1.4.319`?
2. What range of page sizes is accepted? Does the server clamp or reject?
3. Which size/time/admin limits **still apply during paging**?
4. Does the cookie require the same connection/server, and does it have a timeout or idle session limit?
5. Is server-side sorting supported, which attributes are indexed, and how does sorting affect performance/limits?
6. What stability guarantees exist across pages when entries mutate?
7. Are there per-user quotas, concurrency limits, or rate-limit policies?
8. Do searches against replicas, Global Catalog, or different naming contexts behave differently?

### 7.3. SearchControls and JNDI Limits

`javax.naming.directory.SearchControls` allows configuring:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});
controls.setCountLimit(0); // Client requests no entry-count limit.
controls.setTimeLimit(3_000); // Search time limit, in ms.
```

These values are distinct from the paged-results control's `pageSize`. When encountering `SizeLimitExceededException`, `TimeLimitExceededException`, or a Spring LDAP wrapper, do not blindly tweak `countLimit`, `timeLimit`, and `pageSize` without identifying the actual source of the error.

**Note:** `setCountLimit(0)` does not disable server limits. Likewise, `setTimeLimit(3000)` does not replace network read timeouts or server resource limits.

### 7.4. Limits Also Come from Schema and Large Attributes

Entry count alone does not determine payload weight. A single group with tens of thousands of `member` values can produce a huge response even with `pageSize=1`. Paged Results paginates **by entries**, **not** across individual values inside a single attribute.

Some products provide separate range-retrieval mechanisms for large multi-valued attributes, such as certain `member` scenarios in AD. If every member of a group is needed, verify the server's mechanism: **entry paging does not mean attribute-value paging**.

For directory lookups, request only `uid`, `cn`, `mail` if that is all you need; avoid `jpegPhoto`, certificates, `memberOf`, or requesting all attributes by default without a clear reason. Limiting projected attributes keeps every page cheaper and reduces data-exposure risk.

## 8. Error Handling and Incomplete Data States

For synchronization jobs, **fetching some pages does not mean the job succeeded**. Distinguish clearly:

| Observation | What It Means | Action |
| --- | --- | --- |
| Empty first page, ending cookie | Valid search, no matching entries | Return empty result per contract |
| Page has fewer entries than page size, cookie still present | More data remains | Continue with the cookie |
| Page matches full page size, ending cookie | Server ended the sequence | Stop; do not loop indefinitely |
| Response lacks paging control | Server may not support or may have ignored it | Verify support; do not treat as normal continuation |
| `sizeLimitExceeded` | Client or server size limit exceeded | Review SearchControls and server policies |
| `timeLimitExceeded` | Search exceeded allowed time | Optimize filter/indexes, review policy with admin |
| `adminLimitExceeded` | Administrative/resource limit exceeded | Reduce load, narrow scope, or consult admin |
| Cookie no longer valid | Connection changed, server session expired, or state/data shifted | Do not guess offsets; start a fresh sequence if safe |
| LDAP connection dies mid-run | Earlier pages may have been received | Do not return as full success; follow resume/reconciliation workflow |
| Mapper fails mid-way | Data violates schema/projection/ACL assumptions | Report mapping error clearly; do not silently skip entry |
| Authorization error / ACL hides attribute | Identity is not permitted to see the data | Never retry with a higher-privileged account inside a user flow |

### 8.1. Do Not Mask Errors as "Fewer Results Than Expected"

The following code is dangerous:

```java
// DO NOT DO THIS: turning a failed paging sequence into "done".
try {
    return loadAllPages();
} catch (Exception ignored) {
    return cachedRowsSoFar;
}
```

If pages 1–7 succeed and page 8 fails, users may assume the **entire** directory contains only those earlier entries. In batch sync, you may checkpoint processed pages, but you must mark the run **PARTIAL/FAILED/NEEDS_RECONCILIATION** and never publish it as a complete snapshot.

### 8.2. Avoid Retries That Duplicate or Skip Pages

When the request for page N times out, the server may have already advanced cookie state, the connection may be closed, or the dataset may have changed. Re-sending **the same cookie** on a different connection or after a long delay is not safe by default.

A sound recovery policy might:

1. Stop the sequence and record the error with safe context (`requestId`, page index, error type; never log raw cookies).
2. If the same connection can still be preserved and the server permits it, perform bounded retries according to a verified policy.
3. If cookie validity cannot be guaranteed, start a **new search** and deduplicate/checkpoint using a **stable ID**.
4. Reconcile changes that occurred between exports if completeness is required.
5. Cap retry attempts, total duration, total pages, and server resource impact.

Avoid logging the cookie as a "unique identifier" in logs/metrics; it is a server-issued token and should be protected like sensitive session/cursor state with a finite lifetime.

### 8.3. Do Not Hold Connections Open Indefinitely

`SingleContextSource` is effective for processing **a continuous page sequence**, but holding a connection open while a user reads page 1 and pauses several minutes before clicking Next can exhaust the pool or hit cookie timeouts.

For high-traffic UI APIs, design explicitly:

- Pagination against an **application-side search index** may fit better when arbitrary page access is required.
- A server-side job can use LDAP paging and store results in a managed snapshot.
- If cookies must back an API directly, you must manage **connection affinity**, session expiry, session caps, token security, and server support; that is a complex architecture, not just adding `pageSize` to JSON.

Never treat connection pooling as an automatic solution for affinity. A pool reuses connections according to its own rules and does not guarantee returning the exact connection/session tied to an arbitrary cookie.

## 9. API Design: What Do Requested Size and Total Mean?

An HTTP endpoint might accept:

```http
GET /api/directory/people?department=42&pageSize=100
Authorization: Bearer <access-token>
```

The system might respond with this contract:

```json
{
  "items": [
    {"uid": "lan", "displayName": "Lan Nguyen"},
    {"uid": "mai", "displayName": "Mai Tran"}
  ],
  "requestedPageSize": 100,
  "returnedCount": 2,
  "hasMore": false,
  "nextToken": null,
  "totalCount": null
}
```

This example illustrates an **API contract**, not an implication that a Simple Paged Results backend can close and reopen connections arbitrarily for the Next request. `nextToken` should only exist if the architecture genuinely supports safe, managed continuation.

**Do not use `totalCount=0` to mean "the server did not return an estimate"**: `0` can be a valid result count, whereas "unknown" should be represented by `null` or a dedicated status field in the API.

If the API serves a multi-request UI pagination flow, decide explicitly:

- Is there a **durable application-layer cursor**?
- Are pages ordered by a stable criterion?
- May clients change filter/sort/page size while using a cursor?
- Are there limits on cursor lifetime, concurrency, and count?
- Must searches reflect immediate writes, or use a point-in-time snapshot?
- What error is returned when a cursor expires, and how does the client restart?

**Do not let clients pick unbounded `pageSize`**, pass arbitrary raw filters, or expose sensitive DNs/attributes merely because the LDAP service identity can read them.

## 10. Security, Access Control, and Resource Limits

Paging is a **read-throttling mechanism**, not an authorization mechanism.

```text
HTTP caller (AuthN + AuthZ)
    -> API validates filter/size within limits
    -> LDAP ContextSource uses least-privilege account
    -> TLS + verified server/certificate
    -> LDAP filter, base/scope, requested attributes
    -> Paged Results Control (with cookie)
    -> Server ACLs + admin policies
    -> Controlled DTO mapper and response
```

### 10.1. Two Places to Enforce Permissions

1. **Application:** which departments or employee subsets is the caller permitted to look up, how many entries at most, and are they allowed to export or only view the current page?
2. **LDAP server:** which branches and attributes is the service account allowed to read?

If the service account can read every branch, never treat that as proof that the HTTP caller may view every user. Filters can narrow scope, yet caller authorization must still be checked independently—never trust a client-supplied `departmentNumber` blindly.

### 10.2. TLS, Connections, and Cookies

- Use LDAPS or StartTLS with **certificate/hostname verification**; never drop TLS to "stabilize paging".
- Never store bind credentials in source code; load them from protected configuration.
- Never share a `PagedResultsDirContextProcessor` or one request's cookie state across tenants/users.
- Never send raw cookies to browsers or write them to public logs; protect continuation tokens according to session policy.
- Keep connections within a bounded scope; ensure contexts/pool leases are returned on completion, timeout, or error.
- Avoid parallelizing a single cookie chain across multiple connections. If parallelization is needed, partition **independently by scope/filter** or use another server mechanism, and handle duplicate/missing-entry risks.

### 10.3. Limits Do Not Fix Unsafe Filters

A search with an unescaped filter:

```java
// DO NOT DO THIS: untrusted input concatenated into filter syntax.
String filter = "(uid=" + rawInput + ")";
```

can become `(uid=*)` if a caller supplies `*`, broadening the query unintentionally. `pageSize=25` does not fix this logic flaw; it merely asks the server to send results in batches. Use `LdapQueryBuilder.where("uid").is(rawInput)` or a filter builder that encodes values per RFC 4515; use `LdapNameBuilder` for DNs/RDNs per RFC 4514.

### 10.4. Overload Protection at the API Layer

A public endpoint must not allow unlimited paging sessions or dozens of expensive queries per user. Apply per business needs:

- Rate limit by principal/tenant, not solely by IP address.
- Cap page size, total pages, or data budgets.
- Cap concurrency, connection hold duration, and active open sessions.
- Allowlist permitted attributes, filters, and scopes; restrict leading substring wildcards.
- Monitor server response time, pool exhaustion, search errors, and cache/index hit ratios if applicable.
- For large exports, enforce dedicated permissions rather than exposing the interactive directory endpoint directly.

Never raise server limits to accommodate an unoptimized or over-privileged query without measuring cost and obtaining administrator approval.

## 11. Unit Tests: Verifying Application-Enforced Limits

Part of your paging policy **can be tested without an LDAP server**: validating page size and rejecting oversized requests.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PagePolicyTest {
    @Test
    void missingSizeUsesServerDefault() {
        assertEquals(100, PagePolicy.validate(null));
    }

    @Test
    void acceptsAllowedSize() {
        assertEquals(50, PagePolicy.validate(50));
        assertEquals(250, PagePolicy.validate(250));
    }

    @Test
    void rejectsInvalidSizes() {
        assertThrows(IllegalArgumentException.class,
                () -> PagePolicy.validate(0));
        assertThrows(IllegalArgumentException.class,
                () -> PagePolicy.validate(-1));
        assertThrows(IllegalArgumentException.class,
                () -> PagePolicy.validate(10_000));
    }
}
```

In service tests, also verify:

1. Changing `pageSize` does not alter access rights or attribute projections.
2. `maxPages` and `maxRows` budgets block false completion when exceeded.
3. When a mocked server/search fails on page N, the service does not return prior pages as **full success**.
4. When no continuation cookie remains, the loop stops; when a cookie remains, it continues even if the page has few entries.
5. Metrics never contain UIDs, DNs, or raw cookies.

**Unit test limitations:** Mocking `LdapTemplate` or processors does not prove a real LDAP server conforms to RFC 2696, supports the control, honors connection affinity, or issues valid cookies. Integration tests are required for those guarantees.

## 12. Integration Tests Against a Directory Server

Prepare a dedicated server containing at least **225** fixture entries with controllable permissions and limits. Every test run must know the **expected entry count for the filter**, base DN, scope, attributes, bind identity, and target directory server.

### 12.1. Test Matrix

| Case ID | Scenario | Expectation |
| --- | --- | --- |
| **PAGE-01** | 225 entries, `pageSize=100` | Traverses all via cookie; retrieves all 225 under stable test conditions |
| **PAGE-02** | `pageSize=1` | Works if server permits it, with more requests |
| **PAGE-03** | `pageSize=25` | Matches expected dataset without `subList` after full search |
| **PAGE-04** | Request page size above policy | Server applies policy; client does not assume acceptance |
| **PAGE-05** | Search with `sizeLimit` smaller than page size | Observe control being ignored/errored per RFC |
| **PAGE-06** | Search filter matches nothing | Completes cleanly with no infinite loop |
| **PAGE-07** | Last page has fewer entries than page size | Terminates on cookie, not on `page.size()` |
| **PAGE-08** | Server returns a short page with a non-empty cookie | Continues until cookie is exhausted |
| **PAGE-09** | Server does not support control | Fails clearly or follows approved fallback; never silently fetches all |
| **PAGE-10** | Reuse cookie on a different connection | Verifies server affinity constraints; never rely on accidental acceptance |
| **PAGE-11** | Keep same connection via `SingleContextSource` | Successfully continues page sequence inside callback |
| **PAGE-12** | Expired cookie / dead server session | Reports error / resumes per workflow; never guesses offsets |
| **PAGE-13** | Exceed search time limit | Does not report complete results |
| **PAGE-14** | Exceed server admin limit | Classifies error, measures impact, avoids aggressive retries |
| **PAGE-15** | Client `setCountLimit(0)` | Still obeys server limits; verify behavior |
| **PAGE-16** | Read-only LDAP credential | Cannot read ACL-hidden entries/attributes |
| **PAGE-17** | Search requests only `uid,cn,mail` | Mapper receives only expected projected attributes |
| **PAGE-18** | Entry has large `jpegPhoto` unrequested | Does not transfer photos just to page a directory |
| **PAGE-19** | Client-side sort per page | Differs from global sort, proving local sort cannot establish global order |
| **PAGE-20** | Server-side sort when supported | Verifies sort+paging combination, responses, and cost |
| **PAGE-21** | Add/modify/delete entries during page traversal | Documents actual consistency; does not promise snapshots |
| **PAGE-22** | Two concurrent paging jobs | Independent cookie/processor state; no cross-talk |
| **PAGE-23** | Mid-job timeout | Does not publish prior pages as full success |
| **PAGE-24** | Total count in response control is 0 | Distinguishes unknown estimate from truly empty result |
| **PAGE-25** | HTTP request passes `pageSize=1000000` | API rejects by policy before hitting LDAP |
| **PAGE-26** | Measure 25, 50, 100, 250, 500 | Records real latency/throughput/memory/error metrics |
| **PAGE-27** | Different servers/replicas | Verifies cookie/session behavior and avoids mixing identity/server |
| **PAGE-28** | Invalid LDAP TLS certificate | Does not downgrade security or treat failure as zero entries |

**Important when writing fixtures:** A test proving a short page that still has a cookie should use a server or mock control with deterministic behavior rather than assuming every LDAP server emits short mid-sequence pages. Server-specific tests must document environment and capabilities instead of failing simply because another server implements valid vendor behavior.

### 12.2. Cross-Checking Results with ldapsearch

An illustrative directory search command:

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-reader,ou=Services,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(departmentNumber=42))" \
  uid cn mail
```

Depending on the `ldapsearch` version (e.g., OpenLDAP clients), it may support paging options such as `-E pr=100/noprompt`. **Check the help/documentation of your exact installed tool** for supported syntax and behavior: not every `ldapsearch` across operating systems supports the same flags.

`-W` prompts for the password instead of placing secrets on the command line. A command without a paging control may hit server limits and therefore cannot serve as the gold standard for the full result set. When comparing results, use the same identity, filter, base, scope, and server, and account for concurrent data changes between runs.

### 12.3. When Does a Test Truly Pass?

A paging test **PASSES** when:

- Expected entry counts and **IDs** match the fixture under stable data conditions; do not check only `rows.size() > 0`.
- There are no unexpected duplicates/skips beyond documented concurrent-write behavior; add consistency mechanisms if required.
- All pages were processed and the final continuation cookie terminated normally.
- No permissions were bypassed, no unnecessary data was transferred, and no errors were masked.
- Time, connection usage, and memory stay within operational budgets.

Until all of those factors are observable and verified, **never declare a directory sync complete** simply because the `while` loop exited.

## 13. Common Mistakes

| Mistake | Why It Is Wrong | How to Fix It |
| --- | --- | --- |
| `pageSize=100` means the search only ever reads 100 entries | Page size does not cap the total result set | Add application budgets and access/export controls |
| Page received 72/100 entries, so stop | A short page can still return a continuation cookie | Check `hasMore()` / response cookie |
| Page returned 100/100, so another page definitely exists | The server may end right at that boundary | Read the response cookie |
| Using `SearchControls.setCountLimit(100)` with paging 100 to read all pages | RFC 2696 allows servers to ignore the control when page size >= sizeLimit | Set count limit and client strategy appropriately |
| Raising page size from 100 to 10,000 to bypass MaxPageSize | Server administrative limits still apply | Implement proper paging and coordinate with admins |
| Fetching everything then calling `subList` | Still wastes network, memory, and hits server limits | Paginate at the server |
| Reusing cookies across arbitrary connections from a pool | Cookie/session may be bound to a connection | Pin one context for the page sequence |
| Storing raw cookies in a DB as permanent cursors | Cookies are opaque, have TTLs, and may depend on server state | Manage lifecycle; never promise arbitrary reuse |
| Treating `getResultSize()==0` as zero entries | `0` may mean the server **provided no estimate** | Separate unknown from zero |
| Sorting each page in Java and claiming the whole list is sorted | Does not establish global dataset order | Use supported server-side sort or a snapshot |
| Server-side sort means an immutable snapshot | Data can still change between pages | Design consistency / incremental sync |
| Collecting millions of entries into an `ArrayList` | Grows heap and GC pressure, risking OOM | Process in bounded batches |
| Returning pages read before an error as full success | Hides missing data | Report partial/failed and reconcile |
| Using `pageSize` to prevent LDAP injection | Does not restrict filter semantics | Escape input with filter builders and allowlists |
| Testing only with an admin account | Hides real ACL restrictions | Test with least-privilege role identities |
| Picking `pageSize=1000` because AD defaults MaxPageSize=1000 | Policy ceiling is not an optimal target | Benchmark p95/throughput/memory |

## 14. Capstone Exercise: Designing Safe Directory Pagination

**Scenario:** An enterprise runs an LDAP server with `dc=example,dc=org` and `ou=People`. The system requires two features: an **interactive directory lookup** and an **employee sync job**. Some employees have multiple phone numbers, and certain attributes must not be readable by standard accounts. The LDAP server enforces size and resource limits configured by administrators.

### Part A. Requirements Analysis

1. List the applicable limits: requested page size, server/admin size limit, `SearchControls` count/time limits, network timeouts, application `maxPages`/`maxRows`, pool limits, and memory.
2. Distinguish the contract of a single-page UI lookup screen from a sync job reading **all readable entries**.
3. Explain why `getResultSize()` / total estimates must not be treated as exact counts.
4. Define the filter, base, scope, and attribute projection for each feature. Prevent HTTP callers from passing raw LDAP filters.
5. Document the design decision if the directory server does not support the RFC 2696 OID.

### Part B. Writing Spring LDAP Code

6. Use `PagedResultsControlExchangeDirContextProcessor` on Spring LDAP 4.1+, or `PagedResultsDirContextProcessor` on 3.x/4.0.
7. Wrap the page loop in `SingleContextSource.doWithSingleContext()`, keeping base/filter/scope/attributes unchanged and stopping via `processor.hasMore()`.
8. Default `pageSize` to 100 while rejecting out-of-policy inputs. Do not hardcode "every LDAP server allows up to 1,000 entries" as a universal rule.
9. Enforce `maxPages`, `maxRows`, and an overall deadline; fail explicitly on breach instead of claiming completeness.
10. In the batch job, process each page without holding the entire result set in RAM; design checkpoints/resume with **stable IDs** and reconciliation.

### Part C. Measurement and Testing

11. Prepare a test LDAP server with at least 225 entries matching the filter; measure and compare page sizes 25, 50, 100, 250, and 500.
12. Collect page counts, entry counts, p95 latency, memory, server load, and errors; choose an appropriate value for **each feature**.
13. Test a short final page, a short mid-sequence page (if supported/mocked), an ending cookie, and an invalid cookie.
14. Simulate a timeout on a middle page. Prove the job does not report full success with missing data.
15. Test server-side sorting if supported and document consistency behavior when entries mutate between pages.
16. Verify ACLs and returned attributes to ensure the service account neither fetches nor exposes unauthorized data.

### Acceptance Criteria

| Criterion | Required Evidence |
| --- | --- |
| **Limit awareness** | Distinguishes page size, client size/time limits, server policies, and application budgets |
| **RFC compliance** | Uses cookie/`hasMore()`, never page row count as termination condition |
| **Connection correctness** | Uses the same underlying connection across the Spring LDAP paging chain |
| **Version accuracy** | Processor imports and usage match the chosen Spring LDAP version |
| **Efficiency** | Benchmark table with real measurements and a justified page size choice |
| **No leaks** | Base, filter, projection, ACLs, and TLS verified |
| **Data integrity** | Matches fixture IDs/counts; never reports full data on error |
| **Clear sorting** | Never confuses per-page sorting with global sort or snapshots |
| **Operability** | Enforces deadlines, maxPages/maxRows, timeouts, metrics, and recovery policy |

## 15. Self-Check Questions

**1. Does `pageSize=100` mean the search can read at most 100 entries?**

No. It asks the server to return batches of around 100 entries per page. The total traversed across pages can be much larger, subject to administrative limits, permissions, and application budgets.

**2. Why must you not stop when `page.size() < pageSize`?**

Because under RFC 2696 the signal for remaining data is the **response cookie**, not a comparison against one page's entry count. Spring LDAP exposes `hasMore()`.

**3. Does `SearchControls.setCountLimit(0)` disable server limits?**

No. It simply omits a client-side count limit; the server still enforces size/time/admin limits and ACLs.

**4. Why might `pageSize=1000` still be unsuitable even though AD defaults `MaxPageSize=1000`?**

Because optimal page size depends on latency, entry size, filters/indexes, concurrency, network, and resources. 1,000 is a default policy documented by Microsoft, **not a performance recommendation**.

**5. Can you freely take page 1's raw cookie and request page 2 on a different connection?**

No, not safely by default. Spring LDAP guidance requires keeping the same connection across the page sequence. Multi-request pagination requires an explicit affinity/session mechanism.

**6. Does `processor.getResultSize()==0` guarantee there are no entries?**

No. Per RFC 2696, the estimate may be `0` when the server **provides no estimate**. Never treat it as an exact count.

**7. What happens if the server does not support paged results and the control is non-critical?**

The server may ignore the control. The client must inspect and validate responses rather than assuming results were safely paginated.

**8. Does sorting each page in Java order the entire directory?**

No. Global ordering requires supported server-side sorting or a properly collected/defined snapshot dataset.

**9. Does server-side sorting make results immutable throughout the paging sequence?**

Not automatically. If entries are added, modified, or deleted between pages, consistency depends on the server and sync strategy; sorting is not a snapshot transaction.

**10. Why is paging insufficient to stop overly broad queries caused by `*` input?**

Because page size only throttles delivery—it does not change filter semantics. You need escaping filter builders, authorization checks, and base/scope/filter restrictions.

**11. Can a job that loaded 15 pages and failed on page 16 return success with 15 pages?**

No, unless the contract explicitly defines partial results with a corresponding status. Never report incomplete data as a complete sync.

**12. Does `pageSize=1` guarantee minimum resource usage?**

No. It can drastically increase round-trips, control overhead, and connection hold time. You must measure total cost.

**13. Does LDAP paging paginate `member` values inside a single group entry?**

No. Simple Paged Results paginates **entries in a search result**. Retrieving large multi-valued attributes relies on separate server-supported mechanisms.

**14. When do you need an external search index or snapshot outside LDAP?**

When an API needs arbitrary page jumping, long-lived user cursors, complex sorting/aggregations, or consistency guarantees that direct server paging cannot meet under expected load.

## Summary

**Page size is a throttling parameter**, not a promise of exact rows per page, total row counts, speed, or bypassing server limits. In Spring LDAP, use **RFC 2696 cookies** properly, keep the same connection across consecutive searches, and terminate via `hasMore()==false`. `sizeLimit`, `timeLimit`, server/admin policies, and application budgets must all be managed distinctly.

Choose `pageSize` based on **measurements on a real server** and workload type: interactive UIs prioritize latency, while batch jobs prioritize throughput, memory, and recoverability. Paging also does not automatically provide global sorting or consistent snapshots. A safe design combines valid filters/bases/projections, ACLs, TLS, cookie management, timeouts, bounded work budgets, proper error handling, and tests covering incomplete paging scenarios.

### References

- **RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation**: https://www.rfc-editor.org/rfc/rfc2696.
- **RFC 4511 — LDAP: The Protocol** (SearchRequest, controls, size/time limits, and result codes): https://www.rfc-editor.org/rfc/rfc4511.
- **RFC 2891 — LDAP Control Extension for Server Side Sorting of Search Results**: https://www.rfc-editor.org/rfc/rfc2891.
- **Spring LDAP Reference — Processing the DirContext, Paged Search Results**: https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html.
- **Spring LDAP 4.1+ Javadoc — PagedResultsControlExchangeDirContextProcessor**: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html.
- **Spring LDAP Javadoc — PagedResultsDirContextProcessor** (older versions; deprecated in 4.1+): https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsDirContextProcessor.html.
- **Spring LDAP Javadoc — SingleContextSource, LdapTemplate, DirContextProcessor**: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/SingleContextSource.html.
- **Microsoft Open Specifications — LDAP Policies (MaxPageSize and AD limits)**: https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/3f0137a1-63df-400c-bf97-e1040f055a99.
- **Java SE JNDI API — SearchControls, Attributes, DirContext**: https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html.
