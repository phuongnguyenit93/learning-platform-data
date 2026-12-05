# Mapping Callbacks vs. Collecting Full Results in Spring LDAP

When looking up a single user by `uid`, a **Spring LDAP** application typically receives a few Java objects, making a `List` of results very convenient. However, for a job synchronizing 200,000 entries, calling `ldapTemplate.search(query, mapper)` can cause the JVM to retain hundreds of thousands of objects simultaneously. An alternative strategy is **processing each entry via a callback**, immediately forwarding required data to a consumer and dropping references. Both approaches map LDAP entries to application data, but differ in where results are stored and their processing lifecycle.

This lesson belongs to the **Performance** chapter of the **SPRING_LDAP** module. You will compare `AttributesMapper`, `ContextMapper`, `NameClassPairCallbackHandler`, and how `LdapTemplate`, `LdapClient`, or ODM APIs return data; evaluate effects on heap, GC, connections, and error handling; combine callbacks with pagination for very large datasets; and design benchmarks that verify correctness, TLS, and directory permissions.

## 1. Three stages in an LDAP search

Consider a hypothetical directory with base `dc=example,dc=org` and users across multiple OUs under `ou=people`. The application needs to read `uid`, `cn`, and `mail` for `inetOrgPerson` entries.

```mermaid
flowchart LR
    A["LDAP server"] -->|"SearchResultEntry"| B["JNDI / LdapTemplate"]
    B --> C["Read Attributes or context"]
    C --> D["Map to UserRow"]
    D --> E{"Handling strategy?"}
    E -->|"Return List"| F["Retain UserRow in List"]
    E -->|"Callback"| G["Process and release references"]
    F --> H["Service / API / export"]
    G --> H
```

There are three stages to distinguish:

1. **Server-side search:** base DN, scope, filter, ACLs, and indexes determine the matched entries. A callback does not inherently change this cost.
2. **Receiving and mapping:** JNDI supplies `SearchResult` or `Attributes`; the application constructs DTOs or entities. Every entry still must be transferred and processed.
3. **Retaining vs. consuming results:** the application can accumulate every DTO into a `List` or process each entry and drop references. This is the main difference covered in this lesson.

**Key rule:** `AttributesMapper` is a **per-entry mapping callback**, yet the `LdapTemplate.search(query, AttributesMapper<T>)` overload **still collects every mapped value into a `List<T>`**. To avoid building an aggregate list on the Spring LDAP side, select an overload using `NameClassPairCallbackHandler` or an equivalent traversal mechanism verified for your version.

## 2. APIs that are easy to confuse

| API / usage | Unit received by callback | Return value of search call | Application memory profile |
| --- | --- | --- | --- |
| `LdapTemplate.search(query, AttributesMapper<T>)` | `Attributes` of each entry | `List<T>` | Retains mapped `T` objects until the list is released |
| `LdapTemplate.search(query, ContextMapper<T>)` | Entry context, typically `DirContextOperations` | `List<T>` | Still collects results into a list; can read DN and context metadata |
| `LdapTemplate.search(query, NameClassPairCallbackHandler)` | `NameClassPair`, typically `SearchResult` for searches | `void` | Can process each entry without building an aggregate list |
| Callback that calls `list.add(...)` | Each entry | `void` | Memory **still** grows with entry count |
| Fetching multiple pages then `all.addAll(page)` | Each page holds many entries | Combined list after traversal | LDAP/pool paginates, yet JVM still accumulates all entries |
| Paginating and processing per page | Bounded-size batches | Depends on implementation | Can keep memory bounded by batch size |
| ODM `find(...)` returning an entity list | Mapped entity | Typically `List<Entity>` | Incurs entity collection and loaded field retention |
| API named `Stream` | Depends on implementation and version | `Stream<T>` | **Never infer automatically** that the LDAP connection reads lazily or uses constant memory |

`ContextMapper` is useful when mapping needs the DN or context metadata; `AttributesMapper` fits when only attribute values are needed. Both enable concise mapping code, but in overloads returning a `List`, the application still needs enough heap for all mapped results.

`LdapClient` offers a fluent syntax in supported versions; ODM provides entry-to-entity mapping. Using a higher-level API does not automatically reduce entry counts or total retained memory. When optimizing, examine **the actual return type and how the library executes iteration**, not method names like `map` or `stream`.

## 3. Approach 1: mapping and collecting results into a `List`

This approach is easy to read and well suited to small, bounded queries.

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record UserRow(String uid, String commonName, String email) {}

class UserLookup {
    private final LdapTemplate ldapTemplate;

    UserLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    List<UserRow> searchUsers(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")                    // Relative base of ContextSource
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")      // Exclude jpegPhoto
            .countLimit(2)                       // Expect at most one uid
            .timeLimit(2000)
            .where("uid").is(uid);               // Escapes filter value

        return ldapTemplate.search(
            query,
            (AttributesMapper<UserRow>) attrs -> new UserRow(
                first(attrs, "uid"),
                first(attrs, "cn"),
                first(attrs, "mail")
            )
        );
    }

    private static String first(Attributes attrs, String name)
            throws NamingException {
        Attribute value = attrs.get(name);
        return value == null || value.size() == 0
            ? null
            : String.valueOf(value.get());
    }
}
```

Assuming `LdapContextSource.setBase("dc=example,dc=org")`: the query base `ou=people` searches the people branch under that suffix. `SUBTREE` is used because users may reside in child OUs; if all users live directly under one OU, `ONELEVEL` may be preferable.

In the example, the server may return 0, 1, or multiple results (or raise a limit error), so business logic must handle all cases; `countLimit(2)` **does not replace uniqueness constraints and truncated-result checks**. For login, simply reading a profile by uid also **does not replace user bind** for password verification.

### Why is this approach convenient?

- All objects are in memory for filtering, local sorting, or passing to another service.
- Easy to unit test mapping from `Attributes`, easy to handle small entry counts.
- All LDAP lifecycle steps are managed by the library, including acquiring and closing/returning the context after the search.
- Mapping errors surface during the search; once search succeeds, the list is ready to use.

However, `List<UserRow>` is a **complete result set** on the client. With 100,000 entries, the program allocates 100,000 DTOs, retained strings, and list elements; if it also parses large attributes or serializes to JSON, heap and GC can grow substantially.

### A short mapper does not mean low memory

The following snippet looks compact:

```java
List<String> names = ldapTemplate.search(
    query,
    (AttributesMapper<String>) attrs ->
        String.valueOf(attrs.get("cn").get())
);
```

Spring LDAP still collects every `String` returned by the mapper. If 80,000 people match, `names` can still hold 80,000 strings. Returning only one field from the mapper shrinks each element, **but does not change the fact that the list grows with the result count**.

Chaining `.stream()` afterward does not solve it either:

```java
ldapTemplate.search(query, mapper)  // Search has already collected List<T>.
    .stream()
    .forEach(this::process);
```

The `Stream` here only iterates over the list **after** all entries have been mapped. For methods like `searchForStream(...)` in supporting Spring LDAP versions, read the contract and implementation carefully to verify whether results are materialized first; seeing a `Stream<T>` return type is insufficient to assume constant memory or incremental server streaming.

## 4. Approach 2: processing each entry via `NameClassPairCallbackHandler`

Spring LDAP provides this overload:

```java
void LdapTemplate.search(
    LdapQuery query,
    NameClassPairCallbackHandler callbackHandler
);
```

In a regular search, the handler receives a `SearchResult` typed as `NameClassPair` for each traversed entry. Instead of returning a list, the code processes the item immediately and drops the reference.

```java
import java.util.function.Consumer;

import javax.naming.NameClassPair;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.NameClassPairCallbackHandler;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record ExportUser(String uid, String name, String email) {}

class UserExportReader {
    private final LdapTemplate ldapTemplate;

    UserExportReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    void forEachUser(Consumer<ExportUser> sink) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid", "cn", "mail")
            .where("objectClass").is("inetOrgPerson");

        NameClassPairCallbackHandler handler = pair -> {
            // For an LDAP search, the received item is a SearchResult.
            if (!(pair instanceof SearchResult result)) {
                throw new IllegalStateException(
                    "Expected LDAP SearchResult, got: " + pair.getClass());
            }

            Attributes attrs = result.getAttributes();
            ExportUser user = new ExportUser(
                requiredString(attrs, "uid"),
                optionalString(attrs, "cn"),
                optionalString(attrs, "mail")
            );
            sink.accept(user);  // Process immediately; no global List here.
        };

        ldapTemplate.search(query, handler);
    }

    private static String requiredString(Attributes attrs, String name)
            throws NamingException {
        Attribute value = attrs.get(name);
        if (value == null || value.size() == 0) {
            throw new NamingException("Missing required attribute: " + name);
        }
        return String.valueOf(value.get());
    }

    private static String optionalString(Attributes attrs, String name)
            throws NamingException {
        Attribute value = attrs.get(name);
        return value == null || value.size() == 0
            ? null
            : String.valueOf(value.get());
    }
}
```

Key differences:

- `NameClassPairCallbackHandler` **does not return DTOs for the library to collect**. The library invokes `handleNameClassPair(...)` for each result while iterating the `NamingEnumeration`.
- `sink` receives the mapped `ExportUser`. If it writes straight to the destination and drops references, the application avoids retaining a full list of all users.
- `sink` **must not retain** `SearchResult`, `Attributes`, or the JNDI context for use after the search ends. Copy only the required fields into an immutable DTO inside the callback scope.
- In the example, `uid` is treated as a required field. For other schemas, swap in the appropriate attribute (for instance, Active Directory may use `sAMAccountName` depending on the task).
- If `sink` throws a `RuntimeException`, the search may abort mid-way while earlier items already had side effects. Design recovery and idempotency for data writes.

**Using a callback does not mean the server sends only one entry per request.** LDAP/JNDI still buffers at the provider layer, the server still executes the search, and a huge search can still hit size/time limits. The clearest controllable benefit is **avoiding an application-level `List` holding every DTO**.

### An implementation mistake that defeats the benefit

```java
List<ExportUser> everyone = new ArrayList<>();

ldapTemplate.search(query, (NameClassPairCallbackHandler) pair -> {
    SearchResult result = (SearchResult) pair;
    everyone.add(mapEntry(result.getAttributes()));
});

// This still collects all results, only changing the API.
```

If the callback appends every result into a shared list, peak heap still scales with N. What matters is not "whether a callback is used", but **how long objects remain live after the callback**.

## 5. Exact comparison of memory, GC, latency, and resources

| Perspective | Mapper returning `List<T>` | Per-entry callback |
| --- | --- | --- |
| Peak heap from mapped DTO set | Typically grows linearly with N | Can stay near constant if the sink does not retain results |
| GC pressure | More objects kept alive longer | Can drop, though short-lived DTOs are still allocated |
| LDAP server search time | Driven by base/filter/index/ACL | Unchanged if the query is identical |
| Network transfer volume | Driven by entry/attribute count | Essentially identical for the same logical search |
| Mapping error at entry N | Search fails before returning list normally | Prior entries may already have been processed/written |
| Convenience for API responses | Easy to return a list for small result sets | Requires a sink, batching, or pagination at the API layer |
| Connection usage | Holds context for the search duration | If the sink is slow, can hold the connection much longer |
| Decoupling processing from LDAP reads | After search finishes, list is independent | Must copy data/flush batches before the context closes |
| Downstream transaction management | Can write after reading completely | Requires checkpoints, per-batch transactions, and idempotency |

Very approximate memory model:

```text
Mapper + List:
  Result peak memory ≈ N × (DTO + retained strings/byte[])
                     + list backing array and intermediate objects

Callback + non-retaining sink:
  Result peak memory ≈ currently processed DTO
                     + bounded buffer/batch
                     + temporary data used by JNDI/provider
```

**Hypothetical** example: 100,000 DTOs plus retained strings average roughly 500 bytes/entry. Retained objects alone could take around 50 MB (decimal), excluding lists, JNDI, GC, TLS, or binary data. With a callback and batches of 200 entries, the retained DTO footprint per batch can be dramatically smaller. **This is not an actual benchmark or a JVM byte guarantee**: string size, object layout, compressed oops, caches, and providers all affect real memory.

### What does O(N) mean in this context?

- A `List` holding N mapped objects has **O(N) memory complexity** for the application's result set.
- A callback that processes and drops references can keep **O(1)** or **O(B)** mapped objects held by the application, where B is the batch size.
- That **does not guarantee the entire LDAP stack uses O(1) memory**: JNDI, sockets, TLS, the server, and downstream systems still maintain buffers.
- The total entries examined by the server may not change; callbacks optimize result management, not selective querying.

End-to-end latency does not automatically drop either: if the sink writes each DTO to a database over the network, the callback can stretch out a single LDAP search, impacting the context pool and other requests. Measure **both connection hold duration** and total workload completion time, not heap alone.

## 6. Batch processing: balancing memory and throughput

Calling a database or HTTP endpoint for **every** entry from a callback usually creates N downstream round trips. A middle-ground design collects **up to B DTOs** into a batch, writes once, and clears the buffer. That way you still avoid retaining all N items.

```java
import java.util.ArrayList;
import java.util.List;

interface UserBatchStore {
    // Implementation must have an idempotent write policy and error handling.
    void upsertBatch(List<ExportUser> users);
}

class SyncService {
    private static final int BATCH_SIZE = 200;

    private final UserExportReader reader;
    private final UserBatchStore store;

    SyncService(UserExportReader reader, UserBatchStore store) {
        this.reader = reader;
        this.store = store;
    }

    void synchronize() {
        List<ExportUser> batch = new ArrayList<>(BATCH_SIZE);

        reader.forEachUser(user -> {
            batch.add(user);
            if (batch.size() >= BATCH_SIZE) {
                // Snapshot so the implementation does not hold the list about to be cleared.
                store.upsertBatch(List.copyOf(batch));
                batch.clear();
            }
        });

        if (!batch.isEmpty()) {
            store.upsertBatch(List.copyOf(batch));
            batch.clear();
        }
    }
}
```

Here, memory retained by the application for the sync list is bounded around B elements. However, the batch **is written while the LDAP callback is running**: if the database slows down, the LDAP context may be held for a long time. This pattern suits workloads where downstream is sufficiently fast and concurrent jobs are limited; it is not optimal for every workload.

Things to verify:

1. Does `upsertBatch` guarantee the input list is not modified after return? `List.copyOf` provides an isolated snapshot.
2. If the final batch has 37 entries, is it flushed? Yes, in the example above.
3. If batch 10 fails, were the prior 9 batches already committed? Handle *partial* state and idempotent retries.
4. If the application stops mid-run, how does it resume without corrupting data? Use source/identifier checkpoints and a dedup strategy, not just an in-JVM `lastIndex` variable.
5. If multiple workers run concurrently, will they hit LDAP server or connection pool limits? Cap concurrency.

### Decoupling LDAP reads from downstream with a bounded queue

Another pattern uses a producer reading LDAP and pushing DTOs onto a **bounded** queue, with a consumer writing batches to the database:

```mermaid
flowchart LR
    A["LDAP Search + callback"] -->|"Push UserRow"| B["Bounded queue (max B)"]
    B --> C["Batch writer"]
    C --> D["Database / file"]
    E["Queue full"] -. "Backpressure" .-> A
```

However, a queue is no silver bullet: if the consumer is slow, the producer **must wait** to avoid unbounded memory growth, so the LDAP context can still stay open for a long time. For asynchronous processing, always copy into immutable DTOs before enqueuing; never pass `SearchResult`/`Attributes` or `DirContext` outside the callback.

To fully decouple LDAP connection hold time from slow downstream writes, **use a paged search to fetch a small batch, close/finish the batch scope cleanly per protocol, and then process** or hand the copied batch to a managed staging layer. Under RFC 2696, cookies and server state may require keeping the same connection across pages, so you cannot arbitrarily open/close contexts between pages on every server. Design decisions must align with the protocol, specific server, and deadlines.

## 7. Combining callbacks with result limits and LDAP paging

When 10 username suggestions are needed, a `List<T>` with `countLimit(10)` is usually sufficient. When **traversing all 500,000 entries** to sync, a callback alone does not solve:

- The directory server's `sizeLimit`.
- `timeLimit` or read timeouts.
- Unindexed searches, returning too many attributes, or huge binary payloads.
- Holding one connection across a very long search.
- Consistency when entries change mid-traversal.

The standard solution is **LDAP Simple Paged Results** (RFC 2696): request the first page with a page size, receive entries and a cookie from the server; send the cookie in the next request; an empty cookie ends the sequence. Processing each page via a callback and dropping the batch reduces memory while respecting server limits.

### 7.1. Example with `SearchControls`, processor, and single context

The example below illustrates **Spring LDAP 3.3 / 4.0** using `PagedResultsDirContextProcessor`. In newer APIs, this class has been deprecated in favor of `PagedResultsControlExchangeDirContextProcessor`; verify your exact library version and corresponding processor initialization before applying.

```java
import java.util.function.Consumer;

import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.control.PagedResultsDirContextProcessor;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.NameClassPairCallbackHandler;
import org.springframework.ldap.core.support.SingleContextSource;

class PagedUserReader {
    private static final int PAGE_SIZE = 200;

    private final ContextSource contextSource;

    PagedUserReader(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    void forEachUid(Consumer<String> consumer) {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});
        controls.setTimeLimit(3000);

        // Cookie is updated by the processor after each paged response.
        PagedResultsDirContextProcessor page =
            new PagedResultsDirContextProcessor(PAGE_SIZE);

        SingleContextSource.doWithSingleContext(
            contextSource,
            (LdapOperations ops) -> {
                do {
                    ops.search(
                        "ou=people",
                        "(objectClass=inetOrgPerson)",
                        controls,
                        (NameClassPairCallbackHandler) pair -> {
                            SearchResult result = (SearchResult) pair;
                            var attr = result.getAttributes().get("uid");
                            if (attr == null || attr.size() == 0) {
                                throw new IllegalStateException(
                                    "uid attribute is required");
                            }
                            consumer.accept(String.valueOf(attr.get()));
                        },
                        page
                    );
                } while (page.hasMore());

                return null;
            }
        );
    }
}
```

Points to understand before copying this pattern:

- `SingleContextSource` maintains one context across searches inside the callback. Many servers bind cookies to the **same connection**, so opening a brand-new context between pages can invalidate the cookie.
- `PAGE_SIZE` is the requested page size, not `SearchControls.setCountLimit(PAGE_SIZE)`. A size limit is not a cursor and can truncate results.
- `page.hasMore()` uses the server's response. Never rely on `returnedEntryCount < PAGE_SIZE` because the last page and server behavior can vary.
- Do not accumulate a `List` across pages; `consumer` receives each `uid`. If the consumer adds items into a huge list itself, memory savings are lost.
- Production code must add an overall deadline, page/concurrency caps, server paging support checks, invalid-cookie handling, network error handling, security, and downstream idempotency.
- If the LDAP server returns many entries while data changes between pages, RFC 2696 **does not inherently guarantee snapshot isolation**. High-accuracy synchronization requires change tracking or server-appropriate duplicate/omission safeguards.

**Mid-traversal failure note:** the callback already wrote some entries to the DB and then the server timed out on a later page. The entire export must be marked *incomplete*. Do not treat already-written data as a full snapshot, and do not blindly retry using an expired cookie. Design restart/idempotency around stable keys and server sync mechanisms.

## 8. Choosing callback, List, or paging by use case

| Problem | Suitable approach | Reason |
| --- | --- | --- |
| Fetch one account by uid | `searchForObject`/single query, or `List` with 0/1/>1 checks | Minimal data; result semantics must be explicit |
| Autocomplete up to 20 suggestions | `AttributesMapper` + `List`, explicit limit | Simple and bounded entry count |
| User list with 100 items/page | LDAP paging or bounded query per design | No need to hold the entire directory per request |
| Export 300,000 users to a file | Paging + callback/batch writer | Lowers memory; controls errors and performance |
| Periodic sync of small changes | Incremental/change tracking if supported by server | Avoids repeated full scans |
| Count total matching entries | Callback incrementing a counter or server-supported mechanism | No need to retain full DTOs |
| Mapping rich objects with DN and metadata | `ContextMapper`/ODM with appropriate projection | Needs context metadata; watch list size |
| Group data with many multi-valued attributes | Restrict attributes and process per entry/batch | Avoids pulling unneeded large payloads |

With **LDAP Object-Directory Mapping (ODM)**, `find(...)` returning `List<Entity>` is unsuitable for massive full exports if all entities remain in memory. Use projection queries to lean DTOs, template-level callbacks, or version-appropriate pagination. When loading partial attributes, never use a partially populated entity to overwrite/clear attributes that were never fetched.

**No API replaces query design:** always choose the right base DN branch, proper scope, safely escaped and selective filter, and minimal returning attributes. Pooling and TLS manage connections safely; they cannot shrink a huge list's memory if the application intentionally holds N DTOs.

## 9. Common callback pitfalls

### 9.1. Mid-search side effects without marking partial status

With `List` collection, a failure at entry 500 causes the search call to fail before the caller uses the list. With a callback, the first 499 entries **may already have been written successfully**. Categorize outcomes: complete, partial failure, retryable, or needs reconciliation. Record checkpoints only after a batch commits, and prevent duplicate side effects on retries.

LDAP provides no multi-entry transaction across a whole search/export. Nor does the target database transaction automatically wrap the LDAP search. If atomicity is required at the destination, consider staging tables, run IDs, publishing snapshots only after job success, or explicit rollback support.

### 9.2. Slow I/O inside the callback

`NameClassPairCallbackHandler` runs while the library iterates search results. Slow HTTP calls or DB writes inside the handler extend how long the context is held, potentially raising pool wait times for other requests. Measure **callback time per entry**, **LDAP context hold duration**, and **total job runtime**. Avoid external calls per entry; use batching and bounded concurrency.

### 9.3. Retaining JNDI objects after the callback returns

A `SearchResult` holds JNDI objects and should never be pushed straight into a queue or cache for another thread. Copy needed values into immutable DTOs; for binary attributes, check sizes and clone byte arrays when clear ownership is needed. Never retain `DirContext` in a singleton or use it after Spring has closed/returned it to the pool.

### 9.4. Hiding timeout, referral, and size limit errors

`LdapTemplate` translates `NamingException` into Spring exceptions. Directory servers may also send partial results before reporting `sizeLimitExceeded`, `timeLimitExceeded`, or referral errors. In a callback, having processed several entries **does not mean the search completed**. Never catch all exceptions and return "success" merely because `counter > 0`. Implement proper error classification and bounded retries; never retry indefinitely.

### 9.5. Failing to check missing or multi-valued fields

If a query requests only `uid,cn,mail`, reading `jpegPhoto` in the callback will naturally yield `null`. Missing fields can also stem from ACLs or schema. For multi-valued `member` or `memberOf`, `Attribute.get()` returns only one value; iterate `NamingEnumeration<?>` and close the enumeration properly to read all values. Never pass `byte[]` to `String.valueOf` and treat it as decoded binary content.

### 9.6. Unbounded asynchronous execution

If a callback spawns a new `CompletableFuture` per entry and appends to a futures list, tasks and objects can grow without bound. Use a bounded queue/semaphore with backpressure; when capacity is full, the producer must wait, abort safely, or split work into pages/batches. Never share the same `DirContext` across multiple threads for parallel processing.

## 10. Benchmarking: what must be proven?

Hypothesis: "Given the same 100,000 LDAP entries and the same persisted data, a callback processing batches of 200 items lowers peak heap/GC compared to a List-returning mapper, while total export duration and error rates stay acceptable."

A benchmark should hold these variables constant:

- Same directory server/instance, TLS, service account, ACLs, and connection setup.
- Same base DN, scope, filter, indexes, and returning attributes.
- Same total entry count, attribute size distribution, and final output.
- Same parallel job count, page size (if used), warm-up runs, and background load.
- Same downstream sink or identical mock sink simulating processing time; comparing one variant writing to a DB against another merely building a list is unfair.

### Metrics to measure

| Metric | What to observe? |
| --- | --- |
| Peak live heap / allocation rate | Total retained DTOs and allocation rate |
| GC pause count/time | Memory pressure as entry count scales |
| End-to-end job time | Total time to read and process all entries |
| LDAP search duration / page duration | Directory call time, distinct from downstream |
| Connection pool active/pending/wait | Whether slow callback I/O starves the pool |
| Throughput (entries/sec) | Actual goal completion rate |
| Success/failure/duplicate entry counts | Correctness and retry behavior |
| LDAP bytes / returning attributes | Prevents payload differences from masking mapping effects |
| LDAP server and target DB CPU/I/O | Isolates directory bottlenecks from downstream |
| p95/p99 callback processing time | Detects outlier entries or slow sink calls |

Use Micrometer for end-to-end and callback timings alongside JFR/heap profilers for allocation and live heap. Collect metrics under identical load and multiple dataset sizes; **never look solely at averages**.

### Illustrating how to interpret results

The following figures are completely **hypothetical**, not a Spring LDAP benchmark:

| Strategy | Entries | Peak live heap (illustrative) | Total time (illustrative) | Takeaway |
| --- | ---: | ---: | ---: | --- |
| Mapper + `List` | 100,000 | 180 MiB | 20 s read + 12 s write | Retains all results before writing |
| Callback, per-entry DB write | 100,000 | 70 MiB | 190 s | Low heap but excessive round trips |
| Callback, batch of 200 | 100,000 | 75 MiB | 31 s | Low memory, balanced throughput |
| Paging 200 + callback/batch | 100,000 | 80 MiB | 36 s | Controls page size, adds cookie overhead |

With multiple threads or warm JVM caches, figures can differ substantially. A faster option is not automatically better if it causes LDAP server timeouts, leaks contexts, or drops entries during sync. **The ultimate measure is data correctness within resource and latency SLOs.**

### Minimum test suite

1. **0, 1, N entries:** both approaches must process the exact same entry set under stable conditions and equal permissions.
2. **Missing/multi-valued/binary attributes:** mapper and callback enforce a consistent data contract.
3. **Error at entry k:** confirm `List` is not consumed on search failure; callback reports partial status and accurate checkpoints.
4. **Slow downstream:** measure pool wait and heap; bounded buffers must never grow unbounded.
5. **Server size/time limits:** truncated searches are never marked "complete".
6. **Paged search:** total entries have no unexpected duplicates or gaps; final cookie and error cookies are handled.
7. **ACLs across principals:** results from account A never leak to B under context/pool reuse.
8. **TLS and sensitive info:** never log passwords, personal DNs/UIDs, photos, or raw callback contents into metric tags.

## 11. Hands-on exercise: refactoring a directory export job

### Scenario

An application uses Spring LDAP with `LdapContextSource` on `ldaps://directory.example.org:636`, base `dc=example,dc=org`. The service account has read permission only for required attributes. A nightly job syncs around 150,000 users across child OUs of `ou=people`. Fields to export are `uid`, `cn`, and `mail`. The initial implementation:

```java
LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .where("objectClass").is("inetOrgPerson");

List<UserRow> all = ldapTemplate.search(query, mapper);

// Hold a large List and then write each record to the database.
for (UserRow user : all) {
    database.save(user);
}
```

### Tasks

1. Explain why `mapper` does not avoid collecting results when the `List`-returning overload is used.
2. Rewrite using `NameClassPairCallbackHandler` and an immutable DTO, selecting only the three attributes.
3. Add a buffer of up to 200 DTOs for batch writes, ensuring the final batch is flushed.
4. Design handling for a failed batch without marking the job complete.
5. Add paged results if the directory limits entry count per search; verify cookies and connections.
6. Compare peak heap, GC, connection hold duration, and total job completion time.
7. Explain why a callback spawning unbounded futures can still cause out-of-memory errors.

**Solution hints:**

- Add `.attributes("uid","cn","mail")` to the query while keeping appropriate base/scope/filter.
- Use `ldapTemplate.search(query, (NameClassPairCallbackHandler) pair -> ...)` to receive each `SearchResult`, copy into a DTO, and pass to a consumer.
- The consumer buffers up to 200 DTOs, calls an idempotent `upsertBatch`, calls `clear()`, and flushes the remainder on search completion.
- If the LDAP search fails after several batches, the job must enter a **partial/failed** state; use a run ID and proper checkpoints to reconcile or restart with deduplication.
- If using RFC 2696, maintain the logical search and context as required by the server, ending on an empty cookie. Never assume paging guarantees a snapshot.
- If the sink is slow, reduce downstream call frequency or split into bounded pages/batches; never inflate queues indefinitely just to make callback timings look better.

### Self-check questions

**How does a callback differ from `AttributesMapper`?** `AttributesMapper` is also invoked per entry, yet `search` overloads returning `List` collect all mapped values. A `void` handler allows immediate processing without a shared list.

**Does a callback guarantee O(1) memory?** No. The sink can retain all DTOs, JNDI/providers can buffer, or an unbounded async queue can grow. Only the memory **managed and retained by the application** can be bounded by design.

**Does calling `.stream()` on the `List` after an LDAP search reduce peak heap during the search?** No, because the list is already materialized before the stream starts iterating.

**Can you write to a DB inside the callback?** Yes, though it can hold the LDAP connection longer, raise errors/latency when the DB slows down, and produce partial side effects. Enforce timeouts, batching, retries/idempotency, and connection limits.

**When should you still return a `List`?** For genuinely small queries with sensible count limits, when all results must be processed together, or when returning a small response for a request.

## 12. Implementation checklist

- [ ] Clearly distinguish overloads returning `List<T>` from overloads using `NameClassPairCallbackHandler`.
- [ ] Never confuse a per-entry mapper with avoiding whole-result accumulation.
- [ ] Never chain `.stream()` after `search(..., mapper)` and mistake it for streaming from LDAP.
- [ ] Configure base DN, scope, filter escaping, and returning attributes for the use case.
- [ ] Retain only necessary DTOs; never hold `SearchResult`, `Attributes`, or `DirContext` past the callback.
- [ ] Bound memory with bounded batches/queues; avoid unbounded futures.
- [ ] Enforce an overall deadline and bounded callback processing time so pools are not starved.
- [ ] Properly handle 0/1/multiple entries, absent fields, and size/time limit errors.
- [ ] Distinguish job states as complete/partial/failed; use checkpoints and idempotency for side effects.
- [ ] Use LDAP paging when scanning many entries if supported by server; manage cookies/contexts per protocol.
- [ ] Maintain TLS, ACLs, and authentication; never use callbacks to bypass access checks.
- [ ] Benchmark identical workloads comparing peak heap, GC, pool wait, throughput, latency, and correctness.
- [ ] Verify `LdapClient`, ODM, and processor APIs against the exact Spring LDAP version in the project.

## References

- [Spring LDAP – LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `search` overloads using `AttributesMapper`, `ContextMapper`, `NameClassPairCallbackHandler`, and return behavior.
- [Spring LDAP – Adding Missing Overloaded API Methods](https://docs.spring.io/spring-ldap/reference/adding-missing-overloaded-api-methods.html): `SearchExecutor`, callbacks, and result-collecting handlers.
- [Spring LDAP – Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): `DirContextProcessor`, Simple Paged Results, and why a single connection is needed across pages.
- [Spring LDAP – PagedResultsDirContextProcessor API](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/control/PagedResultsDirContextProcessor.html): pagination processor in Spring LDAP 3.x.
- [RFC 4511 – Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511): `SearchRequest`, `SearchResultEntry`, limits, and result codes.
- [RFC 2696 – Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696): page size, cookies, and end of a paged search sequence.
