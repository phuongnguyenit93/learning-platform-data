# Do Not Optimize by Skipping Security or Correctness Checks

A **Spring LDAP** operation may run faster after disabling TLS certificate verification, swallowing search errors, using a highly privileged LDAP account to bypass ACL checks, caching membership results indefinitely, or replacing `ADD_ATTRIBUTE` with `REPLACE_ATTRIBUTE`. Yet none of those are valid performance optimizations: the system altered its **security or correctness contract** in exchange for lower latency numbers. Such changes can leak credentials, return incomplete results, grant wrong permissions, or overwrite data.

This lesson belongs to the **Performance** chapter of the **SPRING_LDAP** module. We examine how to optimize DNs, filters, searches, entry operations via `LdapTemplate`, `LdapClient`, or ODM, `ContextSource` configuration, TLS, authentication, pooling, and error handling **while preserving security and data invariants**. The goal is reducing real cost, not manufacturing a "fast benchmark" by skipping mandatory work.

## 1. Learning objectives

After this lesson, you should be able to:

1. Identify **security invariants** and **correctness invariants** before measuring the speed of an LDAP query.
2. Recognize "fake optimizations": disabling TLS/hostname verification, skipping authorization, swallowing `PartialResultException`, masking `SizeLimitExceededException`, improperly scoped caching, and blindly retrying writes.
3. Use base DNs, search scopes, properly escaped filters, returning attributes, and indexes to speed up queries without altering the required result set.
4. Optimize pooling and connection reuse safely, especially separating service accounts from user authentication binds and StartTLS.
5. Design timeouts, paging, retries, caching, and failover that preserve business semantics when LDAP is slow or unavailable.
6. Measure **latency, throughput, error rate, and correctness/security** on the same test suite; run regression tests before accepting any change.

## 2. Performance only matters when results remain correct

Optimizations can cut round trips, CPU, transferred bytes, context-open latency, search latency, or LDAP server load. However, a fast result only has value when:

- The client genuinely talks to the **intended LDAP server** over a protected and verified connection.
- Authentication and authorization checks are still enforced per policy.
- DNs, search bases, search scopes, and filters still match **the exact intended object scope**.
- An empty result means "no matching entry" only when the search completed across the promised scope.
- Attribute values, group memberships, and schemas stay accurate; concurrent updates are not overwritten.
- Network/LDAP failures are not converted into `false`, `Optional.empty()`, `[]`, or "success" to inflate success rates artificially.
- Cached data is used strictly within allowed identity, tenant, permission, version, and freshness boundaries.

### 2.1. Three cost categories to distinguish

```text
Duration of a business request
          │
          ├── Connection: DNS + TCP + TLS + bind / borrow context from pool
          ├── Query: server evaluates filter/scope/index + transfers entries
          ├── Processing: mapping, validation, authorization, data transformation
          └── Coordination: queuing, retries, paging, cache misses, failover
```

Cutting time in one part while increasing errors in another does not necessarily improve the system. For example, sizing a pool too large can reduce client wait times while overloading the LDAP server; fetching fewer attributes can run faster, yet dropping an attribute needed for authorization makes the result wrong.

### 2.2. Set of invariants for evaluating changes

| Area | Invariant to preserve | What is **not** an optimization |
| --- | --- | --- |
| TLS | Chain validation, hostname check, TLS policy, and target endpoint | Trust-all `TrustManager`; disabling hostname verification |
| Authentication | Authenticates exact identity; credentials never leak across contexts | Skipping password checks because of a stale cache |
| Authorization | Caller sees/modifies only permitted entries | Using an admin service account and skipping service-level checks |
| Search correctness | Base, scope, and filter match business requirements | Arbitrarily narrowing scope to return fast while dropping users |
| Completeness | Never treat partial/limited results as complete data | Swallowing `PartialResultException` or `SizeLimitExceededException` without declaring truncation |
| Data integrity | Modifications preserve other values; adds/deletes handle conflicts properly | `REPLACE_ATTRIBUTE` on entire membership just to avoid duplicate errors |
| Availability | Real errors are surfaced; retries have bounds and deadlines | Returning `200 + []` when the directory loses connectivity |
| Isolation | Contexts/caches never cross tenants or users | Pooling an authenticated context and reusing it for another identity |

**Decision rule:** if a proposed optimization weakens an invariant, it requires explicit business sign-off and risk assessment—**never slip it in disguised as a performance improvement**.

## 3. Fake optimizations to spot immediately

| Wrong "speedup" | Why it looks faster | Risk | Proper alternative |
| --- | --- | --- | --- |
| Disable certificate or hostname verification for LDAPS/StartTLS | Skips failing TLS validation steps | Connects to wrong/MITM endpoint, leaks credentials | Fix CA/truststore, certificate SAN, hostname, and TLS configuration |
| Disable TLS, use plaintext simple bind | Eliminates encryption/handshake cost | Exposes usernames/passwords and LDAP data | Use proper LDAPS/StartTLS and safe connection reuse where appropriate |
| Use an admin LDAP account for all queries | Fewer ACL errors | Excessive privilege; app can read/write out of bounds | Least privilege, separate search/update accounts, enforce caller authorization |
| Skip password checks or cache "valid login" forever | Reduces LDAP binds | Locked/changed-password accounts still accepted | Bounded sessions, policy-based rechecks, and revocation handling |
| Catch `NamingException` and return an empty list | Fast responses and fewer UI errors | Outage/referral disguised as "no data" | Classify exceptions and surface incomplete state |
| Enable `ignorePartialResultException(true)` on every query | Avoids handling referral errors | User/group sets may be incomplete | Clear scope, safe referral policy, explicit coverage |
| Ignore size/time limits | Fewer requests report errors | Truncated lists mistaken for complete sets | Paging, indexes/filters, declared limits, and result status |
| Cache membership/ACLs with no expiration | Avoids LDAP queries | Slow permission revocation; cross-user/tenant leaks | Short-lived cache with proper keys, invalidation, and sensitivity rules |
| Retry indefinitely when LDAP is slow | Some requests eventually succeed | Retry storms, high latency, duplicate write risk | Backoff, jitter, bounded retries, deadlines, and circuit breakers |
| Concatenate filter/DN strings to "save overhead" | Skips escaping | LDAP injection or wrong DN access | Use `LdapQueryBuilder`, `LdapNameBuilder` |

These mistakes often appear under pressure to lower p95 latency. Verify **output correctness** alongside speed; otherwise, you have changed product behavior rather than merely optimizing implementation.

## 4. Measure a baseline before changing anything

Before tuning pool sizes or caching, pinpoint which requests are slow. A useful measurement checklist:

| Category | Suggested metrics | Role |
| --- | --- | --- |
| Latency | p50/p95/p99 for `lookup`, `search`, `authenticate`, `modify` | Pinpoints problematic operations/tail latency |
| Throughput | requests/sec, LDAP operations/sec | Compares against real load |
| Connections | context borrow time, TCP/TLS handshakes, pool wait, connection reuse | Reveals pooling overhead |
| Search | returned entries, attribute count, payload bytes, base/scope, page count | Identifies wasteful queries |
| Errors | `CommunicationException`, `PartialResultException`, `TimeLimitExceededException`, `SizeLimitExceededException`, and ACL errors | Prevents masking measurements with fake successes |
| Retries | attempt count, deadline exceeded, request amplification | Detects retry storms |
| Cache | hit/miss, data age, invalidation lag, stale-result rate | Proves cache stays accurate |
| Correctness | expected entry set, memberships, completeness, required fields | Blocks fast-but-wrong changes |
| Security | rejecting invalid TLS, ACLs, tenant isolation, no secrets in logs | Guards against security regressions |

### 4.1. Measure by scenario, not just averages

Every benchmark suite should include:

- Both **existing** and **non-existent** users/entries.
- Single-entry lookup, small-OU search, and multi-entry list queries.
- Cache hits, cache misses, post-invalidation, and right after a user loses permissions.
- Stable network, slow LDAP, node failures, and cross-domain referrals.
- Identical client/connection counts and identical datasets before and after optimization.

For example, an acceptance criterion might be: "user lookup p95 drops on the same dataset while all permission, TLS, DN, and completeness tests continue to PASS." There is no single universal p95 number for every LDAP server; thresholds must come from real SLOs, network conditions, and workloads.

### 4.2. Never put sensitive data into telemetry

Logs should record `operation`, `directoryAlias`, `searchScope`, entry count, duration, exception type, and correlation ID. Avoid logging passwords, bind secrets, tokens, full DNs, or filters containing personal data. If request correlation is needed for comparison, use internal IDs or keys sanitized per data policy.

## 5. Optimizing queries properly: base, scope, filter, attributes, and indexes

A fast LDAP query usually comes from **returning minimal required data from the right scope**, not from skipping validation.

### 5.1. Choose search base by business domain

Suppose `ContextSource` already sets base `dc=example,dc=org`. If users live directly under `ou=people`, querying `uid` in that OU is usually cheaper than searching all of `dc=example,dc=org`.

```text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   └── uid=binh
├── ou=contractors
│   └── uid=lan
└── ou=groups
    └── cn=engineering
```

However, if the business requires both **people and contractors**, narrowing the base to `ou=people` alone will drop `uid=lan`. A valid optimization in that case is **designing two clearly scoped queries or structuring a query covering the required OUs**, not turning incomplete output into "fast" output.

### 5.2. Choose the narrowest scope **that is still sufficient**

| Scope | Meaning | When to choose |
| --- | --- | --- |
| `OBJECT` | Only the entry at base | Reading one known object |
| `ONELEVEL` | Direct child entries of base | Users reside directly in the OU, not in nested child OUs |
| `SUBTREE` | Base and all descendant entries | Must search across nested OUs |

If the data layout allows it, `ONELEVEL` can save work compared to `SUBTREE`. Yet it is never a safe substitute when requirements call for traversing nested OUs. Add tests with entries in deeper OUs to catch overly narrow scopes.

### 5.3. Use filter builders and request only needed attributes

Example returning a minimal result for a lookup UI without loading groups, photos, or unused attributes:

```java
import java.util.List;
import javax.naming.directory.Attribute;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class PeopleDirectorySearch {
    private final LdapTemplate ldapTemplate;

    public PeopleDirectorySearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record PersonSummary(String uid, String cn) {}

    public List<PersonSummary> findDirectPeople(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        LdapQuery ldapQuery = query()
                .base("ou=people") // relative to ContextSource base
                .searchScope(SearchScope.ONELEVEL)
                .attributes("uid", "cn")
                .timeLimit(1500)
                .where("uid").is(uid); // escapes filter value

        return ldapTemplate.search(ldapQuery,
                (AttributesMapper<PersonSummary>) attrs -> {
                    Attribute uidAttr = attrs.get("uid");
                    Attribute cnAttr = attrs.get("cn");
                    if (uidAttr == null || cnAttr == null) {
                        throw new IllegalStateException(
                                "Entry does not satisfy attribute contract");
                    }
                    return new PersonSummary(
                            uidAttr.get().toString(),
                            cnAttr.get().toString());
                });
    }
}
```

This example fits a schema/OU where `uid` and `cn` exist, the search account has read permission for both attributes, and users are **direct children** of `ou=people`. If real data resides in nested OUs, switch to `SUBTREE` or a different search model. Speeding up a query must never alter the system's definition of a "valid user".

**Legitimate gains:**

- `query().where("uid").is(uid)` escapes values per filter syntax instead of concatenating `"(uid=" + uid + ")"`.
- `.attributes("uid", "cn")` trims transferred data compared to fetching all attributes, **provided** those two fields suffice for this use case.
- `ONELEVEL` bounds work, safely only because the contract guarantees single-level storage.
- `timeLimit(1500)` caps search duration; if the query times out with incomplete results, code must report the error per policy rather than treating it as a full list.

Never fetch fewer attributes if downstream steps need data for **authorization checks**, auditing, or account-status verification. If the use case needs `memberOf` or an account-status attribute, include them in the query or an equivalent query step and test full results.

### 5.4. Prevent injection in both filters and DNs

Both snippets below are unsafe:

```java
String filter = "(uid=" + inputUid + ")";
String relativeDn = "uid=" + inputUid + ",ou=people";
```

Input values can contain special characters; filter escaping and DN escaping follow **two different syntaxes**. Use:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;
import static org.springframework.ldap.query.LdapQueryBuilder.query;

Name dn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", inputUid)
        .build();

var filterQuery = query().base("ou=people")
        .where("uid").is(inputUid);
```

Skipping escaping to save a few string operations creates LDAP injection or wrong-DN access; performance is never a valid excuse. Also validate **attribute names, base DNs, and scopes** if user-supplied; value encoders do not automatically make arbitrary query structures safe.

### 5.5. Indexing is where heavy queries are truly optimized

If searches frequently target `uid`, `mail`, or an identifier attribute, inspect indexes and query plans/metrics on the **LDAP server in use**. Index design depends on schema, matching rules, write frequency, and vendor; adding excessive indexes also increases update overhead.

A grounded optimization workflow:

1. Identify slow filters and scopes using safe server monitoring tools.
2. Inspect which attributes appear in equality, substring, or ordering filters.
3. Consult the exact LDAP server's indexing mechanics and limits.
4. Test changes on production-like data and load; compare p95/p99 alongside write throughput.
5. Verify that results **remain identical**; indexes speed up lookups without changing entry-selection rules.

Never replace an exact filter with a looser filter "to hit an index" and filter the rest on the client if doing so leaks out-of-scope data or wastes bandwidth.

## 6. TLS: optimize connections, never skip verification

### 6.1. Fake optimization: disabling certificate checks

If LDAPS is slow or throws `SSLHandshakeException`, a dangerous "fix" is installing a trust-all `TrustManager` or disabling hostname verification. That is not a valid performance improvement; it allows the app to trust unverified endpoints, even while sending credentials.

**Preserve these requirements:**

- Trust only organization-approved CAs/certificates.
- Enforce hostname/SAN checks per TLS and provider policy.
- Reject expired/invalid certificates; never downgrade security when handshakes fail.
- Transmit simple-bind credentials only over protected connections when policy mandates TLS.
- Never forward credentials to unapproved referral endpoints.

If handshakes dominate latency, measure the **new connection rate** and use reuse/pooling compatible with TLS and identity. Never skip verification.

### 6.2. Example `LdapContextSource` with timeouts and strict error policy

```java
import java.util.Map;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

public final class SafeLdapConfiguration {
    private SafeLdapConfiguration() {}

    public static LdapTemplate create(
            String ldapsUrl,
            String baseDn,
            String serviceDn,
            String servicePassword) throws Exception {

        if (ldapsUrl == null || !ldapsUrl.startsWith("ldaps://")) {
            throw new IllegalArgumentException(
                    "This example requires a trusted LDAPS endpoint");
        }

        LdapContextSource source = new LdapContextSource();
        source.setUrl(ldapsUrl);
        source.setBase(baseDn);
        source.setUserDn(serviceDn);
        source.setPassword(servicePassword);
        source.setReferral("ignore");

        // Do not enable native JNDI pooling just for speed.
        // Pool, TLS, and context types must be evaluated separately.
        source.setPooled(false);

        // Properties for standard JNDI LDAP providers (Oracle/OpenJDK).
        source.setBaseEnvironmentProperties(Map.of(
                "com.sun.jndi.ldap.connect.timeout", "2500",
                "com.sun.jndi.ldap.read.timeout", "4500"
        ));

        // When instantiating outside Spring IoC, initialize the context source.
        source.afterPropertiesSet();

        LdapTemplate template = new LdapTemplate(source);
        template.setIgnoreNameNotFoundException(false);
        template.setIgnorePartialResultException(false);
        template.setIgnoreSizeLimitExceededException(false);
        return template;
    }
}
```

**Scope of this example:** checking only the `ldaps://` prefix does not prove an endpoint is trusted or its certificate is valid; deployers **must configure trusted truststores/SSL contexts, hostname verification, and TLS policies** in the JVM/provider. An `ldaps://` URL does not replace those checks. Never log `servicePassword`, never commit secrets to source control, and never copy illustrative timeouts blindly across all environments.

Specifically, `setIgnoreSizeLimitExceededException(false)` overrides `LdapTemplate`'s default (which typically ignores size limits). Setting it to `false` here illustrates a **contract requiring complete results**. For use cases intentionally fetching **top N** or bounded lists, a different policy is valid as long as the API declares its limits and coverage explicitly.

### 6.3. Pooling must preserve identity and channel security

Pooling saves repeated TCP/TLS setups and binds, but introduces:

- **Stale connections:** sockets closed while idle by a server or load balancer, causing resets/timeouts on the next request.
- **Pool exhaustion:** requests waiting too long for connections, breaching overall SLAs.
- **Identity confusion:** a context created under one identity being reused for another user.
- **TLS/StartTLS state:** security state altered after context creation may not be tracked properly by native JNDI pooling.

Spring LDAP provides `PoolingContextSource`/version-specific pooling support with connection validation. Both Spring LDAP and JNDI documentation warn **against using native JNDI pooling for contexts that execute StartTLS or change authentication properties after connection creation**. `AbstractContextSource.setPooled(true)` enables native JNDI pooling, which is not a safe default across all TLS setups.

A sound pooling policy:

1. Separate **fixed service-account contexts** from **user authentication bind contexts**.
2. Use a pool with connection validation/invalidation where supported; verify actual server/LB idle timeouts.
3. Configure active/idle limits, borrow wait timeouts, and overall deadlines; monitor borrow timeout rates.
4. Never place/return per-user authenticated contexts into an uncontrolled shared pool.
5. Enable reuse only for TLS/StartTLS modes and identities confirmed supported by provider docs; test security and secret rotation.

**Crucial point:** `PoolingContextSource` assumes its pooled read-only/read-write contexts share a stable authentication environment. Wrapping a `ContextSource` whose `AuthenticationSource` varies per thread/user risks keeping the first caller's credentials for subsequent requests—a severe authorization bug, not a minor performance issue.

## 7. Never skip authentication or authorization checks for throughput

### 7.1. Authentication bind vs. LDAP Add

"Bind" has two meanings:

- LDAP **BindRequest** authenticates a principal with credentials.
- `LdapTemplate.bind(...)` creates an entry via an LDAP **AddRequest**.

Never skip authentication steps or reuse another user's authenticated context just to cut bind counts. At login, reject empty passwords before performing a simple bind; some servers permit anonymous/unauthenticated binds if callers fail to guard inputs.

### 7.2. Service account privileges do not replace caller authorization

Suppose the service account has permission to modify `member` on LDAP groups. That does not mean **every HTTP caller** is allowed to add themselves to an admin group. Skipping application-layer authorization to shave latency allows unauthorized actions even though the LDAP Add/Modify succeeds.

```text
HTTP caller
     │
     ▼
Application authentication
     │
     ▼
Authorization: is caller permitted to act on this group?
     │
     ▼
Service account runs LDAP Modify within ACL scope
     │
     ▼
Verify result / audit
```

**Valid optimizations** include precomputing slowly changing permissions per policy, controlled caching, and indexed lookups—**never** deleting permission checks or running as an admin account "to avoid `NoPermissionException`".

### 7.3. Login session caching is not password caching

An application can maintain an authenticated session or token per policy instead of re-binding to LDAP on every HTTP request. However, you must define:

- Session lifetime, idle timeouts, and revocation conditions.
- Behavior when accounts are locked, disabled, or passwords change.
- How group memberships or dynamic permissions are re-verified.
- Token protection, device management, and point-in-time authorization policies.

Never cache `password -> true` indefinitely or store plaintext passwords to reduce LDAP load. Above all, never share User A's login cache entry with User B due to an under-scoped cache key.

## 8. Never swallow exceptions just to return faster

### 8.1. Three states to distinguish

```text
LDAP Search
  ├── Succeeded, no matching entries → [] (within searched scope)
  ├── Succeeded, complete entries    → valid data
  └── Could not complete or completeness uncertain
       ├── PartialResultException   (referral)
       ├── SizeLimitExceededException / TimeLimitExceededException
       ├── CommunicationException / ServiceUnavailableException
       └── NameNotFoundException due to wrong search base
```

If code does:

```java
try {
    return ldapTemplate.search(query, mapper);
} catch (RuntimeException ignored) {
    return java.util.List.of(); // WRONG: outage turns into "no data".
}
```

p95 may look better, yet **the error rate has been disguised**. A downstream sync process might assume every user was deleted and trigger destructive cleanup.

### 8.2. Understanding `LdapTemplate`'s three "ignore" flags

Per Spring LDAP Javadoc:

| Flag | Default | What to consider |
| --- | --- | --- |
| `setIgnoreNameNotFoundException` | `false` | Enabling can hide non-existent search bases/OUs |
| `setIgnorePartialResultException` | `false` | Enabling can return data while referrals remain unfollowed |
| `setIgnoreSizeLimitExceededException` | `true` | Fits queries intentionally setting a count limit; unsafe when promising complete results |

**Do not assume** setting `ignorePartialResultException(true)` follows referrals successfully. It merely allows the search to return while ignoring `PartialResultException`; callers may remain unaware that data in another naming context is missing.

When an endpoint **intentionally** returns "at most 50 entries", the limit is part of the contract. When an endpoint promises "all group members", **that exact same limit** breaks correctness unless incomplete/paging status is surfaced.

### 8.3. Distinguishing LDAP exceptions from Spring DAO exceptions

Exceptions such as `org.springframework.ldap.PartialResultException`, `CommunicationException`, and `NameNotFoundException` inherit from `org.springframework.ldap.NamingException`, **not automatically** from `org.springframework.dao.DataAccessException`.

Never catch `DataAccessException` assuming all LDAP failures are covered. If an adapter maps exceptions into a DAO contract, do so explicitly and preserve `cause`. Unit tests must prove network failures do not turn into "no entry found" or "wrong password".

## 9. Paging, count limits, and completeness

Loading hundreds of thousands of entries into a single `List` strains memory and the network; conversely, fetching 100 entries and calling it "all" is wrong.

### 9.1. Distinguishing top N from a full scan

| Contract | Correct strategy | What must be disclosed |
| --- | --- | --- |
| UI suggestion picker ≤ 20 people | Narrow scope/filter, sensible `countLimit` | Display limit and how to refine search |
| Navigable list pages | Paging when supported by server | Cookie/`hasMore`, continuation status |
| Full user export | Paged results until completion | Completion status, source/domain coverage, errors, and consistency |
| Membership audit for authorization | Ensure complete sources and scope per permission model | Never use partial results for authorization decisions |

LDAP **Simple Paged Results** (RFC 2696) fetches pages via cookies; claiming full traversal under that mechanism requires completing the cookie sequence properly. Exhausting pages from one LDAP server **does not** mean referrals to other servers were followed, nor does it guarantee a consistent snapshot when entries mutate between pages.

### 9.2. Streams do not automatically guarantee completeness or resource cleanup

Streaming APIs (`LdapClient` or `LdapTemplate.searchForStream` in supporting versions) can avoid buffering all entries in memory, yet you must check **resource lifecycles** and stream/context closing rules in your version's Javadoc. Faster streaming also does not eliminate size/time limits, paging, referrals, or ACLs.

With ODM, mappers may read extra attributes or perform heavy object conversions. Profile mapping costs and fetch only needed fields, without dropping validation, `objectClass`, or attributes required to verify entry validity.

## 10. Conditional caching: cutting LDAP round trips while preserving correctness

Caching can deliver massive gains when many requests read identical data; it is also a major source of risk when permission-sensitive data goes stale.

### 10.1. Questions to ask before caching

- Is the data **public directory metadata**, profile fields, or **membership/authorization**?
- How stale is the cache allowed to be? Must a group change take effect immediately or within minutes?
- Does the cache key include **tenant/domain, base DN, scope, filter, identity, and caller permissions** where required?
- Is there invalidation or versioning when entries change DN, users get locked, or groups change?
- Could a `not found` result become stale right after user provisioning?
- Could partial/error outcomes get cached as successes?

### 10.2. Cache decision table

| Data | Stale risk | Recommended policy |
| --- | --- | --- |
| Public display name, rarely changed | Typically low | Bounded TTL, tenant-scoped keys |
| User profile details | Medium | TTL/invalidation, privacy controls |
| High-privilege group membership | High | Very short TTL or direct read; revocations must honor policy |
| Account lock/disabled status | High | Never use stale cache to bypass revocation policy |
| Entry absent (negative cache) | Breaks immediately on provisioning | Conservative TTL, invalidate on creation |
| `PartialResultException`/timeout results | Not valid data to cache | Never store as an "empty list" cache hit |

**Cache stampedes** also need handling, e.g., concurrent misses on one key hammering the LDAP server. Use single-flight coalescing, TTL jitter, and concurrency caps—never let one tenant receive data from another tenant's cache key.

### 10.3. Access control in the cache must be designed in

Suppose the service account sees all OUs while caller A may view only department A's OU. Caching solely by `uid` and returning entries fetched by the service account could leak restricted data to caller B. Therefore:

- Cache only data whose **visibility scope is defined** or already verified for the caller.
- When results depend on permissions, include identity, tenant, or permission version in keys/lookups per policy.
- ACL, group, or account-status changes must trigger invalidation or stay within acceptable staleness bounds.
- Test cross-user/tenant access and permission revocation scenarios.

Never skip authorization checks on cache hits simply because cache reads are fast.

## 11. Write correctness: never alter Modify semantics to go faster

### 11.1. Adding a value is not replacing the whole attribute

Suppose an LDAP group holds:

```text
member = {A, B}
```

Two concurrent requests add C and D:

```text
Correct:   ADD_ATTRIBUTE member:C, ADD_ATTRIBUTE member:D
           → if valid, yields {A, B, C, D}

Dangerous:
    T1 reads {A, B} → REPLACE {A, B, C}
    T2 reads {A, B} → REPLACE {A, B, D}
           → last write can silently drop C
```

With `LdapTemplate.modifyAttributes(Name, ModificationItem[])`, choose `DirContext.ADD_ATTRIBUTE`, `REMOVE_ATTRIBUTE`, or `REPLACE_ATTRIBUTE` accurately. `REPLACE_ATTRIBUTE` replaces **the entire value set for that attribute**, not a single value. Never swap a "slower but correct" modification for an unchecked replace just to cut round trips.

### 11.2. Prechecks before Add do not eliminate race conditions

```text
Request A: lookup DN → not found
Request B: lookup DN → not found
Request A: LdapTemplate.bind(DN, ...) → success
Request B: LdapTemplate.bind(DN, ...) → NameAlreadyBoundException (68)
```

The server arbitrates Add uniqueness at write time. A precheck helps UX, but **does not guarantee uniqueness** under concurrent writers. Skipping `NameAlreadyBoundException` handling to shrink code or treating it as success risks claiming an entry created by a different request.

### 11.3. Lost response after write does not mean the command didn't run

```text
Client → LDAP Add/Modify/Delete → server applies successfully
Client ← response lost / socket timeout
Client receives CommunicationException
```

If retried blindly:

- Add may fail with `NameAlreadyBoundException` because the first attempt already created the entry.
- Modify may re-apply, conflict, or overwrite newer changes from another writer.
- Delete may fail with `NameNotFoundException` because the entry is already gone.

Therefore, for unknown write outcomes, **reconcile state**, use idempotency keys/workflows where needed, and verify versions/ownership before retrying. Never apply read-only retry policies to write operations.

## 12. Timeouts, retries, and circuit breakers: protecting both speed and correctness

### 12.1. Choosing the right timeouts

| Type | Purpose | Caveat |
| --- | --- | --- |
| `com.sun.jndi.ldap.connect.timeout` | Caps connection wait in standard JNDI LDAP providers | Not an end-to-end service deadline |
| `com.sun.jndi.ldap.read.timeout` | Caps response wait at the provider layer | Timeout does not prove the server skipped a write |
| `LdapQueryBuilder.timeLimit(...)` | Search time limit (milliseconds) | Does not replace read timeout |
| HTTP/request deadline | Overall budget across pool, bind, query, retries, mapping | Must flow top-down |

Raising every timeout to "lower error rates" can drive **higher p99 latency** and tie up connections too long. Setting timeouts too low triggers false errors; calibrate against real loads, response sizes, and network conditions.

### 12.2. Conditional retries

A proper resilience strategy combines bounded attempts, backoff, jitter, an overall timeout, and an error classifier:

| Error | Retry same request? | Explanation |
| --- | --- | --- |
| Transient network drop during **reads** | Conditional | Recoverable, must obey overall deadline |
| Server busy / temporarily unavailable | Conditional | Avoid amplifying an outage |
| Invalid TLS certificate or hostname | No | Fix security configuration |
| Wrong bind credentials | No | Retries can trigger account lockouts |
| LDAP insufficient access rights `50` | No | Not a transient error |
| Non-existent DN/search base `32` | Usually no | Check configuration, state, and provisioning flow |
| Unfollowed referral due to policy | Do not retry blindly | Fix coverage/referral policy |
| Lost response **after sending write** | Not automatically | Write outcome is indeterminate |

Circuit breakers and bulkheads help during sustained LDAP slowdowns by shedding load. However, **fallbacks** when a breaker opens must preserve security semantics. For authorization decisions, "could not reach LDAP" **does not** mean "the user needs no checks"; usually fail closed or report inability to verify, per designed policy.

## 13. Anti-pattern counterexample: never swallow exceptions into empty results

The service below distinguishes "entry absent" from "LDAP could not be checked". A `lookup` on a valid DN may return `Optional.empty()` on `NameNotFoundException`; network errors propagate as infrastructure failures.

```java
import java.util.Optional;
import javax.naming.Name;
import javax.naming.directory.Attribute;

import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.NameNotFoundException;
import org.springframework.ldap.ServiceUnavailableException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class SafePersonLookup {
    private final LdapTemplate template;

    public SafePersonLookup(LdapTemplate template) {
        this.template = template;
    }

    public Optional<String> findCn(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("Invalid uid");
        }

        Name dn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        try {
            String cn = template.lookup(dn,
                    (AttributesMapper<String>) attrs -> {
                        Attribute value = attrs.get("cn");
                        if (value == null || value.size() == 0) {
                            throw new IllegalStateException(
                                    "Entry exists but lacks cn");
                        }
                        return value.get().toString();
                    });
            return Optional.ofNullable(cn);
        } catch (NameNotFoundException ex) {
            return Optional.empty(); // Per lookup's own contract.
        } catch (CommunicationException | ServiceUnavailableException ex) {
            throw new DirectoryUnavailableException(ex);
        }
    }

    public static final class DirectoryUnavailableException
            extends RuntimeException {
        public DirectoryUnavailableException(Throwable cause) {
            super("LDAP unavailable", cause);
        }
    }
}
```

For `search`, add explicit policies for `PartialResultException`, `TimeLimitExceededException`, `SizeLimitExceededException`, and missing search bases. Never use an empty result from a failed search as proof of "no membership" or "no account".

## 14. Mandatory regression test suite before accepting optimizations

### 14.1. Performance and safety test matrix

| Test ID | Scenario | Invariant to preserve |
| --- | --- | --- |
| SEC-01 | LDAPS cert issued by trusted CA, valid SAN | Succeeds |
| SEC-02 | Untrusted, expired, or hostname-mismatched cert | Rejected; no trust-all |
| SEC-03 | StartTLS fails | No plaintext simple bind |
| SEC-04 | Users A/B have different permissions | No context/cache cross-leak or unauthorized reads |
| SEC-05 | Account locked or permissions revoked | No access granted from stale cache beyond policy |
| LDAP-01 | Search filter contains `*`, `(`, `)`, backslash | Escaped properly; no LDAP injection |
| LDAP-02 | DN contains commas or special characters | `LdapNameBuilder` constructs valid DN |
| LDAP-03 | Entry resides in a deep child OU | Search scope does not drop business data |
| LDAP-04 | Valid base, non-matching filter | Returns valid empty list |
| LDAP-05 | Wrong search base/OU | `NameNotFoundException` is not silently ignored |
| LDAP-06 | Referral exists to domain B | Domain A data is not labeled as complete dataset |
| LDAP-07 | Size/time limit reached | Truncated data is not returned as complete |
| DATA-01 | Two writers concurrently Add same DN | One Add succeeds, conflict detected |
| DATA-02 | Two writers concurrently add group members | No members lost from full REPLACE |
| DATA-03 | Lost response after successful Add | No blind write retry |
| PERF-01 | Normal load, cache hits/misses | p95/p99 and LDAP operation counts measured |
| PERF-02 | Stale connection in pool | Broken connections evicted, deadlines honored |
| PERF-03 | LDAP outage, high concurrency | Bounded retries, no unbounded load amplification |
| PERF-04 | Cache invalidation after permission change | Revocation lag aligns with defined policy |

A change counts as an **improvement** only when performance metrics improve against defined criteria **and** all security/correctness tests still pass.

### 14.2. Illustrative unit test: network errors never become "no user"

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import javax.naming.Name;
import org.junit.jupiter.api.Test;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

class SafePersonLookupTest {
    @Test
    @SuppressWarnings("unchecked")
    void networkFailureCannotBeOptimizedIntoEmptyResult() {
        LdapTemplate template = mock(LdapTemplate.class);
        when(template.lookup(
                any(Name.class), any(AttributesMapper.class)))
                .thenThrow(new CommunicationException(
                        new javax.naming.CommunicationException(
                                "Simulated network failure")));

        SafePersonLookup service = new SafePersonLookup(template);

        assertThrows(
                SafePersonLookup.DirectoryUnavailableException.class,
                () -> service.findCn("an"));
    }
}
```

This unit test verifies **error-handling intent**, not actual socket timeouts. Separate integration/fault tests against an LDAP test server or permitted network proxy are needed to test connect/read timeouts, TLS validation, referrals, and lost responses after writes.

### 14.3. Testing query optimizations by comparing result sets

Suppose you replace a directory-wide `SUBTREE` query with multiple narrower-base queries. Create test data with users in:

```text
ou=people,dc=example,dc=org
ou=engineering,ou=people,dc=example,dc=org
ou=contractors,dc=example,dc=org
```

Define the **business-expected user set** and compare stable sets/identities between the old and new implementations. Never compare `size()` alone: two lists of identical length can contain different people or duplicates. Account for server referrals/replication and attributes used in filter conditions.

### 14.4. Testing pooling and caching across distinct identities

- Create users A/B with different ACLs and readable data; interleave requests to detect identity leakage.
- Test contexts after the LDAP server/load balancer idle timeout; measure stale-connection rates and invalidation behavior.
- Modify memberships right after a cache hit; verify the bounded window during which old data can be served.
- Trigger concurrent cache misses to verify whether requests cause a stampede.
- Test logout, account lockout, and service secret rotation; ensure no code path uses old credentials/contexts outside policy.

These are **correctness-first, performance-second** tests. Disabling them to get a "green" benchmark invalidates the measurements.

## 15. 7-step optimization workflow

1. **Write the contract:** what data must the query return, across what scope, under what permissions, and with what completeness and staleness policies?
2. **Set SLOs/metrics:** per-operation p95/p99, peak load, error rate, connection counts, and bytes/entries.
3. **Measure baseline:** capture representative workloads covering both normal runs and network/referral failures.
4. **Locate the bottleneck:** excessive TLS handshakes, pool wait, unindexed searches, overly broad filters, heavy mappers, cache misses, or retry storms.
5. **Select grounded changes:** narrow search **within the right scope**, fetch only needed attributes, add indexes, paginate, cache safely, validate pools, and enforce deadlines.
6. **Run correctness + security tests:** negative TLS tests, ACL/tenant isolation, complete results, concurrent writes, network errors, and cache invalidation.
7. **Compare under identical load and roll out with monitoring:** measure before/after, watch error/partial ratios, and roll back if invariants break.

Example decision flowchart:

```text
Latency problem?
       │
       ▼
Actual bottleneck measured?
       ├── No  → profiling/metrics first
       └── Yes
            │
            ▼
Does the change preserve TLS/auth/ACL, scope, completeness, and data integrity?
       ├── No  → reject approach; choose another optimization
       └── Yes
            │
            ▼
Benchmark improved AND security/correctness tests all PASS?
       ├── No  → investigate or roll back
       └── Yes → roll out with monitoring
```

## 16. Practical scenarios

### A. "Disabling certificate verification makes queries faster"

**Assessment:** Wrong direction. If handshakes are slow, measure new connection rates, configure compatible pooling, check network paths, and evaluate TLS session reuse (if supported by the provider). Fix the truststore/hostname when certificates fail. Never accept unverified endpoints.

### B. "Ignore `PartialResultException` so list pages always return data"

**Assessment:** Valid as a business decision **only when** the endpoint explicitly accepts local or incomplete results, exposes clear metadata, and is not used for authorization or reconciliation. Never apply globally to forest-wide syncs or complete group lookups.

### C. "Make the pool unbounded to eliminate pool waits"

**Assessment:** Can exhaust server connections/threads while increasing stale contexts. Set active/idle limits, borrow timeouts, and validation, and load-test both client and server while keeping authentication identities isolated.

### D. "Cache group memberships for 24 hours to avoid querying LDAP"

**Assessment:** Valid only if permission policies tolerate a 24-hour revocation lag, which is rarely acceptable for sensitive privileges. Implement TTLs, invalidation, versioning/recheck rules, and test permission revocation.

### E. "Replace 2 Modifies with 1 REPLACE to cut round trips"

**Assessment:** If `REPLACE` is built from stale state or partial attributes, concurrent updates can be lost. Use proper `ModificationItem` operations or reliable concurrency controls; measure gains only after verifying data is never unintentionally overwritten.

### F. "Return `[]` on LDAP timeout for an authorization endpoint"

**Assessment:** Unacceptable. `[]` means no matching entries in a valid search, whereas a timeout means unable to verify. Apply explicit error policies and fail closed per business rules instead of turning an outage into a confident-looking authorization decision.

## 17. Pre-production checklist for optimizations

- [ ] Query scope, filter types, DNs, and matching rules are clearly documented and faithful to business rules.
- [ ] TLS/LDAPS or StartTLS is configured properly with CA/hostname verification; no trust-all.
- [ ] Service account follows least privilege; HTTP caller authorization remains enforced.
- [ ] Per-user authentication binds are never cached or shared across wrong-identity contexts.
- [ ] Pools have bounds, validation, and timeouts; no native pooling for StartTLS or state-mutating contexts unless supported.
- [ ] Search base/scope/attributes are narrowed only when all required objects are still found accurately.
- [ ] Filters and DNs are escaped via proper builders; special-character inputs are tested.
- [ ] Queries with count/time limits or paging explicitly represent completeness and errors.
- [ ] Referrals/partial results are never silently ignored when used for analytics, sync, or authorization.
- [ ] Caches use identity/tenant/ACL-aware keys, TTLs, and invalidation; outages are never cached as empty results.
- [ ] Retries have deadlines/backoff and load limits; unknown-outcome writes are never retried blindly.
- [ ] Schema, ACL, concurrent Add/Modify, and post-disconnect unknown-state tests all PASS.
- [ ] Baselines and before/after comparisons cover p50/p95/p99, throughput, error rates, and correctness/security regressions.
- [ ] Logs/traces omit passwords, tokens, sensitive DNs, and PII filters; correlation IDs are available for investigation.

## 18. Self-assessment questions

**Question 1.** Why is `setIgnorePartialResultException(true)` not a general-purpose optimization for multi-domain queries?

**Answer:** It lets searches return when referrals have not been followed; incomplete lists must not be treated as covering the full business scope.

**Question 2.** If `LDAP p95` drops after narrowing scope from `SUBTREE` to `ONELEVEL`, are the results guaranteed correct?

**Answer:** No. If entries live in child OUs, `ONELEVEL` misses them. Result sets must be verified against representative data.

**Question 3.** Should an admin-privileged LDAP account be used to eliminate ACL errors and improve performance?

**Answer:** No. That is privilege escalation, not optimization. Use least privilege and explicit caller authorization.

**Question 4.** Why is pooling per-user authentication contexts dangerous?

**Answer:** Contexts carry identity state; improper pooling can reuse a prior request's credentials for a later request and leak permissions.

**Question 5.** Can caching `memberOf` speed things up? What are the conditions to use it safely?

**Answer:** It can reduce queries, provided you enforce TTLs, revocation handling, identity/tenant-scoped keys, sensitivity rules, and invalidation.

**Question 6.** Why must a `CommunicationException` after an Add command not be retried immediately?

**Answer:** The server may have already added the entry while the response was lost. Check state or idempotency before retrying.

**Question 7.** Why can enabling `setIgnoreSizeLimitExceededException(true)` be right for `top 20` yet wrong for `export all`?

**Answer:** For top 20, the limit is a declared contract; for export all, ignoring the limit can return incomplete reports that callers assume are complete.

**Question 8.** Does raising pool size automatically lower latency?

**Answer:** No. A larger pool can increase server load and stale connections. Measure pool wait, server saturation, validation, limits, and tail latency.

## 19. References

- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `base`, `searchScope`, `attributes`, `countLimit`, `timeLimit`, and filters.
- [Spring LDAP API — `LdapQueryBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/query/LdapQueryBuilder.html): filter value escaping and query configuration.
- [Spring LDAP API — `LdapNameBuilder`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/support/LdapNameBuilder.html): safe DN/RDN construction.
- [Spring LDAP API — `LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): search, modify, and exception-ignore flags.
- [Spring LDAP — Pooling Support](https://docs.spring.io/spring-ldap/reference/pooling.html): pool limits, validation, connection failures, and custom authentication.
- [Spring LDAP API — `AbstractContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/AbstractContextSource.html): `setPooled`, `setReferral`, and context configuration.
- [Oracle JNDI LDAP — Connection Pooling](https://docs.oracle.com/javase/jndi/tutorial/ldap/connect/pool.html): warnings about pooling with StartTLS and authentication state changes.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, `LdapTemplate`, and `LdapClient`.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Modify, referrals, limits, and result codes.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): securing LDAP authentication.
- [RFC 2696 — Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696): LDAP result pagination.

**Key takeaway:** Optimizing Spring LDAP means **cutting overhead while preserving the semantics and protection guarantees of every operation**. Measure real bottlenecks, narrow queries within the true scope, apply pools/caches/paging under strict control, and uphold TLS, authentication, authorization, exception handling, completeness, and data integrity. A fast result that drops data or weakens security is not a performance improvement.
