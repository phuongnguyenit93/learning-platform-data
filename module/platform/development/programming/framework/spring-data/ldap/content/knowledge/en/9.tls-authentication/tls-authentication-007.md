# Finding the User DN and Binding to Verify Login Credentials

When a **Spring Data LDAP** application receives a username and password, the name typed by the user into a form is usually **not the Distinguished Name (DN)** used to authenticate against the LDAP server. For example, the user enters `u1001`, whereas the actual entry resides at `uid=u1001,ou=people,dc=example,dc=org`. The application needs to **find the right DN** using a controlled LDAP filter, and then **perform a bind using that DN and the password supplied by the user**. This approach is commonly known as **search-then-bind** or *bind authentication with user search*.

This lesson in the **TLS and Authentication** chapter explains that flow in the **SPRING_DATA_LDAP** ecosystem: the DN/RDN model, `objectClass` and schema; `LdapTemplate.authenticate(...)`; cases where you need to manually search for the DN and call `ContextSource.getContext(...)`; **Spring Security LDAP** integration; preventing LDAP injection and anonymous/unauthenticated binds; LDAPS/StartTLS configuration, authorization, connection management, error handling, and directory testing.

> **Most important principle:** the **search** step uses a service identity authorized to find DNs, while the password verification step must **bind using the identity of the found user**. Finding an entry **does not mean** the password is correct; a successful service-account bind **does not mean** the user logged in successfully.

## 1. Scenario: A Username Is Not Necessarily a DN

A directory tree might be structured like this:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=u1001     → An Nguyen
│   ├── uid=u1002     → Binh Tran
│   └── uid=u1003     → Chi Le
├── ou=groups
│   ├── cn=developers
│   └── cn=reviewers
└── ou=service-accounts
    └── cn=svc-login-search
```

An LDAP entry:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

The user submits a login request containing `username=u1001` and a secret password. The application can locate the entry using a condition equivalent to:

```ldap
(&(objectClass=inetOrgPerson)(uid=u1001))
```

If the search returns **exactly one** entry and its DN is `uid=u1001,ou=people,dc=example,dc=org`, the application uses **that located DN** together with the password to bind. The LDAP server is the party that verifies the password and account policies.

### Distinguishing the Identifiers

| Element | Example | Role |
|---|---|---|
| User-entered login name | `u1001` | Search value validated by application rules |
| LDAP attribute | `uid: u1001` | Attribute used in the filter; does not determine OU on its own |
| RDN | `uid=u1001` | Relative name component beneath the parent |
| Full DN | `uid=u1001,ou=people,dc=example,dc=org` | Identity commonly used for SIMPLE bind |
| Context base | `dc=example,dc=org` | Relative root for many Spring LDAP APIs |
| Search base | `ou=people` | Scope for searching users beneath the context base |
| Service account | `cn=svc-login-search,ou=service-accounts,...` | Identity used to **find DNs**, not representing the logging-in user |

A DN can change when a user's RDN is renamed or the entry moves across OUs. Therefore, never hardcode `"uid=" + username + ",ou=people,..."` as an immutable assumption if the real directory allows moves/renames.

## 2. Two Independent Steps: Search for the DN, Then Bind

Happy path:

```text
HTTP login request                         LDAP directory
(username, password)                              |
       |                                           |
       |-- [1] Search with svc-login-search ------>|
       |    base=ou=people                         |
       |    filter=(&(objectClass=...)(uid=...))    |
       |<-- [2] Exactly one entry + DN ------------|
       |                                           |
       |-- [3] Open new context, SIMPLE bind ----->|
       |    principal = user's DN                   |
       |    credential = entered password          |
       |<-- [4] Bind succeeded --------------------|
       |                                           |
       |-- [5] Create application authentication   |
       |        if other policies also pass        |
       |        (account, MFA, authorization...)   |
```

A valid timeline must satisfy:

1. **Input is validated:** username conforms to an expected format, password is **non-empty**, and no raw LDAP filters/base DNs are accepted from the client.
2. **Search with a safe filter:** the service account searches within an approved OU/naming context.
3. **No more than one result:** never try multiple candidate DNs arbitrarily and accept whichever matches first.
4. **LDAP channel is protected:** use LDAPS or StartTLS with certificate verification **before** sending passwords.
5. **Bind as the user DN itself:** the LDAP server enforces authentication mechanisms and account policies.
6. **Only after bind succeeds** establish logged-in state in the application.
7. **Application permissions are determined separately:** account active status, groups, roles, MFA, and session policies may also need checking.

If the search step finds no entry, returns multiple DNs, hits an ACL denial, or hits a TLS error, never fall back to binding with the service account or skipping password verification.

## 3. Bind Differs from Search, Password Compare, and Authorization

In LDAP, **SIMPLE bind** sends a principal and credential to the server to request creating a context/connection authenticated with that identity. This differs from:

| Operation | Question Answered | Does It Prove the User's Password Is Correct? |
|---|---|---|
| LDAP search | Which entries match the filter within scope? | **No** |
| LDAP lookup | Does the specified DN return an entry? | **No** |
| LDAP compare | Does an attribute value match a server-side comparison? | **No**, unless a specific auth design defines an explicit contract |
| SIMPLE bind with user DN | Does the server accept this principal + password? | **Yes**, per the server's authentication policy |
| Group search after bind | Which groups does the user belong to within scope? | No; this is **authorization** |
| Issuing session/JWT | Application maintains logged-in state | Should occur **only after** valid authentication |

**Do not read the `userPassword` attribute and compare strings or hashes yourself**: many directories forbid reading that attribute, use different storage/policy mechanisms, or enforce password checks in server-specific ways. Spring Security LDAP also favors **bind authentication** because it avoids reading passwords from LDAP entries.

A successful bind only confirms the directory accepted the credentials for that principal. It **does not grant application admin roles**, verify MFA, or authorize the user to perform arbitrary LDAP write operations.

## 4. Search Base, Scope, and Attribute Names Must Be Clearly Defined

Suppose `LdapContextSource` has:

```text
LDAP URL:       ldaps://ldap.example.org:636
Context base:   dc=example,dc=org
User search:    ou=people
Search scope:   SUBTREE
Username attr:  uid
Object class:   inetOrgPerson
```

Then the search base in `LdapQueryBuilder` is `ou=people` **relative to the context base**. The full DN returned by the server is `uid=u1001,ou=people,dc=example,dc=org`. Do not prepend/append `dc=example,dc=org` twice.

**ONELEVEL or SUBTREE?**

- `ONELEVEL`: searches only users directly under `ou=people`.
- `SUBTREE`: searches child OUs as well, fitting when employees are organized into sub-branches.
- Choose scope according to the **approved directory structure**; never widen it to the entire domain merely because a user wasn't found.

With SUBTREE, two entries in different child OUs might share the same `uid`. **Login uniqueness is a security requirement** and must be verified across the authentication scope rather than assumed from an attribute that looks like an ID.

### Active Directory Is Not Identical to Every Other LDAP Server

In Active Directory, users often have a `CN=...` RDN; logins may rely on `sAMAccountName` or `userPrincipalName`, and formats can depend on domain/forest structure. Do not use `(uid={username})` if the AD schema does not populate/organize logins by `uid`.

When searching across domains, determine the **domain controller, naming context, per-domain uniqueness, and referral behavior**. A short login may collide across domains. Do not treat a Global Catalog search as complete authentication without verifying privileges, attributes, and domain binding in that system.

## 5. Configuring Spring Boot with a Least-Privilege Search Account

Example `application.yml` for an application using Spring LDAP:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-login-search,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_SEARCH_BIND_PASSWORD}
```

The `spring.ldap.*` properties are standard Spring Boot configuration; verify exact auto-configuration behavior against your version. If declaring `LdapContextSource` manually, ensure `LdapTemplate` actually uses that context source.

**The `svc-login-search` account is solely for finding DNs**, so grant it only:

- Search/read access to the minimal attributes needed to identify the user, such as `uid` and DN under `ou=people`.
- Permissions matching the `objectClass=inetOrgPerson` filter on the approved branch.
- No modify/delete permissions, and no read access to `userPassword` or other secrets.
- Never use a directory administrator account just to search logging-in users.

Protect secrets with an appropriate secret management environment; never commit real passwords or expose them in logs, arbitrary stack traces, or diagnostic endpoints.

### TLS Requirements

- With `ldaps://`, TLS begins immediately upon connection. The client must verify the **CA chain, hostname/SAN, and certificate validity**.
- With `ldap://` + **StartTLS**, configure an appropriate `DirContextAuthenticationStrategy` to upgrade and verify TLS **before performing SIMPLE bind**.
- Never merely change `ldaps://` to `ldap://` and assume StartTLS is active.
- If the TLS handshake is rejected, **fail closed**; never retry SIMPLE bind over an unencrypted connection.

**HTTPS on the API does not replace TLS between the application and the LDAP server.** You can have a secure HTTPS channel from the browser to the app server while the backend LDAP link remains exposed if unprotected.

## 6. The Cleanest Approach: `LdapTemplate.authenticate(LdapQuery, String)`

Spring LDAP provides an API implementing the exact **find DN → bind with user password** pattern:

```java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class LdapLoginVerifier {

    private final LdapTemplate ldapTemplate;

    public LdapLoginVerifier(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // Success: method returns normally.
    // Failure: throws exception for the auth layer to handle.
    public void verifyCredentials(
            String username, String password) {

        if (username == null || username.isBlank()
                || username.length() > 128
                || password == null || password.isEmpty()) {
            throw new IllegalArgumentException(
                    "Missing or invalid credentials");
        }

        LdapQuery userQuery = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .timeLimit(3000)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(username);

        ldapTemplate.authenticate(userQuery, password);
    }
}
```

**Very easy mistake regarding method signature:**

- In current Spring LDAP versions, `ldapTemplate.authenticate(LdapQuery, String)` has return type **`void`** and **throws an exception on failure**—it does not return a `boolean`.
- **Legacy** overloads such as `authenticate(String base, String filter, String password)` or `authenticate(Name base, String filter, String password)` return `boolean`; in current APIs they are marked **deprecated** in favor of the `LdapQuery` overload.
- Do not write `boolean success = ldapTemplate.authenticate(userQuery, password);` when using the `LdapQuery` overload: that is a type mismatch.
- Let the authentication layer distinguish **user not found**, **multiple DNs found**, **bind rejected**, and **infrastructure error**, rather than catching all exceptions and returning `true` or falling back.

Per the `LdapTemplate` contract, the method searches for the entry and then uses the located DN and password to perform a bind via `ContextSource`. **The search filter must resolve to a single unique user**; while the library checks for non-unique results, the application must still design scope and uniqueness cleanly upfront.

### Why Use `LdapQueryBuilder`?

`query().where("uid").is(username)` treats `username` as an **equality predicate value**, not a raw LDAP filter string supplied by the client. When `username` contains `*` or parentheses, the filter builder escapes those characters properly so they are not interpreted as extra operators.

Combine **username validation** with the builder; do not rely solely on escaping to prevent searches outside permitted OUs.

## 7. Explicit Approach: Search for the DN, Then `ContextSource.getContext`

Sometimes an application needs to **separate the steps** to enforce uniqueness checks, auditing, custom DN mapping, or pre-bind policy handling. In that case you can:

1. Use `LdapTemplate.search(...)` to locate the DN with the service account.
2. Verify the list contains **exactly one** DN.
3. Call `ContextSource.getContext(fullUserDn, password)` to open a **new context under the user's identity**.
4. **Close the context** immediately after verification; never retain user-bound connections in the service-account pool.

Illustrative Java example:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;
import org.springframework.ldap.support.LdapUtils;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class ExplicitSearchThenBind {

    private final LdapTemplate searchTemplate;
    private final ContextSource contextSource;

    public ExplicitSearchThenBind(
            LdapTemplate searchTemplate,
            ContextSource contextSource) {
        this.searchTemplate = searchTemplate;
        this.contextSource = contextSource;
    }

    public void verify(String login, String password)
            throws NamingException {

        if (login == null || login.isBlank()
                || login.length() > 128
                || password == null || password.isEmpty()) {
            throw new IllegalArgumentException(
                    "Missing or invalid credentials");
        }

        LdapQuery query = query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .timeLimit(3000)
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(login);

        ContextMapper<String> fullDnMapper = context -> {
            DirContextOperations entry =
                    (DirContextOperations) context;
            return entry.getNameInNamespace();
        };

        List<String> matchedDns =
                searchTemplate.search(query, fullDnMapper);

        if (matchedDns.size() != 1) {
            // Security layer must distinguish 0 vs >1 results internally
            // without exposing user existence externally.
            throw new IllegalStateException(
                    "User DN lookup is not uniquely resolved");
        }

        DirContext userContext = null;
        try {
            userContext = contextSource.getContext(
                    matchedDns.get(0), password);
            // Normal return = server accepted user bind.
        } finally {
            LdapUtils.closeContext(userContext);
        }
    }
}
```

**Points that must be understood accurately:**

- `DirContextOperations.getDn()` in Spring LDAP usually returns a DN **relative** to the base path. `getNameInNamespace()` provides the full namespace name usable as the **full user DN** for binding, per the current version's context/adapter contract.
- `ContextSource.getContext(principal, credentials)` opens a context using the supplied user credentials; it **must not be confused** with the service account's `getReadOnlyContext()`.
- Per the Spring LDAP API, `getContext(principal, credentials)` **bypasses native Java LDAP pooling** even if native pooling is configured on the context source, so password changes take effect promptly.
- If bind fails, `getContext(...)` may throw a `NamingException`; security logic must categorize and handle the error appropriately.
- `LdapUtils.closeContext(...)` closes the JNDI context in `finally`, even if post-bind work fails. Never return a user context to the service-account connection pool.
- This example **does not manage HTTP security sessions**, MFA, or application authorization. Those belong to the outer security layer.

**Avoid copying manual two-step code needlessly.** `LdapTemplate.authenticate(...)` or Spring Security's LDAP bind authenticator already handles many edge cases; write the two steps manually only with a clear requirement and tests for error handling, uniqueness, lifecycle, and policy.

## 8. Why Is "Finding Exactly One DN" a Security Requirement?

Suppose the directory contains:

```text
uid=alex,ou=employees,ou=people,dc=example,dc=org
uid=alex,ou=contractors,ou=people,dc=example,dc=org
```

A SUBTREE search for `(uid=alex)` returns **two DNs**. If the program grabs the first element and binds:

- LDAP does not guarantee search result ordering without explicit sorting.
- It may authenticate the wrong principal.
- Tenant/OU isolation checks can be bypassed.
- It can introduce vulnerabilities if `username` is assumed globally unique in the system.

**Do not solve this by setting `countLimit(1)` and assuming a single user exists.** A limit of 1 hides duplicate entries. To prove uniqueness, inspect the full result count within scope **and handle size/time limits, referrals, or partial results**; a truncated result is not proof of uniqueness.

Strategies:

| Situation | Handling |
|---|---|
| `uid` unique within an enforced OU | Search that exact OU and monitor for violations |
| `uid` collides across two tenants | Determine tenant from trusted context/policy and search within the matching base |
| Email-style login | Use only when the system enforces uniqueness and proper matching rules |
| AD login via `sAMAccountName` | Scope to domain and validate the corresponding field |
| No DN found | Authentication fails; never guess a synthetic DN "just in case" |
| Multiple DNs match | Reject and alert on data/config drift; never pick arbitrarily |
| Search hits timeout/ACL/referral | Return an appropriate system error; **never treat an empty list as a complete result** |

A DN is not a username. If a user moves to another OU, the DN changes while the username may stay the same; **search-then-bind** avoids brittle hardcoded DN formulas as long as the scope is properly designed.

## 9. LDAP Injection in the DN Search Step

An input crafted to break filter syntax:

```text
u1001*)(|(uid=*))
```

If concatenated manually into a filter:

```java
// Unsafe: username can break LDAP filter syntax.
String filter = "(&(objectClass=inetOrgPerson)(uid="
        + username + "))";
```

This can cause the server to evaluate injected filter clauses or reject malformed syntax.

Use a filter builder:

```java
import org.springframework.ldap.filter.EqualsFilter;

String safe =
        new EqualsFilter("uid", username).encode();
```

This treats `username` strictly as a **data value**, escaping special LDAP filter characters. With `LdapQueryBuilder`, `where("uid").is(username)` serves the same purpose.

| Input | Rule |
|---|---|
| Username contains `*` | Asterisk must remain a literal character in equality, not a wildcard |
| Username contains `(`/`)` | Escaped so no new filter group is created |
| Username contains `\` | Backslash escaped per filter syntax |
| Username contains Unicode characters | Test server charset/matching rule behavior |
| Overlong username | Reject per business validation bounds |
| Client sends `attributeName` or `baseDn` | Never accept as directives to broaden the search |

**DN escaping differs from LDAP filter escaping:** when constructing a DN from validated RDN values, use `LdapNameBuilder`; when filtering an attribute, use `EqualsFilter` or `LdapQueryBuilder`. Never concatenate raw client-supplied strings into a DN and bind with it.

**Never let the client alter the search base or target attribute**. A payload containing `ou=service-accounts` in DN form must never cause the API to look up service accounts.

## 10. Empty Passwords: Risk of Anonymous/Unauthenticated Bind

This is one of the most critical traps in LDAP bind authentication.

Some LDAP servers permit **unauthenticated bind** with a **non-empty DN and an empty password**. The connection may be accepted, yet **it does not authenticate the user's identity as the application expects**. If the app mistakes "bind did not error" for "valid login", a request with only a username can be wrongly accepted.

Therefore:

- **Reject `null` or empty-string passwords** before any LDAP bind.
- Do not trim passwords; spaces may be part of a legitimate password. If policy forbids whitespace-only passwords, enforce it in a dedicated validation layer without silently altering user input.
- Never substitute a service account secret when the user password is empty.
- Never attempt an anonymous bind to "check if the user exists" and treat it as authentication.
- Test directly against an LDAP server with unauthenticated bind enabled to prove the app still rejects empty passwords.
- Use Spring Security LDAP bind authentication when suitable; Spring Security's provider enforces empty-password rejection by contract.

**Finding a user with an empty password must fail**, even if the directory allows public searches.

## 11. Classifying Errors Without Leaking Account State

Different failures call for different operational handling:

| Stage | Example Error | Meaning | Handling |
|---|---|---|---|
| Validation | Missing username/password | Invalid request | Reject before contacting LDAP |
| Search | No entry found | Login not found in scope | Do not bind; return generic failure message |
| Search | More than one DN | Invalid scope/uniqueness | Reject and log security alert |
| Search | Permission denied | Lookup account lacks ACL | System/permission error, not wrong password |
| Search | Referral/timeout/size-limit | Cannot guarantee complete search | Fail closed; do not pick an arbitrary result |
| Bind | Invalid credentials | Server rejected password | Reject login; do not retry repeatedly automatically |
| Bind | User locked/expired/must change password | Directory-specific policy | Surface externally per anti-enumeration policy |
| TLS | Bad certificate or handshake error | Channel insecure/unreachable | Never fall back to cleartext |
| Post-bind | Insufficient role/MFA policy | Bind succeeded, yet lacks app authorization | Deny or prompt for additional step |

**End-user messages** should generally remain neutral, such as "Invalid username or password." Do not publicly distinguish "account does not exist" from "wrong password" in ways that enable account enumeration.

**For operators**, still distinguish transport/TLS, lookup, ACL, bind, and directory availability error codes for diagnostics. Scrub personal data, credentials, and sensitive filter contents from logs.

### Be Careful When Catching Exceptions

`LdapTemplate.authenticate(LdapQuery, String)` throws exceptions on failure by contract. If a public API needs a boolean result, an adapter layer may map **only verified credential-failure exceptions** to `false`. **Never catch broad `Exception` and return `false`**, because that masks broken LDAP servers or invalid TLS as "wrong password," impairing operations and defenses.

Likewise, **never catch exceptions and return `true` merely because the search found an entry**. The bind itself must be accepted by the server, not just the DN lookup.

## 12. Spring Security LDAP: The Right Choice for HTTP Login

When authenticating users for a web application, **Spring Security LDAP** is usually the right layer to drive the login flow, rather than writing a controller calling `LdapTemplate.authenticate` directly and manually minting tokens/sessions.

Spring Security provides **Bind Authentication**. Example Java configuration using Spring Security's API:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;

@Configuration
public class LdapSecurityConfiguration {

    @Bean
    AuthenticationManager authenticationManager(
            BaseLdapPathContextSource contextSource) {

        LdapBindAuthenticationManagerFactory factory =
                new LdapBindAuthenticationManagerFactory(contextSource);

        factory.setUserSearchBase("ou=people");
        factory.setUserSearchFilter(
                "(&(objectClass=inetOrgPerson)(uid={0}))");

        return factory.createAuthenticationManager();
    }
}
```

`{0}` is a placeholder filled with the escaped username by Spring Security's filter mechanism; **never** replace `{0}` by concatenating strings from an HTTP request. Verify configuration against your **actual Spring Security version**. Alongside the `AuthenticationManager` bean, configure an appropriate `SecurityFilterChain` and login/session policy.

### Search Filter or DN Pattern?

| Principal Resolution | When Appropriate | Notes |
|---|---|---|
| **User search** via `userSearchBase`/`userSearchFilter` | Users span multiple OUs; DNs are unpredictable | Requires lookup account, scope, and uniqueness |
| **User DN pattern** | DNs follow a fixed, server-enforced structure | Simpler, but breaks on move/rename |
| AD-specific username/UPN | AD has its own login contract | Must check domain, login attribute, and policy |
| Custom authenticator | Approved special requirements | Maintenance cost; thoroughly test TLS/ACL/lifecycle |

**Spring Security and Spring Data LDAP are not the same layer:** Spring Security handles **authentication + authorization integration**, while Spring Data LDAP provides repositories/ODM for accessing and mapping entries. They can share LDAP infrastructure without mixing responsibilities.

## 13. A Successful Bind Does Not Grant Application Permissions

After verifying the password via user bind, the application may need to decide whether the user can view documents, edit attributes, or access admin endpoints. That is **authorization**, not an automatic effect of SIMPLE bind.

For example, user `u1001` binds successfully yet belongs only to `developers`; group administration operations are allowed only for approved roles/groups. Authorization sources may include:

- LDAP group membership (`member`/`uniqueMember` or server-specific attributes).
- Backlink `memberOf` on supporting servers, mindful of direct/nested/primary group limits.
- Role mapping from LDAP groups to application permissions.
- Internal policies, disabled account flags, MFA, tenant isolation, and object-level permissions.

Never let permission mapping:

- Rely on a hardcoded group DN in the wrong naming context.
- Search groups outside approved scopes.
- Default to admin rights when a group search times out or is hidden by ACLs.
- Treat a size-limited group result as complete.
- Trust overly stale membership caches when granting sensitive privileges.

**LDAP bind and LDAP membership search are separate operations**, potentially using different accounts/contexts with separate latencies. When permissions require fresh state, choose an appropriate evaluation/caching strategy.

## 14. End-to-End Security from Browser to Directory

The login flow crosses multiple trust boundaries:

```text
Browser / client
    │ HTTPS + CSRF/session/rate limiting
    ▼
Spring Security / login endpoint
    │ Validation + correlation ID + secret hygiene
    ▼
LDAP search with service account
    │ LDAPS / StartTLS with verified certificate
    ▼
Uniquely resolved user DN
    │ Bind with user DN + password over TLS
    ▼
LDAP server account policy
    │
    ▼
Authorization + MFA/session per app policy
```

Minimum requirements:

1. **HTTPS for APIs** and **TLS for LDAP**; verify CA and hostname on both legs.
2. **Narrow-privilege lookup service account**, never an admin.
3. **Never log passwords** in HTTP requests, LDAP debug logs, traces, audits, or error handlers.
4. **Never store LDAP user passwords** in an application database or job queue just to rebind later.
5. **Never arbitrarily use native JNDI pooling for per-user authentication connections**; `ContextSource.getContext(principal, credentials)` is designed not to reuse native pools for per-credential binds.
6. **Rate limit and protect against brute force** at login; separate wrong passwords from infrastructure errors to avoid infinite retries.
7. **Defend against username enumeration** with consistent public error messages and avoid glaring timing discrepancies where feasible.
8. **Never use trust-all TLS**, permissive hostname verifiers, or cleartext fallbacks.
9. **Close contexts after binding**; never leak a user-bound context to another user's request.
10. **Manage sessions/JWTs/MFA per policy**; do not treat `ldapTemplate.authenticate` success as a complete session mechanism.

In StartTLS flows, ensure both the search step and bind step use **upgraded, certificate-verified connections**; do not protect only the service search and then send the user's password over another unencrypted connection.

## 15. Why Not Use `LdapRepository.findByUid` to Check Passwords?

Suppose you have an ODM entity:

```java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
        base = "ou=people",
        objectClasses = {
                "top", "person", "organizationalPerson", "inetOrgPerson"
        })
public class DirectoryPerson {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }
}
```

Repository:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);
}
```

`repository.findByUid("u1001")` only performs **search/ODM mapping**. It **does not** verify the found user's password. Similarly:

- `repository.findById(Name dn)` looks up an entry by DN.
- `ldapTemplate.findByDn(...)` reads an entry and maps it to an entity.
- `ldapTemplate.lookup(...)` reads attributes at a DN.
- `ldapTemplate.authenticate(...)` is the API for credential-based search-then-bind.

**Never read passwords from an entity or map `userPassword` into a DTO** to compare against user input yourself. The directory server should verify passwords and enforce account policies.

## 16. Performance and Operational Safety of Search-Then-Bind

A search-then-bind login typically has at least two phases:

1. **Search to locate the DN**, using the service account.
2. **Bind as the user**, typically requiring a dedicated authenticated context/connection.

Thus, one login request does not necessarily produce just **one LDAP operation**. Additional searches may occur to read attributes or groups/roles, check status, follow referrals, or retry.

Monitor:

| Metric | What to Observe |
|---|---|
| Search DN p50/p95/p99 | Is the query indexed on `uid`/`sAMAccountName`? |
| Bind p50/p95/p99 | TLS setup, bind latency, server account policy |
| LDAP operations per login | Search + bind + group lookup + retries |
| LDAP pool borrow wait | Is the lookup service connection pool saturated? |
| Invalid credentials rate | Brute-force signal, without logging passwords |
| Duplicate/no-match rate | Health of username uniqueness/scope |
| TLS/ACL errors | Infrastructure and permission errors, not wrong passwords |
| Login throttling/lockout | Impact of server account lockout policies |
| Failover | Rebinding against properly protected endpoints without skipping TLS |

### Should You Cache DNs?

You can cache `(source, tenant, username) → DN` mappings to reduce searches, provided you manage:

- Users can be **renamed/moved**, making cached DNs stale.
- A UID may collide in another scope; cache keys must include **scope/tenant**.
- Stale cache entries must never switch authentication to a different principal or bypass uniqueness.
- Set TTLs, invalidate on provisioning/rename, and perform controlled fallback lookups when a DN is no longer valid.
- **Never cache passwords** or share user-bound contexts across requests.

Never cache "password valid" outcomes to skip binding on subsequent logins. Systems avoiding repeated binds manage **post-authentication sessions/tokens** with explicit expiration/revocation policies—not an LDAP password cache.

## 17. Independent Verification with LDAP Tools

Before concluding Java code is wrong, test **in an authorized test environment** using standalone LDAP tools.

**Step 1 – Search the DN with the lookup account:**

```bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D 'cn=svc-login-search,ou=service-accounts,dc=example,dc=org' -W \
  -b 'ou=people,dc=example,dc=org' -s sub \
  '(&(objectClass=inetOrgPerson)(uid=u1001))' dn uid cn
```

Expectation: **exactly one** entry within the approved scope. If more than one returns, fix uniqueness/scope instead of picking the first line.

**Step 2 – Bind with the located user DN:**

```bash
ldapwhoami -x \
  -H ldaps://ldap.example.org:636 \
  -D 'uid=u1001,ou=people,dc=example,dc=org' -W
```

`-W` prompts interactively for the password, which is safer than passing passwords as command-line arguments. `ldapwhoami` output can confirm the authorization identity accepted by the server.

If the server uses StartTLS instead of LDAPS, the OpenLDAP CLI can use `-H ldap://...:389 -ZZ` to **enforce** successful TLS negotiation. Ensure the LDAP client's CA/truststore is properly configured; never disable certificate verification just to make a command succeed.

**Understand:** a successful `ldapsearch` does not guarantee `ldapwhoami` with the user DN will succeed. Conversely, a successful user bind does not mean the service account is allowed to read `memberOf` or arbitrary HR attributes.

## 18. Unit and Integration Testing Against a Directory

Unit tests validate input rules and filter construction, but **mocking `LdapTemplate` does not prove the LDAP server actually verifies passwords properly**. You need integration tests against a test directory supporting LDAPS/StartTLS, schema, and production-like policies.

| Test Case | Input / Setup | Expected Outcome |
|---|---|---|
| Valid username + password | `u1001`, accurate test password | Locates right DN, user bind succeeds |
| Wrong password | `u1001`, different password | Does not authenticate |
| Empty password | `u1001`, `""` | **Rejected before LDAP bind** |
| Empty username | `""`, any password | Rejected before search |
| Non-existent username | `unknown` | Does not bind; neutral public error |
| Two DNs with same `uid` | Entries in two child OUs | Rejected for ambiguity; does not pick first entry |
| Username injection | `u1001*)(|(uid=*))` | Does not broaden filter; no unintended login |
| User changed OU | DN renamed/moved within scope | Search finds current DN, binds right principal |
| User moved out of scope | DN no longer under allowed OU | Search does not widen beyond scope |
| Service account lacks ACL | Not allowed to search `uid` | Clear lookup/authz error in logs; not treated as wrong password |
| Locked/expired account | Directory policy rejects bind | Authentication fails per policy |
| Invalid server certificate | Invalid TLS hostname/CA | Fails closed; never sends password in cleartext |
| StartTLS unsupported | Endpoint rejects upgrade | No fallback to plain SIMPLE bind |
| Insufficient group/role | User binds cleanly but lacks role | Login/app access handled per policy |
| Directory timeout | Service/search/bind interrupted | Infrastructure error; no session created |
| Concurrent login | Multiple users logging in concurrently | No mixing of DNs, passwords, or JNDI contexts |
| Password changed | Password updated in directory | Subsequent bind rejects the revoked password |
| Referral/cross-domain | Entry in another naming context | Handled strictly per verified server/tenant policy |

### Unit Test for Escaping

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.filter.EqualsFilter;

class LoginFilterTest {

    @Test
    void usernameSpecialCharsAreEscaped() {
        String input = "u1001*)(|(uid=*))";

        String filter =
                new EqualsFilter("uid", input).encode();

        assertTrue(filter.contains("\\2a"));
        assertTrue(filter.contains("\\29"));
        assertTrue(filter.contains("\\28"));
        assertFalse(filter.contains(")(|(uid=*))"));
    }
}
```

This unit test verifies **filter value escaping**. It does not replace **bind** testing. In integration tests, seed at least two users in different OUs with the same username to catch improper DN selection.

### Verifying No Password Leakage

- Enable logs/tracing per test policy and verify **no passwords, secrets, or credential attributes are logged**.
- Simulate a TLS failure and verify the application **never attempts to send passwords to cleartext `ldap://`**.
- If using HTTP sessions/JWTs, verify pre-bind failures never create an authenticated state.
- Test account lockout/rate limiting against test fixtures so you do not lock real user accounts during benchmarks.

## 19. Common Mistakes

| Mistake | Why It Is Dangerous / Wrong | Fix |
|---|---|---|
| Allowing login after `findByUid` alone | Finding an entry does not prove the password is valid | Bind using the user DN and credentials |
| Using the service account DN for the user bind step | Authenticates the wrong identity | Use the user DN returned by search |
| Building DNs with `"uid=" + username` | Breaks on move/rename and risks DN injection | Search for DN, or build RDN with `LdapNameBuilder` only if pattern is truly fixed |
| Concatenating raw LDAP filters | LDAP injection | Use `LdapQueryBuilder`/`EqualsFilter` |
| Taking the first entry on duplicate login | Authenticates wrong principal | Require exactly one DN |
| Setting search size limit = 1 to "enforce uniqueness" | Hides duplicates | Check full result count |
| Accepting empty passwords | Can trigger server unauthenticated bind | Reject before bind |
| Using `ldap://` without StartTLS | Exposes SIMPLE bind passwords | LDAPS/StartTLS with cert verification |
| Catching TLS exceptions and retrying cleartext | Dangerous downgrade | Fail closed |
| Caching user contexts in a shared pool | Cross-user privilege leak | Close contexts; never pool user credentials carelessly |
| Treating bind success as having admin role | Authentication differs from authorization | Evaluate groups/roles/policies separately |
| Catching all exceptions and returning "wrong password" | Masks TLS/ACL/outage issues, hinders ops | Classify internally; return appropriate public error |
| Writing `boolean ok = authenticate(query, password)` | Wrong signature for current overload | `LdapQuery` overload returns `void` and throws |
| Reading `userPassword` and comparing hashes | Non-portable, wrong LDAP auth pattern | Let directory verify via bind |
| Trying multiple user DNs on ambiguous queries | Risk of logging in as the wrong person | Fail whenever not unique |

## 20. Practice Exercises

A system with Spring Boot + Spring Data LDAP uses `LdapContextSource` with base `dc=example,dc=org`, user search base `ou=people`, and a service account authorized only to search users.

The directory contains:

```text
uid=u1001,ou=employees,ou=people,dc=example,dc=org
uid=u1001,ou=contractors,ou=people,dc=example,dc=org
uid=u1002,ou=employees,ou=people,dc=example,dc=org
```

Answer the following:

1. If a user enters `u1002`, what DN search filter is appropriate? Should the search scope be ONELEVEL or SUBTREE?
2. If `u1001` is entered, why must you not pick the first search result and bind?
3. Why must empty passwords be rejected before calling LDAP?
4. Why can't `ldapTemplate.authenticate(LdapQuery, String)` be assigned directly to a `boolean` variable?
5. If a username contains `*)(|(uid=*))`, what must be done so it remains purely data?
6. Why are the search service account and the bound user account two distinct identities?
7. When can a DN pattern replace search, and what is the risk when a user changes OU?
8. For an LDAP server supporting StartTLS, why isn't changing the URL from `ldaps://` to `ldap://` enough?
9. After bind succeeds, should the user be allowed to edit every LDAP group? Why or why not?
10. If a search result was truncated by a limit, can it be treated as finding only one DN?
11. When the LDAP server is down, how should the API classify the error so it is not disguised as "wrong password"?
12. Propose at least six integration tests covering wrong password, duplicate DN, injection, TLS, ACLs, and concurrency.

**Suggested answers:** for `u1002`, use an equality filter on `uid` + `objectClass` within the approved scope, typically needing SUBTREE to inspect child OUs. `u1001` has duplicate logins and must be rejected unless a trusted tenant/scope rule disambiguates it. Empty passwords are blocked to prevent unauthenticated bind. `LdapTemplate.authenticate(LdapQuery, String)` is a `void` method that throws exceptions. LDAP filter builders escape values; TLS must be negotiated before bind. Bind only authenticates identity; roles/authorization are a separate step.

## 21. Deployment Checklist and Summary

Before putting search-then-bind into production:

- [ ] Clearly defined **username attribute**, **search base/scope**, and **login uniqueness**.
- [ ] Distinguished DN, RDN, `uid`, `@Id Name`, and ODM attributes.
- [ ] Search service account has least privilege and cannot read/write secrets beyond need.
- [ ] User search filter fixes objectClass/attribute names and **escapes values per RFC 4515**.
- [ ] Search must return **exactly one entry**; duplicates, referrals, and paging/limits fail closed.
- [ ] `null`/empty passwords rejected **before** bind; never trim passwords or log secrets.
- [ ] Bind uses the **user's DN** and that user's credentials, not the service account.
- [ ] LDAP connects over **LDAPS/StartTLS with certificate verification**, without downgrades.
- [ ] When using `LdapTemplate.authenticate(LdapQuery, String)`, understood that it **returns `void`/throws exceptions**.
- [ ] If using `ContextSource.getContext(...)` directly, contexts are closed and native pooling is not used for user-specific binds.
- [ ] For HTTP login, considered **Spring Security LDAP BindAuthenticator** and authentication manager.
- [ ] Authentication, authorization, group membership, MFA, and sessions are cleanly separated.
- [ ] Rate limiting, password-free logging, search/bind latency metrics, and error-code monitoring are in place.
- [ ] Integration tests exist for valid/wrong/empty passwords, duplicate DNs, injection, TLS, ACLs, infrastructure errors, and rename/move.

### Technical References

- [Spring LDAP API – LdapOperations.authenticate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapOperations.html).
- [Spring LDAP API – LdapTemplate](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html).
- [Spring LDAP API – ContextSource](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/ContextSource.html).
- [Spring Security – LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html).
- [RFC 4511 – LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4513 – LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513).
- [RFC 4515 – LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515).

**Conclusion:** the **search user DN then bind** workflow bridges business login names and actual directory DNs. In Spring Data LDAP, use `LdapTemplate.authenticate(LdapQuery, String)` when appropriate, or separate search and `ContextSource.getContext(...)` when custom control is needed; for HTTP login, prefer **Spring Security LDAP** integration. Authenticate only when exactly one DN is found and the server accepts the bind over a trusted TLS connection, while rejecting empty passwords, unsafe filters, ambiguous results, and any downgrade mechanism.
