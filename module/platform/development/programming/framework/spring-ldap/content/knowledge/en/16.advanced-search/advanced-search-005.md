# Sort Control and Server-Side Sorting in Spring LDAP

A directory administration screen often needs to display a list of users ordered by full name, department, or employee ID. In **Spring LDAP**, standard **LdapTemplate.search(...)** calls return entries in whatever order the LDAP server provides; the application **must not assume** this order is by DN, creation date, or name. When results are large or paginated, loading partial data and **sorting in Java** can cause pages to display an incorrect overall order.

**Server-side sorting** solves this requirement by attaching an **LDAP Sort Control** directly to the search request. The LDAP server performs sorting according to the chosen keys and returns results in that order, while also reporting whether the sort succeeded. This topic belongs to the **Advanced Search** chapter of the **SPRING_LDAP** module, connecting knowledge of filters, search scope, schema, **ContextSource**, **LdapTemplate**, pagination, and LDAP error handling.

## 1. Why Is Server-Side Sorting Needed?

Suppose a search finds users with **cn** values as follows:

~~~text
LDAP search without sort request:
  [Nguyen Van B, Le Thi C, Bui An, Tran A]

LDAP search with ascending sort on cn (illustrative):
  [Bui An, Le Thi C, Nguyen Van B, Tran A]
~~~

The actual order depends on the **matching rule/collation** used by the server; the example above merely illustrates the idea. Never assume Java's Vietnamese locale collation automatically applies to LDAP results.

| Approach | How it works | Suitable when | Limitations |
| --- | --- | --- | --- |
| **Sort in the application** | Client receives results and uses a Java comparator. | Result set is small, loaded **in full**, and needs custom application ordering. | If only the first page is fetched or a size limit hits, the client only sorts the loaded subset; cannot produce a global order. |
| **LDAP Server-side Sort Control** | Server sorts the entire search result set by the requested keys. | Large directory, consistent order needed across pages, or avoiding downloading every entry to the client. | Server must support the control, sort key, and matching rule; may consume CPU/memory or hit administrative limits. |

Incorrect example:

~~~text
Actual set:      [A, B, C, D, E, F]
Server returns:  [F, B, D, A, E, C]   (order not guaranteed)
Client takes 3:  [F, B, D]
Client sorts:    [B, D, F]            (not page 1 of [A, B, C, D, E, F])
~~~

Therefore, if an API asks for "page 1, sorted by **cn**", the server must **sort the query's result set** before returning pages; **sorting each page individually** is not equivalent to sorting the full set.

## 2. LDAP Sort Control Under RFC 2891

**RFC 2891 – LDAP Control Extension for Server Side Sorting of Search Results** defines a pair of controls:

| Control type | OID | Purpose |
| --- | --- | --- |
| **Sort Request Control** | **1.2.840.113556.1.4.473** | Attached to **SearchRequest** to request sorting. |
| **Sort Response Control** | **1.2.840.113556.1.4.474** | Sent by the server in **SearchResultDone** to indicate sort outcome or sort error. |

The sort request carries a **list of keys** prioritized from highest to lowest:

~~~text
SortKeyList = [
  {attributeType: "sn", reverseOrder: false},
  {attributeType: "givenName", reverseOrder: false},
  {attributeType: "uid", reverseOrder: false}
]

Meaning: sort by sn; if sn ties, compare givenName;
         if still tied, compare uid.
~~~

Each key consists of:

- **attributeType:** name or attribute description to sort by, e.g., **cn**, **sn**, **uid**.
- **orderingRule (optional):** matching rule used for ordering comparison; must match the attribute's syntax/schema. If omitted, the server uses the default ordering rule for that attribute when available.
- **reverseOrder (optional):** defaults to **false** (ascending order); set to **true** to reverse the order for that key.

In the wire protocol, the key list is **BER/ASN.1**-encoded inside the control. Do not send the illustrative JSON-like snippet above to the server as a real control. The LDAP/JNDI library handles the encoding.

### Criticality and Checking the Response

An LDAP control has a **critical** flag:

- **critical = true:** if the server does not support the control, the request must fail rather than returning an unsorted result set. This is usually the right choice for APIs that require guaranteed ordering.
- **critical = false:** an unsupported server may **ignore the sort control** and still return search results. Received data **must not be treated as sorted** merely because the search succeeded.

Even when the search returns entries without throwing an exception, **sorting can still fail independently**. The application must inspect the **Sort Response Control** and check **sortResult = success (0)** when ordering is required. Per RFC 2891, if no sort response is present, the client should treat the sort request as ignored. In some cases where the search fails or finds no entries, the server may omit the sort response; distinguish "no data" from "data returned with unconfirmed order."

~~~mermaid
sequenceDiagram
    participant App as Spring LDAP client
    participant Server as LDAP server
    App->>Server: SearchRequest + Sort Request Control (cn)
    Server->>Server: Search + determine order per schema/rule
    Server-->>App: SearchResultEntry in sorted order
    Server-->>App: SearchResultDone + Sort Response Control
    App->>App: Check sortResult before returning order-guaranteed data
~~~

## 3. Using Sort Control With Spring LDAP

Spring LDAP provides the **DirContextProcessor** mechanism to manipulate LDAP request/response controls around an **LdapTemplate.search(...)** call. The processor attaches the control before searching and reads the response after Spring LDAP iterates through the results. When using controls, **ContextSource** must provide an **LdapContext** (typically **LdapContextSource**), rather than a plain **DirContext** that does not support LDAPv3 controls.

Check your library version to choose the appropriate API:

| Spring LDAP version | Approach |
| --- | --- |
| **4.1 and later** | Prefer **SortControlExchange** combined with **ControlExchangeDirContextProcessor**. |
| **3.x** or legacy code | Can use **SortControlDirContextProcessor**; this class is marked **deprecated** in newer versions. |

### Spring LDAP 4.1+ Example: SortControlExchange

The following example assumes **LdapTemplate** is injected, **ContextSource** has base DN **dc=example,dc=org**, and the bind user is authorized to search under **ou=people**. The server must support server-side sorting and the chosen keys. The call finds all **inetOrgPerson** entries with a **uid**, sorted by **cn**, then **uid** to break ties between identical names.

~~~java
import java.util.List;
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
public class SortedPersonSearch {
    private final LdapTemplate ldapTemplate;

    public SortedPersonSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record PersonRow(String uid, String cn) { }

    public List<PersonRow> findByName() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] {"uid", "cn"});
        controls.setTimeLimit(3000); // Client-side limit, in ms.

        var exchange = new SortControlExchange("cn", "uid");
        var processor =
            new ControlExchangeDirContextProcessor
                <SortControl, SortResponseControl>(exchange);

        List<PersonRow> rows = ldapTemplate.search(
                "ou=people",
                "(&(objectClass=inetOrgPerson)(uid=*))",
                controls,
                (AttributesMapper<PersonRow>) attrs ->
                    new PersonRow(text(attrs, "uid"), text(attrs, "cn")),
                processor
        );

        // Only treat results as 'sorted' when the server returns SortResponseControl
        // with success status; never rely on the order of rows alone.
        SortResponseControl response =
                processor.getExchange().getResponse();
        if (response == null || !response.isSorted()) {
            int code = response == null ? -1 : response.getResultCode();
            throw new IllegalStateException(
                    "LDAP server did not confirm sort; sort code=" + code);
        }
        return rows;
    }

    private static String text(Attributes attrs, String name)
            throws javax.naming.NamingException {
        Attribute value = attrs.get(name);
        return value == null ? null : String.valueOf(value.get());
    }
}
~~~

Points to note:

1. **SearchControls.ONELEVEL_SCOPE** searches directly under **ou=people**. If users live across nested child OUs, choose an appropriate scope and consider data volume.
2. **setReturningAttributes(...)** restricts returned attributes; it does **not** restrict how many entries are searched and sorted. A sort key can still be used by the server during sorting even if omitted from returning attributes, subject to access policies.
3. **SortControlExchange("cn", "uid")** specifies two ascending keys. Server support for each key/matching rule must be verified via the response and integration tests.
4. **processor.getExchange().getResponse()** reads the returned control. If the search matches no entries and the response is omitted per the RFC, this example throws "did not confirm sort." Production APIs may handle an empty list separately once the LDAP search itself is verified successful.
5. Create a fresh processor/exchange per request for that search. Never share a stateful processor holding response state as a singleton across concurrent requests.

**Version note:** **SortControlExchange** and **ControlExchangeDirContextProcessor** were introduced in Spring LDAP **4.1**; projects on older Spring LDAP versions must use the APIs available in their version. The code above is a single request/response search example and does not implement paging.

### Spring LDAP 3.x Example: SortControlDirContextProcessor

In applications running Spring LDAP **3.x**, you can use the dedicated single-key processor:

~~~java
import org.springframework.ldap.control.SortControlDirContextProcessor;

SortControlDirContextProcessor sort =
        new SortControlDirContextProcessor("cn");
sort.setCritical(true);

List<String> names = ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        (AttributesMapper<String>) attrs ->
                String.valueOf(attrs.get("cn").get()),
        sort
);

if (!sort.isSorted()) {
    throw new IllegalStateException(
            "LDAP sort failed; resultCode=" + sort.getResultCode());
}
~~~

**SortControlDirContextProcessor** is **stateful**; always create a new instance for each search. In Spring LDAP 4.1+, this class is retained for backward compatibility but deprecated; migrate to the **SortControlExchange** API when upgrading. This 3.x example assumes **controls** is a **SearchControls** configured similarly to the previous example.

## 4. Sort Keys, Data Types, and Result Ordering

LDAP does **not** use Java comparators like **String.CASE_INSENSITIVE_ORDER** to sort. The server applies the **ordering matching rule** associated with the requested attribute or explicitly specified in the control. Results may differ from UI locale collation, especially for Vietnamese diacritics, letter case, numbers stored as strings, and whitespace handling.

| Case | Things to keep in mind |
| --- | --- |
| **cn**, **sn** as Directory String | Sorting depends on the ordering rule and server capabilities. Do not assume every string attribute is sortable by default; the server may return **inappropriateMatching**. |
| Numeric/date attributes with ordering rules | The server may compare by data type and matching rule, rather than lexicographical order of string representations. |
| Missing values (NULL) | Per RFC 2891, missing values sort greater than all valid values: typically at the end when ascending, and at the start when reversed. |
| Multi-valued attributes | RFC 2891 specifies the server uses the least value according to the ordering rule under defined conditions; test with your actual server. |
| Multiple entries sharing the same key | Relative order among tied entries is unspecified; add a stable secondary key that distinguishes entries when supported by the server. |
| Keys containing sensitive data | ACLs and server policies may forbid sorting by attributes the caller is not permitted to read or access. |

For example, to sort by **sn → givenName → uid**, send those three keys in priority order. If an API lets users pick a sort column, **accept only values from an allowlist** (e.g., **cn**, **uid**, **sn**) instead of forwarding arbitrary client-supplied attribute names; also guard against sorting on expensive or sensitive attributes.

### Descending Sort and Custom Matching Rules

With JNDI, **SortKey** lets you specify sort direction and matching rule:

~~~java
import javax.naming.ldap.SortKey;
import javax.naming.ldap.SortControl;
import javax.naming.ldap.Control;

SortKey[] keys = {
    new SortKey("sn", false, null), // descending
    new SortKey("uid", true, null)  // ascending
};
SortControl requestControl = new SortControl(keys, Control.CRITICAL);
~~~

**false** in **SortKey** means **ascending=false** (descending), while **true** means ascending. This snippet only illustrates **how JNDI describes the request control**; to send it via **LdapTemplate**, wrap the control in a version-appropriate **DirContextProcessor/ControlExchange**, rather than merely instantiating **requestControl** and calling a plain search. Never specify a matching rule by name or OID without confirming server support and compatibility with the attribute's syntax.

## 5. Combining Server-Side Sorting With Pagination

With thousands of entries, server-side sorting is often paired with the **Simple Paged Results Control** under **RFC 2696**. This requires distinguishing two concepts:

- **Sorting the entire result set:** the server orders all entries matching the filter.
- **Returning page by page:** the server sends one slice of results and a cookie so the client can fetch the next slice.

~~~text
Search: (objectClass=inetOrgPerson), sort: cn + uid

Server's sorted result set:
  [A, B, C, D, E, F, G, H, I]

Page size = 3:
  Page 1 [A, B, C]  -> cookie1
  Page 2 [D, E, F]  -> cookie2
  Page 3 [G, H, I]  -> end
~~~

RFC 2891 requires sending **the same SortKeyList** in **every SearchRequest** of the paged sequence, and the sort keys **must not change** between pages of the same result set. The server must sort the **entire** result set and then return the corresponding page; sorting each page separately is wrong. Results can be affected if the directory mutates while the client iterates through pages; server-side sorting does not create a consistent snapshot across requests.

When using Spring LDAP:

1. Attach **both the paging control and the sort control** to every search request. Which API fits depends on your Spring LDAP version; you may need a composite **DirContextProcessor/ControlExchange** mechanism.
2. Keep **base DN**, **filter**, **scope**, **sort keys**, **page size**, and related parameters unchanged throughout the pagination loop, unless server documentation specifically allows changes.
3. Preserve the **paged results cookie** and reuse **the same LDAP connection** across the request sequence if required by the provider/server. Spring LDAP offers **SingleContextSource** or transaction-aware context integration to keep the context across page fetches.
4. Check the **Sort Response Control** on pages returned by the server, and handle paging/cookie errors separately; never treat receiving a cookie as proof that sorting succeeded.
5. If the UI requires strictly stable ordering during concurrent updates, design an additional snapshot, version lock, or business rule tolerant of changing data. Sorting and paging alone do not guarantee this.

**Virtual List View (VLV)** is another control used with server-side sorting in some directories, though support is inconsistent; do not treat VLV as a drop-in default replacement for RFC 2696.

## 6. Performance, Limits, and Security

Requesting a sort does not mean the server always completes quickly. The LDAP server may have to gather and compare many entries before sending results; indexes and schema configuration can dramatically affect processing time.

| Issue | Design approach |
| --- | --- |
| Overly broad filter | Narrow **base DN**, **search scope**, and filter before sorting; avoid scanning the whole directory just to display one OU. |
| Sort attribute lacks index or ordering rule | Check schema/matching rules and appropriate indexes per server docs; measure actual queries before optimizing. |
| Resource limits | Configure sensible **size limit**, **time limit**, and page size, and respect administrative limits; do not split filters to bypass limits. |
| Many concurrent sorting clients | Limit concurrency/rate, and monitor p95 latency, timeouts, server memory/CPU, and sort errors. |
| Protected attributes | Allow sorting only on attributes permitted by access policies; enforce ACLs, authentication, and **LDAPS/StartTLS** per security settings. |
| Multilingual data | Verify Unicode/Vietnamese diacritic ordering with your server; if the UI requires a specific locale unsupported by the server, redesign data retrieval or client re-sorting accordingly. |

**setReturningAttributes(...)** reduces data sent back to the client, yet **does not** guarantee reduced server work to find and sort entries. Similarly, **setCountLimit(...)** can cause partial results, so keep API contracts clear regarding completeness and pagination.

In logs and audits, record the **query ID**, **validated base/scope/filter**, **sort keys**, duration, sort response code, and entry count; avoid logging user attributes, passwords, or sensitive tokens.

## 7. Error Handling and Validating Sort Results

**Sort Response Control** can carry its own error code even when the LDAP search does not fail in the same way. Below are **sortResult** codes from RFC 2891:

| sortResult | Common meaning | Action |
| --- | --- | --- |
| **success (0)** | Server confirmed sorting by the specified keys. | Safe to return results with ordering guarantee, subject to search data limits. |
| **noSuchAttribute (16)** | Sort key uses an attribute unrecognized by the server. | Check attribute name/schema and allowlist. |
| **inappropriateMatching (18)** | Matching rule unavailable or incompatible. | Check ordering rule/schema and switch to a compatible key. |
| **timeLimitExceeded (3)** | Sort did not finish before the time limit. | Narrow the query and evaluate performance; do not treat data as sorted. |
| **adminLimitExceeded (11)** | Exceeded server administrative limit. | Narrow the filter or handle per formal limit policies. |
| **insufficientAccessRights (50)** | Lacks privilege to perform the requested sort. | Review ACLs and authorization policies. |
| **busy (51)** or **unwillingToPerform (53)** | Server overloaded or refuses to process. | Measure load, inspect config; apply controlled retries only for transient errors. |
| **No response control** | Sort may have been ignored, or search returned no entries / failed. | Distinguish the cause; never mark **sorted=true** automatically. |

Additionally, if **critical=true** and the server does not support the request control, the LDAP search may fail with **unavailableCriticalExtension (12)**. If **critical=false**, the server may return unsorted results without failing the LDAP search; ignoring the response control in the application is a logic bug.

Do not catch every **Exception**, sort a partial list in Java, and return it as normal results. For APIs requiring mandatory sorting, return a traceable error or let the caller pick another criterion; fall back to client sorting only when the API contract permits it and **the entire result set** is already in memory.

## 8. Integration Testing on an LDAP Server

Because controls and matching rules are **server** capabilities, unit tests only verify request construction and mappers. The following scenarios must be tested against a directory matching your production environment:

| Scenario | Expectation |
| --- | --- |
| No sort requested | Application makes no assumption about LDAP's default order. |
| Ascending sort by **cn** | Results match server-confirmed order with **sortResult=0**. |
| Two-key sort **cn, uid** | When multiple entries share the same cn, uid breaks ties. |
| Records missing the sort key | Verify NULL placement per RFC 2891 and server policy. |
| Vietnamese diacritics and mixed case | Confirm actual ordering rule/collation meets UI expectations. |
| Invalid sort key | Detects **noSuchAttribute**/**inappropriateMatching**; never treats search success as sort success. |
| Server lacks control support, **critical=true** | Receives appropriate error; app does not return data as sorted. |
| Server lacks control support, **critical=false** | Detects control was ignored; handles per API contract. |
| Sort with **Simple Paged Results** | Every page keeps the same sort keys; combined results maintain global order with no duplicates/omissions on static data. |
| Search hits time limit or admin limit | Returns clear error without misreporting order or completeness. |
| Concurrent requests | Dedicated processor and response per request; no cross-request sort state leakage. |

To test paging and stable results, run first against a **static** dataset. Then create scenarios that **add/update/delete entries between pages** to verify how the application handles mutations. Compare against the expected order from the server's matching rule, rather than assuming a Java comparator is the sole ground truth.

## Key Takeaways

The **Server-side Sort Control** asks the LDAP server to order results **before returning them to the client** and is especially useful alongside pagination. With **Spring LDAP**, use **DirContextProcessor** to attach the request control and read the response; choose **SortControlExchange** for 4.1+ or the older processor for 3.x. Always **inspect the Sort Response Control**, pick schema-valid sort keys, keep sort keys consistent across pages, and account for server computation cost. A **successful search** does not by itself prove **a successful sort**.

## References

- [RFC 2891 – LDAP Control Extension for Server Side Sorting of Search Results](https://www.rfc-editor.org/rfc/rfc2891).
- [Spring LDAP – Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html).
- [Spring LDAP – SortControlExchange API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/SortControlExchange.html).
