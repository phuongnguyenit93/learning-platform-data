# Integrating Spring LDAP with Spring Security LDAP

Spring applications often need to perform two tasks related to LDAP: **working with directory data** (looking up DNs, reading attributes, manipulating entries) and **authenticating users to protect HTTP endpoints**. Two libraries address different parts of the problem:

- **Spring LDAP** provides `ContextSource`, `LdapTemplate`, `LdapClient`, and APIs for querying or manipulating LDAP.
- **Spring Security LDAP** integrates LDAP authentication into **Spring Security**'s security processing chain, turning an LDAP bind result into an `Authentication` that flows through access-control enforcement.

For example, Lan logs into an internal portal using `uid=lan` and her LDAP password. The backend needs to look up Lan's DN, have LDAP verify her password, and then load the `ROLE_REPORT_READERS` authority if Lan belongs to the group permitted to view reports. Finally, when Lan calls `GET /reports/monthly`, Spring Security must check Lan's identity and permissions. Calling `LdapTemplate.authenticate(...)` returning `true` by itself does not accomplish this entire chain.

This lesson belongs to the **Authentication** chapter of the **SPRING_LDAP** module. It covers integration architecture, practical Spring Boot configuration, using `LdapBindAuthenticationManagerFactory`, loading authorities from LDAP groups, error handling, TLS, and testing strategies. The Java examples use `SecurityFilterChain` and factory configuration supported in modern Spring Security versions; verify API signatures against the exact version used in your project.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the responsibilities of **Spring LDAP** and **Spring Security LDAP** within the same application.
2. Explain the flow: **service bind → DN lookup → user bind → load authorities → protect HTTP requests**.
3. Configure `ContextSource`/`LdapTemplate` using `spring.ldap` properties in Spring Boot.
4. Build an `AuthenticationManager` based on `LdapBindAuthenticationManagerFactory` and wire it into `SecurityFilterChain`.
5. Map LDAP group membership into Spring Security `GrantedAuthority` instances or roles.
6. Recognize when to use bind, when to consider password comparison, and why you should avoid handling passwords manually when unnecessary.
7. Test both **LDAP authentication** and **authorization** properly while avoiding insecure TLS/ACL or session configurations.

## 2. Architecture: How Do the Two Libraries Work Together?

Spring LDAP is the **LDAP access** layer; Spring Security LDAP provides **authentication provider** components that consume those directory connections and metadata.

| Component | Library | Primary Responsibility |
|---|---|---|
| `ContextSource`, `LdapContextSource` | Spring LDAP | Creates LDAP contexts and connections, configures URLs/base/credentials |
| `LdapTemplate` | Spring LDAP | Search, simple bind authentication, CRUD, compare, and entry operations |
| `LdapClient` | Spring LDAP | Fluent API for LDAP operations in supported versions |
| `LdapAuthenticator` | Spring Security LDAP | Contract for verifying LDAP credentials and retrieving user details |
| `BindAuthenticator` | Spring Security LDAP | Authenticates by binding under the user's identity |
| `PasswordComparisonAuthenticator` | Spring Security LDAP | Authenticates via password comparison compatible with server/schema |
| `LdapAuthenticationProvider` | Spring Security LDAP | Coordinates the authenticator with an authorities populator |
| `DefaultLdapAuthoritiesPopulator` | Spring Security LDAP | Queries LDAP groups and converts them to `GrantedAuthority` |
| `AuthenticationManager` | Spring Security | Accepts authentication requests and returns result/authentication exception |
| `SecurityFilterChain` | Spring Security | Authenticates requests and enforces endpoint authorization |

**Key boundary:** `LdapTemplate.authenticate(...)` can return a `boolean`, but it does not automatically place an `Authentication` into the web request's `SecurityContext`. To use Spring Security login and policies consistently, configure a Spring Security authentication provider/manager or write a thoroughly tested equivalent integration.

### 2.1. Overall Flow

~~~mermaid
sequenceDiagram
    actor U as User
    participant F as Spring Security FilterChain
    participant P as LDAP Authentication Provider
    participant L as LDAP Server
    U->>F: Send credentials over HTTPS
    F->>P: Authentication request
    P->>L: Search DN via service bind (if needed)
    L-->>P: User DN
    P->>L: Bind with user DN and password
    alt Bind fails
        L-->>P: Authentication rejected
        P-->>F: AuthenticationException
        F-->>U: Login failed response
    else Bind valid
        L-->>P: Bind succeeded
        P->>L: Look up groups/attributes needed for permissions
        L-->>P: Membership data
        P-->>F: Authentication + authorities
        F->>F: Check endpoint permissions
        F-->>U: Allow or deny access
    end
~~~

In this flow, the DN lookup step can be skipped if every DN can be reliably derived from the username (for instance, all users reside under the same OU with `uid` as the RDN). If users live across multiple OUs or DNs may change, use a **search filter** to find the entry and then bind.

## 3. Preparing Directory, Dependencies, and Configuration

### 3.1. Example LDAP Schema

Assume the test directory uses this structure:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=minh
├── ou=groups
│   └── cn=report_readers
└── ou=system
    └── cn=svc-ldap-reader
~~~

A user entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
sn: Tran
mail: lan@example.org
~~~

A `groupOfNames` group:

~~~ldif
dn: cn=report_readers,ou=groups,dc=example,dc=org
objectClass: groupOfNames
cn: report_readers
member: uid=lan,ou=people,dc=example,dc=org
~~~

Lan belongs to `report_readers`; Minh does not belong to this group. The service account has permission to search users in `ou=people` and groups in `ou=groups`, but has no permission to read passwords or modify entries.

> Names like `uid`, `groupOfNames`, `member`, and the OU structure are **illustrative schema examples only**. In Active Directory, the application may need `userPrincipalName`, `sAMAccountName`, nested groups, and different membership queries. Never copy filters/schemas without checking your actual directory.

### 3.2. Dependencies

For a Maven-based Spring Boot application, declare dependencies matching your Spring Boot/Spring Security versions:

~~~xml
<dependencies>
    <!-- LdapContextSource, LdapTemplate, LDAP data access -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-ldap</artifactId>
    </dependency>

    <!-- AuthenticationManager, SecurityFilterChain, and HTTP security -->
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-security</artifactId>
    </dependency>

    <!-- LDAP authentication provider and LDAP authorities populator -->
    <dependency>
        <groupId>org.springframework.security</groupId>
        <artifactId>spring-security-ldap</artifactId>
    </dependency>
</dependencies>
~~~

Spring LDAP can be brought in via `spring-ldap-core`; the starter above is convenient in Spring Boot because it bundles matching dependencies and auto-configuration. Do not mix incompatible Spring Security LDAP versions with Spring Boot without verifying dependency compatibility.

### 3.3. `application.yml` Configuration

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_SERVICE_DN}
    password: ${LDAP_SERVICE_PASSWORD}
~~~

Where:

- `spring.ldap.urls` points to the LDAP endpoint; the example uses **LDAPS**.
- `spring.ldap.base` sets the common context root for user searches and group lookups.
- `spring.ldap.username` and `spring.ldap.password` are **service account credentials**, not the account entered by a user in a login form.
- With Spring Boot LDAP auto-configuration, an `LdapContextSource` and `LdapTemplate` can be created from this configuration. `LdapBindAuthenticationManagerFactory` consumes the injected context source.

For example, the `LDAP_SERVICE_DN` environment variable contains `cn=svc-ldap-reader,ou=system,dc=example,dc=org`, while `LDAP_SERVICE_PASSWORD` is supplied via a secret manager.

**Security:** Only use encrypted connections with certificate verification. If the directory requires StartTLS, configure an appropriate `DirContextAuthenticationStrategy` instead of assuming an `ldap://` URL is secure. Service account passwords must be scoped and rotated periodically per organizational policy.

## 4. Configuring Spring Security LDAP with Bind Authentication

For LDAP login, the standard mechanism is **bind authentication**. Spring Security provides `LdapBindAuthenticationManagerFactory` to build an `AuthenticationManager` backed by an LDAP context source.

### 4.1. Search User by Filter Then Bind

With the schema above, the application searches for users under `ou=people` by `uid`. At the same time, users belonging to `cn=report_readers,ou=groups` are mapped to the `ROLE_REPORT_READERS` authority.

~~~java
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;

@Configuration
public class LdapAuthenticationConfig {

    @Bean
    public AuthenticationManager ldapAuthenticationManager(
            BaseLdapPathContextSource contextSource) {

        LdapBindAuthenticationManagerFactory factory =
                new LdapBindAuthenticationManagerFactory(contextSource);

        // Search inside ou=people (relative to spring.ldap.base).
        factory.setUserSearchBase("ou=people");
        factory.setUserSearchFilter("(uid={0})");

        DefaultLdapAuthoritiesPopulator groups =
                new DefaultLdapAuthoritiesPopulator(
                        contextSource, "ou=groups");

        // groupOfNames uses member containing the user's full DN.
        groups.setGroupSearchFilter("(member={0})");
        groups.setGroupRoleAttribute("cn");
        groups.setRolePrefix("ROLE_");
        groups.setConvertToUpperCase(true);

        factory.setLdapAuthoritiesPopulator(groups);

        // Only place application-approved roles into SecurityContext.
        Set<String> allowed = Set.of("ROLE_REPORT_READERS", "ROLE_STAFF");
        factory.setAuthoritiesMapper(authorities -> authorities.stream()
                .filter(a -> allowed.contains(a.getAuthority()))
                .toList());

        return factory.createAuthenticationManager();
    }
}
~~~

**How it works:**

1. `BaseLdapPathContextSource` represents the configured LDAP connection. The service account must have ACLs for user and group searches.
2. `setUserSearchBase("ou=people")` restricts user lookups under `ou=people,dc=example,dc=org`.
3. `setUserSearchFilter("(uid={0})")` defines the template filter; `{0}` is the **placeholder for username** substituted by Spring Security LDAP's user search component. Never concatenate user input into filters manually.
4. `BindAuthenticator` uses the found DN and user-submitted credentials to attempt a **user bind**. If LDAP rejects it, authentication fails.
5. `DefaultLdapAuthoritiesPopulator` searches for groups under `ou=groups`, using `(member={0})` where `{0}` is the user's DN; it reads `cn` to form role names.
6. For group `cn=report_readers`, prefix `ROLE_` and uppercasing produce `ROLE_REPORT_READERS`.
7. `setAuthoritiesMapper(...)` retains only roles permitted by the application. This prevents accidental privilege grants if additional groups are added in the directory.
8. `createAuthenticationManager()` produces a manager that Spring Security's HTTP authentication mechanisms can use.

**Two `{0}` placeholders serve different purposes:** in the user search filter it represents the **username**, whereas in `DefaultLdapAuthoritiesPopulator`'s group search filter it represents the **user's full DN**. In group filters, `{1}` may represent the username if supported by the implementation; choose the right form matching your schema.

#### Notes When the Directory Has Complex Data

- A username must **uniquely** identify one entry within the search scope; never pick the first result when multiple entries match.
- Some directories span multiple OUs, multiple domains, or aliases. Design clear filters and identity boundaries.
- Nested groups are not always returned by a direct `member` query; if nested membership is needed, design resolution per your specific server.
- A service account having search permission does not mean it can read `userPassword`; bind authentication does not require reading password hashes.
- `setAuthoritiesMapper(...)` in the example only admits listed roles, but business permissions on specific resources must still be checked at the application layer.

### 4.2. Variant: Direct Bind When DN Is Fixed

If every user definitely has a DN matching `uid=<username>,ou=people,dc=example,dc=org`, you can use:

~~~java
LdapBindAuthenticationManagerFactory factory =
        new LdapBindAuthenticationManagerFactory(contextSource);

factory.setUserDnPatterns("uid={0},ou=people");

AuthenticationManager authenticationManager =
        factory.createAuthenticationManager();
~~~

**Choose an appropriate user lookup strategy** in real configurations: DN pattern bind for fixed structures, or search filter when users can reside in multiple OUs. With DN patterns, let the framework handle special character escaping properly and constrain usernames per policy. Avoid ad-hoc string concatenation of DNs from request input.

## 5. Connecting `AuthenticationManager` to `SecurityFilterChain`

Once an `AuthenticationManager` authenticates via LDAP, Spring Security needs to know how to use it for HTTP requests and which endpoints require permissions.

The example uses **HTTP Basic over HTTPS** for an illustrative/internal API environment. For form-based login or OAuth2, HTTP authentication configuration differs.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class HttpSecurityConfig {

    @Bean
    public SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            AuthenticationManager ldapAuthenticationManager)
            throws Exception {

        http.authenticationManager(ldapAuthenticationManager);

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/health", "/public/**").permitAll()
                .requestMatchers("/reports/**").hasRole("REPORT_READERS")
                .anyRequest().authenticated()
        );

        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
~~~

The example above performs two groups of tasks:

- **Authentication:** HTTP Basic extracts username and password from the request and delegates to the LDAP-bind `AuthenticationManager`; if it fails, the request is not considered authenticated.
- **Authorization:** `/reports/**` requires role `REPORT_READERS`. `hasRole("REPORT_READERS")` corresponds to authority `ROLE_REPORT_READERS`; `/health` and `/public/**` are permitted per the example policy.

HTTP Basic **does not encrypt credentials on its own**, so HTTPS from client to backend is mandatory. With cookie/session-based form login, handle CSRF, session fixation, and logout properly. For JWT-based APIs, build dedicated token issuance and verification components; Spring Security LDAP **does not automatically generate JWTs** just because bind succeeded.

If an application defines multiple `AuthenticationManager` beans or multiple filter chains, explicitly wire the right manager to each chain using qualifiers and consistent configuration; the example assumes a single LDAP manager for the listed endpoints.

## 6. Loading LDAP Groups as Spring Security Authorities

**LDAP groups** are directory structures; **GrantedAuthority** objects are the data Spring Security uses for access decisions. An intentional mapping step is required between the two concepts.

### 6.1. Example: From Group to Role

| Group Entry in LDAP | Membership | Authority in Spring Security | Applied Permission |
|---|---|---|---|
| `cn=report_readers,ou=groups,...` | `member=<Lan's DN>` | `ROLE_REPORT_READERS` | Checked at `/reports/**` |
| `cn=staff,ou=groups,...` | `member=<user's DN>` | `ROLE_STAFF` | Application-defined staff privileges |
| Group not on allowlist | Entry-dependent | No authority created | Prevents automatic privilege escalation |

By default, `DefaultLdapAuthoritiesPopulator` searches membership using a filter matching its configuration; the example changed it to `(member={0})` to fit `groupOfNames`. With `groupOfUniqueNames`, the attribute may be `uniqueMember`. With Active Directory, nested groups/domain identifiers may require a dedicated strategy.

**Do not blindly trust every group name** under an OU as an application role. Know who administers each group, whether users can edit membership themselves, and which groups map to sensitive permissions.

### 6.2. Protecting Business Logic Beyond Roles

`hasRole("REPORT_READERS")` checks a coarse-grained role. In real applications, a user with a report-reading role may still only be allowed to view reports for their own department or non-restricted records. Resource-level conditions must be enforced in the service/domain layer.

Example with method security:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class ReportService {

    @PreAuthorize("hasRole('REPORT_READERS')")
    public String readOverview() {
        return "Summary report";
    }
}
~~~

For the annotation to take effect, enable method security:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
~~~

Using `@PreAuthorize` and `SecurityFilterChain` complements each other: the filter chain guards HTTP entry points, while method security helps protect call paths entering business methods. Never rely solely on hiding buttons on the frontend to protect sensitive functionality.

## 7. When Should You Still Use `LdapTemplate` or `LdapClient` Directly?

Not every LDAP operation goes through an authentication provider. The application can still use `LdapTemplate`, `LdapClient`, or ODM to:

- Look up users by `uid` or email to display directory profiles.
- Read permitted attributes after a user has already been authenticated by Spring Security.
- Read/modify entries for authorized administrative workflows.
- Query groups or account status when your application's authorization logic needs extra details.

Example LDAP lookup service:

~~~java
import java.util.List;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLookupService {

    private final LdapTemplate ldapTemplate;

    public DirectoryLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNames(String username) {
        if (username == null || username.isBlank()) {
            return List.of();
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("cn")
                .where("uid").is(username);

        return ldapTemplate.search(query,
                (AttributesMapper<String>) attrs ->
                        attrs.get("cn").get().toString());
    }
}
~~~

`LdapTemplate.search(...)` uses the configured context source; search rights belong to the **identity actually bound on the connection**, usually the service account. Data returned to API callers must still undergo application-layer authorization checks.

If you only need a boolean LDAP authentication check inside an internal job, Spring LDAP offers `ldapTemplate.authenticate(query, password)`. However, for HTTP logins requiring principals, authorities, exception handling, and sessions, using Spring Security LDAP as the integration layer is much cleaner and more consistent. If you write a custom `AuthenticationProvider`, never simply return `true` or set `SecurityContext` manually in a controller while bypassing the framework's security policies.

## 8. Bind Authentication vs. Password Comparison

Spring Security LDAP supports both approaches, though their semantics and constraints differ:

| Aspect | Bind Authentication | Password Comparison |
|---|---|---|
| Mechanism | Attempts a bind with the user's identity and password | Matches password attribute via LDAP Compare or compares read value, depending on setup |
| Components | `BindAuthenticator` / `LdapBindAuthenticationManagerFactory` | `PasswordComparisonAuthenticator` / password-comparison factory |
| Needs to read password hash? | No | Possibly if comparing in-app; LDAP Compare depends on server/ACLs |
| Server policies | User bind goes through server-enforced authentication checks | Not guaranteed to match user bind across all servers |
| Suitability | Standard choice for typical LDAP applications | Consider only with clear justification, compatible schema, and server support |

Directories may store salted password hashes or forbid reading password attributes. An LDAP Compare does not automatically execute full authentication and account-lockout policies. **Never switch to password comparison merely to avoid permission errors reading passwords**; those errors usually indicate the directory is properly protecting credentials.

## 9. Common Operational and Security Issues

### 9.1. Service Account, User Bind, and Least Privilege

To look up DNs and groups, the backend commonly uses a service account such as `cn=svc-ldap-reader,ou=system,dc=example,dc=org`. This account should:

- Hold search/read rights strictly on the OUs and attributes required for login and group lookup.
- Lack permission to read `userPassword`, modify ACLs, delete entries, or administer the entire directory.
- Have credentials managed in a secret manager, rotated periodically, and separated per environment.
- Be monitored for bind failures or anomalous queries.

User bind uses the **end user's password** so LDAP verifies it. Never overwrite the service account password in configuration with the user's password. Never reuse a user-bound context as the default context across requests; if pooling is enabled, carefully control connection identity and lifecycle.

### 9.2. Protecting TLS on Both Hops

~~~text
Browser --HTTPS--> Spring Backend --LDAPS/StartTLS--> LDAP Server
~~~

Verify the LDAP server certificate using an appropriate truststore/SSL bundle. Never disable hostname verification or downgrade to unencrypted `ldap://` connections when TLS fails. Both HTTP Basic and form login require HTTPS to protect credentials on the client → backend hop.

### 9.3. Errors to Distinguish

| Situation | How to Interpret | Resolution |
|---|---|---|
| Wrong service bind password | Backend cannot search yet | Check service DN/secret; report service error |
| User absent from search scope | Cannot resolve identity | Return neutral authentication failure; verify base/scope if needed |
| Username matches multiple DNs | Ambiguous identity | Reject safely and fix uniqueness policy |
| User bind wrong password | LDAP rejected credentials | Do not issue valid `Authentication`; avoid logging passwords |
| Empty password | May trigger anonymous/unauthenticated bind on some servers | Reject before sending bind |
| Group search lacks ACLs | Authorities may be missing or lookup fails | Do not grant unverified roles; monitor permission errors |
| Group CN mismatches mapping | Generated role differs from endpoint expectation | Check `ROLE_` prefix, casing, and group mapping policy |
| LDAP timeout or TLS error | Unstable infrastructure or configuration | Handle via service-error path; do not treat as wrong password |
| User removed from group while session still holds role | Stale authorization data | Design TTL, refresh, or revocation mechanism |
| User authenticated but lacks role | Authentication succeeded, authorization failed | Return `403` per security config; never elevate privileges for valid login |

Public responses should avoid revealing whether an account exists. Technical logs should distinguish LDAP service errors, user bind failures, and authority-lookup errors using correlation IDs, without logging credentials/secrets or full sensitive entries.

### 9.4. Common Integration Pitfalls

1. **Calling only `ldapTemplate.authenticate(...)` in a controller and storing a `loggedIn=true` flag.** This skips proper integration with `AuthenticationManager`, `SecurityContext`, sessions, and authorities.
2. **Treating a successful service bind as proof that a user logged in.** Service bind only proves the backend is accepted by the server.
3. **Building filters from raw user strings.** Use Spring LDAP's query builder API or Spring Security LDAP placeholders; never accept arbitrary filter clauses from clients.
4. **Forgetting to configure the group filter.** `groupOfNames` usually uses `member`, whereas some default group lookups expect `uniqueMember`; verify against your schema.
5. **Confusing `hasRole` with `hasAuthority`.** `hasRole("REPORT_READERS")` checks for authority `ROLE_REPORT_READERS` under the default role prefix, while `hasAuthority("ROLE_REPORT_READERS")` checks the exact authority string.
6. **Mixing mismatched Spring LDAP / Spring Security releases.** Use consistent dependency management and verify APIs for your application's version.
7. **Granting roles from untrusted group names.** Sensitive roles should pass through a controlled mapping allowlist; never turn every discovered `cn` into a privilege.
8. **Checking authorization only at login.** Resource-specific rights and post-login membership changes must be handled in the authorization policy.

## 10. Integration Testing

Testing can be split into three layers:

| Test Layer | Purpose | How to Execute |
|---|---|---|
| LDAP connectivity and bind | Verify TLS, service bind, user bind | Test directory / embedded LDAP or LDAP container |
| LDAP group mapping | Verify filters, group search rights, role prefix | LDIF dataset with explicit users, groups, and memberships |
| Spring Security authorization | Verify HTTP and method security | `spring-security-test` with mock request/principal or integration tests |

### 10.1. Test Data

Create at least two users:

- `uid=lan`: valid password, member of `cn=report_readers`.
- `uid=minh`: valid password, not a member of that group.

The service account has permission to find both users and query groups, with no permission to read passwords. Ensure the test server allows simple bind over TLS connections; if using an embedded server, configure its dedicated endpoint and trust material properly.

### 10.2. Scenario Matrix

| Case | Authentication | `/reports/**` Endpoint Outcome |
|---|---|---|
| No credentials sent | No authenticated session | Denied, typically `401` with HTTP Basic |
| Lan + wrong password | Failed | Access denied |
| Lan + right password and in `report_readers` | Succeeded, holds `ROLE_REPORT_READERS` | Permitted per policy |
| Minh + right password, not in group | Succeeded, lacks report role | Denied, typically `403` |
| Non-existent username | Cannot find valid DN | Access denied; response does not reveal account existence |
| Username contains `*` or parentheses | Does not alter filter unexpectedly | Cannot access beyond the specifically authenticated identity |
| Empty password | Rejected | Access denied |
| Service account loses search permission | Cannot resolve identity/groups | No roles granted; infrastructure/permission error logged |
| Two users share username in search scope | Ambiguous identity | Never pick an arbitrary DN to grant roles |
| Invalid LDAPS certificate | Cannot connect securely | No downgrade; returns appropriate service error |
| Lan's role revoked after login | Depends on session/token mechanism | Privileges refreshed/revoked per policy |

### 10.3. Key Assertions

- **Credentials are never logged** in application logs, exception handlers, or traces.
- Valid requests produce an `Authentication` with the right principal and properly mapped authorities.
- Failed authentication **never** produces a principal treated as logged in.
- Role mapping **never** grants admin roles from unapproved groups.
- A logged-in user lacking the required role is still denied protected features.
- LDAP connection failures and group lookup errors are distinguished from wrong user passwords in technical logs.
- Users cannot access another person's resources just because the LDAP service account has broader read privileges than the user.

**Scope note:** `@WithMockUser(roles = "REPORT_READERS")` tests verify HTTP/method security authorization, **not that LDAP bind and group lookup actually work**. Add integration tests with a test LDAP server and real fixture data to cover authentication and group resolution.

## 11. Self-Check Exercises

1. Why is `LdapTemplate.authenticate(...)` returning `true` not enough for Spring Security to treat a request as validly logged in?
2. When do you choose `setUserDnPatterns(...)`, and when do you choose `setUserSearchFilter(...)`?
3. In `DefaultLdapAuthoritiesPopulator`, what value substitutes for `{0}` in the `(member={0})` filter?
4. If an LDAP group has `cn=report_readers`, what authority does combining `ROLE_` and `setConvertToUpperCase(true)` produce?
5. Why are `hasRole("REPORT_READERS")` and `hasAuthority("ROLE_REPORT_READERS")` equivalent under the default role prefix configuration?
6. What happens if user bind succeeds, yet the service account cannot search groups?
7. If an admin page is only hidden on the frontend, has Spring Security protected the corresponding API?
8. Why are tests using `@WithMockUser` insufficient to prove the entire Spring Security LDAP integration works?

**Answer hints:** (1) `Authentication`/`SecurityContext` and Spring Security's session/request mechanics are required. (2) DN pattern when DNs are static; search filter when DNs must be looked up. (3) The resolved user DN. (4) `ROLE_REPORT_READERS`. (5) `hasRole` prepends the default role prefix; `hasAuthority` checks the full string. (6) Never grant unverified roles; classify the error and deny access. (7) No; enforcement must happen on the backend. (8) `@WithMockUser` bypasses actual LDAP bind and lookup.

## 12. References

- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): bind authentication, user DN patterns, search filters, and password comparison.
- [Spring Security — `DefaultLdapAuthoritiesPopulator` API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/userdetails/DefaultLdapAuthoritiesPopulator.html): group search base/filter, role prefix, role attribute.
- [Spring Boot — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.ldap): `LdapContextSource`/`LdapTemplate` auto-configuration, properties, and TLS.

## Conclusion

**Spring LDAP** handles directory operations through `ContextSource`, `LdapTemplate`, and other LDAP APIs; **Spring Security LDAP** brings LDAP authentication into `AuthenticationManager` and the Spring Security flow. A typical deployment pattern is **service bind to find DN → user bind to authenticate → load groups as authorities → enforce permissions at HTTP/service layers**. Secure configuration requires certificate-verified TLS, minimal search privileges, unique identifiers, trusted group mappings, and tests that verify authentication and authorization separately.
