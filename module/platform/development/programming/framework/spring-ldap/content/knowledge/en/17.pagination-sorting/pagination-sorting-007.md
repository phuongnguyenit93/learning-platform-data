# No Ordering Guarantee When the Server Does Not Support Sorting in Spring LDAP

When building an employee directory with Spring LDAP, a common requirement is displaying users **alphabetically A to Z**, fetching one page at a time. An easily overlooked detail is that **LDAP Search results have no guaranteed order unless the server performs sorting via a confirmed mechanism**.

For example, with the exact same filter `(objectClass=inetOrgPerson)`, a query today might return `An, Chi, Binh`, whereas another run returns `Binh, An, Chi`. Causes include index traversal order, caches, backends, replicas, data updates, or server query plans. Spring LDAP simply receives and maps the entries returned by LDAP; `LdapTemplate.search(...)` itself **does not impose any global order**.

This lesson explains why ordering is part of the **query contract**, how to use and verify LDAP Server-Side Sorting (RFC 2891), how pagination interacts with ordering, and what options exist when the server lacks that capability.

## 1. Arbitrary Order Is Not a Bug in LdapTemplate

Suppose a directory branch contains these entries:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
cn: An Nguyen
sn: Nguyen
uid: an

dn: uid=binh,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
cn: Binh Tran
sn: Tran
uid: binh

dn: uid=chi,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
cn: Chi Le
sn: Le
uid: chi
~~~

A call like:

~~~java
List<String> names = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    (AttributesMapper<String>) attrs ->
        (String) attrs.get("cn").get()
);
~~~

might return `["Binh Tran", "An Nguyen", "Chi Le"]`. Without a client-side `Comparator` or a server-side LDAP sort control, **there is no promise** that results follow `cn`, `sn`, `uid`, DN, or creation time.

Therefore, avoid logic built on assumptions like:

- "The first entry is definitely the employee with the smallest name."
- "Re-running the same search keeps everyone in the same position."
- "The order of the `List` returned by `LdapTemplate` is alphabetical."
- "Page 2 naturally continues page 1 in `cn` order."

**Do not equate an observed order with a protocol-guaranteed order.** A server might happen to return DN order or index order, yet that is not a guarantee an application can rely on for a stable UI.

## 2. LDAP Server-Side Sorting: Request and Response

RFC 2891 defines an LDAP request control asking the server to sort `SearchResultEntry` results **before sending them back**:

| Component | OID | Role |
| --- | --- | --- |
| Sort Request Control | `1.2.840.113556.1.4.473` | Requests sorting by a key list, e.g., `sn` then `cn` |
| Sort Response Control | `1.2.840.113556.1.4.474` | Reports whether the server sorted successfully or why it could not |
| Simple Paged Results Control | `1.2.840.113556.1.4.319` | Pagination (RFC 2696); **not** a sort control |

A sort key can specify an attribute, an appropriate ordering matching rule, and a reverse direction. With multiple sort keys, the server evaluates them in priority order from left to right—for example, `sn` first, then `cn`.

Sending a sort request **does not prove by itself** that results were sorted. Per RFC 2891, the client should consider ordering guaranteed only after receiving a **Sort Response Control** with result `success`.

### 2.1. Why Does Criticality Matter?

An LDAP control has a `criticality` flag:

| Scenario | Behavior per RFC 2891 | Impact on Application |
| --- | --- | --- |
| Server **does not support** sort; request **critical=true** | Server returns `unavailableCriticalExtension` and no entries for that search | Application learns the required sort could not be satisfied |
| Server **does not support** sort; request **critical=false** | Server is instructed to ignore the sort control and run the search normally | May return **unsorted** entries while the operation succeeds |
| Server supports control but cannot sort the chosen key | Reports sort error in response; critical requests may fail | Must check response and result code, not merely whether a list arrived |
| Server sorts successfully | Sort Response Control carries `success` | Valid basis for relying on server-applied ordering |
| No Sort Response Control | No proof the server sorted | Per RFC 2891, treat the sort request as ignored |

For example, an API serving `employees?sort=sn&page=2` **should not** silently return unsorted data when sorting fails. If ordering is mandatory, return an error stating sorting is unsupported or fall back to a bounded, explicitly designed alternative.

## 3. Checking Whether the Server Supports Sorting

An LDAP root DSE (empty DN, `base` scope) typically advertises `supportedControl`. You can query it directly with `ldapsearch` where the CLI tool is installed:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -b "" -s base "(objectClass=*)" supportedControl
~~~

Look for OID `1.2.840.113556.1.4.473` in the list. If present, the server **advertises** support for the Sort Request Control, though that **does not guarantee** every attribute, matching rule, or query size will sort successfully.

Reasons a server with the control may still fail to sort include:

1. **Incompatible attribute:** `sn` or another sort key lacks an ordering matching rule accepted by the server; the server may return `inappropriateMatching` or `noSuchAttribute`.
2. **Resource limits:** result set is too large, exceeding memory, administrative limits, or time limits; the server returns the corresponding error code.
3. **Policies/ACLs:** the bind account may lack permission to read or sort by the key.
4. **Heterogeneous backends:** different endpoints, replicas, or directory partitions may differ in capabilities or versions.
5. **Chaining/referrals:** if a search aggregates entries across sources, the server must satisfy RFC 2891 sorting across the combined result; relying on per-source ordering alone is insufficient.

Conversely, **not seeing the OID** in a root DSE read does not prove the server cannot support sorting under any configuration: permissions, capability advertisement, and server policies vary. When ordering affects business correctness, verify against the exact server version's documentation and a test query that checks the sort response.

## 4. Spring LDAP Example: Verifying the Sort Result

Spring LDAP provides `DirContextProcessor` to attach LDAP controls before a search and read response controls after completion. **In Spring LDAP 4.1 and later**, use `SortControlExchange` with `ControlExchangeDirContextProcessor`; they replace the older `SortControlDirContextProcessor` approach deprecated in recent versions.

The example below assumes `LdapContextSource` is configured with base DN `dc=example,dc=org`, LDAPv3 over TLS, and a server supporting sorting by `sn`. To use `SortControlExchange`, your application needs a Spring LDAP version that includes that class.

LDAP controls require a context supporting `LdapContext`, so configure `LdapContextSource` appropriately. For a search returning **0 entries**, RFC 2891 permits the server to omit the Sort Response Control. The example below adopts a **strict** verification policy and reports an unconfirmed sort even in that case; real applications can handle an empty list separately while still never inferring server sort support from an empty result.

~~~java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;
import javax.naming.ldap.SortControl;
import javax.naming.ldap.SortResponseControl;

import org.springframework.ldap.control.ControlExchangeDirContextProcessor;
import org.springframework.ldap.control.SortControlExchange;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class SortedEmployeeSearch {

    public record Employee(String uid, String surname, String commonName) {}

    private final LdapTemplate ldapTemplate;

    public SortedEmployeeSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<Employee> findBySurname() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"uid", "sn", "cn"});

        // Create a fresh processor for each search.
        ControlExchangeDirContextProcessor<SortControl, SortResponseControl> sort =
            new ControlExchangeDirContextProcessor<>(
                new SortControlExchange("sn")
            );

        List<Employee> rows = ldapTemplate.search(
            "ou=people",
            "(objectClass=inetOrgPerson)",
            controls,
            (AttributesMapper<Employee>) attrs -> new Employee(
                text(attrs, "uid"),
                text(attrs, "sn"),
                text(attrs, "cn")
            ),
            sort
        );

        SortResponseControl response = sort.getExchange().getResponse();
        if (response == null || !response.isSorted()) {
            String detail = response == null
                ? "server omitted sort response"
                : "sort result code = " + response.getResultCode();
            throw new IllegalStateException(
                "Unable to guarantee ordering by sn: " + detail
            );
        }
        return rows;
    }

    private static String text(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null ? null : (String) attribute.get();
    }
}
~~~

The crucial step is inspecting `sort.getExchange().getResponse()` and `response.isSorted()`. If the server does not support a critical sort or rejects the request, `ldapTemplate.search(...)` may also **throw an exception before the response-checking code runs**. Callers must classify those failures as search/sort errors rather than pretending the list is "sorted".

The example intentionally uses **one** key, `sn`. Two entries sharing surname `Nguyen` can still swap relative positions. If business rules require deterministic ordering across ties, add a **unique secondary key** that the server allows sorting on, such as `uid` when schema and policies guarantee uniqueness within the search scope. RFC 2891 supports multiple keys; test each key's support on your server.

In Spring LDAP 3.x, you may encounter legacy examples using:

~~~java
SortControlDirContextProcessor sort =
    new SortControlDirContextProcessor("sn");

// After the search using the processor:
boolean serverSorted = sort.isSorted();
int resultCode = sort.getResultCode();
~~~

That reflects the older API; do not mix snippets with 4.1+ APIs without verifying dependencies. Regardless of version, **always check the actual sort result** rather than marking success just because a request control was sent.

## 5. Why Does Pagination Make This Worse?

**Simple Paged Results** (RFC 2696) splits results into pages using a server-issued cookie. It avoids loading too many entries in one response, yet **provides no sorting criterion**.

Suppose a server returns four names in arbitrary order with page size = 2:

~~~text
Page 1 from LDAP: [Zoey, An]
Page 2 from LDAP: [Binh, Mai]
~~~

If the client sorts **each page individually**, you get:

~~~text
Page 1 after sort: [An, Zoey]
Page 2 after sort: [Binh, Mai]
Combined pages:    [An, Zoey, Binh, Mai]  <-- still globally out of order
~~~

Sorting all four records produces `[An, Binh, Mai, Zoey]`. Thus, **sorting after pagination does not yield pages of a globally sorted list**.

### 5.1. When the Server Supports Both Sorting and Paging

RFC 2891 specifies that when combining Sort Request Control with Paged Results Control, the server should sort the **entire matching set** before paginating, rather than sorting each page separately. On subsequent page requests, the client must keep the **same sort key list**, search base, filter, scope, and related query parameters. The paging cookie is opaque data; never alter it or reuse it across different queries.

In Spring LDAP, paged results typically use `PagedResultsControlExchangeDirContextProcessor` and may require `SingleContextSource` to **hold the same underlying connection** across page requests. Combining paging and sort controls simultaneously must be tested on your specific Spring LDAP version and backend; do not assume every server supports both controls together.

### 5.2. Even When Sorted, Mutating Data Shifts Pages

Sorting defines an ordering criterion, not **snapshot isolation** across multiple searches:

~~~text
T0: [An, Binh, Chi, Dung], size = 2
Page 1 = [An, Binh]
T1: an entry "Bao" is added between the two reads
Page 2 may differ from expectations depending on server and paging mechanics
~~~

For large data syncs, check server documentation regarding cookie consistency, concurrent modification behavior, and session boundaries. **Do not use page position as an entry's identity.** Use a stable identifier to handle duplicates/shifts or resynchronize when needed.

## 6. Fallback: Client-Side Sorting When the Server Lacks Support

If A–Z display is mandatory and the server does not support sorting, you can **fetch the entire scoped dataset, verify the query completed completely, and sort in Java before slicing pages**. This works when the dataset is **small and strictly bounded**.

The example below uses `Collator` to compare surnames using Vietnamese locale rules in Java, with `uid` as a secondary key. It assumes each entry has string `sn` and `uid` values and that `uid` is unique within this business branch.

~~~java
import java.text.Collator;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class LocalSortedPeople {

    public record Person(String uid, String surname) {}

    private final LdapTemplate ldapTemplate;

    public LocalSortedPeople(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<Person> loadAndSortAll() {
        // Only for bounded datasets after handling size/time limit errors.
        List<Person> rows = new ArrayList<>(ldapTemplate.search(
            "ou=people",
            "(objectClass=inetOrgPerson)",
            (AttributesMapper<Person>) attrs -> new Person(
                (String) attrs.get("uid").get(),
                (String) attrs.get("sn").get()
            )
        ));

        Collator vi = Collator.getInstance(Locale.forLanguageTag("vi-VN"));
        Comparator<Person> byNameThenUid =
            Comparator.comparing(Person::surname, vi)
                      .thenComparing(Person::uid);
        rows.sort(byNameThenUid);
        return List.copyOf(rows);
    }

    public List<Person> onePage(List<Person> sorted, int offset, int size) {
        if (offset < 0 || size <= 0 || offset > sorted.size()) {
            throw new IllegalArgumentException("Invalid offset or size");
        }
        int end = (int) Math.min((long) sorted.size(), (long) offset + size);
        return sorted.subList(offset, end);
    }
}
~~~

**Applicability and limitations:**

- `loadAndSortAll()` is valid only if the system **genuinely retrieved all matching entries**. Detect `SizeLimitExceededException`, `TimeLimitExceededException`, referral/partial result exceptions, and server caps; receiving a `List` does not automatically prove completeness.
- Configure `ldapTemplate.setIgnoreSizeLimitExceededException(false)` on a controlled bean if you do not want count-limit errors swallowed. Never disable server limits purely to facilitate sorting.
- `Collator` depends on locale and settings; Java sort results may **differ** from another LDAP server's matching/ordering rules.
- If `sn` or `uid` can be missing, add explicit null handling before production use. `inetOrgPerson` typically requires `sn`, yet `uid` and read permissions still depend on entries, schema, and ACLs.
- Never use this strategy for millions of entries or arbitrary UI pagination that reloads all of LDAP on every page request. For large datasets, consider a dedicated search/index store or adjust product requirements to match server capabilities.

If every page request **reloads and re-sorts the entire set**, concurrent updates can still shift page boundaries. You may need an application-level cache/snapshot with explicit TTL and consistency controls rather than promising "page 2 always continues page 1" on live mutating data.

## 7. Choosing Honest API and UI Behavior

A production system should expose **sort capability** and sort confirmation transparently:

| Requirement | Recommended Approach | What to Avoid |
| --- | --- | --- |
| Small list, A–Z needed | Fetch full set, sort in Java, then paginate in app | Sorting individual LDAP pages separately |
| Large list, real paging, server supports RFC 2891 | Send server-side sort control, verify sort response; pair with paging if supported | Treating a sent request as confirmed sorting |
| Server lacks sort support, large dataset | Return unsupported error / bounded results per product capability, or use dedicated search/index service | Returning `sorted=true` when data is unsorted |
| Multiple replicas or sources | Pick a consistent endpoint; define how sources are merged and globally sorted | Assuming individually sorted sources stay globally sorted |
| Sorting on multi-valued or nullable attributes | Check RFC 2891 and matching rules, test live, add secondary key | Assuming every entry has exactly one sort-key value |

For multi-valued attributes, RFC 2891 recommends choosing the lowest value under the ordering rule when no other control dictates otherwise. Entries missing the sort key are treated as NULL per the RFC; in reverse order, NULL placement flips accordingly. This demonstrates that **order depends on matching rules and data**, not merely parameter strings like `sort=mail` or `sort=cn`.

When returning results to clients, an API can expose an explicit contract such as:

~~~json
{
  "items": [
    {"uid": "an", "sn": "Nguyen"},
    {"uid": "binh", "sn": "Tran"}
  ],
  "sort": {
    "key": "sn",
    "direction": "asc",
    "confirmed": true,
    "performedBy": "ldap-server"
  },
  "page": {"index": 0, "size": 2}
}
~~~

This is an **application-designed JSON example**, not a native response from LDAP or Spring LDAP. Set `confirmed=true` only when the application has verifiable evidence—such as a Sort Response Control with `success` or full application-side sorting per its contract.

## 8. Error Scenarios and Diagnostics

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| Missing sort response even though search returned data | Server ignored non-critical sort control or omitted response | Check OID support; do not treat data as sorted |
| `unavailableCriticalExtension` | Server does not support critical sort or cannot satisfy it | Report unsupported feature; choose approved fallback |
| Sort response returns `inappropriateMatching` | Attribute/ordering rule mismatch | Change sort key or check server schema |
| Sort response returns `noSuchAttribute` | Server does not recognize sort attribute | Inspect schema, attribute name, and backend capability |
| Individual pages look A–Z, but combined pages are scrambled | Client sorted each page individually | Sort full set before slicing or use global server-side sort |
| Same filter returns different order across runs | No guaranteed sort; tied keys; replicas/concurrency | Use confirmed sorting and appropriate tie-breaker keys |
| Same sort key orders accented text differently | LDAP ordering rule differs from Java `Collator` | Define standard locale/sort rules for the business domain |
| Missing entries during pagination | Size/time limits, referrals, stale cookie/connection mismatch, or concurrent updates | Classify errors; check cookie, endpoint, and full search status |

Avoid logging full personal attributes, passwords, or tokens during debugging. Log control OIDs, sort keys, result codes, endpoints, timings, and sanitized errors. Query accounts should use least-privilege read access, TLS, and proper certificate validation.

## 9. Meaningful Tests

In a controllable test LDAP server, prepare at least four entries whose names are not in DN order and two entries sharing the same surname. Then test:

1. **Without sort control:** verify the application **does not claim** guaranteed order, even if results happen to appear A–Z.
2. **Critical sort against an unsupported server:** verify the error is handled and the API never returns `sorted=true`.
3. **Non-critical sort against an unsupported server:** verify the application detects the missing sort response rather than trusting the returned order.
4. **Sort against a supported server:** assert both the Sort Response Control result code and the returned list order.
5. **Two entries with the same `sn`:** add a unique secondary key and verify deterministic tie-break order per contract.
6. **Multiple pages:** construct data where per-page sorting yields the wrong global order; compare against sorting the full set before paging.
7. **Updates between page reads:** observe potential duplicates/skips and define a handling policy.
8. **Missing, multi-valued, or accented attributes:** verify ordering against schema/matching rules and Java `Collator` behavior.

These tests must assert **sort confirmation status** and actual output order, not just entry count. A test proves ordering only for **one specific server, dataset, and configuration**; it does not automatically generalize across all backends or replicas.

## 10. Practice Exercise

A Spring LDAP API uses `pageSize=2`, and the server returns four records in the order `[Minh, An, Dung, Binh]`. The server **does not support** RFC 2891.

1. If the API fetches two pages and sorts each page in Java, is the combined list guaranteed A–Z? Compute the outcome.
2. If the request sends a sort control with `critical=false` and receives no sort response, may it return `sortConfirmed=true`?
3. If `critical=true` is rejected, should the API return data claiming it is sorted, or report an error / controlled fallback?
4. If the total list is very small, propose the sequence of steps to return page 2 accurately in A–Z order.
5. If two entries share the same `sn`, what additional condition minimizes position shifts across reads?
6. Does an empty paging cookie prove the LDAP server sorted the results? Why?

**Answer hints:** (1) page 1 becomes `[An, Minh]`, page 2 becomes `[Binh, Dung]`, combined `[An, Minh, Binh, Dung]` is still wrong; (2) no; (3) report an error or execute a bounded fallback; (4) load the full dataset, check limits/errors, sort everything, then slice pages; (5) add a unique secondary key supported by server/client and handle concurrent updates; (6) no—the cookie only indicates the query's pagination state.

## 11. Key Takeaways

- LDAP Search **provides no ordering guarantee** unless the server executes confirmed sorting or the application sorts the complete dataset itself.
- The RFC 2891 Sort Request Control is only a **request**. Only a Sort Response Control with `success` proves the server sorted the results.
- **Critical sort** fails clearly when unsupported; **non-critical sort** may be silently ignored while the search still returns unsorted entries.
- **Pagination is not sorting.** Sorting individual pages does not establish global order, and sorting + paging does not automatically create an immutable snapshot when data mutates.
- When the server lacks sort support, **client-side Java sorting after loading the complete dataset** should be used only for bounded sizes; for large datasets, adapt the architecture or API contract.
- Check matching rules, tie-breaker keys, completeness, limit errors, referrals, read permissions, and endpoints to know the exact ordering guarantees of displayed lists.

### References

- [RFC 2891 — LDAP Control Extension for Server Side Sorting](https://www.rfc-editor.org/rfc/rfc2891)
- [RFC 2696 — LDAP Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696)
- [RFC 4511 — Lightweight Directory Access Protocol (LDAPv3)](https://www.rfc-editor.org/rfc/rfc4511)
- [Spring LDAP — Processing the DirContext (DirContextProcessor and paged results)](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — SortControlExchange API (4.1+)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/SortControlExchange.html)
- [Spring LDAP — ControlExchangeDirContextProcessor API (4.1+)](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/ControlExchangeDirContextProcessor.html)
- [Oracle JNDI — SortControl, SortResponseControl](https://docs.oracle.com/en/java/javase/25/docs/api/java.naming/javax/naming/ldap/SortControl.html)
