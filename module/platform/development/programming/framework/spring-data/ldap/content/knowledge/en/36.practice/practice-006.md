# Integrating Authentication and Mapping Authorities from Groups

In **SPRING_DATA_LDAP**, we use Java, Spring Data LDAP repositories, and `LdapTemplate` to access an LDAP directory containing entries with DNs (*Distinguished Names*), `objectClass` values, schemas, and hierarchical attributes. Beyond CRUD and search, an enterprise application often needs to **authenticate users against LDAP accounts** and determine **which features each user can access** based on directory group memberships.

This is an **integration lab**: using **Spring Security LDAP** for authentication and authority loading, and **Spring Data LDAP / Spring LDAP** for business data queries. Both layers talk to the directory, yet they have **distinct responsibilities**. This lesson builds an internal directory application with two authorities, `PEOPLE_READ` and `PEOPLE_EDIT`, mapped from two groups, `app_readers` and `app_editors`.

**What you will achieve:** configure an LDAPS connection, prepare sample LDIF data, authenticate via LDAP Bind, look up groups by a `member` attribute containing the user's **full DN**, allow only approved groups to grant application authorities, protect HTTP endpoints, test valid/invalid scenarios, and understand when membership changes take effect.

## 1. Problem Statement and Expected Outcomes

Suppose an organization uses LDAP with this structure:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   └── uid=binh
├── ou=groups
│   ├── cn=app_readers
│   └── cn=app_editors
└── ou=service
    └── cn=ldap-reader
```

Application rules:

| Account | LDAP Group | Application Authorities | Expectation |
|---|---|---|---|
| `lan` | `app_readers` | `PEOPLE_READ` | Can view profiles; cannot edit |
| `binh` | `app_editors` | `PEOPLE_READ`, `PEOPLE_EDIT` | Can view and edit |
| Valid account outside both groups | Other group or no group | No business authorities | Login may succeed, but API calls are denied |
| Wrong password / nonexistent DN | Authentication fails | No authorities granted | No valid authenticated session created |

Flow:

```text
                     LOGIN (uid + password)
                               |
                               v
                         Spring Security
                               |
                  Search user DN via LDAP
                               |
                               v
                     Bind with user password
                       /                \
                     FAIL              SUCCESS
                      |                   |
                 Login denied      Search groups by DN
                                          |
                                          v
                           cn=app_readers / app_editors
                                          |
                                          v
                           Allowlist authority mapping
                                          |
                                          v
                             SecurityContext / Session
                                          |
                       +------------------+------------------+
                       |                                     |
              GET /api/people/...                     POST /api/people/...
              requires PEOPLE_READ                    requires PEOPLE_EDIT
                       |                                     |
                       +------------------+------------------+
                                          |
                                          v
                          Spring Data LDAP / LdapTemplate
                             (data query service)
```

**Important:** LDAP group membership is not automatically a Spring Security authority. A group may be named `app_editors`, while Spring Security guards HTTP endpoints using `GrantedAuthority`. The application needs **an explicit, controlled mapping rule**—never grant admin rights merely because LDAP returns a group named something like `admins`.

## 2. Distinguishing Authentication and Authorization

**Authentication:** Is the user really `lan` with valid credentials according to the LDAP server?

**Authorization:** Once authenticated, is `lan` allowed to call APIs to view the directory, edit profiles, or manage groups?

In Spring Security:

| Component | Responsibility |
|---|---|
| `AuthenticationManager` | Receives login requests and coordinates authentication |
| `LdapBindAuthenticationManagerFactory` | Configures the LDAP Bind authentication flow |
| `BindAuthenticator` (created by factory) | Searches for the user's DN and performs Bind with the supplied password |
| `DefaultLdapAuthoritiesPopulator` | Finds group entries containing the user and reads group names |
| Custom `LdapAuthoritiesPopulator` | Converts only trusted groups into application authorities |
| `GrantedAuthority` | Permission attached to `Authentication` |
| `SecurityFilterChain` | Specifies which endpoints require which authorities |
| `LdapTemplate` or `LdapRepository` | Reads/writes LDAP entries for business features; does not authenticate users automatically |

A Spring Data LDAP repository provides data access and mapping. It **does not create a login mechanism or assign Spring Security roles** simply because you declare `LdapRepository<PersonEntry>`. Likewise, a successful `ldapTemplate.lookup(...)` executed with a service account **does not prove that a user provided the correct password**.

Spring Security LDAP uses **LDAP Bind** instead of downloading the `userPassword` attribute into Java and comparing it locally. In Bind authentication, the password is verified by the LDAP server; the application must transmit credentials over a valid TLS channel and avoid logging them.

## 3. Designing the Directory and Sample LDIF Data

This example uses **OpenLDAP or a compatible test LDAP server** supporting `inetOrgPerson` and `groupOfNames`. You need a naming context `dc=example,dc=org`. Adjust hostnames, bind accounts, passwords, and schemas for real environments.

### 3.1. Two Users and Two Groups

**`sample-people-groups.ldif` — data for a test directory**

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: ou=groups,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: groups

dn: ou=service,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: service

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
userPassword: only-for-test-lan

dn: uid=binh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: binh
cn: Binh Tran
sn: Tran
mail: binh@example.org
userPassword: only-for-test-binh

dn: cn=app_readers,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: app_readers
member: uid=lan,ou=people,dc=example,dc=org

dn: cn=app_editors,ou=groups,dc=example,dc=org
objectClass: top
objectClass: groupOfNames
cn: app_editors
member: uid=binh,ou=people,dc=example,dc=org
```

**Security warning:** the two `userPassword` values are **dummy test-only passwords**, written in plaintext here so learners can see the LDIF structure. Never load this example into a production directory, never store real passwords in Git, and do not assume every server accepts plaintext passwords in LDIF. Real environments must follow organizational password provisioning, hashing, and storage policies.

The entry `cn=ldap-reader,ou=service,dc=example,dc=org` is not defined in the LDIF above because creating service accounts and granting ACLs depends on the LDAP product. **Create a dedicated lookup account with least-privilege permissions**, then provide its DN and password via secret configuration.

### 3.2. Why Does `member` Contain a DN?

`groupOfNames` uses the `member` attribute holding the **DN of each member entry**:

```text
group DN:
  cn=app_readers,ou=groups,dc=example,dc=org

member:
  uid=lan,ou=people,dc=example,dc=org
```

Do not mistakenly write:

```text
member: lan
```

because `member` is not an attribute for bare login names. The authority mapper in this lesson searches with:

```text
(&(objectClass=groupOfNames)
  (member=uid=lan,ou=people,dc=example,dc=org))
```

This is an **illustrative filter form to explain the semantics**, not an instruction to concatenate strings in Java. Spring Security substitutes `{0}` with the authenticated user's DN and escapes the filter using its internal mechanism.

To verify the sample via LDAP CLI in a test environment:

```bash
ldapsearch -LLL -H ldaps://ldap.example.org:636 \
  -D "cn=ldap-reader,ou=service,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" \
  "(&(objectClass=groupOfNames)(member=uid=lan,ou=people,dc=example,dc=org))" \
  dn cn
```

This command only works when the LDAPS endpoint is trusted and the lookup account exists with ACLs to read groups. Depending on the directory, filtering by `member` may require an index or matching rule and is subject to server limits.

## 4. Dependencies and Secret Configuration

The example application uses Java 17+ and compatible Spring Boot/Spring Security versions. Core dependency groups:

**`build.gradle` — illustrated with Spring Boot dependency management**

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-data-ldap'
    implementation 'org.springframework.security:spring-security-ldap'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Spring Security, Spring LDAP, and Spring Data LDAP versions should be managed by a compatible BOM/dependency management setup. Never pin arbitrary versions or mix Spring Security 6 and 7 artifacts in the same application.

**`application.yml` — using environment variables / secret store**

```yaml
app:
  ldap-security:
    url: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    lookup-dn: cn=ldap-reader,ou=service,dc=example,dc=org
    lookup-password: ${LDAP_LOOKUP_PASSWORD}
```

Here, the **lookup account** is used only to locate the user's DN and query groups. The end user's own password is sent to the LDAP server during the **user-identity Bind step**, never saved in configuration and never attached to a shared `LdapTemplate`.

Before attempting login, verify that the application trusts the LDAP server's CA, checks hostname/SANs, enforces secure TLS, and that the LDAP server does not allow fallback to plaintext Simple Bind if LDAPS fails. When testing with an internal CA, configure a proper JVM truststore; never use a trust-all `TrustManager`.

## 5. Configuring a Dedicated ContextSource for Authentication

Spring Security LDAP provides `DefaultSpringSecurityContextSource`—a `ContextSource` implementation tailored for user lookup and Bind authentication. Use the constructor accepting a **list of LDAP URLs** and a **base DN**:

**`LdapSecurityConfiguration.java` — ContextSource part**

```java
package com.example.ldap.security;

import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.ldap.DefaultSpringSecurityContextSource;

@Configuration
public class LdapSecurityConfiguration {

    @Bean("securityLdapContextSource")
    DefaultSpringSecurityContextSource securityLdapContextSource(
            @Value("${app.ldap-security.url}") String url,
            @Value("${app.ldap-security.base}") String base,
            @Value("${app.ldap-security.lookup-dn}") String lookupDn,
            @Value("${app.ldap-security.lookup-password}") String password) {

        DefaultSpringSecurityContextSource contextSource =
                new DefaultSpringSecurityContextSource(List.of(url), base);

        contextSource.setUserDn(lookupDn);
        contextSource.setPassword(password);
        contextSource.setPooled(false); // Explicitly control user bind lifecycle.
        return contextSource;
    }
}
```

This is the **first part of the configuration class**; additional beans will be added in the next sections. URLs in `List.of(url)` **must not include the base DN** because the constructor already takes `base` separately; do not pass `ldaps://host:636/dc=example,dc=org` here and then pass `base` again.

`setPooled(false)` clearly separates the lookup context from per-user bind contexts instead of relying on provider pooling in a flow where credentials change per login. Spring Security handles bind identities cleanly, and you should never pool contexts across varying end-user credentials.

In production, if multiple LDAP servers are configured, analyze **failover paths, replication lag, certificate trust chains**, and whether all nodes return consistent group memberships before passing multiple URLs to the context source.

## 6. Loading Authorities from `groupOfNames` and Mapping to Application Authorities

`DefaultLdapAuthoritiesPopulator` searches for group entries in which the user is a member. For `groupOfNames`:

| Parameter / attribute | Illustrative value | Meaning |
|---|---|---|
| Group search base | `ou=groups` | Group branch, relative to `dc=example,dc=org` |
| Group search filter | `(&(objectClass=groupOfNames)(member={0}))` | Groups whose `member` equals the user's full DN |
| `{0}` | `uid=lan,ou=people,dc=example,dc=org` | Authenticated user's DN |
| `{1}` | `lan` | Login username, suitable for schemas using `memberUid` |
| Group role attribute | `cn` | Group name, e.g., `app_readers` |
| Intermediate role prefix | `LDAP_` | Distinguishes raw LDAP groups from application authorities |
| Case conversion | Uppercase | `app_readers` becomes `LDAP_APP_READERS` |

In a small app, you might use the default `ROLE_` prefix with `hasRole(...)`. However, that is not always safe: a directory group `cn=admins` must not automatically grant system admin privileges simply by name match. This example uses an **explicit allowlist**:

```text
LDAP_APP_READERS -> PEOPLE_READ
LDAP_APP_EDITORS -> PEOPLE_READ + PEOPLE_EDIT
Any other group  -> grant no application authority
```

### 6.1. The LdapAuthoritiesPopulator Bean

**Add to `LdapSecurityConfiguration` from Section 5:**

```java
import java.util.HashSet;
import java.util.Set;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;
import org.springframework.security.ldap.userdetails.LdapAuthoritiesPopulator;

@Bean
LdapAuthoritiesPopulator applicationAuthorities(
        @Qualifier("securityLdapContextSource")
        DefaultSpringSecurityContextSource source) {

    DefaultLdapAuthoritiesPopulator ldapGroups =
            new DefaultLdapAuthoritiesPopulator(source, "ou=groups");

    ldapGroups.setGroupSearchFilter(
            "(&(objectClass=groupOfNames)(member={0}))");
    ldapGroups.setGroupRoleAttribute("cn");
    ldapGroups.setRolePrefix("LDAP_");
    ldapGroups.setConvertToUpperCase(true);
    ldapGroups.setSearchSubtree(false);

    return (userData, username) -> {
        Set<GrantedAuthority> allowed = new HashSet<>();

        for (GrantedAuthority group :
                ldapGroups.getGrantedAuthorities(userData, username)) {

            switch (group.getAuthority()) {
                case "LDAP_APP_READERS" ->
                        allowed.add(new SimpleGrantedAuthority("PEOPLE_READ"));

                case "LDAP_APP_EDITORS" -> {
                    allowed.add(new SimpleGrantedAuthority("PEOPLE_READ"));
                    allowed.add(new SimpleGrantedAuthority("PEOPLE_EDIT"));
                }

                default -> {
                    // Group not on allowlist: grant no authority.
                }
            }
        }
        return allowed;
    };
}
```

This snippet is **a method inside the configuration class**; place the additional imports at the top of the actual Java file. Do not paste `import` statements inside the class body.

To operate safely, ensure:

1. Users cannot modify the membership of `app_readers`/`app_editors` themselves.
2. `ou=groups` is a **trusted** branch; never widen the search base to user-created groups.
3. Group `cn` names follow a stable naming convention and cannot be arbitrarily renamed or duplicated.
4. When multiple valid groups match, results are combined into a `Set` to avoid duplicate authorities.
5. An LDAP failure during group lookup never degrades into granting broader default permissions. Never `catch Exception` and fall back to granting `PEOPLE_EDIT`.

**Note:** `searchSubtree(false)` examines only groups directly under `ou=groups`, matching the LDIF layout above. If groups live in nested sub-OUs, subtree search may be needed, but that widens the authority scope—re-verify the allowlist and ACLs accordingly.

### 6.2. Why Separate `LDAP_` from `PEOPLE_`?

Avoid blindly promoting every group CN to a Spring authority:

```text
LDAP group cn=app_readers  ---> LDAP_APP_READERS (metadata)
                                   |
                                   v
                             mapping allowlist
                                   |
                                   v
                                PEOPLE_READ
```

That way, renaming or moving an LDAP group cannot silently invent new application permissions without an explicit mapping decision. The system can also introduce granular authorities such as `PEOPLE_EXPORT`, `GROUP_MANAGE`, or `AUDIT_READ` without tying them directly to arbitrary group names.

**Remaining boundary:** if someone has privileges to create, rename, or move groups **inside the trusted `ou=groups` branch** and add `member` values, they can still affect authorization. Therefore, directory ACLs and group governance procedures are part of the security boundary, not just the Java `switch` statement.

## 7. Integrating LDAP Bind with AuthenticationManager

Spring Security 6.5+ provides `LdapBindAuthenticationManagerFactory`. It uses `ContextSource` to locate the user, authenticates via LDAP Bind, and then calls the configured `LdapAuthoritiesPopulator`.

**Continue adding to `LdapSecurityConfiguration`:**

```java
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;

@Bean("ldapAuthenticationManager")
AuthenticationManager ldapAuthenticationManager(
        @Qualifier("securityLdapContextSource")
        BaseLdapPathContextSource source,
        LdapAuthoritiesPopulator applicationAuthorities) {

    LdapBindAuthenticationManagerFactory factory =
            new LdapBindAuthenticationManagerFactory(source);

    factory.setUserSearchBase("ou=people");
    factory.setUserSearchFilter(
            "(&(objectClass=inetOrgPerson)(uid={0}))");
    factory.setLdapAuthoritiesPopulator(applicationAuthorities);

    return factory.createAuthenticationManager();
}
```

In this example:

- `factory.setUserSearchBase("ou=people")`: searches for accounts in the branch **relative to the context source's base DN**.
- `(uid={0})`: filters by the **login username** entered by the user. This is not a DN; the search locates the matching entry's DN.
- `BindAuthenticator` performs an LDAP Bind using the **discovered DN** and the password submitted by the user; it never reads `userPassword` into Java for comparison.
- After successful authentication, `applicationAuthorities` queries group memberships and returns allowlisted authorities.
- If multiple entries share the same `uid` within the search scope, never treat the match as an unambiguous identity. The directory must enforce uniqueness or tenant scoping.

**Never** replace `setUserSearchFilter(...)` with a string concatenated from HTTP input such as `"(uid=" + username + ")"`. Keep the fixed filter with placeholder `{0}` so Spring Security escapes the search value internally. Also never accept a complete `userDn` from the frontend or let clients select containers outside the permitted scope.

### 7.1. When DN Patterns Are Fixed

Spring Security also supports:

```java
factory.setUserDnPatterns("uid={0},ou=people");
```

Use this only when **every user** genuinely follows that exact DN pattern within a fixed container boundary. In directories with entries like `cn=Lan Nguyen,ou=employees,...` or multiple OUs, **user search** is more appropriate because the app must discover the actual DN. Do not enable multiple user-lookup strategies simultaneously without understanding their evaluation order and search scope.

## 8. Protecting HTTP Endpoints with Authorities

After authentication, Spring Security produces an `Authentication` holding the principal and `GrantedAuthority` collection. A `SecurityFilterChain` uses those authorities to guard read and write operations.

**Add to `LdapSecurityConfiguration`:**

```java
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain securityFilterChain(
        HttpSecurity http,
        @Qualifier("ldapAuthenticationManager")
        AuthenticationManager ldapAuthenticationManager) throws Exception {

    http.authenticationManager(ldapAuthenticationManager);

    http.authorizeHttpRequests(authorization -> authorization
            .requestMatchers("/login", "/error").permitAll()
            .requestMatchers(HttpMethod.GET,
                    "/api/people", "/api/people/**")
                .hasAuthority("PEOPLE_READ")
            .requestMatchers(HttpMethod.POST,
                    "/api/people", "/api/people/**")
                .hasAuthority("PEOPLE_EDIT")
            .anyRequest().authenticated());

    // Demo uses form login + session; keep default CSRF protection.
    http.formLogin(Customizer.withDefaults());

    return http.build();
}
```

This snippet governs **GET** and **POST** under `/api/people`. Production apps must also define rules for `PUT`, `PATCH`, `DELETE`, and admin endpoints; `anyRequest().authenticated()` only requires a valid account and **does not** mean other endpoints have fine-grained functional authorization.

Expected behavior:

| HTTP request | Lan: `PEOPLE_READ` | Binh: `PEOPLE_READ` + `PEOPLE_EDIT` |
|---|---|---|
| `GET /api/people/lan` | Allowed | Allowed |
| `POST /api/people/lan` | Denied because `PEOPLE_EDIT` is missing | Allowed **if** CSRF token and business rules are valid |
| `GET /api/unknown` | May pass authentication | May pass authentication; controller may return 404 |

**About CSRF:** this example uses form login and session cookies, so keep CSRF protection enabled. A POST with `PEOPLE_EDIT` but no CSRF token will still receive **403**. Never disable CSRF just to make a POST test pass easily; if building a stateless API with bearer tokens, that is a separate authentication design requiring its own configuration and review.

**About HTTP status codes:** with form login, unauthenticated browser requests typically redirect to the login page; authenticated requests lacking the required authority are denied (typically 403). Do not assume every unauthenticated request returns 401 when form login is active.

## 9. Connecting Business Features with Spring Data LDAP

The HTTP security layer and the LDAP data-access layer serve separate purposes:

```text
                 Spring Security
                       |
            Authentication + authority mapping
                       |
                       v
               SecurityFilterChain
                       |
                   Controller
                       |
               Business service
                       |
            LdapTemplate / Repository
                       |
                 LDAP directory
```

A business method may need to read user profile details after login. Use an explicitly configured `LdapTemplate` bean running with a **least-privilege service identity**—do not assume it automatically reuses the logged-in user's credentials.

### 9.1. Read-Only DTO and Safe DN Lookup

**`PersonCard.java`**

```java
package com.example.ldap.directory;

public record PersonCard(String uid, String fullName, String email) {}
```

**`PersonDirectoryReader.java`**

```java
package com.example.ldap.directory;

import javax.naming.Name;
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import javax.naming.NamingException;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;
import org.springframework.stereotype.Repository;

@Repository
public class PersonDirectoryReader {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryReader(
            @Qualifier("directoryLdapTemplate") LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public PersonCard findByUid(String uid) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("uid must not be blank");
        }

        Name relativeDn = LdapNameBuilder.newInstance("ou=people")
                .add("uid", uid)
                .build();

        AttributesMapper<PersonCard> mapper = attrs ->
                new PersonCard(
                        required(attrs, "uid"),
                        required(attrs, "cn"),
                        optional(attrs, "mail"));

        return ldapTemplate.lookup(relativeDn, mapper);
    }

    private static String required(Attributes attrs, String key)
            throws NamingException {
        Attribute attribute = attrs.get(key);
        if (attribute == null || attribute.size() == 0) {
            throw new IllegalStateException("Missing attribute: " + key);
        }
        return (String) attribute.get();
    }

    private static String optional(Attributes attrs, String key)
            throws NamingException {
        Attribute attribute = attrs.get(key);
        return attribute == null || attribute.size() == 0
                ? null : (String) attribute.get();
    }
}
```

Corresponding bean, added to `LdapSecurityConfiguration`:

```java
import org.springframework.ldap.core.LdapTemplate;

@Bean("directoryLdapTemplate")
LdapTemplate directoryLdapTemplate(
        @Qualifier("securityLdapContextSource")
        DefaultSpringSecurityContextSource source) {
    return new LdapTemplate(source);
}
```

In this small example, `directoryLdapTemplate` reuses the **service lookup identity** configured in `DefaultSpringSecurityContextSource`. It does not bind as the end user to read entries; Spring Security has already authenticated the user **before** the controller executes. If your application uses a separate service account for data access, define a separate `ContextSource` and `LdapTemplate` with qualifiers and assign appropriate ACLs.

**Note on DNs:** the `findByUid` example only holds if your naming convention really is `uid=<login>,ou=people`. In directories with different DN layouts, search by `uid` using `LdapQueryBuilder` with a safe filter rather than guessing DNs via string assembly.

### 9.2. Wiring the HTTP Controller to Authorities

**`PersonController.java` — GET example**

```java
package com.example.ldap.api;

import com.example.ldap.directory.PersonCard;
import com.example.ldap.directory.PersonDirectoryReader;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/people")
public class PersonController {

    private final PersonDirectoryReader directory;

    public PersonController(PersonDirectoryReader directory) {
        this.directory = directory;
    }

    @GetMapping("/{uid}")
    public PersonCard get(@PathVariable String uid) {
        return directory.findByUid(uid);
    }
}
```

When an authenticated browser sends `GET /api/people/lan`, Spring Security checks `PEOPLE_READ` **before** invoking the controller; the controller then queries the directory. This example omits a POST handler, so POST requests will fail or have no handler even with the authority granted—add dedicated write logic and validation if you want to test real POST updates.

If you use a Spring Data LDAP `LdapRepository<PersonEntry>` instead of `LdapTemplate`, HTTP protection works **identically**. Just ensure the repository uses the **intended `ContextSource`/`LdapTemplate`** when multiple service and security beans target different LDAP endpoints.

## 10. Distinguishing Application Authorities from LDAP Server ACLs

Even when Spring Security grants `PEOPLE_EDIT`, the LDAP server can reject a write if the `LdapTemplate` bind identity lacks permission to modify `mail` or the target DN. That is **not a group-mapping bug**, but a **directory-layer ACL enforcement**.

```text
Lan logs in -> PEOPLE_READ
                   |
                   v
            GET /api/people/lan -> Security allows
                   |
                   v
              LDAP service account
                   |
                   v
          LDAP ACL: allowed to read uid/cn/mail

Binh logs in -> PEOPLE_EDIT
                   |
                   v
            POST /api/people/lan -> Security allows
                   |
                   v
              LDAP service account
                   |
                   v
          LDAP ACL: read-only -> MODIFY DENIED
```

Production architecture must explicitly define the **LDAP write identity**: either a dedicated account permitted to modify approved attributes and branches, or a server-supported delegation mechanism. Never grant admin write rights to the lookup account simply to make a POST demo work.

| Layer | Responsible component | If bypassed |
|---|---|---|
| HTTP authentication | Spring Security | Unauthenticated requests can reach the API |
| App authorities | Spring Security mapping + authorization | Authenticated users without privileges can call sensitive features |
| Business rules | Business service | Valid roles can modify the wrong entry or tenant |
| LDAP ACL/schema | LDAP server | Service account can exceed its scope or write invalid data |
| Audit, logging, monitoring | Application and directory | Difficult to investigate role grants, group edits, and auth failures |

When an API permits updating entries, `PEOPLE_EDIT` alone is also **insufficient** if tenant limits, ownership rules, approval workflows, or optimistic concurrency apply. Enforce those conditions in the service layer and, where needed, via conditional writes on the LDAP server.

## 11. What If the Directory Uses `posixGroup.memberUid`?

Not every directory stores group members as DNs. There are two common models:

| Group ObjectClass | Member Attribute | Value Type |
|---|---|---|
| `groupOfNames` | `member` | Full DN of the user |
| `groupOfUniqueNames` | `uniqueMember` | Name and Optional UID, typically representing a DN |
| `posixGroup` | `memberUid` | Login username, e.g., `lan` |

With `posixGroup`, the populator filter must use **`{1}`** (login), not `{0}` (DN):

```java
DefaultLdapAuthoritiesPopulator posixGroups =
        new DefaultLdapAuthoritiesPopulator(source, "ou=posixGroups");
posixGroups.setGroupSearchFilter(
        "(&(objectClass=posixGroup)(memberUid={1}))");
posixGroups.setGroupRoleAttribute("cn");
```

`posixGroup` can also have **primary group** membership indicated by the user's `gidNumber`; that primary group **does not necessarily appear in `memberUid`**. Therefore, `(memberUid={1})` may miss POSIX primary-group memberships. If application permissions depend on primary groups, resolve `gidNumber` → group and uniqueness explicitly rather than assuming `DefaultLdapAuthoritiesPopulator` handles it.

Do not mix `member` and `memberUid` in the same filter without verifying actual server schemas and ACLs. Each directory backend may need its own populator or custom strategy.

## 12. Nested Groups, `memberOf`, and Limitations

For direct membership:

```text
uid=lan  -->  cn=app_readers
```

`DefaultLdapAuthoritiesPopulator` finds groups whose `member` matches Lan's DN. If LDAP uses **nested groups**:

```text
uid=lan
   |
   v
cn=team_a (member=uid=lan,...)
   |
   v
cn=app_editors (member=cn=team_a,...)
```

then `(member=uid=lan,...)` on `app_editors` **does not expand transitive memberships automatically**. Spring Security includes `NestedLdapAuthoritiesPopulator` in some versions, or specific directories offer specialized matching rules; evaluate cycle handling, permissions, and query cost before enabling them.

With **Active Directory**, the `memberOf` backlink attribute or matching rule `1.2.840.113556.1.4.1941` can support nested queries under certain conditions, but that is AD-specific behavior, **not** a universal LDAP standard. Features and limits like `tokenGroups` and `member` range retrieval also require following AD documentation.

**Do not authorize purely based on a `memberOf` attribute appearing in a DTO** unless you have verified that it is server-maintained, synchronized, and complete. Some OpenLDAP deployments require specific plugins/overlays for backlinks, and some memberships come from primary groups or nesting that a simple filter will miss.

## 13. Membership Updates and Authority Freshness

An important question: "If an admin removes Lan from `app_readers`, does Lan immediately lose `PEOPLE_READ`?"

Not necessarily. A typical timeline looks like this:

```text
09:00 Lan logs in
      LDAP groups -> PEOPLE_READ
      Spring Security stores Authentication in session

09:15 Admin removes member=uid=lan from cn=app_readers

09:16 Lan uses existing session
      Authorities in SecurityContext may still contain PEOPLE_READ

10:00 Lan logs out / logs back in
      Fresh group lookup -> no longer has PEOPLE_READ
```

Spring Security does not automatically requery LDAP groups **before every request** just because a directory group changed. For sensitive systems, define clear policies:

1. Appropriate session lifetimes and reauthentication requirements.
2. Session invalidation or refresh on critical permission-revocation events.
3. Explicit TTLs and eviction when caching authorities; never accidentally prolong revoked permissions.
4. Consistency expectations between writable LDAP primaries and read replicas.
5. Auditing who added/removed members, when changes took effect, and which users were affected.

**Never rely solely on `exists(member)` as a permission "lock"**; membership can change right after the check. For high-privilege actions, consider re-verifying at execution time against an authoritative source/workflow rather than trusting long-lived sessions alone.

### 13.1. Safe Group Membership Modification

When business logic needs to add a user to `groupOfNames`, use `LdapTemplate.modifyAttributes` with `ADD_ATTRIBUTE` to **append one value** instead of reading and calling `REPLACE_ATTRIBUTE` on the entire list:

```java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;
import org.springframework.ldap.core.LdapTemplate;

void addMember(LdapTemplate ldapTemplate,
               Name relativeGroupDn, Name fullUserDn) {

    ModificationItem item = new ModificationItem(
            DirContext.ADD_ATTRIBUTE,
            new BasicAttribute("member", fullUserDn.toString()));

    ldapTemplate.modifyAttributes(
            relativeGroupDn, new ModificationItem[] {item});
}
```

Here, the **group DN** passed to the template is **relative to `ContextSource.base`**, whereas the **member DN** inside `groupOfNames.member` is the **full DN**. Never swap the two.

Updating membership requires a service account with appropriate ACLs, existence checks for the user and group, and concurrency handling. Do not expose role-granting operations on the same endpoint to users who only hold `PEOPLE_EDIT` unless they are explicitly authorized to manage permissions.

## 14. Testing Authentication and Authority Mapping

### 14.1. Integration Test with a Test LDAP Directory

Once you have a test server loaded with the sample LDIF and test user passwords, invoke `AuthenticationManager` directly to verify both **Bind + group mapping**.

**`LdapAuthenticationIT.java`**

```java
package com.example.ldap.security;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class LdapAuthenticationIT {

    @Autowired
    @Qualifier("ldapAuthenticationManager")
    AuthenticationManager authenticationManager;

    @Test
    void lanCanReadButCannotEdit() {
        Authentication result = authenticationManager.authenticate(
                new UsernamePasswordAuthenticationToken(
                        "lan", "only-for-test-lan"));

        assertTrue(result.isAuthenticated());
        assertTrue(hasAuthority(result, "PEOPLE_READ"));
        assertFalse(hasAuthority(result, "PEOPLE_EDIT"));
    }

    @Test
    void binhCanReadAndEdit() {
        Authentication result = authenticationManager.authenticate(
                new UsernamePasswordAuthenticationToken(
                        "binh", "only-for-test-binh"));

        assertTrue(result.isAuthenticated());
        assertTrue(hasAuthority(result, "PEOPLE_READ"));
        assertTrue(hasAuthority(result, "PEOPLE_EDIT"));
    }

    @Test
    void wrongPasswordCannotAuthenticate() {
        assertThrows(AuthenticationException.class, () ->
                authenticationManager.authenticate(
                        new UsernamePasswordAuthenticationToken(
                                "lan", "incorrect-password")));
    }

    private static boolean hasAuthority(
            Authentication authentication, String authority) {
        return authentication.getAuthorities().stream()
                .anyMatch(a -> authority.equals(a.getAuthority()));
    }
}
```

**Prerequisites:** the test server must support LDAPS with a valid trust chain; fixtures must be fully loaded; the service lookup DN/password must match test-only data; and Spring must define the manager bean as configured. This is an **integration test**, not a standalone unit test that can run without an LDAP server.

Never try to verify passwords by calling `ldapTemplate.lookup("userPassword")`. Even if the server returns a hashed value, the application must not reimplement password verification logic locally; Bind is the server-side authentication mechanism.

### 14.2. Authority and Trust-Boundary Test Matrix

| Case | Expectation |
|---|---|
| `lan` + valid password | Authentication succeeds with `PEOPLE_READ` |
| `lan` + wrong password | Authentication fails; no valid session created |
| `binh` + valid password | Granted `PEOPLE_READ` and `PEOPLE_EDIT` |
| Valid user not in any allowlisted group | Authentication may succeed, but no business authorities granted |
| Group `cn=admins` exists outside allowlist | Does not become `PEOPLE_EDIT` or admin privilege |
| Group has `member` with a different DN sharing the same `uid` | Not mistakenly matched as a group member |
| User moved from `app_readers` to `app_editors` | After reauthentication, authorities reflect the new group |
| User removed from group while session is active | Verify designed session/refresh/revocation policy |
| LDAP group search lacks permissions | Never grants elevated authorities; logs/metrics classify the failure |
| LDAP server unreachable | Never falls back to bypassing authentication |
| Login input contains `*`/`(`/`)` | Prevents LDAP filter injection or logging into the wrong account |
| Group schema switched to `posixGroup.memberUid` | Must switch filter to `{1}` and verify primary group handling |
| HTTP GET with READ authority | Reaches handler once authenticated |
| HTTP POST missing EDIT or CSRF token | Rejected by the appropriate layer |
| LDAP ACL denies write operation | App authority cannot bypass directory-side ACLs |

### 14.3. HTTP Tests Do Not Replace LDAP Tests

With `spring-security-test`, tests using `@WithMockUser(authorities = "PEOPLE_READ")` verify the `SecurityFilterChain` but **bypass LDAP Bind and group loading**. For example:

```java
@Test
@WithMockUser(authorities = "PEOPLE_READ")
void readAuthorityCanAccessGet() throws Exception {
    // With MockMvc configured with controller and test data:
    mockMvc.perform(get("/api/people/lan"))
            .andExpect(status().isOk());
}
```

JUnit/MockMvc/`WithMockUser` imports and controller fixtures are omitted in this illustrative snippet. If the controller calls LDAP directly, the test also needs a mocked `PersonDirectoryReader` or a test directory. This test only verifies **HTTP authorization rules**—it does not verify that `member={0}` returns the right groups.

A complete test suite needs **both layers**: `AuthenticationManager` integration tests against a real directory and web authorization tests with mocked principals/authorities. Never infer whole-system security from only one layer of tests.

## 15. Common Integration Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Wrong password still reads user via `LdapTemplate` | Confusing service lookup with authentication | Use LDAP Bind via `AuthenticationManager` |
| Login succeeds with empty authorities | Wrong group search base/filter, missing read ACL, or user not in group | Check `member={0}`, ACLs, and container |
| `groupOfNames.member` stores `lan` | Schema mismatch: requires DN, not login | Store the user's full DN |
| `posixGroup.memberUid` fails to match | Using `member={0}` instead of `memberUid={1}` | Choose the filter matching the membership schema |
| Group `app_editors` does not become `PEOPLE_EDIT` | Wrong prefix/case mapping or allowlist | Verify `LDAP_APP_EDITORS` and explicit mapping path |
| User belongs to a nested group but lacks authority | Populator only searches direct membership | Use a dedicated nested-group strategy and test thoroughly |
| Spring Security guards HTTP, yet LDAP modify is denied | Service account lacks write ACL | Design a dedicated write identity/ACL |
| User removed from group still retains permissions | `SecurityContext`/session or cache is stale | Apply reauthentication, session revocation, and proper TTLs |
| Two users share the same `uid` across multiple OUs | User search does not guarantee uniqueness | Enforce tenant/base boundaries and uniqueness |
| `PKIX path building failed` | Java does not trust the server certificate | Fix CA/truststore; never disable TLS verification |
| POST endpoint returns 403 for an editor | May be missing CSRF token despite right authority | Check CSRF + role before blaming group mapping |
| `@WithMockUser` tests pass while real login fails | HTTP tests skip LDAP Bind | Run `AuthenticationManager` integration tests |
| App lets self-created groups grant admin rights | Unrestricted group search and mapping | Restrict to trusted group OU + allowlist + LDAP ACLs |
| Repository uses wrong/different environment context | Multiple `ContextSource`/`LdapTemplate` beans lack qualifiers | Qualify beans/endpoints explicitly and test |

Another notable pitfall is **catching all LDAP exceptions and returning "no roles"**. In some cases, lacking group-read permissions or hitting network failures produces an empty authority set; while functionally *fail closed*, the application should still report an **authentication/authorization service failure** rather than treating the user as a valid "no-group" account when operational investigation is needed.

## 16. Production Security and Operations

### 16.1. Deployment Checklist

1. **Connect over valid TLS:** LDAPS or StartTLS with certificate trust, hostname verification, and explicit timeouts; never send user passwords in cleartext.
2. **Least-privilege lookup account:** sufficient to read attributes needed for user lookup and group search, unable to modify admin groups.
3. **Bounded user search:** explicit `ou=people`/tenant, parameterized filters, never trust client-supplied DNs; enforce uniqueness.
4. **True user Bind:** let the LDAP server verify passwords; never fetch `userPassword` into Java.
5. **Schema-accurate membership:** `member`/`uniqueMember` as DNs or `memberUid` as login IDs; account for nested/primary groups.
6. **Group → authority allowlist:** allow only trusted groups to mint authorities; never auto-grant `ROLE_ADMIN` from arbitrary names.
7. **Full endpoint authorization:** GET/POST/PUT/PATCH/DELETE, tenant/ownership checks, CSRF or token policy matching your auth mechanism.
8. **LDAP-side ACLs:** never treat a web `GrantedAuthority` as permission to modify arbitrary DNs/attributes in the directory.
9. **Authority lifecycle management:** sessions, caching, revocation, replication lag, and reauthentication when memberships change.
10. **Auditing and monitoring:** login successes/failures, group-lookup failures, denied requests, membership edits; never log passwords, raw filters, or sensitive data.

### 16.2. Observing the Login Flow Without Leaking Information

A trace might look like:

```text
authentication.login
  ldap.user_search             [success / not_found / ambiguous]
  ldap.user_bind               [success / bad_credentials / connection_error]
  ldap.group_search            [success / denied / connection_error]
  app.authority_mapping        [groups_matched / authorities_granted]
  web.authorization           [allowed / denied]
```

These are **illustrative** span/event names—Spring Security and Spring LDAP do not emit all of these spans by default. When adding instrumentation, never place usernames, full DNs, emails, passwords, session IDs, or raw LDAP filters in high-cardinality metric tags or unredacted logs.

**Classify errors cleanly:** a bad password differs from an unreachable LDAP server; a user belonging to no groups differs from a group search denied by ACLs. Accurate internal classification aids operations without leaking sensitive details to callers.

## 17. Extension Exercises

1. Add `uid=mai` under `ou=people` without assigning any group; verify **login succeeds while GET is denied**.
2. Add Lan to `app_editors`; log out and back in, and confirm Lan receives `PEOPLE_EDIT`. Then remove the membership, test with the existing session, and explain why a revocation policy is necessary.
3. Switch the group model to `posixGroup` with `memberUid=lan`; change the filter to `memberUid={1}` and verify results. Explain the difference when permissions derive from a primary group's `gidNumber`.
4. Add `cn=admins` under `ou=groups` and add Lan to it. Prove that the **current allowlist does not grant admin privileges**.
5. Restrict the lookup account to read only `uid`/`cn` under `ou=people` and `cn`/`member` under `ou=groups`; verify password authentication works while an attempted group modification is rejected by LDAP ACLs.
6. Measure user search, Bind, and group-loading latency on a test directory. Compare group counts, search scopes, and index impact on login time.
7. Add a `DELETE /api/people/{uid}` endpoint with **no default permission**; define its dedicated authority, business rules, conditional writes, and ACLs before implementing.

## 18. Self-Assessment Questions

1. At which step in the login flow do Spring Data LDAP repositories and Spring Security LDAP differ?
2. Why does a successful `LdapTemplate.lookup("uid=lan,...")` not prove that Lan's password is correct?
3. For `groupOfNames`, which attribute holds members and what value format does it require?
4. How do `{0}` and `{1}` differ in `DefaultLdapAuthoritiesPopulator.setGroupSearchFilter(...)`?
5. Why should you use an allowlist `LDAP_APP_EDITORS → PEOPLE_EDIT` instead of turning every group name into an authority?
6. After Bind succeeds for a user with no groups, how should the application treat authentication versus authorization?
7. Why does `PEOPLE_EDIT` not automatically allow `LdapTemplate.modifyAttributes` if the LDAP service account lacks ACLs?
8. When a user is removed from a group, do active Spring Security sessions update their authorities immediately?
9. Why can `memberUid={1}` miss primary-group memberships in POSIX schemas?
10. What does `@WithMockUser` test, and what does it fail to test?
11. Why must CSRF not be disabled casually when using form login/sessions?
12. How do you verify that users cannot create their own groups to obtain admin privileges?

**Key takeaway:** build a flow that uses **LDAP Bind for authentication**, **schema-accurate group lookup**, **allowlisted group-to-GrantedAuthority mapping**, and **Spring Security plus LDAP ACL enforcement** for endpoints and data. Use `LdapTemplate`/Spring Data LDAP repositories for DN/schema-driven CRUD, never treating entry lookup as proof of login. Always distinguish group member DNs from login usernames, account for nested groups and revocation lag, enforce valid TLS, test both Bind and HTTP authorization, and never promote arbitrary group names into privileged roles.

### References

- Spring Security — [LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): Bind authentication, user search, and group authorities.
- Spring Security API — [`LdapBindAuthenticationManagerFactory`](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/ldap/LdapBindAuthenticationManagerFactory.html): creating an `AuthenticationManager` using LDAP Bind.
- Spring Security API — [`DefaultLdapAuthoritiesPopulator`](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/ldap/userdetails/DefaultLdapAuthoritiesPopulator.html): group search base, `{0}` DN, `{1}` username, role attribute/prefix.
- Spring Security API — [`DefaultSpringSecurityContextSource`](https://docs.spring.io/spring-security/site/docs/6.5.x/api/org/springframework/security/ldap/DefaultSpringSecurityContextSource.html): context source for LDAP security, URL/base DN, and Bind authentication.
- Spring Security — [Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `SecurityFilterChain`, `hasAuthority`, request matchers.
- Spring LDAP — [Basic Usage](https://docs.spring.io/spring-ldap/reference/spring-ldap-basic-usage.html): `LdapTemplate` and `ContextSource`.
- Spring Data LDAP — [Repositories](https://docs.spring.io/spring-data/ldap/reference/ldap/repositories.html): ODM entities, `LdapRepository`, and LDAP access.
- IETF [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513): LDAP Bind, authentication mechanisms, and credential protection.
- IETF [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515) and [RFC 4519 — LDAP Schema for User Applications](https://www.rfc-editor.org/rfc/rfc4519): safe filters, `groupOfNames`/`member`.
- IETF [RFC 2307 — LDAP as a Network Information Service](https://www.rfc-editor.org/rfc/rfc2307): `posixGroup`, `memberUid`, `gidNumber`, and POSIX groups.
