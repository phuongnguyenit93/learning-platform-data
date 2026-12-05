# Distinguishing JNDI, Spring LDAP, Spring Data LDAP, and Spring Security LDAP

In the **Overview** chapter of **SPRING_DATA_LDAP**, four names—**JNDI**, **Spring LDAP**, **Spring Data LDAP**, and **Spring Security LDAP**—frequently appear together when building Java applications integrated with a directory service. They all work with LDAP, yet **solve different problems**: communicating with the directory, reducing LDAP boilerplate code, accessing entries via repositories, and authenticating users.

For example, an HR portal has two requirements: employees log in using their company account, and HR staff look up names and emails from the LDAP directory. Login falls within **Spring Security LDAP**; querying profiles can use a **Spring Data LDAP repository** or **Spring LDAP `LdapTemplate`**. All of these operations ultimately send LDAP messages through an LDAP client/provider, typically backed by **JNDI** in the Java/Spring LDAP ecosystem.

This lesson helps you pick the right API for each requirement, understand how the layers collaborate, avoid confusing LDAP Bind with entry lookup, and build applications safely with respect to DNs, `objectClass`, schemas, filters, CRUD, TLS, and testing.

## 1. Quick Comparison Table

| Technology | Primary Role | Representative APIs / Concepts | When to Use |
| --- | --- | --- | --- |
| **JNDI** (*Java Naming and Directory Interface*) | Standard Java API for accessing naming/directory systems; for LDAP, uses JNDI's LDAP provider | `DirContext`, `InitialDirContext`, `SearchControls`, `NamingEnumeration`, `ModificationItem` | When direct JNDI operations, low-level integration, or understanding what happens beneath Spring is needed |
| **Spring LDAP** | Abstracts and simplifies LDAP/JNDI operations | `ContextSource`, `LdapContextSource`, `LdapTemplate`, `LdapQueryBuilder`, `AttributesMapper`, `LdapNameBuilder` | When flexible filter/scope Search, attribute Modify, Bind/Add/Delete, or entry rename/move is needed |
| **Spring Data LDAP** | **Repository** model and LDAP entry ↔ Java object mapping on top of Spring LDAP | `@Entry`, `@Id`, `@Attribute`, `LdapRepository<T>`, derived queries | When you want to work with Java-modeled entries and repository CRUD/query operations |
| **Spring Security LDAP** | Integrates LDAP authentication with Spring Security and maps LDAP groups to application authorities when configured | `AuthenticationManager`, bind authentication, user search, group/authority mapping, `SecurityFilterChain` | Logging in with directory accounts, verifying passwords, and granting `GrantedAuthority` for authenticated sessions |

**Key takeaway:** Spring Data LDAP **does not replace** Spring Security LDAP for user authentication; Spring Security LDAP **does not replace** repositories for managing directory data. Spring LDAP and Spring Data LDAP can coexist in the same adapter. JNDI provides the underlying API that Spring LDAP support classes rely on.

### 1.1. Overall Architecture Diagram

```mermaid
flowchart TD
    A["HTTP Client / Job"] --> B["Spring Security Filter Chain"]
    B --> C["Controller / Application Service"]
    B --> S["Spring Security LDAP\nAuthenticationManager, LDAP bind, authorities"]
    C --> R["Spring Data LDAP\nLdapRepository, @Entry entity"]
    C --> T["Spring LDAP\nLdapTemplate, LDAP query, modify, rename"]
    R --> T
    T --> J["JNDI LDAP provider\nDirContext, LDAP operations"]
    S --> L[("LDAP Directory")]
    J --> L
```

The diagram illustrates **two logical flows**. The profile lookup flow goes from service to repository/`LdapTemplate`, then JNDI/provider and the LDAP server. The authentication flow passes through Spring Security LDAP; this library may use Spring LDAP/LDAP contexts underneath, but the application should not assume it shares the exact **same Bind account or same ContextSource bean** as the repository.

## 2. Shared LDAP Concepts Across All Four Layers

LDAP (*Lightweight Directory Access Protocol*) operates on **entries** in a directory tree. Each entry has a **Distinguished Name (DN)** and **attributes** governed by a **schema**; `objectClass` determines the set of required/optional attributes and object rules.

Example of an entry:

```ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org
```

Components to distinguish:

- **LDAP URL/endpoint:** `ldaps://directory.example.org:636` specifies where to establish the connection; it does not determine which OU users reside in.
- **Base DN:** `dc=example,dc=org` is the root branch of the example; `ou=people,dc=example,dc=org` is the branch for searching employees.
- **Entry DN:** `uid=lan,ou=people,dc=example,dc=org` is the full name of Lan's entry; `uid=lan` is an **RDN**.
- **Filter:** `(&(objectClass=inetOrgPerson)(uid=lan))` selects entries with matching attributes within the base and search scope.
- **Bind:** the LDAP operation that authenticates an identity with the directory. When an application uses simple Bind with a password, the connection must be protected by TLS before sending credentials.
- **ACL:** defines which entries or attributes a Bind account is permitted to search, read, create, modify, rename, or delete. TLS encrypts the transport but does not replace access permissions.

A valid filter does not guarantee results: the base/scope might be wrong, the entry DN might live in a different OU, the Bind account might lack permissions, or `objectClass` might differ from what was assumed. These considerations apply across JNDI, Spring LDAP, and Spring Data LDAP; Spring Security LDAP must also pay attention to DNs and search permissions during authentication.

## 3. JNDI: The Foundational API for Talking to LDAP

**JNDI** is the Java API for *naming/directory* operations. When the LDAP provider is selected, JNDI calls are translated into LDAP operations over the network. JNDI is **not an LDAP server**, nor is it a standalone directory storage system.

Common packages and interfaces:

| JNDI | Purpose |
| --- | --- |
| `javax.naming.Context` | Naming context abstraction, environment properties for authentication/connection |
| `javax.naming.directory.DirContext` | Search, retrieve attributes, bind/rebind, modify attributes |
| `javax.naming.directory.SearchControls` | Search scope, result count limit, time limit, attributes to return |
| `javax.naming.NamingEnumeration` | Iterates over Search results; must be closed to release resources |
| `javax.naming.directory.ModificationItem` | Describes adding, replacing, or removing attribute values |
| `javax.naming.ldap.LdapName`, `Rdn` | Safely parses/builds DNs and handles special RDNs |
| `javax.naming.ldap.LdapContext` | Extended LDAP capabilities and controls |

### 3.1. JNDI Example for Finding a User

The minimal Java example below assumes the server already has TLS configured and the service account has read permissions:

```java
import java.util.Hashtable;
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

public class RawJndiLookup {
    public void findByUid(String uid, String bindPassword)
            throws Exception {
        Hashtable<String, Object> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY,
                "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL,
                "ldaps://directory.example.org:636");
        env.put(Context.SECURITY_AUTHENTICATION, "simple");
        env.put(Context.SECURITY_PRINCIPAL,
                "uid=app-reader,ou=services,dc=example,dc=org");
        env.put(Context.SECURITY_CREDENTIALS, bindPassword);

        DirContext ctx = new InitialDirContext(env);
        try {
            SearchControls controls = new SearchControls();
            controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
            controls.setReturningAttributes(
                    new String[]{"uid", "cn", "mail"});
            controls.setCountLimit(100);

            NamingEnumeration<SearchResult> results = ctx.search(
                    "ou=people,dc=example,dc=org",
                    "(&(objectClass=inetOrgPerson)(uid={0}))",
                    new Object[]{uid},
                    controls);
            try {
                while (results.hasMore()) {
                    SearchResult entry = results.next();
                    // Process entry.getAttributes() as needed.
                }
            } finally {
                results.close();
            }
        } finally {
            ctx.close();
        }
    }
}
```

The `DirContext.search(..., Object[] filterArgs, ...)` overload substitutes parameter values in the filter using the JNDI provider's escaping mechanism, which is safer than concatenating `uid` into the filter as a raw string. The example shows that the caller must manually manage `DirContext`, `NamingEnumeration`, attribute mapping, and error paths. Provider details (`com.sun.jndi.ldap.LdapCtxFactory`) belong to standard JDK JNDI environments; capabilities and settings may vary with a different provider.

**What JNDI does not handle automatically:** Spring DI, converting `Attributes` into application entities, derived repository queries, protecting HTTP endpoints, creating login sessions, or mapping LDAP groups to authorities.

### 3.2. When Is Direct JNDI Still Used?

JNDI is useful when you need operations that higher-level abstractions do not expose, when integrating legacy Java libraries, configuring very specific LDAP controls, or diagnosing protocol-level issues. In typical Spring applications, prefer Spring LDAP to eliminate context open/close boilerplate, exception translation, and manual DN/filter handling. If you must use JNDI directly, pay close attention to timeouts, referrals, TLS, password sourcing, and resource lifecycles.

## 4. Spring LDAP: The LDAP Operations Support Layer

**Spring LDAP** builds on top of LDAP/JNDI mechanisms to provide a cleaner, more consistent API. Its two core components are:

- **`ContextSource` / `LdapContextSource`:** provides connection contexts to the LDAP endpoint, Bind credentials, base DN, and connection/authentication configuration.
- **`LdapTemplate`:** executes Search, Lookup, Bind/Add, Unbind/Delete, Modify, and Rename; manages contexts and translates JNDI exceptions into Spring LDAP's exception hierarchy.

Other commonly used helpers include `LdapQueryBuilder` for building filters/queries, `AttributesMapper` or `ContextMapper` for mapping results, `LdapNameBuilder` for constructing DNs, and ODM `@Entry` support for mapping LDAP entries to Java objects.

### 4.1. Configuring ContextSource via Spring Boot

```yaml
spring:
  ldap:
    urls: ldaps://directory.example.org:636
    base: dc=example,dc=org
    username: uid=app-reader,ou=services,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

In a Spring Boot application with the appropriate LDAP dependencies, `spring.ldap.urls` selects the endpoint, `spring.ldap.base` selects the **shared root DN**, and `username/password` specify the **service account for Binding**. A specific search base like `ou=people` is typically interpreted as **relative** to `ContextSource.base`, forming `ou=people,dc=example,dc=org`. Do not repeat the base suffix if the API already prepends/appends the base.

LDAPS requires a valid truststore/CA and hostname verification. If choosing `ldap://` with StartTLS, you must explicitly configure a mandatory StartTLS strategy before sending Bind; **switching to an `ldap://` URL does not enable TLS automatically**.

### 4.2. Using LdapTemplate with Safe Filters

```java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.ldap.query.SearchScope;

record PersonSummary(String uid, String name, String email) {}

public class DirectorySearchService {
    private final LdapTemplate ldapTemplate;

    public DirectorySearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonSummary> findPeople(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .searchScope(SearchScope.SUBTREE)
                .countLimit(100)
                .attributes("uid", "cn", "mail")
                .where("objectClass").is("inetOrgPerson")
                .and("uid").is(uid);

        return ldapTemplate.search(query,
                (AttributesMapper<PersonSummary>) attrs ->
                    new PersonSummary(
                        value(attrs, "uid"),
                        value(attrs, "cn"),
                        value(attrs, "mail")));
    }

    private static String value(
            javax.naming.directory.Attributes attrs, String key)
            throws javax.naming.NamingException {
        var attribute = attrs.get(key);
        return attribute == null || attribute.size() == 0
                ? null : String.valueOf(attribute.get());
    }
}
```

`LdapQueryBuilder` controls conditions and escapes **values** placed into the filter; avoid writing `"(uid=" + uid + ")"`, which can lead to LDAP filter injection. The example simplifies mapping: LDAP attributes can be missing or multi-valued, so real applications must explicitly model required/optional fields. Nor does `countLimit` provide pagination or guarantee all entries in the directory were fetched.

**When to choose `LdapTemplate` over a repository?** When you need dynamic filters, custom search scopes, limits/projections, updating a specific attribute, renaming/moving DNs, or directory operations that do not fit an entity repository model.

### 4.3. Spring LDAP Still Respects Directory Schemas

Spring LDAP helps construct requests and map results, but the server ultimately decides whether a DN exists, whether `objectClass`/attributes are valid, and whether the Bind account has sufficient ACLs. No Spring LDAP API allows writing a schema-invalid entry; likewise, calling `LdapTemplate.rename` does not guarantee that group references or external systems automatically update their stored DNs.

## 5. Spring Data LDAP: Operating on Entries via the Repository Model

**Spring Data LDAP** brings the familiar Spring Data programming style: define an entity, annotate the DN/attributes, and create a repository to query, read, save, or delete entries. These components **do not create a new LDAP database** and do not turn LDAP into a relational system with joins/transactions like JPA.

Example entity with a DN and common attributes:

```java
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

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() {}
    public Name getDn() { return dn; }
    public String getUid() { return uid; }
    public String getCommonName() { return commonName; }
    public String getEmail() { return email; }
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

Key points to understand:

- `@Entry` maps the **entry type and relative base**. It does not register a new endpoint or create `ou=people` on the server.
- `@Id Name dn` represents the entry's DN, **not** a numeric or UUID primary key as commonly seen in SQL databases. A DN can change after a rename/move.
- `@Attribute` maps an LDAP attribute. `uid`, `cn`, `sn`, and `mail` must match the directory's schema and `objectClass`.
- `findByUid` is a **derived query** on the `uid` attribute; the method name does not mean LDAP automatically guarantees UID uniqueness across every OU/naming context.
- Repository APIs handle standard entity operations conveniently, but Modify DN operations, selective attribute updates, or searches with complex controls may require a **custom repository implementation or `LdapTemplate`**.

If the project uses Spring Boot, the Spring Data LDAP starter provides the appropriate integration; depending on your project's auto-configuration/scanning setup, you may need `@EnableLdapRepositories` and should verify which `ContextSource` bean the repositories use. Do not assume repository beans and Spring Security LDAP authentication beans are initialized from the same configuration.

### 5.1. Business Services Do Not Necessarily Need to Know DNs

A clean way to structure the layers:

```text
EmployeeController
    |
    v
EmployeeDirectoryService  -->  DirectoryLookupPort (interface)
                                      |
                                      v
                         SpringDataLdapDirectoryAdapter
                                      |
                              PersonRepository
                                      |
                               LDAP Directory
```

The service can request "find profile by UID" and receive a DTO containing `uid`/name/email. The adapter is responsible for reading `PersonEntry`, checking 0/1/many results, mapping the entry into a DTO, and handling directory errors. Controllers should not directly return raw entities containing DNs or unapproved attributes.

### 5.2. Repositories Are Not an Authentication Layer

`findByUid("lan")` only **finds an entry**. It does not prove the caller logging in is Lan, does not verify her password, and does not create an `Authentication` or `SecurityContext` for an HTTP request. Even if a repository were able to read `userPassword` (if ACLs permitted), **never read passwords to compare them yourself** to build authentication: storage formats, hashing, Bind policies, lockout mechanisms, and directory permissions are far more nuanced. Login belongs to Spring Security LDAP or an organization-approved authentication mechanism.

## 6. Spring Security LDAP: Authentication and Security Identity for Applications

**Spring Security LDAP** integrates LDAP into Spring Security's authentication system. It answers questions that standard repositories do not address:

1. Did the user provide valid credentials?
2. Where do we find the DN or user entry to authenticate?
3. Should **Bind authentication** or another supported LDAP authentication method be performed?
4. After authentication, what **authorities** does the user hold in the application?
5. Which HTTP requests are permitted to reach controllers and execute use cases?

Basic flow with **bind authentication**:

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant W as Web / SecurityFilterChain
    participant M as AuthenticationManager
    participant D as LDAP Directory
    participant A as Application Service
    U->>W: Username + password over HTTPS
    W->>M: Authentication request
    M->>D: Find DN if needed / Bind with user credentials
    D-->>M: Bind succeeded or failed
    M-->>W: Authentication / authentication failure
    W->>W: Store identity in SecurityContext per configuration
    W->>A: Forward authorized request
    A-->>U: Business result
```

**Bind authentication differs from reading a user entry:** the LDAP server verifies credentials via the Bind operation. The application does not need—and generally is not allowed—to read passwords from the directory. Successful Spring Security authentication also **does not automatically grant permission to modify every LDAP entry**: data operation permissions of application services are still governed by authorization and LDAP ACLs.

### 6.1. Bind Authentication Configuration Example

With a Spring Security version providing `LdapBindAuthenticationManagerFactory`, you can configure the concept as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;
import org.springframework.security.ldap.DefaultSpringSecurityContextSource;

@Configuration
public class LdapAuthenticationConfig {

    @Bean
    BaseLdapPathContextSource securityLdapContextSource() {
        return new DefaultSpringSecurityContextSource(
                "ldaps://directory.example.org:636/dc=example,dc=org");
    }

    @Bean
    AuthenticationManager ldapAuthenticationManager(
            BaseLdapPathContextSource securityLdapContextSource) {
        LdapBindAuthenticationManagerFactory factory =
                new LdapBindAuthenticationManagerFactory(
                        securityLdapContextSource);

        factory.setUserDnPatterns("uid={0},ou=people");
        return factory.createAuthenticationManager();
    }
}
```

This example **focuses on the LDAP authentication component**, not a complete web application: you still must configure `SecurityFilterChain`, the login mechanism, and how `AuthenticationManager` is used in your project's Spring Security version. Beyond the `spring-security-ldap` module, some configuration APIs live in `spring-security-config`. APIs and configuration styles may vary across versions; check against your actual dependency versions.

`setUserDnPatterns("uid={0},ou=people")` only works if user entries **actually have DNs matching that pattern**. If users span multiple OUs or use `cn` as the RDN, you must use a **user search** mechanism with safely configured base/filter instead of guessing DNs from usernames. The `DefaultSpringSecurityContextSource` constructor in the example takes an LDAP URL that includes the **base DN in the path**; this differs from how Spring Boot typically separates `spring.ldap.urls` and `spring.ldap.base` for repositories.

**Never perform simple Bind over an unencrypted connection.** With LDAPS, verify the server certificate; with StartTLS, enforce TLS upgrade before Bind. Spring Security handles application authentication, whereas actual TLS enforcement is an infrastructure condition you must verify.

### 6.2. Groups and Access Permissions in the Application

Spring Security LDAP can read LDAP groups or authority information via configured group search/authorities populator mechanisms. The application then uses `GrantedAuthority` and authorization rules—for example, "only HR staff can view all profiles."

However, group schemas are not identical across directories:

| LDAP Model | Example Attribute | What to Check |
| --- | --- | --- |
| `groupOfNames` | `member` containing member DNs | Do the group and member DNs exist, and are references updated after renames? |
| `groupOfUniqueNames` | `uniqueMember` | Member syntax/identifier per schema |
| `posixGroup` | `memberUid` | Membership is typically UID-based, differing from DN storage |
| Some directories with backlinks | `memberOf` | Is it an operational/computed attribute, and are nested groups supported? |

**Do not assume** every LDAP server has `memberOf` or that every group maps one-to-one to an application role. Define a mapping from directory groups to authorities, handle nested groups according to policy, and test against the real schema. An authenticated user does not automatically hold every business permission.

### 6.3. Service Accounts vs. User Accounts

| Identity | Where Is It Used? | Recommended Permissions |
| --- | --- | --- |
| **Service Bind DN** for Spring LDAP/Data LDAP | Repositories and `LdapTemplate` reading/writing data for business tasks | Least privilege scoped to the exact OUs/attributes required |
| **User credentials** during LDAP authentication | Spring Security LDAP performing Bind per policy | User-level permissions; never elevate to a directory admin account |
| **Search Bind DN** for the auth component (if needed) | Locating the DN prior to user Bind | Sufficient permission to look up users; no provisioning permissions needed |

Do not default to using a single account for every type of Bind. An application can use **two distinct `ContextSource` beans**: one for directory lookups, and one for user lookup and authentication. Ensure beans are injected into the intended consumers and every endpoint is protected by TLS.

## 7. How Is the Same Business Request Handled Across All Four Layers?

Suppose an application exposes `GET /api/directory/users/lan` and a login screen.

### 7.1. Viewing Lan's Profile

1. **Spring Security** checks whether the caller is authenticated and authorized to view profiles; if using LDAP auth, the relevant component is **Spring Security LDAP**.
2. The **application service** requests profile lookup for `uid=lan`, selecting business attributes permitted for exposure.
3. The **Spring Data LDAP repository** can use `findByUid("lan")`; for specialized queries, the adapter uses **Spring LDAP `LdapTemplate`**.
4. **JNDI/provider** executes the actual LDAP operation against the endpoint using the application's Bind account.
5. The **LDAP server** checks base/scope/filter, schema, and ACLs, then returns the entry; the adapter maps it into a DTO for the API response.

### 7.2. Logging In with Lan's Account

1. The login request arrives at **SecurityFilterChain** over HTTPS.
2. **Spring Security LDAP** locates Lan's DN (if using user search) and authenticates via Bind as configured.
3. Success produces an **Authentication** containing the identity and appropriate application authorities; failure returns an authentication failure.
4. Authentication does not need to call `PersonRepository.findByUid` to read `userPassword` manually.

### 7.3. Updating Email or Moving OUs

If the application is permitted to update attributes, the service verifies authorization and calls the LDAP adapter: using a repository for suitable entity operations, or **`LdapTemplate.modifyAttributes`** for controlled email updates. Moving OUs or renaming RDNs uses **Modify DN** operations (such as `LdapTemplate.rename`), because editing the `@Id` field on a Java object does not automatically rename the entry. Spring Security LDAP is not a general-purpose account CRUD API.

## 8. Which API Should You Choose for Each Problem?

| Specific Requirement | Primary Tool | Reason |
| --- | --- | --- |
| Find entries by `uid`/`mail` with a clear model | **Spring Data LDAP** | Entities and repositories keep code concise and contracts clean |
| Search with dynamic base/scope/filter or limited attributes | **Spring LDAP `LdapTemplate`** | Granular control over queries and mapping |
| Read/write specific attributes, rename/move DNs | **Spring LDAP `LdapTemplate`** | Clear Modify/Modify DN support without unnecessarily rewriting the whole entity |
| Specialized LDAP/JNDI operations not wrapped by Spring | **JNDI** | Low-level API/controls access; caller manages contexts and errors |
| Verify user login passwords | **Spring Security LDAP** | Bind authentication and `AuthenticationManager` integration |
| Assign web authorities from LDAP groups | **Spring Security LDAP + application authorization** | Maps groups to authorities and enforces policy |
| Reconcile LDAP profiles with an HR database | **Application service + Spring Data LDAP/Spring LDAP** | Defines source of truth and ensures consistent handling |
| Protect endpoints by role and logged-in user | **Spring Security** (LDAP as an auth source) | SecurityFilterChain/authorization operates at the application layer |

**You do not have to pick only one technology for the entire system.** Applications commonly use both Spring Security LDAP for login and Spring Data LDAP/`LdapTemplate` for directory operations. Keep boundaries separated so testing is easier and one module cannot inadvertently exceed another module's privileges.

## 9. Common Misconceptions

### 9.1. "Spring Data LDAP is an ORM like JPA, so it has SQL transactions"

LDAP is a hierarchical directory governed by DNs and schemas, not a relational database. `@Entry` and `LdapRepository` operate on entries, but do not create entity graphs/joins or distributed transactions between LDAP and a database. If a workflow updates both an HR database and LDAP, you must design orchestration, idempotency, reconciliation, and partial-failure handling.

### 9.2. "Finding an entry means authentication succeeded"

`findByUid("lan")` succeeding only proves a matching entry exists within the query scope under the Bind account's ACLs. It does not prove the caller knows Lan's password. Authentication must use the proper Spring Security LDAP mechanism or chosen identity provider.

### 9.3. "Spring Security LDAP automatically creates repositories to manage all entries"

Spring Security LDAP focuses on authentication and authorities. It is not a general account CRUD/provisioning library. Creating/deleting/editing entries requires an approved IAM workflow and appropriate LDAP operations using a service account with the required permissions.

### 9.4. "Using LdapTemplate is always safe against LDAP injection"

Not if you concatenate filter strings or DNs from raw input. Use `LdapQueryBuilder`/filter builders or derived queries to escape filter values, `LdapNameBuilder` to construct DNs, and explicit permission/base/scope checks. **LDAP filter escaping differs from DN escaping**; input validation does not replace proper escaping.

### 9.5. "Adding `ldaps://` completes security"

LDAPS protects the channel when TLS handshakes and **certificate/hostname verification** are properly enforced. Applications still need ACLs, least privilege, secret management, timeouts, and error handling. Never disable certificate validation to bypass PKIX errors, and never silently fall back to unencrypted simple Bind.

### 9.6. "One endpoint means the entire directory"

An LDAP server may serve only a single naming context. Searches can encounter referrals, server limits, or partial results. When using Spring LDAP and repositories, understand base/scope and check for `PartialResultException` rather than silently ignoring it when complete data is required.

### 9.7. "Spring Data LDAP and Spring Security LDAP must share the same ContextSource"

No. They may share endpoint details or some configuration, but their purposes and Bind privileges differ. With Spring Boot auto-configuration and manual beans, clearly determine **which bean is used for repositories and which for authentication**, avoiding conflicts or accidentally sending user passwords over an unprotected connection.

## 10. Recommended Architecture for Applications with Both Login and Directory Lookup

A clean separation of responsibilities looks like this:

```mermaid
flowchart LR
    W["Web API"] --> F["SecurityFilterChain"]
    F --> AS["Application Service"]
    F --> AUTH["LDAP Authentication Provider"]
    AUTH --> SC["Security LDAP Context"]
    AS --> PORT["DirectoryLookupPort / DirectoryCommandPort"]
    PORT --> AD["LDAP Adapter"]
    AD --> REPO["LdapRepository"]
    AD --> TEMPLATE["LdapTemplate"]
    REPO --> DC["Directory ContextSource"]
    TEMPLATE --> DC
    SC --> SERVER[("LDAP Directory")]
    DC --> SERVER
```

Separating **authentication** from **directory data access** delivers several benefits:

- Prevents controllers from creating raw JNDI contexts or checking LDAP passwords themselves.
- Allows switching a derived query to `LdapTemplate` without changing service contracts.
- Makes it straightforward to provision two Bind accounts with different privileges, separate secret management, and audit ACLs.
- Enables unit testing business rules with a fake port without LDAP, alongside dedicated integration tests for connections, entry mapping, and Bind.
- Isolates schema/OU/identifier changes inside the adapter instead of leaking them into the HTTP API.

If the application only looks up directory profiles and already authenticates via OAuth2/OIDC elsewhere, Spring Security LDAP is **not required**. If it only authenticates logins via LDAP and needs no repository CRUD, declaring Spring Data LDAP repositories is also **not required**. Choose the right module for each responsibility.

## 11. Security and Operations at Each Layer

| Layer | Risks to Control | Key Measures |
| --- | --- | --- |
| JNDI/provider | Connection leaks, referrals to other hosts, timeouts, unverified TLS | Close contexts/enumerations, restrict timeouts/referrals, enforce TLS and CA/hostname verification |
| Spring LDAP | Filter/DN injection, wrong base/scope, partial-result mishandling | Safe builders, proper relative DNs, search limits, never swallow incomplete-data errors |
| Spring Data LDAP | Exposing raw entities, updating wrong DNs, schema/ACL violations | DTOs/ports, verify `@Entry` and `@Id`, test CRUD/schemas |
| Spring Security LDAP | Bad credentials, unencrypted Bind, wrong group mapping, overly broad permissions | Bind over TLS, explicit auth failures, controlled group mapping |
| Application | Exposing employee data, wrong source of truth, accidental sync deletions | Authorization, least privilege, auditing, completeness contracts and reconciliation |

Add metrics/logs for operations such as `bind`, `search`, `modify`, `modify_dn`, and `delete`, and distinguish genuine LDAP result codes from network/TLS errors. For example, `49 invalidCredentials` on Bind differs from `50 insufficientAccessRights` on Modify; a Search returning 0 entries with result code `0 success` differs from `32 noSuchObject` when the base DN is invalid. Never log passwords, full filters, or sensitive entry attributes.

## 12. Testing by Technology Boundary

| Test Type | Goal | Example |
| --- | --- | --- |
| **Service unit test** | Business rules, DTO mapping, and authorization independent of LDAP | Fake `DirectoryLookupPort` returning a profile, empty, or an error |
| **JNDI/Spring LDAP integration test** | Endpoint, service account Bind, base/scope/filter, SearchControls, Modify DN | Seed an LDAP test directory, find an entry in a child OU, and modify an attribute |
| **Spring Data LDAP integration test** | `@Entry`, `@Id`, `@Attribute`, derived queries, CRUD/schema | Create/find/update/delete a test entry with a valid DN |
| **Spring Security LDAP integration test** | User Bind, wrong password, group authorities, locked accounts, TLS | Send authentication requests to a test directory with users and groups |
| **API/end-to-end test** | Login + access permissions + profile lookup through services | HR user can view profiles per policy; other users are denied |

Include these cases in your test suite:

1. **Valid UID:** repository returns the right entry; login with the right password produces a successful `Authentication` when configured.
2. **Non-existent UID:** query may return empty; authentication must fail without creating a session.
3. **Wrong password:** Bind fails, and must not be conflated with a repository "not found" error.
4. **Search with filter containing special characters:** values are escaped, without broadening the query or altering the DN tree.
5. **Entry missing optional attribute:** adapter handles empty `mail` per contract; required schema attributes are enforced by the server.
6. **Read-only Bind account:** reads required entries but cannot Modify/Delete; Security LDAP user is never misused as a service admin.
7. **TLS/CA failure:** connection is rejected without falling back to unencrypted LDAP.
8. **Multiple OUs, referral/partial results:** do not claim complete data if part of the directory could not be queried.
9. **Rename/move entry:** entity DN and repository scope are updated/reconciled after the operation.
10. **LDAP unavailable:** service returns an appropriate dependency error instead of turning every failure into an empty list or defaulting to successful login.

Mocking `PersonRepository` tests service logic **but does not prove** that real filters, DNs, TLS, schemas, and ACLs work. To verify LDAP and Spring Security LDAP behavior, you need a test directory whose data and configuration closely match the target environment.

## 13. Three Technology Selection Scenarios

### Scenario A: Employee Information Lookup API

The application already authenticates via another system and only needs `uid`, `cn`, and `mail` from LDAP. Use **Spring Data LDAP `LdapRepository`** to read entries; when searches require multiple dynamic conditions or restricted projections, use **Spring LDAP `LdapTemplate`**. There is no need to pull in Spring Security LDAP merely because the data lives in LDAP.

### Scenario B: Internal Portal Logging In with Directory Accounts

The application needs to authenticate username/password and then use roles from LDAP groups to check access permissions. Use **Spring Security LDAP** with appropriate Bind and group/authority mapping configuration. If the portal also displays a directory, add a separate repository or `LdapTemplate` for data access rather than repurposing login logic to return arbitrary data.

### Scenario C: Internal Account Administration Service

The application needs to create entries with valid `objectClass` values, modify attributes, move OUs, and reconcile groups. Use **Spring LDAP `LdapTemplate`** and repositories where appropriate. Write operations must go through a service with authorization, ACLs, and auditing. **Spring Security LDAP** only resolves caller identity and application roles; it does not provide a complete provisioning workflow by itself.

## 14. Self-Check Questions

1. **Is JNDI an LDAP server?** No. It is a Java API; JNDI's LDAP provider sends requests to the server.
2. **Which component does `LdapTemplate` belong to?** Spring LDAP. It helps with Search/Modify/Rename and context management.
3. **What does `LdapRepository<PersonEntry>` solve?** Accessing entries as Java entities and performing Spring Data LDAP repository operations.
4. **Does `findByUid("lan")` verify Lan's password?** No. It is a directory query, not authentication.
5. **What should you use to log in with LDAP?** Spring Security LDAP with an appropriate Bind/user lookup method and security policy.
6. **Is `@Id Name dn` like a permanent SQL primary key?** No. A DN can change when an entry is renamed/moved; manage a separate stable identifier when business logic requires it.
7. **When is `LdapTemplate` more convenient than a repository?** When you need specialized LDAP filters/scopes, projections, selective Modify, rename/move, or controls not cleanly expressed by derived methods.
8. **Does Spring Security LDAP automatically grant CRUD permissions to logged-in users?** No. Application authorization and LDAP ACLs are required; service accounts have separate privileges.
9. **Can the same LDAP server be used for both login and lookup?** Yes, provided ContextSource, Bind identities, TLS, and permissions are properly designed.
10. **Why is testing with a mocked repository insufficient?** Because mocks do not test a real LDAP server, DNs, `objectClass`, schemas, Bind, TLS, ACLs, or referrals.

**Remember:** **JNDI** is the Java-level directory access API; **Spring LDAP** provides convenient LDAP operation tools; **Spring Data LDAP** adds entry mapping and the repository model; **Spring Security LDAP** integrates **authentication and authorities** into Spring Security. When building a SPRING_DATA_LDAP system, separate authentication flows from directory read/write flows, build DNs/filters safely, respect schemas/`objectClass` and ACLs, protect connections with TLS, and test at the boundary of each component.
