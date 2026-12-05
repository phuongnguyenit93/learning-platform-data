# PartialResultException and the Risk of Ignoring Incomplete Data

In the **Referrals and Topology** chapter of **SPRING_DATA_LDAP**, a Java application accessing a directory via a Spring Data LDAP repository or `LdapTemplate` may encounter `PartialResultException` during a search. A common reaction is to enable `LdapTemplate.setIgnorePartialResultException(true)` so queries do not fail. While this can be appropriate for a narrowly scoped dataset, it can also **mask the fact that results do not cover all required LDAP branches or servers**.

This is especially dangerous when an application relies on Search results to synchronize employees, determine group membership, grant/revoke permissions, or decide to delete data. A list containing 80 entries could be all 80 matching entries, or it could be the 80 entries read before the LDAP client hit an unhandled **continuation reference**.

**Goal:** understand the cause of `PartialResultException`, its relationship to referrals and multi-naming-context directory structures, referral-handling policies in JNDI/Spring LDAP, the real meaning of ignoring the exception, and how to design contracts and tests so **partial results are never silently treated as complete results**.

## 1. Foundation: One LDAP URL Does Not Necessarily Hold All Data

LDAP stores **entries** in a directory tree (*Directory Information Tree*, DIT). Each entry has a DN (Distinguished Name) and attributes governed by schema/`objectClass`. A deployment may have multiple:

- **Naming contexts/partitions**: data branches with their own DN suffix, such as `dc=example,dc=org` and `dc=partners,dc=example,dc=org`.
- **LDAP servers**: nodes serving individual partitions; a node may hold replicas or only know how to point clients to another node.
- **Domains** in multi-domain environments: account and group data distributed across domains; a query to a specific domain controller does not automatically span the entire forest.
- **Referrals**: information directing the client to another LDAP URL to continue an operation at the appropriate location.

Illustrative hypothetical topology:

```text
                      Spring Data LDAP Application
                               |
                      ldaps://ldap-a:636
                               |
                    Server A / naming context
                     dc=example,dc=org
                               |
                   ou=people,dc=example,dc=org
                     |                  |
              uid=an, uid=mai     Referral / reference
                                        |
                               ldaps://ldap-b:636
                                        |
                            Server B / naming context
                           dc=partners,dc=example,dc=org
                                        |
                                     uid=binh
```

If the application only reads An and Mai and cannot query Server B, an "all employees list" API may reach the wrong conclusion about Binh. Meanwhile, an API to "find people in `ou=people,dc=example,dc=org` on Server A" might **only need Server A's data**. Thus, **completeness must be defined by the business contract and expected topology**, not merely by whether a Java method successfully returns a `List`.

### 1.1. A Referral Is a Pointer, Not a User Entry

An LDAP server can indicate that data or part of the search scope resides elsewhere. In practice, there are:

- **Search continuation references** in a Search result stream, indicating where the client should continue searching.
- **Referral results** (typically associated with LDAP result code `10`) when the server returns a redirection result.
- **Referral entries** or directory-specific mechanisms, depending on the implementation.

These cases are related but **must not be conflated**. A `SearchResultReference` during a Search does not necessarily mean `SearchResultDone` will have result code `10`; the provider may throw an exception when handling references even after returning some entries.

For example, an LDAP referral URL can specify a host and DN:

```text
ldap://ldap-b.example.org:389/dc=partners,dc=example,dc=org
```

The URL in a referral is information returned by the directory, **not a target that is always trusted**. If a referral is to be followed, you must check permitted hostnames, TLS connections and certificates, credential-forwarding policies, timeouts, and hop limits.

## 2. What Does PartialResultException Actually Indicate?

`javax.naming.PartialResultException` is a JNDI exception thrown when the provider cannot complete or fully process part of the results, commonly occurring with **unprocessed continuation references/referrals**. Spring LDAP has a corresponding `org.springframework.ldap.PartialResultException` in its JNDI exception-translation mechanism.

When calling `LdapTemplate.search(...)`, iterating through results may trigger the exception **after the server has already sent some entries**. For callers, the key points are:

1. **Receiving entries does not mean the entire scope was processed.**
2. **The exception does not mean already-received entries are wrong**, but the overall result set cannot be considered complete.
3. **The cause may relate to referrals and provider/topology configuration**, not simply that "the LDAP server is broken".
4. **You cannot infer solely from the exception name that the server returned a specific LDAP result code.** JNDI can raise the error itself while handling continuation references.

A common message in JNDI environments is:

```text
org.springframework.ldap.PartialResultException:
  Unprocessed Continuation Reference(s)
```

Exception message details vary by provider/version and may contain internal specifics. Do not parse this message string to infer an LDAP code or attach `result_code=10`, `32`, or `52` without a reliable response source.

### 2.1. Difference from "Not Found" and Search Limits

| Symptom | Core meaning | Can the result set be treated as complete? |
| --- | --- | --- |
| Search succeeds, LDAP code `0`, returns 0 entries | No matching entries **within the scope actually searched**, subject to ACLs and config | Can conclude no match in the completed scope; **do not** extrapolate to unsearched partitions |
| `PartialResultException` | Part of the results/continuation references was not fully processed | **No**, must handle or report incomplete status |
| `SizeLimitExceededException` or LDAP code `4` | Entry count limit hit | No, additional entries may exist |
| `TimeLimitExceededException` or LDAP code `3` | Server stopped searching due to time limit | No, evaluation may be unfinished |
| `NoSuchObjectException` or LDAP code `32` | Target/base DN does not exist or is invisible under access permissions | Not a successful 0-result Search; check base/ACLs |
| Socket timeout / TLS error | Connection lost or complete response not received | No, investigate infrastructure |

The name `PartialResultException` does not mean every incomplete result surfaces as this exact exception. A program that ignores `SizeLimitExceededException` or hits a timeout and keeps the collected list faces a similar risk.

## 3. Why Do Referrals Commonly Cause Errors When Searching Across Domains?

Imagine an application searching for a user with the filter:

```text
(&(objectClass=inetOrgPerson)(uid=binh))
```

If Binh's account resides in another naming context, Server A may:

1. Search only within the data partition it holds.
2. Send one or more continuation references/referrals to another server.
3. Have the JNDI client handle references per configuration (ignore, notify the application, or attempt to follow automatically).
4. If references remain unprocessed, the client may receive `PartialResultException`.

```mermaid
sequenceDiagram
    autonumber
    participant App as Service / LdapTemplate
    participant A as LDAP Server A
    participant B as LDAP Server B
    App->>A: Search(base, scope, filter)
    A-->>App: Entries An, Mai
    A-->>App: Search continuation reference to B
    alt Client can handle referral
        App->>B: Appropriate Search over secure connection
        B-->>App: Entry Binh
        App->>App: Merge results per policy
    else Client cannot handle
        App-->>App: PartialResultException may occur
    end
```

This is an illustrative model; it does not claim every LDAP server or query sends referrals. Many directories do not return referrals for a given base; some use Global Catalog, chaining, or replication instead. To know whether a Search depends on referrals, inspect **naming contexts, referral configuration, actual referral responses, and scope**.

### 3.1. Common Causes

- Base DN/scope points to a branch outside the server's direct management scope.
- Topology has multiple naming contexts or domains, and the server returns continuation references.
- JNDI is in a non-following mode/referrals are ignored, or `follow` mode is enabled but the client cannot connect/authenticate to the next endpoint.
- The referral endpoint is unreachable, certificate is invalid, bind credentials lack permissions, or DNS/firewall/timeout errors occur.
- The server has a specific referral policy; Search operations traverse aliases, partitions, or intermediaries differently from what the application expects.

Do not "fix" this by switching every query to an overly broad base like `dc=example,dc=org`. Broadening the base can increase referrals, add load, and make verifying data scope harder.

## 4. Referral Mechanisms in JNDI and Spring LDAP

JNDI supports the `java.naming.referral` environment property with these common values:

| Mode | General meaning | Risks / things to verify |
| --- | --- | --- |
| `ignore` | Provider does not actively follow referrals under this policy | Can raise `PartialResultException` when unprocessed continuation references remain |
| `follow` | Provider attempts to automatically follow handleable referrals | Connects to other endpoints; must ensure TLS, credentials, permissions, timeouts, and referral loop protection |
| `throw` | Notifies the application of referrals via `ReferralException` so it decides handling | Must implement compliant referral/context control logic; does not automatically return complete results |

These are **JNDI referral-handling policies**, not return values of an LDAP Search. The directory itself and the JNDI provider can limit referral chaining. For example, `follow` does not guarantee success when a referral leads to an unauthenticatable server or when data falls outside ACLs.

### 4.1. Configuring ContextSource to Handle Referrals Deliberately

Spring LDAP's `LdapContextSource` provides a way to configure the referral policy before executing queries. The example below is illustrative and **only suitable when the referral endpoint list belongs to a controlled topology**:

```java
import org.springframework.ldap.core.support.LdapContextSource;

LdapContextSource source = new LdapContextSource();
source.setUrl("ldaps://ldap-a.example.org:636");
source.setBase("dc=example,dc=org");
source.setUserDn("uid=app-reader,ou=services,dc=example,dc=org");
source.setPassword(bindPasswordFromSecretManager);
source.setReferral("follow");
source.afterPropertiesSet();
```

In a Spring application, let the container manage the bean lifecycle and supply passwords from a secret manager/runtime environment rather than hardcoding them. `setReferral("follow")` does not elevate access permissions and **does not automatically ensure referral connections are encrypted**. Using `ldaps://` for endpoint A does not guarantee referral URLs returned by A share the same scheme, trusted host, or valid certificate.

When strict security is required, you need mechanisms that permit referrals only to approved endpoints, enforce verified TLS, and control how credentials are used. If the library/provider lacks sufficient control, consider querying each preconfigured endpoint directly and merging results under explicit control.

### 4.2. Configuration Options That Are Not Equivalent

| Configuration | What does it control? | What can it NOT do by itself? |
| --- | --- | --- |
| `ContextSource.setReferral("follow")` | JNDI behavior when receiving a referral | Does not guarantee target servers are reachable or all entries are returned |
| `LdapTemplate.setIgnorePartialResultException(true)` | How Spring LDAP reacts to partial result exceptions during Search | **Does not follow referrals**, does not fetch missing entries |
| `LdapQueryBuilder.base(...)` / `@Entry(base=...)` | Branch to search by DN | Does not span queries across multiple domains if topology does not support it |
| `SearchControls.SUBTREE_SCOPE` | Search deeply beneath the chosen base | Does not mean "search every domain in the forest" |
| `countLimit`, `timeLimit` | Result count and time limits | Does not verify completeness and does not replace referral mechanisms |
| LDAP paging control | Retrieve multiple pages within a server-supported scope | Does not automatically merge all naming contexts/referrals |

In particular, never confuse **ignoring an exception** with **resolving its root cause**. The two operations have completely different data guarantees.

## 5. Why Is setIgnorePartialResultException(true) Dangerous?

Spring LDAP provides an option to ignore `PartialResultException` when processing Search results:

```java
LdapTemplate ldapTemplate = new LdapTemplate(contextSource);
ldapTemplate.setIgnorePartialResultException(true);
```

This option can make callers receive a seemingly normal `List` instead of an exception, even though one or more continuation references went unprocessed. It **does not ask the server to keep searching**, nor does it switch to another server to recover missing entries.

### 5.1. Risk Example During Employee Synchronization

Suppose a nightly sync service works as follows:

```text
Read "all" employees from LDAP
    -> Fetch existing UIDs in local database
    -> Any UID not appearing in LDAP is marked as terminated
```

Before referrals existed, Search returned 1,000 UIDs. After the directory partitions data across two domains, querying one server yields only 750 UIDs and hits continuation references. If the application ignores the exception, it may treat the remaining 250 people as **terminated**, leading to disabled accounts, revoked access, or erroneous data deletion.

The returned count **is not proof of completeness**. Even 1,000 results can be partial data if another naming context was missed.

### 5.2. Risk Example When Computing Group Permissions

An application checks a user's groups to decide document access. If Search fails to find memberships residing in domain B, interpreting "no result" as "not a group member" can cause **wrongful access denial**. In sensitive use cases, iterating incomplete data can lead to incorrect decisions in other ways, such as missing policy groups or merging partial copies.

**Rule:** errors regarding **data completeness** must be distinguished from **not found** results. Do not turn partial into empty or silently keep an incomplete list when business logic requires an accurate conclusion.

### 5.3. When Is Ignoring the Exception Reasonable?

Consider it only after **verifying** that continuation references lie outside the use case scope and cannot alter the answer. For example, an application intentionally manages only people belonging to **one specific naming context**, with documentation confirming that referrals to other naming contexts are out of scope.

Even then, this decision must be tested against a real topology, the ignorable scope documented, and directory configuration changes monitored. Avoid setting `setIgnorePartialResultException(true)` on a shared `LdapTemplate` used across multiple use cases if some use cases require complete cross-domain results.

## 6. Designing Search Results with an Explicit Completeness Contract

A function returning `List<Person>` **cannot represent** the difference between "search completed" and "only partially searched". When a use case must aggregate multiple partitions, build a contract carrying status:

```java
import java.util.List;
import java.util.Set;

enum Completeness {
    COMPLETE,
    PARTIAL,
    UNKNOWN
}

record DirectoryPerson(String uid, String displayName) {}

record DirectorySearchResult(
    List<DirectoryPerson> entries,
    Completeness completeness,
    Set<String> completedSources,
    Set<String> failedSources
) {}
```

This is an **application model**, not a built-in Spring Data LDAP class. `completedSources`/`failedSources` should hold **configured endpoint aliases** such as `people-primary` or `partners-primary`, never passwords or arbitrary referral URLs. Keep the set of source names bounded in the model and avoid letting users create uncontrolled metric label values.

A reasonable convention is:

- **COMPLETE:** every **required source in the contract** was queried successfully; all required pages completed with no unhandled errors or limits. Results are complete **only within the defined scope, point in time, and access permissions**.
- **PARTIAL:** one or more required sources, pages, or branches are known to be incomplete; the current list is insufficient to infer all results.
- **UNKNOWN:** completeness cannot be verified due to missing signals regarding topology, limits, or how the provider handled referrals.

Never mark `COMPLETE` simply because `LdapTemplate.search(...)` returned without throwing an exception—especially if `PartialResultException` was configured to be ignored. **You must know the expected topology and completeness policy upfront.**

### 6.1. Cases Requiring Controlled Failure

If a use case has authority to create/delete accounts, grant permissions, or compute sync diffs, the safe strategy is typically:

```text
If complete:
    Apply audited change plan
If partial / unknown:
    Do not run disable/delete/revoke steps based on missing data
    Report incomplete status and enqueue for reconciliation
```

For read-only display search APIs, you may choose to return the list alongside a warning that "results may be incomplete", provided the API contract and UI state it clearly. Never use HTTP 200 with an empty list to imply "no entries exist" when the query did not actually finish.

## 7. Spring LDAP Example: Preserving the Exception to Protect Results

Suppose an application uses `LdapTemplate` and needs to look up a person by UID within a defined OU:

```java
import java.util.List;
import javax.naming.directory.Attributes;
import javax.naming.NamingException;
import org.springframework.ldap.PartialResultException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class PersonDirectoryLookup {
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<DirectoryPerson> findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        try {
            return ldapTemplate.search(
                query,
                (AttributesMapper<DirectoryPerson>) attrs ->
                    new DirectoryPerson(
                        first(attrs, "uid"),
                        first(attrs, "cn")
                    )
            );
        } catch (PartialResultException ex) {
            throw new DirectorySearchIncompleteException(
                "Directory search could not process all references", ex);
        }
    }

    private static String first(Attributes attrs, String name)
            throws NamingException {
        var attr = attrs.get(name);
        return attr == null || attr.size() == 0
                ? null : String.valueOf(attr.get());
    }
}

class DirectorySearchIncompleteException extends RuntimeException {
    DirectorySearchIncompleteException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

This example places `DirectoryPerson` in the same package as the `record` defined in section 6 and assumes `ContextSource.base=dc=example,dc=org`. `SearchScope.SUBTREE` searches within the `ou=people` branch; the filter is built with `LdapQueryBuilder` to escape the UID value. Repositories/`LdapTemplate` do not replace verifying actual `objectClass`, schema, DNs, and ACLs.

For this handling to be meaningful, **ignoring `PartialResultException` must NOT be enabled** on the `LdapTemplate` used, because if the exception is swallowed at a lower layer, the adapter cannot recover the signal.

### 7.1. Deliberately Configuring LdapTemplate

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapTemplate;

@Configuration
class DirectoryLdapConfiguration {
    @Bean
    LdapTemplate ldapTemplate(ContextSource contextSource) {
        LdapTemplate template = new LdapTemplate(contextSource);
        template.setIgnorePartialResultException(false);
        return template;
    }
}
```

In a Spring Boot project that already has an `LdapTemplate` provided by auto-configuration or another bean, ensure only the appropriate configuration/bean is injected into the adapter. This example only illustrates the decision to **preserve the partial signal**, not that every project must define a new bean.

If the directory continually generates continuation references when the use case only needs one partition, the preferred solution is **fixing the base DN and endpoint and verifying scope**, before considering special exception handling. Do not address an entire unsearched domain B by ignoring notices from Server A.

## 8. Strategies for Searching Across Multiple Naming Contexts

No single option fits every topology. Choose a strategy according to **the data scope required by the use case**:

| Strategy | When appropriate | Conditions to conclude completeness |
| --- | --- | --- |
| **Single specific naming context** | Use case only searches a defined OU/partition | Correct base, query completes, no required branch skipped |
| **Controlled referral following** | Directory publishes complete referrals and client/provider support them | Every required referral is followed and succeeds without TLS/ACL/loop errors |
| **Query each configured source** | Multi-domain/multi-forest with a fixed list of sources | Every required source returns complete results; all pages and limits handled |
| **Global Catalog (Active Directory)** | Need to find objects across a forest for scopes/attributes served by GC | GC holds the needed data/attribute set and query scope is verified |
| **Sync service / read model** | Global search needs or long-lived stored results | Sync latency SLA, checkpoints, and health status are monitored |

### 8.1. Reading from Each Source and Merging

If the system knows the list of three required directories from trusted configuration, an adapter can implement logic such as:

```text
configuredSources = ["people-a", "people-b", "partners"]
entries = []
completed = []
failed = []

for source in configuredSources:
    try:
        result = searchAllPages(source, baseFor(source), filter)
        entries += result.entries
        completed += source
    catch error:
        failed += source

if failed is empty AND all sources/pages verified:
    completeness = COMPLETE
else:
    completeness = PARTIAL

return DirectorySearchResult(
    deduplicateByStableIdentifier(entries),
    completeness,
    completed,
    failed
)
```

This is **algorithmic pseudocode**, not a built-in API. Each `searchAllPages` must check referrals, size/time limits, paging cookies (if applicable), ACLs, and the final result. When merging, use an organization-defined stable identifier; do not assume `uid` is unique across all domains, and note that DNs can change on rename/move.

If one source is unavailable, retaining collected entries may serve a preview UI, but **never** allow deletions or permission revocations based on an incomplete list.

### 8.2. Global Catalog in Active Directory

An Active Directory forest can provide a **Global Catalog (GC)** for finding objects across multiple domains, typically on ports **3268** (GC over LDAP) and **3269** (GC over TLS). This is a different architectural choice from following referrals.

GC has important limitations: it does not necessarily provide **every attribute of every object**, and data can be affected by replication latency, ACLs, or how base/scope are set. If a use case needs an attribute absent from the **partial attribute set**, you may still need to query the domain controller owning the object. Switching the endpoint to the GC port **does not automatically solve** completeness for all data types.

### 8.3. Distinguishing Missing Data Due to Referrals from ACL-Hidden Data

Even without `PartialResultException`, the bind account might not see certain entries due to ACLs. That is a **complete result under the current account's permissions**, though it may not represent the entire directory. Therefore, a requirement for "all employees" must specify sources, scope, a read-authorized account, and replication/sync bounds.

## 9. Tracking Errors and Completeness in Operations

`PartialResultException` must be tracked separately from empty Searches or permission denials:

| Signal | How to record | Suggested action |
| --- | --- | --- |
| `partial_result` in Search | `operation=search`, `error_family=referral_partial` | Check referrals, naming contexts, and involved endpoints |
| Referral endpoint unreachable | `error_family=transport` or `tls` by root cause | Verify DNS/TLS/network; never disable certificate verification |
| `search` returns 0 entries, succeeds | `outcome=success`, `result_count=0` | Check filter/scope against business rules; do not assume partial |
| `sizeLimitExceeded` / `timeLimitExceeded` | `error_family=search_limit` | Narrow query or use paging if server-supported |
| Multi-source scope missing one source | `completeness=partial`, `failed_source_count=1` | Halt destructive steps; reconcile/retry under control |
| Full topology cannot be verified | `completeness=unknown` | Alert on data reliability; do not announce "sync complete" |

Example structured log with sensitive details stripped:

```json
{
  "event": "directory_search_finished",
  "operation": "search",
  "resource_kind": "person",
  "source_id": "partners",
  "outcome": "error",
  "error_family": "referral_partial",
  "completeness": "partial",
  "entry_count_collected": 83,
  "sources_expected": 3,
  "sources_completed": 2,
  "trace_id": "d54268e6aa9340f2"
}
```

Numbers in the example only illustrate **an application-managed multi-source aggregation run**; JNDI/Spring LDAP do not automatically provide `sources_expected` or `sources_completed`. Never record bind passwords, full DNs, filters containing user data, or unvalidated referral URLs in metrics. Use low-cardinality source aliases; trace IDs belong in logs/traces, not Prometheus labels.

The alerts that matter most are **an increasing rate of partial/unknown results** for critical use cases and **jobs reporting success without covering all required sources**. Alerting must not rely solely on `PartialResultException`: an application that swallows the exception makes exception charts look "clean" while data quality degrades.

## 10. Safe Referral Handling

Referrals can direct clients to hosts outside the expected topology. Automatically following every referral without control exposes the application to connecting to unintended endpoints, leaking network details or credentials depending on provider behavior.

Practical principles:

1. **Follow only approved sources:** configure an allowlist of permitted LDAP hosts/naming contexts and inspect referral targets before opening connections where architecture permits.
2. **Protect transport:** use verified LDAPS or StartTLS; validate CA and hostname on **every** connection to an allowed server.
3. **Least-privilege credentials:** never automatically forward privileged accounts to unverified endpoints. Check how JNDI/the provider handles credentials when following referrals.
4. **Limit hops and time:** prevent referral loops, long referral chains, or hung operations; distinguish Search timeouts from connect/read timeouts.
5. **Bound queries:** base DN, scope, RFC 4515-escaped filters, result limits, page limits, and source scope; never allow HTTP clients to supply arbitrary referral URLs.
6. **Publish completeness status:** if a required source fails, return an error or PARTIAL per contract—never silently proceed with dangerous operations.

Setting `java.naming.referral=follow` alone does not enforce all six principles above. When strict control over domains and credentials is needed, designing an adapter that queries preconfigured endpoints is much more transparent for testing and auditing.

## 11. Verifying Topology and Referrals with Tools

With OpenLDAP `ldapsearch`, you can proactively inspect each naming context. The example below uses illustrative endpoints and a read-only account:

```bash
# Read naming contexts advertised by the server (if permissions/policy allow).
ldapsearch -x -H ldaps://ldap-a.example.org:636 \
  -b "" -s base "(objectClass=*)" namingContexts

# Search within a specific branch; do not equate with the entire topology.
ldapsearch -x -H ldaps://ldap-a.example.org:636 \
  -D "uid=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=binh))" dn cn
```

If data resides on Server B, you can query it directly using the verified endpoint and base:

```bash
ldapsearch -x -H ldaps://ldap-b.example.org:636 \
  -D "uid=partner-reader,ou=services,dc=partners,dc=example,dc=org" -W \
  -b "dc=partners,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(uid=binh))" dn cn
```

These commands only verify server data and ACLs under the respective bind credentials. CLI results do not prove Spring/JNDI handles referrals the same way; CLI tools and JNDI can differ in referral policy, truststore, timeouts, and continuation-reference handling. Never test real bind passwords over unencrypted LDAP or disable certificate verification just to "see all" data.

### 11.1. Practical Diagnosis When Seeing PartialResultException

In order:

1. **Clarify the use case:** looking up one user in a specific OU, or aggregating an entire forest? Which scope is mandatory?
2. **Record base, scope, filter template, and endpoint ID** without exposing user data; verify `ContextSource.base` and `@Entry(base)`/query base.
3. **Check actual naming contexts and referrals** from the server to see whether targets fall inside the permitted topology.
4. **Cross-check JNDI configuration** (`ignore`/`follow`/`throw`), `setIgnorePartialResultException` state, and the code path Spring LDAP uses.
5. **Check the target endpoint:** DNS, port, TLS, bind permissions, ACLs, schema/`objectClass`, timeouts, and responses.
6. **Compare against direct queries to each verified source** to locate missed data.
7. **Choose the fix:** narrow the scope, handle referrals safely, or implement explicit multi-source querying; add completeness metrics and test cases.

Never catch `Exception` and unconditionally return `Collections.emptyList()`. Doing so turns topology failures into misleading business data.

## 12. Testing with Two Naming Contexts and Error States

To verify the problem accurately, integration tests need a test directory with **at least two branches/endpoints** or a real referral-emitting mechanism. Mocking an `LdapRepository` to return a list cannot prove topology completeness.

| Test case | Setup | Expected result |
| --- | --- | --- |
| Search within one complete OU | Server A holds all needed data | Accurate results, not partial within the committed scope |
| Search hits unhandled continuation reference | Server A returns entries and reference to B | When not ignored, exception/partial condition is clearly reported |
| Enable ignore partial | Same data/reference, exception ignored | Test demonstrates B entries may be missing; never marked COMPLETE |
| Follow referral succeeds | B reachable, valid TLS/Bind/ACLs | Results include entries from B per contract scope |
| Follow referral fails | B unreachable, cert error, or missing ACL | Returns error or PARTIAL/UNKNOWN; never claims complete |
| Second required source down | Adapter queries configured list A and B | `failedSources` contains B; destructive sync steps do not run |
| Search returns 0 entries and succeeds | Valid base, unmatched filter | 0 entries is not misclassified as `PartialResultException` |
| Entry count limit | Server enforces size limit or test has many entries | Not marked COMPLETE if results were truncated |
| Referral loop / chain too long | Topology contains a cycle | Stops at limit; clearly reports incomplete state |
| Directory allows reading only certain OUs | Restrictive ACLs | Contract defines permission scope; never claims full-forest completeness |
| Duplicate UID across two domains | Two sources share the same `uid` | Merged by stable ID; neither entry wrongly deleted |
| Referral URL points outside allowlist | Host/URL outside approved topology | Not automatically followed; reports anomalous config/topology |

In unit tests, you can create a fake adapter that throws `DirectorySearchIncompleteException` and verify the service **does not execute delete/revoke steps**. In integration tests, check both Spring LDAP exceptions and actual entry counts from each server. Tests that only assert "a List was returned" miss the most dangerous bugs.

### 12.1. Example of Completeness-Based Sync Guard

```java
public final class DirectorySyncService {
    private final DirectorySourceAggregator aggregator;
    private final LocalAccountReconciler reconciler;

    public DirectorySyncService(
            DirectorySourceAggregator aggregator,
            LocalAccountReconciler reconciler) {
        this.aggregator = aggregator;
        this.reconciler = reconciler;
    }

    public void reconcile() {
        DirectorySearchResult result = aggregator.loadAllRequiredPeople();
        if (result.completeness() != Completeness.COMPLETE) {
            throw new IllegalStateException(
                "Directory data is incomplete; destructive sync blocked");
        }
        reconciler.reconcileAgainst(result.entries());
    }
}

// Application interfaces to be implemented separately.
interface DirectorySourceAggregator {
    DirectorySearchResult loadAllRequiredPeople();
}
interface LocalAccountReconciler {
    void reconcileAgainst(List<DirectoryPerson> people);
}
```

The `DirectorySearchResult`, `Completeness`, and `DirectoryPerson` types were defined in section 6; for example, `reconcileAgainst` is the business operation being guarded. The crucial point is the **pre-write guard**: an incomplete sync run must never translate into account deletions or disablements.

## 13. Self-Check Questions

1. **Does `PartialResultException` mean the server returned no entries?** No. The client may have already received entries before encountering an unhandled continuation reference.
2. **Does `LdapTemplate.setIgnorePartialResultException(true)` fetch data from the referred server?** No. It only changes how Spring LDAP handles partial result exceptions.
3. **Does `java.naming.referral=follow` guarantee complete results?** No. It still depends on topology, TLS, reachability, permissions, timeouts, and provider handling.
4. **Why shouldn't "empty Search" and "partial Search" be conflated?** One case may genuinely have no matching entries, while the other failed to search the entire required scope.
5. **Is referral result code `10` always the exact same as `PartialResultException`?** No. Continuation references, LDAP results, and JNDI exceptions are related but not the same event.
6. **When is it acceptable to return partial data?** When the API contract permits it and explicitly indicates PARTIAL; it should not be used for deletion, revocation, or sensitive authorization decisions.
7. **Does searching with `SUBTREE_SCOPE` automatically search every domain?** No. Scope only defines the depth beneath the base actually processed by the client/server.
8. **Does Global Catalog solve every cross-domain missing-data case?** No. You must check forest scope, available attribute set, ACLs, and replication status.
9. **What should be monitored besides `PartialResultException` counts?** Per-job completeness, completed/failed source counts, search limits, and reconciliation outcomes.
10. **Why must tests involve two servers/naming contexts?** Because mocking a successful Search cannot expose another source being skipped or referrals failing to follow.

**Remember:** `PartialResultException` is a signal **not to assume a Search is complete**, usually linked to referrals/continuation references in an LDAP topology. Suppressing the exception with `setIgnorePartialResultException(true)` can make results look successful while silently omitting critical entries. In SPRING_DATA_LDAP, explicitly define required scope, manage referrals safely, track completeness, and block sensitive operations whenever data is only partially complete or unverified.
