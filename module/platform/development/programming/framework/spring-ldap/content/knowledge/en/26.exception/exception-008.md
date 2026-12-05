# PartialResultException, Referrals, and Incomplete Results

In a **SPRING_LDAP** application, a search operation may read several entries and then encounter a **referral**: the LDAP server indicates that searching must continue on another server or naming context. If the client cannot process that continuation, JNDI may throw `PartialResultException`. This is a dangerous situation because the results received so far **do not necessarily cover the full scope requested by the user**.

For example, a system searching for employees to build a report might see users in one domain while omitting other domains. If the code catches the exception and returns the partial list as if it were complete, the report is wrong; worse still, if the system uses these results for authorization decisions, users or groups can be misclassified.

This lesson belongs to the **Exception** chapter and explains the relationship between **`PartialResultException`, referrals, and data completeness** when working with `ContextSource`, `LdapTemplate`, `LdapClient`, or Object–Directory Mapping (ODM). Learners will practice choosing a referral policy, understanding exception-ignoring flags, accounting for LDAP paging/limits, and testing directory access safely across TLS, bind accounts, and multiple servers.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish `javax.naming.PartialResultException` and `org.springframework.ldap.PartialResultException`, and know how they differ from `ReferralException`.
2. Explain **LDAP referral result (`10`)** and **`SearchResultReference`** in search results, distinguishing them from a search returning `0` entries.
3. Understand the three values of JNDI `java.naming.referral`: `ignore`, `follow`, and `throw`, along with their effects on results and credentials.
4. Configure `LdapContextSource.setReferral(...)` and `LdapTemplate.setIgnorePartialResultException(...)` according to query goals.
5. Distinguish **results missing due to referrals** from **size limits**, **time limits**, **wrong search base**, **network errors**, and **replica differences**.
6. Design APIs that represent potentially incomplete results, avoiding the automatic use of partial data for reports, synchronization, or authorization checks.
7. Build test scenarios covering multiple naming contexts, completeness checks, and avoiding following referrals to untrusted targets.

## 2. What Is a Referral?

An LDAP directory can be partitioned across multiple **naming contexts** or multiple LDAP servers. The server being queried sometimes holds only part of the directory tree or knows where the request should be forwarded next.

Suppose an application queries all employees:

```text
                  dc=example,dc=org
                         │
              LDAP server / domain A
                 ├── ou=people    → returns some entries
                 └── dc=branch   → does not hold all data
                         │
                         └── referral to LDAP server / domain B
                                             │
                                             └── returns remaining entries
```

Server A can return the entries it knows while informing the client that it **must continue at another address**. A referral does not by itself mean "search failed" or "user does not exist"; it is a pointer to where the data lives.

### 2.1. Two Forms of Referral in LDAP

| Form | When Does It Appear? | Meaning |
| --- | --- | --- |
| **LDAP resultCode `referral (10)`** | An operation finishes with a referral response code | The server directs the client to a location capable of handling the request |
| **`SearchResultReference`** (*continuation reference*) | May appear interleaved among `SearchResultEntry` messages in a Search | The client has received some entries and needs to continue searching elsewhere |

According to RFC 4511, `SearchResultReference` is a message type within **search results**, not a user entry. A search can contain regular entries, continuation references, and then `SearchResultDone`. Therefore, **receiving some entries does not prove the entire scope was searched**.

Example flow:

```text
Client ── Search(base=dc=example,dc=org) ──> Server A
Client <── SearchResultEntry(user An) ─────── Server A
Client <── SearchResultEntry(user Binh) ───── Server A
Client <── SearchResultReference(ldap://B/...) Server A
Client <── SearchResultDone(success) ──────── Server A

If the client cannot follow the reference to B:
    {An, Binh} is only the subset of data retrieved from A.
```

Even when `SearchResultDone` for the search portion on A carries code `success (0)`, the overall request may still be incomplete if required continuation references were not processed.

### 2.2. Referrals Are Not Aliases, Replication, or Paging

| Concept | Characteristics |
| --- | --- |
| **Referral** | Directs the client to another LDAP URL/naming context to continue the operation |
| **Alias** | An entry referencing another entry under LDAP's alias dereferencing mechanism; not equivalent to a referral |
| **Replica** | A copy of data on another server; may suffer replication lag and return differing results |
| **Paging** | Splits a single Search result set into pages; one page is not the entire result set |
| **Search scope** | `OBJECT`, `ONELEVEL`, `SUBTREE` restrict which entries are searched; choosing a narrow scope is an intentional bound |

An application may encounter referrals, pagination, and replicas all at once. Each concern must be evaluated separately when judging data completeness.

## 3. `PartialResultException` in JNDI and Spring LDAP

### 3.1. Two Exception Classes in Different Packages

| Class | Library | Characteristics |
| --- | --- | --- |
| `javax.naming.PartialResultException` | Java JNDI | **Checked exception**, extends `javax.naming.NamingException`; signals that the full result could not be completed |
| `org.springframework.ldap.PartialResultException` | Spring LDAP | **Runtime exception**, extends `org.springframework.ldap.NamingException`; translated from JNDI |
| `javax.naming.ReferralException` | Java JNDI | Exception for manual referral handling in `throw` mode |
| `org.springframework.ldap.ReferralException` / `LdapReferralException` | Spring LDAP | Corresponding runtime exceptions in the Spring LDAP hierarchy |

Spring LDAP converts JNDI exceptions via `LdapUtils.convertLdapException(...)`. Thus, code using `LdapTemplate` normally catches:

```java
import org.springframework.ldap.PartialResultException;
```

Do not mistakenly catch `javax.naming.PartialResultException` in a service calling `LdapTemplate`. When calling `DirContext` directly, the JNDI type is the one to inspect.

### 3.2. Why Does the Exception Occur While Reading Results?

Search APIs usually process results **incrementally**. JNDI may encounter a referral while iterating over a `NamingEnumeration` and discover it cannot follow through to the remaining results.

```text
Server returns first entry
          │
          ▼
JNDI iterates over remaining results
          │
          ├── Can continue → adds entry
          └── Cannot handle referral
                        │
                        ▼
           javax.naming.PartialResultException
                        │
                        ▼
           org.springframework.ldap.PartialResultException
```

`PartialResultException` indicates **more unretrieved results may exist**, rather than proving the previously read entries are wrong. However, callers **cannot assume the received results are complete** without a scope verification policy.

### 3.3. Note on LDAP Codes `9` and `10`

Older **JNDI/LDAP provider** documentation included a table mapping `partialResults (9)` to `PartialResultException`. However, **RFC 4511 (LDAPv3) marks code `9` as reserved**, while `referral (10)` and `SearchResultReference` are the referral mechanisms to focus on in LDAPv3. Therefore, **never define `PartialResultException` solely as LDAP code `9`**.

When analyzing real failures, rely on **exception type, referral mode, Search operation, server response, and root cause**; do not hardcode string parsing for `"error code 9"` or `"error code 10"` on `getMessage()`.

## 4. Three JNDI Referral Policies

JNDI uses the environment property `Context.REFERRAL` (full name: `java.naming.referral`). Common values are:

| Value | Expected Behavior | Limitations/Risks |
| --- | --- | --- |
| `ignore` | Does not automatically follow referrals. With LDAPv3, the JNDI provider usually sends the ManageDsaIT control to treat referral entries specially | If the server still returns referrals or continuation references, `PartialResultException` may occur |
| `follow` | The JNDI provider attempts to automatically follow referrals returned by the server | Must verify target addresses, DNS/TLS, credentials, ACLs, latency, and referral loops |
| `throw` | JNDI surfaces referrals as `ReferralException` for explicit caller handling | Requires JNDI-level control code; standard `LdapTemplate` does not provide a full workflow to manually step through each referral |

The JNDI LDAP provider defaults to **`ignore`** when unspecified, though actual behavior must be verified against your `ContextSource`, provider, and server. `ignore` guarantees neither "no exceptions" nor returning all entries.

### 4.1. `ignore` and ManageDsaIT

According to JNDI documentation, when `Context.REFERRAL="ignore"` with LDAPv3, the provider usually sends the **ManageDsaIT control** so the LDAP server returns referral entries as ordinary entries instead of returning referrals for the client to follow. If the server **does not support or honor** this control and still returns a referral, JNDI may throw `PartialResultException`.

Therefore, do not interpret "ignore" as "guaranteed to fetch local data with zero errors". Always test the actual LDAP server's behavior.

### 4.2. `follow` Is Not Always the Right Choice

Automatically following referrals sounds convenient, yet requires evaluating:

- **Destination:** referrals can point to hostnames/ports outside the LDAP servers the application expects to access.
- **Channel security:** every target must be evaluated for TLS/LDAPS/StartTLS and certificates. Never silently downgrade from TLS to an unencrypted connection just to collect complete results.
- **Credentials:** how the provider binds when following referrals must be controlled; never leak privileged service accounts or passwords to untrusted endpoints.
- **Authorization:** an account may see entries on server A yet lack permission to search server B.
- **Latency and hop count:** referral chains can be long, form loops, or point to unreachable endpoints.
- **Data semantics:** the same entry might surface through multiple paths with differing versions or sync lag; deduplication rules are required.

Enable `follow` only when you have a **trust policy for referral targets**, hop/time limits, and secure connections. In strictly governed multi-domain systems, querying explicitly configured directory endpoints is often easier to control than following arbitrary referrals.

### 4.3. `throw` and Manual Referral Handling

At the **direct JNDI** layer, `Context.REFERRAL="throw"` surfaces `ReferralException` so code can decide whether to contact the referred target. Using `ReferralException.getReferralContext(...)` requires carefully managing context lifecycles, URLs, credentials, redirect limits, and stop conditions; you cannot simply `catch` and recurse `search` indefinitely.

With **`LdapTemplate`**, do not assume `setReferral("throw")` exposes referral targets as an easy list via high-level APIs. The `LdapTemplate` Javadoc notes limitations around manual referral processing; if complex referral orchestration is needed, handle JNDI in a tightly controlled layer or query explicit trusted directory endpoints.

## 5. Configuring `ContextSource` and `LdapTemplate`

### 5.1. Strict Mode Configuration Example

Suppose `ContextSource` has base DN `dc=example,dc=org`. This example constructs the bean in Java; `ldapUrl`, principal, and secret come from the application's secure configuration:

```java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

public final class LdapSearchConfiguration {
    private LdapSearchConfiguration() {}

    public static LdapTemplate strictTemplate(
            String ldapUrl,
            String baseDn,
            String serviceDn,
            String servicePassword) throws Exception {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(ldapUrl);
        source.setBase(baseDn);
        source.setUserDn(serviceDn);
        source.setPassword(servicePassword);

        // Query within local LDAP scope, do not follow referrals automatically.
        source.setReferral("ignore");

        // When instantiating manually, invoke the lifecycle hook.
        // In Spring IoC, the container calls it after configuring the bean.
        source.afterPropertiesSet();

        LdapTemplate template = new LdapTemplate(source);
        template.setIgnorePartialResultException(false);
        template.setIgnoreNameNotFoundException(false);
        template.setIgnoreSizeLimitExceededException(false);
        return template;
    }
}
```

In this mode, if the provider reports `PartialResultException`, the caller sees the error instead of silently accepting incomplete results as complete. `setIgnorePartialResultException(false)` is the **default** per the `LdapTemplate` Javadoc; setting it explicitly makes the policy clear to readers.

Note: setting `setReferral("ignore")` **does not** cause searches to automatically span other domains or partitions. `setIgnoreSizeLimitExceededException(false)` is also set to avoid silently accepting size limits; per the Spring LDAP Javadoc, **the default for this option is `true`**, whereas `ignorePartialResultException` defaults to `false`.

If the goal must include other naming contexts, revisit `referral`, endpoints, query scope selection, or aggregation design; **strict mode only detects certain incompleteness signals and does not certify global completeness**.

### 5.2. How Can `follow` Mode Be Enabled?

Change the `ContextSource` referral policy to:

```java
source.setReferral("follow");
```

This configures the JNDI provider to **attempt to follow referrals**. It does not fix permissions, schemas, DNS, or TLS on target servers. If not all referral targets are trusted, do not switch production to `follow` blindly just to make exceptions disappear.

### 5.3. What Does `setIgnorePartialResultException(true)` Actually Do?

`LdapTemplate` provides:

```java
template.setIgnorePartialResultException(true);
```

This option is an **intentional workaround**, documented in Spring LDAP for servers like Active Directory when referrals are not fully followed. It allows `search` methods to **return normally** in cases where `PartialResultException` is ignored.

However:

1. **It does not mean referrals were followed successfully**; entries from other naming contexts may still be missing.
2. The `List<T>` returned by `search` carries no `complete=true/false` flag to tell callers a referral was skipped.
3. It does not suppress `NameNotFoundException`, `CommunicationException`, `SizeLimitExceededException`, or other errors; each has its own handling behavior.
4. If enabled globally for all searches, a report claiming to fetch all employees may contain only users from the local domain.
5. You must document the **accepted data scope** and track dedicated metrics for endpoints tolerating potentially incomplete data.

Enable this option only for **queries where local or potentially incomplete results remain useful**, while communicating that status clearly to callers. Auditing, authorization, identity synchronization, and reconciliation queries generally require stricter policies.

## 6. Service Example: Not Swallowing `PartialResultException`

Example searching `cn` by `uid` under `ou=people`, using the query builder to escape the filter value. This service defines a contract: **return valid results within the defined scope or signal that completeness could not be verified**.

```java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.ldap.PartialResultException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class DirectoryPeopleSearch {
    private final LdapTemplate ldapTemplate;

    public DirectoryPeopleSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        try {
            return ldapTemplate.search(
                    query().base("ou=people").where("uid").is(uid),
                    (AttributesMapper<String>) attrs -> {
                        Attribute cn = attrs.get("cn");
                        if (cn == null || cn.size() == 0) {
                            throw new IllegalStateException(
                                    "Entry exists but lacks cn");
                        }
                        return cn.get().toString();
                    });
        } catch (PartialResultException ex) {
            throw new DirectoryCoverageException(
                    "Unable to verify complete LDAP results", ex);
        }
    }

    public static final class DirectoryCoverageException
            extends RuntimeException {
        public DirectoryCoverageException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

Explanation:

- `query().where("uid").is(uid)` uses the **filter builder**, avoiding string concatenation that causes escaping bugs and LDAP injection risks.
- A `search` matching no entries in a valid base normally returns an **empty list**. This differs from a referral exception.
- `PartialResultException` is translated into a domain exception with a clear message while preserving `cause` for diagnostics.
- Do not use `catch (org.springframework.ldap.NamingException)` and return `List.of()`; that swallows network, schema, permission, or DN errors as well.
- If `LdapTemplate` is already configured to **ignore** `PartialResultException` via `setIgnorePartialResultException(true)`, this `catch` block **will never know** a referral was skipped. Completeness policies must span from configuration to API, not try/catch alone.

### 6.1. Contract Example When Accepting Local Data

An admin page might only need a reference list within the **local domain**, not an authoritative total user count. When choosing a partial-result-ignoring policy, communicate the scope to callers:

```java
import java.util.List;

public record DirectorySearchPage(
        List<String> names,
        String coverage) {
    // coverage = "LOCAL_SCOPE_POSSIBLY_INCOMPLETE"
}
```

Here, `coverage` indicates **policy-level potential incompleteness**, not proof that an exception occurred at runtime. Standard `LdapTemplate` does not expose a flag telling the service whether a `PartialResultException` was suppressed. If a guaranteed `complete` status is required, design dedicated query/scope-control and verification logic.

In an API response, you could return:

```json
{
  "names": ["An Nguyen", "Binh Tran"],
  "coverage": "LOCAL_SCOPE_POSSIBLY_INCOMPLETE",
  "searchedBase": "ou=people",
  "requestId": "req-6d3a"
}
```

This is illustrative data. Never expose DNs, memberships, or sensitive identifiers if the caller lacks read access; `searchedBase` should only be a logical scope name safe to disclose.

## 7. Referrals with Active Directory and Multiple Domains

Active Directory (AD) commonly contains multiple domains and naming contexts. A query sent to a domain controller may return only the current domain's data or encounter continuation references when searching across other partitions/domains.

Example:

```text
Forest example.org
    ├── Domain A: dc=corp,dc=example,dc=org
    └── Domain B: dc=branch,dc=example,dc=org

Application connects to Domain A's DC
    ├── reads Domain A entries
    └── needs to read Domain B → may require referral
```

Spring LDAP notes in the `LdapTemplate` Javadoc that certain AD referral scenarios can produce `PartialResultException`; setting `ignorePartialResultException=true` is a common workaround. **This workaround does not turn the query into a forest-wide search**.

### 7.1. Common Strategies

| Requirement | Candidate Approach | What Must Be Checked |
| --- | --- | --- |
| Search only within one specific domain | Connect directly to that domain's DC/base DN | ACLs, scope, search base, and local domain results |
| Need to follow known, trusted referrals | Configure controlled `follow` | TLS, credentials, DNS, timeouts, recursion/hop limits, target permissions |
| Need to aggregate across defined domains | Query each allowlisted directory endpoint separately and merge | Deduplication, per-source failures, consistency, and coverage |
| Need to search across an AD forest | Consider Global Catalog when appropriate | Scope, attributes replicated to GC, permissions, secure channel, and real results |
| Display reference data from local domain only | May accept ignoring partial results with a coverage warning | Do not use partial data for authentication/authorization/reconciliation |

**Global Catalog** provides forest-wide AD lookup in certain cases, but does not by default include **every attribute** stored on each domain controller. Differences in attribute sets and authentication must be tested. If business logic needs attributes omitted from GC, design supplemental queries.

### 7.2. Do Not Confuse "No User" with "Not All Domains Searched"

A search returning an empty list may mean:

- No matching user in the **domain successfully searched**.
- Search base, scope, or filter is incorrect.
- The bind account lacks permission to see the entry/attribute.
- A referral to another domain was not followed.
- Data has not yet synced to the queried replica.

Therefore, for requirements needing **forest-wide** or multi-domain results, you cannot conclude a user does not exist based solely on an empty local query.

## 8. Incompleteness Also Comes from Size Limits, Time Limits, and Paging

`PartialResultException` is not the only exception tied to **incomplete results**.

| Signal | Meaning | Handling Approach |
| --- | --- | --- |
| `PartialResultException` | Referrals/continuation references may remain unprocessed | Choose referral policy, coverage scope, or report incomplete |
| `SizeLimitExceededException`, LDAP `4` | Entry count exceeded the applied limit | Paginate, narrow scope/filter, inspect server limits |
| `TimeLimitExceededException`, LDAP `3` | Search exceeded time limit | Optimize filter/indexes, bound scope and time |
| `LimitExceededException`, LDAP `11` or referral hop limit | Server/client administrative limit exceeded | Check limits, query design, and referral chain |
| `CommunicationException` | Connection/response did not finish | Diagnose network/TLS; do not treat partial data as complete |
| `NameNotFoundException`, LDAP `32` | Search base does not exist | Fix base/OU; do not mechanically return an empty list |
| First page of paged results | Contains only **one page** of the search | Iterate cookie until proper termination |

### 8.1. `setIgnoreSizeLimitExceededException` Also Affects Completeness

Per the `LdapTemplate` Javadoc, `setIgnoreSizeLimitExceededException(boolean)` defaults to **`true`** in many current versions. This can fit cases where an application **intentionally** sets a count limit to grab the first few results, yet easily misleads readers into assuming they received the entire list.

If the goal is to **retrieve all entries** within the committed scope, consider setting:

```java
template.setIgnoreSizeLimitExceededException(false);
```

Flipping the flag alone will not make the server return unlimited data; review/bound queries and use paging if the server supports it. Likewise, ignoring time limits or retrying overly broad queries does not fix the root cause of missing results.

### 8.2. Paged Results Do Not Automatically Resolve Referrals

With LDAP Simple Paged Results Control (RFC 2696), the client requests each page using the cookie returned by the server. A complete search loop usually looks like:

```text
Search page 1 ──> entries + cookie₁
Search page 2 (cookie₁) ──> entries + cookie₂
...
Search page N (cookieₙ₋₁) ──> entries + empty cookie
```

The application must continue fetching pages until pagination terminates properly. However, **paging and referrals are two separate mechanisms**: reading all pages on server A still does not guarantee following all references to server B. Paging across multiple servers/partitions requires dedicated state tracking and limits.

When computing totals, watch out for:

- Server size/query quotas and cookie behavior.
- Data changing while fetching multiple pages (not guaranteed to be a single snapshot).
- Duplicate entries across multiple sources; use stable identifiers or normalized DNs per system rules.
- If one source fails, the aggregated result should mark that source **incomplete** rather than just summing whatever succeeded.

## 9. Security When Handling Referrals

Referrals can cause the client to connect to a **different address** than the initial endpoint, so referrals must be treated as directives **requiring validation**, never implicitly trusted.

Key controls:

1. **Allowlist of trusted targets:** permit only administrator-approved LDAP hosts/domains/partitions; consider blocking external networks or unexpected addresses.
2. **TLS and hostname verification:** validate certificates per endpoint; avoid downgrading from LDAPS/StartTLS to unencrypted LDAP.
3. **Credentials:** use least-privilege identities; never send privileged account passwords to unverified referral targets.
4. **Limits on hops, timeouts, and request counts:** prevent referral loops, stalled queries, or excessive load.
5. **Independent ACLs:** read access in domain A does not imply the account holds the same access in domain B.
6. **Auditing and sensitive data:** log targets in controlled form; never leak credentials, sensitive queries, or raw referral URLs from untrusted directories into public APIs.

In authentication/authorization systems, **incomplete results carry security consequences**. For example, "membership not found" might occur simply because the directory partition holding the group was never queried. Explicitly define a fail-safe model when permissions cannot be verified—typically **never grant new privileges based on unverified results**, and report a system error rather than treating it as a complete business answer.

### 9.1. Referrals and `ContextSource` Credentials

A `ContextSource` typically uses a service account for searches. When `follow` is enabled, how the provider creates contexts/authenticates on target servers must be understood and thoroughly tested. Never assume referrals always reuse the same principal safely or that the provider protects credentials appropriately across every scheme/host.

When multiple trust zones exist, a more controllable design is often **separate `ContextSource` instances** per endpoint, each with its own credentials/ACLs and TLS configuration, rather than following arbitrary referrals.

## 10. Error Handling by Business Requirement

| Business Requirement | Acceptable to Ignore `PartialResultException`? | Reasonable Behavior |
| --- | --- | --- |
| Admin UI quick view of users in local OU | Possibly, if scope/coverage is explicitly stated | Display local-scope label; do not assert total count |
| Domain-wide / forest-wide report | Generally no | Report incomplete source error or aggregate all sources completely |
| Authorization decisions based on membership | Should not | Do not treat incomplete results as proof membership does not exist |
| Account sync that deletes users absent from source | No | Prevent mass deletions caused by a temporarily incomplete source |
| Looking up a specific DN in a known naming context | Depends on scope | Distinguish `NameNotFoundException` from referral/availability issues |
| Counting total groups/users | No if exact counts are required | Account for all partitions, paging, limits, and sync state |

### 10.1. HTTP Handling

If completeness cannot be guaranteed per contract, the service can throw a domain exception (such as `DirectoryCoverageException` in the example), and the HTTP layer can return an appropriate infrastructure dependency error (`502`/`503`/`504` depending on architecture) with a correlation ID.

Do not return `404 Not Found` or `200 OK + []` merely because a partial search did not locate the user. If the API accepts local-only data, surface a **partial possible** status in metadata rather than falsely setting `complete=true`. At the same time, never return raw referral messages, internal LDAP URLs, DNs, or stack traces to callers.

### 10.2. Can Retries Fix `PartialResultException`?

Do not infinitely retry the exact same query when the cause is a **referral policy** or an endpoint unreachable due to DNS/TLS/ACLs; retrying simply repeats the failure. If the root cause is genuinely a transient disconnect to the target server, conditional retries with deadlines, backoff, and retry caps may be applied—while still ensuring the query never returns a partial result disguised as complete.

For write operations (Add/Modify/Delete), referrals also introduce risks around **write destination** and **post-timeout state**. Losing the connection after sending a write does not prove the server did not execute it; reconcile state before retrying and verify permissions on the target directory.

## 11. Practical Diagnostic Workflow

When encountering `PartialResultException` in Spring LDAP:

1. **Identify the query:** base DN, scope, filter, requested attributes, host/port, `ContextSource` setup, and when the exception occurs.
2. **Inspect package and root cause:** JNDI `javax.naming.PartialResultException` or Spring `org.springframework.ldap.PartialResultException`? Are referrals, DNS/TLS failures, or timeouts attached?
3. **Check referral mode:** are `ignore`, `follow`, or `throw` actually applied to the runtime context?
4. **Determine expected scope:** a single OU/domain, multiple naming contexts, or an entire forest? Which partitions were searched and which were skipped?
5. **Inspect referral targets:** access only trusted endpoints with valid TLS, DNS, credentials, and ACLs.
6. **Check other limits:** size/time limits, unfinished paged results, referral hop limits, search base, and connection pooling.
7. **Check Spring LDAP flags:** are `ignorePartialResultException` and `ignoreSizeLimitExceededException` enabled and masking errors?
8. **Evaluate available data:** is it sufficient for the current use case; can it be marked partial or must drawing conclusions be refused?
9. **Measure and observe:** track queries hitting referrals/partial results, per-endpoint errors, latency, and incomplete source counts; never log sensitive data.

Example structured log:

```json
{
  "event": "ldap_search_incomplete",
  "operation": "search",
  "directoryAlias": "corp-ldap",
  "expectedCoverage": "all-configured-domains",
  "referralMode": "ignore",
  "exceptionType": "org.springframework.ldap.PartialResultException",
  "completedSources": 1,
  "expectedSources": 2,
  "correlationId": "req-42fa"
}
```

The numbers above are examples only when the application **tracks sources independently**; default `LdapTemplate` does not provide `completedSources` or `expectedSources`. Never fabricate source counts or set `complete=true` without proof. Avoid logging referral URLs, credentials, DNs, or filters containing personal information in standard logs.

## 12. Testing `PartialResultException` and Completeness

Unit tests verify that the service **does not swallow partial-result errors**. Integration tests using a test directory with multiple naming contexts or an isolated AD test environment verify real referral behavior.

| Scenario | Expectation |
| --- | --- |
| Search in valid OU, no matching entries, no referrals | Empty list is a valid result within the defined scope |
| Server has local entries and a continuation reference | Strict client must detect it cannot verify completeness if the reference is not followed |
| `LdapTemplate` throws `PartialResultException` | Service raises dedicated coverage error instead of returning `List.of()` |
| `ignorePartialResultException=true` | API only conveys scope/potential incompleteness, never claims full coverage |
| `ContextSource` referral `follow` to a trusted server | Connects per policy with TLS/ACL checks and verified results |
| Referral to a disallowed hostname | Never sends credentials or searches that target |
| Referral loop or disconnected target | Enforces hop/time limits and reports clear failure |
| `SizeLimitExceededException` | Does not treat received entries as the full set |
| Multi-page search stops before end cookie | Results marked/blocked as incomplete |
| Domain B fails to respond in A+B aggregation | Does not report A's total as the A+B total |
| Slow-syncing replica | Does not conclude an entry definitely does not exist system-wide |
| Authorization membership query | Incomplete state never leads to unintended privilege grants |

### 12.1. Unit Test Illustration

JUnit 5 and Mockito example testing that the service translates Spring LDAP `PartialResultException` into a coverage error. The Spring LDAP exception constructor wraps the JNDI cause:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.PartialResultException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

class DirectoryPeopleSearchTest {
    @Test
    @SuppressWarnings("unchecked")
    void partialResultIsReportedAsIncomplete() {
        LdapTemplate ldapTemplate = mock(LdapTemplate.class);

        when(ldapTemplate.search(
                any(LdapQuery.class),
                any(AttributesMapper.class)))
                .thenThrow(new PartialResultException(
                        new javax.naming.PartialResultException(
                                "Referral cannot be completed")));

        DirectoryPeopleSearch service =
                new DirectoryPeopleSearch(ldapTemplate);

        assertThrows(
                DirectoryPeopleSearch.DirectoryCoverageException.class,
                () -> service.findCommonNames("an"));
    }
}
```

This example tests **service policy**, not an integration test substitute. When `ignorePartialResultException=true`, the exception may be suppressed inside `LdapTemplate` before the service ever sees it; unit tests alone cannot prove result completeness or proper referral handling.

For integration tests:

1. Create two LDAP naming contexts or use a test directory with safely configured referrals.
2. Create distinct entries in each source—e.g., user A only in source A and user B only in source B.
3. Run `ignore`/`follow`/`throw` modes and verify provider behavior, traversed sources, and actual coverage.
4. Simulate a referral target temporarily disconnecting; verify timeouts, logs, and that wrong totals are not returned.
5. Verify TLS and least-privilege accounts; never put real passwords into source code, exception messages, or test logs.

## 13. Common Mistakes

1. **Catching `PartialResultException` and returning `[]`.** Turns incomplete queries into "no users found".
2. **Enabling `ignorePartialResultException(true)` and treating all results as complete.** This flag ignores the exception; it does not follow referrals for you.
3. **Assuming `PartialResultException` is always LDAP code `9`.** LDAPv3 RFC 4511 reserves code `9`; referrals use dedicated mechanisms.
4. **Confusing continuation references with normal entries.** `SearchResultReference` indicates where to continue searching, not user data.
5. **Assuming `follow` is always safe.** Referrals can point to different hosts, TLS channels, permissions, and credentials.
6. **Failing to distinguish size limits from partial referrals.** Each has distinct controls and exceptions.
7. **Fetching one page and assuming it is everything.** Paging requires completing the cookie loop and may still involve referrals.
8. **Assuming AD's Global Catalog holds every attribute from every domain.** Attribute sets, scope, and permissions must be verified.
9. **Using a single local query to decide absence of forest-wide membership.** Critical sources can be missed.
10. **Using `catch (Exception)` to keep the system "always succeeding".** Loses visibility into TLS, network, ACLs, base DNs, and completeness.
11. **Trying to parse server referral message strings.** Diagnostic messages are not stable APIs; rely on exception types and protocol mechanics.
12. **Putting internal LDAP URLs/credentials into logs or HTTP responses.** Can expose network topology and identity data.

## 14. Self-Assessment Questions

**Question 1.** Does `PartialResultException` always mean the LDAP server returned zero entries?

**Answer:** No. Some entries may have been received, yet the client could not complete the search scope.

**Question 2.** Does `java.naming.referral="ignore"` guarantee `PartialResultException` will never be thrown?

**Answer:** No. If the server still returns referrals or continuation references that the provider cannot handle, the exception can still occur.

**Question 3.** Does `LdapTemplate.setIgnorePartialResultException(true)` automatically search entries in referred domains?

**Answer:** No. It only allows ignoring the exception during search; results can still miss data from other domains.

**Question 4.** Are `SearchResultReference` and LDAP `referral (10)` the exact same message?

**Answer:** No. Code `10` is an operation referral result status; `SearchResultReference` is a continuation reference message returned within Search responses.

**Question 5.** If a search returns `20` users from domain A and an unfollowed referral to domain B, can you publish the system-wide total as `20`?

**Answer:** No, unless you have proof domain B is out of scope or contains no matching data. The system-wide total remains unverified.

**Question 6.** Why does following (`follow`) referrals require security controls?

**Answer:** It can direct the client to contact different targets; host, TLS, credentials, ACLs, timeout/hop limits, and data processing permissions must be controlled.

**Question 7.** Does reading all pages with LDAP paging guarantee there are no remaining referrals?

**Answer:** No. Paging and referrals are independent; local pages can finish without searching other naming contexts.

**Question 8.** If a membership check hits `PartialResultException`, should you conclude the user definitely lacks permission?

**Answer:** Never conclude membership is absent. Report an unverifiable status and enforce the system's fail-safe access policy.

## 15. References

- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `referral (10)`, `SearchResultReference`, search results, and error codes.
- [Oracle JNDI — Referrals in the JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html): `Context.REFERRAL`, the three modes `ignore`/`follow`/`throw`, and ManageDsaIT.
- [Oracle JNDI — LDAP Status Codes and JNDI Exceptions](https://docs.oracle.com/javase/jndi/tutorial/ldap/models/exceptions.html): mapping JNDI exceptions and LDAP codes per provider documentation.
- [Java SE API — `javax.naming.PartialResultException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/PartialResultException.html): JNDI checked exception.
- [Spring LDAP API — `PartialResultException`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/PartialResultException.html): corresponding Spring LDAP runtime exception.
- [Spring LDAP API — `LdapTemplate`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `setIgnorePartialResultException`, `setIgnoreSizeLimitExceededException`, and search operations.
- [Spring LDAP API — `AbstractContextSource`](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html): `setReferral` and base DN configuration.
- [Spring LDAP Reference — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): configuring referrals, search limits, and contexts.
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): cookies and LDAP result pagination.

**Remember:** `PartialResultException` signals that **search results may be incomplete**, typically due to unhandled referrals. `ignore`, `follow`, and `throw` produce distinct behaviors; `setIgnorePartialResultException(true)` only suppresses the error and **never makes data complete on its own**. Define the scope, protect referral targets, and explicitly surface potential incompleteness before using results for reports, synchronization, or access control decisions.
