# Preserving Cookies Across the Entire Paging Sequence in Spring LDAP

## 1. The Problem: The First Page Works, but Subsequent Pages Repeat or Drop Entries

Suppose an LDAP directory contains 25,000 entries under `ou=people`. An administrative application needs to iterate through them sequentially to build reports, synchronize data, or locate accounts for review. Instead of asking the server to send the entire result set at once, the application uses the LDAP **Simple Paged Results Control** (RFC 2696) with a page size, such as 200 entries.

The first page returns 200 entries and a **cookie**. The client sends that cookie in the next Search request so the server knows where to resume. If the application loses the cookie, creates a new processor on every loop iteration, or switches to a different LDAP connection between pages, results can restart from the beginning, get rejected, or stop prematurely.

**Goal of this lesson:** understand how to preserve the cookie properly from the first page to the last page when using **Spring LDAP**, specifically with `LdapTemplate`, `PagedResultsControlExchangeDirContextProcessor`, and `SingleContextSource`.

This lesson belongs to the **Pagination and Sorting** chapter of the **Spring LDAP** module. Related knowledge includes DNs, schema, filters, search scope, `LdapTemplate`/`LdapClient`, `ContextSource` configuration, TLS, pooling, error handling, and safe directory testing. In this chapter, **the cookie is used to advance within a single search sequence**, not as a page number or sort key.

**After this lesson, you will be able to:**

1. Explain what an LDAP Simple Paged Results cookie is and why you must never fabricate or modify it.
2. Build a paging loop where the first page has no cookie, subsequent pages use the response cookie, and the loop terminates properly.
3. Keep **the same LDAP connection** across the entire request sequence using the cookie.
4. Choose the right Spring LDAP API for your version: `PagedResultsControlExchangeDirContextProcessor` or the legacy API.
5. Distinguish paging from `countLimit`, sorting, and splitting a Java list into pages.
6. Handle timeouts, dropped connections, expired cookies, and incomplete result scenarios.
7. Design tests for multi-page paging, empty pages, ACL/TLS, and concurrently modified results.

## 2. A Cookie Is a Continuation Token Issued by the LDAP Server

LDAP Simple Paged Results is defined by **RFC 2696**. The client sends a request control containing:

- **size:** the desired number of entries in the page.
- **cookie:** the byte sequence returned by the server from the previous Search, or an empty cookie at the start.

The server sends a response control containing:

- **size:** an estimate of the total entry count if provided by the server; not a reliable `COUNT(*)`.
- **cookie:** byte data to request the next page; an empty cookie indicates the paging sequence has reached the end.

Conceptual example:

~~~text
Client                                  LDAP server

Request 1:
  base = ou=people,dc=example,dc=org
  filter = (objectClass=inetOrgPerson)
  pageSize = 200
  cookie = EMPTY         --------------------->
                        <---------------------  200 entries
                                               cookie = C1

Request 2:
  SAME base/filter/scope/attributes
  pageSize = 200
  cookie = C1            --------------------->
                        <---------------------  200 entries
                                               cookie = C2

Request 3:
  SAME query settings
  pageSize = 200
  cookie = C2            --------------------->
                        <---------------------  35 entries
                                               cookie = EMPTY

No cookie remaining to continue -> end.
~~~

**C1 and C2 are symbolic names**, not actual cookie values. The client must send back the **exact cookie data returned by the server**, without converting it into an offset number or a fabricated string.

### 2.1. A Cookie Is an Opaque Token

A cookie may be an unprintable byte sequence. It **has no public format for applications to parse**, and there is no general rule that the first byte indicates entry order or position in the LDAP tree.

**Do not do this:**

~~~java
// Invalid: assuming the cookie is a page number.
byte[] cookie = Integer.toString(pageNumber).getBytes();

// Also wrong: modifying the server-returned cookie with arbitrary data.
cookie[0] = 42;
~~~

In a Spring LDAP application, let **the paged results processor manage the cookie**. If using raw JNDI, forward the `byte[]` verbatim from the response control into the corresponding request control without parsing or logging it.

### 2.2. A Cookie Is Not an Access Token for Arbitrary Queries

A cookie is bound to **a single Search request sequence** on the server. It is not:

- Page numbers 1, 2, 3 for random-access jumping between pages.
- A sort key or custom cursor built from `uid`.
- A token granting access to entries outside ACLs.
- A durable checkpoint you can arbitrarily store and reuse the next day.
- A value you can transfer to another server, connection, or bind identity and expect to remain valid.

Although called a cookie, this data serves the LDAP protocol and is not like a browser HTTP cookie.

### 2.3. Termination Signal: Empty Response Cookie

The loop is complete only when the **no more pages** signal is received from the appropriate response control. In Spring LDAP, the processor exposes `hasMore()` so the application does not have to inspect cookie length manually.

**Do not use** conditions such as "the page has fewer entries than pageSize" or "200 entries have been collected" to conclude completion. Page sizes may differ from what was requested due to server policies/limits, and result length does not replace the cookie signal.

## 3. Five Invariants to Preserve Across the Entire Paging Sequence

For page two to genuinely continue page one, preserve the following:

| Invariant | Meaning | Consequence if Changed Arbitrarily |
| --- | --- | --- |
| **Same LDAP connection** | The cookie sequence uses the same underlying LDAP connection/context | Cookie may be rejected or lose state |
| **Same base DN** | Do not change the search base between pages | No longer the same result stream |
| **Same search scope** | Keep OBJECT/ONELEVEL/SUBTREE as initially set | Candidate set changes |
| **Same filter, projection, and related controls** | Do not alter entry selection logic or requested attributes | Subsequent pages may be discontinuous or invalid |
| **Cookie from the immediately preceding response** | The next page uses the exact cookie issued by the server in the current sequence | May repeat, skip, or fail |

**Page size** should be kept steady throughout the paging sequence for easier verification, monitoring, and avoiding differences in server support. While the RFC may allow the client to alter the size parameter in certain cases, a reliable application should choose a fixed, positive page size within infrastructure limits.

In addition, keep the same **LDAP endpoint, bind identity, and access-control context**. If the connection is replaced with another context after a reconnect, do not assume the old cookie is still usable.

### 3.1. Example Search Configuration to Keep Unchanged

~~~java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {
        "uid", "cn", "mail"
});
controls.setReturningObjFlag(false);
~~~

With `ContextSource.base = dc=example,dc=org`, searching from `"ou=people"` means searching from the full DN `ou=people,dc=example,dc=org`.

A paged Search with:

~~~text
base: ou=people
filter: (objectClass=inetOrgPerson)
scope: SUBTREE
attributes: uid, cn, mail
~~~

must be continued with those **same** parameters—never changed mid-way to `(uid=*)` or switched to `ONELEVEL`.

### 3.2. Do Not Create a New Processor on Every Page

**Wrong approach:**

~~~java
do {
    // Re-creating inside the loop => loses the previous cookie state.
    var processor =
            new PagedResultsControlExchangeDirContextProcessor(200);
    operations.search(base, filter, controls, mapper, processor);
} while (/* no stable pager state */);
~~~

**Recommended:** create **one processor per paging sequence**, keep it across the loop, and check `processor.hasMore()` after each request completes.

Do not share that processor as a singleton across multiple HTTP requests, multiple users, or concurrent jobs.

## 4. Why the Same Connection Matters More Than Just Keeping Cookie Bytes

This is the easiest mistake to make in Spring LDAP. `LdapTemplate` normally acquires a `DirContext` from `ContextSource` and **closes/returns the context after each LDAP call**. Meanwhile, Simple Paged Results on many servers requires **the same LDAP connection** for the entire page sequence.

~~~text
Using a standalone LdapTemplate for each page:

search(page 1) -> LDAP connection A -> cookie C1 -> close A
search(page 2) -> LDAP connection B -> cookie C1 -> may fail
                                            ^
                                Connection has changed!
~~~

Even though the code sends C1 back, the server may only recognize cookie C1 within the context of connection A. Once A is closed, opening B with the same host, same DN, and same password **does not make B become A**.

According to the Spring LDAP documentation, common solutions are:

- **`SingleContextSource.doWithSingleContext(...)`:** holds one underlying context across a callback executing the Search sequence.
- **`ContextSourceTransactionManager` combined with `TransactionAwareContextSourceProxy`:** used when the project is already designed around proper transaction-aware context management.

**Do not** wrap a multi-page Search sequence in a SQL transaction merely to hold an LDAP connection. `SingleContextSource` is well-suited for demonstration because the context lifetime is explicit and the framework cleans it up once the callback finishes.

### 4.1. Pooling Does Not Guarantee Continuity

A connection pool may hand out a different connection on the next call. In that case:

~~~text
pool.borrow() -> connection #3 (page 1)
pool.return(#3)

pool.borrow() -> connection #7 (page 2)
~~~

Both connections are healthy, yet they are **not the same connection**. Simply enabling pooling does not fix cookie errors. You must **pin** the same underlying context for the duration of the paging sequence using a mechanism supported by Spring LDAP.

Do not hold a pinned connection for an unbounded background task: doing so ties up pool resources, increases timeouts, and degrades throughput for other requests. Bound the page count, processing time, and job scope.


## 5. Spring LDAP APIs by Version

Recent Spring LDAP documentation uses this processor:

~~~java
import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
~~~

`PagedResultsControlExchangeDirContextProcessor` is available starting in **Spring LDAP 4.1**. The processor builds the paged request control, extracts the response cookie after Search, and provides `hasMore()`.

~~~java
int pageSize = 200;
PagedResultsControlExchangeDirContextProcessor processor =
        new PagedResultsControlExchangeDirContextProcessor(pageSize);
~~~

**If the project uses Spring LDAP 4.0 or 3.x**, the `PagedResultsDirContextProcessor` API is the corresponding option:

~~~java
import org.springframework.ldap.control.PagedResultsDirContextProcessor;

PagedResultsDirContextProcessor processor =
        new PagedResultsDirContextProcessor(200);
~~~

The older class provides `hasMore()` and `getCookie()`, though it is marked **deprecated** in current API documentation. Do not rename classes blindly based on newer-version guides and assume the code compiles everywhere: verify your application's **actual dependency version**.

### 5.1. How Does the Processor Manage the Cookie?

Before a Search, the processor sets `PagedResultsControl` on the `LdapContext`. After the Search, it reads `PagedResultsResponseControl`, updates the continuation cookie, and exposes `hasMore()` so the caller knows whether another page is needed.

Thus, the application does not need to build `byte[]` cookies manually, guess completion from entry counts, or parse token structures.

**However, the processor does not hold the connection on its own.** You must combine it with `SingleContextSource` or an appropriately designed transaction-aware context mechanism.

### 5.2. Why Use LdapContextSource?

LDAPv3 request/response controls require the `LdapContext` API. In Spring LDAP, `LdapContextSource` is appropriate for creating contexts that support controls. A plain `DirContext` lacks the full JNDI APIs needed for handling controls.

When integrating with connection pools, proxies, or custom context managers, verify that the underlying object passed to the processor actually supports LDAP controls.

## 6. Complete Example: Traversing All Pages on the Same Connection

This example uses **Spring LDAP 4.1+**, `SingleContextSource`, `LdapOperations`, and `PagedResultsControlExchangeDirContextProcessor`. It processes each UID **entry by entry** via a callback instead of holding a `List` of the entire directory.

### 6.1. ContextSource Configuration

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfig {

    @Bean
    public LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String userDn,
            @Value("${app.ldap.bind-password}") String password) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(userDn);
        source.setPassword(password);
        return source;
    }

    @Bean
    public LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
~~~

~~~yaml
# application.yml — test LDAP directory
app:
  ldap:
    url: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: dc=example,dc=org
    bind-dn: ${LDAP_BIND_DN}
    bind-password: ${LDAP_BIND_PASSWORD}
~~~

`app.ldap.*` are illustrative application-defined properties. Spring Boot also provides `spring.ldap.*` when using auto-configuration. Avoid declaring manual beans alongside auto-configuration without knowing which bean your repository actually uses.

**Security:** verify LDAPS certificates and hostnames, or enable proper StartTLS **before** sending simple-bind credentials. Plain `ldap://` does not enable TLS automatically. The bind identity only needs read permissions on the relevant OU—never use administrator credentials.

### 6.2. Paged Repository with Safety Limits

~~~java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;

import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.NameClassPairCallbackHandler;
import org.springframework.ldap.core.support.SingleContextSource;
import org.springframework.stereotype.Repository;

@Repository
public class PagedPersonDirectory {

    private static final int PAGE_SIZE = 200;
    private static final int MAX_PAGES = 1000;

    private final ContextSource contextSource;

    public PagedPersonDirectory(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public int visitAllUids(Consumer<String> consumer) {
        Objects.requireNonNull(consumer, "consumer");

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});
        controls.setReturningObjFlag(false);

        // Each paging sequence needs its own processor; never use a singleton.
        PagedResultsControlExchangeDirContextProcessor pager =
                new PagedResultsControlExchangeDirContextProcessor(PAGE_SIZE);

        AtomicInteger count = new AtomicInteger();

        return SingleContextSource.doWithSingleContext(
                contextSource,
                operations -> {
                    int pages = 0;

                    do {
                        if (++pages > MAX_PAGES) {
                            throw new IllegalStateException(
                                    "Exceeded paged LDAP search budget");
                        }

                        NameClassPairCallbackHandler handler = pair -> {
                            if (!(pair instanceof SearchResult)) {
                                throw new NamingException(
                                        "Expected LDAP SearchResult");
                            }

                            Attributes attrs =
                                    ((SearchResult) pair).getAttributes();
                            Attribute uid = attrs.get("uid");

                            if (uid == null || uid.size() != 1) {
                                throw new NamingException(
                                        "Expected one readable uid");
                            }

                            Object value = uid.get();
                            if (!(value instanceof String)) {
                                throw new NamingException(
                                        "Unexpected uid representation");
                            }

                            consumer.accept((String) value);
                            count.incrementAndGet();
                        };

                        operations.search(
                                "ou=people",
                                "(objectClass=inetOrgPerson)",
                                controls,
                                handler,
                                pager
                        );

                    } while (pager.hasMore());

                    return count.get();
                },
                true, false, false
        );
    }
}
~~~

In this example, the `SingleContextSource.doWithSingleContext` overload signature is:

~~~java
doWithSingleContext(
    ContextSource contextSource,
    LdapOperationsCallback<T> callback,
    boolean useReadOnly,
    boolean ignorePartialResultException,
    boolean ignoreNameNotFoundException
)
~~~

The last three booleans mean: `true` uses a read-only context; the two `false` flags preserve reporting of PartialResult and NameNotFound errors rather than silently ignoring them.

### 6.3. Six Cookie-Safety Guards in the Code

1. **One processor per sequence:** `pager` is created outside the loop; every Search receives the same object.
2. **One underlying context:** `SingleContextSource` keeps the connection open until the callback returns or throws an exception.
3. **Unchanged query:** base, filter, and `SearchControls` stay identical across calls.
4. **Cookie retrieved from response:** the processor manages continuation on the application's behalf.
5. **Proper termination condition:** the loop ends normally only when `pager.hasMore()` is `false`.
6. **Resource protection:** `MAX_PAGES` prevents a bug or protocol error from tying up a connection indefinitely.

The method does not collect all entries into a List; `Consumer<String>` can write to a managed writer or buffer. If the consumer retains every UID in a list, the memory benefit of callbacks disappears.

**Note on state:** `AtomicInteger` lets the callback increment a counter without a mutable local variable; it does not mean Spring LDAP invokes the handler concurrently. Create separate state for each sequence, and do not share `pager` or `count` across multiple HTTP requests.

### 6.4. Using the Repository with a Consumer

~~~java
int processed = pagedPersonDirectory.visitAllUids(uid -> {
    // Process the mapped UID; production requires downstream idempotency.
    // Do not log UIDs without a valid audit requirement.
    System.out.println("Processed directory entry");
});
~~~

`processed` is the number of entries the callback completed when the entire method returns successfully. It does **not** automatically represent the full directory count if ACLs/filters restrict visibility or if other systems add entries during paging.

### 6.5. Why Not Retry a Single Page Immediately After a Timeout?

If `operations.search` fails due to a dropped connection, the cookie and server state **may have changed or become invalid**. Do not catch the exception, open a new connection, and resend the old cookie. The loop must stop and record an **incomplete paging run**. To retry, typically start a fresh run from an empty cookie and rely on idempotency/reconciliation to avoid duplicate processing in the consumer.

### 6.6. Use a String Mapper Only When a List Is Truly Needed

If the UI needs one small page of results, you can use the mapper overload:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;

List<String> onePage = operations.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        (AttributesMapper<String>) attrs ->
                String.valueOf(attrs.get("uid").get()),
        pager
);

// Process onePage and drop the reference before reading the next page.
~~~

This snippet runs **inside** the `SingleContextSource` callback, sharing the current paging run's `operations`, `controls`, and `pager`. Do not place that isolated call outside the callback if you expect the cookie to continue on the same connection.

**Avoid accumulating all pages unchecked:**

~~~java
List<String> all = new ArrayList<>();
do {
    all.addAll(operations.search(
            "ou=people", filter, controls, mapper, pager));
} while (pager.hasMore());
~~~

This may work correctly for cookie continuation, but its memory footprint grows with the total number of entries. Use it only when the product genuinely needs the full List and total data size is bounded.

## 7. Cookie State Machine and Termination Conditions

~~~text
START: new processor, empty cookie
  |
  v
PAGE_REQUEST: Search with control and current cookie
  |
  v
PAGE_RESPONSE: receive entries + response control
  |
  +-- hasMore() == true -> next PAGE_REQUEST on same context
  |
  +-- hasMore() == false -> COMPLETE
  |
  +-- exception / missing response control -> FAILED_OR_INCOMPLETE
~~~

| State | Cookie/Response | Action |
| --- | --- | --- |
| Not started | Empty cookie | Send first page request |
| Finished page n | Non-empty continuation cookie | Send request n+1 on the same connection |
| Last page | Empty cookie | Mark complete |
| Search failed | Cookie may be unreliable | Stop and record incomplete status |
| Connection closed | Old cookie is not guaranteed valid | Restart with an empty cookie if needed |
| Client stops early | Cookie may still remain | Consider abandoning the paging run per RFC/server |
| Missing valid response control | Cannot tell whether more pages exist | Report an error; do not assume complete |

### 7.1. Why Not Stop When a Page Has Fewer Than pageSize Entries?

A page can contain fewer entries than requested due to server characteristics or limits. The last page can also be confirmed by an empty cookie in a response with any number of entries.

**The completion signal** is an empty response cookie (`hasMore()==false` on the processor), not a comparison against the current page's entry count.

Similarly, do not stop simply on an empty page if the response still supplies a continuation cookie; instead, enforce total page/time budgets to prevent a stalled server or bug from creating an infinite loop.

### 7.2. Response Size Is Only Advisory

RFC 2696 includes a `size` field in the response control. It may be an estimate or `0` if the server cannot determine it. In the legacy API, `PagedResultsDirContextProcessor.getResultSize()` is likewise not an authoritative COUNT query.

Do not use response size to fabricate cookies, skip remaining requests, or promise clients an exact total page count.

### 7.3. Do Not Reuse a Processor After Completion

Each new paging run should instantiate a new processor so the initial cookie is empty. Never store a processor as a field on a singleton repository and run multiple user requests through the same instance. Doing so can mix cookies and response state across independent runs.

## 8. Early Termination and Releasing Server-Side Paging State

According to RFC 2696, a client can **tell the server to abandon an in-progress paging run** by sending a Simple Paged Results request control with **size equal to 0** and the last received cookie, within a valid context. The goal is to inform the server that it no longer needs to maintain state for that active paging sequence.

Do not set `pageSize=0` to "query an empty page" inside a normal loop. **size=0 with a continuation cookie** means **abandon** per the RFC, which is different from requesting more data.

When the framework does not expose a convenient abandon operation, the application can end the run, release the context, and rely on the server cleaning up state according to its timeout policy. If active cancellation is required, use the standard API/control over **the same underlying connection with the right cookie**, and verify behavior against the actual LDAP server.

**Do not put cookies into HTTP URLs, logs, or durable queues just to try resuming paging in another process.** A long-running traversal should be designed with clear timeouts, orchestration, and restart strategies rather than turning cookies into long-lived checkpoints.

## 9. Paging Cookies vs. Sorting and Page Numbers

**Simple Paged Results (RFC 2696)** lets the client step through a Search result set. It does **not** sort entries by `uid`, `cn`, or `modifyTimestamp` by default.

| Mechanism | Purpose | Replaces Cookie? |
| --- | --- | --- |
| Paged Results (RFC 2696) | Split a Search into pages using a continuation cookie | This is the mechanism covered here |
| Server-side Sorting (RFC 2891) | Ask the server to sort results by attribute | No; this is a separate control |
| Virtual List View (VLV) | Support result windows/positional offsets depending on server | No; separate mechanism, not supported by default |
| Java `List.sort` | Sort data the client has already received | Does not help fetch subsequent pages |

### 9.1. Sorting Within Each Page Does Not Create Global Order

~~~text
Page 1: carol, alice
Page 2: david, bob

Sort page 1: alice, carol
Sort page 2: bob, david

Combined: alice, carol, bob, david  <-- still not globally sorted.
~~~

If the product requires global ordering, design for server-side sorting if the server supports it, or choose another data strategy with clear guarantees. Never assume LDAP Search order defaults to ascending DN or UID order.

### 9.2. Do Not Change the Sort Key Between Pages

If using both Server-side Sorting and Paged Results, keep **the same sort specification and related request controls** throughout the run:

~~~text
First page: sort=uid, cookie=EMPTY
Next page:  sort=cn,  cookie=C1   <-- invalid change
~~~

Some LDAP servers do not support combining both controls or enforce specific restrictions. Verify compatibility, inspect response controls, and test against the real server rather than assuming all LDAP vendors share identical semantics.

### 9.3. A Cookie Is Not a Random Page Number

The valid progression is:

~~~text
page 1 -> page 2 -> page 3 -> ... -> last
~~~

The client cannot jump directly to "page 85" by encoding the number 85 into a cookie. If the UI needs random-access jumping to an arbitrary position, investigate VLV or another infrastructure-supported approach.

### 9.4. Do Not Assume a Stable Snapshot When the Directory Changes

Between two requests, an entry may be added, deleted, or modified in attributes used for filtering/sorting. A valid ending cookie **does not guarantee** that every entry was read exactly once in a mutating directory. Data synchronization needs reconciliation, idempotency, or server-specific change-tracking/snapshot features if available.

## 10. Raw JNDI Illustration: Forwarding Cookie Bytes Verbatim

Spring LDAP's `PagedResultsControlExchangeDirContextProcessor` manages request/response cookies automatically. To understand what it encapsulates, look at a raw JNDI example using **one `LdapContext` throughout**:

~~~java
import java.io.IOException;

import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import javax.naming.ldap.Control;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.PagedResultsControl;
import javax.naming.ldap.PagedResultsResponseControl;

public final class RawPagedSearch {

    public static int scan(
            LdapContext ctx,
            String fullBaseDn,
            String filter,
            int pageSize) throws NamingException, IOException {

        if (pageSize <= 0) {
            throw new IllegalArgumentException("pageSize must be positive");
        }

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});

        byte[] cookie = null;
        int count = 0;

        do {
            ctx.setRequestControls(new Control[] {
                    new PagedResultsControl(
                            pageSize, cookie, Control.CRITICAL)
            });

            NamingEnumeration<SearchResult> results =
                    ctx.search(fullBaseDn, filter, controls);

            try {
                while (results.hasMore()) {
                    SearchResult entry = results.next();
                    // Process entry-by-entry instead of keeping everything in RAM.
                    count++;
                }
            } finally {
                results.close();
            }

            Control[] responseControls = ctx.getResponseControls();
            boolean sawPagedResponse = false;
            cookie = null;

            if (responseControls != null) {
                for (Control control : responseControls) {
                    if (control instanceof PagedResultsResponseControl) {
                        cookie = ((PagedResultsResponseControl) control)
                                .getCookie();
                        sawPagedResponse = true;
                        break;
                    }
                }
            }

            if (!sawPagedResponse) {
                throw new NamingException(
                        "Missing paged results response control");
            }

        } while (cookie != null && cookie.length > 0);

        return count;
    }

    private RawPagedSearch() {}
}
~~~

This code assumes **the caller has already created an `LdapContext` with appropriate TLS/bind identity, keeps it open for the whole sequence, and closes it in a `finally` block**. `ctx.search` takes a **full DN** when using a JNDI context configured that way. In Spring LDAP, DNs passed to the template are usually relative to `ContextSource.base`.

Core steps:

1. The first request uses an empty (`null`) cookie.
2. Before each page, `setRequestControls` attaches `pageSize` + the current cookie.
3. After each page, close `NamingEnumeration` and extract `PagedResultsResponseControl`.
4. Send back the exact response `byte[]`, without parsing or modifying it.
5. An empty cookie means completion; a missing response control must be treated as an error, not success.
6. Every Search uses the **same `ctx`**.

In production, prefer Spring LDAP's processor + `SingleContextSource` to avoid managing low-level JNDI details manually.

## 11. Classifying Cookie and Connection Failures

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Subsequent page repeats the first page | Cookie reset or a new processor created each iteration | Use one processor for the entire run |
| Cookie rejected after the first page | Connection changed or cookie invalidated | Pin context; stop/restart if the connection breaks |
| Only one page is read | Stopping based on page size instead of `hasMore()` | Stop based on response cookie |
| Infinite loop | Broken state or server returning anomalous continuation | Enforce max pages and timeouts |
| Missing results during paging | Directory mutations, ACLs, replication, limits | Reconcile; do not promise snapshot semantics |
| Missing response control | Server/proxy lacks paging support | Check `supportedControl` and critical control config |
| Sort + paging error | Server does not support combining them | Verify compatibility |
| Connection pool exhausted | Context held too long | Apply budgets, concurrency limits, release context |

### 11.1. Related LDAP Result Codes

| Code | Name | Issue Category |
| --- | --- | --- |
| **3** | `timeLimitExceeded` | Time limit exceeded |
| **4** | `sizeLimitExceeded` | Result size limit exceeded |
| **11** | `adminLimitExceeded` | Administrative limit exceeded |
| **12** | `unavailableCriticalExtension` | Required critical control unsupported |
| **32** | `noSuchObject` | Base DN does not exist / not visible |
| **50** | `insufficientAccessRights` | Insufficient permissions |
| **87** | `filterError` | Malformed filter syntax |

Codes/diagnostics for invalid cookies vary by server. Do not match on a hardcoded English message, and do not convert every exception into "no more pages".

### 11.2. Do Not Swallow Errors

~~~java
try {
    operations.search(base, filter, controls, handler, pager);
} catch (RuntimeException failure) {
    break; // Wrong: the paging sequence is incomplete.
}
~~~

When an error occurs, retain a `FAILED` or `INCOMPLETE` status, save **application-level** progress, investigate, and then decide whether to restart. Never return the processed entry count as if the entire LDAP directory were read completely.

### 11.3. Callback Errors Can Also Leave Downstream State Partial

If the callback already wrote Alice and Bob to a database but threw an error on Carol, LDAP Search **does not roll back** those earlier side effects. Synchronization jobs should use idempotency keys based on stable entry identifiers, durable application journals/checkpoints, bounded retries, and reconciliation. **Do not persist opaque cookies as long-term checkpoints** for handoff to another process or connection.

## 12. Cookie Security, TLS, and ACLs

### 12.1. Do Not Log Raw Cookies

Cookies are server-side control data, not business data to print in logs, HTTP URLs, or support tickets. Log page number, page size, processed entry count, elapsed time, and error type; do not log raw cookies or full user attributes.

### 12.2. TLS and Bind Identity

- Use `ldaps://` with certificate/hostname verification, or proper StartTLS upgrade before simple bind.
- `ldap://` does not enable StartTLS automatically; never send passwords over unencrypted connections.
- Never disable certificate verification just to work around paging errors.
- Keep the bind identity and access rights steady throughout the run; do not switch accounts between pages.
- When using a connection pool, never reuse an underlying context pinned to one cookie run in another job.

### 12.3. Least Privilege and Result Scoping

Paging **does not bypass ACLs**. A user permitted to view only one OU still cannot use a cookie to read data outside that OU. Choose a narrow base, selective filter, minimal returning attributes, appropriate page size, and request/time limits.

"Finished reading all entries the reader is allowed to see" differs from "finished reading the entire LDAP directory". When ACLs or referrals hide part of the tree, interpret counts in context.


## 13. Testing a Cookie Sequence End-to-End

A useful test does more than verify that Search returns data—it proves **every page continues properly** when the total entry count exceeds the page size.

Prepare a **dedicated test LDAP directory** with exactly five `inetOrgPerson` entries under `ou=people`:

~~~text
ou=people,dc=example,dc=org
├── uid=training-01
├── uid=training-02
├── uid=training-03
├── uid=training-04
└── uid=training-05
~~~

Use **page size = 2** to force the Search across multiple pages. Grant the test identity read permission for `uid` on all five entries.

### 13.1. Integration Test with SingleContextSource

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import javax.naming.directory.SearchControls;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;

import static org.junit.jupiter.api.Assertions.*;

class CookiePagingIntegrationTest {

    private final ContextSource contextSource;

    // Test fixture/Spring Test must provide the contextSource bean.
    CookiePagingIntegrationTest(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    @Test
    void readsAllFiveEntriesWithPageSizeTwo() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});

        PagedResultsControlExchangeDirContextProcessor pager =
                new PagedResultsControlExchangeDirContextProcessor(2);

        List<String> uids = SingleContextSource.doWithSingleContext(
                contextSource,
                operations -> {
                    List<String> read = new ArrayList<>();
                    do {
                        List<String> page = operations.search(
                                "ou=people",
                                "(objectClass=inetOrgPerson)",
                                controls,
                                (AttributesMapper<String>) attrs ->
                                        String.valueOf(
                                                attrs.get("uid").get()),
                                pager
                        );
                        read.addAll(page);
                    } while (pager.hasMore());
                    return read;
                },
                true, false, false
        );

        Set<String> expected = Set.of(
                "training-01", "training-02", "training-03",
                "training-04", "training-05");

        assertEquals(5, uids.size());
        assertEquals(expected, new HashSet<>(uids));
    }
}
~~~

**Test preconditions:** the test directory must contain **exactly five** entries matching the filter within base/scope, with no unrelated entries interfering. The test is not runnable until Spring Test context, LDAP server, schema, credentials, and setup/teardown are wired up. Use a dedicated test DN and clean up only test-owned data.

`assertEquals(5, uids.size())` catches missing or extra entries; comparing a `Set` catches duplicates or omissions when paired with the count assertion. LDAP Search does not return ordered results by default; do not assert list order.

### 13.2. Why a Single-Page Test Is Insufficient

If page size is 200 and the fixture has only 5 entries, all results arrive on the first page; bugs such as **losing the cookie after page one**, **switching connections**, or **failing to call `hasMore()`** remain hidden.

Always include at least one case where:

~~~text
Total entries > pageSize

For example:
  5 entries, pageSize=2
  or 12 entries, pageSize=5
~~~

In particular, include a case where total entries is a **multiple of the page size**, because the server may send one additional response to signal completion. Tests must rely on the continuation cookie rather than page length.

### 13.3. Verifying the Same Underlying Connection Is Used

A functional multi-page test passing on an LDAP server that enforces connection-bound cookies is already useful evidence, though it does not necessarily expose a socket identifier. When exact diagnostics are needed, check server logs or test-environment instrumentation to confirm every Search in the run shares the same connection.

**Do not** treat matching host, bind DN, or IP address as proof that two requests share a connection. Connection identity is distinct from endpoint metadata.

### 13.4. Do Not Reuse an Exhausted Cookie for a New Run

After `pager.hasMore() == false`, a new processor must be created to run the full Search again. A regression test should execute **two independent runs**, each with its own processor/context and the same expected result set.

Never share the same processor across two concurrent HTTP requests; concurrency tests must instantiate completely separate objects.

## 14. Error and Edge-Case Test Matrix

| Case | Setup | Expected Result |
| --- | --- | --- |
| First and last page | 5 entries, pageSize=2 | All 5 entries returned, final cookie empty |
| Total entries divisible by pageSize | 4 entries, pageSize=2 | Does not stop prematurely when a page has 2 entries |
| Empty result set | Non-matching filter | Completes cleanly with no infinite loop |
| Entry inside child OU | SUBTREE search | Retrieves entry in nested OU |
| ONELEVEL | ONELEVEL search | Excludes entries deeper than 1 level |
| Processor recreated each page | Negative test or simulation | Demonstrates cookie loss/repetition; never do in production |
| New connection per page | Negative test against connection-bound cookie server | May be rejected; fixed with SingleContextSource |
| Altered cookie byte | Protocol test on test server | Rejected or invalid; never do in practice |
| Missing paged response control | Server/proxy lacks support | Reports error, does not fake completion |
| Oversized page size | Server enforces limit | Adjust to comply with server policy |
| Count limit lower than total | Configure SearchControls | Does not claim full retrieval |
| Filter changed mid-run | Negative test | Not treated as a valid continuous sequence |
| Sort key changed mid-run | Test with Server-side Sorting | Invalid design for a continuous sequence |
| Mid-run timeout | Network fault injection | Incomplete; do not retry cookie on a new connection |
| Callback side-effect error mid-page | Test consumer throws exception | Run incomplete; downstream needs idempotency |
| Entry added/deleted mid-run | Mutate test directory | Document consistency behavior; reconcile |
| ACL hides an OU | Restricted read-only bind account | Do not treat count as entire directory |
| Wrong LDAPS certificate | Invalid truststore/hostname | Connection fails securely |

### 14.1. Do Not Rely on Specific Broken-Cookie Errors Across Vendors

One server may return an error for an invalid cookie, while another handles it per a specific policy or session timeout. Tests should therefore verify that **the application does not falsely report completion**, rather than rigidly expecting every LDAP server to return the exact same error code.

### 14.2. Interpreting Entry Counts Accurately

If a callback processes 401 entries and then hits a timeout on the next page, 401 is only **the count processed before the job failed**. Do not use it as a total count or mark the report complete.

Record a status like `INCOMPLETE` alongside the processed count at the job layer; on retry, reconcile to avoid duplicates rather than trying to save or copy the old cookie onto a new connection.

## 15. Designing Paging for Production

A reliable paging pipeline requires explicit decisions on:

1. **Filter and scope:** define the exact target set; avoid `(objectClass=*)` over a huge root unless required.
2. **Page size:** choose based on latency, attribute size, server limits, and memory.
3. **Underlying connection:** use `SingleContextSource` or a version-appropriate transaction-aware context; never rely on pooling alone.
4. **Cookie processor:** one dedicated processor per job, never shared application-wide.
5. **Budgets:** max pages, max duration, request rate, and concurrent job limits.
6. **Downstream:** consumer with idempotency/backpressure or sensible per-page processing.
7. **Errors:** classify server errors, timeouts, cookie expiry, and missing response controls; fail when completeness is uncertain.
8. **Outcome:** mark `COMPLETE` only after the final page and all required downstream processing succeed.
9. **Consistency:** accept and reconcile concurrent changes, or use server-supported features when snapshots are required.
10. **Observability:** page count, entry count, per-request latency, correlation ID, error code; never log cookies or secrets.

### 15.1. Watch Page Size and Memory

Too small a page size causes excessive round-trips; too large a page size can make one page consume heavy RAM or hit server limits. No single page size fits every directory. Start at a reasonable baseline (e.g., 100–500 depending on data) and **benchmark in a production-like environment**.

If each entry carries large binary data, even a 100-entry page can be heavy. Restrict returning attributes and do not request photos or certificates when only `uid`/`cn` are needed.

### 15.2. Do Not Use Cookies as UI Page-Jump Tokens

If a stateless UI asks for "next page" minutes or hours later, keeping an open LDAP connection across HTTP requests is expensive and prone to timeouts. Do not pass opaque cookies across servers without an explicit server contract permitting it.

Alternative designs include a short-lived server-side cursor service, repeatable queries with an explicit consistency policy, or a managed cache/snapshot; the design must account for permissions and system load. **Do not claim Simple Paged Results is a durable HTTP cursor.**

### 15.3. Place Sorting Where It Belongs

If Server-side Sorting is required, verify server control support, keep the sort spec identical, and test order stability across pages. Sorting in Java **after receiving one page** does not change global ordering on the LDAP server.

## 16. Lab Exercise: Preserving Cookies Across Multiple Pages

**Scenario:** an application synchronizes `inetOrgPerson` accounts under `ou=people`, aiming to read the full entry set without building one giant List.

1. Prepare a test LDAP directory with 7 schema-valid entries, including at least one entry in a child OU. Use dummy data only.
2. Configure `LdapContextSource` with verified-certificate LDAPS, a read-only bind identity, and base DN `dc=example,dc=org`.
3. Choose a fixed filter `(objectClass=inetOrgPerson)`, SUBTREE scope, and returning attribute `uid`.
4. Set `pageSize = 3` and instantiate **one** `PagedResultsControlExchangeDirContextProcessor`.
5. Wrap the entire loop in `SingleContextSource.doWithSingleContext`; use the same `LdapOperations`.
6. After each Search, inspect `pager.hasMore()` and exit successfully only when no cookie remains.
7. Compare the result count and UID set against the fixture; do not rely on server return order.
8. Write a negative test that intentionally creates a new processor on every page. Explain why cookie state is lost and why this must never happen in production.
9. Try releasing the connection between page one and page two in a separate test. Observe the risk of cookie invalidation.
10. Test a final page smaller than 3 entries and a case where the total is a multiple of 3 without using page length as the termination condition.
11. Add `MAX_PAGES` and timeout handling; the error status must be `INCOMPLETE`, not `COMPLETE`.
12. Build a consumer that processes each UID and throws mid-run; explain why idempotency is needed on retry.
13. If the server supports sorting, request sorting by UID and keep the sort configuration identical across pages; explain how this differs from `List.sort`.
14. Test a restricted ACL and an invalid TLS certificate; never treat 0 results or an exception as the true directory total.
15. Write an operations checklist: connection lifecycle, paging processor, filter, page size, limits, retries, cookie security, and reconciliation.

### Self-Check Questions

1. Who generates the cookie in RFC 2696?
2. Why is a cookie not a page number?
3. What condition confirms a paging sequence has reached the end?
4. Why is `page.size() < pageSize` unreliable as a stopping condition?
5. Why do the same host and bind DN not guarantee the same underlying connection?
6. What problem does `SingleContextSource` solve?
7. Does using a connection pool automatically guarantee pages share a connection?
8. Why must you not create `PagedResultsControlExchangeDirContextProcessor` inside each loop iteration?
9. Which processor does Spring LDAP 4.1+ use, and what API do older versions use?
10. How does `hasMore()` relate to the response cookie?
11. What happens when the server does not return a paged response control?
12. Why does server-side sorting differ from client-side per-page sorting?
13. Can a cookie be used to jump straight to page 200?
14. If the connection drops mid-run, can the old cookie be reused on a new connection?
15. If a callback has already written some entries before failing, does the system roll back automatically?
16. Why does paging not guarantee a snapshot if LDAP data changes during the Search?
17. When should an LDAP request with size 0 and a cookie be sent according to RFC 2696?
18. In a test with 5 entries and `pageSize=2`, what assertions detect duplicated or missed pages?

## 17. Summary

**Preserving the cookie across the entire paging sequence** means: starting with an empty cookie, capturing the continuation cookie from the response control, sending that exact cookie in the next Search, and stopping only when the server returns an empty cookie. In **Spring LDAP**, `PagedResultsControlExchangeDirContextProcessor` (4.1+) or the version-appropriate legacy processor manages the cookie; **`SingleContextSource` holds the same LDAP connection** across Searches in the run.

Keep the base DN, filter, scope, returning attributes, bind identity, and any sort specification steady. Never turn cookies into offsets, share processors across jobs, confuse `countLimit` with paging, or retry an old cookie after a broken connection. LDAP Simple Paged Results also **does not provide sorting or an immutable snapshot**. Combining verified TLS, least-privilege ACLs, resource limits, downstream idempotency/reconciliation, and multi-page integration tests keeps directory reads accurate and operationally safe.

### References

- RFC 2696 — LDAP Control Extension for Simple Paged Results: https://www.rfc-editor.org/rfc/rfc2696
- Spring LDAP — Processing the DirContext, Paged Search Results: https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html
- Spring LDAP API — PagedResultsControlExchangeDirContextProcessor: https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html
- Spring LDAP API — SingleContextSource: https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/SingleContextSource.html
- RFC 2891 — LDAP Control Extension for Server Side Sorting of Search Results: https://www.rfc-editor.org/rfc/rfc2891
