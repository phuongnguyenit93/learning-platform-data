# Repository Pagination and Server Limits in Spring LDAP

An LDAP repository can expose a very concise method to find users, yet when a directory holds tens of thousands of entries, the critical questions are: **is the returned data complete, is it truly paginated on the LDAP server, and what happens when the server enforces its own limits?** If you apply Spring Data JPA assumptions to Spring Data LDAP without checking actual support, the application may mistake a truncated list for the entire directory.

This lesson belongs to the **Repository** chapter of the **SPRING_LDAP** track. It clarifies the boundary between **Spring Data LDAP Repositories**, bounded queries with `LdapQuery`/`SearchControls`, and **Simple Paged Results** at the LDAP server level; it then guides you through using `LdapTemplate` when you genuinely need to read multiple pages sequentially, manage cookies, handle size/time limits, sorting, and partial-result errors. These principles connect directly to schema, filters, DNs, `ContextSource`, TLS connections, pooling, and safe directory testing.

## 1. Three Concepts Often Lumped Together as "Pagination"

Distinguish them clearly:

| Concept | How It Works | Guarantees Reading the Next Page? |
|---|---|---|
| **Repository returns a limited list** | A query requests at most N entries, or the application keeps only the first N items | **No**; there is no cookie or continuation cursor |
| **In-memory application pagination** | Fetches all results, then slices the `List` by page number/page size | Can slice fetched results, yet consumes RAM; if the server truncates results, **data is missing** |
| **LDAP Simple Paged Results** | Server returns one page plus a cookie to continue the same query sequence | **Conditionally yes**; requires RFC 2696 support, cookie management, and the same connection |

An HTTP API accepting `page=3&size=50` does not mean the LDAP provider performed server-side pagination. It might simply slice an array after loading every entry—or worse, construct a "page" from an incomplete result set truncated by a server-side size limit.

~~~mermaid
flowchart TD
    A["User list request"] --> B{"Need all data or only a small result?"}
    B -->|"Few entries, clear limit"| C["LdapRepository / LdapQuery"]
    B -->|"Many entries, batch reading needed"| D["LdapTemplate + LDAP Paged Results"]
    C --> E["Bounded List; no next-cookie"]
    D --> F["Page search + response cookie"]
    F --> G{"Does cookie have more data?"}
    G -->|Yes| H["Fetch next page on same connection"]
    H --> F
    G -->|No| I["Complete, release resources"]
~~~

**Bottom line:** capping the number of entries returned by a single query and resumable pagination are two completely different features.

## 2. Does Spring Data LDAP Repository Support Pageable and Sort?

**No, not for standard Spring Data LDAP repositories as documented officially.** The Spring Data LDAP configuration documentation explicitly states that paging and sorting are **not supported on LDAP repositories** due to protocol specifics. Spring Data Commons presents `Page<T>`, `Slice<T>`, `Pageable`, `PagingAndSortingRepository`, and `Sort` as **general infrastructure abstractions**, not a guarantee that every datastore implements them.

Design consequences:

- Do not copy `Page<PersonEntry> findBy...(..., Pageable pageable)` from JPA examples and assume it works on `LdapRepository`.
- Do not extend `PagingAndSortingRepository` to "enable" LDAP pagination; the generic interface does not magically generate protocol support or an LDAP implementation.
- Do not assume `findAll()` returning a `List` can safely fetch unbounded entries from an LDAP server.
- Do not pass `Sort.by("cn")` to a repository and assume the server will send sorted results.

**Pagination at the lower Spring LDAP layer does exist** via `LdapTemplate` and LDAP Controls. Thus, this is a difference in **API layer**, not a claim that LDAP in general can never support paging or sorting.

### Check documentation for the exact module

| API Name | Module | What to Remember |
|---|---|---|
| `org.springframework.data.ldap.repository.LdapRepository<T>` | Spring Data LDAP | CRUD/repository queries; no standard paging/sorting support |
| `org.springframework.data.domain.Pageable`, `Page`, `Slice`, `Sort` | Spring Data Commons | Abstractions usable when supported by the store module |
| `org.springframework.ldap.core.LdapTemplate` | Spring LDAP | Search, mapping, and request/response control support |
| `PagedResultsControlExchangeDirContextProcessor` | Spring LDAP | Coordinates Simple Paged Results at the search level |
| `SingleContextSource` | Spring LDAP | Holds the same context/connection across a suitable sequence of operations |
| `javax.naming.ldap.PagedResultsControl` | JNDI | Requests page size and cookie via LDAP control |

For projects on a different version or custom libraries, always verify the documentation and run integration tests against the **actual running version**. This content describes standard repository behavior and does not preclude a custom repository implementing its own paging mechanism.

## 3. Which Query Patterns Suit Repositories?

A typical LDAP repository uses an ODM entity with `@Entry`, `@Id`, and `@Attribute` fields. The entity's ID is a **DN of type `javax.naming.Name`**, not a relational table's `Long` or `Integer`.

Minimal entity example:

~~~java
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    public PersonEntry() {}

    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
    public String getSurname() { return surname; }
}
~~~

Repository:

~~~java
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    // findAll(), findById(Name), save(...) are inherited;
    // findAll(LdapQuery) is an LDAP-specific method.
}
~~~

With `LdapRepository<PersonEntry>`, you can pass an `LdapQuery` to `findAll(LdapQuery)`:

~~~java
import java.util.List;

import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

// Code snippet inside a service with PersonRepository injected.
LdapQuery criteria = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("an");

List<PersonEntry> matches = repository.findAll(criteria);
~~~

With a specific UID search and suitable base DN, the result set is usually small. However, **UIDs are not automatically unique across the entire DIT**: the same `uid=an` can appear under different OUs. The repository is not responsible for enforcing global business key uniqueness.

### When should you avoid calling unconditional findAll()?

If an admin module needs to display all users across multiple departments, `repository.findAll()` can trigger an overly broad search. Risks include:

1. Too many entries, straining network bandwidth and Java heap memory.
2. The server enforcing `sizeLimit` or `timeLimit`, causing incomplete results or exceptions.
3. Returned data containing many attributes unnecessary for the screen.
4. Callers mistaking the returned list for a complete snapshot of the directory.
5. Concurrent modifications in the DIT making results across separate calls inconsistent.

Use repositories for **DN lookups, UID lookups in a clear scope, or CRUD on identified entities**. When processing large datasets, consider a dedicated search/batch component built on `LdapTemplate` or JNDI controls.

## 4. Query Limits Are Not the Next Page

Spring LDAP can express search limits using `LdapQueryBuilder`:

~~~java
LdapQuery limited = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(100)
        .timeLimit(5_000)
        .attributes("uid", "cn")
        .where("objectClass").is("inetOrgPerson");
~~~

Meaning:

| Setting | Effect | What It Cannot Do |
|---|---|---|
| `base("ou=people")` | Chooses the starting point of the search | Create parent DNs or guarantee unique UIDs |
| `searchScope(SUBTREE)` | Searches both the base and descendant levels | Sort results automatically |
| `countLimit(100)` | Sets the requested cap on returned results | Generate a cookie or page 2 |
| `timeLimit(5_000)` | Limits search duration at the JNDI API in ms | Enforce a deadline for the entire HTTP request |
| `attributes("uid","cn")` | Requests only needed attributes | Elevate rights to read ACL-restricted attributes |
| `where(...).is(...)` | Builds an LDAP filter via the builder | Replace business-layer authorization checks |

**Warning about the word "limit":** `countLimit(100)` only caps the scale of a single search. It carries no "offset=100", knows no page number, and returns no next-cookie. Even when the returned count is below the limit, do not infer that you have read every entry in the entire OU.

Furthermore, a search exceeding a size/time limit may return **partial results and then throw an exception** while JNDI iterates over the `NamingEnumeration`. For data synchronization, security audits, or account cleanup, treat this as **FAILED/PARTIAL**, never as "all entries read".

### Filters and attribute mapping

If a mapper expects `cn` yet the request only asks for `uid`, results may lack the `cn` attribute. Conversely, a filter can test `objectClass` or `uid` even if those attributes are excluded from the projection. To reduce payload size and prevent data exposure, request only genuinely needed attributes and handle `null` safely in mappers.

Never concatenate raw input into filters:

~~~java
// Do not do this:
String unsafe = "(uid=" + rawUserInput + ")";
~~~

Use `LdapQueryBuilder` or JNDI's placeholder/filter-argument APIs to escape values according to RFC 4515. Proper escaping protects the filter, yet separate business-layer authorization is still mandatory.

## 5. LDAP Servers Can Limit Data in Several Ways

Each server has its own policies, and administrators can apply different quotas per account, base, filter, or user group:

| Limit Type | Symptom | Impact on Repositories |
|---|---|---|
| **Size limit** | Search is truncated or fails with `sizeLimitExceeded (4)` | The returned list cannot be assumed complete |
| **Time limit** | `timeLimitExceeded (3)` | The search did not finish cleanly |
| **ACLs** | Entries or specific attributes are hidden | Not seeing an entry does not prove it does not exist |
| **Search base/scope rules** | Only one OU is visible, not deeper children | Results depend on query configuration |
| **Referrals / multiple naming contexts** | Server redirects or rejects | Results do not automatically span multiple directories |
| **Limit on open paged searches** | Cannot keep too many concurrent sequences open | Close/abandon sequences and cap concurrency |
| **Page size cap or control support** | Requested page size is not honored as expected | Inspect response controls and errors |
| **Rate limiting / server load** | Slowness, timeouts, or transient errors | Implement controlled retries and reduce load |

For large volumes, coordinate client-side and server-side limits. Do not raise `countLimit` from 100 to 100,000 hoping to bypass the directory's size limit policy. **A client cannot override server limits** with a search parameter.

### How does SearchControls set limits?

At the JNDI layer, `SearchControls` provides:

~~~java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn"});
controls.setCountLimit(0L); // Do not set size limit via SearchControls.
controls.setTimeLimit(0);   // Do not set time limit via SearchControls.
~~~

A value of `0` means **no limit imposed by SearchControls**, which does **not** mean the server must return unlimited entries or that the request can never time out. With paged searches, RFC 2696 defines an interaction between **page size** and **SearchRequest.sizeLimit**: if the page size is greater than or equal to the requested size limit, the server may ignore the paged control because the request can be satisfied in one page.

Therefore, when reading an entire result set with paging, do not combine it with a total `countLimit` smaller than the page size. Design page size, timeouts, and business thresholds intentionally, and handle limits reported by the server.

## 6. Simple Paged Results: The Appropriate Server-Side Mechanism

LDAP Simple Paged Results is specified in **RFC 2696**, using control OID:

~~~text
1.2.840.113556.1.4.319
~~~

Mechanism:

1. The client sends the first `SearchRequest` with the desired page size and an empty cookie.
2. The server returns the first page of entries and a **cookie** in the response control.
3. If the cookie is **non-empty**, the client sends the next search with the latest cookie and identical query parameters.
4. If the cookie is **empty**, the server signals the sequence has ended; the client closes resources.
5. When stopping early while a non-empty cookie remains, the client should abandon the sequence by sending a **request with page size 0 and the last cookie**, while still on the same valid connection.

~~~mermaid
sequenceDiagram
    participant R as "Repository/Service"
    participant T as "LdapTemplate"
    participant S as "LDAP server"
    R->>T: fetchNextBatch()
    T->>S: Search(pageSize=100, cookie=empty)
    S-->>T: 100 entries + cookie A
    T-->>R: batch 1, hasMore=true
    R->>T: fetchNextBatch()
    T->>S: Search(pageSize=100, cookie=A)
    S-->>T: 37 entries + cookie empty
    T-->>R: batch 2, hasMore=false
    Note over R,S: End; release context
~~~

Treat the cookie as an **opaque token**—never decode it, mutate it, pretend it is an offset, or calculate page numbers from it. The response size may be an **estimate of total results** or 0 if the server does not provide an estimate.

Specifically:

- **Do not** use `batch.size() < pageSize` as the end-of-sequence signal.
- **Do not** assume `pageSize=100` means every response returns exactly 100 entries.
- **Do not** assume random access to page 10 without walking the cookie chain.
- **Do not** treat the latest cookie as a token safely reusable on another connection.
- **Do not** assume sorting or a consistent snapshot is provided just because you are paging.

## 7. Why Do Pages Need the Same LDAP Connection?

Spring LDAP's `LdapTemplate` typically acquires a context for the scope of a single search call and returns/closes it afterward. Under RFC 2696, however, **continuation cookies depend on server/connection state**; Spring LDAP documentation requires using the **same underlying connection** across calls.

You cannot simply write:

~~~java
while (hasMore) {
    // Each call to template.search(...) may borrow a
    // different connection from the pool, even with the same ContextSource.
}
~~~

A cookie received on connection A is not guaranteed to work on connection B. Connection pooling **does not guarantee** borrowing the exact same underlying connection on every call.

Spring LDAP provides `SingleContextSource.doWithSingleContext(...)` to run multiple operations through the same context inside one callback. This is the right pattern when reading **an entire paged sequence within a single task**.

### Context usage boundary

~~~text
Start callback with SingleContextSource
    ├── search page 1    -> cookie A
    ├── search page 2    -> cookie B
    ├── ...
    └── search last page -> empty cookie
End callback
    └── framework releases/returns context
~~~

Never store the callback's `LdapContext` in a singleton field. Never return a lazy iterator that relies on a context after its scope ends. If you must paginate **across separate HTTP requests**, design an appropriate application-level protocol instead; do not assume raw LDAP cookies can be handed straight to a frontend.

## 8. Spring LDAP Example: Batch Reading with LdapTemplate

The example below **does not assume `LdapRepository` supports Pageable**. Instead, a dedicated service uses `LdapTemplate` via `LdapOperations`, `PagedResultsControlExchangeDirContextProcessor`, and `SingleContextSource`.

~~~java
import java.util.List;
import java.util.function.Consumer;

import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;

public final class PersonBatchReader {
    private final ContextSource contextSource;

    public PersonBatchReader(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public record PersonRow(String uid, String cn) {}

    public void forEachBatch(
            int pageSize,
            Consumer<List<PersonRow>> consumeBatch) {

        if (pageSize < 1 || pageSize > 500) {
            throw new IllegalArgumentException(
                    "pageSize must be between 1 and 500");
        }
        if (consumeBatch == null) {
            throw new IllegalArgumentException(
                    "consumeBatch is required");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid", "cn"});
        controls.setCountLimit(0L);

        var paging =
                new PagedResultsControlExchangeDirContextProcessor(pageSize);

        SingleContextSource.doWithSingleContext(
                contextSource,
                operations -> {
                    do {
                        List<PersonRow> oneBatch = operations.search(
                                "ou=people",
                                "(&(objectClass=inetOrgPerson)(uid=*))",
                                controls,
                                (AttributesMapper<PersonRow>) attrs -> {
                                    String uid =
                                            (String) attrs.get("uid").get();
                                    String cn = attrs.get("cn") == null
                                            ? null
                                            : (String) attrs.get("cn").get();
                                    return new PersonRow(uid, cn);
                                },
                                paging
                        );
                        consumeBatch.accept(oneBatch);
                    } while (paging.hasMore());

                    return null;
                });
    }
}
~~~

This snippet uses **`javax.naming.directory.SearchControls`** and Spring LDAP's processor rather than `Pageable`. It assumes `ContextSource` is configured with base `dc=example,dc=org`, the LDAP server supports Paged Results, and the application uses a Spring LDAP version providing `PagedResultsControlExchangeDirContextProcessor`.

Example invocation:

~~~java
PersonBatchReader reader = new PersonBatchReader(contextSource);

reader.forEachBatch(100, batch -> {
    // Process within a single page's scope, e.g., ID reconciliation.
    // Do not automatically accumulate all pages into one huge List.
    for (PersonBatchReader.PersonRow person : batch) {
        processPerson(person); // Business method defined by the application.
    }
});
~~~

**The caller snippet** assumes `contextSource` and `processPerson(...)` exist in the application. Key benefit: the callback receives **one batch at a time**, avoiding holding all results in memory at once.

### Significance of each detail

- `SearchControls.SUBTREE_SCOPE` scans all users under `ou=people` and child OUs; use it only if it matches the business scope.
- `setReturningAttributes` avoids fetching unnecessary attributes.
- `setCountLimit(0L)` avoids imposing a client-side total count limit that would defeat paging; server limits still apply.
- The processor attaches the request control, reads the response cookie, and updates `hasMore()` after each search.
- `SingleContextSource` keeps the same context/connection inside the callback.
- Each batch is processed before requesting the next page, lowering peak memory usage as long as the callback does not buffer results.
- Filtering on `uid` can return multiple distinct DNs sharing the same UID; if synchronization needs a stable key, also fetch the DN or an appropriate server identifier in the mapper.
- If a batch fails due to a timeout, size limit, or business callback error, the sequence **must not be considered complete**. Processed records may be partial.

> This example illustrates **the happy path of reading the entire sequence**. If `consumeBatch` aborts or throws early while a cookie remains, abandon the paging sequence per RFC 2696 (page size 0, last cookie) on the same connection if still valid. Simply exiting `SingleContextSource` or discarding the cookie variable is not always equivalent to an explicit server-side abandon.

### What if results must be served to a web API?

Do not hold an open LDAP context across arbitrary "Next page" HTTP requests. If a UI needs long-lived user navigation, consider:

1. A **narrowly filtered search API** with a clearly bounded result set.
2. An **application-side snapshot / temporary result set** (where policy permits), paging over the snapshot while managing TTL and cost.
3. A **backend cursor service** with session contracts, lifetimes, cursor count caps, connection binding, and timely cleanup—only if infrastructure allows safe operation.
4. A keyset/stable-key query strategy with matching sort/filters if the directory supports it and consistency requirements are explicitly designed.

Each option involves trade-offs in performance, concurrent mutations, permissions, and memory. There is no universal "jump to arbitrary page" solution via `PageRequest.of(page, size)` on Spring Data LDAP.

## 9. UI Pagination and LDAP Paging Have Different Contracts

In relational applications, consumers expect payloads like:

~~~json
{
  "page": 3,
  "size": 25,
  "totalPages": 40,
  "totalElements": 1000
}
~~~

Standard LDAP Simple Paged Results defines neither a **page number** nor an exact **totalPages**. It uses sequential cookies, and the result size in responses may only be an **estimate**.

Application APIs should therefore avoid promising an "exact total page count" when backed solely by LDAP responses. A more honest response for sequential iteration looks like:

~~~json
{
  "items": [
    {"uid": "an", "cn": "Nguyen Van An"},
    {"uid": "binh", "cn": "Tran Van Binh"}
  ],
  "complete": false
}
~~~

This JSON example **never exposes the raw LDAP cookie externally**. If continuation is needed, the application backend must manage the stateful workflow and cancellation internally, or choose a different query design. The `complete` flag must be determined from an **empty response cookie** and an error-free search, never just the page item count.

Never log raw cookies: they are internal server state tokens and may be tied to a specific query session.

## 10. Server-Side Sorting: Not Included Automatically with Repositories

Protocol-level LDAP sorting relies on the **Server Side Sorting Control** (RFC 2891), which is separate from the paging control. Spring LDAP provides pre/post-processing hooks to attach LDAP controls as needed, but **standard repositories do not support `Sort` as part of a paging/sorting repository**.

| Requirement | Suggested Approach | Notes |
|---|---|---|
| Sort a small, fully loaded list | Java `Comparator` in the application | Sorts only **fetched** data; cannot recover truncated entries |
| Sort a large dataset when supported by server | LDAP Server Side Sorting Control | Check response control, ACLs, and server capabilities |
| Paging + sorting | Combine controls when supported by server/provider | Keep the exact same sort key, filter, and base across continuations |
| Stable repeatable ordering | Account for tie-breaking keys and concurrent updates | Mutations can cause duplicates or skipped entries |

Never compute "page three alphabetically" by fetching the first 100 entries, sorting those 100 in Java, and taking items 51–75: if the server holds additional entries, the result is **not** the directory-wide order.

When combining paging and sorting, **do not change the sort order mid-sequence while holding a cookie**. RFC 2696 requires continuation search parameters to match the initial request; changing the sort key invalidates cookie semantics.

## 11. Server Size Limit, countLimit, and Paging: Three Layers to Evaluate Together

Suppose a directory has 10,000 entries matching a filter, and the server enforces a policy limit of 1,000 results per query.

| Scenario | Client Requests | What Can Happen |
|---|---|---|
| Repository `findAll()` | No explicit limit | Server truncates or errors; never assume all 10,000 were returned |
| Query `countLimit(300)` | At most 300 entries in one search | No cookie; cannot ask for page 2 from this result |
| Query `countLimit(5_000)` | At most 5,000 entries | Server may still reject or truncate at its own quota |
| Paged results `pageSize=200` | Target 200 entries per search page | Can read sequentially if controls, permissions, and server limits allow |
| Paged results `pageSize=5_000` | Very large single page | Server may reject, cap, or error depending on policy |

**Paging is not a way to bypass ACLs or administrative quotas.** Some servers apply size limits across the entire result set, cap open paged cookies, or lack control support altogether. The application must detect and report these failures cleanly.

### Time limits have distinct semantics

`SearchControls.setTimeLimit(int)` takes **milliseconds** in JNDI, whereas LDAP protocol timers and server policies are expressed and enforced independently. Moreover:

- `com.sun.jndi.ldap.connect.timeout` is the JDK LDAP provider's connect timeout.
- `com.sun.jndi.ldap.read.timeout` is the provider's read timeout.
- One HTTP request may span multiple LDAP operations and Java mappers.
- Server `timeLimitExceeded (3)` does not necessarily correspond to a socket error.

**Do not treat a short `timeLimit` as a substitute for connect/read timeouts.** For long multi-page scans, total duration also depends on page count, server load, and downstream consumer speed.

## 12. Decision Table: Repository or Template?

| Scenario | Default Choice | Why? |
|---|---|---|
| Look up one account by DN | `LdapRepository.findById(Name)` | DN is known; ideal CRUD fit |
| Find a few accounts by UID/email in a small OU | Repository + bounded `LdapQuery` | Clear query and small result set |
| Batch-sync tens of thousands of entries | `LdapTemplate` + RFC 2696 | Needs server-side paging and per-batch processing |
| Web UI wants to jump directly to page 17 | Custom design or snapshot/cursor service | RFC 2696 is not offset pagination |
| Report requires global sorted order | Server-side sorting if supported, or external processing | Repositories do not sort automatically |
| Complete dataset needed for bulk disable/delete | Batch pipeline + completion check + audit | Never rely on a truncated search list |
| Directory lacks RFC 2696 support | Partition filters by OU/attribute or server-specific strategy | Repositories cannot force the server to emit cookies |
| HTTP client only needs a few autocomplete hints | Narrow search base + small limit | No long-lived cursor needed |

**Rule of thumb:** use repositories to express domain entities and clean CRUD; use search APIs with LDAP controls when you need advanced protocol behavior that repositories do not provide.

## 13. Partial Results, Server Errors, and State Control

For a batch reading pipeline, model at least three states:

~~~text
COMPLETE  - empty cookie received, all pages complete
PARTIAL   - some entries/pages processed, sequence not completed
FAILED    - infrastructure, ACL, control, limit, or mapping error
~~~

Common outcomes:

| LDAP Result | Code | Meaning |
|---|---:|---|
| `success` | 0 | Request succeeded; with paging, check the final cookie |
| `timeLimitExceeded` | 3 | Did not finish within time limit |
| `sizeLimitExceeded` | 4 | Results exceeded applicable size limit |
| `unsupportedCriticalExtension` | 12 | Server does not support a required critical control |
| `noSuchObject` | 32 | Search base/DN does not exist or is invisible |
| `insufficientAccessRights` | 50 | Insufficient rights to perform/read |
| `unwillingToPerform` | 53 | Server refused due to policy or state |
| `other` | 80 | Other error; investigate further |

**Never swallow exceptions and return the accumulated List as if complete.** JNDI may throw errors while iterating `NamingEnumeration.hasMore()` or `next()`; Spring LDAP translates these into LDAP data access exceptions. Some entries may already have been processed before the failure occurred.

When syncing into another database, if batches 1–4 committed and batch 5 fails, the target data is **already in a partial state**. Design checkpoints, idempotency, reconciliation, and rerun support. LDAP paging does not create a cross-page or cross-system transaction.

### Concurrent updates can cause duplicates or omissions

RFC 2696 does not guarantee an immutable snapshot if entries change during pagination. An entry renamed/moved, added, or deleted while pages are being read can cause duplicates or missed entries in some situations.

When synchronization requires high consistency, consider server-supported sync/changelog mechanisms, or stable identifiers and change-detection strategies. Enabling sorting alone does not eliminate all race conditions.

## 14. Security and Operations

When an application permits broad directory queries:

- **Restrict search bases** to business-approved OUs; avoid scanning the entire naming context unnecessarily.
- **Constrain filters** with `LdapQueryBuilder`/JNDI placeholders; never concatenate user input into raw filters.
- **Return only required attributes**, keeping `userPassword` and sensitive fields out of DTOs and logs.
- **Use LDAPS or StartTLS** with certificate and hostname verification; manage bind credentials via secret management.
- **Enforce least privilege** on service accounts; never use a directory-wide admin account just for queries.
- **Cap page sizes and concurrency**; large numbers of active paged searches hold server-side state.
- **Close resources promptly**: `NamingEnumeration`/`DirContext` in raw JNDI, or proper `SingleContextSource` scoping in Spring LDAP.
- **Abandon open paging sequences when stopping early**: RFC 2696 specifies sending a request with page size 0 and the last cookie if the same connection is still usable.
- **Do not store raw cookies indefinitely** or transfer cookies to another LDAP session without explicit server support.
- **Monitor** search latency, batch counts, entry counts, active cookies/connections, error codes 3/4/12/53, and retry rates.

Never relax security controls during benchmarks. Enabling TLS, ACLs, or pooling may affect measured throughput, yet those are real production operating conditions—not "noise" to strip away.

## 15. Testing Repository Pagination and Server Limits

To verify behavior, test against a lab LDAP server that supports the expected controls. Repository mocks only confirm a method was called; they **do not prove** the query paged on the server.

| Scenario | Setup | What to Verify |
|---|---|---|
| **Small repository query** | An OU with 10 entries | `findAll(LdapQuery)` returns exact entities in scope |
| **Repository with large dataset** | Create entries exceeding server size limit | Do not mistake a truncated list for the full set |
| **Pageable on repository** | Try JPA-style design | Project does not rely on unsupported features |
| **Successful paged results** | 235 entries, page size 100 | Follow cookies across pages and stop on empty cookie |
| **Entry count equals page size** | 100 entries, page size 100 | Do not infer completion from page length |
| **No results** | Non-matching filter | Terminates cleanly without infinite loops |
| **Oversized page request** | Request large page size | Verify error/capping behavior; never assume server always honors it |
| **Server lacks control support** | Test LDAP with RFC 2696 disabled/unsupported | Detect missing capability clearly; never fall back silently to a truncated list |
| **Mid-sequence disconnect** | Drop connection after page 2 | Do not reuse cookie on a new connection as if valid |
| **Early cancellation** | User cancels task | Abandon sequence when possible and release resources |
| **Size/time limit hit** | Force server limit error | Mark PARTIAL/FAILED, never COMPLETE |
| **Concurrent runs** | Two batch readers sharing a pool | Each sequence holds its own connection without mixing cookies |
| **Sorting + paging** | Sort by CN if supported by server | Keep sort key constant across pages; check consistency |
| **Restricted ACLs** | Account can read only a subset of entries | Distinguish visible set from physical entries on server |

If tests evaluate performance, record entry count, page count, payload per page, latency, heap usage, active contexts, server metrics, and error rates. Good tests also catch cases where **results look valid yet are incomplete**.

## 16. Practice Exercises

### Scenario 1: repository returns exactly 500 entries

The directory has 8,000 accounts; the code runs:

~~~java
List<PersonEntry> people = repository.findAll();
System.out.println(people.size()); // 500
~~~

**Question:** Can we conclude there are only 500 entries?

**Answer:** No. Server limits, ACLs, search base, or other constraints may have affected the result. Check for exceptions, size/time quotas, and search scope. If the business task requires a complete inventory, use a server-supported paging mechanism and mark completion only upon receiving a valid termination signal.

### Scenario 2: adding Pageable to the interface

A developer writes:

~~~java
// This is an example NOT to be assumed to work on a standard LDAP repository.
Page<PersonEntry> findBySurname(String sn, Pageable pageable);
~~~

**Question:** Why should this not be treated as complete LDAP pagination?

**Answer:** Spring Data Commons provides `Pageable`, but standard Spring Data LDAP repositories do not implement paging/sorting under that contract. Simply changing the interface or passing `PageRequest.of(0, 20)` does not produce RFC 2696 cookies. Use a custom implementation/API or `LdapTemplate` with the appropriate paged-results control.

### Scenario 3: is countLimit a page size?

~~~java
LdapQuery q = query()
        .base("ou=people")
        .countLimit(100)
        .where("objectClass").is("inetOrgPerson");
~~~

**Question:** How do you fetch entry 101 onward?

**Answer:** `countLimit(100)` does not generate a next-cookie, so there is no "page 2" from this query itself. To iterate through everything, start a server-supported Simple Paged Results sequence, hold the same connection, and read response cookies via a processor.

### Scenario 4: server returns 70 entries with page size 100

**Question:** Is this the last page?

**Answer:** Not necessarily. An **empty cookie** in a successful search response is the RFC 2696 end-of-sequence signal. If the cookie is non-empty, the client can continue regardless of whether the page contained fewer than 100 entries.

### Scenario 5: batch three hits timeLimitExceeded

A job writes 200 entries into the application database and then fails on the third page.

**Question:** Should it return HTTP 200 with "synced 200 users"?

**Answer:** No. Mark the status as incomplete or failed, save a safe checkpoint, and plan for retry/reconciliation. Never treat those 200 users as the entire directory in order to delete or disable other accounts.

### Scenario 6: is a connection pool alone enough for paging?

**Answer:** No. A pool can hand out a different connection on each call. For cookie-based paged-results sequences, keep the **same underlying connection** per Spring LDAP/server contract, such as using `SingleContextSource.doWithSingleContext(...)`.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "`Pageable` is in Spring Data, so every repository supports it." | Support is store-specific; standard Spring Data LDAP repositories do not support paging/sorting. |
| "`countLimit(100)` means a 100-entry page." | It is a search cap, not a cookie-based paging sequence. |
| "The server returned 100 entries, so that's all there are." | More data may exist, or the server applied a limit. |
| "With RFC 2696, I can jump straight to page 20." | Cookies support sequential continuation, not offset/page indexing. |
| "`getResultSize()` is the exact total entry count." | It may be only an estimate, or 0 if the server does not provide one. |
| "Using a pool ensures all pages use one connection." | Pools do not guarantee same-connection affinity automatically. |
| "A page smaller than page size is the last page." | Check for an empty response cookie. |
| "Paging bypasses all server limits." | It cannot bypass ACLs/policies; servers can cap or refuse the control. |
| "Sorting one page in Java equals sorting the whole directory." | It only sorts fetched data and cannot replace global server-side sorting. |
| "A timeout after a few pages means everything readable was read." | That is a failed/incomplete outcome, not a normal completion. |

## References

- [Spring Data LDAP — Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): explicitly notes paging/sorting are not supported for standard repositories, along with ODM requirements and `Name` ID type.
- [Spring LDAP — Repositories](https://docs.spring.io/spring-ldap/reference/repositories.html): capabilities and limits of `LdapRepository`.
- [Spring Data LDAP — LdapRepository API](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/LdapRepository.html): `findAll(LdapQuery)`, `findOne(LdapQuery)`, and CRUD operations.
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): `PagedResultsControlExchangeDirContextProcessor` and `SingleContextSource` examples.
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html): `@Entry`, `@Id`, `@Attribute`, and entity mapping.
- [RFC 2696 — LDAP Control Extension for Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696): cookies, page size, completion signal, and abandoning sequences.
- [RFC 2891 — LDAP Control Extension for Server Side Sorting](https://www.rfc-editor.org/rfc/rfc2891): LDAP server-side sorting.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): SearchRequest, size/time limits, and result codes.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter structure and data escaping.

## Key Takeaways

**Spring Data LDAP Repositories fit CRUD and bounded queries well, yet they do not automatically provide `Pageable`/`Sort` like relational repositories.** When you need to process thousands of entries page by page, use `LdapTemplate` or JNDI with **LDAP Simple Paged Results** if supported by the server, manage **cookies**, hold the **same connection**, and confirm the final page via an **empty cookie**. `countLimit`, `timeLimit`, and server quotas are not pagination; they can leave result sets incomplete. A sound solution simultaneously ensures **search scope, authorization, connection security, completion signals, and error/retry handling**, rather than merely slicing a `List` into UI pages.
