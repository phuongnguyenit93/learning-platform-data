# Truncated Results Due to Limits, Referrals, or Bad Paging Cookies

## Learning Objectives

After this lesson, you can:

1. Distinguish a **truly complete** result set from results truncated by client limits, LDAP server limits, or unhandled referrals.
2. Recognize common LDAP result codes: `timeLimitExceeded (3)`, `sizeLimitExceeded (4)`, `referral (10)`, and `adminLimitExceeded (11)`.
3. Explain the difference between `SearchResultReference`, referral error responses, and `PartialResultException` in JNDI.
4. Choose a referral policy (`follow`, `ignore`, or `throw`) suited to topology, ACLs, and completeness requirements.
5. Use the **RFC 2696 Paged Results Control** properly: keep the search request unchanged, pass the latest cookie, and continue until the cookie is empty.
6. Use `PagedResultsControlExchangeDirContextProcessor` and `SingleContextSource` in Spring LDAP to maintain the same connection across pages.
7. Configure `LdapTemplate` so truncated results are never silently treated as complete.
8. Diagnose issues across search base, scope, filter, limits, referral URLs, controls, cookies, endpoints, and read permissions.
9. Write integration tests for size/time limits, referrals, paging, expired cookies, replicas, and data changing mid-paging.

This lesson belongs to the **Diagnostics** chapter of the `SPRING_DATA_LDAP` module. Java applications access LDAP directories via Spring Data LDAP repositories, map hierarchical entries to Java objects, and work with DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and directory testing. When a query returns fewer entries than expected, determine whether it reflects real business data or an incomplete search.

## 1. "Search Returned a List" Does Not Mean All Data Was Retrieved

Suppose an application searches all users under:

```text
ou=people,dc=example,dc=org
```

with the filter:

```text
(objectClass=inetOrgPerson)
```

The application receives 1,000 entries with no exception. That could mean:

- The directory truly contains only 1,000 matching entries.
- The client requested a limit of 1,000 entries.
- The server caps a single search at 1,000 entries.
- The server returned only the first page because the client did not continue with the cookie.
- The search ignored a referral to another partition/server.
- The search hit its time limit and remaining results were omitted.
- Search base/scope/filter failed to cover the data the developer expected.

Therefore, **the number of returned entries alone never proves completeness**.

### 1.1. Three Concepts to Keep Separate

| Concept | Meaning | Example |
| --- | --- | --- |
| Single search result | Entries returned by the server in one execution | 1,000 entries on the first page |
| Complete query result | All matching entries within scope at query time, per server semantics | All users in readable branches |
| Complete multi-partition result | All matching entries across naming contexts covered by referrals/chaining | Users spread across multiple domain controllers / LDAP servers |

A search can succeed at the protocol level yet still miss partitions if the client does not follow referrals. A page can return fewer entries than the page size while another page remains. A result can be cut off by a size limit even when the app receives many entries.

### 1.2. An LDAP Result Stream May Include Entries, References, and Done

LDAP Search does not return just a plain list of entries. On the wire, the server can send:

- `SearchResultEntry`: a matching entry.
- `SearchResultReference`: a continuation reference indicating where to continue searching.
- `SearchResultDone`: the terminal message carrying the result code and metadata.

`SearchResultReference` messages can arrive interleaved with entries during a single search. Counting `SearchResultEntry` items from the initial server while ignoring references yields a list that is **complete only within that partition**.

```mermaid
sequenceDiagram
    participant C as LDAP client
    participant A as Directory A
    participant B as Directory B
    C->>A: Search ou=people
    A-->>C: SearchResultEntry An
    A-->>C: SearchResultEntry Lan
    A-->>C: SearchResultReference -> Directory B
    A-->>C: SearchResultDone
    Note over C: Without handling references, results may miss partition B
    C->>B: Follow referral if configured
    B-->>C: SearchResultEntry Mai
    B-->>C: SearchResultDone
```

This is a conceptual diagram. Servers and JNDI providers may chase referrals automatically, raise exceptions, or ignore them depending on policy.

## 2. Recognizing LDAP Search Limits

LDAP enforces limits at multiple layers. Never look solely at `pageSize` and assume the server is capping entries there.

### 2.1. Common Result Codes

| Result Code | LDAP Name | Diagnostic Meaning | Typical JNDI Exception |
| --- | --- | --- | --- |
| 0 | `success` | Operation completed successfully | None |
| 3 | `timeLimitExceeded` | Allowed search time exceeded | `TimeLimitExceededException` |
| 4 | `sizeLimitExceeded` | Allowed entry count exceeded | `SizeLimitExceededException` |
| 9 | `partialResults` | Results are only partial | `PartialResultException` in corresponding cases |
| 10 | `referral` | Server instructs client to follow referral | `ReferralException` or provider policy handling |
| 11 | `adminLimitExceeded` | Server administrative limit exceeded | `LimitExceededException` |
| 12 | `unavailableCriticalExtension` | Server does not support a critical control/extension | `OperationNotSupportedException` |

The JNDI provider maps result codes to `NamingException` subclasses. Depending on provider and policy, referrals may be followed automatically, ignored, or thrown as exceptions. Never rely solely on the top-level exception class name; record the underlying LDAP result code/cause and referral state.

### 2.2. Client-Requested Limits

JNDI `SearchControls` has two key limit properties:

- `countLimit`: maximum entries the client requests in one search.
- `timeLimit`: maximum time the client allows for the search, in **milliseconds**.

Example:

```java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setCountLimit(500);
controls.setTimeLimit(10_000);
controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});
```

In this example, the client requests at most 500 entries and a 10-second timeout. When exceeded, results are truncated and the provider may throw an exception.

To impose no client-side limit:

```java
controls.setCountLimit(0);
controls.setTimeLimit(0);
```

Setting `0` means no limit is requested via `SearchControls`. **It does not disable limits enforced by the LDAP server.**

### 2.3. `LdapTemplate` Default Limits

`LdapTemplate` also defines default limit settings:

| Property | Default Value | Meaning |
| --- | --- | --- |
| `defaultCountLimit` | 0 | No default count limit imposed by template |
| `defaultTimeLimit` | 0 | No default time limit imposed by template |
| `ignorePartialResultException` | false | Does not silently ignore PartialResultException |
| `ignoreSizeLimitExceededException` | **true** | Ignores SizeLimitExceededException in searches by default |

The last row is critical: if an application expects **complete results** while `ignoreSizeLimitExceededException` remains true, the returned list may be only the partial slice received before the server hit its limit.

For tasks requiring complete data, configure explicitly:

```java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.ContextSource;

public LdapTemplate createCompleteSearchTemplate(
        ContextSource contextSource) {

    LdapTemplate template = new LdapTemplate(contextSource);

    // Do not turn size-limit truncated results into a normal list.
    template.setIgnoreSizeLimitExceededException(false);

    // Do not silently ignore partial results with unhandled referrals.
    template.setIgnorePartialResultException(false);

    return template;
}
```

This illustrates configuring an application-created `LdapTemplate`. If Spring Boot/your app already provides a bean, configure the exact bean actually injected into repositories/services; avoid creating a separate template while queries continue calling the old bean.

`ignoreSizeLimitExceededException` may be enabled intentionally when a client **deliberately** caps results, such as a preview UI. In that case, the API should signal that results may be truncated; never apply the same semantics to exports, syncs, or audits requiring full data.

### 2.4. Server Limits Can Be Lower Than Client Limits

Servers often apply limits by:

- Bind identity or caller privilege group.
- Naming context/backend.
- Global or per-database configuration.
- Operation type and server load.
- Search filter, indexes, and processing cost.
- Product policies (such as page size limits or total paged-search entry limits).

For example, OpenLDAP distinguishes page limit `size.pr` from total paged-search limit `size.prtotal`. Therefore, **enabling paged results does not automatically bypass total limits**. If `size.prtotal` is exceeded, the client must still handle limit-truncated results per server config.

For Active Directory, inspect policies such as `MaxPageSize` and domain controller query limits. Never apply OpenLDAP configuration assumptions directly to AD or other LDAP appliances.

### 2.5. Optimize Queries Before Raising Limits

Before asking an administrator to raise limits, eliminate unnecessary work:

1. **Narrow the base DN:** search the exact OU/naming context.
2. **Pick the right scope:** `OBJECT`, `ONELEVEL`, or `SUBTREE`.
3. **Use specific filters:** avoid overly broad filters like `(objectClass=*)` when only users are needed.
4. **Return only needed attributes:** omit attributes you do not consume.
5. **Check indexes:** especially on attributes used in filters.
6. **Use paging:** when supported by the server and reading many entries.
7. **Use streaming/batch processing:** avoid holding huge result sets on the heap.
8. **Check ACLs:** searches can be narrowed by entry/attribute visibility permissions rather than size limits.

## 3. Distinguishing Referrals from Partial Results

A referral is an LDAP mechanism indicating the client may need to contact another server/partition to complete the query.

### 3.1. Referral Errors vs. Continuation References

Distinguish two forms:

| Form | Description | How It Appears |
| --- | --- | --- |
| Referral result code 10 | Operation finishes with referral result | `SearchResultDone` carries result code `referral` and referral URIs |
| SearchResultReference | Search returns continuation reference to where more entries live | Can appear interleaved with SearchResultEntry items |

The JNDI provider handles both referral errors and continuation references via the `java.naming.referral` property.

A `PartialResultException` signals that only partial results were obtained. It **is not always synonymous** with a valid followable referral URL; JNDI can also throw it when a partial result code provides no usable referral.

### 3.2. Three JNDI Referral Modes

JNDI uses the property:

```text
java.naming.referral
```

Values:

| Value | Behavior | When to Consider |
| --- | --- | --- |
| `ignore` | Do not follow referrals; may skip references or throw PartialResultException depending on server/provider | Only when scope is strictly bounded and ignoring referrals is acceptable |
| `follow` | Provider follows referrals automatically | When topology, DNS, TLS, and credentials to target servers are securely configured |
| `throw` | Throws `ReferralException` so application decides whether to follow or skip | When referral target validation, auditing, or per-partition policy is required |

JNDI defaults to `ignore` if unconfigured.

### 3.3. Configuring Referrals in Spring LDAP

`AbstractContextSource` exposes `setReferral`. Example:

```java
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource contextSource = new LdapContextSource();
contextSource.setUrl("ldaps://ldap-root.example.org:636");
contextSource.setBase("dc=example,dc=org");
contextSource.setUserDn("uid=ldap-reader,ou=service,dc=example,dc=org");
contextSource.setPassword(readSecret("LDAP_BIND_PASSWORD"));

// Only enable follow once referral targets and trust are verified.
contextSource.setReferral("follow");

contextSource.afterPropertiesSet();
```

Inside a Spring bean container, lifecycle callbacks normally invoke `afterPropertiesSet()` automatically. This example calls it directly to show manual setup.

Setting `follow` does not guarantee referrals will succeed. The client still needs DNS, network reachability, valid TLS certificates, ACLs on the target, referral hop limits, and no referral loops.

### 3.4. Following Referrals Carries Credential and Trust Boundary Risks

A referral can point to a different hostname/port. If a client automatically follows an untrusted referral, it may connect to an unexpected server.

Before enabling `follow` in sensitive environments:

1. Allowlist hostnames/domains permitted as referral targets.
2. Accept only endpoints presenting valid TLS certificates.
3. Verify which credentials are sent to referral targets; never assume bind credentials forward safely in every scenario.
4. Never disable hostname verification or certificate validation to "make referrals work".
5. Bound referral hop count/depth to prevent loops.
6. Audit targets and outcomes without logging credentials or URLs containing sensitive data.

### 3.5. Handling Manually with `ReferralException`

When configured as `throw`, JNDI throws `ReferralException`. The application can inspect referral info, obtain the referred context, and re-run the operation with identical parameters.

Sketch:

```java
import javax.naming.ReferralException;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;

try {
    searchInitialDirectory();
} catch (ReferralException referral) {
    Object referralInfo = referral.getReferralInfo();

    if (isTrustedReferral(referralInfo)) {
        DirContext referredContext =
            (DirContext) referral.getReferralContext();

        searchReferredDirectory(referredContext);
    } else {
        boolean moreReferrals = referral.skipReferral();
        markSearchAsPartial();

        if (moreReferrals) {
            DirContext nextReferralContext =
                (DirContext) referral.getReferralContext();
            processRemainingReferrals(nextReferralContext);
        }
    }
} catch (NamingException failure) {
    throw failure;
}
```

This is **pseudocode**, not a complete implementation for multiple referrals within one enumeration. When using enumeration-returning APIs like `DirContext.search`, the `try/catch` block must wrap both the initial search call and the enumeration iteration loop, because `ReferralException` can be thrown while iterating results. After `skipReferral()`, if more referrals remain, call `getReferralContext()` to advance to the next referral and continue in the outer loop. Preserve search parameters, manage contexts, and close resources properly.

If a referral is skipped, the outcome status must be **PARTIAL** or equivalent—never return a list as though the whole directory were scanned.

### 3.6. Specific Warning for Active Directory and `PartialResultException`

Current `LdapTemplate` API documentation notes that Active Directory has cases where referrals are not processed automatically as JNDI expects, causing searches to throw `PartialResultException`.

Spring LDAP allows:

```java
ldapTemplate.setIgnorePartialResultException(true);
```

This can serve as a workaround in certain AD environments, yet **it does not prove referrals were followed or all data was collected**. Ignoring the exception can leave the app receiving entries only from the initial server; Spring also notes there is no simple programmatic callback telling you `PartialResultException` was ignored aside from logging.

Use this setting only when topology is thoroughly understood, emit dedicated metrics/logs for partial results, and add secondary verification.

## 4. Paging with the RFC 2696 Paged Results Control

When a directory holds many entries, server-side paging lets the client retrieve data page by page instead of requesting everything at once.

RFC 2696 defines the Paged Results Control with OID:

```text
1.2.840.113556.1.4.319
```

The request control carries `size` (desired entries per page) and `cookie` (opaque server token to resume the search).

### 4.1. How It Works

```mermaid
sequenceDiagram
    participant C as Client
    participant S as LDAP server
    C->>S: Search + pageSize=500 + empty cookie
    S-->>C: 500 entries + cookie A
    C->>S: Same search + pageSize=500 + cookie A
    S-->>C: 500 entries + cookie B
    C->>S: Same search + pageSize=500 + cookie B
    S-->>C: 120 entries + empty cookie
    Note over C: Empty cookie = no more pages left
```

The server may return fewer entries than the page size while still returning a non-empty cookie. The client must continue based on the **cookie**, not on whether the current page returned all 500 entries.

### 4.2. The Cookie Is an Opaque Token

RFC 2696 requires clients to treat the cookie as an **opaque structure**:

- Never decode or fabricate a cookie.
- Never increment/decrement bytes or alter its contents.
- Use only the latest cookie returned by the most recent response.
- Never reuse an older cookie.
- Once the cookie is empty, the paging sequence is finished; prior cookies are invalid.
- Cookies may be tied to internal server state, a specific connection, or implementation internals.

Never pass one search's cookie into a different search, even if the two queries appear identical.

### 4.3. Search Parameters Must Stay Identical

Per RFC 2696, subsequent requests must keep all values identical to the initial request, except `messageID`, `cookie`, and optionally `pageSize`.

Search parameters to keep consistent:

| Component | Example | Requirement |
| --- | --- | --- |
| Base DN | `ou=people,dc=example,dc=org` | Keep unchanged |
| Scope | `SUBTREE` | Keep unchanged |
| Filter | `(objectClass=inetOrgPerson)` | Keep unchanged |
| Dereference policy | `never/always` | Keep unchanged |
| Size/time limit | Search request limits | Keep unchanged |
| Attributes | `uid,cn,mail` | Keep unchanged |
| Types only | true/false | Keep unchanged |
| Other controls | Sort/authorization control | Preserve semantics and required order |
| Page cookie | Latest response cookie | Replace with latest cookie |
| Page size | 500 | May be adjusted per RFC and server |

Changing base, filter, scope, or attribute list between pages can cause the server to reject the cookie or return unintended results.

### 4.4. Empty Cookie Signals Completion; Result Size Is Only an Estimate

The server may return an estimated total entry count, yet the RFC permits returning `0` when no estimate is provided.

Therefore, never use the estimate to decide you have all data; never stop when a page returns fewer entries than page size; stop only when the response cookie is empty/null per your API. If no response control is returned or the server ignores the control, verify paging capability—never assume a single page represents all data.

### 4.5. Servers May Not Support Paged Results

When the client sends the control:

- If the control is marked **critical** and unsupported, the server returns `unavailableCriticalExtension` (12).
- If non-critical, the server may ignore the control per RFC; the client risks receiving only an unpaged search.
- The server may enforce its own page size or total entry limits.
- The server may require connection affinity or session affinity for the cookie.

Test capability on your exact server product and version. Never assume every LDAP server supports RFC 2696 identically.

### 4.6. Paging Does Not Provide Snapshot Isolation

RFC 2696 controls result delivery rate; it is **not** a full snapshot or versioned result-set mechanism.

If entries are added, deleted, or modified while the client iterates across pages, results may be affected depending on server implementation. RFC 2696 guarantees neither snapshot isolation nor a global watermark.

If you need a consistent export for auditing or synchronization, use directory-specific snapshot/change-tracking mechanisms, freeze writes during export, or design reconciliation using stable IDs and watermarks.

## 5. Using Paged Results in Spring LDAP

Spring LDAP supports request/response controls via `DirContextProcessor`. In Spring LDAP 4.1+, use `PagedResultsControlExchangeDirContextProcessor`. This class manages the Paged Results Control and exposes `hasMore()` to indicate whether additional pages remain.

### 5.1. Same Connection Across All Pages

A common pitfall is that `LdapTemplate` normally acquires and closes a context per call. RFC 2696 cookies may require the **same underlying LDAP connection** across the entire page sequence.

Spring LDAP recommends `SingleContextSource` or `ContextSourceTransactionManager` with `TransactionAwareContextSourceProxy` to pin the context.

Never instantiate a new processor per page. Use **one processor for the entire search sequence**, executing every page on the same context.

### 5.2. Example Fetching All UIDs Page by Page

Assume `contextSource` is an `LdapContextSource` (`LdapContext` is required for LDAPv3 controls):

```java
import java.util.ArrayList;
import java.util.List;

import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.LdapOperationsCallback;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.ldap.core.support.SingleContextSource;

public final class PagedPeopleSearch {

    private static final int PAGE_SIZE = 500;

    private final LdapContextSource contextSource;

    public PagedPeopleSearch(LdapContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public List<String> findAllUserIds() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setCountLimit(0);
        controls.setTimeLimit(10_000);
        controls.setReturningAttributes(new String[] {"uid"});

        PagedResultsControlExchangeDirContextProcessor processor =
            new PagedResultsControlExchangeDirContextProcessor(PAGE_SIZE);

        return SingleContextSource.doWithSingleContext(
            contextSource,
            new LdapOperationsCallback<List<String>>() {
                @Override
                public List<String> doWithLdapOperations(
                        LdapOperations operations) {

                    List<String> allUserIds = new ArrayList<>();

                    do {
                        List<String> page = operations.search(
                            "ou=people",
                            "(&(objectClass=inetOrgPerson)(uid=*))",
                            controls,
                            (AttributesMapper<String>) attributes ->
                                (String) attributes.get("uid").get(),
                            processor
                        );

                        allUserIds.addAll(page);
                    } while (processor.hasMore());

                    return allUserIds;
                }
            }
        );
    }
}
```

Explanation:

1. `PAGE_SIZE` specifies the desired entry count per page.
2. `SearchControls.SUBTREE_SCOPE` searches within the people branch and child OUs.
3. `countLimit(0)` sets no client-side count cap; the server may still enforce its own.
4. `timeLimit(10_000)` requests a 10-second limit per search/page; tune according to SLAs and server behavior. If an overall deadline across the entire paging sequence is needed, enforce an application-level deadline as well.
5. The processor captures the response cookie and prepares the control for the next page.
6. `SingleContextSource.doWithSingleContext` holds the same connection across all pages.
7. The loop terminates when `processor.hasMore()` returns false, meaning no continuation cookie remains per the API.

**Note:** This example accumulates all UIDs in a `List` for illustration. If the directory holds millions of entries, process each page in batches or stream to a sink rather than holding everything in heap.

### 5.3. The Processor Must Be Reused Across the Sequence

Do not do this:

```java
// WRONG: creating a new processor per iteration loses cookie state.
while (morePages) {
    PagedResultsControlExchangeDirContextProcessor processor =
        new PagedResultsControlExchangeDirContextProcessor(500);

    // search...
}
```

The right pattern is creating one processor before the loop and passing the same instance to each search on the same connection.

### 5.4. Avoid Deprecated `PagedResultsDirContextProcessor` in New Code

Older examples use `PagedResultsDirContextProcessor` or `PagedResultsCookie`. In current Spring LDAP, this older API is deprecated in favor of `PagedResultsControlExchangeDirContextProcessor`.

If a project runs Spring LDAP 3.x or an older branch, check the API reference for your exact installed version; do not copy 4.1+ classes into a project lacking the matching artifact.

### 5.5. Adjusting Page Size Across Requests

You may adjust page size between requests per RFC, while keeping all other search parameters unchanged. Choose page size based on server max limits, entry size, memory, network timeouts, connection hold time, and concurrent workers running paged searches.

Larger page sizes are not automatically faster. Oversized pages increase latency, heap usage, and timeout risk; tiny pages increase round-trips.

## 6. Bad, Stale, or Cross-Connection Cookies

### 6.1. Common Causes

| Symptom | Cause |
| --- | --- |
| First page has results, subsequent pages repeat page 1 | Cookie not updated or processor re-instantiated |
| Server reports invalid cookie | Stale cookie, cookie from another search, or expired server state |
| Switching connections breaks paging | Server binds cookies to the underlying connection/session |
| Filter changed between pages | Search request no longer matches original request |
| Base/scope changed | Cookie no longer matches the search |
| Using cookie from two pages ago | RFC requires the latest cookie |
| Page returns fewer entries and client stops | Client checked entry count instead of cookie |
| Page returns 0 entries with cookie still present | Client stopped prematurely; must continue while cookie remains |
| Response control missing | Server unsupported/ignored control or client failed to read response |
| Server restarted mid-paging | Server-side cookie state may be lost |
| Two workers share one cookie | Page sequences collide or cookie consumed twice |
| Referral to another server | Cookie from initial server is invalid on target server |

### 6.2. Cookies Are Not Stateless Cursors to Persist Indefinitely

Never extract a response cookie to store long-term in a database, share across workers, send to external clients, or reuse after the paging sequence ends.

A cookie is a server-generated opaque token tied to server state and lifecycle. When the client disconnects, the server restarts, or the sequence expires, old cookies stop working.

If a web API needs a "Next page" button, never serialize the raw LDAP cookie to the client and open a fresh LDAP connection on the next HTTP request. Use a server-side cursor/session holding the pinned context/connection or another directory-appropriate pagination design. Treat cookies as internal state; never log or expose them casually.

### 6.3. Abandoning an Incomplete Paged Search

RFC 2696 describes abandoning a paging sequence by sending a paged-results request with page size 0 and the latest cookie. Exact behavior varies by server/provider.

In Spring applications using the processor, prefer managing lifecycle via Spring LDAP APIs instead of manipulating cookie bytes manually. If a worker aborts mid-sequence, close the context/connection properly and never reuse the old processor or cookie.

## 7. Referrals and Paging Occurring Together

A directory may return `SearchResultReference` entries while the client is also using the Paged Results Control.

These are two separate mechanisms:

- **Referral:** indicates where else to query for additional results.
- **Paging:** splits one search's results into pages.

Never assume a single cookie covers every referred server. Each referral target can have its own policies, paging support, page sizes, and cookie state.

### 7.1. Diagnosing When Only One OU/Domain Is Missing

If results omit one OU or domain:

1. Determine whether that OU lives on the same server/naming context or is referred to another server.
2. Inspect `SearchResultReference` or referral URLs.
3. Check `java.naming.referral`/`setReferral`.
4. Verify the referral target is reachable and has valid TLS.
5. Verify the bind account has permissions on the target.
6. If the target also pages results, track controls/cookies per server.
7. Never mix cookies from the origin server with cookies from a referral server.

### 7.2. Never Treat `ignore` Referral as Paging

If a client uses `PagedResultsControl` properly yet sets referral policy to `ignore`, it still misses other partitions. Conversely, enabling `follow` does not automatically page large result sets on every referral target.

For complete results, verify **both dimensions**: paging completes on every required server, and referral scope is fully covered.

## 8. Step-by-Step Diagnostics

When someone reports "search is missing results", follow this order so limits are not mistaken for missing data.

### Step 1: Record the Search Definition

| Property | Example |
| --- | --- |
| LDAP endpoint | `ldaps://ldap.example.org:636` |
| Bind identity | Service account with sensitive identity masked in logs |
| Base DN | `ou=people,dc=example,dc=org` |
| Scope | `SUBTREE` |
| Filter | `(objectClass=inetOrgPerson)` |
| Returning attributes | `uid,cn,mail` |
| Client count limit | `0` or explicit value |
| Client time limit | `10,000 ms` |
| Server limit | Global/per-user/per-OU if known |
| Referral policy | `follow`, `ignore`, or `throw` |
| Paging | Enabled/disabled, page size |
| Page sequence | Page count, cookie present vs. empty |
| Outcome | Entry count, result code, elapsed time |

Never write passwords, cookies, raw filters containing PII, or full user DNs into production logs without proper justification and authorization.

### Step 2: Verify Search Base and Scope

Inspect base DN, `ContextSource` base, `OBJECT`/`ONELEVEL`/`SUBTREE` scope, and referral boundaries. A wrong scope returns fewer results without throwing any exception.

### Step 3: Verify Filter and Attributes

Inspect `objectClass`, attributes, matching rules, filter escaping, returning attributes, and ACLs. A search returning the right entry count while the mapper misses fields is an attribute/ACL issue, not paging.

### Step 4: Inspect Client and Server Limits

- What is `SearchControls.countLimit` set to?
- What is `SearchControls.timeLimit` set to?
- Is `LdapTemplate.ignoreSizeLimitExceededException` still true?
- Is the LDAP result code 3, 4, or 11?
- Does the server enforce per-bind-identity or per-database limits?
- Is there an overall size limit on paged results?

If the server hits a limit, optimize the query or coordinate with the administrator; never raise limits indiscriminately.

### Step 5: Inspect Referrals

Check referral policy, `PartialResultException`, referral URLs, target DNS/network/TLS/ACLs, referral loops, and referral hop limits.

### Step 6: Inspect Paging

Verify server support for OID `1.2.840.113556.1.4.319`, request/response controls, processor reuse, connection continuity, latest cookie usage, and invariant search parameters.

### Step 7: Cross-Check with an Independent Tool

Use `ldapsearch` or another LDAP client supporting paged results/referrals to compare. Match bind identity, base, scope, filter, and server endpoint.

## 9. Verifying with `ldapsearch`

### 9.1. Standard Search with Explicit Limits

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  -s sub -z 1000 -l 10 \
  "(objectClass=inetOrgPerson)" uid cn
```

In the OpenLDAP CLI, `-z` sets the client size limit, `-l` sets the time limit in seconds, and `-s sub` requests subtree scope.

### 9.2. Testing Paged Results

OpenLDAP `ldapsearch` supports RFC 2696 via `-E pr=<size>/noprompt`:

```bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "uid=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  -s sub -E pr=500/noprompt \
  "(objectClass=inetOrgPerson)" uid cn
```

This requests page size 500 and instructs the client to fetch all pages without interactive prompts. Extension syntax varies across client versions/vendors; consult your installed version's man page.

**Paged controls do not bypass total administrative limits** on the server. If the server enforces `size.prtotal` or an equivalent limit, results are still truncated despite paging.

### 9.3. Testing Referrals

In OpenLDAP CLI, referral chasing can be tested using your client version's supported option (typically `-C`). Before running, verify referral targets, certificates, and permissions; never chase referrals from untrusted sources.

## 10. Integration Testing

Mocking `LdapTemplate` cannot verify whether the server actually emits paging controls, referrals, or result codes. Use a test LDAP server configured with realistic limits and referrals.

### 10.1. Data Fixture

Create a branch with many test users:

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=user0001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: user0001
cn: User 0001
sn: 0001

dn: uid=user0002,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: user0002
cn: User 0002
sn: 0002

dn: uid=user0003,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: user0003
cn: User 0003
sn: 0003
```

In real integration tests, generate enough entries to exceed both page size and test limits. You do not need to hardcode thousands of LDIF blocks in source; generate fixtures via a test helper using synthetic data.

### 10.2. Test Matrix

| Scenario | How to Reproduce | Expected Outcome |
| --- | --- | --- |
| Below size limit | Seed 100, limit 500 | Search completes |
| Exceeds client count limit | Seed 600, countLimit 500 | Exception/partial per config; never marked complete |
| Exceeds server size limit | Configure server limit lower than result count | Result code 4 or product-equivalent behavior |
| Exceeds time limit | Slow query or short server time limit | Result code 3 / matching exception |
| Admin limit | Configure server operation limit | Result code 11 or server error message |
| Single page | Total entries smaller than page size | Empty cookie, stops cleanly |
| Multiple pages | Total entries larger than page size | Reads all pages |
| Partial final page | Final page has fewer entries than page size | Reads final page and stops on empty cookie |
| Unsupported control | Server lacking RFC 2696 support | Critical extension error or ignored per criticality |
| Stale cookie | Reuse cookie from prior response | Fails to continue sequence normally |
| Filter changed mid-paging | Alter filter while passing old cookie | Client must not do this |
| Connection switched | Acquire fresh connection per page | Verify server rejects or loses sequence |
| Ignored referral | Search returns continuation reference | Partial results or missing partition per policy |
| Followed referral | Reachable, trusted target | Entries from target collected |
| Referral target TLS failure | Target presents invalid cert | Client rejects connection |
| Referral loop | Circular referral config | Stopped by referral hop limit/policy |
| AD PartialResultException | Topology with referrals | Recorded as partial; never assumed complete |
| Differing ACLs | Bind account can read only one OU | Do not conclude other OUs are empty |
| Changes during paging | Add/delete entries between pages | Observe server semantics; never assume snapshot |
| Server restart | Restart between pages | Cookie expires; handle sequence restart |
| Two workers using cookie | Share same cookie across threads | Tests must prevent sharing sequences |
| Paged search total limit | Low OpenLDAP `size.prtotal` | Paging terminates at total limit |

### 10.3. Verifying Completeness Against an Expected ID Set

If the fixture contains `user0001` through `user1200`, construct the expected set independently and compare:

```java
Set<String> expected = generatedExpectedUserIds();

List<String> actual = pagedPeopleSearch.findAllUserIds();

assertEquals(expected.size(), actual.size());
assertEquals(expected, new HashSet<>(actual));
```

Verify total count, unique ID set, no missing IDs, no unexpected IDs, no duplicates, and no premature stop on short pages.

### 10.4. Fault Injection and Observability

Test disconnecting after the first page, restarting the LDAP server before the next cookie, taking a referral target offline, changing the truststore so target TLS fails, lowering server size/time limits, switching bind identities, and adding/deleting entries between pages.

Each test should assert **completeness status** and error classification, not merely whether an exception was thrown.

## 11. Production Observability

Critical searches should emit metrics/logs answering: **did we retrieve everything?**

### 11.1. Fields Worth Observing

| Field | Purpose |
| --- | --- |
| Endpoint/partition | Know which server ran the search |
| Search base and scope | Confirm actual search boundaries |
| Filter template/ID | Identify query pattern without logging PII |
| Bind identity category | Distinguish service account/reader role |
| Requested page size | Verify paging policy |
| Pages completed | Number of pages received |
| Entries received | Number of entries mapped by client |
| Paging control response | Whether control was returned |
| Cookie present | Whether a next page exists; never log cookie bytes |
| Referral count | Number of continuations/referrals processed |
| Partial result count | Occurrences of partial outcomes |
| LDAP result code | Separate success, limits, referrals, and errors |
| Elapsed time | Detect slow queries |
| Read endpoint consistency | Writer/replica and replication lag if applicable |
| Completion status | COMPLETE, PARTIAL, LIMIT_EXCEEDED, FAILED |

### 11.2. Make Completion Status Explicit

Instead of returning only `List<Entry>`, an export/sync service can return a structured outcome:

```java
public record SearchOutcome<T>(
    List<T> entries,
    boolean complete,
    String completionReason,
    int pagesRead,
    int referralsFollowed
) {}
```

Example statuses: `COMPLETE`, `PARTIAL_REFERRAL`, `SIZE_LIMIT_EXCEEDED`, `TIME_LIMIT_EXCEEDED`, `ADMIN_LIMIT_EXCEEDED`, `PAGING_UNSUPPORTED`, `COOKIE_INVALID`, and `FAILED`.

Never return `COMPLETE` solely because `search()` returned a `List`. Mark complete only with evidence from the entire paging/referral flow.

### 11.3. Safe Logging

Never log passwords/bind credentials, raw paging cookies, full referral URLs containing sensitive data, raw filters with usernames/emails, or full DNs if policy classifies DNs as personal data.

You may log normalized host/partition, control OID, page size, page count, result code, exception class, and correlation ID.

## 12. Common Pitfalls and How to Fix Them

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Results always stop at 1,000 | Server size/page limit or client countLimit | Check result code and server policy; implement paging properly |
| Search returns list without exception despite truncation | `ignoreSizeLimitExceededException=true` | Set false for completeness-critical tasks |
| Only one domain/OU is missing | Referrals ignored or target failing | Check continuation references and referral policy |
| `PartialResultException` | Unhandled referrals / partial results | Classify provider/server behavior; do not swallow blindly |
| `follow` enabled yet entries still missing | Referral target unreachable/ACL/TLS or AD behavior | Check target and policy using test topology |
| Second page repeats first page | Processor/cookie not updated | Reuse processor and pass latest response cookie |
| Cookie invalid after every page | Connection switched or search params changed | Use SingleContextSource and keep request invariant |
| Final page has fewer entries than page size | Normal final page | Continue or stop by cookie, not entry count |
| Page has 0 entries while cookie remains | Server still has further pages | Continue while cookie is non-empty |
| Paging control ignored | Server unsupported or non-critical control | Verify response control/capability |
| Paging still hits total size limit | Server enforces total paged-search cap | Check `size.prtotal` or equivalent policy |
| Search times out on large subtree | Filter/indexes/scope or server load | Optimize query and bound within SLAs |
| Entry exists but mapper misses attributes | Attributes unrequested or ACLs | Check returning attributes and permissions |
| Export contains duplicates | Mixed cookies/sequences, directory mutations, referrals | Deduplicate by stable ID and audit sequence |
| Export misses entries despite finishing paging | Directory mutated mid-search or missing referral | Define consistency model, snapshot/change tracking |
| Unclear `LimitExceededException` | Admin limit or referral hop limit exceeded | Inspect nested cause/result code and log referral count |
| Enabling ignorePartial to "fix AD" | Exception hidden while referrals remain unread | Emit PARTIAL status/metric and verify scope |

## 13. Practice Exercise

An application syncs users from LDAP nightly. The directory holds 18,000 users across three OUs. The app records only 1,000 users and reports no errors.

**Question A.** Can you conclude the server holds only 1,000 users?

**Question B.** Which client-side and server-side limits must you inspect?

**Question C.** If `LdapTemplate` runs with `ignoreSizeLimitExceededException=true`, what can happen?

**Question D.** The search returns a `SearchResultReference` to another domain controller while referral policy is `ignore`. Which data may be missing?

**Question E.** When using RFC 2696, why cannot you stop simply because the current page returned 300 entries with page size 500?

**Question F.** Why must the first page's cookie never be reused after receiving the second page's cookie?

**Question G.** Why must the same connection be kept across pages in Spring LDAP?

**Question H.** OpenLDAP configures `size.prtotal` lower than total user count. Does paging guarantee retrieving all 18,000 users?

**Question I.** If the directory changes during paging, does RFC 2696 guarantee a consistent snapshot?

**Question J.** When a referral target cannot be reached, what status should the sync API report?

### Suggested Answers

- **A:** No. 1,000 may reflect a size limit, first page, client countLimit, or a narrow scope/filter.
- **B:** Check `SearchControls.countLimit/timeLimit`, LdapTemplate defaults, server size/time/admin limits, ACLs, and paging controls.
- **C:** The template suppresses SizeLimitExceededException and returns partial entries; the job risks falsely reporting completion.
- **D:** Entries residing in the naming context/domain referenced by the referral.
- **E:** The cookie may still be non-empty, indicating the server has additional pages.
- **F:** The RFC requires using the latest cookie from the most recent response; reusing stale cookies yields undefined behavior.
- **G:** Spring LDAP docs note the same underlying connection is required for paging cookies to remain valid.
- **H:** No. Paging does not automatically bypass administrative total limits; check `size.prtotal` and policy.
- **I:** No. RFC 2696 is not a full snapshot/result-set management protocol; concurrent mutations affect results per server implementation.
- **J:** PARTIAL/REFERRAL_FAILED or equivalent; never mark COMPLETE.

## 14. Key Takeaways

- **A returned List does not prove a complete search.** Check result codes, exceptions, referrals, and paging cookies.
- Distinguish `sizeLimitExceeded` (4), `timeLimitExceeded` (3), `adminLimitExceeded` (11), `referral` (10), and `partialResults` (9).
- `LdapTemplate` ignores `SizeLimitExceededException` by default; completeness-critical tasks must configure it explicitly and never swallow partial results.
- Referrals can appear as interleaved `SearchResultReference` entries or a referral result code; pick `follow`, `ignore`, or `throw` based on topology and trust policy.
- `PartialResultException` is not proof that referrals were handled. Ignoring it can silently drop data.
- RFC 2696 uses **opaque** cookies—always send the latest cookie and keep the search request unchanged; an empty cookie signals the end.
- Spring LDAP requires **the same underlying connection** across pages; use `SingleContextSource` or transaction-aware contexts.
- Paging does not bypass all server limits and does not provide snapshot isolation; account for total limits, referrals, and mid-search mutations.
- For critical exports/syncs, surface explicit COMPLETE/PARTIAL/LIMIT/FAILED statuses and reconcile by stable identity.

## References

1. [RFC 4511 — Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) — SearchResultEntry, SearchResultReference, SearchResultDone, referrals, and result codes.
2. [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696.html) — Paged Results Control, opaque cookies, and request sequences.
3. [RFC 3296 — Named Subordinate References in LDAP Directories](https://www.rfc-editor.org/rfc/rfc3296.html) — ManageDsaIT and referral handling.
4. [Oracle Java Tutorial — How LDAP Error Codes Map to JNDI Exceptions](https://docs.oracle.com/javase/tutorial/jndi/ldap/exceptions.html) — mapping result codes to NamingException.
5. [Oracle Java Tutorial — Referrals in the JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html) — `ignore`, `follow`, `throw`, and continuation references.
6. [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html) — DirContextProcessor and paged search.
7. [Spring LDAP — PagedResultsControlExchangeDirContextProcessor API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html) — modern paging API.
8. [Spring LDAP — SingleContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/SingleContextSource.html) — keeping the same connection across multiple operations.
9. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — size limit, partial result, and search controls.
10. [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html) — referral policy and LdapTemplate limits.
11. [OpenLDAP Administrator's Guide — Limits](https://www.openldap.org/doc/admin25/limits.html) — general limits and paged search (`size.pr`, `size.prtotal`).
12. [OpenLDAP ldapsearch(1)](https://www.man7.org/linux/man-pages/man1/ldapsearch.1.html) — `-E pr=<size>/noprompt` option for RFC 2696.
13. [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html) and [RFC 4515 — Search Filters](https://www.rfc-editor.org/rfc/rfc4515.html) — DN/filter syntax when verifying base and filter.
