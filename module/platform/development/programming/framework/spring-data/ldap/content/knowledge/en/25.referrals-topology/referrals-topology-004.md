# Controlling Identity and Credentials When Following Referrals

In an LDAP system spanning multiple domains, servers, or data partitions, a search operation sometimes receives a **referral**: a pointer to another LDAP server that may know the location of the requested entry. Following referrals can increase the likelihood of finding the right data, but it also opens a **new trust boundary**. When the client opens a connection to the referred server, which identity does it use, does it resend the old password, is the transport protected, and is the target server permitted to read user data?

This lesson belongs to the **Referrals and Topology** chapter of the `SPRING_DATA_LDAP` module. We will establish a policy to protect identity and credentials when using Spring Data LDAP, Spring LDAP `LdapTemplate`, JNDI, and multiple `ContextSource` instances. The goal is not to turn on `follow` so every referral runs automatically, but to know when following is permitted, **which account to follow with**, and how to verify that no credentials are sent to out-of-policy targets.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain **LDAP Referrals** and **SearchResultReference**, distinguishing them from aliases, replication, and load balancing.
2. Read an LDAP URL and identify the target host, base DN, scope, filter, and security risks.
3. Distinguish `java.naming.referral=ignore`, `follow`, and `throw` in JNDI; configure them via Spring LDAP or Spring Boot.
4. Understand why **the Bind DN and password on the source connection must not be assumed valid for all referrals**.
5. Design a **fail-closed** policy: allowed endpoints, TLS, least privilege, separate credentials, hop limits, and partial results.
6. Configure multiple `LdapContextSource`/`LdapTemplate` beans for approved domains, avoiding automatic credential forwarding.
7. Integrate repositories/ODM, DNs, `objectClass`, and safe filters without breaking authentication boundaries.
8. Test spoofed referrals, downgrades to `ldap://`, loops, certificate errors, ACLs, and incomplete Search results.

## 2. Context: Multiple Directories in One Topology

Suppose a company has two directories:

~~~text
LDAP A – ldap-core.example.org
  Suffix: dc=example,dc=org
  ├── ou=people
  │   └── uid=lan
  └── dc=emea  ── referral ──┐
                            │
LDAP B – ldap-emea.example.org
  Suffix: dc=emea,dc=example,dc=org
  └── ou=people             │
      └── uid=anna ◀────────┘
~~~

The two servers manage different naming contexts. When a client queries data in the EMEA region through LDAP A, Server A may return a suggested URL:

~~~text
ldaps://ldap-emea.example.org:636/dc=emea,dc=example,dc=org
~~~

This URL means **the target server may be able to handle the request next**. It does not by itself prove that the server belongs to the organization, is trusted, has valid TLS, or is authorized to receive client credentials.

### Identities of the Two Service Accounts

| Component | LDAP A | LDAP B |
| --- | --- | --- |
| Connection URI | `ldaps://ldap-core.example.org:636` | `ldaps://ldap-emea.example.org:636` |
| ContextSource base | `dc=example,dc=org` | `dc=emea,dc=example,dc=org` |
| Bind DN | `cn=svc-core-reader,ou=service,dc=example,dc=org` | `cn=svc-emea-reader,ou=service,dc=emea,dc=example,dc=org` |
| Secret | `LDAP_CORE_PASSWORD` | `LDAP_EMEA_PASSWORD` |
| Permissions | Search granted entries on A | Search granted entries on B |

**Do not share passwords by default between the two directories.** The Bind DN name is only part of an identity; read/write permissions are governed by ACLs, authentication rules, and each directory's policies. Even if the same username appears on both servers, it does not mean passwords or usage permissions can carry over.

## 3. What Is a Referral at the Protocol Level?

Per RFC 4511, an LDAP server can return **resultCode 10 – referral** if it cannot or will not process a request and knows where it can be handled. A referral contains one or more URIs of another service.

For Search, there is an additional situation—**SearchResultReference**: the server locates the search base and starts returning local entries, but encounters data partitioned onto another server. The response can then include **local entries and continuation references**. Already-received entries must not be assumed to be the **entire** result.

~~~mermaid
sequenceDiagram
    participant App as Spring LDAP client
    participant A as LDAP A
    participant B as LDAP B
    App->>A: Search under dc=example,dc=org
    A-->>App: SearchResultEntry (core partition)
    A-->>App: SearchResultReference (EMEA partition URL)
    Note over App: Decide whether access to B is permitted
    alt B is approved, with separate credentials
        App->>B: TLS connection, Bind with svc-emea-reader
        B-->>App: Results per ACL on B
    else Referral not permitted
        App-->>App: Do not connect to B; report partial/blocked
    end
~~~

### Referrals Are Neither Aliases Nor Replicas

| Mechanism | Nature | Impact on identity |
| --- | --- | --- |
| **Referral** | Server suggests another URI to continue processing. | Client may establish a new connection/Bind. |
| **SearchResultReference** | Reference to another partition within Search results. | Results may be incomplete if not followed. |
| **Alias** | LDAP entry referencing another name, with its own dereferencing mechanism. | Does not imply connecting to another server. |
| **Replication / failover URL** | Multiple servers holding replicated data/serving the same goal. | Must evaluate each server's policy; not a protocol referral. |

Configuring an array of URLs in `LdapContextSource` for connection failover **does not replace** referral design. Conversely, following referrals does not guarantee targets are replicas of each other.

## 4. LDAP URL Structure and Data That Must Be Checked

Per RFC 4516, an LDAP URL can carry:

~~~text
ldap[s]://host:port/dn?attributes?scope?filter?extensions
~~~

Illustrative example:

~~~text
ldaps://ldap-emea.example.org:636/ou=people,dc=emea,dc=example,dc=org
~~~

Components requiring policy control:

| URL part | Meaning | Risk if trusted unconditionally |
| --- | --- | --- |
| Scheme `ldap`/`ldaps` | Connection protocol, transport protection. | Downgrading from TLS to an unencrypted connection. |
| Host | Target server. | Connecting to unapproved hosts, malicious DNS, or SSRF. |
| Port | Server port. | Connecting to unexpected services. |
| DN | New base or target entry of the operation. | Querying/modifying outside authorized branches. |
| Attribute list | Attributes requested to be returned. | Exposing unnecessary attributes if ACLs/application checks are weak. |
| Scope | Search scope. | Unintentionally widening from ONELEVEL to SUBTREE. |
| Filter | Search condition that may change in a referral. | Broadening query scope, altering business semantics. |
| Extension | Additional info, potentially carrying custom rules. | Unexpected provider behavior. |

**Policies must not rely solely on naive host string comparison.** Check the scheme, normalized host, port, resolved DNS/IP targets, permitted DN subtrees, operation type, Search limits, and certificate validity. If a referral URL omits the DN or Search parameters, the RFC defines rules to inherit some components from the original request; the application must still evaluate the **effective final request**, not just the fields explicitly present in the URL.

Never embed usernames/passwords in LDAP URLs, and never treat a referral URL as an authorization grant.

## 5. Three JNDI Modes: ignore, follow, and throw

JNDI has the `Context.REFERRAL` property (environment key `java.naming.referral`) with three values:

| Mode | General behavior | Security assessment |
| --- | --- | --- |
| `ignore` | Does not actively follow referrals. Provider may use specific controls; incomplete Searches may throw `PartialResultException`. | Avoids auto-connecting to other targets, but missing data must be handled. |
| `follow` | Allows the provider to follow referrals automatically. | Use only after understanding/configuring target, credential, TLS, and follow-limit policies. |
| `throw` | Raises referral events to the caller (typically via `ReferralException`) to decide handling. | Suitable for fail-closed behavior and explicit target approval. |

Detailed behavior depends on the JNDI provider and LDAP server. **Never assume all three modes always return the same Search entry count** or complete results.

### What Happens When follow Is Enabled?

A common mental trap is: "Referrals are just like HTTP redirects; the provider handles them safely." In reality, the provider must connect to another server and choose credentials for Binding. Depending on the implementation and call pattern, it can **inherit the JNDI environment** from the source context, including principal or credentials. Therefore, **there is no basis to conclude that enabling `follow` will never forward credentials**.

According to the Java JNDI API, `ReferralException.getReferralContext()` creates a referral context from the **source context's environment**; the `getReferralContext(Hashtable env)` overload allows specifying a different environment. Calling the no-argument overload without controlling the environment is risky if the source context holds sensitive service passwords.

**Recommended policy for applications without full control over topology:** default to `throw`, do not follow unplanned referrals; then connect to known servers using **separately configured** contexts/credentials.

## 6. Identities Must Be Separated Per Target

Three distinct identities must be kept clear:

1. **HTTP caller identity:** the user authenticated into the application (e.g., via session or OAuth/OIDC).
2. **Bind identity to LDAP A:** a service account, such as `svc-core-reader`.
3. **Bind identity to LDAP B:** a different account, such as `svc-emea-reader`.

~~~mermaid
flowchart TD
    U["API Caller<br/>application-level permissions"] --> S["DirectorySearchService"]
    S --> A["ContextSource A<br/>svc-core-reader + secret A"]
    S --> B["ContextSource B<br/>svc-emea-reader + secret B"]
    A --> OA["ACL LDAP A<br/>dc=example,dc=org"]
    B --> OB["ACL LDAP B<br/>dc=emea,dc=example,dc=org"]
    A -. "Do not copy password A" .-> B
~~~

**A successful LDAP Bind does not mean the API caller is authorized.** Conversely, a user allowed to view the directory in the core partition is not automatically allowed to view the directory in the EMEA partition. Authorization must evaluate **actor**, **data partition**, and **operation**.

### Never Use End-User Passwords as Fallback Credentials

If an application handles user login via LDAP, it must not blindly send the password they just entered to any target referred by a referral. Doing so can leak the password to another directory or a compromised endpoint.

When cross-region authentication is genuinely needed, use federation mechanisms or an organization-approved authentication scheme; if direct Binding to another partition is required, explicitly define destination, trust, user identity, consent/policy, and TLS beforehand. Never solve this by "trying the user's password against every referral".

## 7. Security Checks Before Following a Referral

A referral should proceed only if all mandatory checks pass.

~~~mermaid
flowchart TD
    A["Receive referral/continuation reference"] --> B{"Is target in allowlist?"}
    B -->|"No"| F["Reject and mark result incomplete"]
    B -->|"Yes"| C{"Are scheme, host, port,<br/>DNS/IP, and TLS valid?"}
    C -->|"No"| F
    C -->|"Yes"| D{"Are base DN, scope, filter,<br/>and operation permitted?"}
    D -->|"No"| F
    D -->|"Yes"| E{"Separate credential<br/>with least privilege available?"}
    E -->|"No"| F
    E -->|"Yes"| G{"Within hop limit,<br/>timeout, visited targets?"}
    G -->|"No"| F
    G -->|"Yes"| H["Create controlled target context"]
    H --> I["Search per target ACL"]
    I --> J["Attach provenance and completeness status"]
~~~

Specific rules:

- **Explicit allowlist:** maintain a controlled configuration list of `scheme + hostname + port + base DN`; never accept arbitrary addresses from LDAP responses or HTTP clients.
- **SSRF protection:** enforce egress firewalls/network policies and verify DNS/IPs do not resolve to metadata services, loopback, or disallowed networks; account for DNS rebinding and resolution changes between check time and connection time.
- **Mandatory TLS:** connect to target servers only via LDAPS or properly established StartTLS **before Simple Bind**, verifying hostname/SAN and CA chain; never fall back to plaintext.
- **Per-target credentials:** each target has its own Bind DN and secret; never copy `Context.SECURITY_CREDENTIALS` from the source.
- **Privilege bounds:** readers only Search/read permitted attributes; never use an admin account to "make referrals work".
- **Depth limits:** cap hop count, server count, total duration, entry count, and record visited targets to prevent loops.
- **Data policy:** if a mandatory region is unreachable, return an error status or **explicitly marked** partial results—never silently report "no users".
- **Never auto-follow for write operations:** Add/Modify/Delete/Rename crossing into another naming context requires checking permissions, DN uniqueness, idempotency, and partial-failure consequences.

## 8. Configuring Spring Boot Not to Follow Referrals Automatically

If the application connects to a single directory using a Spring Boot version supporting the referral property (e.g., Spring Boot 3.5+), configure it as follows. All LDAP settings must reside under **the same `spring.ldap` branch**:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap-core.example.org:636
    base: dc=example,dc=org
    username: cn=svc-core-reader,ou=service,dc=example,dc=org
    password: "${LDAP_CORE_PASSWORD}"
    referral: throw
    template:
      ignore-partial-result-exception: false
~~~

`spring.ldap.referral` was added in Spring Boot 3.5; if the application uses an older Boot release, configure `LdapContextSource#setReferral("throw")` directly or customize the `ContextSource` properly. Do not assume a property unrecognized by your current version will take effect.

`ignore-partial-result-exception: false` prevents accidentally ignoring `PartialResultException`. This property **does not make results complete by itself**; it only decides how `LdapTemplate` reacts when the provider reports incomplete results.

**Conservative default:** `throw` lets the system know when a referral occurs; the integration layer then decides handling per policy rather than letting a provider choose endpoints and Bind environments on its own.

## 9. Separate ContextSource Configuration for Two LDAP Servers

If the system knows trusted LDAP partitions upfront, a simple and easily auditable approach is **not parsing referral URLs to connect**, instead mapping business regions to preconfigured endpoints.

Example `application.yml` configuration with two credential sets:

~~~yaml
directory:
  core:
    url: ldaps://ldap-core.example.org:636
    base: dc=example,dc=org
    bind-dn: cn=svc-core-reader,ou=service,dc=example,dc=org
    password: "${LDAP_CORE_PASSWORD}"
  emea:
    url: ldaps://ldap-emea.example.org:636
    base: dc=emea,dc=example,dc=org
    bind-dn: cn=svc-emea-reader,ou=service,dc=emea,dc=example,dc=org
    password: "${LDAP_EMEA_PASSWORD}"
~~~

This is an **application-specific configuration namespace**, not Spring Boot auto-configured properties. We inject each value via `@Value` to build beans.

`config/DirectoryTopologyConfig.java`:

~~~java
package com.example.directory.config;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryTopologyConfig {

    @Bean("coreContextSource")
    public LdapContextSource coreContextSource(
            @Value("${directory.core.url}") String url,
            @Value("${directory.core.base}") String base,
            @Value("${directory.core.bind-dn}") String bindDn,
            @Value("${directory.core.password}") String secret) {
        return source(url, base, bindDn, secret);
    }

    @Bean("emeaContextSource")
    public LdapContextSource emeaContextSource(
            @Value("${directory.emea.url}") String url,
            @Value("${directory.emea.base}") String base,
            @Value("${directory.emea.bind-dn}") String bindDn,
            @Value("${directory.emea.password}") String secret) {
        return source(url, base, bindDn, secret);
    }

    @Bean("coreLdapTemplate")
    public LdapTemplate coreLdapTemplate(
            @Qualifier("coreContextSource")
            LdapContextSource source) {
        return new LdapTemplate(source);
    }

    @Bean("emeaLdapTemplate")
    public LdapTemplate emeaLdapTemplate(
            @Qualifier("emeaContextSource")
            LdapContextSource source) {
        return new LdapTemplate(source);
    }

    private LdapContextSource source(
            String url, String base, String bindDn, String secret) {
        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(secret);

        // Do not automatically follow referrals originating within each region.
        source.setReferral("throw");
        return source;
    }
}
~~~

Spring invokes the `afterPropertiesSet` lifecycle method for `LdapContextSource` beans via container management. This example only illustrates **authentication and referral wiring**; for production, configure truststores/certificates, timeouts, and network policies accordingly. Never allow debug dumps of beans containing passwords.

### Why Configure It This Way?

- `coreContextSource` only holds core credentials; `emeaContextSource` only holds EMEA credentials.
- Each `LdapTemplate` is bound to the exact `ContextSource`; no secret copying occurs from LDAP A to LDAP B.
- If a partition still returns another referral, `setReferral("throw")` ensures the provider does not follow it automatically.
- Permissions can be scoped and secrets rotated per region without affecting the other region.
- When using Spring Data LDAP repositories, verify which `LdapTemplate`/`ContextSource` each repository uses. In multi-repository applications, separate repository configurations by region or use explicit `LdapTemplate` beans for cross-region flows.

**Never use a single `LdapTemplate` bean and mutate URL/username/password on its ContextSource before each request.** A singleton `ContextSource` is shared across threads; dynamically mutating credentials easily causes identity mix-ups, secret leaks, and race conditions.

## 10. Route by Approved Region, Not by Client-Supplied URL

The application can accept only an authorized region enum rather than an arbitrary host or referral URL.

`service/DirectoryPeopleService.java`:

~~~java
package com.example.directory.service;

import java.util.List;
import java.util.regex.Pattern;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class DirectoryPeopleService {

    public enum Region { CORE, EMEA }

    public record PersonSummary(String uid, String fullName) {}

    private static final Pattern UID =
            Pattern.compile("[a-z][a-z0-9._-]{1,31}");

    private final LdapTemplate core;
    private final LdapTemplate emea;

    public DirectoryPeopleService(
            @Qualifier("coreLdapTemplate") LdapTemplate core,
            @Qualifier("emeaLdapTemplate") LdapTemplate emea) {
        this.core = core;
        this.emea = emea;
    }

    public List<PersonSummary> findPerson(
            Region region, String uid) {

        if (region == null || uid == null
                || !UID.matcher(uid).matches()) {
            throw new IllegalArgumentException("Invalid region or uid");
        }

        // Actor -> region permission must be checked at the service/security layer.
        LdapTemplate template = switch (region) {
            case CORE -> core;
            case EMEA -> emea;
        };

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.ONELEVEL)
                .countLimit(10)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return template.search(
                query,
                (AttributesMapper<PersonSummary>) attributes ->
                    new PersonSummary(
                        (String) attributes.get("uid").get(),
                        (String) attributes.get("cn").get()
                    )
        );
    }
}
~~~

At runtime:

- `Region.CORE` uses base `dc=example,dc=org`, so `ou=people` points to `ou=people,dc=example,dc=org`.
- `Region.EMEA` uses base `dc=emea,dc=example,dc=org`, so the same relative search base points to `ou=people,dc=emea,dc=example,dc=org`.
- `uid` is a filter value; `LdapQueryBuilder` encodes values safely. Never concatenate `"(uid=" + uid + ")"` directly.
- Returns a two-field DTO rather than exposing full entities with DNs or auth metadata.
- Each query can still encounter its own referrals; the service must handle exceptions/warnings per system policy and **never assume an error equals "not found"**.

This is an example of **routing to approved endpoints**, not a library for automatically handling every possible `ReferralException`. For cases requiring custom programmatic referral handling, see the next section.

## 11. When Manual ReferralException Handling Is Required

At the JNDI level, applications may encounter `javax.naming.ReferralException`, which provides these APIs:

~~~java
// Illustrative JNDI API, not a complete follow loop:
Object info = referralException.getReferralInfo();

// Uses context from source environment: DO NOT call unconditionally
// if that environment contains credentials that need protection:
// referralException.getReferralContext();

// A different environment can be specified:
// referralException.getReferralContext(approvedEnvironment);
~~~

`getReferralInfo()` returns referral details, usually containing a URL. **Inspect that information first** before calling any method that creates a target context.

`getReferralContext(Hashtable env)` allows supplying a new environment, but **does not replace endpoint validation**. Without verifying that the target server is permitted, merely changing the password is insufficient: you could still send queries to a malicious server, violate network access policies, or leak data via results/logs.

### Recommended Manual Handling Flow

1. Receive the referral from the provider; **do not connect immediately**.
2. Extract the address and required parameters (without logging secrets).
3. Validate the URL per RFC 4516; check against host/port/scheme/base DN allowlists. Also verify target IP, TLS, and operation type.
4. Check hop count and visited servers to prevent loops.
5. Select **destination-specific Bind DN + secret** from the secret manager—never inherit the source context's secret.
6. Open a connection to the destination using its dedicated configuration with proper timeouts/truststore.
7. Re-execute Search with controlled base/scope/filter; do not let the target URL widen permissions arbitrarily.
8. Close the context, record results/provenance, and mark whether Search is complete or partial.
9. If any check fails: **do not follow** and return a controlled error/partial status.

When operating through `LdapTemplate`, Spring LDAP may **translate/wrap JNDI exceptions** into Spring LDAP exceptions. Therefore, code catching `javax.naming.ReferralException` directly around an `LdapTemplate.search(...)` call may not catch what you expect. Design the handling layer around the framework version's actual API/cause chain, or isolate queries to preconfigured destinations as shown in sections 9–10.

### Rule You Must Never Forget

**Never call the no-argument `getReferralContext()` in an environment holding service account passwords without first approving the target.** The JNDI API specifies that this overload reuses the source context's environment; treat it as an operation capable of carrying credentials across trust boundaries.

## 12. Cases Where Automatic follow May Be Acceptable

Not every system must prohibit `follow`. It may be considered if all of the following conditions are verified:

- Referral topology is managed by a trusted team and modified only through an approval process.
- All destinations lie within permitted networks and domains, carry valid certificates, and allow no TLS-to-plaintext downgrades.
- How the provider handles principals/credentials has been verified via network traces/logs **containing no secrets** and tested across the JDK versions in use.
- The identity used on targets is explicitly authorized, least-privileged, and approved by security policy.
- Hop limits, timeouts, size limits, and loop detection are in place.
- Tests cover scenarios where a target fails, denies authentication, or returns partial results.

If these conditions cannot be proven, the safer choice is **disabling automatic follow** and connecting explicitly to known targets.

## 13. Never Hide PartialResultException

Suppose searching `uid=anna` from LDAP A. The server may return entries in the core partition and a continuation reference to EMEA. If the client does not follow the referral, the returned result is **partial**; this is not the same as "Anna does not exist".

Spring LDAP has the property:

~~~java
ldapTemplate.setIgnorePartialResultException(false);
~~~

Setting it to `true` to avoid exceptions in environments such as Active Directory allows the application to proceed **without warning** that the Search was incomplete. This is a product and security decision, not merely a "bug-fix trick".

| Situation | Recommended handling |
| --- | --- |
| Application only needs data from one partition | Search that partition's base directly; do not promise full-topology coverage. |
| Application requires complete cross-region results | Query approved regions; if one fails, return failure or explicitly marked partial results. |
| Ignoring partial results is used | Must prove ignoring is intentional; never claim results are complete. |
| Referral points to untrusted target | Do not connect; log blocked referral and optionally return a policy error. |
| Referral points to trusted target that is unreachable | Do not return a fake empty result; record failed region status. |

Illustrative aggregated API contract example:

~~~json
{
  "complete": false,
  "searchedRegions": ["CORE"],
  "failedRegions": ["EMEA"],
  "results": [
    {"uid": "lan", "fullName": "Nguyen Thi Lan"}
  ]
}
~~~

This structure is an **HTTP-layer proposal**, not a standard LDAP response format. If the product prohibits partial responses, return a gateway/service unavailable error with a request ID instead of the JSON above.

## 14. Referrals with Spring Data LDAP Entities/Repositories

Spring Data LDAP entities map entries by DN, `@Entry`, and `@Attribute`. Example:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {
        "top", "person", "organizationalPerson", "inetOrgPerson"
    }
)
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String fullName;

    // Getters/setters are added in a real project.
}
~~~

With two `ContextSource` beans having different bases, **the exact same `@Entry(base="ou=people")` annotation** can map entries in two different regions. The entity holds no "login identity"; the connection environment determines the server, base, and Bind account.

**Notes when using repositories:**

- A repository does not determine credentials from `@Entry`; it relies on the configured `LdapOperations`/`LdapTemplate` and `ContextSource`.
- If multiple `LdapTemplate`/repository managers exist, wire them explicitly with `@Qualifier` and per-region repository configuration; prevent dependency injection from picking the wrong target.
- `@Id` holds the entry's DN. Across two regions, the same `uid` value could exist with different DNs, so use a business key combining **region + DN/uid per policy**.
- Never treat finding `objectClass=inetOrgPerson` on Server B as proof that the user holds HTTP permissions on A.
- Never return entities directly to HTTP clients if they contain DNs, permission metadata, or sensitive attributes; map to controlled DTOs.

## 15. Special Risks When Referrals Occur in Write Operations

Referrals do not appear only in Search. Per RFC 4511, servers can return referrals for many LDAP operations. For `Add`, `Modify`, `Delete`, or `Modify DN`, following a referral means the application may **write to a different server**.

For example, suppose an application calls an email update for:

~~~text
uid=anna,ou=people,dc=emea,dc=example,dc=org
~~~

If the core server lacks authority to process it and returns a referral to EMEA, automatically following with the core writer's credentials can:

- Send the core writer's password to another server.
- Write to an entry outside the intended naming context.
- Cause data conflicts, partial writes, or writes into an unauthorized system.
- Complicate auditing when logs say "Modify core" while the actual target server was EMEA.

**Recommendation:** route write operations to the proper authoritative directory **before calling LDAP**, using a dedicated service account whose ACL only modifies required attributes in that partition. If an unexpected referral is received during a write operation, stop and route to reconciliation/handling rather than blindly retrying in bulk.

Never rely on `ContextSourceTransactionManager` as an ACID guarantee across multiple LDAP servers: Spring LDAP compensating transactions (if configured) are **client-side compensating attempts**, not atomic distributed transactions with isolation across targets.

## 16. Testing Topology and Credential Policies

Prepare two test directories corresponding to LDAP A and B, each with the `inetOrgPerson` schema, `ou=people` entry, and **separate service accounts**. Configure a referral or continuation reference from A to B using your test directory's capabilities. Some servers require dedicated referral entries or superior/subordinate knowledge configuration; never assume referral LDIF syntax is identical across servers.

### Minimal Per-Region Fixtures

LDAP A contains:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Thi Lan
sn: Nguyen
mail: lan@example.org
~~~

LDAP B contains:

~~~ldif
dn: uid=anna,ou=people,dc=emea,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: anna
cn: Anna Smith
sn: Smith
mail: anna@example.org
~~~

Parent entries must exist before loading users. The data above is fixture data only; **never use real profiles or real passwords**. Operators must create bind accounts in each directory and configure appropriate ACLs and TLS.

### Direct Verification with ldapsearch

Connect **separately to each server**, without enabling automatic referral chasing before controlling targets:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap-core.example.org:636 \
  -D "cn=svc-core-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s one \
  "(uid=lan)" dn uid cn
~~~

Similarly for EMEA:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap-emea.example.org:636 \
  -D "cn=svc-emea-reader,ou=service,dc=emea,dc=example,dc=org" -W \
  -b "ou=people,dc=emea,dc=example,dc=org" -s one \
  "(uid=anna)" dn uid cn
~~~

`-W` prompts for the password interactively, avoiding passing passwords in command arguments. Verify that:

1. Core credentials work only on Core; EMEA credentials work only on EMEA.
2. Each account is restricted by ACLs to the exact OU/attributes the application needs to read.
3. TLS certificates have valid hostnames and trusted CAs; verification bypass is never enabled.
4. With `follow=throw`, an unexpected referral triggers the error/policy branch; no new connection is automatically opened to another host.
5. A failure in one region never turns into an empty result for the entire topology.

### Security Test Matrix

| Scenario | Expectation |
| --- | --- |
| Valid CORE Search | Binds as `svc-core-reader`, returns expected core entries. |
| Valid EMEA Search | Binds as `svc-emea-reader`, returns expected EMEA entries. |
| Approved A → B referral | System connects to B only per policy, using B's separate credentials without copying secret A. |
| Referral to plaintext `ldap://` | **Blocked** when credentials or protected data are involved; no automatic downgrade. |
| Referral to host not in allowlist | **Blocked**; avoids out-of-policy DNS lookups/connections if preventable beforehand. |
| Referral to unusual port | Blocked; prevents connecting to arbitrary services. |
| Expired certificate / hostname mismatch | TLS fails; never disables verification to retry. |
| Wrong password on B | Reports error for B only; never retries using password A. |
| Referral loop A → B → A | Stops due to loop/hop limit. |
| Search returns partial entries then referral | Marks `complete=false` or throws error; not treated as complete. |
| ACL on B denies reading `mail` | Does not treat `mail=null` as definitively missing data; does not escalate privileges. |
| URL contains broader filter/scope | Executes only the scope authorized by business rules. |
| HTTP client supplies arbitrary LDAP URL | Rejected; accepts only registered business regions. |
| Referral in write operation | Never automatically executes Modify/Delete on target servers outside policy. |
| Connection lost after a write operation | Checks actual state/reconciles; no blind retries. |
| Concurrent requests | Never mutates singleton `ContextSource` credentials per request. |

## 17. Monitoring, Auditing, and Troubleshooting

A referral-related incident can be an ordinary topology fault **or** a sign of a changed trust boundary. Logging must provide enough details for investigation without exposing secrets.

Information safe to log (after applying data-protection policies):

- Request/correlation ID.
- Operation (`Search`, `Add`, `Modify`, `Delete`) and business region.
- Destination ID from the allowlist, without logging full credentials or private data.
- Outcome: `ALLOWED`, `BLOCKED`, `PARTIAL`, `FAILED`, `COMPLETE`.
- Reason: `UNTRUSTED_TARGET`, `TLS_FAILURE`, `AUTH_FAILURE`, `HOP_LIMIT`, `POLICY_DENIED`.
- Duration and aggregated result counts, sufficient to spot abnormal latency or loops.

**Never log** `Context.SECURITY_CREDENTIALS`, user passwords, LDAP URLs containing sensitive data, access tokens, or full stack traces in HTTP responses.

Common errors:

| Symptom | Possibility | Check |
| --- | --- | --- |
| `ReferralException` after Search | `throw` configured and server refers to another partition. | Inspect URL against policy; do not immediately enable `follow`. |
| `PartialResultException` | Search results incomplete due to continuation reference/referral. | Clarify completeness requirements, region status, and handling strategy. |
| `Invalid credentials (49)` on region B | Secret B wrong or invalid on target. | Check secret B and Bind DN B; never reuse secret A. |
| `Insufficient access (50)` | Bind succeeded but ACL denies operation/attribute. | Check account B against the required OU and attributes. |
| TLS/SSL handshake failure | Wrong CA/hostname/SAN or TLS configuration. | Check truststore and certificate; never disable verification. |
| Repeated referral hops | A → B → A or misconfigured topology. | Check hop limit, visited set, and topology logs; stop retrying. |
| User records "disappear" | Continuation references unfollowed or wrong query base. | Compare by querying each directory directly with the right Bind DN. |
| Query unusually slow | Multi-hop referrals, distant network, or overly broad SUBTREE Search. | Bound size/time/scope; monitor per-region latency. |
| API returns 200 missing EMEA region | Partial results ignored or exceptions swallowed. | Add `complete`/`failedRegions` or return an error per contract. |
| Identities mixed across requests | Mutating singleton `ContextSource` username/secret at runtime. | Use separate beans/credentials; never mutate shared config. |

## 18. Pre-Production Checklist for Shared Environments

| Item | Passing criteria |
| --- | --- |
| Topology | List of authoritative servers and naming contexts is controlled. |
| Referral policy | `throw`/`ignore`/`follow` chosen deliberately, not relying on ambiguous defaults. |
| Endpoint allowlist | Scheme, host, port, base DN, scope, and operation are constrained. |
| Credentials | Each target has its own Bind DN/secret, least privilege, and rotation mechanism. |
| TLS | Verifies certificate chain and hostname with no fallback to plaintext. |
| Network | Restricted egress with SSRF and unexpected DNS/IP protections. |
| Partial results | Referral failures are never turned into fake complete results. |
| Loops/timeouts | Hop limits, time limits, size limits, and loop detection are configured. |
| Search filters | Uses `LdapQueryBuilder`; never concatenates untrusted input into filters. |
| DNs | Built with `LdapNameBuilder`; clients cannot choose naming contexts. |
| HTTP | Authorizes by actor and region; never relies solely on service-account Bind success. |
| Audit | Includes correlation ID, destination ID, and status without leaking secrets. |
| Integration tests | Tested trusted/untrusted referrals, TLS, ACLs, loops, and partial results. |

## 19. Exercises and Self-Assessment Questions

**Exercise 1 – Three JNDI Policies.** Predict the differing behaviors of `ignore`, `follow`, and `throw` if LDAP A returns a continuation reference to LDAP B. For each choice, describe the impact on Search completeness and credential risk.

**Exercise 2 – Per-Region Credentials.** Use two `LdapContextSource` beans as in section 9, each with its own Bind DN and password. Test `Region.CORE` and `Region.EMEA`. Intentionally misconfigure secret B and prove that B's failure **does not** trigger a retry with secret A.

**Exercise 3 – Blocking Untrusted Referrals.** In a test directory, create a referral to `ldap://unknown.example.invalid:389`. Verify the application does not connect to that host and does not ignore the error to conclude "no users found".

**Exercise 4 – Reviewing Authorization Boundaries.** Suppose an HTTP user may view Core but not EMEA. Design an authorization layer checking `Region` **before** selecting `LdapTemplate`, even though the EMEA service account has Search permissions.

**Exercise 5 – Partial Results.** Design a response DTO containing `complete`, `searchedRegions`, `failedRegions`, and a list of user DTOs. Add a unit test when one region loses connectivity.

**Exercise 6 – Referrals in Modify.** Suppose an operation updating `mail` is referred from A to B. List three reasons not to automatically send Modify to B, and design an idempotent/reconciliation workflow if region B is the authoritative directory.

### Self-Review Questions

1. How does a Referral differ from a `SearchResultReference`?
2. Besides hostname, what components can an LDAP referral URL contain?
3. Why does `java.naming.referral=follow` not automatically guarantee credential safety?
4. Why does calling the no-arg `getReferralContext()` require caution when the source context holds a Bind password?
5. Starting from which Spring Boot version in the 3.x line is `spring.ldap.referral` supported? What is the alternative when an older version lacks the property?
6. Why can `setIgnorePartialResultException(true)` produce misleading results?
7. Should cross-region users be identified by a bare `uid` or a combination of region and LDAP identifier? Why?
8. If server B's TLS certificate fails validation, is it acceptable to fall back to `ldap://` or disable verification?
9. Why doesn't an LDAP account permitted to read emails in Core automatically have that permission in EMEA?
10. In an application with repositories and multiple `LdapTemplate` beans, what wiring must be verified?
11. How do you prevent referral loops and connections to prohibited network addresses?
12. Why do referrals during Add/Modify/Delete require stricter policies than lookups?

**Remember:** a referral is a **suggestion to redirect an LDAP operation to another target**, not a trust certificate. **Never automatically forward a Bind DN and secret to arbitrary referral URLs.** Use `throw` or a controlled strategy, target allowlists, TLS, separate credentials, least-privilege ACLs, hop limits, and incomplete-result markers; with Spring Data LDAP, correctly wire repositories/`LdapTemplate` to each region's `ContextSource`.

### References

- [RFC 4511 – Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): referral result code, SearchResultReference, and follow/loop rules.
- [RFC 4516 – LDAP: Uniform Resource Locator](https://www.rfc-editor.org/rfc/rfc4516): LDAP URL components used in referrals.
- [RFC 4513 – LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): authentication, connection security, and Bind.
- [Oracle JNDI LDAP Provider Guidelines](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/jndi-ldap-gl.html): `java.naming.referral` with `ignore`/`follow`/`throw`.
- [Java ReferralException API](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/ReferralException.html): `getReferralInfo()` and `getReferralContext(env)`.
- [Spring LDAP – Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, referral policy, and `LdapTemplate`.
- [Spring LDAP – AbstractContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html): `setReferral(String)`.
- [Spring Boot 3.5 – Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.ldap.referral` and `spring.ldap.template.ignore-partial-result-exception`.
- [Spring Data LDAP – Reference](https://docs.spring.io/spring-data/ldap/reference/): `@Entry` mapping, repositories, and entry operations.
