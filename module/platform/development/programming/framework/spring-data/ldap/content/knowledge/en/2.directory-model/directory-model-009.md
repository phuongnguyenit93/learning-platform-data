# Distinguishing directory data reads from user authentication

In the **Directory Model** chapter of **SPRING_DATA_LDAP**, an application often performs two closely related tasks with distinct purposes: **reading data from LDAP** and **authenticating users with LDAP**. Both may open connections to the same directory server and use DNs, Bind, and Search, yet their outcomes are never interchangeable.

For example, an HR portal uses the service account `uid=app-reader,ou=services,...` to look up employee Lan's entry and read `uid`, `cn`, and `mail`. A successful Search proves only that the application can read the entry within the service account's ACLs. It **does not prove Lan knows her password**. To authenticate Lan, the application must perform a Bind using Lan's identity and credentials (or use an authentication mechanism approved by the organization).

The reverse is equally important: a successful Bind with Lan's credentials proves only that the directory accepted that authentication attempt at Bind time. It **does not automatically grant permission to read all attributes**, does not prove Lan may view someone else's profile, and does not replace application authorization.

**Objective:** distinguish service Bind, user Bind, Search, and authorization; understand how usernames resolve to DNs; use Spring LDAP `LdapTemplate` for data reads and `ContextSource`/Spring Security Bind authenticators for authentication; avoid reading `userPassword` to compare manually; protect TLS and credentials; and test read flows separately from authentication flows against a real directory.

## 1. Two different questions: "What can I read?" and "Who is this person?"

| Operation | Question answered | Typical LDAP identity used | Outcome |
| --- | --- | --- | --- |
| **Search/Lookup** | Which entries match the condition? Which attributes may be read? | Service Bind or an authorized reader identity | Entry, DN, attributes, or not found |
| **User Bind authentication** | Does the directory accept this user's credentials? | The user's own DN and the password they submitted | Bind success or failure |
| **Authorization** | What may the authenticated user do in the application? | Authenticated principal + policy/roles/attributes | Allow or deny for an action/resource |

This can be summarized as:

```text
Successful Search using a service account
    != authenticated end user

Successful User Bind
    != user is permitted to do everything

Readable attribute
    != permission to modify that attribute
```

### 1.1. Practical example

An application needs login by UID:

1. Receive username and password from the login request.
2. Use a least-privilege **service Bind** to find the DN corresponding to the username.
3. Perform a **user Bind** using the resolved DN and the user-supplied password.
4. If the Bind succeeds, construct an Authentication principal.
5. If roles/authorities are needed, perform a group lookup per policy and appropriate ACLs.
6. Enforce application authorization before granting API/resource access.

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant APP as Spring application
    participant LDAP as LDAP directory
    U->>APP: Username + password
    APP->>LDAP: Search DN using service Bind
    LDAP-->>APP: User DN (if found and readable)
    APP->>LDAP: Bind using user DN + user password
    LDAP-->>APP: Bind success/failure
    alt Bind succeeds
        APP->>LDAP: Group Search per policy (if needed)
        LDAP-->>APP: Group data within ACL scope
        APP-->>U: Authentication result
    else Bind fails
        APP-->>U: Safe authentication failure message
    end
```

In this sequence, service Bind and user Bind are **two different uses of identity**. Searching before user Bind does not authenticate the user; it merely discovers which DN to bind with.

## 2. What is a Service Bind?

A Service Bind is a connection in which the application uses a **service account** to perform technical tasks such as:

- Searching for users by `uid`, email, or employee ID.
- Reading permitted attributes to build profiles.
- Searching for group DNs or group members.
- Reading necessary schema/metadata within granted bounds.
- Performing certain writes if the service account holds explicit permissions.

Example service account:

```text
uid=app-reader,ou=services,dc=example,dc=org
```

It might be granted Search permission in `ou=people` and read access to a specific set of attributes:

```text
Allowed:
    search/read uid, cn, sn, mail

Not allowed:
    read userPassword
    modify user entries
    delete entries
    modify group membership
```

This is a **policy description**, not universal ACL syntax across all servers. Actual ACLs in OpenLDAP, Active Directory, and other products have product-specific configurations.

### 2.1. A Service Bind does not verify a user's password

Suppose:

```text
Service account:
    uid=app-reader,...
    password = application secret

User Lan:
    uid=lan,ou=people,...
    password = secret entered by Lan
```

If the service account binds successfully and searches for Lan's entry, the application learns only that:

- Lan's entry exists within the permitted Search scope.
- The application can read the attributes permitted by ACLs.
- The entry's DN is the DN returned by Search.

The application **still does not know** whether Lan's password is right or wrong. The service account has its own password; never use its Bind outcome as proof of end-user authentication.

### 2.2. Service accounts should follow least privilege

A directory-reading account needs only permissions matching its role:

| Use case | Permissions potentially needed |
| --- | --- |
| Find user by UID | Search on permitted base OU and read the lookup attribute |
| Build profile | Read attributes such as `uid`, `cn`, `mail` |
| Find groups | Search/read group attributes allowed by policy |
| Change email | Modify `mail` on the managed entry branch |
| Reset password | Dedicated, approved password-administration privilege |
| Delete user | Highly sensitive Delete permission, separated from normal reader accounts |

Never give one Bind account directory administrator rights across all flows merely to avoid ACL errors. Over-broad permissions amplify the blast radius of filter injection, app compromise, or credential leaks.

## 3. What is a User Bind?

A User Bind is an LDAP Bind operation using **the user's own identity** and the credentials they provide. With simple Bind:

```text
Bind DN:      uid=lan,ou=people,dc=example,dc=org
Credentials:  password Lan just entered
```

If the directory accepts the Bind, the client receives a Bind success. That constitutes authentication proof under the directory's mechanism at that moment.

### 3.1. User Bind does not require reading userPassword

A dangerous anti-pattern:

```text
Search userPassword
    -> retrieve password hash
    -> compare against user-supplied password manually
```

Never design authentication this way:

- `userPassword` may not even be readable by the service account.
- The value may be hashed with server-specific schemes, salts, formats, or backed by another auth mechanism.
- Some directories delegate or store credentials in ways impossible to replicate via string comparison.
- Reading password hashes widens the exposure surface for credential leaks.
- Manual comparison bypasses server password policies, account lockouts, expiration, and auditing.

**Let the directory verify credentials via Bind.** There is no need to read password hashes to prove a user knows their password.

### 3.2. The Compare operation is not a substitute for Bind either

LDAP has a Compare operation to test whether an assertion matches an entry's attribute. However, using `Compare(userPassword, suppliedPassword)` is not a universal password-authentication approach:

- ACLs and schemas can block Compare.
- Passwords may be stored hashed rather than plaintext.
- The attribute's matching rule does not necessarily validate passwords under the active password scheme.
- Compare does not automatically enforce full Bind semantics and password policies.

Never replace Bind with Search or Compare on `userPassword`.

## 4. Why resolve a username to a DN before binding?

Users typically enter `lan` or an email, whereas LDAP Bind requires a principal matching directory configuration, usually a DN:

```text
Input username:
    lan

LDAP user entry DN:
    uid=lan,ou=people,dc=example,dc=org
```

Some directories accept a UPN or other principal format for Bind, yet you must not assume every LDAP server accepts the same format. A common pattern is:

1. Search by username using a service Bind.
2. Retrieve the single matching entry's DN.
3. Bind with that DN and the user's password.

### 4.1. Searching for a DN with a safe filter

Example filter:

```text
(&(objectClass=inetOrgPerson)(uid=lan))
```

Base:

```text
ou=people,dc=example,dc=org
```

The search should be constrained:

- Application-fixed base DN.
- Appropriate scope, such as SUBTREE under the `people` branch.
- Filter targeting only the intended objectClass and login attribute.
- Assertion values escaped per RFC 4515 via a builder/parameterized API.
- Projection returning only the DN and needed attributes.
- Time and count limits enforced.

Never concatenate raw usernames into filters:

```java
// Unsafe
String filter = "(&(objectClass=inetOrgPerson)(uid=" + username + "))";
```

Instead, use Spring LDAP:

```java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .countLimit(2)
    .timeLimit(2_000)
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(username);
```

The builder treats `username` as an assertion value rather than filter syntax. Attribute names and objectClasses remain controlled by the application; never let callers submit raw filters or arbitrary base DNs.

### 4.2. Zero, one, or multiple results?

| Search result | Meaning | Action |
| --- | --- | --- |
| 0 entries | Not found within current Search scope/ACLs | Reject login with a generic message |
| 1 entry | Single candidate DN found | Proceed to user Bind |
| More than 1 entry | Username is not unique in scope | Fail closed; fix data/namespace |
| Search error/partial/timeout | Could not verify DN | Report internal dependency/authentication failure; do not treat as nonexistent user |

Never pick the first entry when Search returns multiple results. Doing so can authenticate the wrong account or introduce nondeterminism between searches.

### 4.3. The DN returned by Search must be in the right form for Bind

Some Spring LDAP APIs operate on DNs relative to `ContextSource.base`, while Bind needs a principal accepted by the directory. Verify whether the returned DN is a full DN or relative DN before using it:

```text
ContextSource base:
    dc=example,dc=org

Relative DN:
    uid=lan,ou=people

Full DN:
    uid=lan,ou=people,dc=example,dc=org
```

Do not concatenate suffixes with `String + "," + base` when DNs may contain special characters or APIs already apply the base context. Use `Name`/`LdapName` and DN-building/composition mechanisms that match the API contract.

## 5. Reading data with Spring LDAP LdapTemplate

Spring LDAP `LdapTemplate` provides Search/Lookup/Modify APIs. When `ContextSource` is configured with service credentials, reads through the template normally use the configured **service Bind**.

### 5.1. Configuring a service Bind

Spring Boot example:

```yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_SERVICE_BIND_PASSWORD}
```

These values are illustrative connection settings. Passwords must come from a secret manager or secure configuration source; never commit real secrets to a repository.

### 5.2. Searching profiles with LdapTemplate

Example reader:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

public final class PersonDirectoryReader {
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record PersonSummary(String uid, String name, String email) {}

    public List<PersonSummary> findByUid(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .countLimit(2)
            .timeLimit(2_000)
            .attributes("uid", "cn", "mail")
            .where("objectClass").is("inetOrgPerson")
            .and("uid").is(uid);

        return ldapTemplate.search(
            query,
            (AttributesMapper<PersonSummary>) attrs ->
                new PersonSummary(
                    first(attrs, "uid"),
                    first(attrs, "cn"),
                    first(attrs, "mail")
                )
        );
    }

    private static String first(Attributes attrs, String name)
            throws NamingException {
        Attribute attribute = attrs.get(name);
        return attribute == null || attribute.size() == 0
            ? null : String.valueOf(attribute.get());
    }
}
```

The reader above reads only `uid`, `cn`, and `mail`. It does not verify user passwords. A successful Search using the service Bind proves only that the service account is permitted to execute the query and read those fields.

### 5.3. Spring Data LDAP repositories are also a data-access layer

Example entity:

```java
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
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}
}
```

Repository:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
```

`PersonRepository` locates and manipulates entries. It does not verify an end user's password just because `findByUid` returns an entity. Nor should you read a `userPassword` field and treat the repository as an authentication provider.

## 6. Authenticating users with Bind

Once you have the full DN, the application needs to bind using **the user-supplied credentials**. In Spring LDAP, `ContextSource` provides an API to obtain a context for a principal/credentials pair. Successfully obtaining a context with a user's DN/password reflects a successful Bind.

### 6.1. Bind example using ContextSource

```java
import javax.naming.directory.DirContext;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.support.LdapUtils;

public final class UserBindVerifier {
    private final ContextSource contextSource;

    public UserBindVerifier(ContextSource contextSource) {
        this.contextSource = contextSource;
    }

    public boolean verify(String fullUserDn, String password) {
        DirContext userContext = null;
        try {
            userContext = contextSource.getContext(fullUserDn, password);
            return true; // Context created: Bind succeeded.
        } catch (org.springframework.ldap.AuthenticationException ex) {
            return false;
        } finally {
            LdapUtils.closeContext(userContext);
        }
    }
}
```

This is a minimal **user Bind** example; add operational error classification and an appropriate response policy. Some directory/TLS/transport errors may be wrapped in other exceptions; do not catch every exception and return `false` as if the password were definitely wrong. Distinguish authentication rejection from dependency failure.

Key points:

- `fullUserDn` must be the entry's true DN; do not pass an unresolved username if the server expects a DN.
- `password` is the user-entered password, kept in scope only for the duration of the Bind.
- `ContextSource` must configure TLS and trust validation.
- The user-bound context must be closed afterward; never share it across requests or other users.
- Never log `fullUserDn` alongside passwords or raw exceptions containing sensitive details.
- Check how `ContextSource`/pooling is configured; ensure a context authenticated as one user can never be reused under another user's identity.

### 6.2. Do not confuse ContextSource default credentials with user credentials

If `ContextSource` is configured with:

```yaml
username: uid=app-reader,ou=services,dc=example,dc=org
password: ${LDAP_SERVICE_BIND_PASSWORD}
```

then normal `LdapTemplate` operations use that service account. To authenticate a user, call the user Bind API with **the user's principal and credentials**, or use a Spring Security LDAP authenticator that executes the corresponding Bind. Simply searching for the user with the service account and returning success is an authentication flaw.

## 7. Spring Security LDAP: BindAuthenticator

Spring Security LDAP provides a Bind-based authentication flow. The typical model consists of:

1. Resolve the user DN from the username (via user search or DN pattern).
2. Bind with the user's DN and supplied password.
3. If the Bind succeeds, construct an authentication principal.
4. If needed, load groups/authorities via a separate configuration.

Conceptual configuration:

```java
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.ldap.authentication.BindAuthenticator;
import org.springframework.security.ldap.search.FilterBasedLdapUserSearch;

public BindAuthenticator createAuthenticator(
        BaseLdapPathContextSource contextSource) {

    FilterBasedLdapUserSearch userSearch =
        new FilterBasedLdapUserSearch(
            "ou=people",
            "(uid={0})",
            contextSource
        );

    BindAuthenticator authenticator =
        new BindAuthenticator(contextSource);
    authenticator.setUserSearch(userSearch);
    return authenticator;
}
```

This is a configuration fragment for the **username → user search → Bind** flow; exact imports/APIs may vary by Spring Security LDAP version. Real configurations also require an `AuthenticationManager`/provider, TLS, exception translation, and authorization. The filter `(uid={0})` must rely on user search's parameterization/escaping; never substitute placeholders by string concatenation.

### 7.1. DN pattern vs. user search

Two common approaches:

| Approach | Example | When appropriate? |
| --- | --- | --- |
| **DN pattern** | `uid={0},ou=people,dc=example,dc=org` | DNs always follow one fixed structure and usernames are strictly controlled |
| **User search** | Base `ou=people`, filter `(uid={0})` | DNs vary or lookup must match an attribute |

DN patterns are simple yet brittle when:

- Users reside in multiple OUs.
- RDNs use `cn` instead of `uid`.
- Usernames contain characters needing RFC 4514 escaping.
- The directory has multiple naming contexts/tenants.

User search is more flexible, though you must handle filter injection, base/scope, duplicate matches, and Search permissions. Pick the approach that matches your real schema and topology.

### 7.2. Bind authentication differs from password comparison

`BindAuthenticator` does not need to read `userPassword`. It delegates credential verification to the directory. This lets the directory enforce password policies and statuses like lockout/expiration per server capabilities.

If Bind fails, LDAP code `49 invalidCredentials` may not distinguish wrong password, locked account, or expired account. Do not assume every provider automatically translates detailed states into specialized Spring Security exceptions; build server-specific adapters if your use case requires them.

## 8. After authentication: authorization is a separate step

A successful Bind does not mean the user is allowed to do everything. For example:

```text
Lan Bind succeeds
    -> authentication principal = Lan
    -> group lookup for Lan
    -> map allowlisted groups to authorities
    -> check report-read permission
```

Distinct checks:

| Check | Example | Question |
| --- | --- | --- |
| Authentication | User Bind | Are the credentials accepted by the directory? |
| LDAP ACL | Search `mail` | May the active identity read this field? |
| Group membership | `member`/`memberOf` | Which groups does the user belong to per schema/server? |
| Application authorization | Spring Security authority/policy | May the user call this API or access this resource? |

A user can Bind successfully yet be denied by ACLs when reading an attribute. A service account can Search successfully yet be denied Modify. A person can belong to `app-readers` yet lack permission to read documents in another tenant.

### 8.1. Group lookup commonly uses the service Bind

After a successful user Bind, the application can use the service account to read group data:

```text
User Bind success
    -> authenticated principal = uid=lan,...
    -> service Bind Search group membership
    -> map approved group IDs to application authorities
```

You do not necessarily need the user-bound context to Search groups. Choose the group-reading identity according to ACLs and policy. If group lookup fails, never silently assign default roles or assume no groups exist when the application requires complete results.

### 8.2. Do not turn group names into permissions arbitrarily

Never grant `ROLE_ADMIN` merely because:

- A group's `cn` contains the word `admin`.
- The user carries an unverified `memberOf` value.
- The service account was able to read a group entry.

Use an allowlist of approved group identifiers (DNs or namespaced stable IDs), clarify direct vs. transitive membership, and map them to authorities. Authorization may also depend on tenant, resource, account state, and policy version.

## 9. Anonymous Bind and anonymous read access

An LDAP server may permit anonymous Bind or anonymous reads by configuration. That does not mean the application should use anonymous Bind as a user-authentication mechanism.

| Scenario | Meaning |
| --- | --- |
| Anonymous Bind accepted | Client connected without providing an authenticated identity |
| Anonymous Search permitted | Client can read a public dataset per ACLs |
| User Bind succeeded | Directory accepted the user's credentials |
| Service Bind succeeded | Directory accepted the service account's credentials |

An anonymous Search returning a public entry does not prove a user's username/password are valid. Conversely, a server may allow anonymous reads of the Root DSE while requiring Bind for employee data.

In application environments, you should typically:

- Disable anonymous access to sensitive data if policy requires.
- Expose only minimal necessary Root DSE/metadata.
- Never use anonymous Bind to probe whether users exist.
- Never allow anonymous accounts to perform Modify operations.
- Test anonymous ACLs separately from service/user Binds.

## 10. Connection identity, context lifecycle, and pooling

LDAP connections carry authentication state. A context bound as a service account differs from a context bound as user Lan.

```text
Context A:
    Bind identity = uid=app-reader,...
    used to Search profiles/groups per service ACLs

Context B:
    Bind identity = uid=lan,...
    used to verify Lan's password
```

Never share a mutable context across concurrent requests or swap principals/credentials on a context currently used by another request. Close contexts properly after each operation.

### 10.1. Pooling must account for Bind identity

Connection pooling can improve performance, especially for service Binds. User Binds, however, involve many different principals and credentials:

- The pool must guarantee any returned connection is authenticated/identified properly.
- Never allow a user-bound context to be borrowed by another user.
- Do not assume all pool keys or providers share identical semantics.
- Evaluate whether pooling user-authenticated connections complies with your policy and library behavior.
- Test identity switching on connections, connection validation, credential rotation, and pool-return errors.

A common pattern is pooling connections for the service account reading the directory while managing user Binds separately per authenticator/provider semantics. This is a design choice to verify against your specific implementation, not a universal mandate for every library.

### 10.2. Do not hold a user-bound context as a long-lived session

Bind success validates credentials at a point in time. Keeping a user-bound connection open long-term does not guarantee the account remains enabled or the password has not been reset/revoked. Applications still require proper session/token expiration, revocation, and policy revalidation.

## 11. TLS and credential protection

Simple Bind transmits passwords inside the LDAP payload. Therefore, both service Binds and user Binds must travel over a protected connection:

- Use **LDAPS** or **StartTLS** as supported by configuration.
- Verify the certificate chain and hostname.
- Never use a trust-all SSL socket factory.
- If StartTLS fails, abort authentication; never fall back to plaintext simple Bind.
- Never pass passwords in URLs/query strings or logs.
- Never cache user passwords.
- Service account secrets must be managed and rotated independently.

Several error codes relate to protection levels:

| LDAP code | Name | Meaning |
| ---: | --- | --- |
| 8 | `strongerAuthRequired` | Server requires a stronger authentication mechanism or level |
| 13 | `confidentialityRequired` | Operation requires confidentiality protection |
| 49 | `invalidCredentials` | Bind credentials rejected |
| 50 | `insufficientAccessRights` | Insufficient permissions for the operation |

A TLS handshake failure can occur before any LDAP Bind is sent; in that case there may be no LDAP result code. Never report "wrong password" when the actual issue is a certificate, hostname, or truststore failure.

## 12. Distinguishing data-read errors from authentication errors

| Symptom | Flow | Possible meaning | Action |
| --- | --- | --- | --- |
| Search returns 0 entries | Service Search | No matching entry in current base/scope/ACLs | Check username/base and return a generic response |
| Search returns multiple entries | Service Search | Username not unique or scope too broad | Fail closed, fix namespace |
| Search code 32 | Service Search | Base/DN missing or invisible | Check base configuration |
| Search code 50 | Service Search | Service Bind lacks read/Search permission | Fix minimal ACLs |
| User Bind code 49 | User Bind | Credentials rejected; could reflect several policy states | Do not guess without diagnostics |
| Service Bind code 49 | Service Bind | Service secret wrong/expired/locked or wrong principal | Resolve dependency credentials |
| Code 8/13 | Bind/operation | Stronger protection/authentication required | Check TLS and auth mechanism |
| Code 51/52 | Directory dependency | Busy/unavailable | Bounded retry per policy or report dependency error |
| TLS exception | Connection | Certificate, hostname, protocol, or truststore | Fix TLS; never downgrade |
| Timeout | Search/Bind | Result not received in time | Classify as dependency failure, not fake NotFound/BadCredentials |

**Never collapse all exceptions into "invalid login."** Doing so complicates operations and can hide service account or TLS outages affecting every user.

## 13. Layering in a Spring application

A testable design:

```mermaid
flowchart TD
    API["Login Controller"] --> AUTH["Authentication Service"]
    AUTH --> RESOLVE["User DN Resolver"]
    RESOLVE --> SEARCH["LdapTemplate Search\nservice Bind"]
    AUTH --> VERIFY["User Bind Verifier\nuser DN + user password"]
    VERIFY --> LDAP[("LDAP directory")]
    SEARCH --> LDAP
    AUTH --> PRINCIPAL["Authenticated Principal"]
    PRINCIPAL --> GROUPS["Group Lookup\nservice Bind"]
    GROUPS --> LDAP
    GROUPS --> MAP["Authority Mapper"]
    MAP --> POLICY["Application Authorization"]
    API --> PROFILE["Profile Service"]
    PROFILE --> REPO["PersonRepository / LdapTemplate\nservice Bind"]
    REPO --> LDAP
```

Component responsibilities:

| Component | Responsibility |
| --- | --- |
| `UserDnResolver` | Resolves a unique DN from username using safe filters and fixed base/scope |
| `UserBindVerifier` | Verifies password via Bind with the user's DN |
| `PersonDirectoryReader` | Reads profiles using service Bind and ACLs |
| `GroupLookup` | Reads group data per schema and authorized service identity |
| `AuthorityMapper` | Maps allowlisted group IDs to authorities |
| `ApplicationAuthorization` | Checks action/resource/tenant/policy |
| `AuthenticationFailureHandler` | Returns generic public messages and writes safe internal audit logs |

Never let a controller run Search, build DNs, run Bind, and infer roles all inside one giant method. Separating adapters lets you test each identity and permission cleanly.

## 14. Example login flow with separated steps

Below is **application pseudocode** illustrating the sequence:

```text
authenticate(username, suppliedPassword):
    validate username format and request limits

    userDn = userDnResolver.findUniqueFullDn(username)
    if not found or ambiguous:
        return genericAuthenticationFailure

    bindResult = userBindVerifier.bind(userDn, suppliedPassword)
    if bind failed:
        classify only from trusted LDAP response/control
        return genericAuthenticationFailure

    groups = groupLookup.findGroups(userDn)
    if group lookup is required but incomplete:
        do not invent authorities
        apply dependency/policy failure

    principal = buildAuthenticatedPrincipal(userDn)
    authorities = authorityMapper.mapAllowlistedGroups(groups)
    return authentication(principal, authorities)
```

Key points:

- DN lookup via service Bind is not authentication.
- User Bind is the credential-verification step.
- Group lookup fetches authorization data; it is not part of password verification.
- Group-to-authority mapping requires allowlists/policies.
- If group lookup fails or is partial, never silently grant broad permissions.

### 14.1. Do not disclose whether a username exists

On public login endpoints, return the same response for:

- Username not found.
- Wrong password.
- Locked/disabled/expired account when disclosure is disallowed.

Example message:

```text
Unable to sign in with the provided credentials.
If you need assistance, please contact your organization's account support channel.
```

Internal logs may record verified failure categories under restricted access; never log passwords, tokens, raw Bind payloads, or diagnostics containing personal data.

## 15. Testing data reads and authentication as two independent flows

A test suite that only verifies `PersonRepository.findByUid("lan")` returns an employee cannot prove login works. Conversely, a successful user Bind does not prove the service account has permission to read `mail` or groups.

### 15.1. Test account set

Create independent test identities:

```text
uid=app-reader,ou=services,...
    Service account: reads uid, cn, mail in ou=people

uid=lan,ou=people,...
    User account: valid password, enabled

uid=nam,ou=people,...
    User account: another test password

uid=disabled-test,ou=people,...
    User account: disabled per test policy

uid=reader-no-mail,ou=services,...
    Service account: not permitted to read mail
```

Never use production passwords or accounts in tests. Configure ACLs and password policies on a test directory or authorized environment.

### 15.2. Test matrix

| Case | Action | Expectation |
| --- | --- | --- |
| R01 | Service Bind with valid credentials | Read context created |
| R02 | Service Bind with wrong secret | Service dependency error; does not flag user password as wrong |
| R03 | Search profile via service Bind | Returns allowed attributes |
| R04 | Search without permission to read `mail` | Field hidden/denied per server ACL; do not assume user Bind failed |
| R05 | User Bind with correct password | Bind succeeds |
| R06 | User Bind with wrong password | Bind fails; no blind retries |
| R07 | Search user DN before Bind | Do not treat Search success as authentication |
| R08 | Nonexistent user | Generic login response, no enumeration |
| R09 | Search returns multiple DNs | Fail closed, do not pick first entry |
| R10 | Username with special characters | Filter builder escapes properly; no LDAP injection |
| R11 | User DN with escaped comma | DN parser/Bind principal accurate |
| R12 | ContextSource base relative DN | Suffix not doubled during Bind |
| R13 | User Bind succeeds, profile Search denied by ACL | Authentication and read authorization distinguished |
| R14 | Service Bind Search succeeds, user password wrong | No authenticated principal created |
| R15 | User Bind succeeds, group lookup fails | Authorities not invented |
| R16 | Group Search returns partial/size limit | List not treated as complete |
| R17 | Account locked/expired | Classified only when server supplies reliable evidence |
| R18 | Service account expired/locked | Multiple users affected; dependency alert raised |
| R19 | TLS hostname mismatch | Connection fails; no plaintext fallback |
| R20 | Anonymous Bind/Search | Anonymous rights match policy; never used as user auth |
| R21 | User-bound context closed | Not reused across requests |
| R22 | Pooling multiple user identities | No identity/credential leakage across contexts |
| R23 | Directory unavailable | Not turned into empty Search or bad password |
| R24 | Timeout after DN Search | Stale/partial DN not used without verification |
| R25 | Password changed between two logins | New Bind reflects updated credential/policy |
| R26 | Account disabled after session issued | Session/token handled per revocation policy |

### 15.3. Test that Service Bind cannot replace User Bind

A crucial test:

1. Configure service account `app-reader` with a valid password.
2. Use the service account to Search Lan's entry successfully.
3. Call user Bind with Lan's wrong password.
4. Assert user Bind fails.
5. Assert the application creates no Authentication principal even though the preceding Search succeeded.

This test proves the application does not confuse "reading a user" with "the user proving their credentials."

### 15.4. Test that User Bind does not automatically grant profile read access

1. Bind user Lan successfully.
2. Using the user-bound context, try reading an attribute denied by ACLs (if the test directory supports configuring this).
3. Assert Bind success did not grant permission to read that field.
4. Use a service reader with appropriate ACLs to read the profile in a separate flow.
5. Assert API responses still enforce caller authorization.

### 15.5. Test against a real or compatible LDAP server

An embedded directory is useful for basic Search/Bind tests, yet does not necessarily simulate:

- Detailed OpenLDAP/AD ACLs.
- Password policies, lockouts, and expiration.
- Vendor-specific response controls and diagnostics.
- TLS certificates/hostnames and truststores.
- Referrals, replication, and multi-domain topologies.
- Connection pooling and provider behaviors.

For these requirements, use a test instance matching your deployment's schema, ACLs, and policies. Never use production to test repeated bad passwords or lock accounts.

## 16. Common design anti-patterns

| Anti-pattern | Why is it wrong? | How to fix |
| --- | --- | --- |
| Service Bind Search finds user ⇒ login succeeds | Search only proves the service account can read the entry | Perform user Bind with user credentials |
| Reading `userPassword` to compare | Incompatible with hashing/policies/ACLs/server semantics | Let the directory verify via Bind |
| Using service password to Bind for a user | Authenticates the application identity by mistake | Separate service identity and user identity |
| Binding as user and assuming read access to all fields | ACLs apply per Bind identity and attribute | Run Search/authorization with appropriate permissions |
| Picking the first entry when usernames collide | May authenticate the wrong DN | Require a single result; fail if multiple |
| Concatenating username into filter | LDAP injection | Builder/parameterized search per RFC 4515 |
| Building DNs by string concatenation | Wrong escaping/RDN/base | `LdapName`/`LdapNameBuilder` |
| Treating Search errors as user not found | Masks timeouts, ACLs, and service Bind failures | Classify NotFound/Failure/Partial separately |
| Treating every code 49 as wrong password | May be lockout/expiration or another policy state | Use server-specific evidence, fall back to generic |
| Using anonymous Search for authentication | Does not verify user credentials | User Bind |
| Granting LDAP admin to `app-reader` | Over-privileged account | Minimal ACLs |
| Sharing user-bound contexts | Identity/credential leak across requests | Dedicated context with explicit lifecycle |
| Granting default `ROLE_USER`/`ADMIN` when group lookup fails | Permissions inferred from missing data | Fail per policy; never invent authorities |
| Falling back to plaintext on TLS error | Credentials can be exposed | Fail closed; fix certificates/trust |
| Logging passwords or Bind requests | Credential leak | Redaction and minimal auditing |

## 17. Implementation checklist

1. **Separate the two identities:** service account for Search/read and user DN for authentication.
2. **Resolve DNs safely:** fixed base/scope, filter builder, exactly one result.
3. **Never read passwords:** do not Search/Compare `userPassword` to authenticate manually.
4. **True user Bind:** use user DN and user password over TLS.
5. **Close contexts:** never share user-bound contexts across requests.
6. **Verify pooling:** ensure Bind identities cannot cross over.
7. **Minimal ACLs:** service reader reads only needed fields/OUs.
8. **Separate authentication and authorization:** Bind success does not grant roles automatically.
9. **Policy-driven group lookup:** define direct/transitive rules, schema, and completeness checks.
10. **Classify errors accurately:** never conflate Search errors, service Bind errors, user Bind failures, TLS, and timeouts.
11. **Prevent enumeration:** generic public messages, access-controlled internal logs.
12. **Strict TLS:** CA/hostname validation, no downgrades.
13. **Never cache credentials:** do not store passwords or Bind outcomes as long-lived proof.
14. **Test both flows independently:** service Search succeeds yet user Bind fails; user Bind succeeds yet Search/ACL fails.
15. **Test against target directory:** real schema, ACLs, password policies, pooling, and topology.

## 18. Self-check questions

1. **What is a Service Bind used for?** To let the application authenticate its service identity and perform Search/read/write within granted ACLs.
2. **Does a successful Search with a service account prove the user knows their password?** No.
3. **What does a successful User Bind prove?** That the directory accepted the user's credentials at Bind time.
4. **Does a successful User Bind mean permission to read every attribute?** No; ACLs still check identity and attributes.
5. **Why resolve a username to a DN?** Many LDAP servers require a DN as the Bind principal; a form username is not necessarily a DN.
6. **What should you do if a DN Search returns multiple entries?** Fail closed and address uniqueness/namespace issues; never pick the first entry.
7. **Should you read `userPassword` to authenticate?** No; use Bind so the directory verifies credentials.
8. **Can LDAP Compare on `userPassword` replace Bind?** It is not a universal password-authentication mechanism; do not replace Bind with it.
9. **Which identity does `LdapTemplate` with a service-credential `ContextSource` normally read with?** The service Bind configured on the `ContextSource`.
10. **What does Spring Security `BindAuthenticator` do?** Resolves the user DN (via search/pattern) and then binds with the user's password.
11. **How does authentication differ from authorization?** Authentication verifies identity; authorization decides which actions/resources are permitted.
12. **Is group lookup a password-checking step?** No; it reads data to build authorities/policies after authentication.
13. **Why separate service Bind and user Bind?** They represent two distinct identities, credentials, ACLs, and purposes.
14. **Can a context bound as user Lan be shared with user Nam?** No; a context carries its own identity and lifecycle.
15. **Does an anonymous Search authenticate a user?** No; it only reads data permitted by anonymous ACLs.
16. **Does LDAP code 49 always mean wrong password?** No; it can mask other authentication/policy states.
17. **If the TLS handshake fails, should you try plaintext simple Bind?** No; fail closed.
18. **Which test proves Search does not replace user Bind?** Service Search finds Lan successfully, yet user Bind with a wrong password still fails and creates no principal.

**Key takeaway:** **Reading directory data** and **authenticating users** are two independent flows. Service Bind lets the application Search/Lookup within the service account's ACLs; user Bind verifies the user's own credentials. Spring LDAP `LdapTemplate` and Spring Data LDAP repositories are entry-access tools, not proof that a user has logged in. Resolve DNs via safe Search, perform user Bind over TLS, never read `userPassword` for manual comparison, separate group lookup from authentication, and enforce authorization independently. Test both directions: a passing service Search with a failing user Bind must be rejected; a passing user Bind without read ACLs must still remain restricted.
