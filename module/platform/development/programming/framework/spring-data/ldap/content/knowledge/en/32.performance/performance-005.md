# Paging to Control Memory and Server Load

In **Spring Data LDAP**, Java applications access an LDAP directory service through Spring Data LDAP repositories or `LdapTemplate`, mapping hierarchical entries identified by DN (*Distinguished Name*) and attributes conforming to `objectClass`/schema into Java objects. When looking up a single account by `uid`, the result count is usually small. However, synchronizing an entire directory, exporting data, auditing tens of thousands of users, or scanning large groups can produce queries that return a vast number of entries.

If an application runs a broad search and holds the entire `List<Person>` in memory, heap usage, processing time, network bandwidth, and the LDAP server can all suffer. **Server-side paging** lets you fetch a controlled number of results per LDAP search, process each batch, and continue using a *cookie*. This mechanism differs from Spring Data's `Pageable`/`PageRequest` for SQL.

Lesson objectives:

- Distinguish `size limit`, `time limit`, client-side paging, and **LDAP Simple Paged Results** per RFC 2696.
- Understand the roles of `PagedResultsControl`, `cookie`, reusing the same `LdapContext`, and server limits.
- Use Spring LDAP `DirContextProcessor` with `SingleContextSource` to scan data page by page.
- Keep memory usage proportional to **one page** instead of accumulating the entire dataset.
- Optimize filters, search bases, attribute projections, concurrency, and page sizes.
- Understand consistency when the directory changes, error handling/recovery, observability, and load testing.

## 1. Where Does the Problem Lie Without Paging?

Suppose a directory has 100,000 `inetOrgPerson` entries under `ou=people,dc=example,dc=org`. A search call:

```java
List<PersonSummary> people =
        ldapTemplate.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                attrs -> new PersonSummary(
                        (String) attrs.get("uid").get(),
                        (String) attrs.get("cn").get(),
                        attrs.get("mail") == null
                                ? null
                                : (String) attrs.get("mail").get()));
```

can force the application to materialize a massive list, or fail early due to directory size/time limits. This code snippet **only illustrates the risk** and lacks handling for required fields, multi-valued attributes, and exceptions.

```text
No paging
Application                                LDAP server
    | -- search entire ou=people ------------> |
    | <----------- flood of entries ---------- |
    |
    +-- List can become huge
    +-- Mapping/GC overhead increases
    +-- Connection and query duration stretch
    +-- Easy to exceed sizeLimit/read timeout
```

Simply adding `countLimit(100)` or `SearchControls.setCountLimit(100)` **does not create a mechanism to fetch the next 100 entries**. It caps how many entries the search may return, without providing any cursor to read the rest.

Comparison:

| Strategy | How It Works | Continues Past First Page? | Key Consideration |
|---|---|---|---|
| Full search | One search requests all matching entries | Not needed if all fit | Risks high memory usage and hitting server limits |
| Client-side paging | Loads a large list, then slices it into chunks | Yes, **but everything was already loaded** | Does not reduce peak search memory |
| `countLimit(100)` | Requests a cap on returned results | **No** continuation mechanism | Different from paging |
| **LDAP Simple Paged Results** | Each search receives a batch + cookie | **Yes**, if supported by server and cookie remains valid | Requires same session/connection and RFC 2696 compliance |
| `PageRequest.of(0, 100)` | Pagination abstraction common in JPA | **Not supported by default** with Spring Data LDAP repositories | Do not infer behavior from generic interfaces |

**Note:** paging does not automatically reduce the total number of entries that must be processed. If you end up collecting all pages into a single `ArrayList`, final peak heap can still match loading everything at once.

## 2. LDAP Simple Paged Results Under RFC 2696

LDAPv3 supports **request/response controls** to extend operation behavior. RFC 2696 defines a control for receiving search results in multiple batches.

- **Control OID:** `1.2.840.113556.1.4.319`.
- **Request** carries `size` (desired entries per page) and `cookie` (byte string from the server).
- **Response** carries `size` (estimated total results if provided by the server) and `cookie` to fetch the next batch.
- An **empty cookie** in the response means the server has no more pages.

Illustration with page size 3:

```text
Client                                             LDAP server
  | -- Search(filter, pageSize=3, cookie=empty) ----> |
  | <--- [Lan, Binh, Hoa], cookie=C1 ---------------- |
  | -- Search(same query, pageSize=3, cookie=C1) ---> |
  | <--- [Minh, An, Ha], cookie=C2 ------------------ |
  | -- Search(same query, pageSize=3, cookie=C2) ---> |
  | <--- [Mai], cookie=empty ----------------------- |
  |            End of scan                           |
```

The cookie is **opaque server-generated data**. Do not guess its format, decode it to extract an offset, increment a page counter manually, or fabricate fake cookies. Under RFC 2696, continuation requests must keep the same search parameters as the initial request (aside from message ID, cookie, and possibly page size); always pass the **latest cookie**, never reuse an old cookie or a completed cookie.

Important consequences:

1. **Not SQL `OFFSET/LIMIT`.** You cannot jump straight to "page 50" without chaining cookies or using another mechanism.
2. **No default consistent snapshot.** If entries are added/deleted/modified during scanning, RFC 2696 allows results to be duplicated or skipped as the result set changes.
3. **Estimated total count** is not always present and not necessarily exact. The server may return `0` when the total is unknown.
4. **Cookies have a limited lifetime.** The server may expire state, enforce session limits, switch nodes, or close cursors.
5. **The server must support the control.** If the client sends a mandatory (*critical*) control the server does not understand, the search must fail rather than silently ignoring it.

Typically you should not expose an RFC 2696 cookie directly to an HTTP client as a **durable cursor** across distant requests. Cookies can be tied to a specific connection/session and server state; do not assume they remain reusable after closing the connection, switching LDAP servers, restarting, or failing over.

## 3. Prerequisites for Paging to Work

Before writing code:

| Prerequisite | How to Verify |
|---|---|
| Server supports RFC 2696 | Check `supportedControl` on the root DSE or test the request control against the target server |
| LDAPv3 connection supporting controls | Use `LdapContextSource`/`LdapContext` instead of a `DirContext` without control support |
| Pages belong to the same search sequence | Keep base DN, scope, filter, attribute list, and related options consistent |
| Preserve the same connection | Use `SingleContextSource` or a Spring LDAP mechanism retaining the context across the sequence |
| Valid page size | Pick a positive number respecting server size limits and resource budgets |
| Bind user has read permissions | Check ACLs; missing permissions can produce unexpected results |
| Bounded search with clear purpose | Use narrow base/filter, needed returning attributes, and a batch budget |

If the server **ignores** a non-critical paging control, the client may receive a huge batch on the very first call. Therefore, when bounding load is mandatory, verify that the server actually returns the **paged-results response control** and handle lack of support explicitly rather than just passing a page size parameter.

**Memory calculation:** if each page holds `P` entries and each mapped DTO takes roughly `S` bytes, per-page data needs about `O(P × S)` space plus JNDI, mapper, and callback overhead. This is a qualitative estimate, not a hard cap; servers can return large attribute values and mappers can allocate extra objects.

## 4. Choosing Spring LDAP APIs by Version

Spring LDAP provides `DirContextProcessor` to attach request controls before a search and read response controls after the search.

| Spring LDAP | Relevant API | Notes |
|---|---|---|
| **4.1+** | `PagedResultsControlExchangeDirContextProcessor` | Newer API; constructor accepts page size; provides `hasMore()` |
| **3.x/4.0** releases | `PagedResultsDirContextProcessor` | Provides `hasMore()`, `getCookie()`; marked deprecated in 4.1+ |
| Plain JNDI | `javax.naming.ldap.PagedResultsControl` and `PagedResultsResponseControl` | Manage `LdapContext`, response controls, and cookies manually |

In this lesson, examples use the **Spring LDAP 4.1+** API. If your module uses 3.x or 4.0, switch to `PagedResultsDirContextProcessor` **and check the exact API**; you cannot simply copy 4.1+ imports into an older version.

More important than the class name is the **single-connection rule**. `LdapTemplate` normally acquires a context, executes a search, and returns/closes the context after each operation. A paged search sequence must reuse the exact same connection, so use `SingleContextSource.doWithSingleContext(...)` as recommended by Spring LDAP documentation.

## 5. Java Example: Scanning Page by Page Without Accumulating the Directory

Suppose `LdapContextSource.base` is configured as `dc=example,dc=org`; we want to scan user entries under `ou=people` and stream each DTO to a data processor.

### 5.1. Compact DTO

**`PersonSummary.java`**

```java
package com.example.directory;

public record PersonSummary(
        String uid,
        String fullName,
        String email
) {}
```

The DTO omits full `Attributes` to avoid carrying unused values. If business logic needs the DN, pick a context/DN-aware mapper instead of an `Attributes`-only mapper, and define whether DNs are relative or full.

### 5.2. Batch-Processing Scanner

**`PagedPersonScanner.java` — example with Spring LDAP 4.1+ and Java 17+**

```java
package com.example.directory;

import java.util.List;
import java.util.Objects;
import java.util.function.Consumer;

import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.InvalidAttributeValueException;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.LdapOperationsCallback;
import org.springframework.ldap.core.support.SingleContextSource;
import org.springframework.stereotype.Service;

@Service
public class PagedPersonScanner {

    private static final int PAGE_SIZE = 100;
    private static final int MAX_PAGES = 200;
    private final ContextSource contextSource;

    public PagedPersonScanner(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public int scan(Consumer<PersonSummary> sink) {
        Objects.requireNonNull(sink, "sink");

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
                new String[] {"uid", "cn", "mail"});
        // Do not set countLimit smaller than page size and expect to read all entries.
        controls.setCountLimit(0);
        controls.setTimeLimit(3_000);

        AttributesMapper<PersonSummary> mapper = attrs ->
                new PersonSummary(
                        required(attrs, "uid"),
                        required(attrs, "cn"),
                        optional(attrs, "mail"));

        var processor =
                new PagedResultsControlExchangeDirContextProcessor(PAGE_SIZE);

        return SingleContextSource.doWithSingleContext(
                contextSource,
                (LdapOperationsCallback<Integer>) operations -> {
                    int seen = 0;
                    int pages = 0;

                    do {
                        if (pages >= MAX_PAGES) {
                            throw new IllegalStateException(
                                    "Page limit exceeded, batch incomplete");
                        }

                        List<PersonSummary> batch = operations.search(
                                "ou=people",
                                "(&(objectClass=inetOrgPerson)(uid=*))",
                                controls,
                                mapper,
                                processor);
                        pages++;

                        // Process each entry IMMEDIATELY. Do not retain lists across all pages.
                        for (PersonSummary person : batch) {
                            sink.accept(person);
                            seen++;
                        }
                        // On the next iteration, the previous batch is not held by the scanner.
                    } while (processor.hasMore());

                    return seen;
                },
                true,   // Use a read-only context.
                false,  // Do not silently ignore PartialResultException.
                false); // Do not silently ignore NameNotFoundException.
    }

    private static String required(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        if (attr == null || attr.size() == 0) {
            throw new InvalidAttributeValueException(
                    "Missing required attribute: " + name);
        }
        return (String) attr.get();
    }

    private static String optional(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        return attr == null || attr.size() == 0
                ? null : (String) attr.get();
    }
}
```

Notable points:

1. `PAGE_SIZE=100` is the **desired entry count per call**, not the total cap of the whole scan. It is an illustrative figure that should be measured and tuned.
2. `MAX_PAGES` prevents jobs from running longer than intended; when the cap is hit, the code **reports an incomplete batch** instead of silently claiming all data was synced.
3. `SearchControls` uses `SUBTREE` and requests only `uid`, `cn`, and `mail`. Avoid returning photos, certificates, or huge multi-valued attributes unless needed.
4. `controls.setCountLimit(0)` avoids conflicts with client-side limits; you can still hit server-side **administrative size limits** or time limits.
5. The filter in this example is a **fixed string**, without concatenated user input. For dynamic filters, use `LdapQueryBuilder` or Spring LDAP's `Filter` builders for proper RFC 4515 escaping.
6. `processor.hasMore()` uses the cookie state received by the processor from the response; do not compute page counts by division or guess from batch size.
7. `SingleContextSource` guarantees the sequence of calls uses the **same connection**. In the overload used above, `true` selects a read-only context; shorter overloads may borrow a read-write context by default.
8. `sink.accept(person)` should process synchronously and not retain DTOs indefinitely. If the sink collects everything into a `List`, the heap savings vanish.

In production code, also handle total duration/entry limits and a batch recovery plan. This example focuses on **paging + bounded memory**, without implementing distributed queues, retries, or cross-system transactions between LDAP and the target store.

### 5.3. Using the Scanner

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger processed = new AtomicInteger();

int fetched = scanner.scan(person -> {
    // In practice: write each item or small batch to the target,
    // with idempotency and backpressure strategies.
    processed.incrementAndGet();
});

System.out.println("Entries fetched: " + fetched);
```

`processed` is not the number of entries successfully committed at the target system if `sink` fails or persists asynchronously. Distinguish **received from LDAP**, **processed**, **confirmed saved**, and **batch complete**.

**Operational warning:** `SingleContextSource` holds the connection for the entire callback. If the sink is slow (calling slow APIs, sending over the network, or waiting on users), one connection can remain occupied for too long, pressuring the LDAP pool and server. Real jobs should use a pipeline with backpressure and processing bounds; never treat paged scanning as a license to hold connections indefinitely.

## 6. Older Spring LDAP Versions: Different Class, Same Principle

With Spring LDAP 3.x/4.0, core code typically uses:

```java
import org.springframework.ldap.control.PagedResultsDirContextProcessor;

PagedResultsDirContextProcessor processor =
        new PagedResultsDirContextProcessor(100);

// Keep the same SingleContextSource or transaction-aware context:
// operations.search(..., mapper, processor);
// while (processor.hasMore()) { ... }
```

In the older API:

- `PagedResultsDirContextProcessor.getCookie()` provides a `PagedResultsCookie` wrapper.
- `getResultSize()` is an **estimate** if supplied by the server and should not be treated as a mandatory total.
- In Spring LDAP 4.1+, this class is marked **deprecated** in favor of `PagedResultsControlExchangeDirContextProcessor`. Do not invent constructors or methods; check the docs for your exact version before upgrading.

In 4.1+, the new processor manages the control exchange automatically across a call sequence; you do not need to parse or persist cookies to a database in synchronous scan examples.

## 7. Why Is a Single Connection Such a Critical Requirement?

A common question: "Why not call `ldapTemplate.search` once, close the context, and then fetch page 2 using a fresh context from the pool?"

```text
Attempt 1: connection A -> page 1 + cookie C1
Attempt 2: connection B -> page 2 with cookie C1
                         |
                         +-- May fail: invalid/expired cookie state
```

RFC 2696 leaves cookie management to the server. Spring LDAP requires keeping the **same underlying connection** across pages. A pool only guarantees you can borrow *some* context, not that it is connection A. Returning the context after each page and re-borrowing from the pool is **not** a safe way to maintain a paging session.

Two approaches noted in Spring LDAP documentation:

- `SingleContextSource.doWithSingleContext(...)`: holds the same context for the whole callback, suitable for a contiguous batch scan.
- `ContextSourceTransactionManager` paired with `TransactionAwareContextSourceProxy`: lets operations share the same connection within an appropriately configured transaction/scope. Do **not** infer from this that LDAP supports multi-entry ACID transactions.

If using `PooledContextSource`/Commons Pool, verify support for LDAP request controls on proxied contexts. Some stateful operations require `MutablePooledContextSource` or specific settings. Even when pooling supports controls, **retaining the same context across pages** remains a requirement for paging.

Never share a single `LdapContext` or processor concurrently across two users or two jobs on multiple threads: JNDI contexts/controls are stateful; each paging sequence must own its own logic, filter, and cookie.

## 8. Paging Does Not Mean Consistent Results

While a job scans the directory, an admin might rename a DN, change attributes, or add/delete entries:

```text
T0: Page 1 -> uid=lan, uid=binh
T1: Admin renames DN, adds uid=an, deletes uid=hoa
T2: Page 2 -> result set has changed
```

RFC 2696 **does not promise** snapshot isolation. When the result set mutates after the first request, entries can be duplicated or skipped. Stable ordering is also not guaranteed unless the server supports and is configured for server-side sorting under specific rules.

For synchronization problems:

| Requirement | Complementary Strategy |
|---|---|
| Display an approximate directory slice | Scan pages sequentially, clearly indicating data may change |
| Periodic re-runnable batch | Use **idempotent upserts** keyed by stable identity plus reconciliation |
| Must not miss changes | Use server-specific change/incremental sync (`DirSync`, changelog, persistent search...) and checkpoints |
| Export a strictly consistent snapshot | Requires backend snapshot/consistency support or a controlled change window; plain paging is not enough |
| Need deterministic ordering across pages | Check server-side sort control + stable key, and test compatibility with paging |

Identifiers like `entryUUID` or `objectGUID`, depending on the LDAP server, can support idempotent upserts; they do not by themselves provide snapshots. Do not use `uid` as a global key if multiple tenants/domains exist or logins can be renamed.

Cookies are not "permanent positions." After a connection drop or server restart, many systems must **start a fresh scan** and rely on idempotency/reconciliation to ensure the final state.

## 9. Prioritize Narrowing the Query and Returning Data

**Paging does not fix a poorly selective LDAP query.** Before choosing a page size:

1. **Choose a narrow search base.** `ou=people` is usually better than searching all of `dc=example,dc=org` when the task only concerns users.
2. **Choose the right scope.** `ONELEVEL` if only direct children are needed; `SUBTREE` when the entire branch is genuinely required.
3. **Write selective, schema-aligned filters.** Avoid `(objectClass=*)` or `(cn=*a*)` across the whole tree just for a small screen.
4. **Return only needed attributes** via `SearchControls.setReturningAttributes(...)` or `LdapQueryBuilder.attributes(...)`.
5. **Check indexes and matching rules** on the directory. A syntactically valid filter without an index can still be expensive.
6. **Use sensible server/page/total timeouts**; timeouts must be reasoned about separately from `pageSize`.
7. **Limit concurrent jobs** per LDAP server/replica to avoid multiplying load.

For example, when only name and email are needed:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});

// Only request three attributes, while still keeping a filter matching the requirement.
```

The `objectClass` attribute can appear in the filter without being listed in returning attributes if the DTO does not use it. An entry might lack `mail` or have it hidden by ACLs; the mapper must handle optional fields instead of assuming every entry is complete.

**Note on large values:** LDAP attributes can be multi-valued or hold binary data such as `jpegPhoto` or certificates. A page size of 100 **does not guarantee** low memory if each entry carries a huge payload. Projection and data limits remain essential.

## 10. Choose Page Size Based on Measured Data

There is no single optimal page size for every LDAP server. Too small a page increases network round trips and server overhead; too large a page increases peak heap, response sizes, and resource hold times.

Suppose there are `N` entries:

```text
Theoretical request count ≈ ceil(N / pageSize)

N = 10,000
pageSize = 100  -> about 100 pages
pageSize = 500  -> about 20 pages
pageSize = 1000 -> about 10 pages
```

This is an approximate count; it does not predict actual duration because each page has varying cost, servers enforce size limits, and the result set may change between pages.

| Page Size | Strengths | Risks |
|---|---|---|
| 20–50 | Small batches, helpful when each entry is large | More round trips and longer-lived cookie state |
| 100–200 | Good starting point for many medium workloads | May not match specific indexes/latency/server quotas |
| 500–1000 | Fewer round trips if entries are small and server is healthy | Higher peak memory/latency per page |
| Very large | Fewer theoretical batches | Approaches full load; loses pacing benefits |

These ranges are only **benchmark scenarios**, not Spring LDAP defaults or universal recommendations. Test against real data and directory limits; some backends have their own paging thresholds.

Metrics to measure:

- p50/p95/p99 **per-page latency** and total batch duration.
- `page_size_requested` vs. `entries_returned_per_page`.
- Heap allocation, GC pauses, peak RSS, and retained DTO count.
- Total entries received, processed, and committed; page count and completion rate.
- LDAP server CPU, search index efficiency, active connections, and open paged-search cursors.
- Timeouts, invalid/expired cookies, referrals, and rate/administrative limits.
- Concurrent scan workers and context hold duration per worker.

If increasing page size raises throughput while pushing p99 latency, heap, or LDAP server CPU beyond acceptable bounds, choose a lower value. The goal is not "largest possible page," but **stable throughput with predictable load and memory**.

## 11. Total Budget: Bounding Pages, Time, and Concurrency

A per-call `read.timeout` on individual LDAP operations does not bound the duration of an **entire** scan spanning hundreds of pages. You need independent job-level budgets:

```text
Job budget:
  pageSize            = 100
  maxPages            = 200
  maxTotalDuration    = 60 seconds
  maxConcurrentScans  = 2 per directory instance
  perPageReadTimeout  = 3 seconds
```

These are example business bounds, not built-in Spring LDAP configuration properties. When the budget is exhausted:

1. Record status **INCOMPLETE**, not `SUCCESS`.
2. Do not return a count to clients as if the full directory had been read.
3. Stop fetching further pages at a safe point; if a cookie remains, consider abandoning the paging sequence per RFC 2696.
4. Release the connection/context, handle timeouts, and clean up uncommitted target data.
5. On retry, decide whether to restart from the beginning or use a reliable checkpoint **other than** the cookie, depending on TTL and backend capabilities.

RFC 2696 specifies how to **abandon a paging sequence** by sending the request control with page size 0 and the latest cookie; a plain `LDAP Abandon` is not recommended for terminating an entire paging sequence. The scanner example in Section 5 enforces limits and releases the context on completion/exception; in production, when actively aborting a paging sequence that still has a cookie, add control-abandon handling compatible with your Spring LDAP/JNDI API and server rather than assuming the server cleans up state immediately.

If an LDAP server retains cursor state too long due to aborted jobs, server resources can be exhausted even when the application has plenty of heap left. Monitor **cursor/session quotas** on the directory side.

## 12. Do Not Treat LDAP Cookies as Durable HTTP Cursors

An HTTP UI often wants:

```text
GET /people?page=1
GET /people?page=2
GET /people?page=20
```

LDAP RFC 2696 is not relational database offset pagination. A subsequent HTTP request may hit a different app server, draw a different LDAP connection, or arrive after the cookie has expired. Therefore:

- Do not blindly map `PageRequest.of(19, 20)` to "LDAP page 20."
- Do not persist an RFC 2696 cookie long-term and reuse it after restarts/failovers without a verified directory contract.
- Do not expose raw cookies to untrusted users; they may be tied to search state and access context.
- Do not reuse a cookie from one filter/base/credential for a different filter/base/credential.
- Do not rely on clients requesting the next page as an access-control mechanism; LDAP ACLs and API authorization must remain independent.

Designs better suited to each goal:

| Use Case | Design to Consider |
|---|---|
| **Batch export/sync** | A scanner iterating continuously over one context, processing page by page with time bounds |
| **Small list UI** | Selective filter and query with an appropriate size limit; do not load the whole directory |
| **UI with next/previous across HTTP requests** | Build a service cursor session with managed lifetime/context or another server-supported pagination mechanism |
| **Very large scans needing durable resume** | Checkpoint by stable key or verified directory change feed, not cookies by default |
| **Deterministic sorting** | Use server-side sort/VLV where supported by the server, testing interaction with paging and consistency requirements |

Some LDAP backends provide Virtual List View (VLV), server-side sort (RFC 2891), DirSync, or proprietary sync mechanisms. These features do not appear automatically via `LdapRepository` and **should not** be assumed equivalent to RFC 2696.

## 13. Integration Testing and Load Testing

### 13.1. Test Data and Environment

Prepare an LDAP test directory with `dc=example,dc=org`, an `ou=people` container, and at least 5 users with `inetOrgPerson`, `uid`, `cn`, `sn`, and `mail`. Configuration:

```yaml
spring:
  ldap:
    urls: ldaps://ldap-test.example.org:636
    base: dc=example,dc=org
    username: cn=reader,ou=service,dc=example,dc=org
    password: ${LDAP_TEST_BIND_PASSWORD}
```

This is a placeholder address for illustration; tests require a live server presenting valid TLS certificates. Never hardcode real passwords in source code or run heavy scan tests against a production directory.

Before testing, verify the server supports OID `1.2.840.113556.1.4.319`; a test that simply sees all entries does not prove the control was applied if the server ignored it and returned the full result set at once.

### 13.2. Basic Test with a Small Page Size

Example skeleton:

```java
// PSEUDOCODE integration test:
// 1. Initialize PagedPersonScanner for test with pageSize=2.
// 2. Prepare directory with exactly 5 entries.
// 3. Every search must use paged-results control on the same connection.
// 4. Sink receives all 5 uids without loss/duplicates when directory does NOT change.
// 5. Observe at least three response pages:
//       page1=2, page2=2, page3=1, final cookie empty.
// 6. Verify paging controls actually appear in the response.
// 7. Do not accumulate all results in the production scanner.
```

Because the `PagedPersonScanner` example hardcodes page size 100, parameterize the constructor or add test configuration to set page size to 2. The goal of the test is not "see a list of length 5," but to confirm **multiple searches actually occurred**, the cookie continued validly, and it terminated on the final response.

Scenarios to test:

| Scenario | Expectation |
|---|---|
| 5 entries, page size 2 | Scans all entries across multiple pages; cookie terminates |
| No matching entries | No error; total read is 0; no infinite loop |
| Page size larger than entry count | May complete in one page; response handled cleanly |
| Server does not support paging control | Clear error/warning; do not treat data as paged |
| Connection changes between pages | Expect cookie error; do not silently restart from page 1 |
| Filter/base changes between pages | Reject by design; never reuse cookies across different queries |
| Server returns estimated total 0 | Do not infer zero entries when results actually exist |
| Entries added/deleted mid-scan | Expect possible skips/dupes; handle via idempotency and reconciliation |
| Sink fails after first page | Job marked INCOMPLETE, context released, clear retry design |
| Hits `MAX_PAGES` | Batch fails intentionally without claiming complete results |
| Server has strict size/time limits | Do not treat truncated data as complete; handle response/error |
| Multiple concurrent scans | Pool/server contexts are not held beyond budget |

### 13.3. Load Testing Before Deployment

Compare three page size settings, such as 50/100/500, with the **same dataset, filter, base DN, server, permissions, and load level**. Measure:

```text
test_run_id
page_size
total_entries_fetched
pages_requested
entries_processed
scan_duration_ms
page_latency_p95_ms
heap_peak_mb
ldap_active_connections
ldap_error_count
final_status = COMPLETE | INCOMPLETE | FAILED
```

Use stable metric names; **never put DNs/emails/passwords or filters containing personal data** into high-cardinality metric tags. When enabling JNDI/LDAP debug logging, govern log output and redact sensitive data per policy.

Do not conclude "paging is better" from batch duration alone: also check server CPU, p99 latency of other requests, and context hold times. A batch with high throughput that slows down LDAP authentication services is an unsatisfactory design.

## 14. Common Issues and Troubleshooting Guide

| Symptom | Possible Cause | Action |
|---|---|---|
| First page returns all entries | Server ignored non-critical control, or code omitted DirContextProcessor | Check `supportedControl`/response control and configuration |
| Subsequent page fails with cookie error | Connection changed, cookie expired, server failover, or query changed | Keep same context; never reuse old or cross-query cookies |
| Infinite loop on first page | Cookie not read/updated or `hasMore()` not checked | Reuse the same processor across the loop; enforce `maxPages` |
| Entry count is bounded yet heap spikes | Sink or app collects all pages in a single list/cache | Process/flush per batch and bound pipeline buffers |
| Smaller page size yet query remains slow | Unindexed filter, overly broad base/scope, overloaded server | Optimize query and directory indexes; measure page latency |
| `SizeLimitExceededException` | Server limit, SearchControls countLimit, or backend permissions/behavior | Review limits; never use countLimit to simulate paging |
| Entries duplicated/skipped during sync | Directory mutated between pages | Use idempotency, incremental sync, or reconciliation |
| UI wants to jump to page 100 | RFC 2696 cookies are not offsets | Choose a session cursor design or suitable technology |
| Pool exhausted during scans | Multiple jobs hold contexts across many pages | Cap concurrency and scan duration |
| Test fails on older Spring LDAP lacking new class | `PagedResultsControlExchangeDirContextProcessor` was added in 4.1 | Use the version-appropriate API and verify |
| Operational attributes missing | Default returns user attributes, or projection omits fields | Request needed attributes explicitly and verify ACLs/server |

Never "fix" errors with `catch (Exception) { return List.of(); }`. That turns network, ACL, size limit, or cookie failures into **"no more data,"** risking silently missing users or groups during sync.

## 15. Self-Assessment Questions

1. Distinguish `countLimit(100)`, slicing a `List` into pages in Java, and LDAP Simple Paged Results per RFC 2696.
2. What does the cookie in an LDAP response mean? When is the cookie empty?
3. Why is a cookie not an offset and why must it not be reused with a different filter?
4. Why is `SingleContextSource` needed in a paged search sequence using `LdapTemplate`?
5. What is the main API difference between `PagedResultsDirContextProcessor` and `PagedResultsControlExchangeDirContextProcessor`?
6. If code calls `result.addAll(onePage)` across all pages, does it actually bound peak heap?
7. Why can directory changes between pages produce duplicate or skipped entries even when the client passes cookies correctly?
8. Can you obtain the exact total page count solely from the control's `response size`?
9. When can a page size of 100 still consume substantial memory? What role do returning attributes play?
10. Which metrics should you monitor to choose a page size and confirm a batch completed safely?
11. Why is `PageRequest.of(0, 20)` on an LDAP repository not equivalent to an LDAP paged-results control?
12. If a batch stops after page 3 due to a timeout, what status must the system report and how should it handle cookies/checkpoints?

**Remember:** to control memory when querying many LDAP entries, use **server-side paging** per RFC 2696, **process each page immediately**, and keep the **same connection** across the cookie sequence. Combine selective base/scope/filters, request only needed attributes, enforce overall budgets, limit concurrency, verify the server actually supports the control, and measure performance. Paging **does not guarantee a snapshot**, does not provide durable HTTP cursors, and does not replace ACLs, server limits, or a consistent synchronization strategy.

### References

- IETF [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): request/response control structure, opaque cookie, completion, and abandon.
- IETF [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): SearchRequest, controls, size/time limits, and SearchResultDone.
- Spring LDAP Reference — [Processing the DirContext / Paged Search Results](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): `DirContextProcessor`, paging, and `SingleContextSource`.
- Spring LDAP API — [`PagedResultsControlExchangeDirContextProcessor`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html): newer paging API since 4.1.
- Spring LDAP API — [`SingleContextSource`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/SingleContextSource.html): retaining the exact context across LDAP operations.
- Spring LDAP API — [`PagedResultsDirContextProcessor`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsDirContextProcessor.html): older API deprecated as of 4.1.
- Spring Data LDAP — [Repository Configuration](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html): LDAP repository paging/sorting limitations.
- Oracle Java SE — [`SearchControls`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html) and [`PagedResultsControl`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/PagedResultsControl.html).
