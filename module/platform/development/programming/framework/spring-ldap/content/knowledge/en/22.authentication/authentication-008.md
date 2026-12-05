# Distinguishing Authentication from Authorization in Spring LDAP

A user who enters a valid LDAP password is not necessarily allowed to view salary reports, manage accounts, or access someone else's data. Those two decisions belong to two separate security layers:

- **Authentication:** determines who the caller is and whether they can prove that identity.
- **Authorization:** decides which actions an authenticated identity is permitted to perform on specific resources.

In applications using **Spring LDAP**, authentication usually relies on **LDAP bind**; directory group membership or attributes can help inform authorization. However, Spring LDAP is a directory-access library: it does not automatically grant API permissions, create sessions, or populate Spring Security roles simply because an LDAP bind succeeded.

This lesson belongs to the **Authentication** chapter of the **SPRING_LDAP** module. It focuses on the boundary between authenticating with `ContextSource`/`LdapTemplate`, querying LDAP groups and server permissions, and how Spring Security protects the application.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between authentication and authorization through a practical login example.
2. Distinguish **LDAP bind** from **LDAP Access Control Lists (ACLs)** and application-level feature permissions.
3. Understand why searching with a service account does not prove the end user holds the corresponding privileges.
4. Describe the flow: find DN → user bind → read groups/permissions → check resource access.
5. Use `LdapTemplate.authenticate(...)` for password verification and `LdapTemplate.search(...)` to look up authorization-related data.
6. Recognize **privilege escalation**, **IDOR**, spoofed group claims, empty passwords, and stale permissions.
7. Design tests proving that both "unauthenticated" and "authenticated but unauthorized" requests are blocked properly.

## 2. Authentication Answers "Who Are You?"

In an LDAP system, a user typically has an entry like:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
sn: Tran
mail: lan@example.org
~~~

Suppose Lan logs into the application with `uid=lan` and a password. A typical authentication flow is:

1. The backend receives the username and password over **HTTPS**.
2. Uses an LDAP service account with search privileges to find the actual DN of `uid=lan`.
3. Rejects not-found or ambiguous-identity results (multiple entries sharing the same name).
4. Attempts a **user bind** to LDAP using the found DN and the user-supplied password, over a verified TLS connection.
5. If the server accepts the bind under its policies, considers **LDAP credential authentication** successful.
6. The application's security layer creates the `Authentication`/principal and an appropriate session mechanism after checking any additional required conditions.

**A successful LDAP bind does not mean the user is allowed to call every API.** It proves the server accepted the credentials for the bound identity. The backend must still perform the remaining steps to establish a managed session and make access decisions.

### 2.1. What Can Authentication Rely On?

| Evidence | Example | Role |
|---|---|---|
| Password | User bind with DN and password | Verifies LDAP credentials |
| Certificate or Kerberos | LDAP SASL or dedicated integration mechanism | Authentication method other than simple bind |
| Valid login session | Session cookie issued and verified by the backend | Maintains identity across HTTP requests |
| Valid access token | JWT verified for signature, issuer, audience, expiry | Token-based identity/delegation per application design |

Which authentication method to choose depends on architecture. This lesson uses **simple bind over TLS** as the primary example because it is the most common Spring LDAP scenario.

### 2.2. Finding an Entry Is Not Being Authenticated

If `uid=lan` is found using `LdapTemplate.search(...)`, the application only knows the entry exists within the search scope and permissions. Never allow login merely because a search returned a match; the caller has not yet proved they know Lan's password.

Similarly, binding successfully with `cn=svc-ldap-reader,ou=system,dc=example,dc=org` only authenticates the **backend's service account**. It is not Lan's user bind session.

## 3. Authorization Answers "What Are You Allowed to Do?"

Once the application has authenticated Lan, the next questions may be:

- Is Lan allowed to open the HR reports page?
- Is Lan allowed to view **her own profile** while being denied access to other employees' profiles?
- Does Lan belong to a group authorized to manage accounts?
- Is Lan allowed to modify LDAP entries in `ou=people`, or only read?

These questions cannot be answered solely from **bind = success**.

Authorization typically relies on one or more facts:

| Fact | Usage | Limitations |
|---|---|---|
| LDAP groups | Map `cn=report-readers,...` to authority `REPORT_READ` | Group schema and membership resolution vary by server |
| Account attributes | `department`, `employeeType`, status | Attributes can change, be missing, or be insufficient alone |
| Application roles | `ROLE_ADMIN`, `ROLE_STAFF` | Must be mapped from trusted sources and updated per policy |
| Resource ownership | User A can only view resources owned by User A | Cannot be determined from LDAP groups alone |
| Business policies | Approvers only handle records in their own department | Requires domain data and checks in the service/domain layer |

For example: Lan binds successfully, yet does not belong to `report-readers`. The system should recognize Lan as logged in while **denying the report-reading operation**. This is completely normal: authentication succeeded, authorization failed.

## 4. Comparing the Two Concepts

| Criterion | Authentication | Authorization |
|---|---|---|
| Question | Who is the user? | Does this identity have permission for the requested action? |
| Typical data used | Credentials, LDAP identity, session/token | Groups, roles, ACLs, resource permissions, policies |
| Spring LDAP example | `LdapTemplate.authenticate(...)` | `LdapTemplate.search(...)` to look up groups or attributes |
| Spring Security example | `AuthenticationManager`, authentication provider | `authorizeHttpRequests`, `@PreAuthorize`, service-layer permission checks |
| Outcome | Authenticated / unauthenticated | Allowed / denied a specific action |
| Timing | At login or per-request credential verification | Every time a protected resource is accessed |
| Depends on | How credentials are verified | Policies for the identity and target resource |
| Classic mistake | Finding an entry and treating it as logged in | Binding successfully and allowing all operations |

An easy way to remember: **authentication identifies the subject; authorization checks the subject's permissions on an action and resource**. For a request requiring login, authentication is normally evaluated before authorization. However, a system may also have public resources accessible anonymously.

## 5. Two Authorization Layers in an LDAP System

When integrating Spring LDAP, distinguish **permissions on the LDAP server itself** from **permissions inside the application**. They protect different types of resources.

### 5.1. LDAP ACLs: Who Can Operate on the Directory?

The LDAP server checks permissions for operations such as:

- Searching a subtree of the directory tree.
- Reading/comparing entry attributes.
- Adding, modifying, deleting, or renaming entries.
- Viewing administrative settings or accessing sensitive subtrees.

These permissions depend on the **identity bound on the connection** and the server's ACLs/policies. ACL syntax, inheritance, and specific permissions differ across OpenLDAP, Active Directory, and other implementations.

Example:

~~~text
Service DN: cn=svc-ldap-reader,ou=system,dc=example,dc=org
Allowed:    search/read uid, cn under ou=people
Denied:     modify/delete entries, read userPassword

User DN:    uid=lan,ou=people,dc=example,dc=org
Allowed:    read selected attributes per ACL
Denied:     modify other users' entries
~~~

If `LdapTemplate` uses a `ContextSource` configured with a service account, the server enforces **the service account's ACLs** on operations sent through that context. Never assume the LDAP server will automatically apply the end user's ACLs just because the application authenticated them in another step.

### 5.2. Application Authorization: Who Can Call APIs?

A Spring application might expose APIs:

~~~text
GET    /api/me
GET    /api/reports
POST   /api/users
GET    /api/users/{userId}
~~~

Just because LDAP lets the service account **search** or **modify** entries does not mean a UI user is allowed to call `/api/users`. The application must define authorization policies on endpoints and enforce checks in the business layer.

| Request | Authentication | Application Authorization |
|---|---|---|
| Unauthenticated → `GET /api/reports` | No valid identity | Denied |
| Lan logged in, has only `PROFILE_READ` → `GET /api/reports` | Succeeded | Denied due to missing `REPORT_READ` |
| Lan logged in, has `REPORT_READ` → `GET /api/reports` | Succeeded | Allowed if other conditions are also met |
| Lan logged in → `GET /api/users/<another user's id>` | Succeeded | Must check access rights for that specific resource, not login alone |
| LDAP service account has modify rights | That is the backend → LDAP identity | Never grant data-modification rights to web users for that reason |

Over HTTP, the response is typically **401 Unauthorized** when a request lacks valid authentication where required, and **403 Forbidden** when an authenticated request is denied permission. Depending on application type, Spring Security and its entry point / access-denied handler configuration shape how responses are formatted.

### 5.3. The "Confused Deputy" Risk with Service Accounts

Suppose the backend uses `svc-ldap-reader`, which has permission to read all profiles. If `GET /api/users/{id}` simply takes the `id` parameter and reads LDAP using the service account, a logged-in user could change `id` and read another person's data.

The LDAP server only sees a **service DN allowed to read**, so it allows the search. The bug sits in **application authorization**, because the backend never checked whether the caller is allowed to view that `id`. This is a form of **Insecure Direct Object Reference (IDOR)** or broken object-level access control.

Mitigation: verify permissions in the business layer using the **authenticated principal** and the **target resource identifier** before running queries with the service account. Never trust a client-supplied ID, role, or username as proof of authorization.

## 6. Complete Authentication-Then-Authorization Flow

A common architecture looks like this:

~~~mermaid
sequenceDiagram
    actor U as User
    participant App as Spring Security & Application
    participant Dir as LDAP server
    U->>App: Username + password over HTTPS
    App->>Dir: Service bind and search user with safe filter
    Dir-->>App: Account DN
    App->>Dir: User bind with DN + password
    alt Invalid user bind
        Dir-->>App: Authentication rejected
        App-->>U: Login failed
    else Valid user bind
        Dir-->>App: Bind succeeded
        App->>Dir: Read groups/permissions with authorized context
        Dir-->>App: Membership data
        App->>App: Map groups to trusted authorities
        App-->>U: Issue session/token per policy
        U->>App: Call protected API
        App->>App: Check authority and resource permissions
        alt Sufficient permissions
            App-->>U: Return resource
        else Insufficient permissions
            App-->>U: Access denied
        end
    end
~~~

At each step, each piece of evidence serves a distinct purpose:

1. **Search** solves DN resolution. The username must pass through a safe LDAP filter builder such as `LdapQueryBuilder`, and the result must be unique.
2. **User bind** verifies the password against the directory server—not an arbitrary attribute search/compare.
3. **Group/permission lookup** uses the authenticated identity or the DN firmly tied to that identity.
4. **Authority mapping** translates directory data into permission names the application understands, following an allowlist and organizational policy.
5. **API/resource checks** run upon access; enforce both role-based policies and object-level conditions when required by business logic.

Never treat reading groups as a substitute for user bind. Someone might belong to an admin group yet fail to log in because of a wrong password, locked account, or authentication policy rejection.

## 7. Spring LDAP Example: Credential Verification

In Spring Boot, you can configure the default `ContextSource` with a service account for entry lookups:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=svc-ldap-reader,ou=system,dc=example,dc=org
    password: ${LDAP_READER_PASSWORD}
~~~

The values above are illustrative; the password must come from environment variables or a secret manager. Configure a truststore and verify certificates/hostnames for TLS connections. This example assumes the application has the appropriate Spring LDAP dependency configured and can inject `LdapTemplate`.

~~~java
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class LdapCredentialVerifier {

    private final LdapTemplate ldapTemplate;

    public LdapCredentialVerifier(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public boolean verify(String username, String password) {
        if (username == null || username.isBlank()
                || username.length() > 128
                || password == null || password.isEmpty()) {
            return false;
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(username);

        // Search DN then bind so the server verifies the user's password.
        return ldapTemplate.authenticate(query, password);
    }
}
~~~

The example above performs **credential verification** only:

- `base("ou=people")` is relative to `spring.ldap.base=dc=example,dc=org`.
- `where(...).is(username)` puts `username` in as a safely escaped literal value in the LDAP filter.
- `ldapTemplate.authenticate(query, password)` performs query-based lookup and user bind authentication. The return value carries no application roles or permissions.
- In a real architecture, handle duplicate matching entries for the same username, LDAP service errors, and access limits. This example does not implement full Spring Security authentication by itself.
- Do not read `userPassword` into the application to compare hashes manually when the LDAP server provides an appropriate bind authentication mechanism.

**Note:** Never write an HTTP controller that treats "`verify(...)` returned true" as granting access to all APIs. In a web app with Spring Security, integrate this flow into an appropriate authentication provider/manager to produce a valid `Authentication` and enforce authorization on protected endpoints.

## 8. Spring LDAP Example: Deriving Permissions from Groups

After authenticating the user, the application can query LDAP groups to derive permissions. A common OpenLDAP pattern is a `groupOfNames` group with `member` attributes pointing to member DNs:

~~~ldif
dn: cn=report-readers,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: report-readers
member: uid=lan,ou=people,dc=example,dc=org
~~~

Suppose the organization defines: members of the **exact group** `cn=report-readers,ou=groups,dc=example,dc=org` receive the `REPORT_READ` authority. Do not let arbitrary similarly named groups or client-supplied group strings grant permissions.

One way to look up membership with `LdapTemplate`:

~~~java
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.stereotype.Service;

@Service
public class LdapReportGroupLookup {

    private final LdapTemplate ldapTemplate;

    public LdapReportGroupLookup(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    // authenticatedUserDn must come from a verified LDAP lookup,
    // never taken verbatim from a client-submitted request.
    public boolean belongsToReportReaders(String authenticatedUserDn) {
        if (authenticatedUserDn == null || authenticatedUserDn.isBlank()) {
            return false;
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("cn=report-readers,ou=groups")
                .searchScope(SearchScope.OBJECT)
                .attributes("cn")
                .where("objectClass").is("groupOfNames")
                .and("member").is(authenticatedUserDn);

        return !ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs ->
                        attrs.get("cn").get().toString()
        ).isEmpty();
    }
}
~~~

**Conditions for using this example safely:**

1. `authenticatedUserDn` must come from a trusted lookup after authenticating the corresponding account; never accept an arbitrary DN sent by the browser.
2. The search targets **one statically configured group DN** with `OBJECT` scope. This is an example for `REPORT_READ`, not a full system-wide group resolver.
3. The filter matches `member` against the resolved DN based on the `groupOfNames` representation; do not assume every LDAP server uses the same structure.
4. The service account must have ACLs permitting search/read on the required group data. If permissions are missing or LDAP fails, never grant permissions by default.
5. Returning `true` is **an input to authority mapping**; this method itself does not create a `GrantedAuthority`, `SecurityContext`, or HTTP session.

Other systems may use `groupOfUniqueNames/uniqueMember`, the `memberOf` attribute, nested groups, or server-specific mechanisms like Active Directory. Check schema, matching rules, group synchronization, and nested-membership resolution before deploying to production. If valid mapping cannot be determined, the application should **deny the corresponding permission** until reliable facts are available.

### 8.1. Rules for Mapping Groups to Authorities

| Verified LDAP Group | Spring Security Authority | Application Permission |
|---|---|---|
| `cn=report-readers,ou=groups,dc=example,dc=org` | `REPORT_READ` | View authorized reports |
| `cn=directory-support,ou=groups,dc=example,dc=org` | `USER_SUPPORT` | Scoped account support features |
| Not in any declared group | No LDAP-derived privileges added | Only default permissions if policy allows |

This is solely an **illustrative application-defined mapping**. Never turn arbitrary `cn` values from the directory into admin roles or trust client-supplied group strings. Maintain a controlled mapping allowlist and enforce actual resource permissions.

## 9. Where Does Spring Security Enforce Authorization?

Spring Security can intercept requests in the HTTP filter chain, at service/controller methods, or both. The following example **assumes** authentication is properly integrated and the current principal holds authorities from a trusted source.

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class ReportService {

    @PreAuthorize("hasAuthority('REPORT_READ')")
    public String readReport() {
        return "Report data"; // Illustrative only, no real data.
    }
}
~~~

For `@PreAuthorize` to work, enable method security—for example, with `@EnableMethodSecurity` in Spring Security:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
~~~

**Key design point:** Spring Security must receive a valid `Authentication` containing the `REPORT_READ` authority from a verified LDAP integration mechanism. `LdapCredentialVerifier.verify(...)` and `LdapReportGroupLookup.belongsToReportReaders(...)` are only functional building blocks; they do not automatically construct an `Authentication` for Spring Security. In applications using Spring Security LDAP, consider the version-appropriate LDAP authenticator and authorities populator, or a thoroughly tested custom integration.

When a **resource ownership** policy is required, checking a general role alone is not enough:

~~~java
// Describes the business rule, not the full implementation.
// Users with PROFILE_READ may only view profiles they own;
// users with USER_SUPPORT must be scope-limited per policy.
boolean mayReadProfile =
        authorities.contains("PROFILE_READ")
        && principalUserId.equals(requestedProfileOwnerId);
~~~

In practice, perform checks against the actual resource object and ownership data from a **trusted backend source**. Avoid comparing two strings both taken from the request and mistaking that for authorization.

## 10. Common Misconceptions

### 10.1. "Binding with the right password grants admin privileges"

**False.** Binding only authenticates identity. If the application has an administrative role, that role must be granted based on policy and trusted authorization data. LDAP letting `uid=lan` bind says nothing about `USER_ADMIN` privileges inside the application.

### 10.2. "If the LDAP service account can modify entries, the user can too"

**False.** The backend may use a privileged service account to carry out legitimate requests. The LDAP server checks the service account's ACLs, while the backend **must independently verify** whether the user calling the API is allowed to request that operation. Narrow service account privileges and avoid using a directory-wide administrator account for routine business operations.

### 10.3. "Seeing `memberOf` means the user is authenticated"

**False.** Reading a group attribute only reveals metadata about an entry. Nothing about `memberOf` proves the caller owns the account. Authenticate first and strictly link the authenticated identity to the entry queried for groups.

### 10.4. "No groups found definitely means the user has no groups"

Not necessarily. The search might have been blocked by ACLs, a wrong scope, a different schema, or unexpanded nested groups. The application must **deny permissions** when reliable evidence is missing, while distinguishing "not a group member" from "query/permission error" in logs and monitoring.

### 10.5. "Checking roles at login is always sufficient"

Not always. Membership and policies can change after a session/token is issued. Permissions stored in a session or JWT can become **stale** until the session expires or authorities refresh. For sensitive systems, consider short TTLs, revocation mechanisms, authority refresh, or extra checks before critical operations.

### 10.6. "LDAP ACLs completely replace application security"

No. LDAP ACLs only protect **actual LDAP operations sent to the server**, based on the connection's identity. The application may also manage SQL data, caches, files, other APIs, and complex business rules; those resources need their own authorization policies.

## 11. Security Principles to Apply

1. **Keep authentication and authorization decisions independent.** Without an authenticated identity, do not grant login-required access; when authenticated but lacking privileges, still deny the action.
2. **Use user bind to verify LDAP credentials.** Never treat an LDAP search result or service bind as end-user authentication.
3. **Use LDAP filter builders when searching for users/groups.** Never concatenate request input directly into filters; use `LdapQueryBuilder`/`EqualsFilter` and constrain base/scope.
4. **Keep identities consistent.** Username, DN, principal, and group mappings must refer to the exact same unique account, avoiding confusion across OUs or domains.
5. **Restrict service account permissions.** Grant only necessary search/read access; never abuse an LDAP admin account for routine endpoints.
6. **Enforce authorization on the backend.** Check permissions at the API/service level and on actual resources; never treat a hidden frontend button as access control.
7. **Apply fail-closed behavior.** When authorization data is missing, group lookup fails, or results are ambiguous, never grant privileges automatically.
8. **Protect connections and credentials.** Use HTTPS on the client side; use LDAPS/StartTLS with certificate verification between Spring and LDAP; reject empty passwords before binding.
9. **Control authority lifecycle.** Define when authorities are loaded, when they refresh, and how active sessions/tokens behave when group membership changes.
10. **Log appropriately.** Monitor authentication failures, access denials, and directory errors separately; never log passwords, tokens, hashes, or unnecessary sensitive data.

## 12. Practice: Separating the Two Steps

Suppose the test directory contains:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan       (correct password, member of report-readers)
│   └── uid=minh      (correct password, not a member of report-readers)
└── ou=groups
    └── cn=report-readers
~~~

The application exposes `GET /api/reports` requiring `REPORT_READ` and `GET /api/me` for logged-in users.

**Step 1 — Authentication:** attempt user bind as `uid=lan` with correct and incorrect passwords. Ensure only valid credentials count as successful authentication.

**Step 2 — Authority mapping:** only after successful authentication, read groups for the resolved DN. Map the exact `report-readers` group to `REPORT_READ`.

**Step 3 — Authorization checks:** have Lan call `/api/reports` and have Minh call the same API. Both can log in successfully, yet only Lan can access reports in the test dataset described.

**Step 4 — Resource-level checks:** attempt to read another person's profile while logged in. Verify ownership or support-permission checks for that resource.

### 12.1. Test Matrix

| Scenario | Authentication | Expected Authorization / Outcome |
|---|---|---|
| No valid session/token calling protected API | Failed / absent | Denied; typically HTTP `401` |
| Lan enters wrong password | Failed | No session/roles issued for Lan's account |
| Lan enters right password, in `report-readers` | Succeeded | Receives `REPORT_READ` per mapping; allowed to view report if other policies pass |
| Minh enters right password, not in group | Succeeded | Denied report access, typically `403` |
| Lan enters right password, tries to read another user's resource | Succeeded | Denied if lacking permission on that object |
| Client injects `X-Role: ADMIN` header | Does not alter authentication proof | Ignores self-asserted role; never grants privileges |
| LDAP service bind succeeds, user bind fails | User failed | No permissions granted even though service account found entry |
| Group search denied by ACL or LDAP offline | Possibly authenticated | Never grant permissions based on unverified groups; record incident |
| Two LDAP entries share `uid` | Ambiguous identity | Never pick an arbitrary entry to grant permissions |
| Empty password | Blocked before bind | No session created |
| Group membership revoked while session is active | Credentials may still be valid | Permissions updated per designed refresh/revocation mechanism |
| Calling an API unprotected by annotations/filters | Possibly authenticated | Must enforce additional permission checks; test catches the gap |

In Spring Security tests, include test cases for **unauthenticated users**, **authenticated users lacking authority**, and **users with authority who do not own the resource**. Depending on your security configuration, use appropriate HTTP integration or method-security tests; you do not need a live LDAP connection to test all authorization rules if reliable mock principals and authorities are used in tests.

### 12.2. Self-Check Questions

1. If `LdapTemplate.authenticate(...)` returns `true`, is the user immediately permitted to call `POST /api/users`?
2. Which identity do the LDAP server's ACLs evaluate when `LdapTemplate` uses `svc-ldap-reader` to search?
3. If user bind fails, yet search sees the entry belongs to `report-readers`, should `REPORT_READ` be granted?
4. Two users both bind successfully, yet only one belongs to `report-readers`. Why do their outcomes differ when opening reports?
5. Why isn't `@PreAuthorize("hasAuthority('REPORT_READ')")` guaranteed to prevent reading another user's data by mistake?
6. What can happen when a user is removed from a group while a token carrying the old role has not expired?

**Answer hints:** (1) No; specific authorization is required. (2) ACLs evaluate the service DN bound on the connection. (3) No; the user is not authenticated. (4) They differ in mapped authorities. (5) Resource and ownership checks are needed in addition to roles. (6) Old permissions may remain active per TTL/refresh policy and require an appropriate revocation mechanism.

## Conclusion

**Authentication** in Spring LDAP typically verifies identity via **user bind** after resolving a DN, whereas **authorization** determines which actions and resources that identity is allowed to access. The LDAP server enforces ACLs on LDAP operations according to the bound connection identity, while the **Spring application and Spring Security** must enforce end-user API and business-level permissions. A sound design separates service bind, user bind, group/authority mapping, and per-resource access checks; a successful login never automatically confers privileges.
