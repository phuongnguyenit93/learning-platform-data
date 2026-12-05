# SizeLimitExceededException and TimeLimitExceededException

In **Spring Data LDAP**, an application can query entries through repositories or through Spring LDAP's **`LdapTemplate`**. A query with valid syntax and the right `objectClass` that works normally against a few hundred entries can fail when the directory grows to hundreds of thousands of entries. Two common cases are:

- **`SizeLimitExceededException`:** the number of entries the search operation is permitted to return hit or exceeded the limit before completing.
- **`TimeLimitExceededException`:** the time allowed for the search expired before the operation completed.

The danger is not merely that an exception is thrown. **A partial set of results may already have been sent to the client before the limit was encountered**. If the application ignores the error and returns that data as a complete result, a directory API, synchronization job, or authorization flow can make wrong decisions.

This lesson clearly distinguishes these two limits, shows how they appear across the **LDAP → JNDI → Spring LDAP → Spring Data LDAP** layers, and guides you in handling them according to business semantics rather than simply catching them and returning an empty list.

After this lesson, you will be able to:

1. Recognize LDAP result codes **`timeLimitExceeded (3)`** and **`sizeLimitExceeded (4)`** per RFC 4511.
2. Distinguish **JNDI checked** exceptions from **Spring LDAP runtime** exceptions of the same names.
3. Configure `countLimit` and `timeLimit` in `LdapQueryBuilder`/`SearchControls` with the right units and expectations.
4. Explain the effect of **`LdapTemplate.setIgnoreSizeLimitExceededException(...)`**, especially its default value.
5. Decide when limited results can be shown partially, when to **fail closed**, and when to paginate.
6. Diagnose filter/index, search scope, server policy, pool, or network timeout causes instead of retrying blindly.
7. Design logging, metrics, API responses, and integration tests so incomplete results are never hidden.

## 1. What Limits Apply to an LDAP Search Operation?

Suppose an LDAP directory serves the tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   ├── uid=mai
│   └── ... tens of thousands of users
├── ou=groups
└── ou=services
```

The application wants to find `inetOrgPerson` entries in `ou=people`:

```text
Search base : ou=people,dc=example,dc=org
Scope       : SUBTREE
Filter      : (objectClass=inetOrgPerson)
Attributes  : uid, cn
Size limit  : 100 entries
Time limit  : 2 seconds (protocol level, see explanation below)
```

An LDAP SearchRequest has these primary parameters:

| Parameter | Function | If Chosen Poorly |
| --- | --- | --- |
| `baseObject` | Root DN of the search region | Searches the wrong branch or misses entries |
| `scope` | Base, direct children, or full subtree | Scans more OUs than needed |
| `filter` | Entry selection condition | Matches too broadly or fails to use indexes |
| `attributes` | Attributes to return | Transfers more data than needed |
| `sizeLimit` | Limit on **number of result entries** | Search is cut off before finishing |
| `timeLimit` | Limit on **search duration** | Search terminates before finishing |

**Size limit is not a byte-size limit on a single entry.** An entry with a 3 MiB `jpegPhoto` is still **one entry**, though it can slow down the network/JVM or increase memory usage. **Time limit is also not the overall HTTP timeout**, and does not necessarily include connection-pool wait times, TLS handshakes, or Java processing.

### 1.1. Who Can Enforce Limits?

Limits can be enforced at multiple layers:

```text
HTTP/API deadline
       │
       ▼
Spring service / repository / LdapTemplate
       │    LdapQuery.countLimit(...)
       │    LdapQuery.timeLimit(...)
       ▼
JNDI SearchControls
       │    countLimit, timeLimit
       ▼
LDAP SearchRequest
       │    sizeLimit, timeLimit
       ▼
Directory server
       │    client-requested limits
       │    and server/ACL/administrative limits
       ▼
SearchResultEntry* → SearchResultDone (result code)
```

A client requesting 1,000 entries when the server enforces a cap of 500 entries will still be capped at 500. Conversely, if the client itself requests 100 entries even when the server allows more, the application must recognize that it **deliberately capped the results**. A value of `0` in JNDI/Spring LDAP configuration generally means **no client-side limit**, **not** a request for the server to bypass all administrative limits.

## 2. Two LDAP Result Codes per RFC 4511

LDAP communicates using messages. During a search, the server may send multiple `SearchResultEntry` messages followed by a `SearchResultDone` containing the final result.

```text
LDAP client                          LDAP server
    |---- SearchRequest ---------------->|
    |<--- SearchResultEntry #1 ---------|
    |<--- SearchResultEntry #2 ---------|
    |<--- ... --------------------------|
    |<--- SearchResultDone ------------ |
               resultCode = 3 or 4
```

| Result code | LDAP Name | Meaning |
| --- | --- | --- |
| `0` | `success` | Search completed under the applied conditions |
| **`3`** | **`timeLimitExceeded`** | Search exceeded the enforced time limit before completing |
| **`4`** | **`sizeLimitExceeded`** | Search exceeded the allowed entry count limit before completing |

RFC 4511 describes codes **3** and **4** in the context of client-requested limits; in real deployments, servers can also enforce administrative limits and return these codes or product-specific error behavior. Always verify the behavior of the **exact LDAP product, version, and configuration** in use.

### 2.1. SizeLimitExceededException in Practice

Hypothetical example:

```text
Directory has 20,000 users.
Filter:        (objectClass=inetOrgPerson)
Client limit:  100

The client receives some SearchResultEntry items,
then is notified that results are incomplete due to the entry count limit.
```

There is no guarantee that the 100 entries received are "the first 100 people" in any stable order. **Standard LDAP Search does not automatically guarantee result ordering**. If you need sorted results or deterministic pagination, use appropriate server capabilities and design stable ordering/IDs.

### 2.2. TimeLimitExceededException in Practice

Hypothetical example:

```text
Filter:      (cn=*an*)
Scope:       SUBTREE
Time limit:  2,000 ms on Spring/JNDI side
Directory:   hundreds of thousands of entries

The server or JNDI determines the allowed time has expired
before returning the complete result set.
```

A filter containing `*an*` can have low selectivity if a suitable substring index is missing; the server must scan many candidates. However, **do not assume every time limit is caused by a missing index**: an overloaded backend, referrals, network conditions, result size, or server limits can all play a role.

### 2.3. Received Results Do Not Prove the Search Is Complete

For both errors:

- Some entries **may already have been sent** before the final result.
- The application may already have executed callbacks or mappers on those entries.
- If the method throws an exception, the caller may not receive a normal `List<T>`.
- If the exception is ignored, the caller may receive an **incomplete** list with no error signal.

Therefore, "there are 80 elements in the list" does **not** prove the directory only has 80 matching entries.

## 3. JNDI and Spring LDAP Exceptions Share Names but Have Different Packages

At the Java layer, two pairs of exceptions are very easy to mix up during imports.

### 3.1. JNDI: Checked Exceptions

```java
javax.naming.SizeLimitExceededException
javax.naming.TimeLimitExceededException
```

They belong to `javax.naming`, inheriting through `javax.naming.LimitExceededException` and ultimately from `javax.naming.NamingException`. These are **checked exceptions** of the JNDI API that must be handled or declared when directly using APIs that throw `NamingException`.

### 3.2. Spring LDAP: Runtime Exceptions

```java
org.springframework.ldap.SizeLimitExceededException
org.springframework.ldap.TimeLimitExceededException
```

They belong to `org.springframework.ldap`, inheriting from `org.springframework.ldap.LimitExceededException` and Spring LDAP's runtime exception hierarchy. `LdapTemplate` normally translates JNDI errors into the corresponding Spring LDAP exceptions so callers do not have to manage checked exceptions directly.

| Error Source | Exception Type | Java Kind | Commonly Seen When |
| --- | --- | --- | --- |
| JNDI | `javax.naming.SizeLimitExceededException` | Checked | Calling `DirContext.search(...)` / iterating enumeration directly |
| JNDI | `javax.naming.TimeLimitExceededException` | Checked | Using `SearchControls` directly |
| Spring LDAP | `org.springframework.ldap.SizeLimitExceededException` | Runtime | Searching via `LdapTemplate` when errors are not ignored |
| Spring LDAP | `org.springframework.ldap.TimeLimitExceededException` | Runtime | Searching via `LdapTemplate`, translated from the corresponding JNDI error |

**Do not write `catch (javax.naming.TimeLimitExceededException ex)` around `ldapTemplate.search(...)` expecting it to catch the Spring LDAP error.** You must import the exception types from `org.springframework.ldap`.

### 3.3. Example Catching Exceptions from the Correct Package

```java
import org.springframework.ldap.SizeLimitExceededException;
import org.springframework.ldap.TimeLimitExceededException;

try {
    // ldapTemplate.search(...) or related call.
} catch (SizeLimitExceededException ex) {
    // Search incomplete due to entry count limit.
} catch (TimeLimitExceededException ex) {
    // Search incomplete due to search time limit.
}
```

For deeper analysis, inspect `ex.getCause()`, server logs, and LDAP result code details provided by the provider. Do not assume every network exception is converted into `TimeLimitExceededException`; network timeouts are distinguished in section 7.

## 4. countLimit and timeLimit in LdapQueryBuilder

Spring LDAP provides `LdapQueryBuilder` to specify base/scope/filter and search limits.

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn")
        .countLimit(100)
        .timeLimit(2_500)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is("lan");
```

Assuming `LdapContextSource` has base `dc=example,dc=org`, `.base("ou=people")` selects a relative branch. The purpose of the code is to demonstrate **query-level limits**, not to run a benchmark.

| API | Parameter | Unit | Value 0 |
| --- | --- | --- | --- |
| `LdapQueryBuilder.countLimit(int)` | Max entries | Entries | No client-side limit |
| `LdapQueryBuilder.timeLimit(int)` | Search duration | **Milliseconds** | No client-side limit |
| `SearchControls.setCountLimit(long)` | Returned results | Entries | No client-side limit |
| `SearchControls.setTimeLimit(int)` | Search duration | **Milliseconds** | No client-side limit |
| LDAP `SearchRequest.sizeLimit` | Protocol result limit | Entries | No client-requested limit |
| LDAP `SearchRequest.timeLimit` | Protocol max duration | **Seconds** | No client-requested limit |

**Distinguishing units is critical:** `.timeLimit(2_500)` in Spring LDAP means **2,500 ms**, not 2,500 seconds. The LDAP protocol expresses time limits in **seconds**; how JNDI/the provider converts or applies millisecond values can depend on the implementation. Do not expect a tiny millisecond timeout to be enforced to the exact millisecond on every directory server.

### 4.1. Default Configuration on LdapTemplate

```java
import org.springframework.ldap.core.LdapTemplate;

LdapTemplate ldapTemplate = new LdapTemplate(contextSource);
ldapTemplate.setDefaultCountLimit(0);    // Do not set a default client-side limit.
ldapTemplate.setDefaultTimeLimit(2_500); // 2.5 seconds for searches without override.
```

These values apply when a search does not specify its own limits. An `LdapQuery` that specifies `countLimit`/`timeLimit` can override the template's corresponding setting.

**Do not mutate the default configuration of a singleton `LdapTemplate` per HTTP request** to serve different users; doing so creates shared mutable state across threads. Set a consistent policy on the bean or pass limits per `LdapQuery`.

### 4.2. Filter and Permission Considerations

Limits are only a **load safeguard**, not a replacement for accurate filters:

```ldap
# Returning too many entries can result from a broad filter:
(objectClass=inetOrgPerson)

# To find a specific user ID, use equality:
(&(objectClass=inetOrgPerson)(uid=lan))
```

With client input, use `where("uid").is(userInput)` or an escaping API to prevent LDAP filter injection. Never build filters with `"(uid=" + userInput + ")"`: `*`, parentheses, and backslashes can alter the query's meaning.

## 5. Major Pitfall: LdapTemplate Ignores SizeLimitExceededException by Default

According to the official Javadoc of `LdapTemplate.setIgnoreSizeLimitExceededException(boolean)`, the **`ignoreSizeLimitExceededException` property defaults to `true`** in currently documented versions.

```java
// Standard LdapTemplate has default behavior:
// ignoreSizeLimitExceededException = true
```

There is a historical reason for this: when a client **intentionally limits the entry count** to show a short list, some servers/JNDI providers signal `SizeLimitExceededException` upon hitting the limit; callers often want the entries found so far rather than failing the whole operation.

However, the consequence for applications **requiring a complete result set** is serious:

```text
Actual LDAP list:      10,000 entries
Client/server limit:      500 entries
LdapTemplate:          ignoreSizeLimitExceededException = true

The search method may return the entries read so far,
while the remaining 9,500 entries were never scanned.

If the caller treats this as a COMPLETE list → business bug.
```

**Never assume a `List<T>` returned without an exception proves the search completed in full.** Ignoring size-limit errors is a **semantic** choice for the application, not just a "reduce log noise" setting.

### 5.1. When Is Ignoring Acceptable?

For example, an **autocomplete** box that only displays a few top matches and whose UI clearly states "up to 20 results" without claiming completeness. In this case, accepting a bounded subset **can match the API contract**, provided you verify the server permits the operation and clearly handle `hasMore/possiblyTruncated`.

However, for:

- Determining **all** groups a user belongs to in order to compute permissions.
- Syncing the **entire** employee list to another system.
- Verifying no entries remain under an OU before deleting it.
- Compliance reporting or data audits where nothing may be missed.
- Batch jobs needing to apply a change to **every** matching entry.

silently accepting partial data is **unacceptable**. You must fail closed or use a verified complete pagination/search workflow.

### 5.2. Set false When You Must Not Ignore Size Limits

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;

@Configuration
public class StrictLdapConfiguration {

    @Bean("strictDirectoryLdapTemplate")
    public LdapTemplate strictDirectoryLdapTemplate(
            BaseLdapPathContextSource contextSource) {

        LdapTemplate template = new LdapTemplate(contextSource);
        template.setIgnoreSizeLimitExceededException(false);
        return template;
    }
}
```

This assumes the application already has a `BaseLdapPathContextSource` bean using LDAPS/StartTLS and an appropriate principal. The bean is named distinctly so it is used specifically where **detecting incomplete searches** is required. If Spring Boot auto-configures another `LdapTemplate`, verify that services/repositories **actually inject the strict bean**; declaring a new bean while continuing to inject the default one will not change actual behavior.

**Setting `false` does not guarantee every limiting mechanism throws this exact exception.** Some servers may truncate results or use a different response/control; test against a real directory and inspect server logs. Furthermore, a client-specified count limit remains a business fact: a query returning exactly 100 entries when limit=100 **does not prove** there are only 100 matching entries.

### 5.3. Do Not Confuse with PartialResultException

`LdapTemplate` also has:

```java
template.setIgnorePartialResultException(true);
```

This primarily concerns **`PartialResultException` caused by referrals**, especially in certain Active Directory setups; it is **not** a substitute for `setIgnoreSizeLimitExceededException(...)` and does not address `TimeLimitExceededException`.

The name "partial result" is easy to misread: a truncated list caused by a **size/time limit** and a JNDI/Spring LDAP `PartialResultException` are **two different issues**. Do not blindly turn on ignore flags just to stop an API from reporting errors.

## 6. Designing a Service That Explicitly Handles Both Exceptions

The example below targets **Spring LDAP 3.x**, Java 17+, with an `LdapTemplate` bean configured with **`setIgnoreSizeLimitExceededException(false)`** from the previous section.

### 6.1. Business Error Model

Do not let upper API layers conclude from an empty `List<T>` that "no data was found." Define a dedicated error representing **incomplete results**.

```java
public enum DirectorySearchLimit {
    SIZE,
    TIME
}

public final class DirectorySearchIncompleteException
        extends RuntimeException {

    private final DirectorySearchLimit limit;

    public DirectorySearchIncompleteException(
            DirectorySearchLimit limit, Throwable cause) {
        super("LDAP search was not completed: " + limit, cause);
        this.limit = limit;
    }

    public DirectorySearchLimit getLimit() {
        return limit;
    }
}
```

These two classes are **independent** examples and should be placed in their respective Java files if declared `public` in the same package. The error message states the **limit type** without including raw filters or user identifiers.

### 6.2. Service with a Bounded Query

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.SizeLimitExceededException;
import org.springframework.ldap.TimeLimitExceededException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record PersonSummary(String uid, String fullName) {}

public class DirectoryPeopleSearch {
    private final LdapTemplate ldapTemplate;

    public DirectoryPeopleSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> searchBySurnamePrefix(String prefix) {
        if (prefix == null || prefix.trim().length() < 3) {
            throw new IllegalArgumentException("Prefix is too short");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn")
                .countLimit(200)
                .timeLimit(2_500)
                .filter("(&(objectClass=inetOrgPerson)(sn={0}*))", prefix);

        try {
            return ldapTemplate.search(query,
                    (AttributesMapper<PersonSummary>) attrs ->
                            new PersonSummary(
                                    getText(attrs, "uid"),
                                    getText(attrs, "cn")));
        } catch (SizeLimitExceededException ex) {
            throw new DirectorySearchIncompleteException(
                    DirectorySearchLimit.SIZE, ex);
        } catch (TimeLimitExceededException ex) {
            throw new DirectorySearchIncompleteException(
                    DirectorySearchLimit.TIME, ex);
        }
    }

    private static String getText(Attributes attrs, String name)
            throws NamingException {
        Attribute attr = attrs.get(name);
        return attr == null || attr.size() == 0
                ? null
                : (String) attr.get();
    }
}
```

**Technical notes:**

- `.filter("...{0}*", prefix)` uses an **escaped parameter** at the value position, while the trailing `*` is hardcoded by the application to intentionally perform a prefix search. Never concatenate `prefix` directly into the LDAP filter.
- `.countLimit(200)` caps the entry count; `.timeLimit(2_500)` caps the search to **2.5 seconds** on the Spring/JNDI side.
- Search returns normally when the server/provider reports no limit error; however, if it returns right at the 200 threshold, the result **still does not prove** it includes all matching entries.
- When a limit is signaled by an exception, the service **does not return an empty list** and does not label it "no users found."
- Callers receive a classified error that can be mapped to an appropriate API code without leaking DNs or filters.
- The `getText` helper handles missing attributes; a real application needs a policy for ACL-hidden fields, `null`s, and schema-invalid data.

**Note:** Spring Data LDAP repositories may use a different `LdapTemplate`. If a service uses `LdapRepository<Person>`, whether size limits throw or are ignored depends on the `LdapTemplate`/`LdapOperations` actually used by the repository. Do not modify a bean that is never referenced by the call path.

### 6.3. Do Not Collapse Both Errors into "Not Found"

| Scenario | Business-Layer Response to Express |
| --- | --- |
| Search completed and returned 0 entries | "No matching entries found" |
| Size limit hit, results incomplete | "Query returned more results than the limit; narrow or paginate" |
| Time limit hit, results incomplete | "Query did not finish within the time limit; retry or reduce scope" |
| Unable to connect to LDAP server | "Directory is temporarily unavailable" |
| LDAP server rejected due to ACLs | "Access not permitted", or a policy-protected error |

HTTP status codes **have no rigid one-to-one mapping** from LDAP result codes. For an overly broad search, an API may choose `400/422` if policy requires the client to narrow the scope; for overloaded infrastructure, it may choose `503` or `504` depending on SLAs and gateway behavior. **Do not use `413 Payload Too Large` just because the LDAP entry count exceeded a size limit**: `413` relates to the HTTP request payload size, not the number of entries matched in the backend.

## 7. TimeLimitExceededException Differs from Connection/Network Timeouts

"Timeout" is an umbrella term for multiple failures, yet they occur at different stages:

```text
HTTP request starts
   │
   ├── Waiting to borrow a context from the pool
   │      └── pool borrow timeout (if the pool has a wait limit)
   │
   ├── Opening TCP/TLS connection, bind
   │      └── connection timeout / handshake/auth failure
   │
   ├── DirContext.search(...)
   │      ├── SearchRequest/SearchControls timeLimit
   │      │      └── TimeLimitExceededException
   │      └── JNDI/provider read/socket timeout
   │             └── typically a communication/provider exception
   │
   └── Data mapping and HTTP processing
          └── application/API deadline
```

| Limit | Configuration Location | Unit | Likely Symptom When Exceeded |
| --- | --- | --- | --- |
| Search time limit | `LdapQueryBuilder.timeLimit(int)` | ms | `TimeLimitExceededException` |
| JNDI search time limit | `SearchControls.setTimeLimit(int)` | ms | JNDI `TimeLimitExceededException` |
| Connect timeout | `java.naming.ldap.connect.timeout` | ms as a string | `CommunicationException`/provider error |
| Read timeout | `java.naming.ldap.read.timeout` | ms as a string | `CommunicationException`/I/O/provider error |
| Pool borrow timeout | Pool configuration | Per pool API | Pool exhaustion or pool-specific exception |
| HTTP/request deadline | Server/framework/gateway | Per framework | Client disconnect, gateway timeout, or cancellation |
| Server administrative time limit | Directory server | Product-specific | LDAP result code 3 or related behavior |

Example of configuring JNDI timeouts via `LdapContextSource`:

```java
import java.util.Map;
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://directory.example.org:636");
source.setBase("dc=example,dc=org");
source.setBaseEnvironmentProperties(Map.of(
        "java.naming.ldap.connect.timeout", "3000",
        "java.naming.ldap.read.timeout", "5000"
));
// Add bind DN/credentials via secret store and configure TLS properly.
```

**A search time limit does not replace network timeouts, and network timeouts do not replace search execution limits.** TLS connections must verify certificates and hostnames; never disable verification to "reduce timeouts." The values in the example are illustrative and should be chosen based on real latency, API deadlines, and directory capacity.

### 7.1. Why timeLimitExceeded Does Not Mean the Server Is "Down"

If `(uid=lan)` is indexed and searched in `ou=people`, the search can be very fast. However, `(cn=*an*)` across the entire naming context without a substring index can trigger a huge scan. In that case, doubling `timeLimit` sometimes just makes the system hold load longer without solving the root cause.

Investigation steps:

1. Inspect the actual filter (masking sensitive values in logs).
2. Restrict the search base to the relevant business OU and pick `ONELEVEL`/`SUBTREE` as needed.
3. Check equality/substring indexes per backend, schema, and matching rules.
4. Observe matched entry counts and examined entry counts if server logs expose them.
5. Inspect pool wait times, connect/read timeouts, and Java mapping duration.
6. Adjust time limits only after collecting measurements.

## 8. Difference Between "Return at Most N Entries" and "Fetch All Entries"

These two requirements have different contracts.

### 8.1. When the UI Accepts a Limit

A user search box displays only **20 results**. The API can return:

```json
{
  "items": [
    {"uid": "lan", "fullName": "Nguyen Thi Lan"}
  ],
  "limit": 20,
  "complete": false,
  "message": "Results are capped; please refine your filter"
}
```

This JSON illustrates the **response contract** only. A value like `complete=false` must be derived from a **reliable signal**, not simply because the result count is large. If the application only asks for up to 20 entries and does not know whether more exist, use a state like `"completeness": "unknown"` rather than making an unfounded claim of complete or incomplete.

For bounded UIs, a truncated list is acceptable if the limit is explicitly communicated and it is not used for workflows requiring a full set.

### 8.2. When Complete Results Are Required

Syncing all users, checking authorization group memberships, compliance exports, or deleting a subtree after checking dependencies all require **result completeness**. The strategy should be:

- Use selective queries and proper indexes.
- If there are many entries, use the **LDAP paged results control** supported by the server.
- Treat reading as complete only when there is a signal that **no next page remains** and no limit error occurred.
- When the server returns an error or an incomplete response, never conclude "verification finished."

**Splitting a query across multiple OU branches does not automatically produce a consistent snapshot**: while reading, entries may be added, deleted, or moved. If strict point-in-time consistency is required, verify the snapshot/transaction/sync capabilities of the actual directory.

## 9. LDAP Paging to Surpass Single-Page Limits, Not to Ignore Errors

**RFC 2696 — Simple Paged Results** defines a request control to retrieve results page by page using a server-issued **opaque cookie** for subsequent requests.

```text
Search page 1: pageSize=100, cookie=empty
   -> 100 entries + responseCookie=A

Search page 2: pageSize=100, cookie=A
   -> 100 entries + responseCookie=B

Search page 3: pageSize=100, cookie=B
   -> 12 entries + responseCookie=empty

Client determines no more pages remain
```

This diagram assumes the directory has 212 visible entries and the server implements the control properly. The cookie is **opaque data**—never parse it or synthesize it from `uid`/DN. The server may return an **estimate** of total entries or omit it; never treat `getResultSize()` as an exact count.

### 9.1. Spring LDAP Provides DirContextProcessor for Paging

In Spring LDAP, relevant classes include:

- `PagedResultsDirContextProcessor` (available in many Spring LDAP versions; newer versions may mark it deprecated).
- `PagedResultsControlExchangeDirContextProcessor` in versions with the newer API.
- `SingleContextSource` to maintain **the same underlying connection** across the paging sequence.

**The following example uses the widely used `PagedResultsDirContextProcessor` API**; check the Javadoc for your project's version:

```java
import java.util.ArrayList;
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.control.PagedResultsDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;

public List<String> readPersonUids(ContextSource source) {
    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setReturningAttributes(new String[] {"uid"});

    PagedResultsDirContextProcessor processor =
            new PagedResultsDirContextProcessor(100);

    return SingleContextSource.doWithSingleContext(source, operations -> {
        List<String> all = new ArrayList<>();
        do {
            List<String> page = operations.search(
                    "ou=people",
                    "(objectClass=inetOrgPerson)",
                    controls,
                    (AttributesMapper<String>) attrs ->
                            (String) attrs.get("uid").get(),
                    processor);
            all.addAll(page);
        } while (processor.hasMore());
        return all;
    });
}
```

This example clarifies the principle of **looping on `hasMore()` while reusing the same context**; it collects `all` in memory for readability. In production, do not hold an unbounded `List`: enforce contract limits on total pages/entries, process page by page, manage backpressure, and design appropriate resume/checkpointing.

**Conditions for reliable paging:**

1. The directory must support RFC 2696; servers/ACLs may restrict pagination.
2. **Cookies and connections must be managed properly** per provider/server rules; Spring LDAP recommends `SingleContextSource` or an equivalent pinned context.
3. Repeat with the **same search base, filter, and controls** throughout a paging sequence (aside from the allowed page cookie/pageSize).
4. Mark complete only when the response cookie indicates **no more pages remain**, with no limit errors.
5. Page size is not a way to bypass every server cap; if the server refuses, adjust query/permissions/configuration per policy.
6. If data changes between pages, duplicates or omissions can occur depending on directory mechanics; add extra design if business logic requires a snapshot.
7. If the processor stops mid-way due to an error, **the already-processed pages represent an incomplete result** and must not be treated as a successful sync.

### 9.2. Distinguishing Paging from countLimit

| Mechanism | Meaning | Automatically Fetches Entire Directory? |
| --- | --- | --- |
| `countLimit(100)` | Requests at most 100 entries in one search | **No** |
| `timeLimit(2_500)` | Caps duration of one search | **No** |
| `PagedResults...Processor(100)` | Requests 100 entries per page when server supports it | **Not automatically**; must iterate cookies until exhausted |
| `SingleContextSource` | Keeps the same context/connection across pages | Does not replace the paging loop |

Do not try to fetch all data by raising `countLimit` to a huge number; the server still has administrative caps and the application can run out of memory. Controlled paging reduces per-round-trip volume, yet still needs business-level time and page-count bounds.

## 10. Handling Partial Data in Callbacks/Streams

With `LdapTemplate.search(query, AttributesMapper<T>)`, the application usually only receives `List<T>` after the search ends. However, `LdapTemplate` also offers **callback handlers** and streaming APIs where data can be processed incrementally:

```text
LDAP server returns entry #1  → callback writes to DB
LDAP server returns entry #2  → callback writes to DB
...
LDAP server reports timeLimitExceeded at entry #95

94 entries were already written to DB; the overall search failed.
```

In that situation:

- Catching the exception **does not roll back** I/O or DB writes already performed by the callback.
- A sync processor needs **idempotency** by stable ID, checkpoints, and retry/reconciliation support.
- Never emit a "sync_completed" event before verifying the entire data source was read.
- Never delete destination entries "missing from the batch" if the batch may be incomplete.
- For authorization queries, never keep only the roles seen so far and assume all other groups do not exist.

**Search size/time limits are a data-completeness concern**, not just a Java exception to log.

## 11. Retry Strategy: Do Not Repeat the Same Broad Query

Not every error makes sense to retry.

| Error | Retry Immediately with Same Filter? | Better Handling Approach |
| --- | --- | --- |
| Size limit due to too many entries | Usually **no** | Narrow base/filter, paginate, or request an approved policy change |
| Time limit due to unindexed filter | Usually **no** | Optimize filter/index/scope, reduce result volume |
| Time limit due to transient server load | May consider **bounded** retry | Retry with backoff/jitter, capped attempts, shared deadline |
| Network read/connect timeout | Depends on business operation and safety | Check server health, retry idempotent reads if appropriate |
| ACL denial | **No** | Fix authorized permissions or business logic |
| Invalid search base | **No** | Fix DN/base/referrals |

**Retries must not exceed the API's committed deadline.** If an HTTP request has a 3-second deadline, a search that takes 2.5 seconds and hits a time limit cannot be retried indefinitely within that request.

For **write operations** such as Add/Modify/Delete/Modify DN, timeouts can occur after the server received and applied the request but before the client got the response. Never retry blindly; re-read entry state and design idempotency/compensation. Even though this lesson focuses on **search size/time limits**, keeping this rule in mind prevents applying the same retry policy across all LDAP operations.

## 12. Logging, Metrics, and Error Observability

Search errors should be logged with enough context for investigation without exposing personal data.

### 12.1. Useful Fields

| Field | Example | Notes |
| --- | --- | --- |
| `ldap.operation` | `search` | Bounded set of values |
| `ldap.query.kind` | `people-by-prefix` | Describes filter type, not raw filter |
| `ldap.scope` | `subtree` | Helps spot overly broad queries |
| `ldap.branch` | `people` | Allowlisted business branch |
| `ldap.limit.kind` | `size` / `time` | Distinguishes the two limit errors |
| `ldap.count.limit` | `200` | Configured value, not actual result count |
| `ldap.time.limit.ms` | `2500` | Useful for comparing against p95/p99 |
| `traceId` | Request correlation ID | Do not use as a low-cardinality metric tag |
| `durationMs` | Client-side duration | May include network overhead |

**Do not** place raw LDAP filters, passwords, `uid`, emails, sensitive permission groups, or full DNs arbitrarily into logs or metric labels. Those values have high cardinality and may constitute personal data.

### 12.2. Do Not Confuse Application-Side Metrics with Server Logs

A `TimeLimitExceededException` in the application may involve:

- Slow server-side search execution.
- Overly tight provider/JNDI limit.
- Network/read timeout or unstable connection (which may surface as a different exception).
- Pool exhaustion inflating total HTTP latency even when the search itself is fast.

Therefore, measure **HTTP latency**, **context borrow duration**, **LDAP operation latency**, **result counts**, and **error codes** separately if your observability stack supports it. LDAP server access logs can show operation time, limits, base/filter, and entry counts returned, subject to access control and redaction.

### 12.3. Trend-Based Alerting

A practical dashboard can break down:

```text
ldap_search_requests_total{result="success"}
ldap_search_requests_total{result="size_limit"}
ldap_search_requests_total{result="time_limit"}
ldap_search_duration_seconds (p50/p95/p99)
ldap_pool_wait_duration_seconds
```

These are **illustrative application-defined metric names**, not metrics automatically exported by Spring Data LDAP under those exact names. When error-rate alerts fire, check concurrent schema/index changes, data growth, code releases, and server policy changes.

## 13. Quick Diagnostic Table

| Symptom | Possible Explanation | First Check |
| --- | --- | --- |
| Search always returns exactly 100 entries | Client countLimit 100 or server cap 100 | Check limits and verify if completeness evidence exists |
| Search returns 100 entries, no exception | `ignoreSizeLimitExceededException=true` or server returns success at threshold | Check template setting and test data exceeding the limit |
| `SizeLimitExceededException` catch block never runs | Imported JNDI package by mistake or template ignores it | Check `org.springframework.ldap.*` and ignore flag |
| `TimeLimitExceededException` with `*term*` filter | Query too broad, missing substring index, or server overloaded | Measure filter/base/scope/index |
| Network timeout does not enter time-limit catch | Connect/read timeout is usually a communication/provider exception | Inspect JNDI env and exception cause |
| HTTP deadline is 2s despite 5s query timeLimit | Gateway/application deadline differs from search deadline | Align deadlines consistently |
| `.timeLimit(2)` behaves unexpectedly | Confused milliseconds with seconds | Use `2_000` for 2 seconds |
| Added paging yet still missing results | Not looping cookie, connection changed, or server cap hit | Inspect response cookie/processor and server limits |
| Paging reports total 0 yet returns entries | Total estimate from control may not be supplied by server | Do not rely on `getResultSize()` as an exact count |
| Counting users via `search(...).size()` with count limit | Only counts received entries, not whole directory | Choose proper counting strategy and bounded scope |
| Lost results after user moved OUs | Search base only covers the old branch | Check DN/OU and search scope |
| Search slow after adding connection pool | Pool does not fix filters/indexes or server queries | Measure pool wait time separately from server time |
| API says "no groups" after timeout | Error was swallowed into an empty list | Fail closed and preserve business error |

## 14. Integration Testing Against a Test Directory

For real testing, use a test directory with **enough entries**, ACLs, and limit policies under your control. Never tweak limits on a production LDAP server just to reproduce an error.

### 14.1. Dataset

Create:

```text
dc=example,dc=org
└── ou=people
    ├── uid=person001
    ├── uid=person002
    ├── ...
    └── uid=person500
```

Entries must be valid per `objectClass`/schema, using synthetic data. Two test principals:

- **Directory reader:** read permission only on required fields.
- **Directory test admin:** used to seed data and configure test limits; never used as the API bind account.

### 14.2. Testing Size Limits

1. Ensure **more than 10 entries** match a known filter.
2. Call search with `countLimit(10)` on a template configured with `setIgnoreSizeLimitExceededException(false)`.
3. Observe whether the directory/JNDI **throws a limit error**; some implementations may stop cleanly at the client-requested cap.
4. When the error is signaled, verify the application catches **Spring LDAP SizeLimitExceededException** and translates it into an "incomplete result" error.
5. Configure a separate template with **ignore=true** in the test environment to observe the difference; never treat its returned list as complete.
6. Remove client count limit while setting a server administrative cap in the **test directory**, and verify the response/result code and ability to detect truncated results.
7. Test a query returning exactly 10 entries: getting 10 elements with limit=10 **must not be used to infer** that an 11th entry does not exist in the directory.

### 14.3. Testing Time Limits

1. Choose a filter/search base broad enough to reproduce a slow query in the test directory.
2. Set `timeLimit(...)` small yet reasonable for the provider, such as `1_000` ms; do not expect an ultra-fast environment to reliably trigger an exception.
3. If the server cannot reproduce it naturally, use a **test time-cap policy** or controlled directory testing mechanism, never production data.
4. Verify the exception is translated to **Spring LDAP TimeLimitExceededException** where supported by the execution path; distinguish it from JNDI/communication timeouts.
5. Optimize filter, index, and search base, and re-measure p50/p95 to verify the fix rather than simply raising the time limit.
6. Test `java.naming.ldap.read.timeout` to observe how transport errors differ from `TimeLimitExceededException`.

### 14.4. Business-Scenario Tests

| Test Case | Expected Outcome |
| --- | --- |
| Search exact indexed `uid` | Completes, returns accurate entry |
| Broad search exceeding limit | Never reports "complete" without proof |
| Search timeout | Returns classified error, not 0 people |
| Truly no matching results | Returns empty list **because search completed** |
| User lacks read permissions | Never infers "does not exist" on ACL denial |
| Computing authorization groups | Never grants/denies based on an incomplete group list |
| Multi-page sync | Marks complete only when cookie indicates no more pages |
| Failure on page three | Preserves checkpoint and partial state; does not wipe destination data |
| Connection loss after search+write | Does not blindly retry write operations |
| Logging/tracing | Contains no passwords, personal DNs, or sensitive raw filters |

### 14.5. Testing Directly with ldapsearch

Against a test directory with read permission, you can use OpenLDAP's `ldapsearch`:

```bash
ldapsearch -x \
  -H "ldaps://directory.example.org:636" \
  -D "uid=directory-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  -z 10 -l 1 \
  "(objectClass=inetOrgPerson)" dn uid
```

In standard `ldapsearch`, `-z 10` sets a size limit of 10 entries, while `-l 1` sets a time limit of 1 second. **This is not the millisecond unit used by `LdapQueryBuilder.timeLimit(...)`.** `-W` prompts interactively for the password instead of putting it on the command line.

Limit flags do not guarantee every server emits result code 3/4 in every test; inspect stderr, the result code, and server access logs. In real environments, always use a fully verified TLS connection.

## 15. Self-Study Questions

**Question 1.** An LDAP search returns 100 users when `countLimit=100`. Can you conclude the directory has only 100 users?

*Suggested answer:* **No.** More entries may exist. You need a reliable completeness signal, a narrower filter, or pagination run to completion.

**Question 2.** Which LDAP result code corresponds to `SizeLimitExceededException`, and how does it differ from `TimeLimitExceededException`?

*Suggested answer:* Size is **4**, capping entry count; time is **3**, capping execution duration. Both can occur after some entries have already been transmitted.

**Question 3.** Why might `catch (javax.naming.SizeLimitExceededException ex)` fail to catch errors from `LdapTemplate.search(...)`?

*Suggested answer:* `LdapTemplate` usually translates JNDI exceptions into the runtime exception **`org.springframework.ldap.SizeLimitExceededException`**; moreover, by default it may **ignore size-limit exceptions**.

**Question 4.** Per Javadoc, what is the default of `LdapTemplate.setIgnoreSizeLimitExceededException(...)`? What is the risk?

*Suggested answer:* **`true`**. Searches may return the received entries without throwing a size-limit error to the caller; business logic needing full data may mistake the list for complete.

**Question 5.** Does `timeLimit(2_500)` mean 2,500 seconds or 2.5 seconds?

*Suggested answer:* **2.5 seconds**, because Spring/JNDI APIs use milliseconds; the LDAP SearchRequest on the wire uses seconds.

**Question 6.** Should you catch `TimeLimitExceededException` and return `List.of()` in an authorization calculation function?

*Suggested answer:* **No.** An empty list after a completed search means something different from an incomplete search error. You must fail closed and preserve the error reason.

**Question 7.** A filter `(cn=*an*)` repeatedly times out. Is raising the time limit to 60 seconds an optimal fix?

*Suggested answer:* Not yet. Check substring indexes, selectivity, base/scope, and server load; raising the time limit does not eliminate the full scan.

**Question 8.** Is `java.naming.ldap.read.timeout` equivalent to `SearchControls.setTimeLimit(...)`?

*Suggested answer:* **No.** Read timeout is the provider's I/O wait limit, while search time limit governs search execution; the resulting exceptions can differ.

**Question 9.** Does RFC 2696 paged results automatically provide a consistent snapshot if LDAP data is changing?

*Suggested answer:* Not guaranteed. Check the directory's policies and capabilities. Paging merely structures retrieval by pages and cookies; it does not implicitly lock the entire dataset.

**Question 10.** If an LDAP sync processes 3 pages and page 4 throws `TimeLimitExceededException`, should it emit a "sync_complete" event?

*Suggested answer:* No. Mark it **partial/failed**, save processed state, and only complete once all required data has been read and verified.

## 16. Key Takeaways

- **`SizeLimitExceededException`** and **`TimeLimitExceededException`** both report an **incomplete search due to a limit**, but one limits **entry count** and the other limits **duration**.
- Per RFC 4511, the corresponding result codes are **4** (size) and **3** (time).
- In JNDI, these are **checked exceptions** in `javax.naming`; in Spring LDAP, they are **runtime exceptions** in `org.springframework.ldap`.
- `countLimit` measures **entries**, Spring/JNDI `timeLimit` measures **milliseconds**, while LDAP SearchRequest time limits on the protocol use **seconds**.
- **`LdapTemplate` ignores `SizeLimitExceededException` by default per Javadoc**; if you need to detect incomplete results, review `setIgnoreSizeLimitExceededException(false)` and verify against the server.
- Never equate a bounded result with a complete result set; a list of N items when limit=N **does not prove** no more entries exist.
- **Do not catch and return empty** for business logic requiring complete data or access decisions. Preserve classified errors and fail closed if completeness cannot be verified.
- When reading many entries, use **appropriate filters/indexes/base + RFC 2696 paging + verified cookie exhaustion**; paging does not automatically bypass all server caps and does not guarantee a snapshot.
- Search time limit, connect/read timeout, pool wait, and HTTP deadline are **different limits**; measure each layer before tuning.

**Official references:**

- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `SearchRequest`, codes `timeLimitExceeded (3)` and `sizeLimitExceeded (4)`.
- [Spring LDAP Javadoc — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `setIgnoreSizeLimitExceededException`, default `true`, `setDefaultCountLimit`, and `setDefaultTimeLimit`.
- [Spring LDAP Javadoc — SizeLimitExceededException](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/SizeLimitExceededException.html): Spring LDAP runtime exception.
- [Spring LDAP Javadoc — TimeLimitExceededException](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/TimeLimitExceededException.html): Spring LDAP runtime exception.
- [Spring LDAP Reference — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `base`, `searchScope`, `countLimit`, and `timeLimit`.
- [Spring LDAP Javadoc — LdapQueryBuilder](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html): fluent search builder and filter escaping.
- [Spring LDAP Reference — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): paging with `DirContextProcessor` and `SingleContextSource`.
- [RFC 2696 — Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696): page cookie, page size, and response control.
- [Oracle JNDI Tutorial — Search Time Limits](https://docs.oracle.com/javase/tutorial/jndi/ops/timelimit.html): `SearchControls.setTimeLimit` in milliseconds.
- [Java API — SearchControls](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/SearchControls.html): `setCountLimit`, `setTimeLimit`, and scope.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repositories and LDAP operations via entities.
