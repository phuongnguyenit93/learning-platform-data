# Restricting User Identities When Reading and Writing Directory Data

> **Chapter:** Spring Security  
> **Module:** SPRING_DATA_LDAP — accessing an LDAP directory service through Spring Data LDAP via the repository model and Spring LDAP `LdapTemplate`; mapping hierarchical entries to Java, understanding DNs, `objectClass`, schemas, repository/`LdapTemplate` queries, CRUD, safe filters, connection security, and testing with a directory.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the user's authenticated identity from the bind identity the application uses to connect to LDAP.
2. Explain why a successful Spring Security LDAP bind does not make subsequent `LdapTemplate` queries automatically execute under that user's privileges.
3. Choose among a service account, per-user bind, and delegated/proxy authorization mechanisms.
4. Design least-privilege read/write permissions for each business flow.
5. Protect the application from confused-deputy vulnerabilities when a service account holds broader permissions than the caller.
6. Use Spring Security method authorization to verify user, tenant, resource, and operation before calling LDAP.
7. Keep DNs, filters, attributes, and target OUs within controlled bounds.
8. Handle credentials, connection pooling, async jobs, auditing, and revocation properly.
9. Test access permissions using both the application identity and user identities against a test directory.

## 1. The Problem: The App Authenticates Users, but Under Whose Identity Does It Connect to LDAP?

An employee management application exposes endpoints allowing users to:

- View their own profile;
- Update their own telephone number;
- Search employees in the directory;
- Administer employee data within an assigned scope.

The application uses Spring Security to authenticate via LDAP. After login, code invokes `LdapTemplate` to read and update entries.

A common misconception is: "The user logged in with their DN, so `LdapTemplate` must be operating with that user's LDAP permissions."

This is **not automatically true**.

Picture two separate identities:

- **End-user identity:** the person making the request, represented in Spring Security by `Authentication`.
- **LDAP bind identity:** the identity actually used to open an LDAP context for an operation, e.g., `cn=app-reader,ou=services,...`.

If `LdapTemplate` is configured with a service account, its operations run under that service account. The LDAP server evaluates ACLs against that service account and does not automatically know which HTTP user is behind the request.

## 2. Distinguishing Authentication Identity from LDAP Operation Identity

Typical flow when using Spring Security LDAP bind authentication:

```mermaid
sequenceDiagram
    participant Browser
    participant Security as Spring Security
    participant LDAP as LDAP Directory
    participant App as Application Service
    participant Template as LdapTemplate

    Browser->>Security: Username + password
    Security->>LDAP: Bind as end user
    LDAP-->>Security: Bind accepted
    Security-->>Browser: Authenticated session
    Browser->>App: Request to read/update entry
    App->>Template: LDAP operation
    Template->>LDAP: Bind/open context as configured service account
    LDAP-->>Template: Result according to service-account ACL
    Template-->>App: Entry/result
```

During authentication, Spring Security may use the user DN and password to bind. The context used to authenticate does not by default become the context used for all subsequent operations.

An `LdapTemplate` configured with a `ContextSource` using a dedicated bind DN/password opens contexts under that configured identity. It does not pull `Authentication.getName()` to re-bind, nor does it automatically inherit the end user's ACLs.

| Component | Typical identity | Purpose |
| --- | --- | --- |
| Spring Security authentication | User DN + credentials at login time | Verify the user |
| `SecurityContext` | Principal, authorities, and authentication details | Identify who called the app |
| Read `LdapTemplate` | LDAP read-only service account | Read data within the granted scope |
| Write `LdapTemplate` | Separate LDAP writer service account | Execute changes allowed by the app |
| Delegated user context | User's DN and delegation credentials/tokens | Let the directory enforce per-user ACLs when required |

**Authentication answers "who logged in?". LDAP bind identity answers "under which identity is the directory executing this operation?".** Both questions are related, yet neither replaces the other.

## 3. Spring Security LDAP Bind Does Not Grant a Long-Lived LDAP Session to Requests

With bind authentication, the Spring Security LDAP provider (typically using `BindAuthenticator`) resolves the user DN per search config and attempts a bind with the user's credentials. If the bind succeeds, the user is authenticated. This bind is a credential-verification step; the application does not receive a long-lived `DirContext` to reuse across service calls.

After this step:

- The authentication context has its own lifecycle and is closed/released per the provider's flow.
- `SecurityContext` stores the principal and authorities; it is not an open `DirContext`.
- Credentials are typically erased from `Authentication` after successful login when credential erasure is enabled.
- The application should not read `Authentication.getCredentials()` to recover the password.
- `LdapTemplate` uses its own `ContextSource` for new operations.

Service account configuration example:

```yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: cn=app-reader,ou=services,dc=example,dc=org
    password: "${LDAP_READ_BIND_PASSWORD}"
```

Repositories and `LdapTemplate` instances using the `ContextSource` built from this config access the directory under that service account.

If the application has a separate writer account, configure a distinct `ContextSource`/`LdapTemplate` with separate credentials and narrower write ACLs. Never use one broadly privileged directory admin account for all read and write flows.

### Do Not Pull Passwords from `SecurityContext` for Reuse

Anti-pattern:

```java
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

// Do not do this: credentials may have been erased and should not be reused.
String password = (String) authentication.getCredentials();
```

Never store passwords in sessions, JWTs, caches, or domain objects. Never re-enable retaining credentials solely so `LdapTemplate` can bind as the user after login.

If delegated access is required, design an explicit authentication/delegation flow with bounded lifetime and proper credential protection.

## 4. Choosing an Identity Model per Use Case

No single bind model fits every operation.

| Model | Who does the directory see? | When to use? | What to control |
| --- | --- | --- | --- |
| **Service account** | Application/service principal | Reading directories, syncs, updating app-managed data | Application authorization, narrow ACLs, separate actor auditing |
| **Per-user bind** | The end user themselves | Directory must enforce individual user ACLs | Ephemeral credentials only, never retain contexts, TLS, prevent pool reuse |
| **Delegated/proxy authorization** | Delegated identity via server-supported mechanism | Organization has delegation/SASL/proxy authz infrastructure | Server config, authz identity, auditing, delegation limits |
| **Service account + app policy** | Service account | Most web apps needing controlled business permissions | Check caller permissions before every operation |

### 4.1. Service Account for Application-Managed Data

This is the common choice for web applications:

1. The user logs in and is authenticated.
2. The application reads the subject/authorities from `SecurityContext`.
3. Application policy determines which objects that user may read or write.
4. The LDAP adapter uses a service account to execute the operation within a base/attribute allowlist.
5. Auditing logs both the end-user actor and the technical principal (service account).

The upside is avoiding holding user passwords and managing LDAP access under a stable service identity. The risk is that the service account typically sees more data than any single end user. Therefore, the application must enforce authorization before calling LDAP.

### 4.2. Per-User Bind When Directory ACLs Are Needed

If the directory itself must evaluate permissions per user, the application can open a context using the user's DN and credentials provided in a valid flow.

For example, a user performs a sensitive operation and re-enters their password; the application uses those credentials for that exact operation and then closes the context.

Not every system using OIDC/SAML has the user's LDAP password. An access token cannot automatically be converted into a simple-bind password. If logging in via Kerberos, SASL, or another delegation scheme, use the exact mechanism supported by the directory and identity provider.

### 4.3. Delegated/Proxy Authorization

Some directories support a proxy authorization control or SASL/Kerberos delegation. The client authenticates with an identity permitted to delegate and asks the server to run the operation under another authorization identity.

This capability depends on server support and configuration. For instance, the LDAP Proxy Authorization Control is defined in RFC 4370; you cannot assume every LDAP server supports it or allows every bind identity to use it.

Never simulate delegation by logging a user DN, swapping principals in a Java object, or setting a custom `actingAs` field. The server itself must verify and enforce the authorization identity.

## 5. Rules for Choosing a Service Account vs. User Bind

Answer these questions before implementing:

1. Is this data application-managed or governed by personal rights in the directory?
2. Do directory ACLs require operations to execute under the user's own DN?
3. Do users log in with LDAP passwords, OIDC tokens, Kerberos, or SAML?
4. Is the application permitted to hold credentials long enough to perform the operation?
5. Must delegated identity carry across background jobs or async workflows?
6. If using a service account, can application policy reliably determine the target user/resource?

Selection guidelines:

- Read-only employee directory: service account reading only the target OU and attributes.
- Users updating phone numbers in an app-managed profile: narrow writer service account + subject ownership check.
- Users requiring directory ACLs to govern entry edits directly: per-user bind or directory-approved delegated authorization.
- Nightly sync jobs: dedicated service account for the job; never carry initiating users' passwords into jobs.
- OU administration: separate writer identity, constrained scope and attributes, with approval/auditing.

## 6. Preventing Confused-Deputy Issues When Using a Service Account

A confused-deputy vulnerability happens when the application holds broader LDAP privileges than the caller and unwittingly uses them to carry out a request the caller is not permitted to perform.

Endpoint example:

```http
PATCH /api/directory/users/{subjectId}
{
  "telephoneNumber": "+84-28-5550-1001"
}
```

If the endpoint forwards the DN and attributes from the request straight to an `LdapTemplate` bound with a directory-wide writer service account, a caller can modify entries they do not own.

### Trust Boundary

```mermaid
flowchart TD
    A["HTTP request: subjectId + requested change"] --> B["Authenticate caller"]
    B --> C["Resolve trusted subject / resource"]
    C --> D["Authorize operation + ownership + tenant"]
    D --> E{"Allowed?"}
    E -- No --> F["403 / deny and audit"]
    E -- Yes --> G["Validate writable attributes"]
    G --> H["Build DN inside fixed base"]
    H --> I["LDAP adapter using least-privilege account"]
    I --> J["Directory ACL"]
    J --> K["Result + audit"]
```

Never let the HTTP caller choose:

- The Bind DN or LDAP principal;
- The Base DN or search scope;
- An arbitrary target DN;
- Arbitrary attribute names;
- `objectClass`, operational attributes, or password attributes;
- Whether writing/deleting an entry is allowed;
- The role's tenant/resource scope.

### 6.1. Resolving Targets from a Stable Subject ID

Requests should accept a business identifier such as `employeeNumber`, an internal user ID, or a namespaced subject key. A server-side resolver locates the DN within the permitted base.

Never take `Authentication.getName()` and assume it is always a DN. The principal may be a username, email, OIDC subject, or `UserDetails` object depending on the authentication provider.

To map the current caller to a directory entry, use a trusted resolver grounded in the authenticated principal:

```java
public record UserSubject(
    String sourceSystem,
    String subjectId
) {}

public interface AuthenticatedSubjectResolver {
    UserSubject resolve(Authentication authentication);
}
```

The resolver must define which claim/principal is the stable subject and which issuer/source authenticated it. Never accept a subject ID from the request body as a substitute for caller identity.

### 6.2. Fixing the Base DN and Attribute Allowlist

Write policy example:

```java
import java.util.Set;

public final class PersonWritePolicy {

    private static final Set<String> WRITABLE_ATTRIBUTES =
        Set.of("telephoneNumber", "mobile", "description");

    private PersonWritePolicy() {
    }

    public static void requireWritable(String attribute) {
        if (!WRITABLE_ATTRIBUTES.contains(attribute)) {
            throw new IllegalArgumentException(
                "Attribute is not writable by this application");
        }
    }
}
```

In a real application, the policy may also depend on operation, role, or tenant, yet attribute names must still come from a server-side allowlist. Never take arbitrary attribute names from requests and pass them into `LdapName`/`ModificationItem`.

Never let regular endpoints edit:
- `objectClass`;
- `entryUUID`, `objectGUID`, or operational attributes;
- `member`, `memberOf`, or group memberships unless the use case is explicit group administration;
- `userPassword`, password hashes, or authentication metadata;
- DN/RDN outside dedicated rename/move workflows.

## 7. Authorization Before Calling `LdapTemplate`

Spring Security should check permissions at the service layer, close to data operations. URL rules are helpful but insufficient to protect object-level access.

Enabling method security example:

```java
@Configuration
@EnableMethodSecurity
class SecurityConfiguration {
}
```

A policy service can verify whether the caller is permitted to modify the target subject:

```java
@Component("directoryPolicy")
public class DirectoryPolicy {

    private final AuthenticatedSubjectResolver subjects;
    private final DirectoryOwnershipService ownership;

    public DirectoryPolicy(
            AuthenticatedSubjectResolver subjects,
            DirectoryOwnershipService ownership) {
        this.subjects = subjects;
        this.ownership = ownership;
    }

    public boolean canUpdate(Authentication authentication, String targetId) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }

        UserSubject caller = subjects.resolve(authentication);
        return ownership.isSelf(caller, targetId)
            || ownership.hasDirectoryAdminScope(caller, targetId);
    }
}
```

Enforcing policy on the service:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.LdapOperations;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectoryService {

    private final LdapOperations writer;
    private final PersonDnResolver dnResolver;

    public PersonDirectoryService(
            @Qualifier("personWriteLdapTemplate") LdapOperations writer,
            PersonDnResolver dnResolver) {
        this.writer = writer;
        this.dnResolver = dnResolver;
    }

    @PreAuthorize("@directoryPolicy.canUpdate(authentication, #subjectId)")
    public void updateTelephone(String subjectId, String telephone) {
        Name targetDn = dnResolver.requirePersonDn(subjectId);

        // Attribute is fixed by the method; caller cannot choose the attribute name.
        ModificationItem change = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("telephoneNumber", telephone)
        );

        writer.modifyAttributes(targetDn, new ModificationItem[] { change });
    }
}
```

This illustrative code requires the appropriate JNDI/Spring imports. `PersonDnResolver` must search inside a fixed base DN, return a DN relative to the `ContextSource` base used by `LdapTemplate`, and verify that the DN falls within the application-managed scope.

### Why Is `hasRole` Alone Not Enough?

`hasRole("DIRECTORY_ADMIN")` can prove the caller holds a broad authority, but not that the caller may edit a specific subject, tenant, or OU.

For user-owned data:
- Check self-service ownership using a stable subject ID;
- Check tenant ownership;
- Check whether the admin scope covers the target;
- Check the exact operation;
- Check whether the field is writable;
- Check business status (such as locked or terminated accounts).

Never let a global admin role cross tenant boundaries automatically unless business rules explicitly require it.

## 8. Designing Separate Reader and Writer Identities

An application can declare two `LdapTemplate` beans with distinct permissions.

| Bean | LDAP identity | Example permissions |
| --- | --- | --- |
| `personReadLdapTemplate` | `cn=app-reader,...` | Search/read `uid`, `cn`, `mail`, `telephoneNumber` in `ou=people` |
| `personWriteLdapTemplate` | `cn=app-profile-writer,...` | Replace only `telephoneNumber`/`mobile` within assigned scope |
| `directorySyncLdapTemplate` | `cn=directory-sync,...` | Read attributes needed by sync jobs |
| User-bound context | User DN | Individual ACLs when an operation must run under the end user |

Reader and writer configurations should use separate `ContextSource` instances, separate credentials, and separate ACLs. Never merely rename beans while sharing one broadly privileged bind DN.

Configuration example:

```java
@Bean
LdapContextSource personReadContextSource(DirectoryProperties p) {
    LdapContextSource source = new LdapContextSource();
    source.setUrl(p.url());
    source.setBase(p.baseDn());
    source.setUserDn(p.readerDn());
    source.setPassword(p.readerPassword());
    return source;
}

@Bean
LdapTemplate personReadLdapTemplate(
        @Qualifier("personReadContextSource") ContextSource source) {
    return new LdapTemplate(source);
}
```

Create the writer bean similarly with writer DN/password and a dedicated ACL policy. Never pass reader credentials into the writer bean.

If the application uses Spring Boot auto-configuration, use explicit bean names and `@Qualifier` annotations so repositories and adapters never inject the wrong template accidentally.

## 9. Per-User Bind: Using Credentials Only Within a Narrow Operation

Some use cases require the directory to enforce per-user ACLs. Spring LDAP's `ContextSource` provides `getContext(principal, credentials)` to open a context with the principal/credentials passed for that call. In this example, `fullUserDn` is the full DN used as the bind principal; an empty search base `""` points to the base context configured on `ContextSource`.

Example reading the user's own root entry:

```java
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.core.ContextSource;
import org.springframework.stereotype.Component;

@Component
public class UserBoundDirectoryProbe {

    private final ContextSource userContextSource;

    public UserBoundDirectoryProbe(ContextSource userContextSource) {
        this.userContextSource = userContextSource;
    }

    public void verifyOwnEntryAccess(String fullUserDn, String password)
            throws NamingException {

        DirContext context =
            userContextSource.getContext(fullUserDn, password);

        try {
            SearchControls controls = new SearchControls();
            controls.setSearchScope(SearchControls.OBJECT_SCOPE);
            controls.setReturningAttributes(
                new String[] { "uid", "cn", "mail" }
            );

            NamingEnumeration<SearchResult> results =
                context.search("", "(objectClass=*)", controls);

            try {
                while (results.hasMore()) {
                    SearchResult result = results.next();
                    // Map strictly the allowlisted attributes.
                }
            } finally {
                results.close();
            }
        } finally {
            context.close();
        }
    }
}
```

This is a minimal JNDI example showing bind identity. In production applications:

- `fullUserDn` must be resolved from an authenticated identity or trusted directory lookup; never accept an arbitrary DN from callers.
- The password must be re-supplied through an appropriate security flow; never extract it from a JWT or keep it in `SecurityContext`.
- Perform only the needed operation and close `DirContext` immediately.
- Never store the context in singleton fields, sessions, caches, or async tasks.
- Never share a context between two users.
- Use LDAPS/StartTLS and verify certificates/hostnames.
- Handle bind failures, account lockouts, and throttling appropriately.

A user-bound context can perform only operations permitted to that user by directory ACLs. Application authorization must still enforce business rules; directory ACLs do not replace application tenant/resource policies.

### When Should You Not Re-Bind as the User?

- The app logs in via OIDC access tokens and lacks the user's LDAP password;
- The authentication provider erased credentials after login;
- The operation executes in a background job after the HTTP request finishes;
- The directory forbids simple bind or user bind under the current mechanism;
- The system needs a stable service principal for auditing and access control.

In those scenarios, use a service account with application policies or directory-supported delegated authentication.

## 10. Connection Pooling and Identity Mixing Risks

Connection pooling reduces connection-opening overhead, but identity boundaries must stay intact.

- A pool for a service account is safe if every context in the pool uses the exact same principal and security configuration.
- Never reuse a context bound as user A to serve user B.
- Never place user-specific principals/credentials into a shared pool without verified identity partitioning.
- Never store a `DirContext` in a singleton or thread-local spanning requests.
- When rotating secrets, refresh or drain pooled connections holding old credentials.
- Configure pool health and validation; idle connections may be closed by the server.

When per-user bind is necessary, creating a context for a short operation/session and closing it immediately is usually simpler and safer than attempting a multi-identity pool.

## 11. Reading and Writing Under Application Permissions

### 11.1. Self-Service Read

A user may be permitted to view certain fields of their own profile. Flow:

1. Resolve the current subject from `Authentication`;
2. Resolve the DN from a stable subject ID;
3. Verify the target is the caller or falls within a delegated scope;
4. Use the reader account to fetch only required attributes;
5. Map into a DTO containing no sensitive fields.

Never return the raw LDAP entry in API responses. Use a projection with allowlisted fields:

```java
public record PersonProfileView(
    String displayName,
    String email,
    String telephoneNumber
) {}
```

Never include `userPassword`, internal group memberships, operational attributes, or sensitive metadata in DTOs simply because the LDAP search returned them.

### 11.2. Self-Service Write

A user may edit only specific attributes, such as `telephoneNumber`.

Flow:

1. Authenticate the caller;
2. Compare the caller's stable subject ID against the target;
3. Validate the value against domain rules;
4. Select the fixed target DN within the base OU;
5. Select the fixed attribute name from an allowlist;
6. Invoke the writer account whose ACL permits editing only that attribute;
7. Audit actor, target, operation, and outcome.

`ModificationItem` example:

```java
ModificationItem change = new ModificationItem(
    DirContext.REPLACE_ATTRIBUTE,
    new BasicAttribute("telephoneNumber", normalizedTelephone)
);

writer.modifyAttributes(targetDn, new ModificationItem[] { change });
```

Never use `REPLACE_ATTRIBUTE` on attributes the application does not own. Never let callers pass arbitrary `ModificationItem[]` arrays.

### 11.3. Admin Write

Admin writes need additional policies:
- Admin role granted via an owned allowlist mapping;
- Target resides in an OU/tenant managed by that admin;
- Operation matches a specific permission;
- Attribute is in the write allowlist;
- Auditing and potentially approval workflows;
- Deleting entries or changing DNs must be separate workflows.

In many systems, disabling an account or marking it inactive is safer than physical deletion. Disabling must follow the directory server's schema and policies.

## 12. LDAP Filters and DNs: Keep Callers from Controlling Queries

When a service account has broad search permissions, filter injection can expose far more entries than intended.

Never concatenate strings:

```java
// Do not do this: input can alter the LDAP filter structure.
String filter = "(&(objectClass=inetOrgPerson)(uid=" + userInput + "))";
```

Use the query builder:

```java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

import org.springframework.ldap.core.LdapQuery;
import org.springframework.ldap.query.SearchScope;

LdapQuery query = query()
    .base("ou=people")
    .searchScope(SearchScope.SUBTREE)
    .where("objectClass").is("inetOrgPerson")
    .and("uid").is(userInput);
```

`LdapQueryBuilder` encodes filter assertion values. Attribute names and base DNs should still be application-controlled constants/allowlists.

DN escaping and LDAP filter escaping are two different syntaxes. Never use `LdapNameBuilder` to escape filter values, and never use a filter encoder to build DNs.

Never accept a target DN straight from a URL path unless callers are explicitly permitted to pick arbitrarily. Prefer accepting a business subject ID and resolving the DN inside the adapter.

## 13. Async Jobs and Request Context

A background job may run after the HTTP request has ended. `SecurityContext` is not a place to store LDAP credentials for jobs.

When enqueueing work:

- Record the actor subject ID, source system, and correlation ID;
- Record the approved target resource and operation;
- Never enqueue passwords, access tokens, or `DirContext` objects;
- Run the job under a dedicated technical service account;
- Have the job re-check policies if permissions could change between enqueue and execution;
- Audit both the requester and the technical executor.

Never assume thread pools automatically carry the right `SecurityContext`. If security context propagation is needed, use explicit propagation carrying only necessary metadata. For long-running jobs, re-authorize against current policy or a signed/recorded approval snapshot per business design.

## 14. Auditing: Record Both the Actor and the Technical Principal

When `person-profile-writer` updates Linh's entry, the directory server may see only the writer account. The application needs supplemental auditing to answer who requested the change.

An audit event can include:

| Field | Example | Meaning |
| --- | --- | --- |
| `actor_subject` | `CORP_LDAP:EMP-1001` | End user who called the app |
| `technical_principal` | `cn=app-profile-writer,...` | LDAP bind identity executing the operation |
| `operation` | `REPLACE telephoneNumber` | Action performed |
| `target_subject` | `CORP_LDAP:EMP-1002` | Affected target |
| `target_dn_ref` | Masked DN or internal reference | Traces target without leaking unnecessary data |
| `authorization_decision` | `ALLOW` | Policy result |
| `correlation_id` | UUID | Links logs across services |
| `timestamp` | UTC timestamp | Event time |
| `result` | `SUCCESS` / `DENIED` / `FAILED` | Outcome |

Never log passwords, bind credentials, tokens, raw user attributes, or full LDAP entries. Audit logs should be tamper-resistant with a defined retention policy.

## 15. Common Issues and Fixes

| Symptom | Cause | How to fix |
| --- | --- | --- |
| User logs in successfully, yet `LdapTemplate` reads using a service account | `ContextSource` configured with service DN | Expected behavior; add app authorization or use intentional delegated identity |
| User has LDAP rights, yet app gets `insufficientAccessRights` | App is binding with a different service account | Check actual bind identity; decide between service-account ACL or user bind |
| App reads entries the user shouldn't see | Broad service account permissions, missing object-level authz | Enforce subject ownership/tenant checks before LDAP calls |
| `Authentication.getCredentials()` is null | Credentials erased after authentication | Do not rely on passwords post-login; use service account or delegation |
| Request modifies another person's DN | Target DN taken directly from caller | Resolve target from stable ID and authorize before operating |
| Valid role still edits sensitive attributes | Overly broad writer ACL or missing field allowlist | Restrict LDAP ACLs and application writable attributes |
| User A sees User B's data after prior request | Context/pool wrongly shared across identities | Never share user-bound contexts; use verified pool isolation |
| Background job runs without `SecurityContext` | Request thread ended or context not propagated | Pass actor ID/correlation ID, re-authorize, use job service identity |
| Filter returns too many entries | Raw filter concatenation or overly broad base | Use query builder, fixed base/scope, and result limits |
| Writer account can delete an entire OU | ACL broader than the use case | Create narrow writer account/ACL and separate delete workflows |
| Secret rotated, yet LDAP ops still use old secret | Pooled contexts or beans not refreshed | Drain pools/roll out config and check credential version |
| Directory audit shows only the app account | Operation ran under service identity | Emit app audits recording both actor and technical principal |

## 16. Security Test Matrix

Use a test directory with dedicated accounts: reader, profile-writer, user A, user B, and directory admin. Never test write/delete permissions in production.

| Test | Setup | Expected outcome |
| --- | --- | --- |
| **T1 — End-user authentication** | User A binds with valid credentials | Spring Security authenticates A |
| **T2 — Service account identity** | `LdapTemplate` uses reader DN | Directory sees reader principal |
| **T3 — Authentication does not delegate** | User A logs in, then calls `LdapTemplate` | Operation still runs under configured service account |
| **T4 — Self read** | A reads A's profile | Returns only permitted fields |
| **T5 — Cross-user read** | A requests B's profile | Denied without delegated/admin scope |
| **T6 — Self update** | A updates A's telephone | Writer edits only allowlisted attribute |
| **T7 — Cross-user update** | A updates B's telephone | Denied before LDAP operation |
| **T8 — Forbidden attribute** | Caller requests `userPassword` or `member` | Request rejected |
| **T9 — Target DN tampering** | Caller sends DN of executive OU | Server-side resolver ignores arbitrary DN |
| **T10 — Filter injection** | UID contains LDAP filter metacharacters | Query builder encodes value; results not expanded |
| **T11 — User-bound bind** | A supplies credentials via valid flow | Directory applies A's ACL; context closed |
| **T12 — Wrong user credentials** | A's password is wrong | Bind fails; never falls back to service account on A's behalf |
| **T13 — Credentials erased** | Authentication completed | Code never reads/reuses `Authentication.getCredentials()` |
| **T14 — Pool isolation** | Two users bind sequentially | No mis-used context/identity across users |
| **T15 — Async operation** | Job runs after request | Job uses separate service identity and audits actor |
| **T16 — Tenant boundary** | Tenant A admin edits tenant B entry | Denied |
| **T17 — Writer ACL** | Writer tries modifying/deleting out-of-scope OU | Directory rejects |
| **T18 — Audit attribution** | Service account updates on user's behalf | Audit records both actor and technical principal |
| **T19 — Secret rotation** | Reader/writer credentials rotated | Old pools/contexts drained; operations use new secret |
| **T20 — LDAP unavailable** | Directory times out | Never reports update succeeded; never bypasses authorization errors |

Beyond mocked services, write integration tests verifying actual bind DNs. Mocking `LdapOperations` cannot prove whether the server sees a user identity or a service identity.

## 17. Implementation Checklist

- [ ] Distinguished `Authentication` principal from LDAP bind principal.
- [ ] Identified which `ContextSource` backs each `LdapTemplate`.
- [ ] Never assumed bind authentication creates a reusable post-login LDAP session.
- [ ] Never retrieved passwords from `Authentication.getCredentials()` after authentication.
- [ ] Reader and writer service accounts have least-privilege rights and separate credentials.
- [ ] Application authorization checks subject, target, tenant, and operation before LDAP calls.
- [ ] Target DNs are resolved from stable subject IDs within a fixed base DN.
- [ ] Writable attributes are allowlisted; sensitive/operational fields are forbidden.
- [ ] Queries use `LdapQueryBuilder` or standard filter encoding.
- [ ] User-bound contexts live only for the narrow operation and are always closed.
- [ ] User-bound `DirContext` instances are never shared across requests/users/threads.
- [ ] Delegated/proxy authorization is used only when server-supported and policy-approved.
- [ ] Async jobs use a separate technical identity and audit actor.
- [ ] Audits record actor, technical principal, target, operation, and correlation ID.
- [ ] Caches/pools are refreshed when secrets rotate.
- [ ] Integration tests verify real identities and ACLs.
- [ ] Processes exist to revoke, disable, and review writer permissions.

## 18. Self-Assessment Questions

**Question 1.** A user binds to LDAP successfully at login. Under which identity will an `LdapTemplate` configured with a service account run operations?  
**Answer:** The service account configured in `LdapTemplate`'s `ContextSource`. The authentication context does not automatically become the LDAP context for subsequent operations.

**Question 2.** Why shouldn't you read `Authentication.getCredentials()` to re-bind after login?  
**Answer:** Credentials may have been erased, and passwords should not be retained or reused. Use a service account or a purpose-built delegation flow.

**Question 3.** If a service account can read every user entry, may the application let callers read any DN?  
**Answer:** No. Check subject ownership, tenant/resource scope, and permissions before calling LDAP; otherwise the application becomes a confused deputy.

**Question 4.** When should you bind as the user?  
**Answer:** When directory ACLs must apply directly to the user and the application holds valid credentials or delegation inside a controlled operation.

**Question 5.** Can an OIDC access token be used as the password for an LDAP simple bind?  
**Answer:** Not by default. A token works only if the directory supports and is configured for a matching token/SASL mechanism; never treat an OIDC token as an LDAP password.

**Question 6.** Why must reader and writer service accounts be separated?  
**Answer:** To limit blast radius and grant write permissions solely to the necessary operations and attributes.

**Question 7.** Why must you never accept a target DN directly from an HTTP request?  
**Answer:** Callers could substitute a DN targeting an out-of-scope entry. Resolve DNs from stable subject IDs and server-side policies.

**Question 8.** Directory logs record only the writer service account. How do you know who requested a change?  
**Answer:** Application audits must record the end-user actor alongside the technical principal, target, operation, timestamp, and correlation ID.

## References

- [Spring LDAP — ContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/ContextSource.html)
- [Spring LDAP — LdapContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/LdapContextSource.html)
- [Spring LDAP — LdapTemplate and LdapOperations](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — SecurityContext](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511.html)
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513.html)
- [RFC 4370 — LDAP Proxied Authorization Control](https://www.rfc-editor.org/rfc/rfc4370.html)
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515.html)
