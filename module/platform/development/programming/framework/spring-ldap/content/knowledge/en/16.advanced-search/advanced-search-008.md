# Search Continuation, Referrals, and Partial Results in Spring LDAP

When searching LDAP in a small directory tree, a Spring LDAP application typically calls `LdapTemplate.search(...)` and receives a list of entries matching the filter. In larger systems, however, directory branches may reside across **multiple servers or naming contexts**. The server the application is connected to may return the entries it manages while referring the client elsewhere for the rest. If the client fails to handle those pointers, search results may represent **only part** of the expected data.

This lesson explains three common concepts in **Advanced Search**:

- **Search continuation reference**: an LDAP message containing the address where searching can continue when part of the scope belongs to another source.
- **Referral**: a pointer to another server or service, which can appear as an operation result code or be used inside a search continuation reference.
- **Partial result**: a situation where the client did not receive complete data for the queried scope, commonly surfaced in Java/JNDI as `PartialResultException`.

In Spring LDAP, understanding these three concepts helps you design searches across DNs, filters, scopes, `ContextSource`, TLS, and ACLs without accidentally presenting incomplete results as complete.

## 1. Context: One LDAP Tree, Multiple Managing Locations

Suppose a company splits HR data across directory domains:

~~~text
LDAP Server A
dc=example,dc=org
├── ou=people          (stored on Server A)
│   ├── uid=an
│   └── uid=binh
└── ou=partners        (reference point to Server B)

LDAP Server B
ou=partners,dc=example,dc=org
├── uid=chi
└── uid=dung
~~~

The application asks Server A to find all `(objectClass=inetOrgPerson)` entries under `dc=example,dc=org` with `SUBTREE` scope. Server A can find `an` and `binh`, yet cannot directly query `chi` and `dung` on Server B. Instead of sending entries it does not hold, the server may return a **SearchResultReference** containing an LDAP URL pointing the client to Server B.

If the application simply takes the two entries from Server A and announces "the entire list has two people," that conclusion can be wrong. How the application should behave depends on the requirement: searching **only internal employees on Server A**, or searching **every subject across all branches**, including referred sources.

## 2. Three Message Types During an LDAP Search

LDAPv3 models a search response sequence with distinct message types:

| Message / Result | When it appears | Meaning to the client |
| --- | --- | --- |
| `SearchResultEntry` | Server finds an entry matching the filter | Actual data entry returned |
| `SearchResultReference` | Server located the search base, yet part of the search scope lies outside what it will traverse directly | Contains one or more LDAP URLs so the client can continue searching another source |
| `SearchResultDone` | Server finishes its own portion of the search | Carries the LDAP result code for that part; does not mean every related server was queried |
| `SearchResultDone` with result code `referral` | The search base does not reside on the queried server, yet it knows a better location | Redirects where to reissue the query, instead of finding the base and emitting continuation references |

Per RFC 4511, if the server **located the `baseObject`** yet cannot or will not search some non-local entries, it may return one or more `SearchResultReference` messages. If it **cannot locate the search base**, it must not emit continuation references that way; instead it ends with `referral` or `noSuchObject`, depending on what it knows.

### 2.1. Illustrative Response Sequence

~~~text
Client                           LDAP Server A               LDAP Server B
  |                                   |                            |
  |-- SearchRequest (subtree) ------->|                            |
  |<-- SearchResultEntry(uid=an) -----|                            |
  |<-- SearchResultEntry(uid=binh) ---|                            |
  |<-- SearchResultReference ---------|                            |
  |      ldap://server-b/...          |                            |
  |<-- SearchResultDone (success) ----|                            |
  |                                   |                            |
  |-- SearchRequest (following reference URL) --------------------->|
  |<-- SearchResultEntry(uid=chi) ---------------------------------|
  |<-- SearchResultEntry(uid=dung) --------------------------------|
  |<-- SearchResultDone (success) ---------------------------------|
~~~

This illustrates the **logical flow**: JNDI may follow referrals automatically when configured, or the application must explicitly query the other source. A `success` result from Server A confirms Server A's portion of the search, yet **does not by itself confirm** that Server B was ever reached.

### 2.2. Continuation References Differ From Paging Cookies

The word "continuation" is easily confused with **result pagination**:

| Criterion | Search continuation reference | Paged results (RFC 2696) |
| --- | --- | --- |
| Where to continue? | Another LDAP server or branch via an LDAP URL | Next slice of a single paged search session |
| Navigation data | One or more LDAP URLs | Server-issued byte cookie |
| Purpose | Discover and query data not searched directly by the current server | Split a large result set into pages |
| Completion condition | All required sources queried successfully per business contract | Empty cookie received on the final page per paging protocol |
| Interchangeable? | No | No |

A server can both return paged results and emit continuation references. **An empty cookie does not prove every external referral was followed.** Conversely, following continuation references does not mean the client retrieved all pages from the referred source.

## 3. JNDI Referral Controls

Spring LDAP uses JNDI under `ContextSource`. The JNDI property `Context.REFERRAL` (environment key `java.naming.referral`) determines how the provider handles both **referral responses** and **continuation references**.

| Value | Basic behavior | Search consequences |
| --- | --- | --- |
| `ignore` | Does not automatically follow referral URLs; default in common JNDI LDAP providers | May search only local entries; if the server still returns a referral the provider cannot handle, `PartialResultException` may be thrown |
| `follow` | Provider attempts to follow referrals automatically | Can retrieve additional data, subject to DNS, connectivity, TLS, auth credentials, server policy, and referral success |
| `throw` | Provider throws `ReferralException` so the caller decides | Supports manual referral orchestration at the JNDI layer; requires managing the URLs and related contexts |

Under **LDAPv3**, typical JNDI LDAP providers send the **ManageDsaIT control** when `Context.REFERRAL=ignore`, asking the server to treat referral entries as ordinary entries instead of issuing referrals. However, if the server does not support that control or still emits continuation references, the client **can still encounter** `PartialResultException`.

Do not interpret `ignore` as "guaranteed to retrieve all data" or `follow` as "guaranteed to query everywhere." They are strictly client **redirection-handling policies**.

### 3.1. Configuration in LdapContextSource

~~~java
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://ldap-a.example.org:636");
source.setBase("dc=example,dc=org");
source.setReferral("ignore"); // Can also be "follow" or "throw"

// In a real application, configure bind DN and credentials from a suitable
// secret source; let Spring initialize the ContextSource bean before use.
~~~

When `base = dc=example,dc=org` is configured, bases passed to Spring LDAP search methods are typically **relative to this DN**. For instance, `"ou=people"` points to `ou=people,dc=example,dc=org`, while `""` denotes the configured base itself.

To follow referrals safely, enable `follow` only when referred endpoints are trusted sources. Validate TLS, verify hostnames and certificates, avoid sending credentials to unauthorized servers, and cap redirect hops. An LDAP URL can carry a base DN, scope, or filter handled by the provider; the application must never concatenate unverified URLs into its own hosts or filters.

### 3.2. When You Need Explicit Referral Handling

In raw JNDI, `Context.REFERRAL="throw"` can raise `javax.naming.ReferralException` while iterating `NamingEnumeration`. Following the JNDI workflow, the application inspects the referral info, decides whether the target server is permitted, and obtains the `referral context` to continue searching.

`LdapTemplate` is an abstraction that manages contexts and translates JNDI exceptions into Spring LDAP exceptions; it **does not provide a simple built-in flow to inspect and pick individual referral URLs** during a search. If business logic requires per-source control, orchestrate against an allowlisted set of servers using dedicated `ContextSource` instances, or use controlled low-level JNDI operations. Do not assume wrapping `ldapTemplate.search(...)` in a `catch (javax.naming.ReferralException)` block suffices.

## 4. What Does PartialResultException Actually Report?

In JNDI, `javax.naming.PartialResultException` indicates that **the full set of results could not be returned completely**. Spring LDAP translates this into the runtime exception `org.springframework.ldap.PartialResultException`.

A frequent scenario with Active Directory: a subtree search crosses branches containing referrals, yet the JNDI provider cannot follow those referrals successfully. During result iteration, it may throw `PartialResultException` even though some local entries were already returned.

This highlights critical distinctions:

- **Visible results received**: entries the client obtained before hitting the issue.
- **Complete results**: every part of the scope required by the business contract was searched successfully.
- **Partial exception**: the client cannot assert that completeness condition from the current search.

`PartialResultException` is **not synonymous with** `sizeLimitExceeded`, `timeLimitExceeded`, or `adminLimitExceeded`. Limit failures have their own result codes and handling; never lump all search errors together as "referrals."

## 5. Spring LDAP's ignorePartialResultException Flag

`LdapTemplate` offers the configuration:

~~~java
ldapTemplate.setIgnorePartialResultException(false); // Default
ldapTemplate.setIgnorePartialResultException(true);  // Allow ignoring the exception
~~~

When `false`, a partial exception causes the search call to fail; the application can report that complete results could not be confirmed. When `true`, `LdapTemplate` suppresses `PartialResultException` raised during the search and the method may return **the entries collected beforehand**.

Spring LDAP notes this as a pragmatic workaround for certain Active Directory referral scenarios. However:

> **Ignoring the exception does not mean the entire branch was searched.** If a business API requires complete results, do not toggle this option as a "fix" for missing data.

In particular, `LdapTemplate` exposes no simple result flag stating how many referrals were skipped or which branches went unsearched (beyond diagnostic log entries). Therefore, never return `complete=true` just because a call with `ignorePartialResultException(true)` threw no exception.

### 5.1. Cases Where Ignoring Can Be Considered

A directory UI that **only needs local accounts within a well-defined domain**, with clear scope boundaries and a policy accepting partial results, may sometimes tolerate this handling. Even then, prefer targeting a search base strictly inside the managed branch with accurate filter and scope to avoid hitting unnecessary referrals.

Conversely, **account inventories, access audits, organization-wide statistics, or full data synchronizations** must know exactly which sources were scanned and whether any source failed. For those functions, swallowing `PartialResultException` silently produces inaccurate data.

### 5.2. Do Not Confuse With Count and Time Limits

`LdapTemplate` also has independent options:

~~~java
ldapTemplate.setIgnoreSizeLimitExceededException(false);
ldapTemplate.setDefaultCountLimit(0);
ldapTemplate.setDefaultTimeLimit(0);
~~~

`defaultCountLimit=0` and `defaultTimeLimit=0` mean **no corresponding client-side caps are applied via these settings**; they do not disable server-side or administrative quotas. Per the Spring LDAP API, `ignoreSizeLimitExceededException` defaults to `true`; if you need to detect queries truncated by a size cap, consider setting it to `false` and handling `SizeLimitExceededException` explicitly. In real systems, still bound scope, timeouts, and maximum entries per SLA.

## 6. Java Example: Searching Without Swallowing Partial Errors

The following example uses `LdapTemplate.search` with relative search base `ou=people`. The service returns the list only if the search completes without `PartialResultException`; other LDAP errors propagate for upper layers to classify.

~~~java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.PartialResultException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class PeopleSearchService {

    public record PersonView(String uid, String cn) {}

    private final LdapTemplate ldapTemplate;

    public PeopleSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonView> findPeople() {
        try {
            return ldapTemplate.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                SearchControls.SUBTREE_SCOPE,
                new String[] {"uid", "cn"},
                (AttributesMapper<PersonView>) attributes ->
                    new PersonView(
                        stringValue(attributes, "uid"),
                        stringValue(attributes, "cn")
                    )
            );
        } catch (PartialResultException partial) {
            // Caller decides whether to report an incomplete search or
            // switch to querying allowed LDAP sources explicitly.
            throw new IllegalStateException(
                "LDAP search could not confirm complete results",
                partial
            );
        }
    }

    private static String stringValue(Attributes attributes, String id)
            throws NamingException {
        Attribute attribute = attributes.get(id);
        return attribute == null ? null : (String) attribute.get();
    }
}
~~~

To enforce explicit detection of partial results and size-limit errors, configure `LdapTemplate` as follows:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;

@Configuration
public class DirectorySearchConfiguration {

    @Bean
    public LdapTemplate ldapTemplate(ContextSource source) {
        LdapTemplate template = new LdapTemplate(source);
        template.setIgnorePartialResultException(false);
        template.setIgnoreSizeLimitExceededException(false);
        return template;
    }
}
~~~

This code assumes `ContextSource` already has a valid endpoint, bind account, TLS, and base DN. Fields `uid`/`cn` are cast to `String` per common user schemas; binary attributes require appropriate handling. `PersonView` is a display DTO; real systems may also need the DN, a stable identifier, and source metadata to prevent collisions across multiple servers.

**API contract note:** this code throws if the library **detects** a partial result. If another source is completely missing from configuration and the server sends no continuation reference, the API cannot infer that source exists. Completeness also depends on defining **every required source** in the application.

## 7. Designing Controlled Multi-Source Searches

When querying multiple LDAP domains, an explicit design is usually far easier to audit than blindly following every referral:

~~~mermaid
flowchart TD
    A["Search request"] --> B["Determine authorized sources and search bases"]
    B --> C["Send search to each source with verified TLS, ACL, scope, and filter"]
    C --> D{"Source error/referral/limit?"}
    D -->|No| E["Record results and source status"]
    D -->|Yes| F["Mark source incomplete or handle per policy"]
    E --> G["Merge and deduplicate using a suitable identifier"]
    F --> G
    G --> H{"All required sources complete?"}
    H -->|Yes| I["Return confirmed results per contract"]
    H -->|No| J["Return incomplete status or raise error"]
~~~

In large-scale applications, separate **searching each source** from **orchestrating results**:

1. Define the required source scope, e.g., `dc=corp,dc=example,dc=org` and `dc=partners,dc=example,dc=org`, along with endpoints and least-privilege credentials.
2. Use the proper `ContextSource` and TLS setup for each source. Never automatically connect to referral URLs supplied by an untrusted server.
3. Control filters, search base, and scope. For user-supplied input, use `LdapQueryBuilder`/filter builders or proper RFC 4515 escaping, avoiding raw filter string concatenation.
4. Track per source: received entry count, success/incomplete status, error type, latency, and target endpoint.
5. If multiple sources can return the same entry, use a stable identifier namespaced by source when merging; DNs and `uid`s may not be unique across different directories.
6. Mark results **complete** only when every **required** source per contract finished without truncation from limits.

If the application exposes per-source status, a business-layer response might carry data like:

~~~json
{
  "items": [
    {"source": "corp", "uid": "an"},
    {"source": "corp", "uid": "binh"}
  ],
  "complete": false,
  "sources": [
    {"name": "corp", "status": "SUCCESS"},
    {"name": "partners", "status": "PARTIAL_OR_FAILED"}
  ]
}
~~~

This is an **illustrative application-designed contract**, not JSON produced automatically by LDAP or `LdapTemplate`. If the `partners` source did not complete, never omit `complete` silently and let callers assume the list covers the whole organization.

## 8. Distinguishing Partial Results From Other Failures

| Symptom | Causes to inspect | Resolution |
| --- | --- | --- |
| Search returns some entries then throws `PartialResultException` | Unhandled continuation reference/referral; especially in some Active Directory setups | Inspect search base, `java.naming.referral`, non-local branches, and completeness policy |
| Search returns a list yet misses entries on another server | Referral ignored, server omitted reference, or app queried only local source | Audit the list of required sources and verify endpoints independently |
| `SizeLimitExceededException` | Server or client entry limit hit | Narrow scope/filter, evaluate paged results, handle limit flags separately |
| `TimeLimitExceededException` | Search duration limit exceeded | Optimize filters/indexes, narrow scope, inspect timeout/server policy |
| `LimitExceededException` | Administrative limit or JNDI referral-hop limit exceeded | Inspect diagnostic message and specific limits |
| `NameNotFoundException` | Search base does not exist or incorrect base DN | Verify relative vs. full DN and naming context |
| `CommunicationException` or TLS error | Endpoint unreachable, invalid certificate, or network timeout | Check DNS, TLS, network; do not report "0 results" |
| Duplicate results after following referrals | Same source queried twice, or multiple paths to the same entry | Deduplicate by identifier and source; analyze topology |

**No exception thrown** is insufficient to prove data completeness if the application itself ignores errors or is unaware of all required sources. Furthermore, search results remain bounded by ACLs: an account permitted to read only part of a tree cannot use search output to assert that hidden entries do not exist.

## 9. Integration Testing Referrals and Partial Results

For meaningful tests, use a lab LDAP environment with representative topology: at least one local branch and one referral/continuation branch pointing to another source, with accounts whose permissions are known.

| Test case | Setup | What to assert |
| --- | --- | --- |
| Local search | Search base holds only entries on Server A | List matches local data; no referrals emitted |
| Subtree search across non-local branch | Server A refers to Server B | Observe continuation reference and JNDI/Spring LDAP behavior |
| `referral=ignore` | Do not follow referred server | Do not mistake local subset for complete set; record exception if thrown |
| `referral=follow` | Server B permits connection and bind | Additional results may arrive; verify TLS, permissions, and combined set |
| `referral=throw` | Provider raises referral for caller handling | Explicit JNDI referral-handling flow runs as designed |
| `ignorePartialResultException=true` | Trigger a partial-result condition | Method may return local data; business layer never labels it complete |
| Server caps entry count | Configure low size limit or seed many entries | Separate size-limit errors from partial/referral; reject truncated stats |
| Paging combined with referrals | Source supports RFC 2696 | Empty cookie is never treated as having followed all referrals |

At every step, compare counts and entry identities against seeded data, rather than merely checking that `search` returned a `List`. If multiple nodes or replicas exist, pin test endpoints when needed so replication lag does not skew conclusions. Never use production accounts or log credentials or secret-bearing LDAP URLs.

## 10. Practice Exercise

An application uses `ContextSource` with `base=dc=example,dc=org` and `referral=ignore`. A subtree query starts from `""`; Server A holds 120 local entries and Server B holds 35 more entries in a referred branch.

1. If Server A returns 120 `SearchResultEntry` messages and one `SearchResultReference`, can **120** be reported as the organization-wide total? Why?
2. If JNDI throws `PartialResultException`, does setting `setIgnorePartialResultException(true)` make it automatically query Server B?
3. If the application needs all **155 entries** accurately, how should you change the search strategy and result verification?
4. If Server A returns 120 entries with an empty paging cookie, can you conclude the 35 entries on Server B were received?
5. Why must `SizeLimitExceededException` and `TimeLimitExceededException` be handled separately from `PartialResultException`?

**Hints:** (1) no, 120 is only the local entries received; (2) no, the flag merely ignores the exception during search; (3) follow valid referrals or explicitly query each trusted source, verify completion per source, then merge/deduplicate; (4) no, the empty cookie belongs to pagination; (5) they reflect count/time limits with different causes, mitigations, and completeness guarantees.

## 11. Key Takeaways

- `SearchResultReference` is a **hint to continue searching another source**, distinct from `SearchResultDone` with code `referral` when the search base is absent from the server, and distinct from RFC 2696 paging cookies.
- `Context.REFERRAL` policies include **`ignore`**, **`follow`**, and **`throw`**, governing referrals and continuation references; exact runtime behavior also depends on the JNDI provider and LDAP server.
- `LdapTemplate.setIgnorePartialResultException(true)` suppresses partial-result exceptions during search; it **does not guarantee completeness** or search all sources.
- Distinguish `PartialResultException` from size-limit, time-limit, permission, and connection errors. When data must be complete, detect each error class separately and verify every required source.
- For queries spanning multiple directories, clearly define scope, filters, endpoints, TLS, read permissions, deduplication, and **per-source completion status** before publishing results.

### References

- [RFC 4511 — LDAPv3, Section 4.5.3: Continuation References](https://www.rfc-editor.org/rfc/rfc4511.html#section-4.5.3)
- [RFC 2696 — Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696)
- [Oracle JNDI Tutorial — Referrals in the JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html)
- [Oracle JNDI Tutorial — Manually Following Referrals](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/throw.html)
- [Oracle JNDI — LDAP Status Codes and Exceptions](https://docs.oracle.com/javase/jndi/tutorial/ldap/models/exceptions.html)
- [Spring LDAP — LdapTemplate API and setIgnorePartialResultException](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — AbstractContextSource.setReferral](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html)
- [Spring LDAP — PartialResultException API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/PartialResultException.html)
