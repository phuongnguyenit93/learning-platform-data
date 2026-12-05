# Never Automatically Expand Privileges or Data Scope When Following Referrals

> **Chapter:** Referrals and Topology  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP repositories and Spring LDAP `LdapTemplate`, mapping hierarchical entries to Java; understanding DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and directory testing.

## Learning Objectives

After this lesson, you will be able to:

1. Explain LDAP referrals and search continuation references; distinguish them from failover, replication, alias dereferencing, and load balancing.
2. Read an LDAP URL inside a referral, identifying the server, DN, attributes, scope, and filter it may specify.
3. Choose `ignore`, `follow`, or `throw` in Java JNDI/Spring LDAP based on data requirements and trust boundaries.
4. Understand why automatically following referrals can expand **the data scope an application reads**, even though the target server still enforces its own ACLs.
5. Prevent bind credentials from being sent to untrusted servers; control scheme, host, port, TLS certificates, DNS, and network egress.
6. Preserve tenant/OU boundaries, caller authorization, search scope, filter, and attribute lists when a referral leads to another naming context.
7. Distinguish complete search results from partial results; never silently ignore referrals and return missing data as complete.
8. Design a referral policy with allowlists, hop/deadline limits, auditing, tests, and incident response procedures.

## 1. What Is a Referral and Why Should You Care?

An LDAP directory can be split into multiple **naming contexts** or subtrees managed by different servers. When a client sends a request to a server that does not directly serve the needed portion of data, the server may tell the client about another endpoint that can handle the request. This redirection info is called a **referral**.

Example:

```text
Client → LDAP-EU:
  Search base = dc=example,dc=org
  Filter      = (objectClass=inetOrgPerson)

LDAP-EU → Client:
  Referral = ldaps://ldap-us.example.org/dc=us,dc=example,dc=org

Client → LDAP-US:
  May send the next request to the referred naming context
```

Referrals are useful in distributed directories where the data tree is split by geography, organization, or naming context. Yet they can also change the **target server** and **the slice of data the application accesses**.

If an application is permitted to read only employees belonging to tenant Acme, a referral to another tenant's naming context can push the search outside the original data boundary if the client follows automatically without policy checks.

**A referral does not grant extra privileges on the LDAP server.** The target server still enforces its own ACLs and authentication. The risk is that the application might send a broadly privileged service account to another server, or accept data outside what the caller is authorized to view. Therefore, service-account privileges, API caller permissions, and allowed data scope must be controlled independently.

### Two Referral Forms to Recognize

LDAP commonly provides referral information in two ways:

- **Referral result:** the server returns LDAP result code `referral (10)` for an operation sent to a server that does not handle it directly.
- **SearchResultReference:** during a search, the server may return references to other servers/naming contexts alongside result entries.

A search may have already returned several entries before supplying references to continue elsewhere. The client must know whether the current result is **complete per business requirements** or only partial.

Source: [RFC 4511 — LDAPv3 Protocol, SearchResultReference and Referral](https://www.rfc-editor.org/rfc/rfc4511.html).

## 2. How Do Referrals Differ from Failover, Replication, and Aliases?

| Mechanism | Purpose | What changes | What cannot be assumed |
| --- | --- | --- | --- |
| **Referral** | Points client to server/naming context handling another data slice | Query target or accessed DIT partition | New server is a replica, same tenant, or shares ACLs |
| **Failover** | Keeps connectivity when current endpoint is unavailable | Alternate connection endpoint in the same expected role | Data is synced or in-flight operations can be replayed |
| **Replication** | Copies directory data across nodes | Data state on replicas | Instant read-after-write or shared security boundary |
| **Load balancing** | Distributes connections/load | Selected backend | Backends have identical permissions/roles and data |
| **Alias dereferencing** | Resolves alias entries in the DIT | Referenced entry during search | Being a referral to another server |

**Referral:**

```text
ldap-eu.example.org returns:
ldaps://ldap-us.example.org/dc=us,dc=example,dc=org
```

The client is pointed to a different naming context. It may belong to another unit, region, or trust boundary.

**Failover:**

```text
Configured URLs:
  ldaps://ldap-a.example.org:636
  ldaps://ldap-b.example.org:636

A cannot open during context creation → JNDI may try B.
```

B is configured as a standby endpoint in the same role. This is a connection mechanism, not a referral returned by an LDAP server.

**Replication:**

```text
Writer A receives ModifyRequest.
A syncs changes to replica B.
```

B may update after some lag depending on topology. This is data synchronization, not an instruction for the client to search a different naming context.

**Alias:** an alias entry can point to another entry within the DIT. A `SearchRequest`'s alias-dereferencing policy decides how aliases are resolved. Aliases are not synonymous with referrals and should not share the same control mechanism.

## 3. What Can a Referral URL Carry?

LDAP URLs are defined in **RFC 4516**. A URL can include these components:

```text
ldaps://ldap-us.example.org:636/
  dc=us,dc=example,dc=org
  ?uid,cn,mail
  ?sub
  ?(objectClass=inetOrgPerson)
```

| Component | Example | Effect |
| --- | --- | --- |
| Scheme | `ldaps` | Selects secure connection type |
| Host | `ldap-us.example.org` | Selects target server |
| Port | `636` | Selects port |
| DN path | `dc=us,dc=example,dc=org` | Selects base DN |
| Attributes | `uid,cn,mail` | Selects requested attributes |
| Scope | `sub` | Search scope |
| Filter | `(objectClass=inetOrgPerson)` | Search condition |

A referral URL can specify a **different DN**, broader scope, or different filter/attributes than the application originally assumed. A URL can also omit some components; default or inherited behavior depends on LDAP URL rules and the provider.

Never check only the host and accept the rest of the URL blindly. The application must inspect **the full semantics of the request after following**:

- Are server/port/scheme permitted?
- Does the base DN fall inside an authorized naming context?
- Does the scope widen from OBJECT/ONELEVEL to SUBTREE?
- Was the filter altered or broadened?
- Do requested attributes expose sensitive data?
- Does the referral target share the same tenant and authorization policy?
- Does the target server have compatible schema and matching rules?

### Never Concatenate URLs by String

Do not do this:

```java
// Never concatenate URLs from input or referral fragments.
String target = "ldaps://" + host + "/" + referralDn;
```

Use an LDAP URL-compliant parser/representation and inspect each component. Never split URLs with `String.split("/")` or parse DNs with `String.split(",")`; DNs can contain escaped characters and multi-valued RDN structures.

Sources: [RFC 4516 — LDAP URL String Format](https://www.rfc-editor.org/rfc/rfc4516.html), [RFC 4514 — Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html).

## 4. Three JNDI Policies: `ignore`, `follow`, and `throw`

Java's JNDI LDAP provider exposes the `java.naming.referral` environment property with three common modes:

| Value | General behavior | When to consider |
| --- | --- | --- |
| `ignore` | Does not automatically follow referrals | App accepts only data from the current server/naming context or applies its own policy |
| `follow` | Provider automatically follows referrals | Only when all targets and credential/trust boundaries are controlled |
| `throw` | Provider throws `ReferralException` for the client to handle | When targets must be inspected before deciding to follow |

### 4.1. `ignore` — Do Not Automatically Jump to Other Servers

This mode fits when the application may read only one configured directory endpoint or naming context. However, never interpret "ignore" as "the search is definitely complete".

Depending on operation, provider, and directory, referrals may be skipped, search results may lack the referred portion, or the client may hit partial-result behavior. If business requirements demand finding all data across multiple naming contexts, ignoring referrals silently produces wrong results.

### 4.2. `follow` — Automatically Follow Referrals

The provider handles the referral itself and opens connections to the indicated endpoint.

This is convenient when topology is centrally managed and all targets sit inside one clear trust boundary. However, the application loses proactive per-target policy checks at the business layer before connecting.

Risks to evaluate:

- Referral points to a hostname/port outside the allowlist.
- Referral uses `ldap://` while the initial connection used `ldaps://`.
- Referral points to another tenant or naming context.
- Referral requests broader attributes or scope.
- The JNDI provider may reuse the original context's security environment when creating referral contexts; verify the behavior of your deployed JDK/provider.
- A search may chase many references, inflating latency and connection counts.
- Target servers may return further referrals, creating redirect chains or loops.

**Never enable `follow` just to "get rid of `PartialResultException`".** Doing so can make the application accept destinations and data without an authorization policy.

### 4.3. `throw` — Let the Application Decide

`throw` surfaces referrals to the client as `ReferralException` at the JNDI layer. The application gets an opportunity to inspect referral details, validate the target, and decide whether to follow or reject.

This is usually a safer starting point for applications with tenant boundaries, PII, or broad service-account privileges. Still, choosing `throw` alone is not enough: code must **handle referrals deliberately** or return explicit error/partial status. Merely catching and ignoring the exception still risks returning incomplete data.

### Policy Selection Table

| Requirement | Starting policy |
| --- | --- |
| Read only one fixed naming context | `ignore` or `throw`, depending on whether referrals must be detected |
| Referrals must be checked by tenant/host | `throw` |
| Internal directory with verified target allowlist and trust | May consider `follow` after testing |
| Application uses a broadly privileged bind account | Avoid default `follow`; use `throw` and target policy |
| Search results must be complete across multiple naming contexts | Design explicit referral handling; never just `ignore` |
| Unknown where referral targets might point | `throw` and fail closed |

Sources: [Oracle JNDI — Referrals in JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html), [Oracle JNDI — Following Referrals](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/throw.html).

## 5. Configuring Spring LDAP Not to Auto-Follow

Spring LDAP's `LdapContextSource` inherits context source referral configuration. You can set the policy via `setReferral`.

Example of an application permitted to access only an internal directory and wanting explicit referral handling:

```java
package com.example.directory.config;

import java.util.Map;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration(proxyBeanMethods = false)
public class DirectoryConfiguration {

    @Bean
    LdapContextSource ldapContextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn(System.getenv("LDAP_READ_BIND_DN"));
        source.setPassword(System.getenv("LDAP_READ_BIND_PASSWORD"));

        // Referrals are surfaced to the application for policy checks.
        source.setReferral("throw");

        source.setBaseEnvironmentProperties(Map.of(
            "com.sun.jndi.ldap.connect.timeout", "2000",
            "com.sun.jndi.ldap.read.timeout", "5000"
        ));
        return source;
    }

    @Bean
    LdapOperations ldapTemplate(ContextSource ldapContextSource) {
        return new LdapTemplate(ldapContextSource);
    }
}
```

This is a configuration example. In production, use `@ConfigurationProperties` and a secret manager rather than reading environment variables directly in a bean method. Configure the JVM's truststore/CAs and hostname verification for LDAPS certificates. Never use trust-all.

If Spring Boot auto-configuration manages `ContextSource`, configure referrals via an appropriate customizer for your Boot version or declare an explicit `LdapContextSource`. When using multiple directories/templates, use `@Qualifier` and wire repositories to the right source.

### If Choosing `ignore` or `follow`

You can change the policy:

```java
source.setReferral("ignore");
```

or:

```java
source.setReferral("follow");
```

Never change production simply by swapping this string. Test at least:
- Server returns a referral result code;
- Search returns `SearchResultReference` after some entries;
- Both allowlisted targets and non-allowlisted targets;
- Targets requiring TLS or presenting invalid certificates;
- Targets requiring different authentication;
- Targets returning further referrals or referral loops;
- Searches exceeding deadlines or returning partial results.

`setReferral` configures JNDI provider behavior; it **does not implement allowlists, tenant authorization, credential mapping, or business hop limits by itself**.

## 6. Why Can Referrals Expand the Data Scope an Application Reads?

Consider an API:

```text
GET /api/tenants/acme/people?department=engineering
```

The application is permitted to return only employees of tenant `acme`. It binds to LDAP using a service account that can read multiple OUs.

Initial request:

```text
Base:   ou=people,ou=acme,dc=example,dc=org
Scope:  subtree
Filter: (&(objectClass=inetOrgPerson)(department=engineering))
```

The server returns a referral to:

```text
ldaps://ldap.example.org/ou=people,ou=other-tenant,dc=example,dc=org
```

If the client auto-follows using credentials authorized to read that OU, the search can return entries from another tenant. **LDAP ACLs on the target may be completely valid** because the service account was granted access; yet the API still violates the tenant boundary if it returns those results to an `acme` caller.

Distinguish:

- **LDAP authorization:** which entries/attributes the server lets the bind identity read.
- **Application authorization:** which data the current caller is permitted to view.
- **Data scope:** which naming context/tenant this service is configured to process.
- **Referral policy:** which endpoints/naming contexts are allowed to participate in the operation.

You cannot replace application authorization with a service account's ACLs.

### Scope Principles

1. The application's server-side configured base DN must define an explicit boundary.
2. Referral targets must be verified to fall within the permitted scope.
3. If business rules permit only one tenant, never accept a referral to another tenant merely because LDAP bind succeeds.
4. Validate every returned entry if topology allows results across multiple naming contexts.
5. Never let callers pass raw DNs or referral URLs to widen the search area.
6. Audit accepted/rejected referrals, including endpoint role, masked naming context, and policy reason.

**Never use naive string checks** like `dn.endsWith("ou=acme,dc=example,dc=org")` to verify a DN lies inside a subtree. DNs have escaping, RDN ordering, and dedicated comparison rules. Use a DN representation such as `javax.naming.ldap.LdapName` or Spring `Name`, compare RDNs semantically, and test with DNs containing special characters.

## 7. Referrals Do Not Grant Privileges, Yet Can Forward Credentials Elsewhere

A referral is not an order from "the original server granting rights" on the target server. The target server still enforces its own authentication/ACLs. However, the client may be configured with a powerful bind identity:

```text
Spring service account:
  cn=app-reader,ou=services,dc=example,dc=org

Permissions:
  Reads multiple OUs, potentially spanning multiple tenants
```

If a referral points to another host, the provider's follow behavior can create a new context using environment/security settings from the original context or configured provider credentials. Exact behavior depends on the JNDI provider and how referrals are chased.

If credentials are sent to an untrusted host, the risk is not only reading out-of-scope data, but **exposing the bind identity/password**. Even a read-only service account is valuable authentication material.

### Credential Principles

- Never enable automatic following for referrals from untrusted sources without understanding JDK/provider credential behavior.
- Never place usernames/passwords in referral URLs.
- Never send end-user or administrator credentials to unapproved referral hosts.
- If following referrals is required, define **separate credentials per trust domain/target**; prefer least-privilege identities or appropriate authentication mechanisms.
- Never treat TLS success as proof a host is trusted; check CA chains and hostnames.
- Never use a service account able to read the entire enterprise directory when the application only needs one OU.
- Rotate credentials immediately if exposure to a non-allowlisted target is detected and follow incident response policy.

### Why Is TLS Not Enough?

TLS protects transport and verifies the peer against certificate policy. It **does not decide** whether that host is authorized to receive the application's credentials. A host with a valid certificate for another domain can still sit outside the service's trust boundary.

**Host allowlist + TLS validation + credential policy + network egress controls** must all be enforced together.

Sources: [Oracle JNDI — Referral security considerations](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/throw.html), [RFC 4513 — LDAP Authentication and Security](https://www.rfc-editor.org/rfc/rfc4513.html).

## 8. Checking Host, Scheme, Port, and Network Egress

When referrals are handled manually, enforce a minimum destination policy:

| Component | Example policy | Rationale |
| --- | --- | --- |
| Scheme | Only `ldaps` or controlled StartTLS mechanism | Prevent plaintext downgrades |
| Host | Exact allowlist such as `ldap-eu.example.org` | Avoid sending requests to arbitrary hosts |
| Port | Approved ports, e.g., `636` | Prevent accessing unintended services |
| DNS/IP | Resolver/network policy allows only directory IP ranges | Mitigate DNS rebinding/SSRF |
| Certificate | CA chain + hostname validation | Verify actual server identity |
| DN path | Naming context/OU allowlist | Prevent DIT scope expansion |
| Attributes | Minimal attribute list | Avoid returning extra PII |
| Scope/filter | No broader than business-authorized query | Prevent referrals from altering queries |
| Hop count | Cap referral chains | Prevent loops or deep redirect chains |
| Deadline | Bounded total time across referral chain | Avoid tying up threads/connections indefinitely |

### Referrals Are an SSRF Surface

If an application automatically connects to hosts returned by an LDAP server, a compromised server or component can make the application open connections to:
- Internal hosts that are not directories;
- Unauthorized administrative ports;
- Metadata endpoints or sensitive services;
- Addresses outside the corporate network.

Thus, referral chasing can become **server-side request forgery (SSRF) via an LDAP client** if trust boundaries are unclear. Network egress rules should restrict the application to connect only to approved directory endpoints. Never rely solely on Java URL string checks.

### Allowlists Must Check Exact Hosts

Avoid loose checks such as:

```java
// Wrong: an untrusted host can end with this string.
if (host.endsWith("example.org")) {
    allow();
}
```

For instance, `evil-example.org` or `ldap.example.org.attacker.invalid` must not be accepted just for containing a similar substring. Use exact hostname lists, allowed port/scheme rules, normalized hostnames (case, IDN if applicable), and network egress policies.

Disallow URL user-info or embedded credentials. Disallow out-of-policy redirects/downgrades.

## 9. DN and Tenant Scope: Verify Structurally, Not by String

Suppose the app may read only the subtree:

```text
ou=people,ou=acme,dc=example,dc=org
```

A referral returns target:

```text
ou=people,ou=other,dc=example,dc=org
```

These two DNs are different branches. Sharing the same hostname does not mean sharing the same tenant.

Safe scope checks must examine the RDN structure of DNs. Example:

```java
import javax.naming.ldap.LdapName;

public final class DirectoryScopePolicy {

    private DirectoryScopePolicy() {}

    public static boolean isWithinAllowedBase(
            String candidateDn,
            String allowedBaseDn) throws javax.naming.InvalidNameException {

        LdapName candidate = new LdapName(candidateDn);
        LdapName allowedBase = new LdapName(allowedBaseDn);

        // Compare RDNs using LdapName semantics, not String.endsWith.
        // This helper needs tests with escaped DNs and multi-valued RDNs.
        return isDnDescendantOrEqual(candidate, allowedBase);
    }

    private static boolean isDnDescendantOrEqual(
            LdapName candidate, LdapName base) {

        if (candidate.size() < base.size()) {
            return false;
        }

        // LdapName stores RDNs from least specific (rightmost side of DN)
        // at index 0; base must match from the start of candidate.
        for (int i = 0; i < base.size(); i++) {
            if (!candidate.getRdn(i)
                    .equals(base.getRdn(i))) {
                return false;
            }
        }
        return true;
    }
}
```

This helper illustrates RDN comparison using `LdapName`. Verify RDN ordering and matching behavior on your project's JDK version with unit tests before using it in production policies. If the application spans multiple naming contexts, build a well-tested scope policy abstraction instead of scattering DN logic throughout services.

### Also Verify Returned Entries

When a search traverses multiple naming contexts, do not validate only the referral URL and blindly trust every returned entry. If the API contract is "employees of tenant Acme", verify each entry belongs to that tenant per authoritative rules.

If a group entry contains `member` DNs from multiple naming contexts, resolving members can trigger additional referrals. Apply the same policy at every step, not only the initial search.

## 10. Preserve Filter, Scope, and Attributes

A referral URL can specify DN, attributes, scope, and filter. Therefore, validate the **effective query** after following a referral.

Suppose the original query is:

```text
Base:       ou=people,ou=acme,dc=example,dc=org
Scope:      one
Filter:     (&(objectClass=inetOrgPerson)(department=engineering))
Attributes: uid,cn,mail
```

A referral target must not turn the request into:

```text
Base:       dc=example,dc=org
Scope:      sub
Filter:     (objectClass=*)
Attributes: *
```

This is a massive data-scope expansion. Even if the LDAP server permits the service account to read it, the application must reject it if the effective query no longer satisfies the original contract.

### Query Policy Constraints Needed

- **Base DN:** must lie within the authorized naming context.
- **Scope:** no broader than what the caller was authorized for.
- **Filter:** must retain required tenant/type/identity predicates.
- **Attributes:** return only necessary and permitted fields.
- **Count/time limits:** reapply on targets; do not assume the source server bounded them.
- **Referral chain:** every hop must pass the same policy, not only the first hop.

### Never Use Referral Filters for Authorization

An LDAP filter answers "which entries match the search condition"; it does not answer "is the caller allowed to view this entry". A filter predicate like `tenant=acme` could be altered by a referral target or unsupported on the target schema.

Authorization must rely on the authenticated caller and application server-side policies, paired with proper ACLs on the target LDAP.

## 11. SearchResultReference and Partial Results

A search may return several `SearchResultEntry` items before encountering a `SearchResultReference`. This raises a critical question:

**Is the list the application received all of the required data?**

Example:

```text
LDAP server:
  Entry uid=linh
  Entry uid=mai
  SearchResultReference → ldap://ldap-branch.example.org/ou=contractors,...

Client:
  Already received 2 entries, though more may exist on another branch
```

If the application ignores the reference, the list may be incomplete. If it auto-follows, it may read out-of-scope data. If it throws an exception, the caller may need an "incomplete result" status or topology error.

### `PartialResultException`

The JNDI LDAP provider and Spring LDAP can surface continuation references/partial searches via `PartialResultException` or a Spring-translated exception. Exact behavior depends on server, provider, and referral configuration.

Spring `LdapTemplate` provides:

```java
ldapTemplate.setIgnorePartialResultException(true);
```

This option **is not** a way to guarantee a complete search. It can let the application continue when certain directories return unwanted partial results, yet referred data slices may be skipped.

Enable it only when:
- Business rules explicitly accept partial results;
- The skipped portion is identified and out of mandatory scope;
- APIs/monitoring expose partial status;
- Tested against real directories with trade-offs documented.

Never enable it just to silence error logs or make tests pass.

### API Contract for Partial Results

If business rules require completeness, fail or return an explicit status like "incomplete" instead of HTTP 200 with a partial list. If business rules accept best-effort, responses should carry metadata on completeness and source scope.

Especially for authorization, group membership, or HR workflows, missing data can lead to wrong decisions: a user treated as absent from a group, or a group treated as empty, when another part of the directory went unqueried.

Sources: [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html), [Oracle JNDI — Referrals](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html).

## 12. Manual Referral Handling: Policy First, Connect Second

When `throw` is chosen, the application can intercept referral exceptions instead of letting the provider auto-follow. Handling flow:

```mermaid
flowchart TD
    A["Receive ReferralException / reference"] --> B["Read referral URL"]
    B --> C{"Scheme + host + port allowlist?"}
    C -->|"No"| X["Reject + audit"]
    C -->|"Yes"| D["Check TLS / DNS / egress"]
    D --> E{"Target DN in allowed naming context?"}
    E -->|"No"| X
    E -->|"Yes"| F["Check scope/filter/attributes"]
    F --> G{"Are caller and service account authorized?"}
    G -->|"No"| X
    G -->|"Yes"| H["Select dedicated credential for trust domain"]
    H --> I["Create context with timeout + hop/deadline"]
    I --> J["Execute bounded request"]
    J --> K["Check subsequent result/partial references"]
    K --> L["Audit + return contract-compliant result"]
```

A policy should follow these steps:

1. **Parse the referral URL** per LDAP URL syntax; never concatenate/split strings manually.
2. Normalize scheme, hostname, port, and check the exact allowlist.
3. Verify DNS/IP against network policies and block unapproved internal addresses.
4. Verify TLS certificate/hostname and forbid downgrades.
5. Parse DN into `Name`/`LdapName`; verify naming context/tenant.
6. Inspect attributes, scope, and filter in the referral URL.
7. Check caller authorization and service-account credential policy.
8. Open a new connection with its own timeouts, credentials, and context lifecycle.
9. Enforce hop limits, deadlines, result counts, and connection limits.
10. Handle subsequent referrals through **the same policy**; prevent loops.
11. Audit and classify results as complete or partial.

### Never Call `getReferralContext()` Before Checking the Target

JNDI's `ReferralException` provides an API to obtain a referral context. Never immediately call the method that creates a context from the original environment before checking the referral. If that environment holds a bind principal/password, the provider may reuse those credentials to connect to the target.

A safer design separates two phases:
- **Policy evaluation:** decides which URL/target/credential is allowed;
- **Connection creation:** only after policy passes, creates a context with an environment built specifically for that target.

Across multiple trust domains, never share one bind password across all referral hosts. Map host/naming context to dedicated credentials, or refuse to follow if no suitable authentication mechanism exists.

### Pseudocode for a Policy Adapter

The snippet below illustrates the flow, not a complete JNDI referral parser implementation:

```java
public ReferralDecision evaluate(
        ReferralTarget target,
        CallerIdentity caller,
        SearchContract originalQuery) {

    if (!targetPolicy.isAllowedScheme(target.scheme())) {
        return ReferralDecision.reject("scheme_not_allowed");
    }

    if (!targetPolicy.isAllowedHostAndPort(
            target.host(), target.port())) {
        return ReferralDecision.reject("destination_not_allowed");
    }

    if (!scopePolicy.isAllowedNamingContext(target.baseDn(), caller)) {
        return ReferralDecision.reject("naming_context_not_allowed");
    }

    if (!queryPolicy.isNoBroaderThan(
            target.query(), originalQuery, caller)) {
        return ReferralDecision.reject("query_scope_expanded");
    }

    CredentialProfile profile =
            credentialPolicy.profileFor(target);

    if (profile == null) {
        return ReferralDecision.reject("no_approved_credentials");
    }

    return ReferralDecision.allow(profile);
}
```

`ReferralTarget`, `CallerIdentity`, `SearchContract`, and `ReferralDecision` are illustrative application-defined types, not Spring LDAP classes. Parsing/normalizing referral URLs and opening JNDI contexts must be implemented for your exact API/JDK/provider; production code must close contexts properly, handle exceptions, and enforce time bounds.

**If full verification is not possible, refusing to follow** is the safer option. There is no requirement forcing an application to follow every referral a server returns.

## 13. Hop Limits, Loops, and Resource Bounds

A referral can point to another referral. A faulty or misconfigured topology can form a cycle:

```text
LDAP-A → referral LDAP-B
LDAP-B → referral LDAP-C
LDAP-C → referral LDAP-A
```

Applications must bound:

- Maximum hop count;
- Total elapsed time for the entire operation;
- Connect/read time per target;
- Number of unique targets touched;
- Total connections/referral contexts opened;
- Total entries/bytes processed;
- Retry counts after transient failures.

A hop limit counting only follow steps does not replace an allowlist. Conversely, an allowlist does not prevent loops among valid hosts. Both are needed.

### Loop Detection

Store a set of normalized referral targets within the scope of a single request. If the same target/base/query is encountered again, stop the chain and log a topology error. Never use unnormalized raw URLs as uniqueness keys, since hostnames can differ in case or URLs can carry default components.

### Overall Deadline

Suppose an API has a 3-second deadline, yet each referral target attempts a 2-second connect, 5-second read, and up to 5 hops. That configuration is misaligned; a single request can hold a thread many times longer than the deadline.

The overall deadline must cover:
- Parsing/policy evaluation;
- DNS and TCP/TLS;
- Bind;
- LDAP operation;
- Subsequent referrals;
- Mapping and result aggregation.

Never retry referral loops or policy-rejected targets.

## 14. Spring Data LDAP Repositories and Referrals

Spring Data LDAP repositories operate through Spring LDAP infrastructure. A repository does not automatically turn referrals into an authorization policy.

Example:

```java
public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {
    List<DirectoryPerson> findByUid(String uid);
}
```

A call like:

```java
List<DirectoryPerson> people =
        repository.findByUid("linh");
```

executes an LDAP search via the configured template/context source. If the server returns referrals/continuation references, behavior depends on JNDI referral settings and Spring LDAP's partial-result handling.

No standard repository annotation automatically:
- Restricts referral targets by tenant;
- Enforces a host allowlist;
- Selects per-referral credentials;
- Preserves HTTP caller authorization;
- Guarantees complete, deduplicated results across multiple naming contexts.

If referral handling is a core requirement, consider introducing a dedicated **directory adapter/service** rather than letting every repository method auto-follow. The adapter can enforce endpoints, policies, timeouts, auditing, and result mapping.

### Separating Repositories by Trust Boundary

If directories A and B belong to distinct trust domains, maintain separate context sources/templates and service accounts. Avoid configuring a single template able to read every domain and letting referrals expand arbitrarily.

Conceptual example:

```text
acmeContextSource
  base = ou=people,ou=acme,dc=example,dc=org
  bind = acme-read-only
  referral policy = throw

partnerContextSource
  base = ou=people,dc=partner,dc=example,dc=org
  bind = partner-read-only
  referral policy = throw
```

The application calls the respective service only when the caller has permission and the workflow allows it. Two directories can have differing schemas, matching rules, ACLs, lifecycles, and retention.

## 15. Tenant Isolation and Authorization Cannot Be Delegated to Referrals

In multi-tenant applications, tenant boundaries must be established from **the authenticated caller and application policy**, not from referral URLs.

Example request:

```text
Caller:
  subject = user-123
  tenant = acme

Allowed base:
  ou=people,ou=acme,dc=example,dc=org
```

Referral target:

```text
ldaps://ldap.example.org/ou=people,ou=other,dc=example,dc=org
```

The target may share the same host and certificate and be readable by the service account. Yet a caller belonging to `acme` has no right to receive data from `other`. The application must reject it.

### Pre- and Post-Referral Checks

**Before following:**
- Is the caller authorized for the target tenant/naming context?
- Is the referral target on the allowlist?
- Does the query retain mandatory predicates?
- Which credential profile is permitted?

**After receiving results:**
- Does every entry DN fall within the allowed tenant scope?
- Are attributes within the output allowlist?
- Do results duplicate or conflict with entries from another source?
- Did any entry arrive from an unexpected target?
- Are search results complete per contract?

Never return raw LDAP entries directly from APIs. Map to DTOs holding only allowed fields, and enforce per-object authorization checks if policy requires object-level permissions.

## 16. Referrals, Group Membership, and Sensitive Data

A group can hold `member` DNs residing in another naming context:

```ldif
dn: cn=engineering,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: engineering
member: uid=linh,ou=people,ou=acme,dc=example,dc=org
member: uid=partner-user,ou=people,dc=partner,dc=example,dc=org
```

When an application resolves `member` DNs, it may need to access multiple naming contexts or follow referrals. Never assume every `member` DN belongs to the same directory, tenant, or access tier.

Questions to answer:
- Is the group permitted to contain external members?
- Is the caller authorized to view external member identities?
- Does the service account have rights to read the target directory?
- Is returning email/telephone/title from the target allowed?
- If the target is unavailable, is group membership treated as incomplete or failed?
- When a member is deleted/disabled, where are group references updated?

When using group membership for access decisions, **partial referral results can produce wrong authorization**. For example, the app may skip a reference and conclude a user is not in a group, or follow a referral outside the tenant and grant access based on groups the caller is not permitted to inspect.

Sensitive data requires attribute allowlists, output DTOs, auditing, and explicit retention rules. Never widen attributes simply because the target server can return them.

## 17. Common Errors When Following Referrals

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Search returns only partial entries | `SearchResultReference` ignored or partial result | Determine if business needs full results; handle referrals or report incomplete |
| Enabling `follow` surfaces another tenant's data | Target naming context is broader or service account can read it | Stop auto-following; enforce tenant scope/allowlist and authorization |
| Bind fails on referral target | Credentials invalid in target trust domain | Use approved credential profile or refuse to follow |
| TLS handshake fails | Target lacks valid certificate / hostname mismatch | Fix CA/cert/hostname; never trust-all or downgrade |
| Request latency multiplies | Referral chain, DNS/connect timeouts, or slow target | Hop limit, overall deadline, per-target metrics |
| Referral loop | Servers refer back in a cycle | Track visited targets, enforce hop limit, and fix topology |
| Search returns duplicate entries | Multiple naming contexts hold overlapping data | Deduplicate by stable identity per policy; never merge blindly |
| `PartialResultException` disappears after enabling ignore | Exception suppressed; does not prove completeness | Mark partial/inspect references; ignore only if business accepts it |
| Referral points to unfamiliar internal host | Target outside allowlist / SSRF | Reject, enforce network egress controls, and audit |
| Application accesses unexpected OUs | App authorization relied on overly broad service bind | Separate service accounts/contexts by trust boundary |
| Filter or scope widens | URL/referral query components altered | Validate effective query before following |
| Search times out on target | Timeout configured only on initial source or target is slow | Apply timeouts/deadlines across every hop |
| Referral exception mapped to 404 | Overly broad exception catch | Classify topology/availability separately; do not pretend entry is absent |
| Results vary across nodes | Differing schemas/ACLs/replication | Verify endpoint role, consistency, and source of truth |

## 18. Testing Referrals Against a Test Directory

Never test non-allowlisted referral hosts or credential forwarding in production. Use a test environment with two naming contexts and two controllable LDAP endpoints.

### Test Model

```text
LDAP-A:
  dc=example,dc=org
  ou=people,ou=acme,...

LDAP-B:
  dc=partner,dc=example,dc=org
  ou=people,...

LDAP-A:
  Can return referrals to LDAP-B for a naming context
```

Create test bind accounts:
- `acme-reader` reads only the Acme subtree;
- `partner-reader` reads only the Partner subtree;
- Never use administrator credentials in referral tests;
- Enable logs/auditing on both A and B to verify which identity bound.

### Test Matrix

| Case | Scenario | Expectation |
| --- | --- | --- |
| **T1 — ignore** | Server returns referral result | Client does not auto-follow; app receives proper partial/error semantics |
| **T2 — throw** | Server returns referral | Referral surfaces to handler; no target connection opened before policy |
| **T3 — follow allowlisted** | Target allowlisted, valid TLS, approved credentials | Follows referral successfully and returns only in-scope data |
| **T4 — host outside allowlist** | Referral to unpermitted host | Rejected before connecting; audited |
| **T5 — unusual port** | Referral uses port outside policy | Rejected |
| **T6 — plaintext downgrade** | Source LDAPS, referral target plaintext LDAP | Rejected per policy |
| **T7 — invalid certificate** | Target hostname mismatch / untrusted CA | TLS fails; verification not disabled |
| **T8 — cross-tenant** | Acme query receives referral to Partner | No Partner entries returned to Acme caller |
| **T9 — DN outside base** | Referral base broader or outside permitted naming context | Policy rejects |
| **T10 — scope/filter broaden** | Referral URL requests wider subtree/filter | Rejected or query re-constrained per verified contract |
| **T11 — broad attributes** | Target requests extra PII attributes | Fields outside allowlist are not returned |
| **T12 — credentials** | Target outside trust domain | Original bind credentials are not sent |
| **T13 — nested referral** | B returns another referral to C | Each hop checked; bounded hops/deadline |
| **T14 — loop** | A → B → A | Loop halted; no infinite connections |
| **T15 — partial results** | A returns entries then `SearchResultReference` | Results marked incomplete or handled fully per policy |
| **T16 — ACL** | Target denies service account | Does not turn into empty result or fall back to admin bind |
| **T17 — timeout** | Target unresponsive | Overall deadline respected; availability error clear |
| **T18 — group member** | Group holds DNs in another naming context | Resolved per policy without widening caller privileges |

### Checking with `ldapsearch`

Query a naming context directly on an approved endpoint:

```bash
ldapsearch -x \
  -H ldaps://ldap-a.example.org:636 \
  -D "cn=acme-reader,ou=services,dc=example,dc=org" \
  -W \
  -b "ou=people,ou=acme,dc=example,dc=org" \
  -s sub "(objectClass=inetOrgPerson)" \
  dn uid cn mail
```

Use `-W` for interactive password entry; never pass passwords on the command line. Configure certificate trust chains/hostnames. To test referrals, use a test directory with referrals explicitly configured; never infer referral behavior merely because endpoint B is reachable.

### What Must Integration Tests Assert?

Do not assert only that a Java method returns a `List`. Verify:

- Which endpoints A and B were actually contacted;
- Which bind identity was used on each endpoint;
- Zero connections attempted to rejected hosts;
- Effective base DN, scope, filter, and attributes;
- Caller tenant receives no data from other tenants;
- Partial results are represented accurately;
- Hop counts/deadlines are enforced;
- All contexts/enumerations are closed;
- Logs/audits contain no passwords, tokens, or unnecessary PII.

Mocking `LdapOperations` cannot verify referral chasing, JNDI credential behavior, TLS, or network egress. Run integration/fault-injection tests on the exact JDK, Spring LDAP, and directory server versions deployed.

## 19. Runbook When a Referral Expands Unexpectedly

If you detect the application connecting to an unapproved target or returning out-of-scope data:

1. **Stop following:** switch policy to `throw` or disable automatic referral paths per change/incident procedures.
2. **Restrict network egress:** block non-allowlisted hosts/ports at the firewall/network policy layer.
3. **Identify used credentials:** inspect target LDAP logs for the bind identity; never record secrets.
4. **Assess exposure:** determine affected tenants, DNs, attributes, timeframe, callers, and data volume returned.
5. **Rotate credentials** if bind secrets may have been sent outside the trust boundary.
6. **Audit application authorization:** check whether callers received out-of-scope data and whether responses/caches/logs stored it.
7. **Inspect source server topology/referral config:** fix incorrect referral targets or naming contexts.
8. **Add policy and regression tests:** host/port/scheme, DN, scope, filter, attributes, hops, and credentials.
9. **Reconcile downstream copies:** caches, search indexes, audits, and data exports per incident/data-retention policy.
10. **Re-enable following only** after target, TLS, ACLs, credential mapping, and tenant isolation are verified.

Never delete audit logs to "cover tracks"; preserve evidence per incident policy. If the issue is solely a partial search caused by ignored referrals, assess whether missing results caused wrong decisions before changing policy.

## 20. Misconceptions to Avoid

| Misconception | Reality |
| --- | --- |
| "A referral is failover to a replica." | Referrals redirect to another naming context/server; targets are not guaranteed to be replicas |
| "Because the source LDAP server sent a referral, the app has permission to read the target." | Referrals only redirect; targets enforce their own ACLs and apps must still authorize callers |
| "Enabling `follow` just makes searches complete." | It can connect to other hosts/naming contexts and expose credentials if policies are flawed |
| "Valid TLS means the target is permitted." | TLS verifies the peer against a truststore; allowlists and business trust boundaries are separate decisions |
| "The initial base DN always constrains referral targets." | Referrals can point to different DNs/naming contexts; validate target/effective queries |
| "Ignoring referrals guarantees the returned list is complete." | It may be only a partial result |
| "`setIgnorePartialResultException(true)` fixes the topology." | It may hide exceptions and drop portions of data |
| "If the service account can read it, the caller can too." | LDAP bind authorization differs from application authorization |
| "A referral URL only contains a hostname." | It can carry DN, attributes, scope, and filter |
| "Allowlisting a domain suffix is enough." | Require exact host/port/scheme and network egress controls |
| "Every referral has only one hop." | Nested referrals or loops can occur |
| "If a target is allowlisted, every DN on it is valid." | Naming context, tenant, attributes, and caller scope must still be checked |
| "Repositories automatically enforce referral security." | Repositories use `ContextSource`/templates; there is no automatic tenant/referral policy |
| "Catching all exceptions and returning the current list is good enough." | It can turn partial results into misleading data without informing callers |

## 21. Self-Assessment Questions

**Question 1.** Does an LDAP referral mean the initial server granted the client permission to read the target server?  
**Answer:** No. A referral is merely routing information. The target server authenticates and enforces its own ACLs, and the application must also authorize the caller.

**Question 2.** How do `follow` and `throw` differ?  
**Answer:** `follow` lets the JNDI provider chase referrals automatically. `throw` surfaces referrals to the application via `ReferralException` so targets can be checked before deciding.

**Question 3.** Why shouldn't `follow` be enabled when using a service account that can read the entire enterprise directory?  
**Answer:** Referrals can lead to unintended hosts/naming contexts and the provider may reuse the original context's security environment. This risks credential disclosure and returning data outside tenant scope.

**Question 4.** Which parts of a query can a referral URL alter?  
**Answer:** It can specify host/port/scheme, DN, attributes, scope, and filter. The effective query must be verified.

**Question 5.** Does `ignore` guarantee a complete search list?  
**Answer:** No. The server may have returned some entries while others sit behind a `SearchResultReference`; `ignore` can leave partial results.

**Question 6.** Is `setIgnorePartialResultException(true)` a safe way to avoid referral errors?  
**Answer:** Not by default. It can make the application drop unreceived portions of results; use it only if business rules accept partial results and surface that status clearly.

**Question 7.** A referral points to a host with a valid certificate that is not on the allowlist. Should it be followed?  
**Answer:** No. Valid TLS does not replace destination allowlists and trust policies.

**Question 8.** The caller belongs to tenant Acme, yet a referral leads to the Partner OU, and the service account can read both. What should the application do?  
**Answer:** Reject the target or handle per approved policy; never return Partner data to an Acme caller.

**Question 9.** How should a referral chain A → B → A be handled?  
**Answer:** Track visited targets, enforce hop/deadline limits, and halt upon detecting a loop.

**Question 10.** Are referrals and alias dereferencing the same thing?  
**Answer:** No. Referrals redirect clients to another server/naming context; alias dereferencing resolves alias entries during a search.

## 22. Implementation Checklist

- [ ] Distinguished referral result code 10 and `SearchResultReference` from failover/replication/aliases.
- [ ] Understood that referral URLs can carry host, port, DN, attributes, scope, and filter.
- [ ] Deliberately chose `ignore`/`follow`/`throw` and tested on the exact JDK/provider.
- [ ] Disabled automatic following for untrusted referrals or unverified credential behavior.
- [ ] Enforced exact host, port, and scheme allowlists, network egress controls, and TLS hostname/CA validation.
- [ ] Prevented sending bind credentials or user credentials to referral targets outside the trust domain.
- [ ] Validated base DN, tenant, scope, filter, and attributes before each hop.
- [ ] Parsed/compared DNs structurally via RDNs; avoided string suffixes or comma splitting.
- [ ] Checked caller authorization separately from service-account LDAP ACLs.
- [ ] Never silently ignored `PartialResultException`/`SearchResultReference` when business logic needs complete results.
- [ ] Enforced hop limits, loop detection, per-target timeouts, and overall deadlines.
- [ ] Resolved cross-naming-context group members under the same referral/tenant policy.
- [ ] Allowlisted DTO/output attributes; never returned raw LDAP entries.
- [ ] Audited accepted/rejected referrals, endpoint roles, masked naming contexts, and policy reasons.
- [ ] Added integration tests for cross-tenant, unknown hosts, unusual ports, TLS, credentials, nested referrals, loops, partial results, and timeouts.
- [ ] Prepared a runbook for unexpected referral expansion and credential rotation procedures upon exposure.

## References

- [RFC 4511 — LDAPv3 Protocol: Referral result and SearchResultReference](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4516 — LDAP URL String Format](https://www.rfc-editor.org/rfc/rfc4516.html)
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html)
- [RFC 4514 — LDAP Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514.html)
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515.html)
- [Oracle JNDI — Referrals in JNDI](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/jndi.html)
- [Oracle JNDI — Manually Following Referrals](https://docs.oracle.com/javase/jndi/tutorial/ldap/referral/throw.html)
- [Oracle JNDI — LDAP & LDAPS URLs](https://docs.oracle.com/javase/jndi/tutorial/ldap/misc/url.html)
- [Spring LDAP — Configuration and referral handling](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — AbstractContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html)
- [Spring LDAP — LdapTemplate API and partial result handling](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html)
- [Spring LDAP — LdapOperations API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
