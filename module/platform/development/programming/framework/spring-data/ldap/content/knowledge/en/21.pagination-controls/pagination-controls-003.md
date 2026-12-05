# Managing Cookies Between Page Reads

## 1. Problem Statement and Objectives

In **Spring Data LDAP**, data typically resides in a directory tree with entries identified by a **DN** (*distinguished name*), described by `objectClass` and schema-defined attributes. When a branch such as `ou=people,dc=example,dc=org` contains tens of thousands of users, searching and loading all entries in a single call easily hits LDAP server limits, consumes excessive memory, and degrades response times.

**Simple Paged Results** per RFC 2696 lets the client ask the server to return search results page by page. After each page, the server can return a **cookie** so the client can continue the exact same search sequence. Managing cookies correctly is the responsibility of the client or the supporting mechanism in **Spring LDAP**, rather than a built-in `Pageable` feature of every `LdapRepository`.

After this lesson, you will be able to:

1. Explain how an LDAP cookie differs from an HTTP cookie, a page number, and a SQL offset.
2. Send the first page request, receive the cookie, and pass the **latest cookie** into the next page request.
3. Recognize when to stop: an empty or `null` cookie means no more pages remain.
4. Maintain the same LDAP connection across a page-reading sequence using `SingleContextSource` or `LdapContext`.
5. Handle invalid cookies, connection drops, filter changes, query cancellation, resource limits, and security.
6. Write a pagination loop using JNDI and Spring LDAP, then test against a paging-capable directory.

Running example:

```text
dc=example,dc=org                     <- connection base DN
└── ou=people                          <- search base (relative)
    ├── uid=an
    ├── uid=binh
    ├── uid=chi
    ├── uid=dung
    ├── uid=ha
    ├── uid=linh
    └── uid=son

LDAP filter: (objectClass=inetOrgPerson)
Page size: 3
```

Here `dc=example,dc=org` is the root DN, `ou=people` is the search region, and each entry has a DN like `uid=linh,ou=people,dc=example,dc=org`. Search scope and filter must remain consistent when continuing with a cookie.

## 2. What Is an LDAP Cookie Really?

RFC 2696 defines an LDAP control with **OID `1.2.840.113556.1.4.319`**. This control contains two fields:

- `size`: in a **request**, the number of entries the client wants per page; in a **response**, an estimate of the total entries if the server provides one.
- `cookie`: an **arbitrary byte sequence** (*opaque octet string*) issued by the server to continue the query.

The client must treat the cookie as **opaque data**: never decode its meaning, modify it, add page numbers to it, generate a new cookie itself, or reuse a cookie from another query. The cookie may be tied to query state maintained by the server; there is **no guarantee** that it is a permanently reusable token.

| Concept | Role | Can it replace an LDAP cookie? |
| --- | --- | --- |
| LDAP cookie | Continuation state for **one search sequence** issued by the server. | This is the value that must be echoed back verbatim. |
| Page number `1, 2, 3` | Merely a human-facing display index. | No. You cannot derive a cookie from a page number. |
| SQL `LIMIT/OFFSET` | Relational database pagination mechanism. | No; LDAP has no SQL offset equivalent in Simple Paged Results. |
| HTTP `Cookie` header | State mechanism between a browser and a web server. | No. The RFC 2696 cookie lives inside an **LDAP control**, not an HTTP header. |
| REST API `nextCursor` | An application-designed token presented to clients. | Not by default; it can only map if the backend manages a valid LDAP query lifecycle. |

An LDAP cookie **is not a password**, yet it should still be treated as sensitive session state: do not print raw bytes into logs, do not use the cookie as an authentication token, and do not expose it indefinitely in a URL.

## 3. Page-Reading Cycle and RFC 2696 Rules

### 3.1. First Page

The client sends a `SearchRequest` with the search base, scope, filter, requested attributes, and control:

```text
Control OID = 1.2.840.113556.1.4.319
size       = 3
cookie     = ""  (zero-length; JNDI may represent this initially as null)
```

The server returns up to the requested number of entries and a `SearchResultDone` with a **paged results response control**. If more data remains, the response contains a non-empty cookie. The sequence below is illustrative only; `C1`/`C2` **are not real cookies**:

```text
Client                         LDAP server
  | Search(size=3,cookie="")       |
  |------------------------------->|
  |  [an, binh, chi], cookie=C1   |
  |<-------------------------------|
  | Search(size=3,cookie=C1)      |
  |------------------------------->|
  | [dung, ha, linh], cookie=C2   |
  |<-------------------------------|
  | Search(size=3,cookie=C2)      |
  |------------------------------->|
  |       [son], cookie=""        |
  |<-------------------------------|
  |        STOP                   |
```

Do not infer that a page containing fewer than three entries is necessarily the final page. **The protocol termination signal is an empty cookie**. Always read the response control and check the cookie after every page; do not rely solely on `page.size() < pageSize`.

### 3.2. Next Page

When the server returns cookie `C1`, the client sends **that exact cookie** back with the same query. According to RFC 2696, the SearchRequest parameters must stay identical, except for `messageID`, the cookie, and optionally the page size. For typical applications, keeping a **fixed page size** makes testing and operations simpler.

Parameters that must remain consistent include:

| Parameter | Requirement for subsequent page reads |
| --- | --- |
| Search base DN | Do not switch from `ou=people` to `ou=groups`. |
| Search scope | Keep the chosen `ONELEVEL_SCOPE`/`SUBTREE_SCOPE`. |
| Filter | Do not change `(objectClass=inetOrgPerson)` to a different filter. |
| Attributes and search controls | Keep the same query structure, returning attributes, and related limits. |
| Bind identity and endpoint | Maintain the same context/permissions; with Spring LDAP, keep the same underlying connection. |
| Cookie | Use only the **latest** cookie from the response of the search just completed. |

If the user changes the filter, search region, or other criteria, **start a new pagination sequence with an empty cookie** rather than continuing from the old cookie.

### 3.3. Ending and Abandoning a Query

When the server sends an empty cookie, the read sequence is complete. Do not reuse a completed cookie. Some JNDI APIs represent this state as `null`; code should treat both `null` and a zero-length byte array as the stop signal.

RFC 2696 also defines how to **abandon an unfinished pagination sequence**: send a SearchRequest with the same query, a paged results control with `size=0`, and the **latest cookie** received. This gives the server a chance to release state. Simply calling `LdapContext.close()` or closing an HTTP request does not necessarily perform a protocol-level cancellation; resource cleanup details vary across LDAP servers.

## 4. Crucial Cookie Rules

1. **Cookies are opaque bytes:** preserve the exact `byte[]` issued by the server; avoid parsing, converting to numbers, or altering bytes.
2. **Only the latest cookie is used for the next step:** resending an old cookie or reusing the same cookie twice is not guaranteed safe by the RFC.
3. **Never share cookies across two queries:** a cookie belongs to one specific search progress and cannot be swapped across different users, filters, or search bases.
4. **Maintain the connection:** Spring LDAP documentation specifies using **the same underlying LDAP connection** across pages of a sequence. Do not assume a cookie remains valid if the connection closes, switches LDAP servers, or borrows a different connection from the pool.
5. **Do not treat cookies as long-lived bookmarks:** the server can expire/evict state; connection drops or server restarts can invalidate cookies.
6. **Do not derive total result count from page size:** `getResultSize()` in the response is only an **optional estimate**; the server is allowed to return `0` when unknown.
7. **Never turn errors into "end of data":** missing response paging controls, `unwillingToPerform` errors, or connection loss must be handled as errors, not replaced with `cookie=null` to pretend completion.

Notably: Simple Paged Results **does not provide snapshot isolation**. When entries change between two pages, the client may observe duplicate entries, missed entries, or shifted results. Cookies continue a query; they **do not guarantee all pages reflect the exact same point in time**.

## 5. JNDI Example: Managing Cookies Directly

This is the clearest example for understanding cookies, because receiving and passing bytes is written explicitly. It uses Java 17 and `javax.naming.ldap.LdapContext` with `PagedResultsControl` and `PagedResultsResponseControl`.

### 5.1. Opening One Context for the Entire Page Sequence

```java
package com.example.directory.paging;

import java.io.IOException;
import java.util.Hashtable;
import java.util.List;
import javax.naming.Context;
import javax.naming.NamingException;
import javax.naming.ldap.InitialLdapContext;
import javax.naming.ldap.LdapContext;

public final class LdapPagingClient {
    private LdapPagingClient() {}

    public static List<String> loadAllUids(
            String ldapUrl,
            String bindDn,
            String password
    ) throws NamingException, IOException {

        Hashtable<String, Object> environment = new Hashtable<>();
        environment.put(Context.INITIAL_CONTEXT_FACTORY,
            "com.sun.jndi.ldap.LdapCtxFactory");
        environment.put(Context.PROVIDER_URL, ldapUrl);
        environment.put(Context.SECURITY_AUTHENTICATION, "simple");
        environment.put(Context.SECURITY_PRINCIPAL, bindDn);
        environment.put(Context.SECURITY_CREDENTIALS, password);
        environment.put("com.sun.jndi.ldap.connect.timeout", "3000");
        environment.put("com.sun.jndi.ldap.read.timeout", "5000");

        LdapContext context = new InitialLdapContext(environment, null);
        try {
            return LdapPageReader.readAll(context);
        } finally {
            context.close();
        }
    }
}
```

For example, `ldapUrl` takes the form `ldaps://ldap.example.org:636/dc=example,dc=org`, where the base DN is attached to `PROVIDER_URL` and `ou=people` in the search below is evaluated relatively. This URL is illustrative; in production you must properly configure the truststore and LDAPS certificates. Never put the bind password in source code or logs.

In this example, the entire read loop runs on **a single `LdapContext`**. If you close the context after the first page and open another context for page two, you must not assume the old cookie remains valid.

### 5.2. Reading, Storing, and Reusing the Latest Cookie

Create `LdapPageReader.java`:

```java
package com.example.directory.paging;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import javax.naming.ldap.Control;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.PagedResultsControl;
import javax.naming.ldap.PagedResultsResponseControl;

public final class LdapPageReader {
    private static final int PAGE_SIZE = 100;

    private LdapPageReader() {}

    public static List<String> readAll(LdapContext context)
            throws NamingException, IOException {
        SearchControls searchControls = new SearchControls();
        searchControls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        searchControls.setReturningAttributes(new String[] {"uid"});

        List<String> uids = new ArrayList<>();
        byte[] cookie = null; // First page: empty cookie.

        do {
            // Always send back the cookie received from the previous page.
            context.setRequestControls(new Control[] {
                new PagedResultsControl(PAGE_SIZE, cookie, Control.CRITICAL)
            });

            NamingEnumeration<SearchResult> results = context.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                searchControls
            );

            try {
                while (results.hasMore()) {
                    SearchResult entry = results.next();
                    Attribute uid = entry.getAttributes().get("uid");
                    if (uid != null) {
                        uids.add((String) uid.get());
                    }
                }
            } finally {
                results.close();
            }

            // Read the response control after iterating through the page.
            PagedResultsResponseControl response =
                findPagingResponse(context.getResponseControls());

            if (response == null) {
                throw new NamingException(
                    "LDAP server did not return paged results response control");
            }

            // Do not decode the cookie or save it to a file/log.
            cookie = response.getCookie();

        } while (cookie != null && cookie.length > 0);

        return uids;
    }

    private static PagedResultsResponseControl findPagingResponse(
            Control[] controls) {
        if (controls == null) {
            return null;
        }
        for (Control control : controls) {
            if (control instanceof PagedResultsResponseControl response) {
                return response;
            }
        }
        return null;
    }
}
```

Flow explanation:

1. `cookie=null` corresponds to the empty cookie of the initial request.
2. `PagedResultsControl(PAGE_SIZE, cookie, Control.CRITICAL)` requests paging; if the server does not support this critical control, the request must fail loudly rather than silently returning too many results.
3. `context.search(...)` always uses the same `SearchControls`, base, and filter.
4. `NamingEnumeration` is iterated and closed before retrieving response controls; this ensures the page's results are fully consumed.
5. `getResponseControls()` is scanned to locate the `PagedResultsResponseControl`; do not assume every control returned by the server is the paging control.
6. `getCookie()` may return `null` or a zero-length byte array at the protocol boundary. The loop stops when no cookie bytes remain.
7. `LdapPagingClient` closes `LdapContext` only after the entire sequence completes, even if an exception occurs.

**Limitation of this example:** the method returns all UIDs in a single `List` for clarity. For large directories, process and write results **page by page** rather than holding every page in RAM. When stopping before the final page, consider sending a `size=0` cancellation request with the last cookie if the connection is still open, depending on server and API support.

## 6. How Does Spring LDAP Manage Cookies for Us?

Spring LDAP provides the **`DirContextProcessor`** mechanism that runs before and after a search operation. A paging processor sets the LDAP request control, receives the response control, and updates cookie state across calls.

However, `LdapTemplate` normally acquires and releases a context for **each** operation. Calling `ldapTemplate.search(...)` multiple times independently without pinning an underlying connection can break the cookie sequence.

### 6.1. Spring LDAP 3.x: PagedResultsDirContextProcessor

Here is the pattern for projects using `org.springframework.ldap.control.PagedResultsDirContextProcessor` (common in Spring LDAP 3.x). It uses `SingleContextSource` to keep the same connection within the callback scope.

```java
package com.example.directory.paging;

import java.util.ArrayList;
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.control.PagedResultsDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;
import org.springframework.stereotype.Service;

@Service
public class SpringLdapPagingReader {
    private final ContextSource contextSource;

    public SpringLdapPagingReader(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public List<String> readAllUids() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});

        return SingleContextSource.doWithSingleContext(
            contextSource,
            operations -> {
                PagedResultsDirContextProcessor paging =
                    new PagedResultsDirContextProcessor(100);
                List<String> all = new ArrayList<>();

                do {
                    List<String> onePage = operations.search(
                        "ou=people",
                        "(objectClass=inetOrgPerson)",
                        controls,
                        (AttributesMapper<String>) attrs ->
                            (String) attrs.get("uid").get(),
                        paging
                    );
                    all.addAll(onePage);
                } while (paging.hasMore());

                return all;
            }
        );
    }
}
```

In this example:

- The processor is **a single object retained across the loop**. After each page, it updates the cookie and `hasMore()`; do not instantiate a new processor after each search call.
- `SingleContextSource.doWithSingleContext(...)` ensures all calls inside the callback share the same underlying context/connection and releases resources when the callback finishes.
- Do not store the processor in a singleton field or share it across threads/requests. It holds **pagination state** for a single query run.
- The processing step here still collects all results; processing each `onePage` inside the loop avoids holding large result sets in memory.

In Spring LDAP 3.x, you can inspect `paging.getCookie()` or `paging.hasMore()` when observing state. If constructing manually via constructors accepting `PagedResultsCookie`, pass **the exact cookie returned from the previous call** within the same search context. Never mix cookies from different search loops.

### 6.2. Spring LDAP 4.1 and Later: ControlExchange API

In **Spring LDAP 4.1+**, `PagedResultsControlExchangeDirContextProcessor` was introduced to replace the deprecated `PagedResultsDirContextProcessor`. The loop logic is similar:

```java
import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;

PagedResultsControlExchangeDirContextProcessor paging =
    new PagedResultsControlExchangeDirContextProcessor(100);

// Inside the same SingleContextSource callback:
do {
    List<String> onePage = operations.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        (AttributesMapper<String>) attrs ->
            (String) attrs.get("uid").get(),
        paging
    );
    all.addAll(onePage);
} while (paging.hasMore());
```

This is a **drop-in method snippet** for the preceding example; the variables `operations`, `controls`, and `all` remain declared in the surrounding context. Do not treat it as a standalone runnable Java file. When upgrading Spring, verify the API of your exact version; do not use classes introduced only in 4.1+ in a 3.x project.

**Distinguishing the two layers:** Spring Data LDAP `LdapRepository` is suitable for CRUD and derived queries; paging with LDAP controls is the job of **Spring LDAP/JNDI**, and is not equivalent to Spring Data JPA's `PageRequest.of(page, size)` or `findAll(Pageable)`.

## 7. Why Must Cookies Usually Stay on One LDAP Connection?

Spring LDAP documentation explicitly states that **paged results cookies require the same underlying connection** across calls. Practical reason: many LDAP servers maintain paged session state or bind cookies to a connection/client. Servers may also enforce limits on the number of open paging sequences.

```text
CORRECT FOR A SEQUENCE:

  ContextSource -- SingleContextSource (connection A)
                        |
                   search page 1 --> cookie C1
                        |
                   search page 2 (C1) --> cookie C2
                        |
                   search page 3 (C2) --> empty cookie
                        |
                    close context A

ERROR-PRONE:

  HTTP GET page 1 -> connection A -> cookie C1 -> close A
  HTTP GET page 2 -> connection B -> send C1    -> may be rejected
```

**Do not put a raw LDAP cookie into a REST API's `nextPage` token and assume the next HTTP request can pick any connection from the pool and continue.** Even if a particular server happens to accept it, that approach depends heavily on implementation, state, and cookie lifecycle.

If the application genuinely needs a "Next page" button across **independent HTTP requests**, explicitly design session management:

| Design | Pros | Risks and limitations |
| --- | --- | --- |
| Read the whole sequence in one callback, processing page by page. | Easy to guarantee the same connection; ideal for sync/export jobs. | Does not directly expose a per-HTTP-request pagination API. |
| Backend holds a query session and a connection bound to that session. | Can support HTTP "Next" while the session is alive. | Consumes connections; needs timeouts/cleanup/session limits; impacts scale-out. |
| Backend retains a result snapshot or application-managed IDs. | Client paginates over the application snapshot. | Requires memory/storage and defining expiration/data freshness. |
| Use bookmark/keyset on an attribute with stable ordering, when supported by the server. | Does not depend on LDAP cookies across HTTP requests. | Requires careful filter/index/sort design and handling mutable data; not equivalent to RFC 2696. |

In a server-side session design, the REST API token should only be an **unpredictable session ID** with a TTL, bound to the user/permissions and a query fingerprint; the backend keeps the cookie alongside the live connection in a managed scope. Keeping many connections open is resource-intensive, so enforce quotas, expired session detection, and cleanup mechanisms.

## 8. Cases Where Cookies Become Invalid

| Situation | What can happen | How to handle |
| --- | --- | --- |
| Filter/search base/scope changed | Cookie is tied to old results; continuation state no longer matches. | Abandon old sequence if possible, open a new sequence with an empty cookie. |
| LDAP connection closed/reconnected | Server may no longer recognize the cookie or session state. | Do not continue blindly; restart the query if business logic permits. |
| Failover from server A to B | Cookie may only be meaningful to server A. | Restart the search process or use system-specific continuity mechanisms. |
| Cookie expired or evicted | Server may return `unwillingToPerform` or another error. | Treat sequence as failed, avoid reusing old cookies; monitor server limits. |
| Reusing an already consumed cookie | Validity is not guaranteed by the protocol. | Always update to the latest cookie and use strictly in order. |
| Search returns an error mid-sequence | Server state may no longer be resumable. | Treat sequence as failed; design restarts and duplicate protection if needed. |
| Client receives response without paging control | Server does not support the control or has a configuration issue. | Report an explicit error; do not treat it as the final page. |
| Data changes between two pages | Duplicate or skipped entries may appear. | Consider rescanning, incremental sync, or consistency checks. |

### 8.1. Retrying When a Page Response Is Lost

Suppose the client sent `cookie=C2`, the server executed the search, but the connection dropped before the client received `cookie=C3`. The client **cannot know for sure** whether the server already consumed state `C2`. The RFC does not guarantee that reusing the old cookie is safe.

For sync jobs, a practical strategy is to **mark the current sequence failed**, open a new connection, and rescan from the beginning if acceptable; exported data should be processed **idempotently** by DN or business key to prevent duplicates. If stronger recovery guarantees are needed, build dedicated checkpointing/reconciliation rather than merely persisting cookies in a database.

### 8.2. Do Not Treat Paging as a Transactional Snapshot

When Alice's DN changes or an entry is added/deleted between pages 1 and 2, result ordering/membership can shift. Per RFC 2696, if the result set changes while reading, the client may receive duplicate entries or miss entries.

Therefore:

- Cookies **do not guarantee point-in-time consistency**.
- `getResultSize()` is only an estimate and may be `0` when the server does not know the total.
- Adding a sorting control can help stabilize ordering when supported by the server, but **does not create snapshot isolation**.
- If strict synchronization is needed, consider directory-provided incremental change mechanisms (if available) or periodic reconciliation.

## 9. Operations and Cookie Security

### 9.1. Resource Limits

A paged search sequence can consume directory-side resources, especially on servers that retain search state. Define:

- A reasonable page size for your server and data, e.g., test starting from 100 entries and measure; never assume one size fits all.
- Maximum page count, maximum duration, and stop policies when the application is overloaded.
- Concurrency quotas for open sessions and expiration times for application-managed sessions.
- Specific search bases (`ou=people`) and narrow filters, avoiding unnecessary attributes.
- JNDI connect and read timeouts; `SearchControls.setTimeLimit` is a search limit, **not a replacement for network timeouts**.
- Cancellation procedures for incomplete sequences; send page size `0` with the last cookie if the connection is still open.

Do not set `SearchControls.setCountLimit` smaller than the total data you want to read and expect paging to ignore it: that limit is not `pageSize`. The server may also enforce hard limits and custom policies.

### 9.2. Cookies and Sensitive Data

Raw LDAP cookies are server-allocated data for a query session. Do not put them in logs or public responses. If they must cross internal layers, use protected channels, avoid long URLs, and enforce expiration/access policies; ideally the backend keeps the cookie with the live context.

Each paging sequence should be bound to the authorized bind account, filter, and user. Never reuse User A's cookie for User B's request or across connections with different ACLs. For identity data, use LDAPS/StartTLS with certificate verification and a least-privilege bind account.

Logging recommendation:

```text
INFO  ldap-page task=sync-people page=4 entries=100 elapsedMs=92 hasMore=true
WARN  ldap-page task=sync-people page=5 failure=CommunicationException
```

Avoid logging `cookie=<bytes>`, credentials, sensitive DNs, or filters containing personal data. For diagnostics, prefer application page numbers, latency, entry counts, and exception categories.

## 10. Testing Cookies Across Pages

A unit test can mock responses to verify the algorithm "capture the latest cookie and stop on an empty cookie". However, unit tests **do not prove** that the directory supports the paging OID or properly maintains connections. Integration tests require a real test LDAP server supporting **Simple Paged Results**.

### 10.1. Minimal Scenario

Prepare `ou=people` with **7 `inetOrgPerson` entries** having distinct `uid`s and choose `pageSize=3`. When no data changes occur during the read, expected results:

| Read | Expected entry count | Response cookie | Decision |
| --- | --- | --- | --- |
| Page 1 | 3 | Non-empty. | Save cookie C1 and continue reading. |
| Page 2 | 3 | Non-empty. | Replace C1 with C2 and continue reading. |
| Page 3 | 1 | Empty or `null`. | Stop; there is no page 4. |

Do not assert specific cookie byte contents, as the server determines them. Do not assume `uid` order is alphabetical unless a supported sorting mechanism is used.

### 10.2. Essential Test Cases

| Test | Objective |
| --- | --- |
| First page with empty cookie | Server returns first page and response control. |
| Loop uses latest cookie | Does not repeat first page; stops when cookie is empty. |
| Zero results | Sequence terminates cleanly, returning an empty list. |
| Server lacks control support | With `CRITICAL` control, fails explicitly instead of pretending paging succeeded. |
| Connection lost between pages | Sequence reports failure; does not assume resuming on a different connection. |
| Filter changed mid-sequence | Client starts a new query with an empty cookie. |
| Abandoned mid-way | Cleans up resources and, where appropriate, requests abandon per RFC 2696. |
| Data changes during scan | Document duplicate/missing behavior; do not claim snapshot semantics. |
| Server returns result size = 0 | Still relies on cookie to terminate; does not prematurely return "0 results". |
| Two concurrent requests | Independent cookies/contexts; no state leakage between users. |

### 10.3. Verifying Against a Real Server

In a dedicated lab environment, you can use `ldapsearch` if your client version supports the paging control:

```bash
ldapsearch -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=reader,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  -E pr=3/noprompt \
  "(objectClass=inetOrgPerson)" uid
```

This command is illustrative only. Depending on your `ldapsearch` version and server, extension syntax or cookie printing may differ; verify paging and TLS support in your actual environment. Never hardcode bind passwords in command-line arguments or script files. Against a test directory with 7 entries, verify the query returns all 7 UIDs when no concurrent edits occur.

## 11. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "The cookie is a page index." | The cookie is opaque bytes issued by the server; never fabricate or modify it. |
| "A page with fewer results means we're done." | You must check for an empty or `null` cookie per the protocol. |
| "Since Spring Data has `Pageable`, LDAP supports it automatically." | Simple Paged Results uses LDAP controls via Spring LDAP/JNDI. |
| "Once you have a cookie, you can change the filter and continue." | When query criteria change, start a new sequence with an empty cookie. |
| "You can store a cookie for a week and resume anytime." | Cookies have a lifecycle tied to the LDAP server/connection/session state. |
| "Grabbing a new connection from the pool always lets you resume." | Spring LDAP requires the same underlying connection for the sequence. |
| "Cookies guarantee no duplicates or missing entries." | Directory changes during pagination can still cause duplicates or omissions. |
| "Server returning `getResultSize()=0` means zero results." | The server may use 0 to indicate the total entry count is unknown. |
| "No response control means it's the last page." | It may mean missing support or an error; report it explicitly. |
| "Just saving the cookie to a DB gives you a durable checkpoint." | Cookies do not replace business checkpoints, connection lifecycles, or reconciliation. |

## 12. Practice Exercises

1. Suppose there are 7 entries and page size is 3. Trace cookies `C1`, `C2`, and the empty cookie, explaining the exact stopping condition.
2. Modify the `LdapPageReader` example to process each page via a callback without accumulating all entries in RAM. Enforce max page count and total duration, and design cancellation when stopping early.
3. Create two filters `(sn=Nguyen)` and `(sn=Tran)`. Explain why you cannot use the cookie from the first filter to continue the second filter.
4. Write an integration test with 7 entries and page size 3; assert all 7 distinct UIDs are returned when the directory is stable, without asserting ordering or cookie bytes.
5. Design a `GET /users?cursor=...` API without exposing LDAP cookies: describe how the backend manages connections/sessions, TTL, permissions, and cleanup; list drawbacks when many users browse slowly.
6. The directory server restarts after page 2; the application only has cookie `C2`. Design error reporting and DN-based sync recovery without assuming the cookie remains valid.
7. Explain the differences between LDAP `PagedResultsControl`, `SearchControls.setCountLimit`, and SQL `LIMIT/OFFSET`.

## 13. References

- [RFC 2696 — LDAP Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696): control structure, cookie, query consistency requirements, completion, and abandon.
- [Spring LDAP Reference — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): `DirContextProcessor`, paged search, `SingleContextSource`, and same-connection requirement.
- [Spring LDAP API — PagedResultsDirContextProcessor](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/control/PagedResultsDirContextProcessor.html): processor API on Spring LDAP 3.x.
- [Spring LDAP API — PagedResultsControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html): new API starting in Spring LDAP 4.1.
- [Spring LDAP API — SingleContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/SingleContextSource.html): maintaining the same context across multiple operations.
- [Java SE 17 — PagedResultsControl](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/PagedResultsControl.html): creating the JNDI request control.
- [Java SE 17 — PagedResultsResponseControl](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/PagedResultsResponseControl.html): reading the cookie and result size estimate.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories, ODM, and using `LdapTemplate` when features outside repositories are needed.
