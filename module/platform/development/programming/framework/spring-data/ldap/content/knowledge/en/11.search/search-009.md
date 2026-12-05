# Processing Results with Callbacks and Controlling Memory

## 1. Why Can a Large LDAP Query Exhaust Application Memory?

When using **Spring Data LDAP**, an application can search entries via repositories or `LdapTemplate`. APIs returning `List<T>` are convenient for small result sets, but they share an important characteristic: **every mapped object stays in the list until the method returns**.

Suppose a query returns 100,000 users, and each mapped Java object takes several KB across objects, strings, and collections. The result list alone can consume hundreds of MB of heap, before accounting for baseline application memory, the JNDI provider, caches, and temporary buffers.

A suitable approach for large result sets is a **callback**. Instead of returning the entire list, `LdapTemplate` invokes a handler once per result while iterating the `NamingEnumeration`. The application can map an entry, write a small batch, or push onto a bounded queue and release references immediately.

This lesson focuses on:

- Differences among `AttributesMapper`, `ContextMapper`, and `NameClassPairCallbackHandler`.
- Using `LdapTemplate.search(...)` with a callback to process each `SearchResult`.
- Limiting returning attributes, scope, result count, and search duration.
- Keeping memory bounded with small batches or bounded queues.
- Combining callbacks with LDAP paged results.
- Handling callback failures, slow downstreams, and truncated Searches.
- Measuring memory and throughput, and testing on large directories.

After this lesson, you will be able to select search APIs based on dataset size, implement safe callbacks, and explain the limits of streaming-style consumption.

> **Principle:** Callbacks avoid accumulating all results into a `List`, but do not magically create infinite memory or paging. To control resources, combine callbacks with attribute projection, bounded batches/queues, Search controls, and paging when appropriate.

## 2. Three Ways to Receive Results in Spring LDAP

Spring LDAP provides different mapper and callback interfaces. Choose based on how the application consumes results.

| API | Input per result | Return form | Memory characteristics |
| --- | --- | --- | --- |
| `AttributesMapper<T>` | `Attributes` | `List<T>` | `LdapTemplate` accumulates all mapped objects |
| `ContextMapper<T>` | Entry context object | `List<T>` | `LdapTemplate` accumulates all mapped objects |
| `NameClassPairCallbackHandler` | A `NameClassPair` (`SearchResult` for Search) | `void` | Handler processes each entry directly; no automatic result List |

### 2.1. `AttributesMapper`: simple when only attributes are needed

Example:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;

List<String> names = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    (AttributesMapper<String>) attrs -> {
        var cn = attrs.get("cn");
        return cn == null ? null : String.valueOf(cn.get());
    }
);
~~~

The mapper receives each entry's `Attributes` and produces a `String`. Even though each result is a small string, the method must still accumulate the full list of strings before returning.

This approach fits when:

- Result sets are clearly bounded and small.
- The caller genuinely needs the entire list.
- Each mapped object is lightweight.
- A reasonable result count limit is configured.

Do not swap a large entity for a tiny DTO and assume all memory issues are solved: if millions of entries match, `List<DTO>` still grows linearly with total element count.

### 2.2. `ContextMapper`: when entry context or ODM is needed

`ContextMapper<T>` receives the entry's context, useful when needing the DN, attributes via `DirContextOperations`, or ODM mapping:

~~~java
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;

List<PersonSummary> people = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    (ContextMapper<PersonSummary>) context -> {
        DirContextOperations entry = (DirContextOperations) context;

        return new PersonSummary(
            entry.getDn().toString(),
            entry.getStringAttribute("uid"),
            entry.getStringAttribute("cn")
        );
    }
);
~~~

This snippet also returns `List<PersonSummary>`. It is convenient for Spring LDAP-style entry mapping, not a streaming callback.

If you want full ODM entity mapping via `ObjectDirectoryMapper`, use the appropriate Spring LDAP APIs. Consider result size before calling overloads that return `List<T>`.

### 2.3. `NameClassPairCallbackHandler`: processing each SearchResult

The callback API has the signature:

~~~java
void search(
    String base,
    String filter,
    SearchControls controls,
    NameClassPairCallbackHandler handler
);
~~~

The handler has a single method:

~~~java
void handleNameClassPair(NameClassPair nameClassPair)
    throws NamingException;
~~~

For Search operations, the callback argument is typically `javax.naming.directory.SearchResult`, a subclass of `NameClassPair`. `SearchResult` exposes the entry's `Attributes`.

Key differences:

- The callback is invoked once per result.
- `LdapTemplate` does not build a `List<T>` on the application's behalf.
- The handler can convert results into DTOs, write batches, or enqueue items.
- `LdapTemplate` manages the lifecycle of `NamingEnumeration` and the LDAP context for the Search call.
- If the callback throws an exception, the Search aborts; unvisited results must not be treated as complete.

`NameClassPairCallbackHandler` **does not directly receive `DirContextOperations`**. When `Attributes` are needed, verify `SearchResult` and call `getAttributes()`. If bound objects are needed, understand `returningObjFlag` and the corresponding mapping APIs; do not assume the callback shares the same contract as `ContextMapper`.

## 3. Execution Flow of a Callback Search

~~~mermaid
sequenceDiagram
    participant S as Application service
    participant T as LdapTemplate
    participant C as ContextSource
    participant D as LDAP server
    participant H as NameClassPairCallbackHandler
    participant W as Batch / downstream sink
    S->>T: search(base, filter, controls, handler)
    T->>C: Obtain read-only DirContext
    C->>D: LDAP SearchRequest
    D-->>T: SearchResult entries
    loop Each entry in NamingEnumeration
        T->>H: handleNameClassPair(SearchResult)
        H->>H: Read Attributes, map DTO
        H->>W: Add to batch / process
    end
    T->>T: Close NamingEnumeration and context
    T-->>S: Search complete
~~~

This is a synchronous flow: the callback runs while `LdapTemplate` iterates results on the thread calling Search. It does not spawn new threads or turn the query into a reactive stream.

During iteration:

1. `LdapTemplate` acquires a context from `ContextSource`.
2. The Search is sent to the LDAP server with base, filter, and controls.
3. Each `SearchResult` is passed to the handler.
4. The handler reads requested attributes and processes the entry.
5. When the enumeration finishes, `LdapTemplate` closes the enumeration and releases the context under its lifecycle rules.

The application **must not close** `SearchResult`, `Attributes`, or `LdapTemplate`'s context inside the callback. Do not retain `SearchResult` or context-bound objects long-term; copy needed data into standalone DTOs.

## 4. Limiting Data Right at the Search Layer

Callbacks prevent accumulating results on the client. Yet if the server still has to scan the entire directory or return every attribute of every entry, network and server costs remain high.

### 4.1. Choose the narrowest base DN and scope

Three common scopes:

| Scope | Behavior | Example |
| --- | --- | --- |
| `OBJECT_SCOPE` | Only the entry at the base DN | Reading one exact OU or entry |
| `ONELEVEL_SCOPE` | Direct children of the base | Users placed directly inside an OU |
| `SUBTREE_SCOPE` | Base and all descendants | Searching users across nested child OUs |

If users sit directly under `ou=people`, `ONELEVEL_SCOPE` may suffice. Use `SUBTREE_SCOPE` when business logic genuinely requires searching across child OUs.

### 4.2. Request only required attributes

Do not request all attributes if the handler only needs `uid`, `cn`, and `entryUUID`.

~~~java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(
    new String[] {"uid", "cn", "entryUUID"}
);
controls.setReturningObjFlag(false);
controls.setTimeLimit(5_000);
controls.setCountLimit(10_000);
~~~

Meaning:

- `setReturningAttributes(...)` narrows the Search projection.
- `setReturningObjFlag(false)` tells the JNDI provider not to return bound objects; the callback in the next example only needs `SearchResult` and attributes.
- `setTimeLimit(5_000)` sets the JNDI `SearchControls` search time limit, in milliseconds.
- `setCountLimit(10_000)` caps the number of results returned for this Search.

**Count limit is not page size.** If a query could exceed 10,000 entries, results may be truncated and Search may throw `SizeLimitExceededException`. Never mark a scan complete if limits prevented reading all data. For large datasets, use paged results while still respecting server limits.

Some attributes such as `entryUUID` are operational attributes and may need to be requested explicitly. Different directories expose different stable IDs; Active Directory commonly uses binary `objectGUID`.

### 4.3. Use a filter builder instead of string concatenation

~~~java
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(new EqualsFilter("departmentNumber", departmentNumber));

String encodedFilter = filter.encode();
~~~

Use `EqualsFilter` to encode assertion values per LDAP filter syntax. Never write:

~~~java
// UNSAFE: input can alter the filter structure.
String filter = "(departmentNumber=" + departmentNumber + ")";
~~~

LDAP filter escaping (RFC 4515) differs from DN escaping (RFC 4514). Callbacks do not make filters safe; construct safe filters before invoking Search.

## 5. Callback Example Processing Entry by Entry

Suppose an application needs to iterate employees under `ou=people`, fetch only DN, `uid`, and `cn`, and write in small batches.

### 5.1. DTO and sinks

~~~java
import java.util.List;

public record PersonSummary(
    String dn,
    String uid,
    String commonName
) {}

public interface PersonSink {
    void upsertBatch(List<PersonSummary> people);
}

public interface QuarantineSink {
    void record(String dn, String safeReason);
}
~~~

`PersonSink` should perform idempotent upserts keyed by a stable identifier if the directory provides one. `QuarantineSink` should persist error records durably. Both interfaces are application abstractions, not built-in Spring LDAP classes.

### 5.2. Callback with bounded batching

~~~java
import java.util.ArrayList;
import java.util.List;

import javax.naming.NameClassPair;
import javax.naming.NamingException;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.core.NameClassPairCallbackHandler;

public final class PersonBatchHandler
        implements NameClassPairCallbackHandler {

    private static final int BATCH_SIZE = 250;

    private final List<PersonSummary> buffer =
        new ArrayList<>(BATCH_SIZE);

    private final PersonSink sink;
    private final QuarantineSink quarantine;

    public PersonBatchHandler(
            PersonSink sink,
            QuarantineSink quarantine) {
        this.sink = sink;
        this.quarantine = quarantine;
    }

    @Override
    public void handleNameClassPair(NameClassPair pair)
            throws NamingException {

        if (!(pair instanceof SearchResult)) {
            throw new NamingException(
                "Search callback did not receive SearchResult"
            );
        }

        SearchResult result = (SearchResult) pair;
        Attributes attributes = result.getAttributes();
        String dn = result.getNameInNamespace();

        String uid = readString(attributes, "uid");
        String cn = readString(attributes, "cn");

        if (uid == null || uid.isBlank()) {
            quarantine.record(dn, "missing-required-uid");
            return;
        }

        buffer.add(new PersonSummary(dn, uid, cn));

        if (buffer.size() >= BATCH_SIZE) {
            flush();
        }
    }

    public void flush() {
        if (buffer.isEmpty()) {
            return;
        }

        // Sink receives an immutable copy; buffer is cleared only after a successful write.
        sink.upsertBatch(List.copyOf(buffer));
        buffer.clear();
    }

    private static String readString(
            Attributes attributes,
            String attributeName) throws NamingException {

        var attribute = attributes.get(attributeName);
        return attribute == null
            ? null
            : String.valueOf(attribute.get());
    }
}
~~~

Key points to note:

- `NameClassPairCallbackHandler` receives `NameClassPair`; for Search, code checks and casts to `SearchResult`.
- `SearchResult.getAttributes()` contains only the attributes returned by the Search.
- `getNameInNamespace()` retrieves the full name if supported by the JNDI provider. If the provider does not support full names, combine the relative name with the search base using `LdapName`/`LdapNameBuilder` rather than `split(",")` or string concatenation.
- The handler holds at most `BATCH_SIZE` DTOs before invoking the sink.
- `List.copyOf(buffer)` passes an independent list to the sink.
- The buffer is cleared only after the sink succeeds; a downstream error halts the callback and propagates to the caller.
- Entries missing `uid` are recorded in quarantine. If writing to quarantine fails, the exception must propagate so the Search is not treated as complete.

Reading `String.valueOf(attribute.get())` assumes the attribute is a single string value. For multi-valued attributes, iterate `NamingEnumeration<?>`; for binary attributes such as `objectGUID` or photos, handle `byte[]` per schema rather than converting with `String.valueOf`.

### 5.3. Invoking Search with the callback

~~~java
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

public void exportPeople(
        LdapTemplate ldapTemplate,
        PersonSink sink,
        QuarantineSink quarantine,
        String departmentNumber) {

    AndFilter filter = new AndFilter();
    filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
    filter.and(new EqualsFilter("departmentNumber", departmentNumber));

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setReturningAttributes(
        new String[] {"uid", "cn", "entryUUID"}
    );
    controls.setReturningObjFlag(false);
    controls.setTimeLimit(5_000);
    controls.setCountLimit(10_000);

    PersonBatchHandler handler =
        new PersonBatchHandler(sink, quarantine);

    // Each result is passed to the handler; no result List is built.
    ldapTemplate.search(
        "ou=people",
        filter.encode(),
        controls,
        handler
    );

    // Flush the final batch only after the Search completes successfully.
    handler.flush();
}
~~~

This is a synchronous callback Search. Full batches may already have been written while the enumeration ran. The final partial batch smaller than 250 is written only after Search completes normally.

If Search throws an exception before finishing:

- Batches already written successfully by the sink may remain persisted.
- The final buffer has not been flushed.
- The overall export must not be marked complete.
- A re-run may re-read previously written entries; the sink must be idempotent to avoid creating duplicates.
- If exact resume is required, persist progress by stable ID/page or run manifest rather than relying solely on an in-memory counter.

## 6. Callbacks Do Not Automatically Mean O(1) Memory

Callbacks avoid holding a `List` of all results, yet actual memory still depends on several factors:

~~~text
Total process memory
  = baseline application memory
  + current SearchResult/Attributes
  + callback buffer
  + downstream queue
  + JNDI/provider and network buffers
  + temporary objects from mapping/logging
~~~

If a callback holds only one DTO and writes immediately, application-side memory stays nearly flat with respect to total result count. If it buffers batches of 250 items, memory scales with batch size and DTO size. If an unbounded queue is used, the callback can push every result into the queue and bring the memory problem right back.

### 6.1. Comparing result retention strategies

Suppose Search returns 200,000 entries:

| Processing style | Application memory | When appropriate |
| --- | --- | --- |
| `search(..., AttributesMapper)` returning `List<T>` | Grows with full result set | Small sets where caller needs the entire List |
| `search(..., ContextMapper)` returning `List<T>` | Grows with all mapped objects | Context/ODM mapping needed and bounded set |
| Callback writing entry by entry | No full List retained; bounded by current object and sink | Export/ETL or sequential processing |
| Callback + batch of 250 | Bounded by active batch size | Batch database writes |
| Callback + bounded queue | Bounded by queue capacity and worker batches | Decoupling producer/consumer with backpressure |
| Callback + unbounded queue | Can grow with total result set | Never use for unbounded/unknown sizes |

Do not use "constant memory" as an absolute guarantee. The JNDI provider, LDAP server, TLS buffers, drivers, and downstream layers may retain temporary buffers. The goal is to **bound the memory actively accumulated by the application**.

### 6.2. Batch size is a trade-off

Too small a batch:

- Many database or HTTP calls.
- High transaction overhead.
- Potentially lower throughput.

Too large a batch:

- Holds many DTOs in heap.
- Longer transactions.
- Retrying a failed batch wastes more work.
- Higher latency before data is persisted.

Measure according to DTO size, sink latency, worker count, and database limits. Start with a moderate batch size, then measure throughput and heap rather than picking one fixed magic number for every system.

## 7. Using a Bounded Queue to Decouple Search from Downstream

If database work inside the callback holds the LDAP context open too long, you can split the callback into a producer pushing DTOs onto a queue and workers draining the queue.

~~~mermaid
flowchart LR
    A["LDAP Search"] --> B["Callback producer"]
    B --> C["Bounded queue"]
    C --> D["Worker 1"]
    C --> E["Worker 2"]
    C --> F["Worker N"]
    D --> G["Idempotent sink"]
    E --> G
    F --> G
~~~

Example:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<PersonSummary> queue =
    new ArrayBlockingQueue<>(500);
~~~

Inside the callback:

~~~java
queue.put(summary);
~~~

When the queue is full, the producer blocks until workers free space. That provides **backpressure**: the LDAP read pace naturally slows down to match downstream throughput.

Keep in mind:

- `put` can block the callback, keeping the LDAP Search and context open while waiting.
- The queue must have finite capacity; an unbounded `LinkedBlockingQueue` can cause OOM.
- If a worker fails, you need a retry/poison-message policy and a way to stop the producer.
- Never drop entries when `offer` returns `false`; retry enqueueing or fail the Search.
- If workers call back into LDAP per entry, they borrow additional contexts while the callback still holds one. Small pools can exhaust or deadlock. Include all needed fields in the DTO or orchestrate follow-up Searches in batches.
- If the process crashes, an in-memory queue loses queued items; use a manifest/checkpoint or durable queue if resume is required.

For simple exports, synchronous batch writes in the callback are easier to operate. Introduce a bounded queue only when measurements show clear benefit from decoupling producer and consumers.

## 8. Paged Results: Bounding How Much the Server Returns Per Round Trip

Callbacks prevent the application from accumulating a huge `List`. Still, a Search may ask the server to return hundreds of thousands of entries in a single operation. **Paged Results Control** (RFC 2696) asks the server to return pages one at a time, e.g., 500 entries per page.

The two mechanisms solve two distinct problems:

- **Callback:** controls how the application consumes each result without building a large List.
- **Paging:** controls how many results the server sends per Search round trip.

Both can be combined.

### 8.1. Paging with a callback on Spring LDAP 4.1+

Spring LDAP 4.1+ provides `PagedResultsControlExchangeDirContextProcessor`. Paged results require **the same underlying LDAP connection** across pages. Use `SingleContextSource.doWithSingleContext(...)` to pin the same connection throughout the paging loop.

~~~java
import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.support.SingleContextSource;

public void exportPaged(
        ContextSource contextSource,
        String encodedFilter,
        PersonBatchHandler handler) {

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setReturningAttributes(
        new String[] {"uid", "cn", "entryUUID"}
    );
    controls.setReturningObjFlag(false);
    controls.setTimeLimit(5_000);

    PagedResultsControlExchangeDirContextProcessor paging =
        new PagedResultsControlExchangeDirContextProcessor(500);

    SingleContextSource.doWithSingleContext(
        contextSource,
        (LdapOperations operations) -> {
            do {
                operations.search(
                    "ou=people",
                    encodedFilter,
                    controls,
                    handler,
                    paging
                );
            } while (paging.hasMore());

            return null;
        },
        true,  // Use a read-only context for Search.
        false, // Do not ignore PartialResultException.
        false  // Do not ignore NameNotFoundException.
    );

    // Flush the final batch after all pages complete.
    handler.flush();
}
~~~

This example assumes `LdapTemplate` and `ContextSource` target the same directory and `encodedFilter` was safely constructed. You can invoke `operations.search(...)` with a callback and a `DirContextProcessor` to attach request/response controls to the Search.

**Do not omit `SingleContextSource`** in a paging loop just because every `search` call reuses the same processor. If the connection changes between pages, the cookie may become invalid. Spring LDAP also supports holding a context in an appropriate transaction, but do not open long transactions solely to replace connection scoping without understanding the consequences.

`PagedResultsControlExchangeDirContextProcessor` was introduced in Spring LDAP 4.1. In older versions, the common API is `PagedResultsDirContextProcessor`; check your installed version and documentation. In current APIs, the older class has been superseded by the new processor.

### 8.2. A paging cookie is not a durable checkpoint

An RFC 2696 cookie resumes an active paged Search sequence. It does not prove entries were persisted in the destination database and is not a long-lived sync cursor.

If the process dies mid-paging:

- Already-written batches may exist.
- The in-flight page may be incomplete.
- The cookie may become invalid if the connection or server changes.
- You must re-run the Search within a safe window or use a directory-supported resume mechanism.
- The sink must be idempotent to handle duplicate candidates.

Do not persist cookies and reuse them indefinitely across deployments, failovers, or reconnects. When long-term change tracking is required, distinguish paging controls from LDAP Content Synchronization (RFC 4533) or vendor changelogs/DirSync.

### 8.3. Page size and callback batch size are two separate settings

| Setting | What it controls | Example |
| --- | --- | --- |
| LDAP page size | Entries the server returns per page | 500 |
| Callback batch size | DTOs the application buffers before writing to sink | 250 |
| Queue capacity | DTOs waiting for workers | 500 |
| Worker concurrency | Consumers running in parallel | 4 |

A page size of 500 does not mean the callback accumulates 500 objects. The callback can flush every 250 entries within a page. Conversely, if the callback never flushes and retains the entire page, memory grows with page size.

## 9. Scope, Count Limit, Time Limit, and Incomplete Results

A callback may process entries received before the server reports an error. That does not mean the overall Search succeeded.

### 9.1. Common limits and failures

| Situation | Meaning | Action |
| --- | --- | --- |
| `SizeLimitExceededException` | Server/client capped result count | Do not mark scan complete; use paging or adjust scope/permissions |
| `TimeLimitExceededException` | Search exceeded server time allowance | Narrow filter/base, tune indexes, or partition scope |
| `CommunicationException` | Connection dropped | Keep checkpoint, resume/re-scan per policy |
| `PartialResultException` | Partial results, often tied to referrals/provider | Handle referrals or mark scan incomplete |
| `NameNotFoundException` at base | Search base missing or invisible | Check base DN and ACLs; never blindly treat as valid empty |
| Invalid paging cookie | Page sequence cannot continue | Abort sequence and restart from a safe window |
| Callback throws exception | Handler failed on an entry or downstream failed | Search stops; record status and do not commit scan complete |

Some `LdapTemplate` configurations can ignore exceptions like `NameNotFoundException` or `PartialResultException` per policy. Know your active configuration before concluding a Search completed normally.

### 9.2. Counting results does not equal knowing the true total

You can use a callback to count:

~~~java
import java.util.concurrent.atomic.LongAdder;
import org.springframework.ldap.core.NameClassPairCallbackHandler;

LongAdder count = new LongAdder();

NameClassPairCallbackHandler counter = pair -> count.increment();

ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    controls,
    counter
);
~~~

This counts the results received by the callback. It is not necessarily the total number of entries in the directory if the Search hit limits, errors, unhandled referrals, or partial results.

Some servers provide an estimated result size via the paged response control, yet that estimate may be absent or approximate. Never use an estimated count as proof of a complete scan.

### 9.3. Never mark completion before the callback Search returns normally

Safe pattern:

~~~java
boolean completed = false;

try {
    ldapTemplate.search(base, encodedFilter, controls, handler);
    handler.flush();
    completed = true;
} finally {
    if (!completed) {
        // Record incomplete scan status.
        // Already committed batches are kept and will be deduplicated on re-run.
    }
}
~~~

In a real system, `completed` must be persisted durably in a run manifest, not merely kept in a local variable. If the final `flush()` fails, the Search may have finished reading while the downstream has not finished persisting; the run must not be considered successful.

## 10. Error Handling Inside Callbacks

### 10.1. Data error on a single entry

For example, an entry lacks `uid` or has a value incompatible with mapping. If the DN can be identified and the error is isolated to that entry, the handler can record it to quarantine and continue:

~~~java
if (uid == null || uid.isBlank()) {
    quarantine.record(dn, "missing-required-uid");
    return;
}
~~~

Crucial condition: quarantine persistence must succeed durably. If the quarantine store is failing, never silently drop entries and mark the Search complete.

### 10.2. Infrastructure/downstream errors

If the destination database times out, the queue breaks, or the sink becomes unavailable, the callback should abort the Search by letting the exception propagate to the caller. Continuing to read from LDAP while unable to persist data grows buffers or produces a scan with no durable output.

A callback should not catch every `RuntimeException` and keep going. Distinguish:

- **Isolatable entry errors:** malformed attributes, missing business fields, invalid mapping.
- **System failures:** DB outage, unrecoverably full queue, credential/connection failures, sink unavailable.
- **Unknown errors:** stop the scan, keep incomplete status, and investigate.

### 10.3. Callbacks may throw `NamingException`

`NameClassPairCallbackHandler.handleNameClassPair(...)` declares `throws NamingException`. If reading attributes or JNDI processing fails, propagate the error. `LdapTemplate` handles closing the enumeration/context and translates exceptions per Spring LDAP's mechanism.

If the callback throws an unchecked exception because the sink failed, that exception also terminates the Search call. Never swallow exceptions and return as though all results were processed.

### 10.4. Avoid nested LDAP Searches per callback unless necessary

During a callback, `LdapTemplate` is iterating the Search and holding that operation's context. If each callback invocation fires another Search through the same pool:

- Borrowed contexts increase.
- Small pools can exhaust.
- Latency spikes due to N+1 Searches.
- The callback holds its connection open longer.
- Deadlocks can occur if the callback waits on workers that need to borrow connections while the pool is already saturated.

Prefer fetching all required projection attributes in the initial Search. If extra lookups are needed, batch by DN or run them in workers after the callback completes, with bounded concurrency.

## 11. Callbacks and Spring Data LDAP Repositories

Repositories fit domain queries and CRUD operations with moderate result sizes:

~~~java
public interface PersonRepository
        extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByDepartmentNumber(String departmentNumber);
}
~~~

Methods returning `List<PersonEntry>` accumulate results in memory. When business logic must scan a very large dataset, use `LdapTemplate.search(...)` with a callback instead of expecting repositories to return an unbounded Java Stream automatically.

A sensible split:

| Need | API |
| --- | --- |
| Fetch one entry by DN | `findById(Name)` or `LdapTemplate.lookup` |
| Find a small set by attribute | Repository query or `LdapTemplate.search` returning `List` |
| Find one unique result | `searchForObject` / appropriate repository method |
| Export tens of thousands of entries | `LdapTemplate.search` callback |
| Read server-side pages | Callback + paged results control |
| Fetch special attributes or controls | `LdapTemplate` and `DirContextProcessor` |

The callback API belongs to Spring LDAP core. It is not a method on `LdapRepository`; therefore a service can inject `LdapTemplate` when it needs fine-grained control over Search iteration.

## 12. Testing Callbacks and Memory Behavior

### 12.1. Verifying the callback runs once per entry in a small fixture

~~~java
import java.util.concurrent.atomic.AtomicInteger;

import javax.naming.directory.SearchControls;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.NameClassPairCallbackHandler;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class LdapCallbackIntegrationTest {

    @Autowired
    LdapTemplate ldapTemplate;

    @Test
    void callbackReceivesEachMatchingEntry() {
        AtomicInteger count = new AtomicInteger();

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});
        controls.setReturningObjFlag(false);

        NameClassPairCallbackHandler handler =
            pair -> count.incrementAndGet();

        ldapTemplate.search(
            "ou=people",
            "(objectClass=inetOrgPerson)",
            controls,
            handler
        );

        assertThat(count.get()).isEqualTo(3);
    }
}
~~~

The test fixture must contain exactly three entries matching the filter. This test verifies the callback is invoked once per returned entry in the test directory; it does not prove production memory will stay flat.

### 12.2. Verifying batches stay within limits

For `PersonBatchHandler`, add metrics or a test sink to assert batch sizes:

~~~java
public void upsertBatch(List<PersonSummary> people) {
    if (people.size() > 250) {
        throw new IllegalStateException("batch exceeded limit");
    }

    // Idempotent upsert by stable ID.
}
~~~

Test with multiple fixtures to verify:

- Every batch stays at or below `BATCH_SIZE`.
- The final batch can be smaller.
- When the sink throws an error, the buffer is not cleared.
- When Search fails mid-way, the scan is not marked complete.
- On re-run, the sink creates no duplicates.

### 12.3. Testing failures mid-enumeration

Simulate a sink failure after the second batch:

~~~text
Page/search starts
  Batch 1 -> SUCCESS
  Batch 2 -> SUCCESS
  Batch 3 -> downstream timeout
Search aborted
Scan status = INCOMPLETE
Batches 1 and 2 remain persisted
Re-run -> idempotent upsert, reprocess candidates
~~~

Do not expect the callback to continue once the downstream is unavailable. The goal is preserving already-committed batches, keeping incomplete scan status, and enabling safe re-runs.

### 12.4. Measuring heap and throughput

Measure in a test environment with a directory size comparable to production:

- Heap before and after Search.
- Peak heap while the callback executes.
- Number of DTOs in buffers/queues.
- Search duration and sink duration.
- Active LDAP context count.
- Entries per second.
- GC pauses and allocation rate.

Compare three setups:

1. `search(..., AttributesMapper)` returning `List`.
2. Entry-by-entry callback processing.
3. Callback + bounded batching.

Use the exact same filter, scope, projection, server, and sink for a fair comparison. A callback with a slow sink can still hold a connection open longer and reduce throughput; lower heap does not automatically improve every performance metric.

## 13. Common Implementation Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Using `AttributesMapper` returning `List` for millions of entries | Heap grows with total results | Callback or paging |
| Thinking `ContextMapper` streams automatically | Still accumulates `List<T>` | Use `NameClassPairCallbackHandler` |
| Callback pushes every object into an internal `List` | Memory problem persists | Bounded batch or bounded queue |
| Using an unbounded queue | OOM when downstream slows down | Bounded queue with backpressure |
| Requesting all attributes | Higher network, heap, and mapping cost | Project only needed attributes |
| Unnecessary `SUBTREE_SCOPE` at root | Server scans too broadly | Narrow base/scope/filter |
| Omitting count/time limits | Search can run too long or return too much | Set controls and handle limits |
| Treating page size as callback batch size | Unexpected memory accumulation | Tune the two parameters separately |
| Treating callbacks as reactive streams | Misunderstands threading/lifecycle | Callback runs synchronously inside Search |
| Retaining `SearchResult` past callback | Keeps unnecessary JNDI state | Map to standalone DTOs |
| Firing nested Searches inside every callback | N+1 queries, pool exhaustion | Project enough upfront or batch fetch afterward |
| Catching all exceptions and continuing | Lost data and false scan success | Classify entry vs. system failures |
| Unconditionally flushing final batch in `finally` | May persist data after failed Search without policy | Flush final batch after Search succeeds; checkpoint separately |
| Reusing paging cookie on a different connection | Cookie may become invalid | Pin the same connection via `SingleContextSource` |
| Marking export complete after receiving some callbacks | Drops results after errors/page limits | Complete only after Search/paging finishes cleanly |

## 14. Pre-Production Checklist for Callback Searches

**Queries and data**

- [ ] Smallest base DN and scope satisfying business requirements.
- [ ] Filters constructed via builders/encoders.
- [ ] Only required attributes requested.
- [ ] Binary and multi-valued attributes handled properly.
- [ ] Appropriate count/time limits; truncated results are detected cleanly.
- [ ] Clear policies for referrals and partial results.

**Memory and throughput**

- [ ] Callback does not retain the full result set.
- [ ] Batch size or queue capacity is bounded.
- [ ] Downstream applies backpressure.
- [ ] Callback does not trigger N+1 LDAP Searches.
- [ ] Search contexts are not held open longer than necessary.
- [ ] Metrics exist for heap, batch size, queue depth, and latency.

**Reliability**

- [ ] Sink is idempotent.
- [ ] Committed batches can be safely replayed.
- [ ] Mid-Search errors never mark the scan complete.
- [ ] Paging reuses the same connection when required by the server.
- [ ] Resume/re-scan has a deduplication strategy.
- [ ] Quarantine and retries never silently drop entries.

**Security**

- [ ] Bind account has only required read permissions.
- [ ] TLS verifies certificates/hostnames.
- [ ] Logs contain no passwords or full sensitive entries.
- [ ] Filters and DNs are encoded under their respective syntaxes.

## 15. Self-Check Questions

1. Why can `AttributesMapper` returning `List<T>` still consume substantial heap even when the DTO is very small?
2. How does `ContextMapper` differ from `NameClassPairCallbackHandler` in input type and return behavior?
3. Which object type does a Search callback receive in `handleNameClassPair`?
4. Why should you never assume a callback receives `DirContextOperations` directly?
5. How does `LdapTemplate` manage `NamingEnumeration` and the LDAP context?
6. Why is a callback synchronous processing rather than a reactive stream?
7. What costs does `SearchControls.setReturningAttributes` reduce?
8. How does `setCountLimit` differ from page size?
9. When `SizeLimitExceededException` occurs after several callbacks, can the scan be considered complete?
10. Why can a callback + unbounded queue still cause an OOM?
11. How does a bounded queue create backpressure, and how does it affect how long the LDAP context stays open?
12. Why can calling another Search per callback cause N+1 queries or pool exhaustion?
13. Why must dynamic inputs use `LdapQueryBuilder`, `AndFilter`, or `EqualsFilter`?
14. Why are DN escaping and filter escaping two separate concerns?
15. What do page size and callback batch size each control?
16. Why do paged results require keeping the same underlying LDAP connection?
17. What problem does `SingleContextSource` solve?
18. Is an RFC 2696 cookie a durable sync checkpoint?
19. If a sink fails after some batches are written, what property must the next run have to avoid duplicates?
20. When should an entry be quarantined, and when should the entire Search abort?
21. How do you confirm a callback received all results when referrals or partial results occur?
22. Why should the final batch not be flushed unconditionally inside `finally`?
23. When is a repository query more appropriate than a callback?
24. Which metrics help pinpoint whether a bottleneck lies in LDAP Search, the callback, or the downstream?

## 16. Summary

`AttributesMapper` and `ContextMapper` are convenient for moderate query results, but Search overloads returning `List<T>` accumulate every mapped object. When iterating large result sets, `NameClassPairCallbackHandler` lets `LdapTemplate` pass each `SearchResult` to the application as the enumeration advances, without building an automatic result `List`.

To genuinely bound memory, callbacks should request minimal projected attributes, map to standalone DTOs, and write via bounded batches or bounded queues. Callbacks execute synchronously inside Search; slow processing holds LDAP contexts open longer, while unbounded queues merely relocate memory growth. Search controls bound scope, attributes, count, and time; paged results bound how many entries the server sends per turn. Both mechanisms compose well, and paging must preserve connection/cookie affinity per server requirements.

Finally, a callback may already have processed partial results before Search fails. Mark a scan complete only after enumeration and all pages finish cleanly, the sink commits, and downstream status is verified. With idempotent sinks, bounded batches, retries, and resume support, applications can scan large directories without holding the entire result set in heap.

### References

- [Spring LDAP API — `NameClassPairCallbackHandler`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/NameClassPairCallbackHandler.html).
- [Spring LDAP API — `LdapTemplate`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html).
- [Spring LDAP API — `LdapOperations`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html).
- [Spring LDAP Reference — Processing the `DirContext` and Paged Search Results](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html).
- [Spring LDAP API — `PagedResultsControlExchangeDirContextProcessor`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html).
- [Spring LDAP API — `SingleContextSource`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/SingleContextSource.html).
- [RFC 4511 — LDAPv3 Protocol: Search Operation and Controls](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4515 — LDAP Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515).
- [RFC 2696 — LDAP Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696).
