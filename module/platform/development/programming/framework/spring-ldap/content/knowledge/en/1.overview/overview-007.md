# Boundaries Between Spring LDAP Core, Spring Data LDAP, and Spring Security LDAP

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the responsibilities of **Spring LDAP core**, **Spring Data LDAP**, and **Spring Security LDAP** in a Java/Spring application.
- Choose `LdapTemplate`, `LdapClient`, an LDAP repository, or LDAP authentication appropriately for the task.
- Understand why querying user information and authenticating passwords are two distinct flows, even when both access the same LDAP server.
- Design shared connections, DNs, schemas, and permission groups without blurring layer responsibilities.

This lesson focuses on **tool boundaries** in the Spring LDAP ecosystem. Foundational concepts such as Distinguished Name (DN), schema, LDAP filters, bind, and TLS are used to illustrate API choices.

## 1. One LDAP Directory, Three Types of Needs

Suppose a company stores employee identities in LDAP:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Lan
sn: Nguyen
mail: lan@example.org
~~~

This is an **entry** with a unique DN. The `dc=example,dc=org` portion is the directory's **base DN**; `ou=people` is the users branch; `uid=lan` identifies the entry within that branch. Attributes may be governed by `objectClass` and the server schema.

An HR management application can have three independent requirements:

1. **Reading and updating directory data:** searching employees by `uid`, reading `mail`, modifying `telephoneNumber`, or managing group memberships.
2. **Working with domain objects:** defining `DirectoryPerson` and calling `repository.findByUid("lan")`, `save(...)`, `delete(...)`.
3. **Logging in and protecting APIs:** accepting a username/password, asking the LDAP server to authenticate, resolving roles from groups, and securing endpoints.

These three requirements correspond to three distinct layers. An application might need only one layer or combine all three.

## 2. Responsibility Map

| Component | Primary Goal | Typical APIs | Returns or Produces | Does Not Handle by Itself |
| --- | --- | --- | --- | --- |
| **Spring LDAP core** (`spring-ldap-core`) | Work directly with entries, DNs, filters, and LDAP operations | `ContextSource`, `LdapTemplate`, `LdapClient`, `LdapQuery`, ODM | Attributes, entries, search results; bind/search/modify/unbind operations | HTTP login session management and endpoint access rules |
| **Spring Data LDAP** (`spring-data-ldap`) | Access entries via an entity/repository model | `@Entry`, `@Id`, `@Attribute`, `LdapRepository<T>`, `@EnableLdapRepositories` | Entities and repository methods | Username/password authentication for Spring Security |
| **Spring Security LDAP** (`spring-security-ldap`) | Integrate LDAP authentication into Spring's security framework | `LdapBindAuthenticationManagerFactory`, `LdapAuthenticator`, LDAP authorities | `Authentication` and authorities consumed by Spring Security | Providing a general-purpose CRUD repository to manage the entire directory |

~~~mermaid
flowchart TB
    App["Spring Application"]
    Core["Spring LDAP core<br/>ContextSource · LdapTemplate · LdapClient · ODM"]
    Data["Spring Data LDAP<br/>Entity · LdapRepository"]
    Security["Spring Security LDAP<br/>LDAP Authentication · Authorities"]
    Directory[("LDAP server<br/>Entries · Schema · Groups")]
    App -->|"Direct lookup / update"| Core
    App -->|"Work with entities"| Data
    App -->|"Login / authorization"| Security
    Data -->|"Uses Spring LDAP"| Core
    Security -->|"Leverages Spring LDAP foundation"| Core
    Core -->|"LDAP protocol"| Directory
~~~

**Two points to remember:**

- **ODM does not belong exclusively to Spring Data LDAP.** Annotations such as `org.springframework.ldap.odm.annotations.Entry` and `Id` are provided by Spring LDAP. Spring Data LDAP builds its repository mechanism on top of that mapping.
- **Spring Security LDAP is not "Spring Data LDAP for passwords".** It authenticates and supplies identities/authorities to the security filter chain, and does not have to go through `LdapRepository`.

## 3. Spring LDAP Core: Controlling Directory Operations

Spring LDAP core wraps repetitive JNDI plumbing: opening/closing contexts, running searches, mapping attributes, and translating exceptions. You still think in terms of **DNs, filters, search bases, attributes, entries, and modifications**.

### 3.1. ContextSource Is the Shared Connection Point

`ContextSource` plays a role similar to JDBC's `DataSource`: it provides contexts for interacting with LDAP. Example configuration in Spring Boot:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: uid=directory-reader,ou=service,dc=example,dc=org
    # Provide spring.ldap.password via a secret manager or environment variable.
~~~

With this configuration, a search under `ou=people` is interpreted relative to the configured base DN, meaning the actual scope is `ou=people,dc=example,dc=org`. The DN used as the bind account normally must be a full DN. Configuration properties must match the actual directory and service account permissions.

Spring Boot can auto-configure the corresponding beans when dependencies and properties are present. In plain Spring, you can declare `LdapContextSource` yourself and construct `LdapTemplate` from it.

### 3.2. LdapTemplate: When You Need Explicit Query Control

Example of a service looking up display names from `uid`:

~~~java
import java.util.List;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.stereotype.Service;

@Service
public class DirectoryLookupService {
    private final LdapTemplate ldapTemplate;

    public DirectoryLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNamesByUid(String uid) {
        EqualsFilter filter = new EqualsFilter("uid", uid);
        return ldapTemplate.search(
            "ou=people",
            filter.encode(),
            (AttributesMapper<String>) attributes ->
                (String) attributes.get("cn").get()
        );
    }
}
~~~

The example assumes matching entries have the `cn` attribute. In a real application, handle missing attributes, unexpected result counts, and search limits.

Here, **Spring LDAP core** is responsible for executing the search and mapping attributes; it does not confirm that the current user is logged in. `EqualsFilter` encodes the value according to LDAP filter syntax, avoiding bugs and filter injection risks from string concatenation like `"(uid=" + uid + ")"`.

`LdapTemplate` is also well suited for adding, modifying, and deleting entries; multi-condition queries; customizing search scopes; updating multi-valued attributes like `member`; or integrating with schemas that do not map cleanly to entities.

### 3.3. LdapClient: Fluent Syntax for LDAP Operations

`LdapClient` is Spring LDAP core's fluent API, focused on `bind`, `search`, `modify`, `unbind`, and `authenticate`, while supporting stream-based result handling. You can create it from the same `ContextSource`:

~~~java
@Bean
LdapClient ldapClient(ContextSource contextSource) {
    return LdapClient.create(contextSource);
}
~~~

**Important boundary:** `LdapClient` is convenient for LDAP operations, but it does not currently provide ODM like `LdapTemplate` does. If you need entity mapping with ODM, use `LdapTemplate` or a Spring Data LDAP repository. Both core APIs can coexist.

### 3.4. Core Can Authenticate, but Does Not Replace Security

`LdapTemplate` and `LdapClient` provide LDAP authentication/bind methods. They are useful in specialized business flows, but managing `SecurityContext`, sessions, URL/method access rules, authentication failure handling, and mapping groups to authorities in a web application normally belongs to **Spring Security**.

## 4. Spring Data LDAP: Repositories for Mapped Entries

When most tasks operate on a stable entry type, Spring Data LDAP reduces boilerplate through entities and repositories.

Example entity:

~~~java
import javax.naming.Name;
import org.springframework.ldap.odm.annotations.Attribute;
import org.springframework.ldap.odm.annotations.Entry;
import org.springframework.ldap.odm.annotations.Id;

@Entry(
    base = "ou=people",
    objectClasses = {"top", "person", "organizationalPerson", "inetOrgPerson"}
)
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    // Constructor, getters, and setters as needed.
}
~~~

Repository:

~~~java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);
}
~~~

When `@EnableLdapRepositories` is enabled for the package containing the interface above, Spring Data generates an implementation and uses Spring LDAP infrastructure to access the directory. The application can call:

~~~java
List<DirectoryPerson> matches = personRepository.findByUid("lan");
~~~

Keep these notes in mind to avoid mechanically applying a JPA mindset:

- `@Id` is a **DN of type `javax.naming.Name`**, not an auto-incrementing numeric key. Be sure to import `org.springframework.ldap.odm.annotations.Id`, not `org.springframework.data.annotation.Id`.
- `@Entry` specifies the entry type and base; `@Attribute` maps fields to LDAP attributes. `@DnAttribute` supports mapping DN components when needed.
- `LdapRepository<DirectoryPerson>` takes only one generic type parameter; the ID is `Name` per the LDAP repository contract.
- LDAP does not share the same relations, foreign keys, transactions, and query capabilities as an RDBMS. Do not expect `JpaRepository`, JPQL, or joins to work with LDAP.
- LDAP repositories **do not support Spring Data's standard paging/sorting interfaces**; for large datasets, consider server-side limits, LDAP-specific paged results mechanisms, and lower-level APIs.
- Calling `save` or changing a DN must respect the server's schema, required attributes, write permissions, and naming rules; the entity abstraction does not waive those constraints.

Choose Spring Data LDAP when you want clean repositories for `Person`, `Group`, or custom entry types. Choose core directly when queries are hard to express, you need LDAP-level operation control, or data varies across schemas.

## 5. Spring Security LDAP: Authenticating and Fetching Authorities to Protect the Application

For a login request, the core question is: **Does the LDAP server accept the credentials, and what permissions is the user granted in the application?**

An LDAP bind authentication flow typically proceeds as follows:

1. The application receives username/password through a login mechanism protected by HTTPS.
2. Spring Security LDAP resolves the user's DN (by DN pattern or filter search).
3. The LDAP server verifies the password when the application attempts to **bind as the user's identity**.
4. If successful, the application queries/maps groups or authorities as configured.
5. Spring Security creates an authenticated `Authentication` to enforce access rules such as `hasRole("ADMIN")`.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Web as Spring Security
    participant LDAP as LDAP server
    User->>Web: Username + password (over HTTPS)
    Web->>LDAP: Look up DN by uid (if needed)
    LDAP-->>Web: Entry DN
    Web->>LDAP: Bind with user's DN and password
    LDAP-->>Web: Accept or reject
    opt Bind succeeds
        Web->>LDAP: Look up groups/roles per config
        LDAP-->>Web: Group information
        Web-->>User: Authentication + authorities
    end
~~~

### 5.1. Configuring Bind Authentication

A typical configuration, assuming `ContextSource` has base `dc=example,dc=org`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.ldap.core.support.BaseLdapPathContextSource;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.ldap.LdapBindAuthenticationManagerFactory;

@Bean
AuthenticationManager ldapAuthenticationManager(
        BaseLdapPathContextSource contextSource) {

    LdapBindAuthenticationManagerFactory factory =
        new LdapBindAuthenticationManagerFactory(contextSource);

    factory.setUserSearchBase("ou=people");
    factory.setUserSearchFilter("(uid={0})");

    return factory.createAuthenticationManager();
}
~~~

This configures the authentication manager; the application still needs to wire it into an appropriate `SecurityFilterChain` and define how authorities are retrieved/mapped. The `(uid={0})` filter lets the factory substitute the username safely for LDAP search; never manually concatenate filters from untrusted input.

If the user tree structure is uniform, you can use `setUserDnPatterns("uid={0},ou=people")` instead of searching. If users live across multiple OUs, using search base/filter is usually more flexible. With Active Directory, identifying attributes and bind behavior may differ from the example; design according to the actual schema.

### 5.2. Bind vs. Password Comparison

- **Bind authentication:** the LDAP server directly verifies credentials when the client binds under the user's DN. The application does not need to fetch the `userPassword` attribute.
- **Password comparison:** Spring Security compares passwords according to configuration, either via an LDAP compare operation or by reading an appropriate value to verify. Behavior depends on password storage, server capabilities, and the encoder.

Bind generally integrates more naturally with enterprise directories. Never read `userPassword` yourself to compare strings, never cache LDAP passwords in an internal user table, and never assume the server permits reading password hashes.

### 5.3. LDAP Groups Do Not Automatically Become Application Permissions

LDAP may represent groups via `groupOfNames` with `member` attributes holding member DNs, or via other mechanisms (such as `memberOf` in some directories). To protect `/admin/**`, the application must configure rules that resolve membership and map it to appropriate `GrantedAuthority`/roles.

**Successful authentication does not imply admin privileges.** Bind answers "is this identity valid?"; authorization answers "what can this identity do?". Spring Security governs access decisions via authorities; LDAP is simply a source that can supply data for those decisions.

### 5.4. Security Is Not a Directory Administration Tool

Spring Security LDAP does not replace Spring Data LDAP or `LdapTemplate` for creating new entries, updating phone numbers, bulk-changing groups, or syncing employee profiles. Those tasks belong to the directory-access layer and require separate business authorization.

## 6. When All Three Layers Work Together in One System

Suppose an HR application has three features:

| Feature | Primary Tool Choice | Why |
| --- | --- | --- |
| Employees log in with corporate accounts | Spring Security LDAP | Requires authentication and integration with request/method protection |
| Profile page reads name, email, and phone number | Spring Data LDAP if entity is stable; Spring LDAP core if query is custom | This is data access, not password verification |
| Administrators add users to an LDAP group | Spring LDAP core or Spring Data LDAP per entry model | This modifies directory contents and requires specific write ACLs |
| Searching with complex filters, custom search scope/controls | Spring LDAP core | Requires fine-grained control over LDAP operations |
| Checking whether a user has permission to call an endpoint | Spring Security | Requires authorization based on `Authentication` and authorities |
| Reading a list of users from LDAP for periodic reports | Spring Data LDAP or core | Does not require creating a login session for every entry |

A service design can be separated as follows:

~~~text
web/
  SecurityConfiguration       -> Spring Security LDAP
directory/
  DirectoryPersonRepository    -> Spring Data LDAP
  DirectoryGroupService        -> Spring LDAP core
application/
  StaffProfileService          -> calls repository/group service
~~~

Services can share the server URL/base DN, while **bind account permissions** must match each purpose. For example, a lookup account should have only read access; group-modification tasks require a separate write privilege. Never supply a broad directory-admin account to every request merely because sharing one `ContextSource` is convenient.

### Same User, Different Questions

For `uid=lan`:

- `personRepository.findByUid("lan")` asks: "What is the entry with attribute `uid=lan`?" A result can be returned even if `lan` is not logged in or the account is disabled by directory policy.
- LDAP bind authentication asks: "Are these login credentials accepted by the server?"
- `hasRole("HR")` asks: "Does this authenticated identity hold an authority matching the HR role in the application?"

Never treat entry existence as proof of authentication. Likewise, never treat a successful bind alone as proof that a user is allowed to perform every business action.

## 7. Choosing an Approach by Scenario

**Scenario A — Internal directory lookup service.** A REST API only returns `uid`, `cn`, and `mail` by search criteria. Start with `LdapTemplate` or `LdapClient`. Once many repeated entities and simple CRUD operations appear, consider adding Spring Data LDAP.

**Scenario B — Application using corporate accounts to log in.** Use Spring Security LDAP for authentication and authorities. Add Spring Data LDAP only if the application also needs to access LDAP entries as business data. An application that only needs LDAP login does not have to declare any repository.

**Scenario C — Account administration portal.** Use Spring Security to protect admin endpoints; use core/repositories to manipulate entries. The fact that an admin user is logged in does not automatically grant LDAP write privileges: the server still checks the ACLs of the connection performing the modification.

**Scenario D — Multi-branch directory with custom schema.** Start with core to control search bases, filters, mappers, and error handling. You can wrap it behind a domain interface and later move sufficiently stable entries to repositories if beneficial.

## 8. Common Design and Operational Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Using a repository to "check passwords" by reading `userPassword` | Broken layering, secret-exposure risk; many servers forbid reading it | Use Spring Security LDAP with bind or a properly configured password comparison mechanism |
| Concatenating username directly into a filter string | Filter injection, wrong queries, or scope bypass | Use `EqualsFilter`, builder/filter parameter binding; validate inputs |
| Confusing relative DN with full DN | Entry not found or binding with wrong DN | Document base DN clearly; distinguish search DNs from bind account DNs |
| Using Spring Data Commons `@Id` or a `Long` ID | Broken repository mapping | Use Spring LDAP ODM `@Id` and `javax.naming.Name` |
| Expecting repository paging/sorting to behave like JPA | API limits, unexpected performance issues | Bound searches, evaluate LDAP server paged results support with appropriate APIs |
| Treating LDAP groups as application roles without mapping | Users log in but receive wrong permissions | Define group search base, group type, member DN format, and `GrantedAuthority` mapping |
| Using plain LDAP when sending passwords | Passwords and sensitive data may be exposed in transit | Use LDAPS/StartTLS, verify certificates, and manage truststores properly |
| Using one high-privilege LDAP account for every feature | Larger blast radius if the application is compromised | Split read/write privileges by need, protect secrets, audit operations |
| Conflating connection loss with invalid password | Hard-to-debug incidents and inaccurate login UX | Separate authentication errors, connection/TLS errors, timeouts, and permission errors operationally without leaking sensitive details to clients |

**Notes on TLS and pooling:** LDAPS or StartTLS must match the server's certificate configuration and connection policy. When pooling, handle service-account connections separately from end-user authentication binds so a context is never reused under the wrong identity. Do not enable pooling on the assumption that all LDAP connections are interchangeable.

**Notes on testing:** With an embedded LDAP server (such as UnboundID) or a test LDAP environment, include real tests for valid/invalid DNs, filters containing special characters, missing attributes, valid/invalid bind passwords, group roles, write ACLs, and TLS/connection failures. Unit tests mocking a repository do not prove the server's schema rules and ACLs.

## 9. Self-Check Your Understanding

1. An API only needs to read `mail` by `uid` and does not handle login. Would you choose core, Data, or Security? Why?
2. Should `personRepository.findByUid(username) != null` be used as proof that a user is authenticated? Explain the difference between "entry exists" and "bind succeeded".
3. The application authenticated via LDAP, yet group `cn=admins,ou=groups,...` does not grant access to `/admin`. Which mapping should you check?
4. Why must an LDAP entity class use `javax.naming.Name` as its ID, and what happens if the base DN configuration is duplicated?
5. If an operations team wants to update `telephoneNumber` for a set of users and record an audit trail, which layer performs the directory update and which layer controls the caller's permissions?

**Suggested answers:** (1) Core or Data depending on how much entity mapping is needed; (2) no, entry lookup does not verify a secret; (3) how groups are queried and mapped to authorities; (4) the DN identifies the entry in the tree, and misconfigured base paths lead to failed lookups or binds; (5) core/Data executes the update under appropriate ACLs, Security enforces API authorization, and business audit logging should be added.

## 10. Takeaways for Proper Usage

- **Spring LDAP core** = API for working with LDAP via DNs, filters, entries, attributes, and operations; also includes ODM.
- **Spring Data LDAP** = repository layer built on ODM for more convenient entity-style access.
- **Spring Security LDAP** = authenticates login credentials via LDAP and turns results into identities/authorities in a Spring Security application.
- A system may need all three, yet the choice is driven by **the specific task**: managing directory data, accessing mapped entities, or handling login and authorization.

### Official References

- [Spring LDAP — Configuration, ContextSource, LdapClient, and LdapTemplate](https://docs.spring.io/spring-ldap/reference/configuration.html)
- [Spring LDAP — Object-Directory Mapping (ODM)](https://docs.spring.io/spring-ldap/reference/odm.html)
- [Spring Data LDAP — Configuration and Repository Limitations](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html)
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html)
