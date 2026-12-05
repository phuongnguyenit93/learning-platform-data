# How Repositories Use the Spring LDAP Infrastructure

## 1. Architectural Question: Does an LDAP Repository Actually Connect to the Directory on Its Own?

When developing a **Spring Data LDAP** application, we usually declare an interface:

~~~java
public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
}
~~~

Then we simply inject and call it:

~~~java
List<PersonEntry> people = personRepository.findByUid("alice");
~~~

There is no developer-written `PersonRepositoryImpl` class, yet the application still executes a **real LDAP Search** and returns Java objects. This behavior is the result of collaboration between **Spring Data repository infrastructure** and **Spring LDAP**:

- **Spring Data LDAP** inspects the interface, constructs a repository proxy, recognizes CRUD operations, and builds LDAP queries from method names or `@Query`.
- **Spring LDAP** supplies `LdapTemplate`/`LdapOperations`, filter builders, JNDI access, and **Object-Directory Mapping (ODM)** to convert LDAP entries into Java objects.
- **`ContextSource`** manages acquiring `DirContext`/`LdapContext`, connection details, bind identity, and base DN.
- **The LDAP server** executes Search, Add, Modify, and Delete, enforcing schemas, `objectClass`, and ACL permissions.

This lesson explains the path of **a single repository call from Java to the LDAP server and back**, how Spring Boot wires those components together, and the limits that cannot be assumed from the familiar Spring Data JPA repository interface.

### Learning Objectives

After this lesson, you will be able to:

1. Diagram the layers Spring Data LDAP → Spring LDAP → JNDI → LDAP server.
2. Explain why the `LdapRepository<T>` interface works without writing an implementation yourself.
3. Distinguish `LdapRepositoryFactoryBean`, `LdapRepositoryFactory`, `SimpleLdapRepository`, `LdapTemplate`, `ObjectDirectoryMapper`, and `LdapContextSource`.
4. Describe the journey of `findById(Name)`, query methods, and `save(...)`.
5. Configure Spring Boot or `@EnableLdapRepositories` so repositories use the intended `LdapTemplate`.
6. Know when to drop down to `LdapTemplate`, how to verify filters, DNs, schemas, ACLs, and integration errors.
7. Design integration tests proving that repositories and templates access the same directory properly.

> **Key takeaway:** A repository is an **API and query-execution layer** built on top of Spring LDAP; it does not replace `LdapTemplate`, the LDAP protocol, or directory administration.

## 2. Viewing the Entire Architecture Top-Down

~~~mermaid
flowchart TD
    A["Controller / Batch / Business Service"] --> B["PersonRepository: Java interface"]
    B --> C["Spring Data repository proxy"]
    C --> D["Query method: method name / @Query"]
    C --> E["SimpleLdapRepository: CRUD"]
    D --> F["Spring LDAP: LdapOperations / LdapTemplate"]
    E --> F
    F --> G["ODM: ObjectDirectoryMapper"]
    F --> H["ContextSource: LdapContextSource"]
    G --> F
    H --> I["JNDI: DirContext / LdapContext"]
    I --> J["LDAP server: base DN, schema, ACL"]
    J --> K["People / Groups / Other entries"]
~~~

The diagram depicts **logical responsibilities**, not a fixed stack trace across every version. For instance, the CRUD implementation may invoke ODM methods on `LdapOperations`, while query methods pass through LDAP query generation before delegating execution to Spring LDAP.

| Layer | Representative components | Responsibility |
| --- | --- | --- |
| Application | Services, APIs, jobs | Business rules, search scope limits, application authorization |
| Spring Data Commons | Repository metadata, proxy/factory infrastructure | Interface discovery, proxy creation, method call dispatch |
| Spring Data LDAP | `LdapRepositoryFactoryBean`, `LdapRepositoryFactory`, `SimpleLdapRepository` | Connects repositories to LDAP operations, CRUD, and query derivation |
| Spring LDAP ODM | `@Entry`, `@Id`, `@Attribute`, `ObjectDirectoryMapper` | Maps entry DN/attributes to Java objects and vice versa |
| Spring LDAP core | `LdapOperations`, `LdapTemplate`, `LdapQueryBuilder` | Executes lookup/search/modify, manages callbacks and exceptions |
| Spring LDAP connection | `ContextSource`, `LdapContextSource` | Creates LDAP contexts from URL, base DN, and bind credentials |
| JNDI LDAP provider | `DirContext`, `LdapContext`, `Attributes` | Exchanges LDAP operations with the server |
| Directory server | OpenLDAP, Active Directory, UnboundID, ... | Stores entries and enforces schema, ACLs, matching rules, and controls |

The same module can use **repositories for routine operations** and **`LdapTemplate` for operations needing fine-grained control** without building two separate connection paths. Both should share the same `ContextSource` configuration when targeting the same directory.

## 3. Boundary Between Spring Data LDAP and Spring LDAP

### 3.1. Spring Data LDAP: turning an interface into a data-access API

Spring Data LDAP takes an interface such as:

~~~java
import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;

public interface PersonRepository extends LdapRepository<PersonEntry> {
    List<PersonEntry> findByUid(String uid);
    List<PersonEntry> findByCommonNameStartingWith(String prefix);
}
~~~

The framework handles:

1. Reading **interface metadata**: entity `PersonEntry`, inherited methods, and query methods.
2. Creating the **repository bean/proxy** when the Spring context starts.
3. Classifying methods: CRUD methods already have a backing implementation, while query methods require parsing the name or annotation.
4. Combining LDAP/ODM metadata to build query requests.
5. Delegating execution to **Spring LDAP operations**.
6. Returning `PersonEntry`, a collection, or `Optional` according to the method signature.

The main benefit is reducing boilerplate and offering a domain-model-oriented API, **not** turning LDAP into JPA or JDBC.

### 3.2. Spring LDAP: executing LDAP operations

`LdapTemplate` provides methods such as:

~~~java
ldapTemplate.lookup(relativeDn, attributesMapper);
ldapTemplate.search(base, filter, attributesMapper);
ldapTemplate.findByDn(relativeDn, PersonEntry.class);
ldapTemplate.create(personEntry);
ldapTemplate.update(personEntry);
ldapTemplate.delete(personEntry);
~~~

The first group operates with callbacks/JNDI attributes; the second applies **ODM mapping**. There are also `modifyAttributes`, `rename`, search controls, and context-handling APIs.

`LdapOperations` is the **interface** implemented by `LdapTemplate`. Within the repository infrastructure, the default implementation **can accept an `LdapOperations`**, so each repository does not have to manage connections or translate exceptions on its own.

### 3.3. Spring LDAP ODM: not JPA entity mapping

An LDAP entry has:

~~~text
dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
~~~

The Java class needs metadata from **Spring LDAP ODM**:

- `@Entry`: base and `objectClass` values represented by the entity.
- `@Id`: the **DN** field of type `javax.naming.Name`.
- `@Attribute`: maps a Java field to an LDAP attribute name.
- `@DnAttribute`: maps a DN component to a field when needed.
- `@Transient`: a field that is not mapped to LDAP.

**Do not mistakenly use** `jakarta.persistence.Id`, JPA `@Entity`, or `org.springframework.data.annotation.Id` in place of the LDAP ODM annotations. LDAP entities do not auto-generate numeric keys and have no SQL tables or foreign-key relationships like JPA.

## 4. At Application Startup: How Does Spring Create Repositories?

### 4.1. Adding the appropriate dependency

Example Gradle Kotlin DSL with Spring Boot:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-ldap")
}
~~~

This starter bundles the components needed for Spring LDAP connectivity and Spring Data LDAP under Spring Boot's compatible dependency management.

If you only depend on `spring-ldap-core`, the application can use `LdapTemplate`, but **you should not assume Spring Data LDAP repositories will appear automatically** if the dependency and repository configuration are missing.

### 4.2. Which beans does Spring Boot wire?

Example `application.yml`:

~~~yaml
spring:
  ldap:
    urls: "ldaps://ldap.example.org:636"
    base: "dc=example,dc=org"
    username: "${LDAP_BIND_DN}"
    password: "${LDAP_BIND_PASSWORD}"
~~~

In an application meeting the auto-configuration conditions of the Boot version, the framework can set up:

~~~text
spring.ldap.* properties
    |
    +--> LdapContextSource / ContextSource
    |       - URL, base DN, bind identity
    |       - TLS config, JNDI environment
    |
    +--> LdapTemplate bean ("ldapTemplate")
            |
            +--> ObjectDirectoryMapper for ODM
                    |
                    +--> Repository infrastructure using LdapTemplate
~~~

Spring Boot also supports **auto-scanning repositories and entities** in the appropriate configured packages. User-declared beans can cause auto-configuration to **back off**; do not rely on both automatic and manual configuration without verifying the actual beans registered.

Specifically:

- `spring.ldap.urls` is the LDAP endpoint, not the base DN.
- `spring.ldap.base` is the **client-side base DN**; it does not create suffixes or OUs on the server.
- `spring.ldap.username`/`password` is the **application's bind identity**, not the account of the user being searched.
- When configuring `ldaps://`, Java must trust the CA and verify the server's hostname.
- Passwords must be provided from a secret store or runtime environment, never committed to Git.

### 4.3. When is `@EnableLdapRepositories` needed?

If repositories live within the auto-scan package scope, Spring Boot typically already enables repository support. When explicit control over packages or multiple LDAP contexts is needed, you can declare:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(
    basePackages = "com.example.directory.repository"
)
public class LdapRepositoryConfiguration {
}
~~~

`@EnableLdapRepositories` instructs Spring to **scan for matching repository interfaces in the package** and register proxy beans.

**Notes:**

- This is an **intentional alternative or supplement** to auto-configuration scope; avoid registering the same repository twice.
- `basePackages` specifies where to scan for **Java repository interfaces**, not an LDAP search base like `ou=people`.
- `@EntityScan` can configure entity scanning scope when packages fall outside defaults; it does **not** make the LDAP server create entries.
- You do not need to put `@Repository` on every interface once it is discovered and registered by Spring Data infrastructure.

### 4.4. Factory, proxy, and backing implementation

In Spring Data LDAP, the components worth knowing are:

| Component | Role |
| --- | --- |
| `LdapRepositoryFactoryBean` | Spring `FactoryBean` integrating repository registration into the container |
| `LdapRepositoryFactory` | Builds the repository proxy and selects the backing implementation for the interface |
| `SimpleLdapRepository<T>` | Backing implementation for CRUD methods and specific LDAP queries |
| `LdapMappingContext` | Domain-class metadata for the Spring Data LDAP infrastructure |
| `ObjectDirectoryMapper` | ODM mapping between annotated Java classes and LDAP attributes/DNs |
| `LdapOperations` (`LdapTemplate`) | Provides executed LDAP operations and context management |

In the current API, `SimpleLdapRepository<T>` conceptually has the constructor:

~~~java
SimpleLdapRepository(
    LdapOperations ldapOperations,
    ObjectDirectoryMapper odm,
    Class<T> entityType
)
~~~

This is a **framework signature shown to explain dependencies**, not code an application should instantiate with `new`. The constructor shows that the repository implementation depends on **Spring LDAP operations, the ODM mapper, and the entity type**. A repository interface does not own its own socket or JNDI connection per method.

`LdapRepositoryFactory` also resolves query methods and additional repository fragments when configured. Class or extension names may vary across versions; what remains stable is the **separation of responsibilities** between repository infrastructure and Spring LDAP.

## 5. Declaring a Complete Entity and Repository

### 5.1. Entity with DN and attributes

~~~java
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
public class PersonEntry {

    @Id
    private Name dn;

    @Attribute(name = "uid")
    private String uid;

    @Attribute(name = "cn")
    private String commonName;

    @Attribute(name = "sn")
    private String surname;

    @Attribute(name = "mail")
    private String email;

    public PersonEntry() { }

    public Name getDn() { return dn; }
    public void setDn(Name value) { dn = value; }

    public String getUid() { return uid; }
    public void setUid(String value) { uid = value; }

    public String getCommonName() { return commonName; }
    public void setCommonName(String value) {
        commonName = value;
    }

    public String getSurname() { return surname; }
    public void setSurname(String value) {
        surname = value;
    }

    public String getEmail() { return email; }
    public void setEmail(String value) { email = value; }
}
~~~

Here:

- `PersonEntry` describes an entry with `objectClass=inetOrgPerson`.
- The `dn` field is the **repository identifier**; it is not necessarily `uid`.
- `@Attribute(name="cn")` maps the `commonName` property to LDAP `cn` instead of looking for an attribute named `commonName`.
- `sn` is typically a required attribute under the `person` schema and must be present when creating new entries.
- `@Entry.base="ou=people"` specifies the branch for this entity type, while `ContextSource.base="dc=example,dc=org"` specifies the client's overall base.
- Attribute fields must be checked against the actual schema and read permissions; a `null` field does not automatically mean a mapping error.

**Example DNs:**

~~~text
Full DN on the server:
  uid=alice,ou=people,dc=example,dc=org

DN typically used relative to ContextSource base:
  uid=alice,ou=people
~~~

Do not manually append the suffix to a relative DN if the API already configures the base; nor should you use `String.split(",")` to parse DNs containing escaped characters. When building DNs from input, use `LdapName`/`LdapNameBuilder` as intended.

### 5.2. Repository interface

~~~java
import java.util.List;

import org.springframework.data.ldap.repository.LdapRepository;
import org.springframework.data.ldap.repository.Query;

public interface PersonRepository extends LdapRepository<PersonEntry> {

    List<PersonEntry> findByUid(String uid);

    List<PersonEntry> findByCommonNameStartingWith(String prefix);

    @Query("(&(objectClass=inetOrgPerson)(mail=?0))")
    List<PersonEntry> findByMailAddress(String mail);
}
~~~

`LdapRepository<T>` takes **one type parameter**, the entity type; the ID type is fixed to `javax.naming.Name`. Do not write it like JPA `JpaRepository<PersonEntry, Long>`, or assume `findById("alice")` searches by `uid`.

Here:

- `findByUid` is a **derived query**: Spring Data LDAP reads `Uid` as a Java property and builds the corresponding LDAP condition.
- `findByCommonNameStartingWith` expresses **substring/prefix** semantics rather than equality.
- `@Query` is a static LDAP filter with placeholder `?0`; bound parameters are **encoded** by the framework according to filter rules.
- When you need to pass a dynamically constructed `LdapQuery` from the application, `LdapRepository` provides methods such as `findAll(LdapQuery)` and `findOne(LdapQuery)` alongside CRUD.
- Supported query types, keyword names, escaping, and matching rule behavior must be verified against your **actual Spring Data LDAP version and directory server**.

## 6. Flow of `findById(Name)`: Direct DN Lookup via Spring LDAP

Suppose a service has injected the repository:

~~~java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

import java.util.Optional;

public Optional<PersonEntry> findAlice(PersonRepository repository)
        throws Exception {

    Name id = new LdapName("uid=alice,ou=people");
    return repository.findById(id);
}
~~~

Logical flow:

~~~mermaid
sequenceDiagram
    participant S as Application service
    participant R as Repository proxy
    participant Impl as SimpleLdapRepository
    participant L as LdapOperations / LdapTemplate
    participant C as ContextSource / JNDI
    participant D as LDAP server
    S->>R: findById(Name)
    R->>Impl: Dispatch CRUD using entity metadata
    Impl->>L: Lookup/ODM by DN
    L->>C: Acquire LDAP context
    C->>D: LDAP read at specified DN
    D-->>C: Entry + attributes or error
    C-->>L: JNDI result
    L->>L: ObjectDirectoryMapper → PersonEntry
    L-->>Impl: Object or not-found state
    Impl-->>R: Optional<PersonEntry>
    R-->>S: Result
~~~

Points to keep in mind:

1. **`findById` looks up by DN**; it does not perform a directory-wide search by `uid`.
2. `Name` is interpreted relative to `ContextSource`'s base convention; verify against the actual DN on the server.
3. Schema and `@Entry` determine whether the entry matches the entity for mapping.
4. `ContextSource` determines the bind account/TLS; the repository does not open separate read permissions on its own.
5. Spring LDAP performs the read and mapping; there is no entity manager or SQL query.
6. Not every failure turns into `Optional.empty()`: dropped connections, wrong bind credentials, missing permissions, or schema errors must be handled and observed separately.

If you only have a `uid` value and **do not know the exact DN** (people may reside in multiple OUs), use `findByUid(...)` or `LdapTemplate.search(...)` instead of guessing the entry's location.

## 7. Query Method Flow: From Method Name to LDAP Search

The call:

~~~java
List<PersonEntry> people = personRepository.findByUid("alice");
~~~

differs from `findById(...)`: the framework does not have a DN to read directly. Instead, it constructs an **LDAP Search** based on entity mapping and the method name condition.

~~~mermaid
sequenceDiagram
    participant S as Service
    participant P as Repository proxy
    participant Q as Spring Data LDAP query infrastructure
    participant T as LdapTemplate
    participant J as JNDI
    participant D as LDAP server
    S->>P: findByUid("alice")
    P->>Q: Parse method metadata + parameters
    Q->>Q: Build filter from uid property
    Q->>T: LDAP Search under entity base
    T->>J: Search + configured context
    J->>D: SearchRequest(base, scope, filter)
    D-->>J: SearchResultEntry + ResultDone
    J-->>T: Attributes, DN
    T->>T: ODM → List<PersonEntry>
    T-->>Q: Matching entities
    Q-->>P: List<PersonEntry>
    P-->>S: List<PersonEntry>
~~~

The filter may resemble:

~~~text
(&(objectClass=inetOrgPerson)(uid=alice))
~~~

This is an **illustration to explain the principle**, not a guaranteed identical filter string across all versions. ODM/repositories may add `objectClass` conditions or adjust bases based on `@Entry`.

### 7.1. From Java property to LDAP attribute

Method names refer to **Java properties**:

~~~java
findByCommonNameStartingWith("Ali")
~~~

Because the `commonName` field has `@Attribute(name="cn")`, the query must target **LDAP attribute `cn`**, not an attribute named `commonName`.

If you rename a Java property without updating query methods or removing `@Attribute`, queries may fail to generate properly or stop matching entries. Check all of:

- Java property in the method name.
- ODM annotations on the field.
- Whether the LDAP schema includes the referenced attribute.
- `objectClass` and search branch.
- Directory matching rules.

### 7.2. Parameter binding and LDAP injection

An anti-pattern:

~~~java
// WRONG: Never concatenate user input into a raw LDAP filter.
String filter = "(uid=" + requestUid + ")";
~~~

With input containing `*`, `(`, `)`, or escape characters, the filter can change meaning or become an LDAP injection.

When using query methods and direct-bound parameters in `@Query`, Spring Data LDAP encodes values. For lower-level queries, use `LdapQueryBuilder`/`EqualsFilter`:

~~~java
import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery ldapQuery = query()
    .base("ou=people")
    .where("uid").is(requestUid);
~~~

In real code, import `org.springframework.ldap.query.LdapQuery`. `.is(...)` treats the parameter as an **equality value**, whereas `.like(...)` and certain encoders allow wildcards according to **query intent**. Distinguish a literal `*` in data from a wildcard intentionally added by the application.

With `@Query`, avoid placing unencoded data into **SpEL/property placeholders**; those values are not automatically escaped the way direct bound parameters are. Do not assume every query-building technique has the same level of safety.

## 8. CRUD Flow: Which Operations Does a Repository Delegate to ODM?

`SimpleLdapRepository` implements familiar operations such as `save`, `findById`, `existsById`, `findAll`, `count`, and `deleteById`. At the core, they must translate into LDAP operations on DNs and entries.

| Repository method | Meaning at the LDAP layer | What to check |
| --- | --- | --- |
| `findById(Name)` | Read entry by DN | Base DN, entry exists, read ACL |
| `findAll()` | Search entries matching the entity | Scope, `objectClass`, limits; can be expensive |
| `findByUid(...)` | Search with an attribute filter | Property mapping, escaping, matching rules |
| `existsById(Name)` | Check whether an entry is visible at the DN | Does not mean "does not exist" if ACL blocks visibility |
| `save(entity)` | Create or update based on entity/DN state and ODM rules | Schema, RDN, identity, Add/Modify permissions |
| `deleteById(Name)` | Delete entry at the corresponding DN | Delete permission; group/OU references do not cascade like JPA |
| `saveAll(...)` | Saves multiple entities per repository contract | Does **not** create a multi-entry LDAP transaction |

**`save()` is not JPA `merge()` with guarantees like optimistic locking or cascading.** An LDAP entry has a specific DN position and schema constraints. To create a new entry, the entity needs a valid DN or `@DnAttribute` metadata sufficient for ODM to compute the DN; to update, understand the update/identity behavior of the version in use.

### 8.1. Creating an entry via ODM with a specified DN

Example illustrating a new entity:

~~~java
import javax.naming.Name;
import org.springframework.ldap.support.LdapNameBuilder;

PersonEntry alice = new PersonEntry();

Name dn = LdapNameBuilder.newInstance("ou=people")
    .add("uid", "alice")
    .build();

alice.setDn(dn);
alice.setUid("alice");
alice.setCommonName("Alice Nguyen");
alice.setSurname("Nguyen");
alice.setEmail("alice@example.org");

// Execute only on a test directory or an authorized branch.
PersonEntry stored = personRepository.save(alice);
~~~

Prerequisites:

- The parent `ou=people,dc=example,dc=org` **already exists**.
- The server supports `inetOrgPerson`, `person`, etc., and accepts the attributes per schema.
- The bind account has **add** permission for new entries.
- The identifier `uid=alice` is not already taken at the target DN.
- Do not treat `save` as an unconditional "create or overwrite at will" contract when **new vs. existing entity** state is unclear; test the actual behavior and use explicit Add/Update APIs when required by business logic.

If only a single attribute needs updating instead of saving the entire entity, `LdapTemplate.modifyAttributes(...)` lets you target just that attribute.

### 8.2. Modifying a single attribute with `LdapTemplate`

~~~java
import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;

public void changeMail(
        LdapTemplate template,
        Name relativeDn,
        String newMail) {

    ModificationItem[] changes = {
        new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", newMail)
        )
    };

    template.modifyAttributes(relativeDn, changes);
}
~~~

This example shows **repositories and templates working together**: the repository reads domain objects, while the template handles a targeted Modify requiring explicit control. Never modify production entries in tests.

### 8.3. No default cascading or JPA transactions

An LDAP `Modify` operation on **a single entry** can have server-side atomicity per protocol, but a sequence of operations across **multiple entries** does not automatically form a transaction.

Example:

~~~text
1. Create uid=alice,ou=people
2. Modify cn=developers,ou=groups to add Alice
3. Modify cn=reviewers,ou=groups to add Alice
~~~

If step 3 fails, the first two steps may already have succeeded. Spring's `@Transactional` for databases does not turn LDAP into a multi-entry ACID transaction. Transaction/compensating-transaction mechanisms have specific limits and do not replace server guarantees.

A better design distinguishes **target state**, performs idempotent operations where possible, reconciles after failures, and provides compensation workflows.

## 9. `ObjectDirectoryMapper` Converts LDAP Entries into Java Objects

When the LDAP server returns an entry, Spring LDAP must turn:

~~~text
DN = uid=alice,ou=people
objectClass = top, person, organizationalPerson, inetOrgPerson
uid = alice
cn = Alice Nguyen
sn = Nguyen
mail = alice@example.org
~~~

into:

~~~text
PersonEntry {
    dn = Name("uid=alice,ou=people"),
    uid = "alice",
    commonName = "Alice Nguyen",
    surname = "Nguyen",
    email = "alice@example.org"
}
~~~

`ObjectDirectoryMapper` is the ODM component responsible for mapping according to `@Entry`, `@Id`, `@Attribute`, and `@DnAttribute` metadata. Spring LDAP also supports `ConversionService` for converting non-simple string data.

### 9.1. DN and attributes are not the same kind of data

- **DN** is the hierarchical name of the entry. `@Id Name` is not equivalent to an LDAP `uid` attribute.
- **`uid`** is an attribute and can be an RDN component in the DN.
- **`cn`, `sn`, `mail`** are entry attributes.
- **`objectClass`** describes the schema and entry type; it can affect filters, entry creation, and whether ODM accepts the result.

Example of a user moving OUs:

~~~text
Before: uid=alice,ou=people,dc=example,dc=org
After:  uid=alice,ou=contractors,dc=example,dc=org
~~~

If only the DN is used as a local key, the application might treat Alice as two different entries. When tracking identity across renames is needed, look for a **stable ID** provided by the target directory, such as `entryUUID` or `objectGUID` according to vendor rules; never assume `uid` is globally immutable.

### 9.2. Type conversion and optional attributes

LDAP `GeneralizedTime` may arrive in JNDI as a `String`, whereas `jpegPhoto` typically arrives as `byte[]` when the provider recognizes binary attributes.

~~~java
@Attribute(
    name = "jpegPhoto",
    type = Attribute.Type.BINARY
)
private byte[] photo;
~~~

With custom converters, verify the configuration of the `ObjectDirectoryMapper` actually used by `LdapTemplate`/repositories. Registering a converter elsewhere does not guarantee repositories use the right mapping context in custom setups.

If a field has no value:

1. Inspect the raw LDAP entry using `ldapsearch`.
2. Check whether the request asked for that attribute.
3. Check bind permissions and ACLs.
4. Use `LdapTemplate.lookup` with an `AttributesMapper` to inspect the runtime type.
5. Check ODM annotations, field types, and converters.
6. Check whether a service or DTO accidentally dropped the field.

Never silently turn all binary/timestamp read errors into `null`, as that hides the root cause.

## 10. How Does `LdapTemplate` Manage LDAP Contexts?

This is a critical infrastructure layer that repositories **benefit from even though it stays behind the scenes**.

### 10.1. `ContextSource` creates connections using a bind identity

In the standard model:

~~~text
LdapTemplate / LdapOperations
       |
       v
ContextSource.getReadOnlyContext()/getReadWriteContext()
       |
       v
Connected and bound JNDI LDAP context
       |
       v
LDAP server enforces ACLs
~~~

`LdapContextSource` manages the base DN and JNDI environment. Connection details typically come from `spring.ldap.*` or a dedicated configuration bean.

An LDAP **bind** authenticates the connection identity. Do not confuse it with Spring LDAP's `ldapTemplate.bind(...)` method used to **create an entry** in the directory. Both use the word "bind", yet they mean different things in application context.

### 10.2. Template pattern for resource and exception management

When executing a Search, `LdapTemplate` handles the repetitive boilerplate required in raw JNDI:

1. Acquires the appropriate context from `ContextSource`.
2. Applies request/search controls if needed.
3. Executes the JNDI lookup/search/modify.
4. Iterates `NamingEnumeration` and invokes the mapper/callback.
5. Releases the resource/context per lifecycle rules.
6. Translates relevant JNDI errors into **Spring LDAP's exception hierarchy**.

Service code using repositories generally **does not need to call `close()` on each `DirContext` manually**; however, the application must still handle timeouts, permission failures, dropped connections, and truncated results.

Note: LDAP exceptions can carry sensitive information. Never log bind passwords, unauthorized user DNs/attributes, or binary payloads.

### 10.3. Pooling and connection reuse

Each repository method call does not necessarily mean "a new TCP connection"; reuse is governed by `ContextSource`, pooling, connection factories, and environment configuration.

Adding `PooledContextSource` can reduce connection overhead in some scenarios, yet it also adds complexity:

- Connections must not be reused if bind/TLS state is no longer appropriate.
- Health checks, timeouts, pool limits, and stale-connection detection are required.
- Paged Results Control may require **the same LDAP connection** across pages.
- StartTLS and stateful authentication mechanisms require verifying pooling compatibility.
- Do not enable connection pooling before measuring actual latency and requirements.

**Repositories are not responsible for solving connection lifecycle issues on their own.** LDAP infrastructure configuration must be consistent across all components sharing the same source.

## 11. When to Use `LdapTemplate` Instead of Only a Repository?

Repositories excel at CRUD and query methods with clear contracts. `LdapTemplate` fits when business logic needs deeper control over LDAP Search/Modify operations.

| Requirement | Preferred choice | Reason |
| --- | --- | --- |
| Fetch entry by DN | Repository `findById(Name)` | Simple domain API |
| Search by `uid`, `cn`, `mail` | Derived repository query or `@Query` | Keeps query contract close to entity |
| Complex filter with custom scope/time limit | `LdapTemplate` + `LdapQueryBuilder` | Precise Search control |
| Fetch only a few attributes without mapping a full entity | `LdapTemplate` + `AttributesMapper` | Reduces payload and avoids mapping unneeded fields |
| Modify a single attribute | `LdapTemplate.modifyAttributes` | No need to save the entire entity |
| Rename/Move DN | `LdapTemplate.rename` or appropriate ODM API | Explicit LDAP ModifyDN operation |
| Paged Results Control | `LdapTemplate` + `DirContextProcessor` | LDAP repositories do not provide JPA-style `Pageable` |
| Server-side sort or custom controls | Appropriate Spring LDAP API | Requires OIDs, response controls, and server support |
| Dedicated bind/authentication check | Appropriate LDAP auth / Spring Security component | Repository entry lookup **does not authenticate users** |

According to Spring Data LDAP documentation, **paging and sorting are not supported for LDAP repositories in the standard repository style**. Do not expect `Page<PersonEntry>` or `Sort` to work the way they do with SQL databases.

When scanning large sets, consider LDAP **Simple Paged Results Control** (RFC 2696) on servers that support it, using `LdapTemplate` with the corresponding processor; paging cookies are not SQL offsets.

## 12. Pattern for Combining Repository and Template in One Service

Business example: find a person by UID, then update `mail` only when the account is permitted. A service can use both APIs:

~~~java
import java.util.List;

import javax.naming.Name;
import javax.naming.directory.BasicAttribute;
import javax.naming.directory.DirContext;
import javax.naming.directory.ModificationItem;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class PersonDirectoryService {

    private final PersonRepository repository;
    private final LdapTemplate ldapTemplate;

    public PersonDirectoryService(
            PersonRepository repository,
            LdapTemplate ldapTemplate) {
        this.repository = repository;
        this.ldapTemplate = ldapTemplate;
    }

    public List<PersonEntry> findByUid(String uid) {
        return repository.findByUid(uid);
    }

    public void updateMail(Name relativeDn, String newMail) {
        ModificationItem change = new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", newMail)
        );

        ldapTemplate.modifyAttributes(relativeDn, new ModificationItem[]{
            change
        });
    }
}
~~~

Benefits:

- The business service retains responsibility for **request validation, business authorization, email validation, and DN control**.
- The repository expresses queries around the `PersonEntry` model.
- The template performs targeted Modify operations at the exact DN.
- If both use the same `ContextSource`, they share the endpoint/base/TLS/bind account configuration.

**Do not treat this example as an API that can write arbitrarily to production**: verify `relativeDn` belongs to an allowed OU, validate `newMail`, prevent callers from supplying arbitrary DNs, and use an account with minimal Modify permissions.

### 12.1. Two ways to read the same entry for cross-checking

In an integration test containing Alice:

~~~java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

Name aliceDn = new LdapName("uid=alice,ou=people");

PersonEntry fromRepository = repository.findById(aliceDn)
    .orElseThrow();

PersonEntry fromTemplate =
    ldapTemplate.findByDn(aliceDn, PersonEntry.class);

// Same DN and same schema/ACL: core fields should match.
assertThat(fromRepository.getUid())
    .isEqualTo(fromTemplate.getUid());

assertThat(fromRepository.getCommonName())
    .isEqualTo(fromTemplate.getCommonName());
~~~

This is a **snippet placed inside a test** where `repository`, `ldapTemplate`, and `assertThat` are declared/imported accordingly. It verifies consistency between repository infrastructure and Spring LDAP ODM.

If the repository returns Alice while `LdapTemplate` reads a different server, the cause may be **two context sources**, `@EnableLdapRepositories(ldapTemplateRef=...)`, or custom beans—not a filter bug.

## 13. When There Are Multiple LDAP Directories or Multiple `LdapTemplate` Beans

An application may connect concurrently to:

- An internal employee directory.
- A partner directory.
- A separate test or synchronization directory.

Each directory may have a **different base DN, schema, bind account, and TLS setup**. In such cases, do not let Spring pick the wrong `LdapTemplate` automatically.

`@EnableLdapRepositories` provides the `ldapTemplateRef` attribute to specify which bean a group of repositories should use:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.ldap.repository.config.EnableLdapRepositories;

@Configuration
@EnableLdapRepositories(
    basePackages = "com.example.internal.repository",
    ldapTemplateRef = "internalLdapTemplate"
)
public class InternalLdapRepositoryConfiguration {
}
~~~

Here `internalLdapTemplate` must be the name of a **separately configured `LdapTemplate` bean** for the internal directory. Creation of the two `ContextSource` and two `LdapTemplate` beans is omitted from the snippet so learners can focus on how repositories select their dependency.

Ensure that:

1. The same interface is not auto-scanned by two repository configurations.
2. `ldapTemplateRef` points to an actual registered bean; do not just pick a nice name and forget bean registration.
3. Entities and repositories match the base and schema of the target directory.
4. A service does not accidentally mix a repository from directory A with a template from directory B.
5. Credentials and CAs/truststores are managed independently per environment.
6. Integration tests confirm real connectivity to the intended endpoints.

Spring Boot can auto-configure a default `ContextSource`; when declaring additional custom contexts, understand bean conditions, `@Primary`, and `@Qualifier`. Never use `@Primary` to paper over ambiguous wiring when repositories need explicit directories.

## 14. Transaction, Consistency, and Authorization Boundaries

### 14.1. Repository abstraction does not add ACID properties

A repository method like `saveAll(...)` looks like a database operation, yet LDAP has different semantics:

- DN is a hierarchical location; a rename/move changes an entry's name.
- An LDAP Modify on one entry is not a **multi-entry transaction**.
- Group membership is usually stored on the **group entry**, not necessarily on the user entry.
- Updates applied to one node may appear with delay on another replica.
- Deleting a user has no universal cascade behavior across servers.
- Spring's `@Transactional` in application code does not turn LDAP operations into a database transaction.

When updating a user and groups within the same business flow, design **ordered operations, idempotency, auditing, reconciliation, and compensation**. Never assume "repository save succeeded" means all related entries are consistent.

### 14.2. Repository abstraction does not bypass schemas or ACLs

The directory server continues to enforce:

- **Schema:** `objectClass`, MUST/MAY attributes, single/multi-value, and syntax.
- **ACLs:** search/read/compare/add/modify/delete permissions of the bind identity.
- **Naming rules:** parent DN existence, valid RDNs, DN uniqueness constraints.
- **Server limits:** size limits, time limits, supported controls.
- **Security:** LDAPS/StartTLS, certificates, bind/account policies.

For example, `repository.save(person)` can fail if `sn` is missing or the bind account only has read access. The repository will not synthesize missing required attributes or elevate write privileges.

### 14.3. Distinguishing LDAP permissions from application authorization

An LDAP service account may be able to read the `cn=admins` group, yet that **does not mean the user calling the API has been authenticated or granted the admin role**.

Layers to keep separate:

~~~text
LDAP bind identity:
  Which entries is the application allowed to search and modify?

End-user authentication:
  Has the user's identity been verified?

Application authorization:
  Which functions is the user allowed to invoke?
~~~

Spring Data LDAP repositories **do not perform the full authentication/authorization flow**. When deriving roles from group membership, obtain the user's identity from a verified authentication source, evaluate nested groups/ACLs per schema, and enforce a fail-safe policy when LDAP is unavailable.

## 15. Observing Errors: Which Layer Did the Exception Come From?

When a repository method fails, trace backward from the symptom to locate the layer to inspect:

| Symptom | Suspected layer | Check |
| --- | --- | --- |
| Spring cannot inject `PersonRepository` | Repository registration/scan | Dependencies, `@EnableLdapRepositories`, package scan |
| Missing `ldapTemplate` bean | Spring LDAP/Boot config | Starter, `ContextSource`, bean definitions, auto-config conditions |
| `NoSuchBeanDefinition` or wrong template | Bean wiring | `ldapTemplateRef`, `@Qualifier`, number of templates |
| `findById` empty or not found | DN/ContextSource base | Relative DN vs. suffix, entry existence, ACLs |
| `findByUid` returns empty | Query mapping/filter/scope | `@Entry`, `@Attribute`, filter, search base |
| Raw `cn` exists yet `commonName` is null | ODM | `@Attribute(name="cn")`, conversion, projection |
| `objectClassViolation` | LDAP server schema | MUST attributes, `objectClass`, syntax constraints |
| `invalidCredentials` (LDAP 49) | Bind identity/secret | DN/password, account state, credential rotation |
| `insufficientAccessRights` (LDAP 50) | Server ACLs | Service account permissions per OU/attribute |
| `CommunicationException` / timeout | Connection/network | URL, firewall, DNS, port, timeouts, server readiness |
| TLS/PKIX or hostname verification | Secure connection | CA chain, SAN, truststore, LDAPS/StartTLS |
| Query truncated or exceeds size limit | Search/server limits | Broad filter, scope, controls, paging |
| Two writes partially succeed | Consistency/multi-entry | Retries, compensation, reconciliation |

Note that an empty Search result **does not always prove an entry does not exist**. ACLs, base, scope, filters, and replication can all affect visibility. Never catch all exceptions and return `Optional.empty()`, as that hides infrastructure failures.

### Structured debugging workflow

1. Confirm Spring **registered the repository bean**.
2. Check which `LdapTemplate` the repository uses and which `ContextSource` that bean uses.
3. Run `ldapsearch` with **the same endpoint and bind account** to verify DN/attributes.
4. Check `spring.ldap.base` and relative DNs for duplicated suffixes.
5. If raw Search succeeds while the entity fails, inspect annotations/ODM mapping.
6. If it fails only on one directory, verify schema/vendor/ACLs and matching rules.
7. If it fails only in CI, check profiles/test server, dynamic host/port, and readiness.
8. Change configuration only after isolating the failing layer.

Never log passwords, raw LDAP responses containing sensitive data, or unsanitized user filters.

## 16. End-to-End Architecture Testing

### 16.1. Why mocking the repository is not enough

Unit tests can mock `PersonRepository` to test business services. However, mocks do not prove:

- That Spring Data LDAP creates the repository proxy properly.
- That method names are translated into valid LDAP filters.
- That `LdapTemplate` uses the right `ContextSource`.
- That `@Entry`, `@Id`, and `@Attribute` map accurately.
- That the LDAP server accepts the schema and filter.
- That bind/TLS/ACL errors or search limits are handled properly.

Those require **integration tests against a real directory**: embedded UnboundID or a containerized LDAP server with matching schemas and ACLs.

### 16.2. An embedded LDAP profile for fast tests

Example `src/test/resources/application-ldap-embedded.yml`:

~~~yaml
spring:
  ldap:
    base: "dc=example,dc=org"
    embedded:
      base-dn: "dc=example,dc=org"
      ldif: "classpath:ldap/fixtures.ldif"
      validation:
        enabled: true
~~~

Additional test dependencies:

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.unboundid:unboundid-ldapsdk")
}
~~~

Spring Boot can start an in-memory UnboundID LDAP server on a **random port**, configure the client accordingly, and seed LDIF data.

Example LDIF (if the server/fixture has not already created the root):

~~~ldif
dn: dc=example,dc=org
objectClass: top
objectClass: domain
dc: example

dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=alice,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: alice
cn: Alice Nguyen
sn: Nguyen
mail: alice@example.org
~~~

Fixture data must obey the schema. If the image/server already creates the root entry, avoid importing a duplicate `dc=example,dc=org`; adjust bootstrapping to match your test server.

### 16.3. Comparing repository and template in JUnit

~~~java
import javax.naming.Name;
import javax.naming.ldap.LdapName;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@ActiveProfiles("ldap-embedded")
class PersonRepositoryArchitectureIT {

    @Autowired
    PersonRepository repository;

    @Autowired
    LdapTemplate template;

    @Test
    void repositoryAndTemplateReadSameEntry() throws Exception {
        Name aliceDn = new LdapName("uid=alice,ou=people");

        PersonEntry repositoryResult =
            repository.findById(aliceDn).orElseThrow();

        PersonEntry templateResult =
            template.findByDn(aliceDn, PersonEntry.class);

        assertThat(repositoryResult.getUid()).isEqualTo("alice");
        assertThat(templateResult.getUid()).isEqualTo("alice");

        assertThat(repositoryResult.getCommonName())
            .isEqualTo(templateResult.getCommonName());
    }

    @Test
    void derivedQueryUsesLdapAttributes() {
        var results = repository.findByUid("alice");

        assertThat(results)
            .extracting(PersonEntry::getUid)
            .containsExactly("alice");
    }
}
~~~

Tests must place entities/repositories within Spring's scanning scope. If the test context starts up yet finds no entries, inspect the fixture, base DN, permissions, and schema before blaming the repository proxy.

You should also test a write path on a **dedicated test DN**: create entry → read back via repository/template → modify one attribute → verify with raw LDAP → delete and clean up. Never run CRUD tests against a production directory.

### 16.4. Other important test cases

| Test | Evidence required |
| --- | --- |
| DN not found | Method exhibits "no entry" behavior per contract; does not mask connection errors |
| Filter containing `*`, `(`, `)` | Input data does not alter filter structure |
| Repository in wrong scan package | Context lacks bean; fix scan scope |
| Custom `LdapTemplate` | Repository uses the intended `ldapTemplateRef` |
| Entry missing `sn` on Add | Server enforces schema |
| Read-only bind account | Repository cannot write and does not escalate privileges |
| Multi-entry workflow fails mid-way | System retries/reconciles instead of assuming a transaction |
| Large directory | Search limits and paging mechanism work properly |
| Wrong SSL/truststore | Connection rejected; no disabling of TLS verification |
| DN/OU change | Understands DN is location; handles references and stable IDs |

## 17. Architectural Misconceptions to Avoid

| Misconception | Accurate explanation |
| --- | --- |
| "Just declaring an interface avoids needing an LDAP connection" | Repositories still use Spring LDAP `LdapTemplate`/`ContextSource` and a real server |
| "Repositories have their own socket unrelated to templates" | Repository infrastructure uses `LdapOperations` and ODM |
| "Spring Data LDAP replaces Spring LDAP" | It builds a repository abstraction **on top of** Spring LDAP |
| "`@Entry` is JPA `@Entity`" | LDAP ODM uses `objectClass`, DN, and schema |
| "IDs are String UIDs or auto-increment numbers" | LDAP repository IDs are `javax.naming.Name` |
| "`@EnableLdapRepositories` chooses the directory's base DN" | It chooses **Java packages to scan for repositories** |
| "`spring.ldap.base` creates OUs on the server" | It is the client-side base DN; it does not provision entries |
| "`save` works like `merge` with cascade" | LDAP updates per DN/entry; there is no automatic cascade/ACID |
| "Repository paging/sorting works like SQL" | LDAP repositories do not support general JPA-style paging/sorting |
| "`findByUid` authenticates the user" | It only searches; authentication is a separate concern |
| "Empty results mean no data exists" | Could be caused by base/filter/ACL/replica |
| "Disable TLS to fix LDAP errors" | Fix certificates/truststore/hostname; never disable verification |
| "Using an admin bind is easiest" | Violates least privilege and hides ACL bugs |
| "Mocking the repository proves schema and filters work" | Integration tests with a real LDAP server are required |

## 18. Self-Check Questions

1. Which component creates the repository proxy from the `PersonRepository` interface?
2. How do `LdapRepositoryFactoryBean` and `LdapRepositoryFactory` differ in role?
3. Why does `SimpleLdapRepository` require both `LdapOperations` and `ObjectDirectoryMapper`?
4. Which repetitive JNDI operations does `LdapTemplate` eliminate?
5. What does `LdapContextSource` determine? Does it control server-side ACLs?
6. Why does `LdapRepository<PersonEntry>` only need a single generic type parameter?
7. When `ContextSource.base="dc=example,dc=org"`, what DN should `findById(Name)` receive for Alice under `ou=people`?
8. How do `findById(Name)` and `findByUid(String)` differ in LDAP operation and object resolution?
9. Why does `findByCommonNameStartingWith` require `@Attribute(name="cn")` on the `commonName` property?
10. How can repository query derivation automatically add `objectClass` conditions from ODM metadata? Why shouldn't you rely on guessing an exact fixed filter string?
11. Why must `@Query` parameters be properly bound and encoded? When does SpEL become dangerous?
12. What purposes do `@Entry`, `@Id`, `@DnAttribute`, and `@Transient` serve?
13. When is `LdapTemplate.modifyAttributes` preferable to `repository.save(...)`?
14. Why does `saveAll` not turn three LDAP Modify operations into a single ACID transaction?
15. Why does `@EnableLdapRepositories(basePackages=...)` not change the LDAP search base?
16. With two directories, how does `ldapTemplateRef` prevent connecting to the wrong one?
17. Why should you not use JPA `Pageable` and expect an LDAP repository to handle it like SQL?
18. A Spring Boot test has a `PersonRepository` bean, yet `findByUid("alice")` returns empty: list the order of checks.
19. Why do a service account's LDAP search/read permissions differ from application-level authorization?
20. How do you write a test proving that a repository and `LdapTemplate` use the same directory and ODM mapping?

## 19. Summary

**A Spring Data LDAP repository is an abstraction built on top of Spring LDAP**, not a standalone LDAP client. Spring Data infrastructure creates proxies from interfaces, classifies CRUD/query methods, and uses `SimpleLdapRepository` and query machinery; meanwhile, Spring LDAP handles `LdapTemplate`/`LdapOperations`, ODM, JNDI context management, LDAP communication, and error translation. **The directory server always remains the authority for schemas, ACLs, DN validity, and operation execution.**

When reading `findById(Name)`, understand it as a lookup by **DN**. When reading `findByUid(String)`, understand it as a **Search by attribute**. When calling `save`, understand that an LDAP entry is created/updated according to DN and schema, not as a JPA row. When requirements go beyond repository capabilities (controls, paging, selective attribute updates, DN operations), use `LdapTemplate` within the same service and sharing the same `ContextSource`.

Understanding the full path **repository proxy → LDAP operations/ODM → ContextSource/JNDI → LDAP server** helps quickly diagnose misconfigured beans, base DNs, `objectClass` mappings, unsafe filters, bind permissions, and mistaken transaction assumptions. This architecture is the foundation for building and testing directory lookup, account management, and group management features accurately with Spring Data LDAP.

### References

- [Spring Data LDAP — Configuration / EnableLdapRepositories](https://docs.spring.io/spring-data/ldap/reference/ldap/configuration.html).
- [Spring Data LDAP — Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html).
- [Spring Data LDAP API — LdapRepositoryFactoryBean](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/support/LdapRepositoryFactoryBean.html).
- [Spring Data LDAP API — LdapRepositoryFactory](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/support/LdapRepositoryFactory.html).
- [Spring Data LDAP API — SimpleLdapRepository](https://docs.spring.io/spring-data/ldap/docs/current/api/org/springframework/data/ldap/repository/support/SimpleLdapRepository.html).
- [Spring LDAP — Object-Directory Mapping](https://docs.spring.io/spring-ldap/reference/odm.html).
- [Spring LDAP — Basic Usage and LdapTemplate](https://docs.spring.io/spring-ldap/reference/basic-usage.html).
- [Spring Boot — LDAP Auto-Configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html).
- [RFC 4511 — LDAPv3 Protocol](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4512 — LDAP Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 4515 — LDAP Filter Syntax](https://www.rfc-editor.org/rfc/rfc4515).
- [RFC 2696 — Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696).
