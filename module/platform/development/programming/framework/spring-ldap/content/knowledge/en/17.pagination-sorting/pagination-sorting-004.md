# Do Not Use SQL-Style Offsets for LDAP Subtree Searches

In relational databases, developers routinely paginate using **LIMIT** and **OFFSET**: fetch 50 rows, skip the first 100 rows, and return "page 3". When moving to **Spring LDAP**, this mindset easily causes bugs: LDAP Search has no SQL **OFFSET** operator, result ordering is not inherently stable, and searching an entire **subtree** can span multiple branches containing large numbers of entries.

In LDAP, the standard approach is the **Simple Paged Results Control** defined by **RFC 2696**: the application requests a batch size per search, receives a server-issued **cookie**, and sends that cookie back to fetch the next portion. When deterministic ordering is needed, the application combines it with the **Server-side Sort Control** if supported by the server. The key is distinguishing **sequential cookie-based pagination** from requirements to **jump directly to page N**.

This lesson belongs to the **Pagination and Sorting** chapter of the **SPRING_LDAP** module. The examples use **LdapTemplate**, **ContextSource**, **SearchControls**, and LDAP controls to explain the mechanics, common pitfalls, and safe API design options.

## 1. Why You Cannot Apply SQL OFFSET Thinking to LDAP

A familiar SQL query:

~~~sql
SELECT uid, cn
FROM people
ORDER BY cn, uid
LIMIT 50 OFFSET 100;
~~~

In LDAP, the application specifies a **base DN**, **scope**, **filter**, and the attributes to return, such as:

~~~text
Base DN:   ou=people,dc=example,dc=org
Scope:     SUBTREE
Filter:    (&(objectClass=inetOrgPerson)(uid=*))
Attrs:     uid, cn
~~~

The request above means finding matching entries **within the people branch**. Standard LDAP Search has no equivalent to **OFFSET 100**. Simply calling **LdapTemplate.search(...)** and discarding the first 100 entries in Java forces the application to **receive and process** at least all the skipped entries, risks exceeding query limits, and provides no ordering guarantee without server-side sorting.

| SQL | LDAP Search |
| --- | --- |
| **FROM people** selects the table | **base DN + search scope** defines the search region in the directory tree. |
| **WHERE** | **LDAP filter**; syntax and matching rules differ from SQL. |
| **ORDER BY** | Requires **Server-side Sort Control** for server-verified ordering. |
| **LIMIT 50** | **Paged Results Control** requests page size 50; **SearchControls.setCountLimit(50)** is a result cap, not a pagination cursor. |
| **OFFSET 100** | **No equivalent operator** in standard LDAP Search. Sequential paging uses a cookie. |
| **COUNT(*)** | A Paged Results response may contain an entry **estimate** or **0** when unknown; not an exact COUNT by default. |

Dangerous example:

~~~text
Initial LDAP query returns (unsorted):
  [U8, U2, U5, U1, U7, U3, U4, U6]

Client skips the first 3 entries, takes the next 3:
  [U1, U7, U3]

A new search may return a different order:
  [U3, U7, U1, U5, U8, U4, U2, U6]

Client skips the first 6 entries to get "page 3":
  [U2, U6]
~~~

Two independent queries do not guarantee a continuous sequence of pages. Even with sorting, simulating offsets by repeatedly fetching and discarding prior pages consumes resources proportional to the skipped entries and remains vulnerable to concurrent data changes.

## 2. Subtree Search Makes the Problem Clearer

In LDAP, a **DN** describes an entry's position in the tree. Given:

~~~text
dc=example,dc=org
└── ou=people
    ├── ou=engineering
    │   ├── uid=an
    │   └── uid=binh
    └── ou=sales
        ├── uid=chi
        └── uid=dung
~~~

The three **SearchControls** scopes have distinct meanings:

| Scope | Search Area | Example with base = **ou=people** |
| --- | --- | --- |
| **OBJECT_SCOPE** | Only the entry at the base DN. | The **ou=people** entry itself. |
| **ONELEVEL_SCOPE** | Direct child entries of the base. | **ou=engineering**, **ou=sales**. |
| **SUBTREE_SCOPE** | The base and all entries below it at any depth. | Includes both OUs and the users beneath them. |

When users reside across multiple OUs, **ONELEVEL_SCOPE** under **ou=people** misses them; **SUBTREE_SCOPE** covers the right scope but may also touch tens of thousands of entries. Never treat **page number × page size** as a "position" you can seek directly within the LDAP tree, because internal traversal order, filters, ACLs, and indexes depend on the server.

Always **narrow the base DN and filter before paginating**. If a screen only displays employees in **ou=engineering**, searching directly within that branch is usually far better than searching all of **ou=people** and filtering in Java.

## 3. RFC 2696: Sequential Paging with an Opaque Cookie

**Simple Paged Results Control** (OID **1.2.840.113556.1.4.319**) lets the client request a number of entries per page and receive a **cookie** for the next call. The cookie is a server-defined **opaque value**; the client must never parse or compute it.

~~~mermaid
sequenceDiagram
    participant C as Spring LDAP client
    participant L as LDAP server
    C->>L: Search + PagedResults(size=3, cookie=empty)
    L-->>C: [A, B, C] + cookie_1
    C->>L: Same search + PagedResults(size=3, cookie_1)
    L-->>C: [D, E, F] + cookie_2
    C->>L: Same search + PagedResults(size=3, cookie_2)
    L-->>C: [G] + cookie=empty
    Note over C,L: Empty response cookie: no more data
~~~

Each page request involves:

- **page size:** desired number of entries in one response, e.g., 50.
- **outgoing cookie:** empty for the first page; for subsequent pages, the exact latest cookie returned by the server.
- **response cookie:** non-empty while the server has more results to return; empty when finished.
- **size estimate:** server-dependent; may be an estimated total entry count or **0** when unknown; **never use as an exact total by default**.

Throughout the page sequence, keep query parameters such as **base DN, scope, filter, and controls/sort keys** identical; per RFC 2696, only the message ID, cookie, and potentially page size may vary between requests in the same chain. Never pass a cookie from an **ou=people** query to an **ou=groups** query, and never reuse a cookie from a finished sequence.

### A Cookie Is Not a Page Number

You cannot do this:

~~~text
cookie = pageNumber * pageSize        // WRONG
cookie = base64("offset=100")          // WRONG
~~~

A cookie may embed internal server state. Replaying an old cookie, sending a cookie after a sequence has ended, or carrying a cookie across to a different query yields **undefined behavior**. To reach "page 5", the client normally must **step sequentially through pages 1–4** or use another position-based feature supported by the server—it cannot derive page 5's cookie on its own.

### Same LDAP Connection

Many LDAP servers and providers bind the cookie to **the same connection** and search state. In Spring LDAP, each **LdapTemplate** call normally borrows and closes a context upon completion; therefore, a paged request sequence must hold the same context/connection via an appropriate mechanism such as **SingleContextSource**. Spring LDAP's own documentation highlights this requirement right in its paged results example.

**Do not confuse an LDAP connection with an HTTP session:** an LDAP cookie sent to a browser today and posted back to a different backend instance in the next HTTP request may be **invalid**, even if the cookie bytes are intact. Load balancers, connection pools, failovers, and restarts make this even more apparent. If "next page" across multiple HTTP requests is required, the application must explicitly manage server-side cursor/session state (with timeouts, resource caps, and access checks), or use a different pagination strategy that can reproduce results. Avoid treating LDAP cookies as arbitrary HTTP cursors.

## 4. Spring LDAP 4.1+ Example: Reading Pages Sequentially

In Spring LDAP **4.1+**, the recommended API is **PagedResultsControlExchangeDirContextProcessor**. The example below uses Java 17+, a **ContextSource** bean configured with base DN **dc=example,dc=org**, and a bind user authorized to read **ou=people**. Results are collected into a list purely to demonstrate **bounded sequential batch traversal**; UIs should design an appropriate page-delivery protocol rather than keeping all entries in RAM.

~~~java
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.support.SingleContextSource;
import org.springframework.stereotype.Service;

@Service
public class PersonSubtreePager {
    private static final int MAX_PAGE_SIZE = 200;
    private static final int MAX_ENTRIES = 1000;
    private static final int MAX_REQUESTS = 20;

    private final ContextSource contextSource;

    public PersonSubtreePager(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public record Person(String uid, String cn) { }

    public List<Person> loadBoundedSubtree(int pageSize) {
        if (pageSize < 1 || pageSize > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException("Invalid pageSize");
        }

        SearchControls search = new SearchControls();
        search.setSearchScope(SearchControls.SUBTREE_SCOPE);
        search.setReturningAttributes(new String[] { "uid", "cn" });
        search.setTimeLimit(5000); // ms per LDAP search.

        var pager = new PagedResultsControlExchangeDirContextProcessor(
                pageSize);

        // Searches inside the callback share the same LDAP context.
        return SingleContextSource.doWithSingleContext(
                contextSource, (LdapOperations ldap) -> {
                    List<Person> all = new ArrayList<>();
                    int requestCount = 0;

                    do {
                        if (++requestCount > MAX_REQUESTS) {
                            throw new IllegalStateException(
                                    "Exceeded maximum page request limit");
                        }

                        List<Person> page = ldap.search(
                                "ou=people", // DN relative to base
                                "(&(objectClass=inetOrgPerson)(uid=*))",
                                search,
                                (AttributesMapper<Person>) attrs ->
                                        new Person(
                                                value(attrs, "uid"),
                                                value(attrs, "cn")),
                                pager);

                        // Receiving search data alone does not prove the server paged results.
                        if (pager.getExchange().getResponse() == null) {
                            throw new IllegalStateException(
                                    "LDAP did not return a Paged Results Response");
                        }
                        all.addAll(page);

                        if (all.size() > MAX_ENTRIES) {
                            throw new IllegalStateException(
                                    "Result set exceeded application budget");
                        }
                    } while (pager.hasMore());

                    return all;
                });
    }

    private static String value(Attributes attributes, String name)
            throws NamingException {
        Attribute attr = attributes.get(name);
        return attr == null ? null : String.valueOf(attr.get());
    }
}
~~~

Key takeaways from the example:

1. **SUBTREE_SCOPE** searches child OUs under **ou=people** as well; the filter matches only **inetOrgPerson** entries with a **uid**.
2. **PagedResultsControlExchangeDirContextProcessor** manages request/response cookies across consecutive pages. **hasMore()** decides whether another page exists; never infer it from **page.size() == pageSize**.
3. **SingleContextSource.doWithSingleContext(...)** holds the context/connection across the loop, preventing cookie rejection due to mid-run connection switches.
4. Checking the **response control** guards against mistaking an unpaged search response from a non-supporting server for proper pagination.
5. **Limits on page size, page count, and entry count** ensure the example cannot accidentally read unboundedly. These are application-side limits; also add an overall deadline and server-side paging state cleanup according to RFC and provider capabilities.
6. **setTimeLimit(5000)** is JNDI's per-search limit, not an overall deadline for the full sequence. Likewise, **setReturningAttributes(...)** restricts returned attributes, not the number of matching entries the LDAP server evaluates.

**Version note:** If the project uses **Spring LDAP 3.x**, the corresponding API is **PagedResultsDirContextProcessor(pageSize)**; that class was **deprecated** in Spring LDAP 4.1 in favor of **PagedResultsControlExchangeDirContextProcessor**. Do not mix class names across versions without checking your dependencies. Regardless of which processor is used, the single-connection requirement still applies.

## 5. Sorting Must Apply to the Full Sequence, Not Page by Page

RFC 2696 specifies **pagination**, not business **sort order**. If the UI asks for "employees by name", you must also send the **Server-side Sort Control** (RFC 2891) when supported by the server. Sorting **each page array in Java** yields the wrong global order:

~~~text
True alphabetical dataset: [An, Binh, Chi, Dung, Hoa, Lan]

Server returns:
  Page 1: [Lan, An, Dung]
  Page 2: [Chi, Hoa, Binh]

Client sorts each page independently:
  Page 1: [An, Dung, Lan]
  Page 2: [Binh, Chi, Hoa]

Concatenated: [An, Dung, Lan, Binh, Chi, Hoa]  // Not globally sorted
~~~

Solution: request **server-side sorting across the entire result set** prior to paging, keeping **the same sort key list** across every request in the chain. Include a stable secondary tie-breaker when names collide—such as **cn** followed by **uid** (when **uid** is unique within your managed scope). When sorting on an attribute lacking an appropriate ordering rule, the server may reject the request; inspect the **Sort Response Control** rather than assuming returned data is sorted.

Adding two controls to the same request must follow the Spring LDAP API you are using; never assume passing two independent **DirContextProcessor** instances sequentially or custom wrappers to **search(...)** will automatically merge controls. Use the control-composition mechanism supported by the library and server, and verify both the **paged response** and **sort response**. In 4.1+, **ControlExchange** and **DirContextProcessor** abstractions exist; verify their exact composition behavior against your specific dependency and LDAP server.

**Even when sorted**, LDAP paging **does not guarantee an immutable snapshot** if the directory is changing. A newly added entry or an updated sort attribute between page reads can cause duplicates, skipped entries, or shifted relative ordering. RFC 2696 explicitly permits these anomalies when the result set changes mid-sequence.

## 6. API Design: Next-Page Makes More Sense Than page=37

For an HTTP API backed by LDAP, three UI/API patterns have very different implications:

| UI/API Requirement | Viable Approach | Trade-Offs |
| --- | --- | --- |
| **"Next page"** list navigation | Paged Results cookie inside a **managed search sequence**; expose an application-controlled next token only if the backend safely preserves/resumes the required connection. | Must manage lifecycle, permissions, TTL, and server load. |
| **Full subtree sync/batch** | Iterate sequentially with cookies on a stable context; process each page and release resources on completion. | Total page count can be large; needs checkpoints, timeouts, and retry strategy. |
| **"Jump to page 37"** directly | Only feasible when the server offers a **positional access feature** such as Virtual List View (VLV) in some directories, or via a dedicated application index/snapshot. | VLV is not universally supported; custom indexes add sync and storage overhead. |

### Do Not Expose Raw LDAP Cookies to the Frontend

If the API must return a token, define an **application continuation token** that wraps or references authorized state. At minimum, bind the state to **user/tenant**, a hash or version of **filter**, **base DN**, **scope**, **sort**, expiration, and session/connection affinity if required by the server. Tokens must be tamper-protected and access-checked; never treat base64 encoding as security.

Merely forwarding raw LDAP cookies across HTTP requests **does not guarantee** the next call can resume, because the LDAP connection may have returned to a pool or routed to a different server. If cross-HTTP-request state cannot be safely preserved, keep paging inside a single server-side execution, restart a bounded query when needed, or serve from a materialized result store.

### Can SQL-Style Keyset Pagination Work?

Sometimes you can design **seek/keyset** pagination over a sorted attribute—for example, filtering for **uid** values greater than the last seen value under an appropriate ordering rule. However, this is **not** a universal LDAP capability:

- Standard LDAP filters support **>=** and **<=** on attributes with an ordering matching rule; there is no pure SQL-style **>** operator in all cases.
- When multiple entries share the same key, you need composite key conditions and tie-breaking filters, which can be difficult to express accurately under the server's matching rules.
- Concurrent identity or sort-attribute mutations during traversal still cause duplicates or skips.

Use seek pagination only when schema, matching rules, server capabilities, and business logic allow proving correctness. Never simulate **OFFSET** with arbitrary string-slicing filters.

## 7. Common Errors and How to Handle Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **Page 2 duplicates page 1** | Failing to forward the new cookie, sending an empty cookie every time. | Pass the latest cookie forward; preserve processor state within the same sequence. |
| **Invalid cookie / unwillingToPerform** | Cookie expired, server state discarded, wrong connection, or query parameters changed. | Stop the sequence; start a fresh query per API contract without reusing the stale cookie. |
| **Only a few dozen entries despite large subtree** | Confusing **count limit** with paging; wrong filter/scope; server size/time/admin limit hit. | Check search scope, filter, response control, and server limits. |
| **Later pages are out of order** | Client-side sorting per page, sort control ignored, or server lacks ordering rule. | Send Sort Control with paging and inspect Sort Response Control. |
| **Missing or duplicated entries during sync** | Directory mutated between page fetches. | Reconcile by immutable ID, use snapshots/change tracking, or perform follow-up sweeps depending on server. |
| **Timeouts after several pages** | Subtree/filter too broad, missing server index, or missing overall application deadline. | Narrow base/scope/filter, bound batches, measure latency, and optimize directory indexes. |
| **Cookie works in dev but fails after deploy** | Multiple LDAP endpoints/pools; HTTP requests hit different connections. | Maintain connection affinity for the sequence or manage server-side sessions; never assume cookies are stateless. |
| **Server ignores Paged Control** | Control unsupported or client omitted criticality / skipped response checks. | Inspect **supportedControl** in Root DSE and fail closed when the API requires paging. |

Some LDAP servers support early termination of a paged sequence via a special request with **page size = 0** and the **latest cookie** (per RFC 2696). If a client simply stops requesting pages, server-side resources may linger until timeout. Define an explicit cancellation policy aligned with your provider and library API; never send an arbitrary cookie after closing the session.

## 8. Security and Performance When Searching Large Subtrees

Pagination must never be used to bypass **server size limits** or **ACLs**. The bind account configured in **ContextSource** must authenticate properly, hold least privilege, and use **LDAPS/StartTLS** appropriate for the environment. If a user is only authorized to view one branch, the API must not accept an arbitrary base DN and expose the full directory tree.

Recommended practices:

1. **Cap page size**, e.g., 50–200 depending on server characteristics and attribute weight, with a hard ceiling.
2. **Tighten filters and scope**: use subtree only when multi-level traversal is genuinely needed; avoid searching the whole domain to fetch a small group.
3. **Minimize returned attributes** via **setReturningAttributes(...)**; avoid fetching passwords, tokens, redundant objectClass values, or sensitive data.
4. **Enforce budgets**: max pages per job, overall deadline, per-search time limit, concurrency caps, and backoff retries.
5. **Monitor metrics**: per-page latency, total entries processed, page count, cookie failure rate, sort failures, size/admin limit errors, and active held connections.
6. **Verify server capabilities**: Paged Results, Sort Control, VLV (if planned), matching rules, indexes, and session policies. Never assume every LDAP server behaves identically.

## 9. Essential Test Scenarios

| Scenario | Expected Outcome |
| --- | --- |
| **SUBTREE_SCOPE** search under **ou=people** with multiple child OUs | Results include matching entries in nested OUs, not limited to direct children. |
| 7 entries, page size 3 | Three calls return **3, 3, 1**; final response cookie is empty; no manual offset math. |
| First call uses empty cookie, next calls use latest cookie | Traverses full dataset when directory is stable and server supports paging. |
| Fabricating a cookie by encoding **pageNumber** | Rejected by design; cookies come solely from the LDAP server. |
| Attempting next page on a different connection | Accurately characterizes server/provider behavior; code never silently assumes cross-connection reuse works. |
| Server does not support Paged Results | API detects missing paging response; never reports successful pagination. |
| Search with sort keys and paging | Same sort keys on every page; verify sort response and global order. |
| Entries added/modified between pages | Tests cover duplicate/skip behavior and desired reconciliation or consistency strategy. |
| Overly broad filter hitting admin limit | Fails safely; never returns partial results as the full dataset. |
| Page budget / timeout exhausted | Job stops with clear status; connection is released; paging cleanup policy applied. |
| Multiple concurrent users | No cross-contamination of cookies, sessions, or access permissions across requests. |

To prove cookie, sort, and connection-affinity behavior, you need **integration tests against a real LDAP server or compatible test container**. Unit tests can only verify mappers, loop termination logic, and parameter passing; they cannot prove RFC controls are supported by the server.

## Key Takeaways

**LDAP subtree searches have no SQL-style OFFSET operator**. With Spring LDAP, use **Simple Paged Results Control** and an **opaque cookie** to iterate **sequentially**, keep the same connection when required by the provider/server, keep search parameters identical, and inspect response controls. If the UI needs deterministic order, pair it with **server-side sorting** across the full result set; if random-access page jumping is needed, verify VLV support or use a separate result store. Paged results are not automatically an immutable snapshot when the directory changes.

## References

- [RFC 2696 – LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696).
- [RFC 2891 – LDAP Control Extension for Server Side Sorting of Search Results](https://www.rfc-editor.org/rfc/rfc2891).
- [Spring LDAP – Processing the DirContext and Paged Results](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html).
- [Spring LDAP – PagedResultsControlExchangeDirContextProcessor API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html).
