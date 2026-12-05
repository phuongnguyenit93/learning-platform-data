# Limits of Jumping to Arbitrary Pages and Estimating Total Results

In an employee directory UI, users are accustomed to seeing **"Page 1 / 83"** and clicking directly to **page 40**. A development team connecting to an LDAP directory through Spring Data LDAP might want to preserve that exact experience: call `LdapTemplate.search(...)` with page size 100, get the total entry count to compute the number of pages, and then send `page=40` to the server.

The problem is that **Simple Paged Results (RFC 2696) is not offset-based pagination**. The LDAP server issues a **continuation cookie** after each page. To fetch the next page, the client sends back the cookie it just received; the protocol **does not define a direct "go to page 40" operation**. The response also carries a `size` field, but that is a server-provided **estimate of total entries**, which can be `0` when no estimate is available. It is not an exact or stable `SELECT COUNT(*)` result the way a data-table UI might expect.

This lesson in the **Pagination and Controls** chapter of the **SPRING_DATA_LDAP** module explains both limitations and how to design properly in a Java application: using `ContextSource`, `LdapTemplate`, LDAP controls, DN/base/filter, mappers/ODM, or repositories in their proper roles; knowing when to show only **Next / Previous**, and when to build a snapshot or use other server features to support jumping to an approximate position. Considerations around ACLs, TLS, resource limits, data consistency, and directory testing are integral parts of the solution, not optional extras.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why an RFC 2696 cookie is a **sequential cursor**, not a page number or offset.
2. Distinguish the **estimated total results** value in the response control from an actually counted total.
3. Design UX/APIs using `hasNext` and a **Next** button, while specifying the conditions needed to offer a **Previous** button.
4. State the cost of simulating "jump to page k" by traversing sequentially through k pages.
5. Read `PagedResultsResponseControl.getResultSize()` and `getCookie()` with JNDI without misinterpreting `0`.
6. Use a Spring LDAP paging processor and `SingleContextSource` while honoring the same-connection contract.
7. Compare Simple Paged Results against server-side sorting, Virtual List View (if supported by the provider), keyset/seek pagination, and a database-backed snapshot.
8. Write tests covering servers that omit estimates, data mutations between pages, invalid cookies, authorization, and truncated results.

## 2. LDAP Pagination Differs from SQL OFFSET/LIMIT

A database API often supports queries like:

~~~sql
SELECT id, display_name
FROM directory_people_snapshot
ORDER BY display_name, id
LIMIT 100 OFFSET 3900;
~~~

Given an appropriate snapshot and deterministic sort order, that query targets records at **positions 3,901–4,000**. In contrast, Simple Paged Results does not accept `OFFSET 3900` or `page=40`:

~~~text
Call 1: search(base, filter, pageSize=100, cookie=empty)
        -> 100 entries + cookie_A

Call 2: search(base, filter, pageSize=100, cookie_A)
        -> 100 entries + cookie_B

Call 3: search(base, filter, pageSize=100, cookie_B)
        -> 100 entries + cookie_C
        ...
~~~

**Sequential progression is fundamental:** the cookie for page 2 only exists after receiving the response for page 1; the cookie for page 3 only arrives after page 2. The client cannot compute the 40th cookie from `40 × 100`.

| Property | OFFSET/LIMIT on a database snapshot | LDAP Simple Paged Results |
| --- | --- | --- |
| Requesting page size | `LIMIT 100`. | `pageSize=100` in the RFC 2696 control. |
| Specifying start position | `OFFSET 3900` or a key-based cursor. | Cookie returned by the server from the previous search. |
| Jumping to an arbitrary page | Offset can be used if supported by the DB/query, albeit with cost. | **Not available in RFC 2696**. |
| Fetching next page | Query with new offset/cursor. | Resend the cookie just received. |
| Fetching previous page | Reverse offset/cursor query or cache. | No built-in "backward" cookie. |
| Total row count | Countable on the database under a designed transaction/snapshot. | Response `size` is only an **estimate**, and may be absent. |
| Consistency | Depends on transactions, snapshots, and isolation level. | RFC 2696 **does not guarantee a snapshot** of the directory. |

**Note:** SQL offset pagination also has performance and data-drift drawbacks; this table solely explains why LDAP cannot be treated like a database supporting random-access pages.

## 3. Inside RFC 2696: Request, Response, and Cookie

The **Simple Paged Results** control has OID:

~~~text
1.2.840.113556.1.4.319
~~~

The request carries two key fields:

- `size`: number of entries the client **requests** per page.
- `cookie`: octet string from the previous round trip; empty initially.

The response carries:

- `size`: **estimate** of the total result set size, if the server can provide one; `0` when the server cannot estimate.
- `cookie`: token for the next page; an empty cookie signals the end of the result sequence.

~~~mermaid
sequenceDiagram
    participant App as Spring Boot
    participant LDAP as Directory server
    App->>LDAP: Search + paged control(size=100, cookie=empty)
    LDAP-->>App: Page 1 entries + response(size≈N or 0, cookie=A)
    App->>LDAP: Search same base/filter, cookie=A
    LDAP-->>App: Page 2 entries + response(size≈N or 0, cookie=B)
    App->>LDAP: Search same base/filter, cookie=B
    LDAP-->>App: Final page + response(cookie=empty)
    Note over App,LDAP: Stop when response cookie is empty, not based on entry count in page
~~~

### 3.1. Cookies Are Opaque State, Not Numbers

The application must never:

- Decode a cookie to infer entry positions.
- Increment a cookie value, append a page number, or compute the k-th cookie.
- Reuse a cookie with a different filter, base, scope, or query intent.
- Assume a cookie from **server A** remains valid on server B.
- Treat a cookie as a durable checkpoint after the connection closes, the job restarts, or it expires.
- Expose raw cookies in a public API without an explicit session/security design.

Per Spring LDAP guidance, searches in a paging sequence should use **the same underlying LDAP connection**, for example via `SingleContextSource`. Cookies are server-defined state; connection management cannot be inferred merely from using the same bind account name.

### 3.2. Empty Cookie vs. Empty Page

A page containing fewer than `pageSize` entries **does not** by itself prove that data is exhausted. Conversely, when the server returns a terminating response cookie, the client knows the paging sequence is complete per the protocol, provided no error/partial response occurred.

Example:

~~~text
Requested pageSize=100
Returns 80 entries + cookie=X   => more pages remain, must continue
Returns 100 entries + cookie=∅  => no more pages, stop
Returns   0 entries + cookie=X  => not finished; check for abnormal condition
~~~

The application should cap page count, total duration, consecutive empty pages, and processed data so it cannot enter an infinite loop if the server or client misbehaves.

## 4. Why Can't You Jump Directly to Page 40?

With page size 100, if the user wants page 40, the client has two realistic situations when **only** RFC 2696 is available:

1. **Without page 39's cookie:** it must walk sequentially from the start through the preceding pages, typically corresponding to ~4,000 entries scanned/returned by the server to the client.
2. **While holding paging sequence state:** it can continue forward from the current cookie, but cannot by default jump backward to earlier pages or switch to another session/server.

~~~text
User: "Go to page 40"
Client has: initial cookie (empty)

Page 1 -> cookie1
Page 2 -> cookie2
...
Page 39 -> cookie39
Page 40 -> data to display

No standard RFC 2696 API: getPage(40)
~~~

Assuming an average round-trip latency of **80 ms** per page, 40 search round trips alone could consume roughly **3.2 seconds** of baseline network round-trip time, **before** counting server processing, transferring 4,000 entries, mapping, TLS, DB work, and resource contention. This is an illustration, not a live directory measurement.

### 4.1. Cost of Accessing Page k

With page size `S`, reaching page `k` sequentially requires roughly:

\[
N_{\text{traversed}} \approx k \times S
\]

\[
T_{\text{min, network}} \approx k \times RTT
\]

Actual figures vary if the server returns fewer than `S` entries or data changes mid-scan. This shows the inherent **O(k) request count** of sequential traversal, with no `O(1)` random access by page number.

### 4.2. Why Not Store 200 Cookies to Go Backward?

Saving every cookie in a list does not turn them into **durable bookmarks**. Many implementations bind cookies to active query state and connections; reusing an old cookie after advancing forward is not guaranteed by RFC 2696 to act as a "previous page" operation. Even if a specific server accepts it, underlying data may have changed and results may no longer be consistent.

If you want a reliable **Previous** button over recently viewed data, a simpler approach is **caching already-returned data pages** with bounds and TTL, after enforcing authorization/PII controls. Caching results is not the same as caching cookies, nor is it a full-directory snapshot.

## 5. Response `size` Is an Estimate, Not an Exact COUNT

In RFC 2696, **`size` in the Paged Results Response Control** may indicate an **estimated result set size**. The server may report `0` when it cannot estimate. This value:

- May change from page to page.
- Does not necessarily equal the final number of entries received.
- Does not include entries the caller/bind account lacks permission to see.
- Is not guaranteed to reflect a fixed snapshot under concurrent directory updates.
- Is insufficient grounds to display **"exactly 8,362 people"**.

### 5.1. Four Cases to Distinguish

| Information received | Valid interpretation | What must not be inferred |
| --- | --- | --- |
| Response `size=8300`, cookie remains. | The server estimates roughly 8,300 matching results. | That there are definitely 83 pages of 100 entries with no changes. |
| Response `size=0`, cookie remains. | The server **provides no reliable estimate** at that moment. | That there are no results or total equals 0. |
| Response `size=0`, terminating cookie, empty page. | The search sequence ended per response; may be a genuinely empty query. | That the LDAP server published an exact count of 0 via `size`. |
| Finished reading 8,317 entries with no errors. | The application **processed 8,317 entries during the scan**. | That this is the exact entry count at a fixed time T if the directory changed. |

In the UI, if displaying the size estimate, write **"Estimated ~8,300 results"**. If the server provides no estimate, display **"Loaded 200 results — more available"**, instead of "Page 2 / 0".

### 5.2. Why Is `ceil(estimatedTotal / pageSize)` Misleading?

With `estimatedTotal=8,300` and `pageSize=100`, the formula:

\[
\widehat{P} = \left\lceil \frac{8300}{100} \right\rceil = 83
\]

yields an **estimated page count**, not a fixed page count. The server may return fewer entries than `pageSize`, or the directory may change between searches. When `estimatedTotal=0` while a cookie remains, the formula yields `0` pages, which is **visually wrong**.

A UI showing only `hasNext` and `loadedCount` avoids most of that confusion.

### 5.3. Can You Count Everything and Treat It as Exact?

If you need a count for **a specific run**, the application can traverse all pages and count the received entries. However:

1. This is a full scan, potentially consuming significant requests, I/O, and connections.
2. The result is the **count of entries observed/processed** during that scan, not automatically a point-in-time snapshot.
3. Filters, search base, scope, ACLs, and replication state determine which entries are visible.
4. On timeout, size limit, unhandled referrals, or connection drop, the counted number is a **partial count** and must not be reported as the total.
5. If a business dashboard requires exact counts, the reliable source is typically a **dedicated snapshot/index with clear refresh rules and timestamps**, paired with sync-lag disclosure.

**Never run a full scan just to print "8,300 total" on every HTTP request.** That creates heavy load and still fails to guarantee point-in-time consistency.

## 6. Reading Estimates and Cookies with JNDI

Spring LDAP handles most context creation, mapping, and LDAP control wiring. To see precisely how JNDI exposes the `size` field, the example below uses **standard Java APIs in `javax.naming.ldap`**. It **does not replace** Spring LDAP in an application; it illustrates the underlying mechanism behind response controls.

### 6.1. `PagedResultsResponseControl.getResultSize()`

~~~java
import java.io.IOException;
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import javax.naming.ldap.Control;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.PagedResultsControl;
import javax.naming.ldap.PagedResultsResponseControl;

public final class JndiPagedCountReader {
    private JndiPagedCountReader() {}

    public record ScanObservation(
            long observedCount,
            int pages,
            Integer lastEstimatedTotal) {}

    /**
     * context is securely bound over TLS with read-only permissions.
     * Caller owns the context lifecycle and is responsible for closing it.
     */
    public static ScanObservation scan(
            LdapContext context, String fullSearchBase)
            throws NamingException, IOException {

        final int pageSize = 250;
        final int maxPages = 1000;
        byte[] cookie = null;
        long observedCount = 0;
        int pages = 0;
        Integer lastEstimate = null;

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid", "cn"});
        controls.setTimeLimit(5000);

        do {
            if (pages >= maxPages) {
                throw new IllegalStateException(
                        "Exceeded maxPages: scan incomplete");
            }

            // Important: same LdapContext and same base/filter/scope.
            context.setRequestControls(new Control[] {
                    new PagedResultsControl(
                            pageSize, cookie, Control.CRITICAL)
            });

            NamingEnumeration<SearchResult> results = context.search(
                    fullSearchBase,
                    "(objectClass=inetOrgPerson)",
                    controls);

            try {
                while (results.hasMore()) {
                    SearchResult entry = results.next();
                    // Only counting in this example; production can map/process.
                    if (entry != null) {
                        observedCount++;
                    }
                }
            } finally {
                results.close();
            }
            pages++;

            PagedResultsResponseControl pageControl = null;
            Control[] responses = context.getResponseControls();
            if (responses != null) {
                for (Control response : responses) {
                    if (response instanceof PagedResultsResponseControl p) {
                        pageControl = p;
                        break;
                    }
                }
            }

            if (pageControl == null) {
                throw new NamingException(
                        "Missing Paged Results Response Control");
            }

            int estimated = pageControl.getResultSize();
            // In RFC 2696, 0 may mean no estimate available.
            lastEstimate = estimated > 0 ? estimated : null;
            cookie = pageControl.getCookie();

        } while (cookie != null && cookie.length != 0);

        return new ScanObservation(
                observedCount, pages, lastEstimate);
    }
}
~~~

**Key points in the code:**

1. `new PagedResultsControl(pageSize, cookie, Control.CRITICAL)` requests pagination. The initial `cookie` parameter may be `null` per the JNDI API; subsequent calls use server-issued bytes.
2. `NamingEnumeration<SearchResult>` must be fully iterated and closed on every search before evaluating completeness.
3. `context.getResponseControls()` retrieves the response controls received by the LDAP provider.
4. `getResultSize()` is treated strictly as an **estimate**. The code converts `0` to `null` in the observation DTO, meaning **no useful estimate**, not a total of zero.
5. `getCookie()` drives the loop. A `null` or zero-length cookie is the termination condition—not the page size.
6. If the response control is missing, raise an error: **never** turn partial results into a full scan.
7. `maxPages` protects the application against unbounded scans. Reaching the limit while pages remain means the scan is **incomplete**.

This is a **JNDI mechanics example** accepting a pre-configured `LdapContext`, not demonstrating password-based context setup. Production applications must create contexts over trusted LDAPS/StartTLS, manage secrets securely, enforce timeouts, ACLs, and connection lifecycles. Never invoke this per HTTP request just to count directory totals.

### 6.2. Is a Missing Estimate an Error?

No. RFC 2696 allows servers to send `size=0` when no estimate is available; this **does not mean pagination failed**. A search sequence can still run to completion and process all accessible entries within scope. Errors to report include situations such as:

- The server does not support the required paging control.
- The expected response control is missing.
- The search hits a time/size/admin limit or unhandled referral.
- A cookie is rejected due to a changed connection/server/search.
- The scan is cut short by `maxPages`, timeout, mapper error, or downstream failure.

In reporting, separate `estimateAvailable` from `scanCompleted`. **Never conflate "no estimate" with "no data"**.

## 7. Spring LDAP Implementation: Sequential Next, No Arbitrary Page Numbers

On Spring LDAP 4.1+, `PagedResultsControlExchangeDirContextProcessor` handles request/response paging controls; older versions provide `PagedResultsDirContextProcessor`. When multiple search calls are needed for one cookie sequence, use `SingleContextSource` to maintain the same context.

### 7.1. Spring Boot Configuration

Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

`application.yml`:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
    base-environment:
      "com.sun.jndi.ldap.connect.timeout": "3000"
      "com.sun.jndi.ldap.read.timeout": "7000"

directory:
  paging:
    size: 100
    max-pages: 50
~~~

`directory.paging.*` are **application-defined properties**, not auto-configured Spring Data LDAP options. Page size must be validated and bounded by server policy, memory, and concurrency; never accept an arbitrarily large number directly from an HTTP client.

The bind account should only hold search/read permissions for the required branch—never use a directory administrator account merely to browse pages. LDAPS connections must verify server certificates; never fall back to unencrypted `ldap://` on TLS errors.

### 7.2. Sequential Reading with `LdapTemplate`

The snippet illustrates a **sequential traversal and page-processing job**, not an HTTP endpoint allowing `?page=40`:

~~~java
import java.util.List;
import java.util.function.Consumer;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;
import org.springframework.stereotype.Service;

@Service
public final class SequentialDirectoryScanner {

    private final ContextSource contextSource;

    public SequentialDirectoryScanner(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public record PersonRow(String uid, String displayName) {}

    public record ScanStats(long entries, int pages) {}

    public ScanStats scan(Consumer<PersonRow> consumer) {
        if (consumer == null) {
            throw new IllegalArgumentException("consumer is required");
        }

        final int pageSize = 100;
        final int maxPages = 50;

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid", "cn"});
        controls.setTimeLimit(5000);

        AttributesMapper<PersonRow> mapper = attributes ->
                new PersonRow(
                        attributes.get("uid").get().toString(),
                        attributes.get("cn").get().toString());

        var pager =
                new PagedResultsControlExchangeDirContextProcessor(pageSize);

        return SingleContextSource.doWithSingleContext(
                contextSource,
                operations -> {
                    long observed = 0;
                    int pages = 0;

                    do {
                        if (pages >= maxPages) {
                            throw new IllegalStateException(
                                    "Cookie still present but exceeded maxPages");
                        }

                        List<PersonRow> page = operations.search(
                                "ou=people",
                                "(objectClass=inetOrgPerson)",
                                controls,
                                mapper,
                                pager);
                        pages++;

                        for (PersonRow entry : page) {
                            consumer.accept(entry);
                            observed++;
                        }
                    } while (pager.hasMore());

                    return new ScanStats(observed, pages);
                },
                true, false, false
        );
    }
}
~~~

**Notes on this example:** the API above targets **Spring LDAP 4.1+**; older versions require the corresponding processor. The mapper assumes test entries have both `uid` and `cn`. Production code must handle missing attributes/ACLs, mark scans failed when the consumer throws, and avoid holding all pages in RAM.

`SingleContextSource.doWithSingleContext` retains the context for the entire sequence; the cookie lives inside `pager`. `hasMore()` is the signal to continue; **there is no `pager.goToPage(40)`**. To run a new scan with a different base/filter, you must start a fresh query sequence and processor.

### 7.3. How Do You Obtain the Estimate in a Spring LDAP Application?

The Spring LDAP paging processor manages controls and cookies. The exact API to **read the size estimate** can depend on the processor/version (for instance, legacy processors offered result-size accessors). When your product genuinely needs the estimate field, check your version's API and take only the value from the **paged results response control**, like JNDI's `PagedResultsResponseControl.getResultSize()` in section 6. Never deduce totals from traversed page counts or multiply `pageSize × pageNumber`.

A service can return all three fields together:

~~~java
public record DirectoryScanProgress(
        long processedEntries,
        boolean scanCompleted,
        Integer estimatedTotalOrNull) {
}
~~~

`estimatedTotalOrNull == null` means the server had no useful estimate; `scanCompleted` is a separate flag, true only when cookies are exhausted without errors. In a typical paginated search API, you can **omit the estimate field entirely** if there is no clear product need.

## 8. API/UI Design: Prefer Next, Never Promise "Page x / y" Without Basis

### 8.1. A UI Pattern Suited to Sequential Paging

Sample UI display:

~~~text
Employee Directory
Search: [Nguyen]

Showing 100 results
[Previous]   [Next]

Estimated about 8,300 results (if server provides an estimate)
~~~

States to represent:

| State | Recommended UI | Why? |
| --- | --- | --- |
| Continuation cookie present. | **Next** button enabled. | Can fetch the next page in the same query sequence. |
| On first page, no prior pages cached. | Hide/disable **Previous**. | Protocol defines no backward cursor. |
| Limited number of prior pages cached. | **Previous** can display cached pages. | Not a backward LDAP cookie query. |
| Terminating cookie received. | Disable **Next**, optionally show "End of results". | Search sequence is complete. |
| Estimate is 0/absent. | Omit total count. | `0` must not be interpreted as an exact total. |
| Server provides non-zero estimate. | "About N results". | Avoid giving the impression of an exact `COUNT(*)`. |
| Connection fails mid-pages. | Error / "Restart search". | Do not resume an old cookie on an arbitrary context. |

Do not render **1 2 3 … 83** page buttons if the backend only uses RFC 2696 and lacks an arbitrary-page-access strategy. The UI should not promise a capability the server does not provide.

### 8.2. Data Contract for a "Next" API

An application API could use a shape like:

~~~json
{
  "items": [
    {
      "id": "corp-ad:00112233-4455-6677-8899-aabbccddeeff",
      "displayName": "Lan Nguyen"
    }
  ],
  "hasNext": true,
  "nextPageToken": "opaque-application-token",
  "estimatedTotal": 8300,
  "totalKind": "ESTIMATE"
}
~~~

Here `nextPageToken` is an **application token** within a properly designed stateful/snapshot backend, **not a raw LDAP cookie**. If the backend does not maintain/retrieve state across requests, **never emit a fake token** merely to satisfy UI styling. When no estimate exists, return `estimatedTotal: null` and `totalKind: "UNKNOWN"`.

**Architecture warning:** Keeping an open LDAP connection across multiple HTTP requests solely to preserve a cookie can cause connection pool exhaustion, timeouts, leaks, and resource contention. A multi-user system should not treat "each directory viewer holds an LDAP connection for minutes" as the default design. If persistent multi-page browsing is required, consider a snapshot/cache or dedicated search service.

### 8.3. Binding Tokens to Identity and Search Criteria

If building a stateful API, search session tokens must:

- Be bound to the authenticated **caller/tenant**, unusable across users.
- Be bound to normalized, validated base/scope/filter/sort/projection; when the user changes filters, start a new search.
- Enforce **TTLs and capacity caps** on cache size, concurrent sessions, and stored pages.
- Never expose DNs, service account credentials, or raw LDAP cookies in URLs/logs.
- Clean up state upon logout, expiration, or permission changes.
- Never promise cursors survive restarts/replica switches if the backend does not support that.

Add such machinery only when product requirements clearly demand it; for internal features browsing a few pages, a simple **Next** UI with data bounds is simpler and safer.

## 9. Four Options When Jumping to Arbitrary Positions Is Truly Needed

| Option | Can jump to page k? | Trade-offs / conditions |
| --- | --- | --- |
| **Pure RFC 2696** | **Not directly**; reaching k requires sequential traversal. | Minimal provider dependency, but costs k requests and requires the same connection. |
| **Caching viewed pages** | Only already-cached pages. | Uses memory/storage, needs TTL/ACL handling; not a directory-wide snapshot. |
| **Virtual List View (VLV) + server-side sort**, if supported by provider. | Can request a window around an **offset** and receive a count estimate. | Extended control, not universal across LDAP servers; requires matching sort/index/policy. |
| **Snapshot/index in a database or search service** | Supports offset, keyset, and counts against the snapshot/index. | Requires sync, PII security, introduces sync lag and operational cost. |

Additionally, if users simply want to find a person by a known key, **exact lookup/search by stable ID or username** is vastly better than hunting via "page 40".

### 9.1. Virtual List View (VLV) Is Not RFC 2696

Some directories support LDAP **Virtual List View**, typically paired with **server-side sorting**. VLV can request a **result window around an offset** instead of forcing sequential cookie traversal across every page.

~~~text
Client requests:
  sort by cn
  fetch window around position 3,900

Server (if VLV + matching sort supported):
  returns result window + control metadata/estimate
~~~

However:

- VLV **is not part of Simple Paged Results**.
- Not all OpenLDAP/AD/proxy/managed providers support it identically; schema, indexes, permissions, and query policies affect behavior.
- Control OIDs and usage must be verified **per server**.
- Ordering can shift as entries are added/deleted/renamed; offsets do not automatically create a stable snapshot.
- VLV returned/estimated counts should likewise not be assumed exact.

**Choose VLV only when random access is genuinely required and your current server explicitly supports it**—never assume VLV across all LDAP endpoints.

### 9.2. Keyset/Seek Pagination on a Sorted Attribute

Another option is querying relative to the last seen key value: e.g., starting at `uid` greater than a value per ordering rules. However, LDAP filters and matching rules **are not SQL `WHERE uid > x ORDER BY uid`** in general:

1. Not every attribute has a server-supported ordering matching rule.
2. Filter `(uid>=x)` is only a **schema comparison predicate**, not a guarantee of result ordering.
3. Reliable seek pagination requires **server-side sort** or provider-guaranteed ordering, a unique key, and logic preventing duplicates/omissions when data changes.
4. DNs/usernames are unstable across renames/username changes; if used as position keys, special handling is needed.

Do not treat "switch to `uid>=lastUid`" as a generic trick for jumping to arbitrary pages. It also does not solve going directly to page 40 when that page's starting key is unknown.

### 9.3. Dedicated Snapshot/Index for Data-Table UX

For an admin screen needing filtering, sorting, page jumping, backward paging, and total counts, a cleaner architecture is usually:

~~~mermaid
flowchart LR
    A["LDAP server"] --> B["Paged sync job<br/>stable ID + reconciliation"]
    B --> C["Database snapshot / search index"]
    D["HTTP UI"] --> E["Query API with authz, sort, page"]
    E --> C
    C --> F["Data page + total with timestamp"]
    F --> D
~~~

In this model:

- Sync LDAP using `LdapTemplate` and appropriate pagination.
- Link identities by `(provider_key, stable_external_id)`; `DN`, `cn`, and `uid` can change.
- Enforce ACL/tenant policies in the **query API layer** before returning snapshot data.
- The database provides indexes/sorting and exact counting over the stored dataset; expose an **asOf** timestamp and **lastSuccessfulSync** status.
- Totals reflect counts in the **snapshot/index at the synced timestamp**, without claiming equality with live LDAP counts if sync lag exists.

This does not bypass LDAP permissions: reading from the directory still obeys ACLs and transport security, and the database copy requires proper authorization, encryption, and retention controls.

## 10. Consistency: Both Estimated Totals and Pages Can Shift

RFC 2696 does not guarantee all pages reflect **one snapshot**. During a scan, entries may be added, deleted, moved across OUs, or modified. Consider:

~~~text
T0: Search starts, server estimates 8,300
T1: Client receives page 1
T2: 50 new accounts created, 10 accounts deleted
T3: Client receives page 2, server estimate may change
T4: Client finishes scan
~~~

Even if every page completes without error:

- `estimate=8,300` at T0 is not the exact total at T4.
- `observedCount` may not match a snapshot at either T0 or T4.
- Without guaranteed sorting/snapshots, entries may reappear or be skipped under specific concurrent edits/topologies.
- When identity tracking is required, use stable IDs to deduplicate and reconcile after a full scan.
- Using `estimatedTotal` to render page numbers can cause the "last page" to jump around confusingly in the UI.

### 10.1. Does the Sort Control Provide a Snapshot?

Not completely. **Server-side sorting (RFC 2891)** requests result ordering by an attribute when supported, but does not turn a paged search sequence into an immutable snapshot. Sorting also carries resource costs, requires matching rules/indexes, and faces permission limits. Seeing a sorted page should not lead users to assume the total page count is fixed.

### 10.2. Full Scans for Synchronization

If the goal is employee reconciliation:

1. Attach each entry to a provider-stable ID, such as `entryUUID` on RFC 4530 directories or properly decoded binary `objectGUID` in AD.
2. Perform idempotent upserts into the database with a unique constraint on `(provider_key, external_id)`.
3. Record `run_id`, `observedCount`, `pageCount`, and status `COMPLETE/PARTIAL/FAILED`.
4. Mark absent entries only after an error-free **full scan** with sufficient scope, paired with appropriate grace-period/cross-check policies.
5. Never use the size estimate to detect deleted entries or decide whether enough pages were read.

**Estimates aid UX and capacity planning; they are not a source of truth for deleting or disabling users.**

## 11. Access Permissions: "Total Result Count" Can Also Be Sensitive

An application using `cn=app-reader,ou=services,...` may be able to search more entries than an ordinary HTTP user is allowed to view. **LDAP ACLs** govern the bind account; **Spring Security/business authorization** governs data returned to callers.

### 11.1. When an Estimate Comes from a Broad Search

Suppose:

~~~text
Bind account: permitted to search ou=people containing 8,300 people
HTTP caller: only permitted to view ou=engineering containing 450 people
~~~

Returning `estimatedTotal=8300` directly to an Engineering caller can leak **out-of-scope organizational size**. Likewise, you cannot fetch estimate 8,300, filter down to 450 items in Java, and still show "8,300 results." Search base/filter and every displayed count must stay within the **authorized scope**.

### 11.2. Required Safeguards

- Restrict search base, filter, scope, and returning attributes per use case; never accept arbitrary values from HTTP clients.
- Use `LdapQueryBuilder.where(...).is(value)` or `EqualsFilter` to escape filter values per RFC 4515.
- Use `LdapNameBuilder`/`Rdn` when constructing DNs; DN escaping differs from filter escaping.
- Use TLS (LDAPS or proper StartTLS), verify hostname/CA, and manage bind passwords via a secret manager.
- Enforce tenant/OU/object authorization and rate limits; never rely solely on service-account read permissions.
- Never log raw cookies, bind secrets, raw filters containing PII, or entire entries.
- Cap concurrent connections/scans; avoid holding LDAP connections across HTTP requests.
- Never treat an empty search result caused by ACLs as proof that a user does not exist or left the company.

### 11.3. Is a Cookie Sensitive Data?

RFC 2696 does not classify cookies as login credentials, yet they are **server-issued opaque state** that may be tied to a session/search. Treat them as internal state: do not decode them, put them into analytics/public URLs, let other users reuse them, or retain them longer than needed. If issuing application tokens, bind them to identity, permissions, TTL, and tamper protection.

## 12. Cost of Simulating Page Jumps and Application Limits

Suppose a directory has around 50,000 entries, page size is 100, and the UI lets users enter `page=400`. Just to reach that page using pure RFC 2696, the client might need roughly **400 pages** (40,000 entries scanned/returned by the server) and discard the first 399 pages. Many users doing this concurrently can heavily strain the directory.

An API should enforce limits:

| Limit | Example policy | Purpose |
| --- | --- | --- |
| `pageSize` | 20–100 for interactive UI. | Reduces payload/PII per request. |
| `maxSequentialPages` | Disallow traversing more than 10 pages for one deep-jump request. | Blocks disproportionately expensive requests. |
| `maxConcurrentScans` | System-wide/tenant quota. | Prevents exhausting the LDAP connection pool. |
| `scanDeadline` | Overall job/thread deadline. | Avoids holding contexts indefinitely. |
| `cacheTtl` | Short expiration and max cached pages. | Prevents stale data / prolonged memory retention. |
| `maxEstimatedTotalDisplayed` | Only display estimates within authorized scope. | Prevents information leakage via totals. |
| `maxPagesToCount` | Explicit cap on counting operations. | Prevents every "how many users?" click from triggering a full scan. |

Values in the table are **application policy examples** only. Choose limits based on server policy, SLAs, user count, entry size, and audit requirements. If deep jumping is a frequent requirement, use verified VLV or a dedicated snapshot/index instead of raising simulation quotas.

### 12.1. Distinguishing Page Size from Result Limits

`LdapQueryBuilder.countLimit(100)` caps search results at the API level and **does not create a paging cursor**. When using RFC 2696, `pageSize=100` is the **requested entries per page**, while continuation across pages is governed by cookies. Never set `countLimit(100)` and invoke the identical filter 400 times hoping to "reach page 400": it may simply return **the exact same first 100 entries**.

## 13. Testing Both Cursors and Total Estimates Properly

### 13.1. Checking Server Capability

On an authorized **test** directory, use `ldapsearch` to query the root DSE:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "" -s base "(objectClass=*)" supportedControl
~~~

Look for RFC 2696 OID `1.2.840.113556.1.4.319`. Not seeing the OID is not conclusive proof the server lacks support; check permissions, proxies, and provider docs, then test paging per lab policy.

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  -E pr=100/noprompt \
  "(objectClass=inetOrgPerson)" dn uid cn
~~~

CLI `-E pr=100/noprompt` (OpenLDAP tools) verifies server paging support and automatic continuation; **it does not mean Java automatically keeps the right connection**. `-W` prompts interactively for password; never put secrets on the command line.

### 13.2. Core Test Matrix

| Scenario | Action | Expected outcome |
| --- | --- | --- |
| Server returns positive estimate. | Paged response has `size=1000`. | UI says "estimated", never claims an exact count. |
| Server returns `size=0` with cookie remaining. | Read first page then inspect response control. | **UNKNOWN estimate**, `hasNext=true`. |
| Server returns `size=0` and zero entries. | Query empty dataset with terminating response. | Scan ends, `observedCount=0`; distinguish estimate metadata. |
| Page has 60 entries with pageSize 100, cookie remains. | Check loop logic. | Continues; does not break just because the page is short. |
| Page has full 100 entries, terminating cookie. | Check loop logic. | Stops; does not request an extra page just because 100 arrived. |
| Want page 40 but only have page 1 cookie. | Send `page=40`. | API does not claim direct access; requires separate policy/solution. |
| User clicks **Previous**. | Currently on page 3. | Uses only cached prior pages or a dedicated strategy; never increments/decrements cookies. |
| Cookie expires or backend switches. | Failover from server A to B. | Detects error, restarts search; does not blindly reuse old cookie. |
| User changes filter. | From `cn=Nguyen` to `cn=Tran`. | Starts a new sequence; does not reuse cookie. |
| Directory mutates during scan. | Add/rename/delete test entries. | Do not claim snapshot/exact total. |
| Caller restricted to one OU. | Search another tenant. | No out-of-scope items or estimatedTotal leaked. |
| Missing Paged Results Response Control. | Server omits control. | Reports FAILED or unsupported; never turns partial data into COMPLETE. |
| Mapper error on page 5. | Consumer throws exception. | Scan FAILED; observedCount not reported as total. |
| `maxPages` reached while cookie remains. | Configure low limit. | Reports PARTIAL/FAILED; never claims full read. |
| Server size/time/admin limit. | Query triggers policy limit in test. | Classifies error clearly; never treats partial count as exact. |
| Same data, different ACL accounts. | Search as reader-a vs. reader-b. | Result count/estimate may differ by permission; never escalate privileges. |

### 13.3. Unit Testing Missing Estimate Handling

Isolate `size` interpretation logic from LDAP/JNDI code for testing:

~~~java
import java.util.OptionalInt;

public final class LdapResultEstimate {
    private LdapResultEstimate() {}

    public static OptionalInt fromResponseSize(int responseSize) {
        if (responseSize <= 0) {
            return OptionalInt.empty();
        }
        return OptionalInt.of(responseSize);
    }
}
~~~

JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class LdapResultEstimateTest {

    @Test
    void zeroMeansUnknownNotExactZero() {
        assertTrue(LdapResultEstimate.fromResponseSize(0).isEmpty());
    }

    @Test
    void positiveValueIsOnlyAnEstimate() {
        var estimate = LdapResultEstimate.fromResponseSize(8300);
        assertEquals(8300, estimate.orElseThrow());
    }
}
~~~

These two tests verify the contract of **application helper code**, not whether a real server returns `size=0`/`8300`. Integration tests are required to observe directory response controls, cookies, and ACLs. If the UI requires an exact count, design and test a separate counting source with a defined timestamp and scope.

## 14. Case-Study Exercise

An HR application uses Spring LDAP to read **roughly 21,500 employees** from `ou=people,dc=company,dc=internal`. The administrator confirms the server supports RFC 2696, and the application chooses `pageSize = 200`. Users want:

- First page of 200 employees; **Next / Previous** buttons.
- Jump directly to page 55.
- See "Total employees: 21,500" and "Page 1 / 108".
- Ability to change the department filter.
- Tenant-scoped data visibility.

On the first query, the server returns `size=21500` and cookie `A`. On the second page, the server returns `size=0` while cookie `B` remains. Several employees are being moved across OUs during the scan.

**Questions:**

1. Can page 55's cookie be derived from `pageSize=200` and `55`? Explain.
2. If walking sequentially from the start to page 55, roughly how many searches must the client run and how many entries are traversed?
3. Does `size=21500` prove the exact employee count? What does `size=0` on page two mean?
4. Can "Page 1 / 108" be displayed as an exact figure? How should the UI phrase it?
5. The user clicks **Previous** on page three: why isn't having page two's cookie sufficient to guarantee backward navigation? Propose a reasonable approach.
6. When switching the filter from Engineering to Finance, can the old cookie be reused?
7. Should a dedicated LDAP connection be held per user HTTP session for 30 minutes to keep cookies alive? List the risks.
8. If the product strictly requires a page-jump control, compare server-supported VLV against a snapshot/index database.
9. If the caller can only view tenant A while the service account reads the entire company, whose scope must govern the "estimated total"?
10. When an entry moves between pages, why can't `observedCount` serve as a point-in-time snapshot count?
11. Write the proper stopping condition for a paged search and how to handle a missing response control.
12. If using a snapshot database, what information should be shown so users understand data freshness?

**Suggested answers:**

- (1) No. Cookies are opaque server tokens and cannot be derived from offsets.
- (2) Roughly **55 searches**, and if the server returns full 200-entry pages, roughly **11,000 entries traversed/returned** to reach the end of page 55. Actual cost depends on server, network, and data churn.
- (3) `21500` is only an estimated total; `0` in the next response means the server has no useful estimate—it **does not** prove no employees remain.
- (4) If displaying page numbers, label them **"estimated"**; better yet, show "Loaded 200 — Next" with `hasNext`. When exact totals are required, use a separate snapshot source with an explicit sync timestamp.
- (5) Use bounded caching of prior pages, or a snapshot/index; do not treat cookies as durable backward cursors.
- (6) No. A new filter requires a new search sequence.
- (7) Not recommended as a default: exhausts LDAP connections, causes timeouts, leaks state, and couples to backend affinity. Use bounded jobs/caches/indexes instead.
- (8) VLV requires server-side sorting, explicit support, and specific policies; a snapshot database handles random-access UX better at the cost of sync lag and PII protection.
- (9) It must match the scope **permitted to the HTTP caller**; never leak estimates for other OUs/tenants.
- (10) RFC 2696 does not create snapshots; entries can be added/deleted/renamed mid-scan.
- (11) Stop on an empty cookie; missing control or mid-search errors → FAILED; never use `observedCount` as a full total.
- (12) Display `asOf`, `lastSuccessfulSync`, or a freshness label indicating when data was updated; all sorting/totals are computed over the authorized snapshot scope.

## 15. Key Takeaways

**LDAP Simple Paged Results is a cookie-based next-page mechanism, not an arbitrary-page jump mechanism.** Clients cannot compute page k's cookie from `k × pageSize`, and RFC 2696 defines no standard backward page cursor. If you need **Previous**, cache viewed pages within bounds; if deep jumping is essential, consider provider-supported VLV/server-side sort or a snapshot/index database.

**`size` in the Paged Results Response Control is an estimate**, which can be `0` when unavailable. Never treat it as an exact total, never infer a guaranteed final page number from it, and never use it to delete absent records. A safe design separates `observedCount`, `estimatedTotal`, and `scanCompleted`; keeps cookies on the proper connection; enforces TLS/ACL/authorization, time and page caps; and clearly communicates freshness for any snapshot-backed results.

### References

- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696)
- [RFC 2891 — LDAP Control Extension for Server Side Sorting of Search Results](https://www.rfc-editor.org/rfc/rfc2891)
- [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4515 — LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [Spring LDAP — Basic Usage and LdapTemplate](https://docs.spring.io/spring-ldap/reference/basic.html)
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [Java SE 17 — PagedResultsResponseControl](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/PagedResultsResponseControl.html)
- [Java SE 17 — PagedResultsControl](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/PagedResultsControl.html)
