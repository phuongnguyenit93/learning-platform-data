# Choosing Page Size Based on Server and Application Limits

When reading large LDAP directories through Spring Data LDAP, we often hear the advice: "Just set the page size to 1,000 to reduce server calls." That number might fit one environment while being far too large for another. An entry containing only `uid` and `cn` is tiny; an entry carrying photos, certificates, multi-valued attributes, and hundreds of group DNs can be dramatically larger. The network between the application and directory may also have latency of a few milliseconds or hundreds of milliseconds. Moreover, each paged request must be processed while holding a connection open for the duration of the query sequence.

In the **Pagination and Controls** chapter of the **SPRING_DATA_LDAP** module, this lesson focuses on deciding **the LDAP page size** when using the Simple Paged Results Control from **RFC 2696**. Spring Data LDAP provides repositories, ODM, and entry/DN modeling; Spring LDAP's `LdapTemplate` enables executing searches and attaching the required LDAP controls. Choosing a page size must balance **LDAP server limits**, **application memory**, **network latency**, **per-entry processing speed**, **concurrent job count**, and **data completeness requirements**.

**Core principle:** page size is an operational parameter to be **measured and bounded**, not a single "optimal number for every system." This lesson uses hypothetical numbers to illustrate calculations; those values are not mandatory LDAP or Spring defaults.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish RFC 2696 `page size` from `countLimit`, server size limits, database write batch sizes, and HTTP pagination.
2. Identify the limits an LDAP server applies to paged searches, including control support, page size policies, and resource limits.
3. Estimate heap usage using **page size × entry size × concurrent scans × overhead factor**.
4. Explain when smaller pages beat larger pages and vice versa based on RTT, search time, GC, and throughput.
5. Choose a starting page size via a decision table, then tune based on p50/p95 metrics, timeouts, heap, and scan progress.
6. Configure bounded page sizes in Spring Boot, use them with `LdapTemplate`/paged controls, and handle cookies properly.
7. Build load tests and acceptance criteria without mistaking an incomplete result for a full scan.

## 2. What Does Page Size Actually Control?

**Simple Paged Results** (RFC 2696) lets the client send a requested page size and a continuation cookie. The server returns matching entries along with a new cookie if more results remain. The control has OID:

~~~text
1.2.840.113556.1.4.319
~~~

Diagram of an example scan with `N = 2,505` entries, `S = 250`:

~~~mermaid
flowchart TD
    A["Client requests 250 entries, initial empty cookie"] --> B["LDAP server checks filter, scope, ACL, and policy"]
    B --> C["Returns page 1 + cookie 1"]
    C --> D["Client processes page, uses new cookie"]
    D --> E{"Does cookie remain for next page?"}
    E -- "Yes" --> F["Send next search on same connection"]
    F --> B
    E -- "No" --> G["Scan complete if no errors occurred"]
~~~

Key points to remember:

- `S = 250` means **requesting the server to return roughly 250 entries in one response**, not asking the server to maintain stable page numbers.
- The server may adjust the actual entry count returned, enforce its own policies, or reject the control/operation per configuration. **There is no guarantee every page contains exactly S entries**.
- A cookie is an **opaque token**, not an offset like `LIMIT/OFFSET` in SQL.
- You must keep the same search base, scope, filter, and context per the library/server contract. When using Spring LDAP, `SingleContextSource` helps hold the same connection throughout a paged search sequence.
- Only when the response control indicates **no more pages** and all pages have been processed error-free may the application mark the scan as complete.

### 2.1. Do Not Confuse with Other Limits

| Parameter | What does it limit? | Automatically enables fetching the next page? |
| --- | --- | --- |
| **LDAP page size** | Requested page size in RFC 2696. | Yes, via paging cookie if supported by server. |
| `LdapQueryBuilder.countLimit(...)` | Result count limit for a single query at the API level. | **Does not** produce a cookie. |
| `SearchControls.setCountLimit(...)` | Result count limit in JNDI search controls. | **Does not** replace the paged control. |
| **Server size limit / search limit** | Directory policy, which may vary by account, query, or paging mechanism. | Server-dependent; not automatically disabled when paging is enabled. |
| **Database batch size** | Number of rows written per transaction/batch in a downstream system. | Does not dictate LDAP page size. |
| **HTTP page size** | Number of items an API returns to end users. | Not identical to LDAP cookies and has a different lifecycle. |

For example, an application can **read 250 LDAP entries per page**, map them to DTOs, and then **write to a database in batches of 100 rows**. The two parameters serve different goals and do not need to match.

## 3. LDAP Server-Side Constraints

Before choosing `S`, you must know what the directory system provides.

### 3.1. Does the Server Support RFC 2696?

Query the root DSE, where many LDAP servers advertise `supportedControl`:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "" -s base "(objectClass=*)" supportedControl
~~~

Look for OID `1.2.840.113556.1.4.319`. `-W` prompts for the password interactively; never put secrets on the command line. If it is missing, verify with the administrator and test the control on an authorized test directory. Not seeing the OID in one query is not a reason to alter ACLs arbitrarily or assume any size will work.

Test with the OpenLDAP command-line client (on a supporting server):

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  -E pr=250/noprompt \
  "(&(objectClass=inetOrgPerson)(uid=*))" dn uid cn
~~~

`-E pr=250/noprompt` makes the tool test Simple Paged Results and continue automatically when a cookie is returned. This verifies **capability** and dataset coverage; it is not yet a performance benchmark of Spring Boot code.

### 3.2. Page Size Policies Differ Across Products

Each directory has its own parameters and limits. For example:

| Environment | What to verify | What not to infer |
| --- | --- | --- |
| **Microsoft Active Directory** | LDAP query policies such as `MaxPageSize`, account permissions, paging support, and domain controller topology. | The common value **1,000** is not a fixed constant across every domain/policy. |
| **OpenLDAP** | `sizelimit`/`timelimit`, paged results capability, overlays/configuration, and operation limits. | Do not assume it matches AD settings or drops all limits when paging is used. |
| **LDAP proxy/load balancer** | Proxy policies, actual backends, stickiness, timeouts, and cookie preservation. | Connecting to one VIP does not guarantee a cookie from A works on B. |
| **Managed directory services** | Provider docs, quotas, max page size, rate limits, and root DSE visibility. | Do not pick 5,000/10,000 just because an endpoint responded quickly once. |

**Valid page sizes depend on the server and the policy of the bound account.** A server may cap page size, return fewer entries than requested, reject queries, enforce total limits, or time out. Observe real behavior instead of assuming dev results apply identically to production.

### 3.3. Search Query Scope Matters as Much as Page Size

The two queries below carry different risks even with the same `S = 500`:

~~~text
Query A:
  base  = ou=employees,dc=example,dc=org
  scope = ONELEVEL
  filter= (&(objectClass=inetOrgPerson)(uid=lan))

Query B:
  base  = dc=example,dc=org
  scope = SUBTREE
  filter= (objectClass=*)
~~~

Query B may scan service accounts, groups, and other OUs. Picking a smaller page size does not make Query B safe. **Search base, scope, filter, and authorization** must be designed before tuning page size.

## 4. Application-Side Constraints

A Spring Boot service has finite memory, CPU, connection pools, and processing time. Each page can hold JNDI results, `Attributes` objects, Java DTOs, temporary mapper data, and database write batches.

### 4.1. Size per Entry

There is no universal "LDAP entry size" that fits every application:

| Projection type | Example attributes | Impact on page size |
| --- | --- | --- |
| **Minimal directory** | `uid`, `cn`. | Usually small; can test larger pages. |
| **Contact directory** | `uid`, `cn`, `mail`, `telephoneNumber`. | Each entry is slightly larger; measure it. |
| **Groups with many members** | `member`/`uniqueMember` containing hundreds or thousands of DNs. | Can be very large and highly variable. |
| **Objects with photos/certs** | `thumbnailPhoto`, `jpegPhoto`, `userCertificate`. | Large pages can cause heap/network pressure. |
| **Binary metadata** | `objectGUID`, `objectSid`. | Requires proper codec/mapper; include only when business logic needs it. |

If you only need to display names and emails, use `.attributes("uid", "cn", "mail")` or `SearchControls.setReturningAttributes(...)` to request only those attributes. **Narrow projections often improve performance more than blindly increasing page size.**

### 4.2. Page Size Multiplied by Concurrency

Suppose each mapped page contains `S` DTOs; a job may hold both JNDI data and DTOs simultaneously. With `C` jobs running in parallel, the approximate memory impact is:

\[
M_{\text{paging}} \approx S \times B_{\text{entry}} \times C \times K
\]

Where:

- `S`: requested entries per page.
- `B_entry`: **estimated** memory used per mapped entry, measured with a profiler or empirical statistics.
- `C`: maximum number of concurrent scan sequences.
- `K`: safety factor for intermediate results, object overhead, GC, and entry size variance (e.g., `2`–`3` for rough planning, not a JVM constant).

This is a **planning estimate**, not an exact Java heap measurement formula. Actual memory depends on implementation, charset, attribute counts, collections, heap layout, mappers, and how quickly downstream releases each page.

**Important point:** do not allocate all of `-Xmx` as your paging budget. Heap is also needed for HTTP requests, caches, threads, JIT/runtime, other jobs, and non-LDAP parts of the application.

### 4.3. Network Latency and Round-Trip Count

If the directory has `N` total entries and the server returns roughly `S` per page, the minimum number of search round trips to fetch all entries is approximately:

\[
P \approx \left\lceil\frac{N}{S}\right\rceil
\]

Estimated duration:

\[
T_{\text{scan}} \approx P\,(T_{\text{roundtrip}} + T_{\text{fixed-server}})
       + N\,T_{\text{per-entry}}
       + T_{\text{downstream}}
\]

The `T_per-entry` term can cover data transfer, decoding, and mapping per entry. This formula is only an approximation: the server may perform variable work depending on filters/indexes, return a different count than requested, and perform extra completion checks.

When RTT is high, overly small pages cause excessive round trips. When entries are large or downstream is slow, overly large pages cause RAM pressure, GC pauses, and latency spikes. **There is no environment-independent optimal S.**

## 5. Example: Calculating Page Size from a Memory Budget

Suppose an administrator confirms the test server supports paging and current policy permits **at most 1,000 entries/page**. The application team decides:

| Parameter | Assumed value |
| --- | --- |
| Directory page cap | `1,000` entries. |
| Max concurrent scans | `3`. |
| Heap budget dedicated to paging | `20 MiB` across all three scans. |
| Measured/estimated memory per DTO + resident data | `3.5 KiB` per entry. |
| Safety factor for intermediate data | `2.5`. |
| Business configuration cap | `500` entries/page. |

Calculate the memory-based cap:

\[
S_{\text{heap}} =
\left\lfloor
\frac{20 \times 1024 \times 1024}
{3 \times 3.5 \times 1024 \times 2.5}
\right\rfloor \approx 780
\]

Take the minimum of the **server cap (1,000)**, **heap cap (~780)**, and **application cap (500)**:

\[
S_{\text{selected}} = \min(1000, 780, 500) = 500
\]

**Note:** 20 MiB is a hypothetical budget for the paging data portion, not a recommendation to set Spring Boot's total heap to 20 MiB.

### 5.1. Comparing Page Sizes on the Same Dataset

With `N = 2,505` entries, the **theoretical minimum** number of pages if the server returns full `S` entries each time:

| S (entries/page) | Approx. pages | Expected characteristics |
| --- | --- | --- |
| 50 | 51 | Low RAM per page, many round trips. |
| 100 | 26 | Good starting test on low-RTT networks or with large entries. |
| 250 | 11 | Relatively balanced for lab testing. |
| 500 | 6 | Fewer calls, higher RAM per page. |
| 1,000 | 3 | Fewest round trips in the table, but nears server cap and can spike memory. |

The numbers above are `ceil(N/S)` estimates. **They are not a contract that the server will always return that exact number of pages**; a server may return fewer entries than requested or require an extra termination check depending on the response control. Never treat "a final page with fewer entries" as a substitute for the cookie signal.

### 5.2. Do Not Choose S Based on Memory Alone

Even if calculations allow `500`, you must still measure:

- Does `S = 500` trigger timeouts, `sizeLimitExceeded`, control errors, or policy limits?
- Does p95 time to receive/process one page exceed budget?
- Do GC pauses and peak heap jump sharply when multiple scans run concurrently?
- Can database batch writes keep up without building a backlog?
- Do total scan time and LDAP connection consumption meet operational requirements?

If errors occur, lower S and investigate the root cause; if error-free, test controlled increases/decreases and re-measure. **A page size that scans faster on a laptop is not automatically better alongside production HTTP traffic.**

## 6. Designing a Page Size Selection Algorithm

Application page size should be bounded by verified constraints:

~~~text
                 Server policy / capability
                            |
                     server-side cap
                            |
 App page cap --+------------+------------+-- Heap/concurrency cap
                |                         |
                +----- take MIN ----------+
                            |
                    Initial page size
                            |
             Controlled benchmarking & tuning
                            |
                 Production page size
~~~

This is a strategy for **selecting a value before starting a paging sequence**. For reliable data comparisons, keep page size along with base/filter/scope stable throughout a scan. If you want to change S to benchmark, start a **new scan**; do not change parameters mid-way through an active cookie sequence and treat the results as directly comparable.

### 6.1. A Java Function for Choosing Page Size

The code below is a **planning calculator**; it does not probe LDAP server policies or measure heap automatically:

~~~java
public final class PageSizePlanner {

    private PageSizePlanner() {}

    public record Constraints(
            int serverPageCap,
            int applicationPageCap,
            long pagingHeapBudgetBytes,
            long estimatedEntryBytes,
            int concurrentScans,
            double safetyFactor) {}

    public static int choose(Constraints c) {
        if (c == null
                || c.serverPageCap() < 1
                || c.applicationPageCap() < 1
                || c.pagingHeapBudgetBytes() < 1
                || c.estimatedEntryBytes() < 1
                || c.concurrentScans() < 1
                || !Double.isFinite(c.safetyFactor())
                || c.safetyFactor() < 1) {
            throw new IllegalArgumentException("Invalid budget");
        }

        double bytesPerPageEntryAcrossScans =
                (double) c.estimatedEntryBytes()
                * c.concurrentScans()
                * c.safetyFactor();
        double heapCap =
                Math.floor(c.pagingHeapBudgetBytes()
                        / bytesPerPageEntryAcrossScans);

        double selected = Math.min(
                Math.min(c.serverPageCap(), c.applicationPageCap()),
                heapCap);

        if (selected < 1) {
            throw new IllegalArgumentException(
                    "Insufficient budget to process one entry");
        }
        return (int) selected;
    }
}
~~~

Example invocation:

~~~java
var budget = new PageSizePlanner.Constraints(
        1000,                 // server cap from operations
        500,                  // application cap
        20L * 1024 * 1024,  // paging heap budget: 20 MiB
        3584,                 // 3.5 KiB/entry estimated
        3,                    // max three concurrent jobs
        2.5                   // safety factor
);

int pageSize = PageSizePlanner.choose(budget);
System.out.println(pageSize);  // 500
~~~

**This tool produces a starting value, not an "optimal auto-tuner."** Per-entry memory and concurrent job counts must be measured or enforced in the real system; if estimates are inaccurate, the output can be too large. When entry sizes vary widely, use a high percentile and include headroom.

### 6.2. Unit Tests for Bounds

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PageSizePlannerTest {

    @Test
    void respectsAppCapWhenMemoryAndServerAllow() {
        var c = new PageSizePlanner.Constraints(
                1000, 500, 20L * 1024 * 1024,
                3584, 3, 2.5);
        assertEquals(500, PageSizePlanner.choose(c));
    }

    @Test
    void reducesSizeWhenMemoryIsSmall() {
        var c = new PageSizePlanner.Constraints(
                1000, 500, 30L * 1024,
                1024, 3, 1.0);
        assertEquals(10, PageSizePlanner.choose(c));
    }

    @Test
    void rejectsImpossibleBudget() {
        var c = new PageSizePlanner.Constraints(
                1000, 500, 100, 4096, 2, 2.0);
        assertThrows(IllegalArgumentException.class,
                () -> PageSizePlanner.choose(c));
    }
}
~~~

These tests verify the arithmetic policy inside the S-selection function; they **do not prove the directory accepts S** or that the paging control works. That requires integration tests.

## 7. Turning Page Size into Validated Configuration

In Spring Boot, you can configure:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
    base-environment:
      com.sun.jndi.ldap.connect.timeout: "3000"
      com.sun.jndi.ldap.read.timeout: "7000"

directory:
  paging:
    page-size: 250
    max-pages: 1000
~~~

The `directory.paging.*` keys are **custom application properties**, not built-in Spring Data LDAP properties. You must write code to read and validate them; do not assume Spring Boot automatically passes `directory.paging.page-size` into the paged control.

Sample configuration component:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class DirectoryPagingSettings {
    private final int pageSize;
    private final int maxPages;

    public DirectoryPagingSettings(
            @Value("${directory.paging.page-size:250}") int pageSize,
            @Value("${directory.paging.max-pages:1000}") int maxPages) {
        if (pageSize < 1 || pageSize > 500) {
            throw new IllegalArgumentException(
                    "page-size must be in range 1..500");
        }
        if (maxPages < 1 || maxPages > 10000) {
            throw new IllegalArgumentException(
                    "max-pages must be in range 1..10000");
        }
        this.pageSize = pageSize;
        this.maxPages = maxPages;
    }

    public int pageSize() { return pageSize; }
    public int maxPages() { return maxPages; }
}
~~~

The cap `500` is chosen for this **example environment** as the `application cap`, not a universal Spring LDAP parameter. If server policy changes, update configuration and re-benchmark; never let an unvalidated HTTP query parameter raise the cap.

### 7.1. Using Page Size with Spring LDAP

On Spring LDAP 4.1+, you can use `PagedResultsControlExchangeDirContextProcessor` and `SingleContextSource`. Older APIs use `PagedResultsDirContextProcessor` with the corresponding cookie mechanism; **choose according to your actual version**.

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;
import org.springframework.stereotype.Service;

@Service
public class BoundedDirectoryScanner {
    private final ContextSource contextSource;
    private final DirectoryPagingSettings settings;

    public BoundedDirectoryScanner(
            ContextSource contextSource,
            DirectoryPagingSettings settings) {
        this.contextSource = contextSource;
        this.settings = settings;
    }

    public record PersonRow(String uid, String displayName) {}
    public record ScanStats(long entries, int pages) {}

    public ScanStats scan() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
                new String[]{"uid", "cn"});
        controls.setTimeLimit(5000);

        AttributesMapper<PersonRow> mapper = attrs ->
                new PersonRow(
                        attrs.get("uid").get().toString(),
                        attrs.get("cn").get().toString());

        var pager = new PagedResultsControlExchangeDirContextProcessor(
                settings.pageSize());

        return SingleContextSource.doWithSingleContext(
                contextSource,
                ops -> {
                    long entries = 0;
                    int pages = 0;
                    do {
                        if (pages >= settings.maxPages()) {
                            throw new IllegalStateException(
                                    "Scan exceeded max-pages, NOT complete");
                        }

                        List<PersonRow> page = ops.search(
                                "ou=people",
                                "(&(objectClass=inetOrgPerson)(uid=*))",
                                controls,
                                mapper,
                                pager);
                        pages++;

                        // Illustration: process here then release each page.
                        // Production: pass each page to an idempotent consumer/batch.
                        entries += page.size();
                    } while (pager.hasMore());

                    return new ScanStats(entries, pages);
                },
                true, false, false
        );
    }
}
~~~

**Scope of example:** this program counts entries with `uid`/`cn` under `ou=people` and assumes valid data. If an entry lacks an attribute due to schema/ACL, the mapper will fail; real applications need required/optional field contracts, DTOs, exception handling, and full reconciliation workflows. This snippet illustrates **bounded page size and connection lifecycle**, not a complete production sync pipeline.

Analysis:

1. `settings.pageSize()` is validated before constructing the processor. Never accept `pageSize=1000000` directly from an HTTP client.
2. `SearchControls` bounds scope/attributes/time limit. **Page size does not replace these limits.**
3. `SingleContextSource.doWithSingleContext` ensures searches share the same underlying LDAP connection; cookies must not be carried arbitrarily across different contexts/servers.
4. One processor maintains paging state across the loop; terminate on `pager.hasMore()`, not on `page.size()`.
5. Reaching `maxPages` while a cookie still exists means **the scan was aborted** and must raise an error; never silently return a truncated count and report success.
6. When running business logic per entry, define a clear consumer/batch and bound memory. **Do not accumulate all pages into a `List`** just to return over HTTP.

## 8. Choosing Page Size from Real Measurements

**A valid benchmark must use the same data, same account, same filter/base/scope, and comparable environments.** Run tests against a test directory or during an administrator-approved performance window to avoid unexpected load on production.

### 8.1. Benchmark Plan

Suppose the application cap is 500; candidate values to test are:

~~~text
S = 50, 100, 250, 500
~~~

Do not test `S=1000` just because the server supports it when your heap budget and application cap are 500. For each S:

1. Confirm bind account and LDAP control functionality with `ldapsearch -E pr=...`.
2. Use the same dataset and a **minimal projection** (`uid`, `cn`, plus a stable ID if needed).
3. Run one or more warm-up passes before measuring, if it does not impact test data.
4. Run multiple controlled trials, recording `p50/p95` per-page latency, **total scan duration**, page count, total entries, and error count.
5. Record peak heap, GC pauses, CPU, network bytes, server load, and concurrent LDAP connections.
6. Test `C=1` then `C=2/3` if infrastructure policy permits; check contention with HTTP traffic.
7. Reconcile total entries and stable IDs; invalidate any benchmark run where the scan did not finish cleanly.
8. Lower S if timeouts/GC spikes/overload occur, or test increasing it if RTT dominates and headroom remains.

**Do not compare only single-page latency.** With a small S, each page is fast but total pages are high; with a large S, each page may be slower while the overall scan is faster. The right target is total throughput **within acceptable resource usage and SLOs**.

### 8.2. Metrics to Collect

| Metric | Explanation | What to watch for |
| --- | --- | --- |
| `ldap_page_request_count` | Number of search requests in one scan. | Lowering S generally increases request count. |
| `ldap_page_duration_p95` | p95 duration to search + receive/map one page. | Does it spike when S is large or the server is busy? |
| `ldap_scan_duration` | Total time for a full scan. | Does it improve when increasing S? |
| `ldap_scan_entries_total` | Total entries processed. | Are any missing, unexpectedly duplicated, or capped? |
| `ldap_scan_failed_total` | Number of incomplete scans. | Break down by timeout, ACL, control, downstream. |
| `paging_heap_peak_bytes` | Additional memory used during a scan. | Does it exceed budget or lengthen GC? |
| `jvm_gc_pause` | GC pause duration. | Does a large S worsen p95 or tail latency? |
| `ldap_active_contexts` | Active contexts/connections. | Are scans starving connections needed for HTTP traffic? |
| `downstream_batch_latency` | Time spent processing batches after reading. | Is the DB the bottleneck rather than LDAP? |

Metrics can be implemented using Micrometer/JVM metrics and service instrumentation. Never attach UIDs, DNs, or emails as metric labels due to high cardinality and personal data leakage. Log hostnames/endpoints at a level compliant with logging and data-minimization policies.

### 8.3. Sample Table for Interpreting Measurements

Suppose a trial produces the following **illustrative** results:

| Page size | Pages | Scan duration | Max heap delta | p95/page | Assessment |
| --- | --- | --- | --- | --- | --- |
| 50 | 51 | 18.4 s | 3 MiB | 0.55 s | Complete data, but many round trips. |
| 100 | 26 | 11.8 s | 4 MiB | 0.62 s | Balanced, low memory overhead. |
| 250 | 11 | 8.7 s | 8 MiB | 1.15 s | Faster, headroom remains. |
| 500 | 6 | 8.1 s | 15 MiB | 2.40 s | Slightly faster overall, higher p95; near budget under concurrency. |

**This is an illustrative table, not an executed benchmark result.** If S=500 is only 0.6 seconds faster overall while inflating p95 and heap during peak hours, S=250 may be the better choice for the system. If the job runs alone overnight with ample headroom, S=500 may be reasonable. **Decisions must follow your real environment's SLOs.**

## 9. Practical Rules for Tuning Page Size

### 9.1. If Network RTT Is High

Overly small pages generate too many round trips. For example, if the directory sits in another region's data center, RTT is higher than usual. Increasing S **within server/heap limits** can amortize the per-request fixed overhead.

Before increasing, inspect TLS and proxy connections, JNDI timeouts, and directory policies; page size cannot fix an unstable connection.

### 9.2. If Entries Are Large or Have Binary Attributes

Lower S, narrow returning attributes, and consider splitting out a dedicated query to fetch photos/certificates on demand. Increasing page size while projections carry large images can cause RAM spikes and GC pauses.

### 9.3. If Multiple Scan Jobs Run Concurrently

Total memory scales with `C`. As concurrency grows, the safe maximum page size usually must shrink, or the paging heap budget must grow. Never treat one worker passing a test alone as proof that three concurrent workers will pass.

### 9.4. If the Downstream Database Processes Slowly

Do not simply increase S. Design a **bounded batch queue/backpressure**, worker count, and database write batch size. If the LDAP producer reads faster than the DB consumer writes, any page size can still bloat an unbounded queue. Process/commit one page before requesting the next, or use a bounded queue with explicit rate limits.

### 9.5. If the Server Enforces Lower Limits Than Expected

Do not increase `countLimit` or drop the paged control to "bypass limits." Review policy with the administrator, lower S if appropriate, and inspect filters/indexes. If the server lacks RFC 2696 support, use a purpose-built sync/query-partitioning approach; do not stitch disparate queries together and pretend you have a snapshot.

### 9.6. If More Attributes Are Needed Over Time

When adding `memberOf`, `thumbnailPhoto`, or other metadata to the projection, entry size changes; **old page size benchmarks are no longer valid**. Re-measure heap and latency. Similarly, changes to schema, ACLs, indexes, or directory providers can significantly alter performance.

## 10. Situations Requiring Rejection or Marking a Scan Failed

| Situation | Why can't it be treated as complete? | Proper handling |
| --- | --- | --- |
| No RFC 2696 support. | A plain search can hit size limits. | Report missing capability; do not silently fall back and treat as full data. |
| Page size exceeds server policy. | Server may reject/cap entries/return an error. | Read error message, lower S to comply with policy, and retry from scratch. |
| `pager.hasMore()` still true when reaching `maxPages`. | Unread pages remain. | Mark FAILED/PARTIAL; do not report success. |
| Network error/timeout on page n. | Unknown how many entries remain. | Fail the job; start a new scan if needed. |
| Switched to server B mid-sequence. | Cookie may be bound to server A/connection. | Do not arbitrarily reuse cookie A. |
| Out of memory due to oversized pages. | Incomplete results and process instability. | Lower S/projection/concurrency, add monitoring. |
| Consumer/DB batch write failed. | Earlier entries processed, later ones not. | Idempotent upserts, business checkpoints, and reconciliation. |
| Ignored `PartialResultException`/referrals. | Entire regions of data may be missing. | Explicit referral policy; do not silently accept as a full scan. |

**Cookies are not long-term checkpoints.** Never persist a cookie to a database, wait a day or switch LDAP endpoints, and expect to resume. If crash recovery is required, design sync around stable IDs, job state, and provider incremental mechanisms (if available), not a token from a terminated connection.

## 11. Pagination and Data Consistency

Even with an optimal page size, Simple Paged Results **does not provide a directory-wide snapshot**. Between pages, entries may be added, deleted, renamed (DN/RDN), or have attributes modified; a replica may lag behind. Separate search calls in a scan do not necessarily reflect a single point in time.

~~~text
T0: Start scan (initial empty cookie)
T1: Page 1 returns uid=lan, uid=minh
T2: Admin moves uid=an from ou=archive to ou=people
T3: Subsequent pages are read
T4: Cookie exhausted
~~~

**Do not infer** that the results accurately represent all data at T0 or T4. In system synchronization:

- Use provider-stable IDs (`entryUUID`, `objectGUID` with the proper codec, or another reliable identifier), rather than treating username/email/DN as immutable keys by default.
- Enforce a unique constraint on `(provider_key, external_id)` and perform idempotent upserts.
- Record `last_seen_run_id` and reconcile missing entries only after a **full scan completes error-free** and consistency policy permits.
- Never hard-delete business accounts merely because one failed/partial scan missed entries.
- If continuous change tracking is required, evaluate change logs, DirSync, or provider-native sync rather than treating paging as change data capture.

Neither large nor small page sizes eliminate this consistency limitation. It is a data-semantics property, not purely a performance problem.

## 12. Security and Resource Governance

### 12.1. LDAP Permissions and Application Authorization

Spring Data LDAP repositories/`LdapTemplate` typically connect using `ContextSource`'s **bind account**. An authenticated HTTP user must not automatically gain permission to scan the directory simply because the service account has read ACLs.

Apply:

1. **Spring Security/service authorization** for triggering full scans, separate from single-profile lookup APIs.
2. **Least-privilege LDAP ACLs** scoped to the required OUs and attributes; scans need no write access.
3. **LDAPS/StartTLS**, CA and hostname verification; store secrets in a secret manager, never log passwords.
4. **Fixed or allowlisted base/filter/scope**, never accepting raw DNs and attributes from HTTP clients.
5. **Caps on page size, max pages, concurrency, deadlines, and rate limits** per job type.
6. **Safe logging**: page numbers, duration, errors, and system metrics, avoiding PII and raw cookies.

### 12.2. Query Builders Do Not Enforce Authorization

`LdapQueryBuilder.where("uid").is(input)` escapes filter values, but does not mean callers should freely pick `objectClass`, search base, or `SUBTREE` from root. Similarly, a small page size does not guarantee a directory-wide query is authorized.

For full-OU scans, use administrator-approved accounts, auditing, quotas, and time windows. If multiple services scan LDAP, coordinate schedules to avoid piling load onto directory controllers.

## 13. Test Matrix for Page Size Decisions

| Case | Test action | Expected result |
| --- | --- | --- |
| Server policy cap=500, config proposes 1,000. | Run application validation. | Block or clamp S to approved limit; never accidentally send above cap. |
| Small heap budget. | Run `PageSizePlanner` with large per-entry size. | S shrinks proportionally; never returns 0 or negative. |
| S=50, 100, 250, 500. | Benchmark same OU/filter/account. | Produce total scan, p95/page, heap, error metrics for comparison. |
| N=2,505 test entries. | Run paged search and count by stable ID. | Exactly 2,505 if dataset is static; do not infer completion from theoretical page count. |
| Server returns fewer entries than requested with cookie remaining. | Mock/test against supporting server. | Continue per `hasMore()`, do not break on small page size. |
| N is an exact multiple of page size. | 500-entry dataset, S=250. | Properly handles termination cookie, even if server sends a special final response. |
| S=500 with 3 concurrent jobs. | Budget stress test. | Stays within heap/connection SLAs; does not degrade HTTP latency. |
| Reading unnecessary photos/certs. | Add large binary field to projection in test. | Observe heap/latency impact; redesign projection or S. |
| Error on last page. | Simulate timeout/DB failure. | Scan FAILED; do not use partial data to delete accounts. |
| Server A drops mid-scan. | Test failover in test directory. | Do not assume cookie from A works on B. |
| HTTP user requests page size 100,000. | Call endpoint if exposed. | Arbitrary value rejected; application policy enforces cap. |
| Entry renamed during scan. | Test DN rename. | Do not assume snapshot; reconcile via stable ID. |

### 13.1. Layering Tests

**Unit tests** verify the math and validation of `PageSizePlanner`/`DirectoryPagingSettings`, mapper handling of missing attributes, `maxPages` enforcement, and consumer idempotency.

**Integration tests** are needed to verify:

- Server support for the RFC 2696 OID and proper response controls.
- Paging processor reusing cookies on the same connection.
- Actual page sizes returned by the server and policy caps.
- Complete entry counts when the dataset is static.
- TLS, bind, ACLs, referrals, timeouts, and behavior during backend failover.

**Controlled load tests** add heap/GC metrics, throughput, p95, connection pool pressure, and directory load. Never run a single unit test returning a mock list and declare page size 500 optimal.

## 14. Practice Exercise

A development team is building a job to sync a directory of 80,000 users from LDAP to an application database. Each entry returns `uid`, `cn`, `mail`, and a stable ID. The administrator states the test server enforces `page cap=1,000`; the team wants to dedicate at most 24 MiB of heap to paging data, with up to two concurrent jobs. Preliminary measurements show each entry uses an average of 4 KiB in memory, and the team applies a safety factor of 2.5. Application configuration caps page size at 500.

**Tasks:**

1. Compute the memory-based page cap and the valid page size from the three bounds: server, heap, and application.
2. Estimate the page count for `S=100`, `S=250`, and `S=500` across 80,000 entries. Why can the actual count differ?
3. If RTT triples while heap still has headroom, which direction should you test adjusting S? Which metrics must you measure before deciding?
4. If adding `thumbnailPhoto` makes entries 10x larger, should you keep the old S? How should you adjust projection or heap?
5. Why might increasing concurrent jobs from two to four force lowering S?
6. If the server returns a page of only 170 entries with `S=250` while a cookie still remains, what must the loop do?
7. If the loop hits `maxPages` while a cookie still remains, should the job return `COMPLETED` or `FAILED/PARTIAL`?
8. If the LDAP backend switches after page four, can you reuse the old cookie on the new server?
9. If the job is used to detect departed accounts, why shouldn't you delete users from the database after a failed scan?
10. Propose a measurement table containing `page size`, `duration`, `p95 per page`, `heap peak`, `GC pause`, `entries processed`, `completed`, and `server errors` to select S.

**Suggested answers:**

- Memory budget: `24 MiB / (2 × 4 KiB × 2.5) ≈ 1,228 entries/page`. Choose `min(1,000, 1,228, 500) = 500` as the starting limit, then benchmark.
- With `N=80,000`, theoretical page counts are `800`, `320`, and `160` respectively; the server may return different counts than requested, so rely on the cookie.
- High RTT generally makes increasing page size attractive to reduce round trips, provided p95, memory, ACLs, and server policy remain within bounds.
- 10x larger entries sharply reduce the modeled heap cap; prefer removing photos from the projection if unneeded, re-measure, and reduce S accordingly.
- Increasing C increases the number of pages resident in heap simultaneously; raising concurrency while keeping S can exceed budget.
- The 170-entry page must still continue if `hasMore()` is true. Reaching `maxPages` with a cookie remaining is **FAILED/PARTIAL**, not complete.
- Cookies are not durable bookmarks or shared across LDAP servers; mid-scan errors require reconciliation or rescanning per policy.
- Only mark missing/delete when a full scan finishes reliably and verification checks pass; partial data does not prove an account is gone.

## 15. Key Takeaways

**Choosing a page size balances LDAP server limits against application resources.** Small page sizes save per-page memory but increase round trips; large page sizes reduce requests but can increase heap, GC, p95, and server-policy violations. Verify RFC 2696 support, select **the minimum of server cap, heap/concurrency cap, and application cap**, and benchmark on your actual dataset and infrastructure.

When implementing with Spring LDAP, apply the paging control and cookies over **the same connection**, keep base/filter/scope constant, read only the needed projection, and enforce `maxPages`/deadlines. **Page size does not turn results into a consistent snapshot, does not bypass ACLs/authorization, and does not guarantee crash recovery.** A sound page size decision always rests on measuring throughput, memory, completion, and errors—not page count arithmetic alone.

### References

- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696)
- [RFC 4511 — LDAPv3 Search Operation](https://www.rfc-editor.org/rfc/rfc4511)
- [Spring LDAP Reference — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [Spring LDAP Reference — Basic Usage](https://docs.spring.io/spring-ldap/reference/basic.html)
- [Spring LDAP API — SingleContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/SingleContextSource.html)
- [Spring LDAP API — PagedResultsControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html)
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [Microsoft Learn — LDAP Query Policies](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-adts/3f0137a1-63df-400c-bf97-e1040f055a99)
