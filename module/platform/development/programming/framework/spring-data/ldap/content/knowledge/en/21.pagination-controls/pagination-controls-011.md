# Do Not Equate LDAP Pagination with Repository Pageable

When working with Spring Data, developers are accustomed to repositories that accept **Pageable** and return **Page<T>** or **Slice<T>**. However, **Spring Data LDAP does not implement paging and sorting directly on Spring LDAP repositories**. The Spring LDAP store-specific documentation states this limitation clearly; you cannot simply add a `Pageable` parameter to a query method and expect the LDAP server to interpret page numbers, offsets, and total counts like a relational database.

LDAP has its own pagination mechanism: the **Paged Results Control per RFC 2696**. This mechanism uses a page size and a server-returned cookie to continue a search sequence. Cookies are opaque, tied to the request sequence, and require retaining the same underlying LDAP connection across calls. Spring LDAP supports this mechanism through **PagedResultsControlExchangeDirContextProcessor** and **SingleContextSource**.

This lesson belongs to the **Pagination and Controls** chapter and focuses on **"Do Not Equate LDAP Pagination with Repository Pageable"**. You will distinguish Spring Data abstractions from LDAP protocol controls, understand why page numbers/offsets do not translate directly into cookies, choose the right APIs for repositories vs. `LdapTemplate`, design cursor APIs, and test paging against an actual directory server.

> **Principle:** `Pageable` describes a pagination request at the Spring Data layer. It does not perform pagination itself. For LDAP, repository support does not provide direct paging/sorting; to have the server return results in batches, the application must use LDAP controls and manage cookies/connections per RFC 2696.

## 1. Why Doesn't `Pageable` Equal LDAP Paging?

`Pageable` belongs to Spring Data Commons. It describes a request consisting of:

- Page number, usually 0-based.
- Page size.
- Sort order.
- An offset derived from page number and page size.

Example:

```java
Pageable pageable = PageRequest.of(
        3,
        50,
        Sort.by("sn").ascending());
```

This request means: retrieve the 4th page of 50 items sorted by surname. For a store supporting offset paging, the offset is calculated as:

```text
offset = pageNumber × pageSize
       = 3 × 50
       = 150
```

The LDAP Paged Results Control does not accept offset 150. The request sends **page size** and **cookie**. The cookie is issued by the server after the preceding page to continue the search sequence. There is no cookie equivalent to "start at the 151st entry".

```text
Spring Data Pageable
page = 3, size = 50, offset = 150
          │
          │ No direct conversion
          ▼
LDAP Paged Results
size = 50, cookie = opaque server token
```

Both mechanisms can display data in multiple pages, yet their control flow and continuation state are completely different.

## 2. Limitations Documented by Spring LDAP

The **Spring LDAP Repositories** documentation explicitly states:

- Repositories require entities mapped with ODM annotations.
- The ID of an ODM entity is its Distinguished Name, typed as `javax.naming.Name`.
- `LdapRepository<T>` takes the entity type parameter and defaults the ID type to `Name`.
- You can extend `LdapRepository` to support `LdapQuery` parameters in repository infrastructure.
- Due to the nature of the LDAP protocol, **paging and sorting are not supported for Spring LDAP repositories**.

This matters more than seeing `Pageable`, `Page`, or `Sort` in Spring Data Commons. Those types are shared abstractions; each data store must implement the corresponding semantics.

Example repository suitable for simple queries without repository paging:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);

    List<DirectoryPerson> findBySn(String surname);
}
```

Do not design a repository like a `JpaRepository` and assume the method below is supported by Spring LDAP:

```java
// Do not treat this signature as an LDAP repository paging implementation.
Page<DirectoryPerson> findBySn(
        String surname,
        Pageable pageable);
```

Even if a Java signature compiles or Spring Data Commons types are on the classpath, that does not prove the LDAP store can execute it. Follow the repository documentation for your exact store and test against your actual version.

## 3. Distinguishing the Web Layer Receiving `Pageable` from Repository Paging Execution

A Spring MVC controller can accept a `Pageable` parameter to parse query parameters such as `page`, `size`, and `sort`. That is handled by the web argument resolver. It merely converts an HTTP request into a Java object.

Example:

```java
@GetMapping("/people")
public ResponseEntity<?> search(Pageable pageable) {
    // pageable was created by Spring MVC from query parameters.
    // It has not executed any LDAP search yet.
    return ResponseEntity.ok(
            "page=" + pageable.getPageNumber()
                    + ", size=" + pageable.getPageSize());
}
```

You can use `Pageable` in the web layer to:

- Read the page size requested by the UI.
- Validate page size limits.
- Detect whether the client sent a page number or sort request.
- Translate the request into a dedicated cursor contract.

However, do not pass that object straight into a Spring LDAP repository assuming the repository will emit RFC 2696 controls. **Web support and datastore support are two independent layers.**

If an endpoint receives `page=3&size=50` while the backend only holds a cookie from the previous page, the backend cannot jump straight to offset 150. It must walk sequentially through earlier cookies or use a different design.

## 4. `Page`, `Slice`, and `List` Carry Different Expectations

In Spring Data:

| Result type | Metadata typically present | Caller expectation |
|---|---|---|
| `List<T>` | Element list only | Caller manages results directly |
| `Slice<T>` | Content, page position, and whether a next page exists | Sequential navigation; no total count needed |
| `Page<T>` | Content, total elements, and total pages | UI renders total page count and page-number navigation |

For `Page<T>`, infrastructure typically needs a count query to determine total elements. For `Slice<T>`, infrastructure can read one extra element to determine whether a next page exists.

LDAP Paged Results Control includes a response size estimate, yet RFC 2696 permits the server to return `0` when it cannot provide an estimate. It is not a guaranteed exact total count.

Therefore:

- Never construct `Page<T>` with a fabricated total count derived from the current page's entry count.
- Never treat the estimate in the response control as an exact total.
- Never derive total pages when the server supplies no valid total.
- Design a cursor response with `hasMore` without requiring a total page count.
- If the product strictly requires a total count, design a separate counting mechanism and evaluate cost, ACLs, and server limits.

## 5. Distinguishing `countLimit` from Paged Results

Three concepts must be kept distinct:

| Mechanism | Meaning | Continues from prior position? |
|---|---|---|
| `SearchControls.setCountLimit(n)` | Caps entry count for a single search request | No |
| `LdapQuery.countLimit(n)` | Sets a count limit for an LDAP query | No |
| RFC 2696 Paged Results Control | Server returns one page and a continuation cookie | Yes |

Example setting a search limit:

```java
LdapQuery request = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(100)
        .timeLimit(3000)
        .where("objectClass").is("inetOrgPerson");

List<DirectoryPerson> people =
        ldapTemplate.find(request, DirectoryPerson.class);
```

This query requests at most 100 entries. If more exist, it returns no cookie to fetch a next page.

Similarly, `SearchControls.setCountLimit(100)` limits the result count of a search. It produces no page numbers, offsets, total counts, or continuation state.

## 6. LDAP Paged Results Control Works via Cookies

RFC 2696 defines a control extension for the server to return search results in batches. The request control carries:

- `size`: number of entries the client wants per page.
- `cookie`: empty cookie on the first request, server-issued cookie on subsequent requests.

The response control may contain an estimate of total entries and a new cookie. The estimate is optional; an empty cookie means no further pages remain.

```text
Initial request:
Search(base, scope, filter, size=50, cookie="")
                  │
                  ▼
             LDAP server
                  │
                  ▼
        50 entries + cookie C1
                  │
                  ▼
Next request:
Search(same base/scope/filter, size=50, cookie=C1)
                  │
                  ▼
             LDAP server
                  │
                  ▼
        50 entries + cookie C2
                  │
                  ▼
                  ...
                  │
                  ▼
          empty cookie → complete
```

Cookies are **opaque** data. The client must preserve the server-returned cookie verbatim and send the latest cookie back when requesting the next page.

## 7. What Cookies Do Not Provide

A cookie is not:

- A page number.
- An offset.
- A sort expression.
- A snapshot ID guaranteeing immutable data.
- A token usable across arbitrary connections or arbitrary LDAP servers.
- A mechanism for jumping directly to any page.
- A guarantee that reusing an older cookie returns to a previous page.

RFC 2696 requires subsequent requests to keep the initial request's parameters, except message ID, cookie, and optionally page size. Using a cookie from an older response instead of the latest response yields undefined behavior.

When the cookie is empty, the sequence is complete and the cookie must not be reused. If the client wishes to abandon a sequence, the RFC describes sending a paged-results request with size `0` and the last cookie; the application must use the library-appropriate API/control for this.

If directory data changes between requests, the client may receive duplicate or skipped entries. Paged results do not automatically provide snapshot isolation like a database transaction.

## 8. Why Does Paging Require the Same Underlying LDAP Connection?

Standard `LdapTemplate` calls manage contexts per operation. However, a paged-results sequence may bind cookies to connection/session state. Therefore, continuation requests must use the same underlying LDAP connection as required by Spring LDAP.

Spring LDAP provides `SingleContextSource` to retain the same context inside a callback:

```java
SingleContextSource.doWithSingleContext(
        contextSource,
        operations -> {
            // operations.search(...) calls inside the callback
            // share the same underlying context.
            return null;
        });
```

Another approach is configuring `ContextSourceTransactionManager` and `TransactionAwareContextSourceProxy` appropriately. Never open a fresh connection per page and expect the old cookie to keep working.

This is a major difference from offset-based pagination: a SQL query for page 4 can usually run independently of page 1; an LDAP paged-results sequence needs the latest cookie and the right connection to continue.

## 9. Paging Example with Spring LDAP 4.1+

Spring LDAP 4.1+ provides `PagedResultsControlExchangeDirContextProcessor`. This class manages request/response controls and exposes `hasMore()` to check whether the server returned a continuation cookie.

The example below processes each page inside the same callback, avoiding accumulating all entries in one large `List`:

```java
import java.util.List;
import java.util.function.Consumer;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.LdapOperationsCallback;
import org.springframework.ldap.core.support.SingleContextSource;

public final class DirectoryPeoplePager {

    public record PersonSummary(
            String uid,
            String commonName,
            String email) {}

    private final ContextSource contextSource;

    public DirectoryPeoplePager(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public void forEachPage(
            int pageSize,
            Consumer<List<PersonSummary>> pageConsumer) {

        if (pageSize < 1 || pageSize > 200) {
            throw new IllegalArgumentException(
                    "Page size must be between 1 and 200");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setTimeLimit(5000);
        controls.setCountLimit(0);
        controls.setReturningAttributes(
                new String[] {"uid", "cn", "mail"});

        AttributesMapper<PersonSummary> mapper = attrs ->
                new PersonSummary(
                        attrs.get("uid") == null
                                ? null
                                : String.valueOf(attrs.get("uid").get()),
                        attrs.get("cn") == null
                                ? null
                                : String.valueOf(attrs.get("cn").get()),
                        attrs.get("mail") == null
                                ? null
                                : String.valueOf(attrs.get("mail").get()));

        PagedResultsControlExchangeDirContextProcessor paging =
                new PagedResultsControlExchangeDirContextProcessor(
                        pageSize);

        SingleContextSource.doWithSingleContext(
                contextSource,
                (LdapOperationsCallback<Void>) operations -> {
                    do {
                        List<PersonSummary> onePage = operations.search(
                                "ou=people",
                                "(&(objectClass=inetOrgPerson)"
                                        + "(employeeStatus=active))",
                                controls,
                                mapper,
                                paging);

                        pageConsumer.accept(List.copyOf(onePage));
                    } while (paging.hasMore());

                    return null;
                });
    }
}
```

In this example:

1. `pageSize` is validated and bounded in the service.
2. `SearchControls` configures `SUBTREE`, timeout, and the returning attribute set.
3. `PagedResultsControlExchangeDirContextProcessor` holds the exchange/cookie.
4. `SingleContextSource.doWithSingleContext` guarantees pages share the same connection.
5. `operations.search(...)` fetches each page.
6. `paging.hasMore()` checks the response cookie to continue.
7. `pageConsumer` handles each page without holding the entire directory result in RAM.

`LdapOperationsCallback` is imported from `org.springframework.ldap.core.support`. The example targets Spring LDAP 4.1+; on older versions, the processor API may be `PagedResultsDirContextProcessor`. Check the Javadoc for your exact dependency before copying code.

## 10. One Service Call Can Traverse Many Pages

The previous example executes the entire sequence in one callback. This fits:

- Batch imports/exports with appropriate permissions.
- Scheduled directory synchronization.
- Processing each page and writing into another system.
- Administrative tasks with controlled execution time.

It is not necessarily suited to a fast HTTP request. If a search matches hundreds of thousands of entries, the callback can hold a connection for a long time. Enforce limits on duration, page size, concurrency, cancellation, and server resources.

When only one page is needed for a UI, holding a connection across multiple HTTP requests is far harder. Never close the connection after page 1 and assume the cookie will keep working on a brand-new connection.

## 11. Why Can't You Convert a Page Number into a Cookie?

Suppose the UI sends:

```text
GET /people?page=4&size=50
```

Spring Data can express offset 200. LDAP, however, only has:

```text
pageSize = 50
cookie = cookie from the previous page
```

To reach page 4, the client needs the chain of cookies from prior calls on the same sequence. You cannot compute a cookie from the number 4 or offset 200.

You could restart the search from the beginning and sequentially skip earlier pages until page 4. However, that approach:

- Consumes many requests and takes significant time for large page numbers.
- Requires keeping the same connection throughout.
- May return different data if the directory changes between searches.
- Lacks true random-access offset semantics.
- Wastes server resources merely discarding skipped entries.

Consequently, do not design an LDAP cursor API around page numbers when efficient continuation is the goal.

## 12. Designing a Cursor API Instead of `PageRequest`

An API suited to LDAP paging can accept:

```json
{
  "pageSize": 50,
  "cursor": null
}
```

And return:

```json
{
  "items": [],
  "nextCursor": "opaque-application-token",
  "hasMore": true,
  "estimatedTotal": null
}
```

`nextCursor` should be an application-managed token. It can reference continuation state stored server-side, or contain signed data if the design ensures security.

Do not hand raw LDAP cookies directly to the browser by default. Cookies can be tied to connections and server state; an HTTP token does not maintain a connection on its own.

The application token should be bound to:

- Authenticated principal/caller.
- Tenant or directory scope.
- Base DN and search scope.
- Normalized filter.
- Sort keys if any.
- Page size or policy governing page size changes.
- Expiration and sequence state.
- ID of server-side session/connection state.

Never allow one user's token to resume another user's query.

## 13. Two Ways to Implement Cursors Over HTTP

### Approach A: Holding a Paging Session on the Server

The backend keeps the processor, cookie, and underlying connection in a bounded session:

```text
HTTP request 1
      │
      ▼
Create paging session
      │
      ▼
Open LDAP connection
      │
      ▼
Read page 1 → return token T1
      │
      ▼
HTTP request 2 with T1
      │
      ▼
Resume same server-side session
      │
      ▼
Read page 2 → return token T2
      │
      ▼
Last page → close connection and delete session
```

This preserves the sequence, but requires managing:

- TTL for abandoned sessions.
- Maximum concurrent paging sessions.
- Ensuring a connection is never used concurrently by multiple requests.
- Cleanup when users log out or requests cancel.
- Sticky routing or suitable session handling in multi-instance deployments.
- Binding tokens to principal, query, and tenant.
- Handling server restarts, timeouts, and expired cookies.

This is a stateful design and carries connection overhead.

### Approach B: Processing the Sequence in One Request/Job and Storing Results

The backend runs the full paging sequence in a single callback/job, then writes results into a cache, staging table, or object store. The UI paginates over that materialized data using page numbers/offsets as needed.

This approach:

- Does not hold LDAP connections open across HTTP requests.
- Can support next/previous/random pages on the application-built snapshot.
- Consumes storage for results and requires TTL/cleanup.
- Requires defining snapshot freshness and read authorization for the materialized data.

Choose between approaches based on data size, latency, UX requirements, and LDAP server limits.

## 14. Previous Page and Random Access Are Not Built-In Capabilities

The Paged Results Control primarily supplies a cookie to move forward. It provides no standard API to request "go back to previous page" or "jump to page 17".

If previous-page navigation is needed:

- Cache previously received pages at the application layer.
- Or retain prior continuation states/cookies if the server supports the required behavior—though the RFC does not guarantee old cookies can be reused.
- Or materialize results so the UI can navigate bidirectionally.
- Never assume an earlier cookie is a stable bookmark.

RFC 2696 specifies the client sends the latest cookie from the preceding response. Using a cookie from an older response has undefined behavior and may fail on specific servers.

## 15. `Sort` Inside `Pageable` Also Does Not Auto-Translate to an LDAP Sort Control

`Pageable` often includes `Sort`. For example:

```java
Pageable pageable = PageRequest.of(
        0,
        50,
        Sort.by("sn").ascending()
                .and(Sort.by("givenName").ascending()));
```

However, LDAP repositories do not support sorting directly. For server-side sorting, the application must implement the RFC 2891 server-side sort control and verify the server's response. The sort control is a distinct LDAP control; it is not triggered simply because a controller receives `Sort`.

Sort attribute names must belong to an allowlist, exist in the schema, and have an appropriate ordering matching rule. When combining sorting with paged results, keep sort keys constant throughout the sequence and confirm the server accepted the sort.

Sorting only each page in Java does not guarantee global ordering.

## 16. Keyset Pagination Is Another Alternative

In some directories, continuation can be designed around the last seen value of a stable attribute, such as `uid`:

1. Search the first page with the business filter.
2. Sort by `uid` using a server-supported mechanism.
3. Capture the last `uid`.
4. The next page adds a condition requiring `uid` greater than that last value.
5. Repeat with the same base/scope and authorization checks.

This is often called keyset/seek pagination. LDAP can express ordering predicates if the attribute has an appropriate matching rule, but this is a custom design—not standard `LdapRepository` behavior.

Verify:

- Whether the attribute has an ordering matching rule.
- Whether values are unique; if not, a stable tie-breaker is needed.
- Whether the matching rule aligns with the desired sort order.
- Whether values can change between pages.
- Whether directory edits can cause skipped or duplicate entries.
- Whether the filter is indexed and executed efficiently by the server.

Do not use keyset pagination without proving ordering semantics and key stability.

## 17. Total Entry Counts and Result Size Estimates

RFC 2696 allows servers to return an estimate of matching entries. Servers are not required to supply an estimate; a value of `0` may mean the server does not know the estimate, not that the search matched zero entries.

Therefore:

| Value | Valid conclusion? |
|---|---|
| Response cookie empty | No more pages remain in the sequence |
| Response cookie non-empty | Search can continue |
| Estimate greater than 0 | Server provided an estimate |
| Estimate equals 0 | Cannot conclude the result set is empty |
| Entry count in page smaller than page size | Do not automatically conclude pages are done; check cookie |
| Total entries received so far | Count traversed thus far, not the full total if a cookie remains |

If the UI requires an exact total, perform a dedicated count/search when server and ACLs permit, noting that it may be resource-intensive. Never fabricate a total count by multiplying page size by traversed page count.

## 18. Behavior When the Server Does Not Support Paging

The Paged Results Control is an extension; not every LDAP server supports or configures it identically.

Per RFC 2696:

- If the client marks the control critical and the server lacks support, the server must return an unsupported critical extension error.
- If non-critical, the server may ignore the control.
- The server may enforce a lower administrative size limit.
- The server may reject or refuse to resume an expired/evicted paging sequence.
- A server may cap concurrent open paging sequences per client.

Applications must distinguish:

- Server supports paging and returns cookies.
- Server ignores the control.
- Server rejects the control.
- Search truncated by size/time limits.
- Cookie can no longer continue.
- Referrals/partial results leaving data incomplete.

Never silently fall back to loading the entire directory when the paging control is unsupported. Any fallback must have explicit limits and policies.

## 19. Performance and Safety When Traversing Many Pages

Paging lets clients process data in batches, but does not make a broad filter cheap. The LDAP server still evaluates search base, scope, filter, ACLs, indexes, and sort keys.

- Narrow base DN and scope according to permissions.
- Use selective filters and appropriate `objectClass` predicates.
- Request only required attributes.
- Cap page size based on measured capacity.
- Set time limits and handle errors/partial results.
- Limit concurrent paging sequences.
- Release connections upon completion or cancellation.
- Never allow clients to alter filter/base/scope while continuing a cursor.
- Never log raw cookies or personal data in routine logs.
- Never allow cursor tokens to cross tenant boundaries.
- Enforce TTLs and cleanup for abandoned paging sessions.

An oversized page size inflates memory and latency; an undersized page size inflates round trips and connection hold time. Pick a size via benchmarks on your target directory.

## 20. Testing to Prove the Two Mechanisms Are Not Confused

### Unit Tests at the API/Service Layer

Verify:

1. Null/negative/zero/oversized page sizes are rejected or clamped to a defined default.
2. Cursor tokens cannot be used by a different principal.
3. Tokens are rejected if filter/base/tenant differs from the original query.
4. Sort fields accept only allowlisted values.
5. Repositories are not invoked with `Pageable` as though LDAP supported paging.
6. With no cursor, the service starts a new paging sequence.
7. When cookies are exhausted, the service closes/releases the sequence.
8. When the caller cancels, connections and state are cleaned up.

### Integration Tests with an LDAP Server

Seed at least 250 entries and use page size 100:

| Test case | Expectation |
|---|---|
| 0 matching entries | No subsequent pages |
| 1 entry | One page, final cookie empty |
| 250 entries | Three pages if supported by server (100, 100, 50) |
| Continue with latest cookie | Receives next page |
| Reuse stale cookie | Do not assume support; verify server behavior |
| Change filter mid-sequence | Does not continue the old sequence |
| Change base/scope | Starts a new sequence |
| Use a different connection | Verify whether cookie is rejected |
| Server lacks control support | Error/ignored handling matches criticality |
| Size limit lower than page size | Do not treat results as complete |
| Directory mutates between pages | Verify duplicate/omission behavior |
| Multiple concurrent sequences | Verify resource limits |
| Caller cancels | Connection closed and state deleted |

### UI Verification

- UI uses next cursors instead of page numbers when the backend exposes LDAP cursors.
- Do not render total pages when only an optional estimate exists.
- Render **Previous** only if the application implements caching/materialization or a designed backward-navigation mechanism.
- Loading/cancel states accurately reflect an active sequence.
- Expired cursors prompt starting a fresh search rather than falling back to browsing the entire directory.

## 21. Common Errors

| Error | Why it's wrong | Fix |
|---|---|---|
| Passing `Pageable` straight into an LDAP repository | LDAP repositories do not support paging directly | Use RFC 2696 via `LdapTemplate` |
| Treating `PageRequest.getOffset()` as a cookie | Offsets and cookies have different semantics | Design a cursor |
| Using `countLimit` as page size | Provides no continuation state | Use Paged Results Control |
| Building `Page<T>` from a single page | Lacks a reliable total count | Use a cursor response or separate count |
| Treating estimate 0 as zero results | Server may simply lack an estimate | Rely on cookies and entries |
| Opening a new connection for the next page | Cookie may no longer be valid | Pin the same connection |
| Reusing an old cookie for Previous | RFC does not guarantee reusing old cookies | Cache pages or materialize results |
| Sorting by `Pageable`'s `Sort` | Does not emit an LDAP sort control | Use a dedicated server-side sort control |
| Sorting each page in Java | Does not produce global ordering | Sort the full search on the server |
| Using large page numbers to scan from start | Wastes round trips and resources | Use cursors or verified keyset pagination |
| Exposing raw LDAP cookies to clients | Leaks protocol details and connection state | Issue caller/query-bound app tokens |
| Swallowing partial results | Returns incomplete data as complete | Classify errors and report incomplete |

## 22. Practice Exercise

An admin page needs to browse active employees in `ou=people`, 50 entries at a time. The team currently uses:

```java
Page<DirectoryPerson> findByEmployeeStatus(
        String status,
        Pageable pageable);
```

Redesign it:

1. Explain why the signature above does not produce LDAP paging through a Spring LDAP repository alone.
2. Create a repository query method returning `List<DirectoryPerson>` for small lookups.
3. Write a service using `LdapTemplate` and `PagedResultsControlExchangeDirContextProcessor`.
4. Pin the same connection via `SingleContextSource`.
5. Process each page via a callback rather than collecting everything into one `List`.
6. Design an API response containing `items`, `nextCursor`, and `hasMore`.
7. Bind the cursor to principal, tenant, base DN, filter, and page size.
8. Do not use `Pageable.getOffset()` to build cookies.
9. If the UI requires Previous/total pages, choose caching/materialization or another verifiable strategy.
10. Seed 250 entries and test three pages.
11. Simulate a server without control support and a server returning a size-limit error.
12. Test cancellation, timeouts, and connection cleanup.

**Self-assessment questions:**

- Which fields distinguish `Pageable` from the LDAP Paged Results Control?
- Why can a controller receive `Pageable` while an LDAP repository still does not support paging?
- Who generates cookies, and who is allowed to interpret them?
- Why is the same connection required across pages?
- Why doesn't an estimate of 0 mean the result set is empty?
- Why are Previous/last page hard to implement with cookies?
- When should you materialize results instead of holding connections across HTTP requests?

## 23. Pre-Release Checklist

- [ ] Read the repository docs for your exact Spring LDAP/Spring Data LDAP version.
- [ ] Do not assume `LdapRepository` supports `Pageable`, `Page`, `Slice`, or `Sort`.
- [ ] Distinguish web argument resolvers from datastore paging implementations.
- [ ] Never convert `Pageable.getOffset()` into an LDAP cookie.
- [ ] Never treat `countLimit` as paged results.
- [ ] Use RFC 2696 when the server must return results page by page.
- [ ] Keep cookies opaque and send only the latest cookie.
- [ ] Keep base/filter/scope unchanged across continuation requests.
- [ ] Maintain the same underlying connection for a paging sequence.
- [ ] Cap page size, time limits, concurrency, and session TTLs.
- [ ] Never treat result size estimates as exact total counts.
- [ ] Design a cursor API if the UI needs sequential navigation.
- [ ] Bind tokens to principal, tenant, and query signature.
- [ ] Provide a dedicated solution for Previous/random access if required by the product.
- [ ] Use a dedicated server-side sort control when sorting is needed.
- [ ] Test server capability, unsupported controls, and size/time limits.
- [ ] Never silently fall back to full-directory scans.
- [ ] Maintain integration tests against your target LDAP product/version.
- [ ] Close connections and clear paging state upon completion, timeout, or cancellation.

### References

- [Spring LDAP Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html) — repository paging/sorting limitations.
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html) — paged search and maintaining the same connection.
- [Spring LDAP API — PagedResultsControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html).
- [Spring LDAP API — SingleContextSource](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/SingleContextSource.html).
- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html).
- [Spring Data Commons — Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/core-extensions.html).
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696).

**Conclusion:** `Pageable` describes page number, size, and sort at the Spring Data layer; LDAP Paged Results Control uses page size and server-issued continuation cookies. Spring LDAP repositories do not support paging directly, so offsets cannot be converted into cookies nor can `Page<T>` be inferred from a single page response. Use `LdapTemplate` with RFC 2696, pin the same connection across the sequence, design cursors if a next-page UI is needed, and test behavior against a real directory.
