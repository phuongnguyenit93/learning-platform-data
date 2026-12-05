# Closing Resources and Handling Early Termination During Pagination

## 1. Stopping Result Reading Is More Than Breaking Out of a Loop

Suppose an application needs to sync 50,000 users from LDAP. Instead of asking the server to return everything at once, the application uses paged results with 500 entries per page:

```text
Search page 1 -> 500 entries + cookie A
Search page 2 -> 500 entries + cookie B
Search page 3 -> 500 entries + cookie C
...
Search page N -> final entries + empty cookie
```

While processing the third page, the user may cancel the task, a deadline may expire, or the service may reach the target count it needed to process. At that point, the application must handle two distinct tasks:

1. **Closing client-side resources:** closing `NamingEnumeration`, `DirContext`/`LdapContext`, streams, and wrappers holding the connection.
2. **Terminating the server-side paged search:** if a cookie was received from the prior page, sending a cancellation request for the paging sequence per RFC 2696 when possible.

These two actions are related but not identical. Closing the enumeration and context frees client resources; it does not automatically prove the server received a request to close the paged-results cursor.

In the **SPRING_DATA_LDAP** module, Spring LDAP `LdapTemplate` manages contexts and enumerations for individual operations. However, paged results carry cookies bound to a `SearchRequest` sequence and usually require holding the same connection across pages. Consequently, the lifecycles of connections, cookies, and stopping points must be designed together.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish closing JNDI resources from canceling a paged-results sequence.
2. Describe the RFC 2696 cookie lifecycle.
3. Explain why pages of the same sequence must share the same LDAP connection.
4. Use `SingleContextSource.doWithSingleContext` to retain a connection across a paging loop.
5. Understand how `LdapTemplate` automatically closes `NamingEnumeration` and contexts after each search.
6. Handle stopping after a complete page and sending a page-size-zero cancellation.
7. Distinguish stopping mid-page while the server is still streaming the current page from stopping between pages.
8. Use try-with-resources for streams or self-managed JNDI resources.
9. Write integration tests for normal completion, early stopping, exceptions, and cleanup.

## 2. Three Lifecycles to Manage

A paged search involves three distinct lifecycles:

| Component | When is it created? | When does it end? | Who is responsible? |
| --- | --- | --- | --- |
| `NamingEnumeration<SearchResult>` | A `SearchRequest` returns results. | Fully iterated or closed by the client. | `LdapTemplate` when using the template API; the application if calling JNDI directly. |
| `DirContext`/`LdapContext` | Borrowed from `ContextSource` or opened via JNDI. | Context is closed or wrapper returns the connection to the pool. | `LdapTemplate`, `SingleContextSource`, or the application depending on how it was opened. |
| Paged-results sequence/cookie | Server receives a `SearchRequest` with a paged-results control. | Empty cookie on the final page, or client sends cancellation with page size 0 and last cookie. | Client must track cookies and end the sequence when stopping early. |

Visualization:

```text
Paged search sequence
    |
    +-- Page 1
    |     +-- NamingEnumeration #1 (close after page)
    |     +-- cookie A
    |
    +-- Page 2
    |     +-- NamingEnumeration #2 (close after page)
    |     +-- cookie B
    |
    +-- Page 3
          +-- NamingEnumeration #3 (close after page)
          +-- cookie C
                    |
                    +-- Continue: send next page with cookie C
                    |
                    +-- Stop: send pageSize=0 with cookie C
```

Each page has its own enumeration. The cookie is the state of the paging sequence—not an enumeration handle and not a context object.

### 2.1. Closing an Enumeration Does Not Clear the Cookie

`NamingEnumeration.close()` finishes reading results for the current search. The RFC 2696 cookie is returned by the server in a response control so the client can request the next page or cancel the sequence.

Therefore:

- Closing the enumeration after finishing a page is normal; the cookie is still used to fetch the next page.
- Closing the context after the entire callback completes releases the client-side connection.
- If stopping after a page while a cookie remains, you can send a `SearchRequest` with page size 0 to notify the server to end the sequence.

Never keep an enumeration open across multiple pages. Nor should you keep a context open indefinitely just because a cookie still exists.

## 3. Which Resources Does `LdapTemplate` Manage?

`LdapTemplate` is designed to reduce common JNDI mistakes: acquiring contexts, iterating `NamingEnumeration`, translating exceptions, and closing resources.

During a search, Spring LDAP executes these steps:

1. Acquire a read-only `DirContext` from `ContextSource`.
2. Call `DirContextProcessor.preProcess` if provided.
3. Send `SearchRequest` and receive `NamingEnumeration`.
4. Iterate results, passing each entry through the callback/mapper.
5. Call `DirContextProcessor.postProcess` to read response controls.
6. Close enumeration and context in a `finally` block.

This applies even if the search or callback throws an exception: cleanup in `finally` still runs.

### 3.1. List-Returning Mapper API

Example:

```java
List<Person> page = ldapTemplate.search(
    base,
    filter,
    searchControls,
    personMapper,
    processor
);
```

`LdapTemplate` iterates and maps entries of the current page into a `List`, invokes `postProcess`, and closes the enumeration/context before returning. With a moderate page size, this makes it convenient to finish processing a page before deciding whether to request the next one.

Advantages for early stopping:

- The current page's cookie has already been captured via `postProcess`.
- The page's enumeration has been fully read and closed.
- The application can process part of the `List` in memory.
- If stopping, the application can send a cancellation with the latest cookie before leaving the connection-pinning scope.

The trade-off is materializing each page as a `List`; choose a page size balancing memory against round trips.

### 3.2. Callback API

`LdapTemplate.search(..., NameClassPairCallbackHandler)` processes each result via a callback without holding the whole page in a `List`:

```java
ldapTemplate.search(
    base,
    filter,
    searchControls,
    callbackHandler,
    processor
);
```

`LdapTemplate` still closes the enumeration/context when the operation ends. However, the callback has no boolean return value to halt enumeration cleanly.

If the callback throws an exception to exit mid-page:

- The current search terminates early.
- `LdapTemplate` still executes cleanup in `finally`.
- The enumeration may be closed before the full response is read.
- `postProcess` may never receive the completed response control / new cookie for that page.

Therefore, when controlled cancellation of a paged sequence is needed, prefer stopping **after a complete page has been read**, rather than throwing an exception mid-enumeration.

### 3.3. Calling JNDI Directly

When calling `DirContext.search` directly, the application must close both enumeration and context:

```java
NamingEnumeration<SearchResult> results = null;
try {
    results = ldapContext.search(base, filter, searchControls);
    while (results.hasMore()) {
        SearchResult result = results.next();
        // Process entry.
    }
} finally {
    if (results != null) {
        results.close();
    }
    ldapContext.close();
}
```

Do not close the context after every page fetch if cookies must stay on the same connection. Inside a paged loop, the context must live across all page requests and close only after the sequence completes or cancellation has been sent.

## 4. The RFC 2696 Cookie

The paged results control has OID:

```text
1.2.840.113556.1.4.319
```

The control carries two fields:

- `size`: number of entries the client requests for the next page; responses may use this field as an estimate of total entries.
- `cookie`: opaque octet string issued by the server to continue or cancel the paging sequence.

The client must never parse cookie contents or fabricate cookies. Cookies are only reused from the most recent response of the corresponding sequence.

### 4.1. Normal Flow

```text
Client                              LDAP server
  |                                      |
  | Search + pageSize=200, cookie=""     |
  |------------------------------------->|
  |                 200 entries          |
  |<-------------------------------------|
  | SearchResultDone + cookie=A          |
  |<-------------------------------------|
  |                                      |
  | Search + pageSize=200, cookie=A      |
  |------------------------------------->|
  |                 200 entries          |
  |<-------------------------------------|
  | SearchResultDone + cookie=B          |
  |<-------------------------------------|
  |                                      |
  | Search + pageSize=200, cookie=B      |
  |------------------------------------->|
  |                 35 entries           |
  |<-------------------------------------|
  | SearchResultDone + cookie=""         |
  |<-------------------------------------|
  |                                      |
  | Sequence completed                   |
```

An empty cookie in the final response indicates no more pages remain. Never rely on the estimated total to conclude data is exhausted: the server can return an estimate of `0` if it cannot estimate.

### 4.2. Early-Termination Flow

If the application has processed enough data after the second page, the client should send a `SearchRequest` with identical search parameters but a control containing `pageSize=0` and the last cookie:

```text
Client                              LDAP server
  |                                      |
  | Page 1 -> cookie=A                   |
  | Page 2 -> cookie=B                   |
  |                                      |
  | Stop requested                       |
  |                                      |
  | Search + pageSize=0, cookie=B        |
  |------------------------------------->|
  | SearchResultDone                     |
  |<-------------------------------------|
  |                                      |
  | Paged-results sequence abandoned     |
```

RFC 2696 specifies canceling a sequence via page size `0` and the last cookie returned by the server. This is a **cursor-canceling `SearchRequest`**, not an LDAP `Abandon` operation on an in-flight request.

### 4.3. Never Use Stale Cookies

When the server returns a new cookie:

- Use only the latest cookie for the next page.
- Never save and reuse cookies from earlier pages.
- Never transfer a cookie to another query, filter, base DN, or bind identity.
- Never assume a cookie can continue after a connection is replaced.

Cookies are opaque data bound to server-managed sequence state. Never put cookies into public logs or use them as durable pagination tokens for HTTP clients without a dedicated state/connection management layer.

## 5. Why Must Pages Share One Connection?

By default, Spring LDAP closes the context after each `LdapTemplate` call. In paged results, the server may tie cookie state to the connection; therefore, `SearchRequest` calls in the same sequence must traverse the same underlying LDAP connection.

Spring LDAP offers two common approaches:

1. `SingleContextSource.doWithSingleContext(...)`: holds one context for the sequence of operations inside the callback and disposes of it when the callback ends.
2. `ContextSourceTransactionManager` paired with `TransactionAwareContextSourceProxy`: retains a context within a transaction scope.

For a sequential paging job, `SingleContextSource` is usually clearer and bounds connection lifetime explicitly.

### 5.1. Do Not Create a New Processor per Page

The processor holds request/response control state and the cookie. Reuse the same `PagedResultsControlExchangeDirContextProcessor` throughout the loop.

Do not write:

```java
while (more) {
    // Wrong: a new processor lacks the cookie from the previous page.
    PagedResultsControlExchangeDirContextProcessor processor =
        new PagedResultsControlExchangeDirContextProcessor(PAGE_SIZE);
    // ...
}
```

Instantiate the processor once before the loop and let `postProcess` update the exchange after each page response.

### 5.2. Do Not Issue Page Requests in Parallel

A sequence has sequential cookies:

```text
Page 1 -> cookie A -> Page 2 -> cookie B -> Page 3
```

Do not send page 2 and page 3 concurrently using the same cookie A. The server may only allow continuing with the latest cookie, and reusing an older cookie has undefined behavior under the RFC.

## 6. Paging with Spring LDAP 4.1+

Spring LDAP 4.1 introduced `PagedResultsControlExchangeDirContextProcessor`. This API uses `ControlExchange` to manage request/response controls and exposes `hasMore()`.

The following example collects all usernames, fetching one page at a time:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.support.SingleContextSource;

public List<String> readAllNames() {
    int pageSize = 200;
    String base = "ou=people";
    String filter = "(objectClass=inetOrgPerson)";

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setReturningAttributes(new String[] {"cn"});

    return SingleContextSource.doWithSingleContext(
        contextSource,
        operations -> {
            List<String> allNames = new ArrayList<>();
            PagedResultsControlExchangeDirContextProcessor processor =
                new PagedResultsControlExchangeDirContextProcessor(pageSize);

            do {
                List<String> page = operations.search(
                    base,
                    filter,
                    controls,
                    attrs -> (String) attrs.get("cn").get(),
                    processor
                );
                allNames.addAll(page);
            } while (processor.hasMore());

            return allNames;
        }
    );
}
```

Key observations:

- `SingleContextSource.doWithSingleContext` holds the connection throughout the callback.
- `processor` is created once and reused across every page.
- `operations.search` reads one full page and returns a `List`.
- `LdapTemplate` closes the enumeration after each page.
- `processor.hasMore()` checks the response cookie, not the returned entry count.
- When the callback ends, `SingleContextSource` disposes of the underlying context.

Collecting all results into a `List` is appropriate only when the dataset fits comfortably in memory. For large datasets, process/stream each page to a sink instead of accumulating everything in one `List`.

## 7. Stopping After a Page and Canceling the Sequence Properly

This pattern fits when the application knows it wants to stop after receiving a complete page:

1. Send `SearchRequest` for the current page.
2. Read the entire page and let `LdapTemplate` invoke `postProcess`.
3. Process entries in the page's `List`.
4. If the stop condition is met and the processor still has a cookie, send cancellation with page size `0`.
5. Exit the callback; `SingleContextSource` closes the underlying context.

Crucially, the cookie must be the latest cookie from the response of a completed page.

### 7.1. Example: Stopping After a Target Entry Count

Suppose a service needs to process at most 350 people. Page size is 200; during the second page, the application reaches 350 people and does not want to request page three:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;

import javax.naming.directory.SearchControls;
import javax.naming.ldap.PagedResultsResponseControl;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.support.SingleContextSource;

public List<Person> readUntil(
        Predicate<Person> shouldContinue,
        int pageSize) {

    String base = "ou=people";
    String filter = "(objectClass=inetOrgPerson)";

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setReturningAttributes(
        new String[] {"uid", "cn", "mail"}
    );

    return SingleContextSource.doWithSingleContext(
        contextSource,
        operations -> {
            List<Person> processed = new ArrayList<>();
            PagedResultsControlExchangeDirContextProcessor processor =
                new PagedResultsControlExchangeDirContextProcessor(pageSize);

            do {
                List<Person> page = operations.search(
                    base,
                    filter,
                    controls,
                    personMapper,
                    processor
                );

                // Page has been read completely; now decide whether to stop.
                for (Person person : page) {
                    if (!shouldContinue.test(person)) {
                        cancelIfMore(
                            operations,
                            base,
                            filter,
                            controls,
                            processor
                        );
                        return processed;
                    }
                    processed.add(person);
                }
            } while (processor.hasMore());

            return processed;
        }
    );
}
```

Here, the predicate returns `false` when the current entry should stop processing. The LDAP page was completely read before the predicate ran, so the processor already holds that page's response control/cookie. If more pages remain, the helper sends the cancellation request.

### 7.2. Retrieving the Last Cookie from the Processor

In Spring LDAP 4.1+, the processor uses `ControlExchange`. The response control holds the cookie:

```java
private byte[] lastCookie(
        PagedResultsControlExchangeDirContextProcessor processor) {

    PagedResultsResponseControl response =
        processor.getExchange().getResponse();

    return response == null ? null : response.getCookie();
}
```

The cookie may be `null` or empty when no more pages remain. Never decode, parse, or alter the cookie byte array.

### 7.3. Sending Page-Size-Zero Cancellation on the Same Connection

Spring LDAP 4.1+ provides the processor to advance pages, while sequence cancellation can be sent directly via the JNDI control:

```java
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

import javax.naming.NamingEnumeration;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import javax.naming.ldap.Control;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.PagedResultsControl;

private void cancelIfMore(
        LdapOperations operations,
        String base,
        String filter,
        SearchControls searchControls,
        PagedResultsControlExchangeDirContextProcessor processor) {

    if (!processor.hasMore()) {
        return;
    }

    byte[] cookie = lastCookie(processor);
    if (cookie == null || cookie.length == 0) {
        return;
    }
    boolean critical = processor.getExchange().getRequest().isCritical();

    operations.executeReadOnly(context -> {
        if (!(context instanceof LdapContext)) {
            throw new IllegalStateException(
                "Paging controls require an LdapContext"
            );
        }

        LdapContext ldapContext = (LdapContext) context;
        List<Control> requestControls = new ArrayList<>();
        Control[] currentControls = ldapContext.getRequestControls();

        // Preserve other controls; replace paged-results control with size=0.
        if (currentControls != null) {
            for (Control control : currentControls) {
                if (!PagedResultsControl.OID.equals(control.getID())) {
                    requestControls.add(control);
                }
            }
        }

        try {
            requestControls.add(
                new PagedResultsControl(
                    0,
                    cookie,
                    critical
                )
            );
        } catch (IOException ex) {
            throw new IllegalStateException(
                "Cannot encode paged-results cancellation control",
                ex
            );
        }

        ldapContext.setRequestControls(
            requestControls.toArray(new Control[0])
        );

        NamingEnumeration<SearchResult> cancellationResponse = null;
        try {
            // Base, filter, and SearchControls must match the search sequence.
            cancellationResponse = ldapContext.search(
                base,
                filter,
                searchControls
            );

            // Read until SearchResultDone so the cancellation request completes.
            while (cancellationResponse.hasMore()) {
                cancellationResponse.next();
            }
        } finally {
            if (cancellationResponse != null) {
                cancellationResponse.close();
            }
        }

        return null;
    });
}
```

Requirements for this example:

- `ContextSource` must provide an `LdapContext`; typically use `LdapContextSource` when working with LDAP controls.
- The cancel helper runs inside the `SingleContextSource` callback, so the context is still the connection used for earlier pages.
- Base DN, filter, and `SearchControls` must match the original paging request; only the paged-results control's page size and cookie change.
- Any other request controls are preserved. If the application uses sorting or other controls, retain them per the sequence rules.
- Cancellation must finish before the `SingleContextSource` callback exits.

JNDI `PagedResultsControl` allows page size `0` with the last cookie to cancel the sequence. If the server rejects the control or returns an error, log the cleanup failure; when the callback ends, `SingleContextSource` still closes the client context.

### 7.4. API Differences Between Spring LDAP 3.x and 4.1+

The main examples in this lesson use the newer API:

- Spring LDAP 4.1+: `PagedResultsControlExchangeDirContextProcessor` and `processor.getExchange().getResponse().getCookie()`.
- Spring LDAP 3.3.x: `PagedResultsDirContextProcessor` and the `PagedResultsCookie` wrapper.

Example initializing the processor in Spring LDAP 3.3.x:

```java
PagedResultsDirContextProcessor processor =
    new PagedResultsDirContextProcessor(pageSize);

// After a completed page search:
PagedResultsCookie cookieHolder = processor.getCookie();
byte[] cookie = cookieHolder == null
    ? null
    : cookieHolder.getCookie();
```

`PagedResultsDirContextProcessor` and `PagedResultsCookie` are marked deprecated in Spring LDAP 4.1+ in favor of the `ControlExchange` API. Never mix 3.x processors with 4.x exchange APIs; match the Spring LDAP version resolved by Spring Boot dependency management.

### 7.5. Distinguishing Cancellation from Merely Closing the Connection

| Action | Effect |
| --- | --- |
| Close `NamingEnumeration` | Stops reading results from the current search. |
| Close `LdapContext` | Closes the client-side connection. |
| Send `pageSize=0` + last cookie | Notifies the server to cancel the paged-results sequence. |
| Send no further pages and wait for server timeout | Stops the client; server eventually frees state per its implementation/timeout. |

If you already hold the latest cookie and the connection is still usable, prefer sending an explicit cancellation. If the connection was lost or no valid cookie exists, reliable cancellation is impossible; close client resources and let the server expire its state.

## 8. Stopping Mid-Page vs. Stopping Between Pages

This is the most important boundary in early termination.

### 8.1. Stopping Between Pages

Once the current page's `SearchRequest` finishes:

- `LdapTemplate` has finished iterating the enumeration.
- `postProcess` has read the response control.
- The latest cookie is available.
- The application can cleanly decide to continue or send cancellation.

This is the safest and easiest point to stop.

### 8.2. Stopping Before the Page Enumeration Finishes

If a callback throws an exception while processing entry 20 out of a page size of 200:

- The current `SearchRequest` may not have received `SearchResultDone` yet.
- The page's response control may not be ready.
- The sequence's latest known cookie may still be from the previous page.
- Closing the enumeration may cause the provider to abandon the in-flight search request.

RFC 2696 warns that issuing an LDAP `Abandon` operation on an in-flight paged search request may invalidate the cookie. Therefore, do not grab the stale cookie and assume you can cancel the current sequence as if the page had completed.

If you must process entry-by-entry via a callback yet still want clean sequence cancellation:

1. When the stop condition is met, set a stop flag.
2. Skip business processing for the remaining entries on the page.
3. Keep reading/discarding the remaining entries so the current search completes.
4. Let the processor capture the response control/cookie.
5. After the search returns, send the page-size-zero cancellation with the new cookie.

With this technique, the callback does not abort enumeration mid-stream; it only halts business processing. If draining the page is impossible, treat the current request as abandoned, close the connection, and do not reuse the cookie as a guaranteed-valid cursor.

### 8.3. Why Not Throw a Sentinel Exception to Break Out of a Callback?

This pattern can abort a normal callback:

```java
throw new StopSearchException();
```

`LdapTemplate` still runs `finally` and closes the enumeration/context. In a paged search, however, exiting mid-page can prevent the response control from arriving. A sentinel exception is not the RFC 2696 mechanism for canceling a paged-results sequence.

Use this only if you accept abandoning the active sequence and do not need to send a page-size-zero cancellation with the current cookie. With stateful paging, prefer stopping at page boundaries.

## 9. Streams and Try-with-Resources

Spring LDAP provides APIs returning Java `Stream`s for certain searches; Spring Data repositories can also declare `Stream`-returning methods where supported by the module/version.

A `Stream` can hold underlying resources. Always close the stream after use, even when a terminal operation stops early:

```java
try (var stream = ldapTemplate.searchForStream(
        query,
        personMapper)) {

    stream
        .limit(100)
        .forEach(this::process);
}
```

Try-with-resources invokes `close` when:

- The stream is fully consumed.
- A terminal operation throws an exception.
- `limit` or `findFirst` stops processing early.

However, closing a `Stream` is not automatically equivalent to RFC 2696's page-size-zero cancellation. If a `Stream` reads from a `SearchRequest` with a paged-results control, you must still understand how the processor/cookie is managed and how the server sequence is terminated.

### 9.1. A Stream Is Not Automatically Server-Side Paging

The `Stream` API represents results for sequential processing. The paged-results control is a protocol mechanism for the server to split `SearchResult` items into multiple pages. They are distinct concepts:

- A `Stream` may merely be a view over an already-materialized result set.
- A paging control asks the server to return one page at a time and expects the client to send cookies for subsequent pages.
- `limit(100)` short-circuits the `Stream` pipeline; it does not automatically issue a `SearchRequest` with page size `0`.

When you need strict control over how many entries are fetched from the server, use the paged-results control and manage cookies explicitly.

### 9.2. `LdapClient`

`LdapClient` provides a `Stream`-oriented search API in newer Spring LDAP versions. Always wrap the returned `Stream` in try-with-resources. When combining with paged controls or custom controls, verify version/API processor support and enforce connection affinity just as with `LdapTemplate`.

Never let a `Stream` escape the connection/transaction scope that created it. Never return a `Stream` tied to an LDAP context to a controller for serialization after the service method returns.

## 10. Transaction-Aware Connections

Instead of `SingleContextSource`, an application can configure:

- `ContextSourceTransactionManager`.
- `TransactionAwareContextSourceProxy` wrapping `ContextSource`.
- `LdapTemplate` using that proxy.

Page requests executing inside the same transaction/context scope can share a connection. However, Spring LDAP's transaction support mainly manages connection/context reuse; it does not turn LDAP paging into a data transaction capable of rolling back `SearchRequest` calls.

If using transactions:

- Keep the entire page loop within the same transaction boundary.
- Never hold a transaction open while waiting on users or calling slow HTTP services.
- Never let cookies escape the connection scope if the server requires connection affinity.
- Ensure the transaction closes even if page processing throws an exception.

For potentially long-running batch jobs, `SingleContextSource.doWithSingleContext` usually expresses the connection retention scope more clearly than a prolonged business transaction.

## 11. Error Cases and Cleanup

| Situation | Resource/cookie state | How to handle |
| --- | --- | --- |
| Page search succeeds, cookie remains | Enumeration closed; connection still open inside `SingleContextSource` | Fetch next page or send cancellation. |
| Final page, empty cookie | Sequence complete | Do not send cancellation; exit callback and close connection. |
| Consumer requests stop after page is read | Latest cookie available | Send page-size-zero cancellation, then close context. |
| Mapper throws exception mid-page | Current page's response control may be missing | `LdapTemplate` cleans up; do not assume a new cookie arrived. Close context as callback exits. |
| Network timeout before response | Page state may be indeterminate | Never blindly retry the old cookie; close connection/sequence and restart if business rules allow. |
| Cancellation request fails | Client must still close context | Log cleanup failure; stop using cookie. |
| Server lacks paged-results support | May return `unsupportedCriticalExtension` if critical; if non-critical may be ignored | Catch in capability/integration tests; use a bounded fallback. |
| Connection replaced between pages | Cookie may become unusable | Start a new sequence; never reuse cookie on a different connection. |
| Search canceled via LDAP `Abandon` | Cookie may be invalidated | Never reuse cookie; treat sequence as terminated. |

### 11.1. Never Retry Infinitely with the Same Cookie

Cookies are not integer offsets and cannot compute subsequent pages. If the server rejects a cookie or the connection is replaced:

- Never modify the byte array.
- Never roll back to an earlier cookie.
- Never increment a page index assuming a matching number of entries can be skipped.
- Start a fresh paged sequence with an empty cookie, if re-reading is acceptable.
- Use business checkpoints (e.g., last processed stable ID or watermark) to avoid duplicate processing upon restart.

RFC 2696 also notes that if the result set mutates during paging, clients may receive an entry multiple times or miss entries. Paged results are not a consistent transactional snapshot of the directory.

### 11.2. Cleanup Must Not Mask the Original Exception

When a mapper/consumer throws an exception, cancellation might also fail. Do not let a cleanup error mask the primary processing failure:

```java
RuntimeException primaryFailure = null;
try {
    processPages();
} catch (RuntimeException ex) {
    primaryFailure = ex;
    throw ex;
} finally {
    try {
        cancelIfNeeded();
    } catch (RuntimeException cleanupFailure) {
        if (primaryFailure != null) {
            primaryFailure.addSuppressed(cleanupFailure);
        } else {
            throw cleanupFailure;
        }
    }
}
```

This is a conceptual pattern for application-managed cleanup. Where `LdapTemplate` already closes contexts/enumerations, do not manually close the same resource twice. Keep primary processing errors distinct from cancellation errors.

## 12. Resource Limits and Rate Control

Paged results throttle how many entries the server sends per response, but do not automatically bound the entire job.

Configure:

- Page size suited to RAM and attribute sizes.
- `SearchControls` count limit / time limit per use case.
- Provider connect/read timeouts.
- Job-level max pages or max entries.
- Overall deadline and application-level cancellation tokens.
- Max concurrent paged sequences per worker.
- Backpressure when downstream processing is slow.

Larger page sizes reduce round trips but increase memory and per-page processing time. Smaller page sizes reduce payload per call but increase request counts and may hold server-side cursors open longer.

Do not confuse:

| Parameter | Meaning |
| --- | --- |
| Page size | Entries the server returns in one response under the paged-results control. |
| `SearchControls` `countLimit` | JNDI result count limit for a single `SearchRequest`. |
| `SearchControls` `timeLimit` | Time the server is allowed to spend on a single `SearchRequest`. |
| Job deadline | Business time limit for the entire paging loop. |

A `countLimit` smaller than `pageSize` or a server size limit can terminate the search under its own rules; inspect response/result codes rather than treating it as a normal completed page.

## 13. Integration Tests for Paging and Early Termination

Unit tests can mock processors/callbacks to test stopping logic, but only integration tests verify server-issued cookies, connection affinity, and page-size-zero cancellation.

### 13.1. Test Fixture

Create a test LDAP directory with a base DN and at least a few hundred entries so page size is smaller than total entries. For example:

```text
Base: ou=people,dc=example,dc=org
Entries: uid=user-0001 ... uid=user-0250
Page size: 50
Expected pages: 5
```

Tests must run against an LDAP server supporting RFC 2696. Never assume every embedded server or mock context supports the paged-results control.

### 13.2. Testing Full Page Completion

```java
@Test
void readsAllPagesAndStopsWhenCookieIsEmpty() {
    List<Person> people = service.readAllPeople();

    assertThat(people).hasSize(250);
    assertThat(people)
        .extracting(Person::getUid)
        .doesNotHaveDuplicates();
}
```

This test checks count, duplicates, and termination. Never rely solely on result-size estimates in assertions because servers may omit exact estimates.

### 13.3. Testing Early Stop After Partial Results

```java
import java.util.concurrent.atomic.AtomicInteger;

@Test
void stopsAfterRequestedCountAndCancelsRemainingPages() {
    AtomicInteger processed = new AtomicInteger();

    List<Person> result = service.readUntil(person ->
        processed.incrementAndGet() <= 75
    , 50);

    assertThat(result).hasSize(75);
    assertThat(processed.get()).isEqualTo(76);
}
```

In this example, the predicate is called once more for the entry that flips the stop condition to `false`; adjust the service contract if different predicate counting is desired. The key integration check is that the server returned a cookie after page two and the client sent cancellation before the connection scope closed.

### 13.4. Verifying the Cancellation Control

When you need to verify the cancel request was actually transmitted:

1. Use a test LDAP server capable of recording controls or enable protocol tracing.
2. Run paging with a small page size.
3. Stop after a non-final page.
4. Assert the next request carries paged-results control OID `1.2.840.113556.1.4.319`, size `0`, and the last cookie.
5. Verify the service closes the context when the callback ends.

Never log real cookies in application logs; tests can assert size/value via a test fixture or inspect controls in the server test harness.

### 13.5. Testing Exceptions During Page Processing

Create a consumer that throws an exception after a page loads:

- Verify the original exception is propagated.
- Verify `SingleContextSource` exits and closes the connection.
- If a cookie existed and cleanup cancellation is configured, verify cancellation was attempted.
- If the exception occurred while `SearchRequest` was still incomplete, do not require the test to reuse that request's cookie.

## 14. Test Matrix

| Case | Expected outcome |
| --- | --- |
| Zero entries | Search completes; final cookie empty or no more pages. |
| Fewer entries than page size | One page; `processor.hasMore` false. |
| Multiple pages | Uses same connection and same processor; reads exact expected entry count. |
| Stop after a complete page | Page-size-zero cancellation uses latest cookie. |
| Stop after part of page `List` | Page was completely downloaded; cancellation still uses the page's response cookie. |
| Callback throws mid-enumeration | Enumeration/context cleaned up; do not assume current cookie is valid. |
| Cancellation request fails | Context still closes; cleanup failure logged. |
| Connection drops between pages | Cookie not reused on a new connection. |
| Server lacks control support | Detected via error/capability test; never silently assumed paging worked. |
| Result set mutates during paging | Acknowledge RFC duplicate/missing possibility; reconcile if business rules require. |

## 15. Common Errors

| Symptom | Cause | How to fix |
| --- | --- | --- |
| Page two fails even though cookie looks valid | Connection differs from the connection that received the cookie. | Pin the same connection via `SingleContextSource` or a transaction-aware proxy. |
| First page data repeats | Processor recreated on every iteration or cookie not retained. | Reuse a single processor across the sequence. |
| Stopped early but server still holds cursor | Only closed enumeration/context without sending page-size-zero cancellation. | Use the last cookie to cancel the sequence when possible. |
| Cookie is null yet code calls cancellation | Reached final page or response control lacked a cookie. | Cancel only when `processor.hasMore` and cookie is non-empty. |
| Cancellation returns an error | Stale cookie, changed request parameters, or lost connection. | Use latest cookie, identical search parameters, and the same connection. |
| Callback break loses the cookie | Enumeration closed before `SearchResultDone`. | Stop at page boundaries or drain the remainder of the page. |
| Context closed mid-paging | `LdapTemplate` uses a fresh context per page. | Wrap the entire loop in `SingleContextSource`. |
| Server returns fewer than page size | Either final page or server size/time limit. | Check cookie and LDAP result code, not just entry count. |
| Estimated total is 0 | Server did not provide an estimate. | Rely on cookie/`hasMore` to tell if more pages exist. |
| Mock tests pass but production fails | Mocks do not simulate connection affinity/control responses. | Run integration tests against an RFC 2696-capable server. |

## 16. Implementation Checklist

- [ ] Use a server supporting the paged-results control.
- [ ] Use `LdapContextSource` when working with LDAPv3 controls.
- [ ] Use the same connection for every request in a paged sequence.
- [ ] Reuse a single `PagedResults` processor across the loop.
- [ ] Use only the latest cookie from a completed response.
- [ ] Never parse or fabricate cookies.
- [ ] Let `LdapTemplate` manage enumerations/contexts when using template APIs.
- [ ] Close `Stream`s via try-with-resources when an API returns a `Stream`.
- [ ] When stopping early, prefer stopping after a complete page.
- [ ] If a cookie remains, send `pageSize=0` with the last cookie to cancel the sequence.
- [ ] Keep base, filter, `SearchControls`, and other controls identical when sending cancellation.
- [ ] Do not use LDAP `Abandon` as the default substitute for page-size-zero cancellation.
- [ ] If the connection is lost or no valid cookie exists, do not reuse cookies.
- [ ] Close the context at the end of the `SingleContextSource` callback or transaction scope.
- [ ] Maintain integration tests covering full paging, early stop, exceptions, and cancellation.

## 17. Practice Exercises

1. Diagram the lifecycle of a `NamingEnumeration` within one page and a cookie across the full paged sequence.
2. Explain why `LdapTemplate` can close contexts after each search yet paged results still require keeping the connection.
3. Write a paging loop using `PagedResultsControlExchangeDirContextProcessor` and `SingleContextSource`.
4. Add a stop condition after 75 entries when page size is 50. Why should you stop after receiving the full second page?
5. Write a helper that sends `PagedResultsControl` with page size `0` and the last cookie.
6. Why can't you use page one's cookie after the server has returned page two's cookie?
7. What happens if a callback throws an exception on entry 10 of a page size 100?
8. Compare closing `NamingEnumeration`, closing `LdapContext`, and canceling a sequence via a page-size-zero control.
9. Design a test verifying connection affinity between two pages.
10. A job times out while a `SearchRequest` is running and before `SearchResultDone` arrives. Can any cookie be considered valid? Outline a recovery strategy.
11. Why doesn't a result-size estimate of 0 mean the search has zero entries?
12. When should you use a transaction-aware proxy instead of `SingleContextSource`?

## 18. References

- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): cookie lifecycle, page size, continuation, and sequence cancellation.
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): `DirContextProcessor`, paged search, `SingleContextSource`, and connection affinity.
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): search callbacks, mappers, processors, and context/enumeration cleanup.
- [Spring LDAP API — PagedResultsControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html): processor for paged-results control in Spring LDAP 4.1+.
- [Spring LDAP API — PagedResultsControlExchange](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchange.html): request/response control exchange and response cookie.
- [Spring LDAP 3.3 API — PagedResultsDirContextProcessor](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/control/PagedResultsDirContextProcessor.html): paged-results processor used in Spring LDAP 3.x.
- [Spring LDAP 3.3 API — PagedResultsCookie](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/control/PagedResultsCookie.html): cookie wrapper in the legacy API.
- [Spring LDAP API — SingleContextSource](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/SingleContextSource.html): retaining one connection across multiple `LdapOperations`.
- [Oracle Java SE — PagedResultsControl](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/PagedResultsControl.html): JNDI control and page size `0` constructor to cancel a sequence.
- [Oracle Java SE — NamingEnumeration](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/NamingEnumeration.html): closing enumerations.
- [Spring Data — Streaming Query Results](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html): closing `Stream`s via `close` or try-with-resources.
