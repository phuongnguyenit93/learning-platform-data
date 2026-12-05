# Time Limits, Result Count Limits, and Access Permissions

A directory lookup feature may only need to locate one employee by `uid`, yet if a search is allowed to scan the entire LDAP tree and return every attribute, a mistaken or abused request can consume substantial resources, have results truncated by the LDAP server, or even expose entries the HTTP caller is not authorized to see. Simply setting `countLimit(100)` and declaring it "safe" is insufficient: the query can still run slowly, bypass business authorization, or drop data silently without the application noticing.

Within the **LDAP Operations** chapter of **SPRING_DATA_LDAP**, this lesson explores three limit groups that must work together: **execution time**, **result count**, and **access permissions**. Java applications use `LdapTemplate` or repositories to query hierarchical entries by DN, `objectClass`, and schema; search parameters must align with **directory server limits**, **Spring Boot resources**, and **caller authorization**. The content also covers safe filters, LDAPS, handling incomplete results, and testing against a live directory.

**Core thesis:** No single parameter simultaneously blocks slow queries, guarantees complete results, and enforces authorization. Limits are applied across **multiple layers** and serve **distinct purposes**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish `LdapQueryBuilder.timeLimit(...)`, `countLimit(...)`, `SearchControls`, JNDI connect/read timeouts, and LDAP server limits.
2. Configure **search base, scope, filter, returning attributes, time, and count** to bound a query with `LdapTemplate`.
3. Explain why "receiving 50 entries" does not prove the directory has only 50 entries.
4. Distinguish **single-query result limits** from **RFC 2696 pagination** when reading a complete large dataset is required.
5. Distinguish permissions of the **HTTP caller**, the **service/bind account**, and **LDAP server ACLs**.
6. Properly handle timeouts, size limits, admin limits, missing ACLs, missing bases, and partial results.
7. Write unit/integration tests verifying limits, especially with special-character inputs and threshold-exceeding datasets.

## 2. Map of Limits in an LDAP Search

Trace a request: a user wants to search for employees in the Engineering department. The application uses a service account to query the directory.

~~~mermaid
flowchart TD
    A["HTTP client"] --> B["Spring Security<br/>authentication + authorization"]
    B --> C["Service<br/>validate input + rate limit"]
    C --> D["LdapQueryBuilder / LdapTemplate<br/>base, scope, filter, attributes"]
    D --> E["Query limits<br/>countLimit + timeLimit"]
    E --> F["ContextSource / JNDI<br/>connect + read timeout, TLS"]
    F --> G["LDAP server<br/>bind ACL + schema + search policy"]
    G --> H["Entries or LDAP result/error"]
    H --> I["Mapper + result handling<br/>complete or bounded?"]
~~~

These layers do not replace one another:

| Layer | Example Safeguards | What Does It Protect? |
| --- | --- | --- |
| HTTP / Spring Security | `@PreAuthorize`, authorization by OU, tenant, or record owner. | Prevents unauthorized callers from invoking the API/viewing data. |
| Service | Validation, allowlists, rate limiting, concurrency caps. | Prevents arbitrary queries and client abuse. |
| LDAP query | `base`, `scope`, `filter`, `attributes`, `countLimit`, `timeLimit`. | Narrows search scope and per-search resource demand. |
| JNDI / network | Connect/read timeouts, TLS, certificate validation. | Limits connection/read waits and protects credentials/data in transit. |
| Directory server | Search size/time/admin limits, ACLs, schema, quotas. | Enforces limits and permissions at the data source. |
| Downstream | Whole-request/job deadline, bounded queues/batches, memory budget. | Prevents exhausting threads, heap, connections, or persisting faulty data. |

**Distinction:** Spring Security decides what **the application caller** is permitted to do; LDAP ACLs decide which entries **the identity bound to the directory** may read/write. When a service uses a bind account with broad read permissions, the application must enforce business boundaries stricter than those of the technical account.

## 3. First Three Parameters to Decide: Base, Scope, Filter

Result count and time limits are effective only when the search has the **right scope**. A query scanning from the directory root may inspect many entries before finding a handful of matches.

Suppose the test directory is:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan              objectClass=inetOrgPerson
│   ├── uid=minh             objectClass=inetOrgPerson
│   └── ou=contractors
│       └── uid=an          objectClass=inetOrgPerson
├── ou=groups
│   └── cn=developers
└── ou=services
    └── cn=app-reader
~~~

| Parameter | Example | Meaning |
| --- | --- | --- |
| **Context base** | `dc=example,dc=org` | Root configured on `ContextSource`. |
| **Search base** | `ou=people` | Branch relative to the context base. |
| **OBJECT scope** | `ou=people` itself. | Evaluates only the base entry itself. |
| **ONELEVEL scope** | Direct child entries of `ou=people`. | Does not find `uid=an` located under `ou=contractors`. |
| **SUBTREE scope** | Base and all entries beneath it. | Can include users in child OUs. |
| **Filter** | `(&(objectClass=inetOrgPerson)(uid=lan))` | Only entries matching the condition. |
| **Returning attributes** | `uid`, `cn`, `mail`. | Requests only fields needed to populate the DTO. |

**Depending on the use case, choose the narrowest business-accurate scope.** If the system guarantees all employees sit directly under `ou=people`, `ONELEVEL` may be more suitable than `SUBTREE`. If contractors in child OUs are also needed, widen the scope **intentionally** and enforce ACLs/authorization per policy.

### 3.1. Safe Filters Are Mandatory

Never build filters by concatenating strings from HTTP input:

~~~java
// UNSAFE:
String filter = "(&(objectClass=inetOrgPerson)(uid="
        + requestedUid + "))";
~~~

Use the builder instead:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(requestedUid);
~~~

`.is(requestedUid)` handles escaping **filter values** per LDAP syntax; do not write `replace("*", ...)` manually or let users supply raw filters to the API. However, the builder **does not automatically verify** whether the caller should pick arbitrary attribute names, base DNs, or search scopes. Those three elements must be chosen by the server/service from an allowlist.

## 4. Limiting Result Count: `countLimit`

Spring LDAP provides `LdapQueryBuilder.countLimit(int)` to set an entry limit for a search.

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "mail")
        .countLimit(50)
        .where("objectClass").is("inetOrgPerson");
~~~

When the search runs, `50` is the entry limit **requested for that single search**. If the directory has 3,000 people, the API does not automatically issue 60 queries to fetch all 3,000.

### 4.1. Count Limit ≠ Total Matching Entries

Suppose the application receives 50 results:

| Returned Result | What Can Be Concluded? | What Cannot Be Concluded? |
| --- | --- | --- |
| 0 entries, no error. | No entries were returned under **current scope, permissions, and criteria**. | User definitely does not exist anywhere in the directory. |
| 23 entries, no error. | Client received 23 entries in this search. | No entry was hidden by ACLs or another limit. |
| Exactly 50 entries. | Client-requested threshold was reached. | Dataset definitely contains only 50 entries. |
| LDAP reports `sizeLimitExceeded`. | Server did not finish the search due to size limit. | Pre-error entries can be treated as a complete directory listing. |
| LDAP reports `adminLimitExceeded`. | Server policy/quota blocked full query execution. | App limits suffice to avoid all admin policies. |

Depending on server and API, hitting the threshold may raise an error or return only a subset of entries. For a **lookup returning at most 50 suggestions**, bounded results are acceptable if the API contract states so. For a **full employee sync**, never report the scan complete merely because `search` returned a list of size 50.

### 4.2. When `countLimit(2)` Makes More Sense Than `countLimit(1)`

If the goal is to find a **single unique** entry by `uid`, do not always pick a limit of 1 and take the first element. A directory may hold multiple entries with the same username across different OUs; a limit of 1 hides identity ambiguity.

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .attributes("uid", "cn")
        .countLimit(2)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(uid);

// 0 results: not found within current scope/permissions.
// 1 result: matches single-entry expectation.
// >=2 results: uniqueness issue to handle, never pick arbitrarily.
~~~

**Note:** `countLimit(2)` only detects receiving multiple results; it does not guarantee entries outside the base/scope were checked. You need a uniqueness policy within the authorized scope and trustworthy data/schema governance.

### 4.3. Default `0` Does Not Mean the Server Has No Limits

Per the Spring LDAP API, the default count limit may be `0`, meaning **no client-side limit requested**. That **does not disable** `MaxPageSize`, `sizelimit`, ACLs, or quotas imposed by the directory or proxy. Never set `countLimit(0)` to "dodge" a server size limit error.

## 5. Limiting Search Time: `timeLimit`

`LdapQueryBuilder.timeLimit(int)` lets you specify a time limit **in milliseconds per the Spring LDAP/JNDI API**. Example:

~~~java
LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "mail")
        .countLimit(50)
        .timeLimit(2000)
        .where("objectClass").is("inetOrgPerson")
        .and("ou").is("Engineering");
~~~

`timeLimit(2000)` requests a search limit of roughly **2 seconds**, not 2,000 seconds. JNDI/providers and the LDAP protocol may represent time at different resolutions; the server may enforce limits under its own policy. **This is not an exact 2-second end-to-end deadline for the entire HTTP request**.

### 5.1. Search Time Limit Differs from Connection Timeout

Within a single request, there are multiple stages:

~~~text
HTTP authentication/authorization
       |
       v
Wait for resources / acquire LDAP context
       |
       +-- Open TCP/TLS, bind service account
       |
       +-- Search on LDAP server
       |
       +-- Read results / network response
       |
       +-- Map entries to Java DTOs
       |
       +-- Business processing / other database calls
       |
       v
HTTP response
~~~

| Limit | Typical Configuration | Measurement / Impact |
| --- | --- | --- |
| **LDAP search time limit** | `.timeLimit(2000)` or `SearchControls.setTimeLimit(2000)`. | Requests a search limit for one LDAP search; does not cover the full pipeline. |
| **JNDI connect timeout** | `com.sun.jndi.ldap.connect.timeout=3000`. | Limits wait time to establish a connection in the JNDI LDAP provider. |
| **JNDI read timeout** | `com.sun.jndi.ldap.read.timeout=5000`. | Limits wait time for LDAP responses/reads per provider. |
| **HTTP / job deadline** | Application, gateway, or scheduler policy. | Time budget for the entire request/job, including mapping and downstream processing. |
| **Server search time limit** | LDAP server or bind account policy. | May enforce a lower cap or handle time limits differently. |

If the TCP/TLS handshake stalls, `timeLimit(2000)` does not substitute for a connect timeout. If the server replies quickly but the application mapper processes massive data, it likewise does not cap total Java processing time.

### 5.2. Configuring JNDI Timeouts in Spring Boot

Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
    implementation("org.springframework.boot:spring-boot-starter-security")
}
~~~

`application.yml`:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
    base-environment:
      "com.sun.jndi.ldap.connect.timeout": "3000"
      "com.sun.jndi.ldap.read.timeout": "5000"
~~~

These are **JVM JNDI LDAP provider** environment properties, not options universal to every LDAP library. Spring Boot binds `spring.ldap.base-environment` into the LDAP context when configured compatibly. If the application defines a custom `LdapContextSource` bean, ensure that bean receives the required properties.

**Watch TLS closely:** `ldaps://` requires a valid CA/truststore and hostname. Never disable certificate verification to "fix a timeout". When using `ldap://` with StartTLS, connection upgrade must be explicitly configured and verified.

### 5.3. Time Limit ≠ Infinite Retries

When a search times out or the directory returns `timeLimitExceeded`, never immediately retry the same heavy query repeatedly. Doing so amplifies load on an already stressed server. Instead:

1. Distinguish network, bind, TLS, and server time-limit errors from a valid empty search result.
2. Inspect filter/indexes/base/scope to cut query cost.
3. Use bounded retries with backoff/jitter if it is a transient error and retrying reads is appropriate.
4. Apply an overall deadline to the HTTP/job flow, keeping quotas and concurrency explicit.
5. Record the error so operators see the query **did not complete**, rather than returning `[]` as if no data existed.

## 6. Example of a Bounded Query with `LdapTemplate`

Suppose a directory API returns at most 50 people for a search query under `ou=people`. The service must ensure the caller is authorized, input is valid, and limits remain enforced by server/application.

### 6.1. DTO and Query Builder

~~~java
public record PersonView(
        String uid, String displayName, String email) {
}
~~~

~~~java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class BoundedDirectorySearchService {
    private final LdapTemplate ldapTemplate;

    public BoundedDirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @PreAuthorize("hasAuthority('DIRECTORY_READ')")
    public List<PersonView> searchByUid(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 128) {
            throw new IllegalArgumentException("Invalid uid");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid", "cn", "mail")
                .countLimit(50)
                .timeLimit(2000)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<PersonView>) attrs ->
                        new PersonView(
                                optionalText(attrs, "uid"),
                                optionalText(attrs, "cn"),
                                optionalText(attrs, "mail")));
    }

    private static String optionalText(
            Attributes attrs, String name) throws NamingException {
        Attribute attr = attrs.get(name);
        return attr == null ? null : attr.get().toString();
    }
}
~~~

**Explanation of each protection layer:**

1. `@PreAuthorize` checks HTTP authority before the service executes the query. The app must enable method security via `@EnableMethodSecurity`; this check does not replace per-record authorization when business rules include ownership/tenants.
2. Validation caps input length; this is **resource bounding**, not a substitute for escaping.
3. `base("ou=people")` searches only within the directory branch. With context base `dc=example,dc=org`, the full DN is `ou=people,dc=example,dc=org`.
4. `searchScope(SUBTREE)` can search child OUs. If only direct children are desired, use `ONELEVEL`.
5. `attributes(...)` avoids reading every attribute, especially sensitive or large fields.
6. `countLimit(50)` caps entry count; `timeLimit(2000)` requests a search limit of roughly 2 seconds.
7. `where(...).is(uid)` escapes filter values; special characters in `uid` will not become LDAP operators.
8. `LdapTemplate` acquires a context from `ContextSource`. The bind account's ACLs still determine which entries/attributes may be returned.

The snippet intentionally uses `String`/DTO instead of exposing raw entries over HTTP. `optionalText` handles fields absent due to projection/schema/ACL; in real applications, decide explicitly which fields are mandatory, which are nullable, and whether a missing `uid` should raise a data error.

### 6.2. Enabling Method Security

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class DirectoryMethodSecurityConfiguration {
}
~~~

For `@PreAuthorize` to take effect, the service must be invoked through a Spring-managed proxy with Spring Security configured to authenticate requests/authorities. Self-invocation inside the same class can bypass the interceptor. An HTTP account holding `DIRECTORY_READ` still needs scope verification for allowed data per application policy.

### 6.3. Searching by Username and Uniqueness Requirements

The example above caps at 50 for a suggestion feature. When the business goal is **identifying a single exact identity**, choose a tighter design:

~~~java
LdapQuery identityQuery = LdapQueryBuilder.query()
        .base("ou=people")
        .attributes("uid", "cn")
        .countLimit(2)
        .timeLimit(2000)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(uid);
~~~

Receiving 2 entries must be handled as a **non-unique identity** error within the search scope, never arbitrarily picking the first record. Receiving 0 entries only proves the query returned no matches within current scope and ACLs; if LDAP hits a count/time error, that is an entirely different condition.

## 7. Alternative: Using `SearchControls` Directly

For `LdapTemplate.search(...)` overloads accepting explicit filters and controls, JNDI `SearchControls` allows setting the same limits:

~~~java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;

public List<PersonView> lookupWithControls(
        LdapTemplate ldapTemplate, String uid) {
    if (uid == null || uid.isBlank() || uid.length() > 128) {
        throw new IllegalArgumentException("Invalid uid");
    }

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
    controls.setReturningAttributes(new String[] {"uid", "cn", "mail"});
    controls.setCountLimit(50L);
    controls.setTimeLimit(2000); // milliseconds

    AndFilter filter = new AndFilter();
    filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
    filter.and(new EqualsFilter("uid", uid));

    return ldapTemplate.search(
            "ou=people",
            filter.encode(),
            controls,
            (AttributesMapper<PersonView>) attrs ->
                    new PersonView(
                            stringOrNull(attrs, "uid"),
                            stringOrNull(attrs, "cn"),
                            stringOrNull(attrs, "mail")));
}

private static String stringOrNull(Attributes attrs, String name)
        throws NamingException {
    Attribute attr = attrs.get(name);
    return attr == null ? null : attr.get().toString();
}
~~~

Both methods above sit inside the same service class using `PersonView` defined in Section 6.1; this snippet illustrates the **`SearchControls` API**, not another standalone service.

| `LdapQueryBuilder` | `SearchControls` | Notes |
| --- | --- | --- |
| `.searchScope(SearchScope.ONELEVEL)` | `setSearchScope(SearchControls.ONELEVEL_SCOPE)` | Same purpose: bounding search depth. |
| `.attributes("uid", "cn")` | `setReturningAttributes(new String[]{"uid","cn"})` | Requests only required attributes. |
| `.countLimit(50)` | `setCountLimit(50L)` | Limits entries returned in the search. |
| `.timeLimit(2000)` | `setTimeLimit(2000)` | API unit is milliseconds. |
| `.where("uid").is(uid)` | `new EqualsFilter("uid", uid)` then `encode()` | Must escape **filter values** properly. |

Do not concatenate `"(uid=" + uid + ")"` just because you are calling the `search(String, String, ...)` overload; `filter.encode()` from filter builders keeps the filter structure fixed and escapes values.

## 8. Default Query Limits vs. Per-Feature Limits

`LdapTemplate` offers default settings such as `setDefaultCountLimit(...)`, `setDefaultTimeLimit(...)`, and `setDefaultSearchScope(...)`. They are useful when an application shares baseline policies across many searches, yet **do not replace per-use-case limits**.

~~~java
// Illustrative example when configuring LdapTemplate manually:
LdapTemplate template = new LdapTemplate(contextSource);
template.setDefaultCountLimit(100);
template.setDefaultTimeLimit(3000); // milliseconds
template.setDefaultSearchScope(SearchControls.SUBTREE_SCOPE);
~~~

This snippet sits inside a method/bean that already has `contextSource` and appropriate `LdapTemplate`/`SearchControls` imports. An `LdapQuery` explicitly specifying `countLimit(20)` and `timeLimit(1000)` will normally use those specific values instead of the template defaults.

### 8.1. Choosing Limits by Business Use Case

| Feature | Example Limits | Why? |
| --- | --- | --- |
| Look up a single unique username | `countLimit(2)`, short time limit. | Detects unexpected duplicate results. |
| Autocomplete top 20 names | `countLimit(20)`, small projection, rate limit. | Optimizes responsiveness and avoids loading the whole directory. |
| List a team's members | `countLimit(100)` or paged API. | Suits single-page UIs; must note additional results may exist. |
| Sync a large directory | RFC 2696 paging, bounded page size, whole-job deadline. | Needs complete data across multiple searches while bounding memory. |
| Look up groups/authorities at login | Narrow base, schema-accurate filter, suitable time/count limits. | Avoids overloading authentication; never drop groups on LDAP failure. |
| Admin edit of one entry | Known DN and explicit update/modify API. | Search `countLimit` does not automatically bound writes. |

These thresholds are **design examples**, not standard configurations of Spring Data LDAP or any directory. Measure SLAs, server policies, entry sizes, and application data expectations.

## 9. Access Permissions: Application Authorization and LDAP ACLs

A query capped at 50 entries and 2 seconds **can still violate security policy** if the caller is not allowed to see those entries.

### 9.1. Two Identities Within One Request

~~~text
HTTP Caller:  principal = "lan"
                |
                v
Spring Security: Does lan have role DIRECTORY_READ?
                |
                v
Service: Which OU or tenant is lan permitted to view?
                |
                v
LdapTemplate / Repository
                |
                v
LDAP bind identity:
  cn=app-reader,ou=services,dc=example,dc=org
                |
                v
LDAP ACL: What is app-reader allowed to read?
~~~

If `app-reader` can read all departments, `LdapTemplate.search` results may include profiles that Lan is **not authorized** to view under company policy. Spring Security or the service must filter/enforce data scope before returning DTOs. Never treat the service account's LDAP ACLs as a substitute for HTTP caller authorization.

Conversely, suppose Lan holds `DIRECTORY_READ` in the app, while `app-reader` can only search under `ou=people` and cannot read `mail`: the directory may reject, hide, or omit attributes. Never escalate LDAP permissions merely because an HTTP role is valid.

### 9.2. Designing Bind Accounts Under Least Privilege

For **directory search**:

- Use a **read-only** service account with bind/search/read rights strictly on required OUs.
- Grant read access only to attributes the feature must return: `uid`, `cn`, `mail` where appropriate.
- Do not grant read access to `userPassword` solely to search employee names.
- Never grant create, delete, group-modify, password-reset, or directory-admin rights if an API only searches.
- If Spring Security uses LDAP for login, maintain a separate **auth search account** from the **data reader account**, since scopes/users/groups and business rights differ.
- Rotate secrets, monitor failed LDAP binds, and avoid printing sensitive DNs/credentials in logs.

### 9.3. "Not Found" Does Not Mean "Does Not Exist"

A directory may enforce ACLs by hiding entries/attributes or returning `insufficientAccessRights`. If searching with account A yields 0 entries while account B yields 1 entry, the issue may be **permissions**, not the filter. Search base, scope, replicas, referrals, and sync state also affect results.

Therefore, logic like this is wrong:

~~~java
// ANTI-PATTERN: query returns empty and concludes user does not exist system-wide.
if (ldapTemplate.search(query, mapper).isEmpty()) {
    deleteAccountFromApplication(uid);
}
~~~

If this is a sync job, you need stable identifiers, a verified complete full scan, and a reconciliation policy; never delete accounts because a single search returned empty.

## 10. The LDAP Server Always Retains Authority to Enforce Stricter Limits

Client-side parameters are only half the contract. The directory may enforce:

| Server-Side Mechanism | Impact | What the Client Must Do |
| --- | --- | --- |
| **Size limit** | Caps entry count; may return `sizeLimitExceeded` (LDAP result code 4). | Treat scan as incomplete; narrow query or use paging if all records are needed. |
| **Time limit** | Server aborts long search, `timeLimitExceeded` (code 3). | Investigate filters/indexes/load; do not turn error into `[]`. |
| **Admin limit** | Other resource/quota caps, `adminLimitExceeded` (code 11). | Align query with policy; avoid relentless retries. |
| **Access control** | `insufficientAccessRights` (code 50) or hidden entries. | Check bind identity and search/read rights; never escalate arbitrarily. |
| **Invalid credentials** | `invalidCredentials` (code 49) during bind. | Verify secret/account status; do not treat as missing user. |
| **No such object** | `noSuchObject` (code 32) for missing base/DN. | Check context base, relative DN, OU/replica. |
| **Referral/partial results** | Results reside on another branch/server or are incomplete. | Apply clear referral policy; never silently ignore and report complete. |
| **Server/proxy rate limit** | Throttles or rejects burst requests. | Cap concurrency and retry with backoff. |

**There is no single uniform limit across all servers.** Microsoft Active Directory, OpenLDAP, and LDAP proxies have different policies. Parameter names like `MaxPageSize` or `sizelimit` also vary by system and do not necessarily correspond one-to-one with client `countLimit`.

### 10.1. Partial Results Must Be Treated as a Distinct State

When the server stops mid-search due to time/size/admin limits, it may have already sent some entries before signaling an error. Depending on the API and exception handling, the application might see partial data or just an exception.

Distinguish clearly:

- **COMPLETE:** query finished normally within agreed scope/contract; if business logic asks for "at most 20 suggestions", do not claim the directory only contains 20.
- **LIMITED:** application intentionally requested only a subset, e.g., top 20 suggestions.
- **PARTIAL/FAILED:** search erred, was truncated by server policy, timed out, dropped connection, or left referrals unhandled.

**Do not broadly configure exception suppression** and treat partial data as complete. `LdapTemplate` has flags related to `NameNotFoundException`, `PartialResultException`, and `SizeLimitExceededException`; if suppression is ever enabled, understand exactly what data is lost and ensure the API does not misreport completeness.

## 11. RFC 2696 Pagination When Reading the Full Directory

`countLimit(100)` bounds only a single search. When business logic needs to **read all 20,000 employees** for reconciliation, use a full-scan strategy—typically **LDAP Simple Paged Results** (RFC 2696) if supported by the server.

~~~text
Request 1: pageSize=250, cookie=empty -> <=250 entries + cookie A
Request 2: pageSize=250, cookie=A     -> <=250 entries + cookie B
...
Last response: entries + terminating cookie
~~~

Core principles:

1. Verify the LDAP server supports paging control OID `1.2.840.113556.1.4.319`.
2. Set a **dedicated page size**; do not confuse it with result `countLimit` or database batch size.
3. Use the Spring LDAP processor appropriate for your version; some versions offer `PagedResultsControlExchangeDirContextProcessor`, while older versions provide `PagedResultsDirContextProcessor`.
4. Keep the same LDAP connection across the query sequence, e.g., `SingleContextSource` per Spring LDAP guidance; cookies can be tied to a server/session.
5. Terminate based on the response cookie/processor, **not** `page.size() < pageSize`.
6. Enforce total job timeout, max pages, concurrency, rate limits, and minimal projections.
7. **Do not treat paging as a consistent snapshot:** entries can change between pages; design reconciliation if syncing data.
8. Never treat an interrupted mid-way scan as "all users", and never hard-delete accounts from partial results.

Pagination remains subject to **ACLs, search base, filter, server policy, and TLS**. It does not unlock directory permissions or automatically bypass server size/admin limits.

## 12. Timeouts for Non-Search Operations

A common mistake is setting `timeLimit(...)` on `LdapQuery` and assuming **every** LDAP operation now has a deadline.

| Operation | Common API | Which Limits Apply? |
| --- | --- | --- |
| Multi-entry search | `LdapTemplate.search(...)`, repository finders. | Search time/count limit, scope, attributes, server policy, read timeout. |
| Single-DN lookup | `LdapTemplate.lookup(dn, mapper)`. | Connect/read timeout, read permission; search count limit is not central. |
| Add | `LdapTemplate.bind(...)` or ODM create. | Connect/read timeout, Add ACL, schema, duplicate DN handling. |
| Modify | `LdapTemplate.modifyAttributes(...)`, ODM update. | Connect/read timeout, Modify ACL, schema, attribute values; not governed by search `countLimit`. |
| Delete | `LdapTemplate.unbind(dn)`. | Connect/read timeout, Delete permission, child entries, and business safeguards. |
| Rename/Move | `LdapTemplate.rename(oldDn, newDn)`. | Read timeout, Modify DN ACL, and group link impacts. |

Specifically for **write operations**, if the client times out after sending the request, the server may **have already applied the change** while the response failed to arrive. Do not retry unconditionally; first reconcile state by DN/stable ID, then decide retry/compensation per business rules.

When LDAP operations share a workflow with another database, `@Transactional` does not create an atomic transaction across LDAP and RDBMS. Explicitly design state tracking and recovery when writes fail mid-way.

## 13. Cross-Checking with `ldapsearch` on a Test Directory

In an authorized test environment, you can verify filters and limits with the OpenLDAP command-line client:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  -z 50 -l 2 \
  "(&(objectClass=inetOrgPerson)(ou=Engineering))" \
  dn uid cn mail
~~~

Flags to understand:

| Flag | Meaning |
| --- | --- |
| `-H` | LDAP endpoint; example uses LDAPS. |
| `-D`, `-W` | Bind DN and interactive secret prompt; `-W` keeps passwords off the command line. |
| `-b` | Full base DN of the CLI query. |
| `-s sub` | Search across the entire subtree. |
| `-z 50` | Requests a size limit of 50 entries for the search. |
| `-l 2` | Requests a time limit of 2 **seconds** (CLI); matches the intent of roughly 2,000 ms in the Spring example. |
| Filter | Fixed LDAP condition, never concatenated from untrusted input. |
| `dn uid cn mail` | Requested attributes to return. |

If `ldapsearch` finds results while Java does not, verify **identical URL, bind DN, base/scope/filter, and requested attributes**, as well as the JVM's own TLS truststore. Differences can stem from ACLs or schema; do not immediately conclude `LdapTemplate` dropped data.

### 13.1. Duplicate or Truncated Results

If a command with `-z 50` returns exactly 50 entries, that does not prove only 50 people exist. To count completely under granted permissions, use proper paging, e.g.:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  -E pr=250/noprompt \
  "(objectClass=inetOrgPerson)" dn
~~~

The query above is appropriate only for testing against an authorized directory. Never scan an entire organization just to benchmark queries, causing excessive load or exporting data beyond ACL boundaries.

## 14. Testing Limits and Access Permissions

### 14.1. Unit Testing Query Configuration

Extract query construction into a pure function so tests need no LDAP connection:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class DirectoryQueries {

    private DirectoryQueries() {}

    public static LdapQuery byUid(String uid) {
        if (uid == null || uid.isBlank() || uid.length() > 128) {
            throw new IllegalArgumentException("Invalid uid");
        }
        return LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid", "cn")
                .countLimit(2)
                .timeLimit(1500)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);
    }
}
~~~

JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

class DirectoryQueriesTest {

    @Test
    void queryHasBoundedScopeTimeAndResults() {
        LdapQuery q = DirectoryQueries.byUid("lan");

        assertEquals(Integer.valueOf(2), q.countLimit());
        assertEquals(Integer.valueOf(1500), q.timeLimit());
        assertEquals(SearchScope.ONELEVEL, q.searchScope());
        assertArrayEquals(new String[] {"uid", "cn"}, q.attributes());
    }

    @Test
    void rejectsEmptyOrOversizedUid() {
        assertThrows(IllegalArgumentException.class,
                () -> DirectoryQueries.byUid("  "));
        assertThrows(IllegalArgumentException.class,
                () -> DirectoryQueries.byUid("x".repeat(129)));
    }
}
~~~

This test proves the builder **is configured properly**; it does not prove the server enforces time limits by wall-clock precision, grants ACLs, or returns complete data. Those belong in integration tests.

### 14.2. Unit Testing Filter Injection Prevention

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

class BoundedFilterTest {
    @Test
    void escapesSpecialValueRatherThanChangingFilterStructure() {
        String untrusted = "lan*)(uid=*)";
        String filter = new EqualsFilter("uid", untrusted).encode();

        assertTrue(filter.startsWith("(uid="));
        assertTrue(filter.contains("\\2a")); // literal *
        assertTrue(filter.contains("\\28")); // literal (
        assertTrue(filter.contains("\\29")); // literal )
    }
}
~~~

Filter values containing asterisks or parentheses must be escaped, yet **attribute names and search bases** must also come from server configuration/allowlists. Never expose an API accepting raw LDAP filters from clients assuming count/time limits alone make it safe.

### 14.3. Integration Test Matrix

Prepare a test OU with a known entry count, e.g., `ou=people-test` containing at least 125 `inetOrgPerson` entries, and accounts `reader-a` and `reader-b` granted different ACLs; never use production accounts.

| Scenario | Setup | Expected Verification |
| --- | --- | --- |
| Query exactly 1 entry. | Unique `uid` filter, `countLimit(2)`. | Reads exact entry if ACL allows. |
| More entries than count limit. | 125 entries, `countLimit(50)`. | Receives at most limit or policy error; **never** treat as a full scan. |
| Wrong search base. | Search in non-existent OU. | Classify DN/base error; do not infer user absent directory-wide. |
| `ONELEVEL` vs. `SUBTREE`. | Entries present in child OUs. | `ONELEVEL` does not descend; `SUBTREE` can find them. |
| Very small time limit. | In a controlled test environment. | May raise time limit/error or server finishes faster; do not assume guaranteed timeout. |
| JNDI connect timeout. | Unreachable endpoint. | Classified connection error, does not return `[]`. |
| JNDI read timeout. | Slow test server / simulated network delay. | Request does not hang indefinitely; error reported accurately. |
| Service bind account lacks rights. | `reader-a` cannot read `mail`. | `mail` absent or server rejects; never self-escalate privileges. |
| HTTP caller lacks authority. | Role lacks `DIRECTORY_READ`. | Rejected before returning data, even though LDAP service account can read. |
| Caller authorized but OU out of scope. | API receives request for forbidden OU. | Service rejects per tenant/OU policy. |
| Low server size/admin limit. | Configure test server per policy. | Detect error/truncation; do not mark complete. |
| LDAP referral or partial result. | Test directory has referrals. | Obey referral policy; never ignore and declare complete. |
| Paging for large set. | Enable RFC 2696, check cookie. | Reads all pages and stops when response reports empty cookie. |
| Network drop mid-search. | Controlled simulation. | Perform bounded retry if appropriate; never delete data from incomplete scan. |

### 14.4. Authorization Tests Independent of LDAP

HTTP-layer unit/integration tests should prove that a user lacking `DIRECTORY_READ` **never triggers** the search function, even when the repository is mocked to return normal entries. When accessing unit/team-sensitive data, add ownership or tenant-specific policy tests; a broad role alone is insufficient for object-level data protection.

**Important:** Never use a successful bind with an administrative account as proof that ACLs were tested. Run searches with **the actual intended production service account**, targeting a test OU or staging environment with matching policies.

## 15. Common Error Diagnosis

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| API returns exactly 50 entries and stops. | `countLimit(50)` or server size limit. | Clarify API contract; paginate if full set is needed. |
| 0 results despite user existing. | Wrong base/scope/filter, ACL, replica, or normalization. | Cross-check with same bind account; inspect error and schema. |
| `timeLimitExceeded` / code 3. | Server aborted search due to time. | Narrow base/filter, check indexes/load; do not treat as empty result. |
| `sizeLimitExceeded` / code 4. | Too many entries for search limit. | Restrict feature or paginate appropriately. |
| `adminLimitExceeded` / code 11. | Exceeded server quota/policy. | Measure query, obey policy, reduce load, adjust use case. |
| `invalidCredentials` / code 49. | Wrong Bind DN/secret or account policy. | Verify secret and account status; never log passwords. |
| `insufficientAccessRights` / code 50. | Bind account ACL insufficient. | Inspect OU/attribute permissions; never use admin account to bypass ACLs. |
| `noSuchObject` / code 32. | Base DN does not exist or moved. | Check context base / relative DN. |
| `SSLHandshakeException`. | Incorrect CA/hostname/truststore. | Fix TLS; never disable verification. |
| HTTP 403 while LDAP search succeeds. | Spring Security/authorization rejected caller. | Check role/ownership; this may be the intended behavior. |
| HTTP timeout despite fast LDAP search. | Mapping, downstream DB, queue, or HTTP layer. | Profile whole pipeline, set deadlines at the right layer. |
| Received partial data then deleted users. | Timeout/limit error converted to empty/complete. | Model `FAILED`/`PARTIAL` states and safe reconciliation. |

Many JNDI exceptions are translated by Spring LDAP into appropriate `DataAccessException` hierarchy exceptions. Mapping errors to HTTP statuses belongs at the API boundary; never include raw bind DNs, passwords, filters with personal data, or detailed stack traces in caller responses.

## 16. Scenario Exercise

An internal application searches users under `ou=employees,dc=company,dc=internal`. The directory holds 8,000 employees, including child OU `ou=contractors`. HTTP users may view only employees belonging to their own tenant. The application team wants to:

- Return at most 30 results for autocomplete.
- Prevent any single search from tying up the directory too long.
- Look up a login identity by unique `uid` during authentication.
- Run a scheduled sync job reading all employees.
- Use a read-only service account and secure TLS.

**Questions:**

1. For autocomplete, how would you choose `countLimit`, `timeLimit`, base/scope, and projection? Should it return all 8,000 entries?
2. For looking up a login identity, why can `countLimit(2)` be wiser than `countLimit(1)`?
3. If only direct employees under `ou=employees` are needed, choose `ONELEVEL` or `SUBTREE`? What if contractors in the child OU must be included?
4. Does `timeLimit(2000)` guarantee the entire HTTP request finishes in exactly 2 seconds? What other timeouts must be considered?
5. If LDAP search returns 30 entries matching the count limit, can you assert only 30 matching employees exist?
6. If 8,000 entries must be synced, is `countLimit(100)` sufficient? What mechanism is required and what cookie caveats apply?
7. When the LDAP server returns `sizeLimitExceeded` after some entries, should the job mark unseen users as terminated?
8. If the service account can view both tenants, yet the HTTP user may view only tenant A, which layer must enforce the restriction?
9. If the bind account can read only `uid` and `cn` without `mail`, how should the mapper respond? May it switch to an admin account automatically?
10. If the network drops after sending `modifyAttributes`, why should you not blindly retry a write the way you might retry a read-only search?

**Suggested Answers:**

- Autocomplete: tenant-appropriate base and scope, builder-escaped filter, minimal returning attributes, `countLimit(30)`, and SLA-appropriate time limit; add rate limiting and HTTP authorization.
- Unique UID lookup: receiving 2 entries signals ambiguity requiring an identity error; never silently pick one.
- `ONELEVEL` does not descend into child OUs; `SUBTREE` includes child OUs beneath the base.
- Search time limit excludes TCP/TLS, mapping, downstream, and HTTP stages; configure connect/read timeouts, an overall deadline, and rate/concurrency budgets.
- Exactly 30 means only **30 were received** under query limits, not that no more entries exist.
- Full sync: RFC 2696 Simple Paged Results (if server-supported), cookie tracking on the same connection, and stable IDs/idempotent handling; never treat paging as a snapshot.
- A search hitting size/time/admin limits or dropping connection is **PARTIAL/FAILED**; never mark users absent or delete them from incomplete data.
- Spring Security and the service layer must enforce tenant/object policies while the LDAP server enforces the bind account's ACLs.
- The mapper must distinguish missing attributes from ACL/schema errors; never self-escalate account rights. If `mail` is mandatory for business logic, flag a controlled data/permission error.
- After a write timeout, the server may have applied the write; reconcile the entry's state before retrying.

## 17. Key Takeaways

**LDAP search bounds are a combination, not a single parameter.** Set base/scope/filter accurately first, request only needed attributes, use `countLimit` to bound entries, and `timeLimit` to bound search duration. Add **connect/read timeouts**, total deadlines, quotas, rate limits, and server-side policies. Never treat client limits as a way to bypass directory server rules.

**Access control also has two layers:** Spring Security/services protect data per HTTP caller, while LDAP ACLs protect the directory per bind identity. A Search returning 0 does not prove an entry does not exist, and a truncated/timed-out search **is not a complete result**. When reading a large directory, use proper pagination and test thoroughly against the directory. Limit, filter, schema, ACL, and TLS errors must be observed and handled distinctly so the system remains both secure and reliable.

### References

- [Spring LDAP Reference — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html)
- [Spring LDAP API — LdapQueryBuilder](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html)
- [Spring LDAP API — LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP Reference — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/)
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [RFC 4511 — LDAP Search Request and Results](https://www.rfc-editor.org/rfc/rfc4511)
- [RFC 4515 — String Representation of LDAP Search Filters](https://www.rfc-editor.org/rfc/rfc4515)
- [RFC 2696 — LDAP Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696)
- [Oracle — SearchControls (JNDI)](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/directory/SearchControls.html)
