# Distinguishing Application-Side Sorting from Full-Result Sorting

In **SPRING_DATA_LDAP**, Java applications (for example using Java 16+ records and Spring LDAP control API 4.1+) access directories by DN (*Distinguished Name*), `objectClass`, and schema. When querying lists of users, groups, or devices, applications often need to sort by `cn`, `sn`, `uid`, or a business attribute. It is crucial to identify **which dataset is actually being sorted**: the entire LDAP result set or only the entries downloaded for a single page.

Application-side sorting can use a `Comparator` to sort a Java `List`. This produces a valid global sort if the application has already retrieved every matching entry beforehand. If the application fetches just one page and sorts that page, ordering holds only within that page; when pages are concatenated, the combined list may no longer be sorted.

LDAP server-side sorting uses the **Server Side Sort control** in `SearchRequest`. When properly combined with the **Paged Results control**, the server sorts the entire result set before splitting it into pages according to RFC 2891's recommended behavior. This is the right approach when you need to display page 1, page 2, etc., in a consistent global order without pulling every entry into the application.

After this lesson, you will be able to:

- Distinguish full-dataset sorting, single-page sorting, and UI-side sorting.
- Explain why sorting each page individually fails to produce global ordering.
- Choose between Java-side sorting and LDAP server-side sorting based on dataset size and pagination needs.
- Understand the roles of RFC 2891 Server Side Sort and RFC 2696 Paged Results.
- Use Spring LDAP's `SortControlExchange`, `ControlExchangeDirContextProcessor`, and `PagedResultsControlExchangeDirContextProcessor`.
- Inspect response controls to verify whether the server actually performed the sort.
- Achieve stable ordering using a unique secondary sort key and handle data mutations during pagination.
- Recognize the limitations of Spring Data LDAP repositories regarding sorting and paging.

## 1. A Sort Requirement May Refer to Three Different Datasets

Before choosing an API, clearly define the sort scope.

| Approach | Dataset being sorted | Guarantees global order? |
|---|---|---|
| Java sorts all downloaded results | All entries completely fetched by the application | Yes, across the completely fetched set |
| Java sorts each page after receiving it | Only the entries in the current page | No |
| LDAP Server Side Sort | Entire set of entries matching `SearchRequest` | Yes, if the server confirms sort success |
| UI sorts currently loaded data | Rows already loaded into the browser | Only within the loaded subset |

### 1.1. Example Showing Why Per-Page Sorting Fails

Suppose the directory has five users and the global order by `cn` should be:

```text
An, Binh, Chi, Dung, Hoa
```

The server returns unsorted results, three entries per page:

```text
Page 1 received: Chi, Hoa, An
Page 2 received: Dung, Binh
```

The application sorts each page separately:

```text
Page 1 after sorting: An, Chi, Hoa
Page 2 after sorting: Binh, Dung

Concatenated two pages:
An, Chi, Hoa, Binh, Dung
```

Each page is sorted ascending internally, yet the overall list is not ascending: `Binh` appears after `Hoa` even though it belongs before. As the UI moves from page 1 to page 2, users see the ordering jump backward.

If you download all five entries and sort, Java produces the right order `An, Binh, Chi, Dung, Hoa`. However, with hundreds of thousands of entries, downloading everything just to display the first page wastes bandwidth, memory, and time.

### 1.2. Without a Sort Control, There Is No Default Order to Rely On

LDAP Search does not promise to return entries in DN order, insertion order, `cn` order, or backend physical order. If a request omits a sort control, the returned order is not a stable contract for UI or business logic.

Do not write tests that pass by accident merely because a test directory happens to return entries in insertion order. Whenever meaningful ordering is required, specify sort keys explicitly and verify the result.

## 2. Application-Side Sorting: Suited for Small, Complete Result Sets

Application-side sorting means:

1. Execute the LDAP Search.
2. Collect all required entries into a collection.
3. Map entries into Java objects.
4. Sort the collection with a `Comparator`.

### 2.1. Example: Sorting a Completely Loaded List

Suppose the application has queried all users in an OU and mapped them to `PersonSummary`:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

record PersonSummary(String uid, String cn) {}

class PersonDirectory {

    List<PersonSummary> sortAllByCommonName(
            List<PersonSummary> allPeople) {

        List<PersonSummary> sorted = new ArrayList<>(allPeople);

        Comparator<PersonSummary> byName =
                Comparator.comparing(
                        PersonSummary::cn,
                        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER))
                .thenComparing(
                        PersonSummary::uid,
                        Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER));

        sorted.sort(byName);
        return sorted;
    }
}
```

Here:

- `nullsLast` places entries missing `cn` at the end.
- `CASE_INSENSITIVE_ORDER` performs case-insensitive string comparison per Java rules.
- `uid` serves as a secondary key to break ties among entries sharing the same `cn`.
- Copying into an `ArrayList` avoids mutating the collection owned by the caller.

`String.CASE_INSENSITIVE_ORDER` is not locale-aware collation. If business requirements demand diacritic handling, Vietnamese alphabetical order, or a specific locale, define an appropriate `Collator` and use it consistently. Java sort output may also differ from the LDAP server if schema matching rules/collations differ.

### 2.2. Conditions for Java Sort to Produce Global Ordering

Application-side sorting only produces global ordering when the input collection holds **every entry belonging to the target result set**. If the collection is truncated by:

- A single page.
- `sizeLimit` or count limit.
- An overly narrow search scope.
- Unfollowed referrals.
- A query reading only part of an OU.
- Entries skipped due to errors/partial results.

then Java sorts only what was received. No comparator can recover entries that were never fetched.

### 2.3. Cost and Limits

For `n` entries:

- Collection memory typically scales as `O(n)`.
- Standard comparison sorting takes roughly `O(n log n)` comparisons.
- The application must transfer all mapped attributes over the network before sorting.
- First-page response latency depends on downloading the entire result set.

Local sorting fits well when:

- The dataset is small and clearly bounded.
- The application needs custom sorting logic unsupported by the LDAP server.
- All data is already loaded in full for another business purpose.
- Sorting relies on computed properties derived after object mapping.

Never use this approach to simulate global pagination over a large directory by loading all entries on every request.

### 2.4. Do Not Sort One Page and Label It as Globally Sorted

If a feature genuinely only needs in-page sorting, label its scope clearly—for instance, "sort the 50 results currently shown." Never expose a `findPageSorted(...)` API that leads callers to believe page 2 continues the same global order.

A sort button in a UI must also clarify whether it sorts the entire loaded dataset or only rows on the current page. When the server delivers the next page, the UI cannot manufacture global order by sorting that page in isolation.

## 3. LDAP Server Side Sort: Asking the Server to Sort the Full Search Result

RFC 2891 defines two controls:

- **Sort Key Request Control**: client sends the list of attributes and desired sort directions.
- **Sort Key Response Control**: server reports whether sorting succeeded or failed.

The request control OID is `1.2.840.113556.1.4.473`; the response control OID is `1.2.840.113556.1.4.474`.

The client can request one or more sort keys, ordered from highest to lowest priority. For example:

```text
Sort keys:
1. cn ASC
2. uid ASC
```

The server sorts by `cn`; when multiple entries share the same `cn`, `uid` breaks ties within that group.

### 3.1. Sort Control Is Not a Filter

Filters determine which entries match. Sort controls determine the order in which matching entries are returned.

```text
SearchRequest
  base   = ou=people,dc=example,dc=org
  scope  = SUBTREE
  filter = (objectClass=inetOrgPerson)
  sort   = cn ASC, uid ASC
       |
       v
Server filters entries per filter
       |
       v
Server sorts all matching entries by sort keys
       |
       v
Server sends SearchResultEntry items in sorted order
```

The sort control does not alter the filter, base DN, or scope. Nor does it cause the server to return every entry attribute; projections and ACLs still govern which attributes are returned.

### 3.2. The Server Must Confirm Sorting Occurred

Never look at the order of just the first few entries to conclude the server sorted the results.

Per RFC 2891:

- If the sort control is unsupported and marked critical, the server must return `unavailableCriticalExtension` and omit search entries.
- If the control is non-critical, the server may ignore the request and process the Search as if no sort control were present.
- If the server cannot sort by the requested keys, the response control contains an error result code; with a non-critical request, the server may return unsorted entries.
- The client is only guaranteed sorted results when `sortResult` in the response control is `success (0)`.
- If the response control is missing, the client should assume the sort control was ignored.

Common sort result codes you may encounter:

| Result code | Meaning |
|---|---|
| `success (0)` | Server sorted according to the requested keys |
| `timeLimitExceeded (3)` | Could not finish sorting before the time limit |
| `strongAuthRequired (8)` | Server refuses to return sorted results over an insufficiently secure connection |
| `adminLimitExceeded (11)` | Result set exceeded the server's sort limit |
| `noSuchAttribute (16)` | Sort key attribute not recognized |
| `inappropriateMatching (18)` | Incompatible matching rule |
| `insufficientAccessRights (50)` | Insufficient permissions to sort |
| `busy (51)` | Server is busy |
| `unwillingToPerform (53)` | Server refuses to perform sorting |

Search result code and sort result code are two independent statuses. A Search can succeed while the sort control reports failure or goes unexecuted if the control was non-critical.

### 3.3. Choosing Schema-Compatible Sort Keys

A sort key must be an attribute with an ordering matching rule matching its data type:

- `cn`, `sn`, `uid`: typically strings; verify the ordering rule and matching rule used by the server.
- `employeeNumber`: if defined as a string, comparisons may be lexical (`"100"` may precede `"20"`), not numeric.
- Timestamps/numbers: require schemas and matching rules matching the data type; do not assume numeric strings compare numerically.
- Multi-valued attributes: RFC 2891 recommends the server use the lowest value per the ordering rule unless another control overrides it.
- Missing attributes: treated as `NULL`; per RFC 2891, `NULL` sorts after all valid values in ascending order and before them in reverse order.

Verify schema, data, and ACLs on sort key attributes. Depending on implementation/policy, a server may refuse sorting on an attribute even if reading it is allowed—or vice versa.

### 3.4. Creating Stable Order with a Secondary Key

Sorting by a non-unique attribute such as `cn` can yield multiple tied entries:

```text
cn=Lan Nguyen, uid=lan01
cn=Lan Nguyen, uid=lan02
cn=Lan Nguyen, uid=lan03
```

If sorting only by `cn`, the order among these three entries is undefined by the key. As users step through pages, ordering within tied groups can shift between queries.

Add a secondary key that is unique within the search scope:

```text
cn ASC, uid ASC
```

If `uid` is unique only within a single OU while `SearchRequest` spans multiple OUs/tenants, pick a secondary key unique across the entire search scope—such as a globally unique identifier or DN if the server supports an appropriate ordering rule. Never assume every attribute named `uid` is directory-wide unique.

Stable ordering makes pagination predictable, but does not create a transactional snapshot of the whole directory; data changes between pages can still affect results.

## 4. Combining Server Side Sort with Paged Results

RFC 2696 defines the Paged Results control so clients can request results page by page. The server returns an opaque cookie; the client sends that cookie in the next `SearchRequest` to fetch the next chunk of the same result sequence.

When combining RFC 2891 Sort control and RFC 2696 Paged Results:

1. The server applies sort keys across the entire result set per RFC 2891's recommended behavior.
2. The server then returns pages from that sorted set.
3. The sort key list must be included in every `SearchRequest` of that paging sequence.
4. The sort key list must not change between `SearchRequest` calls in that sequence.
5. Per RFC 2891, the server should sort the entire result set rather than sorting each page individually, which would produce incorrect ordering for the client.

Example:

```text
Full order after server sort:
An, Binh, Chi, Dung, Hoa, Khoa, Lan

Page size = 3

Page 1: An, Binh, Chi
Page 2: Dung, Hoa, Khoa
Page 3: Lan
```

When pages are reassembled in cookie order, the application preserves global ordering.

### 4.1. Cookies Are Not Offsets or Page Numbers

The Paged Results cookie is opaque server-generated data. The client:

- Preserves the cookie returned by the previous page verbatim.
- Sends the latest cookie in the next request.
- Never decodes, edits, or fabricates cookies.
- Stops when the server returns an empty/`null` cookie, meaning no pages remain.

Cookies do not let a client jump arbitrarily to page 20 like a SQL offset. To navigate backward, applications generally cache received results/pages or restart the Search sequence in a server-supported way.

### 4.2. Same Connection for the Paging Sequence

A Paged Results cookie may be tied to server-side search state and require continuing on the same underlying LDAP connection. Because Spring LDAP normally closes the context after each `LdapTemplate` call, you must pin the connection for the whole page sequence.

Spring LDAP provides:

- `SingleContextSource` to retain the same context within a callback.
- `ContextSourceTransactionManager` with `TransactionAwareContextSourceProxy` to share a context within a transaction.

The example below uses `SingleContextSource`. Never open a fresh `SingleContextSource` per page; wrap the entire paging loop inside a single callback.

### 4.3. Using the Current Spring LDAP API

In current Spring LDAP (API 4.1+), the appropriate classes are:

| Need | API |
|---|---|
| Create sort request / receive sort response | `SortControlExchange` |
| Attach request control / read response control | `ControlExchangeDirContextProcessor` |
| Create paging request and track cookie | `PagedResultsControlExchangeDirContextProcessor` |
| Combine multiple control processors | `AggregateDirContextProcessor` |
| Keep the same connection across pages | `SingleContextSource` |

Older APIs such as `SortControlDirContextProcessor` and `PagedResultsDirContextProcessor` are deprecated in current Spring LDAP. If a project runs an older version, consult the Javadoc for that exact version; never mix old and new API examples.

### 4.4. Spring LDAP Example: Server Sort + Pagination

Example using `LdapOperations`, sorting by `cn` then `uid`, with page size 100. Two context processors are combined via `AggregateDirContextProcessor`.

```java
import java.util.ArrayList;
import java.util.List;

import javax.naming.directory.SearchControls;
import javax.naming.ldap.SortControl;
import javax.naming.ldap.SortResponseControl;

import org.springframework.ldap.control.ControlExchangeDirContextProcessor;
import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.control.SortControlExchange;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.AggregateDirContextProcessor;
import org.springframework.ldap.core.support.LdapOperationsCallback;
import org.springframework.ldap.core.support.SingleContextSource;

record PersonSummary(String uid, String cn) {}

class SortedPersonSearch {

    private static final int PAGE_SIZE = 100;

    private final ContextSource contextSource;

    SortedPersonSearch(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    List<PersonSummary> findAllSorted() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[]{"uid", "cn"});

        AttributesMapper<PersonSummary> mapper = attrs -> {
            String uid = (String) attrs.get("uid").get();
            String cn = attrs.get("cn") == null
                    ? null
                    : (String) attrs.get("cn").get();
            return new PersonSummary(uid, cn);
        };

        return SingleContextSource.doWithSingleContext(
                contextSource,
                (LdapOperationsCallback<List<PersonSummary>>) operations -> {

                    List<PersonSummary> all = new ArrayList<>();

                    PagedResultsControlExchangeDirContextProcessor paging =
                            new PagedResultsControlExchangeDirContextProcessor(
                                    PAGE_SIZE);

                    do {
                        // Sort request must be present in every page request.
                        SortControlExchange sortExchange =
                                new SortControlExchange("cn", "uid");

                        ControlExchangeDirContextProcessor<
                                SortControl, SortResponseControl> sorting =
                                new ControlExchangeDirContextProcessor<>(
                                        sortExchange);

                        AggregateDirContextProcessor processors =
                                new AggregateDirContextProcessor();
                        processors.addDirContextProcessor(sorting);
                        processors.addDirContextProcessor(paging);

                        List<PersonSummary> page = operations.search(
                                "ou=people",
                                "(objectClass=inetOrgPerson)",
                                controls,
                                mapper,
                                processors);

                        SortResponseControl sortResponse =
                                sorting.getExchange().getResponse();

                        if (sortResponse == null && !page.isEmpty()) {
                            throw new IllegalStateException(
                                    "LDAP server returned entries without "
                                            + "a sort response control");
                        }
                        if (sortResponse != null
                                && sortResponse.getResultCode() != 0) {
                            String detail = "sort result code = "
                                    + sortResponse.getResultCode();
                            throw new IllegalStateException(
                                    "LDAP server did not confirm sorting: "
                                            + detail);
                        }

                        all.addAll(page);
                    } while (paging.hasMore());

                    return all;
                });
    }
}
```

Key observations:

- `SortControlExchange` is recreated for each page to inspect the response for the specific `SearchRequest` just executed.
- Sort keys `cn`, `uid` remain identical across pages.
- `PagedResultsControlExchangeDirContextProcessor` is retained across the loop to manage cookies between pages.
- `AggregateDirContextProcessor` applies both sort and paging controls to the same `SearchRequest`.
- `SingleContextSource` maintains the same connection across the whole loop.
- If a page contains entries while the server omits the sort response control or reports non-zero status, the example stops rather than silently returning unguaranteed ordering.

RFC 2891 permits servers to omit the sort response control when no `SearchResultEntry` items are returned. Hence the example does not throw on an empty page; if entries arrive without a response control, the application stops because ordering is unverified.

The example collects all pages into a `List` for demonstration. If an application only displays one page at a time, it can return the current page and a service-wrapped continuation token without holding all results in memory. Even then, the sort control must still be sent on every page request.

`LdapTemplate` must be backed by `LdapContextSource` to use LDAPv3 controls. Controls do not work on a plain `DirContext` that does not implement `LdapContext`.

### 4.5. Reading the Sort Response Control

`SortResponseControl` exposes:

- `isSorted()`: server confirmed sort success.
- `getResultCode()`: sort control result code; `0` means success.
- `getAttributeID()`: offending attribute key if returned by the server.
- `getException()`: exception corresponding to an error result code.

Do not check only whether `LdapTemplate.search()` returned a list. The Search operation and the sort control yield two separate outcomes. With a non-critical sort control, the server can return unsorted entries while Search itself succeeds.

If the server lacks sort control support, decide explicitly:

- Fail the request and report sorting is unavailable.
- Switch to local sorting only when the full result set is retrieved and resource limits allow.
- Use a different API capable of providing global ordering.

Never fall back to per-page sorting while keeping the label "globally sorted".

## 5. Do Spring Data LDAP Repositories Support `Sort`/`Pageable`?

Spring LDAP repositories rely on ODM and DNs as identifiers. Because of LDAP protocol semantics, **Spring LDAP repositories do not support paging and sorting** per the official documentation.

Therefore, do not assume Spring Data JPA-style methods such as:

```java
Page<Person> findByObjectClass(String objectClass, Pageable pageable);
List<Person> findByObjectClass(String objectClass, Sort sort);
```

will automatically emit LDAP server-side sort/paged-results controls. For those requirements, use `LdapTemplate` or `LdapClient` and manage controls explicitly.

Repositories remain well-suited for CRUD and queries within Spring LDAP's supported capabilities. If you need pages with global ordering, design a dedicated LDAP query layer instead of forcing `Pageable` onto a repository.

## 6. Practical Comparison of Both Approaches

| Criterion | Application-side sort | Server Side Sort |
|---|---|---|
| Sort scope | Downloaded collection | All matching entries on the server |
| Per-page sorting | Within page only | Global order maintained when combined properly with paging |
| Application memory | Can be high if loading everything | Can retain just a single page |
| Bandwidth | Must download every entry to sort | Downloads only pages requested by the app |
| Sort CPU | Uses application CPU | Uses LDAP server resources |
| Comparison rules | Java `Comparator`/`Collator` | LDAP schema ordering matching rules |
| Customizability | High; can sort by computed values | Limited to server attributes and matching rules |
| Availability | Always available once data is loaded | Depends on server/controls/ACLs/configuration |
| Success check | Verify complete collection loaded | Must inspect sort response control |

### 6.1. When to Choose Application-Side Sorting?

Choose Java sorting when:

- The dataset is small, bounded, and completely loaded.
- Sorting depends on computed values not stored as LDAP attributes.
- A specialized collation unsupported by the server is needed.
- The application is already processing the entire list in a batch task.
- Memory and full-transfer latency are acceptable.

### 6.2. When to Choose Server-Side Sorting?

Choose server-side sorting when:

- The directory is large and the UI loads one page at a time.
- Users page through results while expecting continuous global ordering.
- Sort keys are LDAP attributes with suitable ordering rules.
- The server supports both RFC 2891 sort control and RFC 2696 paged results.
- The server has sufficient resources and permissions to execute the sort and return a successful response control.

### 6.3. When the Server Does Not Support Sorting

Never automatically pick a semantically broken fallback. Reasonable options:

1. If the result set is bounded small, fetch all entries and sort locally.
2. If the dataset is large, refine the query/filter to shrink the set, add indexes, or configure directory sorting support.
3. If sorting by a computed value, consider maintaining a normalized attribute in the directory so the server can sort on it.
4. If global paged sorting is needed without server sort support, adjust the architecture or product UX so it does not claim global ordering.

## 7. Stability When Data Changes Between Pages

Paged Results maintains search continuation state via cookies, which does not mean the server creates an immutable transactional snapshot of all data.

RFC 2696 explicitly states that if the result set changes after the initial `SearchRequest`, the client may receive an entry more than once or miss an entry that ought to match.

Example paginating by `cn ASC, uid ASC`:

```text
Initially:
An, Binh, Chi, Dung, Hoa

Page 1:
An, Binh

While user reads page 1:
A new entry "Ba" is added.
Entry "Chi" changes cn to "A Chi".

Page 2:
Continuation results may reflect the new state,
not necessarily a snapshot at the time of page 1.
```

A unique sort key clarifies ordering, but does not eliminate the effects of inserts/deletes/modifications during paging.

If business logic demands strictly consistent reporting:

- Create an application-level snapshot/export or use a directory backend supporting appropriate snapshots.
- Bound duration between pages and handle retries/expired cookies.
- Record query timestamps and completion status.
- Design batch tasks to be safely re-runnable.

Never persist cookies indefinitely or reuse a cookie after a paging sequence ends. Cookies may expire or be evicted by the server.

## 8. Details to Verify When Sorting

### 8.1. Sort Key Attribute Exists in Schema

The server must recognize the attribute type and its ordering matching rule. If sorting by an attribute absent from schema or lacking a matching rule, the sort control may return `noSuchAttribute` or `inappropriateMatching`.

Never pass arbitrary client-supplied attribute names without allowlist validation. Sort keys must be application-managed configuration, not raw attribute names taken directly from external query parameters.

### 8.2. Null / Missing Value Order

Entries may omit the sort key attribute. RFC 2891 specifies null values sort after valid values in ascending order; when `reverseOrder` is true, null comes first. Verify exact server and matching rule behavior if business rules depend on where missing values land.

### 8.3. Multi-Valued Sort Keys

An LDAP attribute may hold multiple values. RFC 2891 recommends the server use the lowest value per the ordering rule for that sort key unless another control dictates otherwise. If deterministic single-value sorting is required, pick a single-valued attribute or maintain a normalized single-valued attribute.

### 8.4. Sort Keys and ACLs

Some servers enforce access checks on sort keys. Sorting can fail with `insufficientAccessRights` even when normal filtering and searching succeed. Do not assume read access to an entry guarantees permission to sort by every attribute.

### 8.5. Criticality and Fallbacks

Request control criticality dictates behavior when the server lacks support or cannot execute the control:

- Critical: the client requires the server to enforce the control; otherwise the Search fails.
- Non-critical: the server may ignore the control and execute the Search unsorted.

If your API/framework does not expose criticality directly, inspect the actual request control and always verify the response control. Never infer criticality merely from a class name.

## 9. Anti-Patterns to Avoid

| Anti-pattern | Problem | Remedy |
|---|---|---|
| Sort each page and treat as global order | Cross-page order is wrong | Sort full set before paging or fetch all and sort locally |
| Sort a size-limited list | Only sorts the truncated subset received | Verify search completeness |
| Rely on default LDAP ordering | LDAP makes no ordering guarantee | Use sort control or local sort on full set |
| Check only the Search result code | Sort control can fail independently | Inspect `SortResponseControl` |
| Ignore cookies and request next page on a new connection | Paging cookie continuation may fail | Pin the same connection per Spring LDAP/server rules |
| Change sort keys between pages | Paged search sequence no longer matches the original request | Keep sort keys and search parameters constant |
| Sort by a non-unique key | Order within tied groups is unstable | Add a unique secondary key |
| Use Java comparator expecting LDAP collation match | Comparison rules differ | Choose one business rule and test both sides |
| Fall back to per-page sorting when server sort fails | Produces semantically wrong output | Fail explicitly or load full set and sort locally |
| Retain cookies after search completes | Cookie is no longer valid | Start a fresh Search sequence |
| Use Spring Data LDAP `Pageable` like JPA | Repositories do not support paging/sorting | Use `LdapTemplate` controls |

## 10. Checklist for Designing Ordered Pagination

Before shipping to production, verify:

1. `SearchRequest` has the right base DN, scope, and filter.
2. Sort keys are schema attributes with appropriate ordering rules.
3. Sort keys have clear priority order, including a unique secondary key if needed.
4. The server supports the RFC 2891 sort control.
5. Sort response control confirms `success (0)` on every page.
6. Paged Results control is supported and cookies are preserved verbatim.
7. Every page uses the exact same sort key list, base, scope, filter, and search parameters.
8. Spring LDAP uses the same underlying connection via `SingleContextSource` or a transaction-aware context source.
9. Page size fits server limits and application processing capacity.
10. Error handling covers expired cookies, rejected sorts, and incomplete referrals.
11. Paging is not assumed to provide an immutable snapshot under concurrent mutations.
12. If falling back to local sorting, the complete result set is fetched within bounded resources.
13. External clients cannot pick arbitrary sort key attributes outside an allowlist.
14. Ordered results are never cached across different filters, tenants, or authorization contexts.

## 11. Self-Assessment Questions

1. Why does per-page sorting fail to guarantee global ordering?
2. When can Java-side sorting produce accurate global ordering?
3. Does LDAP Search guarantee entry ordering if no sort control is sent?
4. Which request control and response control does RFC 2891 define?
5. Why must you check `SortResponseControl` instead of only checking that Search succeeded?
6. How does `cn ASC, uid ASC` differ from sorting solely by `cn`?
7. When combining RFC 2891 with RFC 2696, over what scope must the server apply sorting?
8. Why must the sort key list stay identical across page requests?
9. Why isn't a Paged Results cookie an offset page number?
10. Which Spring LDAP mechanism keeps the same connection across pages?
11. Why don't Spring Data LDAP repositories accept `Pageable`/`Sort` like Spring Data JPA?
12. How can data changes between pages cause duplicate or missing entries?
13. When a server does not support sorting, which fallbacks remain semantically valid?
14. Why can a non-unique sort key make cross-page ordering unpredictable?

**Key takeaway:** Java-side sorting orders only the downloaded collection; per-page sorting orders only within a page. When global ordering over a large paginated result set is required, ask the LDAP server to sort the entire Search result via RFC 2891 and use RFC 2696 cookies to retrieve pages. Keep sort keys and `SearchRequest` identical, keep the same connection, and verify the sort response control before claiming results are sorted.

### References

- IETF [RFC 2891 — LDAP Control Extension for Server Side Sorting of Search Results](https://www.rfc-editor.org/rfc/rfc2891): sort key request/response controls, criticality, sort result codes, and requirement to sort the entire result set when combined with paging.
- IETF [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): page size, opaque cookies, Search continuation, and effects when the result set changes between pages.
- Spring LDAP Reference — [Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): `DirContextProcessor`, `PagedResultsControlExchangeDirContextProcessor`, cookies, and keeping the same connection with `SingleContextSource`.
- Spring LDAP API — [SortControlExchange](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/SortControlExchange.html): request/response exchange for server-side sorting.
- Spring LDAP API — [ControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/ControlExchangeDirContextProcessor.html): attaching request controls and receiving response controls.
- Spring LDAP API — [PagedResultsControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html): managing paged results and remaining-page status.
- Spring LDAP API — [AggregateDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AggregateDirContextProcessor.html): combining multiple `DirContextProcessor` instances.
- Spring LDAP API — [SortResponseControl (Java SE)](https://docs.oracle.com/en/java/javase/23/docs/api/java.naming/javax/naming/ldap/SortResponseControl.html): inspecting `isSorted`, result code, and failing attribute.
- Spring LDAP Reference — [Spring LDAP Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html): sorting and paging limitations in Spring LDAP repositories.
