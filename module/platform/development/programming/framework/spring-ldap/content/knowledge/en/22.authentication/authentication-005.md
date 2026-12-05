# Anonymous search before authentication and risks in Spring LDAP

## Learning Objectives

After this lesson, you will be able to:

1. Explain **anonymous LDAP search** and distinguish it from **anonymous bind**, **unauthenticated bind**, and service account bind.
2. Identify the **actual identity performing the search** in a *search-then-bind* login flow, even when the web user has not yet logged in.
3. Recognize risks of information disclosure, account enumeration, overly broad searches, LDAP filter injection, denial of service, and authentication bypass caused by empty passwords.
4. Configure `ContextSource`, `LdapTemplate`, or Spring Security LDAP to use a least-privilege read account, an explicit search scope, and user authentication via LDAP bind.
5. Test anonymous/read-only/service bind states, TLS, ACLs, and error handling without exposing passwords or directory data.

> **Core idea:** Looking up a user's DN **before** checking their password is a normal step in many LDAP systems. However, doing so **does not force** the application to search anonymously. An application can have an unauthenticated web user while still searching LDAP with a **restricted read-only service account**, and then bind using the user's DN and password.

## 1. Why Search for a User Before Authentication?

In LDAP, accounts can live in multiple branches, for example:

```text
dc=example,dc=org                    ← ContextSource base
├── ou=people
│   ├── uid=lan                      ← uid=lan,ou=people,dc=example,dc=org
│   └── ou=engineering
│       └── uid=nam                  ← uid=nam,ou=engineering,ou=people,...
├── ou=groups
│   └── cn=developers
└── ou=service-accounts
    └── cn=directory-reader
```

A user submits `username=nam` and a password. To authenticate with **simple bind**, the client needs the **actual DN of the user entry**, such as `uid=nam,ou=engineering,ou=people,dc=example,dc=org`. There are two main approaches:

**Approach A — Derive DN directly from username:** If all users truly reside in the same branch with a fixed DN rule, the application can derive `uid={username},ou=people,...` and bind. This avoids a lookup round-trip, but fails for nested branches or non-uniform DN structures.

**Approach B — Search then bind:** Use a connection permitted to search under a known base to find the entry by `(uid=nam)`, retrieve the exact DN, and then **open a separate bind session with that DN and the entered password**. The search connection may be anonymous **if** the LDAP server permits it, or bound with a dedicated read account.

```mermaid
sequenceDiagram
    participant U as Unauthenticated User
    participant A as Spring Application
    participant D as LDAP server
    U->>A: username + password
    Note over A: Reject empty password, validate input
    A->>D: Search (uid=username) using directory-reader
    D-->>A: Return exactly one DN (if found)
    A->>D: Bind with user DN + password
    D-->>A: Success / failure
    A-->>U: Login result without leaking directory details
```

In the diagram above, the web user is unauthenticated during the Search step, **yet the Search can still use the `directory-reader` identity**. Distinguish two identity layers:

- **HTTP/application identity:** Who is calling the login screen?
- **LDAP connection identity:** Is the connection to the directory currently anonymous, bound as a service account, or bound as a user account?

They **are not automatically the same**. Even after web login succeeds, the application's LDAP read operations might still run under a service account; inspect the design and ACLs to be sure.

## 2. Distinguishing Bind Types: Empty Passwords Cause the Most Confusion

Per **RFC 4513**, simple bind has three very different cases:

| DN in Bind request | Password | LDAP identity state | Meaning |
| --- | --- | --- | --- |
| Empty string | Empty string | **Anonymous** | Explicitly establishes anonymous authorization state |
| Non-empty DN | Empty string | **Unauthenticated**, still anonymous authorization state if server accepts | **Does not authenticate** the identity written in the DN |
| Non-empty DN | Non-empty password | **Authenticated**, if server verification succeeds | Normal name/password simple bind |

Notes:

1. **Protocol support for anonymous bind does not mean the server permits anonymous search on the user branch.** Reading/matching entries is governed by the directory's **access control list (ACL)**.
2. **Unauthenticated bind is not a successful login.** The RFC allows a non-empty DN with an empty password to place the session into an anonymous state. Some servers actively reject this bind type; the server's result code alone is not sufficient proof that the user authenticated.
3. If an application fails to block empty passwords and treats a Bind "success" response as authenticated, it risks **authentication bypass**. Therefore, the login boundary **must reject null/empty passwords before calling LDAP**.
4. A connection's authorization state depends on its most recent Bind result. Never reuse a connection assuming it is "still admin" after another bind; connection pools and lifecycles must be designed properly.

Dangerous **logic** example:

```text
User sends DN = "uid=lan,ou=people,dc=example,dc=org"
User sends password = "" (empty)
Application sends simple Bind without checking password
LDAP server may accept unauthenticated Bind while keeping anonymous privileges
Application misinterprets "Bind success" as logged in as uid=lan
=> Authentication can be bypassed at the application layer
```

This is an **identity-state checking** bug, not a special capability of Spring LDAP. Spring Security and authentication APIs should be used properly, paired with input validation and testing against the target server.

## 3. How Does Anonymous Search Work?

An LDAP search has these components:

| Component | Example | Role |
| --- | --- | --- |
| Search base | `ou=people` | Starting branch for search, relative to `ContextSource` base if configured |
| Search scope | `ONELEVEL` or `SUBTREE` | Direct child entries only, or the entire subtree |
| Filter | `(&(objectClass=inetOrgPerson)(uid=lan))` | Condition on entry attributes |
| Returning attributes | `uid`, `cn` | Only the data genuinely needed to resolve the DN |
| Count/time limits | 2 results, 2 seconds | Constrain resources and detect multiple matching entries |
| **Bind identity** | Anonymous or `directory-reader` | Identity used to evaluate ACLs for results |

In an anonymous search, the LDAP server evaluates the request under **anonymous privileges**. The server may:

- Allow reading a small subset, such as part of the **Root DSE** or a public directory.
- Return **zero entries** because anonymous lacks permission to see/match attributes.
- Return errors such as **insufficientAccessRights** or require binding first, depending on server and configuration.

An empty result **is not proof that the username does not exist**. It could also mean the client used the wrong base/scope, ACLs hid the entry, the filter was wrong, or the schema did not match.

### Example in Spring LDAP

`LdapQueryBuilder` describes the scope and filter, **but the query itself does not determine the bind identity**. The identity depends on the `ContextSource` used by `LdapTemplate`.

```java
package example.directory;

import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public class UserDirectoryLookup {
    private final LdapTemplate ldap;

    public UserDirectoryLookup(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public List<String> lookupUids(String username) {
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("username must not be blank");
        }

        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("uid")
            .countLimit(2)
            .timeLimit(2000)
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(username);

        AttributesMapper<String> mapper =
            attributes -> attributes.get("uid").get().toString();

        return ldap.search(query, mapper);
    }
}
```

This code **illustrates search, not an authentication mechanism**. Returning `uid` is not enough to bind; a login flow still needs the DN, confirmation of a single unique entry, and password verification via LDAP bind. In Spring LDAP, you can use `ContextMapper` to obtain the DN from the entry context or call `LdapTemplate.authenticate(LdapQuery, password)` directly so the framework finds the DN and binds; in the current `authenticate(LdapQuery, String)` variant, the method returns `void` and reports failures via exceptions.

Using `.where(...).is(username)` escapes special characters in the **filter value**. Never concatenate `"(uid=" + username + ")"`. Attribute names and search bases, if chosen dynamically, must still be constrained by a server-side allowlist.

## 4. Spring LDAP May Silently Use Anonymous for Read Operations

`LdapContextSource` normally uses an **authenticated context** for both reads and writes once a principal/credential is configured. However, `AbstractContextSource` has an option:

```java
// Illustrative only for configuration review:
contextSource.setAnonymousReadOnly(true);
```

When enabled, **read-only contexts** provided by `ContextSource` are anonymous, while operations using read-write contexts may still use the configured principal. This is an intentional feature for public directories, but it easily causes confusion if the application shares the same `LdapTemplate` for looking up logging-in users.

**Misconfiguration scenario:**

1. The team configures `userDn=cn=directory-reader,ou=service-accounts,...` and the service password.
2. At the same time, they enable `anonymousReadOnly=true` thinking "read-only so no privileges needed."
3. `ldap.search(...)` acquires a read-only context and searches under anonymous privileges.
4. The LDAP server blocks anonymous searches under `ou=people`, even though `directory-reader` has permission.
5. Valid users cannot log in because DN lookup fails; or visible data differs between dev and production.

When troubleshooting, inspect **both** the configured username/password **and** `anonymousReadOnly`. This option is **not** a global "read-only mode" switch for the whole system and does not replace ACLs on the LDAP server.

### Configuration Using a Least-Privilege Reader Account

The example below illustrates **explicitly** using an authenticated read context. Assume the service loads secrets from the environment/secret manager and uses LDAPS with a valid certificate:

```java
package example.directory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;

@Configuration
public class DirectoryConnectionConfig {
    @Bean
    LdapContextSource contextSource() {
        LdapContextSource source = new LdapContextSource();
        source.setUrl("ldaps://ldap.example.org:636");
        source.setBase("dc=example,dc=org");
        source.setUserDn(System.getenv("LDAP_READER_DN"));
        source.setPassword(System.getenv("LDAP_READER_SECRET"));
        source.setAnonymousReadOnly(false);
        return source;
    }
}
```

Here:

- `LDAP_READER_DN` should be the full DN of the **read-only service account**; `LDAP_READER_SECRET` is supplied via a secret manager or controlled runtime environment, never committed to source control.
- `setAnonymousReadOnly(false)` explicitly states that searches must run under the reader identity; this is also the default of `AbstractContextSource`.
- TLS must be configured to **verify real certificates and hostnames**, with an appropriate truststore; never use trust-all or skip certificate validation.
- Custom-defined beans must stay consistent with existing Spring Boot auto-configuration so two `ContextSource` beans with conflicting policies are not accidentally created.
- Before going to production, verify `System.getenv(...)` has values; fail startup when secrets are missing instead of falling back to anonymous.

**Least-privilege scope for reader:** permitted to search the `ou=people` branch, match `uid`/`objectClass`, and read attributes required to obtain the DN, with no rights to modify users, reset passwords, read `userPassword`, or enumerate sensitive groups. ACL policies are configured **on the LDAP server** and cannot be enforced solely in Java.

## 5. Authentication Options: Choosing Where to Perform Search

| Option | DN Lookup Step | Authentication Step | When Appropriate | Risks to Manage |
| --- | --- | --- | --- | --- |
| **Direct DN pattern** | No search needed if DN can be derived reliably | Bind with user DN | All users share a stable DN structure | Mismatches if users are in child OUs or moved |
| **Anonymous search then bind** | Search with anonymous identity | Bind with discovered DN and password | Only when the directory intentionally publishes lookup data | Enumeration, data exposure, ACL changes |
| **Reader account search then bind** | Search with read-only account | Bind with user DN | Complex DN structure, private directory | Managing reader secret, least privilege, avoiding broad base |
| **Dedicated auth service/SSO** | Via appropriate identity service | Protocol managed by IdP | Systems already using an IdP, SSO | Trust/configuration policies beyond pure LDAP |

In enterprise systems without a public directory requirement, **reader account search then user bind** is generally easier to govern than anonymous search. Still, it is only safe when the reader has minimal privileges, connections are secured, and APIs do not expose unauthenticated search to clients.

### Configuring Spring Security LDAP for Search-Then-Bind

Spring Security provides `LdapBindAuthenticationManagerFactory` to configure user lookup and bind according to the application's authentication model:

```java
package example.directory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;

@Configuration
public class DirectoryAuthenticationConfig {
    @Bean
    AuthenticationManager ldapAuthenticationManager(
            BaseLdapPathContextSource contextSource) {
        LdapBindAuthenticationManagerFactory factory =
            new LdapBindAuthenticationManagerFactory(contextSource);
        factory.setUserSearchBase("ou=people");
        factory.setUserSearchFilter(
            "(&(objectClass=inetOrgPerson)(uid={0}))"
        );
        return factory.createAuthenticationManager();
    }
}
```

`{0}` is the username substituted by Spring Security into the user search filter. With a `ContextSource` base of `dc=example,dc=org`, `ou=people` is the relative branch. This search is still **anonymous or reader-bound depending on `ContextSource` policy**, so check the configuration from the previous section.

Do not set `userSearchBase=""` carelessly: an empty base can expand searches to the configured root. Do not use a `(uid=*)` filter for a login flow or allow a username containing LDAP expressions to be concatenated directly into a filter.

If a DN pattern is known:

```java
factory.setUserDnPatterns("uid={0},ou=people");
```

This is an **alternative** to a search filter in systems where all users sit directly under `ou=people` and the DN can be derived. For users under `ou=engineering,ou=people`, this pattern will not resolve the right DN. Do not arbitrarily configure both expecting uniform fallback behavior across all versions; choose based on the actual directory structure and test thoroughly.

### Rejecting Empty Passwords at the Login Boundary

Even when using an authentication manager, validate the request before calling LDAP:

```java
package example.directory;

import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;

public class DirectorySignInService {
    private final AuthenticationManager authManager;

    public DirectorySignInService(AuthenticationManager authManager) {
        this.authManager = authManager;
    }

    public Authentication signIn(String username, String password) {
        if (username == null || username.isBlank()
                || password == null || password.isEmpty()) {
            throw new BadCredentialsException("Invalid credentials");
        }
        return authManager.authenticate(
            new UsernamePasswordAuthenticationToken(username, password)
        );
    }
}
```

In a web application, also add rate limiting, anti-automation/brute-force controls, username length limits, endpoint protection, and error-message policies. Never log passwords in any form. Return the same failed-login response for **non-existent user**, **wrong password**, or **ineligible to log in**; classify the cause in internal logs per security policy.

### Using `LdapTemplate.authenticate` Without Spring Security

Spring LDAP also has a search-then-bind API:

```java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

void authenticateWithLdapTemplate(
        LdapTemplate ldap, String username, String password) {
    if (username == null || username.isBlank()
            || password == null || password.isEmpty()) {
        throw new IllegalArgumentException("Missing credentials");
    }

    LdapQuery query = LdapQueryBuilder.query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .countLimit(2)
        .timeLimit(2000)
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(username);

    // Current API returns void; authentication/search failures are reported via exceptions.
    ldap.authenticate(query, password);
}
```

This example only shows the **LDAP operation**. The application must map exceptions to its authentication policy, monitor infrastructure failures, and ensure the filter returns **exactly one entry**. Never catch all exceptions and treat them as "wrong password"; LDAP server timeout, unavailability, ACL denial, and duplicate DN are distinct errors to handle internally.

## 6. Specific Risks of Allowing Anonymous Search Before Login

### 6.1. Account Enumeration (Username Enumeration)

If anonymous has permission to search by `uid`/`mail`, a client can test many values sequentially to determine which accounts exist. Even when the API does not return entries, differences in error codes, response times, or "user not found" vs. "wrong password" messages can leak information.

**Mitigation:** restrict anonymous rights on the LDAP server, limit public search bases, avoid exposing unnecessary pre-login user lookup endpoints, rate-limit, and use uniform error messages. For systems that genuinely require a public directory, pre-determine which attributes are public and restrict search appropriately.

### 6.2. Exposure of Organizational and Personal Data

An overly broad anonymous ACL can expose `mail`, `telephoneNumber`, `memberOf`, `manager`, department, group membership, or the DN tree structure. These fields can be correlated to infer internal organization, even before a user logs in.

**Mitigation:** configure ACLs by **branch**, **attribute**, operation type (**search/compare/read**), and caller group. Return only attributes needed for DN resolution; setting `.attributes("uid")` on the client reduces returned data but **does not replace** directory ACLs.

### 6.3. LDAP Filter Injection

Filters built by string concatenation from `username` can alter the search query structure—for instance, when input contains `*`, `(`, `)`, `\`, or NUL. This is even more dangerous when anonymous already has broad search rights.

**Mitigation:** use `LdapQueryBuilder.where("uid").is(username)`, `EqualsFilter`, or Spring-handled bind parameters. In Spring LDAP, `LdapQueryBuilder.filter(String)` with a raw string **does not auto-escape** user data. Distinguish LDAP **filter value** escaping from **DN** escaping; they are two different grammars.

### 6.4. Broadening the Search Base and Heavy Queries

Searching under an empty DN (relative to the `ContextSource` root) with `SUBTREE` can scan the entire directory tree. Combined with wildcards and unindexed attributes, pre-login requests can cause heavy load, hit size/time limits, or degrade service availability.

**Mitigation:** pin the base to `ou=people`, choose `ONELEVEL` if the contract only checks direct children, use exact-match username filters, cap entry count/time, and configure server indexes. `countLimit` is not pagination and does not guarantee a complete result set. Never allow clients to pass arbitrary search DNs.

### 6.5. Authentication Bypass via Unauthenticated Bind

This is the most severe risk in custom-built flows: an empty password can trigger an **unauthenticated bind**, while application code checks only for a success response. Some servers reject it, but the application must block it proactively.

**Mitigation:** reject null/empty passwords before calling LDAP; issue sessions only after executing an authentication mechanism that proves the identity. Test whether your server accepts a non-empty DN + empty password in a test environment to catch flawed logic.

### 6.6. Missing TLS or Certificate Verification

Simple bind sends password credentials inside LDAP messages; without a secure channel, passwords risk interception on the network. Even anonymous searches without passwords can expose names, emails, or DNs if transmitted unencrypted.

**Mitigation:** use **LDAPS or StartTLS** with proper truststore configuration and hostname verification; never accept fake certificates or fall back to cleartext LDAP when TLS fails. Depending on server and Spring LDAP version, choose an appropriate TLS strategy and connection/pooling lifecycle.

### 6.7. Session Mix-Ups, Fallback, and Privilege Confusion

Connections bound as a service account, anonymous, or a user hold different permissions. Uncontrolled connection pooling, switching bind identities on the same connection, or falling back ("if reader bind fails, try anonymous") can cause unpredictable behavior.

**Mitigation:** clearly define the identity for each operation type; use Spring LDAP APIs that manage context lifecycles; separate search and user-authentication configurations if needed. When reader bind fails, **fail closed** and report an appropriate infrastructure error rather than falling back to anonymous. Never reuse a user-bound context from one request for another request.

## 7. Designing Appropriate ACLs and Access Policies

Each LDAP server has its own ACL syntax (OpenLDAP, Active Directory, and other implementations are not identical). Do not copy a sample ACL configuration as a universal rule. Define the **target permission matrix**, then implement it using your directory's ACL mechanism and test directly.

| Identity | `ou=people`: search by uid | Read `cn`/`mail` | Read `userPassword` | Modify entry | Notes |
| --- | --- | --- | --- | --- | --- |
| Anonymous | No, except approved public subtrees | Public attributes only, if any | No | No | Root DSE may expose controlled public metadata |
| `directory-reader` | Yes, within required base/scope | Mandatory attributes only | No | No | Used in the DN lookup step |
| Newly bound user | Per user's own ACL | Per ACL | Not based on reading password | Per ACL | Bind success does not mean admin rights |
| Directory admin account | Per admin role | Per role | Per server policy | Granted separately | Do not use as daily login reader |

**Note:** Some servers distinguish permission to use an attribute in a **filter** (search/compare) from permission to **view the attribute's value**; for search by `uid` to succeed, the reader needs the relevant permission. Verify actual server behavior rather than assuming omitting `uid` from `returningAttributes` is enough.

If an organization intentionally opens a public directory, allow anonymous read access only on a pre-evaluated OU or attribute set, and ensure APIs cannot accidentally leak data from private branches. A public LDAP directory is a **product and security decision**, not an automatic consequence of a user being on a login page.

## 8. Testing Anonymous Search with LDAP Tools in a Test Environment

Suppose a test LDAP server has endpoint `ldaps://ldap.example.org:636`. The following commands use `ldapsearch` (OpenLDAP client); **run them only against a test server or a server you are authorized to test**.

**Try an anonymous search** (passing no bind DN/password):

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -b "ou=people,dc=example,dc=org" \
  -s sub \
  "(uid=lan)" dn uid cn
```

**Compare with a reader-bound search** (`-W` prompts for the password safely without putting it on the command line):

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=directory-reader,ou=service-accounts,dc=example,dc=org" \
  -W \
  -b "ou=people,dc=example,dc=org" \
  -s sub \
  "(uid=lan)" dn uid cn
```

Record at least the **LDAP result code**, returned DNs, and execution time of both queries. If anonymous returns empty while reader returns a result, inspect ACLs before suspecting Spring entity mapping bugs. If both fail, check TLS/truststore, connectivity, search base/scope, filter, and schema. Never print passwords or store personal data from test entries in public logging systems.

## 9. Security and Behavioral Test Plan

Minimal fixture:

```ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org

dn: ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: engineering

dn: uid=nam,ou=engineering,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: nam
cn: Nam Nguyen
sn: Nguyen
```

Add the parent `dc=example,dc=org` entry and test accounts per your directory server's requirements; configure separate ACLs for anonymous/reader/user. Test passwords must be provisioned via a server-supported mechanism; avoid writing secrets into committed LDIF files.

| Test Case | Action | Expected Outcome |
| --- | --- | --- |
| Anonymous restricted | Anonymous search `(uid=lan)` under `ou=people` | Blocked or no entry visible per ACL; do not infer user does not exist |
| Reader finds DN | Service account searches with same filter/base | Exactly one expected entry and DN |
| Restricted search base | Reader searches `ou=people` | Does not see `ou=service-accounts` entries |
| Scope change | `ONELEVEL` then `SUBTREE` | `uid=nam` appears only in `SUBTREE` |
| Correct password | Look up `uid=lan`, then bind with DN + valid test password | Authentication succeeds |
| Wrong password | Find exact DN, bind with wrong password | No session issued |
| Empty password | Login with `password=""` or null | Rejected **before** calling LDAP |
| User does not exist | `uid=unknown` | External message matches other credential errors |
| Duplicate username | Two entries share `uid` inside search scope | Explicitly rejected/handled; never arbitrarily pick first entry |
| LDAP injection | `uid` contains `*`, parentheses, backslash | Filter treats input as literal value, does not expand result set |
| Wrong reader secret | Reader search rejected | Infrastructure error; **no anonymous fallback** |
| Invalid TLS certificate | Connect to untrusted endpoint | Refuses connection / does not send credentials |
| Slow directory | Time/count limits reached | Timeout/size-limit handled; partial result not treated as complete |
| Different roles/ACLs | Compare anonymous, reader, user bind | Only authorized attributes and entries are visible |

**Integration tests** against a real LDAP server or suitable test container are necessary because a mocked `LdapTemplate` does not accurately simulate ACLs, matching rules, Root DSE, referrals, or anonymous vs. unauthenticated bind distinctions. You can intentionally allow unauthenticated bind in a test environment **strictly to verify** that the application still rejects empty passwords.

## 10. Troubleshooting: Diagnosing by Error Layer

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Works in dev, user not found in production | Dev allows anonymous search, prod blocks it; `anonymousReadOnly` differs | Check bind identity, ACLs, and properties |
| Cannot read attribute even though entry exists | ACL permits search/match only, not read, or mapper expects missing attribute | Check attribute ACLs and returning attributes |
| Anonymous login appears to succeed with empty password | Unauthenticated bind misinterpreted | Block empty passwords, verify identity-check logic |
| Results change when switching `ONELEVEL` to `SUBTREE` | Users exist in child OUs | Define proper scope, check uniqueness |
| "User not found" error while reader search finds user | Search ran under different connection identity or base | Compare ContextSource, base, filter, scope |
| Slow login on short usernames | Wildcard/broad search, missing index, DoS | Exact-match filter, rate limit, index, time limit |
| TLS handshake error | Mismatched truststore, hostname, or certificate | Fix TLS configuration; do not downgrade security |
| LDAP server unavailable | Network/timeout/pool error | Return appropriate service error, bounded retry, never fall back to anonymous |

For login APIs, users should only see messages that do not reveal whether an account exists. Internally, you can log **error code, timestamp, operation type, base/scope, and correlation ID** for diagnostics; avoid logging passwords, unnecessary full DNs, or personal data from search results.

## 11. Practice Exercise

A school's Spring LDAP application stores students under `ou=students,dc=example,dc=org` and teachers under `ou=teachers,dc=example,dc=org`. The server denies anonymous reads on both branches, but provides `cn=login-reader,ou=service-accounts,dc=example,dc=org` permitted to search by `uid` and retrieve DNs. A login page uses the filter `(uid={username})`.

**Tasks:**

1. Diagram both flows: *anonymous search then bind* and *reader search then bind*. Explain why the first fails under the ACL policy.
2. With `ContextSource` base `dc=example,dc=org`, propose search bases and scopes for students and teachers. Why must there be a branch-selection rule if the same `uid` can appear in both?
3. Point out the risk of configuring `anonymousReadOnly=true` even when `login-reader`'s DN/password are declared.
4. Write an `LdapQueryBuilder` that finds exact `uid` under `ou=students`, returns at most 2 entries, takes no longer than 2 seconds, and restricts returned attributes to `uid`.
5. Propose tests for empty password, username containing `*`, expired reader credentials, invalid TLS certificate, and two entries matching the filter.

**Query solution hint:**

```java
LdapQuery q = LdapQueryBuilder.query()
    .base("ou=students")
    .searchScope(SearchScope.SUBTREE)
    .attributes("uid")
    .countLimit(2)
    .timeLimit(2000)
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(username);
```

Here, `countLimit(2)` helps detect a two-result case if the server returns full results, though it does not eliminate limit errors; the authentication flow must require **exactly one** entry, handle exceptions, and always reject ambiguous cases. Branch selection based on user role must be controlled; never accept arbitrary base DNs directly from the client. After finding the DN, **bind with a non-empty user password**, never treating a search result as successful authentication.

## References

- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): anonymous bind, unauthenticated bind, name/password bind, and connection protection requirements.
- [Spring LDAP — Configuration](https://docs.spring.io/spring-ldap/reference/configuration.html): `ContextSource`, anonymous read-only, TLS, and bind mechanisms.
- [Spring LDAP — `AbstractContextSource` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/AbstractContextSource.html): default authenticated contexts and `anonymousReadOnly`.
- [Spring LDAP — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html): `base`, `searchScope`, `attributes`, `countLimit`, `timeLimit`, filter escaping.
- [Spring LDAP — `LdapTemplate` API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): `search` and `authenticate` overloads.
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): `LdapBindAuthenticationManagerFactory`, DN patterns, and user search.
- [Spring Security — `LdapBindAuthenticationManagerFactory` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/ldap/LdapBindAuthenticationManagerFactory.html): configuring search base/filter and authentication manager.
