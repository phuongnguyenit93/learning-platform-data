# Distinguishing the Data Access Layer from the Authentication and Authorization Layers

In a Java application using **Spring Data LDAP**, an LDAP directory service can serve as both the store for user profiles and the source for verifying login accounts. Although they communicate with the same directory server, **data access**, **authentication**, and **authorization** are three distinct responsibilities. Separating them clearly helps the application avoid confusing "an entry was found" with "that person is logged in", or "the LDAP connection succeeded" with "the user is allowed to view the data".

This lesson belongs to the **Spring Security** topic in the `SPRING_DATA_LDAP` module: focusing on the boundary of responsibilities between the repository/`LdapTemplate` model, identity verification checks, and access-control decisions. Knowledge of DNs, `objectClass`, schemas, filters, CRUD, and connection security is placed in the context of a real-world HTTP application.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Identify which component **reads/writes LDAP entries**, which component **verifies login credentials**, and which component **allows or denies an operation**.
- Distinguish between the **DN of the service account used for the LDAP connection**, the **DN of the authenticating user**, the **DN of the data entry**, and the **authority/role of the login session**.
- Trace the HTTP processing flow through `SecurityFilterChain`, the LDAP authentication provider, `SecurityContext`, and the repository.
- Configure a Spring Boot + Spring Security + Spring Data LDAP example in a way that keeps authentication and data access separate.
- Explain scenarios that return HTTP `401`, HTTP `403`, missing LDAP permissions, and why a successful search does not mean authenticated.

## 2. What Do the Three Layers Actually Do?

| Layer | Question to answer | Common Spring components | Outcome |
| --- | --- | --- | --- |
| **Data access** | "Which entry in the LDAP tree should be read, searched, created, or updated?" | Spring Data LDAP `LdapRepository`, Spring LDAP `LdapTemplate`, `LdapContextSource`, `@Entry` entity | Entry, attributes, list of results, or LDAP error. |
| **Authentication** | "Is the request sender really the identity they claim to be?" | Spring Security `AuthenticationManager`, LDAP authentication provider, bind authentication | A valid `Authentication` or an authentication error. |
| **Authorization** | "Does the authenticated identity have permission to perform this action?" | `SecurityFilterChain`, `authorizeHttpRequests`, `@PreAuthorize`, `GrantedAuthority` | Allow or deny access to the resource/operation. |

The three layers are related, but they do not replace one another:

- `personRepository.findByUid("lan")` returning an entry proves that **the data was found**; it does not prove that the API caller is `lan`.
- An LDAP bind with a valid password proves that the directory **accepts an identity**; that alone does not prove that this identity is allowed to call `DELETE /api/people/lan`.
- `hasRole("ADMIN")` checks permissions in Spring Security; it does not automatically grant the LDAP connection account write permissions that the directory server has not allowed.

When we say "Spring Security integrates with LDAP", LDAP can act as **a source of authentication and permission groups**. When we say "Spring Data LDAP integrates with LDAP", LDAP acts as **a hierarchically structured data source**. Both roles can use the same server and schema, yet perform different tasks.

## 3. Three Types of Identity and Two Access-Control Mechanisms

Suppose the example directory has the following tree:

~~~text
dc=example,dc=org
├── ou=people
│   └── uid=lan
├── ou=groups
│   └── cn=DIRECTORY_READER
└── ou=services
    └── cn=app-reader
~~~

Values to distinguish:

| Value | Example | When is it used? |
| --- | --- | --- |
| **Service account DN (service/bind DN)** | `cn=app-reader,ou=services,dc=example,dc=org` | The application binds itself to search, read entries, and operate through repositories/`LdapTemplate`. |
| **Authenticating user's DN** | `uid=lan,ou=people,dc=example,dc=org` | Spring Security uses it in the bind operation to authenticate user `lan`. |
| **Data entry DN** | `uid=lan,ou=people,dc=example,dc=org` | Identifies an entry when searching/updating in LDAP; it may match the login account DN, but the DN itself does not prove identity. |
| **User authority** | `ROLE_DIRECTORY_READER` | Spring Security uses it to decide whether calling an API or method is allowed. |

**Application-level permissions** and **LDAP server ACLs** are two separate enforcement layers:

1. Spring Security checks the HTTP user's request—for example, whether `lan` has the `ROLE_DIRECTORY_READER` authority before being allowed to call the profile-reading endpoint.
2. The LDAP server checks the ACL corresponding to **the identity actually bound on the LDAP connection**—for example, whether `cn=app-reader,...` is allowed to read the `cn` attribute of the entry.

Because `LdapTemplate`/repositories normally use an `LdapContextSource` configured with a service account, the directory server will apply the **service account's** ACL for that data operation. Spring Security **does not automatically propagate each request's identity** to all LDAP operations. Performing LDAP access on behalf of the end user requires dedicated design and configuration, including how credentials and connection contexts are managed.

## 4. Flow from an HTTP Request to LDAP

~~~mermaid
flowchart TD
    A["Client sends HTTP request"] --> B["Spring Security: SecurityFilterChain"]
    B --> C{"Authenticated?"}
    C -- "No" --> D["AuthenticationManager"]
    D --> E["Look up user DN and bind to authenticate via LDAP"]
    E --> F{"Directory accepts?"}
    F -- "No" --> G["HTTP 401 / corresponding login mechanism"]
    F -- "Yes" --> H["Authentication + GrantedAuthority"]
    H --> I["Check authorization rules"]
    C -- "Yes" --> I
    I --> J{"Authorized?"}
    J -- "No" --> K["HTTP 403"]
    J -- "Yes" --> L["Controller / Service"]
    L --> M["Spring Data LDAP: Repository / LdapTemplate"]
    M --> N["Connect to LDAP using service bind DN"]
    N --> O["LDAP server checks ACL and processes entry"]
    O --> P["Return data or LDAP error"]
~~~

The diagram illustrates an application using Spring Security for HTTP and a separate account for data access. With HTTP Basic, Spring Security can authenticate Basic credentials across multiple requests; with sessions, OAuth2, or JWT, how `Authentication` is established differs. **The common point** is that before invoking a business service, Spring Security must decide whether the request is allowed.

### Distinguishing the Two Bind Operations

**Bind for user authentication:** Spring Security receives the username and password provided by the user, searches for or constructs the user's DN according to the schema, and then attempts to bind under that identity. If the server accepts the bind, authentication succeeds. Depending on the configuration, *searching for the DN* may require a service account with search permissions.

**Bind for reading data:** `LdapRepository`/`LdapTemplate` usually uses a `ContextSource` preconfigured with a service account. Calling `findByUid("lan")` searches for the entry using an LDAP filter without checking `lan`'s login password. If the application allows modifying entries, the ACL of the currently bound account must still permit writes.

Do not store or read the `userPassword` attribute and compare strings yourself to "log in". Use Spring Security's LDAP authentication mechanism appropriate for your directory. In addition to bind authentication, Spring Security also supports password comparison when specifically required, provided you understand the schema, hash format, directory policies, and how secrets are protected.

## 5. Example: Spring Boot 3.x, Spring Security 6.x, and Spring Data LDAP

The following example uses an illustrative schema with `inetOrgPerson` under `ou=people` and `groupOfUniqueNames` under `ou=groups`. Business rule: only users belonging to the `DIRECTORY_READER` group may call the profile-reading endpoint. Adjust attribute names, DNs, and groups if using Active Directory or an LDAP server with a different schema.

### 5.1. Declaring Dependencies

Gradle Kotlin DSL example:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.security:spring-security-ldap")
    implementation("org.springframework.boot:spring-boot-starter-web")
}
~~~

`spring-boot-starter-data-ldap` provides the LDAP data-access components, and `spring-security-ldap` provides LDAP authentication integration; Spring Boot manages compatible dependency versions. In a real application, use supported versions and consult the documentation for the exact version being deployed.

### 5.2. Configuring the Shared Connection Source

`application.yml`:

~~~yaml
spring:
  ldap:
    urls: ${LDAP_URL:ldaps://ldap.example.org:636}
    base: ${LDAP_BASE_DN:dc=example,dc=org}
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Environment variable example:

~~~dotenv
LDAP_URL=ldaps://ldap.example.org:636
LDAP_BASE_DN=dc=example,dc=org
LDAP_BIND_DN=cn=app-reader,ou=services,dc=example,dc=org
LDAP_BIND_PASSWORD=<secret-provided-by-environment>
~~~

`spring.ldap.base` is the root for LDAP operations with relative DNs; `spring.ldap.username` and `spring.ldap.password` are the service identity/password for establishing connections. **They are not the HTTP user's username and password**. The directory must have the corresponding entries, branches, and ACLs for the example to run. Do not commit secrets to source code.

In production, use encrypted connections and verify the server certificate. `ldaps://` establishes TLS from the start; `ldap://` **does not automatically enable StartTLS** unless a separate connection strategy is configured.

### 5.3. Authenticating Users via Bind and Mapping Groups to Authorities

In this example, a user logs in using `uid`. Spring Security searches for the entry under `ou=people`, attempts a bind with the entered password, and then searches for groups in `ou=groups`. A group with `cn=DIRECTORY_READER` whose `uniqueMember` attribute contains the user's full DN will be mapped to `ROLE_DIRECTORY_READER`.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;
import org.springframework.security.ldap.userdetails.DefaultLdapAuthoritiesPopulator;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class DirectorySecurityConfiguration {

    @Bean
    AuthenticationManager ldapAuthenticationManager(
            BaseLdapPathContextSource contextSource) {
        var factory = new LdapBindAuthenticationManagerFactory(contextSource);
        factory.setUserSearchBase("ou=people");
        factory.setUserSearchFilter("(uid={0})");

        var groups = new DefaultLdapAuthoritiesPopulator(
            contextSource, "ou=groups");
        groups.setGroupSearchFilter("(uniqueMember={0})");
        groups.setGroupRoleAttribute("cn");
        groups.setRolePrefix("ROLE_");
        groups.setConvertToUpperCase(true);
        factory.setLdapAuthoritiesPopulator(groups);

        return factory.createAuthenticationManager();
    }

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http, AuthenticationManager ldapAuthenticationManager)
            throws Exception {
        http.authenticationManager(ldapAuthenticationManager)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/people/**")
                    .hasRole("DIRECTORY_READER")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
~~~

**Part-by-part breakdown:**

1. `setUserSearchBase("ou=people")` and `setUserSearchFilter("(uid={0})")` define how to locate the user's DN to attempt a bind. `{0}` is the username parameter handled by Spring Security LDAP's filter mechanism; never concatenate user input directly into a raw filter.
2. `DefaultLdapAuthoritiesPopulator` searches for groups by `uniqueMember` and extracts `cn`. With `cn=DIRECTORY_READER`, the `ROLE_` prefix produces `ROLE_DIRECTORY_READER`, matching the `hasRole("DIRECTORY_READER")` rule.
3. `http.authenticationManager(...)` attaches the LDAP authentication mechanism to the example security chain.
4. `httpBasic(...)` enables HTTP Basic for easy hands-on practice; real systems must protect all requests with HTTPS and choose an appropriate login mechanism.
5. `anyRequest().denyAll()` blocks undeclared endpoints. A validly authenticated user who does not belong to the required group will be denied access to `/api/people/**`.

The example assumes group entries have `objectClass=groupOfUniqueNames`, `cn=DIRECTORY_READER`, and `uniqueMember=uid=lan,ou=people,dc=example,dc=org`. If the directory uses `member`, `memberOf`, `sAMAccountName`, or a different nested-group strategy, update the group search/role mapping to match your schema. **Do not infer an ADMIN role from a DN name or from the existence of an entry.**

### 5.4. Accessing Data via Repository After Authorization

Entity in the data access layer:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class PersonEntry {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
}
~~~

Repository:

~~~java
import java.util.Optional;
import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    Optional<PersonEntry> findByUid(String uid);
}
~~~

Service with method-level access control, while returning only the attributes needed for the API:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

public record PersonView(String uid, String commonName) {}

@Service
public class PeopleService {
    private final PersonRepository repository;

    public PeopleService(PersonRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasRole('DIRECTORY_READER')")
    public PersonView findByUid(String uid) {
        PersonEntry person = repository.findByUid(uid)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND, "User not found"));
        return new PersonView(person.getUid(), person.getCommonName());
    }
}
~~~

Controller:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/people")
public class PeopleController {
    private final PeopleService service;

    public PeopleController(PeopleService service) {
        this.service = service;
    }

    @GetMapping("/{uid}")
    public PersonView byUid(@PathVariable String uid) {
        return service.findByUid(uid);
    }
}
~~~

Here, `SecurityFilterChain` protects the URL and `@PreAuthorize` protects the service method. `@EnableMethodSecurity` activates permission checks for methods invoked through a Spring proxy. With internal calls between methods inside the same object (*self-invocation*), the proxy may be bypassed; place permission checks at the appropriate service boundary.

Calling `repository.findByUid(uid)` is still a **data query**, not a login function. With `spring.ldap.base=dc=example,dc=org`, the entity's base `ou=people` is a relative path. Spring Data LDAP maps the DN and attributes according to the schema; the `@Id` annotation here is `org.springframework.ldap.odm.annotations.Id`.

> **Note on code snippets:** To present each class independently, the example places `PersonView`, `PeopleService`, `PersonEntry`, `PersonRepository`, `PeopleController`, and `DirectorySecurityConfiguration` in separate code blocks. When implementing, place each public type in its corresponding Java file, in the same package or organized across packages with proper imports and component scanning. Spring Security and LDAP configuration should also be adjusted to match your exact dependency versions and schema.

### 5.5. When Complex Queries Need `LdapTemplate`

`LdapTemplate` still belongs to the data layer. For example, to find user entries matching a `uid` supplied by the client:

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

LdapQuery query = LdapQueryBuilder.query()
    .base("ou=people")
    .where("uid").is(uid);
~~~

Queries handle escaping for filter values; to avoid LDAP filter injection, never build strings like `"(uid=" + uid + ")"` from untrusted input. When constructing DNs with dynamic data, use `LdapNameBuilder` or an equivalent DN API to handle special characters. **Safe filters only protect query syntax; they do not replace data-access authorization checks.**

## 6. Authentication, Authorization, and LDAP ACLs in One Scenario

Suppose there are three users:

- **Lan:** correct LDAP password, belongs to the `DIRECTORY_READER` group.
- **Minh:** correct LDAP password, does not belong to the `DIRECTORY_READER` group.
- **Anonymous guest:** does not provide valid login credentials.

All three call `GET /api/people/lan`. When the configuration in section 5 works properly:

| Caller | Authentication (LDAP bind) | Spring Security authorization | Repository query | Result |
| --- | --- | --- | --- | --- |
| Lan | Succeeded | Has `ROLE_DIRECTORY_READER` | Runs under the application's data-connection identity | Returns data if the entry exists and the ACL permits it. |
| Minh | Succeeded | Lacks `ROLE_DIRECTORY_READER` | Does not run | HTTP `403 Forbidden`. |
| Anonymous guest | Failed or absent | No valid `Authentication` | Does not run | HTTP `401 Unauthorized` with HTTP Basic. |

If Lan is allowed through Spring Security but the `app-reader` account lacks an ACL to read `ou=people`, the LDAP operation **can still fail** or have its results hidden depending on the server. Conversely, even if `app-reader` has read access to the entire directory, Minh must still be blocked at the Spring Security layer before the repository runs.

**Both permission layers must be aligned:** application permissions govern *who may use a feature*; directory ACLs govern *which LDAP identity may operate on entries/attributes*. For sensitive data, additional object-level business policies are needed—for example, a user may only view their own profile. Checking `hasRole("DIRECTORY_READER")` alone is not enough for that requirement.

## 7. Common Misconceptions

| Error-prone approach | Why is it wrong or incomplete? | How to handle it |
| --- | --- | --- |
| "Finding `uid=lan` means Lan is logged in." | The repository only proves that the entry exists. | Authenticate the password or login method using Spring Security. |
| "Since `app-reader` bound successfully, every user can call the API." | A service account bind does not authenticate HTTP callers. | Configure `SecurityFilterChain` and require authentication on endpoints. |
| "The directory has an ADMIN group, so the user automatically gets role ADMIN." | Spring Security needs a way to look up/map groups to `GrantedAuthority`. | Configure group search and role mapping; test with real accounts. |
| "The URL is already checked, so the service doesn't need checks." | A service can be invoked from multiple entry points, not just the initial controller. | Protect at the business boundary with `@PreAuthorize` or an appropriate authorization mechanism. |
| "Because the user is logged in, the repository automatically queries using that user's DN." | Repositories usually use the application `ContextSource` and service account DN. | Identify the LDAP identity of each operation; do not assume credential delegation. |
| "Enabling `ldap://` is secure enough for passwords." | Plain-text LDAP connections are not encrypted by default. | Use LDAPS or StartTLS with certificate verification configured. |
| "Concatenating filter strings is fine because roles are already checked." | Input can alter LDAP filter logic. | Use a standard query builder/escaping and validate parameters. |
| "Application-level authorization alone is enough to control CRUD." | The bind account might have overly broad LDAP permissions, increasing blast radius if the app has a bug. | Restrict ACLs by branch, attribute, and required operations. |

### Key Decisions in Real-World Design

**Source of authorities:** Authorities can come from LDAP groups, a separate RBAC database, or tokens from an identity provider. Not every application permission needs to be an LDAP group. If using LDAP groups, handle nested groups, renamed groups, locked accounts, and when authorities are refreshed.

**Stable identifiers:** `uid`, `cn`, email, and DN can change depending on organizational policy. Do not use mutable values as immutable cross-system keys without an explicit convention.

**Object-level permissions:** `hasRole("DIRECTORY_READER")` authorizes a feature at the role level, but it does not restrict which entries a user may read. For a "view only your own profile" policy, compare the authenticated principal against the resource owner's identity in the service or policy layer.

**Writing data:** For creating/updating/deleting entries, enforce proper application authorization, validate input against the schema, and restrict the connection account to minimal write ACLs. Do not allow writing passwords or modifying permission groups through a generic CRUD endpoint just because the entity includes those attributes.

**Sessions and CSRF:** HTTP Basic in the example is suitable for demonstrating authentication. If an application uses cookies/sessions, configure CSRF protection for state-changing operations; do not disable CSRF out of habit. For API tokens or other authentication mechanisms, assess the threat model before adjusting protection.

## 8. How to Verify Each Layer

To troubleshoot errors, inspect in order: **LDAP connection → service account bind → user search → user bind → group/authority lookup → route/service check → data query → LDAP ACL**.

### 8.1. Testing the Directory Independently

With OpenLDAP client, test the service account using `ldapsearch`:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(uid=lan)" dn uid cn
~~~

Then check the groups of the `lan` entry:

~~~bash
ldapsearch -LLL -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=groups,dc=example,dc=org" -s sub \
  "(uniqueMember=uid=lan,ou=people,dc=example,dc=org)" dn cn
~~~

The `-W` option prompts interactively for the password. Both commands above test **read capability with the service account**, not `lan`'s password authentication. To verify a user bind, use an LDAP tool with `lan`'s DN and enter **Lan's real password** at the prompt in an authorized test environment.

### 8.2. Testing HTTP Behavior

If the practice application runs over HTTPS:

~~~bash
# curl will prompt for the password:
curl -i --user lan https://localhost:8443/api/people/lan
~~~

Call the same endpoint with a wrong-password account, a right-password account without the group, and a valid authorized account. A wrong password typically returns `401`; missing permissions returns `403`; having permission when the target entry does not exist returns `404` per the example code. When a data operation errors, the outcome also depends on how the application maps exceptions to HTTP statuses.

| Symptom | Layer to check first |
| --- | --- |
| `SSLHandshakeException`, connection refused, timeout | URL, network, TLS, JVM truststore. |
| LDAP result code `49` on bind | DN/username, password, account status, and directory policy. |
| User exists but login still returns `401` | User search base/filter, bind authentication, and credential data. |
| Login succeeds but returns `403` | Route/method configuration, group search, role mapping, business policy. |
| Repository returns empty | Base DN, `@Entry(base=...)`, filter, schema, read ACL. |
| LDAP result code `50` | LDAP permissions of the bound identity on the operation/entry/attribute. |
| Has API permission but updating entry fails | LDAP schema, target DN, service account write permissions, server constraints. |

`401`/`403` are **HTTP responses**, whereas `49`/`50` are **LDAP result codes**; they should not be conflated. A directory may intentionally hide an entry's existence per its ACL or return different errors depending on the implementation.

### 8.3. Realistic Integration Testing

Maintain a test directory with predefined data and at least the following cases: user with valid password/with group; user with valid password/without group; wrong password; non-existent user; service account lacking read permission; entry with invalid schema; user entering special characters in `uid`. Also test that **the repository is not invoked** when authorization denies access and that **passwords, internal DNs, or stack traces are not leaked** in API responses.

## 9. Applied Exercise

An HR system uses LDAP to store profiles under `ou=employees,dc=company,dc=internal`. The data connection account is `cn=hr-reader,ou=services,dc=company,dc=internal`. Users log in with `uid`; the `HR_VIEWER` group has permission to view the directory and `HR_EDITOR` is allowed to edit phone numbers.

**Questions:**

1. Identify the component responsible when the system verifies `uid=mai`'s password, when reading the `telephoneNumber` attribute, and when deciding who may call `PATCH /api/employees/mai`.
2. If user `mai` logs in successfully but does not belong to `HR_EDITOR`, does `hr-reader` having write permission in LDAP cause the PATCH request to be allowed? Explain.
3. If `mai` belongs to `HR_EDITOR` but the service account only has a read ACL, what happens to the PATCH operation?
4. Why can't `@PreAuthorize("hasRole('HR_EDITOR')")` be replaced by querying `repository.findByUid("mai")`?
5. Describe how to prevent an `HR_VIEWER` from viewing someone else's confidential phone number if the general role only allows viewing basic profiles.

**Suggested answers:** Spring Security LDAP authentication verifies credentials; the repository/`LdapTemplate` reads or writes `telephoneNumber`; Spring Security and business policies decide PATCH authorization. A user without `HR_EDITOR` must be blocked at the application layer even if the service bind DN has write permissions. A user with `HR_EDITOR` when the service lacks a write ACL will still be blocked by the LDAP server. `findByUid` only returns data; it neither authenticates nor authorizes. For sensitive data, add owner/organizational-relationship checks and return only permitted attributes.

## 10. Key Takeaways

**Spring Data LDAP** answers: *which entries does the application operate on, with which queries and connections?*

**Spring Security Authentication** answers: *is the caller truly the identity they claim?*

**Spring Security Authorization** answers: *what is that identity allowed to do in the application?*

**LDAP ACL** answers: *what is the identity bound to the directory permitted to do on entries and attributes?*

When designing a secure LDAP system, check all four: **HTTP user identity**, **application permissions**, **LDAP connection identity**, and **directory ACLs**. Never infer permissions or authentication status solely from an entry's existence, a DN, or a repository query's success.

### References

- [Spring Security Reference — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Data LDAP Reference — Repositories](https://docs.spring.io/spring-data/ldap/reference/ldap/repositories.html)
- [Spring LDAP Reference — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html)
