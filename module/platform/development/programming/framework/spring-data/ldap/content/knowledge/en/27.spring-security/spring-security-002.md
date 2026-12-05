# Configuring the LDAP Authentication Flow in a Spring Security Application

> **Chapter:** Spring Security  
> **Module:** `SPRING_DATA_LDAP` — accessing an LDAP directory service through Spring Data LDAP, mapping hierarchical entries to Java objects, and operating with repositories or `LdapTemplate`.

Many Java applications store users, groups, and departments in an LDAP directory service. **Spring Data LDAP** helps the application search, read, and update those entries; **Spring Security LDAP** helps the application verify login credentials against the directory and convert the result into an identity and access permissions inside the Spring application.

Suppose an HR management application allows users to log in with their `uid` and directory password. When a user submits the login form, Spring Security needs to locate the right entry, verify the password via the LDAP mechanism, determine the granted groups, and then allow or deny access to endpoints. This lesson walks through configuring **LDAP bind authentication** for a Spring Boot application using `SecurityFilterChain`, and explains the alternatives, security boundaries, and how to test it.

## 1. Objectives and Concepts to Distinguish

After this lesson, you will be able to:

1. Describe the path of `username/password` through Spring Security to the LDAP server.
2. Configure `ContextSource`, resolve the user's DN, and authenticate via LDAP bind.
3. Map LDAP groups to `GrantedAuthority` to enforce `hasRole(...)`.
4. Distinguish Spring Security's login service from Spring Data LDAP's repositories/`LdapTemplate`.
5. Protect passwords and transport connections, restrict bind permissions, handle login errors, and run integration tests.

Four key terms:

| Term | Meaning | Example |
|---|---|---|
| **Authentication** | Determine who the user is using credentials | Verify `lan` and password via LDAP bind |
| **Authorization** | Determine what the authenticated identity is allowed to do | Only the `app_admin` group accesses `/admin/**` |
| **LDAP bind** | Operation that establishes an authenticated identity with the directory | Bind with Lan's DN and the password submitted by the user |
| **LDAP search** | Search for entries by base DN, scope, and filter | Search `(uid=lan)` under `ou=people` |

**Successful login does not mean administrative privilege.** A user's password may be accepted by the directory without them belonging to the required group, so access to `/admin/**` must still be blocked.

## 2. The Big Picture: From HTTP Request to LDAP Result

With a traditional form login configuration, the main flow is as follows:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant F as Spring Security FilterChain
    participant A as AuthenticationManager / LDAP provider
    participant D as LDAP directory

    U->>B: Enter username and password
    B->>F: POST /login (HTTPS + CSRF token)
    F->>A: UsernamePasswordAuthenticationToken
    A->>D: Find user entry by DN pattern or search
    D-->>A: User DN
    A->>D: Bind with user DN and password
    alt Bind succeeds
        D-->>A: Valid authentication
        A->>D: Search for groups/roles if configured
        D-->>A: Granted groups
        A-->>F: Authenticated Authentication and authorities
        F-->>B: Session/cookie and post-login redirect
        B->>F: Access /admin
        F-->>B: Allow or 403 based on authorities
    else Bind fails
        D-->>A: LDAP authentication error
        A-->>F: AuthenticationException
        F-->>B: Login failure response
    end
~~~

Roles in this chain:

- `SecurityFilterChain` receives and protects HTTP requests, including form login, CSRF, sessions, and endpoint access control.
- `AuthenticationManager` coordinates the authentication mechanism; here it is configured using `LdapBindAuthenticationManagerFactory`.
- The LDAP authenticator resolves the user's DN and asks the directory to verify credentials via **bind**.
- `LdapAuthoritiesPopulator` can search LDAP groups and convert them into Spring Security authorities.
- `SecurityContext` holds the authenticated `Authentication` for authorization steps to use within the appropriate session/request scope.

In bind authentication, Spring Security **does not need to read `userPassword` or password hashes from LDAP** to perform comparison. The LDAP server is the party verifying login credentials. Even so, the application still receives the password from the HTTP form to pass to the bind mechanism; HTTPS transport, memory protection, and logging policies remain critical.

## 3. Preparing the Illustrative LDAP Model

Suppose the directory has the following tree:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=binh
├── ou=groups
│   ├── cn=app_admin
│   └── cn=app_user
└── ou=system
    └── uid=svc-reader
~~~

Where:

- Users log in with `uid=lan`.
- Lan's entry is located at `uid=lan,ou=people,dc=example,dc=org`.
- Application groups have `objectClass=groupOfNames` and a `member` attribute containing member DNs.
- `uid=svc-reader,ou=system,...` is a **service account** granted permission to search users/groups; this account is not the logging-in user.

Example LDIF for an **isolated test** directory (assuming `dc=example,dc=org` already exists):

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Tran Thi Lan
sn: Tran
userPassword: local-test-only

dn: cn=app_admin,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: app_admin
member: uid=lan,ou=people,dc=example,dc=org
~~~

The password `local-test-only` is strictly dummy test data. Never store production passwords in plaintext in LDIF files, repositories, logs, or configuration files. Production directories may use different password storage mechanisms, account policies, `objectClass` definitions, and group models.

**Role of the schema:** `inetOrgPerson` inherits the mandatory `cn`/`sn` attributes from `person`; `groupOfNames` typically requires at least one `member`. Entries missing MUST attributes or containing disallowed attributes can be rejected by the directory server before the application attempts login.

## 4. Dependencies for the Spring Boot Application

You need Spring Security for HTTP protection, Spring Security LDAP for LDAP authentication, and Spring LDAP/Spring Data LDAP to operate on entries via `LdapTemplate` or repositories.

Maven declaration example, relying on Spring Boot's dependency management for versions:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-ldap</artifactId>
    </dependency>
</dependencies>
~~~

The two layers have distinct responsibilities:

| Component | Responsibility |
|---|---|
| `spring-boot-starter-security` | Filter chain, login handling, authorization, and web protection |
| `spring-security-ldap` | LDAP authenticator/provider, factory, and reading roles from the directory |
| `spring-boot-starter-data-ldap` | LDAP configuration, Spring LDAP, and Spring Data LDAP repositories |
| `LdapRepository`/`LdapTemplate` | Querying/CRUD operations on business entries; does not perform login by default |

The following Java examples use bean-based configuration with `SecurityFilterChain` and `LdapBindAuthenticationManagerFactory`, fitting modern Spring Security versions that provide these APIs. Check the exact Spring Boot/Spring Security/Spring LDAP versions in use, especially when adapting to legacy projects.

## 5. Configuring the LDAP Connection via ContextSource

Example `application.yml` file:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL}
    base: ${LDAP_BASE_DN}
    username: ${LDAP_SERVICE_DN}
    password: ${LDAP_SERVICE_PASSWORD}
~~~

Illustrative environment variables:

~~~text
LDAP_URL=ldaps://directory.example.org:636
LDAP_BASE_DN=dc=example,dc=org
LDAP_SERVICE_DN=uid=svc-reader,ou=system,dc=example,dc=org
LDAP_SERVICE_PASSWORD=<value-from-secret-manager>
~~~

`spring.ldap.urls` selects the LDAP endpoint; `spring.ldap.base` defines the root DN for Spring LDAP's operational context. The account in `spring.ldap.username`/`password` is used for the application's read/search operations that require credentials; it is **not** each logging-in user's password.

When `base=dc=example,dc=org`, a search base `ou=people` in the authentication configuration corresponds to:

~~~text
ou=people,dc=example,dc=org
~~~

Do not repeat `dc=example,dc=org` in a relative base just because the absolute DN includes that suffix. Likewise, the group search base `ou=groups` corresponds to `ou=groups,dc=example,dc=org`.

### Responsibility Boundary of the Service Account

The service account needs sufficient read permissions on the attributes and entries used to **find user DNs and groups**. It does not need directory admin privileges or read access to `userPassword`. Once the entry is found, **bind authentication** uses the user's own credentials for verification.

Exact permission grants depend on the LDAP server's ACLs. In multi-tenant or multi-OU systems, restrict searches to the necessary branches and enforce access checks at both the application and directory layers.

### LDAPS and StartTLS

- `ldaps://` opens a TLS connection from the start, typically on port `636`.
- StartTLS begins on an LDAP connection and upgrades to TLS before sending credentials; the upgrade mechanism must be configured and tested—it does not happen automatically just because the URL uses `ldap://`.
- In production, verify certificates, CA/truststore, and hostnames; do not disable TLS verification to bypass configuration errors.

Because bind sends the user's password to the directory, securing **browser ↔ application** and **application ↔ LDAP server** are two independent requirements.

## 6. Basic Configuration: SecurityFilterChain and LDAP Bind

Below is a complete Java configuration example for a web application using form login. It assumes Spring Boot has created a suitable `BaseLdapPathContextSource` from `spring.ldap.*` and that the service account has read access to `ou=people`/`ou=groups`.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class LdapSecurityConfig {

    @Bean
    AuthenticationManager ldapAuthenticationManager(
            BaseLdapPathContextSource contextSource) {

        DefaultLdapAuthoritiesPopulator groups =
                new DefaultLdapAuthoritiesPopulator(
                        contextSource, "ou=groups");

        groups.setGroupSearchFilter(
                "(&(objectClass=groupOfNames)(member={0}))");
        groups.setGroupRoleAttribute("cn");
        groups.setRolePrefix("ROLE_");
        groups.setConvertToUpperCase(true);

        LdapBindAuthenticationManagerFactory factory =
                new LdapBindAuthenticationManagerFactory(contextSource);

        factory.setUserSearchBase("ou=people");
        factory.setUserSearchFilter(
                "(&(objectClass=inetOrgPerson)(uid={0}))");
        factory.setLdapAuthoritiesPopulator(groups);

        return factory.createAuthenticationManager();
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            AuthenticationManager ldapAuthenticationManager)
            throws Exception {

        http
            .authenticationManager(ldapAuthenticationManager)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/assets/**").permitAll()
                .requestMatchers("/admin/**").hasRole("APP_ADMIN")
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults());

        return http.build();
    }
}
~~~

Key points:

1. `LdapBindAuthenticationManagerFactory` creates an `AuthenticationManager` using LDAP bind.
2. `setUserSearchBase("ou=people")` specifies the branch to search for login entries, relative to the `ContextSource`'s base DN.
3. `setUserSearchFilter(...uid={0}...)` uses the entered username to locate the matching DN; the `{0}` placeholder is handled by Spring Security during the LDAP search.
4. `DefaultLdapAuthoritiesPopulator` searches groups whose `member` equals the user's DN and takes `cn` as the role name.
5. `http.authenticationManager(...)` attaches the LDAP manager to the filter chain protecting HTTP requests.
6. `formLogin(...)` enables the form-based login flow; `authorizeHttpRequests(...)` determines which endpoints can be accessed.

With the group entry `cn=app_admin`, the mapping above produces the `ROLE_APP_ADMIN` authority. Thus `hasRole("APP_ADMIN")` will match if Lan belongs to that group. Do not write `hasRole("ROLE_APP_ADMIN")` with the standard role-prefix configuration: `hasRole` automatically prepends `ROLE_` per Spring Security convention.

**Practical note:** The configuration class above illustrates a single login mechanism for the application. If a project already has multiple `SecurityFilterChain` beans, OAuth2/OIDC, or multiple `AuthenticationProvider` beans, define which chain/manager handles which endpoints. Do not mix providers casually without testing ordering and authentication semantics.

## 7. Resolving the User DN: DN Pattern or LDAP Search?

To attempt a bind with the user's password, Spring Security needs to know the **user's DN**. There are two common approaches.

### Approach A: DN Pattern When the Directory Structure Is Fixed

If all users sit directly under `ou=people` and use `uid` as their RDN:

~~~java
@Bean
AuthenticationManager ldapAuthenticationManager(
        BaseLdapPathContextSource contextSource) {

    LdapBindAuthenticationManagerFactory factory =
            new LdapBindAuthenticationManagerFactory(contextSource);

    factory.setUserDnPatterns("uid={0},ou=people");
    return factory.createAuthenticationManager();
}
~~~

If the username is `lan`, the corresponding DN is:

~~~text
uid=lan,ou=people,dc=example,dc=org
~~~

Benefits: simple and avoids an extra entry-lookup step by `uid` when the DN can be derived directly. Drawbacks: unsuitable if users are spread across multiple OUs or have inconsistent RDNs. The example in this section shows an **alternative** to the configuration in section 6, not a second bean to register alongside it.

### Approach B: Searching for the User with Base and Filter

If users may live at `uid=lan,ou=engineering,ou=people,...` or have a DN attribute different from their login username, use a search step:

~~~java
LdapBindAuthenticationManagerFactory factory =
        new LdapBindAuthenticationManagerFactory(contextSource);

factory.setUserSearchBase("ou=people");
factory.setUserSearchFilter(
        "(&(objectClass=inetOrgPerson)(uid={0}))");
~~~

This works well for trees with multiple sub-branches, with a few caveats:

- The search base must cover the entries allowed to authenticate while avoiding scanning unrelated branches.
- The search filter must match the actual schema/attributes, such as `uid`, `sAMAccountName`, or another server-specific attribute.
- If multiple entries share the same `uid` in different branches, the application must define a user identification policy; do not assume `uid` is globally unique across the directory.
- The service account must have search permission; if the DN is found correctly yet the bind fails, the cause may lie in the password, account status, or server policy.

**Never concatenate filter strings from username input:** avoid patterns like `"(uid=" + username + ")"`. Use Spring Security's search API and placeholders so the framework handles data according to LDAP filter syntax. Keep base DNs in controlled configuration; never let users pass raw DNs to redirect searches into another tenant.

## 8. Loading LDAP Groups as Spring Security Authorities

LDAP can store groups under different classes, such as `groupOfNames`, `groupOfUniqueNames`, or the Active Directory model. Membership attributes also differ:

| Group type | Common attribute | Meaning |
|---|---|---|
| `groupOfNames` | `member` | List of member DNs |
| `groupOfUniqueNames` | `uniqueMember` | List of members per the corresponding syntax |
| Active Directory | Commonly uses `member`/`memberOf` or nested groups | Requires checking implementation and query scope |

The group configuration example from section 6:

~~~java
DefaultLdapAuthoritiesPopulator groups =
        new DefaultLdapAuthoritiesPopulator(
                contextSource, "ou=groups");

groups.setGroupSearchFilter(
        "(&(objectClass=groupOfNames)(member={0}))");
groups.setGroupRoleAttribute("cn");
groups.setRolePrefix("ROLE_");
groups.setConvertToUpperCase(true);
~~~

`{0}` in the group filter represents the **full user DN**, unlike `{0}` in the user search filter which represents the **username**. This is an important distinction when writing custom filters.

Suppose the directory has the entry:

~~~ldif
dn: cn=app_admin,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: app_admin
member: uid=lan,ou=people,dc=example,dc=org
~~~

When Lan logs in, the populator finds the group containing this DN and converts `cn=app_admin` into `ROLE_APP_ADMIN` (according to the prefix and uppercase settings). A request to `/admin/report` is permitted if the user holds the matching authority.

### Important Limitations to Know

- **The group search base differs from the user search base.** User search runs under `ou=people`; group search runs under `ou=groups`.
- Under typical defaults, group search only searches **one level** beneath the group base; enable `groups.setSearchSubtree(true)` if groups reside in sub-OUs and need subtree search.
- **Roles do not appear automatically from a user's objectClass.** The application must configure an authority loading/mapping mechanism.
- **Nested groups** are not traversed completely by `DefaultLdapAuthoritiesPopulator` by default; design a server-appropriate group membership lookup if inherited roles are required.
- When groups or permissions change in LDAP, **active login sessions do not necessarily update immediately**. Define a session refresh, reauthentication, or session revocation strategy for sensitive operations.
- Do not map every organizational group unconditionally into an application role. Scope to application branches/groups or use an explicit, reviewed mapping.

## 9. What Happens to HTTP After a Successful Bind?

With `formLogin(Customizer.withDefaults())`, Spring Security provides a default login page and a login-processing endpoint in the filter chain. Typical flow:

~~~text
GET /admin/dashboard
      |
      | Unauthenticated
      v
Redirect to GET /login
      |
      | Enter username + password + CSRF token
      v
POST /login
      |
      +-- Valid LDAP bind ----> establish Authentication/session
      |                     --> redirect to requested URL
      |
      +-- LDAP bind error ----> handle login failure
~~~

A successful `Authentication` typically holds a principal and a list of `GrantedAuthority` objects. Spring Security uses them during authorization. The application can read the principal via the SecurityContext API or a controller parameter:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class WhoAmIController {

    @GetMapping("/me")
    public String currentUsername(Authentication authentication) {
        return authentication.getName();
    }
}
~~~

This endpoint only demonstrates how to retrieve the **authenticated** identity. Do not treat `authentication.getName()` as a guaranteed DN: its value may be a display username or another format depending on the `UserDetailsContextMapper`. If business logic needs the exact DN, map or retrieve it in a controlled manner.

### Authentication Is Not Authorization

With `.anyRequest().authenticated()`, any user whose bind succeeds can access endpoints that only require login. With `.requestMatchers("/admin/**").hasRole("APP_ADMIN")`, the user also needs the `ROLE_APP_ADMIN` authority.

- **Not logged in:** form login usually redirects to the login page.
- **Wrong password:** authentication fails; triggers the login-failure flow without creating an authenticated session.
- **Logged in but lacking permissions:** access to protected resources is usually denied with HTTP `403`.

When using HTTP Basic or another API authentication scheme, client response status codes may differ. Never confuse authentication errors (credentials) with authorization errors (authorities).

## 10. Spring Data LDAP and Security LDAP Share a Directory for Different Purposes

An application can both authenticate logins via Spring Security LDAP and manage profiles through a repository:

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    Optional<DirectoryPerson> findByUid(String uid);
}
~~~

With an entity mapped using `@Entry`, `@Id`, and `@Attribute`, the repository can look up and update attributes like `cn`, `sn`, and `mail`. However, distinguish the following:

| Activity | Responsible component | Credentials typically used |
|---|---|---|
| Find entry for login | LDAP authenticator/user search | `ContextSource`/service account with search permissions |
| Verify user password | LDAP bind authenticator | User's DN + password just entered |
| Load groups/roles | Authorities populator | `ContextSource` with group read permissions |
| Query or CRUD LDAP entities | `LdapRepository` / `LdapTemplate` | `ContextSource` bind credentials for business operations |
| Check URL/endpoint access | Spring Security authorization | Session `Authentication` and authorities |

**A critical boundary:** calling `personRepository.save(...)` **does not run under the LDAP permissions of the currently logged-in user by default**. The repository normally uses the application's configured context and account. The application must enforce business permissions for the caller, and the directory server must enforce appropriate ACLs on the account used for writes.

For example, Lan has `ROLE_APP_USER` and can view her own profile, but that must not allow her to call an admin endpoint that uses `LdapTemplate` to delete someone else's entry. **LDAP authentication and CRUD authorization are two separate layers.**

## 11. Password Comparison as an Alternative to Bind

Spring Security supports LDAP authentication via **password comparison**, though it is not the option chosen in the main example.

| Criterion | Bind authentication | Password comparison |
|---|---|---|
| Verification method | Attempt bind using user DN and credentials | Compare password via LDAP compare or a read value per configuration |
| Does the app need to read hashes? | No | Possibly, depending on comparison strategy |
| Dependencies | Bind rules and LDAP server policies | Syntax, password storage algorithm, read/compare permissions |
| Default suitability | Most LDAP systems supporting bind login | Only when schema, password storage, and permission model fit |

In Spring Security, the API for this option is `LdapPasswordComparisonAuthenticationManagerFactory`. Never copy examples using `NoOpPasswordEncoder` into production; the algorithm and comparison strategy must match the directory's password policy and required security level.

For systems already providing standard LDAP authentication, **bind authentication** is usually the right starting choice because it lets the directory server verify passwords and enforce its own account policies.

### Active Directory Case

Active Directory may use usernames like `user@corp.example`, `sAMAccountName`, its own group schema, and specific bind policies. Do not mechanically apply `uid={0},ou=people` or the `(uid={0})` filter from the OpenLDAP example. Examine the naming context, login attribute, and options such as `ActiveDirectoryLdapAuthenticationProvider` when fitting a real environment.

## 12. End-to-End Security for the Login Flow

Because the application handles credentials, the LDAP authentication configuration must protect both HTTP and LDAP:

1. **HTTPS between the browser and the application.** Otherwise, usernames and passwords in forms can be exposed before reaching Spring Security.
2. **LDAPS or StartTLS between the application and the directory.** Verify certificates and hostnames, and never allow silent downgrade to an unencrypted connection.
3. **Least-privilege service account.** Grant read/search only on the OUs and attributes needed for authentication and roles; do not use a directory admin account unnecessarily.
4. **Secret injection and rotation.** Store the bind password in a secret manager or deployment platform, avoiding hardcoding in source code and build artifacts.
5. **Never log passwords or tokens.** Even when authentication fails, log only minimal diagnostic data with personal information restricted.
6. **Keep CSRF protection when using form login with sessions/cookies.** `formLogin` relies on Spring Security's default protections; do not disable CSRF to "fix" a `POST /login` error without understanding the root cause.
7. **Limit login attempts.** Apply rate limiting, failure monitoring, and appropriate account lockout policies; avoid creating brute-force vectors or mass account lockouts.
8. **Session management.** Configure cookie policies, timeouts, logout, session revocation when needed, and consider directory permission changes.
9. **Constrain DN and group searches.** Never let users supply arbitrary search bases to escape their assigned OU/tenant scope.
10. **Policy-compliant error handling.** Login responses should not explicitly reveal "username exists but password is wrong" to external callers.

### Do Not Confuse Filter Escaping with DN Escaping

- Filters like `(uid={0})` must handle special characters per **LDAP filter syntax**.
- DNs like `uid=lan,ou=people,...` must handle RDN values per **DN syntax**.
- When the application builds DNs for `LdapTemplate`, use `LdapNameBuilder` or an appropriate API; never concatenate arbitrary values into strings.
- Escaping ensures syntactically valid input; **it does not prove the caller is allowed to search or modify an entry**. Independent authorization is required.

## 13. Error Handling: User Not Found, Wrong Password, Insufficient Permissions

Common symptoms:

| Symptom | Possible cause | How to check |
|---|---|---|
| Login always fails | Wrong `userSearchBase`, mismatched `uid`, or invalid DN pattern | Check effective DN, schema, and test data |
| User exists but cannot be found | Service account lacks search/read permissions | Test search using the service account itself |
| Only some users can log in | Users are in different OUs or have different account policies | Check actual branch, account lock/expiry |
| Right password but bind fails | Wrong credentials, locked account, server requires TLS, or bind policy | Check LDAP server diagnostics and account status |
| Login succeeds but `/admin/**` returns 403 | Missing `ROLE_APP_ADMIN` or wrong group mapping | Check member DN, group base/filter, role prefix |
| Groups not found despite user membership | Group is in a sub-OU, `member` vs `uniqueMember`, ACL, or nested groups | Check schema, scope, and read permissions |
| App starts up but login times out | LDAP server unreachable or lazy connection | Check DNS, firewall, port, timeouts, logs |
| LDAPS connection fails | Untrusted certificate or hostname mismatch | Check CA/truststore, hostname, certificate validity |
| `POST /login` returns 403 before authentication | Missing CSRF token or filter chain misconfiguration | Check form, CSRF, and matchers |
| Form login redirects repeatedly | Session/cookie not persisted or login URL wrongly protected | Check cookies, reverse proxy, permit rules |

Categorizing errors helps avoid a common wrong fix: **disabling CSRF, skipping TLS verification, or granting overly broad bind permissions** just to make login work.

Exceptions and HTTP status codes also depend on form login, Basic, `AuthenticationEntryPoint`/handler configuration, JNDI, and the LDAP server. Log appropriate diagnostics without exposing credentials or confirming account existence to clients.

## 14. Integration Testing with an Isolated LDAP Directory

Unit tests using only a mocked `AuthenticationManager` do not prove that LDAP bind, user search, and group mapping work. Use a test directory or LDAP container with schema, OUs, accounts, and fixtures like those in section 3.

### Essential Test Scenarios

| Scenario | Input | Expected result |
|---|---|---|
| Valid user | `lan` + correct password | `Authentication.isAuthenticated() == true` |
| Wrong password | `lan` + incorrect password | Authentication fails |
| Missing user | Non-existent username | Authentication fails without leaking distinguishing info |
| User with admin group | User's DN is in `member` of `app_admin` | Has `ROLE_APP_ADMIN` |
| Standard user | Bind succeeds, not in admin group | Regular URLs allowed, admin URLs return 403 |
| Wrong search base | User entry outside `ou=people` | User not found within configured scope |
| Wrong group base | Group placed outside `ou=groups` | Corresponding application role is absent |
| Restricted ACL | Service account cannot read groups | Detects missing permission without opening whole directory |
| Bad TLS certificate | Test endpoint uses untrusted cert | Connection fails without disabling verification |
| Server down | Test LDAP server stopped | Login fails gracefully without hanging indefinitely |

### Testing AuthenticationManager Directly

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@ActiveProfiles("test")
class LdapLoginIntegrationTest {

    @Autowired
    AuthenticationManager ldapAuthenticationManager;

    @Test
    void authenticatesUserAndLoadsAdminRole() {
        Authentication result = ldapAuthenticationManager.authenticate(
                UsernamePasswordAuthenticationToken.unauthenticated(
                        "lan", "local-test-only"));

        assertTrue(result.isAuthenticated());
        assertTrue(result.getAuthorities().stream()
                .anyMatch(a ->
                        a.getAuthority().equals("ROLE_APP_ADMIN")));
    }
}
~~~

This example assumes the `test` profile connects to an **isolated directory** with valid fixtures. It exercises the flow from the manager to LDAP and group mapping, though it does not test the `POST /login` path, CSRF/sessions, or HTTP mapping.

To test the HTTP layer, use `MockMvc` with `spring-security-test` or a full HTTP integration test:

- `POST /login` with CSRF token and valid credentials → creates an authenticated session.
- Wrong credentials → triggers login failure without creating a valid authenticated session.
- Session with `ROLE_APP_ADMIN` → can access `/admin/**`.
- Session with only standard permissions → `403` on `/admin/**`.
- Missing CSRF token on a protected form request → rejected per configuration.

**Distinguishing mocks from integration tests:** `@WithMockUser` helps test authorization rules but **skips real LDAP binds**. To ensure authentication configuration is accurate, include at least one test against a test LDAP server and one covering HTTP/authorization.

## 15. Production Operations Checks and Boundaries

When moving an LDAP authentication flow into production, verify both availability and recovery:

~~~mermaid
flowchart TD
    A["Deploy application"] --> B["Verify profile, secrets, LDAP URL, and base DN"]
    B --> C["Verify TLS/certificates and service account permissions"]
    C --> D["Test user lookup, bind with test account, and group loading"]
    D --> E{"Meets criteria?"}
    E -->|No| F["Block release / investigate configuration"]
    E -->|Yes| G["Allow serving traffic"]
    G --> H["Monitor latency, failed binds, timeouts, lockouts"]
~~~

Operational recommendations:

- Separate `dev`, `test`, and `prod` with dedicated profiles and secrets; never run write tests or repeated password attempts against the production directory.
- Configure appropriate connection/read timeouts at the JNDI/provider, network, and reverse-proxy layers; avoid hanging logins when LDAP does not respond.
- Monitor login failure rates and latency, but never log passwords, raw form data, or full LDAP entries.
- Establish procedures for rotating service account passwords, renewing TLS certificates, and restarting connection pools when needed.
- During directory outages, avoid implementing a "fallback login" that accepts unverified credentials. Availability decisions must preserve authentication requirements.
- Plan authorization for groups/roles when permissions change in the directory: understand when authorities are loaded and how to refresh or revoke active sessions.
- Keep `LdapRepository`/`LdapTemplate` CRUD permissions separate from user login status; audit sensitive write operations appropriately.

## 16. Hands-On Exercise

**Scenario:** A Spring Boot application has a `/me` page for all employees and `/admin/report` for the admin group. The directory contains `ou=people` and `ou=groups` under `dc=example,dc=org`.

Complete step by step:

1. Create a test directory with two users `lan` and `binh`; add only Lan's DN to the `cn=app_admin` group.
2. Configure `spring.ldap.urls`, `spring.ldap.base`, and service credentials using test environment variables.
3. Create an `AuthenticationManager` with `LdapBindAuthenticationManagerFactory`, search base `ou=people`, and filter `(uid={0})`.
4. Configure `DefaultLdapAuthoritiesPopulator` to read `groupOfNames` under `ou=groups`, mapping `cn` to roles.
5. Create a `SecurityFilterChain` requiring authentication for `/me` and `hasRole("APP_ADMIN")` for `/admin/**`.
6. Test Lan logging in with the right password and accessing both endpoints. For Binh, `/me` works while `/admin/report` is denied.
7. Test a wrong password, non-existent username, service account without search permissions, and an incorrect group filter.
8. Enable LDAPS or StartTLS in a supporting test environment and verify the connection fails when the certificate is untrusted.
9. Use an `LdapRepository` to read Lan's profile attributes, then explain why the repository credentials are not the password Lan just entered.

**Completion criteria:** Users authenticate via a real LDAP bind; roles are mapped from the proper groups; endpoints enforce authorization; no production passwords exist in source code; failure cases and the distinction between LDAP authentication and LDAP CRUD are verified.

## 17. Summary and References

The LDAP authentication flow with Spring Security consists of: **receive credentials → locate user DN → LDAP bind → load groups/authorities → create Authentication → authorize request**. `SecurityFilterChain` protects HTTP; `LdapBindAuthenticationManagerFactory` configures the directory authentication manager; `DefaultLdapAuthoritiesPopulator` maps LDAP groups to Spring Security authorities.

Within the same application, Spring Data LDAP still handles entry mapping, queries, and CRUD via `LdapRepository` or `LdapTemplate`. Those operations require their own business-level authorization and ACL protections. A secure setup also requires HTTPS, LDAPS/StartTLS, secret management, accurate search bases, restricted bind permissions, and integration testing against an isolated directory.

Official reference documentation:

- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): dependencies, ContextSource, bind authentication, and password comparison.
- [Spring Security — Java Configuration](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html): `SecurityFilterChain`, `HttpSecurity`, and authorization.
- [Spring Security — DefaultLdapAuthoritiesPopulator API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/userdetails/DefaultLdapAuthoritiesPopulator.html): group base/filter, role prefix, and authority mapping.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `ContextSource`, queries, and DN configuration.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): entity mapping and repositories.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Bind and Search operations.
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): LDAP authentication mechanisms and security requirements.
