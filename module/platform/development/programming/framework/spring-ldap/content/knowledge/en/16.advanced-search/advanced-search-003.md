# Streaming Large Results Instead of Collecting Everything Into a List

When an LDAP query returns only a few users, calling `LdapTemplate.search(...)` and receiving a `List<User>` is simple and convenient. However, if an application needs to scan hundreds of thousands of entries for auditing, exporting reports, reconciling data, or syncing to another system, **keeping the entire result set in memory** can bloat the heap, lengthen processing time, and trigger `OutOfMemoryError`. In Spring LDAP, you can process each result as soon as a callback is invoked, and combine that with **server-side LDAP pagination** when the entry count exceeds a single search's limit.

This lesson belongs to the **Advanced Search** section of the Spring LDAP module, focusing on choosing between a `List` and a callback, query lifecycles, memory control, and safe handling of large result sets. The examples assume `ContextSource` uses base DN `dc=example,dc=org` with a TLS-protected connection; hostnames and data are illustrative only.

After this lesson, you will be able to:

- Explain why receiving all results as a `List` can consume substantial memory.
- Use `LdapTemplate` callbacks or JNDI `NamingEnumeration` to process entries one by one.
- Distinguish **application-side streaming** from server-side **LDAP paged results**.
- Limit returned attributes, search scope, duration, and work inside callbacks.
- Handle mid-scan errors, incomplete results, concurrent changes, and progress tracking when scanning a large LDAP tree.

## 1. When Does a `List` Become a Problem?

Consider an application listing all users under `ou=people`:

```java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQueryBuilder;

// Assume ldapTemplate is already configured.
List<String> uids = ldapTemplate.search(
        LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson"),
        (AttributesMapper<String>) attrs ->
                (String) attrs.get("uid").get());

System.out.println("UID count: " + uids.size());
```

This is reasonable when the result set is small and business logic needs the full list after the search finishes. However, each `String`, mapped object, and `List` element consumes memory. Replacing `String` with a user object containing dozens of fields increases that cost further.

| Criterion | Collecting `List<T>` | Processing entry-by-entry with a callback |
| --- | --- | --- |
| Data retained on the app side | All mapped results before returning | Only the current entry and small state, if the callback does not accumulate |
| Result memory footprint | Typically grows with entry count `O(n)` | Can stay near `O(1)` relative to entry count, plus provider and sink buffers |
| When processing begins | Usually after the full `List` is built | Immediately as the provider yields each result |
| Best suited for | Bounded search screens, small lists, computations requiring the whole set | Data exports, audits, sync jobs, totals, sequential processing |
| Mid-stream error handling | The search call may fail before returning the list | Some entries may already have been delivered to the sink before the error |
| Server size/time limits | Still enforced | Still enforced; callbacks do not remove server limits |

**Streaming here means *consuming results entry by entry***. Do not assume it guarantees zero buffering in the JVM. The LDAP provider, transport layer, server, and destination sink may still buffer some entries in memory. In particular, callbacks **do not automatically paginate** and **do not guarantee retrieving an entire subtree**.

### Visualizing the Data Path

```text
Collecting a List:
LDAP server → LDAP provider → mapper → List holding N items → processing

Using a callback:
LDAP server → LDAP provider → callback → process/write each entry
                                       └─ retain only required state
```

If the callback itself calls `list.add(result)` for every entry, the memory-saving benefit is largely lost. For true stream-style processing, the **sink** (destination) must consume, aggregate, or write results without unbounded accumulation.

## 2. Streaming With an `LdapTemplate` Callback

Spring LDAP provides `search` overloads accepting a **`NameClassPairCallbackHandler`**. Unlike `AttributesMapper<T>`, which typically builds a list, the handler is invoked for each result so the application can perform work in place.

The example below passes a `Consumer<String>` to process UIDs as soon as they are found. It **does not retain a `List` of UIDs**:

```java
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Consumer;

import javax.naming.Name;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.NameClassPairCallbackHandler;
import org.springframework.ldap.support.LdapNameBuilder;

public final class UserEntryStreamer {
    private final LdapTemplate ldapTemplate;

    public UserEntryStreamer(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public long forEachUid(Consumer<String> sink) {
        Name base = LdapNameBuilder.newInstance("ou=people").build();

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] { "uid" });
        controls.setReturningObjFlag(false);
        controls.setCountLimit(0);   // Do not set a client-side count limit.
        controls.setTimeLimit(15_000); // Client-side search time limit.

        AtomicLong visited = new AtomicLong();

        ldapTemplate.search(
                base,
                "(&(objectClass=inetOrgPerson)(uid=*))",
                controls,
                (NameClassPairCallbackHandler) pair -> {
                    // For normal LDAP search results, pair is a SearchResult.
                    SearchResult result = (SearchResult) pair;
                    visited.incrementAndGet();

                    Attribute uidAttr = result.getAttributes().get("uid");
                    if (uidAttr == null) {
                        return;
                    }

                    try {
                        Object value = uidAttr.get();
                        if (value instanceof String) {
                            sink.accept((String) value);
                        }
                    } catch (NamingException ex) {
                        throw new IllegalStateException(
                                "Failed to read UID from LDAP result", ex);
                    }
                });

        return visited.get();
    }
}
```

It can be used as follows:

```java
UserEntryStreamer streamer = new UserEntryStreamer(ldapTemplate);

// Printing results for a learning example; in production write to a
// controlled sink and avoid logging identifying data unnecessarily.
long visited = streamer.forEachUid(uid ->
        System.out.println("UID: " + uid));

System.out.println("Entries passed through callback: " + visited);
```

In real systems, the sink might write rows to a CSV file, push small batches to a target system, or update counters. Avoid passing a sink that stores every UID in an `ArrayList` when the goal is bounding memory.

### Key Points About This Example

1. `ContextSource` already has base `dc=example,dc=org`, so `"ou=people"` is a **relative** DN.
2. `SearchControls.SUBTREE_SCOPE` searches the whole branch, including the base entry. The filter selects `inetOrgPerson` entries that have a `uid`.
3. `setReturningAttributes(new String[]{"uid"})` reduces the data loaded and converted into Java objects. It does not change read permissions or schema.
4. `setReturningObjFlag(false)` avoids requesting bound objects under JNDI semantics when not needed.
5. `setCountLimit(0)` means no **client-specified count limit**; **the server may still enforce its own limit**.
6. `setTimeLimit(15_000)` requests a search time limit via the JNDI API. For large datasets, pick an appropriate value and use paging; never use an overly low timeout and interpret incomplete results as success.
7. `visited` is a small counter, not the full result set. It only reflects **entries passed to the callback**, not necessarily the total number of entries existing in LDAP.
8. `LdapTemplate` normally manages context and enumeration resources within the call. The handler should finish quickly and never keep references to `SearchResult` after the operation completes.

**Note:** This is an **unpaged** search. On a directory server capped at 1,000 returned entries or bounded search duration, the callback can only process the entries the server actually returns; upon `sizeLimitExceeded` or `timeLimitExceeded`, treat the scan as **incomplete**.

### Choosing a Mapper or Callback Based on Needs

- Use `AttributesMapper<T>` or `ContextMapper<T>` returning `List<T>` when you genuinely need a small result set for further manipulation.
- Use `NameClassPairCallbackHandler` when you want sequential processing without retaining all objects.
- For reliable large-scale processing, combine callbacks with **narrow scope, minimal attributes, paging, error handling, and bounded-capacity sinks**.

## 3. JNDI `NamingEnumeration` Also Supports Sequential Processing

Underneath Spring LDAP lies JNDI. When working directly with `DirContext.search(...)`, the result is a `NamingEnumeration<SearchResult>`. The application can iterate entry by entry instead of materializing everything into a list:

```java
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public final class JndiStreamingExample {
    public static void walk(DirContext ctx) throws NamingException {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] { "uid", "cn" });

        // Assume ctx has base dc=example,dc=org.
        NamingEnumeration<SearchResult> results = ctx.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                controls);

        try {
            while (results.hasMore()) {
                SearchResult result = results.next();
                // Process this entry immediately; do not add to an unbounded List.
                System.out.println(result.getName());
            }
        } finally {
            results.close();
        }
    }
}
```

**Two separate resource responsibilities:**

- `results.close()` releases the enumeration's resources after iteration, even if an exception occurs.
- If the application created the `DirContext` itself, it must also call `ctx.close()` in the outer lifecycle. `DirContext` is not `AutoCloseable`.

The fact that `NamingEnumeration` exposes `hasMore()` and `next()` does not imply the server sends one entry at a time immediately or performs no buffering: delivery scheduling depends on the provider, network settings, and server.

### Dynamic Filters Must Be Handled Safely

When `uid`, `departmentNumber`, or other values come from input, never concatenate them directly into an LDAP filter:

```java
// Avoid: input containing *, (, ), \, or NUL
// can be interpreted as LDAP filter syntax.
String unsafeFilter = "(uid=" + userInput + ")";
```

With JNDI, use the parameterized overload:

```java
NamingEnumeration<SearchResult> results = ctx.search(
        "ou=people",
        "(&(objectClass=inetOrgPerson)(uid={0}))",
        new Object[] { userInput },
        controls);
```

In Spring LDAP, use `LdapQueryBuilder` or Spring LDAP's filter builders to escape properly for **filter context**. `Rdn.escapeValue(...)` escapes **DNs/RDNs**, and does not replace filter escaping.

## 4. Streaming and Pagination Are Two Different Problems

A directory server typically enforces a **size limit** or **time limit** on searches. Even if the application keeps only one entry in RAM, the server can still reject or truncate delivery past a threshold.

Distinguish clearly:

| Capability | What problem does it solve? | What does it NOT solve automatically? |
| --- | --- | --- |
| Callback/`NamingEnumeration` | Limits result objects accumulated in application memory | Limits on how many entries the server allows returning |
| `setReturningAttributes` | Reduces the size of each result | Entry count limits, round-trip count |
| `SUBTREE_SCOPE` / `ONELEVEL_SCOPE` | Chooses the scope of examined entries | Search cost when the scope is too broad |
| **Paged Results Control** | Requests the server to return a search across pages | Consistent snapshot guarantees if the tree changes |
| Small-batch sink | Reduces per-entry I/O overhead with bounded buffering | Partial batch failures, rollback capability |
| Server-side sorting | When supported, sorts according to server rules | Does not replace paging or sink memory limits |

### Example: A Callback Is Not Enough When the Server Has a Size Limit

Suppose there are 80,000 users under `ou=people` and the server enforces a 1,000-entry limit on standard searches.

```text
80,000 entries could match the filter
       │
       ▼
Unpaged LDAP search
       │
       ├── server returns at most a partial result set
       └── may report sizeLimitExceeded (4)

The callback can process the received entries,
but cannot retrieve the remaining 79,000 entries on its own.
```

To fetch data in chunks, the client needs a **server-supported pagination mechanism**, such as the Simple Paged Results Control in **RFC 2696**. Server size/time limits may still apply, and the server may enforce separate permissions or policies for paging.

## 5. LDAP Paged Results Control: Page by Page, Entry by Entry

With Simple Paged Results, the client sends:

- **Page size**: desired number of entries per page, e.g., 200.
- **Cookie**: value returned by the server to continue to the next page.
- **Request control**: asks the server to paginate the search.

After each page, the client reads the **response control** to obtain the next cookie. An empty cookie indicates the end of the paged result set.

```mermaid
flowchart TD
    A[Initialize empty cookie] --> B[Send search with PagedResultsControl]
    B --> C[Receive one page of SearchResults]
    C --> D[Iterate and process each entry]
    D --> E[Close NamingEnumeration]
    E --> F[Read cookie from response control]
    F --> G{Cookie has more data?}
    G -- Yes --> B
    G -- No --> H[Scan complete]
```

### JNDI Example With `LdapContext`

The snippet below illustrates core JNDI paging given an `LdapContext` that is **already connected, authenticated, and TLS-protected**. It never stores a `List` of the entire subtree:

```java
import java.io.IOException;
import java.util.function.Consumer;

import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;
import javax.naming.ldap.Control;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.PagedResultsControl;
import javax.naming.ldap.PagedResultsResponseControl;

public final class PagedLdapWalker {
    private static final int PAGE_SIZE = 200;

    public static void walk(
            LdapContext ctx,
            Consumer<String> consumeUid) throws NamingException, IOException {

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] { "uid" });

        byte[] cookie = null;

        do {
            // Reuse the same LdapContext across the entire paging sequence.
            ctx.setRequestControls(new Control[] {
                    new PagedResultsControl(
                            PAGE_SIZE, cookie, Control.CRITICAL)
            });

            NamingEnumeration<SearchResult> results = ctx.search(
                    "ou=people",
                    "(&(objectClass=inetOrgPerson)(uid=*))",
                    controls);

            try {
                while (results.hasMore()) {
                    SearchResult result = results.next();
                    Attribute uid = result.getAttributes().get("uid");

                    if (uid != null) {
                        Object value = uid.get();
                        if (value instanceof String) {
                            consumeUid.accept((String) value);
                        }
                    }
                }
            } finally {
                results.close();
            }

            Control[] responseControls = ctx.getResponseControls();
            boolean receivedPageControl = false;
            cookie = null;

            if (responseControls != null) {
                for (Control response : responseControls) {
                    if (response instanceof PagedResultsResponseControl) {
                        PagedResultsResponseControl page =
                                (PagedResultsResponseControl) response;
                        cookie = page.getCookie();
                        receivedPageControl = true;
                    }
                }
            }

            if (!receivedPageControl) {
                throw new NamingException(
                        "Server did not return Paged Results response control");
            }
        } while (cookie != null && cookie.length > 0);
    }
}
```

Explanation:

1. `PAGE_SIZE = 200` is a **suggested** page size, not a guarantee that the server always returns exactly 200 entries.
2. `PagedResultsControl` requires an `LdapContext` so `setRequestControls(...)` can be called.
3. The `cookie` is **issued by the server**; the client must not fabricate or alter it.
4. `NamingEnumeration` is closed **after each page** before the client reads response controls and moves to the next page.
5. Keep using **the same `LdapContext`** across the sequence because cookies and search state may be bound to the connection/session depending on server implementation.
6. If the server does not support the control, returns an error, disconnects, or fails to provide a proper cookie, mark the scan **incomplete**, not successful.
7. The caller that created the context must **close `LdapContext`** when finished or on error; this example manages only the per-page enumeration.

In production, add timeouts, maximum page limits, checkpointing, trusted TLS connections, retry handling, and operational cancellation mechanisms. **Do not** assume you can open a new context and reuse a cookie from an old context: that behavior is server-dependent.

### The Spring LDAP Approach

Spring LDAP provides **`PagedResultsDirContextProcessor`** (in `org.springframework.ldap.control`) to support the Paged Results Control via `DirContextProcessor`. When using Spring LDAP, prefer the controls/paging API appropriate for your **installed Spring LDAP version** instead of managing raw JNDI contexts unnecessarily.

Conceptual flow:

```text
Create PagedResultsDirContextProcessor(pageSize)
        │
        ▼
Call search with DirContextProcessor
        │
        ▼
Process the current page's results
        │
        ▼
Check processor.hasMore()
        │
        ├── true  → search next page, continuing with paging state
        └── false → done
```

Depending on the `search(...)` overload and Spring LDAP version, a paged call can combine a mapper returning a **per-page `List`** or a callback mechanism. **A small, bounded per-page `List`** still aligns with saving memory; what you must avoid is appending every page into one giant `List`. If using a callback, verify that the chosen overload supports `DirContextProcessor` and check how server state is managed.

**Pagination is not a transaction or snapshot:** if entries are added, deleted, or renamed between pages, depending on the server you may see missing or duplicate results. Sync jobs must therefore handle idempotency and data verification rather than assuming paging captures an immutable snapshot.

## 6. Designing a Bounded-Memory Sink

Streaming only helps if **the downstream step does not hold unbounded results**. Common sink designs:

| Goal | Suitable sink | Things to watch |
| --- | --- | --- |
| Count entries | `long`/`AtomicLong` | Holds no list, though the count depends on search completeness |
| Export CSV | `BufferedWriter`, writing line by line | Open/close writer in caller; handle I/O errors, encoding, and sensitive data |
| Sync to API | Small batches of at most N records | Bound batch size, conditional retries, idempotency |
| Aggregate stats | Map counting by a bounded set of groups | Do not collect full entries; control cardinality if groups grow |
| Push to a queue | **Bounded-capacity** queue | Apply backpressure; never create an unbounded queue |
| Scan for data errors | Process entry-by-entry and persist errors separately | Record checkpoints; do not accumulate all errors in RAM |

### Small-Batch Processing Example

Suppose the sink is a function accepting a `List<String>` of UIDs to write to a target system. We can buffer at most 100 UIDs at a time:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

public final class UidBatchSink {
    private static final int BATCH_SIZE = 100;

    private final List<String> batch = new ArrayList<>(BATCH_SIZE);
    private final Consumer<List<String>> writeBatch;

    public UidBatchSink(Consumer<List<String>> writeBatch) {
        this.writeBatch = writeBatch;
    }

    public void accept(String uid) {
        batch.add(uid);

        if (batch.size() >= BATCH_SIZE) {
            flush();
        }
    }

    public void flush() {
        if (batch.isEmpty()) {
            return;
        }

        // Hand the receiver a stable copy of the current batch.
        List<String> toWrite = new ArrayList<>(batch);
        writeBatch.accept(toWrite);
        batch.clear();
    }
}
```

Combining with the streamer:

```java
UidBatchSink sink = new UidBatchSink(batch -> {
    // Perform durable writes here and propagate failures.
    saveBatchToDestination(batch);
});

UserEntryStreamer streamer = new UserEntryStreamer(ldapTemplate);
long count = streamer.forEachUid(sink::accept);
sink.flush();  // Flush the final batch, which may have fewer than 100 UIDs.
```

`saveBatchToDestination(...)` in this snippet represents an application-provided business method. If writing a batch fails, the callback must stop or propagate the error appropriately; never ignore exceptions and report the job complete.

**Limitation to understand:** `UidBatchSink` uses a fixed-size buffer, yet how `writeBatch` performs the actual write must also be controlled. If it merely pushes batches into an unbounded queue, memory still grows with entry count. For asynchronous writes, use a bounded queue and **backpressure** so the LDAP search rate cannot outpace the receiver.

### Do Not Retain `SearchResult` or `DirContextOperations` for Too Long

Inside the callback, extract **only the minimal values needed** and convert them into independent data structures. Never store raw `SearchResult` objects in lists or pass a live LDAP context across threads: connection lifecycles, attributes, and provider resources may be invalid after the search ends.

## 7. Large Results, Completeness, and Mid-Scan Errors

### Callbacks Report Only the Entries They Saw

Suppose the program reports:

```text
Processed: 1000
Expected results: 45000
```

The count 1,000 **does not prove** the directory only has 1,000 entries. The query may have hit a server limit, encountered an unhandled referral, had entries hidden by ACLs, used a wrong filter, or been interrupted. A program may even write 1,000 entries before receiving `SizeLimitExceededException` and failing.

Because callbacks can produce side effects (writing files, pushing data, updating databases), the scan usually **cannot automatically roll back** previously processed entries. Distinguish between:

- **Processed and confirmed written by the destination**.
- **Received from LDAP, but write confirmation is uncertain**.
- **Not yet received due to error, interruption, or remaining pages**.

To resume after a failure, you must understand pagination/cookie behavior, destination state, and retry policies. Avoid naively re-running from scratch and creating duplicate records in the target system.

### Limits Affecting Streaming Operations

| Condition | Symptom | Mitigation |
| --- | --- | --- |
| Server size limit | Search throws `sizeLimitExceeded` (4) or returns partial results | Use paging if supported, split scope, never treat scan as complete |
| Time limit | `timeLimitExceeded` (3) or client-side timeout | Tune scope/filter/indexes, timing/batching, and resumption plan |
| Too many attributes | Large entries increase RAM and bandwidth | Request only required attribute IDs |
| Unindexed filter | Server burns CPU and time | Optimize filter predicates and consult LDAP admins about indexes |
| Referrals | Search redirects or reports referrals | Define referral policy and narrow scope |
| ACLs | Incomplete entries/attributes visible | Use an authorized account and check read permissions |
| Weak connection/TLS error | Search aborts mid-way | Check timeouts, TLS, network infrastructure; apply bounded retries |
| Data changes between pages | Missing or duplicate entries | Design idempotency, checkpoints, and post-scan reconciliation |
| Slow or failing sink | Callback holds connections open; batch export fails | Bounded batches, backpressure, and explicit error handling |

**One mistake never to hide:** catching `Exception` inside a callback just to log and continue can make the system report success while many entries were never written. If skipping a bad record is acceptable, record the failure under a clear policy and report the failed record count.

### Choosing a Sync Key to Avoid Duplicates

When syncing LDAP to another system, do not assume **the DN is an immutable identifier**: entries can be renamed or moved, changing their DN. Depending on the directory server, stable identifiers such as `entryUUID` or `objectGUID` may exist, though read permissions and availability vary. For repeatable syncs, pick an idempotency key matching both source and target characteristics, and define how renames and deletes are handled.

A complete reconciliation solution may require a changelog, timestamps, or specialized controls if the server supports them. Simple paged scanning alone cannot guarantee capturing every mutation occurring during the scan.

## 8. Performance and Security When Streaming

An overly heavy callback can hold a search/connection open for a long time. Separate responsibilities:

1. **Search with the narrowest scope and filter that meet requirements**. For example, read only `ou=people` rather than all of `dc=example,dc=org` when unnecessary.
2. **Request as few attributes as possible**. Avoid requesting `*` or operational attributes when you only need `uid`/`cn`.
3. **Pick an appropriate page size**. Huge pages raise peak memory and timeout risk; tiny pages increase round trips. Test against your actual server and network.
4. **Keep work inside the callback lightweight**. Avoid making slow per-entry API calls when small batches work; avoid holding LDAP resources open during unrelated work.
5. **Set timeouts and job limits**. Long scans need cancellation mechanisms and clear progress tracking.
6. **Use secure connections**. LDAPS or StartTLS must validate certificates and hostnames; keep credentials outside source code.
7. **Protect sensitive data**. Searches often return `mail`, `memberOf`, and personally identifying attributes. Fetch only authorized data for the task and avoid logging entire entries.
8. **Respect server policies**. Paging is not a way to bypass ACLs or quotas; increasing size/time limits requires proper authorization and server configuration.

If multiple threads process destination writes, use a **bounded-capacity queue** and never share a single stateful paging `LdapContext` across concurrent threads. In Spring LDAP, rely on `ContextSource`/pooling management rather than manually holding a context across independent requests.

## 9. Practice Exercises

Suppose a test LDAP server holds 3,000 user entries under `ou=people,dc=example,dc=org` and the reader account has appropriate read access.

**Exercise A – Comparing List vs. Callback**

1. Write an `LdapTemplate.search(...)` query returning `List<String>` of UIDs for a small, bounded subset.
2. Rewrite it using `NameClassPairCallbackHandler`, incrementing a counter and sending UIDs to a sink.
3. Observe memory and timing with profiling tools in the test environment; do not draw conclusions from a single run.
4. Compare entry counts received, filter conditions, and requested attributes.

**Exercise B – Distinguishing Streaming and Pagination**

1. Suppose the server limits regular searches to 1,000 entries.
2. Run the unpaged callback; observe the exception and how many entries reached the callback.
3. Configure a supported `Paged Results Control` with page size 200; iterate through pages until the cookie is empty.
4. If entries change in LDAP between pages, check counts and identifiers to detect duplicates or missing entries.

**Exercise C – Bounded Sink**

1. Use `UidBatchSink` with `BATCH_SIZE=100`.
2. Log how many UIDs each batch receives and ensure the final batch is flushed with `flush()`.
3. Simulate an error on batch 5; verify the program reports failure and distinguish written batches from unwritten ones.
4. Re-run against an idempotent destination rather than blindly appending and creating duplicates.

### Self-Check Questions

**Question 1.** Does switching from `List<User>` to a callback guarantee retrieving all data when the LDAP server enforces a 1,000-entry size limit?

**Answer:** No. A callback avoids buffering every result in application memory, yet server limits still apply. You may need paging or narrowing/splitting the search scope.

**Question 2.** You use a callback, yet inside it you call `allUsers.add(user)` for every entry. Does memory shrink with entry count?

**Answer:** Not meaningfully for the result list; `allUsers` still grows linearly with entry count. Process entries immediately or write to a bounded-capacity sink.

**Question 3.** Why does `SearchControls.setCountLimit(0)` not mean the server returns unlimited entries?

**Answer:** `0` only omits a client-specified count limit; server size/time limits, ACLs, and server policies still apply.

**Question 4.** Where does the paging cookie come from, and how do you know there are no more pages?

**Answer:** The server returns the cookie in `PagedResultsResponseControl`. An empty or null cookie after a valid response signals the end of that paged result set under the supported mechanism.

**Question 5.** Why must `NamingEnumeration` be closed after iteration?

**Answer:** An enumeration can hold provider/connection resources. Closing it in `finally` releases those resources even if the callback or reading results fails.

**Question 6.** If 5 pages succeed and page 6 fails, can you report the job successful because many entries were processed?

**Answer:** No. It is an incomplete scan. Record what was processed, the cause of failure, the target system's state, and an idempotent resumption plan.

## Key Takeaways

**Streaming controls application memory; paging retrieves data across pages within server-supported limits.** In Spring LDAP, prefer callbacks over `List` when you need to process entries one by one without retaining the entire result set. For large datasets, combine sensible filters and scopes, attribute projection, the Paged Results Control, bounded-capacity sinks, proper resource management, error handling, and completeness verification. Never confuse "processed all results received" with "scanned all data on the LDAP server."
