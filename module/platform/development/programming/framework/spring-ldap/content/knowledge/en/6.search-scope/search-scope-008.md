# Distinguishing client-side limits from server limits

When searching LDAP with **Spring LDAP**, an application does not just decide **where to search** and **which entries to filter**; it also decides **how many results to accept** and **how long to wait**. However, setting a limit in the application does not mean it fully controls the LDAP server. The server has its own policies and resources; the application also has network timeouts, HTTP processing deadlines, and memory limits independent of LDAP search limits.

This lesson belongs to the **Search scope** chapter of the **SPRING_LDAP** module. It focuses on distinguishing limits requested by the client in `SearchRequest`, limits enforced by the LDAP server, and application-side processing limits. After this lesson, you can configure `LdapTemplate`, `LdapQueryBuilder`, or `SearchControls` deliberately, understand truncated results, design safe pagination, and test directory access via `ContextSource` with appropriate timeouts and TLS.

## 1. Which limits does an LDAP search pass through?

Suppose an employee lookup API executes a search request:

~~~text
Base DN:     ou=people,dc=example,dc=org
Scope:       SUBTREE
Filter:      (&(objectClass=inetOrgPerson)(ou=Engineering))
Attributes:  uid, cn, mail
Count limit: 100
Time limit:  3 seconds (requested search time limit)
~~~

The directory has 2,000 entries matching the filter. The client wants to receive at most 100 entries within at most 3 seconds. At the same time, the server might be administered to cap queries at 80 entries and 2 seconds of processing. The web service also imposes a 5-second deadline on the entire HTTP request.

Limits operate at different layers:

| Layer | Who decides? | Example | Primary impact |
| --- | --- | --- | --- |
| **Search region** | Requested by app; server checks permissions and applies | Base `ou=people`, scope `ONELEVEL` | Which entries **may be evaluated** |
| **Limits in LDAP SearchRequest** | Sent by client; executed by server per protocol and its policies | `sizeLimit=100`, `timeLimit=3` | Entry count and search time **proposed** by client |
| **Server policy/cap** | Administrator or LDAP server configuration | Max 80 entries, max 2 seconds | Can be stricter than client request; protects server |
| **Client connect/read limits** | Application, JNDI provider, or network layer | Connect timeout 2s, read timeout 4s | Prevents waiting too long for connection/response |
| **Application business limits** | Application | API returns max 20 profiles; HTTP deadline 5s | Controls response size, memory, access, and UX |

**Key point:** `sizeLimit` and `timeLimit` in an LDAP SearchRequest are **values the client asks the server to enforce**. They differ from slicing a Java `List` after receiving results, and also differ from maximum caps set by the server itself.

## 2. Search scope bounds the data region, not the result count

An LDAP search includes at least **base DN**, **scope**, **filter**, and **requested attributes**. Scope defines the naming region traversed:

| Scope | Range | Example with base `ou=people,dc=example,dc=org` |
| --- | --- | --- |
| `OBJECT` / `BASE` | Evaluates only the entry at the base DN | Only the `ou=people` entry itself |
| `ONELEVEL` | Evaluates only direct children of the base | `uid=linh,ou=people,...` |
| `SUBTREE` | Evaluates the base and entries at every level beneath it | Direct users and entries in child OUs |

~~~mermaid
flowchart TB
    A["dc=example,dc=org"]
    A --> B["ou=people"]
    B --> C["uid=linh"]
    B --> D["uid=mai"]
    B --> E["ou=archive"]
    E --> F["uid=old-user"]
    A --> G["ou=groups"]
~~~

With base `ou=people`:

- `OBJECT` evaluates only `ou=people`.
- `ONELEVEL` evaluates `uid=linh`, `uid=mai`, and `ou=archive`; the filter determines which of them match.
- `SUBTREE` can also evaluate `uid=old-user` inside `ou=archive` as well as the `ou=people` entry itself.

Some APIs use the name `BASE` instead of `OBJECT`; both refer to the "base object itself" concept. Enum names and how scope is passed depend on the API in use.

**Setting `countLimit=100` does not turn `SUBTREE` into `ONELEVEL`.** If you search the whole tree and then cap results at 100, the server may still have to evaluate a wide region before completing. To reduce business scope and search cost, narrow the base DN, scope, and filter; do not rely solely on result count limits.

## 3. Limits sent by the client in the LDAP protocol

In LDAPv3, `SearchRequest` contains key fields:

~~~text
baseObject:  ou=people,dc=example,dc=org
scope:       wholeSubtree
derefAliases: neverDerefAliases
sizeLimit:   100
timeLimit:   3
typesOnly:   false
filter:      (&(objectClass=inetOrgPerson)(ou=Engineering))
attributes:  uid, cn, mail
~~~

The field names above describe the protocol structure, not command syntax to copy verbatim. Per LDAPv3 (RFC 4511):

- **`sizeLimit`:** maximum number of **SearchResultEntry** messages the client asks the server to return for a search operation; `0` means the client **does not request a specific entry count limit**.
- **`timeLimit`:** maximum time the client requests for **the search operation on the server**, in **seconds** at the protocol level; `0` means the client **does not request a specific search time limit**.
- **`scope`:** specifies the naming scope of the search; it is not a record-count limit.
- **`filter`:** selects matching entries; it has no built-in record-count or duration limit.

A value of `0` **does not mean** the server is forced to return unlimited data or process for unlimited time. The server can still enforce administrative caps, reject the request, run out of resources, or hit a network timeout.

### 3.1. Properly understanding "client-side size limit"

Two concepts are often both called "client-side limits" yet behave differently:

1. **Client-requested LDAP size limit:** the client sends `sizeLimit=N`; **the server** knows about the limit and executes the search per protocol.
2. **Local result limit:** the application retains or returns only `N` elements after the library has received data; this limit **does not automatically** alter the SearchRequest.

Example:

~~~java
// DO NOT use this approach to limit how many entries the server must search or send.
List<Employee> all = employeeRepository.findAllFromLdap();
List<Employee> visible = all.stream().limit(20).toList();
~~~

If `findAllFromLdap()` already loaded 10,000 entries into memory, `limit(20)` only truncates the final list. It does not reduce the amount of data the LDAP server sent to the client in the preceding operation.

Conversely, passing a result limit through the LDAP query API can cause the server to stop returning entries when the limit takes effect, though the server still applies its own policies and processing rules. **Do not treat a query limit as guaranteed pagination**, and do not treat a limit-hitting result as complete.

### 3.2. Search time limit and transport timeouts differ

Suppose:

- `timeLimit=3` in LDAP SearchRequest: the client asks the server to spend at most **3 seconds on the search operation**.
- Connect timeout 2 seconds: the client does not wait too long to establish a connection to the LDAP server.
- Read timeout 4 seconds: the client does not wait too long when reading a response, per the semantics of the active JNDI provider/driver.
- HTTP deadline 5 seconds: the entire request handling in the application has a total budget of 5 seconds.

An HTTP request can include **connecting + service-account bind/auth + searching + mapping results + serializing JSON**. Thus, a search finishing in 3 seconds does not guarantee the HTTP request always completes within 5 seconds.

Provider timeouts are also not equivalent to a hard deadline for the whole request: they may apply to individual connect/read operations, and abort/cancel behavior varies by implementation. Do not use a single timeout number to conclude the entire path has a hard time bound.

## 4. Limits enforced by the LDAP server

An LDAP server can protect resources and enforce policies through limits such as:

- **Maximum returned entries:** may apply globally to queries, per account, or per operation type.
- **Maximum processing time:** prevents overly broad or resource-intensive searches.
- **Pagination limits:** max entries per page, page counts, or control policies.
- **Other resource limits:** connection counts, request sizes, access levels, filter evaluation, alias/referral handling, indexes, and memory.

Parameter names and support levels vary across **OpenLDAP**, **Active Directory Domain Services**, and other LDAP products. For instance, a server's search policy may enforce different caps for regular service accounts versus administrative accounts. Do not guess product defaults from generic rules.

A simple mental model for count and time caps is:

~~~text
Client requests: sizeLimit=100, timeLimit=3s
Server cap:      max 80 entries, max 2s
Effect:          server can stop at the stricter threshold
~~~

However, **not every request returns exactly `min(client, server)` entries**: the filter might match only 12 entries; ACLs might hide some data; the search might be canceled, suffer a network error, or hit the time limit before the count limit; and the server might apply its own paging policies and reporting behavior.

### 4.1. When a limit is reached: results may be incomplete

LDAPv3 defines result codes in `SearchResultDone`, notably:

| LDAP code | Name | Common meaning |
| --- | --- | --- |
| `0` | `success` | Search completed per server semantics |
| `3` | `timeLimitExceeded` | Search reached the time limit |
| `4` | `sizeLimitExceeded` | Search reached the entry count limit |
| `11` | `adminLimitExceeded` | An administrative limit was exceeded |
| `10` | `referral` | Instructions to continue querying elsewhere |

A search may have already sent several `SearchResultEntry` messages before returning `timeLimitExceeded` or `sizeLimitExceeded`. Therefore, receiving some entries **does not prove** the search finished completely.

With Spring LDAP/JNDI, errors from the server are typically translated into Java exceptions; the exact exception class and whether the client retains prior entries depend on the API, provider, and result handling. Do not write logic that relies solely on `list.size()` and implicitly assumes every list is complete.

**Business rule:** if a search is used to check "does an account with this identifier already exist?", "who else belongs to a privileged group?", or "have all profiles been fetched?", a truncated result must be handled as **cannot conclude completeness**, never as "no one else exists."

## 5. Configuring limits in Spring LDAP

### 5.1. `LdapQueryBuilder` and `LdapTemplate`

Spring LDAP provides an API to specify search scope, requested max entry count, and search time limit per query:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class EmployeeDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public EmployeeDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUserIds(String department) {
        if (department == null || department.isBlank()) {
            throw new IllegalArgumentException("department must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .countLimit(100)
                .timeLimit(3000)
                .attributes("uid")
                .where("objectClass").is("inetOrgPerson")
                .and("ou").is(department);

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs ->
                        (String) attrs.get("uid").get());
    }
}
~~~

Assuming `LdapContextSource` already configures base DN `dc=example,dc=org`, `ou=people` is a **relative DN**. `.where(...).is(department)` uses the builder to keep user input strictly as a **filter value**, avoiding unescaped string concatenation.

In the example:

- `countLimit(100)` passes the requested result count limit for the search.
- `timeLimit(3000)` represents **3,000 milliseconds in the Spring LDAP/JNDI API**, not 3,000 seconds of the protocol `timeLimit` field.
- `attributes("uid")` requests only the needed attribute, reducing returned payload.
- The server may enforce a lower cap or return an error when thresholds are exceeded.

**Unit caution:** the LDAP protocol has a `timeLimit` field in **seconds**; JNDI's `SearchControls` API uses **milliseconds**. Read your library version's contract and test the configuration path so you do not mistake `3000` for 3,000 seconds. Unit conversion/rounding in the request is a provider and implementation detail; do not assume strict millisecond precision on the server.

The snippet focuses on demonstrating limits. In a production application, handle missing `uid` attributes, exceptions, read permissions, aliases/referrals, and multiple entries when business logic expects a single entry.

### 5.2. JNDI `SearchControls`

Underneath Spring LDAP, JNDI supports `javax.naming.directory.SearchControls` to configure similar parameters:

~~~java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(100L);
controls.setTimeLimit(3000);
controls.setReturningAttributes(new String[] {"uid", "cn"});
~~~

A JNDI search operation can take `SearchControls` to apply requested limits. Spring LDAP also offers search overloads accepting `SearchControls` when the application needs direct control instead of the query builder.

| Java configuration | Unit / interpretation | Remember |
| --- | --- | --- |
| `setCountLimit(100L)` | Max requested entries | `0` means no client-requested count limit |
| `setTimeLimit(3000)` | Milliseconds per JNDI API | Not the same as total HTTP request timeout |
| `setSearchScope(SUBTREE_SCOPE)` | Naming scope | Not a record count limit |
| `setReturningAttributes(...)` | Attributes to receive | Does not limit entry count, but reduces payload |

Do not configure two separate paths simultaneously (e.g., query builder and manually constructed `SearchControls`) assuming they stack. Ensure a single API owns the full search request for that feature.

### 5.3. Connect timeout and read timeout on the connection side

When using the JDK's JNDI LDAP provider, common environment properties exist:

~~~java
import java.util.Map;
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://directory.example.org:636");
source.setBase("dc=example,dc=org");
source.setBaseEnvironmentProperties(Map.of(
        "com.sun.jndi.ldap.connect.timeout", "2000",
        "com.sun.jndi.ldap.read.timeout", "4000"
));
// Still need to configure bind identity/secret and proper TLS trust.
~~~

Both timeout values shown here are interpreted by the provider in **milliseconds**. These are **JNDI LDAP provider-specific** properties, not standard LDAP SearchRequest fields; other providers may configure them differently.

- **Connect timeout:** wait limit during the connection establishment phase per provider semantics.
- **Read timeout:** wait limit when reading responses per provider semantics.
- **Search time limit:** asks the server to cap search execution time.

In real environments, verify certificates and hostnames of LDAPS/StartTLS endpoints, use a least-privilege lookup account, protect secrets, monitor timeouts, and account for how pooling affects connection recreation. Using an existing pool can let searches skip opening a new TCP connection, but does not remove the need for time limits and error handling.

## 6. Client-side limiting after receiving results: when is it useful?

Trimming results after a query can be useful for an **API response**, but it does not replace server limits or SearchRequest limits.

~~~java
List<String> ldapUserIds = employeeDirectoryReader.findUserIds("Engineering");

// Only limits the number of items in the returned JSON, after the LDAP search has already run.
List<String> responseItems =
        ldapUserIds.stream().limit(20).toList();
~~~

This works well when `findUserIds` already has a limit and the dataset is small. If you call an "unlimited" search API and only then take 20 items, the application risks:

- Receiving many entries and wasting bandwidth/memory.
- Waiting on the server for a long time even though the user only needs a small page.
- Causing server load and raising latency for other requests.
- Accidentally returning the "first 20 results" when search order is not guaranteed.

Conversely, **stopping reading** a response stream if an API offers streaming does not automatically mean the server finished or canceled the search cleanly. Check whether the provider sends an LDAP abandon/cancel or closes resources, and release connections properly. With `LdapTemplate.search(...)` returning a `List`, all data is already collected before `stream().limit(...)` runs.

### 6.1. Do not use receiving fewer than N entries to draw conclusions about all data

Suppose a service requests at most 100 people matching a filter, and receives 80 entries. Possible explanations include:

1. Only 80 matching entries exist, and the search completed.
2. The server has an 80-entry cap and stopped with `sizeLimitExceeded`.
3. The search hit a time limit mid-way.
4. A branch returned a referral the application did not follow.
5. ACLs allow the service account to see only part of the data.

**You cannot conclude anything from `list.size() == 80` alone.** Check the completion/error status, server policies, search scope, and business meaning of the results.

If the application needs to prove no duplicate data exists, checking a single bounded page is insufficient; enforce uniqueness in the directory source or design a query specifically for that goal.

## 7. Does pagination solve server limits?

LDAP can support the **Simple Paged Results Control** (RFC 2696), allowing the client to request one page at a time and receive a **cookie** to resume fetching results. This feature differs from `sizeLimit`:

| Mechanism | Question answered | What is not guaranteed |
| --- | --- | --- |
| `sizeLimit=100` | "At most how many entries is the search asked to return?" | No mechanism to fetch the next page |
| Simple Paged Results | "How to fetch results in batches and continue using a cookie?" | Does not inherently bypass all server limits |
| App API page size = 20 | "How many items does each HTTP response to the user hold?" | Does not automatically create server-side LDAP paging |
| Search scope/filter | "Which dataset qualifies to participate in the query?" | Does not define a stable ordering of results |

General flow:

~~~mermaid
sequenceDiagram
    participant App as Spring Application
    participant LDAP as LDAP server
    App->>LDAP: Search + PagedResultsControl(pageSize=100)
    LDAP-->>App: Page 1 entries + cookie A
    App->>LDAP: Search + cookie A
    LDAP-->>App: Page 2 entries + cookie B
    App->>LDAP: Search + cookie B
    LDAP-->>App: Final page entries + empty cookie
~~~

Points to keep in mind:

1. **The server must support the control**; returned pages and result counts may still be constrained by server policy.
2. The client must **honor the cookie** and issue subsequent requests per LDAP server rules; never synthesize a cookie from an offset.
3. **Pagination does not guarantee a consistent snapshot** if the directory mutates between search round-trips; other consistency mechanisms may be needed depending on business logic and the server.
4. Pagination **does not automatically provide a fixed sort order**; if stable ordering is required, evaluate a server-supported sort control or an appropriate design.
5. Set **application caps on total entries, page count, and overall process duration**. A small page size does not prevent reading millions of entries across many pages.
6. Some server limits may be evaluated differently when a paging control is present; never assume paging always bypasses administrative limits.

Example: an API may view at most 500 profiles, using LDAP pages of 100 entries/turn. The application must stop once the total cap is reached or an error occurs; never loop on cookies indefinitely. When LDAP returns an error or the cookie cannot continue, report **incomplete** results for tasks requiring completeness.

## 8. Designing limits around business needs

Not every feature needs the same kind of limit. Choose limits based on **intended use**:

| Need | Suggested limits | Reason |
| --- | --- | --- |
| Login by username | Narrow base/filter; handle duplicate identities and auth separately | Need the exact account, not a broad directory scan |
| Typeahead user suggestions | Right OU base, small limit, short timeout, input and rate limits | Fast response, avoids heavy load |
| Directory listing page | LDAP paging if supported by server, total cap per session/query | Avoid loading all profiles into RAM |
| Authorized report export | Batch paging, appropriate timeouts and job workflow, handle mutating data | Processes large sets while confirming completeness |
| Full group/permission sync | Define partial/error states and product-specific sync mechanism | Cannot treat "received N entries" as finished |

Example for a search suggestion API:

~~~text
- Only allow searching under ou=people
- SUBTREE if child OU structure truly needs to be traversed
- Search filter built with an escaping API
- Request at most 20 entries and at most 2 seconds of search time
- Separate provider connect/read timeouts
- Separate HTTP deadline
- Return a warning/error if truncated by the server instead of claiming complete results
~~~

If you only want to know whether **at least one** matching account exists, you can request a very small entry limit and ask only for needed attributes. However, if the result carries security or consistency significance, interpret server status and permissions; never infer from an empty result when a search did not complete.

## 9. Observing and handling errors at the right layer

A service should classify errors instead of catching everything and returning an empty list:

| Symptom | Related layer | Handling approach |
| --- | --- | --- |
| `sizeLimitExceeded` | Result limit at LDAP server / client-requested | Treat results as incomplete, narrow filter or paginate under control |
| `timeLimitExceeded` | Search time limit on server | Narrow scope, optimize indexes/filter, tune limits reasonably |
| `adminLimitExceeded` | Server administrative policy | Respect policy; coordinate with admins and design suitable queries |
| Connection fails to establish | Connection/DNS/TLS/firewall | Check endpoint, certificates, timeouts, reachability |
| Reading response times out | Provider/network | Record read timeout, check network quality and load |
| HTTP request expires | Application or gateway deadline | Control total duration, cancel/abort work appropriately |
| Search has referrals | Naming context and referral policy | Follow only trusted targets, protect credentials, distinguish partial results |
| Fewer results than expected with no error | Filter/base/scope/ACL/schema/data | Inspect data and permissions; do not blindly raise limits indefinitely |

In Spring LDAP, JNDI exceptions are translated into Spring LDAP's exception hierarchy; exact exception classes and partial result states depend on library version and provider. Catch only exceptions the code can genuinely handle; remaining errors should be monitored, logged safely, and mapped to appropriate responses for callers.

**Do not enable ignoring partial result exceptions just to "make errors go away."** If `LdapTemplate` is configured to ignore certain partial result exceptions, the application may lose the signal that data is incomplete. Accept that only when business rules permit and after testing against the specific server.

### 9.1. Suggested operational metrics

Useful metrics to track include:

- Actual search duration (p50/p95/p99), returned entry count, and queries per request.
- Counts of `sizeLimitExceeded`, `timeLimitExceeded`, `adminLimitExceeded`, and network timeouts.
- Base/scope and query type as **safe business labels**; never turn user DNs, sensitive filter values, or passwords into metric labels.
- Page counts and total entries in a paginated run; rate of requests aborted due to hitting total caps.

Never write credentials, tokens, full filters containing personal data, or sensitive DNs into broadly accessible logs. Security parameters such as TLS, bind account permissions, and connection pool reuse should be verified alongside search behavior, as they also affect results and latency.

## 10. Testing to identify which limit is taking effect

Use a test LDAP server with schema and enough employee data (for example, 150 entries matching a filter). Run the following cases with the same base, scope, filter, and connection identity:

| Case | Setup | Expectation / what to observe |
| --- | --- | --- |
| A | Client `countLimit=20`, server allows up to 200 | Requests no more than 20 entries; inspect server completion/result code |
| B | Client `countLimit=200`, server cap 50 | Server may truncate or return a limit error; do not assume all 150 arrive |
| C | Client `countLimit=0`, server cap 50 | Value `0` does not override the server cap |
| D | Very broad query, small server time limit | Observe `timeLimitExceeded` and any entries already returned |
| E | Small connect timeout, unreachable endpoint | Distinguish connection error from `timeLimitExceeded` |
| F | Small read timeout, slow server response | Distinguish read error from search time limit |
| G | `SUBTREE` vs `ONELEVEL` on an OU with child branches | Observe eligible entry set changing by scope even with limits fixed |
| H | Paged results, 25-entry pages | Fetch across pages via cookie if supported by server; enforce total cap |
| I | Slice `stream().limit(10)` after `search` | API returns only 10, yet the initial search still ran in full |
| J | Account missing read rights on a branch | Do not blame missing data on count limits when ACLs are the cause |

Execution steps:

1. Configure `ContextSource` for the test environment, restrict account permissions, enable TLS, and verify certificates properly.
2. Create enough entries with matching `objectClass`/attributes so total matches are easy to count.
3. Use a builder-constructed filter and vary **one limit type** per case, rather than changing multiple parameters at once.
4. Record entry count, application-measured latency, result code/exception, completeness status, and request count if paging.
5. For server-cap cases, apply admin config **only in the test environment**; never alter production policies.
6. Verify the application responds properly: incomplete data must carry an error/warning status or follow an appropriate business continuation mechanism.

A unit test with mocks can verify that the query builder was called with the expected `countLimit` and `timeLimit`, but **cannot verify** what cap the server enforces, how timeouts behave, LDAP result codes, or ACL policies. Those aspects require integration tests against a real server of the same product or equivalent behavior as the target deployment.

## 11. Misconceptions to avoid

1. **"`countLimit(100)` guarantees exactly 100 results."** No. The filter may match only a few entries, or the server may stop early due to caps/time/permissions.
2. **"`countLimit(0)` forces the server to return everything."** No. It merely requests no specific count limit; the server still applies its policies.
3. **"`timeLimit(3000)` means the protocol allows 3,000 seconds."** No. In the Spring LDAP/JNDI query API, the value is interpreted in milliseconds; the LDAP SearchRequest protocol field is in seconds.
4. **"Returning 20 elements with a Java stream means the server searched 20 entries."** No. The LDAP operation may have already received many entries before the stream ran.
5. **"Receiving partial results means the search succeeded."** No. You must inspect completion status, errors, and referrals.
6. **"Enabling paged results removes all server limits."** No. The server can still limit paging, duration, connections, or total resources.
7. **"Increasing timeouts fixes every slow search."** No. Overly broad filters, wrong base/scope, missing indexes, or poor networking must be fixed at the root cause.
8. **"Search limits can substitute for ACLs."** No. Resource limits and access control are two independent policies.

## 12. Applied scenario and self-assessment

**Context:** An HR admin page uses Spring LDAP to show employee autocomplete suggestions. Every time a user types a name, the API must respond quickly and display at most 20 suggestions. The LDAP server enforces global search limit policies and occasionally experiences timeouts.

**Reference design:**

- Search only within the permitted personnel branch, using the scope matching the real OU model.
- Use `LdapQueryBuilder` to build filters and encode search values; never concatenate raw input.
- Set an appropriate count limit (e.g., 20) and search time limit (e.g., 2,000 milliseconds in the API); also configure separate connect/read timeouts and an HTTP deadline.
- Request only needed attributes; protect connections with TLS and use a least-privilege query account.
- When LDAP reports results were truncated by limits or timeouts, return a status consistent with business rules instead of labeling it "no data."
- If browsing many entries is required, use server-supported pagination and always enforce a total cap.

### Check questions

**Question 1.** The client sends `sizeLimit=500`, and the server has a cap of 100. Can the application assume it will receive all 500 entries if the directory has 1,000 matching entries?

**Answer:** No. The server can enforce the stricter cap and report limit exceeded; the number of received entries does not prove completeness.

**Question 2.** Is `SearchControls.setTimeLimit(3000)` equivalent to setting a 3,000-millisecond read timeout?

**Answer:** No. `setTimeLimit` is the search time limit per the API; read timeout governs waiting on network responses per the provider. Both policies must be considered separately.

**Question 3.** An API returns `list.stream().limit(20).toList()`. Did the LDAP server definitely send only 20 entries?

**Answer:** No. If `list` is the output of a completed LDAP search, trimming the list happens in the application after receiving the data.

**Question 4.** If a search returns 35 entries and then raises `timeLimitExceeded`, can those 35 entries be used as the complete employee list?

**Answer:** No. That is an incomplete result; you must handle the error status or follow an appropriate business continuation strategy.

**Question 5.** Can paging guarantee retrieving the entire directory regardless of server limits?

**Answer:** No. Paging depends on server support and administrative policies; you must track cookies, errors, total caps, completion status, and the possibility of data changing between pages.

**Question 6.** When a search is slow, should you only increase `timeLimit`?

**Answer:** No. First inspect the base DN, scope, filter, indexes, permissions, payload size, and infrastructure; increasing wait time where reasonable is only one part of the solution.

**Key takeaway:** With Spring LDAP, distinguish four decisions: **(1) search range via base/scope/filter**, **(2) search limits requested from the server by the client**, **(3) server-enforced limit policies**, and **(4) timeouts/processing limits in the application and connection**. Only by separating these four layers can an application accurately judge whether a result is complete, control resources, and protect user experience.
