# Paging and Sorting Limitations and Features Not to Infer from JPA

When moving from Spring Data JPA to **Spring Data LDAP**, many API names look familiar: repository, query method, `List<T>`, `Pageable`, `Sort`, `findAll()`. However, an LDAP directory is not a relational database. An LDAP search traverses an entry tree by **base DN**, **scope**, and **filter**; the server can enforce size/time limits and specialized controls. Therefore, you cannot assume an LDAP repository supports everything `JpaRepository` provides.

The key point for the **SPRING_DATA_LDAP** module is: current Spring LDAP documentation explicitly states that **paging and sorting are not directly supported by Spring LDAP repositories**. When you need to traverse large sets or sort results, use LDAP controls via **Spring LDAP `LdapTemplate`/`LdapOperations`**, verify your directory server's capabilities, and manage cookies/connections properly. Spring Data Commons' `Pageable`, `Page`, `Slice`, or `Sort` do not automatically turn into LDAP paged-results or server-side sort controls.

This lesson belongs to the **LDAP Repository** chapter and focuses on **"Paging and Sorting Limitations and Features Not to Infer from JPA"**. It covers repository limitations, RFC 2696 paging, RFC 2891 server-side sorting, Spring LDAP 4.1+ examples, continuation-token API design, pitfalls when handling large datasets, and testing strategies.

## 1. Why Can LDAP Not Be Treated Like JPA?

JPA works with relational entities and queries executable via SQL. LDAP search works with entries in a Directory Information Tree (DIT).

| Aspect | Spring Data JPA | Spring Data LDAP |
|---|---|---|
| Data model | Entities and table relationships | Hierarchical entries, DNs, and attributes |
| Identifier | Typically a scalar primary key | DN, usually mapped as `javax.naming.Name` |
| Querying | JPQL, Criteria, SQL | LDAP filter, base DN, scope, and controls |
| Paging | `Pageable`, `Page`, `Slice` via query execution | LDAP repositories do not directly support paging; use paged-results control via Spring LDAP |
| Sorting | `Sort`/`ORDER BY` | LDAP repositories do not directly support sorting; may require server sort control |
| Total result count | `COUNT` query typically used to construct `Page` | Server may not supply an estimate; separate count/search can be expensive |
| Relationships | Joins, lazy/eager, cascade by mapping | No SQL joins; DN-valued attributes or group memberships need separate queries/mappings |
| Transactions | Database transaction manager and semantics | Do not infer multi-entry ACID transactions from an LDAP repository |
| Entity changes | Dirty checking per persistence context | No default JPA persistence context/dirty checking |

Repository abstractions standardize calling patterns, but **actual capabilities depend on the store module**. A method can be valid Java syntax without meaning the LDAP repository implements JPA semantics.

## 2. What Spring LDAP Repositories Support and Do Not Support

A Spring LDAP repository is built on ODM entities and Spring Data repository infrastructure. A typical repository:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);

    List<DirectoryPerson> findBySn(String surname);
}
```

With current Spring LDAP:

- Entities must use Spring LDAP ODM annotations.
- The ID of an ODM entity is a Distinguished Name of type `javax.naming.Name`.
- `LdapRepository<T>` takes one type parameter for the entity; the ID defaults to `Name`.
- `LdapRepository` is used when you need `LdapQuery` parameter support in the repository infrastructure.
- **Paging and sorting are not directly supported by Spring LDAP repositories.**

Common keywords like `First`/`Top` or `OrderBy...` may appear in Spring Data Commons documentation, but the generic parser does not prove the LDAP store supports every combination. If your project needs to limit a repository query, confirm your exact version's behavior with integration tests. Even if a `First`/`Top` limit is supported, it does not produce a continuation cookie for the next page; when explicit control is needed, use `countLimit` via `LdapQuery` or search controls.

Consequently, do not design a repository like this expecting it to run like JPA:

```java
// Do not assume this paging/sorting API is supported by Spring LDAP repositories.
Page<DirectoryPerson> findBySn(
        String surname, Pageable pageable);

// Do not assume dynamic Sort is a guaranteed LDAP repository feature.
List<DirectoryPerson> findBySn(
        String surname, Sort sort);
```

Examples of `Pageable`, `Page`, `Slice`, and `Sort` in Spring Data Commons documentation describe the shared abstraction. Spring LDAP's store-specific documentation determines actual execution support. Never infer that an interface extending `PagingAndSortingRepository` automatically gains server-side paging or sorting when the backing store lacks support.

## 3. Distinguishing Result Limits from Pagination

Three concepts are frequently confused:

| Mechanism | Meaning | Can Fetch Next Page? |
|---|---|---|
| `countLimit` / size limit | Stops search once max entry count is reached | No |
| Paged Results Control | Server returns results in batches and issues a continuation cookie | Yes, if server supports it and cookie remains valid |
| Slicing a `List` in Java | Loads results and takes a slice via `subList` | Client-side slicing only; does not reduce fetched data |

Example:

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

`countLimit(100)` caps the number of entries the search request may return. It **has no page number, offset, or cookie**. If 1,000 entries match, this query gives no way to resume from entry 101.

Likewise, the following code is not server-side pagination:

```java
List<DirectoryPerson> all = repository.findBySn("Nguyen");

int from = pageNumber * pageSize;
int to = Math.min(from + pageSize, all.size());

List<DirectoryPerson> page = all.subList(from, to);
```

The directory server already had to process — and the client already downloaded — all results before slicing the list. This is acceptable only for small, clearly bounded datasets with a valid business justification.

## 4. Paged Results Control per RFC 2696

LDAP has the **Simple Paged Results Manipulation** extension described in RFC 2696. The client sends:

- Desired page size.
- An empty cookie on the first request.
- The latest cookie returned by the server on the next request.

The server returns a batch of entries for the current page along with a cookie. The cookie is opaque server-generated data; the client must never interpret its contents or fabricate one itself.

```text
Request 1: Search + PagedResults(size=100, cookie="")
                 │
                 ▼
        LDAP server returns 100 entries
                 │
                 └── cookie = C1
                         │
                         ▼
Request 2: Search + PagedResults(size=100, cookie=C1)
                 │
                 ▼
        LDAP server returns next 100 entries
                 │
                 └── cookie = C2
                         │
                         ▼
                       ...
                         │
                         ▼
        Response empty cookie → no more pages
```

Important rules:

1. The cookie must be preserved verbatim as returned by the server; never decode or modify it.
2. Subsequent requests must keep the original search parameters identical: base, filter, scope, and related controls. The RFC allows changing page size, but search parameters must not be altered arbitrarily.
3. Always use the cookie from the latest response; never revert to an older cookie.
4. Once the cookie is empty, the sequence is complete and the cookie is no longer usable.
5. The server may reject a cookie if paging state expired or was evicted.
6. The total entry estimate in the response is optional; `0` or an absent estimate does not mean zero results.
7. If directory data changes during traversal, the client may see duplicate or skipped entries within the bounds described by the RFC.

Paged results are a **stateful search sequence**, not SQL `OFFSET n LIMIT m`.

## 5. Using `PagedResultsControlExchangeDirContextProcessor` with Spring LDAP 4.1+

Spring LDAP 4.1 introduces `PagedResultsControlExchangeDirContextProcessor`, a `DirContextProcessor` dedicated to managing request/response controls for paged results.

The example below illustrates reading all pages using the same LDAP context:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;
import org.springframework.ldap.core.support.LdapOperationsCallback;

public class PagedPeopleReader {

    public record PersonSummary(
            String uid, String commonName, String email) {}

    private final ContextSource contextSource;

    public PagedPeopleReader(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public List<PersonSummary> readAllActivePeople() {
        final int pageSize = 100;

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(0);
        controls.setTimeLimit(5000);
        controls.setReturningAttributes(
                new String[] {"uid", "cn", "mail"});

        AttributesMapper<PersonSummary> mapper = attrs ->
                new PersonSummary(
                        attrs.get("uid") == null
                                ? null : (String) attrs.get("uid").get(),
                        attrs.get("cn") == null
                                ? null : (String) attrs.get("cn").get(),
                        attrs.get("mail") == null
                                ? null : (String) attrs.get("mail").get());

        PagedResultsControlExchangeDirContextProcessor paging =
                new PagedResultsControlExchangeDirContextProcessor(
                        pageSize);

        return SingleContextSource.doWithSingleContext(
                contextSource,
                (LdapOperationsCallback<List<PersonSummary>>) operations -> {
                    List<PersonSummary> result = new ArrayList<>();

                    do {
                        List<PersonSummary> onePage = operations.search(
                                "ou=people",
                                "(&(objectClass=inetOrgPerson)"
                                        + "(employeeStatus=active))",
                                controls,
                                mapper,
                                paging);

                        result.addAll(onePage);
                    } while (paging.hasMore());

                    return result;
                });
    }
}
```

Key details in the example:

- `SearchControls` configures scope, time limit, and returning attributes.
- `PagedResultsControlExchangeDirContextProcessor(100)` requests a page size of 100.
- `operations.search(..., paging)` sends the search with the paging control.
- `paging.hasMore()` checks whether the server returned a continuation cookie.
- `SingleContextSource.doWithSingleContext(...)` keeps the same connection across the loop.
- Results are accumulated into a `List` for illustration. For very large datasets, process each page and stream it to a consumer rather than holding everything in RAM.

`countLimit(0)` in `SearchControls` sets no overall client count limit. The server may still enforce its own administrative limit.

### Older Spring LDAP Versions

`PagedResultsDirContextProcessor` was used in versions prior to Spring LDAP 4.1. In the newer API, it has been deprecated in favor of `PagedResultsControlExchangeDirContextProcessor`. Check your resolved dependency version before copying imports and code. Whichever processor is used, keeping the same connection for the entire sequence remains critical.

## 6. Why Does Paging Require the Same Connection?

`LdapTemplate` normally acquires and closes a context per operation. However, a paged-results cookie may be tied to server-side state on a connection/session. If each page uses a different connection, the server may fail to continue the sequence.

Spring LDAP offers several ways to hold a connection:

- `SingleContextSource` to execute multiple operations on the same context.
- `ContextSourceTransactionManager` paired with `TransactionAwareContextSourceProxy` when the architecture uses compatible transaction support.
- With Spring LDAP 4.1+, control processors also document requiring the same LDAP connection for stateful controls.

Do not instantiate a new processor per page if it loses cookie state. Do not pass a cookie to another worker using a different connection. Do not store a cookie, open a new connection minutes later, and assume it remains valid.

### A Cookie Is Not an Offset

A cookie can be an opaque byte sequence, not a page number. Never:

- Increment/decrement a cookie manually.
- Reuse user A's cookie for user B.
- Change base/filter and continue with an old cookie.
- Reuse a cookie after the server returns an empty cookie.
- Assume a cookie can be replayed after the sequence ends.
- Treat a cookie as an immutable directory snapshot.

## 7. Designing a Pagination API for Web Applications

A REST API often wants to return:

```json
{
  "items": [],
  "nextPageToken": "opaque-token",
  "hasMore": true
}
```

LDAP paging does not natively supply page numbers/offsets. For web APIs, the backend must manage continuation state:

1. Authenticate the caller and determine the tenant/base DN.
2. Normalize filter, scope, and sort policy.
3. Start a paging sequence on an appropriate LDAP connection.
4. Store continuation state server-side if spanning multiple HTTP requests.
5. Return a signed application token or random reference ID pointing to server-side state.
6. On the next request, validate the token against the principal, query signature, page size, and expiration.
7. Continue the sequence using the exact preserved cookie and connection/session.
8. When data ends or the token expires, close/release state and the connection.

**You do not need to expose the raw LDAP cookie to the browser.** Cookies can depend on session and server implementation. Application tokens should hide LDAP details and bind to user/tenant/query to prevent misuse of continuation state.

When deploying multiple backend instances, design session affinity or coordinated state routing so the next request continues on the right LDAP connection. A cookie alone does not make connection state portable across instances.

### Cursor APIs Are Not Equivalent to `PageRequest`

`PageRequest.of(3, 50)` implies offset 150. LDAP paged results use continuation cookies. A more fitting cursor API looks like:

```java
public record DirectoryPageRequest(
        String continuationToken,
        int pageSize
) {}

public record DirectoryPage<T>(
        List<T> items,
        String nextContinuationToken,
        boolean hasMore
) {}
```

This is only the API contract. The backend must properly retain cookies and connection state; it cannot simply receive a token and call `findAll()` from scratch.

## 8. `countLimit`, Total Count, and `Page<T>`

A `Page<T>` usually carries:

- Content.
- Page number.
- Page size.
- Total elements.
- Total pages.

To compute total count, databases typically run an extra `COUNT(*)`. LDAP may provide an estimate in the paged-results response, yet RFC 2696 permits servers not to know or not to return an estimate. Therefore:

- Do not treat the estimate as a guaranteed exact total.
- Do not derive total pages from the estimate if the server does not return valid data.
- Do not run a full search just to count entries when entry count is large.
- If an exact count is required, design a dedicated use case and evaluate cost/ACLs/limits.
- For UIs, `hasMore`/cursors are usually far more practical than total page counts.

`countLimit` on LDAP `SearchControls` caps results for one search request. It does not replace the paged-results control and does not produce `Page<T>` metadata.

## 9. Sorting: LDAP Server-Side Sort Control

LDAP has no default ordering for search results. Without requesting a sort control, never assume entries will consistently return ordered by:

- Ascending DN.
- Ascending UID.
- Creation order.
- The order returned by the previous server call.
- The same order as a test run.

**Server-side sorting** is specified in RFC 2891. The client sends sort keys consisting of attribute names and optional ordering rules/reverse flags. The server returns a dedicated response control reporting the sort status.

Example requesting sorting by surname, then given name:

```text
Sort keys:
1. sn
2. givenName
```

Conditions to satisfy:

- The sort attribute must exist and have an appropriate ordering matching rule.
- The server must support the sort control.
- The server may limit sort keys or reject sorting due to resource limits.
- Sorting has its own response code, which may fail even while the search operation still returns entries.
- If the control is non-critical, the server may ignore an unsupported control; the client must inspect the response to know whether results are truly sorted.
- Multi-valued attributes and entries missing the sort key have specific RFC semantics; do not assume SQL column sorting behavior.

### Spring LDAP 4.1+: `SortControlExchange`

Spring LDAP 4.1 provides `SortControlExchange` and `ControlExchangeDirContextProcessor`:

```java
import javax.naming.ldap.SortControl;
import javax.naming.ldap.SortResponseControl;

import org.springframework.ldap.control.ControlExchangeDirContextProcessor;
import org.springframework.ldap.control.SortControlExchange;

SortControlExchange exchange =
        new SortControlExchange("sn", "givenName");

ControlExchangeDirContextProcessor<SortControl, SortResponseControl>
        sortProcessor =
        new ControlExchangeDirContextProcessor<>(exchange);
```

Pass `sortProcessor` into an `LdapTemplate`/`LdapOperations` search overload accepting `DirContextProcessor`:

```java
List<PersonSummary> sortedPeople = ldapTemplate.search(
        "ou=people",
        "(&(objectClass=inetOrgPerson)(employeeStatus=active))",
        searchControls,
        mapper,
        sortProcessor);

SortResponseControl response =
        sortProcessor.getExchange().getResponse();

if (response == null || !response.isSorted()) {
    throw new IllegalStateException(
            "LDAP server did not confirm sorted results");
}
```

This example requests ascending sorting on the sort keys built by `SortControlExchange`. If business logic requires descending order, specific matching rules, or complex sort keys, use controls matching your Spring LDAP API/version and test against the target server.

### Do Not Sort in Java After Each Page

If you load each page and sort each page in Java, the global result is not sorted:

```text
Page 1: A, C, F  → sort locally → A, C, F
Page 2: B, D, E  → sort locally → B, D, E

Combine two pages:
A, C, F, B, D, E
```

That result is not globally ordered. If global ordering across pages is needed, ask the server to sort the full result set using the sort control alongside the paged-results control, or use another strategy that can guarantee global ordering.

## 10. Combining Sorting and Paging

When sending a sort control alongside a paged-results control:

- The sort key list must be sent on every page request.
- Sort keys must not change between requests of the same sequence.
- The server must sort the entire result set before slicing pages, not just sort per page.
- Paging cookies must continue on the same connection.
- Both sort response and paging response must be checked.

Spring LDAP supports combining `DirContextProcessor` instances via `AggregateDirContextProcessor`:

```java
import javax.naming.ldap.SortControl;
import javax.naming.ldap.SortResponseControl;

import org.springframework.ldap.control.ControlExchangeDirContextProcessor;
import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.control.SortControlExchange;
import org.springframework.ldap.core.support.AggregateDirContextProcessor;

PagedResultsControlExchangeDirContextProcessor paging =
        new PagedResultsControlExchangeDirContextProcessor(100);

ControlExchangeDirContextProcessor<SortControl, SortResponseControl>
        sorting =
        new ControlExchangeDirContextProcessor<>(
                new SortControlExchange("sn", "givenName"));

AggregateDirContextProcessor controls =
        new AggregateDirContextProcessor();
controls.addDirContextProcessor(paging);
controls.addDirContextProcessor(sorting);
```

Use `controls` as the processor for each search within a `SingleContextSource` sequence. After receiving the final page, inspect the sort response from `sorting.getExchange().getResponse()` and confirm the server verified sorting.

If the server does not support one of the two controls, handle it per defined policy. Never return data as if it were sorted and paginated when the server ignored or rejected a control.

## 11. Sort Keys, Schema, and Missing Data

Sorting is more than specifying an attribute name. The server needs to know how to compare values per schema:

- Does the attribute have a matching ordering matching rule?
- Is case-ignore ordering or case-exact ordering expected?
- Are values timestamps, integers, DNs, or strings?
- Can the attribute be multi-valued?
- Where do entries missing the sort attribute appear?
- Does the server have indexes or sort size limits?

For example, `sn` may have different ordering behavior from `createTimestamp` or a custom numeric attribute. If the sort key does not exist or lacks a suitable matching rule, the server may return an error in the sort response control.

Never let clients pass arbitrary attribute names. Map API fields through an allowlist:

```java
public enum PeopleSortField {
    SURNAME("sn"),
    GIVEN_NAME("givenName"),
    UID("uid");

    private final String ldapAttribute;

    PeopleSortField(String ldapAttribute) {
        this.ldapAttribute = ldapAttribute;
    }

    public String ldapAttribute() {
        return ldapAttribute;
    }
}
```

When sort direction or multiple keys are needed, explicitly define the key list and directions in the service. Never concatenate query parameter strings into LDAP controls.

## 12. Options When Repository Paging Cannot Be Used

Depending on your requirements, several options exist:

| Need | Suitable Approach |
|---|---|
| Find one entry by DN | `findById(Name)` or `LdapTemplate.lookup` |
| Search by attribute with small result set | Repository query method returning `Optional<T>`/`List<T>` |
| Cap entries for a single search | `LdapQuery.countLimit(...)` or `SearchControls.setCountLimit(...)` |
| Traverse large datasets page by page | `PagedResultsControl` via `LdapTemplate` |
| Sort results on server | Server-side sort control via `LdapTemplate` |
| Combine paging and sorting | Paged Results + Sort controls on the same sequence/connection |
| Small dataset, no server paging needed | Fetch bounded results and sort in Java |
| Browse entire directory | Dedicated use case, dedicated permissions, strict base/scope, paging, and audit |

### Limiting Result Count with `LdapQuery`

If you only need up to a fixed number of entries, set `countLimit`:

```java
LdapQuery limitedQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(50)
        .timeLimit(3000)
        .where("objectClass").is("inetOrgPerson");

List<DirectoryPerson> firstBatch =
        ldapTemplate.find(limitedQuery, DirectoryPerson.class);
```

This is a bounded search. It does not indicate where the next page starts and guarantees no order without a sort control.

## 13. JPA Features Not to Infer for LDAP

| Habit from JPA | Accurate View in LDAP |
|---|---|
| `JpaRepository.findAll(Pageable)` | `LdapRepository` does not directly provide paging per store-specific docs |
| `Sort.by("name")` | Does not automatically translate into an LDAP sort control |
| `Page<T>` with total pages | Paged-results estimate does not guarantee an exact total |
| `ORDER BY` in JPQL | LDAP uses server-side sort controls and matching rules |
| `@OneToMany`/`@ManyToMany` | LDAP entries have DN attributes/group memberships; need separate queries/mappings |
| Lazy loading relationships | No JPA persistence context to load relations automatically |
| Cascade persist/remove | Do not assume writing/deleting one entry cascades to related entries |
| Dirty checking | Mutating a Java object does not auto-sync back to LDAP |
| `@Transactional` like a database | Do not infer multi-entry LDAP ACID transactions |
| JPQL bulk update/delete | LDAP modify/delete operates per entry and ACL; define each operation explicitly |
| SQL offset pagination | LDAP paged cookie is continuation state, not an offset |
| Stable result ordering | Searches without a sort control guarantee no ordering |

A query method named like generic Spring Data does not mean all relational database semantics exist. Read the store-specific documentation and write integration tests against a real directory.

## 14. QueryDSL Does Not Solve Paging/Sorting on Its Own

Spring LDAP supports QueryDSL predicates for building search criteria. This is useful for complex filter expressions or stronger type safety.

However:

- A QueryDSL predicate only describes query conditions.
- It does not automatically create an RFC 2696 paged-results sequence.
- It does not automatically send an RFC 2891 sort control.
- Do not infer `Pageable`/`Sort` support merely because a repository has a QueryDSL extension.
- You still need Spring LDAP controls if the use case requires server-side paging/sorting.

Distinguish **how filters are expressed** from **how search results are controlled**.

## 15. Common Errors When Handling Large Results

| Mistake | Consequence | Fix |
|---|---|---|
| Using `Pageable` like JPA | LDAP repository lacks corresponding paging semantics | Use Paged Results Control |
| Treating `countLimit` as page size | Caps only one search, no continuation | Use cookie-based paging |
| Opening a new connection per page | Server may reject the cookie | Keep the same connection via `SingleContextSource` or transaction-aware proxy |
| Creating a new processor per page | Loses cookie/control exchange state | Reuse the same processor across the sequence |
| Changing filter/base/scope mid-paging | Cookie no longer matches initial query | Keep search parameters constant |
| Decoding the cookie yourself | Breaks opacity | Only store and resend the cookie |
| Treating result size estimate as exact total | UI shows wrong page counts | Use `hasMore`; treat estimate as optional |
| Sorting each page in Java | Results are not globally sorted | Use server-side sort control |
| Failing to check sort response | Server may silently ignore sort | Verify response control |
| Sorting an attribute without ordering rule | Sort fails or behaves unexpectedly | Check schema/matching rule |
| Fetching everything then calling `subList` | Wastes RAM and time; server returned everything | Paginate directly in LDAP |
| Browsing from root naming context | Risks reading unauthorized data | Keep base DN/scope within authorization bounds |
| Failing to close streams/connections | Resource leaks | Manage lifecycle and try/finally properly |

## 16. Performance and Server Limits

Paged results do not make a broad query cheap. The server still evaluates filters, ACLs, indexes, and sort keys.

Before enabling paging/sorting:

1. Narrow the base DN and search scope.
2. Choose a selective filter with the right `objectClass`.
3. Confirm filter/sort attributes are indexed if the server supports indexing.
4. Request only needed attributes.
5. Choose a moderate page size; measure latency and memory.
6. Set a time limit and handle size/time limit exceptions.
7. Check ACLs, referrals, and administrative limits.
8. Bound concurrent paging sequences so server session state is not exhausted.
9. Terminate sequences cleanly when callers cancel or leave the screen.
10. Avoid sorting huge sets if the server cannot sustain it.

The server may enforce a size limit smaller than your page size, deny sorting due to permissions, or return unsupported control. Clients must distinguish search results from each control's response.

## 17. Testing Paging and Sorting

Do not just test that a method returns a `List`. Verify protocol behavior and results against the actual directory server.

### Unit Tests

- Page size is within configured bounds.
- Query builder preserves base, scope, and filter.
- Sort fields map through an allowlist.
- Sort direction rejects raw LDAP syntax.
- API rejects negative or oversized page sizes.
- Continuation token is bound to principal and query signature.
- Canceling a sequence frees resources.

### Integration Tests

Seed at least 250 entries so a page size of 100 produces multiple pages:

| Test Case | Expectation |
|---|---|
| No matching entries | One empty page, no further pages |
| 1 entry | One page, final empty cookie |
| 250 entries, page size 100 | Three pages (100, 100, 50) if supported by server |
| Continuing with latest cookie | Fetches the next page |
| Continuing with stale cookie | Do not assume support; verify server error/behavior |
| Changing filter mid-sequence | Sequence must be rejected or restarted |
| Using a different connection | Verify whether server rejects cookie |
| Server lacks paged control support | Handle unsupported/ignored per criticality |
| Server lacks sort support | Do not report results as sorted |
| Sort response error | Return appropriate error/diagnostic |
| Sort + paging | Verify global ordering across page boundaries |
| Entry missing sort attribute | Verify placement per server/RFC semantics |
| Directory mutates during paging | Do not assume immutable snapshot |
| Caller cancels | Context closes and sequence stops |
| ACL hides entry/attribute | Do not treat partial data as complete results |

### Example Test Data

Create entries with out-of-order surnames, for example:

- `uid=u1001`, `sn=Tran`
- `uid=u1002`, `sn=Nguyen`
- `uid=u1003`, `sn=Le`
- `uid=u1004`, `sn=Pham`

When sorting ascending by `sn`, results must follow `Le`, `Nguyen`, `Pham`, `Tran` per the server's matching rule. Place entries across two different pages to prove the server sorts the entire set before paging.

## 18. Hands-On Exercise

An employee administration API needs to display active users in `ou=people`, 100 entries per page, sorted by surname and given name.

Requirements:

1. Create `PersonRepository extends LdapRepository<DirectoryPerson>` for small business lookups.
2. Do not declare `Pageable`/`Sort` expecting the repository to paginate automatically.
3. Write a service using `LdapTemplate`/`LdapOperations`.
4. Create `SearchControls` with `SUBTREE_SCOPE`, `timeLimit`, and returning attributes.
5. Use `PagedResultsControlExchangeDirContextProcessor(100)`.
6. Use `SortControlExchange("sn", "givenName")`.
7. Combine both processors with `AggregateDirContextProcessor`.
8. Execute the entire sequence inside `SingleContextSource`.
9. Verify the sort response control.
10. Design `DirectoryPage<T>` and a continuation token at the API layer.
11. Bind the token to principal, tenant, base DN, filter, and sort keys.
12. Test the final page, expired cookies, unsupported controls, ACLs, and directory changes mid-sequence.

**Self-assessment questions:**

- Why is `countLimit(100)` not equivalent to paged results?
- Why is a page cookie not an offset?
- Why is the same connection needed when continuing paging?
- Why can `Page<T>` not be inferred from a result size estimate?
- Why does sorting each page in Java fail to produce global ordering?
- If the server ignores the sort control, what must the application do?
- Why does a query method named `OrderBy...` still require checking store-specific support?

## 19. Pre-Release Checklist

- [ ] Checked documentation for your exact Spring Data LDAP/Spring LDAP version.
- [ ] Do not assume `LdapRepository` supports `Pageable`, `Page`, `Slice`, or `Sort`.
- [ ] Do not treat `countLimit` as pagination.
- [ ] Chose RFC 2696 Paged Results Control when traversing large datasets.
- [ ] Use the latest opaque cookie and keep search parameters unchanged.
- [ ] Keep the same LDAP connection across the entire paging sequence.
- [ ] Use processors/APIs matching your Spring LDAP version; do not copy deprecated classes into newer versions.
- [ ] If sorting, verified server support for RFC 2891 sort control.
- [ ] Sort keys are allowlisted and have compatible ordering matching rules.
- [ ] Inspect the sort response control; never assume the server sorted results.
- [ ] When combining sort + paging, send consistent sort keys on every page and verify global ordering.
- [ ] Never sort individual pages in Java.
- [ ] Never load the whole directory just to slice pages in memory.
- [ ] Base DN, scope, and filter obey authorization/tenant boundaries.
- [ ] Timeouts, page-size limits, server-limit handling, and cancellation are implemented.
- [ ] Continuation tokens do not leak raw cookies and are bound to caller/query.
- [ ] Integration tests run against the exact target directory product/version.

### References

- [Spring LDAP Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html) — notes that paging/sorting are not supported by Spring LDAP repositories.
- [Spring Data LDAP Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html) — repository setup, ODM, and `Name`-typed IDs.
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html) — `DirContextProcessor` and paged search.
- [Spring LDAP API — PagedResultsControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html).
- [Spring LDAP API — SortControlExchange](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/SortControlExchange.html).
- [Spring LDAP API — ControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/ControlExchangeDirContextProcessor.html).
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696).
- [RFC 2891 — LDAP Control Extension for Server Side Sorting of Search Results](https://www.rfc-editor.org/rfc/rfc2891).

**Conclusion:** Spring Data LDAP repositories enable querying entries via ODM and method names, but do not carry JPA's paging/sorting semantics. When true paging is needed, use RFC 2696 and continuation cookies on the same connection; when global ordering is needed, use RFC 2891 sort controls and verify the server response. Keep base/scope/ACLs tight, bound page sizes, manage connection/cookie lifecycles properly, and test against the target directory so your application never mistakes a truncated or unsorted list for complete results.
