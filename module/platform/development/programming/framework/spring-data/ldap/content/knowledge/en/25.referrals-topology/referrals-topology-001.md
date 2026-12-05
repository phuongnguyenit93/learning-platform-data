# Referrals and Continuation References in Search Results

In **SPRING_DATA_LDAP**, a Java application can read an LDAP directory tree using a Spring Data LDAP repository or `LdapTemplate`, mapping hierarchical entries by DN (*Distinguished Name*), `objectClass`, and schema into Java objects. However, not every branch in a logical naming tree is managed by the same LDAP server. When a query crosses boundaries between data partitions, the server may return a **referral** or a **search continuation reference** to inform the client that it needs to ask elsewhere.

This is especially important for broad-scope queries: receiving some entries does not necessarily mean all branches have been searched. This lesson helps you distinguish between the two response types, understand their relationship to LDAP topology, configure handling in JNDI/Spring LDAP, identify the risk of returning incomplete data, and design appropriate tests.

## 1. LDAP Topology: A Single Naming Tree Can Span Multiple Servers

LDAP organizes entries in a Directory Information Tree (*DIT*). Each entry has a unique DN **within the managed namespace**, for example:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=mai
│   └── uid=an
└── ou=remote
    ├── uid=linh
    └── uid=hoa
```

The full path to an entry is `uid=linh,ou=remote,dc=example,dc=org`. The diagram above only represents the **logical naming tree**; how the data is actually stored may differ:

```text
                 Spring Data LDAP Application
                            |
                            v
             Server A: ldap-a.example.org
             Naming context: dc=example,dc=org
                  |                 |
                  | ou=people       | ou=remote: delegated branch
                  v                 v
             Entries on A      Server B: ldap-b.example.org
                               Naming context: ou=remote,
                                               dc=example,dc=org
```

A **naming context** is a portion of the DN tree served by a directory server. Servers can know how to route to other naming contexts using directory data or referral configuration. The Root DSE typically publishes the `namingContexts` attribute, though visibility, access control, and support depend on the server.

Suppose the client sends a search:

```text
base DN: dc=example,dc=org
scope:   SUBTREE
filter:  (objectClass=inetOrgPerson)
```

Server A may return entries under `ou=people` while instructing the client to continue searching on Server B to cover `ou=remote`. Some systems may **forward the query themselves (chaining/proxying)** instead of sending a referral, or use replicas for the same naming context. Note the distinctions:

- **Referral:** the server points to another LDAP target for the client to continue.
- **Chaining/proxying:** the server queries another server itself and returns results as if it handled the query alone.
- **Replication/failover:** multiple servers hold copies or serve the same data partition; choosing a standby server is not the same as an LDAP search reference.

Whether referrals appear depends on the actual topology and configuration; not every `SUBTREE` search produces referrals.

## 2. Distinguishing Referrals and Search Continuation References

The LDAPv3 protocol defines distinct messages for search results:

| Protocol component | When it appears | Meaning for the client |
|---|---|---|
| `SearchResultEntry` | A matching entry is found | Read the entry's `objectName` (DN) and `attributes` |
| `SearchResultReference` | Within the search result stream, a branch/partition needs to be continued elsewhere | Receive one or more LDAP URLs; additional queries may be needed |
| `SearchResultDone` with code `success (0)` | The server finished the portion of the search it handles | Does not by itself prove the client followed every continuation reference |
| `SearchResultDone` with code `referral (10)` | The server cannot fulfill the request locally, but knows a target that can | The client is referred to another LDAP server/context |

### 2.1. Referral: Alternative Target for the Current Operation

When a request targets a partition that the receiving server does not serve, it can terminate the operation with LDAP result code **10 (`referral`)** along with a list of URLs. For example, directly searching with base `ou=remote,dc=example,dc=org` against Server A when A only knows that Server B serves this partition.

Illustrative response as displayed by the `ldapsearch` tool:

```text
# search result
result: 10 Referral
ref: ldap://ldap-b.example.org/ou=remote,dc=example,dc=org
```

This is an **LDAP operation response**. It is neither a user entry nor a `ref` attribute in a DTO.

### 2.2. Continuation Reference: Need to Continue Part of a Search

During a broad `SUBTREE` search, Server A can return entries belonging to its managed partition interleaved with `SearchResultReference` messages pointing to Server B.

```text
Client sends SearchRequest to A
       |
       +-- SearchResultEntry: uid=mai,ou=people,...
       |
       +-- SearchResultEntry: uid=an,ou=people,...
       |
       +-- SearchResultReference:
       |      ldap://ldap-b.example.org/ou=remote,dc=example,dc=org
       |
       +-- SearchResultDone: success (0)
```

The equivalent output lines might look like:

```text
dn: uid=mai,ou=people,dc=example,dc=org
uid: mai

# search reference
ref: ldap://ldap-b.example.org/ou=remote,dc=example,dc=org

# search result
result: 0 Success
```

**Key takeaway:** `SearchResultReference` is a **separate protocol message**, not a `SearchResultEntry`. `SearchResultDone: success` can appear even when the client has not searched the referenced target. If continuation references are ignored, the result set collected by the application may be **incomplete**.

Both types provide LDAP URLs, but in different circumstances: a referral signals redirection of the operation; a continuation reference indicates there is still a partition to continue **while** the search is collecting results. Servers and client libraries may handle, surface, or report errors differently for these two cases.

## 3. Reading the Returned LDAP URL

Referrals and continuation references typically contain one or more **LDAP URLs**. For example:

```text
ldap://ldap-b.example.org:389/ou=remote,dc=example,dc=org??sub?(objectClass=inetOrgPerson)
```

General format (components after the DN are optional):

```text
ldap://host:port/baseDN?attributes?scope?filter?extensions
```

| Component | Example | Role |
|---|---|---|
| Scheme/host/port | `ldap://ldap-b.example.org:389` | Endpoint the client is advised to connect to |
| Base DN | `ou=remote,dc=example,dc=org` | Starting location for the operation on the target server |
| Attributes | Empty between two `?` | Attributes requested to be returned, if any |
| Scope | `sub` | Scope `base`, `one`, or `sub` |
| Filter | `(objectClass=inetOrgPerson)` | Search condition |
| Extensions | May be absent | LDAP URL extensions per protocol specification |

Fields may not all be explicitly specified; the client and LDAP provider must interpret them according to LDAP URL rules and the operation context. Do not manually concatenate DN, filter, or host strings to rebuild requests when a URL is already provided. If building a custom referral handler, use a standards-compliant LDAP URL parser and escaping mechanism.

A response can contain **multiple URLs** for the client to try, so never assume there is only one target. `ldaps://` uses TLS immediately upon connection; `ldap://` typically does not encrypt the connection unless upgraded via StartTLS using a supported mechanism. Security policies must inspect the actual scheme and host.

## 4. How Does JNDI Decide Referral Handling?

Spring LDAP operates on top of **JNDI** (`javax.naming`). The environment property `java.naming.referral`, equivalent to the constant `Context.REFERRAL`, typically takes three values:

| Mode | Expected behavior | Risks / things to note |
|---|---|---|
| `ignore` | Does not actively follow referrals; this is also the JNDI default if unconfigured | Results may only contain entries from the current server; some providers/servers throw `PartialResultException` |
| `follow` | Provider attempts to automatically follow returned referral targets | Initiates new connections; can fail with DNS, TLS, authentication, loop, or timeout errors |
| `throw` | Provider throws `ReferralException` so caller code can handle it explicitly | Requires an exception-handling flow and an explicit target-selection policy |

The configured value applies to the **JNDI context** and is enforced by the provider; actual exceptions also depend on the operation, server, and library version. In Active Directory environments, the `ignore` setting sometimes leads to **`PartialResultException`** when a search encounters a referral/continuation reference. Do not interpret this exception as an `AttributesMapper` syntax error.

Illustrative example with plain JNDI:

```java
import javax.naming.Context;
import java.util.Hashtable;

Hashtable<String, Object> env = new Hashtable<>();
env.put(Context.INITIAL_CONTEXT_FACTORY,
        "com.sun.jndi.ldap.LdapCtxFactory");
env.put(Context.PROVIDER_URL, "ldaps://ldap-a.example.org:636");
env.put(Context.REFERRAL, "throw"); // "ignore", "follow", or "throw"
// Example only demonstrates referral configuration;
// actual authentication and TLS configuration are managed separately.
```

For `throw`, the `javax.naming.ReferralException` class allows the application to inspect referral information and choose how to handle it via JNDI; when using `LdapTemplate`, JNDI exceptions are translated by Spring LDAP into Spring's exception hierarchy. **Do not assume** you can catch raw JNDI exceptions directly outside every `LdapTemplate` call.

## 5. Configuration in Spring LDAP / Spring Data LDAP

Spring Data LDAP repositories and `LdapTemplate` both rely on directory connection details; whether referrals are followed mainly belongs to **`ContextSource`/the JNDI provider**. `AttributesMapper` only receives attributes of already-found entries, so by itself it **does not receive** `SearchResultReference` and cannot decide whether to query Server B.

Example explicit configuration to *observe and handle* referrals instead of following them automatically:

**`LdapConfiguration.java`**

```java
package com.example.ldap;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class LdapConfiguration {
    @Bean
    LdapContextSource ldapContextSource(
            @Value("${app.ldap.url}") String url,
            @Value("${app.ldap.base}") String base,
            @Value("${app.ldap.bind-dn}") String bindDn,
            @Value("${app.ldap.bind-password}") String bindPassword) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(bindPassword);
        source.setReferral("throw");
        return source;
    }

    @Bean
    LdapTemplate ldapTemplate(LdapContextSource source) {
        return new LdapTemplate(source);
    }
}
```

In this example, `app.ldap.*` values are supplied from application configuration; the bind password must come from a secrets management mechanism, never hardcoded into source code. When Spring initializes the bean, `LdapContextSource` is initialized according to the normal Spring lifecycle.

To switch to automatic referral following, set:

```java
source.setReferral("follow");
```

Enable `follow` only when the system has verified trusted target servers, authentication/TLS mechanisms, and appropriate resource limits. Consider actively routing queries to permitted source contexts if the topology spans multiple security boundaries.

### 5.1. Search Queries and Result Set Meaning

Suppose the base DN of `LdapContextSource` is `dc=example,dc=org`. A search call:

**`PersonDirectoryReader.java`**

```java
package com.example.ldap;

import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.InvalidAttributeValueException;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Repository;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

@Repository
public class PersonDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findUids() {
        LdapQuery ldapQuery = query()
                .base("")
                .searchScope(SearchScope.SUBTREE)
                .attributes("uid")
                .countLimit(100)
                .timeLimit(5000)
                .where("objectClass").is("inetOrgPerson");

        AttributesMapper<String> mapper = attrs -> {
            Attribute uid = attrs.get("uid");
            if (uid == null || uid.size() == 0) {
                throw new InvalidAttributeValueException("Entry is missing uid");
            }
            return (String) uid.get();
        };
        return ldapTemplate.search(ldapQuery, mapper);
    }
}
```

Here, `base("")` is an empty DN **relative to the configured base**; the search may traverse multiple branches if the topology is distributed. The `countLimit` and `timeLimit` caps are upper bounds for the search operation and **do not prove** the results are complete. `List<String>` itself carries no status indicating "all referrals were followed".

If the server returns `SearchResultReference`, the result set depends on the JNDI mode, reachability of the target endpoint, and how the provider handles it. If the business requirement is "all users across multiple naming contexts", you must verify that all expected contexts were searched or execute multiple explicit queries and merge deterministically; do not infer completeness merely from `search(...)` returning a list.

### 5.2. Should You Ignore PartialResultException?

`LdapTemplate` provides the configuration:

```java
LdapTemplate template = new LdapTemplate(source);
template.setIgnorePartialResultException(true);
```

Depending on provider/server configuration, this option can be useful when the application **accepts** retrieving entries only from branches handled by the current server (commonly seen in some Active Directory integrations). However, this **only ignores `PartialResultException`**; it does not make the client follow referrals, does not recover missing entries, and does not turn a distributed query into a complete one.

Do not use this option as a "quick fix" when completeness is required for authorization, identity synchronization, account inventory, or critical reporting. For those use cases, explicitly identify directory sources, track failed branches, and publish data only when completeness requirements are met.

## 6. Handling Strategies on Multi-Server Topologies

There are three typical approaches:

1. **Search within a defined naming context.** When the application only needs data belonging to Server A's partition, restrict `base` and `scope` to avoid crossing distributed branches. Results are easy to explain, while reducing the risk of fragmented data.
2. **Let the provider follow referrals within a trusted domain.** Use `follow` when targets are managed and network/TLS and access permissions have been verified. Measure latency, bound loops/timeouts, and verify results from expected partitions.
3. **Route and merge at the application layer.** Across multiple forests/domains or differing trust boundaries, maintain an allowlist of permitted endpoints, run separate queries by each partition's base DN, and merge results by an appropriate identity key. This approach is easier to control when permissions, scope, and per-partition success status must be enforced.

When merging, **a DN is only meaningful within the same namespace**; do not rely solely on the `uid` attribute as a global key if multiple domains can share identical `uid` values. You may need a `(directoryId, DN)` pair or a directory-issued immutable identifier, depending on schema and business logic. Duplicate handling must be explicitly defined when partitions hold replicated data.

If using a Spring Data LDAP repository for entities annotated with `@Entry` and `@Id`, the repository still adheres to the scope and capabilities of the configured `ContextSource`. Do not assume `findAll()` automatically merges all referral-linked naming contexts. Write (CRUD) operations across referrals also require separate rules for ownership, permissions, and consistency, and should not be inferred from read behavior.

## 7. Security When Following Referrals

**A referral URL is data returned by the directory**, so treat it as a redirect address carrying risk in a distributed system:

- **Endpoints:** define which hosts/domains/ports are allowed. Never connect automatically to an untrusted referral URL or a host outside the managed environment.
- **TLS and authentication:** use LDAPS or StartTLS with certificate, hostname, and trust-chain validation; check which credentials JNDI/the provider uses on referral connections. Do not assume connections to target servers inherit the source server's security policy.
- **Least privilege:** bind accounts should only be permitted to read required attributes/branches; never pass administrative credentials across directory boundaries.
- **Limits:** configure connect/read timeouts, referral-hop limits, and loop detection using visited endpoint/base DN pairs if implementing custom handling. One referral can lead to further referrals or an unresponsive endpoint.
- **Data:** avoid logging passwords, credentials, tokens, or raw personal data; log sanitized URLs, error codes, correlation IDs, and DN branches sufficient for investigation.

In particular, `follow` mode is a convenience option, **not a security allowlist policy**. If you must enforce a target-server allowlist, custom authentication policies, and complex limits, use application-controlled connection orchestration or a trusted directory proxy tier.

## 8. Testing Referrals and Continuation References

**Unit tests** with `BasicAttributes` only test entry mapping; they cannot produce an LDAP protocol `SearchResultReference`. Testing referrals requires a real LDAP test server/directory cluster supporting the relevant topology, or mocking at a communication layer compatible with the JNDI provider.

An integration testing matrix:

| Scenario | Setup | What to verify |
|---|---|---|
| No referral | Search a naming context with only local entries | Returns expected entries and readable attributes |
| Operation referral | Search a base DN served only by B, sent to A | Observe result code 10/referral URL or provider-translated exception |
| Continuation reference | `SUBTREE` search on A with a child branch managed by B | Receive entries from A and reference to B; understand result state before following B |
| `ignore` | Disable referral following | Determine whether data is missing or `PartialResultException` occurs per server/provider; do not assume one response style |
| `follow` | B is reachable with valid TLS/credentials | Verify entries on B are returned within expected scope without unintended duplicates or omissions |
| `throw` | Server returns referral | Verify exception path and how the application reports incomplete results |
| B unavailable | Network block, bad DNS, or invalid certificate | Timeout/error handled explicitly; incomplete results are not published as complete |
| Loop A → B → A | Two servers refer to each other (test environment) | No infinite loop; time/referral-hop limits enforced |

You can experiment from the command line using `ldapsearch` (OpenLDAP client):

```bash
ldapsearch -x -H ldaps://ldap-a.example.org:636 \
  -D "uid=reader,ou=service,dc=example,dc=org" -W \
  -b "dc=example,dc=org" -s sub "(objectClass=inetOrgPerson)" uid cn
```

In a test environment, compare results when changing the base to `ou=remote,dc=example,dc=org` and toggling the tool's corresponding referral-following option. Note that command-line tools and JNDI **do not necessarily** handle referrals identically; tool output is only one piece of evidence regarding server behavior.

For each test, capture: queried endpoint and base DN, scope/filter, result code, local entry count, detected continuations/references, entry count after following referrals, and failed branches. For APIs requiring complete data, make an explicit decision: **full success**, **failure**, or **marked partial result**.

## 9. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Getting a `List<T>` back means all servers were read." | Only indicates the mapper mapped the entries actually returned; unfollowed branches may remain |
| "`SearchResultReference` is an LDAP entry." | It is a search continuation message; not entry data passed to `AttributesMapper` |
| "`SearchResultDone: success` means there are no more referrals." | Continuation references requiring handling may still have been received |
| "Enabling `ignorePartialResultException` fetches complete data." | The option only ignores one exception type; it does not follow remaining targets |
| "Server B is a standby replica of A." | B may own a different naming context; referral and failover are separate problems |
| "`follow` always guarantees it works." | Still depends on permissions, endpoints, TLS, network, loops, limits, and provider |
| "Repositories automatically manage distributed topologies." | Repositories use the connectivity and scope of the configured `ContextSource` |

## 10. Self-Assessment Questions

1. In a `SUBTREE` search, the server returns two `SearchResultEntry` messages, one `SearchResultReference`, and `SearchResultDone: success`. Why might those two entries not be the complete result?
2. Distinguish the situation leading to LDAP result code `referral (10)` from the situation where `SearchResultReference` appears.
3. When using `LdapTemplate.search(...)`, why is `AttributesMapper` not the right place to handle referral URLs?
4. What is the difference between `LdapContextSource.setReferral("follow")` and `LdapTemplate.setIgnorePartialResultException(true)`?
5. When should you explicitly query multiple naming contexts and merge data instead of enabling automatic referral following?
6. What must be verified before the client connects to a host suggested via a referral?

**Remember:** An LDAP referral redirects an **operation** to another target, whereas a search continuation reference signals that **part of a search** must be continued. In SPRING_DATA_LDAP, the completeness of a result list depends on topology, search scope, `ContextSource`/JNDI configuration, and reachability of the involved servers. Always design reference-handling, security, and testing policies around the application's data-completeness requirements.

### References

- IETF [RFC 4511 — Lightweight Directory Access Protocol (LDAP): The Protocol](https://www.rfc-editor.org/rfc/rfc4511), sections on search, `SearchResultReference`, and result code `referral`.
- IETF [RFC 4516 — Lightweight Directory Access Protocol (LDAP): Uniform Resource Locator](https://www.rfc-editor.org/rfc/rfc4516), LDAP URL syntax.
- Oracle Java SE API: [`Context.REFERRAL`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/Context.html#REFERRAL), [`ReferralException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ReferralException.html).
- Spring LDAP API: [`LdapTemplate`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html), [`LdapContextSource`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/support/LdapContextSource.html).
