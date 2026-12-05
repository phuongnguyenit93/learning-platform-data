# SearchControls and Key Parameters in Spring LDAP

A valid LDAP filter alone is not enough for a good query. Two requests using the same `(objectClass=inetOrgPerson)` filter can differ greatly in data volume, execution time, and safety: the first looks up a single entry at a specific DN; the second traverses the entire user tree, loads every attribute, and returns tens of thousands of results. In Java, **`javax.naming.directory.SearchControls`** is the core JNDI tool for setting the search scope, result count limit, time limit, and the set of attributes to retrieve.

This lesson belongs to the **Advanced Search** chapter in the **Spring LDAP** track. You will practice configuring `SearchControls`, understand how each parameter affects the protocol and resources, use it with JNDI or `LdapTemplate`, and recognize the LDAP server's own limits. This knowledge connects directly to how you configure `ContextSource`, search by DN/filter, map entries, configure pooling and TLS, and handle errors when accessing a directory service.

## 1. Where Does SearchControls Fit in an LDAP Query?

An LDAP search request typically consists of:

1. **Search base**: The root DN where the search starts, for example `ou=people,dc=example,dc=org`.
2. **Search scope**: Whether to examine only the base, its immediate children, or the entire subtree.
3. **Filter**: The expression that determines which entries match, for example `(&(objectClass=inetOrgPerson)(uid=linh))`.
4. **Attribute projection**: The names of the attributes to retrieve, such as `uid`, `cn`, and `mail`.
5. **Limits**: Limits on the number of entries and processing time.
6. **Link/result handling options**: For example, whether to return Java objects or dereference JNDI links, depending on the provider.

With JNDI, **base** and **filter** are typically passed directly into `DirContext.search(...)`; `SearchControls` encapsulates the remaining options:

~~~java
NamingEnumeration<SearchResult> results =
        ctx.search("ou=people", "(uid=linh)", controls);
~~~

In Spring LDAP, `LdapTemplate` can accept `SearchControls` directly via search overloads or accept an `LdapQuery` built using `LdapQueryBuilder`. Both approaches map to the search capabilities supported by the LDAP server.

~~~mermaid
flowchart TD
    A["Java Application"] --> B["Search base + LDAP filter"]
    A --> C["SearchControls"]
    C --> D["Scope"]
    C --> E["Time / count limit"]
    C --> F["Returning attributes"]
    C --> G["JNDI options"]
    B --> H["JNDI DirContext.search()"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I["LDAP server: schema + ACL + server limits"]
    I --> J["NamingEnumeration<SearchResult>"]
    J --> K["Read and map to DTO"]
    K --> L["Close enumeration and context"]
~~~

**SearchControls is not an LDAP filter**, nor does it hold authentication credentials. Connection identity, endpoints, TLS, and bind credentials typically come from `ContextSource`/the JNDI context. SearchControls only describes how a single search operation should be executed.

## 2. Properties of SearchControls

Key setters/getters in standard JNDI:

| Setter | Value/Type | Purpose |
|---|---|---|
| `setSearchScope(int)` | `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, or `SUBTREE_SCOPE` | Determines which part of the DIT is traversed |
| `setCountLimit(long)` | Non-negative integer; `0` means no limit set by the control | Limits the number of entries returned |
| `setTimeLimit(int)` | Non-negative integer, **milliseconds**; `0` means no limit set by the control | Limits the requested search duration |
| `setReturningAttributes(String[])` | List of attribute names, `null`, or empty array | Selects the set of returned attributes |
| `setReturningObjFlag(boolean)` | `true`/`false` | Determines whether to request returning the Java object bound to the JNDI result |
| `setDerefLinkFlag(boolean)` | `true`/`false` | Controls handling of **JNDI links** according to what the provider supports |

An explicit configuration example for searching users in a branch:

~~~java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();

controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(100);
controls.setTimeLimit(5_000);
controls.setReturningAttributes(new String[] {
        "uid", "cn", "mail"
});
controls.setReturningObjFlag(false);
controls.setDerefLinkFlag(false);
~~~

This is a **mutable** Java object: setters modify the state of that specific instance. For multi-request applications, create a SearchControls configuration per call or use an instance scoped strictly to the request; do not let multiple threads mutate a shared instance concurrently.

### Default Values Worth Remembering

When using the no-argument constructor `new SearchControls()`, the default values in the JNDI API are:

| Property | Default | Consequence |
|---|---|---|
| Search scope | `ONELEVEL_SCOPE` | Only immediate child entries of the search base |
| Count limit | `0` | No entry count limit set via SearchControls |
| Time limit | `0` | No time limit set via SearchControls |
| Returning attributes | `null` | Requests normal attributes per provider/server semantics |
| Returning object flag | `false` | Does not request returning the bound Java object |
| Dereference link flag | `false` | Does not request dereferencing JNDI links |

**Setting no limit in SearchControls does not mean "never limited."** The LDAP server may enforce its own limits by account, configuration, or query type; proxies and networks also have their own timeouts. When debugging a confusing query, configure these explicitly rather than relying on defaults.

## 3. Search Scope: OBJECT, ONELEVEL, SUBTREE

Suppose the LDAP tree contains the following data:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=linh
│   ├── uid=an
│   └── ou=contractors
│       ├── uid=binh
│       └── uid=mai
└── ou=groups
    └── cn=developers
~~~

Choose the search base `ou=people,dc=example,dc=org`.

### 3.1. OBJECT_SCOPE: examine only the base

~~~java
controls.setSearchScope(SearchControls.OBJECT_SCOPE);
~~~

The scope includes **only the `ou=people` entry itself**, excluding users `uid=linh` or `uid=binh`. This scope is useful for reading an entry whose DN is already known, such as checking a department's `ou` attribute.

If the filter is `(objectClass=inetOrgPerson)` and the base is an organizational unit, the result may be empty because the base itself is not a person entry.

### 3.2. ONELEVEL_SCOPE: immediate children

~~~java
controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
~~~

The scope examines `uid=linh`, `uid=an`, and `ou=contractors`. It **does not descend into** `uid=binh` or `uid=mai` because those entries are grandchildren of the base.

This is the default of `new SearchControls()`. Therefore, a query "missing users in sub-folders" may stem from an unset scope rather than lost data on the LDAP server.

### 3.3. SUBTREE_SCOPE: the base and all levels beneath it

~~~java
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
~~~

The scope examines the base and all entries beneath it, including users in `ou=contractors`. This scope is appropriate when business logic needs to find all users across every unit under the selected branch.

| Scope | Base `ou=people` | Immediate children | Grandchildren/multi-level | Use case |
|---|---|---|---|---|
| `OBJECT_SCOPE` | Yes | No | No | Read/verify an entry at a specific DN |
| `ONELEVEL_SCOPE` | No | Yes | No | List accounts directly under an OU |
| `SUBTREE_SCOPE` | Yes | Yes | Yes | Search across child OUs |

**Pick a narrow base first, then choose the appropriate scope.** A `SUBTREE_SCOPE` across the entire `dc=example,dc=org` domain typically costs much more data than the same filter under `ou=people`. Using subtree does not automatically make a query slow, but the result set can be larger and depends on indexes, filters, schema, and ACLs.

## 4. Count Limit: Limiting the Number of Entries

Configuration:

~~~java
controls.setCountLimit(50L);
~~~

`setCountLimit(long)` sets the maximum **number of entries** requested to be returned in a single search operation. A value of `0` means no limit is imposed by SearchControls, not "return 0 results."

Examples:

- Branch has 20 matching entries, limit set to `50`: you can expect to receive all 20 entries, provided no other limits apply.
- Branch has 2,000 matching entries, limit set to `50`: results are capped; **you must not conclude there are only 50 entries**.
- Set to `0`: no client-side limit is requested through this property, but the server may still cap at 100, 1,000, or another threshold depending on configuration.

**Count limit is not pagination.** It carries no offset, page number, or cookie. If a search requires multiple batches of results, design paging with a server-supported mechanism such as LDAP Simple Paged Results (RFC 2696), rather than increasing the count limit or assuming a subsequent call fetches the remainder.

### Results Can Be Incomplete

When a client- or server-imposed count limit is exceeded, the provider may throw an error such as `SizeLimitExceededException` or return LDAP result code `sizeLimitExceeded` (4), depending on context. Data read before the exception is thrown may only be **partial results**.

Do not write business logic like:

~~~java
if (results.size() == 50) {
    // Wrong: concluding that LDAP contains exactly 50 accounts.
}
~~~

On the other hand, receiving fewer than 50 entries is also insufficient to prove all data was seen: you must still account for read permissions, filters, timeouts, and server limits. Design APIs to return a completeness status alongside results whenever missing entries have business impact.

### Count Limit Does Not Replace Application-Level Limits

If a web endpoint exposes a general search API, you still need to restrict the number of items returned to the client, request rate, payload size, and attribute set. Configuring count limit reduces LDAP search cost, but it does not automatically control total memory, JSON serialization, or outbound application traffic.

## 5. Time Limit: Limiting Processing Time

Configuration:

~~~java
controls.setTimeLimit(3_000); // 3,000 milliseconds per the JNDI API.
~~~

The parameter of `setTimeLimit(int)` is interpreted in **milliseconds**, not seconds. A value of `0` means no time limit is set via SearchControls. Distinguish this from the **LDAP protocol timeLimit**, which is expressed in seconds when sent on the wire; how the limit is converted and enforced depends on the LDAP provider and server.

| Mechanism | Example | Scope of impact |
|---|---|---|
| `SearchControls.setTimeLimit(3000)` | 3 seconds at the JNDI API level | Time limit for the search request; provider/server decides how to enforce it |
| JNDI connect timeout | `com.sun.jndi.ldap.connect.timeout` | Waiting to establish a connection in the JDK LDAP provider |
| JNDI read timeout | `com.sun.jndi.ldap.read.timeout` | Waiting for a network response in the JDK LDAP provider |
| Server search time limit | Server policy per user/search | Server rejects or terminates queries exceeding the quota |
| HTTP/business-layer timeout | e.g., 5-second request deadline | The entire business flow, not just a single LDAP operation |

**Search time limit is not an absolute deadline for the whole HTTP request.** Connection creation, bind, retries, reading responses, mapping results, and executing multiple queries all contribute to total latency. Setting a SearchControls time limit does not replace read/connect timeouts.

When the time limit is exceeded, you may encounter `TimeLimitExceededException` (JNDI) or the LDAP result `timeLimitExceeded` (3). Some entries may already have been returned before the exception occurs; business logic must decide whether partial data is acceptable.

### Do Not Set Timeouts Arbitrarily From a Single Small Test

A limit that is too low causes flaky results on slow networks; a limit that is too high can hold resources for too long when the LDAP server is unresponsive. Measure typical queries, use proper filters and indexes, and account for server quotas. For sensitive data or pre-steps before bulk deletion, **a timed-out result is never sufficient to prove the branch was completely traversed**.

## 6. Returning Attributes: Fetch Only What You Need

Without restriction, a search can pull back many unnecessary attributes. For example, an employee list screen only displays ID, name, and email:

~~~java
controls.setReturningAttributes(new String[] {
        "uid", "cn", "mail"
});
~~~

This reduces payload size and avoids fetching extra data the application does not need, though it does not replace server ACLs. Distinguish these three cases:

| Setting | Typical meaning |
|---|---|
| `setReturningAttributes(null)` | No explicit list specified; requests the provider/server default attributes, usually user attributes |
| `setReturningAttributes(new String[0])` | Requests **no attributes**, retrieving only entry metadata as supported by the API |
| `setReturningAttributes(new String[] {"uid", "cn"})` | Requests only the two named attributes |

Some **operational attributes** (such as `modifyTimestamp` or `entryUUID` when supported) are not necessarily included in a normal "fetch all" result; they must be requested explicitly by name and require read permission. Special syntax like `*` for user attributes or `+` for operational attributes depends on the LDAP protocol standard and server/provider support.

### Do Not Confuse Projection With Filter

A filter can still reference an attribute that is not included in `returningAttributes`. For example:

~~~text
Filter:             (&(objectClass=inetOrgPerson)(uid=linh))
Returning attrs:    cn, mail
~~~

The server filters by `uid`, yet the returned entry does not necessarily contain `uid` because the client did not request it. If the Java mapper calls `attrs.get("uid").get()`, it can hit a `NullPointerException`. Keep the list of returning attributes aligned with what the callback actually reads.

### Special Case: Checking Only Whether an Entry Exists

An existence-check query can use an appropriate scope, a narrow filter, and request no attributes:

~~~java
SearchControls existsControls = new SearchControls();
existsControls.setSearchScope(SearchControls.OBJECT_SCOPE);
existsControls.setReturningAttributes(new String[0]);
existsControls.setCountLimit(1);
~~~

This example only describes **query configuration**; whether a result is returned still depends on the search base, filter, and read permissions. Do not treat "not found in search" as proof that an entry does not physically exist if the caller lacks read access.

## 7. Returning Object Flag: When Should Java Objects Be Returned?

Default:

~~~java
controls.setReturningObjFlag(false);
~~~

`returningObjFlag` relates to the mechanism for returning **a Java object bound to the JNDI result**, if the provider/namespace has a way to represent such objects. In standard LDAP directories, Spring LDAP applications mostly need only the entry's `Attributes` and DN, so keeping this `false` is the simple and appropriate choice.

Setting it to `true` does not make the server return your application's Java DTOs, nor does it automatically map LDAP entries to ODM entities. JNDI object binding/deserialization mechanisms may introduce security risks depending on the environment if configured unsafely.

With Spring LDAP, if you need Java DTOs, use:

- `AttributesMapper<T>` to map the returned attributes.
- `ContextMapper<T>` when you also need the entry's DN/context information.
- Spring LDAP ODM when the data model and library version fit.

**Mapping is the application's responsibility**, separate from JNDI's `returningObjFlag`.

## 8. Dereference Link Flag and LDAP Aliases Are Not Identical

The flag:

~~~java
controls.setDerefLinkFlag(false);
~~~

`derefLinkFlag` belongs to the **JNDI links** contract, such as `LinkRef`-style named links supported by a naming provider. Do not assume that flipping this flag to `true` controls all aspects of how an LDAP server handles **alias entries** at the protocol level.

LDAPv3 includes a **derefAliases** field in `SearchRequest` with options such as:

- Never dereference aliases.
- Dereference aliases when finding the base.
- Dereference aliases during the search.
- Dereference in both cases.

Configuring these alias options in a JNDI LDAP provider may rely on provider environment properties (for example, `java.naming.ldap.derefAliases` in the JDK provider) or provider-specific mechanisms, not just the SearchControls link flag. With Spring LDAP, verify your provider configuration and how the framework forwards the request.

**When should you care?** Directories with aliases, referrals, or name links can return unexpected results, trigger reference loops, or cross intended boundaries if the provider follows links. Avoid enabling dereferencing casually in queries that must remain strictly bounded to a data branch.

## 9. Complete JNDI Example: Controlled Search and Resource Cleanup

Suppose `ContextSource` already sets the base DN `dc=example,dc=org`. Requirement: search within `ou=people` including child OUs, fetch only `uid`, `cn`, `mail`, return at most 100 results, and limit search time to 4 seconds.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.logging.Level;
import java.util.logging.Logger;

import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public final class ControlledSearchRepository {
    private static final Logger LOGGER =
            Logger.getLogger(ControlledSearchRepository.class.getName());

    public record Person(String uid, String name, String mail) {}

    private final ContextSource contextSource;

    public ControlledSearchRepository(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public List<Person> findByUid(String uid) throws NamingException {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(100L);
        controls.setTimeLimit(4_000);
        controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});
        controls.setReturningObjFlag(false);

        DirContext ctx = null;
        NamingEnumeration<SearchResult> results = null;

        try {
            ctx = contextSource.getReadOnlyContext();

            // filterArgs lets JNDI escape the uid value in the filter expression.
            results = ctx.search(
                    "ou=people",
                    "(&(objectClass=inetOrgPerson)(uid={0}))",
                    new Object[] {uid},
                    controls
            );

            List<Person> people = new ArrayList<>();
            while (results.hasMore()) {
                SearchResult entry = results.next();
                Attributes attrs = entry.getAttributes();

                people.add(new Person(
                        firstString(attrs.get("uid")),
                        firstString(attrs.get("cn")),
                        firstString(attrs.get("mail"))
                ));
            }
            return people;
        } finally {
            if (results != null) {
                try {
                    results.close();
                } catch (NamingException e) {
                    LOGGER.log(Level.WARNING,
                            "Cannot close LDAP search results", e);
                }
            }
            LdapUtils.closeContext(ctx);
        }
    }

    private static String firstString(Attribute attribute)
            throws NamingException {
        return attribute == null
                ? null
                : (String) attribute.get();
    }
}
~~~

How SearchControls relates to the code:

- **Search base** `ou=people` is a relative DN under `ContextSource`'s base in this example.
- **Filter** selects `inetOrgPerson` with the desired UID. The `filterArgs` array handles special characters in values; never concatenate user input directly into an LDAP filter string.
- **Subtree scope** allows searching across OUs beneath `ou=people`.
- **Count/time limits** bound query cost; if the provider/server terminates due to a limit, upper layers must handle incomplete results instead of treating the list as complete.
- **Projection** fetches only the three attributes needed by the mapper.
- **Enumeration** is closed before the context, even if `hasMore()`, `next()`, or mapping throws an exception.
- **Context** is closed/returned to the pool by the code that acquired it from `ContextSource`. When using `LdapTemplate`, the framework handles this lifecycle.

> In standard JNDI, `DirContext` and `NamingEnumeration` have `close()` methods, yet they cannot always be used directly in `try-with-resources` because these interfaces do not extend `AutoCloseable`. Use `try/finally` when managing them directly.

### Why Not Return `NamingEnumeration` to a Controller?

JNDI results can be fetched **lazily during iteration**, so the enumeration may still depend on an open connection or server state. If you return the enumeration from a method and close the context in `finally`, controller code may fail to read further. If you do not close the context, you risk resource leaks.

The right approach is to iterate and map into a DTO list while the context is still open, then return standalone data.

## 10. Spring LDAP: Configuring Searches via LdapQueryBuilder

When low-level JNDI is not required, **`LdapTemplate`** usually leads to shorter code and safer resource lifecycle management. Spring LDAP provides a query builder API using the same concepts as SearchControls:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PersonSearchService {
    private final LdapTemplate ldapTemplate;

    public PersonSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNames(String uid) {
        LdapQuery ldapQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .countLimit(100)
                .timeLimit(4_000)
                .attributes("uid", "cn")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                ldapQuery,
                (AttributesMapper<String>) attrs -> {
                    if (attrs.get("cn") == null) {
                        return null;
                    }
                    return (String) attrs.get("cn").get();
                }
        );
    }
}
~~~

Here, `searchScope`, `countLimit`, `timeLimit`, and `attributes` map directly to SearchControls options. `LdapQueryBuilder` constructs the filter from the specified conditions and escapes values via its API; `LdapTemplate.search(...)` acquires the context, runs the query, and returns the mapped results.

In some Spring LDAP versions or overloads, you can pass `SearchControls` directly to `LdapTemplate.search(...)`:

~~~java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(100);
controls.setReturningAttributes(new String[] {"uid", "cn"});

List<String> names = ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        (AttributesMapper<String>) attrs -> (String) attrs.get("cn").get()
);
~~~

Choosing between `LdapQueryBuilder` and `SearchControls` depends on your Spring LDAP version and desired API style. Check the method signatures of the library version you are running. The JNDI model remains the foundation for understanding filter, scope, count/time limits, and attribute projection.

### Notes on Mapping Results

If a mapper needs the DN, `AttributesMapper` only receives the selected attributes and does not always include the entry's DN. In Spring LDAP, `ContextMapper` (or a context-aware mapper API) provides access to the entry and its name. You cannot assume the DN will appear as a `dn` attribute in `returningAttributes`; the DN is the entry's name, not a regular schema attribute.

Some attributes are multi-valued: a mapper should not always coerce them to a single string. For `member` or `objectClass`, iterate through values via `Attribute.getAll()` when the application truly needs all values.

## 11. Distinguishing SearchControls From Connection Config and Server Limits

Some search issues can only be solved with other configurations:

| Problem | Relevant parameter/mechanism | Do not confuse with |
|---|---|---|
| Want to search only one OU | Search base and scope | LDAP server URL |
| Want to reduce entries returned | Count limit and narrow filter | Full pagination |
| Want to stop long-running searches | Time limit, server policy | Provider connect/read timeout |
| Want to reduce data per entry | Returning attributes | ACLs and security rules |
| Want multi-page results | LDAP Simple Paged Results/appropriate control | `setCountLimit` |
| Want ordered results | Server-side sort control if supported, or in-app sorting | `setSearchScope` |
| Want secure connections | LDAPS/StartTLS, certificate validation | SearchControls |
| Want connection reuse | Provider/Spring LDAP pooling | SearchControls |
| Want referral control | JNDI/server/LDAP controls config | Scope defaults |
| Want to target the exact DN | DN builder and proper base DN | Search filter |

### Server Limits Can Be Stricter Than Client Limits

For instance, the client sets a count limit of 2,000 and a time limit of 10 seconds, while the LDAP server enforces a maximum of 500 entries and 5 seconds per search. The query remains subject to server-side limits. Align policies with directory administrators and handle errors explicitly.

Additionally, performance can be affected by:

- Whether filtered attributes are indexed.
- Filters with leading wildcards such as `(cn=*linh*)`, which are often more expensive than equality filters without matching index configuration.
- A search base covering too many unrelated entries.
- Complexity of combined `AND`, `OR`, `NOT` filters.
- Read permissions of the bind account and the number of attributes requested.
- Network latency, pool settings, alias/referral policies, and server concurrency capacity.

Tuning SearchControls should go hand in hand with measuring search latency, result volume, error rates, and server load, rather than simply bumping timeouts after every error.

## 12. Partial Results and Exceptions During Iteration

An easily overlooked detail: **`DirContext.search(...)` can return a `NamingEnumeration` before all data has been read**. Errors from time/size limits, connectivity, referrals, or read permissions can occur inside `hasMore()` and `next()`.

Dangerous example:

~~~java
NamingEnumeration<SearchResult> results =
        ctx.search(base, filter, controls);

while (results.hasMore()) {
    process(results.next());
}

// If hasMore() throws, closing may be skipped.
// If process() writes each entry to a DB, partial data may already be persisted.
~~~

Therefore, you need to:

1. Close the enumeration and context in `finally` or let Spring LDAP manage them via template.
2. Decide whether business logic accepts **partial results** or must treat the entire query as failed.
3. If syncing or preparing bulk deletions, apply changes only after verifying the dataset is complete and within expected limits.
4. Distinguish `NameNotFoundException`/`noSuchObject`, `SizeLimitExceededException`, `TimeLimitExceededException`, permission errors, and network errors.
5. Log the query type, base/scope, and appropriate operational metrics, while avoiding logging passwords or sensitive attributes.

For autocomplete or suggestion lists, a bounded subset may be acceptable if the UI clearly states "showing up to N results." However, for full-account reconciliation, **never silently treat a list truncated at N as complete data**.

## 13. Practical Queries: Balancing Accuracy, Performance, and Safety

Suppose an employee management system supports three tasks:

| Task | Base | Scope | Count limit | Returning attributes |
|---|---|---|---|---|
| Check an entry by DN | Specific user DN | `OBJECT_SCOPE` | `1` | Only attributes needing verification |
| List employees directly in an OU | `ou=sales,ou=people` | `ONELEVEL_SCOPE` | Per screen limit | `uid`, `cn`, `mail` |
| Search employees company-wide | `ou=people` | `SUBTREE_SCOPE` | Bounded or paged | Only fields displayed in results |

### A. Existence Check at a Specific DN

When the DN is already known, `OBJECT_SCOPE` avoids scanning child entries. When you only need to know whether an entry matches the filter, the request can use an empty returning attributes array.

### B. Listing a Direct OU

Set `ONELEVEL_SCOPE` so you do not accidentally include accounts from child OUs. If the list can grow large, combine paging and output limits; a single count limit does not provide multiple pages.

### C. Searching the Entire Employee Branch

Use `SUBTREE_SCOPE` while restricting the base to `ou=people`, rather than searching the entire naming context unnecessarily. Use a schema-valid filter based on indexed attributes when available, and fetch only fields required for display.

**When input comes from users**, use Spring LDAP's builder or JNDI's `filterArgs` parameters. Characters `*`, `(`, `)`, backslash, and NUL carry special meaning in LDAP filters under RFC 4515. Never concatenate filter strings manually, to avoid wrong results or LDAP filter injection.

## 14. Common SearchControls Configuration Mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Entries in child OUs not found | Using default `ONELEVEL_SCOPE` | Choose `SUBTREE_SCOPE` when actually needed |
| Too many entries returned | Broad base, weak filter, count limit = 0 | Narrow base/filter; set an appropriate limit |
| Mapper reads `mail` as null | Attribute not requested or hidden by ACL | Check `returningAttributes` and handle missing attributes |
| Exactly 100 results returned when more exist | `setCountLimit(100)` or server limit | Check limits and use appropriate paging |
| Search stops after 3 seconds | `setTimeLimit(3000)` or other limit/timeout | Separate search time, connect/read, and server limits |
| Search remains slow despite time limit | Waiting on connections, networking, or multiple calls | Inspect the full pipeline and provider timeouts |
| Results not in expected order | SearchControls does not specify sorting | Use server-side sort or sort in the application |
| `setDerefLinkFlag(true)` leaves aliases unchanged | Confusing JNDI link with LDAP alias | Check the provider's alias dereferencing configuration |
| Partial results followed by an exception | Server/client limit or error during iteration | Clean up, classify the error, and do not treat partial data as complete |
| Reusing one SearchControls across threads causes erratic changes | Mutable instance modified concurrently | Create a dedicated SearchControls per request |

## 15. Self-Check Exercises

**Scenario:** The directory has the following structure:

~~~text
ou=people,dc=example,dc=org
├── uid=mai
├── uid=an
└── ou=contractors
    ├── uid=binh
    └── uid=linh
~~~

An admin page needs to find up to 20 accounts, including accounts in `ou=contractors`, displaying only ID and name. The service account has appropriate read permissions. Limit search processing time to 2,500 ms.

**Exercise 1.** Choose the search base, scope, count limit, time limit, and returning attributes list.

**Suggested answer:**

~~~java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(20L);
controls.setTimeLimit(2_500);
controls.setReturningAttributes(new String[] {"uid", "cn"});
~~~

The search base is `ou=people` (relative to a `ContextSource` with base `dc=example,dc=org`). An appropriate filter could be `(objectClass=inetOrgPerson)` or include user search criteria. This configuration returns **at most** 20 results; it does not prove there are only 20 entries in the directory.

**Exercise 2.** If you change the scope to `ONELEVEL_SCOPE`, which entries fall out of the query's scope?

**Answer:** `uid=binh` and `uid=linh` under `ou=contractors` will not be examined. `uid=mai` and `uid=an` remain within the search scope.

**Exercise 3.** When you only want to return the DN and no attributes, how do you configure returning attributes?

**Answer:** You can pass `new String[0]`. The result's DN is accessed via the `SearchResult`/context name API provided by the provider; do not assume the DN is available as a `dn` attribute.

**Exercise 4.** After retrieving 20 entries, can you conclude there are no more entries?

**Answer:** No. `countLimit(20)` only caps the set returned by that search call, and the server may enforce other limits. For completeness, inspect how the search terminated and use an appropriate paging mechanism.

**Exercise 5.** If the LDAP server times out after returning 12 entries, what should the user-sync service layer do?

**Answer:** Mark the query as failed or incomplete, release resources, log safely, and apply a retry strategy based on the actual state. Do not use those 12 entries as a complete list to delete or disable users who did not appear.

**Exercise 6.** Does `setDerefLinkFlag(true)` guarantee that all LDAP aliases will be dereferenced?

**Answer:** No. Distinguish JNDI links from LDAP aliases and check the provider/server's alias dereferencing configuration.

## 16. Review Questions

**1. Does `SearchControls` contain the search base and filter?**

No. In JNDI, base and filter are typically passed to `DirContext.search(...)`; SearchControls describes scope, projection, limits, and a few result options.

**2. Which search scope allows searching inside multi-level child OUs as well?**

`SUBTREE_SCOPE`, which also includes the base entry.

**3. Does `setCountLimit(0)` mean return zero entries?**

No. It means no count limit is set via this parameter; the server may still enforce its own quota.

**4. Does `setTimeLimit(2000)` mean two thousand seconds?**

No. The JNDI API unit is milliseconds; `2000` corresponds to a 2-second client-requested limit.

**5. Why might a query filter by `uid` yet the mapper fails to read `uid`?**

If `uid` is not in `returningAttributes`, the server does not necessarily return that attribute's value, even though the filter can still evaluate it. ACLs can also restrict access.

**6. Is a `NamingEnumeration` that returned a few results before throwing `TimeLimitExceededException` considered a successful query?**

Not by default. That data may be incomplete; business logic must decide how to handle it and release resources.

**7. Can Spring LDAP configure scope and limits without instantiating `SearchControls` directly?**

Yes. In supported versions, `LdapQueryBuilder` provides corresponding options to construct an `LdapQuery`, which is then executed via `LdapTemplate`.

## References

- [Java JNDI SearchControls](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html): meanings of setters, value types, and defaults.
- [Java JNDI DirContext](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/DirContext.html): `search()` overloads.
- [Java NamingEnumeration](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/NamingEnumeration.html): iteration and result-closing mechanisms.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, `LdapTemplate`, and search patterns.
- [Spring LDAP API — LdapQueryBuilder](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html): query builder options in your library version.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): SearchRequest, scope, limits, and query results.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): LDAP filter syntax and escaping.
- [RFC 2696 — LDAP Control Extension for Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696): server-side LDAP pagination.

## Key Takeaways

**`SearchControls` defines how far an LDAP query reaches, how many entries it retrieves, how long it is allowed to process, and which attributes are returned.** The three most important choices are **scope**, **count/time limits**, and **returning attributes**; the returning-object and dereference-link flags are JNDI details whose exact purpose should be understood. In Spring LDAP, you can apply these concepts through `LdapTemplate`, `LdapQueryBuilder`, or raw JNDI. Choosing a narrow base, properly escaped filters, sensible limits, and accurate attribute mapping—while always handling partial results—makes directory searches efficient, safe, and easy to diagnose.
