# Count Limit, Time Limit, and Size Limit in Spring LDAP Searches

A **Spring LDAP** application can match tens of thousands of entries when querying a large directory tree. Without sensible limits, a broad search can consume memory, bandwidth, and processing time; conversely, limits that are too small can mislead the application into thinking the directory contains only a handful of results.

In the **Advanced Search** chapter, three concepts you must master are **count limit**, **time limit**, and **size limit**. They are related, yet not synonymous. This lesson explains their measurement units, how to configure them in `LdapQueryBuilder` and JNDI `SearchControls`, limits enforced by the LDAP server, how to detect incomplete results, and strategies when you need to retrieve complete data.

## 1. How Do These Three Limits Differ?

Suppose an HR system holds 30,000 entries under `ou=people,dc=example,dc=org`. A user requests listing accounts matching the filter `(objectClass=inetOrgPerson)`.

| Limit | Who requests or enforces it? | What does it measure? | Common configuration |
| --- | --- | --- | --- |
| **Count limit** | Java application when building the query | Maximum number of **entries** desired from the search | `LdapQueryBuilder.countLimit(100)`; JNDI `SearchControls.setCountLimit(100)` |
| **Time limit** | Java application when building the query; server also has its own limit | Maximum duration allotted to the search operation | `LdapQueryBuilder.timeLimit(3000)`; JNDI `SearchControls.setTimeLimit(3000)` |
| **Size limit** | LDAP protocol term and server policy | Maximum number of **result entries** allowed to be returned | LDAP `SearchRequest.sizeLimit` field, or maximum cap imposed by server admins |

`countLimit` in Spring LDAP/JNDI is how the application requests a limit on result count. In LDAP, that request is normally mapped to `SearchRequest`'s `sizeLimit`; the server may enforce its own lower cap. Therefore, do not view `count limit` and `size limit` as two independent count filters always stacked on top of each other.

Both bound the **number of entries**, not attribute count, bytes downloaded, page count, or the true total of entries matching the filter. If a query returns 50 entries, that **does not prove** the server has only 50 matching entries.

### Two Layers of Limits

```text
Spring LDAP application
  └─ LdapQueryBuilder / SearchControls
       ├─ countLimit = 100 entries
       └─ timeLimit  = 3000 ms
            │
            ▼
       JNDI LDAP provider
            │  translates into LDAP parameters per provider mechanics
            ▼
       LDAP server
       ├─ receives client-requested limits
       ├─ applies server quota/policy (size/time) if configured
       └─ returns entries and the search result code
```

If the application requests up to 500 entries while the server only allows returning 200 entries per search, do not assume raising `countLimit(1000)` will yield 500 entries. Inspect server policy, narrow the query scope, and evaluate **paged results**.

## 2. Count Limit: Controlling Returned Entry Count

`countLimit(n)` lets the application set the maximum desired entries for **a single query**. In Spring LDAP:

- `.countLimit(100)`: requests at most 100 entries.
- `.countLimit(1)`: useful when business logic needs only the first result, though **insufficient to prove uniqueness** because other matches may exist.
- `.countLimit(0)`: imposes no client-side count limit; **does not remove server-side limits**.
- If `countLimit(...)` is omitted from the query builder, Spring LDAP uses `LdapTemplate`'s default value.

Requesting at most 100 entries **does not automatically select the first 100 entries in a stable order**. Standard LDAP searches do not guarantee result ordering; if a specific order is needed, use a supported sorting mechanism.

### Example With `LdapQueryBuilder`

Suppose `ContextSource` already has base DN `dc=example,dc=org`. Inside a service with an injected `LdapTemplate`:

```java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class PeopleSearchService {
    private final LdapTemplate ldapTemplate;

    public PeopleSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findSomeDisplayNames() {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("cn")
                .countLimit(100)
                .timeLimit(3_000)
                .where("objectClass").is("inetOrgPerson");

        AttributesMapper<String> mapper = attrs -> {
            Attribute cn = attrs.get("cn");
            return cn == null ? "(no cn)" : cn.get().toString();
        };

        return ldapTemplate.search(query, mapper);
    }
}
```

In this example:

1. `base("ou=people")` is a search DN **relative to the configured base**; do not append `dc=example,dc=org` again.
2. `SearchScope.SUBTREE` traverses entries in the subtree under `ou=people`.
3. `attributes("cn")` requests only the needed attribute; this reduces payload per entry, which is **different** from limiting entry count via `countLimit`.
4. `countLimit(100)` caps the results; `timeLimit(3_000)` requests 3,000 milliseconds.
5. `where("objectClass").is("inetOrgPerson")` builds a structured filter. When user input is involved, prefer the query builder or properly escaped filters instead of manual LDAP filter string concatenation.

If you receive exactly 100 items, you cannot conclude all entries were read: more matches may have been truncated. Even if you receive fewer than 100, remain mindful of server policies or ignored exceptions.

## 3. Time Limit: Limiting Search Duration

With `LdapQueryBuilder.timeLimit(int)` and `SearchControls.setTimeLimit(int)`, the Java value is interpreted in **milliseconds (ms)**.

| Java value | Expected meaning |
| --- | --- |
| `timeLimit(500)` | Roughly 0.5 seconds |
| `timeLimit(3_000)` | Roughly 3 seconds |
| `timeLimit(10_000)` | Roughly 10 seconds |
| `timeLimit(0)` | No client-requested search time limit |

**Distinguish the units:** `SearchRequest.timeLimit` in the LDAP protocol is defined in **seconds**, whereas Java's `SearchControls` uses **milliseconds**. The LDAP provider converts and applies the limit according to its capabilities, so do not assume configuring 500 ms is enforced down to the exact millisecond on the server. Server administrators can also set an independent time ceiling.

For example: the application requests 8 seconds, while server policy allows at most 2 seconds per search. A slow query can still be terminated under server rules.

When exceeded, JNDI may throw `javax.naming.TimeLimitExceededException`, which Spring LDAP translates to `org.springframework.ldap.TimeLimitExceededException`. At the LDAP protocol level, `timeLimitExceeded` has result code **3**.

### Time Limit Does Not Replace Network Timeouts

A search call also involves connection setup time, network latency, data transfer time, and application-side mapping. A search `timeLimit` is **not** a guarantee that every HTTP request in your application finishes within that exact millisecond budget.

Depending on your LDAP provider and deployment architecture, also configure:

- **Connect timeout:** limits how long the client waits to establish a TCP/LDAP connection to the server.
- **Read/socket timeout:** limits how long the client waits for socket data; this is separate from the search time limit.
- **API/gateway business timeout:** bounds overall response latency for end users.

Do not inflate `timeLimit` to mask an overly broad filter or missing indexes; narrow the base, search scope, and filter conditions first.

## 4. Size Limit: Server Policy and Error Codes

An LDAP `SearchRequest` includes a `sizeLimit` field specifying the maximum entries **requested by the client**. Per RFC 4511, `sizeLimit = 0` means the client requests no count restriction. However, **the LDAP server may still enforce its own quota**, often configured per directory, bind account, query type, or administrative role.

Hypothetical example:

```text
Application countLimit:  2,000
Server quota:              500 entries per search
Entries matching filter: 3,500

=> Impossible to retrieve all 3,500 entries in one unpaged search.
   The server may return at most 500 entries and then report limit exceeded.
```

When all results cannot be returned due to a size cap, the server can return LDAP result code **4**, named `sizeLimitExceeded`. In Java, JNDI defines `javax.naming.SizeLimitExceededException` and Spring LDAP defines `org.springframework.ldap.SizeLimitExceededException`.

Note that code **4** differs from code **3** (`timeLimitExceeded`). Never merge both errors into a generic "no data found" message.

Server limits also affect queries with `countLimit(0)`. Setting `0` does not make a query "unlimited" in practice, and can cause the application to pull unexpectedly large payloads.

## 5. Direct Control via JNDI `SearchControls`

When you need to configure via the JNDI API, Spring LDAP provides `LdapTemplate.search(..., SearchControls, AttributesMapper)` overloads:

```java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class SearchControlsExample {
    private final LdapTemplate ldapTemplate;

    public SearchControlsExample(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> searchNames() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(50L);
        controls.setTimeLimit(2_000); // 2000 ms = 2 s
        controls.setReturningAttributes(new String[] {"cn"});

        AttributesMapper<String> mapper = attrs -> {
            Attribute cn = attrs.get("cn");
            return cn == null ? "(no cn)" : cn.get().toString();
        };

        return ldapTemplate.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                controls,
                mapper);
    }
}
```

In `SearchControls`, `setCountLimit(long)` takes a `long`; `setTimeLimit(int)` takes an `int`. Both accept `0` to indicate "no limit set" at the client layer. This example uses a static filter; if a filter includes user input, construct the expression with an escaping builder or parameterized mechanism.

Both `LdapQueryBuilder` and `SearchControls` serve the same configuration purpose. Choose whichever matches your service's existing API style; there is no need to create two separate searches just to apply the same limits.

## 6. Default Configuration on `LdapTemplate`

If many searches in an application share the same limits, you can configure defaults when creating the bean:

```java
LdapTemplate ldapTemplate = new LdapTemplate(contextSource);
ldapTemplate.setDefaultCountLimit(200);
ldapTemplate.setDefaultTimeLimit(5_000); // milliseconds
```

Here `contextSource` is an already-configured bean; the snippet shows the setup inside application configuration. Both defaults are `0` if unset. When an individual query specifies `.countLimit(...)` or `.timeLimit(...)`, the query's value takes precedence for that search.

With Spring XML configuration, `ldap-template` also supports `count-limit` and `time-limit` attributes. However, setting defaults only restricts requests going through that template; it **does not alter server-side quotas**.

**Configuration practice:** pick defaults matching typical system needs while setting explicit limits on screens with distinct profiles (such as small autocomplete boxes vs. large reports). Avoid mutating shared properties on a multi-threaded bean during individual request execution.

## 7. Truncated Results and Ignored Exceptions

One detail that easily causes business bugs: `LdapTemplate` has `setIgnoreSizeLimitExceededException(boolean)`, which **defaults to `true`** per Spring LDAP Javadoc. This is convenient when an application intentionally sets a count limit and only wants a small sample. Yet if you are building a report requiring **all matching entries**, ignoring the exception can yield an incomplete list silently.

For workflows where completeness is mandatory, consider a dedicated `LdapTemplate` configured with an explicit policy:

```java
// Configure when initializing a bean/template meant for complete-result workflows.
ldapTemplate.setIgnoreSizeLimitExceededException(false);
```

And handle both limit scenarios explicitly:

```java
import org.springframework.ldap.SizeLimitExceededException;
import org.springframework.ldap.TimeLimitExceededException;

// query and mapper are created as in the example above.
try {
    List<String> names = ldapTemplate.search(query, mapper);
    // Interpret as complete only when all limit/pagination conditions
    // and server behavior have been properly evaluated.
    useNames(names);
} catch (SizeLimitExceededException ex) {
    // Incomplete data: do not export report as a full result.
    reportIncompleteSearch("Entry count limit exceeded", ex);
} catch (TimeLimitExceededException ex) {
    reportIncompleteSearch("Search time limit exceeded", ex);
}
```

Here `useNames` and `reportIncompleteSearch` are **business pseudocode** to be implemented in your application. To make the snippet standalone, replace them with returning results or throwing an appropriate exception.

Important points to note:

- When `setIgnoreSizeLimitExceededException(true)` is active, "no exception thrown" cannot prove all results were fetched. Adding a `catch` block has no effect if the template already suppressed the exception.
- When `setIgnoreSizeLimitExceededException(false)` is active, the exception signals incomplete results; depending on the overload, entries mapped before the exception are not necessarily returned to the caller.
- `org.springframework.ldap.PartialResultException` generally relates to **referrals** (LDAP redirection), not `SizeLimitExceededException`. `setIgnorePartialResultException` is a separate flag and does not resolve size-limit truncation.
- A list whose length **equals the exact count limit** can still be either complete or truncated; length alone cannot distinguish the two cases.

### When Can Data Be Considered Complete?

| Signal | What can you conclude? |
| --- | --- |
| Received exactly 100 entries with `countLimit(100)` | Reached the requested limit; **unknown** whether more entries exist. |
| Received 80 entries with `countLimit(100)` | Likely 80 matching entries, though server limits and ignored errors must still be checked. |
| Received `SizeLimitExceededException` | Query hit a size limit; never treat results as complete. |
| Received `TimeLimitExceededException` | Search did not finish within the time limit; never treat results as complete. |
| Paged search returns final empty cookie per protocol | Likely read all pages **of that query**, though concurrent mutations and directory consistency still apply. |

## 8. What to Do When You Need More Entries Than the Limit?

Do not simply keep raising `countLimit` and `timeLimit`. The right approach depends on the business requirement:

1. **Narrow the search base**: instead of scanning all of `dc=example,dc=org`, query under `ou=people` or a specific organizational unit.
2. **Choose the right search scope**: `OBJECT`, `ONELEVEL`, or `SUBTREE` as needed; broader scopes increase candidate entries.
3. **Sharpen the filter**: query by `uid`, `employeeNumber`, or properly indexed attributes rather than overly generic filters.
4. **Request only required attributes**: e.g., `uid` and `cn`, avoiding large binary attributes when only rendering a list.
5. **Use LDAP paged results** when many entries must be read, the server supports it, and permissions allow. In Spring LDAP, `PagedResultsDirContextProcessor` supports Simple Paged Results; iterate cookies until completion and handle per-page errors.
6. **Design clear responses**: for suggestion dropdowns, 20–50 records may suffice; for audit reports or user syncs, surface whether the result set is complete.

**Pagination is not `countLimit`.** Setting `countLimit(100)` only asks for at most 100 entries from one search; it creates no cookie to fetch page 2. LDAP Simple Paged Results is a separate control (RFC 2696) requiring server support. Never infer page numbers or total counts solely from the returned list's length.

## 9. Lab Exercise for Testing Limits

Prepare a test LDAP server with at least 12 `inetOrgPerson` entries under `ou=people,dc=example,dc=org`. Configure `ContextSource` with base `dc=example,dc=org` and a read-permitted account. Ensure the environment's LDAP connection uses TLS where appropriate.

| Test case | Configuration | What to observe |
| --- | --- | --- |
| A | `countLimit(5)`, `timeLimit(5_000)` | Returned list does not exceed 5 entries; never treat it as all 12 entries. |
| B | `countLimit(0)`, `timeLimit(5_000)` | If allowed by the server, all 12 entries may return; server quotas still apply. |
| C | `countLimit(5)`, `timeLimit(1)` | May time out or complete very fast depending on provider/server; do not treat this as a deterministic test. |
| D | Set server size limit lower than matching entries | Observe `sizeLimitExceeded` and compare behavior with ignore-size-limit toggled on/off. |
| E | Use paged results with page size 4 | Loop cookies across pages until exhausted, then compare collected entries with seeded test data. |

If you cannot adjust server policies, treat D as a scenario requiring a dedicated test environment. For reliable time-limit testing, use a dataset or infrastructure capable of controlled latency; do not expect `timeLimit(1)` to fail consistently.

### Self-Assessment Questions

1. How does `countLimit(100)` differ from `attributes("uid", "cn")`?
2. Why does `countLimit(0)` not guarantee retrieving unlimited entries?
3. Why does `timeLimit(2_000)` not mean the HTTP request ends in exactly 2 seconds?
4. What do LDAP result codes **3** and **4** indicate respectively?
5. Why can `setIgnoreSizeLimitExceededException(true)` be dangerous for audit reports?
6. Is a 100-entry result from `countLimit(100)` enough basis to report "total users: 100"?
7. When should you choose LDAP paged results over increasing count limit?

## 10. Key Takeaways

- **Count limit** sets the maximum entries the application wants to receive; in Spring LDAP use `LdapQueryBuilder.countLimit(...)` or `SearchControls.setCountLimit(...)`.
- **Time limit** bounds search duration; Java/Spring LDAP uses **milliseconds**, while the LDAP protocol uses **seconds**. It does not fully replace connect/read timeouts.
- **Size limit** is the entry-count cap at the LDAP search and directory policy level; the server may enforce its own ceiling even if the client passes `0`.
- Limited or timed-out results **never prove** complete data retrieval. Be especially aware that `LdapTemplate` ignores `SizeLimitExceededException` by default.
- For large datasets, tighten base/filter/scope, project attributes, and use protocol-compliant **paged results** when full reads are required.

## References

- [Spring LDAP Reference — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP Javadoc — LdapQueryBuilder](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/query/LdapQueryBuilder.html)
- [Spring LDAP Javadoc — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP Reference — LdapTemplate Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Oracle Java JNDI — Result Count](https://docs.oracle.com/javase/tutorial/jndi/ops/countlimit.html)
- [Oracle Java JNDI — Time Limit](https://docs.oracle.com/javase/tutorial/jndi/ops/timelimit.html)
- [RFC 4511 — LDAP SearchRequest sizeLimit/timeLimit](https://www.rfc-editor.org/rfc/rfc4511#section-4.5.1)
- [RFC 2696 — LDAP Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696)
