# Reading End-of-Paging State and Cleaning Up Cookies in Spring LDAP

An LDAP query can return thousands of entries, so applications commonly use **Simple Paged Results** to read page by page. However, reading one page **does not mean** the query has finished. To know whether another page remains, the client must read the **response control** of the page that just completed, inspect the server-returned cookie, and decide whether to continue or stop. When a user stops early, the client should also clean up server-side paging state rather than merely clearing a `cookie` variable in Java.

This lesson belongs to the **Pagination and Sorting** chapter of **SPRING_LDAP**. It focuses on two goals: **accurately reading the end-of-sequence signal** and **releasing state/cookies on completion, cancellation, or error**. Examples combine RFC 2696 protocol principles, JNDI `LdapContext`, and Spring LDAP with `ContextSource`, `LdapTemplate`, and `DirContextProcessor`. These rules still apply when migrating to `LdapClient`, ODM, or adding server-side sorting.

## 1. Why Must You Read State After Every Page?

Suppose the server holds 235 accounts under `ou=people,dc=example,dc=org`, and the application requests up to 100 entries per page:

~~~text
Request 1 (page size = 100, empty cookie)
    -> 100 entries + cookie A (more pages remain)

Request 2 (page size = 100, cookie A)
    -> 100 entries + cookie B (more pages remain)

Request 3 (page size = 100, cookie B)
    -> 35 entries + empty cookie (end reached)
~~~

This is an **illustrative example**. In reality, the number of entries per page may differ from the requested size, the server may impose its own limits, and data may change between calls. Therefore:

- Never use `page.size() < pageSize` to conclude it is the last page.
- Never use `page.size() == 0` to conclude with certainty that results are exhausted.
- Never use the estimated total count to decide completion.
- **Only treat a paging sequence as normally finished when a complete response arrives with an empty cookie** (assuming the server genuinely supports the control and no error occurred).

The termination signal lives in the **response control**, not in the Java list's element count.

## 2. RFC 2696 Request Control and Response Control

LDAP Simple Paged Results uses control OID:

~~~text
1.2.840.113556.1.4.319
~~~

The control is attached to each `SearchRequest`. Its logical fields are:

| Field | Meaning | Usage |
|---|---|---|
| Request `size` | Desired page size | E.g., 100; value `0` means **abandon sequence** when paired with a valid cookie |
| Request `cookie` | Server-issued continuation state | Empty cookie on first page; latest cookie on subsequent pages |
| Response `size` | **Estimated** total result count, if supplied by server | May be `0` when server does not know/report; not a reliable exact count |
| Response `cookie` | Signals remaining data and provides continuation token | **Non-empty** cookie: more pages available; **empty** cookie: sequence complete |

A cookie may be a byte array; the client must treat it as an **opaque token**—never parse its structure, modify it, or compute offsets from cookie bytes.

At the protocol level, the flow looks like this:

~~~mermaid
sequenceDiagram
    participant C as LDAP client
    participant S as LDAP server
    C->>S: Search + PagedResults(size=100, cookie=empty)
    S-->>C: Entries 1..100 + Done(cookie=A)
    C->>S: Search + PagedResults(size=100, cookie=A)
    S-->>C: Entries 101..200 + Done(cookie=B)
    C->>S: Search + PagedResults(size=100, cookie=B)
    S-->>C: Entries 201..235 + Done(cookie=empty)
    Note over C,S: Do not send further requests for a completed sequence
~~~

**The final response of each page** is where the new cookie becomes readable. A JNDI client should drain the page's results to completion before reading `LdapContext.getResponseControls()`, rather than inspecting response controls too early while `NamingEnumeration` is still open.

## 3. Three States You Must Distinguish

An application should explicitly model three outcomes:

| State | Signal | Correct Action |
|---|---|---|
| **More pages** | Search succeeds; response control contains non-empty cookie | Pass the exact latest cookie for the next page on the same session/connection as required by the server |
| **Normal completion** | Search succeeds; response control contains empty cookie | Stop the loop, discard local token, close resources |
| **Failed or unknown** | Search throws, required response control is missing, timeout, or connection failure | Do not assume exhausted; classify error, verify state, and clean up |

Subtle point: if an API returns a **non-null** cookie wrapper object whose inner bytes are **empty/null**, it can still represent **the final page**. For example, the legacy Spring LDAP API returns a `PagedResultsCookie` wrapper from `getCookie()`, and the documentation notes the wrapper may exist even when the underlying cookie value is null. Prefer **`processor.hasMore()`** when provided by the API instead of merely comparing a cookie object against `null`.

With JNDI, check the cookie bytes directly:

~~~java
byte[] cookie = response.getCookie();
boolean hasMore = cookie != null && cookie.length > 0;
~~~

This check is meaningful **after** receiving a valid `PagedResultsResponseControl` and completing the search without error.

## 4. Cookie Lifecycle: First Page, Continue, Complete, Early Stop

~~~mermaid
flowchart TD
    A["Start: empty cookie"] --> B["Search one page"]
    B --> C{"Search completed with response control?"}
    C -->|No| X["Error / unknown; do not assume complete"]
    C -->|Yes| D{"Response cookie empty?"}
    D -->|Yes| E["Normal completion"]
    D -->|No| F{"Need to continue?"}
    F -->|Yes| G["Send next page with latest cookie"]
    G --> B
    F -->|No| H["Send abandon size=0 with last cookie"]
    H --> I["Clean up resources, never reuse cookie"]
    E --> I
    X --> J["Clean up context; handle failure state"]
~~~

Each received cookie **is valid only within the search sequence created by the server**. RFC 2696 notes that an old cookie must not be reused instead of the latest cookie, and cookies are no longer valid after a sequence has ended.

Preconditions for continuing to the next page:

1. Keep **the same search parameters**: base DN, filter, scope, and related controls; never change sorting mid-run.
2. Use **the cookie from the response of the page that just completed**, not the cookie sent to request that page.
3. Keep **the same physical LDAP connection** when required by the server/processor. Spring LDAP documentation emphasizes this for Simple Paged Results.
4. Never let two concurrent requests share the same cookie like two independent cursors.
5. Continue only if the prior page read finished successfully and the cookie signal indicates more data remains.

### A Cookie Is Neither an Offset Nor Business Data

Never log cookie contents or decode them into sequence numbers. Never share cookies across users, across two searches with different filters, or attach one session's cookie to a new session. For HTTP APIs returning a "next page token", design explicit session bounds, TTLs, and access checks; forwarding raw LDAP cookies directly to external clients does not guarantee resumption on another connection.

## 5. Reading End State with JNDI

The JDK provides two relevant classes:

- `javax.naming.ldap.PagedResultsControl` to attach page size and cookie to a request.
- `javax.naming.ldap.PagedResultsResponseControl` to read the cookie and estimated size from a response.

When using JNDI directly, work with `LdapContext`, not just `DirContext`, because `setRequestControls(...)` and `getResponseControls()` belong to `LdapContext`.

Example method reading all pages within **the same context** supplied by a connection-management layer:

~~~java
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import javax.naming.ldap.Control;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.PagedResultsControl;
import javax.naming.ldap.PagedResultsResponseControl;

public final class JndiPagedReader {
    private static final int PAGE_SIZE = 100;

    public List<String> readAllUids(LdapContext ctx)
            throws NamingException, IOException {

        SearchControls options = new SearchControls();
        options.setSearchScope(SearchControls.SUBTREE_SCOPE);
        options.setReturningAttributes(new String[] {"uid"});

        byte[] cookie = null;
        List<String> uids = new ArrayList<>();

        do {
            PagedResultsControl request =
                    cookie == null
                    ? new PagedResultsControl(PAGE_SIZE, Control.CRITICAL)
                    : new PagedResultsControl(
                            PAGE_SIZE, cookie, Control.CRITICAL);

            ctx.setRequestControls(new Control[] {request});

            NamingEnumeration<SearchResult> rows = null;
            try {
                rows = ctx.search(
                        "ou=people",
                        "(objectClass=inetOrgPerson)",
                        options);

                while (rows.hasMore()) {
                    SearchResult entry = rows.next();
                    var uid = entry.getAttributes().get("uid");
                    if (uid != null) {
                        uids.add((String) uid.get());
                    }
                }
            } finally {
                if (rows != null) {
                    rows.close();
                }
            }

            // Read response control only after the page has been fully drained.
            PagedResultsResponseControl response = null;
            Control[] controls = ctx.getResponseControls();

            if (controls != null) {
                for (Control control : controls) {
                    if (control instanceof PagedResultsResponseControl) {
                        response = (PagedResultsResponseControl) control;
                        break;
                    }
                }
            }
            if (response == null) {
                throw new NamingException(
                        "LDAP server did not return paged results response");
            }

            // Use only the latest cookie bytes from the response.
            cookie = response.getCookie();
        } while (cookie != null && cookie.length > 0);

        return uids;
    }
}
~~~

**Example scope:** the caller must supply an `LdapContext` already bound with an authorized search identity, configured with proper TLS, and closed upon completion. With @@ContextSource@@ in Spring LDAP, do not blindly cast any `DirContext` to `LdapContext` unless the provider guarantees it.

This snippet demonstrates the **normal completion path**; it intentionally does not swallow limit, network, or mapping errors. If an error occurs after reading several pages, the partially collected list must not be treated as complete data. Early-stop cases should add **abandon** logic as described next.

### Why Must You Drain `NamingEnumeration` to the End?

JNDI can stream results incrementally. A server error, timeout, or referral error may surface during `hasMore()` or `next()`. Before the enumeration finishes, the application may not yet have received `SearchResultDone` and the page's response control.

Therefore, a **successfully processed page** is one whose enumeration was completely drained, whose response control was read, and where no error occurred. Only then should you update the cookie for the next page.

### Cleaning Up Results and Contexts

`NamingEnumeration` must be closed even when the loop throws an exception. Contexts created or borrowed directly by the application must also be closed in `finally` where they are owned. `LdapTemplate` normally manages these resources when using the template API.

**Closing the enumeration and context is not fully equivalent to sending an abandon signal for an open Simple Paged Results sequence on the server.** Distinguish Java/JNDI resource cleanup from server-side cookie lifecycle.

## 6. Stopping Before the Last Page: Cookie Cleanup per RFC 2696

If the application stops deliberately while the last received cookie is still **non-empty** (for example, a user cancels an export, a UI only needs a few pages, or a job hits a page limit), it should **terminate the paging sequence** rather than leaving search state dangling.

RFC 2696 describes abandoning the sequence by sending a new **SearchRequest with a Paged Results Control having `size = 0` and `cookie` set to the last cookie returned by the server**.

~~~text
Client received:
    response.cookie = A   (non-empty)

Client decides to stop without reading the next page:
    SearchRequest:
      same base/filter/search parameters
      pagedResultsControl:
        size   = 0
        cookie = A

Server processes the stop request:
    releases any remaining sequence state if held
Client:
    clears local token, never uses A again
~~~

This is what **"cleaning up the cookie"** means at the protocol level: sending a termination request so the server can reclaim state. Setting `cookie = null` in Java only clears a client-side reference and **sends no abandon signal** to the server.

### JNDI Illustration for Abandoning a Sequence

The snippet below assumes:
- `ctx` is still **the same LdapContext/connection** used for previous pages.
- `lastCookie` is the **non-empty cookie received from the most recently completed response**.
- `options`, base, and filter match the search sequence being abandoned.

~~~java
// Snippet inside a method that already has ctx, lastCookie, and options.
ctx.setRequestControls(new Control[] {
        new PagedResultsControl(
                0, lastCookie, Control.CRITICAL)
});

NamingEnumeration<SearchResult> cancelled = null;
try {
    cancelled = ctx.search(
            "ou=people",
            "(objectClass=inetOrgPerson)",
            options);
    while (cancelled.hasMore()) {
        cancelled.next(); // Drain to complete the protocol exchange.
    }
} finally {
    if (cancelled != null) {
        cancelled.close();
    }
}

// Sequence termination requested; never reuse lastCookie.
lastCookie = null;
~~~

This illustrates how to send **size 0** via JNDI, not complete production error handling. Applications should enforce timeouts, handle errors if the server does not support it, and **never attempt an abandon request without a valid cookie**.

**Do not confuse `size = 0` with requesting a regular 0-entry page.** In this workflow, `size = 0` paired with an active sequence's cookie is the RFC 2696 *abandon paged search sequence* signal.

### What If You Are Already on the Last Page?

If the response already returned an **empty cookie**, the sequence is considered finished. There is no need to send a `size = 0` request to clean up a finished sequence; simply close resources and discard the local cookie.

### What If the Connection Dropped or an Error Occurred Mid-Search?

After a network error, timeout, or lost session, it may be **impossible** to send an abandon request with the old cookie on the same connection. In that case:

1. Close/discard the broken context according to provider/pool policy.
2. Mark the paging sequence as failed; never treat partial results as complete.
3. Never carry the old cookie onto a new connection assuming you can resume.
4. Rely on the LDAP server's timeout/resource limits to reclaim remaining state when explicit abandon is impossible.
5. If a retry is needed, start a **new paging sequence** with an empty cookie and duplicate-safe downstream handling.

RFC 2696 notes that LDAP Abandon can cancel **an in-flight search request**, though doing so may invalidate the cookie. For **a multi-page sequence that already holds a cookie**, sending `size = 0` on a valid sequence is the explicitly documented cleanup mechanism.

## 7. Spring LDAP: Reading State via DirContextProcessor

When using `LdapTemplate`, Spring LDAP provides `DirContextProcessor` to attach request controls and read response controls after each search. Different Spring LDAP versions provide different helper classes.

### Newer API: `PagedResultsControlExchangeDirContextProcessor`

In versions supporting `PagedResultsControlExchangeDirContextProcessor`, you can write:

~~~java
import java.util.ArrayList;
import java.util.List;

import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;

public final class PagedPeopleService {
    private final ContextSource contextSource;

    public PagedPeopleService(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public List<String> readAllNames() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"cn"});

        var paging = new PagedResultsControlExchangeDirContextProcessor(100);

        return SingleContextSource.doWithSingleContext(
                contextSource,
                operations -> {
                    List<String> names = new ArrayList<>();
                    do {
                        List<String> page = operations.search(
                                "ou=people",
                                "(objectClass=inetOrgPerson)",
                                controls,
                                (AttributesMapper<String>) attrs ->
                                        (String) attrs.get("cn").get(),
                                paging);
                        names.addAll(page);
                    } while (paging.hasMore());

                    return names;
                });
    }
}
~~~

**The most important detail:** the loop terminates normally only when **`paging.hasMore()` returns `false` after a completed search**. This method inspects the response control cookie, so you do not infer completion from `page.size()`.

This example **reads through to the end**. If the application intentionally caps page count and exits while `hasMore()` is still true, check how your library version supports RFC 2696 sequence cancellation at the control/connection level; merely returning from the callback does not guarantee the server received an abandon notice.

### Why Use `SingleContextSource`?

`LdapTemplate` can acquire and close/return a context after **every** operation. Meanwhile, Simple Paged Results typically requires **pages in the same sequence to share the same underlying connection**. `SingleContextSource.doWithSingleContext(...)` creates a scope using **the same context** across the entire callback, then releases it properly.

Besides `SingleContextSource`, Spring LDAP can use appropriate transaction/context management to hold the same connection when needed, though you must verify configuration, provider, and actual behavior. **Simply enabling connection pooling does not guarantee successive requests acquire the exact same physical connection.**

### Legacy API: `PagedResultsDirContextProcessor`

Examples on older Spring LDAP versions may use:

~~~java
PagedResultsDirContextProcessor paging =
        new PagedResultsDirContextProcessor(100);

// Execute each page on the same context via LdapTemplate.
// After a page finishes:
boolean more = paging.hasMore();
PagedResultsCookie token = paging.getCookie();
int estimatedTotal = paging.getResultSize();
~~~

In the legacy API, `getCookie()` returns a `PagedResultsCookie` wrapper, yet **the wrapper may be non-null even when the inner cookie is exhausted**. Always use `paging.hasMore()` to decide termination. `getResultSize()` is an **optional** estimate and must not be used to detect the last page.

In newer Spring LDAP APIs, `PagedResultsDirContextProcessor` is marked **deprecated** in favor of `PagedResultsControlExchangeDirContextProcessor`. Choose the example matching **your project's actual dependency version**; do not mix both APIs in the same code.

## 8. Distinguishing Cookie Cleanup from Closing Connections and Clearing Variables

These actions serve distinct purposes:

| Action | Effect | When? |
|---|---|---|
| **Receiving an empty cookie on the last page** | Server signaled the paging sequence is complete | When all pages have been read |
| **Sending size 0 with the last cookie** | Asks the server to abandon an open sequence | When stopping early while a valid connection/cookie exists |
| **Clearing a Java cookie variable** | Drops the token from application memory | After completion/cancellation or once no longer usable |
| **Closing `NamingEnumeration`** | Frees result-iteration resources for a search | After every JNDI page, even on error |
| **Closing/returning `LdapContext`** | Releases the connection or returns it to the pool | When exiting the context-ownership scope |

When using Spring LDAP, `LdapTemplate` handles much of the JNDI cleanup; however, **the application design remains responsible for deciding when to stop, when a read is considered complete, and whether an unfinished sequence should be abandoned**.

A common bug looks like this:

~~~java
List<Person> page = fetchOnePage();
cookie = null; // Clears only the local token.
return page;   // Server may still hold sequence state.
~~~

If you genuinely need only one page, consider **not opening a server-side paging sequence** when a single bounded query suffices; or if one was opened and a cookie remains, terminate the sequence appropriately.

## 9. Combining Pagination with Server-Side Sorting

Simple Paged Results **does not guarantee a stable display order on its own**. When the UI needs sorted data, the server may support a separate sort control (LDAP Server Side Sorting, RFC 2891). When combining sorting with pagination, the client must keep sort criteria identical across pages.

~~~text
Page 1: search ou=people, filter F, sort cn ascending, empty cookie
Page 2: search ou=people, filter F, sort cn ascending, cookie A
Page 3: search ou=people, filter F, sort cn ascending, cookie B
~~~

**Never change `sort=cn` to `sort=uid` while reusing a cookie from the same sequence.** A cookie is opaque state bound to how the server executes one specific search. Changing filter, base DN, scope, sort key, or connection identity mid-sequence can produce wrong results or cause the server to reject continuation.

Remember two independent caveats:

1. **Order instability under concurrent changes:** if entries are created, edited, or moved across OUs during pagination, RFC 2696 does not guarantee zero duplicates or omissions under concurrent writes.
2. **Sequence termination still relies on the cookie:** even when sorted, the last page is identified by an empty response cookie, never by reaching a specific UID.

For high-volume synchronization jobs, track progress with stable business identifiers at the application layer. Server-side sorting does not turn a paged sequence into a transactional snapshot.

## 10. Errors, Timeouts, and Missing Response Controls

Distinguish these outcomes clearly:

| Scenario | Interpretation | Resolution |
|---|---|---|
| Search succeeds, empty cookie | Normal completion | Stop and release resources |
| Search succeeds, non-empty cookie | Server indicates more pages | Keep latest cookie; continue or explicitly abandon |
| Missing paging response control | Server/provider unsupported or ignored control | Do not treat as final page; check config/criticality |
| Server returns `unsupportedCriticalExtension` (12) | Critical control unsupported | Stop and report server capability error |
| `sizeLimitExceeded` (4) | Search capped by entry limit | Treat data as incomplete; do not mark exhausted |
| `timeLimitExceeded` (3) | Search hit time limit | Free resources; handle partial result state |
| `unwillingToPerform` (53) on resume | Server dropped state / cookie expired / policy denies continuation | Abandon/reset sequence; restart if business rules allow |
| Socket/LDAP session lost | Cookie likely unusable on another connection | Close context, drop old sequence, start new sequence on retry |
| Application stops after page N | Cookie still non-empty | While connection is valid, send abandon request with size 0 |

**Never turn an exception into `hasMore=false`.** If a loop fails after 7 pages out of an unknown total, returning those 7 pages as "complete" can cause downstream sync or deletion jobs to make destructive decisions.

When a response omits the paging control, marking the request control **critical** ensures a clear failure if the server lacks support; verify exact behavior against your server and provider documentation.

### Can You Resume After a Process Restart?

Never assume so. Cookies typically depend on server and connection state, and server policies limit lifetime and open paging sequences. If the process crashes or the connection drops, treat the old cookie as untrustworthy and **start a fresh sequence** after evaluating retry safety.

When long-term progress tracking is needed, implement checkpoints using business keys or server-provided sync mechanisms rather than treating raw LDAP paging cookies as permanent resume tokens.

## 11. Monitoring and Testing End-of-Paging State

Monitor pagination without exposing cookies:

- Number of pages completed successfully.
- Per-page entry counts and total processed entries.
- Overall sequence status: `COMPLETE`, `CANCELLED`, or `FAILED`.
- Counts of timeouts, missing response controls, and retries.
- Context hold duration and active/idle connection counts in the pool.
- Sanitized or redacted search base/filter (removing sensitive values).

**Never log raw cookies**; log only the `hasMore` flag or final status. Depending on context, DNs and filters may also contain personal data and must follow privacy policies.

### Suggested Test Scenarios

| Scenario | Input | What to Verify |
|---|---|---|
| Zero entries | Non-matching search | Receives empty final cookie; does not loop endlessly |
| Fewer than page size | E.g., 20 entries, page size 100 | Stops because response cookie is empty |
| Exact multiple of page size | E.g., 100 entries, page size 100 | Does not infer from size; obeys response control |
| Multiple pages | E.g., 235 entries, page size 100 | Follows latest cookie; stops when cookie is empty |
| Empty page with non-empty cookie | Edge case / specific server behavior | Follows protocol state with an infinite-loop guard |
| Early stop | Stop while cookie A is non-empty | Sends size 0 with A if session is still valid |
| Connection drop | After the second page | Never marks complete; never blindly resumes on a new connection |
| Server lacks control support | Critical control | Fails clearly; never silently mis-paginates |
| Data mutates during read | Concurrent add/move/delete | Recognizes potential duplicates/skips; never assumes snapshot |
| Sorting + paging | Stable `cn` sort | Sort control stays unchanged across pages |

Run integration tests against an LDAP server supporting RFC 2696 with realistic ACL, timeout, TLS, and pooling settings. Mocks can verify `hasMore()` branching and cleanup logic, but cannot replace testing connection affinity and server cookie behavior.

## 12. Cookie State Analysis Exercise

Suppose an application uses page size = 50 to query accounts under `ou=people`.

| Call | Entries Received | Response Cookie | Processing Status |
|---|---:|---|---|
| 1 | 50 | `A1` | Success |
| 2 | 35 | `B2` | Success |
| 3 | 0 | Empty cookie | Success |

**Question 1.** Can you stop after call 2 because only 35 entries were returned, which is less than 50?

*No.* Cookie `B2` is non-empty, so the server still indicates another page may be retrieved. A page's entry count does not override the response control state.

**Question 2.** After call 3, must you send `size = 0` to cancel?

*No.* The final page returned an empty cookie, so the sequence has already completed normally. Simply clean up JNDI/connection resources and discard the local token.

**Question 3.** If the user clicks "Cancel" right after call 1, what should the client do?

*Answer:* While the connection is still valid, send a Search request with Paged Results Control `size = 0`, `cookie = A1`, and the same query parameters to terminate the sequence; then close the context. Assigning `cookie = null` in Java alone is not an RFC abandon signal.

**Question 4.** If call 2's response has `resultSize = 85`, can you treat that as the exact total and stop?

*No.* The server may return an **estimate**; the authoritative end signal remains an empty cookie. Here, call 2 returned `B2`, so completion cannot be assumed yet.

**Question 5.** If call 3 throws `TimeLimitExceededException` before a valid response control arrives, what is the status?

*FAILED/UNKNOWN*, not `COMPLETE`. Release resources, do not treat the earlier 85 entries as the complete dataset, and decide whether to retry or start a fresh sequence per business rules.

**Question 6.** If paging ascending by `cn` and the client switches to `uid` before call 2, what can happen?

Cookie `A1` is not designed to continue a query whose sort key changed; the server may reject it or return unexpected data. To change sorting, terminate the current sequence and start a new one with an empty cookie.

## 13. Misconceptions to Avoid

| Misconception | Correct Understanding |
|---|---|
| "A page with fewer records than page size is definitely the last page." | Must inspect the cookie in the response control. |
| "A non-null `PagedResultsCookie` wrapper means more pages exist." | In the legacy API, the wrapper may exist even when cookie content is empty; use `hasMore()`. |
| "A cookie is an offset, so I can compute page 2 myself." | A cookie is a server-managed opaque token. |
| "Clearing the cookie variable cleans up server state." | Stopping early requires sending an abandon request with `size=0` if a valid session/cookie remains. |
| "Closing the context is always equivalent to an RFC 2696 abandon." | Closing client resources does not guarantee an explicit abandon was sent. |
| "Having a pool automatically reuses the same connection." | A pool does not guarantee each page borrows the exact same physical connection. |
| "Stable sorting prevents duplicate or missing entries." | Data changing between pages can still cause duplicates or skips. |
| "A timeout after a few pages means the rest was already read." | That is an error / incomplete read, not a completion signal. |
| "`getResultSize()` is an exact count." | It may be only an estimate or unavailable. |

## References

- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): empty-cookie termination mechanism and `size = 0` abandon command.
- [Spring LDAP Reference — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): paging examples with `SingleContextSource` and `DirContextProcessor`.
- [Spring LDAP API — PagedResultsControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html): handling response controls and `hasMore()` in the newer API.
- [Spring LDAP API — PagedResultsDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsDirContextProcessor.html): legacy API, `getCookie()`, `getResultSize()`, and deprecation status in current docs.
- [Spring LDAP API — SingleContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/SingleContextSource.html): keeping the same connection inside a callback and managing lifecycle.
- [Java JNDI — PagedResultsControl](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/PagedResultsControl.html) and [PagedResultsResponseControl](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/PagedResultsResponseControl.html): JNDI-level request/response controls.
- [RFC 2891 — LDAP Control Extension for Server Side Sorting](https://www.rfc-editor.org/rfc/rfc2891): server-side sorting when combined with pagination.

## Key Takeaways

To detect the **last page**, read the response control after each search completes: **an empty cookie means the sequence has ended; a non-empty cookie means it can continue**. In Spring LDAP, use the appropriate API's `DirContextProcessor.hasMore()` rather than inferring from element counts or merely checking a cookie wrapper for null. When **stopping early**, if the same connection and valid cookie are still intact, send an RFC 2696 request with **page size 0 and the latest cookie** to abandon the sequence before cleaning up resources; once all pages are read, simply close and discard the cookie. Never reuse cookies across different queries, sessions, or connections arbitrarily—especially alongside sorting, timeouts, and concurrent updates.
