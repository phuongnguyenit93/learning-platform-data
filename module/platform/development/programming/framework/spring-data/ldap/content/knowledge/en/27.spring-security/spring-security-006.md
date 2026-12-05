# Normalizing Role Names According to Application Policy

In a system using **Spring Security** and **Spring Data LDAP**, group names stored in the directory do not necessarily match the role names the Java application uses for authorization. The directory might use `cn=directory-readers`, `cn=account-admins`, or `cn=group-managers`, while the codebase should only understand consistent authorities such as `ROLE_DIRECTORY_VIEWER`, `ROLE_ACCOUNT_ADMIN`, and `ROLE_GROUP_MANAGER`.

If the application converts every `cn` into `ROLE_ + UPPERCASE(cn)`, a new LDAP group or an unintended group rename can break authorization. Conversely, accidentally accepting a group named `admins` as `ROLE_ADMIN` without an explicit policy can grant broader permissions than expected.

This lesson belongs to the **Spring Security** chapter of the `SPRING_DATA_LDAP` module. It focuses on **role normalization** at the LDAP → Spring Security boundary, separating authentication from authorization, using `DefaultLdapAuthoritiesPopulator`, `GrantedAuthoritiesMapper`, `hasRole`/`hasAuthority`, and testing against real LDAP. Concepts around DNs, `objectClass`, schemas, filters, repositories/`LdapTemplate`, and ACLs are tied to concrete examples.

> **Core principle:** LDAP provides **proof of group membership**; the application decides **which group maps to which permission**. Never let arbitrary group names, client-supplied data, or case differences generate administrative privileges automatically.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between an LDAP group, an application role, a `GrantedAuthority`, a privilege/permission, and an LDAP Bind identity.
2. Explain how `DefaultLdapAuthoritiesPopulator` looks up groups from `groupOfNames.member` and reads role names from `cn`.
3. Distinguish `hasRole("X")` from `hasAuthority("ROLE_X")` under the default `ROLE_` prefix.
4. Normalize names under fixed rules without granting permissions solely from uppercase/prefix transformations.
5. Write an **allowlist-based `GrantedAuthoritiesMapper`**: only approved groups produce authorities.
6. Configure `BindAuthenticator`, `LdapAuthenticationProvider`, `DefaultLdapAuthoritiesPopulator`, and a mapper in Spring Security.
7. Use Spring Security `SecurityFilterChain`, `@EnableMethodSecurity`, and `@PreAuthorize` consistently.
8. Distinguish the HTTP caller's permissions from the ACLs and service account used to manage the directory through Spring Data LDAP.
9. Test both allowed and denied cases: unknown groups, casing changes, duplicate mappings, incomplete group results, and revoked permissions.
10. Recognize the limits of direct group membership, nested groups, `memberOf`, caches/sessions/JWTs, and directory-specific mappings.

## 2. The Problem: LDAP Group Names Are Not the Application's Authorization Contract

Suppose the system has a directory:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   └── uid=mai
├── ou=groups
│   └── ou=app-roles
│       ├── cn=directory-readers
│       ├── cn=account-admins
│       └── cn=group-managers
└── ou=service
    └── cn=svc-security-reader
~~~

User Lan belongs to the directory-reading group:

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

Lan's group:

~~~ldif
dn: cn=directory-readers,ou=app-roles,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: directory-readers
member: uid=lan,ou=people,dc=example,dc=org
~~~

An account administration group:

~~~ldif
dn: cn=account-admins,ou=app-roles,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: account-admins
member: uid=mai,ou=people,dc=example,dc=org
~~~

And a membership management group:

~~~ldif
dn: cn=group-managers,ou=app-roles,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: group-managers
member: uid=minh,ou=people,dc=example,dc=org
~~~

`groupOfNames` requires `cn` and at least one `member` per the LDAP schema. `member` holds the **full DN** of the member. Parent entries `ou=groups` and `ou=app-roles` must exist before creating the groups.

The application needs a consistent policy:

| LDAP group `cn` | Official application authority | Allowed actions |
| --- | --- | --- |
| `directory-readers` | `ROLE_DIRECTORY_VIEWER` | Read approved directory information. |
| `account-admins` | `ROLE_ACCOUNT_ADMIN` | Access authorized account administration workflows. |
| `group-managers` | `ROLE_GROUP_MANAGER` | Manage members of permitted groups. |
| Other or unapproved group names | **Produces no authority** | Never automatically grants new privileges. |

This table is an **application policy**, not a requirement of the LDAP protocol or Spring Security. Another organization may name its groups differently, while keeping the same principle: map only intentionally.

## 3. Five Concepts Not to Conflate

| Concept | Example | Meaning |
| --- | --- | --- |
| LDAP entry | `uid=lan,ou=people,dc=example,dc=org` | User object in the directory. |
| LDAP group | `cn=directory-readers,...` | Group entry storing member DNs. |
| LDAP Bind identity | `uid=lan,...` or `cn=svc-security-reader,...` | Identity of **a single connection** authenticated to LDAP. |
| Application role | `DIRECTORY_VIEWER` | Business role defined by the **application**. |
| Spring Security `GrantedAuthority` | `ROLE_DIRECTORY_VIEWER` | String/permission attached to `Authentication` and used during authorization checks. |

**Authentication** answers: who is the user and can they prove their identity?

**Authorization** answers: what is that user allowed to do inside the application?

**LDAP ACL** answers: what can the connection bound with the active DN Search/Read/Add/Modify/Delete on which entries or attributes?

A user holding `ROLE_ACCOUNT_ADMIN` in Spring Security **does not automatically have permission to modify the LDAP server**. Conversely, a service account with LDAP Modify permission **does not prove** the HTTP caller may invoke administrative APIs.

### LDAP Groups Are Not Auto-Generated `ROLE_*` Authorities

For instance, a group named `cn=finance` might exist for a mailing list, software configuration, or another organizational function. Turning its name into `ROLE_FINANCE` should happen only if the application formally defines that mapping.

Similarly, an LDAP group named `cn=admin` in a general branch **must not** automatically produce `ROLE_ADMIN` in a sensitive application. Restrict both the **group source** and the **accepted group names**.

## 4. Roles of DN, `groupSearchBase`, and `groupSearchFilter`

Spring Security LDAP includes `DefaultLdapAuthoritiesPopulator` to locate groups in which the user is a member.

Suppose the connection has base:

~~~text
ContextSource.base = dc=example,dc=org
~~~

Then:

~~~text
groupSearchBase = ou=app-roles,ou=groups
~~~

is a DN **relative to the ContextSource**. The full search base is:

~~~text
ou=app-roles,ou=groups,dc=example,dc=org
~~~

A typical filter:

~~~text
(&(objectClass=groupOfNames)(member={0}))
~~~

In `DefaultLdapAuthoritiesPopulator`, the placeholders are:

- `{0}` corresponds to the **user's full DN**.
- `{1}` corresponds to the **username**.

For Lan, the membership condition means:

~~~text
(member=uid=lan,ou=people,dc=example,dc=org)
~~~

**Never replace `{0}` with a bare `uid` string** when the group schema is `groupOfNames.member`. `member` stores DNs, not usernames.

### Role Retrieval Diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant User as User
    participant Auth as LdapAuthenticator
    participant Dir as LDAP server
    participant Pop as AuthoritiesPopulator
    participant Map as GrantedAuthoritiesMapper
    participant Sec as Spring Security
    User->>Auth: Log in with username/password
    Auth->>Dir: LDAP Bind with user identity
    Dir-->>Auth: Success or failure
    Auth->>Pop: Authenticated user + DN
    Pop->>Dir: Search groupOfNames where member=DN
    Dir-->>Pop: cn=directory-readers
    Pop->>Map: Raw authority: directory-readers
    Map-->>Sec: ROLE_DIRECTORY_VIEWER
    Sec-->>User: Authentication with normalized authorities
~~~

During the group search step, the lookup connection may use a **separate service Bind DN**, distinct from the Bind identity used at login. Both must use TLS and least-privilege permissions.

## 5. Normalizing for a Stable Authorization Contract

Policy design should specify clearly:

1. **Source scope:** only groups under `ou=app-roles,ou=groups` participate in mapping.
2. **Name attribute:** read only `cn` from entries with object class `groupOfNames`.
3. **Casing rules:** in this example, ASCII case differences are accepted, while output is always the canonical name.
4. **Allowed names list:** `directory-readers`, `account-admins`, and `group-managers`.
5. **Output:** `ROLE_DIRECTORY_VIEWER`, `ROLE_ACCOUNT_ADMIN`, `ROLE_GROUP_MANAGER`.
6. **Default for unknown names:** grant no authority (fail closed).
7. **Duplicates after normalization:** deduplicate authorities without granting extra permissions.
8. **No inferred hierarchy:** whether an admin has viewer rights is decided by API/mapping policy, not because the name contains `ADMIN`.
9. **Group edit rights:** only approved directory administrators may modify members of these security groups.
10. **Policy change lifecycle:** write negative tests and audit additions, changes, and removals of mappings.

### Why Not Just Call Uppercase?

Comparison:

| LDAP group data | Pure uppercase + prefix | Strict policy mapping |
| --- | --- | --- |
| `directory-readers` | `ROLE_DIRECTORY-READERS` | `ROLE_DIRECTORY_VIEWER` |
| `account-admins` | `ROLE_ACCOUNT-ADMINS` | `ROLE_ACCOUNT_ADMIN` |
| `group-managers` | `ROLE_GROUP-MANAGERS` | `ROLE_GROUP_MANAGER` |
| `admin` | `ROLE_ADMIN` | **Grants nothing** if not on the allowlist. |
| `account-admins-extra` | `ROLE_ACCOUNT-ADMINS-EXTRA` | **Grants nothing**. |
| `ROLE_ACCOUNT_ADMIN` | Depends on prefix/case config | **Not auto-accepted** unless from a valid source and name. |

Uppercase and prefixes **unify formatting**, but they are not enough to define **permission semantics**.

## 6. Spring Security's `ROLE_` Convention: `hasRole` and `hasAuthority`

With the default prefix configuration:

~~~java
// Both conditions are typically equivalent if the authority is actually
// stored as "ROLE_DIRECTORY_VIEWER":
hasRole("DIRECTORY_VIEWER")
hasAuthority("ROLE_DIRECTORY_VIEWER")
~~~

Java DSL example:

~~~java
.requestMatchers("/api/v1/directory/**")
.hasRole("DIRECTORY_VIEWER")
~~~

And:

~~~java
.requestMatchers("/api/v1/directory/**")
.hasAuthority("ROLE_DIRECTORY_VIEWER")
~~~

Common pitfalls:

- `hasRole("DIRECTORY_VIEWER")` looks up `ROLE_DIRECTORY_VIEWER` by default.
- `hasAuthority("ROLE_DIRECTORY_VIEWER")` matches the **exact string** specified.
- Do not pass `hasRole("ROLE_DIRECTORY_VIEWER")` under the default configuration; `hasRole` expects the **unprefixed** name.
- `hasAuthority("DIRECTORY_VIEWER")` will not match `ROLE_DIRECTORY_VIEWER`.

Spring Security provides `GrantedAuthorityDefaults` to customize the default prefix. **Unless truly required**, keep the `ROLE_` convention to avoid discrepancies across request configs, method security, tests, and integrated libraries.

### Do Not Mix Roles and Permissions Arbitrarily

An application can have authorities at two levels:

~~~text
ROLE_DIRECTORY_VIEWER    (general role)
ROLE_ACCOUNT_ADMIN       (general role)
ACCOUNT_RESET_PASSWORD   (specific business permission)
GROUP_MEMBER_WRITE      (specific business permission)
~~~

`hasRole("ACCOUNT_ADMIN")` targets roles; `hasAuthority("ACCOUNT_RESET_PASSWORD")` targets a specific permission. Never assume every role containing `ADMIN` automatically receives all fine-grained permissions. If a role → permission hierarchy is needed, define it explicitly in policy, test it, and control revocation.

## 7. `DefaultLdapAuthoritiesPopulator` and Its Defaults

Important properties of `DefaultLdapAuthoritiesPopulator`:

| Property | Common default | In this lesson |
| --- | --- | --- |
| `groupSearchBase` | Passed via constructor; null disables group search | `ou=app-roles,ou=groups` |
| `groupSearchFilter` | Matches group member against user DN | `(&(objectClass=groupOfNames)(member={0}))` |
| `groupRoleAttribute` | `cn` | `cn` |
| `rolePrefix` | `ROLE_` | **Empty string**, since the policy mapper supplies the prefix. |
| `convertToUpperCase` | `true` | **false**, so the mapper normalizes under control. |
| `searchSubtree` | `false` (ONELEVEL) | `false` when groups sit directly under the base. |
| `defaultRole` | None required by default | Unused in this lesson. |

A populator turns `cn=directory-readers` into `ROLE_DIRECTORY-READERS` if defaults are left intact. When an application needs to **map aliases to different canonical names**, disable transformation in the populator to receive raw group names, then attach a dedicated `GrantedAuthoritiesMapper`.

**Do not transform prefixes independently at all three layers** (populator, mapper, and `hasRole` rules). Pick exactly one normalization layer and unit-test it.

### Group Names from `cn` Are Not Globally Unique

Two groups can share `cn=account-admins` in two different OUs. That is why you must restrict `groupSearchBase`, `searchSubtree`, and branch management permissions. If subtree search is later enabled, check for `cn` collisions and decide whether to match by **exact group DN** rather than `cn` alone.

In multi-tenant systems, a group named `account-admins` may exist inside each tenant, yet **does not imply** cross-tenant admin rights. Bind tenant/region into the policy rather than comparing group names alone.

## 8. When Is `SimpleAuthorityMapper` Enough?

Spring Security provides `SimpleAuthorityMapper`, a `GrantedAuthoritiesMapper` implementation useful when every incoming authority already carries **exact business meaning** and you only need case conversion and a prefix.

~~~java
import org.springframework.security.core.authority.mapping.SimpleAuthorityMapper;

SimpleAuthorityMapper mapper = new SimpleAuthorityMapper();
mapper.setConvertToUpperCase(true);
mapper.setPrefix("ROLE_");
~~~

For example, `directory_viewer` can become `ROLE_DIRECTORY_VIEWER`.

However, `SimpleAuthorityMapper` **has no policy table like "`directory-readers` → `ROLE_DIRECTORY_VIEWER`"**; it cannot tell which LDAP groups are trusted, who may edit groups, or which groups are forbidden.

Its `setDefaultAuthority(...)` setting can also assign an authority to **all mapped users**; that is a poor choice if the application requires **zero roles when no group membership is proven**.

**Choice:** use `SimpleAuthorityMapper` for pure formatting changes, or use an **allowlist mapper** to translate LDAP group names into canonical roles per application policy. For administrative permissions, the second approach is usually safer and easier to audit.

## 9. Writing an Allowlist `GrantedAuthoritiesMapper`

We write a mapper that **does not touch LDAP**; it takes only the raw authorities found by the populator and maps strictly the three valid group names.

`security/DirectoryRolePolicyMapper.java`:

~~~java
package com.example.directory.security;

import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.authority.mapping.GrantedAuthoritiesMapper;

public final class DirectoryRolePolicyMapper
        implements GrantedAuthoritiesMapper {

    private static final Map<String, String> GROUP_TO_AUTHORITY =
            Map.of(
                "directory-readers", "ROLE_DIRECTORY_VIEWER",
                "account-admins", "ROLE_ACCOUNT_ADMIN",
                "group-managers", "ROLE_GROUP_MANAGER"
            );

    @Override
    public Set<GrantedAuthority> mapAuthorities(
            Collection<? extends GrantedAuthority> input) {

        Set<GrantedAuthority> output = new LinkedHashSet<>();
        if (input == null) {
            return output; // Do not generate authorities from missing data.
        }

        for (GrantedAuthority item : input) {
            if (item == null || item.getAuthority() == null) {
                continue;
            }

            // Normalize only case/whitespace for allowlist lookup.
            String group = item.getAuthority()
                    .strip()
                    .toLowerCase(Locale.ROOT);

            // Do not treat every ROLE_* from LDAP as an application permission.
            // Only cn names in the allowed set are mapped.
            String canonical = GROUP_TO_AUTHORITY.get(group);
            if (canonical != null) {
                output.add(new SimpleGrantedAuthority(canonical));
            }
        }

        // Never inject ROLE_USER, ROLE_ADMIN, or a default role.
        return output;
    }
}
~~~

### Mapper Rules

1. **Maintain an explicit acceptance table**; never derive new authorities from unfamiliar names.
2. Use `Locale.ROOT` so casing never depends on the host JVM locale.
3. Never strip `ROLE_` from arbitrary input and treat it as a valid role.
4. Never assign `ROLE_ADMIN` to a name like `admins` without an explicit policy.
5. Use a `Set` to deduplicate authorities.
6. Never add a default authority solely because login succeeded.
7. The mapper's output **does not re-verify the LDAP source**; therefore, the populator must query only **groups under the trusted base** and LDAP ACLs must protect group modifications.

### Consistency When Renaming Groups

If the directory renames `cn=directory-readers` to `cn=people-viewers`, users will **lose `ROLE_DIRECTORY_VIEWER`** under the current mapper. This is the expected **fail-closed** behavior when the new name has not been approved.

A safe migration can proceed as follows:

1. Define the new alias `people-viewers` → `ROLE_DIRECTORY_VIEWER` after review.
2. Write tests covering both names during the transition window.
3. Rename the group in LDAP according to plan.
4. Monitor actual authorities after fresh logins.
5. Remove the old alias once the data stabilizes.

Never write `contains("viewer")`, `startsWith("account-")`, or broad regex rules just for "compatibility". Doing so makes permission semantics depend on group names someone else might create.

## 10. Unit Testing the Mapper with JUnit Before Connecting LDAP

`DirectoryRolePolicyMapperTest.java`:

~~~java
package com.example.directory.security;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

class DirectoryRolePolicyMapperTest {

    private final DirectoryRolePolicyMapper mapper =
            new DirectoryRolePolicyMapper();

    private Set<String> map(String... names) {
        List<GrantedAuthority> input = java.util.Arrays.stream(names)
                .map(SimpleGrantedAuthority::new)
                .map(GrantedAuthority.class::cast)
                .toList();

        return mapper.mapAuthorities(input).stream()
                .map(GrantedAuthority::getAuthority)
                .collect(Collectors.toSet());
    }

    @Test
    void knownGroupsBecomeCanonicalAuthorities() {
        assertEquals(Set.of("ROLE_DIRECTORY_VIEWER"),
                map("directory-readers"));
        assertEquals(Set.of("ROLE_ACCOUNT_ADMIN"),
                map("account-admins"));
        assertEquals(Set.of("ROLE_GROUP_MANAGER"),
                map("group-managers"));
    }

    @Test
    void caseVariantsAndDuplicatesDoNotAddMoreRoles() {
        assertEquals(Set.of("ROLE_DIRECTORY_VIEWER"),
                map("DIRECTORY-READERS",
                    "directory-readers",
                    " Directory-Readers "));
    }

    @Test
    void unapprovedNamesNeverBecomeAdmin() {
        assertEquals(Set.of(),
                map("admin", "ROLE_ADMIN",
                    "account-admins-extra",
                    "account_admins",
                    "engineering"));
    }

    @Test
    void onlyApprovedMembersReceiveAGroupRole() {
        assertEquals(Set.of("ROLE_DIRECTORY_VIEWER"),
                map("directory-readers", "other-group"));
    }

    @Test
    void emptyInputGrantsNothing() {
        assertEquals(Set.of(), map());
    }
}
~~~

These tests verify only **mapping logic**. They **do not prove** that the directory returns the right group list, that LDAP ACLs cannot be bypassed, or that the HTTP policy uses this mapper. Integration tests in later sections are still required.

### Why Does the Unit Test Include `"ROLE_ADMIN"`?

Because a dangerous anti-pattern is trusting input authorities that already start with `ROLE_` and passing them straight through as permissions. Testing `ROLE_ADMIN` ensures **unapproved names still grant zero permissions**, even when formatted like a Spring Security role.

## 11. Configuring LDAP Authentication + Authorities Mapping

The example uses Spring Boot 3.x, Java 17+, and Spring Security 6.x (or a compatible Spring LDAP version). Typical dependencies needed:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-ldap</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
~~~

These snippets are **dependencies placed inside `<dependencies>` of an existing `pom.xml`**, not a standalone Maven file. To test method authorization, add `spring-security-test` in test scope. Keep versions managed by the Spring Boot BOM without mixing security and LDAP libraries from incompatible branches.

### 11.1. Secure Connection Configuration

`application.yml`:

~~~yaml
directory:
  security:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    reader-dn: cn=svc-security-reader,ou=service,dc=example,dc=org
    reader-password: "${LDAP_SECURITY_READER_PASSWORD}"
~~~

Here `directory.security.*` is a custom application namespace, **not Spring Boot's auto-configured `spring.ldap.*`**. The secret comes from an environment variable or secret manager. Both server and JVM must verify the CA and hostname for LDAPS.

The `svc-security-reader` account is used to read the entries/users/groups required for authentication and authority retrieval. Its LDAP permissions must **forbid Modify, Delete, Rename, or creating groups**. Spring Security also performs a **user Bind** with the user's login credentials during authentication.

### 11.2. JavaConfig from ContextSource to LdapAuthenticationProvider

`security/LdapRoleSecurityConfig.java`:

~~~java
package com.example.directory.security;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.LdapContextSource;
import org.springframework.security.core.authority.mapping.GrantedAuthoritiesMapper;
import org.springframework.security.ldap.authentication.BindAuthenticator;
import org.springframework.security.ldap.authentication.LdapAuthenticationProvider;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;

@Configuration
public class LdapRoleSecurityConfig {

    @Bean("securityLdapContextSource")
    public LdapContextSource securityLdapContextSource(
            @Value("${directory.security.url}") String url,
            @Value("${directory.security.base}") String base,
            @Value("${directory.security.reader-dn}") String bindDn,
            @Value("${directory.security.reader-password}") String secret) {

        LdapContextSource source = new LdapContextSource();
        source.setUrl(url);
        source.setBase(base);
        source.setUserDn(bindDn);
        source.setPassword(secret);
        source.setReferral("throw");
        return source;
    }

    @Bean
    public GrantedAuthoritiesMapper directoryRolePolicyMapper() {
        return new DirectoryRolePolicyMapper();
    }

    @Bean
    public LdapAuthenticationProvider ldapAuthenticationProvider(
            @Qualifier("securityLdapContextSource")
            LdapContextSource source,
            GrantedAuthoritiesMapper directoryRolePolicyMapper) {

        BindAuthenticator authenticator =
                new BindAuthenticator(source);

        // Only valid when user DNs follow a fixed structure.
        authenticator.setUserDnPatterns(
                new String[] { "uid={0},ou=people" });

        DefaultLdapAuthoritiesPopulator populator =
                new DefaultLdapAuthoritiesPopulator(
                        source, "ou=app-roles,ou=groups");

        populator.setGroupSearchFilter(
                "(&(objectClass=groupOfNames)(member={0}))");
        populator.setGroupRoleAttribute("cn");
        populator.setSearchSubtree(false);

        // Do not apply uppercase/prefix here;
        // the allowlist mapper performs the single normalization step.
        populator.setRolePrefix("");
        populator.setConvertToUpperCase(false);

        LdapAuthenticationProvider provider =
                new LdapAuthenticationProvider(
                        authenticator, populator);
        provider.setAuthoritiesMapper(
                directoryRolePolicyMapper);
        return provider;
    }
}
~~~

The Spring container manages the lifecycle of the `LdapContextSource` bean. If the project already defines multiple `ContextSource` beans, `@Qualifier` must point to the exact bean meant for LDAP authentication; avoid accidentally picking up an administrative service account from another `@Primary` bean.

**Processing flow:**

1. The user submits username/password over HTTPS.
2. `BindAuthenticator` authenticates via LDAP Bind using the user DN matching the pattern.
3. If the Bind succeeds, `DefaultLdapAuthoritiesPopulator` searches group entries under `ou=app-roles,ou=groups` with `member={0}`.
4. Group names are read from `cn` **without adding `ROLE_` and without uppercasing**.
5. `DirectoryRolePolicyMapper` accepts only the three official group names and returns canonical authorities.
6. `LdapAuthenticationProvider` places the normalized authorities into `Authentication`.

**Important:** `LdapAuthenticationProvider` must be registered with the authentication mechanism handling HTTP requests (for example, via `HttpSecurity.authenticationProvider(...)`). Declaring a standalone bean does not prove every `AuthenticationManager` in the project actually uses it; test the login flow end to end.

### 11.3. When User DNs Are Not Fixed

`setUserDnPatterns("uid={0},ou=people")` only works when user entries live directly under that OU. If users span multiple sub-OUs, configuring `FilterBasedLdapUserSearch`/a factory with `userSearchBase` and `userSearchFilter` may be more appropriate.

Intended configuration example:

~~~text
userSearchBase   = ou=people
userSearchFilter = (uid={0})
~~~

Use Spring Security LDAP's search API with properly escaped placeholder parameters; never concatenate filters like `"(uid=" + username + ")"`. Ensure the search stays within approved branches and never falls back to an admin account when a user is not found.

## 12. Configuring `SecurityFilterChain` and Method Authorization

### 12.1. HTTP Authorization

`security/WebSecurityConfig.java`:

~~~java
package com.example.directory.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.ldap.authentication.LdapAuthenticationProvider;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class WebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            LdapAuthenticationProvider ldapAuthenticationProvider)
            throws Exception {

        http.authenticationProvider(ldapAuthenticationProvider);

        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/v1/directory/**")
                .hasAnyRole("DIRECTORY_VIEWER", "ACCOUNT_ADMIN")
            .requestMatchers(HttpMethod.POST, "/api/v1/accounts/**")
                .hasRole("ACCOUNT_ADMIN")
            .requestMatchers(HttpMethod.PUT, "/api/v1/groups/**")
                .hasRole("GROUP_MANAGER")
            .anyRequest().denyAll()
        );

        // Purely to illustrate the authentication flow:
        // HTTP Basic must run over HTTPS; production may use
        // sessions/OIDC or another authentication scheme.
        http.httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
~~~

This code does not create HTTPS certificates or disable CSRF by itself; those must be designed in the appropriate web/infrastructure configuration. For `POST`/`PUT` with cookies/sessions, maintain a complete CSRF policy. Never disable CSRF across the board just so tests can send write requests.

### 12.2. Additional Protection at the Service Layer

Business service example:

~~~java
package com.example.directory.service;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class AccountAdministrationService {

    @PreAuthorize("hasRole('ACCOUNT_ADMIN')")
    public void createEmployeeProfile(CreateEmployeeCommand command) {
        // Validate request, check object/tenant permissions,
        // then use LdapTemplate with restricted write ACLs.
    }

    @PreAuthorize("hasRole('GROUP_MANAGER')")
    public void addGroupMember(String groupId, String uid) {
        // Validate groupId/uid, check group management permissions,
        // then selectively Modify the member attribute.
    }
}
~~~

`CreateEmployeeCommand` is an application business DTO/command (to be declared in the actual project). The example illustrates **permission boundaries**, not a complete CRUD implementation.

In Spring Security, `@PreAuthorize` relies on Spring proxies (when `@EnableMethodSecurity` is enabled). Internal calls from one method to another on the **same object** can bypass advice. Therefore, endpoints and other services should invoke through the Spring-managed bean.

### 12.3. `ROLE_ACCOUNT_ADMIN` Does Not Imply All Roles

In the GET URL example, the rule:

~~~java
.hasAnyRole("DIRECTORY_VIEWER", "ACCOUNT_ADMIN")
~~~

allows a viewer **or** an account admin to read the directory. That is an **intentional policy decision**. Spring Security does not infer that `ACCOUNT_ADMIN` is superior to `DIRECTORY_VIEWER`.

If a fixed hierarchy is desired, a role hierarchy/custom authorization mechanism can be used, provided inheritance paths are documented, tested, and reviewed. For sensitive actions like password resets, prefer specific authorities over assumptions based on role naming order.

## 13. Combining Spring Data LDAP and Spring Security: Proper Responsibilities

Spring Data LDAP provides the entity/repository model to read, modify, and search LDAP entries. Spring Security provides **authentication and authorization**. They may share a directory, but they are not the same processing layer.

Example group entity for reading/inspection:

~~~java
package com.example.directory.model;

import java.util.Set;
import javax.naming.Name;

import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=app-roles,ou=groups",
    objectClasses = { "top", "groupOfNames" }
)
public class DirectoryRoleGroup {

    @Id
    private Name dn;

    @Attribute(name = "cn")
    private String name;

    @Attribute(name = "member")
    private Set<Name> members;

    // Add constructors/getters/setters per the actual domain model.
}
~~~

Group-reading repository:

~~~java
package com.example.directory.repository;

import org.springframework.data.ldap.repository.LdapRepository;
import com.example.directory.model.DirectoryRoleGroup;

public interface DirectoryRoleGroupRepository
        extends LdapRepository<DirectoryRoleGroup> {
}
~~~

**Caution:** `LdapRepository` includes `save`/`delete`. Even if a repository is configured with a **read-only** account's `ContextSource`, LDAP ACLs must block write operations regardless of which methods the repository exposes. Never treat naming a class `ReadOnlyRepository` as server-side access control.

### Safe Group Search with `LdapTemplate`

If an administrative feature needs to **inspect** group state (not replace Spring Security authentication), you can write:

~~~java
import java.util.List;

import javax.naming.Name;

import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;
import org.springframework.ldap.support.LdapNameBuilder;

// Use only the full DN as the member value.
Name fullUserDn = LdapNameBuilder
        .newInstance("dc=example,dc=org")
        .add("ou", "people")
        .add("uid", validatedUid)
        .build();

LdapQuery query = LdapQueryBuilder.query()
        .base("ou=app-roles,ou=groups")
        .searchScope(SearchScope.ONELEVEL)
        .countLimit(30)
        .timeLimit(2_000)
        .attributes("cn")
        .where("objectClass").is("groupOfNames")
        .and("member").is(fullUserDn.toString());

List<String> matchingGroupNames = ldapTemplate.search(
        query,
        (AttributesMapper<String>)
                attrs -> attrs.get("cn").get().toString()
);
~~~

- `fullUserDn` is the **full DN** because `groupOfNames.member` stores full DNs.
- `LdapQueryBuilder` encodes filter values per LDAP syntax, avoiding manual string concatenation.
- `countLimit` and `timeLimit` bound resource usage, though **truncated or partial results must never be treated as complete**.
- The template's service account must have Search/Read permissions on the required attributes.
- **Never turn `matchingGroupNames` directly into authorities without passing through the policy mapper.**

The `LdapTemplate` snippet above is for manual directory inspection. Once `DefaultLdapAuthoritiesPopulator` is used to load groups for authentication, do not build a second group-reading mechanism just to generate authorities—avoid having two divergent rule sources.

## 14. Which Roles May Modify Permission Groups?

The `ou=app-roles,ou=groups` branch is **authorization data**, not merely a contact list. If someone can create arbitrary groups or edit `member` on `account-admins`, they can grant themselves `ROLE_ACCOUNT_ADMIN` on their next authentication.

Therefore, you must:

1. Restrict LDAP ACLs so only approved group-admin accounts have Add/Modify/Delete permissions in the role-groups area.
2. Separate the group-reading service from the group-writing service using **distinct Bind DNs and secrets**.
3. Authenticate and authorize HTTP requests before invoking `member` modifications.
4. Require auditing/approval for sensitive groups like `account-admins`.
5. Never let an HTTP client submit arbitrary `memberDn`/`roleName` values and write them directly without policy validation.
6. Use `LdapNameBuilder` for DNs and `ModificationItem` when adding/removing **a single member value**, avoiding replacing the entire list.
7. Ensure `groupOfNames` always retains at least one `member` per schema.
8. Test that LDAP rejects write requests made by the read-only account.

### ACLs Must Protect the Source of Truth

An allowlisted group name is **not enough** if any employee can add their own DN to that group. Mapping security relies on **both LDAP group integrity** and the **application authorization contract**.

Never use OpenLDAP's `rootdn` account as the reader or group writer in an application; `rootdn` can bypass normal ACLs, rendering authorization tests meaningless.

## 15. Schema and Topology Variations

### 15.1. `groupOfNames` with `member`

In this lesson, `groupOfNames` uses the `member` attribute holding the user's full DN. The filter `(member={0})` matches this model.

### 15.2. `groupOfUniqueNames` with `uniqueMember`

Another directory may use `groupOfUniqueNames` and the `uniqueMember` attribute. In that case, the filter must use the **exact schema attribute**; you cannot rename a field in Java and expect the server to treat it as `member`.

### 15.3. `posixGroup` with `memberUid`

In many POSIX setups, `posixGroup.memberUid` stores the **username**, not the DN. The filter strategy may then require `{1}` instead of `{0}`, and username uniqueness across the directory scope must be verified.

### 15.4. `memberOf` on the User Entry

Some directories run an overlay/plugin providing `memberOf`, but LDAP does not require this attribute by default. Never conclude "no groups" simply because an `inetOrgPerson` entity does not return `memberOf`.

### 15.5. Nested Groups

Suppose:

~~~text
uid=lan belongs to cn=engineering
cn=engineering belongs to cn=directory-readers
~~~

`DefaultLdapAuthoritiesPopulator` with filter `member={0}` typically finds **direct memberships of the user DN**, rather than computing the transitive closure across nested groups.

If nested groups are needed, establish an explicit policy for depth, cycles, server extensions, search permissions, and handling incomplete results. Some directories support vendor-specific matching rules for nested membership; do not assume compatibility between OpenLDAP and Active Directory.

**Do not loosen filters or scopes arbitrarily** just to give an account a role without understanding the group model and full authorization consequences.

## 16. Directory Errors, Incomplete Group Results, and Fail-Closed Principle

A group lookup request can fail due to:

- `invalidCredentials (49)` when the user or service account Bind fails.
- `insufficientAccessRights (50)` when the group-reading account lacks Search/Read access to `member`/`cn`.
- `noSuchObject (32)` if `ou=app-roles,ou=groups` does not exist.
- `sizeLimitExceeded (4)` or `timeLimitExceeded (3)` leaving the search incomplete.
- `referral (10)` or continuation references pointing to another branch or server.
- TLS handshake, DNS, TCP timeout, or server `unavailable (52)`.

**Never turn every error into "the user has no groups" and assume the system handled it properly.** For administrative roles, if membership cannot be verified, **grant no permission**; additionally, return an appropriate login/authorization error and log the incident rather than silently continuing as if results were complete.

Specifically:

- Never ignore `PartialResultException` and assume all roles were retrieved.
- Never switch credentials to `rootdn` when group search lacks permissions.
- Never follow referrals to arbitrary servers and forward Bind passwords.
- Never fall back to a "default role" like `ROLE_ACCOUNT_ADMIN` to work around group lookup issues.
- Never log passwords, LDAP Bind secrets, tokens, or raw diagnostic messages.

A system may let a user **log in with zero application authorities** if they belong to no groups; that is an access-policy choice. However, **failing to retrieve groups due to infrastructure errors** must be distinguished from "queried completely and the user belongs to no groups".

## 17. Permission Revocation and Cache/Session/JWT Issues

Correct authority normalization at login **does not guarantee instantaneous permission changes**.

Example:

1. Mai logs in as a member of `cn=account-admins`.
2. Spring Security grants `ROLE_ACCOUNT_ADMIN` in the current `Authentication`.
3. An administrator removes Mai's DN from `member` in LDAP.
4. Mai's existing session or JWT **may still carry administrative privileges** until a refresh or invalidation mechanism runs.

### Handling Strategies

| Approach | Pros | Limitations |
| --- | --- | --- |
| Fetch groups at login | Efficient, minimal searches. | Permissions may go stale inside session/token. |
| Short session TTL + re-login | Shrinks window of stale authorities. | Does not revoke immediately before session expires. |
| Active session/token invalidation | Suits sensitive roles. | Requires centralized session/token management. |
| Re-check permissions on privileged operations | Reflects changes closer to real time. | Increases latency and depends on LDAP availability. |
| Policy-version/claim/authorization cache with TTL | Reduces load and aids policy updates. | Must define refresh timing and consistent failure handling. |

If a JWT embeds a `ROLE_*` list from issuance time, the resource server **does not automatically know** that LDAP membership changed. Rapid revocation requires designing TTLs, rotation, revocation lists, or dynamic policy-driven checks.

Also avoid storing unverified **LDAP group DNs** as client-supplied "admin" claims. Trusted authorities must originate from a server-controlled authentication/authorization boundary.

## 18. Integration Testing Against Real LDAP

Mapper unit tests are necessary but insufficient. To prove the LDAP connection and Spring Security work together properly, use a test directory with the `inetOrgPerson` and `groupOfNames` schemas, OUs, and service accounts with realistic ACLs.

### 18.1. Data Scenarios

- Lan belongs to `directory-readers`.
- Mai belongs to `account-admins`.
- Minh belongs to `group-managers`.
- Another test user belongs to no `app-roles` group.
- A group outside `ou=app-roles,ou=groups` has `cn=account-admins` but **must not be mapped**.
- A group inside the allowed area has an unfamiliar name like `account-admins-extra`.
- Directory enforces valid TLS, with separated user Bind and service reader permissions.

### 18.2. Verification with `ldapsearch`

Using the security service's reader account:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=svc-security-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=app-roles,ou=groups,dc=example,dc=org" \
  -s one \
  "(&(objectClass=groupOfNames)(member=uid=lan,ou=people,dc=example,dc=org))" \
  dn cn member
~~~

Expect only the `cn=directory-readers` group, if ACLs permit. This is a CLI command with fixed data; in Java, **never concatenate raw filters from HTTP input**—use an escaping filter API.

To check Mai, swap the user DN in the filter and expect `cn=account-admins`. To prove only groups in the proper subtree count, run a separate search on an outer OU and verify out-of-policy groups do not affect authorities.

### 18.3. Integration and Negative Test Matrix

| Case | Expected outcome |
| --- | --- |
| Lan binds validly, in `directory-readers` | Gets `ROLE_DIRECTORY_VIEWER`, not `ROLE_ACCOUNT_ADMIN`. |
| Mai binds validly, in `account-admins` | Gets `ROLE_ACCOUNT_ADMIN`. |
| Minh in `group-managers` | Gets `ROLE_GROUP_MANAGER`, does not automatically gain account admin. |
| User with no group on allowlist | Receives none of the three app roles. |
| Wrong username/password | Authentication fails; no authorities from group lookup. |
| `account-admins` group outside `groupSearchBase` | Does not grant `ROLE_ACCOUNT_ADMIN`. |
| `cn=admin` or `cn=ROLE_ADMIN` | Does not grant `ROLE_ACCOUNT_ADMIN` or any unapproved admin role. |
| `cn=ACCOUNT-ADMINS` in valid scope | Mapped per policy case rules once source is verified. |
| Adding same member DN twice | Directory/group manager handles duplicates; mapper emits no duplicate authorities. |
| Removing Lan from `directory-readers` | Fresh login/refresh no longer includes `ROLE_DIRECTORY_VIEWER`. |
| Lan's old session | May retain old authorities; revocation policy must handle it. |
| Reader account lacks group Search access | Never falls back to an admin service account. |
| Group search hits limit/partial results | Does not mark membership complete to grant permissions. |
| Directory returns unapproved referral | Never auto-connects to another target with current credentials. |
| Nested groups without recursive config | Does not treat indirect membership as direct. |
| User sends role in JSON | Has no effect on `Authentication` authorities. |
| Caller with only viewer calls account POST | HTTP 403, admin service never executes. |
| Caller with group manager calls account admin API | Blocked without `ROLE_ACCOUNT_ADMIN`. |
| Reader ACL attempts to Modify `member` | LDAP rejects, group remains unchanged. |
| Invalid TLS certificate/hostname | Bind/Search fails; never falls back to plaintext. |

### 18.4. Testing Request Policies with Spring Security Test

MockMvc example, assuming authentication/authorization and the corresponding controller are configured:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class RoleAuthorizationHttpTest {

    @Autowired MockMvc mvc;

    @Test
    @WithMockUser(roles = "DIRECTORY_VIEWER")
    void viewerCannotCreateAccount() throws Exception {
        mvc.perform(post("/api/v1/accounts/demo")
                .with(csrf()))
           .andExpect(status().isForbidden());
    }
}
~~~

This example assumes a `POST /api/v1/accounts/demo` route exists. Supply a valid request body/content type or mock boundary as needed so requests reach authorization cleanly; for a controller expecting JSON, a missing/invalid body could trigger 400 if security does not block first.

`@WithMockUser(roles="DIRECTORY_VIEWER")` injects `ROLE_DIRECTORY_VIEWER` directly in tests. That verifies **authorization rules**, not the LDAP → `DefaultLdapAuthoritiesPopulator` → mapper flow. Dedicated integration tests are still required for authentication.

### 18.5. Integration Testing `LdapAuthenticationProvider`

An integration test can call `AuthenticationManager`/`LdapAuthenticationProvider` with a **test user** holding a password in a dedicated directory, verifying:

- `Authentication.isAuthenticated()` is true on valid Bind.
- `Authentication.getAuthorities()` contains only allowlisted roles.
- Binding with a wrong password fails; no fallback to anonymous Bind.
- Removing membership and logging in again removes the authority.
- No `ROLE_ADMIN` appears from unfamiliar groups or external branches.
- LDAP connection uses TLS and has read access to `cn`/`member`, without permission to Modify groups.

Never store real passwords in source or test logs. Tests can pull test secrets from environment variables; isolated fixtures should be reset after any test that mutates memberships.

## 19. Common Errors When Normalizing Role Names

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| User has LDAP group yet `hasRole` is always false | Wrong prefix/case or mapper not wired to active provider. | Inspect `Authentication.getAuthorities()` in a test environment (without leaking sensitive data). |
| `hasRole("ROLE_ACCOUNT_ADMIN")` does not work | Double-prefixed or API expects unprefixed name. | Use `hasRole("ACCOUNT_ADMIN")`. |
| `hasAuthority("ACCOUNT_ADMIN")` does not match | Authentication contains `ROLE_ACCOUNT_ADMIN`. | Use `hasAuthority("ROLE_ACCOUNT_ADMIN")`. |
| Group `directory-readers` becomes `ROLE_DIRECTORY-READERS` | Using uppercase/prefix instead of alias mapping. | Use an allowlist `GrantedAuthoritiesMapper`. |
| Any LDAP group creates a role | Unconstrained `groupSearchBase` or free-form input mapping. | Restrict subtree, group name allowlist, and ACLs. |
| Role escalates after user edits group | Overly broad ACL on `member` or `cn`. | Allow only group managers to edit role groups; audit changes. |
| Roles in sub-OUs are missing | `searchSubtree=false` while groups live deeper. | Design `groupSearchBase`/scope accurately without uncontrolled expansion. |
| Roles missing because user DN differs | Filter used username instead of DN, or user Moved/Renamed. | Check `{0}`/`{1}` and `member` references. |
| Permissions do not update after group removal | Session/JWT retains stale authorities. | Implement TTL, re-authentication, or revocation. |
| Works in test environment, fails in production | Differing group schemas, ACLs, attributes, or base DNs. | Verify identical directory type/config and Bind DN. |
| Role appears even when group Search fails | Dangerous fallback role or swallowed error. | Fail closed; grant no roles when unverified. |
| Read-only permission used for Modify still succeeds | Reader account has excessive write ACLs or uses `rootdn`. | Fix ACLs and write negative tests with real Bind DNs. |
| Nested groups go unrecognized | Populator checks only direct memberships. | Define a controlled nested-group strategy. |
| Authorities from JWT and LDAP are inconsistent | Two normalization layers using different policies. | Normalize at a single trusted boundary and version the policy. |

## 20. Pre-Deployment Policy Checklist

| Item | Requirement |
| --- | --- |
| Mapping | Documented, reviewed, and versioned table of LDAP group → canonical role. |
| Prefix | Only one layer manages `ROLE_`; `hasRole`/`hasAuthority` used consistently. |
| Casing | Explicit locale/case rules, independent of host machine locale. |
| Source | Fixed `groupSearchBase`, scoped to security OU with appropriate scope. |
| Membership | `groupOfNames.member` holds full DNs; handles user Rename/Move. |
| Input | Clients cannot submit arbitrary authorities or DNs to gain privileges. |
| LDAP ACL | Service reader cannot Modify/create/delete groups; group admins tightly controlled. |
| Authentication | User Bind over TLS; never self-authenticate by reading `userPassword`. |
| Fail closed | Grant no privileges when groups cannot be verified; log errors per policy. |
| Nested groups | Support or non-support stated explicitly, never assumed. |
| Multi-tenant | Permission scope bound to tenant/region, preventing cross-region `cn` collisions. |
| Authorization | `SecurityFilterChain` and method security use identical canonical roles. |
| Session/token | Defined policies for refreshing and revoking roles. |
| Observability | Log role transitions and authorization outcomes without passwords/tokens/raw LDAP. |
| Tests | Mapper unit tests, LDAP integration, HTTP positive/negative, revoked access. |
| Review | Re-review mappings and tests whenever groups, OU layout, or ACLs change. |

## 21. Practice Exercises

**Exercise 1 — Normalize mapping.** Add a group `cn=auditors` to the test directory and define canonical authority `ROLE_AUDITOR`. Add it to the allowlist mapper and write a test ensuring `cn=audit-admin` is not granted auditor permissions.

**Exercise 2 — Double prefixing.** Enable `setRolePrefix("ROLE_")` on the populator while keeping the mapper expecting raw `cn` values. Predict why mapping stops matching, and fix it by keeping canonical naming in a single layer.

**Exercise 3 — Restrict group source.** Create two `cn=account-admins` entries in two separate LDAP branches. Configure the search to target only one branch and prove the out-of-scope group does not grant `ROLE_ACCOUNT_ADMIN`.

**Exercise 4 — Username change.** Rename `uid=lan` to `uid=lan.nguyen` in the test directory. Check whether the server updates `groupOfNames.member` DNs automatically and verify roles after a fresh login.

**Exercise 5 — Permission revocation.** Remove Mai from `account-admins`, test the active session, and log in again. Define the maximum acceptable stale-permission window based on business risk.

**Exercise 6 — Blocked group write.** Bind as `svc-security-reader` and try modifying `member` on `cn=account-admins`. LDAP must reject it; write an integration test confirming group data stays unchanged.

**Exercise 7 — Custom permission.** Suppose password reset requires `ACCOUNT_RESET_PASSWORD`. Design a dedicated mapping/policy rather than granting it automatically to every role containing `ADMIN`.

**Exercise 8 — Alternative model.** Replace `groupOfNames.member` with `posixGroup.memberUid` in a test directory supporting that schema. Explain why `{0}` is no longer the right parameter for the membership attribute.

## 22. Self-Assessment Questions

1. Is an LDAP group name automatically synonymous with a Spring Security role name?
2. Which attribute does `DefaultLdapAuthoritiesPopulator` read group names from by default?
3. What two values do `{0}` and `{1}` represent in `groupSearchFilter`?
4. Why must `groupSearchBase` stay within a trusted subtree rather than being client-controlled?
5. Can `SimpleAuthorityMapper` handle aliasing `directory-readers` to `ROLE_DIRECTORY_VIEWER`?
6. What is the difference between `hasRole("ACCOUNT_ADMIN")` and `hasAuthority("ROLE_ACCOUNT_ADMIN")`?
7. Why should you not set `setDefaultRole("ROLE_ADMIN")` to handle cases where LDAP returns no groups?
8. Should a `cn=admin` entry in the directory automatically generate `ROLE_ADMIN`? Why or why not?
9. Why must a mapper deduplicate authorities without inventing new permissions?
10. If a user belongs to a group in another OU sharing the same `cn`, is name-only mapping safe?
11. Why can't `memberOf` be assumed to exist on every LDAP server?
12. With nested groups, does the `member={0}` filter locate ancestor groups by default?
13. Does a user holding `ROLE_ACCOUNT_ADMIN` over HTTP automatically gain LDAP Modify permissions?
14. How do you protect the `account-admins` group against unauthorized member additions?
15. Why can an existing session/JWT retain a role after the user is removed from the group?
16. Can mock tests of a mapper prove real LDAP ACLs and Bind behavior?
17. Why must credentials never be sent to referrals outside the approved topology?
18. If group search is size-limited or partial, how should authorities be decided?
19. When changing OUs or naming contexts, which boundaries must be checked before accepting roles?
20. Why should canonical role names be a versioned contract rather than relying arbitrarily on existing group names?

**Key takeaways:** in Spring Security + Spring Data LDAP, LDAP group names are **inputs to authorization decisions**, not inherent application permissions. Restrict where groups are searched, resolve memberships by schema-accurate DNs, **map via an allowlist to canonical authorities**, use `ROLE_`/`hasRole`/`hasAuthority` consistently, protect group-modification ACLs, and test both granted and denied cases. For sessions and JWTs, design authority refresh and revocation policies for when LDAP memberships change.

### References

- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): LDAP Bind, user search, and user authentication.
- [Spring Security — DefaultLdapAuthoritiesPopulator API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/userdetails/DefaultLdapAuthoritiesPopulator.html): `groupSearchBase`, `groupRoleAttribute`, `groupSearchFilter`, `{0}`, `{1}`, `rolePrefix`, and `convertToUpperCase`.
- [Spring Security — LdapAuthenticationProvider API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/authentication/LdapAuthenticationProvider.html): wiring LdapAuthenticator, AuthoritiesPopulator, and mapper.
- [Spring Security — SimpleAuthorityMapper API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/core/authority/mapping/SimpleAuthorityMapper.html): case/prefix normalization and default authority.
- [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html): `GrantedAuthority`, `SimpleGrantedAuthority`, roles, and prefixes.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `hasRole`, `hasAuthority`, and URL rules.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, and proxies.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): Search, Modify, and LDAP limits.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-data/ldap/reference/): ODM `@Entry`/`@Id`/`@Attribute` and repositories.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search/Bind/Modify, filters, and result codes.
- [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512): DNs, objectClass, and LDAP schemas.
- [RFC 4519 — LDAP: Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): `groupOfNames`, `member`, and `cn`.
- [RFC 4514 — LDAP: String Representation of Distinguished Names](https://www.rfc-editor.org/rfc/rfc4514): DN escaping.
- [RFC 4515 — LDAP: String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): LDAP filter value escaping.
