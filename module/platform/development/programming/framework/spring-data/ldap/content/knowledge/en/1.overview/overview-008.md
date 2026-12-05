# Learning Path and Prerequisites

**Spring Data LDAP** helps Java applications access LDAP directory services using a repository model and by mapping hierarchical entries to Java objects. To learn it effectively, learners need to combine knowledge of Java, Spring, the directory model, the LDAP protocol, connection security, and testing. Knowing how to write a search query is not enough to build a reliable application: the application must also understand **Distinguished Names (DN)**, **objectClass**, schemas, search scope, LDAP filters, bind permissions, TLS, and differences across directory servers.

This overview identifies **prerequisites**, **module learning goals**, the **learning sequence**, the practice environment, and a sample project roadmap. Learners will know which topics to review first, why subjects are ordered that way, how to check progress, and how to combine `LdapRepository` with `LdapTemplate` in a Spring application.

## 1. What Problem Does Spring Data LDAP Solve?

LDAP (Lightweight Directory Access Protocol) is a protocol for accessing directory services. A directory typically stores hierarchically structured information such as users, groups, organizational units, service accounts, and related attributes.

Example directory tree:

```text
dc=example,dc=org
├── ou=people
│   ├── uid=u1001
│   └── uid=u1002
├── ou=groups
│   ├── cn=developers
│   └── cn=reviewers
└── ou=service-accounts
    └── cn=svc-reader
```

A user entry can be represented in LDIF:

```ldif
dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

Where:

- **DN** identifies the entry's position in the tree.
- **RDN** is the name component relative to the parent entry, here `uid=u1001`.
- **objectClass** describes the entry type and the schema-permitted attributes.
- **uid, cn, sn, mail** are LDAP attributes, not SQL columns.
- An attribute may be absent or hold multiple values.
- Read/write permissions are enforced by the directory server via bind identity and ACLs.

Spring Data LDAP provides the repository abstraction and integrates Spring LDAP ODM to map entries to Java objects. Spring LDAP also provides `LdapTemplate` for search, lookup, CRUD, and operations requiring fine-grained control. The application must still understand the LDAP server and properly configure scope, filters, and security.

## 2. Module Learning Goals

Upon completing the roadmap, learners should be able to:

1. Explain DIT, DN, RDN, naming context, attributes, `objectClass`, and schemas.
2. Distinguish LDAP search base, scope, filter, and controls such as paging.
3. Configure Spring Boot/Spring LDAP with `ContextSource`, `LdapTemplate`, and securely managed connection details.
4. Map LDAP entries to Java entities using `@Entry`, `@Id`, `@Attribute`, and appropriate ODM annotations.
5. Design repositories extending `LdapRepository<T>` for common operations.
6. Use `LdapTemplate` and filter builders when detailed queries or operations are needed.
7. Perform schema-compliant CRUD, understand limitations when renaming/moving entries, and handle multi-valued attributes.
8. Implement search-then-bind authentication or integrate Spring Security LDAP appropriately.
9. Protect connections with LDAPS/StartTLS, manage bind accounts, and restrict ACLs.
10. Handle referrals, multiple naming contexts, replication, and differences across LDAP servers.
11. Design incremental synchronization, checkpoints, reconciliation, and deletion/DN-change handling within server capabilities.
12. Test mapping, queries, security, performance, and failure behavior against an appropriate directory.

The goal is not to memorize every class name. The goal is to **choose the right abstraction, know where data is searched, know who is permitted to read/write, and prove the system works through testing**.

## 3. Java Prerequisites

You should have a Java foundation sufficient to read and write a small application independently.

| Java Topic | What You Need to Know | Where It Will Be Used |
|---|---|---|
| Classes, objects, constructors | Declaring entities, DTOs, services | ODM entities and services |
| Interfaces and generics | Understanding repositories like `LdapRepository<T>` | Repository abstraction |
| Annotations | Reading and declaring annotations | `@Entry`, `@Id`, `@Attribute` |
| Collections | `List`, `Set`, `Map`, handling multiple values | LDAP multi-valued attributes, batching |
| Exceptions | Checked/unchecked exceptions, try/finally | JNDI, LDAP errors, closing contexts |
| Enums and records | Modeling states, DTOs | APIs and search results |
| Streams/Lambdas | Mappers, collection transformations | `AttributesMapper`, `ContextMapper` |
| Resource lifecycle | Resource management | `DirContext` |
| Strings and encoding | Unicode, escaping, validation | LDAP filters, DNs, input data |

### Common Java Types

You will encounter types from JNDI and Spring LDAP:

- `javax.naming.Name`: represents structured names, commonly used for DNs.
- `javax.naming.ldap.LdapName`: LDAP implementation of `Name`.
- `javax.naming.directory.Attributes`: a collection of LDAP attributes.
- `javax.naming.directory.Attribute`: a single attribute, potentially multi-valued.
- `javax.naming.directory.DirContext`: context for directory operations.
- `Optional<T>`: represents a result that may not exist.
- `List<T>` and `Set<T>`: search results and multi-valued attributes.

Note: `javax.naming` is the Java SE JNDI API. Do not change it to `jakarta.naming` when moving to Spring Framework 6/Spring Boot 3. Likewise, Spring LDAP ODM's `@Id` annotation differs from JPA's `jakarta.persistence.Id`.

### Java Readiness Self-Assessment

You are ready if you can:

- Write a class with constructors, fields, getters/setters, and an interface.
- Create `List<User>` and `Map<String, Set<String>>`.
- Handle exceptions when a method calls an external resource.
- Read a method accepting `Attributes` and convert it into a DTO.
- Understand why `DirContext` must be closed in `finally` or an equivalent resource-management block.

If you are still weak in generics, collections, or exceptions, review them before diving deep into ODM and connection operations.

## 4. Spring Prerequisites

This module assumes familiarity with fundamental Spring concepts:

- **Dependency Injection:** injecting services, repositories, and templates via constructors.
- **Beans and configuration:** understanding `@Configuration`, `@Bean`, `@Component`, and Spring-managed lifecycles.
- **Spring Boot configuration:** reading YAML/properties, profiles, and environment variables.
- **Repository abstraction:** understanding repository interfaces and how Spring generates implementations.
- **Exception handling:** translating directory-layer errors into appropriate business errors.
- **Testing:** using JUnit, Spring test contexts, and mocks when appropriate.

A service can receive a repository via constructor injection:

```java
import org.springframework.stereotype.Service;

@Service
public class DirectoryPeopleService {

    private final DirectoryPersonRepository repository;

    public DirectoryPeopleService(
            DirectoryPersonRepository repository) {
        this.repository = repository;
    }

    // User search/read business methods will be added
    // after the repository and LDAP context have been configured.
}
```

You do not need to know all of Spring Security or every Spring module before starting. However, if the application uses LDAP for login, you must understand how authentication differs from authorization and study the Spring Security LDAP portion during the security phase.

## 5. LDAP Prerequisites

This is the most critical domain foundation. Before learning repositories, master the following concepts.

### 5.1 Directory Information Tree and DN

A directory is organized as a tree. Each entry has a DN composed of RDNs along the path from the entry up to parent/root entries.

```text
uid=u1001,ou=people,dc=example,dc=org
└──── RDN ────┘└──── parent path ──────┘
```

You should distinguish:

- Full DN vs. relative DN with respect to the context base.
- An RDN vs. an LDAP attribute sharing the same name.
- Current DN vs. a stable business identifier.
- How renaming/moving alters a DN.

### 5.2 Attributes and objectClass

An entry has attributes such as `uid`, `cn`, `sn`, and `mail`. Object classes like `person` and `inetOrgPerson` define entry structure according to the schema. An attribute can be mandatory, optional, or multi-valued.

### 5.3 Schema and Matching Rules

Schemas define syntaxes, object classes, MUST/MAY attributes, and matching rules. For example, equality or substring filters operate according to the attribute's and server's rules. A Java string comparison expression does not automatically have the same semantics as an LDAP matching rule.

### 5.4 Search Base, Scope, and Filter

An LDAP search typically needs three components:

```text
Base DN:  ou=people,dc=example,dc=org
Scope:    SUBTREE
Filter:   (&(objectClass=inetOrgPerson)(uid=u1001))
```

- **Base DN:** starting point for the search.
- **Scope:** searching the entry itself, immediate children, or the entire subtree.
- **Filter:** entry selection condition in LDAP filter syntax.

Understand AND, OR, NOT, presence, equality, substring filters, and value escaping. Never concatenate raw filter strings from user input.

### 5.5 Bind and ACLs

LDAP bind establishes the identity of the connection. ACLs decide which entries and attributes that identity can search, read, add, modify, or delete. Knowing a DN does not imply read permission; a successful search does not imply the user's bind password is valid.

## 6. Networking and Security Prerequisites

LDAP is a network protocol. Learners should understand:

- DNS and the LDAP server's hostname.
- TCP connections, ports, and timeouts.
- X.509 certificates, CAs, truststores, and hostname verification.
- TLS handshakes and the difference between LDAPS and StartTLS.
- Secret management and the principle of least privilege.
- Authentication, authorization, sessions, and auditing.
- Network segmentation, firewalls, and connectivity to domain controllers.

Common ports:

| Service | Common Default Port | Notes |
|---|---:|---|
| LDAP | 389 | Can be upgraded with StartTLS if configured on server/client |
| LDAPS | 636 | TLS from connection start |
| Global Catalog LDAP (AD) | 3268 | GC searches, restricted attribute set |
| Global Catalog LDAPS (AD) | 3269 | GC over TLS |

These are common ports, not a guarantee your server uses them. Confirm actual endpoints with your directory administrators.

**Never practice SIMPLE binds with real passwords over cleartext LDAP connections.** Use a test directory and LDAPS/StartTLS with certificate verification. Never disable certificate checks merely to make a connection succeed.

## 7. Required Practice Environment

A minimal learning environment includes:

1. A JDK compatible with the project's Spring Boot/Spring LDAP versions.
2. An IDE or editor with Java support.
3. Maven or Gradle.
4. An LDAP test server that can be started/stopped and loaded with LDIF.
5. An LDAP client such as `ldapsearch`/`ldapwhoami` or an equivalent admin tool.
6. A test truststore/CA for practicing LDAPS or StartTLS.
7. JUnit and testing libraries compatible with your chosen dependencies.

### Choosing an LDAP Server for the Lab

You can use OpenLDAP in a container or a dedicated test directory. If learning Active Directory, set up a separate AD lab to verify `objectClass`, `sAMAccountName`, `objectGUID`, `memberOf`, Global Catalog, and vendor-specific limits.

Do not treat an embedded/mock LDAP server as a full substitute for every product. It is useful for testing mappings and basic CRUD; referrals, replication, ACLs, password policies, and AD controls require a more realistic environment.

### Initial LDIF Data

Minimal example to build a test branch (the schema/server must support these object classes):

```ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=u1001,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: u1001
cn: An Nguyen
sn: Nguyen
mail: an@example.org
```

This LDIF is solely illustrative lab data. Servers vary in default schemas; entries must conform to the server schema, and test passwords must be configured using the server's secure mechanism.

## 8. Preparing a Spring Boot Project

When creating the project, choose dependencies compatible with the Spring Boot and Spring Data LDAP versions the application will use. With Spring Boot, start from the LDAP starter rather than pinning disparate versions manually.

Illustrative Maven dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-ldap</artifactId>
</dependency>
```

If the project does not use Spring Boot dependency management, manage compatible versions for Spring Data LDAP, Spring LDAP, and related dependencies carefully. **Do not arbitrarily mix versions** of Spring Data Commons, Spring LDAP, and Querydsl.

Example connection configuration using environment variables:

```yaml
spring:
  ldap:
    urls: ldaps://localhost:636
    base: dc=example,dc=org
    username: cn=svc-reader,ou=service-accounts,dc=example,dc=org
    password: ${LDAP_BIND_PASSWORD}
```

These values are examples only. Set URL, base DN, bind DN, and secret to match your test directory. Never store real passwords in a Git repository. Across multiple environments, use appropriate profiles and secret managers.

## 9. Recommended Learning Path

Study in the following order so each stage builds on prior knowledge:

1. **Directory fundamentals and LDAP protocol.** Learn DIT, DN/RDN, naming contexts, attributes, objectClass, schemas, bind, and search base/scope/filter. Practice reading LDIF and using an LDAP client to search entries.
2. **Spring LDAP configuration.** Create `ContextSource`, `LdapTemplate`, and configure base DN, bind account, timeouts, and connection environment. Verify connectivity before writing repositories.
3. **Entity mapping and ODM.** Declare `@Entry`, `@Id Name`, `@Attribute`, and understand relative DNs and multi-valued attributes. Read an entry into a Java object and inspect each field.
4. **Repositories and querying.** Create `LdapRepository<T>`, query methods, `findById`, and attribute searches. Distinguish query derivation from filter builders and verify APIs for your version.
5. **LdapTemplate and CRUD.** Use `LdapTemplate` when needing custom base/scope/filters, mappers, attribute modifications, renames, or fine-grained operations. Understand schemas, parent DNs, and write permissions.
6. **TLS, bind authentication, and Spring Security LDAP.** Configure LDAPS/StartTLS, search DN then bind, handle empty passwords, classify errors, and separate authentication from authorization.
7. **Topology, referrals, and server differences.** Learn naming contexts, replication, referrals, RootDSE, AD Global Catalog, ACLs, and controlled querying across multiple sources.
8. **Synchronization, performance, and operations.** Learn incremental sync, checkpoints, reconciliation, connection pooling, avoiding N+1 queries, paging, metrics, and server limits.
9. **Testing and capstone project.** Write unit/integration tests, verify TLS/ACLs, injection protection, server errors, and performance; complete a runnable directory service in the lab.

This order is a recommended roadmap—not every project must implement every feature. If an application only reads an internal directory, replication or advanced sync can wait; if handling multi-domain authentication, prioritize topology and security early.

## 10. Questions to Answer Before Writing Code

Before creating entities or repositories, gather the following details from the directory owner or environment configuration:

| Question | Why It Matters |
|---|---|
| Which LDAP server product/version is used? | Determines schemas, controls, referrals, and matching rules |
| What are the endpoint and TLS mode? | Ensures proper connectivity and protects credentials |
| What is the naming context/base DN? | Prevents searching the wrong tree or over-broadening scope |
| Which OUs hold users/groups? | Determines search base and scope |
| Is the login attribute `uid`, `cn`, `sAMAccountName`, or UPN? | Avoids guessing schema from usernames |
| Which object classes are used? | Entities/filters must match the server |
| Which attributes are required/optional/multi-valued? | Ensures accurate mapping and validation |
| Which ACLs does the service account have? | Clarifies allowed operations |
| Are there multiple domains/replicas/referrals? | Guides topology and consistency policies |
| Entry count and search limits? | Informs paging, indexing, and timeouts |
| Sync needed or direct reads only? | Determines data sources and checkpoints |
| Who owns the data? | Prevents overwrites or wrong-direction syncs |

Never put passwords, private keys, tokens, or real personal data into study notes, tickets, or logs. Mark unknown items as **unconfirmed** and ask the directory owner to supply them.

## 11. Choosing the Right Tool: Repository, ODM, or LdapTemplate?

These three abstractions are commonly used together but address different needs:

| Tool | When to Use | Examples |
|---|---|---|
| **Spring Data LDAP ODM** | Describe mapping between LDAP entries and Java entities | `@Entry`, `@Id`, `@Attribute` |
| **LdapRepository<T>** | Familiar CRUD and repository queries | `findByUid`, `findById(Name)` |
| **LdapTemplate** | Dynamic queries, custom mappers, fine-grained LDAP operations | `search`, `lookup`, `authenticate`, `modifyAttributes` |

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
public class DirectoryPerson {
    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    public DirectoryPerson() {}

    public Name getDn() { return dn; }
    public void setDn(Name dn) { this.dn = dn; }
    public String getUid() { return uid; }
    public void setUid(String uid) { this.uid = uid; }
    public String getCommonName() { return commonName; }
    public void setCommonName(String commonName) {
        this.commonName = commonName;
    }
}
```

Repository:

```java
import java.util.List;
import org.springframework.data.ldap.repository.LdapRepository;

public interface DirectoryPersonRepository
        extends LdapRepository<DirectoryPerson> {

    List<DirectoryPerson> findByUid(String uid);
}
```

A service can use repositories for fixed queries and `LdapTemplate` for dynamic searches or specialized operations. Do not force every operation into a repository if doing so sacrifices control over scope, filters, attributes, and error handling.

## 12. Learning Safe Filters and DNs

This is an essential skill before building any endpoint that accepts user input.

**LDAP filters** and **DNs** have different escaping syntaxes. Never use a single escape function for both.

Equality filter:

```java
import org.springframework.ldap.filter.EqualsFilter;

String safeFilter =
        new EqualsFilter("uid", userInput).encode();
```

DN builder:

```java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

Name userDn = LdapNameBuilder.newInstance("ou=people")
        .add("uid", userInput)
        .build();
```

Rules:

- Attribute names and base DNs should be controlled by application configuration/allowlists.
- User-supplied values must be escaped according to the exact filter or DN context.
- Never accept raw LDAP filters or arbitrary base DNs from HTTP requests.
- Enforce length and character limits per business rules.
- Use the narrowest search scope that satisfies requirements.
- Set timeouts/size limits and handle truncated results.
- Test with `*`, `(`, `)`, backslashes, Unicode, and empty inputs.

Escaping prevents input from altering syntax; it **does not grant permission** for the caller to access an entry. Authorization and ACLs must still be enforced independently.

## 13. Testing Is Part of the Roadmap, Not the Final Step

Test across layers:

| Test Type | Goal | Example |
|---|---|---|
| Unit test | Validation logic, DN/filter builders, mappers | Escape username, build DN |
| Repository test | ODM mapping and query methods | `findByUid`, `findById` |
| Integration test | Real LDAP connectivity and behavior | Search, add, modify, delete |
| Security test | Bind, TLS, ACLs, injection | Wrong password, empty password, invalid cert |
| Topology test | Referrals, multiple NCs, replicas | Partial results, failover |
| Performance test | Operation counts and latency | Avoid N+1, paging, pooling |

Mocks are useful for unit tests, but they do not prove the directory server supports schemas, matching rules, referrals, controls, or password policies. Specialized features must be tested against the target server type and version.

### Basic Testing Checklist

- Relative and full DNs are resolved properly against the context base.
- Entries missing optional attributes do not cause unexpected mapper failures.
- Multi-valued attributes do not drop elements.
- Search scopes stay within approved OUs.
- Usernames with special characters do not cause LDAP injection.
- Read-only service accounts cannot perform modify/delete operations.
- Both wrong-password binds and empty-password binds fail.
- Invalid TLS certificates cause connections to fail safely.
- Searches hitting size/time limits are not treated as complete results.
- Renames/moves do not cause stale caches or DN keys to be misused.

## 14. Phased Practice Roadmap

A study plan can be divided into five phases. Durations below are **estimates** depending on Java/Spring background and lab time.

| Phase | Content | Deliverable to Complete |
|---|---|---|
| 1. Foundations | Java, Spring DI, LDAP tree, DNs, schemas, filters | Draw a DIT and read/write test LDIF |
| 2. Connection and mapping | ContextSource, LdapTemplate, ODM | Read an entry into a Java entity |
| 3. Repository and CRUD | LdapRepository, queries, create/modify/delete | Service managing users in a test OU |
| 4. Security and topology | TLS, bind, ACLs, referrals, multi-domain | Test login and safe error handling |
| 5. Operations and capstone | Sync, paging, performance, integration tests | Tested, observable directory service |

### Example 5-Session Study Schedule

- **Session 1:** read LDIF, identify DN/RDN, schemas, objectClass, and practice searching with an LDAP client.
- **Session 2:** create a Spring Boot project, configure the context source, and read entries using LdapTemplate.
- **Session 3:** declare ODM entities, repositories, and implement CRUD in a test OU.
- **Session 4:** configure TLS, bind authentication, ACLs, and test injection protection.
- **Session 5:** write integration tests, measure LDAP operations, and handle paging/referrals within project scope.

If you are new to LDAP, spend extra time on Session 1. If you already operate AD/OpenLDAP, shorten the basics and focus on Spring mapping, security, and testing.

## 15. Suggested Capstone Project

An end-to-end exercise is building a **Directory People Service** with the following capabilities:

1. Find a user by login attribute within an approved OU.
2. Read basic details: UID, display name, email.
3. Create and update a user in a test directory with appropriate permissions.
4. Read a user's direct groups according to the actual schema.
5. Verify login credentials via bind authentication.
6. Reject filter injection and empty passwords.
7. Return clear errors when the LDAP server times out or TLS fails.
8. Record metrics for LDAP search counts and latency.
9. Include tests for missing attributes, multi-valued attributes, rename/move, and ACLs.
10. Write deployment documentation covering endpoints, base DNs, schemas, TLS, bind permissions, and operational procedures.

### Target Architecture Diagram

```text
HTTP API
   │
   ▼
Application Service
   │
   ├── DirectoryPersonRepository
   │       │
   │       └── ODM mapping
   │
   ├── LdapTemplate
   │       └── Search/filter/modify operations
   │
   └── Authentication component
           └── Search DN + user bind
                   │
                   ▼
              ContextSource
                   │
             LDAPS / StartTLS
                   │
                   ▼
               LDAP Server
            schema + ACL + DIT
```

Separate business services from LDAP details to make testing easier. Never let controllers construct DNs or filters themselves. Never return raw LDAP attributes from the API; map them into DTOs containing only permitted fields.

## 16. Module Completion Criteria

You can consider the goal achieved when you can independently perform the following without blindly copying examples:

- [ ] Explain DN, RDN, naming context, objectClass, and schema using a concrete directory tree.
- [ ] Write valid LDIF matching the test LDAP server's schema.
- [ ] Configure Spring LDAP with endpoint, base, bind identity, and TLS.
- [ ] Create an ODM entity with accurate `@Entry`, `@Id Name`, and `@Attribute`.
- [ ] Write a repository and distinguish lookup by DN from attribute search.
- [ ] Use LdapTemplate/filter builders for searches and fine-grained operations.
- [ ] Explain the difference between filter escaping and DN escaping.
- [ ] Perform safe search-then-bind and distinguish authentication from authorization.
- [ ] Recognize referrals, partial results, naming contexts, and replication lag.
- [ ] Choose a synchronization or reconciliation approach aligned with server capabilities.
- [ ] Measure and reduce unnecessary LDAP operations, especially N+1 queries.
- [ ] Write integration tests proving schema, ACL, TLS, and query outcomes.
- [ ] Know when to pause and ask the directory owner if schema, base DN, or permissions are unclear.

## 17. Common Learning Pitfalls

| Misconception | Correct Understanding |
|---|---|
| DN is like a username | Username is a login value; DN is the entry's path in the tree |
| `uid` is always unique | Uniqueness depends on schema, scope, and business rules |
| `@Id` is `Long` like JPA | LDAP ODM typically uses `javax.naming.Name` to hold the DN |
| `@Entry` creates objectClasses on the server | The annotation describes mapping; the server schema must already exist |
| Repositories automatically handle every filter | Query capabilities depend on module/version and server |
| LDAP search is like SQL JOIN | LDAP filters match entries; DN links must be resolved separately |
| SUBTREE searches the entire forest | Scope applies only to data served by the target server |
| Replicas always hold the latest data | Replication can lag |
| A referral is a replica | A referral is a pointer to another endpoint |
| Finding a user in search means password is valid | You must bind with the user's DN and credentials |
| HTTPS protects backend LDAP automatically | The app–LDAP connection also needs TLS |
| Empty result means entry does not exist | Could be caused by ACLs, base/scope, timeouts, or partial results |
| Increasing pool size fixes N+1 | Reduce the number of LDAP operations first |
| Passing mocks proves real server support | Integration tests against an appropriate server/schema are required |

## 18. How to Use the Lessons and Examples in This Module

In each lesson:

1. Read the objectives and terminology before running code.
2. Confirm the dependency versions used by your project.
3. Cross-check attribute/objectClass names against your test directory.
4. Run examples in a test environment—never copy production endpoints or secrets.
5. Read the limitations and common errors sections, not just the happy-path code.
6. Write an extra negative test: invalid input, missing permission, wrong DN, server failure, or truncated results.
7. Document behavioral differences between your server and the lesson examples.

Examples in this module use illustrative naming contexts like `dc=example,dc=org` and OUs `people`/`groups`. These are sample values, not default configurations for every LDAP server. For Active Directory, adjust object classes, login attributes, DNs, group memberships, and specialized controls.

## 19. Foundational References

When checking protocol-level or API behavior, prioritize official documentation:

- [RFC 4511 — Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 4513 — LDAP Authentication Methods and Security Mechanisms](https://www.rfc-editor.org/rfc/rfc4513).
- [RFC 4515 — LDAP Search Filter String Representation](https://www.rfc-editor.org/rfc/rfc4515).
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/).
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/).
- [Spring Security LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html).
- [Microsoft Learn — Active Directory Domain Services](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/).

Documentation and APIs can change across versions. Whenever a method or feature is used in a project, open the reference/Javadoc for **the exact resolved version** and run tests to verify.

## 20. Preparation Checklist Before Getting Started

- [ ] I can read and write Java classes/interfaces, generics, and collections.
- [ ] I understand Spring DI, bean configuration, repositories, and application properties.
- [ ] I can distinguish DN, RDN, attributes, objectClass, and schema.
- [ ] I understand base DN, search scope, and LDAP filters.
- [ ] I know the role of bind identities and ACLs.
- [ ] I have an LDAP test server and sample LDIF data.
- [ ] I know how to connect over LDAPS/StartTLS and verify certificates.
- [ ] I have JUnit and an integration testing environment.
- [ ] I know which endpoints, bases, schemas, and permissions to ask the directory owner about.
- [ ] I understand examples must be adapted to the actual server and version.

**Conclusion:** to master **Spring Data LDAP**, start with Java and Spring basics, then learn directory trees, DNs, schemas, filters, and bind, and finally move on to ODM, repositories, `LdapTemplate`, security, topology, synchronization, and performance. This sequence helps you understand both **how Spring maps entries** and **what the LDAP server actually permits**. Completing the capstone project and integration tests against an appropriate directory is the best proof that you are ready to apply this knowledge in a real application.
