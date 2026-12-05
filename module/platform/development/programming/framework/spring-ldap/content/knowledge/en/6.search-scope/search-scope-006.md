# Limiting result count and search time

When searching LDAP, the question is not only **"which entries match the filter?"** but also **"how many entries may be returned and how long may the query run?"** A valid filter can still consume heavy resources if the search base is too broad, the scope is inappropriate, or the condition cannot leverage an LDAP server index.

Within the **Search scope** chapter of the **SPRING_LDAP** module, this lesson focuses on two search limits: **size limit** (limit on result entry count) and **time limit** (limit on search processing time). This knowledge applies directly when using `LdapTemplate`, `LdapClient`, configuring `ContextSource`, handling exceptions, and testing LDAP access safely.

**After this lesson, you will be able to:**

- Distinguish `sizeLimit`, `timeLimit`, server-enforced limits, and connection/network timeouts.
- Understand the exact meaning of `0` in an LDAP SearchRequest and Java's `SearchControls`.
- Set limits using `ldapsearch` and Spring LDAP, and interpret results when limits are exceeded.
- Decide when to narrow base/scope/filter, paginate, or redesign a query.
- Test normal paths, quota exceeded, timeouts, and restricted access permissions.

## 1. Context: what does an LDAP query consist of?

Suppose an LDAP server manages 300,000 employees under `ou=People,dc=example,dc=org`, organized into multiple child OUs by location and department. The application needs to find people currently working in a specific unit.

An LDAP SearchRequest has key components:

| Component | Example | Effect |
| --- | --- | --- |
| Search base | `ou=People,dc=example,dc=org` | Specifies the root entry of the search region |
| Search scope | `SUBTREE` | Includes the base and all descendant entries |
| Filter | `(&(objectClass=inetOrgPerson)(departmentNumber=ENG))` | Selects entries satisfying the criteria |
| Attributes | `uid`, `cn`, `mail` | Selects fields to return |
| Size limit | `50` | Client requests at most 50 result entries |
| Time limit | `5` seconds | Client requests a search time limit on the LDAP server |
| Deref aliases | Depends on config | Determines how aliases are handled during the query |

Note: **search base/scope/filter determine which entries are evaluated and which can match; size/time limits cap resources and result volume of the search**. These components complement each other rather than replacing one another.

For example, if the filter matches 10,000 entries but the size limit is 50, the application must not treat the 50 received entries as **the complete** result set. If the search takes too long, the server may terminate with a time limit error even after the client has already received a subset of entries.

## 2. Size limit: limiting the number of returned entries

According to the SearchRequest model in **RFC 4511**, `sizeLimit` is the maximum number of result entries the client asks the server to return for a search operation.

```text
Application searches for ENG department employees
          |
          v
      LDAP search
          |
          v
  2,400 entries match filter
          |
          | sizeLimit = 50
          v
    Up to 50 entries
    and completion status from server
```

### 2.1. Size limit counts entries, not attributes

An entry with:

- `cn`: one value;
- `mail`: two values;
- `memberOf`: dozens of values (if supported by the server);

still counts as **one result entry**, not dozens of results simply because it has many attributes/values.

If a group holds 5,000 `member` values and the query returns just **one group entry**, `sizeLimit = 1` will not necessarily make the response small: a single entry's payload can be huge. Therefore, limit both **the entry count** and **the list of attributes to read**.

### 2.2. What does the value `0` mean?

In an LDAP SearchRequest:

- `sizeLimit = 0`: **the client does not request a specific entry count limit**.
- `sizeLimit = N` where `N > 0`: the client requests at most `N` entries.

**`0` does not mean the server is forced to return every entry.** The server may still enforce a default or administrative limit per account, search type, query cost, or deployment configuration.

For example:

| Client requests | Server max allowed | What can happen |
| --- | --- | --- |
| `sizeLimit = 20` | 1,000 | Query stops per the 20 request if more entries exist |
| `sizeLimit = 0` | 500 | Server can still stop upon reaching 500 |
| `sizeLimit = 2,000` | 500 | Server limit can take precedence first |
| `sizeLimit = 20` | 500 | If only 12 entries match, returns all 12 and succeeds |

Do not assume the result is a stable "first 20 entries" across runs. Without a server-supported sorting mechanism, **return order is not a guaranteed business order**.

### 2.3. Size limit differs from pagination

`sizeLimit = 50` does not mean "page 1 of 50 results" in standard LDAP protocol semantics. It is **a single-search cap**.

To browse across multiple pages, the client needs a mechanism such as **Simple Paged Results** (RFC 2696), if supported by the server, along with paging cookie management. **Page size = 50** and **size limit = 50** are two distinct concepts:

| Criterion | Size limit | Page size |
| --- | --- | --- |
| Purpose | Cap the entry count in one search | Split the result stream into batches |
| When more than 50 entries are needed | The query may be capped/errored | Can request the next page if the server supports it |
| Needs a paging cookie? | No | Usually yes |
| Bypasses server limits? | No | No |

## 3. Time limit: limiting search duration

In **RFC 4511**, SearchRequest `timeLimit` is measured in **seconds**. A value of `0` means the client specifies no search processing time limit. The server can still enforce its own limit.

```text
Client sends search request (timeLimit = 5 seconds)
                   |
                   v
         Server starts search
                   |
            scan / use index
                   |
       +-----------+------------+
       |                        |
  Finishes in time        Exceeds limit
       |                        |
  Returns entries + success  May return entries
                            then report timeLimitExceeded error
```

### 3.1. Easily confused time units

| API/tool | Parameter | Unit |
| --- | --- | --- |
| LDAP SearchRequest (RFC 4511) | `timeLimit` | **Seconds** |
| OpenLDAP `ldapsearch` | `-l 5` | **Seconds** |
| JNDI `SearchControls` | `setTimeLimit(5000)` | **Milliseconds** |
| Spring LDAP query API | `timeLimit(5000)` | Usually passed via JNDI SearchControls, in **milliseconds** |

In Java, `SearchControls.setTimeLimit(5000)` represents **5,000 ms**, i.e., 5 seconds. Do not pass `5` if your intent is 5 seconds in that API.

When mapping between Java's millisecond API and the LDAP protocol's second-based limit, precision and rounding may depend on the provider and server. Moreover, the end-to-end response time observed by the application includes network latency and client-side processing. **Do not treat the LDAP time limit as a strict wall-clock timer for an entire HTTP request.**

### 3.2. Time limit is not a network timeout

A Spring application can be subject to several different timeouts:

| Mechanism | Where it applies | Example scenario |
| --- | --- | --- |
| LDAP `timeLimit` | Time the server is allowed to process the search request | Filter too broad, unsuitable index |
| Connect timeout | Time the client waits to connect to the LDAP server | Server unresponsive during TCP handshake |
| Read timeout | Time the client waits for response bytes on the connection | Slow network, server stops sending |
| API/HTTP request timeout | Deadline for the overall application request | Application must reply within SLA |
| Business or job deadline | Limit for an entire job spanning multiple searches | Periodic sync exceeds allowed window |

For instance, setting `timeLimit = 3` seconds on an LDAP search **does not guarantee** the application call always finishes within 3 seconds: connection creation, TLS handshake, authentication, data transfer, or running multiple operations can make total time longer.

With the JNDI LDAP provider, properties like `com.sun.jndi.ldap.connect.timeout` and `com.sun.jndi.ldap.read.timeout` are commonly used to control connect and read timeouts, which serve a **different purpose** from `SearchControls.setTimeLimit(...)`. Final configuration must be compatible with your Java version, LDAP driver, and `ContextSource`.

## 4. How do client limits and server limits interact?

A **client-requested limit** is what the application asks for. A **server-enforced limit** is the actual ceiling applied by the LDAP server based on configuration, policy, or the accessing account.

Example system requirements:

- Regular users: search up to 500 entries in one search.
- Sync account: may be granted a higher quota.
- Client query sets `sizeLimit = 100` and `timeLimit = 5` seconds.

Behaviorally, the server may stop upon hitting the **stricter** of the relevant limits. However, exact reporting and mechanics depend on the LDAP server, limit type, and supported protocol/controls.

Common sources of limits:

1. **Server-wide limits:** max entry count, query time, cost, or number of examined records.
2. **User/account limits:** different bind users have different privileges and quotas.
3. **Client-side limits:** `sizeLimit` / `timeLimit` values in the request.
4. **Application-level limits:** e.g., an API returns at most 50 records even if LDAP could return more.
5. **Resource limits:** network, memory, connection count, concurrent query count.

### 4.1. `0` does not mean "unlimited" at every layer

Example:

```text
Client: sizeLimit = 0, timeLimit = 0
Server: max 500 entries, 10 seconds/search
Application API: max 50 items/response
```

In this scenario, the client **requests no specific LDAP limit**, yet the server can still enforce 500 entries and 10 seconds, while the application returns at most 50 items to the end user. The three limit layers serve three different goals.

### 4.2. Narrowing the query beats merely raising limits

When too many entries match, helpful improvements typically include:

- Using a base DN close to the target data: `ou=Engineering,ou=People,...` instead of starting at a high suffix if the operation only concerns Engineering.
- Choosing `BASE` or `ONELEVEL` scope when full `SUBTREE` is unnecessary.
- Using a sufficiently specific filter and attributes with appropriate matching rules.
- Avoiding requesting unnecessary attributes; fetch only `uid`, `cn` for list screens.
- For large datasets, considering pagination if supported by the server.
- Discussing indexes and query plans with directory administrators instead of merely raising system-wide limits.

**Note:** raising limits can increase resource consumption and strain the system. Unindexed attributes or expensive matching filters can make searches slow even when only a few result entries are needed.

## 5. Experimenting with `ldapsearch`

OpenLDAP `ldapsearch` has two commonly used options:

- `-z <number>`: size limit, counted in **entries**.
- `-l <number>`: time limit, counted in **seconds**.

Example searching for at most 50 entries within 5 seconds of LDAP search processing:

```bash
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "cn=reader,ou=ServiceAccounts,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" \
  -s sub -z 50 -l 5 \
  "(&(objectClass=inetOrgPerson)(departmentNumber=ENG))" \
  uid cn mail
```

Explanation:

| Component | Meaning |
| --- | --- |
| `-H ldaps://...` | Connect to LDAP over TLS from the start of the session |
| `-D ... -W` | Bind as the reader account DN, prompting for password interactively |
| `-b ...` | Base DN |
| `-s sub` | Whole-subtree search scope |
| `-z 50` | Request a limit of 50 entries |
| `-l 5` | Request a 5-second search limit |
| Filter | Select users belonging to the ENG department |
| `uid cn mail` | Request only the attributes needed for display |

Use `-W` to avoid putting passwords on the command line. In real environments, always configure proper TLS certificate verification and a bind account with the minimum read privileges required.

### 5.1. What if the client wants to request no limit?

```bash
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -b "ou=People,dc=example,dc=org" \
  -s sub -z 0 -l 0 \
  "(objectClass=inetOrgPerson)" uid cn
```

`-z 0` and `-l 0` request **no client-specified limits**. Do not assume the server is guaranteed to return every employee; server configuration and access permissions still govern the outcome.

The example command omits `-D`, so it may run an anonymous query if the server allows it; many production systems require binding.

### 5.2. Observing truncated results

Suppose the filter matches 1,200 employees, while the client requests `-z 50`. The server may return up to 50 entries and terminate with `sizeLimitExceeded`. Depending on the tool, the final message may look like:

```text
Size limit exceeded (4)
```

If search time runs out, the message may look like:

```text
Time limit exceeded (3)
```

**Entries received before the error do not prove the query succeeded completely.** When testing or writing applications, check the **LDAP search completion status**, not just the number of entries printed on screen.

If there are exactly 50 results with a success status, you still cannot rely on the number 50 alone to know whether a 51st entry exists unless an additional indicator is present; to know for sure, use querying/counting approaches supported by the server and business logic.

## 6. Limiting searches in Spring LDAP

Spring LDAP allows calling `LdapTemplate` with JNDI's **SearchControls** or using a query object from `LdapQueryBuilder`. The examples below assume `ContextSource` is configured with:

```java
contextSource.setBase("dc=example,dc=org");
```

Accordingly, the search base passed to `LdapTemplate` is `ou=People`, **relative to** `dc=example,dc=org`.

### 6.1. Using `SearchControls` with `LdapTemplate`

This most clearly illustrates the limit parameters in Java:

```java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public final class PeopleDirectory {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectory(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findPeople() {
        SearchControls controls = new SearchControls();

        // Scope covering the entire subtree under ou=People.
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);

        // Limit the number of ENTRIES in a single search.
        controls.setCountLimit(50L);

        // 3,000 milliseconds = 3 seconds (JNDI API).
        controls.setTimeLimit(3000);

        // Fetch only the required fields.
        controls.setReturningAttributes(new String[] {"uid", "cn"});

        return ldapTemplate.search(
            "ou=People",
            "(objectClass=inetOrgPerson)",
            controls,
            (AttributesMapper<String>) attrs ->
                attrs.get("uid").get().toString()
        );
    }
}
```

When reading the code:

- `setCountLimit(50L)` sets a limit of 50 **entries**; `0L` means no entry count limit requested from JNDI.
- `setTimeLimit(3000)` sets a limit of 3,000 **milliseconds**; `0` means no time limit requested via SearchControls.
- `setReturningAttributes(...)` restricts the amount of data per entry.
- The filter in the example is a **string constant**, containing no user input, so it is syntactically safe.
- `AttributesMapper` maps entries to Java data; in a real application, handle cases where an attribute is missing or hidden by ACLs.

**Important:** When a search terminates due to a limit, `ldapTemplate.search(...)` can throw an exception. Do not write code assuming the method always returns a short `List`, even if the server sent some entries before the error.

### 6.2. Using `LdapQueryBuilder`

The query builder expresses base/scope/filter and limits in one declaration while safely building filters from values:

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public List<String> findEngEmployees(
        LdapTemplate ldapTemplate,
        String departmentCode) {

    LdapQuery ldapQuery = query()
        .base("ou=People")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(50)
        .timeLimit(3000)
        .attributes("uid", "cn")
        .where("objectClass").is("inetOrgPerson")
        .and("departmentNumber").is(departmentCode);

    return ldapTemplate.search(
        ldapQuery,
        (AttributesMapper<String>) attrs ->
            attrs.get("uid").get().toString()
    );
}
```

`departmentCode` is **a value placed into the filter**; the query builder handles escaping special characters in the LDAP filter context. Do not concatenate strings like `"(departmentNumber=" + departmentCode + ")"`.

With Spring LDAP APIs built on JNDI, `timeLimit(3000)` corresponds to setting `SearchControls`'s **millisecond** limit. Always confirm the exact API of the Spring LDAP version your project uses when upgrading libraries.

### 6.3. Network timeouts and `ContextSource`

In applications, timeouts are commonly configured additionally at the JNDI environment level. For instance, with the JNDI LDAP provider you can use properties:

```properties
com.sun.jndi.ldap.connect.timeout=5000
com.sun.jndi.ldap.read.timeout=10000
```

Both values are in **milliseconds** for the respective provider. They control connection/read behavior and do not replace `SearchControls.setTimeLimit(...)`.

When using pooling, TLS, or another LDAP provider, verify which timeout mechanisms are supported and when settings take effect. A connection borrowed from a pool may behave differently from opening a fresh connection. An HTTP endpoint's deadline should account for total time spent acquiring a connection, binding, searching, mapping data, and responding.

## 7. Truncated results and error handling

LDAP defines **result codes** for limit scenarios:

| LDAP result code | Numeric code | Common meaning |
| --- | --- | --- |
| `success` | `0` | Search completed successfully per server state |
| `timeLimitExceeded` | `3` | Search time limit was exceeded |
| `sizeLimitExceeded` | `4` | Entry count limit was exceeded |
| `adminLimitExceeded` | `11` | An administrative limit enforced by the server was exceeded |
| `unwillingToPerform` | `53` | Server is unwilling to perform the operation under certain conditions |

`adminLimitExceeded` may reflect limits not directly expressed through client `sizeLimit`/`timeLimit`, depending on server policy. Do not lump everything together as `sizeLimitExceeded`.

### 7.1. Never treat partial data as a complete result

An LDAP search can emit multiple **SearchResultEntry** messages before sending **SearchResultDone**. If the final status is a limit-exceeded error, the entries already observed are only **partial results**.

Practical scenario:

```text
GET /directory/people?department=ENG
       |
       v
LDAP search
       |
       ├── 50 entries read
       └── SearchResultDone: sizeLimitExceeded
       |
       v
Application must treat this as incomplete data
```

If the use case is "show the first 50 items and indicate more data exists," the application must design pagination or a clear indicator based on protocol/product capabilities. If the use case is "synchronize all employees," silently treating those 50 entries as the full dataset can cause severe consequences, such as mistakenly marking the remaining employees as deleted.

Do not equate JNDI/Spring LDAP's **`PartialResultException`** (commonly related to referral handling in certain situations) with results **truncated by size/time limits**. Determine the cause from the actual exception and LDAP result code.

### 7.2. Handling strategies by purpose

| Use case | What to do when limits are exceeded? |
| --- | --- |
| People search autocomplete | Narrow filter and scope; return a status asking the user to type more characters if needed |
| Large user lists | Use pagination if supported by the server; cap attributes, page size, and deadline |
| Finding one exact user by `uid` | Use a selective base and filter; small appropriate size limit, handle missing/non-unique cases |
| Full directory sync | Do not treat partial results as a complete snapshot; use a proper resume/checkpoint workflow |
| Full reporting | Use optimized queries, appropriate pagination/streaming, and record completion status |
| Abnormally slow query | Inspect indexes, filter, scope, permissions, and server limits; measure latency per layer |

When reporting errors to external APIs, distinguish "too many results," "timed out," "no results," and "unauthorized." Do not leak internal LDAP structure or sensitive details in public messages.

### 7.3. Does retrying help?

If a search consistently exceeds `sizeLimit` because the filter matches too many entries, **retrying identically will not make the query return all results**. You must split the query or paginate.

If `timeLimitExceeded` happens due to transient load, retrying may be appropriate with **backoff** and a bounded retry count. However, you must still handle the case where server resources remain overloaded. Continuous, concurrent retries across many requests can make the problem worse.

## 8. Pagination when many results are needed

The **Simple Paged Results Control** defined in **RFC 2696** lets the client request results in batches and use a **cookie** to fetch the next batch, if supported by the server.

Logical flow:

```mermaid
flowchart TD
    A[Prepare base, scope, filter, and page size] --> B[Send search with Paged Results Control]
    B --> C{Received result successfully?}
    C -->|No| E[Mark incomplete and handle error]
    C -->|Yes| D[Read entries and server-returned cookie]
    D --> F{Cookie has more data?}
    F -->|Yes| B
    F -->|No| G[Finish browsing results]
```

Points to remember:

- **Page size** is the requested batch size; the server may apply its own policy.
- The cookie is opaque data: **do not decode or modify the cookie yourself**; send it back as specified by the protocol.
- Each page can still fail due to ACLs, time limits, administrative limits, or server state changes.
- Do not assume pagination always yields a **consistent snapshot** if data mutates between pages; if consistent synchronization is required, consider dedicated server sync/changelog mechanisms.
- Do not use a small size limit as a way to "force a first page." Pagination and overall query limits should be designed together according to server and client API capabilities.

### 8.1. Paginated `ldapsearch` example

On OpenLDAP client versions supporting the extension, you can run:

```bash
ldapsearch -LLL -x -H "ldaps://ldap.example.org:636" \
  -D "cn=reader,ou=ServiceAccounts,dc=example,dc=org" -W \
  -b "ou=People,dc=example,dc=org" -s sub \
  -E pr=100/noprompt \
  "(objectClass=inetOrgPerson)" uid cn
```

`-E pr=100/noprompt` requests Simple Paged Results with a page size of 100 without pausing to prompt between pages (verify exact syntax for your `ldapsearch` version).

**Do not assume pagination is supported:** verify that the LDAP server advertises Simple Paged Results Control OID `1.2.840.113556.1.4.319` or test directly with appropriate permissions. The server can also enforce quotas even when the control is supported.

### 8.2. How large a page size should you choose?

There is no single optimal page size for every system:

- Small pages: less data per trip, but more round-trips.
- Large pages: fewer round-trips, but higher memory, response payload, and per-call latency.
- Entries with many attributes or multi-valued attributes: even a small page can carry a large payload.

Test on representative data, measure latency and resource usage, and set a page size aligned with SLAs and server policies. For applications with list screens, it is usually best to **request only the fields displayed on the current page**.

## 9. Performance and safety in real environments

### 9.1. Do not rely on limits to fix an unselective filter

Compare two requests:

```text
A) base=dc=example,dc=org, scope=SUBTREE
   filter=(cn=*an*)               # may scan broadly

B) base=ou=Engineering,ou=People,dc=example,dc=org
   scope=SUBTREE
   filter=(&(objectClass=inetOrgPerson)(uid=an))
```

B is typically easier to optimize given an appropriate DIT structure and indexes. A can match many entries and create pressure even if `sizeLimit` is set very small.

Entry count limits primarily cap **returned data**, whereas the server may still have to read/evaluate many entries before gathering enough matches. Time limits protect duration to a degree, but do not replace good filter and index design.

### 9.2. Access permissions and security boundaries

The account used for searching sees only data allowed by server ACLs. Fewer results than expected may be caused by permissions, not necessarily `sizeLimit` or filters.

- Use **TLS** (LDAPS or StartTLS) and verify certificates.
- Use a bind account with **least privilege**.
- Never write passwords or full personnel records into logs.
- Escape filters via a builder/API; never concatenate condition strings with raw input.
- Limit concurrent requests and apply application-layer quotas if needed to protect the LDAP server.

### 9.3. Measuring the right metrics

When monitoring LDAP queries, it is useful to record:

| Metric | Purpose |
| --- | --- |
| Search base, scope, filter type | Identify data region/query pattern (mask sensitive data when logging) |
| Client size/time limit | Explain the application's requested thresholds |
| Number of entries received | Estimate observed output volume |
| LDAP result code | Distinguish success from partial results |
| Connect, bind, search, mapping times | Identify which layer introduces latency |
| Page count / final cookie | Track pagination progress |
| Timeout and retry rates | Detect inefficient queries or an overloaded server |

Do not just measure "received 50 results in 120 ms" and conclude the query succeeded. Verify the completion status, page count, filter, and the use case's completeness requirements.

## 10. Testing search limits

Several useful test cases on a controlled test dataset:

| Scenario | Setup | Expectation |
| --- | --- | --- |
| Results below size limit | 8 matching entries, limit 20 | Returns all 8, finishes successfully if no other errors occur |
| Results exceed size limit | 100 matching entries, limit 10 | Do not treat 10 entries as complete; verify result code/exception behavior |
| Server enforces its own limit | Client limit `0`, small server max | Must not assume `0` bypasses server quota |
| Query too slow | Broad search/unindexed filter, short time limit | Verify `timeLimitExceeded` handling path or corresponding timeout |
| Network read timeout | Simulate server withholding response bytes | Distinguish socket timeout from LDAP time limit |
| Missing read permission | Bind as an ACL-restricted account | Do not misinterpret missing data as a limit error |
| Multi-page pagination | More entries than page size | Iterate cookies until completion; no duplicates/omissions within environment limits |
| Data changes during pagination | Add/edit/delete while paging | Observe actual consistency behavior; do not assume an immutable snapshot |

**Testing note:** An embedded test LDAP server may not enforce the same size/time limits, timeouts, or Paged Results Control behavior as a production server. Unit tests check `SearchControls` setup; integration tests against a production-like server confirm real result codes, ACLs, default limits, and pagination behavior.

### 10.1. Checking limit settings in unit tests

If your code builds `SearchControls` via a dedicated method, you can assert its values directly:

```java
import javax.naming.directory.SearchControls;

public SearchControls peopleSearchControls() {
    SearchControls c = new SearchControls();
    c.setSearchScope(SearchControls.SUBTREE_SCOPE);
    c.setCountLimit(50L);
    c.setTimeLimit(3000);
    c.setReturningAttributes(new String[] {"uid", "cn"});
    return c;
}
```

Example JUnit assertions:

```java
SearchControls c = peopleSearchControls();
assertEquals(SearchControls.SUBTREE_SCOPE, c.getSearchScope());
assertEquals(50L, c.getCountLimit());
assertEquals(3000, c.getTimeLimit());
assertArrayEquals(new String[] {"uid", "cn"}, c.getReturningAttributes());
```

These assertions only confirm **the application configures client settings correctly**; they do not prove the production server will enforce the exact same behavior.

## 11. Applied scenarios

Suppose an organization stores 20,000 user entries under `ou=People,dc=example,dc=org`. A search screen lets users enter a department code and returns 50 people per page.

**Question 1.** If the client sets `sizeLimit = 50` and the query actually matches 800 employees, can you claim the 50 returned entries are all of them? Why?

**Question 2.** To limit an LDAP search to roughly 4 seconds, what value should be passed to `SearchControls.setTimeLimit(...)`?

**Question 3.** The client sets `sizeLimit = 0` and `timeLimit = 0`. Is the server required to process the query without limits?

**Question 4.** A group is just one entry yet contains 3,000 `member` values. Does `sizeLimit = 1` guarantee a small response?

**Question 5.** Why isn't simply increasing `timeLimit` from 5 to 60 seconds the best fix when a search is always slow due to `(cn=*an*)` across the entire directory?

**Question 6.** You paginate at 100 entries/page. The third page gets `timeLimitExceeded`. Can the first two pages be treated as a complete snapshot of the directory at that point in time?

**Question 7.** In Spring LDAP, `ContextSource.base` is set to `dc=example,dc=org`. To search people in `ou=People`, what search base should be passed to `LdapTemplate`?

### Suggested answers

1. **No.** Size limit caps the entry count of a single search, without proving the result set is complete. Appropriate pagination/mechanisms and completion status checks are required.
2. **4,000**, because `SearchControls.setTimeLimit` uses milliseconds.
3. **No.** `0` means no limit requested from the client side; the server or application can still impose quotas.
4. **No.** Size limit counts entries; a single entry can hold a huge number of attribute values.
5. Search base/filter/indexes may be suboptimal. Extending the time limit can increase load and latency without addressing the root cause.
6. **No.** The operation did not finish; pagination also does not inherently guarantee a consistent snapshot when data changes.
7. Pass `ou=People`, a DN **relative** to the configured base.

## 12. Key takeaways

**`sizeLimit` limits the entry count, `timeLimit` limits search processing time, and neither guarantees bypassing server quotas.** In RFC 4511, `timeLimit` is in **seconds**; in JNDI `SearchControls.setTimeLimit` and the corresponding Spring LDAP query API, the unit is normally **milliseconds**.

Start with a **sufficiently selective base/scope/filter**, fetch only needed attributes, set appropriate limits, inspect the **LDAP result code** when returning data, and use **pagination** when you truly need to browse many entries. Receiving partial results before an error does not mean a search completed.

### References

- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): `SearchRequest`, `sizeLimit`, `timeLimit`, search results, and result codes.
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696.html): pagination using controls and cookies.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html): syntax and escaping of search filters.
- [Java SE — SearchControls](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/SearchControls.html): JNDI `setCountLimit` and `setTimeLimit`.
- [Spring LDAP Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, `LdapQueryBuilder`, `ContextSource`, and LDAP queries.
